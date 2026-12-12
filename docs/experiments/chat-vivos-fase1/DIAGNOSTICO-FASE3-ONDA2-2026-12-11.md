# Diagnóstico Fase 3 — Onda 2 (H-G5, H-G6, H-G7, D4, D9, D10.1)

**Data:** 2026-12-11 · **Branch:** `fix/chat-vivos-2026-12-10` · **HEAD:** `410dc1a5`
**Base:** `docs/experiments/chat-vivos-fase1/AUDITORIA-COMPLETA-2026-12-11.md`
(§2 H-G5/H-G6/H-G7; §3 D4/D9/D10.1; §5 infraestrutura; §7 decisões 6 e 7)
e `PLANO-CORRECOES.md` Fase 3.

**Natureza deste documento: DIAGNÓSTICO + PROPOSTA. Nada foi implementado.**
Nenhum valor, limiar ou tabela de pontos mudou nesta onda. Todas as opções
abaixo dependem de escolha de Alexandre (decisões 6 e 7 da auditoria, §7
deste documento). Testes criados nesta onda são de **medição**
(`tests/test_medicao_fase3_onda2.py`, 10 testes): quantificam o problema,
não o corrigem — e devem ser atualizados quando uma decisão for implementada.

**Fontes das medições:** (a) código no HEAD `410dc1a5`; (b) experimento parcial
parado `~/workspace/experimento-12x12-fase2-2026-12-10/` — **só lido, não
tocado** (17 gerações, 510 indivíduos, parado por Alexandre às 08:23 de
2026-12-11); (c) bancos de aprendizagem do mesmo experimento
(`memory/learning/`, 540 `*.sqlite3`, lidos em modo somente-leitura);
(d) sondas unitárias determinísticas (seed 7 onde há aleatoriedade).

## Resumo

| # | Problema | Medição principal | Decisão |
|---|---|---|---|
| H-G5 | Habilidade validada quase nunca se forma; herdada, invisível à seleção | 15 validadas em 15.339 linhas (0,098%); 300/300 contextos com jitter nunca repetem | 6 |
| H-G6 | Teleporte sem caminho até a decisão nem até a rota; 0 pontos | 182 usos, 0 aproveitados pelo planejador (estrutural) | 6 |
| H-G7 | Fitness premia re-caminhar território herdado | 99,94% das descobertas contadas são `known` | 6 |
| D4 | Vida acaba antes da cadeia chave→porta→B | Cadeia ótima 220 ticks; vida efetiva média 157 ticks; 505/510 mortos por piso | 7 |
| D9 | Pressão pune exploração legítima lenta | −40 em 140 ticks de rota conhecida; dívida só adiada, nunca perdoada | 7 |
| D10.1 | Recompensa de célula espacial +1, não +2 | Tabela oficial: 1; +2 é só fallback legado | 7 |

---

## H-G5 — Habilidade validada quase nunca se forma; herdada, é invisível para a seleção

### O mecanismo (código)

Formação — `memory/learning_memory.py:235+` (`record_outcome`): uma
habilidade valida com **3 sucessos do mesmo `(context_hash, ação)`**.
`_signature` (`learning_memory.py:~90`) arredonda a observação-base
(**24 entradas contínuas**) para **1 casa decimal** e exige **igualdade
exata do vetor inteiro**. A ação é arredondada a 2 casas. `VALIDATION_SUCCESSES = 3`.

Sugestão — `domain/sensors.py:144-157` (`LearnedSkillSensor.read`): devolve
só **3 entradas** (confiança + ação[0..1]); o cérebro pode ignorá-las e
nada recompensa usá-las.

Seleção — `evolution/evaluation.py:78-94` (`validated_skills_count`):
conta só contribuidores do banco. `inherit_validated_skills`
(`learning_memory.py:372`) guarda as herdadas só em `_inherited_skills`
(memória, fora do banco) — **herdadas não contam**. A contagem alimenta a
4ª posição da chave `reevaluable_fitness_key` (`evaluation.py:96-136`).

### Medição 1 — o experimento real: 15 validadas em 15.339

Bancos de aprendizagem do experimento parado (540 arquivos, 510 indivíduos):

| | |
|---|---|
| Linhas de habilidade (`learned_skills`) | **15.339** |
| Validadas | **15 (0,098%)** |
| Candidatas | 15.324 |
| Refutadas | 0 |
| Distribuição de `success_count` | 15.221 com 1 sucesso; 103 com 2; 15 com 3 |

Ou seja: **~0,03 habilidades validadas por vida**; 99,3% das hipóteses
morrem com 1 único sucesso. Cada uma das 15 validadas tem **exatamente 1
contribuidor** (o próprio indivíduo) — nenhuma habilidade foi validada
por colaboração entre indivíduos. O canal (b) de retenção de estratégia
(registros contexto-ação) é, na prática, o único canal além dos pesos do
cérebro — e ele quase não produz nada.

### Medição 2 — sonda unitária: o contexto exato é irrepetível

`tests/test_medicao_fase3_onda2.py::test_hg5_jitter_realista_quase_nunca_valida`
(300 resultados positivos, mesma ação, mesma consequência
`cell.new_for_individual`, observação-base de 24 entradas + ruído gaussiano):

