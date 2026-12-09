# Auditoria adversarial final — Frentes D, E e F (Etapa 4)

**Alvo:** `fix/musa-comparative-findings-2026-12-08`, HEAD `1c6888b0`
(ramo da Manus `fix/key-door-chat-stall-audit-2026-12-07` `004c4e9a` + 15 commits da Musa, módulos 01–20)
**Data:** 2026-12-08 · **Modo:** somente leitura no repositório (worktree temporária em
`/tmp/nlg-adv-def`, removida ao final; nenhuma alteração na working tree, nenhum commit/push/PR/merge)
**Contexto lido antes:** `IMPLEMENTACAO-RESUMO.md` e os relatórios dos módulos 02, 03, 04, 06, 09,
10, 13, 15, 16.
**Método:** cada vulnerabilidade foi tentada com sonda executável antes de ser classificada.
Segredos distintivos usados nas sondas: B = (137, 211), `goal_distance` = 307,
marcadores `MARKER-IND-7Q3Z`, `MARKER-SECRET-9911`, `X-7711`, `DBG-4417`/`SEC-4417`.
Sondas: `/tmp/adv_probes_def.py` e `/tmp/adv_probes_def2.py` (efémeras; as saídas estão transcritas abaixo).

## Resumo executivo

| Veredicto | Quantidade |
|---|---|
| **CONFIRMADO** (reproduzido) | **11** |
| **NÃO VERIFICADO** (sem evidência suficiente) | **4** |
| **REFUTADO** (caminho fechado, com evidência) | **6** |

**Confirmadas:** D1, D2, D3, E1, E2, E3, F1, F2, F3, F4, F5.
**Não verificadas:** N1, N2, N3, N4.
**Refutadas (6):** R1 entrega do EventBus a handler só-PUBLIC · R2 restore do journal ressuscitar
payload secreto · R3 snapshot v1 com sensor de objetivo · R4 `next_observation` herdável ·
R5 `RunRecoveryJournal` como canal de segredo · R6 eventos de registro v1 lidos em claro pelo caminho
canónico (só a metade "eventos"; a mesma leitura expõe trajetória/`final_state` — ver E1/F1).

A tese central desta etapa: **os módulos 01–20 fecharam as superfícies legíveis nomeadas
(payload, consequence, journal, gravação de eventos, `recent_events`, `dispatch_pending`,
identificadores, entidades), mas a autorização continua autodeclarada em processo único
(sem identidade, sem assinatura, sem vínculo de experimento nos snapshots do EventBus e do
mundo) e a redação do módulo 16 cobre só os eventos — trajetória e estado final do episódio
seguem em claro no mesmo registro canónico.**

---

## Frente D — Política de DEBUG e `read_all_messages`

### D1 — `read_all_messages` lê tudo sem identidade e sem visibilidade por envelope — CONFIRMADO · Alta

**Evidência (sonda executada).** `WorldKnowledgeMemory` temporário:
- `publish_message(..., recipient_id="alice", access_class=INDIVIDUAL, payload={"note": "MARKER-IND-7Q3Z"})`
  e equivalente para `"bob"`.
- `read_messages(map_id, reader_id="carol")` devolve 0 mensagens — o caminho individual está correto.
- `read_all_messages(map_id)` — sem nenhum `reader_id` — devolve **ambas**, com `recipient_id`,
  `access_class="individual"` e payload íntegro:
  `[('alice', 'individual', {'note': 'MARKER-IND-7Q3Z', 'value': 42}), ('bob', 'individual', {...})]`.
- Linha legada inserida **direto no SQLite** com `access_class='mission_secret'` e
  `payload={"code": "MARKER-SECRET-9911", "goal_distance": 307}`: `read_all_messages` devolve
  `{'code': 'MARKER-SECRET-9911'}` (só `goal_distance` some, pela sanitização de conteúdo);
  `read_messages(reader_id="carol")` devolve `[]`.

