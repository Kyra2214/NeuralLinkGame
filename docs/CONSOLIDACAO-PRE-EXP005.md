# Consolidação da arquitetura antes do EXP-005: relatório de implementação

**Status (CP-032, 2026-11-30):** todos os pacotes (1 a 8) estão escritos em código. **Nenhum teste da consolidação foi executado após o CP-029**, e os testes de integração (CP-030/031) nunca foram executados. A validação real fica para a etapa final. O EXP-005 não foi iniciado e só será liberado pelo usuário.

Este documento fecha o pacote 9 do plano (`PLANO-CONSOLIDACAO-PRE-EXP005.md`). Experimentos existem só em documentos: nada de EXP-xxx entra em `src/`, `tests/`, `scripts/` ou `android/` (`scripts/check_code_docs_separation.py`).

## 1. Decisões × implementação

| Decisão | Resultado | Onde | Checkpoint | Testes |
|---|---|---|---|---|
| D1 publicação separada de recebimento | `collective_publish_enabled` e `collective_receive_mode` (`off`/`continuous`/`batch`); atalho antigo mantido | `engine/episode.py` | CP-023 | `test_collective_flags.py` |
| D2 depósito durável | `CollectiveExperienceDeposit`, arquivamento idempotente com cursor | `memory/experience_deposit.py` | CP-024 | `test_experience_deposit.py` |
| D3 ciclo arquivar → processar → limpar; linha de base no nascimento | `_archive_collective_chat`, `_lineage_sender_ids`, `collective_baseline` | `examples/run_a_to_b_population.py` | CP-024 | `test_experience_deposit.py`, integração 2 |
| D4 overlay somente leitura | `SemanticMemory.add_collective_overlay`, `load_collective_baseline` | `memory/semantic_memory.py` | CP-025 | `test_collective_overlay.py` |
| D5 filtro de publicação | só recompensa ≠ 0 ou consequência relevante; `discovery.known` e penalidades antigas excluídas no regime contextual | `engine/episode.py` | CP-023 | `test_collective_flags.py` |
| D6 sensor de mapa individual | 20 entradas, sem SQL por passo | `engine/individual_map.py` | CP-021 | `test_individual_map.py`, integração 6 |
| D7 decisão enriquecida sobre ofertas | 5 entradas extras, escolha sobre a oferta em vista | `engine/episode.py` | CP-022 | `test_individual_map.py`, integração 5 |
| D8 planejamento integrado | saída `plan_mode`, janela de 10 passos, replanejamento livre | `engine/individual_planning.py` | CP-028 | `test_individual_planning.py`, integração 7 |
| D9 repetição improdutiva comprovada | módulo puro ligado ao runner; penalidade −1 | `evolution/repetition.py`, `evolution/planning.py` | CP-015, CP-028 | `test_repetition.py`, `test_contextual_planning.py`, integração 8 |
| D10 `penalty_regime` | `legacy` (padrão) e `contextual` | `engine/episode.py`, executor | CP-018 | `test_penalty_regime.py`, integração 8 |
| D11 identidade do experimento | descartada; executor só aceita `--experiment-id` genérico | executor | CP-019/020 | `test_code_docs_separation.py` |

Observabilidade (pacote 7, CP-029): `EpisodeRunner.individual_diagnostics()` e origem das células conhecidas, sem tocar no mapa global (`test_individual_diagnostics.py`).

## 2. Matriz de integração (seção 4 do plano)

Arquivo: `tests/test_integration_consolidation.py` (14 testes, escritos, não executados).

| # | Verifica | Teste |
|---|---|---|
| 1 | Publicação no 2+X com recebimento em lote | `test_life_in_2plusx_publishes_evidence_and_receives_in_batch` |
| 2 | Experiência de morto chega a recém-nascido sem pai | `test_newborn_without_parent_sees_experience_of_a_dead_life` |
| 3 | Ofertas espaciais fora do depósito e do mapa do recém-nascido | `test_spatial_offers_do_not_enter_the_deposit_or_the_newborn_map` |
| 4 | Herança avô → pai → filho | `test_child_knows_cells_of_the_whole_lineage` |
| 5 | Aceitar entra no mapa; ignorar o preserva | `test_accept_enters_the_map_and_ignore_leaves_it_intact` |
| 6 | Cérebro segue o mapa individual, não o global | `test_brain_inputs_and_output_follow_the_individual_map_not_the_global_one` |
| 7 | Planos a cada 10 passos; replanejar é livre | `test_real_life_declares_plans_every_ten_steps_and_replanning_is_free` |
| 8 | −1 só após 10 repetições; não pune exploração, retorno nem região só nova para o indivíduo | `test_contextual_penalty_*` (2 testes) |
| 9 | Posição de B não altera nenhuma entrada | `test_hidden_goal_position_never_reaches_the_neural_inputs` |
| 10 | +2 só na primeira descoberta global | `test_new_discovery_scores_only_for_the_first_individual_globally` |
| + | Smoke: 3 indivíduos, 100 rodadas | `test_runner_smoke_with_three_individuals_and_hundred_rounds` |

## 3. Riscos e limitações registrados

- A contagem coletiva só de eventos relevantes não é igual à estimativa de `semantic-context` (conta todos os passos): há viés a considerar na análise.
- Mudar o número de entradas/saídas da rede quebra compatibilidade com cérebros de experimentos anteriores; o EXP-005 começa do zero.
- Custo por passo do sensor de mapa e do depósito não foi medido (exige execução).
- Os testes de integração assumem comportamentos lidos no código (por exemplo, `plans_declared >= 3` em 30 passos e retorno por caminho conhecido sem penalidade); só a execução confirma.
- `git fetch` contra a `main` remota não foi feito (sem acesso ao GitHub neste ambiente). O repositório local está na branch `feature/consolidacao-pre-exp005`.
- O commit `6066cd0` (CP-030) agrupou 86 arquivos pendentes de CP-026 a CP-029 além dos testes novos.

## 4. Pendências para a validação final

1. Executar a suíte completa (`PYTHONPATH=src pytest`) e registrar o resultado real; a falha anterior conhecida é `test_contextual_planning::test_replanning_is_allowed_mid_window_and_does_not_itself_penalize`.
2. Corrigir falhas dos 14 testes de integração e repetir os afetados.
3. Medir o custo por passo (sensor de mapa e depósito) com um smoke curto.
4. Comparar com a `main` remota (`git fetch`) e conferir divergências.
5. Auditoria final; só depois o usuário libera o EXP-005.


## Adendo de validação — 2026-12-03

O registro original dizia que os 14 testes de integração estavam escritos, mas ainda não executados. Essa afirmação foi superada: o CI #270 executou a suíte Python completa e concluiu com 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)). Isso não substitui auditoria manual das oito seções nem validação em aparelho.
