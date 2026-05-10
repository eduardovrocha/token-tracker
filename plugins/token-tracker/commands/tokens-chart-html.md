---
description: Gera e abre gráfico HTML interativo (Chart.js) com histórico de tokens
allowed-tools: Bash
---

Execute no terminal:

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/chart_html.py "$PWD"
```

O script gera `.claude/token-usage.html` no projeto e tenta abrir no navegador
padrão. Mostre ao usuário o caminho do arquivo gerado.
