# F1.A.3 — Métrica reavaliável de seleção

**Estado:** concluído e integrado na `main`; a métrica não usa distância até B.
**Escopo:** chave de seleção do modo `ranking_mode="stable"`

> **Atualização — Fase B (2026-12-09):** a chave reavaliável ganhou dois
> componentes, antes da contagem de descobertas — marcos da missão
> concluídos e competências validadas — e o modo `"stable"` passou a ser
> o padrão oficial (decisão P0-1 da forense 12×12; detalhes e justificativa
> em `docs/forense-12x12/fase-B-pontuacao-selecao.md`). A ordem passou a
> ser: conclusão > marcos > competências > descobertas > células distintas
> > sobrevivência/mortes/caminhos/passos/novidade genética. O restante do
> contrato (sem distância até B, score bruto só para auditoria) não mudou.

## Objetivo

Impedir que a seleção evolutiva use recompensas cujo valor depende do estado global compartilhado entre gerações. O score bruto continua sendo preservado para auditoria, relatórios e compatibilidade histórica, mas não decide a seleção no modo estável.

## Contrato implementado

A chave `IndividualEvaluation.reevaluable_fitness` é calculada somente a partir da fase e das evidências do episódio do próprio indivíduo, nesta ordem:

1. conclusão da missão;
2. resultado binário de conclusão (zero para vidas não concluídas; um para vidas concluídas), sem distância, direção ou progresso até o alvo;
3. quantidade de descobertas individuais por identidade (`discovery_id`/`record_id`), independentemente de o evento ter sido classificado como `discovery.new` ou `discovery.known`;
4. células distintas visitadas;
5. sobrevivência, mortes, caminhos errados, passos e novidade genética como desempates locais.

Em `ranking_mode="stable"`, `fitness_key == reevaluable_fitness`. O campo `score` permanece com o valor bruto e `stable_score` permanece disponível como diagnóstico/auditoria, mas nenhum dos dois é usado como critério primário dessa seleção.

O modo histórico `ranking_mode="score"` não foi alterado.

## Teste

O teste adicional em `tests/test_stable_ranking.py` executa o mesmo episódio sob dois estados globais: uma geração registra `discovery.new` com recompensa `+2` e a outra registra `discovery.known` com recompensa `0`, ambas com a mesma identidade de descoberta. Ele exige score bruto diferente, contagem de descoberta igual e chave reavaliável igual.

As regressões existentes continuam verificando o formato histórico do ranking, o desempate de conclusão/sobrevivência e a reprodução elitista. A alteração do critério de cópia elitista pertence a F1.A.4 e não faz parte desta entrega.

## Evidência de execução

```text
PYTHONPATH=src python -m pytest -q \
  tests/test_stable_ranking.py \
  tests/test_evaluation_ranking.py \
  tests/test_multi_generation_progression.py
12 passed in 0.35s
```

Também foram aprovados `py_compile` nos arquivos alterados e `git diff --check`.

## Correção de conformidade

O campo de compatibilidade `progress` permanece serializado para não quebrar consumidores, mas agora representa somente o resultado binário da missão. `individual_progress()` não consulta entidades, coordenadas, distâncias ou trajetória para orientar a seleção. Assim, o ranking estável não transforma B em referência implícita de exploração.

## Limites

Esta entrega não muda reward, penalidade, política de vida, padrão histórico `score` ou quantidade de elites. Benchmarks multi-seed e a decisão de tornar `stable` padrão continuam fora deste submódulo.
