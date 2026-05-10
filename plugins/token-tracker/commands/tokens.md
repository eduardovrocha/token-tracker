---
description: Mostra totais e custos acumulados de tokens no projeto
---

Leia o arquivo `.claude/token-usage.json` no diretório do projeto atual e
apresente um resumo em português:

- Caminho do projeto e quantas sessões já foram contabilizadas
- Última atualização
- **Custo total em USD** (campo `totals.total_usd`)
- Tokens: input, output, cache_write (cache_creation_input_tokens),
  cache_read (cache_read_input_tokens), e billable (in+out)
- Tabela `by_model`: para cada modelo usado, mostre tokens e custo
- Últimas 5 sessões: id curto, modelos usados, tokens (in+out) e custo

Se o arquivo não existir, avise que ainda não há sessões registradas e
explique que os dados são gravados quando uma sessão termina (com /exit
ou /clear).
