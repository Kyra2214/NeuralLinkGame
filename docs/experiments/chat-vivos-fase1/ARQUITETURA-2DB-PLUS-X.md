# Arquitetura de bancos "2db+x" — mapeamento do código atual

**Decisão:** Alexandre, 2026-12-11 (ver `REGRAS_DO_PROJETO.md` §8, normativa).
**Branch:** `fix/chat-vivos-2026-12-10` · **HEAD:** `2b02e205` + correção P-G1 (não pushada).
**Auditoria de referência:** `AUDITORIA-COMPLETA-2026-12-11.md` (§1 G1–G9, §2 H-G1–H-G10, §4 C-B1–C-B11, §5).

## 1. A regra dura (REGRAS §8)

- **2 bancos FIXOS + 1 por indivíduo.**
- **(1) Banco de HERANÇA (fixo):** consultado **uma única vez, no nascimento**. Depois disso, não é consultado novamente durante a vida.
- **(2) Banco de CHAT (fixo):** é onde os indivíduos **vivos** recebem as atualizações.
- **(+1) Banco INDIVIDUAL por indivíduo:** as atualizações recebidas pelo chat são salvas no banco individual; **quando o indivíduo morre, o conteúdo do seu banco vai para o banco de herança**.
- A fonte de verdade são os bancos fixos; o banco individual é a cópia de trabalho do indivíduo.

### 1.1 Critérios de aceitação (REGRAS §8.2 e §8.3)

1. **Sem consulta por tick ao banco geral (§8.2):** nenhum caminho do sistema pode consultar o banco geral a cada tick. A atualização do chat chega ao indivíduo vivo sem polling por tick.
2. **Sem fila (§8.2):** não há fila de mensagens. A entrega não passa por enfileiramento com dreno.
3. **Cadência fixa de nascimento (§8.3):** o nascimento ocorre a cada `birth_interval` (padrão 5, configurável), com espaçamento constante independentemente do estado da fila — inclusive reposições após mortes simultâneas. A cadência fixa existe para **não gerar fila na herança**: nascimentos aglomerados geram mortes aglomeradas e escritas aglomeradas na herança.
4. **Padrões fixos (§8.4):** `route_planning` sempre ligado, sem opção; seed do experimento fixa em 7, sem opção.

Os critérios 1 e 2 **não** são atendidos pelo código atual (ver §5, conflitos C-2DB-1 a C-2DB-3). O critério 3 **não** é atendido (ver §6, conflito C-2DB-6, bug G5). Este documento registra os conflitos e propõe o desenho — **não** implementa a troca de desenho nesta onda (ver §5.4).

## 2. Mapeamento: objetos atuais → os 3 bancos

| Objeto atual (código) | Ficheiro(s) | Papel em 2db+x |
|---|---|---|
| `CollectiveMemory` — `collective.sqlite3` | `memory/collective_memory.py` | **Herança (parcial) + leitura em vida (conflito).** Guarda as descobertas validadas por 2 fontes, `validated_final_point` (B), `validated_spatial_offers`, claims de recompensa. A semeadura no nascimento (`_seed_validated_final_point`, `_seed_validated_shared_locations`) é a consulta 1× — conforme. O puxão de ofertas em vida (`_pull_validated_map_offers`, 1×/25 ticks) é leitura do banco fixo fora do nascimento — conflito C-2DB-1. |
| `WorldKnowledgeMemory` — `world-knowledge.sqlite3` + `chat.sqlite3` | `memory/world_knowledge.py` | **Chat (fixo).** `chat.sqlite3` guarda as mensagens (`publish_message`, `queue_message`, `read_collective_messages`); `world-knowledge.sqlite3` guarda observações de células (`record_cell_observation`) e conhecimento do mundo. É o banco que os vivos consultam em vida — hoje por polling a cada tick (conflito C-2DB-1). |
| `PopulationMemoryManager` — `heritage.sqlite3` + `chat.sqlite3` + `individuals/individual-*.sqlite3` | `memory/population_memory.py:623` | **A estrutura 2+X já existe como classe — mas está morta em produção.** `heritage.sqlite3` é o banco de herança canónico (conhecimento, evidências, referências de linhagem), `chat.sqlite3` o de chat, e há 1 slot individual por indivíduo. Só o exemplo `examples/run_a_to_b_population.py` a usa; **zero ocorrências em `evolution/`** (auditoria H-G3). O caminho de produção usa `CollectiveMemory` + `WorldKnowledgeMemory` em vez dela. |
| `IndividualMemory` — 1 SQLite por slot/indivíduo | `memory/population_memory.py:109` | **Banco INDIVIDUAL (+1).** Memória privada de uma vida (conhecimento local, evidência, aceites `accepted_from_chat`, snapshots herdados). **Hoje só é ligada em alguns caminhos** (testes, exemplo); o runner 12×12 tem `individual_memory=None` (auditoria Fase 1, gap 2). Sem ela, o aceite de uma oferta vive só no mapa em memória daquela vida e **se perde na morte** — conflito C-2DB-4. |
| `LearningMemoryRepository` — `memory/learning/<member>.sqlite3` (1 por membro) | `memory/learning_memory.py` | **Banco INDIVIDUAL (habilidade).** Padrões contexto→ação com evidência; o filho nasce com repositório próprio vazio e recebe as habilidades validadas/refutadas do pai como contexto herdado via `transfer_inheritance` (1× no nascimento — conforme). Não é o banco individual do §8.1 (que guarda atualizações de chat), mas um segundo DB por indivíduo — ver §4. |
| `transfer_inheritance` + `build_inherited_map_records` | `evolution/inheritance.py` | **A consulta 1× à herança no nascimento (caminho de produção).** Carrega mapa espacial do pai (visitas próprias) + habilidades validadas/refutadas. Conforme em desenho; com dois vazios conhecidos: não carrega aceites de chat, paredes nem marcos (H-G3/D8 — decisão 3 da auditoria, aberta) e o portão de segredo é por minicélula, não semântico (H-G2/D7 — vazamento de forma). |
| `CollectiveExperienceDeposit` | `memory/experience_deposit.py` | **Auxiliar do chat.** Arquiva mensagens expiradas por TTL. Não é um dos 3 bancos; é o destino de arquivamento do banco de chat. |
| `EpisodeMemoryRepository` — `episodes/episode-memory.sqlite3` | `memory/` + `persistence/` | **Fora dos 3 bancos.** Registro de auditoria (trajetórias e eventos por episódio), não conhecimento transmissível. Sem conflito com 2db+x. |

