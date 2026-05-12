#!/usr/bin/env python3
"""
SessionEnd hook do plugin token-tracker.

Lê o transcript JSONL da sessão que acabou, soma tokens por modelo, calcula
o custo em USD usando a tabela em scripts/pricing.py, e atualiza dois
arquivos no diretório do projeto:

    <projeto>/.claude/token-usage.json        -> totais acumulados
    <projeto>/.claude/token-usage-daily.json  -> histórico por dia (gráficos)
"""
import json
import sys
import os
from pathlib import Path
from datetime import datetime, timezone

# Garante import de pricing.py mesmo com cwd variando.
# CLAUDE_PLUGIN_ROOT é injetado pelo Claude Code quando o hook vem de um plugin.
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


def somar_por_modelo(transcript_path: str) -> dict:
    """Devolve {modelo: {input_tokens, output_tokens, cache_*}}."""
    por_modelo: dict = {}
    if not transcript_path or not os.path.exists(transcript_path):
        return por_modelo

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
            if ev.get("isSidechain"):
                continue
            if ev.get("isApiErrorMessage"):
                continue

            msg = ev.get("message") or {}
            usage = msg.get("usage") or {}
            if not usage:
                continue

            modelo = normalizar_modelo(msg.get("model") or "unknown")
            bucket = por_modelo.setdefault(
                modelo, {k: 0 for k in CHAVES_TOKEN}
            )
            for k in CHAVES_TOKEN:
                v = usage.get(k)
                if isinstance(v, int):
                    bucket[k] += v

    return por_modelo


def base_acumulado(project_path: str) -> dict:
    return {
        "project_path": project_path,
        "totals": {k: 0 for k in CHAVES_TOKEN}
        | {"billable_tokens": 0, "context_tokens": 0, "total_usd": 0.0},
        "by_model": {},
        "sessions_count": 0,
        "last_updated": None,
        "sessions": [],
    }


def base_diario(project_path: str) -> dict:
    return {"project_path": project_path, "days": {}}


def carregar(caminho: Path, fallback_factory):
    if caminho.exists():
        try:
            with open(caminho, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return fallback_factory()


def salvar(caminho: Path, dados: dict):
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, indent=2, ensure_ascii=False)


def main():
    try:
        entrada = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)

    cwd = entrada.get("cwd") or os.getcwd()
    transcript_path = entrada.get("transcript_path", "")
    session_id = entrada.get("session_id", "unknown")
    reason = entrada.get("reason", "unknown")

    por_modelo = somar_por_modelo(transcript_path)
    if not por_modelo:
        sys.exit(0)

    totais_sessao = {k: 0 for k in CHAVES_TOKEN}
    custos_sessao = {
        "input_usd": 0.0, "output_usd": 0.0,
        "cache_write_usd": 0.0, "cache_read_usd": 0.0, "total_usd": 0.0,
    }
    breakdown_sessao: dict = {}
    for modelo, tokens in por_modelo.items():
        custos = calcular_custo(tokens, modelo)
        breakdown_sessao[modelo] = {**tokens, **custos}
        for k in CHAVES_TOKEN:
            totais_sessao[k] += tokens[k]
        for k in custos_sessao:
            custos_sessao[k] = round(custos_sessao[k] + custos[k], 6)

    pasta = Path(cwd) / ".claude"
    pasta.mkdir(parents=True, exist_ok=True)
    arq_total = pasta / "token-usage.json"
    arq_diario = pasta / "token-usage-daily.json"

    # Acumulado total
    dados = carregar(arq_total, lambda: base_acumulado(cwd))
    t = dados["totals"]
    for k in CHAVES_TOKEN:
        t[k] = t.get(k, 0) + totais_sessao[k]
    t["billable_tokens"] = t["input_tokens"] + t["output_tokens"]
    t["context_tokens"] = sum(t[k] for k in CHAVES_TOKEN)
    t["total_usd"] = round(t.get("total_usd", 0.0) + custos_sessao["total_usd"], 6)

    bym = dados.setdefault("by_model", {})
    for modelo, info in breakdown_sessao.items():
        b = bym.setdefault(
            modelo, {k: 0 for k in CHAVES_TOKEN} | {"total_usd": 0.0}
        )
        for k in CHAVES_TOKEN:
            b[k] += info[k]
        b["total_usd"] = round(b["total_usd"] + info["total_usd"], 6)

    agora = datetime.now(timezone.utc).astimezone()
    dados["sessions_count"] = dados.get("sessions_count", 0) + 1
    dados["last_updated"] = agora.isoformat()
    dados["sessions"].append({
        "session_id": session_id,
        "ended_at": agora.isoformat(),
        "reason": reason,
        "by_model": breakdown_sessao,
        **totais_sessao,
        **custos_sessao,
    })
    if len(dados["sessions"]) > 100:
        dados["sessions"] = dados["sessions"][-100:]
    salvar(arq_total, dados)

    # Histórico diário
    diario = carregar(arq_diario, lambda: base_diario(cwd))
    hoje = agora.date().isoformat()
    d = diario["days"].setdefault(
        hoje,
        {k: 0 for k in CHAVES_TOKEN} | {"total_usd": 0.0, "sessions_count": 0},
    )
    for k in CHAVES_TOKEN:
        d[k] += totais_sessao[k]
    d["total_usd"] = round(d["total_usd"] + custos_sessao["total_usd"], 6)
    d["sessions_count"] += 1

    # Reparo automático: dias completamente ausentes no diário são reconstruídos
    # a partir do histórico de sessões. Dias que já têm dados não são tocados
    # para evitar dupla contagem.
    dias_presentes = set(diario["days"].keys())
    for sessao in dados.get("sessions", []):
        sid = sessao.get("session_id", "")
        if not sid or sid == session_id:
            continue
        dia = (sessao.get("ended_at") or "")[:10]
        if not dia or dia in dias_presentes:
            continue
        bucket = diario["days"].setdefault(
            dia, {k: 0 for k in CHAVES_TOKEN} | {"total_usd": 0.0, "sessions_count": 0}
        )
        for k in CHAVES_TOKEN:
            bucket[k] += sessao.get(k, 0)
        bucket["total_usd"] = round(bucket["total_usd"] + sessao.get("total_usd", 0.0), 6)
        bucket["sessions_count"] += 1
        dias_presentes.add(dia)  # impede que outras sessões do mesmo dia sejam adicionadas em loop

    salvar(arq_diario, diario)

    # Remove o snapshot live — a sessão terminou e os dados já foram integrados.
    live_file = pasta / "token-usage-live.json"
    if live_file.exists():
        live_file.unlink()

    sys.exit(0)


if __name__ == "__main__":
    main()
