# Reconciliação — Decisão 5 (projetor genérico de desfechos, C-B1/C-B2)

**Branch:** `fix/chat-vivos-2026-12-10` · **HEAD verificado:** `b1639a0e` ·
**Data:** 2026-12-12 · **Natureza:** somente investigação. Nenhum código
funcional, teste existente ou `REGRAS_DO_PROJETO.md` foi modificado; nenhum
commit/push/merge/PR. Únicos artefactos novos: este documento e as sondas de
caracterização `tests/test_decisao5_reconciliacao_sonda.py` (5 testes, ver §7).

**Dossiês reconciliados:**

- **Dossiê A** (outra conversa, commit `38c8b438`):
  `DECISAO-5-C-B1-B4-2026-12-12.md` — variantes A/B/C/D, recomendação C em
  duas fases.
- **Dossiê B** (última onda, commit `5327c357`):
  `PROPOSTA-DECISAO-5-CB1-CB2-2026-12-11.md` — desenho do projetor com regras
  R1–R6 e bifurcações F1–F6, sem escolha.

Ambos investigaram o HEAD `ba314e41`. Todas as afirmações abaixo foram
re-verificadas no código em `b1639a0e` (leitura direta + sondas); relatório
não foi tratado como verdade. Onde um dossiê é refutado pelo código, isso
está dito explicitamente.

**Seis conceitos que não se podem confundir** (a confusão entre eles é a
origem da tensão R3):

| Conceito | O que é | Onde vive |
|---|---|---|
| Classificação de acesso | Classe do **evento de origem integral** (`PUBLIC`/`INDIVIDUAL`/`RESTRICTED`/`MISSION_SECRET`/`DEBUG`); governa quem pode ler o evento inteiro | `engine/events.py:12-19` (`AccessClass`), assinada pelo emissor |
| Evento de origem | `WorldEvent` completo (payload, consequence, provenance), visível ao runner só com capability do avaliador | `engine/events.py:198-230`; `episode.py:875-882` (`_evaluator_events`) |
| Conhecimento secreto | Conteúdo que nunca pode chegar ao indivíduo antes da descoberta legítima validada: célula de B, coordenadas, vetores, rota (REGRAS §1, §4) | `_secret_semantic_cells()`, sanitizador |
| Autorização de publicação | Decisão de que um **facto derivado** pode ser partilhado; hoje é implícita (lista fixa L1), amanhã seria a regra do projetor | `episode.py:2665` hoje |
| Conteúdo público derivado | Os campos concretos que viajam no artefacto, depois de allowlist + sanitização | payload da mensagem |
| Artefato público projetado | A mensagem de chat em si (`interaction-result`/`transition-evidence`), classe `PUBLIC` re-derivada do seu conteúdo; o canal recusa classes restritas | `memory/world_knowledge.py:1134-1143` (`_validate_access_class`), `:1149` (`publish_message`, default `PUBLIC`) |

A frase-chave: **a classe classifica o evento de origem, não o artefacto
derivado.** Excluir por classe é excluir pelo contentor, não pelo conteúdo
projetado — e é isso que elimina exatamente o que a C-B2 quer publicar (§2,
linha 3). Inversamente, projetar sem allowlist é copiar o contentor — e é
isso que o publicador atual já faz para `item.collected` (§2, linha 11).

---

## 1. Resumo executivo da reconciliação

Os dois dossiês **convergem no diagnóstico** (buraco C-B1/C-B2 real, receptor
pronto, emissor é o gargalo, regra literal "tudo menos `MISSION_SECRET`"
não resolve a C-B2) e **divergem no desenho** em três pontos que precisam de
decisão de Alexandre: **F1** (derivação do `result`), **F3**
(`objective_id` no payload) e **âmbito/faseamento** (A propõe duas fases,
vitória só depois da decisão 8; B desenha tudo de uma vez com bifurcações).
Há ainda **quatro afirmações refutadas ou corrigidas** pelo código atual
(§2, linhas 1, 4, 6, 12) e **um achado que nenhum dos dois regista**
(`spatial_map_id`, linha 7).

## 2. (a) Tabela de comparação por assunto