### 2.1 Atenção: dois "2+X" com o mesmo nome

O teste `tests/test_population_memory_2_plus_x.py` ("A arquitetura 2+X mantém somente dois bancos compartilhados") já fixa a estrutura do `PopulationMemoryManager` (heritage + chat como centrais + 1 slot individual, `database_count == 3`). O sentido é **próximo mas não idêntico** ao de Alexandre: lá, herança = `heritage.sqlite3` do manager; aqui, a herança em produção é `CollectiveMemory` + `transfer_inheritance`, e o manager está morto em produção. Qualquer unificação futura precisa decidir qual dos dois é o Banco de Herança canónico — ou fundi-los explicitamente — e atualizar esse teste junto. Não é objeto desta onda.

## 3. O que já está conforme

- **Herança consultada 1× no nascimento:** `transfer_inheritance` (mapa + habilidades) e a semeadura de validados (`_seed_validated_final_point`, `_seed_validated_shared_locations`) acontecem no nascimento e só nele.
- **Fonte de verdade nos bancos fixos:** `CollectiveMemory` e `WorldKnowledgeMemory` são os objetos compartilhados por toda a população; o `IndividualMemory` é cópia de trabalho onde existe.
- **Pontos só ao primeiro descobridor:** os claims de recompensa pertencem ao primeiro observador (`collective.pending_rewards`, verificado pelo teste P-G1 (c)); a validação exige 2 fontes distintas.
- **B nunca via chat:** B é semeado por `validated_final_point`, nunca ofertado (`validated_spatial_offers` exclui `final-point-found`).
- **P-G1 (esta onda):** o substituto nascido por reposição nasce com a fiação dos bancos fixos como qualquer nascido — herança consultada 1× no nascimento via `transfer_inheritance` (caminho existente) e chat ligado para receber atualizações em vida. A correção **não** introduziu nenhuma consulta nova por tick ao banco geral nem nenhuma fila nova: são só cópias de referências do episódio do pai (ver §7).

## 4. O que conflita (resumo)

