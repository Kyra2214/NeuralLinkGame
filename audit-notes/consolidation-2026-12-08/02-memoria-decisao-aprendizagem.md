# Auditoria comparativa — Frente 2: memória, decisão, aprendizagem em vida e hipóteses

**Projeto:** NeuralLinkGame — https://github.com/Kyra2214/NeuralLinkGame
**Data:** 2026-12-08
**Frente:** 02 — memória / decisão / aprendizagem em vida / hipóteses
**Natureza:** somente leitura. Nenhum arquivo do repositório foi alterado, nenhum commit, push, PR, merge ou banco de dados foi modificado. Os testes foram executados numa worktree temporária em `/tmp` (removida após a execução); a sonda de replay usou SQLite em diretório temporário. O clone `~/workspace/nlg-audit-compare` não foi modificado.

## Bases verificadas

| Base | Identificação |
|---|---|
| `main` | `origin/main` = `962c421b2da03fb994c10b5ba52314ceb73327d3` — "Corrige nascimentos escalonados que nunca viravam membros ativos (#23)", 2026-12-07 |
| Correção | `origin/fix/key-door-chat-stall-audit-2026-12-07` = `004c4e9ad8809b310c0f0f83f2809af37a9927cb` — "Restore complete audit master plan", 2026-12-08; 80 commits à frente da main, diff de 133 arquivos, +11.354/−162 |
| Auditoria anterior (referência) | `~/workspace/auditoria-neurallinkgame-2026-12-08/RELATORIO-FINAL-AUDITORIA-INDEPENDENTE.md` + frentes `01`–`05` |
| MASTER-PLAN | `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md`, 631 linhas — só existe na branch de correção |

**Método.** Diff integral `origin/main...origin/fix/key-door-chat-stall-audit-2026-12-07` restrito aos arquivos desta frente; leitura linha a linha de `engine/episode.py` (`decide()`, ingestão coletiva), `memory/decision.py`, `memory/collective_memory.py`, `memory/semantic_memory.py`, `memory/semantic_knowledge.py`, `memory/learning_memory.py`, `domain/brain.py`, `memory/world_knowledge.py`, `persistence/experience_repository.py`, `engine/events.py`, `service/core_service.py` e do novo `domain/interface_contract.py` nas duas branches; `git log` dos 80 commits; e duas verificações empíricas (ver §8).

**Regra aplicada.** Nome de módulo ou de documento não é prova. Cada achado foi classificado contra o fluxo de execução real e contra testes executados ou existentes. "Código alterado" ≠ "teste existente" ≠ "teste executado" ≠ "comportamento comprovado" — a distinção é mantida em cada seção.

## Resumo executivo

A branch de correção fez trabalho real e verificável **na camada de integridade e observabilidade da memória** — namespaces de experimento, proveniência de decisão/ação, journal de operações, validação de registros episódicos e persistência de episódios no serviço. **Nada disso muda o que a memória faz com a decisão, nem o que o cérebro aprende.** Os mecanismos centrais desta frente estão byte-idênticos nas duas branches:

- `memory/decision.py` — **inalterado** (`git diff` vazio): `MemoryReplayPolicy` e `EpisodicReplayPolicy` são os mesmos.
- `domain/brain.py` — **inalterado**: MLP feedforward, `SCHEMA_VERSION = 1`, sem plasticidade, sem recorrência.
- `memory/semantic_memory.py`, `memory/semantic_knowledge.py`, `memory/learning_memory.py`, `memory/individual_memory.py` — **inalterados**.
- `engine/individual_map.py`, `engine/individual_planning.py`, `curriculum/novel.py`, `evolution/evaluation.py` — **inalterados**.

Consequência: dos 13 achados desta frente, **0 estão RESOLVIDOs** no sentido comportamental, **5 estão PARCIAIS** (quase todos por ganhos de proveniência/isolamento, não por mudança de comportamento), **7 estão PENDENTES** e **1 é NÃO COMPROVADO** apenas no detalhe (não no núcleo). **Nenhuma regressão comportamental comprovada** nesta frente — mas há três riscos novos introduzidos pelas próprias correções (§7).

A frase que resume a branch nesta frente: **a memória passou a ser rastreável e isolada por experimento, mas continua decidindo no lugar do cérebro quando o replay dispara, continua incorporando evidência coletiva sem aceite, e o cérebro continua sem aprender dentro da vida.** Hipóteses, plasticidade e transferência não saíram do papel: os commits que tratam desses temas são `docs(audit)` — só documentação (`d00cf998`, `899bd6d7`, `a5a8bca1`, `347ae8f4`), sem nenhuma alteração em `src/`. O próprio MASTER-PLAN reserva o ciclo de aceitação para a Fase 2 e o ciclo de hipótese para a Fase 3 — e **não existe nenhum commit de implementação das Fases 1–7** nos 80 commits da branch (só módulos 00-x, da Fase 0).

## Tabela de classificações

| # | Achado da 1ª auditoria | Classificação | Resumo em uma linha |
|---|---|---|---|
| F2-01 | Replay de memória substitui a decisão neural (`decide()`) | **PENDENTE** | Lógica de substituição intacta; só ganhou rastreabilidade (proveniência + `decision_id`/`action_id`) |
| F2-02 | Contradição sanitização × `MemoryReplayPolicy` (replay coletivo inerte) | **PENDENTE** | Reproduzida por sonda **na branch**: `query_for_agent` continua removendo `state`/`action`; `select_action` devolve `None` |
| F2-03 | Replay episódico substitui a decisão neural | **PENDENTE** | Caminho vivo e inalterado; desligado no `CoreService`, ligado por padrão no coordenador |
| F2-04 | Separação memória / percepção / decisão (memória informa ou controla?) | **PENDENTE** | Não existe modo "memória como entrada/conselho"; a única alternativa ao replay é desligá-lo |
| F2-05 | Ingestão coletiva automática: receber = incorporar | **PARCIAL** | Tipos desconhecidos agora são preservados; `transition-evidence` continua sendo gravado direto em modo contínuo |
| F2-06 | Ciclo durável de aceitação de conhecimento (Fase 2) | **PENDENTE** | Sem estados duráveis; aceite continua sendo `set` em memória, perdido no reinício; Fase 2 não iniciada |
| F2-07 | Proveniência e integridade das memórias | **PARCIAL** | Grande avanço: proveniência em eventos, `experiment_id` em todos os bancos, validação de registro episódico |
| F2-08 | Persistência e recuperação de falhas (falhas silenciosas) | **PARCIAL** | `close()`/`flush` não descartam mais em silêncio; journal do `EventBus` é em memória e sem retry automático; `runs/` continua fora do backup |
| F2-09 | Compatibilidade semântica inferida só por nomes/dimensões | **PARCIAL** | `InterfaceContract` novo cobre sensores/ações/snapshots; o conteúdo semântico da memória continua agregado sem escopo (A18 intacto) |
| F2-10 | Aprendizagem durante a vida (plasticidade) vs só evolução | **PENDENTE** | `brain.py` inalterado; nenhum código de plasticidade/recorrência/latente/atenção/memória de trabalho existe na branch |
| F2-11 | Formação e revisão de hipóteses, experimentação, transferência | **PENDENTE** | Único vestígio continua sendo `hypothesize_tool_material()` (consulta em string, inalterada); Fase 3 não iniciada |
| F2-12 | Conhecimento herdado: aceitar ≠ compreender ≠ usar; herança como ordem/rota | **PENDENTE** | Herança sem ciclo de aceite; relações herdadas entram em `features()` automaticamente e sem escopo |
| F2-13 | Isolamento entre experimentos (lado memória) | **PARCIAL** | Guardas de namespace em todos os bancos de memória; mas `experiment_id` é opcional e há válvulas `allow_legacy*` |