| # | Assunto | Conclusão anterior (dossiê A) | Conclusão atual (dossiê B) | Divergência | Evidência (arquivo/função/teste/comportamento) | Situação | Impacto se a decisão for tomada incorretamente |
|---|---|---|---|---|---|---|---|
| 1 | Quantas listas fixas | Três: L1 `interaction-result` (3), L2 `transition-evidence` (11), L3 `produced_information` (3) | **Quatro**: as três + L4 `learning_effects` (11 nomes + `cell.new_for_individual` condicional) | B acrescenta L4; A omite-a | L1 `episode.py:2665`; L2 `episode.py:2596-2601`; L3 `engine/individual_planning.py:44-45,79-89`; L4 `episode.py:2537-2557` (alimenta `learning_memory.record_outcome`, `:2576`). **Correção a B:** a afirmação "L1 ⊂ L2 ⊂ L4" é falsa — `door.unlocked` ∈ L2, ∉ L4 (o próprio B o nota duas linhas depois). **Vizinhança extra:** há um quinto conjunto de nomes, `relevant_interaction` (`episode.py:2283-2299`, 4 nomes incl. `objective.completed`), que alimenta o reset de inatividade (`:2345`) — não é lista de publicação, mas é o mesmo padrão e diverge das outras quatro | **Confirmado** (quatro; A superado neste ponto; subconjunto de B refutado) | Projetar só L1+L2 e esquecer L3/L4/`relevant_interaction` recria a divergência no primeiro evento novo: partilhado mas não conta como exploração (L3/D9), ou conta para habilidade mas não é partilhado (L4/H-G5) |
| 2 | Eventos de vitória/falha são `MISSION_SECRET` | Sim: `objective.failed/attempt_failed/completed`, `phase.won/failed`, `goal.reached` | Sim, idem + `objective.started` | Nenhuma | `engine/objectives.py:147-149` (started), `:159-161` (attempt_failed), `:167-169` (failed), `:183-185` (completed), `:196-198` (phase.won), `:531-533` (phase.failed via `_fail`), `:255-257` (phase.restarted); `engine/physics.py:611-613` (goal.reached), `:588-598` (zone.enter GOAL = MISSION_SECRET, outros = RESTRICTED). Todos emitidos por `ObjectiveSystem.update/_fail` e pelo sistema de zonas da física, com capability do avaliador | **Confirmado** | Qualquer desenho baseado em classe de acesso parte de uma premissa falsa sobre estes eventos (ver linha 3) |
| 3 | Tensão R3: excluir por classe elimina o que C-B2 quer publicar | Regra literal da auditoria resolve C-B1 + metade da C-B2 (morte), não falha/vitória de objetivo; propõe desvio estreito (a) ou reclassificação no emissor (b) | R3: classe **não** é critério de exclusão; artefacto derivado é `PUBLIC` por conteúdo (allowlist + R1 + sanitização) | Mesma conclusão, mecanismos diferentes: A = exceção estreita à regra de classe; B = regra de classe abolida como critério, substituída por regra de conteúdo | **Quantificação:** os 6 eventos que a C-B2 quer publicar (`objective.failed`, `objective.attempt_failed`, `objective.completed`, `phase.won`, `phase.failed`, `goal.reached`) são **6/6 `MISSION_SECRET`** — exclusão por classe elimina 100% do alvo. Os restantes relevantes são `RESTRICTED` (`entity.teleported` `scenario.py:682-690`, `trap.triggered` `:597-605`, `door.unlocked` `:356-362`/`:415-421`, `entity.died` `:609-615`/`:693-700`/`physics.py:603-606`, `entity.defeated` `:508-513`, `door.opened` `:376-381`, `entity.activated` `:439-444`): **nenhum evento relevante é `PUBLIC` na origem**, logo excluir também `RESTRICTED` projetaria zero eventos. O canal já impõe a fronteira certa: `_validate_access_class` recusa publicar mensagem restrita (`world_knowledge.py:1134-1143`) e `_validate_message` sanitiza e recusa payload esvaziado (`:1089-1126`) | **Confirmado** (ambos); mecanismo é decisão | Escolher exclusão por classe = manter o buraco C-B2 com nome novo. Escolher re-derivação sem allowlist/testes de segredo = abrir canal de vazamento. A decisão tem de ser consciente e explícita |
| 4 | Mortes por piso de score sem `entity.died` | Não trata (só morte por evento) | 508/510 mortes por piso, sem evento; lacuna de cobertura do projetor | B acrescenta; número de B está desatualizado | **Número correto: 505/510** (auditoria agrupou 3 falhas; correção em `DIAGNOSTICO-DECISAO-7-D4-D9-2026-12-11.md` §1.1 e `DECISAO-7-D4-D9-D10-2026-12-12.md:65`). Caminho de código: `evolution/lifecycle.py:32-52` (`IndividualLifePolicy.termination_reason` → `SCORE_FLOOR` se `life_score <= minimum_score`, vitória tem prioridade); `episode.py:2417-2423` calcula `life_end`, `:2488-2490` põe `status="failure"`, `reason="score_floor"` — **nenhum `emit_event` neste caminho**. Sonda nova (d): episódio termina `failure/score_floor` sem `entity.died`/`phase.failed` nos eventos e sem desfecho no chat | **Confirmado** (mecanismo); número de B **superado** (508→505) | Projetor só-de-eventos deixa 99% das mortes fora do chat como falha tipada; se Alexandre quer "toda a morte chega como falha", é preciso um produtor no lifecycle — decisão separada, não detalhe do projetor |
| 5 | Sem `semantic_memory` no emissor, evidência nasce `None` e é descartada; teleporte não chega nem como nome | Sim; runner 12×12 não liga `semantic_memory` (citando MEDICAO-ONDA2 §7, sem re-verificar a fiação) | Sim; fiação do runner não liga as duas memórias semânticas | Nenhuma no mecanismo; âmbito da afirmação sobre o runner precisa de precisão | Mecanismo: `episode.py:2614-2618` (`context_signature = semantic_memory.signature(...) if semantic_memory is not None else None`); receptor descarta em `episode.py:4069-4073` (`missing_context_signature`, contado C-B8(iii)). Sonda existente (d) em `tests/test_decisao5_emissor_sonda.py` prova-o. Fiação: `episode.semantic_memory` nasce `None` (`episode.py:639`) e **só** é atribuída em `examples/run_a_to_b_population.py:429` (e no `reset()`, `episode.py:4861`, propagando o que já existia) e num script de bench. A fiação de evolução (`evolution/population.py:317-368`, `_wire_individual_learning`) liga `learning_memory` + sensores, mas **nunca** `semantic_memory`/`semantic_knowledge_memory`. Logo: no caminho de evolução/experimento 12×12 a afirmação é verdadeira; no exemplo A→B é falsa (lá está ligada, com sensores, `:333-335`) | **Confirmado** com precisão de âmbito | Implementar o projetor sem ligar as memórias no runner do re-run = publicar mensagens que nenhum cérebro do experimento lê; e ligar muda a interface do cérebro (expansão) — tem de ser planeado com a decisão 5, não descoberto depois |
| 6 | Timing do `phase.failed` de morte | Não trata | Afirma que `finalize_pending_death` é chamada **depois** de `step()` e o `phase.failed` escaparia a um projetor dentro de `step()`; propõe segundo ponto de projeção no fecho | Afirmação nova de B | **Refutado:** `episode.py:1797` chama `self.objectives.finalize_pending_death(self.world)` **dentro** de `step()`, logo após `finish_step()` e muito antes do bloco de publicação (`:2595+`); o comentário `:1788-1808` documenta o despacho no mesmo tick. Sonda nova (c): após `entity.died` + `step()`, `phase_state == "failed"` e `phase.failed` está em `_evaluator_events()` — visível ao publicador, descartado só pela lista fixa | **Refutado** (B); conclusão prática invertida | Desenhar um segundo ponto de projeção no fecho para este caso seria complexidade sem causa e risco de dupla projeção; o buraco é a lista, não o timing. (Outros terminais fora de `step()` continuam a merecer o mapa da §6.3 de B antes de implementar) |
| 7 | `spatial_map_id` episódio cru vs `wire_chat` | Não regista | Não regista (só menciona `wire_chat` a propósito do cursor) | **Achado novo** (a sonda da decisão 8 já o anotava em comentário) | Default cru: `episode.py:854-857` → `"{phase_id}:revision:{revision}:grid:10"` (`MINI_GRID_SUBDIVISIONS=10`, `engine/spatial_grid.py:7`); runner 12×12 usa o mesmo id com `:grid:10` (`examples/run_a_to_b_population.py:452`). `wire_chat` escreve **sem** `:grid:` (`service/live_run.py:60-68`). Sonda nova (a): mensagem publicada sob o id cru é invisível numa leitura sob o id do `wire_chat` — dois canais disjuntos no mesmo banco | **Confirmado; ainda verdade em `b1639a0e`** | Qualquer teste/medição que misture os dois caminhos conclui "nada chegou" por canal errado; e um projetor validado num caminho não prova nada no outro até o id ser unificado (ou o caminho de validação ser declarado) |
| 8 | Bifurcação F1 — derivação do `result` | Derivar "do evento ou do sinal do delta de score do tick" (variante C, fase 1); proíbe tabela nome→resultado | F1-a sinal do tick / F1-b neutro salvo declaração / F1-c delta por evento (toca `ScoreTracker`); precedência: campo declarado > relação com ator > terminalidade estrutural > sinal do tick | A funde F1-a com derivação por evento sem separar os casos; B separa e não escolhe | Nenhum evento de cenário/objetivo declara `result`/`outcome`/`status` hoje (payloads em `scenario.py:356-700`, `objectives.py:147-198` — só ids, `cause`, escalares), logo a regra 1 de B é para o futuro. Sonda nova (e): teleporte seguro + morte por armadilha no mesmo tick → única evidência com `consequences=["entity.teleported"]`, `reward<0`, `outcome="negative"` — F1-a rotularia o teleporte seguro como falha. Sonda existente: morte sozinha → `reward=-1.0`, `consequences=[]` (`domain/scoring.py:59,163-166`). `neutral` é seguro no receptor: `_normalize_collective_outcome` devolve `"neutral"` (`episode.py:475-490`) e `features()` não o conta como sucesso nem falha (`memory/semantic_knowledge.py:268-293`) | **Conflitante** (desenho); evidência desfavorece F1-a puro | F1-a publica desinformação tipada (teleporte seguro = falha; armadilha em tick positivo = sucesso) que o receptor aceita e conta no sensor — pior que não publicar. F1-b perde o veredito onde ele não é declarado. F1-c é o mais correto e o único que muda outro componente |
| 9 | Bifurcação F3 — `objective_id` no payload | Não viaja (variante C: sem `objective_id`, sem `phase_state`; "a identidade do objetivo é o que liga a falha/vitória a B") | F3-a rótulo opaco viaja / F3-b só tipo de desfecho; `zone_id` nunca viaja em nenhuma | A escolhe F3-b; B deixa aberto | IDs reais do 12×12: `collect-gold-key` → `open-gold-door` → `reach-point-b`, com descrições que contêm pistas espaciais ("no meio do mapa", "porta do cômodo de B") — `examples/key_door_teleport_12x12.py:280-298`. O `objective_id` sozinho não contém coordenada nem célula, mas o conjunto de rótulos revela a cadeia de pré-requisitos a quem ainda não a atingiu; não há evidência no código de que o indivíduo receba os ids dos objetivos na observação. Sem o id, `objective.failed` diz "algo falhou" sem dizer o quê — valor de aprendizagem menor, risco menor | **Conflitante** (desenho); evidência não decide sozinha | F3-a sem revisão: estrutura da missão torna-se conhecimento de chat/herança (com cursor 0, de nascimento). F3-b: falhas indistinguíveis entre objetivos — o sensor conta falhas sem alvo semântico |
| 10 | Vitória projetada e segredo de B | Risco de correlação temporal: facto + tick + sender + cadeia prévia no chat permitem inferir o caminho; persiste e é relido por recém-nascidos com cursor 0 | "Após validação por 2 fontes B já é conhecimento da população; a vitória projetada revela-o depois de conhecido" | B minimiza; A trata como risco residual não eliminável | **A premissa de B é falsa no caso geral:** a validação exige **duas fontes individuais distintas** (`memory/collective_memory.py:850`, `:1190-1221`; REGRAS §4), mas o primeiro vencedor ganha **antes** de existir segunda fonte — `phase.won` projetado nesse tick revela o facto da vitória (e `sender_id`/`tick`/`generation`/`episode_id` viajam no envelope da mensagem, `world_knowledge.py:1239,1322`) antes de B ser conhecimento validado. Não revela a célula; revela existência, momento e autor. A fase-solution atual vai só para memória coletiva, sem observação pós-vitória (`episode.py:2462-2486`, impressão digital de B) | **Confirmado** o risco de A; argumento de B **refutado** como garantia geral | Publicar vitória sem contenção (decisão 8 por resolver + envelope identificável) transforma o primeiro sucesso em conhecimento de nascimento e em âncora de correlação para toda a cadeia anterior do chat |
| 11 | Precedente: derivação PUBLIC de evento secreto já existe | Não regista (trata o desvio como novo) | Regista que nenhum evento relevante é `PUBLIC`, mas não que um já é projetado | **Achado novo** | `item.collected` é emitido `MISSION_SECRET` (`objectives.py:302-306`, COLLECT) e o publicador projeta-o hoje como `interaction-result`, copiando o **payload integral** em `consequence` (`episode.py:2691-2698`), sem consultar `access_class` e sem allowlist — só o sanitizador a jusante filtra. Sonda nova (b) prova-o comportamentalmente. Idem `door.opened`/`entity.activated` (`RESTRICTED`) | **Confirmado** | A decisão R3 não é "abrir uma exceção nova" mas **regularizar uma derivação que já acontece sem regras**; manter o estado atual não é "risco zero" neste ponto específico — é derivação sem allowlist |
| 12 | Fila / sem-poll / sem-fila (REGRAS §8.2) | Fila existe, priorizada e contabilizada (C-B6); fim da fila e contador de sequência não implementados; não misturar com o projetor | Staging de um tick com invariante "comprimento zero no fim do tick" como leitura compatível de §8.2; entrega por sequência reutilizada do desenho Onda 2 | B propõe uma semântica nova para a fila; A separa conteúdo de entrega | Fila atual: prioridade por família (`episode.py:103-112`), teto 32, expiração 256 ticks, dreno 1/`decide()` — atravessa ticks, logo é fila no sentido de §8.2 (conflito C-2DB-2 registado nos dois dossiês). Ingestão continua polling 1 SELECT/tick/vivo; não há contador de sequência global no banco de chat. A invariante de B é desenho, não código | **Confirmado** o estado; semântica do staging é **hipótese de desenho** por decidir | Implementar projetor + mudança de entrega juntos impede atribuir regressões; declarar conformidade §8.2 por renomear a fila sem a invariante provada por teste é conformidade verbal |
| 13 | Receptor pronto / aceite genérico | Pronto; falta só o publicador; `result` errado seria aceite — correcção tem de ser garantida no projetor | Pronto; exige literais de uma única fonte (hoje triplicados) e nunca emitir `unknown` | Convergentes; B acrescenta o risco dos literais | Aceite por família e efeito derivados de `interaction`/`result`/`outcome` (`episode.py:3734-3870` aprox.; guarda `tests/test_chat_vivos_c_b3_c_b4_c_b5.py:273+` afirma o buraco de emissão). Literais em três sítios: `episode.py:464-473`, SQL em `semantic_knowledge.py:268-293`, ramos de `interpret()` em `semantic_knowledge.py:86-200` (só `success/successful/destroyed` generalizam material). Um `result` aceite pela normalização mas fora do SQL conta no total e em nenhum dos lados | **Confirmado** | Emitir literal novo sem unificar fontes = desfecho aceite e invisível no sensor — a mesma falha silenciosa da C-B3 noutro sítio |
| 14 | Âmbito: L3/L4 e valores | P3: `produced_information` passa a derivar do projetor | L3 **não** pode ser ampliada como efeito colateral (alimenta D9/pressão — decisão 7); L4 fora do âmbito (F6) | **Divergência direta** | L3 alimenta `valid_exploration`/pressão (`episode.py:2387`, `:2801`); mudar o seu conteúdo muda punição/pressão, não só comunicação. L4 alimenta formação de habilidade (`record_outcome`, H-G5/decisão 6) | **Conflitante** | Derivar L3 do projetor por arrasto muda valores de exploração sem decisão de valores; não tocar L3/L4 mantém divergência registada como dívida — qualquer das vias tem de ser explícita |
| 15 | Faseamento e dependência da decisão 8 (C-B11) | Duas fases: fase 1 sem `MISSION_SECRET`/sem vitória; fase 2 (falha/vitória) só depois da decisão 8 | Desenho único; C-B11 registada como interação, não como pré-condição | A impõe ordem; B não | Cursor 0 (factory) relê todo o histórico vs `latest_message_id` (`wire_chat`, `service/live_run.py:60-78`) — tudo o que o projetor publicar vira, num dos caminhos, conhecimento de nascimento via chat→aceite→banco individual→herança (segundo canal de herança sem validação de 2 fontes, apontado por A §5.2) | **Conflitante** (ordem); dependência **confirmada** | Publicar vitórias/mortes antes de decidir o cursor decide a semântica de nascimento por omissão |
| 16 | Campos de teleporte/armadilha no payload | Fase 1 inclui `source/destination/dangerous` (sem células); variante C proíbe "identificadores de entidade que designem posição" | Allowlist inclui `source_entity_id`, `destination_entity_id`, `dangerous`, `damage`, `health_remaining`, `key_id` | Tensão interna em A; B assume ids opacos seguros | Os ids são opacos mas **juntáveis**: o relato validado `teleporter-link:{fase}:{revisão}:{source}-{destination}` carrega `source`/`destination` em metadata e `spatial_link` com as duas células (`episode.py:2198-2220`); `trap-found`/`item-used` idem com ids (`:2066+`, `:2157+`). Quem tiver a ligação validada resolve id→célula; quem não tiver, aprende a identidade estável do pad/armadilha antes da validação de 2 fontes. Não vaza B diretamente; contorna o portão de 2 fontes para identidade espacial | **Confirmado** o mecanismo; segurança é decisão | Incluir ids sem decidir é partilhar identidade espacial na primeira ocorrência; excluir ids perde "qual pad é perigoso", que é parte do valor de aprendizagem pretendido |

