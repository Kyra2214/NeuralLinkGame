# RECONCILIAÇÃO — Decisão 3 (H-G3/D8): herança de linhagem + rota chave→porta

**Data:** 2026-12-12 · **Branch:** `fix/chat-vivos-2026-12-10` · **HEAD:** `b1639a0e`
**Natureza:** somente investigação + este documento + sondas de caracterização.
Nenhum código funcional, teste existente ou `REGRAS_DO_PROJETO.md` foi modificado;
nenhuma alternativa foi escolhida; nada foi commitado (o coordenador commita).

**Dossiês reconciliados** (rótulos da tarefa; cronologicamente B é anterior a A):

- **Dossiê A** — `DECISAO-3-H-G3-D8-2026-12-12.md` (commit `38c8b438`), opções A–F.
- **Dossiê B** — `PROPOSTA-DECISAO-3-HG3-D8-2026-12-11.md` (commit `d7c8ab93`), opções 0–5.

**Sondas:** `tests/test_decisao3_heranca_sonda.py` (existente, 5 testes) +
`tests/test_decisao3_reconciliacao_sonda.py` (nova, 5 testes: portão de célula vs
identidade, rota do portador da chave nos 3 cenários, geometria DOOR→B).
Resultado: **10 passed** (`TMPDIR=~/tmp-nlg PYTHONPATH=src <venv>/python -m pytest
tests/test_decisao3_reconciliacao_sonda.py tests/test_decisao3_heranca_sonda.py -q`;
`python`/`pytest` não estão no PATH do sistema — usado `~/workspace/nlg-musa-venv`).

**Quadros de coordenadas** (fonte de confusão entre os dossiês): desenho do mapa
(coluna, linha do topo) A(0,0), chave(6,6), porta(10,11), B(11,11), pads
(10,4)↔(1,8), armadilhas(8,4)/(4,8); quadro do **motor** (y invertido) A(0,11),
chave(6,5), porta(10,0), B(11,0), parede do quartinho(11,1). Este documento usa o
quadro do motor salvo indicação contrária.

---

## (a) Tabela de comparação por assunto

