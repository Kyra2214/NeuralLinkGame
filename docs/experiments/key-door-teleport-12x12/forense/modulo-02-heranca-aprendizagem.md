# MÓDULO 02 — HERANÇA E APRENDIZAGEM (Frente 2, prioridade máxima)

**Investigação forense — experimento 12×12 chave–porta–teleporte**
**Data da investigação:** 2026-12-09 · **Repositório:** Kyra2214/NeuralLinkGame
**Branch:** `experiment/key-door-teleport-12x12-2026-12-09`
**HEAD confirmado (remoto):** `e9843de99db7763c4feeec1f1762498379de50a2`
**Worktree examinado:** `~/workspace/nlg-experimento-12x12` (somente leitura)
**Resultados examinados:** `~/workspace/experimento-chave-teleporte-12x12/` (`results.json`, `results-individuals.jsonl`, `map.json`)

> **Nota de base (relevante para a validade da investigação).** No worktree local, o ponteiro
> da branch `experiment/key-door-teleport-12x12-2026-12-09` aponta para `04fd932d` (o merge
> de `main`), e não para `e9843de9`. Verificado por `git log`: `e9843de9` tem como pai
> exatamente `04fd932d`, e o `git diff 04fd932d e9843de9 -- src/` contém **apenas** a adição
> de `src/neural_link_game/examples/key_door_teleport_12x12.py` (277 linhas, nenhuma alteração
> em código de produção). Portanto o código de produção examinado no worktree **é** o código
> que rodou o experimento. Nenhum checkout, branch ou arquivo foi alterado nesta investigação.
> A memória coletiva original (`/tmp/nlg-12x12-memory/collective.sqlite3`) **não existe mais**
> (diretório tmpfs apagado); nenhuma inspeção de SQLite foi possível — ver §6 e §10.

> **Correção de premissa (importante).** O enunciado da tarefa diz "apenas 1 vitória, na
> geração 0, com cérebro aleatório; melhor score 142 (gen 0)". Os dados mostram que são
> **dois indivíduos diferentes**:
>
> | Indivíduo (gen 0) | Score | Chegou em B? | Chave? | Células visitadas | Descobertas novas |
> |---|---|---|---|---|---|
> | `population-7-individual-010` | **142** (melhor score) | não | não | 12 (só a coluna 0) | **106** |
> | `population-7-individual-001` | **38** (3º melhor) | **sim — único B** | sim (tick 105) | 22 (rota até B) | 29 |
>
> O score 142 **não** é o vencedor: é um "fazendeiro de descobertas" que caminhou pela
> coluna 0 coletando +2 por célula inédita e terminou com piso de score aos 122 ticks.
> O vencedor real (001) tem score 38 porque a vitória em si vale pouco no ranking
> comparado a 106 descobertas. Essa distinção é central para tudo o que segue: **o
> ranking premia novidade, não vitória** — e novidade, por construção, não é herdável.

---

## 1. Objetivo

Responder, com evidência de código e de dados, à pergunta central: **o conhecimento
adquirido por um indivíduo realmente chega aos descendentes e é utilizável por eles?**

Desdobramentos investigados: o que é herdado e o que é descartado entre gerações; se
mapas espaciais, estratégias, habilidades e experiências positivas/negativas são
transmitidos; se a memória coletiva é acessível aos descendentes; se o conhecimento
herdado é recuperado durante a tomada de decisão; se o cérebro consegue transformar
conhecimento em comportamento; se há perda de informação na reprodução/clonagem/mutação;
se o isolamento por `experiment_id` funcionou; e se memória coletiva e individual são
coerentes. Para cada elo da cadeia
**experiência → registro → consolidação → herança → recuperação → decisão → comportamento**,
dizer se funciona, onde quebra e com qual evidência.

---

## 2. Arquivos examinados

| Arquivo | Papel na cadeia |
|---|---|
| `scripts/run_key_door_teleport_12x12.py` | Runner do experimento (o que foi de fato ligado) |
| `src/neural_link_game/examples/key_door_teleport_12x12.py` | Fase/mapa, `EXPERIMENT_ID` |
| `src/neural_link_game/evolution/coordinator.py` | Orquestra geração, memória, recompensas tardias |
| `src/neural_link_game/evolution/breeding.py` | Reprodução: elite/clone, mutação, sem cruzamento |
| `src/neural_link_game/evolution/population.py` | `PopulationFactory` (filhos nascem com episódios novos) |
| `src/neural_link_game/evolution/selection.py` | Sobreviventes = top 50% por score |
| `src/neural_link_game/evolution/evaluation.py` | `fitness_key`, `stable_score`, não-estacionariedade |
| `src/neural_link_game/evolution/mutation.py` | Mutação gaussiana (p=0,05, σ=0,1) |
| `src/neural_link_game/evolution/diversity.py` | Pool de pais: 4 mais geneticamente distantes |
| `src/neural_link_game/evolution/behavior_archive.py` | Arquivo MAP-Elites (não usado neste experimento) |
| `src/neural_link_game/evolution/genealogy.py` | Genealogia (em memória; sem persistência aqui) |
| `src/neural_link_game/domain/brain.py` | `NeuralNetwork`: `clone()`, `mutate()`, `decide()` = forward puro |
| `src/neural_link_game/domain/individual.py` | `decide()` = `brain.decide(observe())`; sem aprendizagem |
| `src/neural_link_game/engine/episode.py` | `observe()`, `decide()`, mapa individual, memórias, chat |
| `src/neural_link_game/engine/individual_map.py` | `IndividualSpatialMap`: só células visitadas/conhecidas |
| `src/neural_link_game/engine/population_runner.py` | `step_all`: `observe → decide → step` por tick |
| `src/neural_link_game/memory/collective_memory.py` | SQLite: `classify_and_record`, `query_for_agent`, `pending_rewards` |
| `src/neural_link_game/memory/learning_memory.py` | `LearningMemoryRepository` (nunca ligado neste experimento) |
| `src/neural_link_game/memory/population_memory.py` | `load_inheritance()` (só usado pelo exemplo `run_a_to_b`) |
| `src/neural_link_game/memory/experiment_namespace.py` | Validação/carimbo de `experiment_id` |
| `src/neural_link_game/domain/scoring.py` | Eventos de score (descoberta +2, morte −1 etc.) |
| `docs/experiments/key-door-teleport-12x12/results.json` | Agregados por geração (21 gerações) |
| `docs/experiments/key-door-teleport-12x12/results-individuals.jsonl` | 630 indivíduos |