Detalhe de F2-08: um sub-item **foi** resolvido — episódios do serviço principal agora são persistidos (módulo 00-22, `CoreService._build_coordinator` passa `EpisodeMemoryRepository`). Ele é registrado como RESOLVIDO dentro de §6 (F2-08a), sem mudar a classificação geral de F2-08.

---

## F2-01 — Replay de memória substitui a decisão neural

**Classificação: PENDENTE.**

### Main

- `src/neural_link_game/engine/episode.py:1079-1192`, `EpisodeRunner.decide()`: calcula a ação neural (`forward_with_trace`, `episode.py:1133-1142`), depois, se `collective_memory is not None and memory_decision_policy is not None`, chama `MemoryReplayPolicy.select_action()`; se devolver uma decisão, emite `memory.action_replayed` e **`return decision.action`** (`episode.py:1158`) — a ação da memória substitui a ação neural. O mesmo padrão se repete para o replay episódico (`episode.py:1179-1189`).

### Branch de correção

- `src/neural_link_game/engine/episode.py:1117-1255`, `decide()`: a estrutura é **idêntica**. As únicas alterações são de rastreabilidade, todas no commit `52978511` ("fix(events): propagate decision and action provenance"):
  - `decision_id = self._new_decision_id()` no início (`episode.py:1120`) e `_track_selected_action()` (`episode.py:1265+`) registram qual ação foi selecionada e sua origem (`"neural"`, `"collective-memory"`, `"episodic-memory"`);
  - os eventos `memory.action_replayed` ganham `actor_id`, `action_id`, `provenance=("memory-policy", "collective"|"episodic")` e `access_class=AccessClass.INDIVIDUAL` (`episode.py:1199-1213` e `1237-1251`);
  - o docstring continua dizendo "Consulta memória validada e episódica **antes de recorrer ao cérebro**", o que é impreciso: o cérebro é consultado primeiro e a memória o **substitui depois**.
- Os dois `return decision.action` continuam lá (`episode.py:1213` coletivo, `episode.py:1251` episódico). Nenhum modo "memória como entrada" foi criado.

### Teste que comprova

- Não há teste novo nesta frente para a substituição. Os testes de replay existentes (`tests/test_replay_policies.py`, 13 testes) **já existiam na main** e passam nas duas branches — executados por esta auditoria no subconjunto da branch (ver §8). Eles provam que a política se comporta como especificada (unanimidade, distância 0, validação), não que a substituição seja arquiteturalmente correta: um teste que passa não distingue "regra correta" de "regra implementada conforme especificado errado" — o mesmo padrão já apontado na 1ª auditoria.
- Atenuante real, pré-existente e **não** introduzido pela branch: no fluxo gerenciado (`evolution/coordinator.py:152-153,411`) e no A→B (`examples/run_a_to_b_population.py:380`), `memory_decision_policy = None`, ou seja, o replay **coletivo** não dispara nesses fluxos. A branch não mudou isso. O replay continua armado para qualquer outro chamador que configure a política — e o código de `decide()` continua sendo de substituição.

### Limitações que continuam

- A arquitetura continua sendo de substituição, não de aconselhamento. Não há registro de "o cérebro discordou e foi sobreposto" como decisão auditável distinta — há só o evento `memory.action_replayed` com a origem.
- Agravante novo de rastreabilidade (§7.3): a ação replayada recebe `decision_id=None` em `_track_selected_action(decision.action, decision_id=None, ...)` (`episode.py:1194-1196`, `1233-1235`). A decisão neural sobreposta keeps seu `decision_id` no trace, mas a ação executada não se liga a ela — a correlação decisão-sobreposta × ação-executada exige reconstrução por tick/episódio.

---

## F2-02 — Contradição sanitização × `MemoryReplayPolicy` (replay coletivo inerte)

**Classificação: PENDENTE.** Reproduzido empiricamente **na branch**.

### Main (1ª auditoria)

- `memory/collective_memory.py:601`: `query_for_agent()` sanitiza o payload com `_agent_safe_payload()`.
- `_agent_safe_payload()` remove recursivamente as chaves de `_AGENT_PRIVATE_KEYS`, que incluem `"state"` e `"action"`.
- `memory/decision.py:51-63`: `MemoryReplayPolicy.select_action()` exige exatamente `payload["state"]` e `payload["action"]` como listas.
- Conclusão da 1ª auditoria: o replay coletivo é inerte por dois mecanismos que se anulam, não por decisão arquitetural.

### Branch de correção

- `memory/decision.py`: **inalterado** (`git diff` vazio entre as branches).
- `memory/collective_memory.py`: o diff (20 linhas) só adiciona o namespace de experimento (`experiment_id`, `ensure_experiment_namespace`, checagem no `import_json`). `_agent_safe_payload()` e `_AGENT_PRIVATE_KEYS` são **byte-idênticos** — `"state"` e `"action"` continuam na lista de chaves privadas.
- Nenhum commit dos 80 toca essa contradição. Nenhum formato de evidência sanitizado alternativo foi definido.

### Evidência — sonda executada nesta auditoria (branch, worktree `/tmp/nlg-cmp-front2`, SQLite em diretório temporário)

```python
cm = CollectiveMemory(tmp/"c.sqlite3")
meta = {"state": [0.0, 0.0], "action": [1.0, 0.0], "consequence": {"moved": True}}
cm.classify_and_record(discovery_id="d1", ..., individual_id="a1", ..., metadata=dict(meta))
cm.classify_and_record(discovery_id="d1", ..., individual_id="a2", ..., metadata=dict(meta))
mems = cm.query_for_agent(phase_id="p", phase_revision=1, context_id="ctx")
# payload devolvido: {'consequence': {'moved': True}, 'metadata': {'consequence': {'moved': True}}}
# status: validated
MemoryReplayPolicy().select_action((0.0, 0.0), (0.0, 0.0), mems)  # -> None
```

Mesmo com `state`/`action` gravados como evidência e o registro promovido a `validated` por duas fontes independentes, `query_for_agent()` devolve o payload **sem** `state`/`action`, e `select_action()` devolve `None`. A contradição está viva na branch, com o mesmo comportamento da main.

### O que isso significa

A branch não resolveu nem removeu o replay coletivo: ele continua existindo como código morto-em-efeito no caminho de decisão. A correção necessária (decidir se o replay coletivo existe e, se sim, definir um formato de evidência que ele possa usar; se não, removê-lo de `decide()`) continua pendente. O `classify_and_record()` inclusive **exige** `state`, `action` e `consequence` como evidências (`collective_memory.py:383`, erro `ValueError` na sonda quando faltavam) — ou seja, o sistema grava o que depois se recusa a entregar ao replay.

