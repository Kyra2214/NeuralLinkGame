# Proposta — Decisão 6 (H-G5) + H-G6 + H-G7: validação de habilidades

**Data:** 2026-12-11 · **Branch:** `fix/chat-vivos-2026-12-10` · **HEAD investigado:** `ba314e41`
**Natureza:** INVESTIGAÇÃO + PROPOSTA. Nada foi implementado, nenhum código,
teste ou regra foi alterado, nenhuma decisão foi tomada aqui. Este documento
é neutro: apresenta opções com consequências e riscos, sem escolher.

**Entradas lidas antes de investigar:** `AUDITORIA-COMPLETA-2026-12-11.md`
(§2 H-G5/H-G6/H-G7), `RELATORIO-ONDA2-FINAL-2026-12-11.md`,
`DIAGNOSTICO-FASE3-ONDA2-2026-12-11.md` (a Onda 2 fez só diagnóstico da
Fase 3, sem mudar valores — os números dela foram reutilizados e
aprofundados aqui), `REGRAS_DO_PROJETO.md` (§1, §3.1/§3.2, §4, §8).

**Método:** leitura do código no HEAD `ba314e41`; recomputação independente
(somente leitura) dos bancos de aprendizagem do experimento parado
`~/workspace/experimento-12x12-fase2-2026-12-10/` (17 gerações, 510
indivíduos, HEAD do experimento `31a5e21e`); sondas determinísticas em
`/tmp` (`/tmp/probe_hg5.py`, `/tmp/probe_hg5b.py`, `/tmp/probe_hg5c.py` —
não commitadas, descartáveis) com o mesmo protocolo da Onda 2 (300
resultados positivos, mesma ação, seed 7).

**Decisão pendente (não executada, só proposta):** (6) validação de
habilidades — afrouxar a identidade de contexto e/ou contar a habilidade
herdada em uso?

---

## 0. Aviso prévio: os números da Onda 2 descrevem um mundo de 24 entradas; o código atual tem 32

A Onda 2 fala em "vetor de 24 entradas". Isso estava correto para o HEAD
do experimento (`31a5e21e`): os sensores-padrão de então eram
`SelfStateSensor` (4) + `RaySensor` 8×2 (16) + `ContactSensor` (1) +
`TeleportedSensor` (1) + `ProximitySensor` v1 (2 — só o alvo mais próximo)
= **24** (`domain/sensors.py` no HEAD `31a5e21e`, `default_agent_sensors`,
`ProximitySensor(("enemy", "key", "door", "trap"))`).

