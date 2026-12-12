# Reconciliação — Decisão 8 (C-B11): cursor do recém-nascido no chat

**Branch:** `fix/chat-vivos-2026-12-10` · **HEAD investigado:** `b1639a0e`
**Data:** 2026-12-12 · **Âmbito:** somente leitura + este documento + sondas de
caracterização. Nenhum código funcional, teste existente ou
`REGRAS_DO_PROJETO.md` foi alterado. Nenhuma alternativa foi escolhida.

**Documentos reconciliados:**

- **Dossiê A** (commit `38c8b438`): `DECISAO-8-C-B11-D5-2026-12-12.md`
  (a parte D5 desse dossiê está fora desta reconciliação).
- **Dossiê B** (commit `00b773d5`): `PROPOSTA-DECISAO-8-CB11-2026-12-11.md`.
- Sondas existentes: `tests/test_decisao8_cursor_sonda.py` (6 testes).
- Sondas novas desta reconciliação:
  `tests/test_decisao8_reconciliacao_sonda.py` (4 testes, §7).
- Base normativa: `REGRAS_DO_PROJETO.md` §8 (2db+x); auditoria
  `AUDITORIA-COMPLETA-2026-12-11.md` §4 C-B11 e §7 item 8 (não commitada,
  não tocada).

---

## 0. Resposta à pergunta central

**Os dois dossiês propõem o mesmo núcleo de três mecanismos, com
completudes diferentes, mais três mecanismos distintos — e as letras das
opções colidem.** Não é "o mesmo mecanismo com nomes diferentes" nem
"mecanismos totalmente diferentes":

| ID nesta reconciliação | Mecanismo | Dossiê A | Dossiê B | Relação |
|---|---|---|---|---|
| **P1** | cursor **0** (relê o histórico) | 8-A | A | idêntico |
| **P2** | cursor **latest** (só o futuro) | 8-B | B | idêntico |
| **P3** | cursor **do pai** | 8-C = pai **+ latest quando não há pai** (compósito completo) | C = pai puro, **sem regra para nascimento sem pai** (incompleto) | mesmo mecanismo, A completa o que B deixa aberto |
| **P4** | **latest + baseline** somente-leitura do depósito | não existe como opção (o exemplo é tratado como "latest") | D | mecanismo distinto: **não é um valor de cursor** — é o cursor de P2 mais um canal lateral de agregado |
| **P5** | cursor na **última validação** coletiva | não existe | E | mecanismo distinto, **não implementável hoje** (sem mapeamento validação→`message_id`) |
| **P6** (extra) | **replay limitado** (`max(0, latest−N)`) | 8-D | não existe | mecanismo distinto; **a letra D significa coisas diferentes nos dois dossiês** (A: replay N; B: baseline) |

Consequência prática: apresentar "opção C" ou "opção D" a Alexandre sem o
prefixo do dossiê é ambíguo. Esta reconciliação usa P1–P6 daqui em diante.

**Três achados novos mudam o peso da decisão** (detalhe em §1–§2):

1. **O conteúdo histórico real está vazio de efeito.** No banco parado do
   12×12 (`experimento-12x12-fase2-2026-12-10/memory/world-knowledge.sqlite3`,
   leitura somente-leitura nesta reconciliação), as **68.127
   `transition-evidence` (99,2% de 68.682) têm todas
   `context_signature = None`** — o emissor só preenche a assinatura com
   `semantic_memory` ligada (`episode.py:2615-2618`), que esse runner não
   ligava. O receptor **descarta** evidência sem assinatura
   (`episode.py:4072-4074`, sonda 2): com cursor 0 o recém-nascido **lê**
   ≈62 mil mensagens e **não absorve nenhuma** delas (sem overlay, sem
   dedup, sem gravação no banco individual). O custo de leitura de P1 é
   real; o benefício de conteúdo afirmado pelos dois dossiês, para esse
   banco, é zero. O mesmo esvazia P4 nesse banco: o depósito arquiva sob
   assinatura `""` e `load_collective_baseline` ignora assinatura vazia
   (`semantic_memory.py:165-180`, sonda 3).
2. **Cursor do pai ≠ continuidade de conteúdo.** O substituto herda a
   posição e os conjuntos de dedup/aceite por referência
   (`breeding.py:280-289`), mas **não** herda
   `_collective_chat_knowledge` nem `_collective_context_evidence` do pai
   (sonda 1). Tudo o que o pai já ingeriu (≤ cursor) fica
   **permanentemente fora** do filho. Os dois dossiês descrevem P3 como
   "continua a conversa / sem perder"; a posição continua, o conteúdo não.
