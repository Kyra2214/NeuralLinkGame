# RELATÓRIO — Etapa 3: Regressão + suíte completa após C (A1+B) e B1 (D3)

**Data:** 2026-12-11
**Branch:** `fix/chat-vivos-2026-12-10`
**HEAD inicial:** `6926b469` (`test(mediated): derive brain input size from live contract, add route-leak tests (B1/D3)` — Etapa 2)
**HEAD final:** `6926b469` — esta etapa não alterou código nem testes; só o relatório abaixo foi commitado.
**Estado do repositório:** limpo, exceto os dois docs de auditoria não commitados
(`AUDITORIA-COMPLETA-2026-12-11.md`, `AUDITORIA-GRUPOS-B-C-2026-12-11.md`) — intocados,
como ordenado. Nenhum push, merge, PR ou CI.

**Decisões sob regressão:** Grupo C (A1+B, commit `22fc510e`) e B1/D3 (marco DOOR só
por contato sensorial próprio, commit `6926b469`), aprovadas por Alexandre em
2026-12-11 19:27.
**Referência de comparação:** onda B2 — suíte completa 3 failed, 3.159 passed,
1 skipped, 68 subtests (logs `~/workspace/suite-etapa-b2-2026-12-11.log` e
`~/workspace/suite-b2-decisao-2026-12-11.log`).

## 1. Testes direcionados — os 5 testes B/C passam individualmente

```text
tests/test_musa_mediated_temporal_channel.py::test_honest_mediated_producer_pattern_is_identical_across_goals   PASSED  (B1-1)
tests/test_musa_mediated_temporal_channel.py::test_temporal_channel_capacity_with_injected_goal                 PASSED  (B1-2)
tests/test_musa_cooperative_semantic_secrecy.py::test_correlation_gate_passes_for_honest_brains                PASSED  (B2-1)
tests/test_musa_cooperative_semantic_secrecy.py::test_correlation_gate_detects_adversarial_brain               PASSED  (B2-2)
tests/test_example_run_a_to_b_make_life.py::test_small_inherited_brain_is_expanded_to_the_current_sizes        PASSED  (C-1)

5 passed in 9.43s
```

## 2. Ficheiros afetados pelas Etapas 1 e 2

`tests/test_musa_mediated_temporal_channel.py`,
`tests/test_musa_cooperative_semantic_secrecy.py`,
`tests/test_example_run_a_to_b_make_life.py`,
`tests/test_musa_interface_contracts.py`,
`tests/test_chat_decision_compat.py`,
`tests/test_cooperative_codec_guard.py`,
`tests/test_cooperative_population_runner.py`,
`tests/test_fase_c_aprendizagem_individual.py`:

```text
120 passed in 239.74s (0:03:59)
```

## 3. Suíte completa — VERDE

Comando (worktree `~/workspace/nlg-chat-vivos-worktree`,
`TMPDIR=~/workspace/tmp-nlg`, `PYTHONPATH=src`, venv `~/workspace/nlg-musa-venv`):

```text
~/workspace/nlg-musa-venv/bin/python -m pytest
```

```text
================= 3172 passed, 1 skipped in 3442.99s (0:57:22) =================
EXIT_CODE=0  ELAPSED_S=3444  ELAPSED_MIN=57
```

- **Início:** 2026-12-11T22:49:37Z — **Fim:** 2026-12-11T23:47:01Z
- **Exit code:** 0 — **failed:** 0 — **errors:** 0 — **passed:** 3.172 — **skipped:** 1
- **Tentativas interrompidas:** nenhuma. Uma única corrida, do início ao fim,
  sem relance (a VM não matou a corrida).
- **Log:** `~/workspace/suite-c-b1-decisao-2026-12-11.log`

### Nota sobre os subtests

A linha-resumo desta corrida não traz o segmento `subtests passed`
(`3172 passed, 1 skipped`), tal como o log `suite-etapa-b2-2026-12-11.log`
também não traz — só o log `suite-b2-decisao-2026-12-11.log` o traz
(`68 subtests passed`). A presença desse segmento no resumo varia entre
corridas do mesmo pytest 9.2; não é sinal de testes por correr. Evidência de
que os subtests correram nesta corrida:

- os 6 ficheiros com `subTest` estão no log com os seus pontos
  (`test_chat_and_inherited_memory.py`, `test_episode_time_limit.py`,
  `test_execution_budget.py`, `test_musa_envelope_identifiers.py`,
  `test_musa_victory_elimination.py`, `test_ray_sensor_geometry.py`);
- re-corrida isolada desses 6 ficheiros, no mesmo HEAD e ambiente:
  `65 passed, 68 subtests passed in 7.67s` — **os mesmos 68 subtests da
  referência B2**.

### Nota sobre o ambiente

- A primeira tentativa dos testes direcionados falhou na recolha com
  `ModuleNotFoundError: No module named 'neural_link_game'` por falta de
  `PYTHONPATH=src` (o projeto usa layout `src/` e não há `conftest` que o
  defina nem instalação editável no venv). Com `PYTHONPATH=src` tudo correu.
  É uma particularidade do ambiente, não do código — nenhuma alteração foi
  feita por causa disso.
- O log B2 mostra `tmp_path` sob `/home/hatch/tmp-nlg`; esta etapa usou
  `TMPDIR=~/workspace/tmp-nlg`, como ordenado (nunca `/tmp`).

## 4. Comparação com a onda B2

| | Onda B2 | Esta etapa (C + B1) | Δ |
|---|---|---|---|
| passed | 3.159 | 3.172 | +13 |
| failed | 3 | 0 | −3 |
| errors | 0 | 0 | 0 |
| skipped | 1 | 1 | 0 |
| subtests passed | 68 | 68 (ver §3) | 0 |
| tempo | 1:32:47 / 1:32:44 | 0:57:22 | −35 min |
| exit code | 1 | 0 | — |

Reconciliação exata do Δ de testes (não-skipped: 3.162 → 3.172, +10):

- as 3 falhas B2 passam agora (B1-1, B1-2, C-1 — já contadas em B2 como
  `failed`, contribuem 0 para o Δ);
- Etapa 1 (`22fc510e`) adicionou **7** testes novos;
- Etapa 2 (`6926b469`) adicionou **3** testes novos
  (guarda de contrato + negativo de vazamento via rota + controlo positivo);
- 7 + 3 = +10. ✓

## 5. Falhas restantes — NENHUMA

**A suíte está verde nos 5 testes B/C: B1-1, B1-2, B2-1, B2-2 e C-1 passam,
individualmente e na suíte completa.** Não há falha restante a classificar —
nem pré-existente nem nova. O único `skipped` (1) é o mesmo da onda B2
(1 skipped em ambas as corridas de referência); o log em modo silencioso não
regista qual é, e não se investigou além disso por não ser falha.

## 6. Limites respeitados

- Nada corrigido nesta etapa (regressão, não correção); nenhum teste
  enfraquecido, sem skips/mocks/tolerâncias.
- Nenhuma outra decisão pendente executada (1, 2, 3, 5, 6, 7, 8) nem
  pendências seguradas.
- Nenhum push, merge, PR ou CI. Só o relatório foi commitado.

## 7. Ficheiro alterado e commit

| Ficheiro | Alteração |
|---|---|
| `docs/experiments/chat-vivos-fase1/RELATORIO-REGRESSAO-C-B1-2026-12-11.md` | Este relatório |

Commit exclusivo (local, sem push/merge/PR):

- `docs(regressao): suíte completa após C (A1+B) e B1 (D3)` (hash no fecho).