| Jitter | Linhas distintas | Máx. sucessos por linha | Validadas |
|---|---|---|---|
| σ = 0,15 | 300/300 | 1 | **0** |
| σ = 0,05 | 300/300 | 1 | **0** |

Controle (`test_hg5_controle_contexto_exato_3x_valida`): o mesmo contexto
exato 3× valida normalmente — o mecanismo funciona; o que falta é a
repetição exata do contexto em mundo aberto. Mesmo com jitter pequeno
(σ = 0,05, variação menor que o arredondamento de 1 casa em boa parte das
entradas), **nenhum** contexto se repetiu 2× em 300 tentativas: o vetor
tem 24 dimensões e basta 1 entrada cair noutra casa decimal para a
assinatura mudar.

### Medição 3 — herdada é sugerida, mas vale 0 na seleção

`test_hg5_habilidade_herdada_invisivel_para_selecao`: um filho que recebe
uma habilidade validada do pai (`inherit_validated_skills`) —

- `query()` **sugere** a habilidade (1 candidata, confiança 1,0);
- `validated_skill_count("filho-1")` == **0**;
- `validated_skills_count(episódio, "filho-1")` (o que a seleção lê) == **0**;
- a habilidade **viaja adiante** (`validated_skills()` funde herdadas).

Efeito: a elite é 1 clone exato por geração e os demais sofrem mutação de
5% dos parâmetros (σ = 0,1) — sem pressão de seleção que enxergue a
habilidade, o uso dela deriva por mutação. O filho que herda uma boa
habilidade ganha **zero** crédito de seleção por ela, e nada impede que a
mutação a destrua na geração seguinte.

### Opções (decisão 6 — nada implementado)

| Opção | O que muda | Prós | Contras / riscos |
|---|---|---|---|
| **A. Similaridade em vez de igualdade exata** (ex.: vizinho mais próximo no vetor arredondado, com limiar de distância) | Contextos parecidos contam como o mesmo; validação passa a acontecer | Habilidades passam a se formar em mundo aberto; o canal (b) volta a funcionar | Limiar novo (decisão de valor); risco de fundir contextos distintos; custo de busca por vizinho; o hash opaco vira vetor — rever segredo (o contexto é a observação-base, sem `goal_vector`, mas a similaridade expõe estrutura do sensor) |
| **B. Contexto reduzido** (só features discretas / subconjunto das 24 entradas) | Identidade por poucas features (ex.: tipo de marco, direção discretizada) | Repetição 3× passa a ser plausível; sem limiar contínuo novo | Perde nuance do contexto; duas situações diferentes podem colidir na mesma identidade |
| **C. Contar herdada EM USO na avaliação** | `validated_skills_count` soma herdadas que o filho demonstrou usar (precisa de sinal de uso: ação do filho ≈ ação sugerida no mesmo contexto) | Herança passa a pressionar a seleção sem premiar herança sem uso; preserva a distinção herdado/próprio | Exige definir e medir "uso" (novo sinal); sem o sinal, vira prêmio por herança parada — exatamente o que a Fase B quis evitar |
| **D. Baixar `VALIDATION_SUCCESSES` 3 → 2** | Validação com 2 sucessos | Simples; 103 linhas já têm 2 sucessos no experimento | Evidência mais fraca; não resolve a irrepetibilidade (o gargalo é o contexto, não o 3) |
| **E. Manter como está** | Nada muda | Zero risco; retenção de estratégia continua só pelos pesos do cérebro | O canal (b) segue morto na prática; a herança de habilidades continua decorativa para a seleção |

**O que cada decisão destravaria:** A ou B destravam a *formação* (habilidades
passam a existir); C destrava a *seleção* (o que existe passa a contar);
A/B + C juntas destravam o ciclo completo herança→comportamento→seleção.
D sozinha destrava quase nada (o gargalo medido é a identidade, não o 3).
E aceita explicitamente que a estratégia só viaja nos pesos.

---

## H-G6 — Teleporte: uso registrado, mas sem caminho até a decisão nem até a rota

### O mecanismo (código)

- O uso **é** registrado: `entity.teleported` é consequência positiva em
  `record_outcome` (`engine/episode.py:~2330`) e vira `report_discovery`
  com `spatial_link` (os dois pads viajam juntos, sem rota/direção/vetor).
- **0 pontos:** teleporte não está em `OFFICIAL_DISCOVERY_REWARDS`
  (`domain/scoring_table.py:64-77`) — nenhum valor oficial existe para ele,
  e a REGRAS §3.1 proíbe inventar valores.
- **Rota ignora teleporte:** `ROUTE_TARGET_PRIORITY = (GOAL, DOOR, KEY)`
  (`engine/route_planning.py:87`); `find_route` é BFS só com
  paredes/desconhecido-otimista — não recebe links de teleporte
  (`plan_route`/`find_route` não têm parâmetro de teleporte, verificado por
  inspeção de assinatura no teste); TELEPORT só pesa **+0,15** em
  `landmark_features` (`engine/individual_map.py:212`).
