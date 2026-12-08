# Auditoria independente — Arquitetura, integração e riscos

**Fatia:** arquitetura, integração e riscos (não cobre exaustivamente vazamento de B, memória coletiva nem validação científica — essas são outras fatias).
**Repositório:** `Kyra2214/NeuralLinkGame`
**Base auditada (main):** `962c421b` — "Corrige nascimentos escalonados que nunca viravam membros ativos (#23)"
**Branch de comparação:** `origin/fix/key-door-chat-stall-audit-2026-12-07` (80 commits à frente da main; merge-base = `962c421b`)
**Data da auditoria:** 2026-12-08
**Método:** somente leitura. Clone próprio em `/tmp/nlg-arch`; leitura de código, do plano mestre (obtido via `git show` da branch fix, pois **não existe na main**), dos `audit-notes/` da main e da branch fix, de `docs/STATUS.md` e `docs/ARCHITECTURAL_PENDING_STATUS.md`, e comparação de diffs `main...fix`.
**Limitação relevante:** o sandbox desta auditoria não tem `pytest` (`python3.12 -m pytest` → `No module named pytest`), portanto **nenhuma suíte foi executada aqui**. Contagens de testes citadas abaixo são as declaradas nos documentos (ex.: 662 testes em CI no commit `ad11534`, 2.281 na branch fix segundo o plano) e não foram revalidadas. Conclusões são de inspeção estática de código + documentos.

---

## 0. Resumo executivo

A arquitetura real é um sistema **amplo, modular na superfície e acoplado no centro**. Existem pacotes separados (`core`, `domain`, `engine`, `evolution`, `memory`, `persistence`, `service`, `cooperation`, `curriculum`, `lab`), protocolos em `contracts.py` e uma disciplina explícita de crescimento append-only da observação. Isso é bom e deve ser preservado.

Mas os contratos fundamentais da Fase 0 **não existem como mecanismo vinculante na main**: o cérebro recebe um `tuple[float, ...]` posicional sem esquema, versão ou classe de acesso; o mundo emite eventos como `dict` sem envelope, identidade ou classificação; e o segredo de B é protegido por um *opt-in* de configuração + sanitização feita pelo chamador (o exemplo A→B), não por uma barreira no limite cérebro–mundo. O plano mestre identifica exatamente esses problemas — o diagnóstico está correto — mas a execução está presa na Fase 0 há 31 módulos incrementais sem fechar o portão, enquanto a main sequer contém o plano.

Os três riscos de integração mais graves, todos verificáveis no código da main:

1. **`EpisodeRunner.decide()` permite que memória replay substitua a ação neural** (`engine/episode.py:1079-1192` + `memory/decision.py`). Conhecimento herdado vira ordem executada, não conselho — viola o invariante 4 do próprio plano.
2. **O sinal de aprendizagem é o delta de um score moldado pelo avaliador** (`engine/episode.py:838`, `domain/scoring.py`). Inatividade −50, pressão de exploração −10 e recompensa de descoberta +2 são decididos pelo motor; o agente otimiza a moldagem, não a missão.
3. **Seis armazenamentos de memória sobre vários arquivos SQLite sem protocolo transacional entre eles na main** (`memory/` + `persistence/`), enquanto a atomicidade plena foi adiada para a Fase 6 — depois das fases que constroem sobre essa memória.

**Veredicto antecipado (detalhado na §8):** o plano, como está, produz um resolvedor A→B melhor e mais íntegro — não um motor de inteligência geral. O gargalo não é a falta de fases, é que o cérebro é um MLP feedforward de dimensionalidade fixa, sem plasticidade em vida, e a "aprendizagem" é evolução entre gerações + replay tabular. Nenhuma das 8 fases muda esse fato.

---

## 1. Mapa da arquitetura real (main, `962c421b`)

### 1.1 Inventário por pacote

| Pacote | Arquivos / tamanho | Papel real | Acoplamento observado |
|---|---|---|---|
| `core/` | 9 arquivos | coordenadas, erros, orçamento de execução, limite de memória, aleatoriedade, logging | Baixo; utilitários puros. Bom. |
| `contracts.py` | 109 linhas | `Component`, `IndividualPort`, `ObservationSource`, `ActionReceiver`, `ScenarioBehavior`, `WorldPort`, `BrainPort`, `BrainRepository`, `PhaseRepository` | Protocolos `runtime_checkable`, mas rasos (ver §2). |
| `domain/` | ~30 arquivos | corpo, cérebro, sensores, interações, objetivos, scoring, snapshots, fases | `brain.py` (MLP), `sensors.py` (717 linhas), `scoring.py`, `individual.py`, `individual_snapshot.py`. |
| `engine/` | 20 arquivos | mundo, episódios, física, runner, cenários, eventos, mapas | **`episode.py` tem 2.389 linhas e ~60 métodos — classe-deus.** `world.py` é pequeno (114 linhas) e limpo. |
| `evolution/` | 20 arquivos | população, seleção, reprodução, avaliação, coordenação, curiosidade, planejamento, exploração | `coordinator.py` (711 linhas) é o segundo centro de gravidade. |
| `memory/` | 11 arquivos | coletiva, populacional, semântica, mundo, aprendizagem, decisão, depósito | **6+ armazenamentos sobrepostos** (ver §5.2). `population_memory.py` 1.387 linhas, `collective_memory.py` 1.153, `world_knowledge.py` 1.034. |
| `persistence/` | 17 arquivos | repositórios SQLite/JSON, atomicidade, backup, migrações, recuperação | `atomic_publish.py`, `run_recovery.py` existem, mas sem protocolo multi-DB (ver §4.3). |
| `service/` | 5 arquivos | fachada JSON (`core_service.py` 1.167 linhas, ~50 handlers), `android_entry.py` (28 linhas), `live_run.py`, `grid_phase.py` | **`CoreService` é a segunda classe-deus.** |
| `cooperation/` | 3 arquivos | codec, time, papéis | Codec empacota vetores; sem semântica de mensagem. |
| `curriculum/` | 10 arquivos | progressão, variantes, generalização, novidade, orquestração | Infraestrutura de variantes; eficácia não demonstrada (STATUS.md). |
| `lab/` | 11 arquivos | benchmarks, observabilidade, replay, pesquisa | Observabilidade existe; `analyze_experiment` usa `goal_position` (avaliador). |
| `android/` | Kotlin/Compose + Chaquopy 17.2.0, Python 3.13 embarcado | editor, telas, ponte JSON via `CoreBridge.kt` → `android_entry.handle_json` | JUnit em modo informativo/não-bloqueante no CI (STATUS.md). |
| `examples/` | 5 arquivos | `run_a_to_b_population.py`, `run_single_goal.py`, `run_reference.py`, `render_spatial_map.py` | **O exemplo A→B contém a sanitização de B** (ver §2.3). |

