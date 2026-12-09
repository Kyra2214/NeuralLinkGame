# Módulo 24 — Visibilidade por envelope em leitura coletiva

**Data:** 2026-12-08
**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** 5a9c2ec462be20545785bf3bc7881830018204fe (verificado no GitHub)
**Problema original:** D1 do relatório DEF + C5/C7 do relatório ABC da
auditoria adversarial de consolidação (etapa 4). `read_all_messages` lê
tudo sem identidade e sem visibilidade por envelope — um terceiro lê
mensagens INDIVIDUAL alheias e até linhas legadas MISSION_SECRET inseridas
direto no SQLite (`read_messages` esconde-as corretamente);
`TeamCommunicationBus.snapshot()` / `_messages` expõem todos os payloads
sem filtro por destinatário; `read_all_messages` expõe o envelope de
mensagem INDIVIDUAL (quem recebe o quê, quando e de quem — análise de
tráfego).

## Causa raiz

Duas superfícies de leitura coletiva não passavam pela decisão de entrega
que o caminho individual já aplicava:

1. **D1/C7 — `read_all_messages` sem leitor.** `SELECT * FROM
   collective_messages WHERE map_id=?` sem filtro de `recipient_id` /
   `access_class` e sem chamar `_envelope_visible_to_reader` (usado por
   `read_messages` / `read_recent_messages`). O payload passava só por
   `sanitize_for_agent` **sem contexto de dono** — a única barreira entre a
   leitura coletiva e B eram as regras de conteúdo do módulo 01, que têm
   resíduos conhecidos (escalar solto sob chave desconhecida, `"7:200"` em
   texto livre, coordenadas repartidas entre campos). `publish_message`
   recusa assinar `RESTRICTED` / `MISSION_SECRET` / `DEBUG` no canal
   coletivo, mas isso não protege linhas legadas nem linhas inseridas por
   outro caminho — e não protege conteúdo INDIVIDUAL, que é publicável por
   desenho.
2. **C5 — `snapshot()` sem destinatário.** `read()` (`team.py`) filtra por
   destinatário; `snapshot()` não filtrava nada — qualquer detentor do bus
   via todas as mensagens de todos os pares.

## Reprodução (antes da correção)

Sonda `/tmp/m24_probe.py` (B = (137, 211), `goal_distance` = 307), executada
contra a worktree com os módulos 21–23 aplicados, antes de qualquer mudança
deste módulo:

| Cheque | Resultado |
|---|---|
| D1 terceiro lê INDIVIDUAL de alice via `read_all_messages` | REPRODUZIDO |
| D1 terceiro lê INDIVIDUAL de bob via `read_all_messages` | REPRODUZIDO |
| D1 linha legada MISSION_SECRET visível via `read_all_messages` | REPRODUZIDO |
| D1 envelope INDIVIDUAL exposto (recipient/access_class/tick/sender) | REPRODUZIDO |
| Controle `read_messages(carol)` — caminho individual já correto | OK (só o broadcast PUBLIC) |
| C5 `snapshot()` sem destinatário expõe payload alheio | REPRODUZIDO |
| C5 `snapshot(recipient_id=...)` não existia (sem filtro) | REPRODUZIDO |
| Controle `read(carol)` — já filtrava por destinatário | OK (0) |

Após a correção, a mesma sonda reporta FECHADO em todos os ataques:
`read_all_messages` sem `reader_id` levanta `TypeError`; carol vê só o
broadcast PUBLIC (1 linha); alice vê a sua INDIVIDUAL, não a de bob nem a
legada; `snapshot()` sem destinatário devolve `messages == []`;
`snapshot(recipient_id="carol")` devolve só o broadcast;
`snapshot(recipient_id="carrier")` devolve só a dirigida a ela.

## Solução

### 1. `read_all_messages` exige `reader_id` — `memory/world_knowledge.py`

- Assinatura: `read_all_messages(*, map_id, reader_id, after_message_id=0,
  limit=100_000)`. `reader_id` é obrigatório (keyword-only, sem default):
  quem esquece recebe um `TypeError` alto, não uma vista degradada.
  `reader_id` vazio ou só espaços → `ValueError` (mesma validação de
  `read_messages`).
- Cada linha passa por `_envelope_visible_to_reader` — a decisão única de
  entrega do módulo 09 (`is_deliverable`, reutilizada, sem segunda regra
  divergente). O SQL continua sem pré-filtro de endereçamento (a
  visibilidade é decidida linha a linha, como `read_messages` faz depois do
  seu pré-filtro SQL).