---

## F2-03 — Replay episódico substitui a decisão neural

**Classificação: PENDENTE.**

### Main

- `engine/episode.py:1179-1189`: se `episode_memory_repository is not None and episodic_replay_policy is not None`, `EpisodicReplayPolicy.select_action()` pode devolver uma ação de episódio anterior e `decide()` retorna essa ação no lugar da neural.
- `memory/decision.py:90-160`, `EpisodicReplayPolicy`: reutiliza transições de episódios com `outcome == "success"` (quando `successful_episodes_only=True`), recompensa não-negativa, `maximum_state_distance=0.0` por padrão (só estado exatamente igual) e unanimidade entre ações candidatas.

### Branch de correção

- `memory/decision.py`: **inalterado**. `engine/episode.py:1215-1251`: o caminho episódico é idêntico, exceto a mesma rastreabilidade de F2-01 (`action_id`, `provenance=("memory-policy", "episodic")`, `decision_id=None`).
- Diferente do replay coletivo, o episódico **é vivo**: ele lê `experience.steps[].observation/action` diretamente do repositório episódico (`query_episodic_memory()`, `episode.py:1298`), sem passar pela sanitização coletiva. Um episódio de sucesso com estado idêntico substitui de fato a decisão neural.
- Ligação: `evolution/coordinator.py:411-421` — `member.episode.memory_decision_policy = None` (coletivo sempre desligado no coordenador), mas `episodic_replay_policy` é configurado quando `memory_replay_enabled=True` (padrão do construtor, `coordinator.py:83`). No `CoreService._build_coordinator` a flag é `False` (com o comentário "a repetição de ações lembradas fica desligada: cada cérebro decide sozinho"), o que desliga o replay episódico **no serviço** — mas não no coordenador usado diretamente nem em outros fluxos. A decisão de desligar é por configuração, por fluxo, não uma propriedade arquitetural.

### Teste que comprova

- `tests/test_replay_policies.py` (`TestEpisodicReplayPolicy`, testes de `test_selects_matching_step_and_builds_record_id`, `test_zero_reward_is_accepted...`, etc.) já existia na main e passa na branch — executado por esta auditoria (§8). Os testes provam o mecanismo (match exato, filtro de recompensa/outcome), e é justamente por isso que a substituição é comprovável: o comportamento de substituir está travado por testes como especificação.

---

## F2-04 — Separação memória / percepção / decisão

**Classificação: PENDENTE.**

### Main (1ª auditoria)

- Não há modo em que a memória seja apenas mais uma entrada sensorial. As alternativas são: replay-substituição (F2-01/F2-03) ou replay desligado. A ingestão coletiva incorpora por padrão (§F2-05); os sensores semânticos alimentam o cérebro automaticamente.

### Branch de correção

- Nenhuma alteração no diff toca a montagem da observação (`_compute_observation`, `engine/episode.py:375-406` na main) nem a forma como a memória entra na decisão, exceto a rastreabilidade de F2-01.
- `memory/semantic_memory.py` e `memory/semantic_knowledge.py` estão **inalterados**: `SemanticMemory.query()` continua agregando evidência própria + herdada + overlay coletivo num resumo numérico que alimenta a observação, e `SemanticKnowledgeMemory.features()` continua agregando a tabela inteira (ver F2-09). Não há "conselho com confiança" nem veto explícito registrado — só substituição silenciosa (com evento) ou nada.
- O `InterfaceContract` (F2-09) disciplina a **interface** sensor/ação, não o papel da memória na decisão.

### Limitação

A recomendação da 1ª auditoria — "memória entra como entrada (features/conselho com confiança) ou como veto explícito registrado; nunca como substituição silenciosa" — não foi implementada em nenhuma das duas formas. O comentário adicionado na branch em `decide()` ("A comunicação compartilha evidências, nunca substitui a decisão neural do indivíduo por um comando executado por outro agente", `episode.py:1177-1178`) fala de **comunicação entre agentes**, não do replay — e não muda o fato de que o replay, quando dispara, substitui.

---

## F2-05 — Ingestão coletiva automática: receber = incorporar

**Classificação: PARCIAL.** Um descarte silencioso foi fechado; a incorporação automática do tipo principal continua.

### Main

- `_ingest_collective_messages()` (`engine/episode.py:1633-1762` na main) é chamada automaticamente antes de cada decisão no modo contínuo. `transition-evidence` é gravado direto em `individual_memory.record_knowledge(...)` no modo contínuo; tipos desconhecidos caem no `continue` final (`episode.py:1743-1744`) — descarte silencioso.

### Branch de correção

- **O que mudou** (commit `42277dc6`, "audit: preserve unknown collective message types"):
  - Tipos desconhecidos (diferentes de `transition-evidence`, `inactivity-warning`, `repeated-cell-warning` e dos tipos de chat) passam a ser preservados em `self._unhandled_collective_messages` (`episode.py:1806-1811`), com contador `collective_communication_stats["unknown_messages"]` e propriedade pública `unhandled_collective_messages` (`episode.py:1710-1717`). A docstring é explícita: a mensagem "não é interpretada, aceita ou incorporada automaticamente em nenhuma memória individual".
  - **Teste executado por esta auditoria:** `tests/test_collective_chat.py:122-126` afirma 1 mensagem não tratada preservada e `unknown_messages == 1` — passou no subconjunto executado (§8).
- **O que não mudou:**
  - `transition-evidence` em modo contínuo continua sendo gravado direto em `individual_memory.record_knowledge(...)` (`episode.py:1850-1870`, com `knowledge_key=f"transition-evidence:{context_signature}"` e a evidência agregada `reward_sum`/`count`/`consequences`). Nenhum aceite, exame ou adiamento intervém. O comentário no código ("Evidência agregada por contexto; nenhuma ação é armazenada ou reproduzida") mitiga o risco de replay, mas não o de incorporação sem decisão.
  - `repeated-cell-warning` também continua sendo gravado direto (`episode.py:1796-1811`).
  - As mensagens semânticas de chat passam por `_interpret_collective_semantic_message()` (`episode.py:1725-1740`), que **exige** o id no conjunto `_accepted_collective_semantic_message_ids` — e a ingestão **não** adiciona o id a esse conjunto. Ou seja, a interpretação semântica só acontece via `accept_collective_semantic_message()` explícito (`episode.py:1714-1722`). Há, portanto, uma assimetria preservada: o caminho semântico é gated por aceite explícito, mas o caminho `transition-evidence` (o que carrega recompensa agregada) não é.

### Limitação

A correção fecha o descarte silencioso de tipos desconhecidos, mas não cria o ciclo de aceitação: o tipo de mensagem que mais influencia a decisão (evidência de transição com recompensa) continua incorporado por padrão. O módulo 00-16 confirma a lacuna ("confirma a lacuna da Fase 2") e o MASTER-PLAN reserva o ciclo de aceitação para a Fase 2 (ver F2-06).

---

## F2-06 — Ciclo durável de aceitação de conhecimento

**Classificação: PENDENTE.**

### Main

