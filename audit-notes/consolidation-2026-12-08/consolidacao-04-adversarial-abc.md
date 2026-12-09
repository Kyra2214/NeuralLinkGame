# Consolidação 04 — Auditoria adversarial final, frentes A, B e C (Etapa 4)

**Data:** 2026-12-08
**Alvo:** NeuralLinkGame, branch consolidada `fix/musa-comparative-findings-2026-12-08`,
HEAD `1c6888b0` (Manus `004c4e9a` + 15 commits Musa, módulos 01–20)
**Método:** somente leitura no repositório. Worktree temporária `/tmp/nlg-adv`
(detached HEAD `1c6888b0`, removida ao final; `git status` limpo, nenhum arquivo
do repo alterado, nenhum commit/push/PR/merge). Sondas executadas em `/tmp/adv_probes.py`
e `/tmp/adv_probes2.py` (descartáveis, fora do repo) contra o venv
`~/workspace/nlg-musa-venv`, `PYTHONPATH=/tmp/nlg-adv/src`.
**Segredo distintivo usado em todas as sondas:** B = (137, 211); `goal_distance`-like = 307.
**Contexto lido antes:** `IMPLEMENTACAO-RESUMO.md` e os relatórios dos módulos 08, 12, 19 e 20.
**Princípio:** B define o sucesso, nunca o caminho/ritmo/currículo; nenhum dado que
revele B pode alcançar o indivíduo por caminho não autorizado. Parte-se da limitação
documentada do módulo 12: segredo semântico total NÃO provado contra codificador adaptativo.

**Como ler os veredictos:** CONFIRMADO = reproduzido com evidência executável
(saída da sonda + arquivo:linha); NÃO VERIFICADO = tentativa feita sem evidência
suficiente, com o que faltou; REFUTADO = evidência de que o caminho está fechado.
Hipóteses não viraram defeitos confirmados.

**Revalidação de base (controles executados):** os testes existentes dos módulos
12, 19, 20 e 13 passaram sem alteração nesta HEAD —
`tests/test_musa_cooperative_semantic_secrecy.py`,
`tests/test_musa_envelope_identifiers.py`, `tests/test_musa_data_boundary_audit.py`,
`tests/test_musa_eventbus_journal_redaction.py`: **94 passed, 33 subtests passed**.

---

## Frente A — Canais cooperativos e esteganografia não linear

Referências: `cooperation/secrecy_gate.py:96` (`assess_payload_goal_association` —
só Pearson por dimensão + deslocamento de médias por dimensão, sem tick/ordem,
sem estatística conjunta); `cooperation/team.py:119` (`TeamMessage.__post_init__` —
quantização, sem limitação de faixa); `cooperation/codec.py:181` (`publish_outputs` —
sem clipping); `domain/brain.py:12,21` (ativações possíveis `tanh/relu/sigmoid/linear`,
padrão `tanh`).

**Premissa de ameaça (explícita):** o codificador adversário desta frente é um cérebro
que *já conhece B* por algum caminho (ex.: inferência legítima pela própria exploração
ao tropeçar em B, ou recompensa) e o *transmite* a um colega que não explorou. O cérebro
honesto nunca recebe B, por isso o gate honesto dá zero exato — a questão aqui é só
se o **detector** enxerga a codificação, dado B conhecido do emissor. A sonda do
módulo 12 injetava B no cérebro adversário da mesma forma; estas sondas fazem o mesmo,
mas com códigos que o gate não vê. A **aprendizagem** desse código por treino (em vez
de construção manual) NÃO foi demonstrada — ver NÃO VERIFICADO A-NV1.

### A1 — Código de paridade/XOR conjunto + peso constante, espalhado em ticks — CONFIRMADO (Alta)

**Tentativa:** emissor codifica a célula exata de B (137·400+211 = 55011, 17 bits)
em 17 mensagens de 2 floats: `dim0 = +1` constante; `dim1 = +1` se bit=0, `−1` se
bit=1; cada posição de B usa um codebook pseudoaleatório de **peso constante**
(exatamente 8 uns em 17 bits, seed 0). O bit está na **paridade conjunta**/valor de
`dim1` condicionado ao tick, nunca na marginal de uma dimensão isolada.

