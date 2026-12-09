# FASE D — Testes unitários de namespace e memória (inversão T1–T3 + grupo A)

**Missão:** correção definitiva da F3.17 (bypass de adoção retroativa de namespace
no `CoreService`, `allow_legacy_namespace_adoption=True`).
**Fase:** D — inverter os testes de namespace/memória desatualizados e criar os
testes unitários do grupo A.
**Data:** 2026-12-09
**Repositório:** Kyra2214/NeuralLinkGame
**Branch de trabalho:** `fix/forense-12x12-implementacao-2026-12-09`
**Worktree:** `~/workspace/nlg-forense-fix`
**HEAD da branch antes desta fase:** `3e32b1625c9bc628ac68697256223f79760dacc0`
(commit da Fase C; base main `04fd932dcfd9976573c8bf5e314c8f8d6795e3bf`).
**Âmbito:** só testes. **Nenhum código de produção foi alterado nesta fase**
(a correção já foi feita na Fase C). O T4 pertence à Fase E e **não** foi tocado.

## 1. Linha de base (reproduzida antes de editar)

Ambiente: `~/workspace/nlg-musa-venv/bin/pytest` (pytest 9.2.0, Python 3.12.3),
`PYTHONPATH=src`, neste worktree, HEAD `3e32b162`:

```
$ pytest tests/test_world_knowledge_round.py tests/test_fase_g_validacao_integrada.py -q -k "f317 or legacy"
3 failed, 37 deselected in 3.28s
FAILED tests/test_world_knowledge_round.py::test_legacy_world_knowledge_history_requires_explicit_adoption   (T2)
FAILED tests/test_world_knowledge_round.py::test_legacy_namespace_adoption_requires_explicit_single_database_context   (T3)
FAILED tests/test_fase_g_validacao_integrada.py::test_f317_legacy_namespace_adoption_bypass_still_open_PINNED   (T1)
```

Exactamente as 3 falhas esperadas da linha de base da Fase C (a 4.ª, T4, está
em `tests/test_core_service.py` e é da Fase E). Nenhuma outra falha nos
ficheiros afectados.

## 2. Testes invertidos

### 2.1 T1 — `test_f317_legacy_namespace_adoption_bypass_still_open_PINNED` → `test_f317_legacy_namespace_adoption_is_rejected`

**Ficheiro:** `tests/test_fase_g_validacao_integrada.py:1062`.

**Antes (PINNED do bypass aberto):** abria o banco legado com histórico sem
`experiment_id` (recusa esperada), depois reabria **com o flag** (como fazia
o `CoreService`) e afirmava que o banco era re-carimbado e o histórico antigo
ficava legível como conhecimento do novo experimento; o limite (banco já
carimbado recusado) era afirmado com o flag.

**Depois (teste permanente do fecho):** a docstring do PINNED mandava inverter
as asserções COM FLAG ao fechar a F3.17 — seguida, adaptada ao facto de que o
parâmetro foi **removido** na Fase C (não existe mais flag para passar).
O teste agora afirma:

- a abertura do legado com histórico e `experiment_id="exp-novo"` é recusada
  (`ValueError`, `match="retroativamente"`);
- a recusa não carimba o banco: repetir com o mesmo id — e com outro id —
  continua a falhar como legado (`"retroativamente"`), não como
  `"outro experimento"`, o que prova que nenhum carimbo foi gravado;
- sem identidade, o histórico antigo continua legível (observação da célula
  `mapa-1 (3,4)`: `color=green`, `agente-antigo`, `ep-antigo`) — a recusa não
  destrói nem esconde os dados;
- o limite mantém-se: banco já carimbado com outro experimento é recusado
  (`match="outro experimento"`).

**Substituição registada:** o teste PINNED foi substituído por este teste
permanente (não apenas removido). O nome já não contém `PINNED` nem afirma
que o bypass está aberto. A única menção restante a `PINNED` no ficheiro é a
docstring do novo teste, como registo histórico da substituição.

### 2.2 T2 — `test_legacy_world_knowledge_history_requires_explicit_adoption` → `test_legacy_world_knowledge_history_rejects_retroactive_namespace`

**Ficheiro:** `tests/test_world_knowledge_round.py:313`.

**Antes:** afirmava que a adoção com o flag era o comportamento (reabria o
banco legado com `experiment_id="exp-a"`, lia a mensagem legada e verificava
o carimbo `("exp-a",)` persistido em `world_knowledge_metadata`).