- O payload é sanitizado **com contexto** (`recipient_id=reader_id,
  owner_id=row["recipient_id"]`, igual a `read_messages`): o conteúdo
  INDIVIDUAL só é entregue ao próprio dono; o conteúdo que denota B some
  por regra de conteúdo mesmo para o dono.
- O operador passa `reader_id="operator"` e vê só o que é transmitido
  PUBLIC (os alertas do canal coletivo). Uma mensagem INDIVIDUAL dirigida a
  `"operator"` seria visível a ele — semântica correta: dirigida ao leitor.
- Linhas legadas de classe desconhecida (ex.: `'bogus'`) continuam
  invisíveis por falha fechada (`_envelope_visible_to_reader` devolve
  `False` quando a classe não é um `AccessClass` válido).

### 2. Variante interna sem filtro — `_read_all_messages_unfiltered`

- Devolve TODAS as linhas do mapa, sem visibilidade por envelope, com só a
  sanitização por conteúdo (o comportamento antigo de `read_all_messages`).
- Os únicos chamadores legítimos, documentados no método: `_expire_messages`
  (arquivar antes de apagar, dentro da transação da rodada) e o arquivador
  durável (`examples/run_a_to_b_population.py::_archive_collective_chat`).
  Nunca é entrada do indivíduo nem do operador ao vivo.

### 3. `snapshot()` cooperativo com destinatário — `cooperation/team.py`

- Assinatura: `snapshot(*, recipient_id=None)`.
- Sem `recipient_id` (vista do operador/auditoria): só metadados —
  `schema_version`, `capacity`, `default_ttl_ticks`, `sequence`,
  `dropped_capacity`, `queued_messages` (a contagem já era pública via
  `metrics`) e `"messages": []`. Nenhum payload.
- Com `recipient_id`: só as mensagens visíveis a ele — a mesma regra de
  endereçamento de `read()` (`recipient_id` nulo ou igual ao leitor, e
  nunca as próprias — `sender_id != recipient_id`), sem o filtro de
  tick/canal, que é preocupação da leitura, não do estado. `recipient_id`
  vazio → `ValueError`.
- `_snapshot_unfiltered()`: snapshot integral, só para persistência /
  round-trip (`from_snapshot`) e os seus testes. `from_snapshot` em si não
  muda (é um construtor a partir de dados que o chamador já detém).
- `TeamMessage.to_dict()` não muda: quem segura o objeto já tem o payload
  (mesma constatação de C6b/C3 — a referência ao objeto é o acesso).

### 4. Chamadores de produção atualizados

- `service/live_run.py::_digest_chat_messages`: lê como
  `reader_id="operator"` — só os alertas PUBLIC do canal coletivo
  (`repeated-cell-warning` / `inactivity-warning`).
- `examples/run_a_to_b_population.py::_archive_collective_chat`: usa
  `_read_all_messages_unfiltered` (arquivador durável — precisa das linhas
  dirigidas no depósito).
- `lab/storage_benchmark.py`: lê como `reader_id="operator"`.

## Testes novos

`tests/test_musa_envelope_visibility.py` — **10 testes**, todos passando:

- Chat (5): terceiro (`carol`) vê só o broadcast PUBLIC (1 linha, nenhum
  marcador INDIVIDUAL/legado, nenhum envelope alheio); a dona (`alice`) vê
  a sua INDIVIDUAL, não a de bob nem a legada (nem a de classe desconhecida
  `'bogus'`); o operador vê só o broadcast PUBLIC; `read_all_messages` sem
  `reader_id` levanta `TypeError` e com `reader_id` vazio levanta
  `ValueError`; a variante interna devolve as 5 linhas para o arquivador
  (com `goal_distance` sanitizado — `307` ausente).
- Snapshot cooperativo (5): sem destinatário é só metadados
  (`messages == []`, `queued_messages == 3`, sem `"0.5"` no dump); terceiro
  (`carol`) vê só o broadcast; destinatária (`carrier`) vê só a dirigida a
  ela — o broadcast que ela própria enviou não volta (como em `read()`);
  `recipient_id` vazio é recusado; o round-trip pela variante interna
  preserva tudo (`from_snapshot` + métricas iguais).

## Migração de testes existentes (mudanças intencionais)