## 3. (b) Causas confirmadas vs hipóteses não comprovadas

**Causas confirmadas (código + comportamento):**

1. O buraco C-B1/C-B2 é do **emissor**: lista fixa de 3 nomes
   (`episode.py:2665`), `result` literal `"success"`, e os restantes
   desfechos ou viajam como nome nu em `transition-evidence` (L2) ou não
   viajam. O receptor já aceita e conta falha/vitória recebidas.
2. A regra de exclusão por classe da auditoria **não pode** resolver a
   C-B2: 6/6 eventos-alvo são `MISSION_SECRET` na origem (linha 3).
3. Na configuração de evolução/12×12, nem o nome nu chega ao cérebro:
   `context_signature=None` → descarte na ingestão (linha 5). O teleporte
   não chega ao chat **como conhecimento utilizável** nesse caminho —
   chega como mensagem inválida no banco.
4. 505/510 mortes são por piso de score e **não geram evento** (linha 4);
   nenhum projetor de eventos as cobre.
5. Já existe derivação PUBLIC de evento `MISSION_SECRET` sem allowlist
   (`item.collected`, linha 11) — o estado atual não é "sem derivação".
6. `spatial_map_id` diverge entre caminho cru/runner e `wire_chat`,
   partindo o canal em dois (linha 7).