- **Sem encadeamento:** após o salto o contexto muda completamente e a
  identidade H-G5 quebra — nenhuma habilidade sobrevive ao salto.

### Medição — 182 usos, 0 aproveitados

Experimento parado (17 gerações, 510 indivíduos):

| | |
|---|---|
| Usos de teleporte | **182** (151 indivíduos, máx. 7 por indivíduo) |
| Aproveitamento pelo planejador | **0** (estrutural — não existe aresta) |
| Coletores de chave que teleportaram | 8 de 9 |
| Abridores de porta que teleportaram | 2 de 3 |
| Chegadas em B que teleportaram | 2 de 2 (ticks 141 e 140; de (9,4)/(10,3) para (1,8)) |

As 2 chegadas em B teleportaram **para longe** da região da chave (o pad
de destino é (1,8); a chave está em (6,6)) e ainda precisaram de 92 e 112
ticks após a coleta da chave. Não há nenhuma evidência de encadeamento:
o teleporte, hoje, é deslocamento acidental — o indivíduo não o procura,
não o usa como atalho e não aprende com ele.

BFS no mapa 12×12 (ver §D4): A→pad A (10,4) = 14 células; pad B (1,8)→chave
= 7; total 21 contra 12 direto A→chave. Pad B→aproximação da porta = 11
contra 8 chave→porta. **Neste mapa o teleporte não encurtaria a cadeia
ótima mesmo com arestas** — o ganho estaria nos desvios de exploração,
não na cadeia mínima.

### Opções (decisão 6 — nada implementado)

| Opção | O que muda | Prós | Contras / riscos |
|---|---|---|---|
| **A. Teleporte como aresta do grafo de rotas** (links validados viram arestas em `plan_route`, com custo declarado — ex.: 1 tick) | O planejador passa a propor "vá ao pad para atravessar" | O cérebro recebe o teleporte como opção legítima; encadeamento passa a existir | Novo custo de aresta (decisão de valor); rota via teleporte pode revelar atalho que o mapa não "merece" — rever se o link validado já é público (é: pads + ligação já viajam como marcos validados, sem segredo) |
| **B. Contexto de habilidade que sobrevive ao salto** (ex.: habilidade indexada pelo par pré/pós-teleporte, não pelo vetor inteiro) | O aprendizado atravessa o salto | Resolve o encadeamento sem tocar na rota | Depende da decisão de identidade do H-G5 (A/B); sem ela, o contexto pós-salto continua irrepetível |
| **C. Pontos por uso de teleporte** | +N por uso | Sinal de fitness direto | **Não há valor oficial** — inventar um violaria a REGRAS §3.1; e premiar o uso sem encadeamento premiaria deslocamento acidental |
| **D. Manter como está** | Nada muda | Zero risco | Teleporte segue como ruído de deslocamento; 182 usos por experimento sem nenhum efeito |

**O que cada decisão destravaria:** A destrava o *planejamento* (o teleporte
vira opção); B destrava o *aprendizado* (o salto vira experiência); C
exigiria antes uma decisão de tabela (não recomendada sem A/B). A + B
juntas fazem do teleporte uma ferramenta — hoje ele é um acidente.

---

## H-G7 — Fitness premia re-caminhar território herdado

### O mecanismo (código)

- `evolution/evaluation.py:33-44` (`individual_discovery_count`): conta
  `discovery.new` **e** `discovery.known` por identidade.
- `engine/episode.py:~1846-1878`: `report_discovery("spatial-cell:…")`
  dispara ao entrar numa célula semântica nova **para o passo**, mesmo que
  já conhecida — não há checagem de `knows()` antes do relato (o
  classificador decide novo vs. conhecido).
- A contagem alimenta a 5ª posição da chave `reevaluable_fitness_key`.
- **Nuance:** o docstring de `evaluation.py:96-136` diz explicitamente
  "novas OU conhecidas — o que conta é o que o indivíduo observou, não a
  recompensa global esgotável". É desenho deliberado da Fase B, não
  esquecimento — mudá-lo é decisão de desenho, não correção de bug.

### Medição — 99,94% do contado é re-caminhar

Experimento parado (510 indivíduos):

| | |
|---|---|
| `discoveries_new` (total) | **42** |
| `discoveries_known` (total) | **67.248** |
| Parcela `known` | **99,94%** |
| `known` por indivíduo | média 131,9; mediana 125; máx. 306 |
| `new` por indivíduo | média 0,08; máx. 8 |
| Indivíduos com 0 descobertas novas | **492/510 (96,5%)** |

Teste unitário (`test_hg7_re_caminhar_soma_fitness`): 1 `new` + 5 `known`
→ contagem **6**; só `known` (5) → contagem **5**. Ou seja: **100% do
fitness de descoberta de um indivíduo pode vir de re-caminhar** território
que ele herdou ao nascer. Na geração 16 a cobertura acumulada é 133/144 —
quase não há mais nada novo para descobrir, e o que resta é re-caminhar.

### Opções (decisão 6 — nada implementado)