- `test_musa_data_boundary_audit.py::test_read_all_messages_is_sanitized_but_operator_only`
  — **reescrito**: era a pinagem do módulo 20 que documentava a ausência
  de visibilidade por envelope ("o arquivo sanitiza o payload, mas NÃO
  aplica visibilidade por envelope"). Agora: terceiro e operador veem `()`
  para a linha INDIVIDUAL; a destinatária vê a sua linha (sanitizada por
  conteúdo — `"entity_id"` some porque denota B, mesmo para ela); a variante
  interna continua a devolver a linha para o arquivador.
- Leituras de teste como operador (`reader_id="operator"`, mensagens PUBLIC
  transmitidas): `test_integration_consolidation.py`,
  `test_population_memory_2_plus_x.py`, `test_world_knowledge_round.py`,
  `test_world_knowledge_failure_recovery.py` (2 sítios).
- `test_world_knowledge_failure_recovery.py` (sítio do arquivador):
  `deposit.archive(...)` passa a usar `_read_all_messages_unfiltered` — o
  teste exerce o arquivador, não um leitor.
- Round-trips de snapshot cooperativo passam a usar `_snapshot_unfiltered`:
  `test_cooperative_payload_contract.py`,
  `test_team_bus_and_board.py` (round-trip + 3 testes de validação do
  `from_snapshot`), `test_team_cooperation.py`.
- `SharedObjectiveBoard.snapshot()` e `World.snapshot()` **não** foram
  tocados (fora do escopo: quadro de objetivos e mundo — M29 trata o mundo).

## Testes executados

- Sonda `/tmp/m24_probe.py`: todos os ataques FECHADO após a correção;
  controles OK (ver tabela acima).
- Testes novos do módulo: 10 passed.
- Testes dos ficheiros afetados: 125 passed
  (`test_musa_envelope_visibility`, `test_musa_data_boundary_audit`,
  `test_team_bus_and_board`, `test_team_cooperation`,
  `test_cooperative_payload_contract`, `test_world_knowledge_round`,
  `test_population_memory_2_plus_x`, `test_world_knowledge_failure_recovery`,
  `test_integration_consolidation`).
- Suíte completa: **2.682 passed, 66 subtests passed, 0 falhas**
  (base após o módulo 23: 2.672; +10 testes novos). Nota: a primeira
  execução completa marcou 2.681 passed + 1 falha (round-trip de snapshot
  em `test_musa_cooperative_semantic_secrecy.py`, um sítio que a migração
  tinha perdido); corrigido para `_snapshot_unfiltered()` e re-executada.
  Uma segunda execução marcou 204 falhas por `/tmp` cheio (tmpfs 512M,
  `OSError: No space left on device` ao escrever lockfiles) — causa
  ambiental, não do módulo; após limpar `/tmp/pytest-of-root` (425M de
  restos de execuções anteriores), a execução final passou limpa. Uma
  tentativa com `TMPDIR` no workspace ficou travada 10+ min em espera de
  I/O (`wait_log_commit`) num teste de benchmark e foi abortada; o disco
  respondeu normalmente a escritas de teste e a re-execução com `/tmp`
  passou em 193s.

## Arquivos alterados

**Produção (5):**

- `src/neural_link_game/memory/world_knowledge.py` — `read_all_messages`
  com `reader_id` obrigatório + filtro por envelope; nova
  `_read_all_messages_unfiltered`; `_expire_messages` usa a variante interna.
- `src/neural_link_game/cooperation/team.py` — `snapshot(recipient_id=None)`
  com filtro por destinatário / metadados; novo `_snapshot_unfiltered`.
- `src/neural_link_game/service/live_run.py` — digest do operador com
  `reader_id="operator"`.
- `src/neural_link_game/examples/run_a_to_b_population.py` — arquivador com
  a variante interna.
- `src/neural_link_game/lab/storage_benchmark.py` — leitura do benchmark
  com `reader_id="operator"`.

**Testes (10):** o ficheiro novo acima + os 9 ficheiros migrados listados
na secção anterior.

**Relatório:** este ficheiro.

## Limitações restantes

- **O arquivo integral continua a existir.** `_read_all_messages_unfiltered`
  devolve todas as linhas (com o envelope) ao arquivador e ao depósito
  durável — é o arquivo de auditoria, por desenho (a decisão da auditoria
  foi preservá-lo). Quem detém o objeto `WorldKnowledgeMemory` pode chamar
  o método privado por convenção Python — como em C3, a fronteira do
  processo não é uma barreira; a superfície **pública** é que deixou de
  expor as linhas. O depósito que recebe o arquivo não é legível pelo
  indivíduo (o acesso ao depósito é do operador — fora do escopo deste
  módulo verificar os seus leitores).
- **`_messages` continua acessível por atributo.** O acesso direto a
  `bus._messages` não é impedido (convenção de privacidade Python) — a
  superfície pública (`snapshot()` / `read()`) é que filtra. Igual a C3:
  documentado, não fechado por API.
- **O operador vê a existência de broadcasts PUBLIC.** A contagem
  (`queued_messages`) e os broadcasts PUBLIC continuam visíveis — são
  conteúdo público por desenho; o que some é o envelope dirigido e o
  conteúdo INDIVIDUAL/legado.