- Não existe nenhum estado durável "disponível → examinado → aceito/rejeitado/adiado" por destinatário. `_accepted_collective_semantic_message_ids` e `_interpreted_collective_message_ids` (`engine/episode.py:251-258` na main) são `set`s em memória, perdidos no reinício; a recusa semântica não deixa registro (só a recusa de mapa deixa, `kind="collective-map-choice"`).

### Branch de correção

- Os conjuntos continuam sendo `set`s em memória (`episode.py:272-273`), sem nenhuma persistência nova. No `reset()`/`_fresh_runner` eles são apenas compartilhados por referência (`episode.py:2464-2465`: `fresh._accepted_collective_semantic_message_ids = accepted_...`), ou seja, sobrevivem à troca de episódio dentro do processo, mas não a um reinício.
- O MASTER-PLAN (§10, módulo 00-16 e §4.4) é explícito: "O ciclo de aceitação individual continua reservado à Fase 2". Nenhum commit dos 80 implementa Fase 2 — `git log --oneline origin/main..origin/fix/...` não contém nenhuma implementação de fase 1–7, só módulos 00-x (Fase 0) e documentos `audit-update-*`.
- O que a branch fez de vizinho: `accept_collective_semantic_message()` continua existindo com a mesma semântica, e os eventos de aceite/recusa ganharam `decision_id`/`action_id`/`consequence`/`provenance` (F2-01). Isso melhora a **observabilidade** do aceite quando ele acontece, sem criar o ciclo durável.

### Consequência

A Fase 2 continua tendo de ser retrofitada sobre um caminho de ingestão que incorpora por padrão (F2-05), e os testes atuais continuam validando o comportamento de incorporação, não o de escolha.

---

## F2-07 — Proveniência e integridade das memórias

**Classificação: PARCIAL.** Este é o achado com o maior avanço real da branch — mas o avanço é de rastreabilidade e isolamento, e o aceite continua sem proveniência durável.

### O que a branch fez (com commits)

1. **Proveniência em eventos** — commit `52978511` ("fix(events): propagate decision and action provenance"): `WorldEvent` (`engine/events.py`) ganha `actor_id`, `target_id`, `decision_id`, `action_id`, `consequence`, `access_class: AccessClass` e `provenance: tuple[str, ...]`; `EpisodeRunner` propaga esses campos nos eventos de decisão, replay, aceite de mapa, publicação coletiva e descoberta (`episode.py`, vários pontos). `World.configure_event_context(experiment_id, episode_id)` (`engine/world.py`) fixa o contexto dos eventos.
2. **Identidade de experimento em todos os bancos de memória** — commits `2e7ceaf6`/`06f395f1`/`c85e087d`/`5d404cad`/`7b911f61`:
   - `memory/experiment_namespace.py` (novo, 67 linhas): `ensure_experiment_namespace()` / `validate_experiment_id()`.
   - `CollectiveMemory`, `WorldKnowledgeMemory`, `CollectiveExperienceDeposit`, `PopulationMemoryManager` e `EpisodeMemoryRepository` passam a aceitar `experiment_id` e **recusar** abrir um banco marcado por outro experimento; bancos legados com histórico não recebem `experiment_id` retroativamente sem isolamento explícito.
   - `CollectiveMemory.export_json()` inclui `experiment_id` e `import_json()` rejeita documento de outro experimento.
   - Checkpoints e repositório individual ganham `experiment_id` + `provenance` no documento e validação na leitura (`persistence/generation_checkpoint_repository.py`, `persistence/individual_repository.py`).
3. **Validação estrutural de registros episódicos** — commits `4af25325` / `75854aec` (módulos 00-27/00-28): `EpisodeMemoryRepository` sobe para schema 2 com coluna `experiment_id`; `_validate_record_json()` valida JSON, `kind == "episode_record"`, `schema_version`, listas de eventos/observações/ações e a coerência entre `metadata` (episode/individual/phase) e a linha do banco; `_validate_loaded_experiment()` recusa registros de outro experimento na leitura/exportação/importação.
4. **Proveniência de descoberta** — `discovery_evidence` e os dois-fontes para promoção a `validated` já existiam na main e foram preservados.

### Testes

- Arquivos novos/modificados com testes executados por esta auditoria e **passando**: `tests/test_event_envelope.py`, `tests/test_episode_memory_repository.py`, `tests/test_collective_memory_boundaries.py`, `tests/test_collective_memory_import_validation.py` (subconjunto de 120 testes, §8). Os testes cobrem envelope com identidade, rejeição de namespace incompatível e validação de `record_json`.

### Limitações que continuam

- **Aceite sem proveniência durável:** `_accepted_collective_semantic_message_ids` / `_interpreted_collective_message_ids` são `set`s em memória (F2-06); a lista `_interpreted_collective_knowledge` também é em memória. A proveniência de "quem aceitou o quê, quando, com que evidência" não sobrevive ao processo.
- **Validação estrutural, não semântica:** `_validate_record_json()` valida forma e identidade, mas não valida semanticamente cada evento/ação (o próprio módulo 00-28 registra isso) e não altera `save_episode()`.
- **Válvulas de escape:** `allow_legacy=True` (checkpoints, episódios) e `allow_legacy_namespace_adoption=True` (usado pelo `CoreService` ao abrir `world-knowledge.sqlite3`) permitem reintroduzir bancos sem identidade — por decisão explícita, mas sem teste que meça o uso dessas válvulas em produção.
- A célula-objetivo no acervo espacial herdado e o `next_observation` da `phase-solution` (achados da 1ª auditoria, §§5.2) não são desta frente, mas tocam proveniência: não há marca de proveniência de vitória na célula herdada — registrado aqui apenas como interface com as frentes 1 e 3, sem reclassificação.

---

## F2-08 — Persistência e recuperação de falhas

**Classificação: PARCIAL.**

### O que mudou para melhor

1. **Episódios do serviço agora são persistidos — sub-item RESOLVIDO (F2-08a).** Na main, `CoreService._build_coordinator` (`service/core_service.py:931-951`) não passava `episode_memory_repository`; `coordinator.episode_memory` era `None` e o `completion_handler` que chama `save_episode` nunca era ligado (`evolution/coordinator.py:377-386`). Na branch, `CoreService._build_coordinator` cria `EpisodeMemoryRepository(run_root / "episode-memory.sqlite3", experiment_id=experiment_id)` e o passa ao coordenador (módulo 00-22). Verificado no diff de `service/core_service.py`. Este era um defeito comprovado da 1ª auditoria (§6.4) e está corrigido no fluxo gerenciado.
2. **`close()` não descarta mais em silêncio** — commit `ebe3b979`: `WorldKnowledgeMemory.close()` (`memory/world_knowledge.py`) preserva o lote pendente de chat para retry explícito e **levanta** o erro em vez de `except sqlite3.Error: pass`. Comportamento anterior (main): falha de flush limpava `_pending_chat` sem registro.
3. **Falha de flush de rodada preserva o lote** — commit `165ba7bf` ("fix: retain chat batch when round flush fails").
4. **Commit parcial explícito** — commits `2e7ceaf6` / `5d404cad` (módulos 00-12/00-13): `PartialCommitError` (com `committed`/`rolled_back`/`failed`), tabela `world_knowledge_operations` com `operation_id`, `operation_status()` diagnóstico e `archive_operation_status()` no depósito de experiências (commit `fa01c9b6`, idempotência de arquivamento por `operation_id`).
5. **Journal de falhas do `EventBus`** — commits do módulo 00-10/00-31 (`engine/events.py`): `DispatchFailure`, `retry_failed()`, `failures_snapshot()` / `restore_failures_snapshot()`. O despacho (`_deliver`) agora captura a exceção por handler em vez de abortar o restante.

