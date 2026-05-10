---
description: Gráfico ASCII da evolução diária de custos no projeto
allowed-tools: Bash
---

Execute no terminal:

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/chart.py "$PWD" --metric=usd --days=30
```

Depois execute também, pra mostrar a visão em tokens:

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/chart.py "$PWD" --metric=tokens --days=30
```

Mostre as duas saídas para o usuário sem reformatar (são gráficos ASCII).