7. O `phase.failed` de morte está visível ao publicador no mesmo tick
   (linha 6) — não há perda por timing neste caminho.

**Hipóteses não comprovadas (desenho ou análise de risco, sem demonstração):**

1. Correlação temporal da vitória → inferência da célula de B: análise de
   risco de A, sem receptor adversário construído. O facto/autor/tick
   vazam por construção (linha 10); a inferência da célula, não demonstrada.
2. Invariante de staging "zero no fim do tick" como conformidade §8.2:
   desenho de B, sem código nem medição.
3. F1-c (delta por evento) como "o mais correto": plausível, mas o custo
   de expor delta por evento no `ScoreTracker` não foi medido nem prototipado.
4. Que ids opacos de pad/armadilha sejam seguros por serem opacos: a
   juntabilidade com relatos validados está confirmada (linha 16); o
   impacto prático na aprendizagem/segredo, não medido.
5. Volume/custo de ingestão com o projetor: nenhum dos dossiês mediu;
   A regista-o como custo não quantificado, B pede a medição (§5.7).

## 4. Solução genérica investigada (sem escolher)

Pergunta posta: derivar artefacto `PUBLIC` de evento `MISSION_SECRET` por
**conteúdo projetado**, sem listas de eventos específicas e sem revelar
segredo, com garantias verificáveis. Síntese do que os dois dossiês +
código sustentam — apresentada como desenho investigado, **não como
escolha**:

