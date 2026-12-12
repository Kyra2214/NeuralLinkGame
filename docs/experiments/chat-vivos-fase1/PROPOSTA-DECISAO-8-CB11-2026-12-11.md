# Proposta — Decisão 8 / C-B11: cursor do recém-nascido (0 ou latest?)

**Data:** 2026-12-11 · **Branch:** `fix/chat-vivos-2026-12-10` · **HEAD investigado:** `ba314e41`
**Worktree:** `~/workspace/nlg-chat-vivos-worktree`
**Âmbito:** somente investigação (leitura + medição). Nenhum código, teste ou regra foi alterado.
Nenhuma decisão foi tomada aqui — o documento é neutro e apresenta as opções.

**Referências:** `AUDITORIA-COMPLETA-2026-12-11.md` (§4 C-B11, §7 decisão 8),
`ARQUITETURA-2DB-PLUS-X.md` (§2, §5.1, §7 — conflito C-2DB-7),
`RELATORIO-ONDA2-FINAL-2026-12-11.md` (§7/§14),
`REGRAS_DO_PROJETO.md` §8 (2db+x), §10.2 (D3).

---

## 0. Resumo em uma página

Hoje existem **três** semânticas de cursor de recém-nascido em produção, não duas:

| Caminho | Cursor inicial | Sítio |
|---|---|---|
| Fábrica crua / coordenador direto (sem `wire_chat`) | **0** — relê todo o histórico | `engine/episode.py:735` (default do `__init__`); nada o sobrescreve |
| `LiveRun` / `TemporalLiveRun` (geração inicial) | **latest** — só o futuro | `service/live_run.py:60-78` (`wire_chat`); chamado em `:124` e `:588` |
| Exemplo 12×12 (`_make_life`, inicial e reposição) | **latest** + overlay de baseline somente-leitura | `examples/run_a_to_b_population.py:460-474` |
| Substituto temporal (`breed_replacement`) | **cursor do pai** — continua a conversa da linhagem | `evolution/breeding.py:280` (decisão **provisória**, documentada como tal) |

Ou seja: a divergência da auditoria (C-B11) é real, mas o quadro atual é pior do que
"0 vs. latest": há um terceiro valor (pai) já implementado como provisório, e o valor 0
hoje só se materializa nos caminhos que **não passam por nenhuma fiação de chat**
(fábrica/coordenador crus) — nenhum experimento vivo usa 0 hoje. Os três caminhos vivos
(`LiveRun`, `_make_life`, `breed_replacement`) já concordam em **não** reler o histórico;
discordam apenas sobre *a partir de onde* não reler (latest vs. posição do pai).

**O que cada variante entrega, medido:**

- No experimento 12×12 parado (17 gerações, 510 indivíduos), o banco de chat tem
  **68.682 mensagens** (`world-knowledge.sqlite3`, mapa
  `key-door-teleport-12x12:revision:1:grid:10`): **68.127 transition-evidence (99,2%)**,
  421 inactivity-warning, 122 experience-note, 12 interaction-result.
- Um recém-nascido da geração 16 com cursor 0 re-ingere **≈ 62.193 mensagens**
  (soma das gerações 0–15); com latest, **0**; com o cursor do pai, só o que chegou
  depois da última ingestão do pai (em geral 0–poucas dezenas por nascimento).
- A ingestão é limitada a **10.000 mensagens por chamada** (`episode.py:3956`) e a
  **1 ingestão por tick** (guarda `_chat_ingested_tick`, `episode.py:962-964`): drenar
  62 mil mensagens leva **≥ 7 ticks** da vida do recém-nascido.
- **B não está no chat em nenhuma variante** (§5): a localização de B nunca viaja como
  mensagem; o recém-nascido recebe B validado pelo canal de semeadura, que **não depende
  do cursor**. A diferença prática entre 0 e latest para B é nula — exceto por um resíduo
  de existência (ver §5.3).

---

## 1. Estado atual exato — todos os sítios que definem o cursor

### 1.1 O default: 0 no construtor do episódio

`src/neural_link_game/engine/episode.py:735` (`EpisodeRunner.__init__`):

```python
self._collective_message_cursor = 0
```

Todo episódio nasce com cursor 0. O valor só muda se algum caminho o sobrescrever
depois da construção. O cursor é o `after_message_id` da leitura:

`engine/episode.py:3954-3961` (`_ingest_collective_messages`):

```python
messages = self.read_collective_messages(
    after_message_id=self._collective_message_cursor,
    limit=10_000,
)
for message in messages:
    self._collective_message_cursor = max(
        self._collective_message_cursor, int(message["message_id"])
    )
```

`read_collective_messages` (`engine/episode.py:4395-4409`) delega a
`WorldKnowledgeMemory.read_messages` com `map_id=self.spatial_map_id`,
`reader_id=self.agent_id` — a leitura é filtrada por envelope (só o que é PUBLIC ou
endereçado a este leitor é visível; `memory/world_knowledge.py:631-690`), e o payload é
sanitizado na leitura (`_sanitize_collective_payload`, `world_knowledge.py:685`).

### 1.2 Sítio A — `PopulationFactory` / coordenador: cursor 0 (latente, sem fiação)

- `evolution/population.py:371` (`PopulationFactory.create`): constrói os episódios
  (`:490-505`). Quando recebe `world_knowledge_memory`, liga
  `episode.world_knowledge_memory` e `episode.collective_communication_enabled = True`
  (`:500-505`) — **mas nunca toca no cursor**. O recém-nascido fica com o default 0.
