# Onda 2 (continuação) — Correção C-B6 + C-B7 + C-B8 + C-B9 + C-B10 e investigação da regressão C-B3

**Branch:** `fix/chat-vivos-2026-12-10` · **Data:** 2026-12-11 · **Commits:**
`8b192b40` (regressão), `88653b9b` (testes), `4edcf4f7` (correção),
este documento.
**Escopo:** comunicação, moderados/leves. Sem push, sem merge, sem PR.
O experimento parado e `~/workspace/experimento-12x12-fase2-2026-12-10/`
não foram tocados. `REGRAS_DO_PROJETO.md` NÃO foi alterado: nenhuma
decisão nova de Alexandre nesta onda — as mudanças são de
implementação, documentadas aqui e nos comentários do código.

## 0. Investigação da regressão — `test_semantic_chat_requires_receiver_acceptance`

**Veredicto: a onda C-B3 INTRODUZIU a regressão — a atribuição da onda
D1+D2 estava certa.** O teste afirmava que `observe()` deixava
`_interpreted_collective_knowledge == []` até um aceite explícito.

Bissecção (com o código isolado por `PYTHONPATH` — ver armadilha abaixo):

| Commit | Resultado |
|---|---|
| `b8936f1d` (nascimento do teste, 2026-12-06) | PASSA |
| `0cd5156d` (pai da onda C-B3) | PASSA |
| `f53dac9f` (fix C-B3/C-B5/C-B4) | **FALHA** na asserção da linha 53 |