**Código.** `src/neural_link_game/memory/world_knowledge.py:652-671`: `SELECT * FROM collective_messages
WHERE map_id=? ...` sem filtro de `recipient_id`/`access_class` e sem chamar
`_envelope_visible_to_reader` (usado por `read_messages`/`read_recent_messages`, linhas ~1228–1323).
O payload passa só por `sanitize_for_agent` **sem contexto de dono** — ou seja, a única barreira
entre `read_all_messages` e B são as regras de conteúdo do módulo 01, que têm resíduos conhecidos
(escalar solto sob chave desconhecida, `"7:200"` em texto livre, coordenadas repartidas entre campos).
`publish_message` recusa assinar `RESTRICTED`/`MISSION_SECRET`/`DEBUG` no canal coletivo
(`_validate_access_class`, `:1084-1091`), mas isso não protege linhas legadas nem linhas inseridas
por outro caminho — e não protege conteúdo INDIVIDUAL, que é publicável por desenho.

**Quem chama hoje:** `service/live_run.py:230-233` (`_digest_chat_messages`, operador ao vivo —
só renderiza `repeated-cell-warning`/`inactivity-warning`, mas recebe as linhas inteiras),
`_expire_messages` (`:728`, entrega tudo ao arquivador), `lab/storage_benchmark.py:76`,
`examples/run_a_to_b_population.py:121`. Nenhum chamador é código do indivíduo — mas a função é
pública no mesmo objeto que o runner segura (`episode.world_knowledge_memory`), sem nenhuma
marcação de "só operador".

**Correção sugerida (2–3 linhas).** Exigir `reader_id` (ou um `role="operator"`) em
`read_all_messages` e aplicar `_envelope_visible_to_reader` por linha, como `read_messages` já faz;
manter uma variante interna `_read_all_messages_unfiltered` só para `_expire_messages`/arquivador,
com o chamador documentado. Linhas legadas com classe inválida continuam invisíveis por falha fechada.

### D2 — Autorização autodeclarada: qualquer código com o `World`/`EventBus` se concede acesso total — CONFIRMADO · Alta

**Evidência (sonda executada).**
- Handler inscrito só com o padrão PUBLIC **não** recebe eventos `DEBUG` nem `MISSION_SECRET`
  (ver R1) — a regra de entrega funciona.
- O **mesmo** handler, re-inscrito com `allowed_access=frozenset(AccessClass)`, passa a receber
  ambos íntegros: `[('debug', {'marker': 'DBG-4417'}), ('mission_secret', {'marker': 'SEC-4417', 'cell': {'x': 137, 'y': 211}})]`.
  Não há identidade, papel ou capability: `subscribe` (`engine/events.py:895`) aceita qualquer conjunto.
- Lado do sensor: `World` com agente + objetivo, evento `MISSION_SECRET` com `{"cell": {"x": 137, "y": 211}}`,
  `finish_step()` — `world.recent_events` devolve `{"redacted": True}` (correto), mas
  `world.recent_events_for(frozenset(AccessClass))` devolve o payload em claro, e `world.events`
  é atributo público (`engine/world.py:37`). Sensores recebem o `World` real como `WorldPort`
  (`domain/sensors.py:58`, `read(world: WorldPort, ...)`); o protocolo não declara `.events`,
  mas Python não impõe o protocolo — `world.events.subscribe(...)` e
  `world.events._dispatch_pending_full()` (`engine/events.py:1025`, "uso exclusivamente interno",
  convenção com dono documentado, não barreira) estão ao alcance de qualquer sensor/código do indivíduo.

**Correção sugerida.** Separar o barramento do indivíduo do barramento do avaliador (dois objetos;
o `World` entregue aos sensores expõe só `recent_events`/`recent_events_for` com teto PUBLIC, sem
`.events`), ou introduzir capabilities seladas (objeto de autorização emitido só pelo avaliador,
não construível por `frozenset(AccessClass)` avulso). Enquanto a autorização for um conjunto
montável por qualquer importador, `frozenset(AccessClass)` é uma chave-mestra ao alcance de todos.

### D3 — Qualquer produtor pode assinar `DEBUG`/`MISSION_SECRET`; `require_context` não autentica — CONFIRMADO · Média