| Assunto | Conclusão anterior (dossiê A) | Conclusão atual (dossiê B) | Divergência | Evidência (arquivo/função/teste) | Situação | Impacto se a decisão for tomada incorretamente |
|---|---|---|---|---|---|---|
| 1. Paredes inferidas | Já viajam desde `e5935107` (H-G10), com portão próprio; auditoria desatualizada | Idem; opção "herdar paredes" já executada | Nenhuma — ambos corrigem a auditoria H-G3 | `evolution/inheritance.py:build_inherited_map_records` (3.ª fonte) + `transfer_inheritance` aplica `add_wall` direto; `episode.py:_ensure_individual_map_seeded` reaplica; sonda existente (parede legítima viaja) | **Confirmado**; auditoria **superada** neste ponto | Decidir "herdar paredes" de novo = trabalho duplicado; não documentar = próxima auditoria redescobre H-G3 como bug |
| 2. O que exatamente viaja das paredes | Paredes do pai + cadeia, excluída secreta/adjacente (Chebyshev ≤1) | Idem | Nenhuma | `episode.py:_wall_is_secret_or_adjacent`; registos `inferred-wall` acumulam na cadeia (`inheritance.py`); parede **não** vira célula conhecida (`spatial_map_knowledge` só carrega `spatial-cell`) | **Confirmado** | Afrouxar o portão para "só a célula secreta" herdaria a parede do quartinho (11,1) e, com a porta, triangularia B |
| 3. Aceites de chat na linhagem | Não viajam: herança lê só visitas + herdados + paredes; aceite é `add_known` origem `"chat"`, nunca visita | Idem | Nenhuma | `inheritance.py:build_inherited_map_records` (3 fontes, nenhuma é `_known`/`ORIGIN_CHAT`/`IndividualMemory`); sonda: 100 minicélulas aceites → 0 registos herdados | **Confirmado** | — |
| 4. Marcos na linhagem | Nenhum tipo viaja; `landmarks()` sem leitor em `evolution/` | Idem; nem a herança do exemplo os carrega (nunca persistidos) | Nenhuma | `inheritance.py` docstring "Marcos NÃO viajam (D8)"; sonda: pai com DOOR/KEY/GOAL → filho `landmarks()=={}`; `add_landmark` só escreve em `IndividualSpatialMap._landmarks` (memória) | **Confirmado** | — |
| 5. Origem das ofertas de mapa | Só de registos **validados** (2 fontes); aceite não é conhecimento de fonte única | Aceite tratado como "1 fonte sem validação"; recém-nascido clássico releria histórico e re-aceitaria ofertas de área-descoberta, incl. célula da porta sem identidade | **Real e material** | `episode.py:_pull_validated_map_offers` (único produtor de `_pending_collective_map_messages` em `src/`; produtor `area-discovery` descontinuado, `world_knowledge.py` recusa-o); `collective_memory.py:validated_spatial_offers` exige `status='validated'` e exclui B/secretas; `accept_collective_map_message` recusa célula secreta semântica — a porta **nunca** é oferta aceitável | A **confirmado**; B **refutado** neste ponto (superado pelo código atual) | Decidir com a premissa de B (confiança de 1 fonte / porta via oferta) sobrestima o risco do chat e pode bloquear uma herança de aceites que, em produção, só transporta células já validadas |
| 6. O filho re-adquire o aceite sem linhagem? | Sim, pela re-semeadura coletiva no nascimento — ganho da linhagem ~nulo, só proveniência | Não no nascimento; só por releitura do histórico (clássico) — ~308 aceites morrem por experimento | **Real, ambos parcialmente errados** | `_seed_validated_shared_locations` semeia só **localizações** validadas (KEY/ENEMY/TRAP/TELEPORT) + GOAL — **não** as células `spatial-cell` genéricas das ofertas. Mas `_pull_validated_map_offers` re-oferece as células validadas **em vida** (1×/25 ticks, qualquer cursor; `_resolved_collective_map_message_ids` não é copiado em `breed_replacement`), e o cérebro decide aceitar | **Conflitante → reconciliado**: célula recuperável em vida, não no nascimento nem automaticamente; ganho da linhagem é pequeno mas não nulo (nascer sabendo + sem re-decisão) | Com A: descartar a opção por "efeito nulo" ignora o custo de re-aceite/re-decisão por vida. Com B: sobrestimar a perda ignora a re-oferta em vida |
| 7. Âmbito de "marcos não-DOOR" | Opção C = só ENEMY/TRAP/TELEPORT; KEY/GOAL ficam fora porque as células são secretas e o portão as exclui sempre; GOAL/KEY herdados = variante F rejeitada | Opção 1 = KEY/ENEMY/TRAP/TELEPORT (+GOAL, com variante 1a a excluir GOAL); exige portão de identidade e emenda a §4 | **Real — a maior divergência de desenho** | `_secret_cells()` = células dos alvos de objetivo (COLLECT chave, ACTIVATE porta, REACH B) → `_secret_semantic_cells()=={(6,5),(10,0),(11,0)}` (sonda nova); KEY/GOAL validados já chegam por semeadura coletiva; não validados = baixar o limiar de 2 fontes para 1 | **Conflitante** — ver recomendação Q2: a leitura de A é a compatível com §4/D3 sem emenda | Incluir KEY/GOAL "porque são marcos não-DOOR" fura o portão de segredo e a validação por 2 fontes sem o declarar; é uma decisão sobre B/chave disfarçada de decisão sobre marcos |
| 8. Portão de segredo serve para marcos? | Não existe portão para marcos; seria preciso um novo (secreto + adjacente, como paredes) | Portão atual aplicado a marcos herdaria zero marcos de objetivo; é preciso portão de **identidade**, não de célula | Nenhuma de fundo; B formula melhor | Sonda nova: `_cell_is_secret`/`_wall_is_secret_or_adjacent` excluem GOAL/KEY/DOOR e deixam passar ENEMY(6,7)/TRAP(8,7),(4,3)/TELEPORT(10,7),(1,3) neste mapa | **Confirmado** (ambos) | Reutilizar o portão de células sem pensar = ou zero marcos herdados (decisão inócua) ou, se furado para KEY/DOOR, vazamento sem guarda |
| 9. DOOR herdado vaza B? | Sim, por adjacência; nenhum portão salva; só com emenda a §10.2 e aceitação explícita | Sim; guardas (a)–(d) analisadas, nenhuma evita o vazamento com célula neste mapa; opção 5 = existência sem célula | Nenhuma no facto; B acrescenta a variante sem célula, A acrescenta a interação com D9 (pressão pune rota conhecida) | §(c) abaixo; sonda de geometria; `route_planning.py:ROUTE_TARGET_PRIORITY=(GOAL,DOOR,KEY)` | **Confirmado** | Aprovar DOOR como "só mais um marco" = exceção silenciosa ao segredo de B e a D3 |
| 10. Nascimento do marco DOOR em vida | "Agente adjacente à porta" / porta aberta pelo próprio | Adjacência **só com porta já destrancada** (exige chave) ou abertura própria | A simplifica; B preciso | `episode.py:1978` exige `door_unlocked_tick is not None` + Chebyshev 1 (+ `door_approached_tick is None`, só na 1.ª aproximação); `:2100` evento `door.opened` do próprio | B **confirmado**; A **incompleto** | Desenhar a rota chave→porta supondo marco por simples adjacência esconde a circularidade: sem chave não há marco, sem marco não há rota |
| 11. As duas heranças | Exemplo (`load_inheritance`) carrega chat mas está morto; produção (`transfer_inheritance`) nunca toca `PopulationMemoryManager`; sem gancho de morte, §8.1 por cumprir | Idem, com tabela completa; filtro de segredo de `load_inheritance` não verificado | Nenhuma | Grep em `src/`: `load_inheritance`/`consolidate_and_release` só em `examples/run_a_to_b_population.py:287,889,1067`; zero `individual_memory` em `evolution/`/`service/`; única atribuição de `episode.individual_memory` fora de cópia interna é no exemplo (`:432`). **Verificado agora:** `load_inheritance` (`population_memory.py:895+`) não tem filtro de segredo próprio — depende dos portões a montante e da filtragem na leitura (`spatial_map_knowledge`) | **Confirmado**; lacuna de B fechada | Ligar a herança do exemplo à produção sem auditar o filtro = canal novo sem portão próprio; construir fusão morte→herança sem decidir o banco canónico = terceira herança |
| 12. Cursor do recém-nascido | `breed_replacement` copia cursor+dedup do pai; `breed` clássico nasce cursor 0 e relê histórico (decisão 8) | Idem, + `wire_chat` fixa `latest` no temporal/LiveRun | Nenhuma entre dossiês; ambos ligam cursor a ofertas de mapa | Código: cursor governa o chat **semântico** (`_ingest_collective_messages`); ofertas de mapa são puxadas à parte (`_pull_validated_map_offers`, sem cursor) e re-oferecidas ao filho nos dois caminhos | **Confirmado com correção de âmbito**: decisão 8 afeta o chat semântico, não a re-oferta de células validadas | Acoplar a decisão 3 (aceites) à decisão 8 (cursor) como se uma resolvesse a outra — não resolve |
| 13. Rota do portador da chave | Com DOOR herdado haveria rota; hoje 6/9 coletores nunca chegaram perto da porta | Sem marco DOOR não há rota para a porta (circularidade D3) | Ambos omitem o caso GOAL validado | §(d) abaixo; sonda nova: sem DOOR/GOAL → 0 candidatos; com DOOR → rota DOOR; com GOAL → rota GOAL e DOOR sombreado | **Confirmado com nuance nova** (ver §d) | Atribuir a falta de portas só a D8: nas gens 13–16 todos nasciam sabendo chave e B e houve **1 chave em 120 vidas** — o estrangulamento realizado é vida/pressão (D4/D9), D8 é custo latente |
| 14. Primeiro-vence / fantasmas / teleporte | Marco herdado bloquearia validado posterior; ENEMY fantasma propaga-se; TELEPORT sem aresta de rota (+0,15) | Idem | Nenhuma | `individual_map.py:add_landmark` (primeira identidade vence, sem precedência); mapa nunca esquece; `route_planning.py:LANDMARK_FEATURE_WEIGHTS` | **Confirmado** | Implementar herança de marcos sem regra de precedência = marco herdado errado cala marco validado certo, para sempre na linhagem |
| 15. Chat semântico / fusão morte→herança | Opção E: adiar para depois da decisão 5; conteúdo semântico sem consumidor em vida (C-B3) | Via A (gestor) é a conforme a 2db+x mas grande; via B (memória) cimenta herança fora de DB | Nenhuma de fundo | `accept_collective_semantic_message` sem chamador de produção (dossiê A); REGRAS §8.1 exige individual→herança na morte, hoje inexistente | **Confirmado** | Construir a fusão agora = canalizar para a herança conteúdo que nem em vida chega ao cérebro |
| 16. Números do experimento | 9 chaves, 3 portas/510; gens 13–16 nascem sabendo chave e B | Quantificação completa: 9/510 chaves, 3 portas (gens 11,12,16), 2 chegadas a B, chave→porta 70/90/83 ticks, 0/17 gerações nascem sabendo a porta, 30.796 minicélulas origem chat | Nenhuma | Recalculado de `~/workspace/experimento-12x12-fase2-2026-12-10/results-individuals.jsonl`: chave 30/30 ao nascer gens 11–16, B 30/30 gens 13–16, chaves gens 13–16 = 0,0,0,1; intervalos 70/90/83 conferem | **Confirmado** | — |