| Opção | O que muda | Prós | Contras / riscos |
|---|---|---|---|
| **A. Contar só globalmente novas** (`discovery.new`) | Re-caminhar soma 0 no fitness | Alinha fitness com REGRAS §3.2 (conhecida = 0); pressão por exploração real | Em mapas quase cobertos (133/144) quase todos somam 0 — o desempate some; o filho que usa bem o mapa herdado perde o único crédito que tinha por "usar" o conhecimento |
| **B. Contar só novas PARA O INDIVÍDUO** | Re-caminhar o herdado soma 0; explorar o que ele ainda não pisou soma | Distingue "usar herança" de "explorar"; mantém gradiente em mapa coberto | Exige registrar o que o indivíduo sabia ao nascer (snapshot de nascimento — não existe hoje); custo de bookkeeping novo |
| **C. Descontar herdadas no nascimento** (subtrair as células conhecidas ao nascer da contagem) | Equivalente prático a B, sem snapshot por célula | Mesmo pró de B com bookkeeping menor (um número, não um conjunto) | A subtração é por identidade de descoberta, e a identidade `known` não carrega "era herdada?" — precisa de marcação na origem |
| **D. Manter como está** | Nada muda | Zero risco; "usar o mapa herdado" continua sendo atividade creditada | A pressão de seleção por exploração real segue diluída: re-caminhar 150 células herdadas supera descobrir 5 novas |

**O que cada decisão destravaria:** A destrava a *pressão por novidade*
(o fitness volta a distinguir quem descobre); B/C destravam a distinção
fina entre herdar e explorar (o filho é julgado pelo que *ele* faz com o
que recebeu). D aceita que "observar o herdado" é o comportamento
premiado — coerente com o docstring atual, mas incoerente com a D9 (ver
abaixo: o que conta para o fitness **não** conta para a pressão).

**Inconsistência a registrar:** hoje, re-caminhar conta como descoberta
para o **fitness** (H-G7) mas **não** conta como exploração válida para a
**pressão** (D9). O mesmo comportamento é premiado num relógio e punido
no outro. Qualquer decisão em H-G7 ou D9 deve olhar para os dois lados.

---

## D4 — A vida acaba antes da cadeia chave→porta→B

### O nexo causal (números do experimento parado)

**1. A cadeia mínima: 220 ticks.** BFS no mapa 12×12
(`examples/key_door_teleport_12x12.py`, ASCII_MAP; paredes como bloqueios,
porta fechada como bloqueio, B só via porta):

| Trecho | Células | Ticks (0,1 unid./tick) |
|---|---|---|
| A (0,0) → chave (6,6) | 12 | 120 |
| chave → aproximação da porta (9,11)/(10,10) | 8 | 80 |
| aproximação → B (11,11) via porta | 2 | 20 |
| **Total em linha reta, sem exploração nem desvio** | **22** | **220** |

Velocidade: 1 minicélula/tick (`engine/episode.py:753-765`,
`MINI_GRID_SUBDIVISIONS = 10`). Qualquer exploração, desvio, colisão ou
hesitação soma ticks acima dos 220.

**2. A vida efetiva: média de 157 ticks.** O teto é 550 ticks
(`max_steps_per_episode`), mas quase ninguém chega lá — o piso de score
−30 mata antes:

| | |
|---|---|
| `mean_final_tick` por geração | 66,9 (gen 0) → 211,8 (gen 16); nenhuma geração acima de 212 |
| Média geral (510 indivíduos) | **157,4 ticks** |
| Média sem os coletores de chave | 155,3 ticks |
| Fim por `score_floor` | **505/510 (99,0%)** |
| Fim por falha de objetivo/agente | 3/510 |
| Fim por objetivos concluídos (vitória) | 2/510 |

(Correção de registro: a auditoria escreveu "508/510 por piso". A
contagem exata por `reason` em `results-individuals.jsonl` é 505 piso +
3 falhas + 2 vitórias = 510. Os 3 "falha" são os que a auditoria parece
ter agrupado com o piso; o número de vitórias é 2 nos dois relatos.)

**3. A chave já consome a vida.** Os 9 coletores de chave:

| Geração | `key_tick` | `final_tick` | Ticks após a chave | Porta | B |
|---|---|---|---|---|---|
| 2 | 225 | 263 | 38 | não | não |
| 10 | 203 | 222 | 19 | não | não |
| 11 | 240 | 253 | 13 | não | não |
| 11 | 233 | 325 | 92 | sim (303) | **sim** |
| 12 | 231 | 265 | 34 | não | não |
| 12 | 267 | 268 | 1 | não | não |
| 12 | 223 | 335 | 112 | sim (313) | **sim** |
| 12 | 238 | 250 | 12 | não | não |
| 16 | 165 | 278 | 113 | sim (248) | não (morreu por piso) |

`key_tick`: 165–267 (mediana 231). Depois da chave, o indivíduo precisa
de **no mínimo 100 ticks** (8 células até a porta + 2 até B = 10 células).
Só 3 coletores tiveram ≥ 92 ticks após a chave; 2 deles chegaram a B.
O 3º (gen 16, o mais rápido a achar a chave — tick 165) abriu a porta
no tick 248 e **morreu por piso no 278, a 20 ticks de B**. A seleção não
salva quem chega perto: coletar a chave sem abrir a porta conta 1 marco,
igual para todos os coletores — não há gradiente de "chegou perto da porta".