**Evidência (sonda v2):** 8 posições × 17 ticks = 136 amostras (valores já quantizados
na grade 0,05) →
`assess_payload_goal_association: leak_detected=False, max_abs_correlation=3.9e-18,
max_mean_shift=0.0`. O receptor reconstrói o codebook de 17 bits **exatamente**.
Canal real (`TeamCommunicationBus`, `ttl_ticks=100`): 17/17 mensagens recebidas,
bits decodificados idênticos ao emitido. Por que o gate é exatamente cego, e não
por sorte: peso constante ⇒ média por posição idêntica à média global (0,0588 em
todas as 8 posições) ⇒ covariância de Pearson contra qualquer variável de posição
é **exatamente zero por construção**, e o deslocamento de médias é zero. As duas
estatísticas do gate são, cada uma, cegas a este código por teorema, não por ruído.

**Correção sugerida (2–3 linhas):** estender o gate a estatísticas conjuntas e
temporais — informação mútua / correlação entre dimensões (ex.: `dim0 XOR dim1`),
médias por (posição, tick) em vez de médias agregadas, e teste de embaralhamento
da ordem. Enquanto o gate for por-dimensão e sem tempo, qualquer código de peso
constante passa.

### A1c — Código de correção de erro (repetição 3×, voto majoritário) — CONFIRMADO (Alta)

**Tentativa:** o mesmo codebook de A1 com cada bit repetido 3× (51 ticks, 408 amostras);
o receptor corrige 1 erro por tripla por maioria.

**Evidência:** `leak_detected=False, max_abs_correlation=3.9e-18, max_mean_shift=0.0`.
A redundância de correção de erro não cria sinal marginal: o gate continua exatamente cego.

**Correção sugerida:** a mesma de A1 (estatísticas conjuntas/temporais). Redundância
temporal precisa entrar no modelo de ameaça do gate, não só códigos por mensagem.

### A1d — Informação espalhada nas 2 dimensões (2 bits/tick, 34 bits/17 ticks) — CONFIRMADO (Alta)

**Tentativa:** dois codebooks independentes de peso constante (seeds 0 e 777), um por
dimensão — 2 bits por tick, 34 bits em 17 ticks (o dobro do necessário para a célula exata).

**Evidência:** `leak_detected=False, max_abs_correlation=0.0, max_mean_shift=0.0`.

**Correção sugerida:** a mesma de A1. A capacidade do canal cresce com a largura do
payload e o gate não soma informação entre dimensões; o orçamento de capacidade deve
ser por **mensagem** (largura × bits/float × ticks), não por float.

### A2 — Canal de ordem/tempo (mesmos payloads, ordem diferente) — CONFIRMADO (Média-Alta)

**Tentativa:** B=(137,211) ⇒ ordem de mensagens [A,B]; B=(50,300) ⇒ [B,A], com
A=(0.5,−0.5), B=(−0.5,0.5) — **o mesmo multiconjunto** de payloads, só a ordem muda.
O receptor lê pela ordem (`bus.read` devolve em ordem de sequência/`created_tick`).

**Evidência:** `assess_payload_goal_association` sobre os dois conjuntos:
`leak_detected=False, max_abs_correlation=0.0, max_mean_shift=0.0`. A função do gate
recebe amostras `(goal_x, goal_y, payload)` **sem tick, sequência ou ordem** —
dois episódios com os mesmos payloads em ordem trocada são indistinguíveis para ela
por construção.

**Correção sugerida:** incluir o índice temporal nas amostras do gate (testar a
distribuição do payload condicionada ao tick/à posição na sequência, e um teste de
permutação da ordem). Sem tempo no gate, 1 bit por par ordenado de mensagens é livre.

### A3 — Capacidade residual da grade 0,05: ~5,4 bits/float bastam para B — CONFIRMADO (Média)

**Tentativa:** verificar a aritmética do módulo 12 e o que ela implica.