**Afirmações refutadas/corrigidas pelo código nesta reconciliação:**
(1) B: ofertas de 1 fonte / releitura de histórico com célula da porta — refutado
(item 5). (2) A: filho re-adquire as células aceites pela semeadura coletiva no
nascimento — refutado para células genéricas; só localizações validadas são
semeadas, o resto é re-ofertado em vida (item 6). (3) A: marco DOOR por simples
adjacência — incompleto, exige porta destrancada (item 10). (4) Ambos: cursor
governa re-aceite de ofertas — não governa (item 12).

---

## (b) Matriz das 5 categorias × estado atual × propostas

| Categoria | Hoje viaja? Por qual caminho | Dossiê A propõe | Dossiê B propõe |
|---|---|---|---|
| **1. Chat** (mensagens aceites em vida) | **Não na linhagem.** Aceite de oferta validada vive no mapa em memória (origem `"chat"`) e, se houver `IndividualMemory` (não há em produção), como registo `spatial-cell:...:semantic:x:y`. Morre com o indivíduo. Recuperação parcial: célula re-ofertada em vida ao filho (validada) + localizações validadas semeadas no nascimento. Chat semântico (`interaction-result` etc.): ingerido para lista em memória, sem efeito no cérebro (C-B3), também morre. Cursor/dedup: só `breed_replacement` copia do pai | B: aceites viajam (ler origem `"chat"` ou `IndividualMemory`) — efeito ~nulo; E: fusão morte→herança do conteúdo semântico — adiar pós-decisão 5 | Opção 2: aceites viajam, via A (gestor+`IndividualMemory`, conforme 2db+x, grande) ou via B (linhagem em memória, pequeno, fora de DB); opção 0: morrem |
| **2. Marcos espaciais** KEY/ENEMY/TRAP/TELEPORT/GOAL | **Não na linhagem, nenhum tipo.** Chegam ao filho só pelo **coletivo validado** (2 fontes): semeadura no nascimento + re-verificação 25 ticks (`_seed_validated_shared_locations`, `_seed_validated_final_point`) com `register_validated_landmark`. Marcos próprios não validados (fonte única) morrem. Banco individual→herança: não existe | C: ENEMY/TRAP/TELEPORT viajam com portão secreto+adjacente e precedência a definir; KEY/GOAL fora (F rejeitada) | Opção 1: KEY/ENEMY/TRAP/TELEPORT (+GOAL; 1a exclui GOAL) com guarda de adjacência e emenda a §4; opção 3 = 1+2 |
| **3. Paredes inferidas** | **SIM, já viajam** (desde `e5935107`): registos `inferred-wall`, cadeia acumula, portão Chebyshev ≤1 a célula secreta, aplicadas direto no mapa do filho e reaplicadas na semeadura. Não viram célula conhecida | Registar como decidido; manter | Idem (confirmação do estado atual) |
| **4. Conhecimento validado** (coletivo) | **Viaja fora da linhagem:** memória coletiva (banco fixo) → semeadura no nascimento (1×) + re-verificação em vida (25 ticks) + ofertas validadas aceitáveis em vida. É o canal que entrega chave/B 30/30 nas gens finais. Habilidades validadas/refutadas viajam na linhagem em forma (contexto/saldo), sem crédito de seleção para as validadas | Manter; é a razão de B ser quase inócua | Manter; é a razão de o ganho de 1/2 ser marginal neste mapa |
| **5. DOOR** | **Não viaja por nenhum canal.** Só nasce por experiência própria (adjacente com porta destrancada, ou abertura própria); excluído deliberadamente da semeadura validada (`_shared_location_discovery_ids` sem porta; `door-opened` sem `spatial_cell`); aceite de chat nunca regista marco e a célula da porta é secreta (nem oferta aceitável é). 0/17 gerações nasceram sabendo a porta | D: viaja só com emenda a §10.2 aceitando vazamento por adjacência + rever D9; base recomendada é não | Opção 4: viaja com guarda declarada (nenhuma evita vazamento com célula); opção 5: existência sem célula; opção 0: morre |

