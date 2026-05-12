#!/usr/bin/env python3
"""
Renderiza um gráfico de barras ASCII da evolução diária de tokens/custos.

Uso:
  python3 chart.py [caminho-do-projeto] [--metric=tokens|usd] [--days=30]

Lê <projeto>/.claude/token-usage-daily.json e imprime no stdout.
"""
import json
import sys
import os
from pathlib import Path
from datetime import date, timedelta


def parse_args(argv):
    cwd = os.getcwd()
    metric = "usd"
    dias = 30
    for a in argv[1:]:
        if a.startswith("--metric="):
            metric = a.split("=", 1)[1]
        elif a.startswith("--days="):
            try:
                dias = int(a.split("=", 1)[1])
            except ValueError:
                pass
        elif not a.startswith("--"):
            cwd = a
    return cwd, metric, dias


def carregar_diario(cwd):
    arq = Path(cwd) / ".claude" / "token-usage-daily.json"
    if not arq.exists():
        return None
    with open(arq, "r", encoding="utf-8") as f:
        return json.load(f)


def carregar_live(cwd):
    arq = Path(cwd) / ".claude" / "token-usage-live.json"
    if not arq.exists():
        return None
    try:
        with open(arq, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def serie(dados, dias, metric, live=None):
    """Devolve [(date_iso, valor), ...] preenchendo dias sem uso com 0."""
    days_dict = dict(dados.get("days", {}))

    if live:
        hoje_iso = date.today().isoformat()
        base = dict(days_dict.get(hoje_iso, {}))
        base["total_usd"] = base.get("total_usd", 0.0) + live.get("total_usd", 0.0)
        base["input_tokens"] = base.get("input_tokens", 0) + live.get("input_tokens", 0)
        base["output_tokens"] = base.get("output_tokens", 0) + live.get("output_tokens", 0)
        days_dict[hoje_iso] = base

    hoje = date.today()
    inicio = hoje - timedelta(days=dias - 1)
    pontos = []
    for i in range(dias):
        d = (inicio + timedelta(days=i)).isoformat()
        info = days_dict.get(d, {})
        if metric == "usd":
            valor = info.get("total_usd", 0.0)
        else:
            valor = (info.get("input_tokens", 0) + info.get("output_tokens", 0))
        pontos.append((d, valor))
    return pontos


def render(pontos, metric, largura=40):
    if not pontos:
        return "Sem dados."
    valores = [v for _, v in pontos]
    maxv = max(valores) if any(valores) else 1.0
    linhas = []
    unit = "USD" if metric == "usd" else "tokens"
    titulo = f"Evolução diária ({unit}) — máx: "
    titulo += f"${maxv:.4f}" if metric == "usd" else f"{int(maxv):,}".replace(",", ".")
    linhas.append(titulo)
    linhas.append("-" * (largura + 22))

    for d, v in pontos:
        n_blocos = int(round((v / maxv) * largura)) if maxv else 0
        barra = "█" * n_blocos
        if metric == "usd":
            etiqueta = f"${v:>8.4f}"
        else:
            etiqueta = f"{int(v):>10,}".replace(",", ".")
        linhas.append(f"{d}  {barra:<{largura}}  {etiqueta}")
    return "\n".join(linhas)


CHAVES_TOKEN = (
    "input_tokens", "output_tokens",
    "cache_creation_input_tokens", "cache_read_input_tokens",
)


def carregar_total(cwd):
    arq = Path(cwd) / ".claude" / "token-usage.json"
    if not arq.exists():
        return None
    try:
        with open(arq, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def recuperar_dias_ausentes(dados_total: dict, days_dict: dict) -> dict:
    """Preenche dias completamente ausentes no daily usando o histórico de sessões."""
    dias_originais = set(days_dict.keys())
    for sessao in (dados_total or {}).get("sessions", []):
        dia = (sessao.get("ended_at") or "")[:10]
        if not dia or dia in dias_originais:
            continue
        bucket = days_dict.setdefault(
            dia, {k: 0 for k in CHAVES_TOKEN} | {"total_usd": 0.0, "sessions_count": 0}
        )
        for k in CHAVES_TOKEN:
            bucket[k] += sessao.get(k, 0)
        bucket["total_usd"] = round(bucket["total_usd"] + sessao.get("total_usd", 0.0), 6)
        bucket["sessions_count"] += 1
    return days_dict


def resumo(dados_total, dados_diario, live=None):
    """Usa token-usage.json como fonte autoritativa para os totais."""
    if dados_total:
        t = dados_total.get("totals", {})
        total_usd = t.get("total_usd", 0.0)
        total_tokens = t.get("billable_tokens", 0)
        total_sessions = dados_total.get("sessions_count", 0)
    else:
        days = dados_diario.get("days", {})
        total_usd = sum(d.get("total_usd", 0.0) for d in days.values())
        total_tokens = sum(
            d.get("input_tokens", 0) + d.get("output_tokens", 0) for d in days.values()
        )
        total_sessions = sum(d.get("sessions_count", 0) for d in days.values())
    if live:
        total_usd += live.get("total_usd", 0.0)
        total_tokens += live.get("billable_tokens", 0)
        total_sessions += 1
    if not total_sessions:
        return ""
    return (
        f"\nResumo geral: {total_sessions} sessões | "
        f"{total_tokens:,} tokens (in+out) | $ {total_usd:.4f}"
    ).replace(",", ".")


def main():
    cwd, metric, dias = parse_args(sys.argv)
    dados = carregar_diario(cwd)
    dados_total = carregar_total(cwd)
    live = carregar_live(cwd)
    if dados is None and live is None and dados_total is None:
        print(f"Sem histórico em {cwd}/.claude/token-usage-daily.json")
        print("Encerre uma sessão do Claude Code primeiro para popular os dados.")
        return
    if dados is None:
        dados = {"days": {}}
    # Recupera dias ausentes no diário a partir do histórico de sessões
    dados["days"] = recuperar_dias_ausentes(dados_total, dados.get("days", {}))
    pontos = serie(dados, dias, metric, live)
    print(render(pontos, metric))
    if live:
        sid = live.get("session_id", "")[:8]
        print(f"\n* sessão em andamento incluída ({sid}…)")
    print(resumo(dados_total, dados, live))


if __name__ == "__main__":
    main()