**Princípio.** A autorização de publicação incide sobre o **conteúdo do
artefacto**, nunca sobre a classe do evento de origem nem sobre o nome do
evento. O projetor é uma função pura `evento → candidato | exclusão
contada`, avaliada por regras sobre forma e conteúdo:

1. **Allowlist de campos por forma, fail-closed.** Só campos declarados
   seguros viajam (ex.: `interaction`, `result`, `cause` como enum opaco,
   escalares como `damage`/`dangerous`); campo desconhecido é descartado e
   contado; se o campo descartado determina o veredito, o evento inteiro é
   excluído. O `consequence: dict(event.payload)` atual desaparece — é ele
   o vetor de cópia integral (linha 11).
2. **Exclusão por conteúdo secreto, do evento inteiro.** Se qualquer campo
   projetado codificar localização (célula secreta, coordenada, vetor,
   `zone_id`, par x/y — critérios do sanitizador, `memory/access_policy.py:869`
   e `_SPATIAL_ID_KEYS`), exclui-se o evento, não se redige o campo
   (redação sinaliza existência). O projetor nunca resolve id→célula.
3. **Bookkeeping fora por origem estrutural** (eventos do próprio canal de
   publicação), não por lista de nomes de desfecho.
4. **Só desfechos do próprio indivíduo** (ator/sujeito == `agent_id`),
   como hoje.