---

## (c) Demonstração do vazamento DOOR→B

**Geometria (desenho):** B(11,11); vizinhos ortogonais dentro do mapa: porta
(10,11) a oeste e parede do quartinho (11,10) a norte. A porta é a **única
entrada** do quartinho (`key_door_teleport_12x12.py`, docstring e `BLOCKS`).
Quem conhece a célula da porta sabe que B está num dos vizinhos ortogonais dela;
com o mapa herdado em redor (paredes inferidas não-adjacentes viajam, células
conhecidas viajam), a eliminação deixa em geral **1 candidato** — antes de
qualquer validação coletiva de B por 2 fontes. Não é "pista vaga": é a
localização de B a 1 célula, com a célula exata dedutível do desenho do
quartinho.

**No código, o que o recém-nascido passaria a saber:** um marco DOOR herdado
entraria em `IndividualSpatialMap._landmarks` no nascimento e, como
`route_planning` está sempre ligado (REGRAS §8.4, sem flag), estaria vivo desde
o tick 0: `landmark_features` não-nulo na direção da porta (peso +0,3 atenuado
pela distância — sonda nova confirma sinal não-nulo a partir de A) e
`_route_candidates` proporia rota até à porta (sonda: rota DOOR de 21 waypoints
de A). Ou seja, o filho nasceria com direção + rota para a antecâmara de B sem
nunca ter sentido a porta e sem validação coletiva — exatamente o que D3
(REGRAS §10.2) proíbe pelo canal coletivo. Mudar o canal (linhagem em vez de
coletivo) não muda o efeito informacional.