- `evolution/coordinator.py:340-446` (`EvolutionCoordinator.begin_generation`): liga
  quadro de objetivos, checkpoints, diário e memória — **nunca toca no cursor**.
- Consequência: qualquer execução que use fábrica + coordenador **sem** passar por
  `wire_chat` (nem por `_make_life`) nasce com cursor 0. Nenhum experimento vivo faz
  isso hoje (o 12×12 usa `_make_life`; o `LiveRun` usa `wire_chat`), mas o caminho
  existe e é o que a auditoria chamou de "factory/coordenador".

### 1.3 Sítio B — `wire_chat`: latest

`service/live_run.py:60-78`:

```python
def wire_chat(population: Population, memory: WorldKnowledgeMemory) -> str:
    phase = population.members[0].episode.phase
    map_id = f"{phase.phase_id}:revision:{phase.revision}"
    cursor = memory.latest_message_id(map_id=map_id)
    for member in population.members:
        ...
        episode._collective_message_cursor = cursor
```

Chamado em `LiveRun.__init__` (`live_run.py:124`) e em `TemporalLiveRun.__init__`
(`live_run.py:588`). `latest_message_id` (`memory/world_knowledge.py:631-640`) é
`MAX(message_id)` do mapa, ou 0 se o mapa ainda não tem mensagens.

Nota: `LiveRun` mantém ainda um cursor próprio do operador, `self._chat_cursor`
(`live_run.py:125`), usado só para a exibição do chat ao vivo — não é o cursor dos
episódios e não afeta a ingestão.

### 1.4 Sítio C — `_make_life` (exemplo 12×12): latest + baseline

`examples/run_a_to_b_population.py:460-474`:

```python
if experience_deposit is not None:
    _archive_collective_chat(experience_deposit, world_knowledge, birth_map_id)
    episode.collective_baseline = experience_deposit.baseline(...)
    episode.collective_excluded_senders = lineage_sender_ids
    birth_cursor = episode.collective_baseline["as_of"]
    semantic_memory.set_collective_baseline_provider(...)
episode._collective_message_cursor = world_knowledge.latest_message_id(map_id=birth_map_id)
```

Aplica-se a **todos** os nascimentos do exemplo: população inicial (`:640`) e
reposições (`:895`). O recém-nascido não relê o chat, mas **enxerga o passado como
agregado somente-leitura**: a baseline do depósito de experiência, congelada no cursor
do nascimento (`as_of`), sem a própria linhagem (`exclude_senders=lineage_sender_ids`),
consultada por contexto via `baseline_context` — não como mensagens.

### 1.5 Sítio D — `breed_replacement`: cursor do pai (provisório)

`evolution/breeding.py:280`:

```python
episode._collective_message_cursor = parent.episode._collective_message_cursor
```

Comentário no próprio código (`breeding.py:276-279`): "decisão provisória; a semântica
de recém-nascido é a decisão 8 da auditoria, ainda aberta". O mesmo é registado em
`ARQUITETURA-2DB-PLUS-X.md` §7: herdar o cursor do pai "evita reler todo o histórico
(cursor 0) e evita cegar o recém-nascido para mensagens publicadas entre a última
ingestão do pai e o nascimento (`latest_message_id`)". Se a decisão 8 escolher outra
semântica, muda-se uma linha em `breed_replacement` (e o teste correspondente, §7).

O substituto herda junto, **por referência** (mesmos objetos, não cópias), o dedup de
evidência e o registo de aceites do pai (`breeding.py:282-289`):

```python
episode._collective_transition_evidence_message_ids = (
    parent.episode._collective_transition_evidence_message_ids)
episode._collective_interaction_acceptance = (
    parent.episode._collective_interaction_acceptance)
```

### 1.6 Sítio E — `reset()`: o cursor sobrevive (Onda 2, C-B5 — já corrigido)

`engine/episode.py:4799` (captura) e `:4896` (restauro):

```python
collective_message_cursor = self._collective_message_cursor
...
fresh._collective_message_cursor = collective_message_cursor
```

Viajam junto o conjunto de dedup de evidência e o registo de aceites
(`:4800-4805`, `:4897-4902`). Isto é o que a Onda 2 fez em C-B5/C-B3: **o reset já não
re-ingere o histórico**. A questão C-B11 é, portanto, só sobre o **nascimento**, não
sobre o reset. Testes que travam isto: `tests/test_chat_vivos_c_b3_c_b4_c_b5.py:405`
(cursor preservado) e `:442` (cursor == 2 após reset).

### 1.7 Outros sítios verificados (sem divergência)

- `memory/world_knowledge.py:631` — `latest_message_id`: definição do "latest".
- `memory/world_knowledge.py:772` — uso interno em marcas de rodada (TTL), não é cursor
  de indivíduo.
- `tests/test_world_knowledge_memory.py:325`
  (`test_collective_message_cursor_reads_only_new_messages`) — testa a semântica
  `after_message_id` no banco, não uma escolha de nascimento.
- `tests/test_message_lifecycle.py:119` — cursor depois de apagamento por TTL.
- `scripts/bench_chat_ingest_2dbx.py:131-138` — mede cursor e re-ingestão após reset
  (ferramenta de medição, não define cursor de nascimento).
- Grep exaustivo por `_collective_message_cursor` em `src/` + `tests/` + `scripts/`:
  **não há nenhum outro sítio de escrita** além de 1.1–1.6 acima. Em particular,
  `run_a_to_b` (o outro exemplo) não define cursor — herda o default 0 quando usado sem
  `wire_chat`.

### 1.8 Resumo do estado atual