**Evidência (sonda executada).** `EventBus()` padrão tem `require_context=False`;
`bus.publish(1, "fake.debug", {"x": 1}, access_class=AccessClass.DEBUG)` é aceite.
Com `require_context=True`, `publish(..., access_class=DEBUG, experiment_id="exp-x", episode_id="ep-x")`
também é aceite: o modo só exige **presença e tipo** de `experiment_id`/`episode_id`/`access_class`
(`engine/events.py:943-980`), nunca *quem* assina. No `EpisodeRunner`, `require_context` só é
ligado quando `experiment_id is not None` (`engine/episode.py:394-396`) — um runner sem experimento
roda com o bus sem contexto (a sonda E1 confirmou `require_context=False` no runner padrão).
Assinar `DEBUG`/`MISSION_SECRET` não vaza B por si só (a entrega continua a verificar conteúdo,
R1), mas permite a um produtor: (a) esconder conteúdo PUBLIC de handlers PUBLIC (superclassificação
— negação de informação); (b) forjar eventos `objective.completed`/`goal.reached` com classe
`MISSION_SECRET`, indistinguíveis dos reais para o journal/auditoria.

**Observação ligada:** o único produtor `DEBUG` em produção é `world.step`
(`engine/world.py:305`, `{"tick": ...}`); **nenhum assinante legítimo declara `DEBUG` em `src`**
— o canal existe sem consumidor. O `LiveRunService` assina explicitamente
`{PUBLIC, INDIVIDUAL, RESTRICTED}` e exclui `MISSION_SECRET`/`DEBUG`
(`service/live_run.py:147-155`). Ferramentas de depuração/conveniência greppadas (`scripts/`,
`print(` em `src`): nenhum despejo de eventos; os testes usam `frozenset(AccessClass)` livremente,
o que é esperado em testes e confirma que nada no código impede o padrão fora deles.

**Correção sugerida.** Assinatura por origem: `publish` só aceita `DEBUG`/`MISSION_SECRET` de
produtores registados (o `World`/sistemas do avaliador, via token interno passado no construtor do
bus); produtores arbitrários ficam limitados a `PUBLIC`/`INDIVIDUAL`/`RESTRICTED`. Ligar
`require_context=True` por padrão no `EventBus` e no `EpisodeRunner`, independentemente de
`experiment_id`.

### R1 — REFUTADO: handler só-PUBLIC ler `DEBUG`/`MISSION_SECRET` pela entrega do EventBus

Sonda D2: handler inscrito sem `allowed_access` (padrão PUBLIC) recebeu `[]` após `dispatch_pending()`
de um evento `DEBUG` e um `MISSION_SECRET`. `_deliver` recusa por classe declarada e por classe
efetiva de conteúdo/envelope (`engine/events.py:1057+`, módulos 06/10/19). O caminho de **entrega**
está fechado; o que está aberto é a **auto-elevação** (D2), não a entrega.

---

## Frente E — Vitória, recompensas e herança entre gerações

### E1 — O registro canónico do episódio vencido expõe B exato (trajetória + estado final) — CONFIRMADO · Alta

**Evidência (sonda executada, episódio real).** `EpisodeRunner(create_single_goal_400_phase(), ...)`
com o agente teleportado para o objetivo (300, 200) por via do avaliador e um `step((0,0))`:
`status=success`, `phase_state=won`. O `record_json` do `result()`:
- `trajectory[-1] == {'tick': 1, 'individual_id': 'manual-agent', 'x': 300.0, 'y': 200.0}` — **o
  objetivo, exato** (o agente só vence estando sobre B);
- `individual_state.final.transform.position == {'x': 300.0, 'y': 200.0}`;
- os **eventos** estão corretamente redigidos (`goal.reached`, `zone.enter`, `entity.created` de B
  como `{"redacted": True}`).
- `load_episode_record(record_json)` — o ponto de leitura canónico do módulo 16 — devolve a
  **trajetória e o estado final em claro**, sem tocar neles: só eventos são redigidos.

**Código.** `EpisodeRecorder.to_dict()` (`engine/recording.py:313`) inclui `trajectory` e
`individual_state` crus; `record_position` grava a posição real do agente a cada tick
(`engine/episode.py:1131-1136`, posição inicial em `:429-433`); `load_episode_record`
(`recording.py:122`) e `redacted_episode_document` (`:80`) só redigem `events` (e identificadores
de envelope dos eventos). O relatório do módulo 16 classifica trajetória/estados como "dado do
próprio indivíduo" — correto para o indivíduo que viveu o episódio, mas o registro é lido por
herdeiros/operador/observatório, e para um episódio vencido a posição final **é** B.