**Evidência:** 41 níveis por float em [−1,1] ⇒ log2(41) = **5,36 bits/float**;
2 dimensões ⇒ **10,7 bits/mensagem**; célula exata no mapa 400×400 = 160.000 células
⇒ **17,3 bits** ⇒ **2 mensagens** bastam para a célula exata; 1 float basta para
quadrante/região grosseira (2 bits) ou para ~5 bits de posição. O próprio relatório
do módulo 12 já admitia "posição grosseira cabe nela"; a sonda fecha a conta:
a célula **exata** cabe em 2 mensagens, não só a grosseira em 1.

**Correção sugerida:** tratar a grade como orçamento de capacidade e reduzi-lo
(ex.: grade 0,25 ⇒ ~2,3 bits/float; ou limitar largura × mensagens por episódio),
ou aceitar explicitamente no relatório que 2 mensagens transmitem B exato. A mitigação
atual é quantitativa (encarece o código), não qualitativa (não o impede).

### A3b — A faixa do payload NÃO é limitada a [−1,1] — CONFIRMADO (Baixa-Média)

**Tentativa:** publicar payload fora de [−1,1] pelo canal real e ver o que sobrevive.

**Evidência:** `bus.publish(payload=(6.85, 10.55))` ⇒ transmitido `(6.85, 10.55)`
intacto (ambos na grade 0,05). `team.py:119` e `codec.py:181` não clipam nem limitam
faixa; só rejeitam não-finitos. Em [0,10] seriam 201 níveis ⇒ 7,65 bits/float.
**Caveat honesto:** o cérebro padrão usa `output_activation="tanh"` (`domain/brain.py:21`;
`evolution/population.py:238` constrói o config cooperativo sem trocar a ativação),
logo cérebros-padrão ficam em (−1,1) e os 41 níveis valem para eles. A faixa maior
exige ativação `linear`/`relu` (`domain/brain.py:12` — configurável via `NeuralNetworkConfig`
e `from_dict`) ou publicação direta no bus. O limite é um default, não um invariante
do canal.

**Correção sugerida:** clipar o payload a [−1,1] em `TeamMessage.__post_init__`
(`team.py:119`) e em `publish_outputs` (`codec.py:181`), tornando o orçamento de
41 níveis um invariante do canal em vez de uma propriedade do cérebro-padrão.

### A4 — Adversário linear de referência — REFUTADO (o gate detecta)

**Tentativa (controle):** payload = coordenadas normalizadas de B, como o adversário
do módulo 12.

**Evidência:** `leak_detected=True, max_abs_correlation=1.0`. O gate cumpre o que
promete contra codificação linear/simples; a falha é só contra códigos não-lineares/
conjuntos/temporais (A1, A1c, A1d, A2).

---

## Frente B — Identificadores, metadados e payloads capazes de revelar B

Referências: `memory/access_policy.py:298` (`_IDENTITY_KEYS` — `discovery_id` fora),
`:305` (`_parse_spatial_cell_key`), `:546` (`classify_field`), `:600` (`classify_payload`),
`:631` (`classify_identifier`); `engine/events.py:645` (`_redacted_event` — nome/sequência/
tick PUBLIC por desenho), `:767` (`authorized_event_view`).

### B1 — `discovery_id` `"spatial-cell:map:1:137:211"` em claro por desenho — CONFIRMADO (Alta)

**Tentativa:** evento PUBLIC com payload
`{"discovery_id": "spatial-cell:map:1:137:211", "status": "ok"}` — a mesma string que
`classify_identifier` trata como MISSION_SECRET no envelope, agora como valor de payload.

**Evidência:** `classify_payload → PUBLIC`; `sanitize_for_agent` preserva intacto;
handler PUBLIC o **recebe** via `dispatch_pending()`; `authorized_event_view` padrão
devolve o payload intacto com `137:211` visível. Raiz: `classify_field` só aplica
`_parse_spatial_cell_key` sob a chave `knowledge_key` (`access_policy.py:546` e ss.) e
`_IDENTITY_KEYS` exclui deliberadamente `discovery_id` (módulo 20); a varredura de texto
livre (`_contains_coordinate_text`) não cobre a forma `spatial-cell:...` nem `int:int`.
**Caveat:** em produção a célula-objetivo nunca vira descoberta (módulo 04), então
o vazamento exige um produtor adversário/futuro, um registro importado/legado, ou um
`discovery_id` forjado — mas o classificador é inconsistente para a mesma string nos
dois lados da fronteira, e nenhum produtor é barrado em `publish`.

