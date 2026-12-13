# O que testar e por quê

A prioridade é colocar a fonte vigente na primeira posição e evitar sugerir evidência sem relação com a pergunta. Entre alternativas de qualidade comparável, preferir menor latência, memória e volume de download. Os experimentos usam o corpus sintético do Lore. Não medimos uma instalação completa das ferramentas abaixo.

## Projetos de referência

| Fonte inspecionada | Decisão observada | Experimento no Lore |
|---|---|---|
| [ai-memory, preparação da consulta](https://github.com/akitaonrails/ai-memory/blob/c1966f80cb8f4d8766d8dbb8e97d9a5c29c1e9e0/crates/ai-memory-store/src/fts_query.rs#L109-L149) | Para termos livres, remove palavras frequentes configuráveis e faz a união dos termos com OR. | Comparar o AND atual com OR e uma lista curta própria em português e inglês. Manter códigos com hífen no corpus e medir confusão entre identificadores. |
| [ai-memory, avaliação de recuperação](https://github.com/akitaonrails/ai-memory/blob/c1966f80cb8f4d8766d8dbb8e97d9a5c29c1e9e0/crates/ai-memory-consolidate/tests/suite/recall_eval.rs) | Testa separadamente busca textual e híbrida, inclusive sinais de entidades e grafo. | Medir busca textual, vetorial e fusão separadamente. Deixar grafo e entidades para um corpus que permita testar relações. |
| [QMD, fusão](https://github.com/tobi/qmd/blob/335195b753096a232a6a0171ec9c1e11f0d51719/src/store.ts#L6048-L6090) | Combina posições com pesos e bônus para os primeiros resultados. A [arquitetura](https://github.com/tobi/qmd#readme) também prevê expansão e reordenação. | Isolar RRF simples com pesos iguais e k=60. Sem bônus, expansão ou reordenação por outro modelo nesta medição. |

## Estudos e limites de transferência

- [BEIR, Thakur et al.](https://arxiv.org/abs/2104.08663) encontrou uma referência competitiva em BM25 e bons resultados médios de reordenação e interação tardia em conjuntos heterogêneos. Manter a referência textual e medir o ganho de um reranker quando houver vários candidatos plausíveis. Não extrapolar os números desses conjuntos para projetos de software.
- [An Analysis of Fusion Functions for Hybrid Retrieval, Bruch, Gai e Ingber](https://arxiv.org/abs/2210.11934) mostra sensibilidade da RRF aos parâmetros e bons resultados de uma combinação convexa nos conjuntos estudados. Avaliar também uma média de escores normalizados. O peso de 50% para cada sinal é uma hipótese fixa, sem ajuste no teste.
- [LongMemEval, Wu et al.](https://arxiv.org/abs/2410.10813) trata atualização de conhecimento e abstenção como capacidades distintas. [SQuAD 2.0, Rajpurkar et al.](https://aclanthology.org/P18-2124/) inclui perguntas plausíveis sem evidência suficiente. Separar falsos positivos das métricas calculadas sobre perguntas respondíveis. Uma fonte recuperada não prova que o agente respondeu corretamente.
- [Multilingual E5](https://arxiv.org/abs/2402.05672) e [M3-Embedding](https://arxiv.org/abs/2402.03216) motivam a comparação multilíngue. Aqui usamos apenas o vetor denso do BGE-M3. O resultado não mede os recursos esparsos ou multivetoriais do modelo.

## Regras para os próximos experimentos

1. Registrar a revisão do código de referência e identificar qual parte da ideia foi realmente testada.
2. Inspecionar erros por consulta, com atenção a decisões planejadas, códigos exatos, perguntas vagas e trocas de idioma.
3. Procurar exemplos difíceis com rótulos humanos antes de congelar parâmetros. Se um caso de desenvolvimento motivar uma regra, validar a regra em outros exemplos independentes.
4. Executar a recuperação no conjunto reservado somente após congelar a configuração. Separar qualidade da recuperação, qualidade da resposta e custo operacional.