**Correção sugerida.** Na escrita v2 e na leitura de legados, truncar/quantizar a trajetória
(remover o ponto final de episódios vencidos, ou guardar só deslocamentos relativos) e redigir
`individual_state.final.position` quando `outcome == "success"`; ou marcar o registro vencido
como restrito (`access_class` do registro) e só o devolver por `load_episode_record` com
autorização declarada. O replay (`lab/replay.py`) precisa das ações, não da posição final absoluta.

### E2 — O sinal de vitória é herdável: `phase-solution` validada + recompensa +2 visíveis ao herdeiro — CONFIRMADO · Média

**Evidência (sonda executada).** `CollectiveMemory`, dois indivíduos reportando
`phase-solution:single-individual-a-to-b-400:1` com `metadata={"state":..., "action":...,
"consequence": {"phase_state": "won", "tick": 7}}` e `validated=True`:
- `query_for_agent(...)` devolve `[('phase-solution:single-individual-a-to-b-400:1',
  {'consequence': {'phase_state': 'won', 'tick': 7}, 'metadata': {...}}, 'validated')]` —
  `state`/`action` removidos (correto), mas `consequence` com `phase_state: "won"` **e o tick da
  vitória** sobrevivem, duplicados em `payload` e em `payload.metadata` (o sanitizador mantém o
  `metadata` aninhado; `phase_state` é escalar PUBLIC por desenho);
- `pending_rewards()` devolve `[('phase-solution:...', 2, {...})]` — o **escalar +2** associado ao
  `discovery_id` da solução da fase (`memory/collective_memory.py:704-730`).

Isto é o residual já documentado ("o *que* vaza; o *onde* não vaza mais") — agora reproduzido
pelas APIs reais do herdeiro (`query_collective_memory`, `engine/episode.py:2505-2525`, é o caminho
que o runner usa). Sozinho não localiza B; combinado com E1/E3, é o bit "houve vitória" da
triangulação. Correção do detalhe: o `score` **no episódio** foi 0 — o +2 não entra no score
imediato; é um claim pendente aplicado depois pelo coordenador (`apply_discovery_reward`,
`persistence/experience_repository.py`). A premissa "escalar +2 de vitória" refere-se a esse claim.

**Correção sugerida.** Não herdar o `tick` da vitória nem o `amount` associado ao `discovery_id`
da fase (devolver o claim sem `discovery_id` legível, ou com o `tick` removido); manter só um
booleano genérico de "fase resolvida" sem granularidade temporal, que é o que alimenta E3.

### E3 — Triangulação por eliminação reproduzida em mapa pequeno — CONFIRMADO · Média (em mapas pequenos; inviável por enumeração total em 400×400)

**Evidência (sonda executada).** Mapa 3×3, B em (2, 2); observações registadas para as outras 8
células via `record_cell_observation` (o caminho real do runner, `engine/episode.py:1800+`; a
célula secreta nunca é registada — módulo 04):
- `get_known_cells(map_id="tiny-3x3")` — **sem parâmetro de leitor/autorização** — devolve as 8
  células visitadas; `{(0..2, 0..2)} − conhecidas == [(2, 2)]` ⇒ **B = (2, 2)**.
- Com E2 (vitória validada +2), o herdeiro sabe que a vitória aconteceu e que B é a célula não
  visitada — sem nunca ter visto B.

**Alcance individual.** O herdeiro não precisa do objeto `WorldKnowledgeMemory`: o seu próprio
mapa individual (`engine/individual_map.py`) é semeado com as células conhecidas da linhagem e
entra **na observação neural** como 20 floats (`features`, `:105-118`): posição normalizada pelas
dimensões do mundo (o cérebro conhece os limites do mapa), 8 extensões direcionais de células
conhecidas contíguas (`_direction_extents`, `:120-134`), 8 densidades setoriais e a fração
conhecido/total. Num mapa pequeno, esses 20 valores + o bit "vitória" determinam a célula
restante. No mapa de produção (400×400) a eliminação por enumeração total é inviável — mas as
extensões/densidades continuam a estreitar a fronteira, e E1 dá B exato por outro caminho.

**Correção sugerida.** Não expor o conjunto visitado exato ao herdeiro em mapas pequenos
(quantizar as features do mapa — p.ex. extensões em blocos 4×4 — ou impor um tamanho mínimo de
mapa para a herança de células); e exigir `reader_id`/autorização em `get_known_cells`, que hoje
é leitura livre (`memory/world_knowledge.py:1326`).

### R4 — REFUTADO: `next_observation` herdável