No HEAD atual (`ba314e41`), a Onda 2 / D5.4 mudou o `ProximitySensor`
para **2 saídas por tipo, 5 tipos** (`enemy`, `key`, `door`, `trap`,
`teleporter`) = 10, e a base passou a **32 entradas** (4+16+1+1+10)
(`src/neural_link_game/domain/sensors.py:792-813`, comentário "Onda 2
(D5.4): 32 entradas (era 24)"). Todas as medições do experimento parado
(15 validadas em 15.339, sondas de jitter) descrevem o mundo de 24
entradas. **No mundo atual de 32 entradas a irrepetibilidade é
estritamente pior** — ver §1.1, sonda 32-dim. Nenhuma opção abaixo pode
ser calibrada com os números de 24 entradas sem re-medição no mundo de
32; os testes de medição da Onda 2 (`tests/test_medicao_fase3_onda2.py`,
`_base_observation()` de 24 entradas) documentam o problema antigo, não
o atual.

---

## 1. Causa-raiz validada com números

### 1.1 H-G5.1 — Formação: a identidade exata do contexto quase nunca se repete

**Onde vive.** `src/neural_link_game/memory/learning_memory.py`:

- `_signature` (`:83-90`): arredonda cada entrada da observação a **1 casa
  decimal** e exige **igualdade exata do vetor inteiro** (hash SHA-256 do
  JSON do vetor arredondado).
- `record_outcome` (`:100-164`): valida quando `success_count >=
  VALIDATION_SUCCESSES` (3, `:30`) **e** `success_count > failure_count`
  (`:150-152`). A ação é arredondada a 2 casas (`:113`) e também tem de
  ser idêntica. Positivo = `reward > 0` ou consequência em
  `{discovery.new, item.collected, door.opened, entity.activated,
  objective.completed, cell.new_for_individual, entity.teleported}`
  (`:125-139`); negativo = `reward < 0` ou `{collision.resolved,
  inactivity.penalty, exploration.pressure, trap.triggered}` (`:140-143`).
  Resultado neutro não vira habilidade (`:145-146`); falha isolada sobre
  chave inexistente **não cria** linha (`:155-161`) — só corrige hipótese
  existente. Refutada = `failure_count >= 3` e `>= success_count`.
- Chamador único em produção: `src/neural_link_game/engine/episode.py:2571`,
  com `observation=observation[:base_size]` — só os sensores-base (sem
  features de memória, sem coordenadas; `evolution/population.py:341-347`
  documenta a fronteira) — e `action` = a ação efetivamente executada
  naquele tick.

**O que é o contexto (mundo de 24 entradas, experimento).** 4 de
`self_state` (velocidade/orientação) + 16 de raios (8 raios × distância +
categoria) + 1 contato + 1 bit `teleported` + 2 de proximidade (distância
+ presença do alvo mais próximo). **Todas as 24 são contínuas** (ou
quase: distância, categoria escalada, velocidade) e mudam a cada tick em
que o agente se move, gira ou algo se aproxima. Basta **1 entrada cair
noutra casa decimal** para a assinatura mudar — e são 24 entradas a
rolar o dado a cada tick.

**Números — experimento real (recomputação independente, somente leitura,
540 `*.sqlite3` em `memory/learning/`):**

| Medida | Valor |
|---|---|
| Linhas `learned_skills` | **15.339** |
| Validadas | **15 (0,098%)** — idêntico à Onda 2 |
| Candidatas / refutadas | 15.324 / **0** |
| Distribuição de `success_count` | 15.221 com 1; 103 com 2; 15 com 3 |
| Contextos distintos (`context_hash`) | **8.633** (15.339 linhas em 8.633 contextos — o mesmo contexto reaparece com ações diferentes, mas quase nunca com a mesma ação 3×) |
| Máximo de sucessos por linha | **3** (o teto é o próprio limiar) |
| Indivíduos contribuidores de ≥1 validada | **11 de 510** |
| Arquivos com linhas | 489 de 540 (média ≈ 31 linhas/vida, para ~157 ticks vividos) |

Leitura: **~0,03 habilidades validadas por vida**; 99,3% das hipóteses
morrem com 1 único sucesso; e **zero refutadas** — a evidência negativa
também nunca se acumula até refutar nada (o mecanismo de refutação é
tão inerte quanto o de validação, pelo mesmo motivo).

**Números — sondas (protocolo Onda 2: 300 sucessos, mesma ação, mesma
consequência `cell.new_for_individual`, seed 7):**

| Sonda | Distintas | Máx. repetições | Validadas (≥3) |
|---|---|---|---|
| 24 entradas, round(1), σ=0,05 (Onda 2) | 300/300 | 1 | **0** |
| 24 entradas, round(1), σ=0,15 (Onda 2) | 300/300 | 1 | **0** |
| **32 entradas, round(1), σ=0,05 (esta investigação)** | 300/300 | 1 | **0** |
| **32 entradas, round(1), σ=0,15 (esta investigação)** | 300/300 | 1 | **0** |
| Controle: contexto exato 3× (Onda 2) | 1 | 3 | 1 |

O mecanismo funciona — o que falta é a repetição exata do contexto em
mundo aberto. O gargalo é a **identidade**, não o limiar 3 (ver opção D,
§2.4: baixar para 2 validaria as 103 linhas com 2 sucessos — 15→118,
0,098%→0,77% — e continuaria abaixo de 1% das linhas).

**Por que nem "jitter pequeno" repete.** Com 24 dimensões contínuas, a
probabilidade de **todas** caírem na mesma casa decimal após ruído
σ=0,05 já é ~0 em 300 tentativas (sonda: 300 distintas). Não é um
problema de "ruído grande demais": é combinatório — cada dimensão
adicional multiplica a improbabilidade. A 32 entradas é pior por
construção (8 dimensões contínuas a mais, incluindo 8 novas distâncias
de proximidade por tipo).

### 1.2 H-G5.2 — Sugestão fraca, e um estrangulamento que a Onda 2 não registrou

`LearnedSkillSensor.read` (`src/neural_link_game/domain/sensors.py:131-157`):
devolve só **3 entradas** (confiança + ação sugerida `[0..1]`) a partir
de `memory.query(contexto, limit=1)` — a habilidade validada mais
forte. O cérebro pode ignorá-las e nada recompensa usá-las. Isso a
auditoria já dizia. O que a Onda 2 **não** registrou:

> **`query()` usa a mesma identidade exata que `record_outcome()`.**
> (`learning_memory.py:211-215`: `WHERE context_hash=? AND
> status='validated'`.) Uma habilidade herdada só é **sugerida** ao filho
> quando a observação atual do filho, arredondada a 1 casa nas 24/32
> entradas, for **byte-idêntica** ao contexto em que o ancestral a
> validou. Com 0 repetições em 300 sondas, a sugestão de herdadas é tão
> improvável quanto a formação — **o estrangulamento H-G5.1 fecha os
> dois lados do canal**: nada se forma, e o pouco que se forma (ou que
> viaja por herança) quase nunca é sequer oferecido ao cérebro.

Consequência para as opções (§2): **qualquer opção que conte "herdada em
uso" (opção C) depende de afrouxar a identidade (opção A ou B) — ou de
definir "uso" sem passar pelo sensor** (opção C2). Sem isso, o contador
de "uso" ficaria em zero pelo mesmo motivo que a formação fica em zero,
e a opção C seria decorativa. Esta dependência é o ponto central desta
investigação.

### 1.3 H-G5.3 — Seleção cega: a herdada não conta, por desenho explícito

Cadeia completa, verificada no HEAD `ba314e41`:

1. `inherit_validated_skills` (`learning_memory.py:372-399`) guarda as
   herdadas só em `_inherited_skills` (**só memória, fora do banco**).
   O docstring diz explicitamente: "o herdeiro não as conta como
   competência própria (`validated_skill_count`)".
2. `validated_skill_count` (`learning_memory.py:164-196`) conta só linhas
   do banco com `status='validated'` que listam o indivíduo em
   `contributors_json`. O docstring é explícito: "Habilidades herdadas
   não são contadas: a competência medida é a do próprio indivíduo
   neste repositório, não a dos ancestrais."
3. `validated_skills_count(episode, id)` (`evolution/evaluation.py:78-94`)
   lê exatamente esse contador; alimenta a **4ª posição** da chave
   `reevaluable_fitness_key` (`evaluation.py:96-136`, ordem oficial:
   conclusão > marcos > **competências validadas** > descobertas >
   células distintas > desempates).
4. `validated_skills()` (`learning_memory.py:325-371`) **funde** herdadas
   + próprias para passar adiante — a habilidade viaja para a próxima
   geração mesmo sem contar na seleção desta. A linhagem acumula
   conhecimento que a seleção não vê.
5. O outro canal de retenção (pesos do cérebro) também não vê a
   habilidade: elite = 1 clone exato por geração (`evolution/breeding.py:133-141`,
   `elite_count`); os demais são clones mutados (a mutação de parâmetros
   é configurável; no exemplo `run_a_to_b_population.py:374-382` é 8%,
   σ=`mutation_strength` — a auditoria cita 5%/σ=0,1 no caminho do
   coordenador). Sem pressão de seleção que enxergue a habilidade, o uso
   dela deriva por mutação — e nada impede que a mutação destrua na
   geração seguinte uma habilidade que o pai validou.

Medido pela Onda 2 (`test_hg5_habilidade_herdada_invisivel_para_selecao`):
filho com habilidade herdada → `query()` sugere (1 candidata,
confiança 1,0) **mas** `validated_skill_count == 0` e
`validated_skills_count(episódio) == 0`. Confirmado no código acima;
nada mudou entre `410dc1a5` e `ba314e41` neste mecanismo.

**A regra que protege este desenho** (REGRAS §4, critério oficial de
seleção; `scoring_table.py:15`, regra 4: "Tentativa ≠ competência
comprovada"): só sucessos comprovados e repetidos contam. Qualquer opção
que conte herdada tem de preservar essa regra — contar herança parada
seria premiar o que o filho **recebeu**, não o que **provou**. Ver
§2.3 e o risco de falso-positivo em cada opção.

### 1.4 H-G6 — Teleporte: registrado, validado como conhecimento, sem caminho até a decisão nem até a rota, 0 pontos

**O que existe (verificado):**

- O uso **é** registrado: `entity.teleported` é consequência positiva em
  `record_outcome` (`engine/episode.py:2543-2547` e `:2571`) e vira
  `report_discovery` com `spatial_link` (os dois pads viajam juntos,
  `episode.py:2171-2221`).
- A ligação **valida como conhecimento**: `teleporter-link` exige duas
  fontes e é lida por `validated_teleporter_links`
  (`memory/collective_memory.py:1257-1300`, `status='validated'`).
  Os dois pads viram marcos TELEPORT no mapa individual
  (`episode.py:1430-1452`, `_seed_validated_shared_locations`, e
  `:2224-2240` por experiência própria) e são semeados como células
  conhecidas.
- O cérebro **sente** o teleporte, fracamente: peso **+0,15** em
  `landmark_features` (`engine/individual_map.py:212`, via
  `LANDMARK_FEATURE_WEIGHTS`, `route_planning.py:57-64` — o menor peso
  positivo, contra GOAL 1,0 / KEY 0,6 / DOOR 0,3); `TeleportedSensor`
  1 bit "teleportei no passo anterior" (`domain/sensors.py:246-274`,
  parte da base); `ProximitySensor` v2 tem canal `teleporter`.

**O que falta (verificado, estrutural):**

- **Rota ignora teleporte.** `ROUTE_TARGET_PRIORITY = (GOAL, DOOR, KEY)`
  (`route_planning.py:87`) — TELEPORT fora. `_route_candidates`
  (`episode.py:1590-1607`) itera **só** essa prioridade. `find_route` /
  `plan_route` (`route_planning.py:119-196`) **não têm parâmetro de
  teleporte nem de links**: é BFS de 4 vizinhos só com paredes /
  desconhecido-otimista. Não existe aresta. O cérebro nunca recebe
  "vá ao pad para atravessar". (Teste de medição da Onda 2:
  `test_hg6_teleporte_nao_e_alvo_de_rota`,
  `test_hg6_candidatos_de_rota_nunca_incluem_teleporte`.)
- **0 pontos, por regra.** `teleporter-link` **não está** em
  `OFFICIAL_DISCOVERY_REWARDS` (`domain/scoring_table.py:64-77`):
  `reward_for_discovery("teleporter-link:...")` devolve `None` — nenhum
  claim, nenhum ponto. A REGRAS §3.1 proíbe inventar valores ("Nenhum
  outro valor pode ser inventado: um tipo de descoberta sem valor oficial
  não gera pontos"). O comentário em `episode.py:2171-2175` é explícito:
  "sem valor na tabela: só conhecimento, sem claim". Pontuar o teleporte
  exige antes uma decisão de tabela (decisão 7, não 6) — ver §3, opção C.
- **Sem encadeamento.** Após o salto o contexto muda completamente
  (posição, raios, proximidade, bit `teleported`) — a identidade H-G5.1
  quebra nos dois lados do salto, e nenhuma habilidade sobrevive a ele.
  Não existe "habilidade indexada pelo par pré/pós-teleporte" nem
  "contexto que sobrevive ao salto".

**Números (experimento parado, confirmados na recomputação):** 182 usos
(151 indivíduos, máx. 7 por indivíduo); 8 de 9 coletores de chave
teleportaram; 2 de 3 abridores de porta teleportaram; **2 de 2 chegadas
em B teleportaram — para longe** da região da chave (pad de destino
(1,8); chave em (6,6)) e ainda precisaram de 92 e 112 ticks após a
coleta da chave. BFS no mapa (Onda 2): A→pad A (10,4) = 14 células;
pad B (1,8)→chave = 7; total 21 contra 12 direto A→chave; pad
B→aproximação da porta = 11 contra 8 chave→porta. **Neste mapa o
teleporte não encurtaria a cadeia ótima mesmo com arestas** — o ganho
estaria nos desvios de exploração, não na cadeia mínima. O teleporte,
hoje, é deslocamento acidental: o indivíduo não o procura, não o usa
como atalho e não aprende com ele.

### 1.5 H-G7 — Fitness premia re-caminhar território herdado

**Onde vive.** `individual_discovery_count`
(`evolution/evaluation.py:33-44`): conta `discovery.new` **e**
`discovery.known` por identidade — e alimenta a **5ª posição** da chave
`reevaluable_fitness_key`. `report_discovery("spatial-cell:…")` dispara
a cada entrada numa célula semântica nova **para o passo**, mesmo que já
conhecida (`episode.py:1846-1878`, sem checagem de `knows()` antes do
relato; o classificador decide novo vs. conhecido).

**Nuance que a Onda 2 registrou e esta investigação confirma:** o
docstring de `evaluation.py:96-136` diz explicitamente "novas OU
conhecidas — o que conta é o que o indivíduo observou, não a recompensa
global esgotável". **É desenho deliberado da Fase B, não esquecimento**
— mudá-lo é decisão de desenho, não correção de bug. A REGRAS §3.2
("conhecida = 0") fala de **pontos de descoberta global**, não do termo
de fitness — os dois relógios usam definições diferentes de "conhecida"
por desenho, e é essa divergência que está em julgamento aqui.

**Números — duas bases, não confundir:**

| Base | Medida | Valor |
|---|---|---|
| Eventos (Onda 2) | `discoveries_new` / `discoveries_known` (totais, 510 indivíduos) | **42 / 67.248 → 99,94% `known`** |
| **Fitness (esta investigação)** | `individual_discovery_count` dedup por identidade = células semânticas distintas entradas na vida (`visited_cells` em `results-individuals.jsonl`) | **média 14,1; mediana 13; máx. 37; total 7.175** vs 42 novas → **99,4% do termo de fitness vem de re-caminhar** |

A base de eventos (99,94%) exagera: re-entrar 10× na mesma célula gera
10 eventos mas só 1 identidade. A base correta para o fitness é a de
identidades distintas — e mesmo nela o efeito domina: **492/510
indivíduos (96,5%) têm 0 descobertas novas e mesmo assim um termo de
descoberta > 0** (todos visitaram >0 células; 132 visitaram ≥20 com 0
novas). Gerações 13–16: **0 descobertas novas, média de 17,7 células
distintas visitadas** — o termo de descoberta dessas gerações é 100%
re-caminhar. Na geração 16 a cobertura acumulada é 133/144: quase não
há mais nada novo para descobrir, e o que resta é re-caminhar.

**Inconsistência entre os dois relógios (Onda 2, confirmada):** o mesmo
re-caminhar **conta como descoberta para o fitness** (H-G7) mas **não
conta como exploração válida para a pressão** (D9, decisão 7):
`valid_exploration` é falso em células conhecidas, e o relógio cobra
−10 por limiar. O indivíduo é premiado num relógio e punido no outro
pelo mesmo comportamento. Qualquer decisão em H-G7 ou D9 deve olhar
para os dois lados — e a decisão 7 (valores/pressão) interage aqui
diretamente.

**Limite do escopo:** esta investigação cobre a posição 5 da chave
(descobertas). A posição 6 (`distinct_cells_visited`,
`evaluation.py:27-31`) conta células que o corpo do indivíduo
fisicamente visitou — re-caminhar território herdado também soma ali,
por construção. Se Alexandre quiser "só o que o indivíduo mesmo não
conhecia" em **toda** a chave, a posição 6 é uma pergunta separada, fora
do H-G7 como auditado.

---

## 2. Opções para a decisão 6 (validação de habilidades)

Regra de avaliação comum a todas (REGRAS §4 + `scoring_table.py:15`):
**tentativa não é competência; só sucessos comprovados e repetidos
contam.** O risco de falso-positivo em cada opção é avaliado contra
essa regra: "generalização excessiva que credita sorte como
competência" = validar (ou premiar na seleção) um par
(contexto, ação) cujos sucessos foram coincidência de situações
diferentes, não a mesma competência repetida.

Nota transversal — **migração de identidade:** `_signature` é um hash
SHA-256 opaco; qualquer mudança no arredondamento, nas entradas ou na
função muda todos os hashes. As 15.339 linhas existentes (e qualquer
banco de experimento em curso) ficam órfãs — inalcançáveis por
`query()` e por `record_outcome()` — a menos que haja migração
explícita (re-hash a partir dos vetores originais, que **não são
armazenados** — só o hash). Na prática, mudar a identidade = recomeçar
a biblioteca de habilidades do zero. Isso não é argumento contra
mudar; é custo a registrar na decisão.

Nota transversal — **segredo:** hoje o banco guarda só o hash opaco +
ação; nenhum vetor de observação é persistido
(`population.py:341-347`: "nenhuma coordenada de mundo pode entrar no
banco"). Opções que exigem **similaridade por distância** (A) precisam
do vetor — ou armazená-lo (nova superfície: o vetor contém raios e
proximidades, dos quais a posição pode ser inferida), ou usar hashes
sensíveis à localidade (LSH), ou buscar por vizinhança sobre uma
representação reduzida. Qualquer uma dessas precisa de revisão de
segredo (REGRAS §1/§4) antes de implementar, e não pode vazar B: o
contexto nunca inclui `goal_vector`, mas raios + proximidade + mapa
herdado, combinados, são informação posicional — a revisão deve cobrir
o que o vetor armazenado permite inferir.

### 2.1 Opção A — Similaridade em vez de igualdade exata (vizinho mais próximo, com limiar de distância)

**O que muda:** `record_outcome` e `query` passam a agrupar contextos
por distância (ex.: euclidiana sobre o vetor arredondado, ou sobre o
vetor bruto) abaixo de um limiar τ, em vez de igualdade exata do hash.
O `context_hash` vira representante de um cluster (ou o hash passa a
ser de um vetor quantizado — ver §2.1.1).

**O que destrava:** a *formação* — habilidades passam a existir em
mundo aberto; e a *sugestão* — `query()` passa a devolver a habilidade
do cluster vizinho, o que destrava também a opção C.

**Sondas desta investigação (300 sucessos, mesma ação, seed 7):**

- Distância entre duas observações do **mesmo** contexto com jitter:
  σ=0,05 → mediana 0,35, p90 0,41, máx. 0,49; σ=0,15 → mediana 1,04,
  p90 1,24, máx. 1,48 (vetor de 24 entradas).
- Distância entre contextos **diferentes** (deslocamento δ em k entradas):
  σ=0,05, δ=0,3 em 4 entradas → mín. 0,48; δ=0,5 em 4 → mín. 0,85.
  σ=0,15, δ=0,3 em 4 → mín. 0,70; δ=0,5 em 4 → mín. 1,21.
- **Conclusão:** com σ=0,05, um limiar τ≈0,45 separaria "mesmo contexto"
  de "contexto deslocado de 0,3 em 4 entradas" — por uma margem mínima
  (máx. mesmo 0,49 vs mín. diferente 0,48: **sobreposição na fronteira**).
  Com σ=0,15, **nenhum limiar separa**: mesmo-contexto chega a 1,48
  enquanto diferente-contexto (δ=0,3×4) desce a 0,70. Ou seja: a
  viabilidade de τ depende inteiramente da magnitude real da variação
  entre ticks — que **não é ruído gaussiano iid**: é movimento do agente
  (posição, orientação e raios mudam sistematicamente). **As sondas com
  jitter não podem fixar τ; τ só pode ser calibrado sobre trajetórias
  reais** (ver §6, testes T-A3). Fixar τ no escuro é escolher o
  falso-positivo às cegas.

**Risco de falso-positivo: ALTO se τ for grande; MÉDIO se τ for
conservador.** Fundir contextos distintos credita como "a mesma
competência" sucessos obtidos em situações diferentes — exatamente o
que a regra "tentativa ≠ competência" proíbe. O risco cresce com τ e
com a dimensão (em 32 dimensões, quase tudo está "longe" — a distância
euclidiana perde discriminação; é a maldição da dimensionalidade
aplicada ao próprio mecanismo). Mitigações possíveis (a decidir):
τ conservador + exigir os 3 sucessos **em observações distintas dentro
do cluster** (não 3× a mesma observação repetida); ou similaridade só
sobre um subconjunto de entradas (vira opção B).

**Custos:** busca por vizinho mais próximo a cada `record_outcome` /
`query` (hoje é lookup O(1) por hash; com N linhas por vida — ~31, mas
o banco coletivo pode acumular milhares — a busca ingênua é O(N) por
tick; precisa de índice — LSH, KD-tree ou cluster incremental);
armazenamento do vetor ou de projeção (ver nota de segredo acima);
novo parâmetro τ (decisão de valor).

#### 2.1.1 Variante A1 — Bins mais grosseiros (arredondar a 0,5 ou a inteiro, em vez de 0,1)

É a forma mais barata de "similaridade": continua hash exato, só com
grade mais grossa — sem vetor armazenado, sem busca por vizinho, sem
τ contínuo.

**Sondas (300 sucessos, mesma ação, seed 7):**

| Variante | σ=0,05 | σ=0,15 |
|---|---|---|
| round(0) (inteiro), 24 entradas | 157 distintas, máx. 7 repetições, **39 validadas** | 299 distintas, máx. 2, **0** |
| bin 0,5, 24 entradas | 75 distintas, máx. 77, **20 validadas** | 298 distintas, máx. 2, **0** |

**Conclusão:** bins grosseiros só ajudam quando o jitter é pequeno
frente ao bin; com σ=0,15 continuam a dar **0**. E o teste de colisão
(deslocamento de +0,25 / +0,4 / +0,6 em 12 entradas, bin 0,5) deu
**0 sobreposições em 100 amostras** — os bins são surpreendentemente
resistentes a deslocamentos moderados, porque o deslocamento move os
valores de forma coerente através das fronteiras. Mas isso é sonda
sintética: em trajetórias reais, o agente atravessa fronteiras de bin
em muitas entradas ao mesmo tempo. **Risco de falso-positivo: MÉDIO.**
Dois contextos que caem no mesmo bin grosseiro são tratados como o
mesmo — a granularidade perdida é exatamente a nuance que distinguia
"perto da parede à esquerda" de "perto da parede à direita" quando os
valores caem no mesmo intervalo. O risco é menor que A com τ grande,
maior que o status quo.

### 2.2 Opção B — Contexto reduzido (só features discretas / subconjunto das entradas)

**O que muda:** a identidade passa a ser um subconjunto das entradas —
ex.: só as **categorias dos raios** (discretas), só presença/ausência
de proximidade, só `self_state` arredondado grosseiramente — ou uma
combinação pequena. Sem limiar contínuo novo.

**O que destrava:** a *formação* (repetição 3× passa a ser plausível) e
a *sugestão* (mesma identidade reduzida em `query()`).

**Sondas (300 sucessos, σ=0,15, round(1)):**

| Subconjunto | Distintas | Máx. | Validadas |
|---|---|---|---|
| Primeiras 4 entradas (`self_state`) | 264–270 | 4–5 | **4–5** |
| Primeiras 8 entradas | 300 | 1 | 0 |
| Primeiras 12 entradas | 300 | 1 | 0 |

**Conclusão:** só um subconjunto **genuinamente pequeno** (4 entradas)
move a agulha; 8 já voltam a 0. E a sonda ingênua de contexto
puramente discreto (8 categorias de raio × 5 valores + 2 bits de
presença) deu **300 distintos em 300** — 5^8 ≈ 390 mil combinações: o
discreto, sozinho, não resolve nada se o conjunto for grande. **O
subconjunto tem de ser pequeno (ordem de 2–5 features) e semanticamente
escolhido** — ex.: "categoria do raio frontal + presença de chave +
bit de teleporte" — e cada feature a menos é uma distinção a menos
entre situações.

**Risco de falso-positivo: ALTO.** É o risco estrutural desta opção:
duas situações diferentes colidem na mesma identidade reduzida por
construção — não por azar, mas por desenho. Ex.: "raio frontal = parede,
proximidade de chave presente" descreve tanto "a 1 célula da chave com
parede à frente" quanto "a 7 células da chave com parede à frente" — a
mesma ação pode ter sucesso por motivos diferentes, e os 3 sucessos
contariam como "a mesma competência". Mitigação possível (a decidir):
exigir que os 3 sucessos tenham também **a mesma consequência
específica** (não só "positiva" — ex.: sempre `cell.new_for_individual`
na mesma direção de movimento), ou combinar B com um limiar de
similaridade nas entradas descartadas (vira A+B).

**Custos:** definir o subconjunto é decisão de desenho (quais features
carregam a "situação"?); a identidade reduzida pode vazar menos (menos
informação posicional no hash) — ponto a favor no segredo; migração de
identidade como em A (hashes antigos órfãos).

### 2.3 Opção C — Contar a habilidade herdada EM USO na avaliação

**O que muda:** `validated_skills_count` / `validated_skill_count`
passam a somar habilidades herdadas **que o filho demonstrou usar** —
com crédito parcial ou total (a decidir). A distinção herdado/próprio
é preservada na proveniência; o que muda é só a seleção.

**O que destrava:** a *seleção* — o que existe (herdado) passa a
contar. **Não destrava a formação**: se nada se forma (H-G5.1), não há
o que contar. E, pelo §1.2, **depende de A ou B** (ou da variante C2)
para que "uso" seja sequer observável.

**Pré-condição — o que conta como "habilidade em uso" observável.**
Hoje **não existe nenhum sinal de uso**: grep por
`suggested_action|skill_used|used_skill|followed_skill` em `src/` dá
**zero ocorrências**. `decide()` (`episode.py:2954+`) chama o cérebro
com a observação (que inclui as 3 entradas do `LearnedSkillSensor`) e
devolve a ação; **nada compara a ação escolhida com a ação sugerida,
nada registra que uma sugestão foi exibida**. Definir "uso" é parte da
decisão, não detalhe de implementação. Três definições possíveis
(neutras, a escolher):

- **C1 — Seguir a sugestão exibida.** No tick em que `query()` devolve
  uma habilidade (confiança ≥ limiar a definir), compara-se a ação do
  cérebro com a ação sugerida (distância ≤ tolerância a definir). "Uso"
  = ação ≈ sugerida. **Exige A/B** (a sugestão quase nunca dispara com
  identidade exata). Observável por tick; barato de registrar.
  Falso-positivo: o cérebro pode produzir ação ≈ sugerida **por
  coincidência** (a ação sugerida é um vetor 2D; o espaço de ações é
  pequeno — dois vetores aleatórios em [-1,1]² caem "perto" com
  probabilidade não desprezível se a tolerância for larga). Mitigação:
  tolerância apertada + exigir consequência positiva no mesmo tick.
- **C2 — Reproduzir o par (contexto, ação) com sucesso, sem passar pelo
  sensor.** O filho, num contexto similar ao da habilidade herdada
  (similaridade = A/B), executa ação ≈ a herdada e obtém consequência
  positiva. "Uso" = sucesso reproduzido, não sugestão seguida. **Não
  depende do sensor disparar** — é a definição mais robusta — mas exige
  a mesma maquinaria de similaridade de A/B, e exige registrar, por
  habilidade herdada, quantas reproduções com sucesso o filho acumulou
  (novo estado por vida; onde vive? no banco individual ou em memória
  — a decidir; se for no banco, a fronteira "herdado não vira
  experiência pessoal" precisa de revisão explícita).
  Falso-positivo: reproduzir por acaso uma ação que teria sucesso de
  qualquer forma (ex.: andar para a frente numa área aberta conta como
  "usar" qualquer habilidade de "andar para a frente"). Mitigação:
  exigir que a ação herdada seja **específica** (distinta do
  comportamento-base do filho sem a habilidade — precisa de controle)
  ou que a reprodução aconteça num contexto em que a ação genérica
  falharia.
- **C3 — Crédito fixo por herança (sem sinal de uso).** Contar cada
  habilidade herdada como competência, com crédito parcial (ex.: 0,5)
  ou total (1,0). **Não recomendada sem C1/C2**: vira prêmio por
  herança parada — exatamente o que a Fase B quis evitar (docstrings
  de `learning_memory.py:164-196` e `:372-399`) e o que a REGRAS §4
  proíbe ("tentativa ≠ competência"; herdar não é provar). Incluída
  aqui por completude, não como equivalente: o risco de falso-positivo
  é **máximo** — um filho que nunca usa a habilidade herdada empata
  com o filho que a usa, e a seleção passa a favorecer linhagens com
  muitas habilidades herdadas independentemente do comportamento.

**Crédito parcial vs. total (a decidir, dentro de C1/C2):** parcial
(ex.: 0,5 por habilidade herdada em uso, ou contar só após N usos com
sucesso) preserva a hierarquia "próprio > herdado" e limita o dano de
um falso-positivo; total (1,0) trata uso comprovado de herdada como
equivalente a competência própria — coerente se "uso com sucesso
repetido" for considerado prova equivalente, mas apaga a distinção que
a Fase D construiu (proveniência preservada, contribuidores =
ancestrais). A escolha interage com a posição 4 da chave: com crédito
total, um filho com 3 herdadas em uso empata com um indivíduo com 3
validadas próprias — a seleção deixaria de distinguir "aprendeu" de
"recebeu e usou".

**Risco de falso-positivo: MÉDIO (C1/C2 com mitigações) a MÁXIMO (C3).**
O risco central não é a contagem em si, é a **definição de uso**: sem
tolerância apertada e sem consequência positiva no mesmo tick, "uso"
vira "o cérebro fez algo parecido com a sugestão num tick qualquer" —
e sorte vira competência na 4ª posição da chave, acima de descobertas.

### 2.4 Opção D — Baixar `VALIDATION_SUCCESSES` 3 → 2

**O que muda:** um número (`learning_memory.py:30`). Validação com 2
sucessos (mantendo `success > failure`).

**Efeito quantificado (esta investigação, bancos reais):** as 103 linhas
com exatamente 2 sucessos validariam: **15 → 118 validadas
(0,098% → 0,77%)**, ~0,23 por vida. É um aumento de ~7,9× — maior do
que a Onda 2 sugeriu ("destrava quase nada"), mas continua abaixo de
1% das linhas: **o gargalo medido é a identidade, não o 3**. Com
identidade exata, chegar a 2 sucessos já é raro (103/15.339 = 0,67%).

**Risco de falso-positivo: MÉDIO-ALTO.** A evidência passa de 3 para 2
repetições — e, com identidade exata, 2 repetições do mesmo contexto
arredondado já são um evento raro, o que limita o dano; mas 2 sucessos
podem ser 2 coincidências (o mesmo contexto exato 2× por acaso de
trajetória — ex.: o agente passa 2× pelo mesmo sítio com a mesma ação
e entra 2× em célula nova para ele, que é a consequência cotidiana
mais comum). A regra "só sucessos comprovados e repetidos contam"
perde uma repetição de margem. Como opção isolada, é a mais simples e
a menos eficaz; como complemento de A/B, reduz a barreira depois de a
identidade passar a repetir — aí o risco deve ser reavaliado (com
identidade afrouxada, 2 sucessos ficam muito mais fáceis de obter por
sorte — combinar D com A/B multiplica os dois riscos).

### 2.5 Opção E — Manter como está

Nada muda. Zero risco de falso-positivo novo; a retenção de estratégia
continua só pelos pesos do cérebro (elite = clone exato; demais =
mutados). O canal (b) — registros contexto-ação — segue morto na
prática (0,098% de validação; 11/510 indivíduos com alguma habilidade
validada); a herança de habilidades continua decorativa para a seleção.
É a opção que aceita explicitamente esse estado — e deve ser registrada
como escolha, não como omissão, porque a auditoria a classificou como
"gargalo central herança→comportamento".

### 2.6 Opção F — Combinar (A ou B) + C (e, eventualmente, D)

A ou B destravam a *formação*; C destrava a *seleção*; juntas destravam
o ciclo completo herança→comportamento→seleção. É a combinação que a
Onda 2 apontou como a que fecha o ciclo — e é também a que **soma os
riscos**: identidade afrouxada (falso-positivo de formação) +
crédito por uso (falso-positivo de seleção). Se F for escolhida, os
testes de §6 (controles de sorte) são obrigatórios, não opcionais — e
a calibragem deve ser feita em conjunto (τ/tolerância de uso/limiar de
sucessos interagem: afrouxar a identidade e baixar o limiar ao mesmo
tempo multiplica a taxa de validação por sorte de forma não-linear).
Uma variante prudente de F: **A/B primeiro, medir a taxa de formação
em re-run curto, e só depois decidir C** — sequenciar em vez de
combinar de uma vez.

### 2.7 Opção G — Validar por classe de situação, não por contexto (registrada como alternativa)

Em vez de afrouxar a identidade do vetor, trocar a identidade por uma
**classe discreta de situação** — ex.: setor do marco mais próximo +
categoria do raio frontal + estado de estagnação — e validar o par
(classe, ação) com 3 sucessos. É parente de B, mas a classe é
**projetada** (não um subconjunto das entradas): descarta a geometria
fina por desenho e mantém só o que o projetista declara relevante.
Pró: repetição 3× torna-se plausível sem limiar contínuo; a classe é
legível (auditável: dá para dizer *qual* situação a habilidade cobre).
Contra: a escolha da classe é decisão de desenho com o mesmo risco de
falso-positivo de B (duas situações diferentes na mesma classe), e a
classe precisa de ser definida sem vazar B (nada de direção/distância
a B — a classe só pode usar o que o indivíduo já conhece
legitimamente). Incluída porque é a única opção que torna a habilidade
**explicável** ("em situação X, faça Y") — as demais tratam a
habilidade como caixa-preta de vetor.

**Tabela-resumo da decisão 6:**

| Opção | Destrava | Falso-positivo | Custo principal |
|---|---|---|---|
| A. Similaridade (τ) | formação + sugestão | alto se τ grande; inseparável a σ=0,15 sem calibragem real | busca por vizinho; vetor/LSH; revisão de segredo; τ |
| A1. Bins grosseiros | formação (só se jitter < bin) | médio | migração de identidade (hashes órfãos) |
| B. Contexto reduzido | formação + sugestão | **alto** (colisão por desenho) | escolher o subconjunto |
| C1/C2. Herdada em uso | seleção | médio (com mitigações) | definir/medir "uso"; depende de A/B |
| C3. Crédito fixo por herança | seleção (aparente) | **máximo** — prêmio por herança parada | viola a regra Fase B |
| D. Limiar 3→2 | quase nada sozinha (15→118) | médio-alto | um número; risco multiplica-se com A/B |
| E. Manter | nada | zero (novo) | canal (b) segue morto |
| F. (A/B)+C | ciclo completo | soma dos riscos | calibragem conjunta; sequenciar |
| G. Classe de situação | formação + explicabilidade | alto (colisão por desenho) | projetar a classe |

---

## 3. Propostas para H-G6 (teleporte) — separadas, com dependências

### 3.1 Opção H-G6.A — Teleporte como aresta do grafo de rotas (independente da decisão 6, exceto o aprendizado)

**O que muda:** `plan_route` / `find_route` (`route_planning.py`)
passam a receber os links validados (`validated_teleporter_links`) e
a tratá-los como arestas: do pad de origem ao pad de destino, com um
**custo declarado** (ex.: 1 tick — a decidir). `_route_candidates`
(`episode.py:1590-1607`) passa a poder propor TELEPORT como alvo
(quando o pad de destino aproxima o agente do alvo vigente — GOAL,
DOOR ou KEY — mais do que andar). O BFS vira busca com arestas de
custo (Dijkstra, ou BFS com peso da aresta) — a decidir; o custo tem
de ser comparável ao custo de andar (1 tick por célula), senão a rota
via teleporte domina sempre ou nunca.

**O que destrava:** o *planejamento* — o cérebro passa a receber "vá
ao pad para atravessar" como proposta legítima; o encadeamento passa
a existir no nível da rota (ir ao pad → atravessar → continuar a rota
do outro lado — o que exige também re-planejar após o salto, que já
acontece a cada tick via `_current_route`, cache por tick).

**Dependência da decisão 6:** **nenhuma, para o planejamento.** A
aresta usa só conhecimento já validado (os links já viajam como marcos
validados, sem segredo — `episode.py:1430-1452`). **O aprendizado
sobre o teleporte (usar bem o salto) depende de A/B** (§1.2): sem
identidade afrouxada, nenhuma habilidade "vá ao pad" se forma nem é
sugerida.

**Riscos e fronteiras:**
- **Segredo:** a aresta não cria vazamento novo — os pads e a ligação
  já são conhecimento validado partilhado (decisão 2026-12-10). Mas a
  rota via teleporte até GOAL só pode existir quando o marco GOAL já
  existe legitimamente (pós-validação de B); antes disso, o teleporte
  só pode ser alvo como ferramenta de exploração, nunca como atalho
  para B — a guarda já existe em `_route_candidates` (só marcos
  legítimos) e deve ser preservada.
- **Atalho "que o mapa não merece":** a rota via teleporte pode propor
  um caminho que o agente não "descobriu" por exploração — mas ele
  descobriu a ligação (2 fontes a validaram). A questão é de custo:
  se a aresta custar 1 tick, o planejador preferirá o teleporte sempre
  que ele encurtar a rota em ≥2 células — incluindo desvios que o
  agente não precisava de fazer. O custo da aresta é decisão de valor
  (e interage com D4/decisão 7: a vida é curta; um atalho barato muda
  o balanço da cadeia).
- **Neste mapa, o ganho é nulo na cadeia ótima** (§1.4: 21 vs 12
  células) — a aresta só ajuda nos desvios de exploração. A validação
  da correção deve medir "usos que encurtaram a rota" e não só "usos".

### 3.2 Opção H-G6.B — Contexto de habilidade que sobrevive ao salto

**O que muda:** a habilidade passa a ser indexada pelo par
pré/pós-teleporte (ou por uma representação que não muda com o salto —
ex.: "estou num pad, a ação é entrar nele" como classe de situação,
opção G) em vez de pelo vetor inteiro de observação.

**Dependência da decisão 6:** **total.** É a opção A/B aplicada ao
salto: sem afrouxar a identidade (ou sem a classe de situação G), o
contexto pós-salto continua irrepetível e nada atravessa o salto.
**Não existe versão independente desta opção.**

### 3.3 Opção H-G6.C — Pontos por uso de teleporte

**Bloqueada pela REGRAS §3.1.** Não há valor oficial para
`teleporter-link` (`scoring_table.py:64-77`); inventar um violaria a
regra 10 da tabela ("Não inventar novos valores") e a §3.1 ("Nenhum
outro valor pode ser inventado"). Exigiria antes uma decisão de tabela
(decisão 7, não 6). E, sem A/B, premiaria o uso sem encadeamento —
premiaria deslocamento acidental (182 usos hoje, 0 aproveitados).
**Não recomendada sem A/B** — e, mesmo com A/B, o que se deveria
premiar é o uso *que encurta a rota* (observável só com a aresta de
H-G6.A), não o uso em si.

### 3.4 Opção H-G6.D — Manter como está

Zero risco. O teleporte segue como ruído de deslocamento: 182 usos
por experimento sem nenhum efeito no planejamento, na aprendizagem ou
na seleção — e as 2 chegadas em B que teleportaram continuam a ser
acidentes que atrasaram a cadeia em vez de a encurtarem.

---

## 4. Propostas para H-G7 (fitness premia re-caminhar)

### 4.1 Opção H-G7.A — Contar só globalmente novas (`discovery.new`)

**O que muda:** `individual_discovery_count` (`evaluation.py:33-44`)
conta só eventos `discovery.new` (identidade cuja primeira descoberta
global foi deste indivíduo — na prática, as 42 do experimento).

**Efeito quantificado:** o termo de descoberta (posição 5) passa de
média 14,1 para média **0,08** por indivíduo; 492/510 indivíduos somam
**0**. Alinha o fitness com a REGRAS §3.2 (conhecida = 0 pontos de
descoberta — aqui, 0 no fitness). **Contra:** em mapas quase cobertos
(133/144) quase todos somam 0 — o desempate some, e a posição 5 deixa
de distinguir indivíduos; o filho que usa bem o mapa herdado perde o
único crédito que tinha por "usar" o conhecimento. E a posição 6
(células distintas) continua a premiar re-caminhar (§1.5) — a opção A
só fecha a posição 5.

### 4.2 Opção H-G7.B — Contar só novas PARA O INDIVÍDUO

**O que muda:** conta a identidade se a célula era desconhecida para o
indivíduo **no nascimento** — re-caminhar o herdado soma 0; explorar o
que ele ainda não pisou soma (mesmo que a população já conheça).

**Efeito:** distingue "usar herança" de "explorar"; mantém gradiente
em mapa coberto (o indivíduo pode sempre pisar onde ainda não pisou).
**Custo:** exige registrar o que o indivíduo sabia ao nascer —
**snapshot de nascimento, que não existe hoje** (novo bookkeeping por
vida: o conjunto de células conhecidas ao nascer, ou o `map_origin_*`
já registado em `results-individuals.jsonl` — `map_origin_memory` /
`map_origin_chat` / `map_origin_own` — promovido a sinal de avaliação).
A identidade `known` hoje não carrega "era herdada?" — precisa de
marcação na origem (o evento teria de saber se a célula estava no mapa
de nascimento).

### 4.3 Opção H-G7.C — Descontar herdadas no nascimento

Equivalente prático de B com bookkeeping menor: subtrair o número de
células conhecidas ao nascer da contagem (um número, não um conjunto).
Mesmo pró de B; mesma necessidade de marcação na origem (a subtração é
por identidade de descoberta, e a identidade `known` não carrega "era
herdada?").

### 4.4 Opção H-G7.D — Manter como está

Zero risco. "Usar o mapa herdado" continua a ser atividade creditada —
coerente com o docstring atual de `evaluation.py:96-136`, mas
incoerente com a D9 (o que conta para o fitness não conta para a
pressão — §1.5). A pressão de seleção por exploração real segue
diluída: re-caminhar ~14 células herdadas (média) supera descobrir 5
novas — e, no limite, um indivíduo com 0 novas e 37 visitadas (máx.
observado) empata no termo de descoberta com um indivíduo que
descobriu 37 células novas (que não existe no experimento — o máx. de
novas por indivíduo é 8).

**Dependência da decisão 6:** **nenhuma, em nenhuma das quatro.**
H-G7 é uma decisão sobre o termo de descoberta da chave — independente
de como as habilidades se formam ou contam. **Interação com a decisão
7 (D9): forte** — H-G7.A/B/C mudam o que o fitness premia; D9 muda o
que a pressão pune; o mesmo comportamento está nos dois lados. As duas
decisões devem ser tomadas com conhecimento uma da outra (a Onda 2
sugeriu a ordem 7 antes de 6; H-G7 pode ir com qualquer uma, mas não
isolada da D9).

---

## 5. O que é implementável sem decisão (se houver algo)

Resposta honesta: **quase nada comportamental.** Tudo o que muda
formação, sugestão, seleção, rota ou fitness é decisão de desenho
(6 ou 7) ou de tabela. O que pode ser feito sem decisão:

1. **Medição e instrumentação (sem efeito na seleção):** estender os
   testes de medição (`tests/test_medicao_fase3_onda2.py`) com as
   sondas desta investigação (base de 32 entradas; limiar de
   similaridade sobre trajetórias reais; contadores de "sugestão
   disparada" e de "ação ≈ sugerida" como **diagnóstico apenas**, sem
   alimentar a chave). Instrumentação não muda comportamento — mas a
   **definição** de "uso" usada na instrumentação deve ser a mesma que
   a decisão 6 vier a adotar, senão mede-se outra coisa.
2. **Correção de registro:** o diagnóstico da Onda 2 diz "24 entradas"
   — correto para o experimento, desatualizado para o HEAD atual (32).
   Registar a drift (neste documento, §0) não precisa de decisão; a
   atualização do documento da Onda 2 é editorial.
3. **H-G6.A parcial — nada.** A aresta de teleporte precisa do custo
   declarado (decisão de valor); não há versão "só medir" que não seja
   o que já existe (`teleport_metrics`: usos, usos para região
   desconhecida, dano até 10 ticks após — `episode.py:2845-2848`).
4. **H-G7 — nada.** Qualquer mudança no contador é a decisão.

---

## 6. Testes necessários para validar a futura correção

Os testes de medição existentes (`tests/test_medicao_fase3_onda2.py`,
10 testes) devem ser **atualizados** quando uma decisão for
implementada — o próprio arquivo o exige ("DEVEM ser atualizados para
afirmar o comportamento novo"). Lista por opção (nenhum destes testes
existe hoje; são requisitos, não entregas desta investigação):

**Gerais (qualquer opção):**
- **T-0 — Linha de base da suíte:** a suíte completa no HEAD final da
  Onda 2 é 3.123 passed, **20 failed + 3 errors pré-existentes**
  (grupos A+B+C, provados idênticos no base `2b02e205` —
  `RELATORIO-ONDA2-FINAL-2026-12-11.md` §7). A correção não pode
  aumentar essa lista nem mascará-la; os 20+3 continuam a ser
  pré-existentes até decisão própria.
- **T-1 — Medição a 32 entradas:** repetir as sondas H-G5 com a base
  atual (32 entradas, `default_agent_sensors` pós-D5.4) — o teste
  `_base_observation()` de 24 entradas documenta o mundo antigo.

**Opção A (similaridade):**
- **T-A1 — Formação com jitter:** 300 sucessos com jitter σ=0,05 e
  σ=0,15 validam >0 com o τ escolhido (e 0 com τ=0 — controle de que o
  mecanismo de similaridade é o responsável).
- **T-A2 — Controle de sorte (falso-positivo):** contextos
  genuinamente diferentes (deslocamento δ em k entradas, várias
  magnitudes) com a mesma ação e consequência positiva **não** validam
  — o teste que prova que τ não funde sorte com competência. Deve
  cobrir δ pequeno (0,3 em 4 entradas — a fronteira medida em §2.1).
- **T-A3 — Calibragem sobre trajetórias reais:** τ não pode ser fixado
  por sondas de jitter — medir a distribuição de distâncias entre
  observações consecutivas e entre observações de situações distintas
  em episódios reais (12×12, seed 7) e mostrar separação (ou a sua
  ausência) antes de fixar τ.
- **T-A4 — Custo:** `record_outcome` + `query` com N linhas não
  degradam o tick além do orçamento (a busca por vizinho é O(N) sem
  índice — medir).
- **T-A5 — Segredo:** o que for armazenado para a similaridade (vetor,
  projeção, LSH) não permite reconstruir B nem a posição do agente —
  teste negativo com o mapa 12×12 (o padrão do produtor honesto
  continua idêntico entre as 4 posições de B, como em
  `test_musa_mediated_temporal_channel.py`).

**Opção B / G (contexto reduzido / classe):**
- **T-B1 — Formação:** 300 sucessos validam >0 com o subconjunto /
  classe escolhido.
- **T-B2 — Controle de colisão:** duas situações diferentes que
  colidem na identidade reduzida, com a mesma ação, **não** validam
  como a mesma competência — ou, se validarem por desenho, o teste
  documenta explicitamente quais situações foram declaradas
  equivalentes (a decisão fica registada no teste).
- **T-B3 — Sensibilidade:** remover uma feature do subconjunto muda a
  taxa de formação de forma medida (prova que o subconjunto escolhido
  é o responsável, não outro fator).

**Opção C (herdada em uso):**
- **T-C1 — Uso observável:** filho com habilidade herdada, num
  contexto em que a sugestão dispara, executa ação ≈ sugerida com
  consequência positiva → contador de uso incrementa; filho que não
  segue a sugestão → contador fica em 0.
- **T-C2 — Uso por acaso não conta:** filho sem habilidade herdada (ou
  com sugestão ausente) que executa a mesma ação por acaso não ganha
  crédito — o controle que separa "uso" de "coincidência".
- **T-C3 — Herança parada não conta:** filho que herda e nunca usa →
  `validated_skills_count == 0` (o teste que a Onda 2 já tem, mantido
  como guarda contra a opção C3).
- **T-C4 — Seleção:** dois indivíduos idênticos exceto o uso da
  herdada ordenam-se na chave `reevaluable_fitness_key` na ordem
  esperada (usuário acima de não-usuário, tudo o resto igual).

**Opção D (limiar 3→2):**
- **T-D1:** as 103 linhas com 2 sucessos validam; e o controle T-A2 /
  T-B2 passa com o limiar 2 (a evidência mais fraca não abre a porta
  à sorte).

**H-G6.A (aresta de teleporte):**
- **T-6A1 — Rota propõe o pad:** com link validado e rota que encurta
  (mapa de teste onde o teleporte encurta — não o 12×12, onde não
  encurta, §1.4), `_route_candidates` inclui TELEPORT e `plan_route`
  devolve rota via pad.
- **T-6A2 — Sem vazamento de B:** sem marco GOAL validado, nenhuma rota
  via teleporte aponta para B; com GOAL validado, a rota via teleporte
  é permitida (o mesmo guarda de `_route_candidates`).
- **T-6A3 — Custo:** a rota via teleporte só é escolhida quando o
  custo declarado a torna mais barata que andar (teste com custos
  nos dois lados da fronteira).
- **T-6A4 — Métrica de utilidade:** "usos que encurtaram a rota" >
  0 num re-run — o teleporte deixa de ser acidente (mede-se o
  aproveitamento, não só o uso).

**H-G7 (qualquer opção):**
- **T-7A1 — Contagem:** 1 `new` + 5 `known` → contagem conforme a
  opção (6 hoje; 1 sob A; 1+novas-para-o-indivíduo sob B).
- **T-7A2 — Re-caminhar puro soma 0 (sob A/B/C):** indivíduo que só
  re-caminha território herdado (snapshot de nascimento) soma 0 na
  posição 5.
- **T-7A3 — Regressão de seleção:** a ordenação da população num
  cenário com 0 descobertas novas não colapsa para um único critério
  espúrio (o desempate continua a distinguir indivíduos).
- **T-7A4 — Coerência H-G7/D9:** o mesmo comportamento (atravessar
  conhecido com destino) tem o mesmo sinal nos dois relógios, ou a
  divergência fica documentada como decisão explícita.

**Re-run (após implementação, com ok separado de Alexandre):** nenhuma
destas opções se valida só em testes unitários — a taxa de formação de
habilidades (hoje 0,098%), a taxa de uso de herdadas e o termo de
descoberta do fitness só se medem num experimento. O re-run é objeto
de decisão própria (como o re-run flags-ligadas, parado na geração 16
pelo achado da coorte — que continua a bloquear o modo temporal por
gerações com pop ≥ 2 e não é objeto desta decisão).

---

## 7. Dependências entre decisões (resumo)

| De | Para | Relação |
|---|---|---|
| Decisão 6, opção A/B (identidade) | Decisão 6, opção C (herdada em uso) | **C depende de A/B** (ou de C2): sem identidade afrouxada, "uso" nunca é observável (§1.2) |
| Decisão 6, opção A/B | H-G6.B (encadeamento do salto) | **dependência total** |
| Decisão 6, opção A/B | H-G6.A (aresta de rota) | independente para o planejamento; dependente para o aprendizado do uso |
| Decisão 7 (tabela, +N por teleporte) | H-G6.C (pontos) | **bloqueada**: exige valor oficial na tabela (§3.3) |
| Decisão 7 (D9, pressão) | H-G7 (fitness) | **interação forte**: mesmo comportamento, dois relógios (§1.5) |
| Decisão 1/2 (coorte temporal) | Qualquer re-run de validação | o modo temporal por gerações com pop ≥ 2 não avança (achado Onda 2) — a validação empírica das opções depende de resolver ou contornar isso |

**Ordem sugerida (não decidida):** a Onda 2 sugeriu 7 antes de 6 — os
valores determinam se a cadeia é sequer possível. Esta investigação
acrescenta: **dentro da 6, A/B antes de C** — decidir C sem A/B é
decidir um contador que ficará em zero.

---

## 8. Arquivos e linhas de referência (HEAD `ba314e41`)

| Assunto | Arquivo:linhas |
|---|---|
| Formação/validação | `src/neural_link_game/memory/learning_memory.py:30, 83-90, 100-164` |
| `validated_skill_count` (só banco) | `src/neural_link_game/memory/learning_memory.py:164-196` |
| `query` (identidade exata) | `src/neural_link_game/memory/learning_memory.py:211-215` |
| `inherit_validated_skills` / `validated_skills` | `src/neural_link_game/memory/learning_memory.py:325-399` |
| `LearnedSkillSensor` (3 entradas) | `src/neural_link_game/domain/sensors.py:131-157` |
| Base 32 entradas (pós-D5.4) | `src/neural_link_game/domain/sensors.py:792-813` |
| `record_outcome` (chamador) | `src/neural_link_game/engine/episode.py:2571` |
| `decide()` (sem sinal de uso) | `src/neural_link_game/engine/episode.py:2954+` |
| Seleção / chave (pos. 4 e 5) | `src/neural_link_game/evolution/evaluation.py:33-44, 78-136` |
| Rota / prioridade / BFS | `src/neural_link_game/engine/route_planning.py:57-64, 87, 119-196` |
| `_route_candidates` | `src/neural_link_game/engine/episode.py:1590-1607` |
| Teleporte: registro + link | `src/neural_link_game/engine/episode.py:2171-2240, 2543-2547` |
| Links validados | `src/neural_link_game/memory/collective_memory.py:1257-1300` |
| Tabela oficial (sem teleporte) | `src/neural_link_game/domain/scoring_table.py:64-77` |
| Dados do experimento | `~/workspace/experimento-12x12-fase2-2026-12-10/` (só lido) |
| Sondas desta investigação | `/tmp/probe_hg5.py`, `/tmp/probe_hg5b.py`, `/tmp/probe_hg5c.py` (descartáveis) |
| Testes de medição (Onda 2) | `tests/test_medicao_fase3_onda2.py` |

---

*Documento de investigação e proposta — neutro, sem escolha. Nada foi
implementado; nenhum código, teste ou regra foi alterado; nenhum commit
foi feito. O próximo passo é a escolha de Alexandre (decisão 6, e as
interações com a decisão 7 registadas em §7).*