| Caminho | Cursor no nascimento | Quem decide hoje |
|---|---|---|
| Fábrica/coordenador crus | 0 | default do `__init__` (`episode.py:735`) |
| `LiveRun` / `TemporalLiveRun` | latest no início da geração | `wire_chat` (`live_run.py:60-78`) |
| Exemplo 12×12 (`_make_life`) | latest no nascimento + baseline | `run_a_to_b_population.py:474` |
| Substituto temporal | cursor do pai | `breed_replacement` (`breeding.py:280`, provisório) |
| `reset()` de episódio existente | preservado (não é nascimento) | Onda 2, C-B5 (`episode.py:4799/4896`) |

---

## 2. O que cada variante entrega na prática (com números)

### 2.1 Volume real do histórico: o experimento 12×12 parado

Medição direta (somente leitura) em
`~/workspace/experimento-12x12-fase2-2026-12-10/memory/world-knowledge.sqlite3`
(17 gerações, 510 indivíduos; mapa `key-door-teleport-12x12:revision:1:grid:10`):

| Tipo de mensagem | Total | % |
|---|---|---|
| `transition-evidence` | 68.127 | 99,2% |
| `inactivity-warning` | 421 | 0,6% |
| `experience-note` | 122 | 0,2% |
| `interaction-result` | 12 | 0,02% |
| **Total** | **68.682** | 100% |

Mensagens por geração (acumulado que um recém-nascido com cursor 0 re-ingere):

| Geração | Mensagens na geração | Acumulado antes da geração seguinte |
|---|---|---|
| 0 | 1.560 | 1.560 |
| 1 | 3.176 | 4.736 |
| 2 | 4.050 | 8.786 |
| 5 | 3.616 | ~19.000 |
| 10 | 4.279 | ~39.000 |
| 15 | 4.929 | ~57.000 |
| 16 | 5.390 | **62.193** (antes da gen. 17) |
| 17 (parcial) | 1.099 | 68.682 |

Leitura: o histórico cresce ~3.500–5.400 mensagens por geração. Um recém-nascido
tardio (geração 16) com cursor 0 re-ingere **≈ 62 mil mensagens**; com latest, **0**.

### 2.2 Medição controlada (1.000 mensagens, /tmp — sem tocar no repo)

Script `/tmp/medir_cursor_cb11.py` (efémero, não commitado): publica 400 mensagens de
chat (`interaction-result`/`experience-note`) + 600 `transition-evidence` e lê com cada
cursor, via `WorldKnowledgeMemory.read_messages` (o mesmo canal de
`read_collective_messages`):

| Variante | Lidas na 1ª ingestão | Depois de +5 mensagens novas |
|---|---|---|
| cursor 0 | **1.000** (600 evidências + 200 + 200) | 5 |
| cursor latest | **0** | 5 |
| cursor do pai (== latest no instante do teste) | 0 | 5 |

As variantes diferem **só no backlog histórico**. O fluxo futuro é idêntico: depois do
nascimento, as três leem exatamente as mensagens novas (o cursor avança por mensagem,
`episode.py:3959-3960`).

### 2.3 O que o backlog contém — e o que ele faz ao recém-nascido

O backlog não é "o chat" em sentido coloquial: **99,2% é `transition-evidence`**
(agregado de recompensa por assinatura de contexto). Por tipo, com cursor 0 o
recém-nascido:

1. **`transition-evidence` (68.127 no experimento):** cada mensagem é agregada em
   `_collective_context_evidence[assinatura]` (`reward_sum`, `count`, `consequences`)
   e aplicada como overlay somente-leitura na memória semântica
   (`episode.py:4092-4128`, C-B4). Efeito observável: o sensor semântico do
   recém-nascido passa a ver **toda a evidência coletiva acumulada pelo experimento
   inteiro** — como se ele tivesse estado presente desde o início. O dedup por
   `message_id` (`episode.py:4106-4112`, C-B5) impede que os agregados dobrem numa
   segunda leitura, **mas não impede a primeira**: o conjunto de dedup do recém-nascido
   cresce até ~68 mil ids em memória, e cada id é processado uma vez (leitura SQL +
   laço + overlay). Se o recém-nascido tiver `individual_memory` ligada, cada
   assinatura distinta gera um upsert (`transition-evidence:{assinatura}`) — o número
   de linhas é limitado pelo número de assinaturas distintas, não pelo de mensagens.
2. **Tipos de chat (555 no experimento inteiro):** `interaction-result` (12),
   `experience-note` (122), `object-property`/`npc-dialogue` (0 no experimento) e
   `inactivity-warning` (421) são aceites como informação
   (`accept_collective_interaction_message`, C-B3; `episode.py:3977-4010`) e anexados a
   `_collective_chat_knowledge` / `_collective_chat_message_ids`. Efeito observável:
   o recém-nascido aceita até 555 notas históricas. Na prática o canal semântico é
   quase vazio (12 `interaction-result` em 17 gerações) — o conteúdo histórico que
   muda comportamento é quase todo `transition-evidence`.
3. **Ofertas de mapa validado: independentes do cursor.** `_pull_validated_map_offers`
   (`episode.py:3866+`) puxa ofertas validadas a cada 25 ticks, e
   `_seed_validated_shared_locations` / `_seed_validated_final_point`
   (`episode.py:1376+`, `:1243+`) semeiam localizações validadas (chave, B, inimigo,
   armadilha, teleporte) no nascimento e periodicamente — **em qualquer variante**.
   O cursor não decide se o recém-nascido sabe onde está a chave ou B; isso vem do
   canal validado.

