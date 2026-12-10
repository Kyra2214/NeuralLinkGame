# F1.A.1 — Contrato de fitness estável

**Estado:** concluído e integrado na `main` (`ae49119`).
**Escopo:** estacionariedade da chave de seleção entre gerações

> **Atualização — Fase B (2026-12-09):** o modo `"stable"` passou a ser o
> padrão oficial de seleção (`PopulationEvaluator` e `EvolutionCoordinator`;
> decisão P0-1 da forense 12×12 — ver
> `docs/forense-12x12/fase-B-pontuacao-selecao.md`). O modo `"score"`
> continua existindo como legado histórico, sem alteração de comportamento.

## Objetivo

Garantir que o mesmo genoma, na mesma fase, com a mesma seed e a mesma trajetória individual mantenha a mesma chave de seleção quando somente o estado global muda entre gerações. O score bruto pode variar, porque recompensas de descoberta e pressão de exploração dependem do conhecimento global; essa variação não deve, por si só, mudar o fitness estável.

## Contrato implementado

`PopulationEvaluator(ranking_mode="stable")` usa:

1. `stable_score`: soma os eventos do próprio indivíduo, excluindo somente `discovery.new` e `exploration.pressure`, que são dependentes do estado global compartilhado;
2. `distinct_cells`: quantidade de células distintas da trajetória individual;
3. as métricas de conclusão, sobrevivência, mortes, caminhos errados, passos e novidade genética como desempates já existentes.

O score bruto permanece disponível em `IndividualEvaluation.score` e não é apagado nem reescrito. O modo histórico `ranking_mode="score"` permanece como padrão e continua usando a chave anterior.

## Cobertura

O teste `tests/test_stable_ranking.py` verifica:

- exclusão dos dois eventos não estacionários;
- contagem de células individuais;
- mesmo genoma/fase/seed/trajetória em gerações diferentes, com score bruto diferente e `fitness_key` estável igual;
- ordenação estável por score reavaliável e células distintas;
- compatibilidade do formato da chave histórica;
- rejeição de modos de ranking inválidos.

A regressão `tests/test_multi_generation_progression.py` também foi executada para confirmar que a reprodução elitista existente continua preservando o melhor genoma sem mutação. Essa execução é somente uma verificação de não-regressão; a alteração de elitismo baseada em nova métrica pertence a F1.A.4 e não faz parte desta entrega.

## Evidência de execução

Executado em 2026-12-05 no clone local:

```text
PYTHONPATH=src python -m pytest -q tests/test_stable_ranking.py
7 passed in 0.20s

PYTHONPATH=src python -m pytest -q tests/test_multi_generation_progression.py
2 passed in 0.28s
```

A tentativa sem `PYTHONPATH=src` falhou na coleta por `ModuleNotFoundError`; não foi uma falha de teste. O layout `src/` é declarado no `pyproject.toml`, portanto a forma acima é a execução correta sem instalação do pacote.

## Limites desta entrega

Esta entrega não implementa a métrica reavaliável final de seleção de F1.A.3, não altera o elitismo de F1.A.4, não altera penalidades e não executa benchmark multi-seed. Esses itens permanecem separados conforme o roadmap canônico em `docs/PROJECT.md`.
