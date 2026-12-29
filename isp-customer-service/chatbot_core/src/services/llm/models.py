"""
# LLM Models Registry

# Available models with pricing and capabilities.
#"""

from dataclasses import dataclass


@dataclass
class ModelInfo:
    """Information about an LLM model."""

    id: str  # Model ID for API calls
    name: str  # Display name
    provider: str  # openai, google, anthropic
    input_cost_per_1k: float  # Cost per 1K input tokens (USD)
    output_cost_per_1k: float  # Cost per 1K output tokens (USD)
    max_tokens: int  # Max context window
    default_temperature: float = 0.3
    supports_json_mode: bool = True
    supports_vision: bool = False
    description: str = ""


# Available models registry
MODEL_REGISTRY: dict[str, ModelInfo] = {
    # =========================================================================
    # OpenAI Models
    # =========================================================================
    "gpt-6-luna": ModelInfo(
        id="gpt-6-luna",
        name="GPT-6 Luna",
        provider="openai",
        input_cost_per_1k=0.0001,
        output_cost_per_1k=0.0005,
        max_tokens=1050000,
        default_temperature=0.3,
        supports_json_mode=True,
        supports_vision=True,
        description="Fast and affordable, the fallback model",
    ),
    # =========================================================================
    # Open models — Scaleway Generative APIs (Paris, EU). Priced in EUR
    # (€0.25 / €0.50 per 1M, price list 2026-10-06); the counter treats € ≈ $.
    # =========================================================================
    "scaleway/gemma-4-26b-a4b-it": ModelInfo(
        id="scaleway/gemma-4-26b-a4b-it",
        name="Gemma 4 26B-A4B (Scaleway)",
        provider="scaleway",
        input_cost_per_1k=0.00025,
        output_cost_per_1k=0.0005,
        max_tokens=256000,
        default_temperature=0.3,
        supports_json_mode=True,
        supports_vision=True,
        description="Open model (Apache-2.0), EU-hosted demo of the model we deploy locally",
    ),
}


def get_available_models() -> list[dict]:
    """Get list of available models for UI dropdown."""
    return [
        {
            "id": model.id,
            "name": model.name,
            "provider": model.provider,
            "description": model.description,
            "cost_tier": _get_cost_tier(model.input_cost_per_1k),
        }
        for model in MODEL_REGISTRY.values()
    ]


def _get_cost_tier(cost_per_1k: float) -> str:
    """Get cost tier emoji for display."""
    if cost_per_1k > 0.003:
        return "💰💰"  # Expensive
    elif cost_per_1k > 0.001:
        return "💰"  # Medium
    elif cost_per_1k > 0.0005:
        return "💵"  # Affordable
    else:
        return "🆓"  # Very cheap


def get_models_by_provider(provider: str = None) -> list[dict]:
    """Get models filtered by provider."""
    models = get_available_models()
    if provider:
        models = [m for m in models if m["provider"] == provider]
    return models


def get_model_info(model_id: str) -> ModelInfo:
    """Get model info by ID."""
    if model_id not in MODEL_REGISTRY:
        # Return default if unknown
        return MODEL_REGISTRY["gpt-6-luna"]
    return MODEL_REGISTRY[model_id]


def calculate_cost(model_id: str, input_tokens: int, output_tokens: int) -> float:
    """Calculate cost for a request in USD."""
    if model_id.startswith("local/"):
        return 0.0  # our own server: no per-token price (the GPU is a fixed cost)
    model = get_model_info(model_id)
    input_cost = (input_tokens / 1000) * model.input_cost_per_1k
    output_cost = (output_tokens / 1000) * model.output_cost_per_1k
    return input_cost + output_cost


def estimate_cost(model_id: str, prompt_chars: int, expected_output_chars: int = 500) -> float:
    """Estimate cost before making a call (rough: 4 chars ≈ 1 token)."""
    input_tokens = prompt_chars // 4
    output_tokens = expected_output_chars // 4
    return calculate_cost(model_id, input_tokens, output_tokens)
