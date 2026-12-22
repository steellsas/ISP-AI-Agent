"""
Groq Whisper ASR adapter — hosted speech-to-text behind `ASRProvider`.

Why hosted: on a GPU-less machine local faster-whisper is either too slow
(large model: 5-11 s/turn) or too inaccurate (small model garbles addresses).
Groq runs `whisper-large-v3` on its own GPUs, giving large-model accuracy at
~1 s — breaking both walls at once. It speaks the OpenAI-compatible API, so we
reuse the already-installed `openai` SDK (no new dependency); only the base URL
and key differ.

Retries are ours, not the SDK's: a call has a time budget (`wait_max_s`, or the
caller's `budget_s`), every request is recorded in `attempts` (HTTP status, time,
the wait the server asked for and its rate-limit headers), and a wait that would
not fit the budget is not waited — the caller hears about it at once (`ASRError`).
The SDK's own retries waited silently, up to a minute, and left no trace.

Swap freely: this implements the exact same `transcribe` seam as the local
FasterWhisperASR. The voice pipeline and agent never change — on a GPU server
later you swap back to FasterWhisperASR(device="cuda") for full local with no
other edits (the whole point of `ports.asr`).
"""

from __future__ import annotations

import io
import logging
import os
import re
import time
import wave
from typing import Any

from ports.asr import ASRError

logger = logging.getLogger(__name__)

_GROQ_BASE_URL = "https://api.groq.com/openai/v1"

# Statuses worth another request: the server is busy, limited or briefly broken.
_RETRY_STATUSES = frozenset({408, 409, 429, 500, 502, 503, 504})
_BACKOFF_S = 0.25  # first wait without a `retry-after`, doubled each time
# A request takes at least about this long; a wait that leaves less is not waited.
_MIN_REQUEST_S = 0.3
# „… on requests per day (RPD): Limit 100, Used 100, Requested 1. Please try again in 14m24s"
_LIMIT_RE = re.compile(
    r"\((?P<kind>[A-Z]{2,4})\):\s*Limit\s+(?P<limit>\d+),\s*Used\s+(?P<used>\d+)"
    r"(?:.*?try again in\s+(?P<again>[\dhms.]+))?",
    re.S,
)


class GroqWhisperASR:
    """Hosted `ASRProvider` backed by Groq's whisper-large-v3."""

    honours_budget = True  # keeps to `budget_s` itself (`EngineSTT` guards it as well)

    def __init__(
        self,
        model: str = "whisper-large-v3",
        *,
        default_language: str | None = "lt",
        api_key: str | None = None,
        initial_prompt: str | None = None,
        base_url: str = _GROQ_BASE_URL,
        wait_max_s: float = 30.0,
        attempt_timeout_s: float = 10.0,
    ):
        """
        Args:
            model: Groq transcription model ("whisper-large-v3" or the faster
                "whisper-large-v3-turbo").
            default_language: ISO hint when transcribe(language=None).
            api_key: Groq key; defaults to the GROQ_API_KEY env var.
            initial_prompt: biases spelling toward the domain (same idea as the
                local adapter's prompt) — passed as the API `prompt`.
            base_url: OpenAI-compatible endpoint (Groq by default).
            wait_max_s: a call's time budget, retries included, when the caller
                gives none (offline tools); a voice call passes its own.
            attempt_timeout_s: the most one request may take.
        """
        self._model = model
        self._default_language = default_language
        self._api_key = api_key
        self._initial_prompt = initial_prompt
        self._base_url = base_url
        self._wait_max_s = wait_max_s
        self._attempt_timeout_s = attempt_timeout_s
        self._client: Any | None = None  # lazy OpenAI client

    def _ensure_client(self) -> Any:
        if self._client is None:
            from openai import OpenAI  # already installed; no extra dep

            key = self._api_key or os.getenv("GROQ_API_KEY")
            if not key:
                raise RuntimeError("GROQ_API_KEY is not set — needed for Groq speech-to-text.")
            self._client = OpenAI(api_key=key, base_url=self._base_url, max_retries=0)
        return self._client

    def transcribe(
        self,
        audio: bytes,
        *,
        language: str | None = None,
        sample_rate: int = 16_000,
        context: str | None = None,
        budget_s: float | None = None,
        attempts: list[dict[str, Any]] | None = None,
    ) -> str:
        """Return the recognised text for `audio` (WAV or raw 16-bit PCM).
        `context` (VOICE_PLAN V1): per-turn dialogue biasing appended to the
        static domain prompt. Raises `ASRError` when no request succeeded within
        `budget_s` (default `wait_max_s`); `attempts` receives every request."""
        if not audio:
            return ""

        from .lt_text import compose_prompt

        wav = self._to_wav_bytes(audio, sample_rate)
        client = self._ensure_client()
        tried = attempts if attempts is not None else []
        deadline = time.monotonic() + (self._wait_max_s if budget_s is None else budget_s)
        while True:
            left = deadline - time.monotonic()
            if left < _MIN_REQUEST_S:
                raise ASRError(_reason(tried) if tried else "budget", tried)
            t0 = time.monotonic()
            record: dict[str, Any] = {}
            try:
                raw = client.with_options(
                    timeout=min(self._attempt_timeout_s, left), max_retries=0
                ).audio.transcriptions.with_raw_response.create(
                    model=self._model,
                    file=("audio.wav", wav, "audio/wav"),
                    language=language or self._default_language,
                    prompt=compose_prompt(self._initial_prompt, context) or None,
                    response_format="text",
                )
                record = {"status": 200, **_rate_headers(raw.headers)}
                resp = raw.parse()
            except Exception as exc:
                record = _failure(exc)
                record["ms"] = round((time.monotonic() - t0) * 1000)
                tried.append(record)
                logger.warning("Groq ASR attempt %d failed: %s", len(tried), record)
                if not record.get("retry", False):
                    raise ASRError(_reason(tried), tried) from exc
                wait = record.get("retry_after_s")
                if wait is None:
                    wait = _BACKOFF_S * 2 ** (len(tried) - 1)
                if time.monotonic() + wait + _MIN_REQUEST_S > deadline:
                    raise ASRError(_reason(tried), tried) from exc
                record["wait_ms"] = round(wait * 1000)
                time.sleep(wait)
                continue
            record["ms"] = round((time.monotonic() - t0) * 1000)
            tried.append(record)
            text = resp if isinstance(resp, str) else getattr(resp, "text", "")
            logger.debug("Groq ASR transcript (%d chars): %s", len(text), text)
            return text.strip()

    @staticmethod
    def _to_wav_bytes(audio: bytes, sample_rate: int) -> bytes:
        """
        Wrap raw int16 mono PCM in a WAV container (Groq wants an audio file).

        A WAV input (RIFF header) is passed through unchanged — it already
        carries its own sample rate; Whisper resamples server-side.
        """
        if audio[:4] == b"RIFF":
            return audio
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)  # 16-bit
            wav.setframerate(sample_rate)
            wav.writeframes(audio)
        return buffer.getvalue()