### O que continua pendente

- **Journal em memória, sem persistência automática e sem retry automático.** `failures_snapshot()` exporta para um journal **externo** — o chamador deve armazená-lo; `restore_failures_snapshot()` restaura sem apagar. O módulo 00-31 registra isso ("Sem persistência automática, atomicidade distribuída ou retry automático — o chamador deve armazenar o journal"). Na prática, um crash entre a falha e o armazenamento do snapshot perde o journal exatamente como antes.
- **Sem atomicidade entre arquivos.** `operation_status()` é deliberadamente diagnóstico: "`partial` significa que um arquivo confirmou a operação e outro não. Não desfaz dados já confirmados nem executa retry automático, pois SQLite não fornece atomicidade global entre os arquivos." O commit parcial continua sendo possível; agora ele é **visível**, não impossível.
- **Backup continua sem o estado vivo por experimento.** `persistence/backup.py` está **inalterado**: `_DEFAULT_DIRECTORIES` continua sem `runs/`, `individuals/` nem `brains/`. `persistence/prefab_repository.py` também está inalterado (escrita sem fsync; `list` oculta prefabs corrompidos com `continue` silencioso). Os dois defeitos comprovados de cobertura da 1ª auditoria (§6.4) continuam lá.
- **Multi-DB sem transação entre arquivos.** Um experimento continua gravando em `heritage.sqlite3` + `chat.sqlite3` + um SQLite por indivíduo + memória coletiva/episódica/semântica, cada um com seu `connect` próprio. A branch torna as falhas observáveis e idempotentes por operação, mas não cria o protocolo transacional — que o próprio plano empurra para a Fase 6, e a 1ª auditoria recomendou antecipar (Fase 6a).

### Testes

- `tests/test_world_knowledge_failure_recovery.py` (novo, 7 testes no arquivo), `tests/test_event_failure_journal.py` (novo) e `tests/test_event_dispatch_failures.py` (novo) — executados por esta auditoria e passando (§8). Cobrem: falha de flush preserva lote, `close()` levanta erro, `PartialCommitError` com arquivos confirmados/revertidos, journal de despacho com retry. Não cobrem: crash real entre arquivos, recuperação após reinício do processo, nem backup de `runs/`.

---

## F2-09 — Compatibilidade semântica inferida só por nomes/dimensões

**Classificação: PARCIAL.** O contrato de interface é real; o conteúdo da memória continua sem contrato semântico.

### O que a branch fez

- **Novo `src/neural_link_game/domain/interface_contract.py`** (97 linhas, módulo 00-09): `InterfaceContract` (frozen dataclass) com `kind`, `contract_id`, `version`, `width`, `semantics`, `unit`, `normalization`, `parameters`, `access_class` e assinatura canônica SHA-256; `action_contract()` converte `*_vN` em contrato e **rejeita** `action_schema` sem versão explícita.
- **Uso real, não só definição:** `domain/body_profile.py` (`resolved_sensor_contracts`, `resolved_action_contract`), `domain/individual_snapshot.py` (parse + `_validate_interface_contracts` na leitura e na escrita de snapshots), `curriculum/skills.py` (`_sensor_contracts`). Ou seja, herdar um cérebro/snapshot entre configurações de sensor diferentes agora falha explicitamente em vez de ser silenciosamente inválido — o problema central da 1ª auditoria (§7.5) no caminho de snapshots.
- **Testes executados:** `tests/test_interface_contracts.py` e `tests/test_snapshot_interface_contracts.py` — passando no subconjunto executado (§8).
- Ressalva: `body_profile.resolved_sensor_contracts()` ainda gera contratos legados com a semântica `"contrato legado sem semântica detalhada"` como fallback explícito — compatibilidade declarada, não equivalência comprovada. É honesto, mas é fallback.

### O que não mudou (A18 intacto)

- `memory/semantic_knowledge.py` **inalterado**: `features()` (`semantic_knowledge.py:264+`) agrega a tabela inteira (`SELECT COUNT(*) ... FROM {table}`) sem filtro de fase/contexto/experimento, e soma `_inherited_relations` sem escopo. Compatibilidade puramente nominal nesse caminho.
- `memory/semantic_memory.py` **inalterado**: `query()` agrega evidência própria + `_inherited_contexts` + `_collective_overlay` por hash de contexto (`signature()` = SHA-256 de valores arredondados) — o hash prova igualdade de vetor, não de significado; contextos de fases diferentes com o mesmo vetor colidem no mesmo agregado.
- `domain/individual.py` (`action_schema` como string livre) não foi alterado nesta frente; o contrato cobre a conversão, não o campo original.

---

## F2-10 — Aprendizagem durante a vida (plasticidade) vs só evolução

**Classificação: PENDENTE.**

### Main (1ª auditoria, §6.1)

- `NeuralNetwork` (`domain/brain.py`) é um MLP feedforward de dimensionalidade fixa (`SCHEMA_VERSION = 1`), sem recorrência, sem estado, sem plasticidade em vida. Toda "aprendizagem" acontece fora dele: evolução entre gerações (mutação gaussiana + seleção) e replay tabular de ações (`memory/decision.py`). Dentro de uma vida, os pesos são imutáveis.

### Branch de correção

- `domain/brain.py`: **inalterado** (`git diff` vazio). `NeuralNetwork` continua `SCHEMA_VERSION = 1`, `forward()`/`forward_with_trace()` sem estado, `mutate()` com ruído gaussiano sem limite de magnitude.
- Busca em todo o `src/` da branch por `plastic*`, `recurren*`, `latent`, `working memory`, `attention` (fora o sentido de "atenção" documental): **zero ocorrências de código**. A única ocorrência de `hypothes*` em `src/` é `hypothesize_tool_material()` (ver F2-11).
- `memory/learning_memory.py`: **inalterado**. `LearningMemoryRepository.record_outcome()` continua registrando pares observação-quantizada → ação com recompensa (biblioteca tabular contexto→ação, validada por 3 sucessos); o sinal continua sendo `reward = score − previous_score` do avaliador (`engine/episode.py:838`, região não tocada pelo diff).
- Os commits que tratam do tema são só documentação: `899bd6d7` ("docs(audit): distinguish lifetime learning from evolution", 105 linhas, só `audit-notes/audit-update-lifetime-learning-neural-plasticity-evolution-2026-12-07.md`) e `d00cf998` (hipóteses). Documentam a lacuna; não implementam nada.
- O MASTER-PLAN (§4.5 e Fase 3, item 1) promete "Distinguir memória externa, recuperação, plasticidade durante a vida e evolução genética" e "Implementar hipótese/predição/intervenção/revisão" — na Fase 3, que **não foi iniciada** (nenhum commit de implementação de Fase 3 nos 80 commits).

### Consequência