**Causa exata:** a correção C-B3 passou a chamar
`accept_collective_interaction_message` dentro de
`_ingest_collective_messages`; o efeito
(`_apply_collective_interaction_effect`) adiciona o id a
`_accepted_collective_semantic_message_ids` e interpreta na hora —
logo `observe()` já deixa a mensagem interpretada. É o desenho
deliberado da C-B3 ("receber é aceitar COMO INFORMAÇÃO, nunca
comando"), não um efeito colateral a reverter: reverter reintroduziria
a C-B3 grave (interaction-result sem efeito). **Correção (commit
`8b192b40`):** o teste passa a afirmar o contrato atualizado —
recepção interpreta; aceite explícito posterior continua válido e
idempotente (evidência 1). O teste irmão
`test_episode_ingestion_interprets_message_before_next_brain_decision`
(`test_semantic_knowledge.py`) já afirmava o comportamento novo.

**Armadilha do bisect (registar para as próximas ondas):** o venv
`/tmp/nlg-venv` tem install **editável** apontando para
`~/workspace/nlg-chat-vivos-worktree/src` — correr pytest dentro de
um worktree de bisect **importa o HEAD do worktree principal** e o
bisect mente (a primeira tentativa "provou" pré-existência em
`b8936f1d`, falsa). O bisect só é válido com
`PYTHONPATH=<worktree-bissect>/src` à frente. Worktree de bisect
removido após o uso.

## 1. O que foi corrigido (causa-raiz confirmada no código, antes)

| Bug | Causa-raiz confirmada | Correção |
|---|---|---|
| C-B6 | `_queue_collective_publication` descartava o mais antigo por teto (só `overflow_dropped`); `_resolve` tirava 1 FIFO por `decide()`; `reset()` zerava a fila sem contar. | Descarte por teto leva o mais antigo da família de **menor** prioridade (`_collective_publication_priority`: transition-evidence 0, interaction-result 1, experience-note 2, resto 3); o voto neural despacha a transition-evidence primeiro; descarte contabilizado por família em overflow/expiração/reset (`collective_publication_discards_by_type`, acumulado entre resets; métricas por episódio intactas); relatório expõe `discarded_by_type` + `reset_discarded`. |
| C-B7 | `inactivity-warning` (`step()`) e `experience-note` (`report_discovery`) publicavam com `world_knowledge_memory is not None`, ignorando `collective_publish_enabled`. | Ambos passam pelo portão. O voto neural continua a aplicar-se pelo ramo da fila do experience-note quando a decisão neural está ligada; o inactivity-warning não tem fila (é aviso de penalidade) — o portão é o fix; o envio manual (`send_collective_chat`) NÃO foi fechado: é acção explícita, não publicação automática. |
| C-B8(i) | `_observe` e `decide` só ingerem em `continuous`; o ramo `batch` dentro de `_ingest` (o overlay) já tinha sido removido pela C-B4 — `batch` nunca ingeria em vida. A docstring já dizia "só no fechamento do ciclo", sem nenhum ponto de ingestão. | `batch` ingere no fechamento do ciclo: fim de `step()`, 1× por tick (`_chat_ingested_tick`), para a **próxima** decisão. Não é consulta nova por tick: em `batch`, observe/decide NÃO ingerem — a ingestão só muda de ponto no ciclo. |
| C-B8(ii) | `inactivity-warning` ingerido só incrementava `messages_received`. | Guardado no DB individual (`inactivity-warning:{message_id}`, com proveniência), como o `repeated-cell-warning`; sem banco individual, continua só estatística. O próprio remetente não o re-ingere (auto-eco, cf. C-B4). |
| C-B8(iii) | `transition-evidence` inválida era pulada depois de o cursor avançar, sem registo. | Contador `transition_evidence_invalid` + rasto limitado (32, message_id + motivo: `missing_context_signature` / `invalid_reward` / `invalid_consequences`). Dedup (C-B5) e auto-eco (C-B4) continuam silenciosos por desenho — são esperados, não perdas. |
| C-B9 | `green-discovery` nas allowlists sem nenhum produtor (ver §2). | Sai das allowlists de aceite (ingestão + efeito). Mensagem legada cai em `unhandled` (preservada, sem aceite); fica visível só em `collective_chat_history`, como auditoria. |
| C-B10(i) | **Refutado — ver §2.** | Invariante "1 registo por publicação" documentado nos dois sítios e fixado por teste. |
| C-B10(ii) | Chave `interaction-result:{target}:{event}` sem tick — upsert sobrescrevia (provado: 2 ticks → 1 linha). | Novo helper `_interaction_result_knowledge_key` inclui o tick; transition-evidence já incluía. |

## 2. O que contradiz a auditoria (com evidência)

**C-B10(i) — duplo registo NÃO se reproduz no HEAD.** A auditoria
afirma `_record_own_publication` chamado duas vezes (queue + dispatch).
Medição nesta onda (contagem de `record_knowledge` com `IndividualMemory`
ligada): despacho directo 1×; fila + voto positivo 1×; fila + recusa
1×. Porquê: a fila regista e guarda `local_record=None` no item
enfileirado, por isso o despacho posterior não volta a registar — os
dois sítios servem dois caminhos disjuntos, e a recusa regista 1× de
propósito (o autor conserva a evidência). Nada a "desduplicar" no
código; o fix é o invariante documentado + teste que falha se um
caminho passar a registar 2×.

**C-B9 — parcial: `object-property` e `npc-dialogue` NÃO são tipos
mortos.** A auditoria diz "NENHUM produtor os emite em src/" — verdade
para produtores **automáticos**, mas os dois têm canal manual vivo:
estão na allowlist de `send_collective_chat`, e `npc-dialogue` é
exercido no teste de entrega endereçada
(`test_collective_chat_can_be_addressed_to_one_individual`). Removê-los
quebraria um caminho testado. Decisão com evidência: **só o
`green-discovery` sai** — é o único sem nem canal manual
(`send_collective_chat` levanta `ValueError`), sem produtor e sem
teste que o envie. O ramo `interpret()` de `green-discovery` em
`SemanticKnowledgeMemory` fica: é um interpretador genérico (não uma
allowlist) e nenhum caminho de produção lá chega; removê-lo é limpeza
fora desta onda. O teste `test_automatic_publication_never_emits_dead_types`
prova comportamentalmente (não por grep) que os caminhos automáticos
nunca emitem os 3 tipos.

## 3. Conformidade 2db+x / REGRAS §8

- Nenhuma consulta nova por tick ao banco geral, nenhuma fila nova
  (a fila existente é pré-existente; a correção contabiliza/prioriza,
  não a amplia). Em `batch`, a ingestão é 1 SELECT/tick/vivo no
  máximo — o mesmo tecto do `continuous`, noutro ponto do ciclo.
- Herança 1× no nascimento, chat em vida, DB individual como cópia de
  trabalho (o aviso de inatividade e o registo próprio usam-no).
- B nunca vaza: nada aqui toca em segredo, mapas ou coordenadas;
  `green-discovery` fora do aceite não abre nenhum caminho novo.
- Tudo como informação, nunca comando; pontos só ao primeiro (não
  tocado); sem `goal_vector`; sem −1 por célula conhecida; sem −30
  automático; `route_planning` sempre ligado; seed 7 fixa.
- **Limite documentado (C-B6):** a expiração é por idade, não por
  relevância — uma transition-evidence ainda relevante é descartada
  aos 256 ticks se o dreno de 1/`decide()` não a alcançou. A perda é
  contabilizada por família e o evento
  `collective_publication.expired` carrega o tipo. Mudar o desenho
  (sem-fila) é decisão posterior ligada à decisão 5.

## 4. Testes

Novo: `tests/test_chat_vivos_c_b6_c_b7_c_b8_c_b9_c_b10.py` — **15
testes, 12 falhavam no HEAD, 15/15 passam depois** (os 3 que já
passavam eram os controlos positivos da C-B7 e o invariante 1× da
C-B10(i)). Alterado: `tests/test_phase2_exploration_penalties_semantic.py`
(contrato de aceite actualizado para a C-B3 — ver §0).

| Grupo | Testes |
|---|---|
| (a) C-B6 fila | overflow poupa a transition-evidence + conta por tipo; resolve despacha transition-evidence primeiro; expiração por tipo |
| (b) C-B6 reset | pendências descartadas no reset contabilizadas por tipo |
| (c) C-B7 portão | inactivity-warning e experience-note com portão off (nada publicado) e on (1×) |
| (d) C-B8(i) batch | batch não ingere no observe, ingere no fim do step, 1×/tick |
| (e) C-B8(ii/iii) | inactivity-warning guardado no DB individual; evidência inválida contada (3) sem re-ingestão |
| (f/g) C-B10 | registo próprio 1× nos 3 caminhos; chave com tick → 2 linhas distintas |
| C-B9 | green-discovery legada cai em unhandled, sem aceite; automáticos nunca emitem os 3 tipos |

Afetados (chat, episódio, memória, Fase 1/2, penas semânticas) —
`TMPDIR=~/tmp-nlg`, `-p no:cacheprovider`:

- Lote de 23 arquivos (C-B3/C-B5, novo C-B6..C-B10, penalties
  semânticas, flags, chat colectivo, semântico, queries colectivas,
  Fase 1, H-G1/H-G2, memória herdada, decisão por chat, cache de
  rodada, overlay, validação de duas fontes, identidade de evidência,
  sanitização, depósito de experiência, substituição temporal, chat
  mundial, rodada, marcos Fase 2, memória de população, 2db+x):
  **246 passed, 19 subtests passed, 0 failed** (225 s).
- Lote de 7 arquivos (segredo cooperativo, canal temporal mediado,
  memória de aprendizagem, sensor de memória, repositório de episódio,
  limites e integridade da memória colectiva): **113 passed, 4 failed**
  — as 4 são PRÉ-EXISTENTES, idênticas às da onda C-B3: 2 em
  `test_musa_cooperative_semantic_secrecy.py` e 2 em
  `test_musa_mediated_temporal_channel.py`, todas com `ValueError:
  Rede neural não foi configurada para input_size cooperativo`
  (interface de cérebro cooperativo, fora desta onda).
- `test_example_run_a_to_b_make_life.py::test_small_inherited_brain_is_expanded_to_the_current_sizes`:
  continua a falhar (`brain_upgrade.py:181`) — pré-existente, NÃO
  corrigida nesta onda, conforme a ordem.
- Suíte completa NÃO rodada nesta onda (roda ao final do grupo maior).

## 5. Commits

1. `8b192b40` — `test(chat-vivos): atualizar contrato de aceite semântico para a C-B3 (regressão investigada)`.
2. `88653b9b` — `test(chat-vivos): provar C-B6/C-B7/C-B8/C-B9/C-B10 antes da correção` (15 testes; o vermelho: 12 falham).
3. `4edcf4f7` — `fix(chat-vivos): C-B6/C-B7/C-B8/C-B9/C-B10 — fila, portão, batch, tipos mortos, registo único` (só `src/neural_link_game/engine/episode.py`, +225/−15).
4. Este documento.

## 6. Pendente (e por quê)

- **Decisão 5 — projetor genérico de desfechos (C-B1/C-B2):** a
  publicação AUTOMÁTICA de teleporte/armadilha/destrancar como
  `interaction-result` e de falhas/vitória continua inexistente — a
  lista de 3 nomes não foi ampliada por ordem expressa. O desenho
  sem-poll/sem-fila (`MEDICAO-E-DESENHO-ONDA2-2026-12-11.md` §3)
  continua por implementar, ligado à mesma decisão.
- **Decisão 8 — C-B11 (semântica de recém-nascido):** cursor 0 vs
  `latest_message_id` — divergência segue aberta. Esta onda tocou no
  cursor só para o preservar no `reset()` (já feito na C-B5); nada
  aqui muda a semântica de nascimento.
- **C-B11 e o `reset()` desta onda:** os contadores de descarte por
  família viajam no `reset()` como o cursor; o substituto temporal
  nasce com contadores a zero (ficha nova por indivíduo) — sem
  decisão sobre herança de contadores, fora de escopo.
- **Suíte completa:** NÃO rodada nesta onda (roda ao final do grupo maior).