Total aproximado: ~33 mil linhas Python em `src/`, 168–170 arquivos de teste.

### 1.2 O fluxo real de um tick (o que o código faz, não o que os docs dizem)

1. `EpisodeRunner.observe()` → `_observe(ingest=True)` → **ingere mensagens coletivas antes de ler os sensores** (`engine/episode.py:359-373`).
2. `_compute_observation()` (`episode.py:375-406`): `agent.observe(world)` (sensores) → máscara opcional → codec cooperativo opcional → **concatenação posicional** de blocos extras (chat 3, mapa individual 20, oferta, publicação pendente 1).
3. `decide(observation)` (`episode.py:1079-1192`): cérebro feedforward → saídas extras (aceite de chat, publicação, modo de plano) → **replay de memória pode substituir a ação neural** (ver §4.1).
4. `step(action)` (`episode.py:525+`): `agent.act` → cenário → física → objetivos → `score_tracker.consume(eventos)` → penalidades (inatividade, pressão de exploração, planejamento) → `reward = score_delta` → `learning_memory.record_outcome(...)`.
5. Fim de geração: `EvolutionCoordinator.run_generation()` → `PopulationEvaluator` (ranking) → seleção/reprodução/mutação → checkpoint (`generation_checkpoint_repository.py`, `run_recovery.py`).

### 1.3 A fachada Android

`android/app/src/main/kotlin/com/neurallinkgame/app/CoreBridge.kt:25-32` chama `neural_link_game.service.android_entry.handle_json(projectRoot, request)`. `android_entry.py` tem 28 linhas e delega tudo a `CoreService.handle()` (`service/core_service.py:167-180`): despacho por string de método, com um lock global (`self._lock`), sem validação de esquema além de `params` ser dict. A mesma superfície expõe leitura (`_experiments_trajectory`, `_experiments_neural_activity`, `_experiments_observations`) e destruição (`_experiments_delete`, `_prefabs_delete`, `_bundles_import`) sem separação de capacidades. `_api_info` (`core_service.py:191-197`) devolve até `project_root`. Como o cliente é local e confiável (Chaquopy, no aparelho), isso é risco baixo hoje — mas é **ausência de fronteira de confiança**, não uma fronteira: qualquer chamador Kotlin futuro (ou qualquer JSON injetado) alcança o serviço inteiro, inclusive importação de bundles externos (`_bundles_import`, `_bundles_verify` existe, mas a verificação de proveniência do bundle não foi auditada aqui).

Contraponto positivo: `examples/render_spatial_map.py` é o padrão certo — abre o SQLite em `mode=ro`, declara-se "somente leitura" e "exclusivo do pesquisador". Esse padrão **não** é replicado como classe de acesso nos endpoints do `CoreService`.

---

## 2. Contratos fundamentais: o que existe e o que falta (Fase 0)

### 2.1 O que existe na main — e deve ser preservado

- **`contracts.py`**: protocolos existem e são usados (`BrainPort`, `WorldPort`, `IndividualPort`). `NeuralNetwork` implementa `BrainPort` (`domain/brain.py:57`).
- **Gate explícito de orientação a B**: `build_sensors_from_config(..., allow_goal_guidance=False)` (`domain/sensors.py:598-602, 656-665`) e `IndividualSnapshot.from_dict(..., allow_goal_guidance=False)` (`domain/individual_snapshot.py:132-142, 246-260`) recusam `goal_vector` / `proximity(goal)` sem autorização explícita da fase (`engine/phase_loader.py:50, 89-122` lê `metadata["allow_goal_guidance"]` e exige booleano).
- **Progresso binário**: `individual_progress()` (`evolution/evaluation.py:46-57`) retorna só `1.0/0.0` por conclusão — "nunca distância até B". `ranking_mode="stable"` (F1.A.3) usa chave reavaliável sem distância.
- **Penalidade de repetição suspensa por RuntimeError** (`domain/scoring.py:129-149`): contar visitas não prova improdutividade — decisão correta e explícita.
- **Crescimento append-only da observação**: comentário em `_compute_observation` (`episode.py:388-389`) — novas entradas sempre ao final para preservar o significado de cérebros herdados. Disciplina correta, mas frágil (ver §2.2).
- **Classificação de descoberta com validação independente**: `report_discovery()` (`episode.py:2000+`) exige `state/action/consequence` e segunda fonte para consolidar; a recompensa vai ao primeiro observador.
- **Memória coletiva append-only** (`memory/collective_memory.py`: "Registros e evidências são append-only; validações alteram o estado atual sem apagar o histórico").

### 2.2 O que falta — os contratos são nominais, não vinculantes