A distinção central da 1ª auditoria continua válida sem nenhuma atenuação: a evolução evolui os pesos, não a capacidade de aprender. Nenhuma das 8 fases do plano, como executadas até aqui, introduz plasticidade — e a Fase 0, por desenho, não poderia introduzir.

---

## F2-11 — Formação e revisão de hipóteses, experimentação, transferência

**Classificação: PENDENTE.**

### Main

- Não existe nenhum tipo, módulo ou ciclo de hipótese. O único vestígio é `hypothesize_tool_material()` (`memory/semantic_knowledge.py:248`): uma consulta que devolve `{"hypothesis": f"{tool} pode destruir {material}", "supported": ..., "confidence": ..., "provenance": ...}` a partir de relações `can_destroy` já registradas. É uma leitura com rótulo de hipótese, não um ciclo predição → intervenção → revisão: não há predição registrada antes do teste, nem refutação, nem revisão.
- Transferência: `curriculum/novel.py` exige fase-fonte com início, chegada e obstáculo; os testes de transferência são 8 estruturais e 0 comportamentais (1ª auditoria, §8.3).

### Branch de correção

- `memory/semantic_knowledge.py`: **inalterado** — `hypothesize_tool_material()` é byte-idêntico, inclusive o docstring "Forma hipótese contextual; evidência não vira regra universal".
- `curriculum/novel.py`: **inalterado**. `curriculum/skills.py` mudou apenas para carregar `InterfaceContract` (F2-09), não para transferir comportamento.
- Nenhum novo tipo `Hypothesis`, nenhum ciclo predição/intervenção/revisão, nenhum teste de ciclo de vida de hipótese em `src/` ou `tests/` da branch (`git grep -i hypothes` em `src/` na branch retorna só as 2 linhas de `semantic_knowledge.py:248,257`).
- O MASTER-PLAN (§4.5) especifica o ciclo completo — "observação → pergunta/hipótese → predição registrada antes do teste → intervenção → consequência observada → atribuição com incerteza → confirmação, restrição, refutação ou suspensão" — e o critério global 10 ("Hipóteses podem ser testadas, restringidas e refutadas sem apagar evidências") continua sem nenhuma validação comportamental.
- O commit `d00cf998` ("docs(audit): document autonomous experimentation and hypothesis gaps", 123 linhas, só documentação) e o `audit-update-autonomous-experimentation-hypotheses-curiosity-2026-12-07.md` mapeiam a lacuna. O plano a coloca na Fase 3, não iniciada.

---

## F2-12 — Conhecimento herdado: aceitar ≠ compreender ≠ usar

**Classificação: PENDENTE.**

### Main (1ª auditoria, invariantes 4–6)

- Sem imposição explícita de rota, mas: o mapa herdado alimenta o cérebro com features direcionais; `LearnedSkillSensor` e os sensores semânticos alimentam o cérebro automaticamente, sem exame; o aceite de mapa vira features automaticamente; não há estágio "aceito mas não usado" para o semântico.

### Branch de correção

- **Nada no fluxo de herança semântica mudou.** `memory/semantic_knowledge.py` e `memory/semantic_memory.py` estão inalterados:
  - `SemanticKnowledgeMemory.features()` soma `_inherited_relations` (carregadas no construtor a partir de payloads herdados, `semantic_knowledge.py:31-36`) ao agregado da tabela inteira, sem filtro de origem, fase ou experimento e sem nenhum passo de aceite/compreensão — a relação herdada vira número na observação do cérebro no momento em que a memória é construída.
  - `SemanticMemory.query()` soma `_inherited_contexts` ao agregado do contexto, também sem aceite.
- **O que mudou de vizinho (não é aceite):** as guardas de namespace (F2-13) impedem herdar de **outro experimento**, e o replay coletivo continua inerte por contradição (F2-02) — ou seja, a herança não vira ordem **por dois mecanismos que se anulam e por uma guarda de origem**, não por uma decisão de uso do indivíduo. A 1ª auditoria já alertava exatamente para isso: "não por decisão arquitetural única".
- `engine/individual_map.py` está **inalterado**: o mapa individual herdado (incluindo a célula-objetivo registrada na vitória, `engine/episode.py:1291-1346` na main — região não tocada pelo diff) continua alimentando o cérebro com extents/densidades direcionais. A recomendação de excluir/marcar a célula-objetivo não foi implementada; este ponto é interface com as frentes 1 e 3 e não é reclassificado aqui.
- Não existe, na branch, nenhum estado "aceito mas não usado", nenhum teste de "cérebro com herança vs. sem herança" e nenhuma distinção entre receber, aceitar, compreender e usar no caminho semântico — as quatro distinções que o MASTER-PLAN (§2) declara inegociáveis.

---

## F2-13 — Isolamento entre experimentos (lado memória)

**Classificação: PARCIAL.**

### Main

- Isolamento por diretório/gerenciador; `experiment_id` não existia em `memory/`, `persistence/` nem `engine/episode.py`.

### Branch de correção

- Guardas de namespace implementadas em todos os bancos de memória (detalhe em F2-07, item 2): `CollectiveMemory`, `WorldKnowledgeMemory` (main + chat), `CollectiveExperienceDeposit` (via `ensure_experiment_namespace`), `PopulationMemoryManager` (herança + slots individuais), `EpisodeMemoryRepository`, repositórios de checkpoint e de indivíduo. Abrir um banco de outro experimento levanta `ValueError`/`PersistenceError`; importar/exportar entre experimentos é recusado.
- `EpisodeRunner` aceita `experiment_id`, configura o contexto de eventos do `World` e só ativa `require_context = True` quando há `experiment_id` (`episode.py:149-155`); `CoreService` propaga `experiment_id` ao coordenador, às memórias e ao repositório episódico.

### Limitações

- **`experiment_id` é opcional em todos os construtores** (`str | None = None`). O uso standalone sem identidade continua possível em todas as classes — o módulo 00-21 registra isso ("Uso standalone sem identidade continua possível"). O isolamento é uma propriedade do fluxo gerenciado, não do tipo.
- **Válvulas `allow_legacy*`:** `allow_legacy=True` (checkpoints, episódios) e `allow_legacy_namespace_adoption=True` (o `CoreService` usa essa válvula ao abrir `world-knowledge.sqlite3`) permitem adotar bancos legados sem identidade. Legítimas para migração, mas são o caminho pelo qual o isolamento pode ser contornado sem violar nenhum teste.
- `require_context` só é ativado quando `experiment_id is not None`; produtores fora do fluxo gerenciado continuam podendo publicar sem contexto (o módulo 00-19 registra: "não ativado globalmente; o fluxo real não recebe `experiment_id` uniformemente").

---

## 7. Novos problemas e riscos introduzidos pela correção

Nenhuma **regressão comportamental comprovada** nesta frente: nenhum comportamento que funcionava na main foi quebrado pelos 80 commits, nos arquivos verificados. Os três itens abaixo são **riscos novos** criados pelas próprias correções — não regressões de comportamento anterior:

