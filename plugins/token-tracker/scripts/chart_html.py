#!/usr/bin/env python3
"""
Gera um HTML standalone com gráficos interativos (Chart.js via CDN) a partir
de <projeto>/.claude/token-usage-daily.json e abre no navegador.

Uso:
  python3 chart_html.py [caminho-do-projeto]
"""
import json
import os
import sys
import webbrowser
from pathlib import Path
from datetime import date, timedelta


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Token tracker — {project_name}</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
         max-width: 1100px; margin: 24px auto; padding: 0 16px; color: #222; }}
  h1 {{ font-weight: 600; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 12px; margin: 16px 0 28px; }}
  .card {{ background: #f5f5f7; border-radius: 10px; padding: 14px 16px; }}
  .card .label {{ font-size: 12px; color: #666; text-transform: uppercase; }}
  .card .value {{ font-size: 22px; font-weight: 600; margin-top: 4px; }}
  .chart-box {{ background: #fff; border: 1px solid #eaeaea; border-radius: 10px;
                padding: 16px; margin-bottom: 24px; }}
  canvas {{ max-height: 360px; }}
</style>
</head>
<body>
<h1>Token tracker</h1>
<div style="color:#666;">{project_path}</div>

<div class="cards">
  <div class="card"><div class="label">Sessões</div><div class="value">{sessions}</div></div>
  <div class="card"><div class="label">Tokens (in+out)</div><div class="value">{billable}</div></div>
  <div class="card"><div class="label">Custo total</div><div class="value">$ {total_usd}</div></div>
  <div class="card"><div class="label">Janela</div><div class="value">{dias} dias</div></div>
</div>

<div class="chart-box">
  <h3>Custo diário (USD)</h3>
  <canvas id="costChart"></canvas>
</div>

<div class="chart-box">
  <h3>Tokens por dia (input vs output)</h3>
  <canvas id="tokensChart"></canvas>
</div>

<script>
const labels = {labels};
const costData = {cost_data};
const inputData = {input_data};
const outputData = {output_data};

new Chart(document.getElementById('costChart'), {{
  type: 'line',
  data: {{
    labels,
    datasets: [{{
      label: 'USD',
      data: costData,
      borderColor: '#5856d6',
      backgroundColor: 'rgba(88,86,214,0.15)',
      tension: 0.25,
      fill: true,
    }}]
  }},
  options: {{ responsive: true, plugins: {{ legend: {{ display: false }} }} }}
}});

new Chart(document.getElementById('tokensChart'), {{
  type: 'bar',
  data: {{
    labels,
    datasets: [
      {{ label: 'Input', data: inputData, backgroundColor: '#34c759' }},
      {{ label: 'Output', data: outputData, backgroundColor: '#ff9500' }},
    ]
  }},
  options: {{
    responsive: true,
    scales: {{ x: {{ stacked: true }}, y: {{ stacked: true }} }}
  }}
}});
</script>
</body>
</html>
"""


def carregar_live(cwd):
    arq = Path(cwd) / ".claude" / "token-usage-live.json"
    if not arq.exists():
        return None
    try:
        with open(arq, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


CHAVES_TOKEN = (
    "input_tokens", "output_tokens",
    "cache_creation_input_tokens", "cache_read_input_tokens",
)


def carregar_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def agregar_sessoes(dados_total: dict) -> dict:
    """Agrega todas as sessões de token-usage.json por dia."""
    days = {}
    for sessao in dados_total.get("sessions", []):
        dia = (sessao.get("ended_at") or "")[:10]
        if not dia:
            continue
        bucket = days.setdefault(
            dia, {k: 0 for k in CHAVES_TOKEN} | {"total_usd": 0.0, "sessions_count": 0}
        )
        for k in CHAVES_TOKEN:
            bucket[k] += sessao.get(k, 0)
        bucket["total_usd"] = round(bucket["total_usd"] + sessao.get("total_usd", 0.0), 6)
        bucket["sessions_count"] += 1
    return days


def main():
    cwd = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    dias = 30
    live = carregar_live(cwd)

    # token-usage.json é a fonte autoritativa para os totais dos cards.
    # token-usage-daily.json é usado apenas para as barras do gráfico.
    dados_total = carregar_json(Path(cwd) / ".claude" / "token-usage.json")
    dados_daily = carregar_json(Path(cwd) / ".claude" / "token-usage-daily.json")

    if not dados_total and not dados_daily and not live:
        print(f"Sem dados em {cwd}/.claude/")
        sys.exit(1)

    # --- Totais dos cards (de token-usage.json) ---
    totals = dados_total.get("totals", {})
    total_usd = totals.get("total_usd", 0.0)
    total_billable = totals.get("billable_tokens", 0)
    total_sessions = dados_total.get("sessions_count", 0)
    if live:
        total_usd += live.get("total_usd", 0.0)
        total_billable += live.get("billable_tokens", 0)
        total_sessions += 1

    # --- Barras do gráfico: sessões de token-usage.json são autoritativas.
    # Dias que não aparecem nas sessões recebem fallback do daily file.
    days = agregar_sessoes(dados_total)
    for dia, info in dados_daily.get("days", {}).items():
        if dia not in days:
            days[dia] = info
    if live:
        hoje_iso = date.today().isoformat()
        base = dict(days.get(hoje_iso, {}))
        base["total_usd"] = base.get("total_usd", 0.0) + live.get("total_usd", 0.0)
        base["input_tokens"] = base.get("input_tokens", 0) + live.get("input_tokens", 0)
        base["output_tokens"] = base.get("output_tokens", 0) + live.get("output_tokens", 0)
        days[hoje_iso] = base

    hoje = date.today()
    inicio = hoje - timedelta(days=dias - 1)

    labels, costs, inputs, outputs = [], [], [], []
    for i in range(dias):
        d = (inicio + timedelta(days=i)).isoformat()
        info = days.get(d, {})
        labels.append(d[5:])  # MM-DD
        costs.append(round(info.get("total_usd", 0.0), 6))
        inputs.append(info.get("input_tokens", 0))
        outputs.append(info.get("output_tokens", 0))

    html = HTML_TEMPLATE.format(
        project_name=Path(cwd).name,
        project_path=cwd,
        sessions=total_sessions,
        billable=f"{total_billable:,}".replace(",", "."),
        total_usd=f"{total_usd:.4f}",
        dias=dias,
        labels=json.dumps(labels),
        cost_data=json.dumps(costs),
        input_data=json.dumps(inputs),
        output_data=json.dumps(outputs),
    )

    out = Path(cwd) / ".claude" / "token-usage.html"
    out.write_text(html, encoding="utf-8")
    print(f"Gráfico gerado: {out}")
    try:
        webbrowser.open(out.as_uri())
    except Exception:
        pass


if __name__ == "__main__":
    main()