| Contrato do plano (§4) | Estado na main | Evidência |
|---|---|---|
| Envelope universal de evento/experiência (identidade, tick, ator, alvo, decisão, consequência, classe de acesso, versão) | **Ausente.** `WorldEvent` tem só `sequence/tick/name/payload: Mapping[str, Any]` (`engine/events.py:12-17`). `World.emit_event(name, payload)` (`engine/world.py:103-105`) aceita qualquer dict, sem identidade de experimento/episódio, sem classe de acesso, sem versão. | `engine/events.py`, `engine/world.py` |
| Contrato de decisão e ação (intenção/tentativa/aceitação/execução/efeito separados) | **Parcial.** `decide()` registra trace neural e `memory.action_replayed`, mas não há tipo "intenção" distinto de "ação executada" no envelope; o `step()` reutiliza a tupla de `decide()` por convenção de cache (`_last_decision_observation`). A branch fix adiciona correlação explícita tupla-decidida/tupla-executada (diff `episode.py`, módulo 0.08) — **não está na main**. | `engine/episode.py:525-544, 1079-1192` |
| Sensores/ações versionados semanticamente | **Ausente na main.** `SensorDescriptor` tem só `name/output_size/description` (`domain/sensors.py:19-23`). `BrainPort.decide(tuple) -> tuple` não carrega esquema, versão ou unidade. `sensor_layout()` (`episode.py:421-440`) "só descreve; não altera a observação" e admite que máscara/codec podem mudar a dimensão. A branch fix cria `domain/interface_contract.py` (`InterfaceContract` com `kind/version/width/semantics/unit/normalization/parameters/access_class`, incluindo `mission_secret`) e o pluga em `SensorDescriptor` — **não está na main**. | `domain/sensors.py`, `contracts.py:79-88`, diff fix |
| Memória/aceitação/proveniência (disponível→entregue→examinado→aceito→incorporado→recuperado→usado, revogável) | **Ausente como ciclo durável.** Não há enum/estados de aceitação no código da main; `_ingest_collective_messages` grava `transition-evidence` direto em `individual_memory.record_knowledge` no modo contínuo (ver §4.2). O plano (§10, módulo 0.16) admite a lacuna e a reserva para a Fase 2 — corretamente, mas ela existe. | `engine/episode.py:1633-1762` |
| Hipóteses/causalidade | **Ausente como subsistema.** Não existe módulo, tipo ou ciclo de hipótese no código; o único vestígio é `hypothesize_tool_material()` (`memory/semantic_knowledge.py:248`). | grep `hypothes*` em `src/` |
| Objetivos/planejamento | **Reduzido a navegação em grade.** Ver §4.4. | `engine/individual_planning.py`, `evolution/planning.py` |
| Integridade/recuperação/isolamento | **Parcial e dispersa.** Existe `atomic_publish.py` (rename/link sem sobrescrever), `run_recovery.py` (journal de geração), mas nenhum protocolo multi-DB; `experiment_namespace.py` **não existe na main** (só na fix). Isolamento é por diretório/manager, não por identidade obrigatória em cada registro. | §4.3 |
| Observabilidade/reconciliação | **Parcial.** `lab/observability.py` tem `trajectory`, `episode_observations`, `neural_activity`, `weight_changes`, `brain_diff`, `provenance`, `replay_spec`; `individual_diagnostics()` existe (`episode.py:1049`). Mas não há trilha universal observação→decisão→ação→evento→consequência→aprendizagem ligando os subsistemas — cada um registra o seu. `EventBus.dispatch_pending` (`engine/events.py`) chama handlers **sem try/except**: um handler que levante exceção aborta o despacho dos demais handlers daquele evento e propaga para `World.finish_step()`/`step()`. | `engine/events.py:52-63`, `lab/observability.py` |

### 2.3 O ponto arquitetural central: o segredo de B depende do chamador, não da fronteira

`GoalVectorSensor` existe e funciona (`domain/sensors.py:197-237`: direção + distância normalizada até B num raio de 8.0). `ProximitySensor` exclui B explicitamente no `nearest_target` (`sensors.py:239-284`), mas só porque o tipo `"goal"` foi filtrado ali. A proteção real é uma cadeia de três elos frágeis:

1. a fase não põe `allow_goal_guidance=true` no metadata;
2. o exemplo A→B sanitiza os sensores **depois** de construir o episódio (`examples/run_a_to_b_population.py:276-289` — remove `GoalVectorSensor`, ignora `"goal"` nos raios, filtra `"goal"` do proximity), com o comentário honesto "O destino existe para o motor verificar a vitória, mas não entra nas observações";
3. nada no `EpisodeRunner` ou no `BrainPort` verifica, no momento de `decide()`, se alguma dimensão da observação codifica B.

Ou seja: **qualquer outro executor, exemplo ou restauração de snapshot que não repita a sanitização vaza B por construção** — e `IndividualSnapshot.from_dict` aceita `allow_goal_guidance=True` como parâmetro de quem restaura. O plano classifica isso como P0 corretamente ("rota de API/configuração", sem vazamento demonstrado no fluxo padrão — confirma-se: no fluxo padrão auditado não há vazamento; `apply_progress_feedback`, o outro atalho, **não tem chamador em produção**, só testes — `domain/scoring.py:151-180` vs. grep de chamadores). Mas a correção certa não é "mais um gate em mais um construtor": é **eliminar a classe de sensor orientado a B do caminho do indivíduo** ou marcá-la `access_class="mission_secret"` no contrato e fazê-la falhar no `decide()`, não na configuração. A branch fix caminha nessa direção (módulo 0.24, "barreira vinculante de segredo de B"; módulo 0.25, classificação explícita de eventos), mas **a Fase 0 permanece aberta após 31 módulos** (plano §10) — o que indica que o portão, como especificado, não é fechável por acréscimo incremental.

---

## 3. Avaliação da ordem das 8 fases

Veredicto geral: **a ordem é defensável como dependência lógica, mas errada como ordem de execução** — por três inversões e um erro de granularidade.