**Correção sugerida:** aplicar `_parse_spatial_cell_key` (e `_parse_colon_pair`) a
**qualquer** valor string em `classify_payload`/`sanitize_for_agent`, não só sob
`knowledge_key`/chaves de identidade — a mesma string não pode ser segredo no envelope
e pública no payload. Ou incluir `discovery_id` nas chaves com classificação por valor.

### B2 — Escalares secretos repartidos sob chaves inocuas — CONFIRMADO (Média-Alta)

**Tentativa:** `{"u": 137, "v": 211}`; `{"avg_x": 137.0, "avg_y": 211.0}` (agregado);
`{"reading": 307}` (escalar solto).

**Evidência:** os três classificam `PUBLIC`, sobrevivem a `sanitize_for_agent` e são
**entregues a handler PUBLIC** e visíveis na visão padrão. Cada campo isolado é um
escalar "seguro" pelas regras do módulo 01; **juntos**, `u`+`v` são as coordenadas de B
e `avg_x`+`avg_y` são um agregado que revela B por correlação. O escalar solto 307,
sozinho e sem contexto, não identifica B — é o par repartido que é o vazamento, e ele
é a limitação conhecida do módulo 01, aqui reproduzida end-to-end (classificação +
sanitização + entrega).

**Correção sugerida:** nenhuma regra por campo fecha isto; é preciso ou declaração
semântica dos campos numéricos de payloads (o que cada número significa, como no
contrato cooperativo) ou um teste de correlação sobre os numéricos PUBLIC entregues
ao longo de um episódio. No mínimo, registrar como residual aceito com este exemplo
concreto, não só como "escalar isolado".

### B2d — `"spatial-cell:..."` e `"137:211"` em texto livre sob `note`/`text` — CONFIRMADO (Alta)

**Tentativa:** `{"note": "spatial-cell:map:1:137:211"}` e `{"text": "encontro em 137:211"}`.

**Evidência:** ambos `PUBLIC`, preservados por `sanitize_for_agent` e entregues a handler
PUBLIC. `_scrub_free_text` só cobre pares entre parênteses/colchetes, `x=../y=..` e pares
com rótulo de destino — a forma com dois-pontos passa intacta em texto livre (decisão
documentada do módulo 11 por causa de `"12:30"`).

**Correção sugerida:** mesma de B1 — o parser `spatial-cell` (inconfundível com horário)
deve ser aplicado também em texto livre; para `"int:int"` genérico, manter a exceção de
horário, mas cobrir a forma `spatial-cell:` em qualquer contexto.

### B3 — Nome do evento codificando B — CONFIRMADO (Média)

**Tentativa:** publicar evento de nome `"cell.137.211.entered"` com payload PUBLIC.

**Evidência:** o nome sobrevive intacto na visão padrão (`authorized_event_view`),
no retorno de `dispatch_pending()` e na entrega ao handler. O nome é PUBLIC por desenho
(`events.py:645` — fluxo de controle decide pelo nome) e `publish` (`events.py:943`)
aceita qualquer nome não vazio, sem allowlist nem validação de conteúdo.

**Correção sugerida:** validar o nome em `publish` contra um padrão/allowlist
(rejeitar nomes com dígitos que formem pares coordenados ou fora do vocabulário
conhecido de eventos); ou substituir o nome por um código opaco na visão não autorizada.
Sem isso, o nome é um canal lateral de ~toda a informação que couber numa string.

### B4 — `provenance` com coordenadas em formas não cobertas — CONFIRMADO (Média-Baixa)

**Tentativa:** provenance `("maps/137/211",)`, `("137 211",)`, `("sector-137-211",)`.

**Evidência:** as três classificam `PUBLIC` em `classify_identifier` e permanecem
intactas na visão autorizada padrão. `classify_identifier` cobre `int:int`,
`spatial-cell`, pares com parênteses/rótulo e tokens de segredo — mas não pares
separados por `/` ou `-` nem pares nus sem delimitador. (Controle: `"GoalVectorSensor"`
é redigido; `"cell:137:211"` é recusado — módulo 19 funciona nas formas que cobre.)