### 2.4 Custo da variante 0 (ordem de grandeza, geração 16)

- **Leitura:** limite de 10.000 por chamada (`episode.py:3956`) + 1 ingestão por tick
  (guarda `_chat_ingested_tick`, `episode.py:962-964`) → drenar ~62 mil mensagens leva
  **≥ 7 ticks** da vida do recém-nascido, cada um com um `SELECT ... WHERE message_id
  > cursor` + laço sobre até 10 mil linhas. A vida média no experimento é de 131–212
  ticks — o dreno consome ~3–5% da vida só a reler história.
- **Escala por geração:** 30 recém-nascidos × ~62 mil mensagens ≈ **1,9 milhões de
  linhas lidas por geração** só de catch-up (teto, se todos nascerem com cursor 0
  depois do backlog acumulado). Com latest: 0.
- **Memória:** o conjunto de dedup `_collective_transition_evidence_message_ids` de
  cada recém-nascido cresce até ~68 mil inteiros; `_collective_chat_message_ids` até
  ~555. Com latest, ambos começam vazios e só crescem com o que chega durante a vida.
- **Custo da variante latest / pai:** zero leitura de backlog; o pai já pagou o custo
  da sua própria ingestão durante a vida. A variante "pai" tem ainda o custo zero
  adicional de não perder as mensagens publicadas entre a última ingestão do pai e o
  nascimento (ver §6, opção C).

---

## 3. Consequências para a arquitetura 2db+x (REGRAS §8)

### 3.1 Cursor 0 = "chat como herança" (borra a fronteira §8.1)

REGRAS §8.1 distingue dois canais com dois públicos:

- **Herança (banco fixo):** consultada 1× no nascimento; é o que os nascidos depois
  recebem — conhecimento **validado** (localizações validadas, habilidades validadas).
- **Chat (banco fixo):** é onde os **vivos** recebem atualizações durante a vida.

Com cursor 0, o recém-nascido recebe pelo chat o que §8.1 reserva à herança: a
história inteira do coletivo. A fronteira fica borrada **em desenho**, mas o conteúdo
não se duplica na prática:

- O que viaja por herança hoje (`transfer_inheritance`, `evolution/inheritance.py`):
  visitas próprias do pai + habilidades validadas/refutadas. Aceites de chat, paredes
  e marcos **não** viajam (H-G3/D8 — decisão 3, aberta).
- O que viaja pelo chat com cursor 0: evidência coletiva **não validada**
  (`transition-evidence`, notas, avisos) — conteúdo que a herança **não** carrega.
- Ou seja: cursor 0 não entrega duas vezes o mesmo conhecimento; entrega ao
  recém-nascido uma **terceira categoria** (história não validada) que hoje não chega a
  ele por nenhum outro canal. A pergunta de desenho é se essa categoria deve chegar
  ao nascido depois — e por qual canal (chat relido, baseline, ou nenhum).

### 3.2 Efeito no banco individual (+1) e na herança na morte

- **Durante a vida:** com cursor 0, o banco individual do recém-nascido (quando
  ligado) recebe upserts de `transition-evidence` por assinatura distinta + registos
  de avisos/notas históricas. Com latest, recebe só o que chega durante a vida.
  Sem `individual_memory` (o caso do runner 12×12 — auditoria Fase 1, gap 2), o
  aceite vive só em memória e **morre com o indivíduo** em qualquer variante.
- **Na morte:** REGRAS §8.1 diz que o conteúdo do banco individual vai para o banco
  de herança. Hoje essa fusão **não existe** (conflito C-2DB-4,
  `ARQUITETURA-2DB-PLUS-X.md` §5.3 — depende da decisão 3). Consequência prática:
  **hoje, o que o recém-nascido ingere via chat não atravessa gerações por nenhuma
  variante** — nem com cursor 0. O que atravessa é só a linhagem (`transfer_inheritance`,
  que não carrega aceites de chat — H-G3) e o coletivo validado (que não depende do
  cursor — §2.3 item 3). A escolha do cursor afeta, portanto, **só a vida do
  indivíduo**, não a herança — até que a decisão 3 crie a fusão morte→herança. Nesse
  dia, a escolha passa a importar para a herança: com cursor 0, o banco individual
  do morto conteria evidência histórica re-ingerida (e a fusão teria de a deduplicar
  contra o que já lá está, para não contar duas vezes a mesma evidência).
- **Sem consulta por tick (§8.2):** nenhuma variante cria ou remove o conflito
  pré-existente C-2DB-1 (a ingestão já faz um `SELECT` no banco de chat 1×/tick/vivo).
  Cursor 0 multiplica o **volume** das primeiras leituras (≈ 7 ticks de 10 mil linhas),
  mas não muda o padrão de polling. A correção §8.2 (entrega por notificação, proposta
  em `ARQUITETURA-2DB-PLUS-X.md` §5.2) é ortogonal à decisão 8.

### 3.3 A variante "pai" e a 2db+x

Herdar o cursor do pai (`breeding.py:280`) é a única variante que trata o chat como
**continuação de uma conversa**, não como arquivo nem como presente: o substituto
continua de onde a linhagem parou. É coerente com §8.1 ("chat para os vivos") no
sentido em que o substituto é um vivo que substitui outro vivo da mesma linhagem —
mas introduz uma dependência nova: o estado de leitura do pai passa a fazer parte do
que se herda, e o dedup/aceites são **partilhados por referência** com o pai
(`breeding.py:282-289`), não copiados. Se o pai continuar vivo (não é o caso no
temporal — o substituto nasce porque o pai morreu — mas é o caso no clássico, onde
`breed` cria filhos de pais vivos), pai e filho partilhariam o mesmo conjunto de
dedup. No caminho temporal atual o pai está morto, por isso a partilha é inócua;
num futuro caminho clássico com a mesma técnica, seria preciso copiar, não partilhar.
(A verificar na implementação da decisão — ver §8.)