| Fase (plano §5) | Avaliação | Veredicto |
|---|---|---|
| **0 — Regras, barreiras e contratos comuns** | Correta como primeira. Mas o escopo é impagável: 5 itens que incluem envelope universal, namespace, versionamento semântico, política transacional e invariantes de B. Resultado observável: 31 módulos incrementais (0.01–0.31) na branch fix e o portão **ainda aberto** (reavaliações 0.17, 0.23). Uma fase que não fecha após 31 unidades não é uma fase — é um programa paralelo sem critério de saída operacional. | **Manter em 1º, mas dividir.** 0a (fechável em semanas): barreira de B + envelope mínimo + namespace + `InterfaceContract` sensor/ação. 0b (versionamento/migração) vai para depois da Fase 1. O portão de 0a deve ser um teste de invariante executável, não uma revisão documental. |
| **1 — Percepção, decisão e interação** | Correta depois de 0. Depende dos contratos de sensor — sem eles, inventariar dimensões é só documentação. | **Manter.** Mas notar: a Fase 1 do plano **não é** a fase 1 do produto (ver §5.4 — colisão de numerações). |
| **2 — Experiência, memória e comunicação** | Correta depois de 1. **Mas depende de atomicidade que só vem na Fase 6.** A memória coletiva é multi-DB (heritage + chat + individuais + episódica + semântica); construir o ciclo de aceitação sobre persistência sem protocolo transacional é construir o 2º andar antes da fundação. O próprio plano põe "política de falhas observáveis e integridade transacional" como item 5 da Fase 0 e a implementação na Fase 6 — contradição interna. | **Mover o núcleo transacional mínimo para antes da Fase 2** (ver §3.1). |
| **3 — Aprendizagem, hipóteses e transferência** | Ordem lógica correta (hipótese antes de planejamento). **Mas é a fase com menos substrato existente e mais subestimada**: não há nenhum tipo de hipótese, nenhum ciclo predição→intervenção→revisão, nenhuma plasticidade em vida (ver §4.5). É, na prática, a construção de um segundo cérebro (o cognitivo) ao lado do MLP — e está orçada como uma fase entre outras. | **Manter a posição, ampliar o escopo explícito e dividir em 3a (ciclo de hipótese observável) e 3b (transferência controlada).** Sem isso, a Fase 4 planeja sobre nada. |
| **4 — Autonomia, agenda e planejamento temporal** | Depende de 3 (revisão de plano por evidência exige hipótese). Correta. Mas o "planejamento" atual é navegação em grade (ver §4.4) — a fase precisa primeiro definir o que é um plano fora de uma célula-alvo. | **Manter, após redefinir "plano".** |
| **5 — Ambientes abertos e cooperação** | Correta depois de 2–4. A cooperação depende do contrato de mensagem (Fase 2) e de papéis negociados (Fase 4). Risco: o catálogo de elementos (`domain/elements.py`, loader) já existe e o "fallback genérico observável" é o item mais difícil — sem ele, cada entidade nova volta a exigir lista fixa espalhada, que é exatamente o problema atual. | **Manter.** Exigir o fallback genérico como portão, não como item. |
| **6 — Atomicidade, recuperação e interface** | **Tardia demais.** Ver Fase 2 acima. Além disso, a reconciliação UI/serviço (item 3) já é um problema **hoje** (Android declara sucesso? STATUS.md registra o risco; `CoreService` cresceu sem contrato de reconciliação). Deixar interface para a penúltima fase garante divergência acumulada. | **Dividir: 6a (transacional mínimo + journal durável) antes da Fase 2; 6b (injeção de falhas + reconciliação UI) como trilha contínua a partir da Fase 1.** |
| **7 — Validação científica, escala e Android** | **Tardia demais e conceitualmente errada como "fase final".** O próprio plano §8 já ordena os testes de outra forma (invariantes → persistência → integração → executor real → …), ou seja, a validação é uma trilha, não uma etapa. Se a validação multi-seed com controles só chega no fim, as Fases 1–6 são construídas sem nenhuma medida de que funcionam — e o STATUS.md já admite: "testes unitários não comprovam aprendizagem, generalização, transferência". Android por último repete o padrão que gerou a divergência atual (JUnit não-bloqueante, sem aparelho). | **Dissolver a Fase 7 numa trilha contínua ("validação desde a Fase 0") + um marco final de consolidação.** Os controles (sem memória / com memória / com herança / mutação / seleção / acaso) devem existir antes da Fase 3, senão nada do que a Fase 3 medir será atribuível. |

### 3.1 Ordem proposta (mudança mínima, máximo efeito)

```
0a  Barreira de B + envelope mínimo + namespace + contrato sensor/ação   (portão executável)
0b  Trilha de validação: invariantes, controles, multi-seed              (contínua até o fim)
1   Percepção/decisão/interação (sobre 0a)
6a  Transacional mínimo: journal durável + escrita idempotente + 1 DB canônico por experimento
2   Experiência/memória/comunicação (sobre 6a)
3a  Hipótese/predição/intervenção/revisão (novo subsistema cognitivo)
3b  Transferência controlada (sobre 3a)
4   Autonomia/agenda/planejamento (redefinido: plano = sequência de hipóteses+ações, não célula-alvo)
5   Ambientes abertos/cooperação
6b  Injeção de falhas, recuperação, reconciliação UI/serviço
7   Consolidação científica + escala + Android em aparelho (marco, não fase)
```

O que muda de fato: **atomicidade antes da memória, validação desde o início, Fase 0 dividida em algo fechável**. O resto da sequência do plano está correto e não precisa de reordenação.

---

## 4. Riscos de integração entre módulos já implementados

### 4.1 [ALTO] Replay de memória substitui a decisão neural — herança vira ordem

`EpisodeRunner.decide()` (`engine/episode.py:1155-1192`): depois de computar a ação neural, se houver memória coletiva/episódica "validada" para o contexto, `select_action()` pode devolver `decision.action` e `decide()` **retorna a ação da memória em vez da ação neural**, emitindo só `memory.action_replayed`. `MemoryReplayPolicy` (`memory/decision.py:29-88`) e `EpisodicReplayPolicy` (`decision.py:90-160`) são conservadoras — `maximum_state_distance=0.0` por padrão (só estado exatamente igual; configurável via `EvolutionCoordinator(memory_replay_maximum_state_distance=...)`, `evolution/coordinator.py:61, 646-648`) e exigem unanimidade entre registros — mas a **arquitetura** é de substituição, não de aconselhamento. Não há registro de "o cérebro discordou e foi sobreposto" como decisão auditável distinta, nem um modo em que a memória seja apenas mais uma entrada sensorial. Isso viola o invariante 4 ("conhecimento herdado não se transforma em ordem ou rota obrigatória") e o princípio §2.3 do plano ("receber ≠ aceitar ≠ compreender ≠ usar") **no mecanismo**, ainda que os parâmetros atuais limitem o alcance. A branch fix adiciona proveniência ao replay (diff `episode.py`, módulos 0.29–0.30), mas não muda a substituição. **Correção arquitetural necessária:** memória entra como *entrada* (features/conselho com confiança) ou como veto explícito registrado; nunca como substituição silenciosa da saída neural.

### 4.2 [ALTO] Ingestão coletiva automática: receber = incorporar

`_ingest_collective_messages()` (`engine/episode.py:1633-1762`) é chamada automaticamente antes de cada decisão no modo `continuous` (`episode.py:359-373, 1084-1091`). Tipos conhecidos (`green-discovery`, `interaction-result`, `object-property`, `npc-dialogue`, `experience-note`) vão para `_collective_chat_knowledge` e `_interpret_collective_semantic_message`; `transition-evidence` é **gravado direto** em `individual_memory.record_knowledge(...)` (modo contínuo) ou vira overlay semântico (modo batch). Tipos desconhecidos caem no `continue` final (`episode.py:1743-1744`) — **descarte silencioso**, contra o invariante do plano ("tipo desconhecido não desaparece silenciosamente"; o plano §10, módulo 0.16, admite a lacuna e a deixa para a Fase 2). Não existe, na main, nenhum estado durável "disponível → examinado → aceito/rejeitado/adiado" por destinatário. Consequência: o "ciclo de aceitação" da Fase 2 terá de ser retrofitado sobre um caminho de ingestão que hoje incorpora por padrão — e os testes atuais validam o comportamento de incorporação, não o de escolha.

