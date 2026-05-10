"""
Tabela de preços Anthropic em USD por milhão de tokens.

Fonte: claude.com/pricing e platform.claude.com/docs/en/about-claude/pricing
Última verificação: 09/05/2026.

Estrutura por modelo:
  input          -> input_tokens normais
  output         -> output_tokens
  cache_write    -> cache_creation_input_tokens (1.25x do input em geral)
  cache_read     -> cache_read_input_tokens (10% do input - 90% de desconto)
"""

# Preços em USD / 1M tokens
PRICING = {
    # Opus 4.7 (atual flagship)
    "claude-opus-4-7": {
        "input": 5.00, "output": 25.00, "cache_write": 6.25, "cache_read": 0.50,
    },
    # Opus 4.6
    "claude-opus-4-6": {
        "input": 5.00, "output": 25.00, "cache_write": 6.25, "cache_read": 0.50,
    },
    # Sonnet 4.6
    "claude-sonnet-4-6": {
        "input": 3.00, "output": 15.00, "cache_write": 3.75, "cache_read": 0.30,
    },
    # Sonnet 4.5
    "claude-sonnet-4-5": {
        "input": 3.00, "output": 15.00, "cache_write": 3.75, "cache_read": 0.30,
    },
    # Haiku 4.5
    "claude-haiku-4-5": {
        "input": 1.00, "output": 5.00, "cache_write": 1.25, "cache_read": 0.10,
    },
    # Legados (mantidos para sessões antigas)
    "claude-opus-4-1": {
        "input": 15.00, "output": 75.00, "cache_write": 18.75, "cache_read": 1.50,
    },
    "claude-haiku-3-5": {
        "input": 0.80, "output": 4.00, "cache_write": 1.00, "cache_read": 0.08,
    },
    "claude-haiku-3": {
        "input": 0.25, "output": 1.25, "cache_write": 0.30, "cache_read": 0.03,
    },
}

# Fallback: se modelo desconhecido, assume Sonnet 4.6
DEFAULT_PRICING = PRICING["claude-sonnet-4-6"]


def normalizar_modelo(model_id: str) -> str:
    """Reduz claude-sonnet-4-6-20250101 -> claude-sonnet-4-6."""
    if not model_id:
        return ""
    parts = model_id.split("-")
    if len(parts) > 1 and parts[-1].isdigit() and len(parts[-1]) == 8:
        return "-".join(parts[:-1])
    return model_id


def precos_de(model_id: str) -> dict:
    chave = normalizar_modelo(model_id)
    return PRICING.get(chave, DEFAULT_PRICING)


def calcular_custo(usage: dict, model_id: str) -> dict:
    """Recebe dict com input_tokens, output_tokens, cache_creation_input_tokens,
    cache_read_input_tokens. Devolve custo em USD por categoria + total."""
    p = precos_de(model_id)
    custo_in = (usage.get("input_tokens", 0) / 1_000_000) * p["input"]
    custo_out = (usage.get("output_tokens", 0) / 1_000_000) * p["output"]
    custo_cw = (usage.get("cache_creation_input_tokens", 0) / 1_000_000) * p["cache_write"]
    custo_cr = (usage.get("cache_read_input_tokens", 0) / 1_000_000) * p["cache_read"]
    return {
        "input_usd": round(custo_in, 6),
        "output_usd": round(custo_out, 6),
        "cache_write_usd": round(custo_cw, 6),
        "cache_read_usd": round(custo_cr, 6),
        "total_usd": round(custo_in + custo_out + custo_cw + custo_cr, 6),
    }