Também consultados (para excluir hipóteses): `evolution/brain_upgrade.py`,
`evolution/stagnation.py`, `memory/decision.py`, `memory/world_knowledge.py`,
`memory/semantic_memory.py`, `memory/semantic_knowledge.py`.

---

## 3. Fluxo real encontrado

### 3.1 O que o runner realmente ligou

`scripts/run_key_door_teleport_12x12.py:334-352` cria **apenas**:

- `CollectiveMemory(memory_path / "collective.sqlite3", experiment_id="key-door-teleport-12x12-2026-12-09")`
- `EvolutionCoordinator(selection_policy=SelectionPolicy(survival_ratio=0.5, minimum_survivors=2, elite_count=1), life_policy=IndividualLifePolicy(max_steps=550, minimum_score=-30), collective_memory=collective_memory)`
- `PopulationFactory().create(phase, population_size=30, seed=7, experiment_id=...)`

**Não** cria: repositório de checkpoints, `EpisodeMemoryRepository`, `PopulationMemory`,
`LearningMemoryRepository`, `BehaviorArchive`, `SharedObjectiveBoard`, barramento
cooperativo, nem política de decisão por memória. Tudo isso é `None` por omissão no
`EvolutionCoordinator.__init__` (`coordinator.py:79-161`).

### 3.2 O ciclo de uma geração (o que de fato acontece)

1. `begin_generation` (`coordinator.py:293-424`): liga, em cada episódio, apenas
   `discovery_classifier`, `discovery_validation_checker` e `collective_memory`
   (`coordinator.py:405-409`). E, decisivamente, fixa
   **`member.episode.memory_decision_policy = None`** (`coordinator.py:411`) com o
   comentário: *"A memória coletiva fornece fatos e evidências, nunca ações para
   reproduzir."* Como `episode_memory_repository` é `None`, `episodic_replay_policy`
   também fica `None` (`coordinator.py:413-420`).
2. `step_all` (`population_runner.py:234-240, 306-329`): por tick, `observe() → decide() → step()`.
3. `step()` (`episode.py:894-...`): ao entrar numa célula nova **para o indivíduo**,
   registra a visita no mapa individual e chama `report_discovery("spatial-cell:x:y")`
   (`episode.py:954-986`). Descoberta vira `discovery.new` (+2) só se for inédita
   **globalmente** e validada por 2 indivíduos distintos (`collective_memory.py:381+`,
   `599+`); caso contrário é `discovery.known` (sem recompensa).
4. `complete_generation` (`coordinator.py:428-...`): primeiro
   `apply_pending_discovery_rewards` (`coordinator.py:222-271`) — as recompensas +2
   chegam **depois** do episódio, como `late_rewards` no `ScoreTracker` — depois avalia,
   seleciona (top 15 por score) e reproduz via `breeder.breed`.
5. `breed` (`breeding.py:51-201`): cria uma **população inteiramente nova** via
   `PopulationFactory` (episódios novos, cérebros novos aleatórios), depois **substitui**
   cada cérebro filho: o filho de índice 0 recebe `parent.brain.clone()` (elite, 0
   mutações); os demais recebem `mutate(parent.brain)` (média ~31 de 614 parâmetros
   alterados, §4.3). Cruzamento está desligado (`breeding.py:28`, metadados
   `"crossover": "disabled"`).

### 3.3 O que cada filho recebe ao nascer (verificado por execução isolada, §9)

Instanciação determinística da fábrica nas condições do experimento
(`seed=7`, `experiment_id` do experimento) devolveu:

- cérebro: entrada 23, ocultas (16, 12), saída 2, **614 parâmetros**;
- spawn idêntico `(0.5, 11.5)` para todos;
- `individual_map_sensor_enabled=False`, `spatial_chat_decision_enabled=False`,
  `collective_publish_enabled=False`, `collective_receive_mode="off"`;
- `learning_memory=None`, `individual_memory=None`, `world_knowledge_memory=None`,
  `inherited_knowledge=()`, `collective_memory=None` (ligada depois, só como
  classificadora — ver §3.2 item 1);
- mapa individual com **0 células** no nascimento.

Ou seja: o filho nasce com **só os pesos do cérebro do pai** (clonados ou mutados).
Todo o resto é zerado.

---

## 4. Evidências no código (com arquivo:linha)

### 4.1 Herança: só pesos sinápticos — e sem cruzamento

- `evolution/breeding.py:116-123` — elite: `child_brain = parent.brain.clone()`,
  `mutation_count = 0`.
- `evolution/breeding.py:126-143` — demais filhos: `self.mutation.mutate(parent.brain,
  seed=...)`, com `TopologyMutationConfig` ausente (`None`) neste experimento, logo
  sem mutação topológica.
- `evolution/breeding.py:28` — *"Cria descendentes por mutação; cruzamento fica
  desligado nesta versão."*
- `evolution/population.py:186-236` — `PopulationFactory.create` constrói
  `EpisodeRunner` novo e `NeuralNetwork` novo (aleatório, `seed + index`) para cada
  membro; o cérebro herdado só entra depois, via `episode.attach_brain(child_brain,
  ...)` em `breeding.py:152-156`. Nada do episódio do pai é copiado: nem trajetória,
  nem `ScoreTracker`, nem mapa, nem histórico (só um registro `{"event": "born",
  "parent_ids": [...]}` em `breeding.py:157-172`).
- `domain/brain.py:164-171` — `clone()` copia `weights`, `biases`, `config`,
  `interface`; nada mais existe no cérebro para herdar.
- `domain/brain.py:116-120` — `decide()` é **apenas** `forward()`: não há regra de
  aprendizagem intra-vida (nenhuma atualização de peso durante o episódio).

### 4.2 O que é descartado a cada geração (o nascimento apaga tudo exceto pesos)

- `engine/episode.py:540` — cada `EpisodeRunner` cria seu próprio
  `IndividualSpatialMap` novo; `episode.py:122-129` (`individual_map.py`) só registra
  visitas da vida corrente.
- `engine/episode.py:456` — `self.learning_memory = None` por omissão; só o exemplo
  `run_a_to_b_population.py:409` a atribui. No runner 12×12 ninguém a atribui.