### 4.3 [ALTO] Memória multi-DB sem transação entre arquivos

Um experimento grava em: `heritage.sqlite3` + `chat.sqlite3` + um SQLite por indivíduo (`memory/population_memory.py:4-8, 623-632`), mais memória coletiva (`collective_memory.py`), episódica (`persistence/experience_repository.py: EpisodeMemoryRepository`), semântica e de aprendizagem — cada uma com seu `sqlite3.connect` próprio (212 ocorrências de `.commit()`/`.execute()` em `memory/` + `persistence/`). Não há protocolo de commit/rollback ou journal **entre** arquivos na main: `atomic_publish.py` cobre publicação de arquivo único (rename/link sem sobrescrever) e `run_recovery.py` cobre journal de geração, mas a escrita de uma experiência que toca chat + depósito + herança pode falhar no meio e deixar estado parcial sem detecção. O plano classifica isso como P0 (§3.1) e a branch fix trabalha nisso (módulos 0.21–0.31, journal de falhas do EventBus no 0.31) — **nada disso está na main**. Este é o principal argumento para antecipar a Fase 6a (§3.1): a Fase 2 vai ampliar exatamente a superfície que hoje não é atômica.

### 4.4 [MÉDIO-ALTO] "Planejamento" é navegação em grade, não planejamento

`IndividualPlanner` (`engine/individual_planning.py:96-224`): `declare()` escolhe uma célula-alvo a partir da ação neural e do modo; `assess()` verifica se a célula seguinte ficou mais perto do alvo (distância de Manhattan, `_distance`) e o `ContextualPlanning` (`evolution/planning.py:111-282`, `PlanIntent`/`PlanEvaluation`) pontua coerência. Não há busca, decomposição hierárquica, pré-condição/efeito, nem revisão de plano por evidência nova — há um **avaliador de movimento** que penaliza repetição (`aimless_repetition`, `episode.py:1008-1047`). A Fase 4, como escrita, pressupõe um planejador que não existe; construir autonomia sobre esse "planejador" é construir sobre o nome, não sobre o mecanismo.

### 4.5 [MÉDIO-ALTO] O sinal de aprendizagem é o score do avaliador

`reward = score_tracker.score - previous_score` (`engine/episode.py:838`) alimenta `learning_memory.record_outcome(observation, action, reward, ...)` com um conjunto fixo de efeitos (`collision.resolved`, `discovery.new`, `inactivity.penalty`, `exploration.pressure`, `objective.completed`, `episode.py:839-858`). O score inclui: descoberta +2 (`domain/scoring.py: ScorePolicy`), **inatividade −50 após 10 ticks parado** (`episode.py:712-730`, `distance < 1e-4 and not relevant_interaction`), pressão de exploração −10 por limiar (`evolution/exploration.py: ExplorationPressureTracker.penalty_per_threshold=-10`), penalidade de planejamento, e recompensas tardias de descoberta (`coordinator.py:170-217`, `apply_pending_discovery_rewards`). Três problemas: (a) a penalidade de inatividade pune espera/observação/investigação sem movimento — exatamente o que o invariante 7 proíbe tratar como desperdício (o código só isenta se houver "interação relevante" como evento; pensar sem agir não gera evento); (b) quem define o que é "descoberta" é o próprio `EpisodeRunner` (`report_discovery` chamado pelo motor em `episode.py:578-784`) — o avaliador define e recompensa a descoberta; (c) `LearningMemoryRepository` (`memory/learning_memory.py:18-193`) é uma biblioteca tabular contexto→ação com `VALIDATION_SUCCESSES = 3`, não plasticidade na rede. O agente aprende a maximizar a moldagem do avaliador. Isso não é um defeito de implementação — é a arquitetura de recompensa — e nenhuma fase a questiona.

### 4.6 [MÉDIO] Observação posicional sem esquema: a fragilidade semântica central

`_compute_observation` concatena blocos por posição; o cérebro interpreta por índice. A disciplina append-only mitiga **acréscimo** no fim, mas não remoção, reordenação ou mudança de significado de um bloco — e `sensor_layout()` não é vinculante. `NeuralNetwork.from_dict` (`domain/brain.py`) rejeita `schema_version != 1` e valida dimensões, mas dimensão igual ≠ semântica igual (o plano §4.3 diz exatamente isso). Consequência prática: herdar um cérebro entre configurações de sensor diferentes é silenciosamente inválido; o único mecanismo de proteção é a convenção. A branch fix ataca isso (`InterfaceContract`, testes `test_interface_contracts.py`, `test_snapshot_interface_contracts.py`), mas na main o problema está aberto — e é pré-requisito da Fase 3 (transferência), não detalhe.

### 4.7 [MÉDIO] EventBus sem isolamento de falha

`EventBus.dispatch_pending` (`engine/events.py:52-63`) executa handlers em sequência, sem `try/except`, sem journal (na main; o journal durável de falhas é o módulo 0.31 da branch fix). Um handler com defeito aborta o despacho restante e propaga a exceção para `World.finish_step()` → `EpisodeRunner.step()`. Como handlers são registrados por nome de evento (`subscribe(event_name, handler)`), qualquer subsistema pode inscrever-se em qualquer evento — não há classe de acesso nem barreira entre eventos operacionais e experiência aprendível. É um acoplamento implícito: o "contrato" entre produtores e consumidores de eventos é o nome da string.

### 4.8 [MÉDIO] Android: fachada sem contrato de reconciliação e CI não-bloqueante

`CoreService` cresce por acréscimo de handlers (~50) sem um contrato de versão de API por método (só `API_VERSION` global em `_api_info`). As telas Android (`LiveScreen.kt`, `ObservabilitySection.kt`, `LearningSection.kt`, `IndividualInspector.kt`) consomem trajetórias/ativações/pesos via JSON; não há teste de contrato Python↔Kotlin que falhe o CI se o formato mudar — e o JUnit/Kotlin roda com `continue-on-error: true` (STATUS.md). A divergência serviço/UI, listada como P1 no plano, já tem as condições criadas. Validar Android só na Fase 7 é aceitar anos de deriva silenciosa.