Sonda complementar: descoberta `phase-solution` reportada com
`metadata={"next_observation": [137.0, 211.0], ...}` — `query_for_agent` devolve só
`{'consequence': {'phase_state': 'won', 'tick': 3}, 'metadata': {...}}`; `next_observation`
**ausente** (guarda de fronteira do módulo 03 confirmada na prática).

---

## Frente F — Persistência, recuperação e dados históricos

### F1 — `EpisodeMemoryRepository.search()` / `export_json()` devolvem o `record_json` legado cru — CONFIRMADO · Alta

**Evidência (sonda executada).** Registo v1 artesanal (eventos com
`{"goal_distance": 307, "cell": {"x": 137, "y": 211}}`, trajetória a terminar em (137, 211)),
guardado via `save_episode` (v1 aceite, `_EPISODE_RECORD_SCHEMA_VERSIONS = {1, 2}`):
- `repo.search(individual_id=...)` → `record_json` contém `"307"` e `"137"/"211"` — **em claro**;
- `repo.export_json(...)` → idem;
- `SELECT record_json FROM individual_episodes` direto no SQLite → idem.

**Código.** `persistence/experience_repository.py:285` (`search`) e `:338` (`export_json`):
`_validate_record_json` **valida** mas nunca **redige**; só as colunas `metrics_json`/
`experience_json`/`initial_state_json`/`final_state_json` são descodificadas — `record_json`
viaja como string crua. É o bypass do módulo 16: a leitura canónica `load_episode_record`
redige, mas os dois métodos de leitura/exportação do próprio repositório não a usam.
`apply_discovery_reward` (`:240+`) também lê e reescreve `record_json` sem redigir.

**Correção sugerida.** Fazer `search()`/`export_json()` devolverem `record_json` pela visão de
`load_episode_record`/`redacted_episode_document` (ou, no mínimo, sinalizar `legacy_unredacted`
no item devolvido); nunca exportar bytes v1 sem passar pela redação. Reaproveitar a mesma função
— não criar segunda redação.

### F2 — `read_episode` devolve documentos pré-envelope como estão (sem redação nenhuma) — CONFIRMADO · Média

**Evidência (sonda executada).** Documento sem `kind`/`schema_version`, com evento
`{"goal_distance": 307, "cell": {"x": 137, "y": 211}}`, escrito em
`experiments/exp-pre/episodes/ep-pre.json` e lido por `ExperimentRepository.read_episode`:
devolve o documento **idêntico** (`got == pre_doc`, contém `"307"`). `redacted_episode_document`
(`recording.py:80-100`) diz-o explicitamente: "Documentos que não são envelopes `episode_record`
(registros pré-envelope, opacos) voltam como estão". `_validate_record_json` (módulo 16,
`experience_repository.py`) aceita-os como "opacos" no armazenamento — e `read_episode`
(`lab/repository.py:294-304`) repete o mesmo "voltam como estão" no comentário.

**Correção sugerida.** Tratar documento sem envelope como legado restrito: tentar extrair e redigir
eventos/trajetória por heurística (`redact_recorded_event` por entrada, como v1), ou recusar a
leitura sem autorização do operador em vez de a devolver em claro. `export_episode_json` e
`export(include_raw_episodes=True)` (`lab/repository.py:352-428`) herdam o comportamento por
chamarem `read_episode`.

### F3 — `World.restore` repõe o mundo de outro mapa/experimento sem qualquer vínculo — CONFIRMADO · Média

**Evidência (sonda executada).** Mundo A com objetivo em (137, 211) → `snapshot()`; mundo B com
objetivo em (1, 1) → `B.restore(snapshot_de_A)` → objetivo de B passa a (137, 211), sem erro.
`WorldSnapshot` tem só `tick`, `entities`, `event_sequence` (`engine/world.py:346-381`) — sem
`experiment_id`, `map_id`, `phase_id` ou digest. O `restore` substitui `_entities` por atacado e
repõe a sequência de eventos; o portão de `get_entity` continua a valer depois (módulo 20), mas
o **mundo restaurado é o mundo errado**: objetivos, portas e cenário de outro mapa/experimento
ressuscitam num mundo onde B está noutro lugar.