- `engine/episode.py:556` — `self.inherited_knowledge = ()` por omissão; só
  `examples/run_a_to_b_population.py:283,413` a preenche, via
  `population_memory.load_inheritance()` (`memory/population_memory.py:895`). O
  coordenador e o reprodutor **nunca** a preenchem — `grep` por `inherited_knowledge`
  fora de `episode.py` e do exemplo retorna zero ocorrências no fluxo evolutivo.
- `engine/episode.py:483,505,534-536` — padrões: `collective_publish_enabled=False`,
  `collective_receive_mode="off"`, `individual_map_sensor_enabled=False`,
  `spatial_chat_decision_enabled=False`. O runner 12×12 nunca altera nenhum deles
  (nenhuma ocorrência desses identificadores em `scripts/run_key_door_teleport_12x12.py`
  nem em `examples/key_door_teleport_12x12.py`).
- `evolution/coordinator.py:411` — `member.episode.memory_decision_policy = None`
  (ver §3.2). `coordinator.py:153,712` — `self.memory_decision_policy = None` sempre.

### 4.3 Perda de informação na reprodução (quantificada)

- `evolution/mutation.py:11-14` — padrões: `parameter_probability=0.05`,
  `gaussian_sigma=0.1`, `ensure_at_least_one=True`.
- Com 614 parâmetros, cada filho não-elite tem **E ≈ 30,7 parâmetros alterados** por
  ruído gaussiano σ=0,1, sem nenhuma direção (não é gradiente nem reforço: é ruído
  cego). `mutation.py:49-76`.
- `evolution/diversity.py:13-16` — `parent_pool_size=4` (padrão): só os 4
  sobreviventes mais geneticamente distantes entre si viram pais; os outros 11
  sobreviventes **não deixam descendentes** (exceto o eventual elite, que é o melhor
  por score, não necessariamente do pool). A escolha do pai é sorteada com pesos
  decrescentes (`breeding.py:127-128`).
- `evolution/selection.py:83-104` — sobreviventes = top 15 por `fitness_key`; com
  `ranking_mode="score"` (padrão do coordenador, `coordinator.py:124`), a chave é
  `(score, completou, sobreviveu, -mortes, -wrong_paths, -passos, novidade genética)`
  (`evaluation.py:248-252`). **Vitória vale 1 bit de desempate depois do score** —
  por isso o vencedor (38) ficou em 3º e o "fazendeiro de descobertas" (142) em 1º.

### 4.4 A recompensa que seleciona é, por definição, não-reproduzível

- `evolution/evaluation.py:13-17` — comentário literal no código:
  > *"Eventos de score cujo valor depende do estado global compartilhado entre
  > gerações (primeira descoberta global e pressão por ausência de descoberta
  > global). **Um mesmo genoma não os reproduz em gerações seguintes**; por isso
  > ficam fora do ranking `stable`."*
- `evolution/evaluation.py:19-26` — `stable_score()` exclui `discovery.new` e
  `exploration.pressure`. O modo `"stable"` existe, mas o coordenador usa
  `ranking_mode="score"` por omissão (`coordinator.py:124`) e o runner não o altera.
- `memory/collective_memory.py:765-795` — `pending_rewards()`: o claim entregue ao
  coordenador é **só um escalar** (`record_id`, `individual_id`, `episode_id`,
  `tick`, `amount`); o payload é sanitizado e o `discovery_id` **não viaja**
  (módulo 26, E2). A recompensa chega ao autor como `late_rewards` no histórico e
  `apply_late_discovery_reward` no `ScoreTracker` (`coordinator.py:222-271`) — e
  morre ali: não vira peso, mapa, nem registro herdável.
- `memory/collective_memory.py:625-661` — `query_for_agent()` só devolve registros
  `status='validated'`, filtrados por `phase_id`, `phase_revision` e `context_id`
  exato — e **sem** `state`/`action` completos (`_agent_safe_payload`).
  `episode.py:1552-1553` só a chamaria se `memory_decision_policy` existisse — não
  existe neste experimento.

### 4.5 A decisão nunca consulta conhecimento (neste experimento)

`engine/episode.py:1488-1647` (`decide()`), na ordem:

1. Calcula a ação neural (`forward_with_trace`, `episode.py:1506-1519`).
2. Se `collective_memory is not None and memory_decision_policy is not None` →
   consulta coletiva e possivelmente substitui a ação (`episode.py:1552-1585`).
   **Ramo morto aqui**: `memory_decision_policy` é `None` (§4.2).
3. Se `episode_memory_repository is not None and episodic_replay_policy is not None`
   → replay episódico (`episode.py:1587-1641`). **Ramo morto aqui**:
   `episode_memory_repository` é `None` (nenhum repositório no runner).
4. Retorna a ação neural (`episode.py:1642-1646`).

Ou seja: **toda decisão do experimento foi puramente neural** — função dos 23
sensores instantâneos + pesos herdados. Nenhum fato da memória coletiva, nenhum
episódio passado, nenhum mapa chegou à decisão.

Reforços do mesmo ponto:

- `engine/episode.py:631-699` (`_compute_observation`): a observação é
  `sensores (+3 chat se ligado) (+20 mapa se ligado) (+...)`. Com mapa e chat
  desligados, a observação tem **só os 23 sensores** — o cérebro nem sequer *vê* o
  mapa individual que ele mesmo constrói durante a vida.
- `engine/episode.py:825-843` (`_ensure_individual_map_seeded`): semearia o mapa com
  `spatial_map_knowledge` (herança + memória própria + chat) — mas as três fontes são
  vazias aqui (`inherited_knowledge=()`, `individual_memory=None`, chat desligado),
  e o sensor do mapa está desligado, então a função nem é chamada no caminho de
  decisão.
- `engine/episode.py:2182+` (`_ingest_collective_messages`): só roda com
  `collective_receive_mode == "continuous"` (`episode.py:658-663, 1495-1500`); o modo
  é `"off"` aqui. Nenhuma mensagem entre indivíduos existiu.
- `memory/learning_memory.py:148` (`query()`): existe, mas **nenhum chamador** no
  código de produção a usa para decidir — o único uso de `learning_memory` é
  `record_outcome()` em `episode.py:1248-1258`, e só se o repositório estiver ligado
  (não estava). Registrar sem nunca ler é arquivo-morto, não aprendizagem.