3. **`wire_chat` não distingue nascido de vivo.** Fixa o cursor de
   **todos** os membros em `latest` (`live_run.py:64-75`); reaplicado a
   uma população viva, salta mensagens não lidas (sonda 4). Unificar a
   semântica dentro dele sem guarda apagaria backlog de vivos.

---

## 1. Semântica exata do cursor hoje — três valores, quatro sítios de escrita

Confirmado por grep exaustivo de `_collective_message_cursor` em `src/`:
**só há quatro sítios de escrita** além do avanço na ingestão
(`episode.py:3959-3960`) e do `reset()` (`episode.py:4799/4896`).

| Sítio | Valor | Evidência |
|---|---|---|
| `EpisodeRunner.__init__` | **0** (latente até alguém sobrescrever) | `engine/episode.py:735` |
| `wire_chat` (LiveRun `:124`, TemporalLiveRun `:588`) | **latest** no instante da fiação | `service/live_run.py:60-78` (`:64`, `:75`); `latest_message_id` = `MAX(message_id)` por `map_id`, 0 se vazio (`memory/world_knowledge.py:631-641`) |
| `_make_life` (exemplo; inicial e reposição) | **latest** + baseline se houver depósito | `examples/run_a_to_b_population.py:460-474` (cursor em `:474` **incondicional**; baseline só se `experience_deposit is not None`) |
| `breed_replacement` (substituto temporal) | **cursor do pai** (provisório, documentado no código) | `evolution/breeding.py:274-289` (`:280`; comentário diz "decisão provisória… decisão 8 ainda aberta") |

Precisões que os dossiês não fazem ou fazem mal:

- **O 0 não é só "latente sem fiação".** `PopulationFactory.create` com
  `world_knowledge_memory` liga publicação+recepção contínua
  (`evolution/population.py:500-505`; o setter
  `collective_communication_enabled` põe `collective_receive_mode =
  "continuous"`, `episode.py:1717-1720`) e **não toca no cursor**;
  `EvolutionCoordinator.begin_generation` faz o mesmo
  (`evolution/coordinator.py:466-472`). Fábrica+coordenador **sem**
  `wire_chat` depois = recém-nascidos a ingerir o histórico inteiro
  ativamente. É o `wire_chat` posterior (LiveRun/TemporalLiveRun) que
  sobrescreve para latest. A sonda existente pina isto
  (`test_factory_and_coordinator_newborn_cursor_is_zero`).
- **O filho clássico (`breed`) nasce desconectado e com cursor 0**: a
  fábrica é chamada sem `world_knowledge_memory`
  (`evolution/breeding.py:111-129`); só um `wire_chat` posterior o liga
  (em latest). P3 hoje só existe no caminho temporal.
- **`map_id` não é o mesmo nos caminhos**: `wire_chat` usa
  `{phase}:revision:{rev}`; o exemplo usa `…:grid:10`. Valores de cursor
  de `map_id`s diferentes não são comparáveis — qualquer unificação tem
  de ser parametrizada por `map_id` (a sonda existente já documenta isto).
- **Ingestão**: `read_collective_messages(after_message_id=cursor,
  limit=10_000)` (`episode.py:3954-3957`), 1×/tick em `continuous`
  (guarda `_chat_ingested_tick`, `episode.py:961-967`), no fim do
  `step()` em `batch` (`:2731-2736`), nada em `off`. O cursor avança
  **antes** de interpretar cada mensagem (`:3958-3961`): mensagem
  inválida depois do avanço nunca é relida (só contada,
  `_drop_invalid_transition_evidence`, `:3935-3944`). A leitura filtra
  por envelope (só PUBLIC ou endereçado ao leitor; MISSION_SECRET e
  classe desconhecida falham fechado) e sanitiza o payload
  (`world_knowledge.py:1278-1334`, `read_messages`).
- **`reset()` preserva** cursor + dedup + aceites + baseline +
  remetentes excluídos (`episode.py:4787-4805`, `:4889-4902`) — a
  re-leitura só pode acontecer no nascimento. Confirmado nos dois dossiês.
- **O cursor não é persistido em banco nenhum.** Grep: nenhuma escrita
  do cursor em SQLite. Ele vive em memória no episódio, viaja no
  `reset()` (cópia em memória), no objeto do pai (`breed_replacement`) e
  no pickle de snapshot do TemporalLiveRun (`live_run.py:617-621`).
  Morte sem substituto temporal, ou recriação do episódio fora desses
  caminhos, perde a posição — e com o default 0, relê tudo.

