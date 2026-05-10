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


def main():
    cwd = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    dias = 30
    arq = Path(cwd) / ".claude" / "token-usage-daily.json"
    if not arq.exists():
        print(f"Sem dados em {arq}")
        sys.exit(1)
    with open(arq, "r", encoding="utf-8") as f:
        dados = json.load(f)

    days = dados.get("days", {})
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

    total_usd = sum(d.get("total_usd", 0.0) for d in days.values())
    total_billable = sum(
        d.get("input_tokens", 0) + d.get("output_tokens", 0) for d in days.values()
    )
    total_sessions = sum(d.get("sessions_count", 0) for d in days.values())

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