- `evolution/behavior_archive.py:1-9` — o arquivo MAP-Elites *"não armazena um mapa
  espacial nem é uma entrada sensorial"*; e o runner 12×12 **não o instancia**
  (só `examples/run_a_to_b_population.py:578,782,821-825` o usa). Nenhum cérebro
  arquivado voltou como pai neste experimento.

### 4.6 Mapas espaciais: existem, mas não são transmitidos nem usados

- `engine/individual_map.py:49-135` — `IndividualSpatialMap` guarda só
  `known/visited` por célula (e origem do registro). **Não há marcação de perigo,
  armadilha, inimigo, beco-sem-saída ou custo** — a experiência negativa espacial
  não tem onde ser registrada.
- `engine/episode.py:1825-1851` (`_record_spatial_visit`): registra visita no mapa
  individual e (se `world_knowledge_memory` existir — **não existe aqui**) no
  conhecimento do mundo. A célula-objetivo (B) nunca é registrada (módulo 04).
- `engine/episode.py:1772-1817` (`spatial_map_knowledge`): a propriedade que
  reuniria herança + memória local + chat existe — mas semeia o mapa **só** se o
  sensor do mapa estiver ligado, o que não ocorre.
- `memory/population_memory.py:895` (`load_inheritance`): o mecanismo de herança de
  registros espaciais existe e é usado pelo exemplo `run_a_to_b` — **não** pelo
  coordenador, pelo reprodutor, nem pelo runner 12×12.

### 4.7 Experiências negativas e positivas: registro sem transmissão

- **Positivas (descobertas, chave, porta, vitória):** viram eventos no
  `ScoreTracker` do episódio (`discovery.new` +2, objetivos concluídos) e, no caso
  das descobertas, registros na memória coletiva SQLite. O `ScoreTracker` morre com
  o episódio (novo a cada filho). A memória coletiva persiste, mas não alimenta a
  decisão (§4.5). A vitória em si não gera nenhum registro espacial herdável — a
  célula de B é explicitamente excluída de todos os mapas (`episode.py:799-817`,
  `962-966`, `1831-1835`).
- **Negativas (morte por armadilha, colisão, preso, perseguição):** viram apenas
  eventos de score (`entity.died` −1, `domain/scoring.py:51`; colisões contam em
  métricas) e campos no JSONL do experimento. **Nenhum** desses eventos escreve em
  memória coletiva, individual, mapa ou cérebro. Não existe "célula perigosa",
  "rota que mata" ou "beco que prende" em nenhuma estrutura herdável. A única
  consequência transgeracional de morrer é o score baixo → eliminação na seleção.
- `domain/scoring.py:19-23` — a penalidade por repetição de célula (`-30`) está
  aposentada desde o módulo 05; repetição não é punida nem registrada como
  conhecimento.

### 4.8 Isolamento por `experiment_id` (código)

- `memory/collective_memory.py:160-167` — `CollectiveMemory` **exige**
  `experiment_id` (ou `allow_unscoped=True` explícito); o runner passa
  `EXPERIMENT_ID = "key-door-teleport-12x12-2026-12-09"`
  (`examples/key_door_teleport_12x12.py:52`, `run_key_door_teleport_12x12.py:334-335`).
- `memory/collective_memory.py:379` — `ensure_experiment_namespace` carimba o
  namespace na abertura da conexão; `memory/collective_memory.py:941-959` — exportar
  memória com `experiment_id` diferente é recusado.
- `results.json:3` confirma `experiment_id` próprio; o diretório de memória era
  exclusivo (`/tmp/nlg-12x12-memory`, `results.json` parâmetros `memory_dir`).
- **Limite:** o isolamento é por **arquivo SQLite separado + carimbo**, não por coluna
  `experiment_id` nas consultas — `query_for_agent` (`collective_memory.py:638-650`)
  filtra por fase/revisão/contexto, não por experimento. Com um arquivo por
  experimento isso basta; com um arquivo compartilhado, não bastaria.
- **Não verificável no artefato:** o arquivo SQLite foi apagado com o tmpfs; não foi
  possível conferir carimbo, contagem de registros, nem ausência de vazamento
  entre experimentos no banco real.

### 4.9 Rastreabilidade da linhagem: existe em memória, morre com o processo

- `evolution/coordinator.py:449-450, 464-465` — `genealogy.add_population` registra
  pais/filhos no `GenealogyGraph` em memória; `breeding.py:157-172` registra
  `parent_ids` no `history` do filho.
- **Mas:** o runner não configura `checkpoint_repository` — logo nada é persistido
  (`coordinator.py:341-392` só persiste se `self.checkpoints is not None`).
  O JSONL do experimento **não contém `parent_ids`** nem pesos — a linhagem de
  nenhum indivíduo pode ser reconstruída a posteriori a partir dos artefatos.
  A única linhagem reconstruível é a do **elite** (filho de índice 0 = clone do
  melhor por score), por construção determinística (`breeding.py:116-123`) — usada
  como teste crucial no §5.

### 4.10 Estagnação: medida, nunca atuada

- `evolution/coordinator.py:161, 431` — `StagnationTracker(patience=10)` observa cada
  geração; `coordinator.py:745` só a usaria com `stop_on_stagnation=True` (o runner
  não usa `run_generations`). Nenhum código no caminho do experimento injeta
  linhagem aleatória, reinicia ou muda a mutação quando estagnado (o exemplo
  `run_a_to_b` faz isso — 25% de linhagem aleatória se estagnado — o runner 12×12
  não).

---

## 5. Evidências nos resultados (números reais dos JSONs)

Base: `results.json` (21 gerações) e `results-individuals.jsonl` (630 indivíduos).
Todos os números abaixo foram recomputados a partir dos arquivos.

### 5.1 O teste do clone: a herança funciona — e é isso que condena o mecanismo

O filho de índice 0 de cada geração é, por construção, o **clone exato** do melhor
indivíduo da geração anterior (elite, 0 mutações — §4.1). Comparando clone e pai:

| Par | Score pai → clone | Células visitadas | `final_tick` | Descobertas novas |
|---|---|---|---|---|
| gen0 `individual-010` (142) → gen1 `individual-000` | **142 → −50** | **12 = 12, idênticas** (`0,0`…`0,11`) | **122 = 122** | **106 → 0** |
| gen1 `individual-009` (44) → gen2 `individual-000` | **44 → −30** | **14 = 14, idênticas** | 354 → 265* | 37 → 0 |
| gen2 `individual-000` → gen3 `individual-000` | −30 → −30 | 14 → 15 | 265 → 260 | 0 → 0 |