**Depois:** afirma a rejeição — a abertura com `experiment_id="exp-a"` levanta
`ValueError` (`match="não pode receber experiment_id retroativamente"`); uma
segunda tentativa com `experiment_id="exp-b"` falha da mesma forma (nenhum
carimbo foi gravado); a leitura directa por SQLite confirma
`experiment_id` ausente em `world_knowledge_metadata` e
`collective_messages` com 1 registo; a reabertura sem identidade continua a
ler a mensagem legada (`payload == {"finding": "kept"}`).

**Justificativa:** a inversão é exactamente a do comportamento decidido na
Fase B (D-B2) e implementado na Fase C — rejeição incondicional, sem carimbo,
sem perda do histórico legível sem identidade.

### 2.3 T3 — `test_legacy_namespace_adoption_requires_explicit_single_database_context` → `test_legacy_adoption_flag_removed_and_rejection_unconditional`

**Ficheiro:** `tests/test_world_knowledge_round.py:346`.

**Antes:** testava as duas validações do parâmetro removido — o flag exige
`experiment_id` explícito (`match="experiment_id explícito"`) e a adoção
exige um único arquivo (`match="um único arquivo"`, via `chat_database_path`
distinto).

**Depois (reescrita, não eliminação):** o parâmetro deixou de existir, por
isso as validações antigas já não são testáveis. O teste afirma agora o
comportamento correcto actual, em dois pontos:

1. o construtor já não aceita o kwarg — passar
   `allow_legacy_namespace_adoption=True` levanta `TypeError` (a superfície
   de bypass deixou de existir em vez de ficar adormecida com default
   `False`; verificado na sonda da Fase C §5, item 6);
2. a rejeição é incondicional — um banco legado com histórico (observação de
   célula) é recusado com `experiment_id` novo mesmo com
   `chat_database_path` distinto (`match="retroativamente"`); a antiga guarda
   de arquivo único também desapareceu, mas a recusa não depende dela.

## 3. Testes novos do grupo A (namespace)