5. **Sem duplicar canal validado:** desfecho sim, conteúdo espacial da
   descoberta não — célula/ligação continuam exclusivas da via de 2 fontes
   (REGRAS §4, D3 §10.2 para a porta).
6. **Veredito derivado sem tabela nome→resultado:** campo declarado >
   relação com o ator (morte/derrota) > terminalidade estrutural do
   sistema de objetivos > (F1 por decidir para o resto). A lista de
   terminais, se existir, pertence ao sistema de objetivos, não ao projetor.
7. **Re-derivação explícita e contabilizada:** a classe do artefacto é
   declarada `PUBLIC` pelo projetor com base no conteúdo; exclusões são
   contadas por regra (motivo, nunca conteúdo); o sanitizador e
   `_validate_message`/`_validate_access_class` ficam como segundo portão.

**O que pode ir no artefacto:** nome do desfecho (`interaction`), veredito
normalizado (`success`/`failure`/`partial`/`neutral`), `cause` como enum
opaco quando declarado, escalares não espaciais (`dangerous`, `damage`,
`health_remaining`), `evidence_scope`. **O que nunca pode:** coordenadas,
células (secretas ou não), vetores/direções/rotas, observação/`state`/
`action`, `zone_id`, `spatial_cell`/`spatial_link`, payload integral,
qualquer campo fora da allowlist. **Em aberto para decisão:** ids opacos
de entidade (`target_id`, `source/destination_entity_id`, `key_id` —
linha 16) e `objective_id` (F3, linha 9); envelope (`sender_id`, `tick`,
`generation`, `episode_id`) viaja sempre e tem de entrar na análise de
correlação (linha 10).

**Como provar por teste que B não vaza:** (i) para cada evento do
inventário, projetar num episódio 12×12 scriptado (seed 7) e afirmar que
nenhum payload contém chaves espaciais, valores em
`_secret_semantic_cells()` nem pares de coordenadas — por inspeção +
re-sanitização idempotente; (ii) vitória projetada → mapa/memória do
receptor sem a célula de B; (iii) evento sintético futuro com coordenada
no payload → nada projetado, contador de exclusão incrementado
(regressão fail-closed); (iv) o mesmo facto em posições de B diferentes
produz payloads projetados idênticos (padrão dos testes negativos de
B1/D3: o artefacto não pode depender da posição secreta); (v) caminho
completo emissor→chat→receptor com valores de sensor afirmados, não só
presença de mensagem.