\* `final_tick` difere no segundo par porque o clone bateu o piso de score −30 e o
episódio foi encerrado mais cedo; o **conjunto de células** permaneceu idêntico
(14/14). A divergência de tick sem divergência de células é compatível com
perturbações de timing (perseguição de inimigos) sobre a mesma política.

**Leitura:** o clone reproduz o comportamento do pai **exatamente** — a herança de
pesos funciona e o ambiente é suficientemente determinístico para isso. Mas o clone
**não herda a recompensa**: repetir as 106 descobertas do pai vale 0, porque a
recompensa era por *novidade global*, já consumida. O melhor genoma da geração 0
vira o pior score da geração 1 (−50, com 0 descobertas e as mesmas 12 células).
**A seleção destrói, na geração seguinte, exatamente o comportamento que acabou de
premiar.** Este é o elo quebrado central, demonstrado e não apenas inferido.

### 5.2 O vencedor e seus (não-)descendentes

- Vencedor gen0: `population-7-individual-001`, score 38, chave no tick 105, porta
  aberta no tick 106, B no tick 185, 22 células, rota diagonal
  `(0,0)→(1,1)→(1,2)→(2,2)→(3,2)→(4,2)→(4,3)→(5,3)→(5,4)→(5,5)→(6,5)→(6,6)→
  (7,6)→(7,7)→(7,8)→(8,8)→(8,9)→(9,9)→(9,10)→(10,10)→(10,11)`.
- Sobreposição máxima com a rota do vencedor por geração (22 células):
  gen0 = 22 (o próprio), **gen1 = 9, gen2 = 4**, depois 3–11 oscilando sem tendência
  (gen12 = 10, gen15 = 11, gen19 = 11). Sobreposição média por indivíduo: gen0 = 3,2;
  gen1 = 2,7; gen2 = 2,2; gens 3–20 entre 2,2 e 4,4, sem crescimento monotônico.
- A sobreposição média **não** cresce com as gerações quando normalizada pelo número
  de células visitadas (razão sobreposição/visitadas: 0,36 na gen0; 0,16–0,51 depois,
  sem tendência). O aumento absoluto tardio acompanha o crescimento da cobertura
  acumulada (88 → 127 células), não a rota do vencedor.
- Indivíduos tocando o "corredor de B" (células `5,5 / 6,6 / 7,7 / 8,8 / 9,9 / 9,10 /
  10,10 / 10,11`): gen0 = 4, gen1 = 1, gen2 = 0, e 0–2 por geração depois. **Nenhum
  indivíduo das gerações 1–20 chegou em B; só 5 chaves em 630 indivíduos**
  (gen0, 3, 8, 9, 15) e as 5 abriram a porta, mas **nenhuma** das 4 pós-gen0 chegou
  em B.
- Se o vencedor (3º por score) estava entre os 4 pais do pool de diversidade é
  **não verificável** com os artefatos (sem `parent_ids`, sem genealogia persistida,
  sem pesos — §4.9). Mas é irrelevante para o veredicto: mesmo no melhor caso (ele
  foi pai), seus filhos seriam clones mutados (~31 parâmetros alterados, §4.3) sem
  nenhum registro da rota — e a queda de sobreposição 22 → 9 → 4 é consistente com
  isso.

### 5.3 A recompensa de novidade se esgota — e arrasta o score junto

| Geração | Descobertas novas | Melhor score | Média de score | Chaves | B |
|---|---|---|---|---|---|
| 0 | 302 | 142 | −23,5 | 1 | 1 |
| 1 | 54 | 44 | −42,7 | 0 | 0 |
| 2 | 233 | 42 | −26,8 | 0 | 0 |
| 3 | 62 | 12 | −31,2 | 1 | 0 |
| 5 | 18 | −9 | −29,8 | 0 | 0 |
| 8 | 26 | −18 | −32,3 | 1 | 0 |
| 12 | **1** | −1 | −41,7 | 0 | 0 |
| 17 | 1 | −1 | −28,8 | 0 | 0 |
| 20 | 21 | −1 | −31,2 | 0 | 0 |

- **Todas** as 1.071 descobertas novas foram validadas (1.071/1.071) e **todas**
  chegaram como recompensa tardia (`discoveries_new_late == discoveries_new_validated`
  em todas as gerações): o score que a seleção vê é, em grande parte, dinheiro
  de ontem — novidade já consumida no momento da seleção.
- Cobertura acumulada: 88 → 99 → 103 → 110 → 110 → 111 → 112 → 117 → 119 → 120 →
  120 → 121 → 121 → 121 → 121 → 121 → 122 → 123 → **127/144 (88,2%)**. O mapa
  coletivo "sabe" quase tudo; mas esse saber nunca chega a nenhuma decisão (§4.5).
- O gen2 (233 descobertas) mostra que cérebros mutados ainda encontram novidade
  vagando para outras regiões — novidade sem progresso: 0 chaves, 0 portas, 0 B.
- Melhor score por geração depois da gen0: entre −20 e 44, sem tendência de alta;
  média de score por geração fica entre −42,7 e −22,8, sem tendência de alta.
  **Não há sinal de aprendizagem acumulada em 21 gerações.**

### 5.4 Experiências negativas não ensinam nada (números)

- Presos (≥50 ticks na mesma célula): 9–26 indivíduos por geração, sem queda
  (gen3: 26, gen5: 24, gen9: 16, gen20: 9). Mortes por armadilha: 65 no total;
  mortes por inimigo: 0 (sem dano por contato). Encontros com inimigos: 16–30 por
  geração, com 51%+ dos indivíduos presos/perseguidos em várias gerações.
- Como nenhuma morte, armadilha ou beco é registrada em estrutura herdável (§4.7),
  cada geração redescobre as mesmas armadilhas com cérebros novos — os números
  acima são o sintoma observável disso.

---

## 6. Causa-raiz confirmada ou hipótese ainda não confirmada

### CONFIRMADO — Causa-raiz 1 (principal): a seleção premia novidade não-herdável e pune a repetição do comportamento premiado

