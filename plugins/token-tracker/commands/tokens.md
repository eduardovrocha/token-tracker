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

Verifique também se existe `.claude/token-usage-live.json`. Se existir,
exiba uma seção adicional "Sessão em andamento" com os tokens e custo da
sessão corrente (os campos `input_tokens`, `output_tokens`, `total_usd`,
`billable_tokens` e `by_model`), indicando que esses dados serão somados
ao histórico quando a sessão terminar.

Se nenhum dos arquivos existir, avise que ainda não há sessões registradas e
explique que os dados são gravados automaticamente durante e ao final de cada
sessão.
