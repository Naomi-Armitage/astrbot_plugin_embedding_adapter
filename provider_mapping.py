"""
provider_mapping.py
Embedding提供商映射配置
"""

from .embedding_providers import OpenaiProvider, OllamaProvider, GeminiProvider

PROVIDER_CLASS_MAP = {
    "openai": OpenaiProvider,
    "ollama": OllamaProvider,
    "gemini": GeminiProvider,
}

REQUIRED_CONFIGS = {
    "openai": ["api_url", "embed_model", "api_key"],
    "ollama": ["embed_model"],
    "gemini": ["api_key", "embed_model"],
}


def has_meaningful_config(provider_name: str, config: dict) -> bool:
    required = REQUIRED_CONFIGS[provider_name]
    for field in required:
        value = config.get(field)
        if value is None or str(value).strip() == "":
            return False
    return True


def get_provider(provider_name: str, name: str, config: dict):
    if provider_name not in PROVIDER_CLASS_MAP:
        raise ValueError(f"不支持的embedding提供商: {provider_name}")

    if not has_meaningful_config(provider_name, config):
        raise ValueError(f"缺少必要配置字段: {REQUIRED_CONFIGS[provider_name]}")

    return PROVIDER_CLASS_MAP[provider_name](name, config)