O score que decide quem reproduz é dominado por `discovery.new` (+2 por célula
inédita globalmente). Essa recompensa é **não-estacionária por definição**
(`evaluation.py:13-17`: *"Um mesmo genoma não os reproduz em gerações seguintes"*).
O clone do melhor indivíduo prova empiricamente: mesmo comportamento, score 142 →
−50, descobertas 106 → 0 (§5.1). A evolução está, portanto, selecionando
**vagabundagem que encontra células novas**, não competência na missão — e a cada
geração o critério de seleção muda (o que era novo deixa de ser), de modo que o
"progresso" medido pelo score não pode se acumular. O modo de ranking `"stable"`,
que excluiria esses eventos, existe mas **não foi usado**.

### CONFIRMADO — Causa-raiz 2: o conhecimento registrado nunca chega à decisão

Três mecanismos de transmissão existem no código e **todos os três estavam
desligados ou sem fonte** neste experimento:
(a) decisão por memória coletiva — `memory_decision_policy = None`
(`coordinator.py:411`); (b) replay episódico — sem `EpisodeMemoryRepository`;
(c) mapa individual como entrada sensorial — `individual_map_sensor_enabled=False`,
e mesmo o mapa nasce vazio (`inherited_knowledge=()`, `individual_memory=None`).
A decisão foi 100% neural sobre 23 sensores instantâneos. A memória coletiva
acumulou 1.071 descobertas validadas e 127/144 células de cobertura que **nenhum
cérebro jamais consultou**.

### CONFIRMADO — Causa-raiz 3: o único canal de herança (pesos) é cego e sem cruzamento

Filhos recebem só pesos: elite = cópia exata; demais = cópia + ~31 parâmetros com
ruído gaussiano σ=0,1, sem direção. Não há cruzamento, não há gradiente, não há
qualquer transferência de "o que fazer" — só "como os pesos eram". Estratégias,
rotas, mapas, lições: tudo descartado no nascimento (`PopulationFactory` cria
episódios novos; §4.2). O cérebro não aprende dentro da vida (`decide()` = forward
puro) e nada aprende entre vidas exceto por mutação aleatória filtrada por um
score que não mede a missão.

### CONFIRMADO — Causa-raiz 4 (agravante de ranking): vitória quase não conta

A vitória entra no `fitness_key` só como desempate **depois** do score
(`evaluation.py:248-252`). Resultado: o vencedor (38) ficou atrás de dois
indivíduos que nunca pegaram a chave (142 e 84). A elite preservada foi o
"fazendeiro de descobertas", não o vencedor. Mesmo que o vencedor tenha sido pai,
sua linhagem competiu em desvantagem estrutural.

### PROVÁVEL — Causa-raiz 5: o pool de pais (4 mais distantes) dilui a linhagem do vencedor

Só 4 dos 15 sobreviventes reproduzem, escolhidos por distância genética, não por
mérito na missão (`diversity.py`, `breeding.py:127-128`). É plausível que o vencedor
tenha ficado fora do pool, mas **não é verificável** com os artefatos (§4.9, §5.2).
Classificação: PROVÁVEL como mecanismo de diluição, NÃO CONFIRMADO como ocorrido
neste caso.

### NÃO CONFIRMADO — Hipótese: "o vencedor não foi pai porque seu cérebro era geneticamente próximo dos demais"

Sem pesos, sem distâncias genéticas, sem genealogia persistida, não há como testar.
Não transformar em fato.

### REFUTADO — Hipótese: "a herança de cérebro está quebrada / o clone não reproduz o pai"

Refutada pelos dados: o clone reproduz o comportamento do pai exatamente (§5.1).
A herança de pesos **funciona**; o que está quebrado é **o que** é herdado (só pesos)
e **pelo que** se seleciona (novidade consumível).

### REFUTADO — Hipótese: "a memória coletiva não registrou nada / estava desligada"

Refutada: 1.071 descobertas validadas, 127/144 células de cobertura acumulada,
`discoveries_new_late` = 100% das validadas. O registro e a consolidação
funcionaram; quebrou a recuperação/uso (§4.5).

### NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS

- Se o vencedor `individual-001` foi ou não pai na geração 1 (sem genealogia).
- Se o isolamento por `experiment_id` se manteve no SQLite real (arquivo apagado).
- Se algum filho mutado do vencedor herdou "parte" da rota (sem pesos, só
  sobreposição de células — no máximo 9/22 na gen1, compatível com ruído + spawn
  comum; o spawn idêntico `(0.5, 11.5)` infla a sobreposição inicial de qualquer
  indivíduo, pois todos começam na mesma célula).

---

## 7. Impacto no experimento

O experimento **não podia** mostrar aprendizagem acumulada, independentemente do
número de gerações: o único conhecimento que atravessa gerações são pesos
mutados aleatoriamente, e o critério que escolhe quais pesos sobrevivem
(novidade global) se autodestrói a cada geração. Consequências observadas, todas
explicadas por §6:

1. **Vitória única na geração 0, por sorte** (cérebro aleatório, score 38, 3º lugar)
   — e nenhuma repetição em 20 gerações: o vencedor não foi preservado como elite
   e sua rota não existe em nenhuma estrutura herdável.
2. **Colapso do melhor score** (142 → 44 → 42 → ≤20): o clone do campeão perde a
   fonte da sua pontuação no nascimento.
3. **Descobertas em queda com picos de vagabundagem** (302 → 54 → 233 → … → 1):
   novidade é recurso finito; quando acaba (gen12: 1 descoberta), o score deixa de
   discriminar qualquer coisa e a seleção vira loteria entre cérebros que batem o
   piso −30.
4. **Cobertura coletiva alta (88%) sem uso**: o "conhecimento" existe no banco e
   morre no banco.
5. **Repetição das mesmas falhas** (presos, armadilhas, perseguições) geração após
   geração: experiência negativa não é registrada em lugar herdável.

Em resumo: o experimento mediu **exploração aleatória filtrada por novidade**, não
aprendizagem. As 21 gerações são 21 amostras independentes de cérebros aleatórios
e mutantes, não 21 passos de um aprendizado.

---

## 8. Impacto potencial no projeto

1. **Qualquer experimento futuro com este pipeline herda o mesmo teto**: sem
   decisão por memória, sem mapa sensorial e sem ranking estável, mais gerações
   não produzem competência — produzem deriva. O `ranking_mode="stable"` já existe
   e é o primeiro interruptor a testar.
