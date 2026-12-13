# P00 — Decisões de reuso

Inspeção estática de dois repositórios em revisões fixas. Nenhuma suíte externa foi executada. Ambos usam MIT nessas revisões. Não incorporamos código nem fixtures. Em caso de cópia futura, preservar avisos de licença e autoria e verificar dependências e modelos separadamente.

## Captura e consolidação

[ai-memory — c1966f8](https://github.com/akitaonrails/ai-memory/tree/c1966f80cb8f4d8766d8dbb8e97d9a5c29c1e9e0) · [licença](https://github.com/akitaonrails/ai-memory/blob/c1966f80cb8f4d8766d8dbb8e97d9a5c29c1e9e0/LICENSE)

- F02 deve adaptar a fronteira tipada de `crates/ai-memory-core/src/sanitize.rs`. Centralizar a validação antes de persistir. Testar registros sintéticos em português com Unicode e segredos fictícios, inclusive nos limites de tamanho, inspirado em `observation_boundary_caps_after_sanitizing_without_splitting_utf8`. Manter captura explícita.
- E01 deve adaptar a distinção entre candidato e conflito de `crates/ai-memory-consolidate/src/lint.rs`. O teste `tests/suite/contradiction_lint.rs` dessa crate injeta vetores controlados e verifica que as páginas originais permanecem intactas. Essa heurística usa embeddings e pode ficar inativa sem eles. Testar separadamente ausência de vetor, duplicata e mudança temporal. A revisão de E02 decide se há substituição.

## Busca

[QMD — 335195b](https://github.com/tobi/qmd/tree/335195b753096a232a6a0171ec9c1e11f0d51719) · [licença](https://github.com/tobi/qmd/blob/335195b753096a232a6a0171ec9c1e11f0d51719/LICENSE)

- M03 deve implementar RRF em Python com IDs estáveis. Em `src/store.ts`, reciprocalRankFusion acumula contribuições por arquivo. O teste de pesos híbridos em `test/store.test.ts` distingue evidência original de expansão. Começar com pesos iguais e sem expansão. Verificar que trocar a ordem das listas preserva os escores e que vários trechos da mesma memória não ocupam todo o contexto.

## Decisão sobre integração

Usar diretamente Git e SQLite conforme o plano. Manter as ferramentas externas como referências de comparação. Integrar os dois runtimes à distribuição antes de medir o ganho aumentaria o trabalho de instalação e ainda exigiria validar os contratos de revisão, isolamento e histórico do Lore.

P03 deve incluir identificadores exatos, paráfrases PT/EN, ausência de resposta e uma decisão planejada seguida de mudança comprovada. P04 deve comparar FTS5 e vetores no conjunto de ajuste, registrando acertos exclusivos, falsos positivos, latência e RAM. M03 mede a fusão no conjunto reservado. Se uma ferramenta externa atender aos mesmos critérios com menor custo de manutenção, reavaliar o adaptador antes da distribuição.