---

## 5. Complexidade desnecessária e duplicação

### 5.1 Duplicação real (mesma responsabilidade, dois+ donos)

| Duplicação | Onde | Efeito |
|---|---|---|
| Memória semântica ×2 | `memory/semantic_memory.py` (agregados de contexto) vs `memory/semantic_knowledge.py` (relações interpretadas + `hypothesize_tool_material`) | Dois modelos de "conhecimento", dois SQLite, nenhuma fronteira documentada entre agregado e interpretado. |
| Memória coletiva ×3 | `memory/collective_memory.py` vs `memory/world_knowledge.py` (espacial coletiva) vs `memory/population_memory.py` (`PopulationMemoryManager`: heritage + chat + individuais) | Três noções de "coletivo" com políticas de expiração/arquivamento distintas; `experience_deposit.py` é um quarto depósito (2+X). |
| Planejamento ×2 | `evolution/planning.py` (`ContextualPlanning`) vs `engine/individual_planning.py` (`IndividualPlanner`) | Dois planejadores sobrepostos; o segundo embrulha o primeiro com penalidade. |
| Objetivos ×2 | `domain/objectives.py` vs `engine/objectives.py` | Domínio e runtime do mesmo conceito separados sem contrato entre eles. |
| Replay/decisão | `memory/decision.py` (políticas) vs lógica de replay embutida em `EpisodeRunner.decide()` | A política é testável; a decisão de *substituir* a ação vive no runner, fora da política. |
| Descoberta | `report_discovery` no runner + classificador na memória coletiva + `apply_pending_discovery_rewards` no coordenador | Três donos do mesmo conceito; a recompensa tardia reescreve `history_item["score"]` e o episódio (`coordinator.py:170-217`). |

### 5.2 Complexidade que não paga o preço

- **`EpisodeRunner` (2.389 linhas) e `CoreService` (1.167 linhas)**: god classes que concentram, cada uma, ~5 responsabilidades do plano. O plano propõe contratos universais, mas os dois maiores acoplamentos são duas classes que ninguém propõe dividir. Dividir `EpisodeRunner` (observação / decisão / memória / chat / planejamento / publicação) é pré-requisito prático da Fase 1–2, não refatoração cosmética.
- **Cache de observação por identidade**: `_observation_key()` (`episode.py:341-352`) inclui `id(self.observation_mask)` e `id(self.cooperative_codec)` — invalidação por identidade de objeto, frágil e intestável por valor. Um esquema versionado da observação (§2.2) eliminaria o cache ad hoc.
- **Proliferação documental**: 46 documentos de auditoria consolidados no plano + 90 arquivos em `audit-notes/` na branch fix (40 só de módulos 0.x) + matriz de 25 fases em `docs/STATUS.md` + `AUDITS.md` (3.385 linhas) + `PROJECT.md` (2.305 linhas). A documentação de auditoria já é maior que o código que audita em vários subsistemas — e a main **não contém o plano mestre**, de modo que o documento que organiza tudo vive numa branch não mergeada. Risco concreto: decisões tomadas na branch fix sem merge viram conhecimento tribal.
- **Dois sistemas de numeração de fases**: as 25 fases do produto (`docs/STATUS.md`, fases 0–24) vs. as 8 fases do plano de correção (Fases 0–7). "Fase 1" significa duas coisas diferentes no mesmo repositório. Renomear as fases do plano (ex.: C0–C7, "correção") eliminaria uma fonte permanente de mal-entendido nas revisões de portão.

### 5.3 Complexidade que vale a pena (não simplificar)

- Protocolos em `contracts.py`; gate `allow_goal_guidance` explícito; progresso binário; append-only da observação e da memória coletiva; validação independente de descoberta; `ObservationMask` determinística por `sha256(seed:tick:member_id)`; `RunRecoveryJournal`; mapa espacial do pesquisador em modo somente-leitura. Tudo isso é custo justificado e deve ser preservado.

---

## 6. Problemas importantes NÃO contemplados no plano

1. **Robustez do cérebro (segurança numérica e deriva de pesos).** `NeuralNetwork.mutate()` (`domain/brain.py`) aplica ruído gaussiano sem limite de magnitude; `_validate_parameters` só exige finitude. Pesos podem crescer sem bound, saturar `tanh` e matar o gradiente de variação evolutiva — sem nenhum monitor de norma de pesos, saturação ou diversidade efetiva. Não há clipping, normalização de observação na fronteira do cérebro (só validação de finitude em `forward_with_trace`), nem "cérebro inválido" como estado diagnosticável. O plano fala de compatibilidade semântica, não de saúde numérica do cérebro.
2. **Deriva e esquecimento da memória.** Existe `MemoryRetentionPolicy` (`memory/decision.py:161-408`: `max_age_generations`, `max_records_per_context=100`, `minimum_confidence`), mas não há política de **revisão** (conhecimento refutado continua consultável? com que marca?), nem de expiração com arquivamento íntegro demonstrado nos caminhos reais — o plano cita expiração na §4.7, mas a expiração do chat (`_expire_collective_publications`, `episode.py:1848`) e a reutilização de arquivos individuais "só depois da consolidação confirmada" (`population_memory.py:4-8`) não têm teste de perda zero no fluxo gerenciado. Memória que só acumula, sem revisão, deriva para o viés da primeira experiência validada.
3. **Escalabilidade concreta.** `read_collective_messages(..., limit=10_000)` (`episode.py:1637-1641`) materializa até 10 mil mensagens por ingestão; `_episodic_replay_cache` carrega episódios inteiros (`query_episodic_memory(limit=100)`); trajetórias e exportações materializam volumes em memória (o plano §3.1 marca P2, mas nenhuma fase define limites, paginação ou orçamento por subsistema — `core/execution_budget.py` e `hard_memory_limit.py` existem, mas não estão ligados ao fluxo de memória/chat).
4. **Concorrência.** `CoreService` serializa tudo num lock global (`core_service.py:176`); `PopulationMemoryManager` abre SQLite com `timeout=30.0, isolation_level=None` (autocommit, `population_memory.py:38`) — ou seja, o lock do serviço é o único mecanismo de exclusão, e qualquer outro acesso (exemplo, CLI, replay) corre sem ele. Não há CAS/lock por experimento nem teste de corrida no fluxo gerenciado (o plano tem um `audit-update-concurrency-...` na branch fix, mas nenhuma fase o transforma em mecanismo).
5. **Observabilidade do cérebro como caixa-preta temporal.** `NetworkTrace` registra ativações por decisão, mas não há estado interno do cérebro entre ticks (o MLP é sem memória), nem trilha que ligue "por que esta ação" a "qual hipótese estava ativa" — porque não há hipótese ativa. A trilha de decisão do plano (§4.8) pressupõe componentes que não existem.
6. **Android como superfície de vazamento de informação do pesquisador.** `render_spatial_map.py` é corretamente restrito ao pesquisador, mas os endpoints `_experiments_trajectory` / `_experiments_observations` / `_experiments_neural_activity` expõem trajetória, observações e ativações a qualquer cliente JSON — sem distinção entre "o que o indivíduo sabe" e "o que o pesquisador vê". Hoje o único cliente é o app local; se a fachada for reutilizada (Termux, outro cliente), a distinção não existe no código. O plano trata Android como validação (Fase 7), não como fronteira de informação.
7. **Ausência de "mundo interno" do agente: atenção, memória de trabalho, linguagem.** Os `audit-update-*` da branch fix nomeiam atenção, memória de trabalho e compreensão de mensagem como domínios — mas no código não há nenhum: o chat é payload de string classificado por nome de tipo, e o codec cooperativo (`cooperation/codec.py`) empacota números, não significado. A Fase 5 (cooperação) pressupõe comunicação; sem um modelo de mensagem, cooperar é trocar vetores.
8. **Governança do próprio plano.** 80 commits não mergeados na branch fix, plano mestre ausente da main, portão da Fase 0 reavaliado 3 vezes sem fechar. Nenhuma fase prevê *merge, versionamento do plano e congelamento de escopo* — o risco de o plano virar um programa permanente sem fim é o maior risco de cronograma, e não está no plano.

