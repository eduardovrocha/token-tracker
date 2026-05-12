#!/usr/bin/env python3
"""
Stop hook — salva snapshot live dos tokens da sessão corrente.

Disparado após cada resposta do Claude. Reconstrói o caminho do transcript
a partir de cwd + session_id, soma tokens e grava o resultado em
<projeto>/.claude/token-usage-live.json.

Isso permite que os comandos /tokens-chart e /tokens exibam dados da sessão
em andamento sem esperar o SessionEnd (que só dispara em saídas limpas).
"""
import json
import sys
import os
from pathlib import Path
from datetime import datetime, timezone

_root = os.environ.get("CLAUDE_PLUGIN_ROOT") or os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)
sys.path.insert(0, os.path.join(_root, "scripts"))
from pricing import calcular_custo, normalizar_modelo  # noqa: E402


CHAVES_TOKEN = (
    "input_tokens",
    "output_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
)


def achar_transcript(cwd: str, session_id: str) -> Path | None:
    """Localiza o arquivo .jsonl do transcript a partir de cwd + session_id.

    O Claude Code codifica o cwd substituindo / e . por - no nome do diretório.
    """
    import re
    encoded = re.sub(r"[^a-zA-Z0-9\-]", "-", cwd)
    path = Path.home() / ".claude" / "projects" / encoded / f"{session_id}.jsonl"
    return path if path.exists() else None


def somar_tokens(transcript_path: Path) -> dict:
    """Soma tokens por modelo a partir do transcript JSONL."""
    por_modelo: dict = {}
    try:
        with open(transcript_path, "r", encoding="utf-8") as f:
            for linha in f:
                linha = linha.strip()
                if not linha:
                    continue
                try:
                    ev = json.loads(linha)
                except json.JSONDecodeError:
                    continue
                if ev.get("type") == "summary":
                    continue
                if ev.get("isSidechain") or ev.get("isApiErrorMessage"):
                    continue
                msg = ev.get("message") or {}
                usage = msg.get("usage") or {}
                if not usage:
                    continue
                modelo = normalizar_modelo(msg.get("model") or "unknown")
                bucket = por_modelo.setdefault(modelo, {k: 0 for k in CHAVES_TOKEN})
                for k in CHAVES_TOKEN:
                    v = usage.get(k)
                    if isinstance(v, int):
                        bucket[k] += v
    except OSError:
        pass
    return por_modelo


def main():
    try:
        entrada = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)

    cwd = entrada.get("cwd") or os.getcwd()
    session_id = entrada.get("session_id", "")

    if not session_id:
        sys.exit(0)

    t_path = achar_transcript(cwd, session_id)
    if not t_path:
        sys.exit(0)

    por_modelo = somar_tokens(t_path)
    if not por_modelo:
        sys.exit(0)

    totais = {k: 0 for k in CHAVES_TOKEN}
    total_usd = 0.0
    breakdown: dict = {}
    for modelo, tokens in por_modelo.items():
        custos = calcular_custo(tokens, modelo)
        breakdown[modelo] = {**tokens, **custos}
        for k in CHAVES_TOKEN:
            totais[k] += tokens[k]
        total_usd += custos["total_usd"]

    pasta = Path(cwd) / ".claude"
    pasta.mkdir(parents=True, exist_ok=True)
    live_file = pasta / "token-usage-live.json"

    live_data = {
        "session_id": session_id,
        "last_updated": datetime.now(timezone.utc).isoformat(),
        "by_model": breakdown,
        **totais,
        "total_usd": round(total_usd, 6),
        "billable_tokens": totais["input_tokens"] + totais["output_tokens"],
    }
    with open(live_file, "w", encoding="utf-8") as f:
        json.dump(live_data, f, indent=2)

    sys.exit(0)


if __name__ == "__main__":
    main()