---

## 4. Interação com o cursor persistido no `reset()` (Onda 2, C-B5)

- **O reset preserva; o nascimento decide.** `reset()` copia cursor + dedup + aceites
  para o episódio novo (`episode.py:4799-4805`, `:4896-4902`). Um indivíduo que faz
  reset **não** re-ingere nada, qualquer que seja a decisão 8 — a decisão só vale
  para o instante do nascimento.
- **Dedup por `message_id`: existe para todos os tipos.** `transition-evidence`:
  `_collective_transition_evidence_message_ids` (`episode.py:4106-4112`); tipos de
  chat: `_collective_chat_message_ids` (`episode.py:3979-3981`); aceites genéricos:
  `_collective_interaction_acceptance` (C-B3). Por isso, **mesmo com cursor 0, nada
  dobra**: re-ler o histórico após um reset não duplica agregados (foi o bug C-B5,
  corrigido), e um recém-nascido com cursor 0 processa cada mensagem histórica
  **uma vez** — o problema é o custo e o conteúdo, não a duplicação.
- **Mas o dedup é por indivíduo, não global.** Os conjuntos nascem vazios em cada
  episódio novo (exceto via `reset()` ou via herança do pai em `breed_replacement`).
  Dois recém-nascidos com cursor 0 leem e processam o mesmo histórico
  independentemente — não há "já foi lido pelo coletivo, não preciso de ler".
- **Armadilha a notar:** com cursor 0, o recém-nascido re-ingere também as mensagens
  que **ele próprio** publicaria se já tivesse vivido — não há auto-eco aqui porque
  ele ainda não publicou nada; mas as mensagens dos seus **ancestrais de linhagem**
  são re-ingeridas como se fossem de terceiros (o filtro de auto-eco é por
  `sender_id == agent_id`, `episode.py:3993` e `:4070-4073`, e o `agent_id` do filho
  é novo). No caminho `_make_life`, isto é tratado de outra forma: a baseline exclui
  os remetentes da linhagem (`collective_excluded_senders`, `run_a_to_b_population.py:460-473`).
  Com cursor 0, não há exclusão de linhagem.

---

## 5. Risco para o segredo de B

### 5.1 O que foi verificado (evidência, não alegação)

B **não viaja no chat** em nenhuma variante, por quatro camadas independentes:

1. **B nunca é ofertado nem publicado como localização.** `final-point-found` não
   está em `_shared_location_discovery_ids` (`episode.py:1323`) nem em
   `_landmark_kind_for_discovery_id` (`:1359-1374`); `register_validated_landmark`
   nunca é chamado com GOAL fora de `_seed_validated_final_point` (`:1293` é o único
   sítio, e é semeadura, não oferta). Confirmado também em REGRAS §10.2 (D3) e na
   auditoria §2 (H-G3) e §4.
2. **Os payloads de chat não carregam coordenadas.** O único `experience-note`
   automático (`episode.py:4671-4683`) leva só `subject`/`result`/`outcome`/
   `classification`/`discovery_tick`/`lesson`/`evidence` — texto genérico, sem célula.
   `transition-evidence` leva `context_signature` (hash da observação, sem vetor de
   objetivo), `reward`, `consequences` (nomes) e `outcome` (`episode.py:2624-2645`).
3. **Os nomes de consequência excluem B.** O conjunto fixo que alimenta
   `transition-evidence` (`episode.py:2597-2603`) é: `collision.resolved`,
   `discovery.new`, `item.collected`, `door.opened`, `door.unlocked`,
   `entity.activated`, `entity.teleported`, `trap.triggered`, `discovery.known`,
   `inactivity.penalty`, `exploration.pressure`. **`final-point-found`,
   `goal.reached`, `phase.won`, `objective.completed` não estão lá** — a vitória e a
   descoberta de B não geram `transition-evidence` com o seu nome.
4. **Sanitização na leitura.** Todo payload lido passa por
   `_sanitize_collective_payload` (`world_knowledge.py:685`), que remove coordenadas
   e vetores; eventos `MISSION_SECRET` estão fora de todas as listas de publicação
   (auditoria §4, "Correto (comunicação)").

### 5.2 A pergunta específica: cursor 0 re-ingere B validado "como chat"?

**Não — e mesmo que ingerisse, não mudaria nada na prática.** O recém-nascido recebe
B validado pelo canal de semeadura (`_seed_validated_final_point`, chamado no
nascimento e na re-verificação periódica de 25 ticks, `episode.py:1504-1506`), que
**não depende do cursor** e só dispara depois de validação por 2 fontes (o canal
legítimo, decidido por Alexandre em 2026-12-10: "tudo descoberto é partilhado"). O
chat não é uma segunda via de entrega de B: não há mensagem com B para re-ingerir.
A distinção "como chat vs. como herança" é, para B, **só de proveniência registada**
(origem `"memory"` na semeadura vs. aceite de chat) — e o conteúdo é o mesmo, porque
o conteúdo vem sempre do registo validado.

### 5.3 Resíduo honesto (único): um sinal de existência, sem localização