---

## 7. Avaliação dos critérios de conclusão (plano §7, 20 itens)

Os 20 critérios são bons e estão corretamente ordenados por severidade (B primeiro, reprodutibilidade por último). Três problemas de avaliabilidade:

- **Critérios 1, 3, 4 e 7 (B, tipos desconhecidos, privacidade, semântica versionada) não são testáveis como escritos** sem o envelope universal e o `InterfaceContract` — hoje dependem de inspeção. Na main, nenhum deles passa; na branch fix, passam parcialmente (contrato de sensor existe; envelope universal, não).
- **Critérios 5, 6, 10 (aceitação, herança consultável, hipóteses refutáveis) pressupõem subsistemas inexistentes** — não há como "demonstrar" o que não foi construído. Deveriam ser marcados "não aplicável até a Fase 2/3", não "pendente".
- **Critério 18 (multi-seed, controles, incerteza) é o único que mede se algo foi aprendido** — e é o último. Como argued in §3, ele precisa virar pré-condição das Fases 3–5, não conclusão da Fase 7.

Os portões por fase (§5) são, em geral, bem formulados — exceto o da Fase 0 (não operacional: "nenhuma API genérica pode violar regra normativa" é uma propriedade universal, não um teste) e o da Fase 6 ("nenhuma operação declara sucesso após falha" — verificável só com injeção de falhas, que o plano não agenda até a própria Fase 6).

---

## 8. Opinião final: o plano leva a um motor de inteligência geral?

**Não, como está. Leva a um resolvedor A→B melhor, mais íntegro e mais bem instrumentado — o que é valioso, mas não é o objetivo declarado.**

As razões são arquiteturais, não de esforço:

1. **O cérebro é um MLP feedforward de dimensionalidade fixa** (`domain/brain.py: NeuralNetwork`, `SCHEMA_VERSION = 1`, sem recorrência, sem estado, sem plasticidade em vida). Toda "aprendizagem" acontece *fora* dele: evolução entre gerações (mutação gaussiana + seleção) e replay tabular de ações (`memory/decision.py`). Um motor geral precisa de aprendizagem *dentro* da vida do indivíduo; aqui, dentro de uma vida, os pesos são imutáveis.
2. **A interface cérebro–mundo é um vetor posicional** cuja semântica vive na configuração de sensores. Qualquer ambiente novo que exija um sensor novo muda a dimensionalidade e invalida os cérebros herdados — a não ser pelo append-only, que só funciona para acréscimos no fim e nunca para remoção ou reordenação. Generalização, assim, é variação de mapa da mesma família (`curriculum/novel.py: NovelPhaseGenerator` exige fase-fonte com início, chegada e obstáculo) — não missão desconhecida.
3. **O sinal de aprendizagem é o score do avaliador** (§4.5). O agente não aprende "o mundo"; aprende a maximizar descoberta/inatividade/pressão conforme definidas pelo motor. Trocar a missão sem trocar a moldagem não é generalidade.
4. **Hipótese, planejamento e comunicação são nomes sem mecanismo** (§2.2, §4.4, §6.7). Um motor geral precisa desses três como subsistemas de primeira classe; o plano os distribui como itens de fase sobre um executor que hoje só sabe mover-se numa grade e receber replay de ação.
5. **A ordem das fases protege a integridade, mas não cria a capacidade.** Mesmo com as 8 fases perfeitas, o resultado é o mesmo MLP + evolução + memória, com contratos melhores. Nenhuma fase introduz recorrência, plasticidade, atenção, memória de trabalho ou representação semântica do mundo — os ingredientes que separariam "resolvedor" de "motor".

### O que eu mudaria (em ordem de impacto)