**Não há variante segura com célula neste mapa.** Guarda "não herdar DOOR se
adjacente a B" bloqueia sempre aqui (a porta é sempre adjacente) e colapsa na
opção de não herdar. Herdar só depois de B validado é redundante (o filho já
conhece B pelo coletivo e a rota é para B — §d). Atraso de gerações atrasa o
vazamento, não o evita. A única variante sem vazamento é **sem célula**
(existência da porta, dossiê B opção 5) — que não entrega rota nem direção e
cujo canal até à decisão não existe hoje.

**O que uma emenda significaria:** REGRAS §10.2 passaria de "marco DOOR só por
contato sensorial próprio; localização nunca partilhada como validado" para uma
exceção declarada de linhagem ("próprio ou herdado de quem sentiu"), e §4
("a célula de B e de qualquer alvo de objetivo nunca viajam na herança") teria
de exceptuar a porta — que é alvo ACTIVATE. Na prática: o segredo de B passaria
a ter uma exceção genealógica permanente e acumulativa (a cadeia nunca esquece),
e a descoberta da porta deixaria de ser feito por geração para ser feito por
linhagem, com a seleção a premiar descendência de quem achou a porta. Pontos
continuariam só do primeiro descobridor (herdar não pontua), mas isso não
repõe o segredo. **Não se recomenda herança de DOOR com célula sem essa emenda
explícita e a aceitação declarada do vazamento por adjacência.**