Há um resíduo teórico, sem localização: o tick em que alguém encontra B dá +50
(`final-point-found`, `domain/scoring_table.py`) e esse tick publica uma
`transition-evidence` com `reward` +50 (ou +51, com a célula nova) e consequência
`discovery.new` — sem nome de B e sem coordenadas. Um recém-nascido com cursor 0
re-ingere essa mensagem e vê "alguém, nalgum contexto, recebeu +50". Isto revela
**que** uma grande recompensa aconteceu, não **onde** nem **o quê**. E deixa de ser
informação sensível no momento em que B valida (2ª fonte): a partir daí o próprio
recém-nascido recebe a localização de B pela semeadura. Antes da validação (1ª
fonte), o sinal +50 existe no histórico, mas não é acionável — não há célula, vetor
ou direção na mensagem, e a assinatura de contexto é um hash da observação do
remetente, não um mapa. Classificação: **resíduo de existência, não vazamento de
localização**. Se Alexandre considerar que nem a existência deve ser visível a
nascidos depois, isso é uma restrição adicional ao `transition-evidence` (filtrar
recompensas acima de um limiar, ou excluir o tick de B da publicação) — fora do
âmbito da decisão 8, e a registar como decisão separada se for o caso.

### 5.4 O que o cursor 0 **não** faz (para não confundir com H-G2/D7)

- Não reintroduz o vazamento de forma das células secretas (H-G2/D7): esse vazamento
  é por **visitas herdadas** (`build_inherited_map_records`), não por chat. O cursor
  não toca na herança de visitas.
- Não contorna o portão de segredo de visitas (`_record_spatial_visit`): as células
  aceites via chat entram no mapa como conhecidas pela via de aceite, com o filtro de
  células secretas semânticas (`episode.py:3905-3910`, `_pull_validated_map_offers`),
  e B nunca é oferta.

---

## 6. Opções (neutras — nenhuma escolhida)

### Opção A — Cursor 0 (relê todo o histórico)

O recém-nascido nasce como se tivesse estado presente desde o início do experimento.

| Prós | Contras |
|---|---|
| Máxima continuidade de conhecimento: o recém-nascido herda **toda** a evidência coletiva acumulada (overlay semântico completo desde o tick 0). | Custo: ≥ 7 ticks de dreno + ~1,9 M de linhas lidas por geração (teto, gen. 16) + conjuntos de dedup com ~68 mil ids por indivíduo. |
| Semântica mais simples de explicar ("o chat é a memória do coletivo; quem nasce lê tudo"). | Borra a fronteira §8.1 (chat para os vivos vs. herança para os nascidos depois): o nascido depois recebe história não validada por um canal que §8.1 reserva aos vivos. |
| Nenhum risco de perder mensagens publicadas entre a última ingestão de alguém e o nascimento. | Re-ingere mensagens da própria linhagem como se fossem de terceiros (sem exclusão de linhagem — ver §4). |
| Compatível com o default atual do `__init__` (`episode.py:735`): é só **não** sobrescrever. | O recém-nascido vê o resíduo +50 (§5.3) de toda a história, incluindo B encontrado antes de validar (existência, sem localização). |
| | Em vida curta (131–212 ticks), o dreno consome ~3–5% da vida. |

### Opção B — Cursor latest (só o futuro)

O recém-nascido só vê o que for publicado depois do seu nascimento.

| Prós | Contras |
|---|---|
| Custo zero de backlog; conjuntos de dedup começam vazios; nascimento barato. | O recém-nascido nasce **cego** para tudo o que o coletivo já aprendeu por chat — incluindo evidência recente e útil (ex.: armadilhas e teleporte aprendidos na geração anterior por via não validada). |
| Fronteira §8.1 nítida: nascido depois recebe só o validado (herança + semeadura); o chat é só para quem estava vivo. | Mensagens publicadas entre o instante do `latest_message_id` e a primeira ingestão do recém-nascido são perdidas **para ele**? Não — o cursor é fixado no nascimento e a primeira ingestão lê tudo depois dele; nada se perde depois do nascimento. A perda é só do **passado**. |
| É o que `wire_chat` e `_make_life` já fazem: 2 dos 3 caminhos vivos já usam esta semântica. | Se o conhecimento validado ainda não cobrir algo que só existe no chat (ex.: `transition-evidence` nunca validada), o recém-nascido nunca o vê — nem por herança (H-G3) nem por chat. |
| Elimina o resíduo §5.3 para nascidos depois. | |
| Testes já travam esta semântica no exemplo (`test_2plusx_message_cursor_starts_at_the_latest_message`). | |

### Opção C — Cursor do pai (continua a conversa da linhagem)

O substituto começa onde o pai parou de ler. Já implementado como **provisório** em
`breed_replacement` (`breeding.py:280`).

| Prós | Contras |
|---|---|
| Nem relê tudo (custo ≈ 0) nem cega para o passado recente: vê o que o pai ainda não tinha lido. | Só faz sentido quando há um **pai** com cursor — não cobre o nascimento inicial da geração (sem pai) nem a fábrica crua. Precisa de uma regra para esses casos (latest? 0?). |
| Coerente com a ideia de linhagem: a conversa é da linhagem, não do indivíduo. | Partilha dedup/aceites **por referência** com o pai (`breeding.py:282-289`): se o pai continuar vivo (clássico), pai e filho partilham o mesmo estado de leitura — precisa de cópia nesse caso. |
| Evita a perda da janela entre a última ingestão do pai e o nascimento (a única janela que `latest` também cobre — ver nota abaixo). | O cursor do pai pode estar atrasado (o pai pode não ter ingerido há muitos ticks): o filho herda o atraso e relê o backlog do pai. |
| | Acopla o estado de leitura à herança — mistura um estado efémero de vida com a linhagem, que §8.1 trata como canais separados. |