**4. A aritmética do score.** Receita: célula espacial nova **+1** (tabela
oficial, ver D10.1) — e a receita se esgota: com cobertura acumulada em
133/144, um indivíduo tardio tem em média **0,08 descobertas novas** por
vida. Custos: inatividade **−50** após 10 passos sem progresso
(`episode.py:2095-2156`); pressão de exploração **−10** por limiar após o
tick 150 (ver D9 — até −90 numa vida de 550 ticks); repetição contextual
**−1**. Melhor score por geração: nunca acima de **−20**; média por
geração entre −42 e −57. O piso −30 (`evolution/lifecycle.py:50-51`) é
atingido por quase todos antes do tick 212.

**Conclusão do nexo:** com vida efetiva ~131–212 ticks e cadeia mínima de
220 ticks **antes** de qualquer exploração, a taxa de chaves/portas **não
pode** subir por melhorias de sensor/chat sozinhas. É um problema de
valores (vida, piso, pressão, renda), não de percepção. Nenhuma das
correções das ondas anteriores (Fase 1, Fase 2, C-B6–C-B10, D1/D2, D5/D6,
H-G4/H-G10) altera este nexo — ele é ortogonal a elas.

### Opções (decisão 7 — valores; nada implementado, nada escolhido)

| Opção | O que muda | Prós | Contras / riscos |
|---|---|---|---|
| **A. Elevar a vida efetiva via piso** (ex.: −30 → −60/−100) | O indivíduo vive mais antes de morrer por score | Fecha o gap de ~10–90 ticks sem tocar em mais nada; o resto do relógio continua igual | O piso é também critério de "morte" para a seleção (sobrevivência como desempate); afrouxar o piso afrouxa o que conta como "viver" — muda a pressão seletiva |
| **B. Abrandar a pressão** (início mais tarde, intervalo maior, −10 menor) | Menos −10 acumulados por vida | Ataca o custo que mais pesa no fim da vida (até −90); preserva o piso como está | A pressão existe para estimular novidade global; abrandá-la demais tira o estímulo — e em mapa coberto quase não há novidade a estimular (ver H-G7) |
| **C. Elevar a renda** (célula espacial +1 → +2 — decisão 7/D10.1 — ou renda por progresso em direção a marco conhecido) | Mais + por célula nova | Fecha o gap pelo lado da receita; +2 é o valor do enunciado original | Em gerações tardias a receita é ~0 de qualquer forma (mapa coberto); ajuda as gerações iniciais, não as tardias |
| **D. Elevar o teto `max_steps` 550 → maior** | Teto mais alto | — | **Não ajuda:** o piso mata antes do teto (média 157 ticks); sem mexer no piso/pressão, o teto é irrelevante |
| **E. Gradiente de missão na seleção** (crédito parcial por chegar perto da porta *com* a chave — não é distância até B) | A seleção passa a favorecer quem avança na cadeia, mesmo sem concluir | Cria pressão seletiva pela cadeia sem tocar nos valores de pontos | É desenho de avaliação (Fase B); "perto da porta" precisa de definição que não seja distância até B (REGRAS §4 proíbe distância até B como critério — porta ≠ B, mas a fronteira precisa ser declarada) |
| **F. Manter como está** | Nada muda | Zero risco; a taxa de ~0,4% de B (2/510) segue como sinal, fraco mas real | A seleção continua sem material para trabalhar: 9 chaves em 510 vidas não sustentam evolução da cadeia |

**O que cada decisão destravaria:** A ou B destravam a *sobrevivência*
(indivíduos passam a viver o suficiente para completar a cadeia); C
destrava a *receita* (só nas gerações iniciais); E destrava a *seleção*
(a cadeia passa a ser favorecida mesmo sem vitória). D sozinha não
destrava nada — é a opção que parece resolver e não resolve. A combinação
A/B + E é a que fecha o gap pelos dois lados (viver + selecionar); mas
qualquer combinação é escolha de Alexandre, não desta onda.

---

## D9 — A pressão negativa pune a exploração legítima lenta

### O mecanismo (código)

`engine/episode.py:2385-2387`:

```python
valid_exploration = (
    individual_cell_was_unknown
) or bool(produced_information(self._evaluator_events(), self.agent_id))
```

- `individual_cell_was_unknown`: a minicélula atual é diferente da
  anterior **e** desconhecida para o indivíduo (`episode.py:1814-1818`).
  Atravessar células **conhecidas** a caminho de um marco conhecido dá
  `False` em todos os ticks.
- `produced_information` (`engine/individual_planning.py:44-45`): só os 3
  nomes `item.collected`, `door.opened`, `entity.activated`. Descobertas
  (`discovery.new`/`known`) **não** contam.
- O relógio (`evolution/exploration.py:100-130`): janela inicial de 100
  ticks; primeira cobrança no tick 150; depois **−10 por limiar de 50
  ticks** (o limiar adapta-se pela distância média das descobertas, com
  mínimo de 50).