| # | Conflito | Regra | Gravidade | Onda |
|---|---|---|---|---|
| C-2DB-1 | Ingestão por polling: `_ingest_collective_messages` 1×/tick/indivíduo (`read_collective_messages` no banco de chat); `_pull_validated_map_offers` 1×/25 ticks no banco coletivo (+1 query por oferta) | §8.2 | Grave (desempenho + desenho) | Comunicação/chat |
| C-2DB-2 | Fila de publicação `_pending_collective_publications` (teto 32, dreno 1/`decide()`, descarte silencioso do mais antigo, expiração 256 ticks; auditoria C-B6) | §8.2 | Grave (desenho) | Comunicação/chat |
| C-2DB-3 | Escrita por tick no banco de chat: `record_cell_observation` a cada célula nova (por tick em movimento). A escrita de descoberta (`classify_and_record`) é orientada a evento, não a tick — aceitável. | §8.2 | Moderado | Comunicação/chat |
| C-2DB-4 | Morte→herança inexistente a partir do `IndividualMemory`; `IndividualMemory` nem é ligado no runner de produção; aceites de chat sem ele se perdem na morte (H-G3) | §8.1 | Grave (desenho) | Herança (decisão 3) |
| C-2DB-5 | Duas heranças com semânticas diferentes: `transfer_inheritance` (produção) vs. `PopulationMemoryManager.load_inheritance` (exemplo, carrega aceites de chat) | §8.1 | Moderado | Herança |
| C-2DB-6 | Cadência de nascimento não fixa (G5): reposição usa o tick da morte com fila vazia e último agendado + 5 com fila cheia | §8.3 | Grave (desenho) | **Próxima onda do grupo de população (G5)** |
| C-2DB-7 | Semântica de cursor de recém-nascido divergente: cursor 0 (factory/coordenador, relê o histórico) vs. `latest_message_id` (`wire_chat`, só o futuro) — decisão 8 da auditoria, aberta | §8.1 | Moderado | Comunicação/chat |
| C-2DB-8 | `LearningMemoryRepository` nunca limpa o ficheiro existente; a não-contaminação entre tentativas depende do `rm -rf` procedural do script de lançamento (H-G9) | §8.1 | Leve | Herança |
| C-2DB-9 | Caminho semântico do chat morto em produção: `semantic_knowledge_memory` só é ligada no exemplo; `interaction-result` ingerido não tem efeito (C-B3); `transition-evidence` nunca chega ao cérebro em modo `continuous` (C-B4) | §8.1 | Grave (função) | Comunicação/chat |

## 5. Conflito de desempenho §8.2 — evidência e proposta

### 5.1 Evidência (código, HEAD 2b02e205 + P-G1)

- `_observe` (`engine/episode.py:790-798`): com `collective_receive_mode == "continuous"`, chama `_ingest_collective_messages()` **no máximo 1× por tick por indivíduo** (guarda `_chat_ingested_tick`). Cada chamada faz `read_collective_messages(after_message_id=cursor, limit=10_000)` — um `SELECT` no banco de chat **a cada tick de cada vivo**, mesmo quando não há nenhuma mensagem nova.
- `_pull_validated_map_offers` (`episode.py:3404-3443`): 1× a cada `FINAL_POINT_RECHECK_TICKS = 25` ticks por indivíduo, com um `SELECT ... WHERE status = 'validated'` no banco coletivo **e uma query adicional por oferta** para buscar a proveniência do primeiro descobridor (`validated_spatial_offers`, `collective_memory.py:1345+`).
- `_record_spatial_visit` (`episode.py:3056`): `record_cell_observation` no banco de chat a cada célula nova — em movimento, uma escrita por tick.
- Publicação (`episode.py:3659-3707`): `_pending_collective_publications` em memória, teto 32 com descarte silencioso do mais antigo (`overflow_dropped`), expiração de 256 ticks, dreno de **1 por `decide()`** (C-B6). Um `step()` pode enfileirar até 4 candidatos.
- A correção P-G1 **não altera** nenhum destes custos: o substituto passa a usar os mesmos caminhos, com o mesmo throttle, que qualquer nascido inicial. O custo por tick por indivíduo continua idêntico — só deixa de haver indivíduos que não pagam o custo porque estão desconectados.

### 5.2 Proposta (para o grupo de comunicação/chat — NÃO implementar nesta onda)

1. **Entrega por notificação/assinatura, sem polling:** o banco de chat mantém um contador de sequência global (por mapa) em memória; o episódio compara o seu cursor com a sequência — checagem O(1) em memória, sem `SELECT` — e só lê do SQLite quando a sequência avançou. O mesmo para as ofertas: o puxão só acontece quando o `knowledge_version` da memória coletiva (já incremental e O(1), REGRAS §6) muda.
2. **Leitura incremental por cursor:** quando há novidade, ler só `message_id > cursor` (já é o que `read_collective_messages` faz) — a mudança é *quando* ler, não *como*.
3. **Escrita direta no DB individual:** o aceite e a ingestão gravam direto no `IndividualMemory` do indivíduo (SQLite próprio, sem passar pelo geral a cada tick). O banco geral só é tocado no nascimento (leitura 1×), na validação de descoberta (evento, não tick) e na morte (fusão §5.3).
4. **Fim da fila de publicação:** substituir o dreno de 1/`decide()` por publicação orientada a evento no fim do tick (ou entrega direta ao assinante), com contabilização de descarte por tipo — desenho a validar pelo grupo com medição.
5. **Medição antes/depois (obrigatória):** o grupo de comunicação/chat deve medir **ticks e consultas ao banco geral por tick** antes e depois da troca, no mesmo cenário, antes de declarar o critério §8.2 atendido. Sem medição, não há conformidade.