2. **A infraestrutura de transmissão existe e está ociosa**: `load_inheritance()`,
   `spatial_map_knowledge`, `memory_decision_policy`, `LearningMemoryRepository`,
   `BehaviorArchive`, `query_for_agent` — todos implementados, nenhum ligado pelo
   `EvolutionCoordinator` no caminho usado. O problema não é ausência de mecanismo,
   é **fiação**: o coordenador zera a política de decisão (`coordinator.py:411`) e
   o runner não fornece os repositórios.
3. **Risco de conclusões falsas sobre o motor**: atribuir a ausência de
   aprendizagem a "cérebro fraco" ou "poucas gerações" seria errado — a causa é
   arquitetural e está demonstrada. Da mesma forma, o score não pode ser usado como
   medida de progresso enquanto for dominado por novidade não-estacionária.
4. **Risco de linhagem perdida**: sem checkpoint/genealogia persistida, nenhuma
   investigação futura poderá reconstruir "quem descende de quem" — o JSONL
   precisaria de `parent_ids` (e, idealmente, hashes de pesos) para auditoria.
5. **Isolamento por experimento é frágil por desenho**: depende de um arquivo por
   experimento + carimbo na abertura; as consultas não filtram por `experiment_id`.
   Se dois experimentos compartilharem um arquivo (ou um `allow_unscoped=True`
   vazar), há contaminação cruzada silenciosa. E o banco viveu em tmpfs volátil:
   a evidência forense do experimento se perdeu com o reinício.
6. **Segredo B não foi ameaçado por este fluxo** (ponto positivo a registrar):
   a célula de B é excluída de mapas, descobertas e herança em todos os pontos
   verificados (§4.6–4.7) — a ausência de transmissão, aqui, protege o segredo.
   Qualquer correção que ligue a transmissão de mapas **precisa** manter essas
   exclusões (módulos 04/11).

---

## 9. Como reproduzir (comandos/leitura, sem modificar nada)

Tudo abaixo é somente leitura. Não altera código, não roda gerações, não toca no
SQLite original (que já não existe).

```bash
# 1. Confirmar base: e9843de9 tem como pai 04fd932d; produção idêntica
cd ~/workspace/nlg-experimento-12x12
git log --oneline e9843de9 -2
git diff --stat 04fd932d e9843de9 -- src/

# 2. Ver o que o runner ligou (e o que NÃO ligou)
grep -n "CollectiveMemory\|EvolutionCoordinator\|PopulationFactory" \
  scripts/run_key_door_teleport_12x12.py
grep -rn "individual_map_sensor_enabled\|spatial_chat_decision_enabled\|collective_publish\|collective_receive_mode" \
  scripts/run_key_door_teleport_12x12.py src/neural_link_game/examples/key_door_teleport_12x12.py
# (nenhuma ocorrência: todos os padrões de episode.py:483,505,534-536 valem)

# 3. O elo quebrado na decisão (ramos mortos)
sed -n '1488,1650p' src/neural_link_game/engine/episode.py   # decide()
grep -n "memory_decision_policy = None" src/neural_link_game/evolution/coordinator.py
grep -n "memory_decision_policy" src/neural_link_game/engine/episode.py | head

# 4. A não-estacionariedade declarada no próprio código
sed -n '13,26p' src/neural_link_game/evolution/evaluation.py
grep -n "fitness_key = " -A 4 src/neural_link_game/evolution/evaluation.py

# 5. Herança: só pesos; nascimento limpo
sed -n '110,175p' src/neural_link_game/evolution/breeding.py
grep -n "inherited_knowledge" src/neural_link_game/engine/episode.py src/neural_link_game/evolution/*.py
grep -rn "load_inheritance" src/neural_link_game --include=*.py | grep -v test

# 6. O que um filho recebe ao nascer (execução isolada, determinística, sem escrita)
PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/python -c "
from neural_link_game.examples.key_door_teleport_12x12 import build_phase
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.core.config import SimulationConfig
phase, _ = build_phase()
pop = PopulationFactory().create(phase, population_size=3, seed=7,
    experiment_id='key-door-teleport-12x12-2026-12-09',
    simulation_config=SimulationConfig(seed=7, max_steps_per_episode=550))
m = pop.members[0]
print('params', m.brain.parameter_count, '| mapa_sensor', m.episode.individual_map_sensor_enabled,
      '| chat', m.episode.spatial_chat_decision_enabled, '| receive', m.episode.collective_receive_mode,
      '| learning', m.episode.learning_memory, '| individual_mem', getattr(m.episode,'individual_memory',None),
      '| inherited', getattr(m.episode,'inherited_knowledge',None),
      '| mapa_no_nascimento', len(m.episode.individual_map.visited_cell_set()))"

# 7. Reproduzir os números do §5 a partir dos artefatos (somente leitura)
cd ~/workspace/experimento-chave-teleporte-12x12
python3 -c "
import json
rows=[json.loads(l) for l in open('results-individuals.jsonl')]
byg={}
for r in rows: byg.setdefault(r['generation'],[]).append(r)
w=[r for r in byg[0] if r['reached_b']][0]
print('vencedor:', w['member_id'], 'score', w['score'])
print('melhor score gen0:', max(byg[0], key=lambda r: r['score'])['member_id'],
      max(byg[0], key=lambda r: r['score'])['score'])
g1_000=[r for r in byg[1] if r['member_id'].endswith('-individual-000')][0]
g0_010=[r for r in byg[0] if r['member_id'].endswith('-individual-010')][0]
print('clone gen1-000 vs pai gen0-010: células iguais?',
      g1_000['visited_cells_list']==g0_010['visited_cells_list'],
      '| scores', g0_010['score'], '->', g1_000['score'],
      '| descobertas', g0_010['discoveries_new'], '->', g1_000['discoveries_new'])"
```

---

## 10. O que precisa ser investigado ou corrigido posteriormente

1. **(Correção, prioritária)** Ligar o ranking `"stable"` (`evaluation.py:189-193`,
   `coordinator.py:124`) ou equivalente que exclua `discovery.new` /
   `exploration.pressure` da seleção — e re-rodar o experimento para medir se a
   vitória passa a ser selecionada. Sem isso, qualquer outro conserto é mascarado
   pelo score.