- Inatividade (`episode.py:2095-2156`): **−50** após 10 passos sem
  progresso líquido ≥ 0,3 unidades de mundo. Empurrar a porta fechada
  (deslocamento ~0, sem evento de interação) conta como parado — e não há
  sensor que diga "porta trancada, falta a chave".

### Medição 1 — o relógio, isolado

`test_d9_pressao_por_tick_sem_exploracao_valida`
(`ExplorationPressureTracker` puro): sem nenhuma exploração válida,
ticks 1–550 → **9 cobranças de −10 (ticks 150, 200, …, 550), total −90**.
Com exploração válida em todos os ticks → **0**.

### Medição 2 — o episódio: andar com propósito e ser punido

`test_d9_caminhar_rota_conhecida_e_punido_no_episodio` (mapa aberto
400×400, sem classificador de descoberta — o relógio corre só sobre
`valid_exploration`):

| Fase | Ticks | Score | Penalidades |
|---|---|---|---|
| Leste, células novas (exploração válida) | 1–160 | 0 | **0** |
| Oeste, **pelas mesmas células** (deslocamento constante de 0,1/tick, progresso líquido 1,0 a cada 10 ticks — **não** é inatividade) | 161–300 | **−40** | **4 × −10** (ticks 161, 200, 250, 300) |

O único evento de score no episódio inteiro é `exploration.pressure`.
O agente andou 140 ticks com propósito (voltar pelo caminho conhecido) e
pagou −40 por isso.

### Medição 3 — a dívida só é adiada, nunca perdoada

Detalhe do relógio que a sonda revela: `advance()` com
`valid_exploration=True` **retorna sem cobrar, mas não zera
`steps_since_green`** — o contador continua crescendo desde o último
`record_green` (ou desde a graça inicial de 100 ticks). Só uma descoberta
global nova (`record_green`, `episode.py:4636`) zera o relógio. No primeiro
tick inválido, **toda a dívida acumulada é cobrada** (na sonda: a 1ª
cobrança cai no tick 161, imediatamente ao virar para oeste — os 61 ticks
de "exploração válida" anteriores não perdoaram nada, só adiaram).
Consequência: um indivíduo que explora bem por 140 ticks e depois precisa
de 100 ticks para atravessar território conhecido até um marco paga a
dívida integral — o bom comportamento anterior não o protege.

### Medição 4 — o experimento: nascer sabendo e mesmo assim não coletar

Gerações 13–16: **30/30 nascem sabendo onde está a chave** — e coletam
**0, 0, 0, 1** chaves. Nesses gerações, cada indivíduo acumula em média
**153–179 descobertas `known`** (re-caminhar) e **0 novas**. O padrão é
exatamente o da sonda: o indivíduo nasce com o mapa, atravessa território
conhecido em direção ao marco — e o relógio cobra −10 a cada 50 ticks por
isso, enquanto o piso −30 o mata antes de chegar. (Confirmado na
auditoria §3 D9: não há penalidade de −1 por visitar células conhecidas
nem −30 automático por visitas conhecidas — a D9 aqui é só a pressão
`exploration.pressure` + a inatividade −50.)

### Opções (decisão 7 — nada implementado)

| Opção | O que muda | Prós | Contras / riscos |
|---|---|---|---|
| **A. Redefinir `valid_exploration`**: incluir progresso em direção a marco conhecido / rota vigente | Atravessar conhecido *com destino* passa a ser exploração válida | Ataca a causa exata: o relógio passa a distinguir "andar a esmo" de "ir a um marco"; coerente com H-G7 (se re-caminhar conta no fitness, deve contar na pressão) | Precisa definir "progresso em direção a marco" (distância à rota? waypoint seguinte?) — nova definição, novo limiar; risco de isentar errância que por acaso segue uma rota |
| **B. Isentar ticks com rota ativa** | Com rota vigente, o relógio não cobra | Simples; usa o sinal que já existe (`_current_route()`) | Isenção total enquanto houver rota — um indivíduo pode andar em círculos com rota ativa sem pagar; a rota é proposta, não seguida (o cérebro pode ignorá-la) |
| **C. Contar `discovery.known` como exploração válida** | Re-entrar em célula conhecida zera/adia o relógio | Simples; simétrico com H-G7 | Esvazia o propósito do relógio (que é estimular novidade *global*); em mapa coberto, o relógio nunca mais cobraria |
| **D. `record_green` também por progresso pessoal** (ex.: primeira entrada numa célula nova *para o indivíduo*) | O relógio zera com novidade pessoal, não só global | Alinha o relógio com o que o indivíduo vive (ele já recebe `cell.new_for_individual` na aprendizagem) | Muda o sentido do relógio (de "novidade para a população" para "novidade para mim"); em mapa herdado, quase não há novidade pessoal — ajuda pouco nas gerações tardias |
| **E. Manter como está** | Nada muda | Zero risco; a pressão continua estimulando novidade global | Indivíduos que nascem sabendo e atravessam o mapa conhecido continuam a ser punidos por fazer exatamente o que o mapa herdado permite |