**Ficheiro:** `tests/test_world_knowledge_round.py` (secção "F3.17 — fecho
definitivo (fase D)", após o T3 reescrito). Bancos temporários (`tmp_path`),
nunca bancos reais; nenhuma alteração destrutiva. Helper partilhado
`_legacy_with_history` (banco legado com uma mensagem e uma observação de
célula). Importados `gc` e `hashlib` no topo do ficheiro.

| # | Teste | O que prova |
|---|---|---|
| A.1 | `test_f317_namespace_new_database_is_stamped_with_experiment` | Banco novo recebe o namespace correto: `world_knowledge_metadata.experiment_id == "exp-a"` após a abertura. |
| A.2 | `test_f317_namespace_same_experiment_database_reopens` | Banco do mesmo experimento pode ser reaberto (retomada legítima): reabre com `exp-a` e a observação anterior continua lá (`cell_observations == 1`). |
| A.3 | `test_f317_namespace_other_experiment_database_is_refused` | Banco de outro experimento é recusado: abrir o banco de `exp-a` com `exp-b` — e sem identidade — levanta `ValueError` (`"outro experimento"`). |
| A.4 | `test_f317_namespace_legacy_database_without_history_is_stamped` | Banco legado sem namespace e sem histórico segue o contrato definido (carimba): tabelas vazias não são histórico (política aditiva do módulo 00-05, preservada pelo fecho); após o carimbo, outro experimento é recusado. |
| A.5 | `test_f317_namespace_legacy_database_with_history_is_refused` | Banco legado sem namespace e com histórico é recusado (`"retroativamente"`) e fica sem carimbo (leitura directa por SQLite). |
| A.6 | `test_f317_namespace_refusal_leaves_database_bytes_unchanged` | A recusa não altera o banco original: `sha256` dos bytes do ficheiro é igual antes e depois da abertura recusada (com `gc.collect()` para finalizar as conexões da abertura recusada); não resta ficheiro `-wal`. Verificado antes por sonda em `/tmp` (`hash equal: True`). |
| A.7 | `test_f317_namespace_refusal_preserves_original_records` | O conteúdo e os registos originais permanecem íntegros após a recusa: `collective_messages == 1`, `cell_observations == 1`, `payload_json == {"finding": "kept"}`, sem carimbo — e o banco continua utilizável sem identidade, com mensagem e célula legíveis. |

Nomes com o prefixo `test_f317_namespace_`, sem ambiguidade com os testes
invertidos (§2) nem com os testes de namespace pré-existentes
(`test_world_knowledge_namespace_is_enforced_on_reopen`, que continua
inalterado — T8 da Fase B §8.4).

## 4. Resultados das execuções

Ambiente: `~/workspace/nlg-musa-venv/bin/pytest` (pytest 9.2.0, Python 3.12.3),
`PYTHONPATH=src`, neste worktree após as edições. A suíte completa **não**
foi rodada nesta fase (é a Fase H).

### 4.1 Ficheiros afectados pela Fase D

```
$ pytest tests/test_world_knowledge_round.py tests/test_musa_cross_experiment_memory.py \
         tests/test_fase_g_validacao_integrada.py -q
53 passed in 24.52s
```

Contagem: 46 testes pré-existentes nestes 3 ficheiros + 7 novos do grupo A =
53, todos verdes — T1, T2 e T3 invertidos passam; os testes da regra (T8)
continuam verdes sem alteração.

### 4.2 `tests/test_core_service.py` (controlo — T4 intocado)

```
$ pytest tests/test_core_service.py -q
1 failed, 20 passed in 13.19s
FAILED tests/test_core_service.py::CoreServiceTests::test_managed_world_knowledge_adopts_legacy_history_and_reopens_in_namespace   (T4)
```

Exactamente a falha esperada: T4 pertence à Fase E e **não** foi tocado nesta
fase (o ficheiro não aparece no `git diff` desta fase). Nenhuma outra falha.

### 4.3 Resumo

| Ficheiro(s) | Passaram | Falharam |
|---|---|---|
| `test_world_knowledge_round.py` + `test_musa_cross_experiment_memory.py` + `test_fase_g_validacao_integrada.py` | 53 (incl. 7 novos) | 0 |
| `test_core_service.py` | 20 | 1 (T4, da Fase E) |
| **Total** | **73** | **1 (T4, esperado)** |

## 5. Âmbito respeitado

- **Nenhum ficheiro de produção alterado.** `git diff --stat` desta fase:
  2 ficheiros — `tests/test_fase_g_validacao_integrada.py` e
  `tests/test_world_knowledge_round.py` (210 inserções, 45 remoções) — mais
  este relatório. Nenhuma asserção foi enfraquecida para passar: as
  inversões afirmam a rejeição, a ausência de carimbo e a integridade dos
  dados, e os testes novos afirmam o comportamento positivo (carimbo,
  reabertura, recusa) e negativo (bytes e registos intactos).
- **T4 não tocado** (`tests/test_core_service.py:211`,
  `test_managed_world_knowledge_adopts_legacy_history_and_reopens_in_namespace`).
- **Sem merge, sem alteração da main, sem reescrita de histórico.**
- `grep -rn "PINNED" tests/test_fase_g_validacao_integrada.py
  tests/test_world_knowledge_round.py` → só a docstring do novo T1 (registo
  histórico da substituição); nenhum teste se chama PINNED.
- `grep -rn "allow_legacy_namespace_adoption" <mesmos ficheiros>` → só as
  docstrings e o teste de `TypeError` do T3 (que passa o kwarg removido
  precisamente para provar que já não é aceite).

## 6. Limitações

1. **T4 continua por inverter (Fase E).** O caminho gerenciado
   (`experiments.create`/`resume` sobre banco legado) só fica coberto por
   testes invertidos quando a Fase E inverter o T4 e acrescentar T5/T6.
2. **Contaminação (T7) continua sem teste** — o fecho prova que a porta
   fechou, não que nada passou por ela antes (limite herdado da Fase B §10).
3. **Suíte completa não rodada** (Fase H): os resultados do §4 cobrem os
   ficheiros directamente afectados e o ficheiro de controlo do T4.
4. **A.6 depende do fecho limpo das conexões da abertura recusada**
   (`gc.collect()` antes do segundo hash): a abertura recusada deixa
   conexões abertas no objecto parcialmente construído, finalizadas pelo
   `weakref.finalize` registado no `__init__`; o `gc.collect()` torna o
   momento determinístico em vez de depender do refcount imediato. O
   comportamento foi verificado por sonda antes de o teste ser escrito.

## 7. Conclusão

**A Fase D está implementada.** T1, T2 e T3 invertidos/reescritos como testes
permanentes do fecho (o PINNED foi substituído, não apenas removido); 7
testes novos do grupo A cobrem a matriz de namespace da Fase B §8.2 /
Fase C §3 (banco novo, reabertura, outro experimento, legado sem histórico,
legado com histórico, bytes intactos, registos intactos); 53 testes passam
nos ficheiros afectados e a única falha restante é o T4, da Fase E.
**A Fase E pode começar.**