Nota: a janela "entre a última ingestão do pai e o nascimento" que a opção C cobre é
pequena — `latest` cobre-a também, porque `latest` é medido **no nascimento**. A
diferença real entre B e C é só o passado **anterior à última ingestão do pai**: C
entrega-o (o filho lê o que o pai ainda não leu), B não.

### Opção D — Latest + baseline somente-leitura (terceira via, já existe no exemplo)

É o que `_make_life` já faz (`run_a_to_b_population.py:460-474`): cursor latest para
as **mensagens**, mais a baseline do depósito de experiência congelada no nascimento
(`as_of`), consultada por contexto, sem a própria linhagem.

| Prós | Contras |
|---|---|
| O recém-nascido vê o passado **como agregado** (por assinatura de contexto), não como 68 mil mensagens: custo de ingestão zero, sem dreno, sem conjuntos de dedup gigantes. | Exige o depósito de experiência (`CollectiveExperienceDeposit`) e o arquivamento por TTL — infraestrutura que só o exemplo usa; o caminho de produção (`LiveRun`) não a tem. |
| A baseline é congelada no nascimento e exclui a linhagem — sem re-ingestão, sem auto-eco de ancestral. | A baseline é um **quarto** mecanismo (além de herança, chat e semeadura validada) — soma complexidade e mais um sítio de verdade. |
| Reconcilia B e C: passado visível em agregado, futuro por mensagens. | O que a baseline cobre é só o que foi arquivado (TTL); mensagens ainda vivas no chat mas anteriores ao nascimento não estão na baseline — ficam invisíveis. |

### Opção E — Cursor = ponto da última validação coletiva (variante pedida na missão)

Fixar o cursor no `message_id` da última mensagem publicada **antes da última
validação coletiva** — isto é, o recém-nascido relê o chat desde a última descoberta
validada, mas não o histórico anterior.

| Estado | O que falta para existir |
|---|---|
| **Não implementável como está.** Validações não são mensagens: acontecem em `CollectiveMemory` (`validated_final_point`, `validated_spatial_offers`), que não regista `message_id`. Não existe hoje nenhum mapeamento validação → `message_id`. | Registar, em cada validação, o `latest_message_id` do mapa nesse instante (ou o `message_id` da mensagem que reportou a descoberta, quando existir), e expor um `cursor_of_last_validation(map_id)` no `WorldKnowledgeMemory`/`CollectiveMemory`. |
| | Decidir **qual** validação conta (qualquer descoberta? só B? só a última de qualquer tipo?) e o que acontece quando ainda não houve nenhuma validação (cursor 0? latest?). |
| Prós (se implementada): o recém-nascido vê o contexto recente que levou à última validação, sem o histórico inteiro; o ponto de corte tem significado (não é um instante arbitrário). | Contras: é a opção mais complexa; o corte "desde a última validação" pode ser tão grande como o histórico inteiro (se a última validação foi há muitas gerações) ou tão pequeno como latest (se validou agora mesmo) — o comportamento é imprevisível sem medir. E o conteúdo que ela entrega (evidência não validada recente) é o mesmo que a opção C já entrega por um mecanismo mais simples. |

### Quadro comparativo

| | A: 0 | B: latest | C: pai | D: latest+baseline | E: última validação |
|---|---|---|---|---|---|
| Mensagens re-lidas (gen. 16) | ~62 mil | 0 | backlog do pai | 0 (+ agregado) | 0 – 62 mil |
| Custo de nascimento | alto | zero | ~zero | zero (+ baseline) | zero–alto |
| Vê o passado não validado | todo | nada | o não lido pelo pai | em agregado | o recente |
| Fronteira §8.1 | borrada | nítida | por linhagem | nítida p/ mensagens | nítida |
| Implementação | nada a fazer | 1 linha por caminho | já existe (provisório) | exige depósito no `LiveRun` | exige mapeamento novo |
| B (localização) | igual em todas (semeadura) | igual | igual | igual | igual |

---

## 7. O que é implementável sem decisão (se houver algo)

Nada que mude a semântica pode ser implementado sem a decisão 8 — e a lista abaixo
foi verificada uma a uma contra esse critério:

1. **Testes de medição (sem escolher).** Medir, por variante, quantas mensagens um
   recém-nascido recebe na primeira ingestão, quantos ticks demora o dreno e quanto
   crescem os conjuntos de dedup — nos três caminhos, com o volume do experimento
   real (68 mil mensagens). Estes testes **não** fixam nenhuma semântica; só
   quantificam. (A medição controlada desta investigação, §2.2, pode ser a base.)
2. **Travar o comportamento atual por caminho (pinning, sem escolher).** Testes que
   afirmam o que cada caminho faz **hoje** (0 na fábrica crua, latest no `wire_chat` /
   `_make_life`, pai no `breed_replacement`) — para que a futura correção mude os
   testes conscientemente, não por acidente. Parcialmente já existe: latest está
   travado em `test_example_run_a_to_b_make_life.py:408-419` e `:545-556`; o cursor do
   pai em `test_temporal_replacement_wiring.py:153`; o reset em
   `test_chat_vivos_c_b3_c_b4_c_b5.py:405,442`. **Falta** um teste que trave o 0 da
   fábrica/coordenador crus — hoje nenhum teste afirma que um episódio de fábrica sem
   `wire_chat` nasce com cursor 0.