**O que cada decisão destravaria:** A ou B destravam a *travessia com
destino* (o portador da chave deixa de ser punido a caminho da porta); D
destrava a *novidade pessoal* (o relógio passa a reconhecer o indivíduo,
não só a população); C destrava tudo e esvazia o relógio — é a opção que
resolve o sintoma matando o mecanismo. A + D juntas alinham pressão,
fitness (H-G7) e aprendizagem (`cell.new_for_individual`) no mesmo
conceito de novidade — mas é a combinação mais invasiva e a que mais
precisa da escolha de Alexandre.

**Inatividade −50 (mesma decisão 7):** empurrar a porta fechada sem a
chave é indistinguível de "parado" para o medidor de progresso líquido.
Opções: isentar ticks com colisão contra porta fechada (precisa de sinal
"estou empurrando uma porta", que hoje não existe no sensor); ou aceitar
que empurrar porta sem chave é inatividade para fins de −50. Não há
proposta implementada — só o registro de que o −50 atinge um comportamento
que o indivíduo não tem como distinguir de espera legítima.

---

## D10.1 — Recompensa de célula espacial +1, não +2

### Medição

| Fonte | Valor de `spatial-cell` |
|---|---|
| Tabela oficial (`domain/scoring_table.py:64`) | **`"spatial-cell": 1`** |
| Fallback legado (`domain/scoring.py:55`, `ScorePolicy.new_discovery`) | 2 |
| REGRAS_DO_PROJETO.md §3.1 ("descobrir áreas") | **+1** |

Teste: `test_d10_1_tabela_oficial_spatial_cell_e_1_nao_2` —
`reward_for_discovery("spatial-cell:3:4") == 1`;
`ScorePolicy().new_discovery == 2` (fallback, não oficial).
Demais valores conferem com a tabela e com a auditoria §3 D10.1:
`item-collected` +2, `door-opened` +2, `item-used` +3,
`final-point-found` +50, `phase-solution` +100, conhecida +0.

### O que fica para Alexandre (decisão 7)

A regra "inédita +2" do enunciado original **não corresponde à tabela
atual**: o +2 existe só como fallback legado para eventos sem tipo
reconhecível — nunca como valor oficial. A REGRAS §3.1 já diz +1, em
acordo com a tabela. Duas leituras possíveis, e só Alexandre confirma
qual é a oficial:

- **(a) +1 é o oficial** — o enunciado estava desatualizado; nada muda no
  código; a REGRAS §3.1 já está certa.
- **(b) +2 é o oficial** — a tabela deve mudar de 1 para 2; isso **dobra
  a renda de exploração** (interage com D4: ajuda as gerações iniciais,
  quase nada as tardias, onde a receita já é ~0).

Nada muda nesta onda. Se (b) for a escolha, a mudança é de **um número**
na tabela + atualização da REGRAS §3.1 + re-medição do D4.

---

## Decisões pendentes de Alexandre (auditoria §7)

| # | Decisão | Estado |
|---|---|---|
| 1 | Sucesso no modo temporal: encerra a vida como a morte? O genoma vencedor pode ser pai? (G3) | **Pendente** |
| 2 | Dreno final: congelar a fila no limite ou teto de ticks de dreno? (G2) | **Pendente** |
| 3 | Herança de linhagem: chat, paredes e marcos viajam na linhagem, ou mantém-se o desenho? (H-G3/D8) | **Pendente** |
| 4 | Rota do portador da chave até a porta: marco DOOR por contato sensorial próprio, ou partilha validada com guarda de adjacência a B? (D3) | **Pendente** |
| 5 | Projetor genérico de desfechos: substituir as três listas fixas por projetor de envelope + fila única + aceite genérico? (C-B1–B4) | **Pendente** |
| 6 | **Habilidade validada (H-G5/H-G6/H-G7): afrouxar a identidade de contexto e/ou contar herdada em uso?** | **Pendente — objeto desta onda** |
| 7 | **Valores de pontos/pressão (D4/D9/D10.1): vida, piso, pressão, renda, +1 vs +2** | **Pendente — objeto desta onda** |
| 8 | Semântica de recém-nascido: cursor 0 (relê histórico) ou `latest_message_id` (só vivos)? (C-B11) | **Pendente** |
| 9 | Snapshot: fonte de verdade = commit git (não banco remoto) | **Respondida nesta onda** — o mecanismo de snapshot por rodada (`scripts/snapshot_test_round.sh`, ver doc da onda) usa o commit git como fonte de verdade; consultas remotas antes = 0, depois = 0. Ratificação de Alexandre pendente apenas como confirmação. |

**Ordem sugerida (não decidida):** 7 antes de 6 — os valores (D4/D9)
determinam se a cadeia é sequer *possível*; sem vida suficiente, nenhuma
habilidade validada ou rota de teleporte muda o resultado. Dentro da 7,
D10.1 (+1 vs +2) é a confirmação mais barata e deve vir primeiro.

---

## Achados laterais desta onda (não são Fase 3, registados para a próxima)