**Correção sugerida.** Carimbar o snapshot com `experiment_id`/`phase_id`/`phase_revision` e um
digest das entidades, e recusar o `restore` quando o carimbo diverge do mundo-alvo (mesmo padrão
de `_validate_context` dos repositórios); registar o `restore` no journal do mundo.

### F4 — Journal do EventBus restaurado noutro experimento re-entrega um evento PUBLIC — CONFIRMADO · Média

**Evidência (sonda executada).** Bus A: handler `handler_h` falha sobre evento PUBLIC
`{"origin": "exp-A", "marker": "X-7711"}` → `failures_snapshot()` (1 falha; o snapshot traz o
campo `experiment_id` do evento, mas com valor `None` — o bus foi criado sem contexto).
Bus B (fresco): `restore_failures_snapshot(snapshot)` + handler **de mesmo `__qualname__`**
(`handler_h`, outra função, outro experimento) + `retry_failed()` → o handler de B recebe
`{'origin': 'exp-A', 'marker': 'X-7711'}`; 0 falhas restantes. `retry_failed` localiza o handler
**pelo nome** (`engine/events.py:1261-1356`, `next(... if _handler_name(...) == failure.handler_name)`),
e o snapshot não tem identidade de experimento/mapa para validar (`:1405`).

**Correção sugerida.** Incluir `experiment_id`/`episode_id` no `failures_snapshot` e recusar o
`restore` quando divergir do contexto do bus (o bus com `require_context=True` já conhece o seu);
ou localizar o handler por identidade de objeto registada, não por `__qualname__` — um nome é
reutilizável entre experimentos.

### F5 — Arquivos legados em disco e repositórios sem contexto: quem pode ler o segredo hoje — CONFIRMADO · Média-Baixa

**Evidência (sonda executada).**
- Leitura direta do SQLite (`episode-memory.sqlite3`, `record_json` v1) devolve
  `goal_distance 307` e a célula de B em claro — qualquer código/processo com o caminho do ficheiro
  lê o segredo; os bytes antigos não foram reescritos por princípio (residual documentado, aqui
  reproduzido).
- `FileIndividualRepository` sem `experiment_id`/`namespace` carrega um snapshot de `exp-A`/`ns-A`
  sem protesto; com contexto configurado, recusa (`PersistenceError: Snapshot pertence a outro
  experiment_id` — `persistence/individual_repository.py:72`). O mesmo padrão vale para
  `EpisodeMemoryRepository._validate_loaded_experiment` (`:326`) e
  `FileGenerationCheckpointRepository._validate_experiment` (`:326`): **a validação só existe
  quando o repositório é construído com contexto** — o padrão `None` é aberto.
- Atenuante verificado: em produção o `CoreService` constrói os repositórios **com**
  `experiment_id` (`service/core_service.py:940-960`); `FileIndividualRepository` não tem
  chamadores em `src` (só testes) — o risco é latente, não um caminho de produção ativo.

**Correção sugerida.** Tornar `experiment_id` obrigatório nos construtores dos repositórios
(ou recusar `None` fora de um flag explícito `allow_unscoped=True` documentado); e oferecer uma
reescrita opt-in dos arquivos legados (v1 → v2 redigido, com backup) em vez de manter o segredo
em disco indefinidamente.

### R2 — REFUTADO: restore do journal ressuscitar payload secreto

Sonda complementar: falha `MISSION_SECRET` real → snapshot com `failures: []` e
`excluded_secret_failures: 1` → `restore_failures_snapshot` restaura **0** falhas. Snapshot
artesanal com evento declarado PUBLIC mas payload `{"goal_distance": 307, "cell": {...}}` →
**0** falhas restauradas (o restore filtra pela classe do **conteúdo**, não da declaração —
`engine/events.py:1405+`). O journal não é canal de ressurreição de segredo; o que ressuscita é
só conteúdo PUBLIC (F4).

### R3 — REFUTADO: snapshot de indivíduo v1 com sensor de objetivo ressuscitar B

Sonda complementar: `IndividualSnapshot.from_dict` v1 com `{"type": "goal_vector"}` →
`ValueError: GoalVectorSensor é proibido`; com `proximity` para `"goal"` →
`ValueError: proximity para goal é proibido` (`domain/individual_snapshot.py:383+`). A
restauração de snapshots antigos não reintroduz sensores de objetivo.

### R5 — REFUTADO: `RunRecoveryJournal` como canal de segredo