## 5. (c) Alternativas disponíveis com riscos

| Alternativa | O que partilha | Risco principal | Esforço |
|---|---|---|---|
| **Manter listas fixas** (A-variante A) | Nada de novo; teleporte/morte/falhas continuam fora ou sem tipo; derivação sem allowlist de `item.collected` continua | Perda de aprendizagem permanente; derivação atual sem regras persiste | Zero |
| **Projetor literal "tudo menos MISSION_SECRET"** (auditoria/A-variante B) | Desfechos `RESTRICTED` com campos do evento | **Não resolve a C-B2** (6/6 alvo excluído); contorna 2 fontes se incluir campos espaciais/ids; vitória por correlação | Médio |
| **Projetor restrito por conteúdo, em duas fases** (A-variante C) | Fase 1: teleporte/armadilha/destrancar/morte tipados, sem posição; fase 2: falha/vitória sem `objective_id`, após decisão 8 | Correlação temporal residual da vitória; segundo canal de herança delimitado pela decisão 8 | Médio-alto |
| **Projetor por conteúdo R1–R6 de uma vez** (B) | Todos os desfechos incl. `MISSION_SECRET` derivados, allowlist, dedup de emissão, staging de um tick | Re-derivação total de uma vez exige F1–F6 decididas e testes de segredo completos antes; mistura conteúdo e entrega | Alto |
| **Ampliar a lista fixa** (A-variante D) | Nomes adicionados, `result` literal | Recria as listas divergentes; morte publicada como `"success"` se o literal ficar; desaconselhada pela auditoria e por ambos os dossiês | Baixo, mas recria o buraco |
| **Reclassificar no emissor** (A §3.1b) | Segundo evento público só com o facto do desfecho; original secreto intacto | Muda emissores (`objectives.py`/`physics.py`), revisão de segredo própria; dois eventos por facto para sempre | Médio |

Dentro de qualquer projetor, as bifurcações F1 (veredito), F3
(`objective_id`), F2 (formato do fio), F4 (coalescência de terminais —
`goal.reached`+`phase.won`+`objective.completed` no mesmo tick contam
3× no sensor se não fundidos), F5 (prioridade do terminal) e F6/L3/L4
(âmbito) continuam a precisar de escolha explícita; a evidência da §2
desfavorece F1-a puro e não decide F3.

## 6. (d) Dependências — o que precisa de ser decidido antes

1. **R3 consciente:** confirmar explicitamente que derivar artefacto
   `PUBLIC` de evento `MISSION_SECRET`/`RESTRICTED` por conteúdo
   (allowlist + exclusão por conteúdo + sanitização + testes de segredo)
   é o comportamento pretendido — ou que não é, aceitando o buraco C-B2.
   Sem isto, nenhuma implementação deve começar.
2. **F1 e F3** (linhas 8–9) e, com elas, ids opacos de entidade (linha 16).
3. **Decisão 8 (C-B11)** antes de publicar vitória/falha, ou aceitação
   explícita de que o cursor atual decide a semântica de nascimento
   (linha 15). Inclui unificar ou declarar o `spatial_map_id` (linha 7),
   sem o qual validação num caminho não prova o outro.
4. **Morte por piso** (linha 4): aceitar lacuna ou criar produtor no
   lifecycle — e, se criar, com que `cause` e em que ponto do ciclo.
5. **Fiação do runner do re-run** (linha 5): ligar `semantic_memory` +
   `semantic_knowledge_memory` e sensores muda a interface do cérebro;
   sem isso o projetor não tem efeito observável no experimento.
6. **Âmbito L3/L4/`relevant_interaction`** (linhas 1, 14): derivar,
   manter como dívida registada, ou decidir nas decisões 6/7 — mas
   explicitamente, não por arrasto.
7. **Entrega (§8.2)** separada do conteúdo: fila/staging e polling são
   mudança de entrega; decidir se vão junto ou depois, com medição.

## 7. (e) Testes necessários para validar a futura implementação

Desenho de B §5 (grupos a–g) continua válido, com as correções desta
reconciliação. Mínimo exigível antes/junto da implementação:

1. **Unidade por evento** (B §5.1): cada desfecho real → mensagem
   projetada com payload exato; ausência de coordenadas afirmada.
2. **Derivação F1** (B §5.2): tick misto (teleporte seguro + morte;
   armadilha + coleta) afirmando os dois vereditos separadamente — a
   sonda nova (e) é o caso de caracterização atual.
3. **Exclusão por regra** (B §5.3): evento com coordenada → nada +
   contador; `goal.reached` sem `zone_id`; bookkeeping fora; evento de
   outro indivíduo fora; campo desconhecido descartado/contado.
4. **Caminho completo** (B §5.4): emissor+receptor reais, memórias
   ligadas no teste, valores de sensor afirmados (falha = 1.0, vitória =
   1.0), nada escrito no mapa do receptor.