### Custo quantificado — confirmado com uma correção de rótulo

Banco real re-medido somente-leitura nesta reconciliação: **68.682
mensagens**, um só `map_id`
(`key-door-teleport-12x12:revision:1:grid:10`), todas `public` sem
destinatário (logo, todas visíveis a qualquer leitor): 68.127
transition-evidence (99,2%), 421 inactivity-warning, 122
experience-note, 12 interaction-result. Por geração: 0→1.560 …
15→4.929, 16→5.390, 17 (parcial)→1.099.

- **≈62.193 é o acumulado das gerações 0–15**, ou seja, o que um
  recém-nascido **da geração 16** re-ingeriria com cursor 0. O número do
  dossiê B está certo; a tabela dele rotula mal a linha ("62.193 antes
  da gen. 17" — antes da 17 são 67.583). Ordem de grandeza confirmada.
- Drenar 62.193 com limite 10.000/chamada e 1 ingestão/tick leva
  **≥7 ticks** (B correto; A erra ao dizer "no primeiro tick / em 1 tick
  vive a experiência de todas as vidas", §1.3 do dossiê A).
- **Mas o efeito é ~zero nesse banco** (achado 1 do §0): das ≈62 mil,
  ~99% são transition-evidence sem assinatura, descartadas na ingestão;
  restam ~500 mensagens de chat/avisos com efeito possível (aceite como
  informação / registo no banco individual se ligado). O conjunto de
  dedup **não** cresce até 68 mil ids (o descarte é anterior ao registo
  no dedup, `episode.py:4072` antes de `:4086-4089`) — refuta B §2.3/§2.4
  e A §1.3 para este banco. Com assinatura válida (emissor com
  `semantic_memory`), as afirmações dos dossiês voltam a valer: é uma
  propriedade do emissor, não do cursor.
- Nenhuma transition-evidence do banco tem `reward ≥ 10` (máximo < 10) e
  as consequências são só `discovery.known` (66.965),
  `collision.resolved` (879), `entity.teleported` (182),
  `trap.triggered` (140), `item.collected` (9), `door.unlocked` (9),
  `door.opened` (3). O "resíduo +50" de B §5.3 **não existe neste
  banco**; é teórico para um emissor futuro com assinatura (a lista de
  consequências exclui `goal.reached`/`final-point-found`,
  `episode.py:2597-2603`, mas o `reward` do tick somaria o +50).

---

## 2. Tabela de comparação por assunto

Situação: **confirmado** (código prova) · **superado** (outro dossiê ou
medição nova substitui) · **inconclusivo** (sem evidência suficiente) ·
**conflitante** (dossiês divergem entre si ou do código).

| Assunto | Conclusão anterior (dossiê A) | Conclusão atual (dossiê B) | Divergência | Evidência | Situação | Impacto se a decisão for tomada incorretamente |
|---|---|---|---|---|---|---|
| Quantas semânticas hoje | Três (0 / latest / pai) | Três (idem) | Nenhuma; a auditoria dizia duas | §1 desta reconciliação; `episode.py:735`, `live_run.py:75`, `breeding.py:280`, `run_a_to_b_population.py:474` | confirmado | Decidir sobre "0 vs latest" e esquecer o pai deixa o substituto temporal fora da regra |
| Opções apresentadas | 8-A 0, 8-B latest, 8-C pai+latest, 8-D replay N | A 0, B latest, C pai, D latest+baseline, E última validação | Conjuntos diferentes; letras C/D colidem (§0) | A §3.1; B §6 | conflitante (nomenclatura) | Alexandre escolhe "D" pensando replay e recebe baseline (ou vice-versa) |
| Regra sem pai em P3 | Latest na geração sem pai (compósito) | Aberta ("precisa de uma regra") | A completa B | A §3.1/§3.3; B §6 opção C | superado (B incompleto) | Implementar P3 puro deixa geração inicial/fábrica no default 0 silencioso |
| Baseline do exemplo | Exemplo = latest (baseline omitida) | Latest + baseline somente-leitura, sem linhagem, congelada em `as_of` | A omite um mecanismo vivo | `run_a_to_b_population.py:460-474`; `experience_deposit.py:208-290` | superado (A incompleto) | Decidir P2 "como o exemplo já faz" sem saber que o exemplo entrega passado agregado |
| Última validação (P5) | Ausente | Não implementável: sem mapeamento validação→`message_id` | Só B | Grep: nenhum `cursor_of_last_validation` nem registo de `message_id` em `collective_memory.py` | confirmado | Escolher P5 sem o mapeamento = projeto novo disfarçado de linha de cursor |
| Replay limitado (P6) | Opção 8-D, não recomendada (N arbitrário) | Ausente | Só A | A §3.1/§3.3 | confirmado (como descrição) | N em ids ≠ N mensagens visíveis (filtro de envelope + buracos de id); calibração sem fundamento |
| Cursor latente no 12×12 | Runner flags-ligadas nunca passa `world_knowledge_memory` → cursor irrelevante nesse re-run | Banco fase2 tem 68.682 mensagens via `_make_life` (chat ligado, latest+baseline) | Runners diferentes; ambos verdadeiros no seu âmbito | A §1.6 (`population.py:409-415`); banco medido §1 | confirmado (com âmbito) | Generalizar "latente" adia a decisão onde ela já morde (exemplo/LiveRun/coordenador direto) |
| Fábrica/coordenador crus | Cursor 0, relê histórico | Cursor 0 "latente, sem fiação" | B subestima: há fiação contínua, falta só fixar cursor | `population.py:500-505`, `coordinator.py:466-472`, `episode.py:1717-1720`; sonda existente | conflitante (B impreciso) | Um executor novo com coordenador e sem `wire_chat` relê 62 mil mensagens sem ninguém ter decidido isso |
| Velocidade do dreno P1 | "No primeiro tick… em 1 tick" | ≥7 ticks (10.000/chamada, 1/tick) | A erra | `episode.py:3956`, `:961-967` | superado (A refutado) | Subestimar o custo de nascimento de P1 em ~7× |
| Efeito do histórico relido | Overlay cheio de evidência histórica | Overlay completo + dedup ~68 mil ids + upserts | Ambos assumem assinatura válida; no banco real é zero | Banco: 68.127/68.127 sem assinatura; `episode.py:2615-2618`, `:4072-4074`; sonda 2 | conflitante com o banco real | Escolher P1/P4 pelo "conhecimento herdado" que hoje não chega; ou rejeitar P1 pelo dedup que hoje não cresce |
| Continuidade em P3 | "Não relê nem perde… põe a conversa em dia" | "Nem relê tudo nem cega para o passado recente" | Ambos omitem a perda do já-ingerido pelo pai | `breeding.py:280-289` (só cursor+dedup+aceite); sonda 1 | conflitante com o código | Escolher P3 esperando continuidade de conteúdo e entregar um filho cego para tudo o que o pai aprendeu por chat |
| Janela morte→nascimento | P3 lê o publicado após a última ingestão do pai | Nota: latest também cobre essa janela (medido no nascimento); a diferença é o backlog não lido do pai | B corrige a ênfase de A | `live_run.py:64` (latest no nascimento); sonda existente do pai (latest = pai+3) | confirmado (B) | Valorizar P3 pela janela errada; o ganho real é só o backlog do pai |
| Perda pós-nascimento em P2 | Não tratada | Nada se perde depois do nascimento (1ª ingestão lê tudo após o cursor) | B completa | `episode.py:3954-3961` | confirmado | — |
| B via chat | Não vaza; B chega por semeadura validada, independente do cursor | Idem, + resíduo de existência +50 teórico | Concordam no essencial | `collective_memory.py:1345-1389` (ofertas só `spatial-cell:%`), `episode.py:1243-1286` (semeadura GOAL), `:1323-1374` (B/porta fora), sanitizador em `read_messages` | confirmado | Tratar a decisão 8 como decisão de segredo distrai do que ela é: decisão de conteúdo/custo |
| Resíduo +50 | Risco indireto menor (door.opened sem coordenadas) | Existência sem localização, se houver tick de B publicado | B mais preciso; nenhum dos dois mediu o banco | Banco: 0 mensagens com reward ≥10; consequências sem B (§1) | inconclusivo p/ futuro; ausente no banco | Filtrar recompensas por um resíduo que hoje não existe — ou ignorá-lo quando o emissor ganhar assinatura |
| 2db+x | P1 viola em espírito; P2 conforme; P3 conforme | Idem + P4 é 4.º mecanismo; fusão morte→herança inexistente torna a escolha intra-vida hoje | Concordam; B mais completo | REGRAS §8.1-8.2; `ARQUITETURA-2DB-PLUS-X.md` C-2DB-1/4/7; grep sem fusão morte→herança | confirmado | Escolher P1 sem registar em REGRAS §8 que o chat vira 2.ª herança cria regra silenciosa |
| Banco individual / morte | Histórico absorvido pode re-entrar na herança (decisão 3 aberta) | Hoje não atravessa gerações em nenhuma variante (sem fusão; `individual_memory` desligado na produção) | B mais preciso no presente | `individual_memory` só ligado no exemplo (`run_a_to_b_population.py:286,432`); produção: `getattr(...,None)` em `episode.py:4007+` | confirmado (B) | Decidir a pensar na herança de amanhã sem a decisão 3 — ou esquecer a deduplicação quando ela chegar |
| Teste que consagra P1 | `test_collective_chat_survives_sender_life…` obriga reescrita se ≠ P1 | Não menciona; lista testes de latest/pai/reset | A completa | `tests/test_collective_chat.py:54-74` (chama `_ingest` direto, cursor 0 default) | confirmado | Mudar a semântica e "corrigir" o teste sem perceber que ele afirma chat-como-herança como contrato |
| Recomendação | 8-C (P3 compósito); fallback 8-B; 8-D não | Neutro, sem recomendação | Só A recomenda | A §3.3; B §0/§6 | — (opinião, não facto) | — |
| Unificação num helper | Um `cursor_de_nascimento(...)` chamado pelos três caminhos | Refatoração mecânica sem mudar valores é implementável sem decisão | Concordam na direção | A §3.1; B §7 item 3 | confirmado (viável, §4) | Sem unificar o sítio, a próxima onda reintroduz a divergência |

---

## 3. Matriz das propostas × consequências

Leitura: "perdidos" = mensagens visíveis que o recém-nascido nunca lê;
"repetidos" = lidas/aplicadas mais de uma vez pelo mesmo indivíduo
(entre indivíduos, P1/P5/P6 repetem sempre — cada nascido relê).
Em todas: mensagens endereçadas a outro leitor, MISSION_SECRET e
expiradas por TTL antes do nascimento nunca chegam (filtro de envelope,
`world_knowledge.py:1278-1334`); mensagens inválidas (ex.:
transition-evidence sem assinatura) são lidas, descartadas e nunca
relidas (cursor avança antes, `episode.py:3958-3961`).

| | P1 zero | P2 latest | P3 pai (+latest sem pai) | P4 latest+baseline | P5 última validação | P6 replay N (extra) |
|---|---|---|---|---|---|---|
| **Perdidos** | Nenhum visível ainda no banco; só envelope/TTL/inválidas | Todo o passado visível pré-nascimento | Tudo ≤ cursor do pai **incl. o conteúdo que o pai ingeriu e não transferiu** (sonda 1); sem pai = P2 | Como P2 para mensagens; passado só como agregado arquivado (discretos da baseline sem consumidor em `src/` — `collective_baseline["events"]` ninguém lê) | Tudo antes da âncora; se nunca houve validação, regra por definir (0? latest?) | Tudo antes de `latest−N` |
| **Repetidos** | Nenhum na vida (cursor monotónico + dedup + reset preserva); cada nascido repete o histórico inteiro | Nenhum | Nenhum (dedup/aceite partilhados); mas o filho **muta os conjuntos do pai** por referência — inócuo com pai morto, errado se o pai viver (clássico) | Nenhum se `as_of` congelado respeitado (`baseline_context` subtrai lotes posteriores, `experience_deposit.py:208-244`); janela de corrida arquivo→latest pode **perder** mensagens publicadas entre os dois instantes | Nenhum na vida; cada nascido repete desde a âncora | Nenhum na vida; cada nascido repete N |
| **Anteriores ao nascimento** | Todos, como mensagens, incl. ancestrais da própria linhagem sem exclusão (auto-eco é por `agent_id`, novo no filho) | Nenhum | Só o backlog não lido do pai (incl. pós-morte do pai) | Agregado por contexto, **sem a própria linhagem** (`exclude_senders`), congelado em `as_of` | Os posteriores à última validação | Os últimos N ids |
| **Baseline necessária / onde vive** | Nenhuma | Nenhuma | Nenhuma; precisa da posição do pai (hoje só em memória no objeto do pai) | Depósito `CollectiveExperienceDeposit` (SQLite próprio, fora dos 2 fixos) + provider na `semantic_memory` do filho + `collective_baseline`/`collective_excluded_senders` no episódio (preservados no reset) | Âncora nova persistida: `map_id → message_id da última validação`, escrita no ato da validação (banco de chat ou coletivo — hoje não existe em nenhum) | Nenhuma; parâmetro N novo |
| **Custo (gen. 16, banco real)** | Ler ≈62.193 (≥7 ticks, 10k/tick); efeito ~500 mensagens úteis, resto descartado; 30 nascidos ≈1,9 M linhas lidas/geração (teto) | 0 | Backlog do pai (0–dezenas típico; pode ser grande se o pai não ingeria há muito — ex.: modo `off`) | 0 mensagens + arquivamento no nascimento + consulta de agregado por contexto sob demanda | 0–62 mil, imprevisível (depende de quando validou) | ≤N ids (mas N ids ≠ N visíveis) |
| **Consistência 2+X (§8)** | Tensão: chat vira 2.ª herança, fora da consulta 1×; maior consulta da vida ao banco de chat; sem fila nova, mas agrava o polling C-2DB-1 em volume | Conforme literal: chat p/ vivos, passado só via herança/semeadura | Conforme em espírito (linhagem retoma leitura); acopla estado efémero de leitura à herança | Mensagens conformes; depósito é **4.º armazenamento** fora do 2+X (auxiliar do chat, `ARQUITETURA-2DB-PLUS-X.md` §2) | Conforme se a âncora for escrita por evento (sem polling); duas bases (coletivo valida, chat ancora) sem transação comum = risco de ordem | Tensão menor que P1; parâmetro sem fundamento no desenho |
| **Vaza B?** | Não (localização). Resíduo teórico: nome `door.opened` + reward do tick de B, sem coordenadas — ausente no banco real | Não; nem o resíduo | Não; resíduo só se estiver no backlog do pai | Não (localização). Agregado pode somar reward de tick de B num contexto — existência+contexto, sem célula; hoje vazio por assinatura | Não; idem P1 para o troço relido | Não; idem P1 para N |
| **Banco individual do nascido** (se ligado; hoje só no exemplo) | Upserts por assinatura distinta + avisos/notas históricas (no banco real: só avisos/notas, TE descartada antes) | Só o que chegar em vida | Só backlog + vida; nada do pai | Nada da baseline (overlay somente-leitura, `semantic_memory.py:143-145`); só vida | Como P1, troço desde a âncora | Como P1, troço N |

**Relação pai vs latest, em uma frase:** o filho P3 ganha exatamente o
backlog que o pai não leu e perde exatamente tudo o que o pai leu (sem
transferência de conteúdo); o filho P2 perde os dois. P3 só é
estritamente melhor que P2 se o backlog do pai valer mais que a
simplicidade — e só é "continuidade" se a implementação futura também
transferir chat/evidência agregados do pai (ou os reconstruir), o que
hoje não acontece.

**Consistência chat ↔ memória individual ↔ herança, hoje:** o cursor não
vive em nenhum dos três bancos (só em memória/pickle, §1); o que a
ingestão grava no banco individual (quando ligado) são registos por
assinatura/aviso (`episode.py:4007-4168`), sem a posição de leitura; na
morte, nada disso funde para a herança (C-2DB-4, decisão 3 aberta) — a
única travessia geracional do chat hoje é o coletivo validado
(semeadura/ofertas), independente do cursor, e `transfer_inheritance`
(mapa+habilidades do pai, sem aceites de chat — H-G3). Logo, **hoje a
escolha do cursor afeta só a vida do indivíduo**; passará a afetar a
herança no dia da decisão 3, e aí P1/P5/P6 exigiriam deduplicação da
evidência re-ingerida contra a já herdada.

---

## 4. É possível unificar sem violar o 2+X? Sim — o sítio, não a escolha

Uma única função de nascimento, chamada por todos os caminhos, não cria
polling por tick nem fila (é uma leitura pontual no nascimento, como a
consulta 1× à herança): **não viola §8.2**; a conformidade com §8.1
depende da semântica escolhida (tabela §3), não da unificação.

O que mudaria exatamente, por sítio (desenho, não implementação):

1. **`engine/episode.py:735`** — o default 0 deixa de ser semântica e
   passa a "ainda não fiado" (ou a função é chamada na construção com
   memória+`map_id`); comentário a apontar para a decisão 8 (hoje só
   `breeding.py` o tem).
2. **`service/live_run.py:60-78` (`wire_chat`)** — passa a chamar a
   função **só para quem nasce**; vivos já fiados não têm o cursor
   reposto (sonda 4 mostra o salto atual). Idem chamada em `:124`/`:588`.
3. **`examples/run_a_to_b_population.py:460-474`** — cursor via função;
   baseline (P4) continua canal separado, ligado ou não conforme a
   decisão — não cabe numa função que só devolve um inteiro.
4. **`evolution/breeding.py:280-289`** — cursor via função (com
   `parent_cursor` quando P3); dedup/aceite partilhados por referência
   devem virar cópia se algum caminho futuro tiver pai vivo, e a
   transferência (ou não) de chat/evidência do pai tem de ser decidida
   junto (sonda 1).
5. **`evolution/population.py:500-505` e `evolution/coordinator.py:466-472`**
   — quem liga a recepção contínua tem de fixar o cursor na mesma
   operação; hoje ligam sem fixar (o 0 ativo silencioso).
6. **P5 exigiria ainda** escrita da âncora no ato da validação
   (`memory/collective_memory.py`, onde `validated_final_point`/
   `validated_spatial_offers` vivem) + leitura no nascimento — estado
   novo num banco fixo, fora da função de cursor.

P4 e P5, portanto, **não são unificáveis como "valor de cursor"**: são
mecanismos com estado próprio. P1/P2/P3/P6 são quatro valores da mesma
função.

---

## 5. Causas confirmadas vs hipóteses

**Confirmado no código/medição:**

- Três valores de cursor em quatro sítios; pai provisório documentado;
  reset preserva; ingestão 10k/tick com avanço antes de interpretar.
- Banco real: 68.682 mensagens, 99,2% TE, 100% da TE sem assinatura,
  0 com reward ≥10; acumulado pré-gen16 = 62.193.
- TE sem assinatura é descartada sem overlay/dedup/gravação (sonda 2);
  baseline dela carrega 0 (sonda 3); substituto não herda conteúdo
  ingerido pelo pai (sonda 1); `wire_chat` salta não-lidas de vivos
  (sonda 4).
- B não viaja no chat nem nas ofertas; chega por semeadura validada
  (2 fontes), independente do cursor. Porta nunca é marco validado (D3).
- Cursor não persistido em banco; fusão morte→herança inexistente;
  `individual_memory` desligado nos caminhos de produção.

**Hipóteses / não medido:**

- Resíduo +50 e overlay histórico "rico": só existiriam com emissor com
  `semantic_memory` ligada — nenhum banco medido o tem. Valor real do
  backlog para a decisão do cérebro: **não medido** em nenhuma variante.
- Custo em tempo (ms) do dreno de 62 mil: só contagem de
  chamadas/ticks; memória dos conjuntos: só cardinalidade.
- Backlog típico do pai em P3 ("0–dezenas"): plausível pela cadência de
  ingestão 1/tick, não medido em corrida temporal real.
- Que P4 "reconcilia" passado e futuro: no banco real entrega vazio
  (assinatura); com assinatura, o ganho sobre P2 é hipótese sem medição.

---

## 6. Dependências

- **Decisão 3 (H-G3/D8, herança de linhagem):** se aceites/evidência de
  chat passarem a viajar na linhagem ou na fusão morte→herança, P3 ganha
  a continuidade que hoje não tem e P1 passa a duplicar evidência —
  decidir 8 sem 3 é decidir com metade do desenho.
- **Emissor de transition-evidence sem assinatura** (achado transversal,
  decisão 5/C-B1 vizinha): enquanto `semantic_memory` não estiver ligada
  no emissor, P1/P4/P5/P6 entregam ~nada de evidência; a decisão 8 só
  tem conteúdo depois disso — ou deve ser tomada sabendo que hoje é
  sobre ~500 mensagens de chat/avisos por banco inteiro.
- **Fiação do chat no runner 12×12:** no runner flags-ligadas o cursor é
  latente (A §1.6); ligar o chat lá torna a decisão operativa e exige o
  sítio único do §4 antes, não depois.
- **C-2DB-1 (polling 1/tick):** ortogonal; nenhuma variante o cria nem
  o remove, P1 só multiplica volume nas primeiras leituras.
- **Coorte temporal travada / decisões 1–2:** sem relação direta, exceto
  que P3 só existe no caminho temporal que essas decisões governam.

---

## 7. Sondas e testes

**Sondas novas** (`tests/test_decisao8_reconciliacao_sonda.py`, 4 testes
de caracterização com propósito documentado no cabeçalho): conteúdo do
pai não herdado; TE sem assinatura lida-e-descartada; baseline de
assinatura vazia carrega 0; `wire_chat` salta não-lidas de vivo.

**Resultado:** `TMPDIR=~/tmp-nlg PYTHONPATH=src
~/workspace/nlg-musa-venv/bin/python -m pytest
tests/test_decisao8_reconciliacao_sonda.py
tests/test_decisao8_cursor_sonda.py -q` → **10 passed** (4 novas + 6
existentes) em 7,47 s. Nota: `python`/`pytest` não estão no PATH do
sistema; usado o venv do projeto (`nlg-musa-venv`), equivalente ao
comando pedido.

**Testes necessários para validar a futura implementação** (qualquer P):

1. Um teste por caminho de nascimento (fábrica+coordenador, LiveRun,
   TemporalLiveRun, `_make_life` inicial+reposição, `breed_replacement`,
   filho clássico) afirmando o cursor decidido, com banco pré-povoado —
   hoje só `_make_life`, pai e reset têm teste; o 0 da fábrica só tem a
   sonda.
2. Contagem de ingestão por variante (1.ª ingestão + ticks de dreno com
   >10.000 mensagens) e não-duplicação após `reset()`.
3. Conteúdo em P3: afirmar explicitamente se chat/evidência do pai
   atravessam ou não (hoje: não — sonda 1 deve ser atualizada para o
   comportamento decidido, não apagada).
4. Não-vazamento de B por variante: mapa tem B só por semeadura
   (`origin="memory"`, marco GOAL) e nenhuma mensagem ingerida contém a
   célula de B nem consequência `final-point-found`/`goal.reached`;
   para P1/P4/P5/P6, também o resíduo de reward.
5. Exclusão de linhagem (P1/P5/P6 não têm; P4 tem) e auto-eco de
   ancestrais afirmados como comportamento decidido.
6. `wire_chat` em população viva não salta não-lidas (sonda 4 invertida
   para o comportamento corrigido, se a unificação o tocar).
7. Atualizar — não apagar — `test_collective_chat_survives_sender_life…`
   se a semântica ≠ P1, e os testes que pinam latest/pai para o valor
   decidido; suíte completa no HEAD da correção.

---

## 8. Recomendação técnica fundamentada (recomendar ≠ escolher)

1. **Renomear antes de decidir:** apresentar P1–P6 (não letras), porque
   C e D colidem entre dossiês e P4/P5 não são valores de cursor.
2. **Unificar o sítio já, sem escolher o valor** (§4): uma função de
   cursor de nascimento chamada nos seis pontos, com guarda para vivos
   no `wire_chat`. É a única parte implementável sem decisão (B §7) e
   elimina o 0 silencioso da fábrica/coordenador.
3. **Entre os valores, P3 compósito (pai + latest sem pai, o 8-C de A)
   continua tecnicamente o mais defensável** — sem dreno O(histórico),
   sem cegar o backlog recente, conforme ao espírito do §8.1 e já
   provisório no código — **mas só com a perda de conteúdo do pai
   explicitamente decidida** (transferir chat/evidência agregados, ou
   aceitar a cegueira ≤cursor como desenho). Sem isso, P2 (latest puro)
   é mais honesto: perde o mesmo passado, sem fingir continuidade, e é
   o mais simples de explicar e testar.
4. **P1 só se Alexandre decidir que o chat é herança** — registado em
   REGRAS §8, com custo O(histórico) e conteúdo não validado aceites; e
   sabendo que, com o emissor atual, o histórico relido é ~99% descarte.
5. **P4 não como resposta à decisão 8**: é um quarto armazenamento com
   ganho hoje vazio (assinatura) e discretos sem consumidor; se o
   agregado histórico for desejado, é decisão própria, depois de a
   assinatura existir. **P5 não**: âncora nova, comportamento
   imprevisível, ganho duplicado por P3. **P6 não**: N arbitrário.
6. **Sequência sugerida:** corrigir/ligar a assinatura da
   transition-evidence no emissor → medir o valor do backlog → decidir
   8 (e 3) com conteúdo real. Decidir hoje é decidir sobre um canal
   quase vazio.

A escolha entre P1–P6 é de Alexandre; esta reconciliação só garante que
ele escolhe sobre mecanismos nomeados sem colisão, com os factos
confirmados no código e as afirmações refutadas assinaladas.
