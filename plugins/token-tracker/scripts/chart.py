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


def serie(dados, dias, metric):
    """Devolve [(date_iso, valor), ...] preenchendo dias sem uso com 0."""
    days_dict = dados.get("days", {})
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


def resumo(dados):
    days = dados.get("days", {})
    if not days:
        return ""
    total_usd = sum(d.get("total_usd", 0.0) for d in days.values())
    total_tokens = sum(
        d.get("input_tokens", 0) + d.get("output_tokens", 0)
        for d in days.values()
    )
    total_sessions = sum(d.get("sessions_count", 0) for d in days.values())
    return (
        f"\nResumo geral: {total_sessions} sessões | "
        f"{total_tokens:,} tokens (in+out) | $ {total_usd:.4f}"
    ).replace(",", ".")


def main():
    cwd, metric, dias = parse_args(sys.argv)
    dados = carregar_diario(cwd)
    if dados is None:
        print(f"Sem histórico em {cwd}/.claude/token-usage-daily.json")
        print("Encerre uma sessão do Claude Code primeiro para popular os dados.")
        return
    pontos = serie(dados, dias, metric)
    print(render(pontos, metric))
    print(resumo(dados))


if __name__ == "__main__":
    main()