1. **Correlação decisão→ação quebrada justamente no caso que mais importa (observabilidade).** `decide()` gera `decision_id` para a decisão neural, mas `_track_selected_action()` recebe `decision_id=None` para ações replayadas (`episode.py:1194-1196` e `1233-1235`), com o comentário "Só correlaciona a mesma tupla devolvida por `decide()`". O evento `memory.action_replayed` carrega `action_id` + `record_id`, mas não o `decision_id` da decisão neural sobreposta. Para responder "qual decisão neural foi substituída por qual registro de memória" é preciso reconstruir por tick/episódio — a trilha de auditoria que o commit `52978511` se propõe a criar tem um buraco exatamente na substituição.
2. **`close()` agora levanta exceção (mudança intencional de comportamento).** `WorldKnowledgeMemory.close()` passou a levantar o erro de flush em vez de engoli-lo (commit `ebe3b979`). É a correção certa contra o descarte silencioso — mas qualquer chamador que assumia `close()` infalível (o padrão da main) agora pode propagar exceção em desligamento. Não há teste de chamador para esse caminho.
3. **Válvulas `allow_legacy*` como superfície de contorno do isolamento.** `allow_legacy=True` e `allow_legacy_namespace_adoption=True` são parâmetros legítimos de migração, mas transformam a guarda de namespace (F2-13) numa política opt-in por chamada. O `CoreService` já usa as duas válvulas no fluxo principal. Sem um teste ou uma métrica de "quantas aberturas usaram a válvula", o isolamento pode degradar silenciosamente para o estado da main.

Item menor, de higiene: em `reset()`, `fresh._unhandled_collective_messages` recebe **a mesma lista** (`episode.py:2463`), não uma cópia — o mesmo padrão das outras listas de estado compartilhado. Dois runners da mesma linhagem passam a appendear na mesma lista; o efeito prático é pequeno (a lista só cresce por ingestão), mas o aliasing é real.

---

## 8. Testes e evidências — o que foi executado

### Testes executados por esta auditoria (não destrutivos)

Ambiente: worktree temporária em `/tmp/nlg-cmp-front2` (branch de correção, HEAD `004c4e9a`, removida após a execução), venv temporária em `/tmp` com pytest 9.2.0, `PYTHONPATH=src`, sem tocar em bancos históricos ou experimentos persistentes. O clone `~/workspace/nlg-audit-compare` não foi modificado.

| Subconjunto | Resultado |
|---|---|
| Branch — `test_replay_policies.py`, `test_collective_chat.py`, `test_event_envelope.py`, `test_episode_memory_repository.py`, `test_world_knowledge_failure_recovery.py`, `test_event_failure_journal.py`, `test_interface_contracts.py`, `test_snapshot_interface_contracts.py` | **120 passed em 4,52 s** |
| Main — `test_replay_policies.py`, `test_collective_chat.py`, `test_episode_memory_repository.py` (mesmos arquivos que já existiam na main, para comparação) | **67 passed em 1,51 s** |

A suíte completa **não** foi executada por esta frente (mesmo limite da 1ª auditoria). Os números "N passed" citados nos módulos 00-x são alegações dos documentos e não foram revalidados aqui, exceto o subconjunto acima.

### Sonda executada (replay coletivo inerte — F2-02)

Reproduzida na worktree da branch, com SQLite em diretório temporário: registro `validated` por duas fontes, com `state`/`action` na evidência, devolve payload sem `state`/`action` em `query_for_agent()` e `MemoryReplayPolicy.select_action()` devolve `None`. Comportamento **comprovado**, não inferido de leitura.

### O que os testes provam — e o que não provam

- **Provam:** o envelope de evento com identidade/proveniência; a rejeição de namespace incompatível; a validação estrutural de `record_json`; a preservação de mensagens desconhecidas; o `PartialCommitError`; o journal de despacho com retry; o contrato de interface em snapshots; e o comportamento especificado das políticas de replay (distância 0, unanimidade, filtros).
- **Não provam:** que a substituição por replay seja arquiteturalmente correta (os testes travam a especificação atual); que o ciclo de aceitação exista (não há subsistema para testar); que haja aprendizagem em vida ou hipótese (não há código); que a recuperação sobreviva a um crash real entre arquivos (não há teste de crash/reinício); que o isolamento se mantenha quando as válvulas `allow_legacy*` são usadas.
- **Lacuna de integração:** continua sem existir teste que execute percepção → decisão neural real → ação → consequência observada → memória → nova decisão influenciada pela memória em loop fechado com cérebro não-scriptado (1ª auditoria, §8.3). Os testes de replay usam políticas isoladas com observações fabricadas, não o `decide()` ponta a ponta.

---

## 9. Avaliação do plano mestre e da sequência (nesta frente)

- **O plano descreve corretamente o que falta.** O MASTER-PLAN (§4.4 ciclo de aceitação, §4.5 ciclo de hipótese, Fase 3 item 1 "Distinguir memória externa, recuperação, plasticidade durante a vida e evolução genética") nomeia os subsistemas certos, e o §10 registra honestamente que o ciclo de aceitação "continua reservado à Fase 2".
- **A execução da Fase 0 é real, mas é só a fundação.** Os 31 módulos entregam contratos, namespaces, proveniência e observabilidade de falhas — o trabalho que permite *detectar* os problemas desta frente. Nenhum deles *resolve* os problemas de decisão/aprendizagem, porque esses pertencem às Fases 2–3, que não começaram. O portão da Fase 0 continua aberto após duas revalidações (00-17, 00-23) e 8 módulos foram implementados depois da última revalidação sem nova revalidação — ou seja, nem a fundação foi declarada fechada.
- **A ordem tem um acerto e um erro para esta frente.** Acerto: isolar e instrumentar antes de construir o ciclo de aceitação (a Fase 2 sobre uma memória sem identidade seria pior). Erro: a Fase 0 consumiu 31 módulos e 80 commits sem tocar em **nenhum** mecanismo de decisão/aprendizagem — e o plano não tem um marco intermediário que prove, antes da Fase 3, que memória como entrada funciona. O risco é chegar à Fase 3 com uma memória perfeitamente rastreável que continua substituindo a decisão.
- **O plano não contempla plasticidade como pré-requisito.** A Fase 3 é descrita como "Aprendizagem, hipótese e transferência", mas a plasticidade em vida — sem a qual hipótese e transferência não têm onde se apoiar — aparece como item 1 da fase, não como componente de primeira classe anterior a ela. A 1ª auditoria já recomendava plasticidade antes da Fase 3; a branch não avançou nisso nem em documentação de desenho (só em documento de lacuna).

---

## 10. Recomendações objetivas (próximo passo, nesta frente)