def _failure(exc: Exception) -> dict[str, Any]:
    """One failed request as the trace keeps it: status, whether another may help, the
    wait the server asked for, its rate-limit headers and which limit was hit. Never the
    error text itself: Groq's names the organisation."""
    import openai

    if isinstance(exc, openai.APIStatusError):
        headers = exc.response.headers
        record: dict[str, Any] = {
            "status": exc.status_code,
            "retry": exc.status_code in _RETRY_STATUSES,
            **_rate_headers(headers),
        }
        after = _retry_after(headers)
        if after is not None:
            record["retry_after_s"] = after
        limit = _limit_hit(exc)
        if limit:
            record["limit"] = limit
        return record
    if isinstance(exc, openai.APITimeoutError):
        return {"status": "timeout", "retry": True}
    if isinstance(exc, openai.APIConnectionError):
        return {"status": "connection", "retry": True}
    return {"status": "error", "retry": False, "error": type(exc).__name__}


def _reason(tried: list[dict[str, Any]]) -> str:
    status = tried[-1].get("status")
    if status == 429:
        return "rate_limited"
    if isinstance(status, int):
        return f"http_{status}"
    return str(status)


def _rate_headers(headers: Any) -> dict[str, Any]:
    """Groq's `x-ratelimit-*` headers (limit, remaining and reset of requests and tokens)."""
    found = {
        key[len("x-ratelimit-") :].replace("-", "_"): value
        for key, value in headers.items()
        if key.lower().startswith("x-ratelimit-")
    }
    return {"ratelimit": found} if found else {}


def _retry_after(headers: Any) -> float | None:
    for key, scale in (("retry-after-ms", 0.001), ("retry-after", 1.0)):
        value = headers.get(key)
        if value is None:
            continue
        try:
            return float(value) * scale
        except ValueError:
            continue
    return None


def _limit_hit(exc: Exception) -> str | None:
    """Which limit a 429 names, as „RPD 100/100, again in 14m24s"."""
    match = _LIMIT_RE.search(str(getattr(exc, "message", "") or exc))
    if not match:
        return None
    text = f"{match['kind']} {match['used']}/{match['limit']}"
    if match["again"]:
        text += f", again in {match['again'].rstrip('.')}"
    return text
