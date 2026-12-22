"""ASR port — speech-to-text. (Phase 3; no implementation yet.)"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


class ASRError(RuntimeError):
    """The audio could not be transcribed within the time allowed.

    `reason` is short and stable for the trace (``rate_limited``, ``timeout``, ``http_500``,
    ``connection``, ``budget``); `attempts` holds one dict per request made (see
    `ASRProvider.transcribe`)."""

    def __init__(self, reason: str, attempts: list[dict[str, Any]] | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.attempts = list(attempts or [])


@runtime_checkable
class ASRProvider(Protocol):
    """A swappable speech-to-text backend.

    e.g. ``faster-whisper`` running locally or a hosted Whisper API — both hide
    behind this interface so the voice slice (Phase 3) can change engines
    without touching the agent core. ``audio`` is raw PCM/WAV bytes; ``language``
    is an optional ISO hint (e.g. "lt").
    """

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
        """Return the recognised text for ``audio``.

        ``context`` (VOICE_PLAN V1) is per-turn biasing text — the agent's last
        question and the expected answer vocabulary — appended to the adapter's
        static domain prompt so short/garbled replies decode toward what the
        conversation expects. Adapters may ignore it.

        ``budget_s`` is the most the call may take, retries included; a hosted adapter
        raises `ASRError` once it is spent. ``attempts``, when given, receives one dict per
        request made (``status``, ``ms``, and the provider's wait and limit details), so
        the caller can trace what the wait was made of."""
        ...