1. **Estabilizar a interface cérebro–mundo com um latente fixo.** Cada tipo de sensor ganha um codificador próprio para um vetor latente de tamanho fixo; o cérebro vê sempre o mesmo tamanho. Sensores novos ganham codificadores novos; cérebros antigos continuam válidos. Sem isso, transferência é sorte.
2. **Plasticidade em vida como componente de primeira classe** (antes da Fase 3): o cérebro muda *durante* o episódio por erro de predição próprio, não só entre gerações. A evolução passa a evoluir a *capacidade de aprender*, não só os pesos.
3. **Trocar o sinal de aprendizagem**: recompensa externa só por conclusão de missão (binária, como `individual_progress` já faz); todo o resto vira sinal intrínseco gerado pelo próprio agente (erro de predição das suas hipóteses). Remove-se a moldagem do avaliador do caminho de aprendizagem — as penalidades de inatividade/pressão passam a ser *custos do ambiente*, não *recompensa de aprendizagem*.
4. **Memória como entrada, nunca como substituição** (§4.1): replay vira features/conselho com confiança; a decisão final é sempre do cérebro, e a divergência é registrada.
5. **Um único substrato de memória** (um envelope, um DB canônico por experimento, um ciclo de aceitação) em vez de seis armazenamentos — com o transacional mínimo antes da Fase 2 (§3.1).
6. **Dividir a Fase 0, antecipar atomicidade, dissolver a Fase 7 em trilha contínua** (§3.1) — e renomear as fases do plano para não colidir com as 25 fases do produto.
7. **Congelar e mergear o trabalho da branch fix**: o plano mestre e os 31 módulos da Fase 0 precisam existir na main (ou serem descartados explicitamente). O estado atual — main sem plano, fix com 80 commits — é o maior risco de governança do projeto.

### O que preservar sem tocar

Os protocolos de `contracts.py`; o gate explícito `allow_goal_guidance`; o progresso binário e o `ranking_mode="stable"` (que deveria virar padrão — hoje o padrão continua sendo `score`, `evolution/evaluation.py:195`); a suspensão explícita da penalidade de repetição; o append-only da observação e da memória coletiva; a validação independente de descoberta; o mapa espacial do pesquisador somente-leitura; e o rigor do plano em separar níveis de evidência (§2.4 — nunca declarar um nível superior com evidência de nível inferior). O diagnóstico do plano mestre está correto; o que falta é transformar diagnóstico em arquitetura executável — e reconhecer que, para um motor geral, falta um cérebro que aprenda em vida.

---

## 9. Tabela de achados (classificação)

| # | Achado | Severidade | Estado |
|---|---|---|---|
| A1 | Replay de memória substitui ação neural (`episode.py:1079-1192`, `memory/decision.py`) | Alta | Problema existente |
| A2 | Ingestão coletiva incorpora sem ciclo de aceitação; tipos desconhecidos descartados (`episode.py:1633-1762`) | Alta | Problema existente |
| A3 | Memória multi-DB sem transação entre arquivos; atomicidade adiada p/ Fase 6 (`memory/`, `persistence/`) | Alta | Problema existente |
| A4 | Segredo de B protegido pelo chamador, não pela fronteira (`sensors.py:197-237`, `run_a_to_b_population.py:276-289`) | Alta | Risco latente (sem vazamento no fluxo padrão) |
| A5 | Recompensa = delta de score moldado pelo avaliador; inatividade −50 (`episode.py:712-730, 838`) | Alta | Problema existente |
| A6 | Observação posicional sem esquema vinculante; `sensor_layout()` só descreve (`episode.py:375-440`) | Alta | Problema existente |
| A7 | Fase 0 com 31 módulos e portão aberto; plano mestre ausente da main | Alta | Risco de governança |
| A8 | Planejamento = navegação em grade + avaliador de movimento (`engine/individual_planning.py`) | Média-alta | Lacuna arquitetural |
| A9 | Nenhum subsistema de hipótese/causalidade (`hypothesize_tool_material` é o único vestígio) | Média-alta | Não implementado |
| A10 | `EventBus.dispatch_pending` sem isolamento de falha (`engine/events.py:52-63`) | Média | Problema existente |
| A11 | Seis armazenamentos de memória sobrepostos; planejamento/objetivos duplicados | Média | Complexidade desnecessária |
| A12 | `CoreService` god class; fachada JSON sem separação de capacidades nem contrato por método | Média | Risco de integração |
| A13 | Cérebro sem plasticidade em vida; pesos sem bound em mutação (`domain/brain.py`) | Média-alta | Não contemplado no plano |
| A14 | Fase 7 (validação/Android) como etapa final; JUnit não-bloqueante; sem aparelho | Média | Risco de integração |
| A15 | Dois sistemas de numeração de fases (25 do produto × 8 do plano) | Baixa-média | Risco de governança |
| A16 | `apply_progress_feedback` e `GoalVectorSensor` como APIs latentes sem chamador em produção | Média | Risco latente (devem ser removidos ou trancados no `decide()`) |
| A17 | Escalabilidade (ingestão de até 10k mensagens, cache episódico) e concorrência (lock global vs. SQLite autocommit) sem limites demonstrados | Média | Não contemplado no plano |

---

## 10. Fontes verificadas

- `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md` (631 linhas, **só na branch fix**, commit `004c4e9a`) — §§1–10 lidos integralmente; §10 (log dos módulos 0.01–0.31) lido até o fim.
- `audit-notes/module-01.md` … `module-12.md` (main, 1.791 linhas) — títulos e escopos.
- `docs/STATUS.md` (matriz das 25 fases, fotografia 2026-12-06, CI 662 testes em `ad11534`) e `docs/ARCHITECTURAL_PENDING_STATUS.md` (pendências, `phase_payload`, APIs públicas potenciais).
- Código (main `962c421b`): `contracts.py`, `domain/brain.py`, `domain/sensors.py`, `domain/scoring.py`, `domain/individual_snapshot.py`, `engine/world.py`, `engine/events.py`, `engine/episode.py`, `engine/individual_planning.py`, `evolution/evaluation.py`, `evolution/coordinator.py`, `evolution/planning.py`, `evolution/exploration.py`, `memory/decision.py`, `memory/learning_memory.py`, `memory/population_memory.py`, `memory/collective_memory.py`, `persistence/atomic_publish.py`, `persistence/run_recovery.py`, `persistence/experience_repository.py`, `service/core_service.py`, `service/android_entry.py`, `cooperation/codec.py`, `curriculum/novel.py`, `curriculum/generalization.py`, `examples/run_a_to_b_population.py`, `examples/render_spatial_map.py`, `lab/observability.py`, `lab/learning_analysis.py`.
- Diff `main...origin/fix/key-door-chat-stall-audit-2026-12-07`: 133 arquivos, +11.354/−162; novos `domain/interface_contract.py`, `memory/experiment_namespace.py`, 7 testes de contrato; `SensorDescriptor` com `InterfaceContract` na fix.
- Não executado aqui: suíte de testes (pytest ausente no sandbox); nenhum banco de dados foi modificado; nenhum arquivo do repositório foi alterado.