2. **(Correção, prioritária)** Decidir e fiar **um** canal de transmissão de
   conhecimento para a decisão — ex.: `memory_decision_policy` + `query_for_agent`
   no `decide()`, ou mapa individual como entrada sensorial
   (`individual_map_sensor_enabled=True`) com `load_inheritance()` no `breed()` —
   mantendo as exclusões de célula secreta (módulos 04/11). Hoje os três canais
   existem e os três estão desligados; ligar sem desenho explícito troca um
   vazamento de conhecimento por outro.
3. **(Correção)** Persistir genealogia e `parent_ids` nos artefatos do experimento
   (JSONL + checkpoint): sem isso, nenhuma investigação futura consegue testar
   transmissão de linhagem — esta frente só pôde usar o elite como proxy.
4. **(Correção)** Dar destino persistente (não-tmpfs) e versionado à memória
   coletiva do experimento, ou exportá-la ao fim da rodada: a evidência forense
   (registros, validações, claims) se perdeu com o tmpfs.
5. **(Investigação)** Quantificar a diluição do pool de pais: com genealogia
   persistida, medir quantos vencedores entram no pool de 4 e qual a sobreposição
   de rota dos filhos de vencedores vs. filhos de não-vencedores.
6. **(Investigação)** Medir o efeito isolado da mutação: re-rodar o clone do
   vencedor com mutação 0 vs. mutação padrão e comparar a retenção da rota —
   separa "perda por mutação" de "perda por ausência de registro".
7. **(Investigação)** Verificar se `exploration.pressure` empurra ativamente para
   longe de células conhecidas (efeito transgeracional da memória coletiva via
   score) — é o único efeito coletivo sobre descendentes encontrado, e é indireto.
8. **(Investigação)** Avaliar o `BehaviorArchive` como canal de diversidade
   transgeracional (hoje fora do experimento) e se seu descritor (setor de
   direção/banda de distância, sem mapa) preservaria a rota chave→porta→B.
9. **(Correção, higiene)** Filtrar `experiment_id` nas consultas da memória
   coletiva (defesa em profundidade), em vez de depender só de arquivo separado +
   carimbo de abertura.
10. **(Não fazer)** Não "corrigir" ligando herança de mapa/coletiva sem rever as
    exclusões de segredo B — a transmissão que hoje falta é também o que hoje
    protege B.

---

## Veredicto elo por elo

| Elo da cadeia | Funciona? | Evidência |
|---|---|---|
| **Experiência** (viver, visitar, pegar chave, morrer) | **Sim** | Trajetórias, eventos e métricas por indivíduo no JSONL (630 indivíduos) |
| **Registro** (descoberta → memória coletiva; visita → mapa individual) | **Sim** | 1.071 descobertas validadas; `episode.py:954-986`; `collective_memory.py:381+` |
| **Consolidação** (validação por 2 fontes, recompensa tardia +2) | **Sim** | 1.071/1.071 validadas, 100% tardias; `collective_memory.py:599+`, `coordinator.py:222-271` |
| **Herança** (o que atravessa gerações) | **Parcial — só pesos** | `breeding.py:116-143`; mapa, memória, trajetória e histórico zerados no nascimento |
| **Recuperação** (conhecimento volta na vida do filho) | **Não** | `memory_decision_policy=None` (`coordinator.py:411`); sem repositório episódico; mapa sensor desligado; `inherited_knowledge=()` |
| **Decisão** (conhecimento influencia a ação) | **Não** | `decide()` retorna ação puramente neural; ramos de memória mortos (`episode.py:1552-1641`) |
| **Comportamento** (descendente repete/usa o que o pai sabia) | **Não — e anti-herdado** | Clone repete o comportamento mas perde a recompensa (142→−50, §5.1); 0 B em 20 gerações; sobreposição com rota do vencedor cai 22→9→4 |

## Conclusões classificadas (resumo)

- **CONFIRMADO:** só pesos cerebrais são herdados; todo o resto é descartado no nascimento.
- **CONFIRMADO:** a memória coletiva registrou e consolidou (1.071 descobertas, 127/144 células), mas nenhum elo a leva à decisão dos descendentes.
- **CONFIRMADO:** a decisão de cada indivíduo foi 100% neural sobre sensores instantâneos; os três canais de memória estavam desligados/sem fonte.
- **CONFIRMADO:** o score que seleciona é dominado por novidade global não-reproduzível (o próprio código o declara, `evaluation.py:13-17`); o clone do campeão prova empiricamente o colapso (142 → −50).
- **CONFIRMADO:** a vitória quase não conta no ranking (desempate após o score); o vencedor ficou em 3º e a elite preservada foi o "fazendeiro de descobertas".
- **CONFIRMADO:** experiências negativas (morte, armadilha, preso, perseguição) não são registradas em nenhuma estrutura herdável.
- **CONFIRMADO:** o cérebro não aprende dentro da vida (`decide()` = forward puro) e a `LearningMemory` nunca foi ligada nem lida para decidir.
- **CONFIRMADO:** mapas espaciais não são transmitidos (herança de registros existe no código mas só o exemplo `run_a_to_b` a usa) nem usados como entrada.
- **PROVÁVEL:** o pool de 4 pais por distância genética dilui a linhagem do vencedor; e a memória coletiva afeta descendentes apenas indiretamente, via pressão por novidade no score.
- **REFUTADO:** "herança de cérebro quebrada" (o clone reproduz o pai exatamente) e "memória coletiva não registrou nada".
- **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS:** se o vencedor foi pai; se o isolamento por `experiment_id` se manteve no SQLite real (arquivo apagado); retenção de rota por filhos mutados do vencedor além da sobreposição de células.
- **NÃO CONFIRMADO:** que o vencedor ficou fora do pool de pais por proximidade genética.

## Causas-raiz prioritárias

1. Seleção por novidade não-herdável (score dominado por `discovery.new`, modo `"stable"` existente mas não usado).
2. Conhecimento registrado sem canal até a decisão (política de decisão zerada, replay sem repositório, mapa sensor desligado, herança de registros não fiada).
3. Herança restrita a pesos com mutação cega e sem cruzamento.
4. Vitória com peso quase nulo no ranking (elite = melhor score, não o vencedor).

**Arquivo deste módulo:** `~/workspace/investigacao-forense-12x12/modulo-02-heranca-aprendizagem.md`