3. **Uma função única de definição do cursor (refatoração mecânica, sem mudar valores).**
   Extrair `set_newborn_cursor(episode, value)` / `newborn_cursor(memory, map_id, mode)`
   e chamar nos quatro sítios com o valor que cada um já usa. Não muda comportamento;
   torna a futura correção uma mudança num só sítio. (Não altera `REGRAS_DO_PROJETO.md`.)
4. **Documentar a divergência onde ela vive.** Um comentário em `episode.py:735`
   (default 0) e em `breeding.py:280` (provisório) a apontar para a decisão 8 — já
   existe parcialmente no `breeding.py`; falta no `__init__` do episódio.
5. **NÃO é implementável sem decisão:** unificar os caminhos num só valor (isso **é**
   a decisão); mudar o `wire_chat`, o `_make_life` ou o `breed_replacement` para outro
   valor; escrever a semântica em `REGRAS_DO_PROJETO.md` §8 (a regra nova precisa de
   aprovação de Alexandre); apagar o default 0.

---

## 8. Testes necessários para validar a futura correção

Para qualquer opção escolhida, a correção deve ser validada por:

1. **Teste por caminho (4 testes, um por sítio):** fábrica crua, `LiveRun`,
   `TemporalLiveRun`, `_make_life` (inicial + reposição) e `breed_replacement` —
   cada um afirma o cursor do recém-nascido **igual ao valor decidido**, com um chat
   pré-povoado (ex.: 50 mensagens antes do nascimento + 5 depois). Hoje só 2 dos 5
   caminhos têm teste de cursor (`_make_life` e `breed_replacement`).
2. **Teste de contagem (o que o recém-nascido recebe):** com o histórico do experimento
   real como referência de volume (ou um sintético de 1.000 mensagens, como §2.2),
   afirmar `messages_received` na 1ª ingestão e o cursor final — por variante. Para
   a opção A, afirmar também o número de ticks de dreno (limite 10.000/chamada).
3. **Teste de não-duplicação:** recém-nascido + `reset()` + re-ingestão — agregados
   (`reward_sum`/`count`) e linhas no banco individual não dobram (o padrão de
   `test_reset_does_not_duplicate_transition_evidence_aggregates`,
   `test_chat_vivos_c_b3_c_b4_c_b5.py:388-433`, estendido ao nascimento).
4. **Teste de não-vazamento de B:** recém-nascido com B validado no coletivo + chat
   com histórico — afirmar que o mapa individual tem B por semeadura (`origin ==
   "memory"`, marco GOAL) e que **nenhuma** mensagem ingerida contém a célula de B
   (varrer `_collective_chat_knowledge` e `_collective_context_evidence` por
   coordenadas/célula). Para a opção A, afirmar ainda que nenhuma
   `transition-evidence` ingerida tem consequência `final-point-found`/`goal.reached`.
5. **Teste de exclusão de linhagem (só opções A e C):** mensagens publicadas por
   ancestrais da linhagem do recém-nascido não são re-ingeridas como se fossem de
   terceiros (ou são marcadas como tal) — o comportamento que a baseline do `_make_life`
   já tem e que o cursor 0 não tem (§4).
6. **Teste de custo (medição):** tempo de ingestão do recém-nascido e tamanho dos
   conjuntos de dedup após a 1ª ingestão, com 10 mil mensagens — para provar que a
   opção escolhida não estoura a vida média (131–212 ticks) nem a memória por
   indivíduo.
7. **Teste de regressão dos existentes:** os testes que hoje travam latest
   (`test_example_run_a_to_b_make_life.py:408-419`, `:545-556`) e pai
   (`test_temporal_replacement_wiring.py:153`) devem ser **atualizados** para o valor
   decidido (não apagados nem enfraquecidos) — e o teste de reset
   (`test_chat_vivos_c_b3_c_b4_c_b5.py:405,442`) deve continuar a passar sem alteração.
8. **Suíte completa** no HEAD da correção (a suíte está verde no HEAD atual desta
   investigação — `AUDITORIA-FINAL-C-B1-2026-12-11.md` §4: 3.172 passed, 1 skipped —
   por isso qualquer regressão é detetável).

---

## 9. Notas e limitações da investigação

- **Números do experimento:** medidos no banco parado de
  `~/workspace/experimento-12x12-fase2-2026-12-10/memory/world-knowledge.sqlite3`
  (somente leitura, via `sqlite3` CLI). Os totais por geração somam 68.682; a geração
  17 está parcial (1.099) porque o experimento foi parado por Alexandre na geração 16.
  O mapa tem um único `map_id`; não há outros mapas no banco.
- **Medição controlada:** `/tmp/medir_cursor_cb11.py` (efémero, não commitado), com
  `WorldKnowledgeMemory` real e `read_messages` real; 1.000 mensagens publicadas e
  lidas com cada cursor.
- **Não verificado:** o custo em tempo real do dreno de 62 mil mensagens (só o número
  de chamadas/ticks, não milissegundos) — fica para o teste de custo (§8.6). Também
  não foi medido o tamanho em memória dos conjuntos de dedup — só a cardinalidade.
- **Pressuposto confirmado:** nenhum caminho de produção vivo usa cursor 0 hoje; a
  divergência é entre caminhos vivos (latest vs. pai) e um caminho latente (0). Se
  algum outro executor (ex.: `run_a_to_b` direto, ou um runner novo) usar a fábrica
  sem `wire_chat`, ele nasce com 0 silenciosamente — é o único sítio onde a decisão
  8 muda comportamento observável sem tocar num teste existente.