- **Coorte temporal que nunca avança com pop ≥ 2 (G3/G4):** simulação do
  `BirthScheduler` (seed 7, vida U(100,200) ticks, 3.000 ticks): com
  pop = 1, 21 gerações completam; com pop = 2, 5 e 30,
  `temporal_generation` fica em **0** e `completed_generations` fica
  **vazio**. Mecanismo: cada morte, enquanto houver um vivo da geração
  (ou um substituto pendente da mesma geração — o atraso de 5 ticks faz
  o pendente sobrepor-se à morte), agenda a reposição **na mesma
  geração** (`experiment_lifecycle.py:240-258`); a coorte só completa
  com `live == 0` **e** nenhum pendente da mesma geração — condição que
  com pop ≥ 2 quase nunca ocorre. Efeito: o modo temporal por gerações
  (modo b) não avança; o genoma vencedor nunca é pai (G3). Depende das
  decisões 1 e 2.
- **Dívida de pressão adiada, não perdoada** (D9, § acima): documentado
  aqui porque afeta qualquer opção de valores da decisão 7.

---

## Testes de medição criados (nesta onda, sem mudar comportamento)

`tests/test_medicao_fase3_onda2.py` — 10 testes, todos passando no HEAD
`410dc1a5` + este documento (tempo ~104 s com `TMPDIR=~/tmp-nlg`):

| Teste | Mede |
|---|---|
| `test_hg5_controle_contexto_exato_3x_valida` | Controle: contexto exato 3× valida |
| `test_hg5_jitter_realista_quase_nunca_valida` | H-G5.1, σ = 0,15: 0 validadas em 300 |
| `test_hg5_jitter_pequeno_tambem_nao_valida` | H-G5.1, σ = 0,05: 0 validadas em 300 |
| `test_hg5_habilidade_herdada_invisivel_para_selecao` | H-G5.3: herdada sugerida, 0 na seleção |
| `test_hg6_teleporte_nao_e_alvo_de_rota` | H-G6: sem parâmetro de teleporte em `find_route`/`plan_route` |
| `test_hg6_candidatos_de_rota_nunca_incluem_teleporte` | H-G6: `_route_candidates` nunca oferece TELEPORT |
| `test_hg7_re_caminhar_soma_fitness` | H-G7: `known` conta tanto quanto `new` |
| `test_d9_pressao_por_tick_sem_exploracao_valida` | D9: −90 em 550 ticks sem exploração válida |
| `test_d9_caminhar_rota_conhecida_e_punido_no_episodio` | D9: −40 em 140 ticks de rota conhecida |
| `test_d10_1_tabela_oficial_spatial_cell_e_1_nao_2` | D10.1: tabela +1, fallback legado +2 |

## Arquivos alterados nesta onda (Parte 1)

- `docs/experiments/chat-vivos-fase1/DIAGNOSTICO-FASE3-ONDA2-2026-12-11.md` (este documento)
- `tests/test_medicao_fase3_onda2.py` (novo; medição apenas)

## Parte 2 — Snapshot por rodada + TMPDIR (nesta onda)

Mecanismo implementado e provado numa rodada real (não só documentado):

- `scripts/snapshot_test_round.sh` — cria o snapshot do commit HEAD
  (`git archive`, sem `.git`), somente leitura, com SHA-256 e manifesto
  por rodada; roda os testes exclusivamente contra o snapshot.
- `tests/README.md` — padrão documentado: `TMPDIR=~/tmp-nlg`, comando
  exato da suíte, procedimento de snapshot, falhas pré-existentes.
- Fonte de verdade: **commit git** (decisão 9 da auditoria, respondida).
  Consultas remotas: **0 antes, 0 depois** — registado no manifesto.

Rodada de prova `onda2-prova` (commit `35e0c1ae`, árvore suja registada
no manifesto: o doc de auditoria não commitado + script/README ainda não
commitados na altura da prova):

| Métrica | Valor |
|---|---|
| Snapshot (tamanho / ficheiros) | 8.983.678 bytes (~9 MB) / 667 ficheiros |
| Criação do snapshot | 4,5 s |
| Testes no snapshot (`test_medicao_fase3_onda2.py`, 10 testes) | 10 passed em 135,29 s (rodada total 138,39 s) |
| Mesmos testes sem snapshot (worktree, mesma sessão) | 10 passed em 107,06 s |
| Overhead do snapshot no subconjunto | ~28 s (+26%) + 4,5 s de criação |
| Integridade (SHA-256 do tarball re-verificado) | OK (`10bf6a5d…`) |
| Consultas remotas | 0 / 0 |

Causa do overhead: o `git archive` não inclui `__pycache__` (ignorado) e
a rodada usa `PYTHONDONTWRITEBYTECODE=1` — cada import é recompilado.
Numa suíte completa (~1 h) o overhead relativo é pequeno; o custo é o
preço da garantia de que a rodada roda só contra o commit registado.
Manifesto: `~/workspace/nlg-test-snapshots/onda2-prova-35e0c1ae.MANIFESTO-RODADA.json`.

## Arquivos alterados nesta onda (Parte 2)

- `scripts/snapshot_test_round.sh` (novo)
- `tests/README.md` (novo)
- Este documento (secção Parte 2)