### 5.3 Morte → herança (desenho a propor, depende da decisão 3)

No encerramento do episódio, o conteúdo do `IndividualMemory` é fundido no Banco de Herança (via `transfer_inheritance` estendido ou via `PopulationMemoryManager`), com a mesma filtragem de segredo semântica do nascimento (H-G2: portão por célula semântica, não por minicélula). Exige a decisão 3 da auditoria (H-G3/D8: aceites de chat, paredes e marcos viajam na linhagem?) — sem ela, não há o que fundir além do que já viaja.

## 6. Restrição de cadência §8.3 — handoff para a onda G5

**Requisito (Alexandre, 2026-12-11):** nascimento a cada `birth_interval` fixo (padrão 5, configurável), com espaçamento constante independentemente do estado da fila, inclusive reposições após mortes simultâneas — de modo que as escritas na herança na morte também não se aglomerem.

**Estado atual (confirmado no código, `evolution/experiment_lifecycle.py:223-228`, `record_death`):** a reposição usa `tick` quando a fila está vazia (atraso ~0, não 5) e `último agendado + 5` quando está cheia (uma morte no tick 0 com as 4 iniciais pendentes cai no tick 25). O intervalo de 5 só vale para os nascimentos iniciais; as reposições aglomeram ou atrasam conforme o estado da fila. O próprio `REGRAS_DO_PROJETO.md` §8.3 regista que o código atual NÃO respeita a regra.

**Para a onda G5 (próxima onda do grupo de população, NÃO esta):** garantir cadência fixa de 1 nascimento a cada `birth_interval` independentemente do estado da fila, sem aglomeração. Testes exigidos: mortes simultâneas e fila vazia/cheia, provando o espaçamento de `birth_interval` em todos os casos. Os testes P-G1 desta onda **não** afirmam a cadência — só que nenhuma morte se perde e nenhum substituto nasce duplicado — e o helper de teste drena a fila até o nascimento sem presumir o tick.

## 7. Compatibilidade da correção P-G1 com este desenho

A correção (`evolution/breeding.py:breed_replacement`, esta onda) copia do episódio do pai — a referência viva da linhagem — as mesmas referências que `begin_generation` + `wire_chat` ligam a cada nascido inicial: `collective_memory`, `discovery_classifier`, `discovery_validation_checker`, `world_knowledge_memory`, `collective_receive_mode`, `collective_publish_enabled`, `life_policy`, `spatial_map_id` e `_collective_message_cursor`. Os bancos fixos são os **mesmos objetos** — nada é recriado, nada é duplicado, nenhuma consulta nova por tick e nenhuma fila nova são introduzidas (REGRAS §8.2 respeitada *pela correção*; o conflito pré-existente dos caminhos herdados é o C-2DB-1/C-2DB-2, §5).

- **Herança 1× no nascimento:** o substituto continua a consultar a herança uma única vez, no nascimento, via `transfer_inheritance` (caminho existente, sem alteração).
- **Chat em vida:** o substituto nasce com `collective_receive_mode="continuous"` (quando o pai o tem) e cursor herdado do pai — continua a conversa da linhagem a partir da posição de leitura do pai. Esta é uma **decisão provisória** para o conflito C-2DB-7 (decisão 8 da auditoria, aberta): herdar o cursor do pai evita reler todo o histórico (cursor 0) e evita cegar o recém-nascido para mensagens publicadas entre a última ingestão do pai e o nascimento (`latest_message_id`). Se Alexandre decidir outra semântica, muda-se uma linha em `breed_replacement` e o teste `test_replacement_inherits_collective_chat_and_life_wiring`.
- **Sem duplicidade, sem perda:** o substituto recebe um `LearningMemoryRepository` próprio (nunca o do pai) e um cérebro mutado do pai; `population.members` e `_lineage_by_member` crescem sem duplicar IDs (testes P-G1 (d)).

## 8. Pendências que este documento não resolve

- Decisões 1–9 da auditoria (§7), em especial: 1 (sucesso no temporal, G3), 2 (dreno final, G2), 3 (herança de linhagem, H-G3/D8), 4 (rota do portador da chave, D3), 5 (projetor genérico, C-B1–B4), 8 (semântica de recém-nascido, C-B11) e 9 (snapshot).
- A unificação do Banco de Herança canónico (§2.1): `CollectiveMemory` + `transfer_inheritance` (produção) vs. `PopulationMemoryManager.heritage.sqlite3` (morto em produção).
- A medição de desempenho §5.2(5), a cargo do grupo de comunicação/chat.