1. **Resolver a contradição do replay coletivo antes de qualquer coisa (P0, decisão arquitetural, não código).** Ou o replay coletivo passa a receber um formato de evidência sanitizado que `select_action()` possa usar (ex.: `state`/`action` sob `access_class=individual` com proveniência, nunca via payload público), ou `MemoryReplayPolicy` sai do caminho de `decide()`. Manter os dois mecanismos se anulando é pior que qualquer uma das duas decisões — e a sonda desta auditoria pode virar o teste de regressão que trava a decisão tomada.
2. **Memória como entrada, não como substituição (P0, arquitetura).** Definir um modo em que a memória devolve um conselho com confiança como *features* da observação (ou veto explícito registrado), e fazer dele o padrão; a substituição passa a exigir justificativa registrada. Sem isso, F2-01/F2-03/F2-04 não saem de PENDENTE por mais módulos 00 que existam.
3. **Corrigir a correlação decisão→ação do replay (P1, observabilidade).** A ação replayada deve carregar o `decision_id` da decisão neural sobreposta (ou um `superseded_decision_id`), para que `memory.action_replayed` responda sozinho à pergunta de auditoria.
4. **Tornar o aceite durável antes da Fase 2 crescer (P1, persistência).** Persistir `_accepted_collective_semantic_message_ids` / `_interpreted_collective_message_ids` (e a recusa semântica, hoje sem registro) no banco do indivíduo; sem isso, o ciclo de aceitação nasce sem memória.
5. **Fechar o `transition-evidence` no ciclo de aceitação (P1, comportamento).** A evidência agregada deve ficar pendente para exame do indivíduo em modo contínuo, como já acontece com as mensagens semânticas — hoje é o único caminho que incorpora sem aceite.
6. **Plasticidade em vida como componente de primeira classe, antes da Fase 3 (P1, arquitetura).** Definir o mecanismo (ex.: atualização de pesos por erro de predição próprio dentro do episódio) com seu próprio teste de portão; sem ele, a Fase 3 continuará sendo evolução + replay com outro nome.
7. **Persistir o journal do `EventBus` e o de operações (P2, recuperação).** O journal em memória só vale se sobreviver ao crash que ele existe para diagnosticar; hoje o chamador tem de armazená-lo manualmente e nada verifica se isso acontece.
8. **Incluir `runs/` no backup padrão e fsync nos prefabs (P2, persistência).** Dois defeitos comprovados da 1ª auditoria, fora da Fase 0, sem nenhum commit nas duas branches.
9. **Medir o uso das válvulas `allow_legacy*` (P2, governança).** Contador/métrica de aberturas com válvula no fluxo gerenciado; sem isso, o isolamento de F2-13 pode regredir sem nenhum teste falhar.

---

## 11. Veredicto final (Frente 2)

**A branch evoluiu a memória como sistema de registro; não evoluiu a memória como parte da inteligência.**

O que melhorou de verdade: a memória agora tem identidade por experimento, proveniência de decisão/ação, validação estrutural de registros episódicos, journal de operações com commit parcial explícito, preservação de mensagens desconhecidas e episódios finalmente persistidos no serviço. É trabalho real, bem testado no que cobre, e muda o diagnóstico de "não sabemos o que aconteceu" para "sabemos o que aconteceu".

O que não mudou nada: o cérebro não aprende dentro da vida; a memória substitui a decisão neural quando o replay dispara (e o replay coletivo nem sequer funciona, por contradição interna); a evidência coletiva é incorporada sem aceite; não existe hipótese, nem ciclo de aceitação, nem transferência comportamental. Tudo isso está documentado como lacuna — em `audit-update-*` e no MASTER-PLAN — mas documentar a lacuna não é fechá-la, e nenhum dos 80 commits implementa as Fases 2–3.

Respondendo à pergunta central da missão, para esta frente: **estamos adicionando camadas de validação e proteção sobre uma estrutura que continua limitada.** As camadas são boas e necessárias — sem elas, nem saberíamos medir o que falta — mas nenhuma delas elimina as limitações arquiteturais da decisão e da aprendizagem. O próximo passo que importa não é mais um módulo 00: é decidir o destino do replay, tornar a memória uma entrada do cérebro, e dar ao cérebro a capacidade de mudar dentro da vida. Até lá, o NeuralLinkGame continua sendo um executor A→B com uma memória cada vez melhor instrumentada — não um motor que aprende.

---

## Apêndice — Evidências por arquivo

| Tema | Main | Branch de correção |
|---|---|---|
| `decide()` / replay | `engine/episode.py:1079-1192` | `engine/episode.py:1117-1255` (retornos de substituição em `:1213` e `:1251`) |
| Políticas de replay | `memory/decision.py:29-88, 90-160` | **inalterado** |
| Sanitização coletiva | `memory/collective_memory.py:601` (`query_for_agent`), `_agent_safe_payload` | **inalterado** (só namespace no diff) |
| Ingestão coletiva | `engine/episode.py:1633-1762` | `engine/episode.py:1740-1870` (desconhecidos preservados `:1806-1811`; `transition-evidence` direto `:1850-1870`) |
| Aceite semântico | `engine/episode.py:251-258` (sets em memória) | `engine/episode.py:272-273, 1714-1740` (mesmos sets; sem persistência) |
| Cérebro | `domain/brain.py:56-57` (`SCHEMA_VERSION = 1`), `:155` (`mutate`) | **inalterado** |
| Hipótese | `memory/semantic_knowledge.py:248` (`hypothesize_tool_material`) | **inalterado** |
| Agregado semântico (A18) | `memory/semantic_memory.py:88-93, 112-146`; `memory/semantic_knowledge.py:264` (`features`) | **inalterados** |
| Proveniência de eventos | `engine/events.py` (sem `AccessClass`/proveniência) | `engine/events.py` (`AccessClass`, `WorldEvent.provenance`, `DispatchFailure`, `retry_failed`) — commit `52978511` |
| Namespace de experimento | inexistente | `memory/experiment_namespace.py` (novo); `CollectiveMemory`, `WorldKnowledgeMemory`, `PopulationMemoryManager`, `EpisodeMemoryRepository`, checkpoints |
| Registro episódico | `persistence/experience_repository.py` (schema 1) | schema 2, `_validate_record_json`, `_validate_loaded_experiment` — commits `4af25325`, `75854aec` |
| Episódios no serviço | `service/core_service.py:931-951` (sem `episode_memory_repository`) | `CoreService._build_coordinator` injeta `EpisodeMemoryRepository` — módulo 00-22 |
| Contrato semântico | inexistente | `domain/interface_contract.py` (novo, 97 linhas); uso em `body_profile.py`, `individual_snapshot.py`, `skills.py` |
| Commit parcial / journal | inexistente | `memory/world_knowledge.py` (`PartialCommitError`, `world_knowledge_operations`, `operation_status`); `engine/events.py` (journal em memória) |
| Backup / prefabs | `persistence/backup.py:18-21` (sem `runs/`); `persistence/prefab_repository.py:99-140` (sem fsync) | **inalterados** |
| Docs de lacuna (sem código) | — | `d00cf998` (hipóteses), `899bd6d7` (plasticidade), `a5a8bca1` (transferência), `347ae8f4` (atenção/decisão) — só `audit-notes/` |

## Limites desta frente

- A suíte completa não foi executada; apenas o subconjunto de 8 arquivos da branch (120 testes) e 3 arquivos da main (67 testes). Contagens "N passed" dos módulos 00-x são alegações dos documentos.
- Vazamento de B, mapas herdados com célula-objetivo e penalidades de exploração são tratados pelas frentes 1 e 3; aqui aparecem só onde tocam memória/decisão (F2-02, F2-12, §7).
- Nenhum teste em aparelho Android, benchmark físico ou experimento de aprendizagem foi executado.
- A causa do truncamento do MASTER-PLAN em `74f9aeed` não foi investigada por esta frente (já registrada na 1ª auditoria).