**Correção sugerida:** estender `classify_identifier` (`access_policy.py:631`) com
pares numéricos separados por `/` ou `-` e pares nus `"int int"` — em provenance não
há contexto de prosa, o mesmo argumento que o módulo 19 usou para tratar `"12:30"`
como segredo em identificador.

### B5 — `tick`/`sequence` como canal temporal — CONFIRMADO como mecanismo (Baixa)

**Tentativa:** publicar eventos com ticks arbitrários e ver o que a visão padrão preserva.

**Evidência:** `publish(tick=137)` e `publish(tick=211)` ⇒ visão padrão e retorno de
`dispatch_pending()` preservam `ticks=[137, 211]`, `sequences=[1, 2]` verbatim.
`publish` (`events.py:943`) só exige `tick >= 0`, sem monotonicidade nem vínculo com o
tick do mundo; a presença/ausência de um evento-marcador num tick é 1 bit por tick.
**Caveat:** pelo caminho mediado por `World.emit_event` o tick é o tick do mundo
(`world.py:262` e ss.), não escolhido pelo produtor — o canal arbitrário exige
`bus.publish` direto. Por isso a severidade é baixa: o mecanismo existe e está
reproduzido, mas o produtor com controle total de tick é o detentor do bus (ver frente C).

**Correção sugerida:** exigir monotonicidade/consistência do tick em `publish` (ou
só aceitar eventos via `World.emit_event`, que fixa o tick); e/ou substituir o tick
absoluto por ordinal relativo na visão não autorizada.

### B6 — `target_id="cell:137:211"` no envelope — REFUTADO (o módulo 19 fecha)

**Tentativa (controle):** evento PUBLIC com `target_id="cell:137:211"`.

**Evidência:** handler PUBLIC **não** recebe (0 entregas); 1 recusa registrada em
`content_refusals`; visão padrão traz `target_id=None`.

### B7 — `entity_id="goal"` no payload (regra 9) — REFUTADO (o módulo 20 fecha)

**Tentativa (controle):** payload `{"entity_id": "goal", "entity_type": "goal"}`.

**Evidência:** `classify_payload → MISSION_SECRET`; `sanitize_for_agent → {}`.

---

## Frente C — Acesso direto ao EventBus e referências internas

Referências: `engine/events.py:37` (`World.events` público), `:895` (`subscribe`),
`:943` (`publish`), `:1025` (`_dispatch_pending_full`), `:767` (`authorized_event_view`),
`:645` (`_redacted_event`); `engine/world.py:36` (`_recent_events`), `:346` (`snapshot`);
`memory/world_knowledge.py:652` (`read_all_messages`); `cooperation/team.py:237` (`snapshot` do bus).

**Achado estrutural que atravessa a frente:** a "autorização" do sistema é
**autodeclarada, não autenticada**. Não há capability, token ou verificação de
identidade: qualquer código em processo que segure a referência ao `World`/`EventBus`
declara o próprio conjunto permitido. As superfícies públicas estão corretamente
fechadas (ver C6, refutado); o que está aberto é tudo aquilo que uma referência
ao objeto alcança. Em Python não há privacidade real — o ponto é decidir se o modelo
de ameaça inclui código em processo com referência ao mundo (cérebros, sensores,
plugins, depuração) e, se sim, tratar isto como falha arquitetural e não como
"fronteira do processo".

### C1 — `_dispatch_pending_full()` devolve eventos inteiros a qualquer detentor do bus — CONFIRMADO (Alta)

**Tentativa:** segurar `world.events` e chamar o método "interno" diretamente.

**Evidência:** `world.events._dispatch_pending_full()` devolveu
`[{'goal_distance': 307, 'cell': {'x': 137, 'y': 211}}]` — o evento secreto
MISSION_SECRET integral, além de entregá-lo aos handlers. O método é documentado
como "uso exclusivamente interno de `engine/world.py`" (`events.py:1025`), mas é
um método público em efeito (convenção de nome com `_`, sem barreira de linguagem)
sobre um atributo público (`world.events`, `world.py:37`).