Leitura de código: `persistence/run_recovery.py:19-80` só persiste `generation`, `checkpoint_id`,
`resume_checkpoint_id` e `pending_next_checkpoint_id` — identificadores, sem payloads, eventos ou
posições. A recuperação após falha repõe **qual** checkpoint retomar, nunca dado restrito; não há
transformação de restrito em público por este caminho.

### R6 — REFUTADO (parcial): eventos de registo v1 lidos em claro pelo caminho canónico

Sonda F1: `load_episode_record` de um v1 redige o evento (`payload: {"redacted": True}`) e marca
o payload com `{"schema_version": 1, "legacy_unredacted": True, "events_redacted_on_read": True}`.
A afirmação do módulo 16 **vale para os eventos**. Não vale para o resto do mesmo documento —
trajetória e `individual_state.final` voltam em claro (E1/F1) — por isso "parcial": o ataque aos
**eventos** falha; o ataque à **posição** passa pelo mesmo caminho canónico.

---

## Não verificado (4)

### N1 — Mistura de experimentos via checkpoint com `allow_legacy=True` em produção
O `CoreService` constrói `FileGenerationCheckpointRepository(..., allow_legacy=True)`
(`service/core_service.py:945-948`): um checkpoint legado sem `experiment_id` é aceite
explicitamente. Não reproduzi o carregamento de um checkpoint de outro experimento (ou legado)
noutro experimento. **Falta:** sonda com checkpoint artesanal sem `experiment_id` carregado por
um repositório com `experiment_id="exp-B"` e `allow_legacy=True`, e verificação de `load_latest`
filtrar por fase/revisão.

### N2 — Replay do episódio vencido ensinar B ao herdeiro
`lab/replay.py:39-117` re-executa as ações gravadas e compara trajetórias; a transição vencedora
vive em `ExperienceStep`/`learning_memory` como experiência do próprio indivíduo (módulo 03).
Não demonstrei que esse replay alimenta a decisão de um herdeiro (cérebro herdado por pesos ou
memória herdada) nem que o herdeiro navega até B sem sensores de objetivo. **Falta:** herdeiro
com cérebro/memória do vencedor + episódio de teste sem sensores de objetivo, medindo taxa de
chegada a B vs. controlo.

### N3 — Mistura de dados entre experimentos via `CollectiveMemory`
O construtor valida `experiment_id`, mas não testei a leitura de linhas de outro experimento por
um repositório configurado (nem a ausência de filtro por `experiment_id` nas consultas SQL de
`query_for_agent`/`pending_rewards`). **Falta:** sonda com dois bancos/`experiment_id` cruzados
e leitura cruzada.

### N4 — Eliminação útil no mapa de produção (400×400)
A eliminação por enumeração total é inviável em 160 000 células; não demonstrei que as features
do mapa individual (extensões/densidades, E3) guiam o cérebro até B nesse mapa — só que a
informação de forma lá está. **Falta:** episódio em mapa pequeno vs. grande medindo se o herdeiro
converge para a célula restante mais depressa que o acaso.

---

## Notas de escopo

- **F3.17** (`allow_legacy_namespace_adoption=True`, `service/core_service.py:971`,
  `memory/world_knowledge.py:222–230`) continua aberta e fora desta etapa; não foi re-testada.
- **Residuais já documentados e não re-abertos aqui:** fila de retry e `_recent_events` com
  eventos inteiros em memória (fronteira do processo); `world.events` acessível diretamente
  (D2 cobre a variante sensor-side); nome do evento, sequência e tick visíveis na visão redigida;
  `discovery_id` `"spatial-cell:{x}:{y}"` em claro por desenho; escalar secreto solto sob chave
  desconhecida (residual do módulo 01, que limita D1); segredo semântico total contra codificador
  adaptativo não provado (módulos 08/12).
- **Correção de premissa (E):** o +2 de vitória não é score no episódio (a sonda E1 mediu
  `score: 0` no episódio vencido) — é um claim pendente de `pending_rewards()` aplicado depois
  pelo coordenador. O sinal herdável é `phase-solution` validada + claim +2 (E2).
- A suíte completa de testes não foi re-executada nesta etapa (auditoria de leitura + sondas
  dirigidas); os módulos 01–20 continuam com o estado reportado em `IMPLEMENTACAO-RESUMO.md`
  (2 619 passed).