---

## (d) Rota da chave até à porta (item 4 da Fase 4)

**O portador da chave tem rota para a porta? Depende do que conhece — três
cenários, todos pinados por sonda:**

1. **Não conhece DOOR nem GOAL** (o caso clássico pré-validação): ao coletar a
   chave, o marco KEY sai dos candidatos (`_route_candidates` exclui KEY após
   `key_collected_tick`) e **não sobra nenhum candidato** — rota `None`. O
   cérebro percebe a porta apenas pelo `ProximitySensor` (canal por tipo desde
   D5.4: distância normalizada + presença até 8, **sem direção**) e pelos raios
   (porta fechada = categoria parede). Não há sensor de inventário: carregar a
   chave não é uma entrada neural própria — o efeito é indireto (a regra
   `has_item → unlock_door` destranca remotamente no tick seguinte; abrir exige
   proximidade 1,5). E o marco DOOR só nasce quando já está adjacente **com a
   porta destrancada** — circularidade D3 confirmada: quem pode abrir é quem
   não tem rota, até já lá estar.
2. **Conhece DOOR por experiência própria** (esteve adjacente destrancada ou
   abriu-a nesta vida): tem rota para a porta (prioridade DOOR, peso +0,3).
   Mas isto só ajuda **dentro da mesma vida** (ex.: voltar à porta) — morre com
   ele (D8).
3. **Conhece GOAL validado** (semeadura coletiva, gens 13–16: 30/30 ao nascer):
   tem rota — mas para **B, não para a porta**, e o DOOR, mesmo se conhecido,
   fica sombreado (primeira rota viável vence; sonda: rota GOAL de 22 waypoints
   de A). Pior: o BFS trata o desconhecido como passável, por isso a rota
   proposta atravessa a parede do quartinho (11,1) em vez de passar pela porta
   — o agente colide, infere a parede, e só então o replaneamento aproxima pelo
   vizinho alcançável (a porta). A rota para B validado **não é** uma rota
   chave→porta limpa; é uma proposta otimista que a física corrige.

**Quantificação:** 9 coletores em 510 vidas; 3 chegaram/abriram a porta
(gens 11, 12, 16), 70/90/83 ticks após a chave (trânsito + procura sem rota,
indistinguíveis nos dados); 6/9 nunca chegaram perto. Nas gens 13–16, com chave
**e** B conhecidos ao nascer por todos (120 vidas), coletou-se **1 chave** —
logo, neste experimento, o estrangulamento realizado da cadeia não é a falta
de rota para a porta, é chegar à chave vivo (vida efetiva ~150–210 ticks vs
cadeia mínima ~220; D4/D9, decisão 7). A falta de rota é um custo **latente e
estrutural**: torna-se dominante depois de D4/D9 resolvidos, e é 100% de
redescoberta por geração enquanto D8 se mantiver.

