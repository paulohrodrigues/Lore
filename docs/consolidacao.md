# Consolidação com revisão local

No projeto, execute `lore consolidate` para selecionar até 12 memórias privadas vigentes. `--shared` seleciona as compartilhadas separadamente. O comando retorna títulos, IDs, revisões e quantidade de fontes distintas. Os títulos podem conter dados pessoais. A CLI não envia o lote a serviços externos.

Cada revisão nova inicia um grupo. O Lore acrescenta notas do mesmo escopo que compartilham uma tag ou têm similaridade de Jaccard de pelo menos 0,2 entre as palavras e tags. A busca considera até 1.024 caracteres por nota. Para contar evidências, percorre referências internas, inclusive substituídas, e deduplica referências externas por texto normalizado. Referências diferentes podem representar uma mesma origem. Confira a independência antes de tomar decisões.

## Propor e conferir

Prepare um JSON fora do repositório. Para recorrer ao Codex, reinstale a integração com `lore install codex` e use explicitamente `$consolidar`. Envie somente o lote e os trechos que autoriza o agente a processar. A skill orienta a produzir uma proposta sem executar a aprovação. Revise localmente as fontes e o diff. Uma proposta que apenas documenta intenção pode ter esta forma, substituindo `base` pelos dados retornados pela CLI.

```json
{
  "project": "loja",
  "operation": "noop",
  "base": {"550e8400-e29b-41d4-a716-446655440000": "revisão fornecida pela CLI"},
  "retire": [],
  "reason": "Migração planejada sem comprovação de execução"
}
```

| Operação | Efeito |
|---|---|
| noop | Registra a avaliação sem alterar as notas |
| create | Cria uma síntese com referências ao lote |
| merge | Substitui pelo menos duas notas de retire por uma síntese |
| replace | Substitui uma nota de retire com outra fonte no lote |
| dispute | Retira da busca vigente as notas de retire |

Use `title` e `text` apenas para as operações que criam uma nota. A CLI verifica referências e revisões. Cabe à pessoa revisora avaliar se as evidências sustentam o novo conteúdo. Uma afirmação não comprovada deve ser rejeitada.

```bash
lore consolidate --proposal proposta.json
lore consolidate --proposal proposta.json --reject
```

Para aprovar, use `lore consolidate --proposal proposta.json --approve "$REVIEW"`, onde REVIEW é o valor exibido na prévia. Acrescente `--shared` se o lote for compartilhado. O identificador vincula horário, projeto, fontes e proposta e vale por 24 horas. A rejeição descarta a operação sem consumir revisões. A aprovação não publica em Git.

## Recuperação

A auditoria e as revisões anteriores ficam no diretório privado do projeto, fora do repositório compartilhado. Em caso de interrupção, execute `lore consolidate --resume`. Enquanto houver operação incompleta, a leitura do acervo é bloqueada. Se uma fonte mudou, a retomada falha para evitar aplicar uma decisão obsoleta. Preserve os arquivos antes de reconciliar manualmente a alteração. A CLI reconstrói o índice textual e os snapshots vetoriais são reconciliados na consulta seguinte.