5. **Dedup/estado** (B §5.5), **sem** o caso e4 como perda por timing —
   substituído pela sonda nova (c): `phase.failed` de morte projeta-se no
   mesmo tick. Inclui morte por piso (sonda nova (d) atualizada para o
   comportamento decidido) e vitória no último tick com despacho imediato.
6. **Segredo** (B §5.6 + §4 acima): inventário completo sem coordenadas/
   células secretas; payload idêntico entre posições de B; regressão
   fail-closed para evento futuro com coordenada.
7. **Medição sem-poll/sem-fila** (B §5.7) se a entrega mudar junto:
   SELECTs/tick/vivo → 0 sem novidade; invariante de staging afirmada.
8. **Atualizar guardas existentes:** `test_automatic_publication_of_failures_awaits_decision_5`
   passa a afirmar a projeção; sondas de
   `tests/test_decisao5_emissor_sonda.py` (a)/(b) e
   `tests/test_decisao5_reconciliacao_sonda.py` (b)/(c)/(d) atualizadas
   conscientemente, não apagadas.
9. **Pré-requisitos sem decisão 5** (B §6): unificação dos literais de
   sucesso/falha; mapa de emissores terminais; entrega por sequência.

**Sondas executadas nesta reconciliação:**

- Existentes: `tests/test_decisao5_emissor_sonda.py` — **17 passed**
  (teleporte/armadilha/destrancar só nome nu; terminais não chegam; morte
  só como reward −1 sem tipo; evidência sem `semantic_memory` descartada).
- Novas: `tests/test_decisao5_reconciliacao_sonda.py` — **5 passed**
  ((a) `spatial_map_id` cru vs `wire_chat` disjuntos; (b) `item.collected`
  `MISSION_SECRET` já projetado com payload integral; (c) `phase.failed`
  visível ao publicador no mesmo tick e não publicado; (d) morte por piso
  sem evento nem desfecho; (e) sinal do tick rotularia teleporte seguro
  como falha).
- Comando (nesta VM `python` não está no PATH; usado o venv do projeto):
  `cd ~/workspace/nlg-chat-vivos-worktree && TMPDIR=~/tmp-nlg PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/python -m pytest tests/test_decisao5_reconciliacao_sonda.py -q`
  → `5 passed in 1.37s`. Suíte completa não rodada (ordem da tarefa).

## 8. (f) Recomendação técnica fundamentada

**Recomendar não é escolher — a decisão é de Alexandre**, incluindo R3,
F1, F3 e o faseamento. Dito isto, a evidência sustenta:

1. **Projetor por conteúdo, não por classe nem por lista** (§4): é a única
   forma que resolve C-B1+C-B2 sem recriar listas divergentes, e
   regulariza a derivação que já existe sem allowlist (linha 11). A regra
   literal da auditoria deve ser abandonada como escrita (linha 3).
2. **Duas fases, como A propõe, com o desenho de B dentro de cada fase:**
   fase 1 só desfechos `RESTRICTED` tipados (teleporte, armadilha,
   destrancar, morte com causa) com allowlist e sem ids espaciais por
   decidir; fase 2 falha/vitória de objetivo só depois da decisão 8 e da
   confirmação R3. Isto separa o risco de segredo maior (vitória/correlação,
   linha 10) do ganho imediato e não decide nascimento por omissão.
3. **F1-b como base** (neutro salvo declaração/terminalidade/relação com
   ator), com os campos (`dangerous`, `cause`, `damage`) a carregar o
   valor informativo: a sonda (e) mostra que F1-a publica vereditos
   falsos que o receptor conta. F1-c só se o custo no `ScoreTracker` for
   medido e aceite.
4. **F3-b por omissão** (sem `objective_id`) até haver evidência de que o
   indivíduo já conhece os rótulos da missão: os ids reais revelam a
   cadeia (linha 9) e o ganho de aprendizagem de F3-a não está medido.
5. **Não misturar entrega com conteúdo:** fila/polling (§8.2) depois, com
   medição; unificar literais e `spatial_map_id` antes ou junto, por
   serem pré-requisitos baratos que invalidam validação se ignorados.
6. **Registar explicitamente** o destino de L3/L4/`relevant_interaction`
   e da morte por piso, mesmo que a decisão seja "dívida registada" —
   silêncio aqui é o mecanismo que criou o buraco.

## 9. Limites desta investigação

- Suíte completa não rodada; só as sondas da §7 e leitura de código.
- A fiação do runner do re-run vive noutro worktree; verificou-se o
  caminho de evolução neste worktree (linha 5), não o script final do
  re-run.
- Números do experimento parado (505/510) vêm dos diagnósticos citados;
  os dados brutos não foram recontados aqui — o mecanismo foi verificado
  no código e por sonda.
- Correlação da vitória → célula de B continua hipótese sem adversário
  construído (§3).