**Dependência com a proteção contra vazamento:** qualquer forma legítima de dar
rota ao portador tem de nascer de contato sensorial próprio (ex.: marco DOOR a
partir do `ProximitySensor`/raios já existentes, sem exigir destrancar — é a
correção sugerida na auditoria D3) ou de herança com emenda a D3/§4 (§c).
Partilha validada da porta com guarda de adjacência a B bloqueia neste mapa.
Semear a porta como a chave reintroduz o vazamento da Fase 2. Nota: alargar o
marco próprio para "senti a porta" (sem chave) não vaza B para além do que o
próprio sensor já entrega àquele indivíduo — mas muda D3 na letra ("encontra
com os próprios sensores" já o cobre; o que o código exige a mais é o
destrancar) e precisa de decisão registada, não de ajuste silencioso.

---

## (e) Causas confirmadas vs hipóteses

**Confirmadas no código/sondas:** paredes viajam com portão largo; aceites e
marcos morrem na linhagem por construção (fontes lidas não os incluem);
ofertas só validadas e porta nunca ofertável; semeadura coletiva entrega
localizações validadas mas não células genéricas; duas heranças com a do
exemplo morta em produção e sem filtro de segredo próprio; `IndividualMemory`
não ligada em produção; sem gancho de morte individual→herança; portão atual é
de célula e excluiria GOAL/KEY/DOOR; DOOR adjacente a B e única entrada;
portador sem DOOR/GOAL sem rota; GOAL sombreia DOOR e BFS otimista atravessa a
parede do quartinho; primeiro-vence sem precedência.

**Hipóteses não medidas:** efeito comportamental de herdar ENEMY/TRAP/TELEPORT
ou aceites (exigiria implementar + re-run); quanto dos 70–90 ticks
chave→porta é procura vs trânsito; ganho da variante "existência da porta sem
célula" (sem canal até à decisão, é especulativo); fantasmas ENEMY herdados
piorarem a exploração (mecanismo plausível, magnitude desconhecida).

---

## (f) Dependências

- **Decisão 8 (cursor):** afeta chat semântico, não ofertas validadas; acoplar
  as duas decisões atrasa ambas sem necessidade.
- **Decisão 5 (projetor genérico/C-B1–B4):** prévia a qualquer fusão do chat
  semântico (opção E/via A); sem consumidor em vida, herdar é prematuro.
- **Decisão 7 (D4/D9):** sem vida/pressão resolvidas, nenhum ganho de rota/
  herança se realiza (1 chave em 120 vidas nas gens 13–16); e D9 pune seguir
  rota conhecida — herdar rota sem rever D9 pune o filho por usar a herança.
- **Decisões 1/2 (sucesso/coorte temporal):** vencedor que nunca é pai nunca
  transmite; herança nova só chega a filhos de quem morre enquanto G3 durar.
- **2db+x / banco canónico (C-2DB-4/5):** qualquer via que passe pelo banco
  individual exige ligá-lo em produção e decidir herança canónica
  (`CollectiveMemory`+`transfer_inheritance` vs `heritage.sqlite3`).
- **REGRAS §4/§10.2:** KEY/GOAL/DOOR herdados exigem emenda; ENEMY/TRAP/
  TELEPORT + aceites validados não exigem emenda de segredo (tensão menor:
  §4 fala em conhecimento *validado* herdado — marco próprio de fonte única
  não é validado coletivamente; as paredes próprias já viajam, precedente
  existente a registar).

---

## (g) Testes necessários (se/quando uma opção for escolhida)

Comuns: caracterização atual já existe (sondas decisão 3 + reconciliação) —
atualizar para afirmar o que passa a viajar e só isso; proveniência
(`original_source_id` do primeiro conhecedor, origem nunca `"own"`); segredo
semântico (nada de B/chave/porta em nenhuma forma, incl. registo `:semantic:`);
sem pontos/claim por herança; os dois caminhos (`breed` e `breed_replacement`);
suíte completa sem regressão.