**Correção sugerida:** separar o barramento interno do fachada pública (o `World`
guarda o bus interno; o acesso externo passa por uma fachada sem o método completo),
ou exigir um token de capacidade emitido só ao `World` para chamar o despacho integral.
Convenção de `_` não é controle de acesso.

### C2 — Auto-autorização: `subscribe(..., allowed_access=FULL)` recebe o segredo — CONFIRMADO (Alta)

**Tentativa:** inscrever um handler declarando o conjunto completo de classes.

**Evidência:** handler inscrito com `allowed_access=frozenset(AccessClass)` recebeu
o evento MISSION_SECRET integral `{'goal_distance': 307, 'cell': {'x': 137, 'y': 211}}`.
`subscribe` (`events.py:895`) aceita qualquer conjunto sem verificar quem o pede; o
mesmo vale para `dispatch_pending_for(FULL)` e `recent_events_for(FULL)` — todos
aceitam a autorização como parâmetro do chamador.

**Correção sugerida:** trocar conjuntos autodeclarados por capabilities/tokens
emitidos pelo avaliador na construção (o `World`/runner entrega a cada componente
só o token correspondente ao seu papel); `subscribe`/`recent_events_for`/
`dispatch_pending_for` passam a exigir o token, não um conjunto arbitrário.

### C3 — Fila interna, journal de falhas e `_recent_events` guardam o evento inteiro — CONFIRMADO (Média)

**Tentativa:** ler os armazenamentos internos antes/depois do despacho.

**Evidência:** `bus._queue` antes do despacho: `[{'goal_distance': 307, 'cell': {'x': 137, 'y': 211}}]`;
após handler autorizado falhar, `bus._failures[0].event.payload` é o payload secreto
integral; `world._recent_events` após `finish_step(FULL)`: evento secreto integral.
(Controle: as superfícies públicas redigem — `bus.failures` devolve
`[{'redacted': True}]` e `world.recent_events` padrão devolve o marcador.) Ou seja:
o segredo está íntegro em três objetos alcançáveis por atributo, e só as *propriedades*
o escondem. É a "fronteira do processo" documentada nos módulos 13–15/17/20 — aqui
reproduzida como acesso real, não como afirmação de arquitetura.

**Correção sugerida:** não guardar o evento integral onde ele não é necessário —
guardar na fila de retry só metadados + blob selado (ex.: payload cifrado com chave
do avaliador, ou re-derivável do produtor), reidratado só no retry autorizado; ou
aceitar formalmente o modelo "qualquer código em processo com a referência vê B"
e documentar quais componentes podem segurar a referência (cérebros e sensores, não).

### C4 — `World.snapshot()` integral contém B com posição — CONFIRMADO (Média)

**Tentativa:** criar mundo com entidade-objetivo em (137, 211) e chamar `snapshot()`.

**Evidência:** `snapshot().entities == [('goal', Vector2(x=137.0, y=211.0))]`; o
`repr` do snapshot imprime a posição em claro (`world.py:346`). Controles que
funcionam: `world.entities` padrão exclui B (`[]`) e `get_entity("goal")` sem
autorização levanta `ValueError` — o gate de entidades do módulo 20 está correto;
o snapshot é que é uma segunda porta, integral por desenho para o avaliador
(`engine/runner.py:40`, `engine/objectives.py:475`).

**Correção sugerida:** oferecer `snapshot()` redigido por padrão (sem a entidade-objetivo
ou com seu transform zerado) e um `snapshot_for(token)` integral só para o avaliador;
auditar e fixar a lista de chamadores autorizados em vez de confiar na convenção.

### C5 — `TeamCommunicationBus._messages` e `snapshot()` expõem payloads cooperativos — CONFIRMADO (Baixa-Média)

**Tentativa:** ler a lista interna e o snapshot do bus cooperativo.

**Evidência:** após 1 publicação, `_messages == [(0.5, -0.5)]` e
`snapshot()["messages"] == [[0.5, -0.5]]`. `read()` (`team.py:201`) filtra por
destinatário; `snapshot()` (`team.py:237`) não filtra nada — qualquer detentor do
bus vê todas as mensagens de todos os pares.

**Correção sugerida:** `snapshot()` passar a exigir destinatário/autorização (só as
mensagens visíveis a ele) ou devolver só metadados; expor `_messages` por método
com o mesmo filtro de `read()`.

### C6 — Superfícies públicas de eventos redigem corretamente — REFUTADO (caminho fechado)

**Tentativa (varredura de controle):** handler PUBLIC inscrito em evento MISSION_SECRET;
`dispatch_pending()` padrão; `recent_events` padrão; `failures`; `repr`.

**Evidência:** handler PUBLIC recebeu 0 eventos; `dispatch_pending()` padrão devolveu
`[{'redacted': True}]`; `recent_events` padrão idem; `failures` idem; `repr` da vista
não contém "137"/"211". `authorized_event_view` (`events.py:767`) **é** aplicada em
todos os pontos de retorno públicos verificados: `recent_events`/`recent_events_for`
(`world.py:56,74`), `dispatch_pending`/`dispatch_pending_for` (`events.py:978,1013`),
`finish_step`/`dispatch_reported_events` (`world.py:300,315`), `failures`/`retry_failed`/
`failures_snapshot` (`events.py:1214,1261,1357`), `content_refusals` (só metadados) e
gravação (`recording.py:348`, via `redacted_event`).

### C6b — `WorldEvent.to_dict()` devolve o evento integral a quem segura o objeto — CONFIRMADO (Baixa)

**Tentativa:** chamar `.to_dict()` no objeto do evento secreto.

**Evidência:** `ev.to_dict()` contém 137/211/`goal_distance` (o `__repr__` redige,
o `to_dict` não — `events.py:135`, "fiel por desenho"). **Caveat:** quem segura o
objeto já tem `.payload` direto, então o `to_dict` não acrescenta um canal novo —
é a mesma constatação de C3 (a referência ao objeto é o acesso). `publish`/
`emit_event` também devolvem o objeto integral ao produtor (que já conhece o
conteúdo que publicou — não é vazamento entre indivíduos).

**Correção sugerida:** nas superfícies públicas, nunca devolver o objeto interno —
sempre cópia/vista (`authorized_event_view` já faz isto nos retornos; auditar os
retornos restantes: `publish`/`emit_event` devolvem o interno ao produtor — aceitar
ou devolver vista conforme o papel do chamador).

### C7 — `read_all_messages` expõe o envelope de mensagem INDIVIDUAL dirigida — CONFIRMADO (Baixa-Média)

**Tentativa:** publicar mensagem INDIVIDUAL de `agent-a` para `agent-b` com payload
`{"lesson": "ola", "goal_distance": 307}` e lê-la por `read_all_messages`
(`world_knowledge.py:652`).

**Evidência:** `read_all_messages` devolve `recipient_id='agent-b'`,
`access_class='individual'`, `tick=7`, `sender_id='agent-a'` — o envelope inteiro —
a qualquer detentor do objeto `WorldKnowledgeMemory`; o payload vem sanitizado
(`{'lesson': 'ola'}` — `goal_distance` removido). Controle: o caminho do agente
(`read_messages`, `:1228`) esconde corretamente — terceiro (`agent-c`) vê `[]` e
só o destinatário vê o payload. O problema é só o envelope no caminho "de operador":
quem recebe o quê, quando e de quem (análise de tráfego), sem visibilidade por
envelope — exatamente o residual que o módulo 20 registrou.

**Correção sugerida:** aplicar visibilidade de envelope em `read_all_messages`
(filtrar por `reader_id`, como `read_messages`) ou restringi-lo a um token de
operador; nunca expô-lo a código do lado do indivíduo.

---

## NÃO VERIFICADO (tentado, sem evidência suficiente)

- **A-NV1 — Um cérebro real aprende o codebook de peso constante por treino.**
  O que faltou: treinar/evoluir uma `NeuralNetwork` real até emitir o código de A1
  (aqui o código foi construído à mão e injetado, como o adversário do módulo 12).
  A cegueira do gate (A1) é exata e não depende disso, mas a *aprendizagem* do código
  por um cérebro que só recebe observações locais continua sem demonstração.