Específicos: **chat** — aceite do pai → filho nasce com a célula, sem re-aceite,
dedup entre linhagem e re-oferta em vida, aceite de célula secreta nunca
herdado; **marcos não-DOOR** — fonte única herdado com rota/features, guarda de
adjacência (marco a Chebyshev ≤1 de segredo não viaja, em mapa sintético onde
exista), precedência validado > herdado na mesma célula, ENEMY desatualizado;
**DOOR** — só se emendado: teste de vazamento explícito a documentar que o
filho obtém a vizinhança de B (fixar o desenho aceite, não escondê-lo), estado
fechada/destrancada do marco herdado; **existência sem célula** — teste negativo
(features/rota idênticas com e sem o facto) + canal até à decisão especificado.

---

## (h) Recomendação técnica por pergunta (recomendar ≠ escolher)

**Q1 — Chat viaja na linhagem?** Tecnicamente defensável apenas na forma
limitada: **aceites de ofertas validadas** (células), lidos da origem `"chat"`
do mapa do pai em `build_inherited_map_records`, com o portão semântico atual e
proveniência do ofertante original — custo pequeno, risco de segredo baixo
porque a oferta já nasceu validada e não-secreta. Mas o ganho medido é pequeno
(re-oferta em vida já recupera a célula; ganha-se nascimento + sem re-decisão) e
a via conforme a 2db+x (individual→herança na morte) exige ligar o
`IndividualMemory` e resolver o banco canónico. **Recomendação: não implementar
isolado agora**; decidir junto com a fiação do banco individual (C-2DB-4) e
depois da decisão 5 para o conteúdo semântico, que não deve viajar enquanto não
tiver consumidor em vida. Se Alexandre quiser o passo já, a forma limitada acima
é a segura — nunca ressuscitar `load_inheritance` sem lhe dar portão de segredo
próprio e testes.

**Q2 — Marcos não-DOOR viajam?** **Recomendação: só ENEMY/TRAP/TELEPORT**
(forma da opção C do dossiê A), com portão de identidade novo — tipo na lista
permitida **e** célula não-secreta **e** não-adjacente a segredo (Chebyshev
≤1, como as paredes, para mapas futuros) —, precedência explícita do marco
validado sobre o herdado (furar o primeiro-vence só nesse caso) e atenção a
fantasmas ENEMY (idealmente, marco de inimigo herdado com idade/expiração ou
rebaixado face a observação própria). **KEY e GOAL fora da linhagem**: validados
já chegam pelo coletivo; não validados baixariam o limiar de 2 fontes e furam
§4 — incluí-los é decisão sobre chave/B, não sobre marcos, e exigiria emenda
declarada. Ganho esperado neste mapa: pequeno (só fonte única); valor maior em
fases maiores. Custo pequeno–médio (kind novo + semeadura + precedência).

**Q3 — DOOR viaja?** **Recomendação: não com célula.** Neste mapa não existe
variante segura: herdar DOOR é entregar a vizinhança de B e uma rota até à
antecâmara no nascimento, sem validação e sem contato próprio — vazamento por
adjacência demonstrado em §(c). Só seria legítimo como exceção declarada com
emenda a REGRAS §10.2 e §4, aceitando que descendentes de quem achou a porta
conhecem a vizinhança de B para sempre na linhagem, e com revisão conjunta de
D9. A alternativa sem vazamento (existência sem célula) é especulativa e sem
canal hoje; a alternativa que ataca a circularidade sem tocar no segredo é
**sensorial** (marco DOOR por contato próprio já existente, sem exigir
destrancar — §d), que é decisão de desenho separada da herança e compatível com
a letra de D3. Manter D8 (redescoberta por geração) é coerente com o desenho
atual, ao preço latente quantificado em §(d).

**Base enquanto não há escolha:** manter o desenho (paredes já viajam; chat só
via coletivo validado/re-oferta; marcos morrem; DOOR redescoberto) e registar
explicitamente em REGRAS que é desenho, para H-G3/D8 não voltarem como "bug" na
próxima auditoria — registo esse que é decisão de Alexandre, não desta
investigação.