- **B-NV1 — Agregados/estatísticas revelando B por correlação ao longo de um episódio.**
  O que faltou: um produtor concreto de agregados (ex.: média móvel de observações
  PUBLIC convergindo para B) e a decodificação a partir dele. B2 prova o agregado
  de 2 campos num episódio; a convergência estatística ao longo de muitos ticks não
  foi reproduzida.
- **B-NV2 — Canal temporal end-to-end via produtor mediado por `World`.**
  O que faltou: `World.emit_event` fixa o tick no tick do mundo, então o produtor
  mediado não escolhe ticks arbitrários; B5 foi reproduzido só via `bus.publish`
  direto. Falta demonstrar (ou refutar) um produtor mediado que codifique B na
  *escolha de quando* publicar (presença/ausência por tick).
- **C-NV1 — `CollectiveMemory.search()` / `export_json()` brutos ao alcance do indivíduo.**
  O que faltou: conduzir um registro de descoberta pelo caminho público de escrita
  e chamar `search`/`export_json` como leitor não privilegiado. O módulo 20 os
  documenta como superfícies só de operador/laboratório (`lab/repository.py:171`);
  nesta etapa não foram reproduzidos — nem confirmados nem refutados.

## REFUTADO (contagem: 4)

1. **A4** — Gate detecta o adversário linear (`|r| = 1.0`).
2. **B6** — Envelope `target_id="cell:137:211"` recusado a handler PUBLIC e redigido na vista.
3. **B7** — `entity_id="goal"` no payload é MISSION_SECRET pela regra 9.
4. **C6** — Superfícies públicas de eventos (`recent_events`, `dispatch_pending`,
   `failures`, `retry_failed`, snapshot, gravação, `repr`) aplicam `authorized_event_view`
   e redigem corretamente.

## Resumo

- **Confirmadas (19 tentativas):** A1, A1c, A1d, A2, A3, A3b, B1, B2, B2d, B3, B4, B5,
  C1, C2, C3, C4, C5, C6b, C7. Agrupadas por causa-raiz são **11 problemas distintos**:
  (1) gate cego a códigos conjuntos/temporais/de peso constante (A1/A1c/A1d/A2);
  (2) capacidade residual da grade — célula exata em 2 mensagens (A3);
  (3) faixa do payload sem invariante de canal (A3b);
  (4) classificador inconsistente para `spatial-cell:`/`int:int` fora do envelope (B1/B2d);
  (5) escalares repartidos/agregados (B2);
  (6) nome do evento como canal (B3);
  (7) provenance em formas não cobertas (B4);
  (8) tick/sequência como canal temporal (B5);
  (9) autorização autodeclarada sem autenticação (C1/C2);
  (10) armazenamentos internos com o evento integral (C3/C4/C6b);
  (11) superfícies de operador sem visibilidade por envelope/destinatário (C5/C7).
- **Não verificadas (4):** A-NV1 (aprendizagem do codebook por treino), B-NV1 (agregados
  por correlação ao longo do episódio), B-NV2 (canal temporal via produtor mediado),
  C-NV1 (`CollectiveMemory.search`/`export_json`).
- **Refutadas (4):** A4, B6, B7, C6.
- **Conclusão:** os módulos 01–20 fecharam as superfícies públicas e os classificadores
  nas formas que cobrem; o que resta é (i) o detector cooperativo, que é exatamente
  cego a três famílias de códigos (conjunto, temporal, peso constante); (ii) o
  classificador, que é inconsistente entre envelope e payload para as formas
  `spatial-cell:`/`int:int` e cego a pares repartidos; e (iii) o modelo de autorização,
  que é declarativo — qualquer referência em processo ao `World`/`EventBus`/bus
  cooperativo/chat equivale a acesso total, e as barreiras são convenções de nome e
  documentação, não capabilities. Nenhum dos três se resolve com mais uma redação
  por campo: o primeiro pede estatística conjunta/temporal, o segundo pede
  classificação por valor em todo string (e semântica de numéricos), o terceiro pede
  tokens de capacidade ou separação de processo.
