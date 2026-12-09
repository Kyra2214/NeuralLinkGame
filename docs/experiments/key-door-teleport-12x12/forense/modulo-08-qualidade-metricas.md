# Módulo 08 — Qualidade dos resultados e métricas

**Frente 8 da investigação forense do experimento 12×12.**
**Data da auditoria:** 2026-12-09 · **Branch:** `experiment/key-door-teleport-12x12-2026-12-09`
**Commit auditado:** `e9843de99db7763c4feeec1f1762498379de50a2` (conteúdo confirmado por
sha256 dos arquivos no worktree local `~/workspace/nlg-experimento-12x12`, que está com
HEAD em `04fd932d` — main — mas contém os arquivos do experimento como untracked,
byte-idênticos ao commit `e9843de9`; as cópias em
`~/workspace/experimento-chave-teleporte-12x12/` também são byte-idênticas).
**Natureza:** somente investigação e documentação. Nenhum código, resultado ou dado foi alterado.

## 1. Objetivo

Auditar a própria medição do experimento: verificar se os números de
`docs/experiments/key-door-teleport-12x12/results.json` correspondem aos registros
individuais de `results-individuals.jsonl` (630 linhas, gerações 0–20); procurar
contagens duplicadas, eventos ausentes, erros de agregação por geração e métricas que
confundem eventos diferentes ou dão impressão incorreta de aprendizagem. Investigação
obrigatória: a vitória da geração 0 sem visitar a célula (11,11) de B — semântica de
`ObjectiveKind.REACH` versus cobertura.

## 2. Arquivos examinados

| Arquivo | Papel |
|---|---|
| `scripts/run_key_door_teleport_12x12.py` (575 linhas) | Runner: como cada métrica é computada e agregada |
| `docs/experiments/key-door-teleport-12x12/results.json` | Agregados por geração (21) + totais |
| `docs/experiments/key-door-teleport-12x12/results-individuals.jsonl` | 630 registros individuais |
| `docs/experiments/key-door-teleport-12x12/map.json` | Grade + ASCII + validação (conferido: chaves `grid`, `ascii`, `validation`) |
| `src/neural_link_game/examples/key_door_teleport_12x12.py` | Cenário: células, porta, chave, `DOOR_APPROACH_CELLS`, `world_to_grid_cell` |
| `src/neural_link_game/engine/objectives.py` | Semântica de REACH (`_evaluate_objective`, `_within_target`) |
| `src/neural_link_game/engine/phase_loader.py` | Componentes da entidade `goal` (raio 0,45) |
| `src/neural_link_game/service/grid_phase.py:613-614` | Entidade `goal` com `properties={"radius": 0.45}` |
| `src/neural_link_game/domain/individual.py:41-49` | Raio do agente: visual 0,5 / colisor 0,5 |
| `src/neural_link_game/engine/scenario.py` | `InventoryCondition` (regra da porta), `ScenarioSystem.update` |
| `src/neural_link_game/engine/scenario_rules.py:37` | `has_item` → `InventoryCondition` |
| `src/neural_link_game/engine/spatial_grid.py` | Grade fina de exploração (mini-células 10×10) |
| `src/neural_link_game/engine/episode.py:971, 2567-2740` | Emissão de `discovery.new` / `discovery.known` por mini-célula |
| `src/neural_link_game/evolution/coordinator.py:207-260, 454` | `apply_pending_discovery_rewards` (recompensas tardias) |
| `src/neural_link_game/evolution/reporting.py:44-48` | Origem de best/worst/mean/completion/survival (`GenerationReport`) |
| `src/neural_link_game/evolution/lifecycle.py:32-53` | `IndividualLifePolicy`: piso de score −30, teto de 550 passos |
| `docs/experiments/key-door-teleport-12x12/RELATORIO-FINAL.md` e `README.md` | Afirmações do relatório confrontadas com os dados |

Scripts de auditoria (somente leitura, em `/tmp`, preservados nesta sessão):
`/tmp/auditoria_frente8.py` e `/tmp/auditoria_frente8b.py`.

## 3. Fluxo real encontrado

1. O runner roda gerações discretas via `EvolutionCoordinator` (seed 7, `gen_seed = seed +
   population.generation`), população 30, `max_steps = 550`.
2. A cada tick, amostra por indivíduo: posição do agente, distância a cada inimigo,
   `DoorState.is_open`, `key.enabled`. Disso saem `key_tick`, `door_open_tick` e os
   encontros com inimigos.
3. Ao fim da geração, indivíduos mortos por armadilha recebem 1 passo extra do próprio
   motor (o episódio só processa a morte no passo seguinte) — `death_processing_steps`.
4. `complete_generation` aplica as recompensas tardias de descobertas validadas
   (`apply_pending_discovery_rewards`) ao `ScoreTracker` **e** ao score; só depois o
   runner extrai os registros individuais (`_extract_individual`) e grava o JSONL.
5. `_summarize_generation` agrega o JSONL **mais** cinco campos vindos do
   `GenerationReport` (`best_score`, `worst_score`, `mean_score`, `completion_rate`,
   `survival_rate`) — ou seja, esses cinco campos têm fonte distinta dos demais e só
   podem ser conferidos por reconciliação, não por recomputação direta da mesma fonte.
6. `results.json` é regravado a cada geração; `totals` é a soma dos agregados por geração.

## 4. Evidências no código (com arquivo:linha)

- **Cobertura** — `scripts/run_key_door_teleport_12x12.py:117-126`: células 12×12 de
  `_cells_with_ticks` (tick 0 = spawn + 1 posição por tick da trajetória); união por
  geração em `_summarize_generation`. A célula de spawn (0,0) conta como visitada.
- **Preso (stuck)** — `run_key_door_teleport_12x12.py:97,127-140,149`: maior trecho
  consecutivo na mesma célula 12×12; `stuck = run_len >= 50`; `stuck_recovered` =
  o trecho terminou antes do fim do episódio (`run_end < last_tick`).
- **Teleporte** — `run_key_door_teleport_12x12.py:150-159`: salto de ≥ 2 células 12×12
  (Chebyshev) entre dois ticks consecutivos da trajetória.
- **Encontros** — `run_key_door_teleport_12x12.py:98-99,160-177`: encontro = entrar no
  raio de detecção (5,0); `fled` = saiu do raio; `trapped_or_pursued` = duração ≥ 100
  ticks **ou** encontro ainda aberto no fim com ≥ 50 ticks. `deaths_by_enemy` é
  constante `0` (`run_key_door_teleport_12x12.py:231`, por desenho do motor).
- **Chave/porta** — `run_key_door_teleport_12x12.py:178-186`: `reached_door_with_key` =
  primeira célula de `DOOR_APPROACH_CELLS` = `{(9,11), (10,10)}` num tick ≥ `key_tick`;
  `door_open_tick` = primeiro tick com `DoorState.is_open` verdadeiro na amostragem.
- **Descobertas** — `run_key_door_teleport_12x12.py:190-206`: conta eventos
  `discovery.new` do `ScoreTracker`; `validated` = `globally_validated` **ou**
  `late_validation`. Extração depois de `complete_generation` (linhas 493-498).
- **REACH** — `src/neural_link_game/engine/objectives.py:239-243`: REACH completa
  quando `_within_target` é verdadeiro. `_within_target` (linhas 372-393): para o
  alvo `goal`, usa o `CircularZone` (raio 0,45, `phase_loader.py:244-247`, vindo de
  `grid_phase.py:613-614`) e exige
  `dist(centro_agente, centro_goal) <= 0,45 + raio_agente`. Raio do agente = 0,5
  (`domain/individual.py:41-49`). **Limiar de vitória: distância ≤ 0,95 do centro de B.**
  Centro de B no mundo: (11,5; 0,5). Não há exigência de entrar na célula (11,11).
- **Porta abre sem proximidade** — `engine/scenario.py:243-254`: `InventoryCondition`
  verifica **apenas** se o inventário do agente contém o item; nenhuma distância à
  porta. `engine/scenario.py:421-440`: `ScenarioSystem.update` avalia as regras de
  **todas** as entidades habilitadas a cada tick. `engine/scenario_rules.py:37`:
  `has_item` → `InventoryCondition`. Consequência: a porta abre no tick seguinte à
  coleta, onde quer que o agente esteja.
- **Descobertas são mini-células** — `engine/spatial_grid.py:7-15`:
  `MINI_GRID_SUBDIVISIONS = 10`; `world_to_cell` devolve coordenadas da grade fina
  (120×120 mini-células no mapa 12×12). `engine/episode.py:971`: cada entrada numa
  mini-célula nova emite `report_discovery(f"spatial-cell:{x}:{y}")`. Uma "descoberta"
  é 1/100 de uma casinha 12×12, não uma casinha.
- **Score inclui recompensas tardias** — `evolution/coordinator.py:207-260`:
  `apply_pending_discovery_rewards` soma `amount` ao `history_item["score"]` e ao
  `ScoreTracker` via `apply_late_discovery_reward`; chamado por `complete_generation`
  (linha 454), **antes** da extração dos registros individuais. O `score` do JSONL
  não é o score no instante em que o episódio terminou.
- **Piso de score** — `evolution/lifecycle.py:50`: episódio termina quando
  `life_score <= -30` (`SCORE_FLOOR`); teto de passos 550 (`lifecycle.py:52-53`).
- **best/mean/completion/survival** — `evolution/reporting.py:44-48`: vêm de
  `PopulationEvaluation` / `ScoreTracker.metrics` (`completed`, `deaths == 0`), não
  do JSONL.

## 5. Evidências nos resultados (números reais recomputados)

Auditoria executada por script sobre o JSONL (630 linhas, gerações 0–20, 30 indivíduos
cada, `member_id` e `brain_id` únicos por geração e no total, nenhuma linha duplicada,
nenhum campo nulo inesperado). Recomputados por geração: cobertura e cobertura
acumulada, descobertas (new/validated/known/late), teleportes, presos e recuperados,
encontros/fugas/presos-perseguidos/ticks-em-alcance, chaves, chegadas à porta, portas
abertas, chegadas em B, melhor/pior/média de score, `completion_rate`, `survival_rate`,
`mean_final_tick`, `status_reasons`, e totais. Verificação de consistência interna por
indivíduo: `visited_cells` vs tamanho da lista, flag `stuck` vs `stuck_max_run_ticks >= 50`,
`teleports` vs tamanho da lista, flags vs ticks (`key`, `door`, `reached_b`),
ordenação `key_tick <= reached_door_tick`, `death_tick <= final_tick`, saltos de
teleporte ≥ 2 células.

### 5.1 Tabela de divergências entre results.json e JSONL

| Campo verificado | Gerações checadas | Divergências |
|---|---|---|
| `coverage_cells`, `coverage_pct`, `cumulative_coverage_cells`, `cumulative_coverage_pct` | 21 | **0** |
| `discoveries_new`, `discoveries_new_validated`, `discoveries_known` | 21 | **0** |
| `teleport_uses`, `teleport_individuals` | 21 | **0** |
| `stuck_individuals`, `stuck_recovered` | 21 | **0** |
| `enemy_encounters`, `enemy_individuals`, `enemy_encounters_fled`, `enemy_trapped_or_pursued_individuals`, `enemy_ticks_in_range` | 21 | **0** |
| `keys_collected`, `reached_door_with_key`, `doors_opened`, `reached_b` | 21 | **0** |
| `best_score`, `worst_score`, `mean_score` (reconciliação com o `GenerationReport`) | 21 | **0** |
| `completion_rate`, `survival_rate` (reconciliação) | 21 | **0** |
| `mean_final_tick`, `status_reasons`, `deaths`, `collisions`, `population_size` | 21 | **0** |
| Totais (`discoveries_new`, `discoveries_new_validated`, `teleport_uses`, `keys_collected`, `doors_opened`, `reached_b`, cobertura acumulada, `first_b_generation`) | — | **0** |
| Consistência interna por indivíduo (flags vs ticks, listas vs contagens, ordenação de eventos) | 630 | **0** |
| **Total** | | **0 divergências** |

### 5.2 Totais recomputados (conferem com `results.json` e com o RELATORIO-FINAL)

- Cobertura acumulada: **127/144 (88,19%)**; 17 células nunca visitadas, incluindo
  (11,11), (11,10) — parede — e (10,0), (10,1), (11,0), (11,1), (2,3), (3,0), (3,1),
  (3,3), (4,7), (7,1), (7,2), (8,7), (9,0), (9,1), (9,7). Nenhuma parede foi visitada
  (conferido: (3,0) e (11,10) com 0 visitas).
- Descobertas: **1.071 `discovery.new`, 1.071 validadas, 1.071 com `late_validation`**;
  `discoveries_known`: **87.261**. Indivíduos com ≥ 1 descoberta nova: 125 de 630.
- Teleportes: **166 usos, 140 indivíduos** (máx. 3 por indivíduo; 490 com 0, 117 com 1,
  20 com 2, 3 com 3). Todos os 166 destinos são exatamente os pads (122 para (9,4),
  44 para (3,8)) e todas as 166 origens são vizinhas (Chebyshev ≤ 1) do pad de partida.
  Nenhum teleporte para dentro do cômodo de B. Nenhum tick de teleporte > `final_tick`.
- Presos: **319 (50,6%), 125 recuperados (39,2%)**. Média do maior trecho parado entre
  os presos: **119,1 ticks** (confere com o relatório).
- Chave/porta/B: **5 chaves** (ticks 105, 119, 125, 146, 208; gerações 0, 3, 8, 9, 15),
  **1 chegada à porta com a chave**, **5 portas abertas**, **1 chegada em B**.
- Mortes: **65 por armadilha** (10,3%), tick médio da morte **159,6**; `death_tick` vs
  `final_tick`: gap **exatamente 1 em todos os 65**; `death_processing_steps = 1` em
  todos os 65, 0 nos demais. Mortes por inimigo: 0 (constante).
- Inimigos: **833 encontros, 378 fugas**, 479 indivíduos `trapped_or_pursued` (76%),
  570 indivíduos com ≥ 1 encontro (90,5%), 89.081 ticks em alcance (média 141,4 por
  indivíduo), `enemy_min_distance` mínimo 0,775, nenhum nulo.
- Fim de episódio: `score_floor` 564 (89,5%), `objective_or_agent_failure` 65 (mortes),
  `objectives_completed` 1. `final_tick`: mín. 10, máx. 527, média 222,0; **nenhum
  episódio chegou a 550** (só 1 ≥ 500). Colisões totais: 99.713.
- Média de células visitadas por indivíduo: **11,81** (confere com o relatório).

### 5.3 O vencedor da geração 0 e o veredicto REACH vs cobertura

Vencedor: `population-7-individual-001`, geração 0, score 38, `final_tick` 185,
`key_tick` 105, `door_open_tick` 106, `reached_door_tick` 174, status `success`,
`reason` `objectives_completed`, 22 células visitadas (inclui (10,10) e (10,11)),
29 descobertas, 0 teleportes, não preso. **A célula (11,11) não está na lista de
visitadas — e nenhum dos 630 indivíduos a visitou.**

Veredicto (ver §6 para a classificação formal): **a vitória sem visitar (11,11) é
consequência direta e esperada da semântica de REACH, não um erro de medição.**
O motor declara vitória quando a distância centro–centro ao goal é ≤ 0,95
(0,45 da zona + 0,5 do colisor do agente). O agente pode satisfazer isso parado na
célula da porta (10,11) ou na célula (10,10), sem pisar em (11,11). A distância final
do vencedor ao centro de B não está registrada no JSONL (não há posições salvas);
pelo código e pelas células visitadas, ela estava necessariamente no intervalo
**[0,5; 0,95]** — compatível com o "~0,9" citado no relatório, mas esse valor exato
**não é verificável** com os dados salvos. Colisão conceitual confirmada: **cobertura
é uma medida mais exigente que vitória para a célula de B** — vencer não exige
cobrir (11,11); cobrir (11,11) exigiria entrar fisicamente na célula. Logo,
"88% de cobertura" e "1 vitória" não são comparáveis como se medissem a mesma
progressão: a cobertura acumulada nunca poderá incluir (11,11) por vitória por
proximidade, só por entrada física.

### 5.4 Divergências semânticas encontradas (não são erros de soma — são de significado)

| # | Achado | Evidência |
|---|---|---|
| S1 | "Portas abertas = 5" não significa chegada à porta. A porta abre no tick seguinte à coleta, à distância. | `door_open_tick − key_tick = 1` nos 5 casos; `InventoryCondition` sem proximidade (§4). Só 1 dos 5 chegou à porta. O RELATORIO-FINAL já declara isso (§5.6 e §7.3) — a auditoria confirma a declaração. |
| S2 | "Descobertas = 1.071" são entradas em **mini-células** (grade 120×120), não em casinhas 12×12. A frase do relatório "entrar numa casinha nova" é imprecisa em granularidade. | `spatial_grid.py:7-15`; `episode.py:971`. Há 14.400 mini-células; média de 97,5 mini-células visitadas por indivíduo. |
| S3 | `discoveries_new_validated` **não acrescenta informação**: vale 1.071 = 1.071, e todas as 1.071 têm `late_validation`. A validação é trivialmente satisfeita ao fim da geração. | JSONL: `new == validated == late` em todos os 630 registros. |
| S4 | O **score mistura desempenho do episódio com bônus tardios** de descoberta (+2 por descoberta validada, aplicados após o episódio). O melhor score da geração 0 (142) é de um indivíduo que **falhou** (`population-7-individual-010`, 106 descobertas, 12 células, status `failure`); o vencedor fez 38 (3º da geração 0). "Melhor score" não mede progresso na missão. | Recomputado do JSONL; `coordinator.py:207-260`. |
| S5 | **O score registrado contradiz o motivo de fim em 79 casos**: 16 indivíduos com `reason == score_floor` têm score final > 0 e 79 têm score > −30 (o piso é ≤ −30). Explicação: as recompensas tardias são somadas depois do término. O `score` do JSONL não é o score no instante do término. | JSONL; `coordinator.py:207-260`. |
| S6 | A queda do melhor score ao longo das gerações (142 → −20…44) é **saturação de novidade coletiva**, não necessariamente piora dos cérebros: descobertas novas caem de 302 (gen 0) para 1 (gens 12 e 17) porque a memória coletiva já conhece as mini-células. Ler "melhor score" como "aprendizagem" induz a erro nos dois sentidos. | JSONL por geração; `episode.py` + memória coletiva. |
| S7 | "Presos = 319 (51%)" é **dependente do limiar de 50 ticks**: limiar 30 → 411; 40 → 351; 45 → 338; 55 → 297; 60 → 275; 100 → 177. Há 41 indivíduos com maior trecho entre 45 e 54 ticks, ou seja, ±5 ticks no limiar movem ~±20 indivíduos. | Recomputado de `stuck_max_run_ticks` no JSONL. |
| S8 | "Preso/perseguido por inimigo = 479 (76%)" **confunde dois casos**: encontro ≥ 100 ticks (mesmo que tenha terminado em fuga) **ou** encontro aberto no fim com ≥ 50 ticks. O JSONL não guarda os encontros individuais, então não dá para separar quantos estavam de fato presos no fim e quantos fugiram após 100+ ticks. A frase do relatório "ficou sendo perseguido até o fim da tentativa" é imprecisa para o subconjunto ≥ 100 ticks que fugiu. | `run_key_door_teleport_12x12.py:160-177`; JSONL sem lista de encontros. |
| S9 | **A "vida" de 550 ticks nunca foi o fator limitante**: nenhum episódio chegou a 550; 89,5% terminaram pelo piso de score. O parâmetro "vida = 550" descreve um teto que não amarrou nenhuma das 630 tentativas. | `final_tick` máx. 527; reasons no JSONL. |
| S10 | Scores abaixo de −30 em indivíduos `score_floor` (mín. −70; 144 abaixo de −30, 341 exatamente −30): o piso é verificado por passo e um único tick pode subtrair vários pontos. Mecanismo plausível, não confirmado ponto a ponto (não foram auditados os valores de cada penalidade). | JSONL; `lifecycle.py:50`. |
| S11 | Cobertura conta a célula de spawn e pode incluir o passo extra de processamento de morte (1 tick). Efeito desprezível (≤ 1 célula por indivíduo morto), mas a métrica não é puramente "trajetória do episódio vivo". | `run_key_door_teleport_12x12.py:117-126, 468-486`. |
| S12 | Teleporte: heurística do salto ≥ 2 células validada nos dados (166/166 batem com os pads), mas é uma inferência a partir da trajetória, não um evento do motor — um empurrão forte de inimigo que saltasse 2 células seria contado como teleporte. Não ocorreu nestes dados; o risco é teórico. | `run_key_door_teleport_12x12.py:150-159`. |

## 6. Causa-raiz confirmada ou hipótese ainda não confirmada

Classificação de cada conclusão:

| Conclusão | Classificação | Base |
|---|---|---|
| results.json agrega corretamente o JSONL (0 divergências em todos os campos e totais) | **CONFIRMADO** | Recomputação integral por script (§5.1) |
| Vitória da gen 0 sem visitar (11,11) decorre da semântica de REACH (raio 0,95) | **CONFIRMADO** | `objectives.py:239-243, 372-393` + `phase_loader.py:244-247` + `individual.py:41-49` + vencedor sem (11,11) no JSONL |
| Distância final exata do vencedor ao centro de B ("~0,9") | **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS** | JSONL não guarda posições; intervalo [0,5; 0,95] é o máximo dedutível |
| Porta abre à distância ao coletar a chave (sem proximidade) | **CONFIRMADO** | `scenario.py:243-254` + `door_open − key = 1` nos 5 casos |
| "Portas abertas = 5" ≠ "chegaram à porta" (só 1 chegou) | **CONFIRMADO** | JSONL (`reached_door_with_key` = 1) + código acima |
| Descobertas contam mini-células, não casinhas 12×12 | **CONFIRMADO** | `spatial_grid.py:7-15` + `episode.py:971` |
| `discoveries_new_validated` não acrescenta informação (sempre = new) | **CONFIRMADO** | JSONL: igualdade em 630/630 registros |
| Score do JSONL inclui bônus tardios e pode contradizer o motivo de fim | **CONFIRMADO** | `coordinator.py:207-260` + 79 casos `score_floor` com score > −30 |
| Melhor score da gen 0 (142) é dominado por bônus de descoberta, não pela missão | **CONFIRMADO** | JSONL: indivíduo `...-010`, 106 descobertas, status `failure` |
| Queda do melhor score entre gerações reflete saturação de novidade coletiva | **PROVÁVEL** | Descobertas novas 302 → 1; mecanismo da memória coletiva documentado; não foi isolado o efeito de seleção/mutação |
| "51% presos" depende do limiar de 50 ticks | **CONFIRMADO** | Tabela de sensibilidade (§5.4 S7) |
| "479 perseguidos até o fim" mistura fuga após 100+ ticks com preso no fim | **CONFIRMADO** (a mistura); **NÃO VERIFICÁVEL** (a separação) | Código do critério + ausência de lista de encontros no JSONL |
| Vida de 550 ticks nunca limitou nenhuma tentativa | **CONFIRMADO** | `final_tick` máx. 527; 564 fins por piso de score |
| Scores < −30 em `score_floor` decorrem de subtração multi-ponto num único tick | **PROVÁVEL** | Consistente com verificação por passo; valores de penalidade não auditados |
| Teleporte: 166/166 detecções correspondem a teleportes reais | **CONFIRMADO** (nestes dados) | Origens/destinos conferidos contra os pads |
| Relatório já declara corretamente a limitação da porta e do REACH | **CONFIRMADO** | RELATORIO-FINAL §5.6, §6 e §7.3 confrontados com código e dados |
| Afirmação "descoberta = entrar numa casinha nova" | **REFUTADO** (na granularidade) | Descobertas são mini-células 10×10 por casinha |

## 7. Impacto no experimento

- **Os números agregados são confiáveis como somas**: nenhuma correção retroativa nos
  resultados é necessária; a tabela de divergências é zero. O experimento pode ser citado
  pelos seus agregados sem ressalva aritmética.
- **Três leituras do relatório precisam de ressalva**: (a) "5 portas abertas" não pode ser
  lido como 5 chegadas à porta — o número correto de chegadas é 1 (o relatório já o diz,
  mas a tabela por geração mantém as duas colunas lado a lado e convida à confusão);
  (b) "1.071 descobertas" não são 1.071 casinhas — são mini-células, e a validação de 100%
  é tautológica; (c) "melhor score" por geração não mede aprendizagem — é dominado por
  bônus de novidade coletiva e cai por saturação, o que pode ser lido erroneamente como
  "piora" ou como "ausência de aprendizagem" por uma métrica errada. A conclusão "não há
  sinal de aprendizagem" continua sustentada pelos fatos duros (só 1 chegada em B, 5
  chaves em 630, cobertura por geração sem tendência de alta), mas não pelo score.
- **A vitória da geração 0 está corretamente caracterizada como sorte**, e a auditoria
  acrescenta o mecanismo exato: o vencedor nem precisava entrar na célula de B — bastava
  encostar no raio de 0,95 a partir da porta. Isso enfraquece ainda mais a leitura de
  "chegou em B": o feito registrado é "chegou a 0,5–0,95 do centro de B, a partir da
  porta", e a célula de B segue com 0 visitas em 630 indivíduos.
- **A métrica de cobertura é a mais robusta do experimento** (definição simples, sem
  limiar arbitrário além da grade, reconciliada exatamente). A de "presos" é a mais
  frágil (limiar de 50 ticks sem justificativa no relatório).

## 8. Impacto potencial no projeto

- **REACH por raio é um risco de validade para qualquer experimento de navegação**: todo
  objetivo REACH do motor vence por proximidade (0,95 neste cenário), não por entrada na
  célula-alvo. Qualquer experimento futuro que use "chegou em B" como vitória precisa
  decidir explicitamente se aceita a vitória por raio ou se exige a célula — e registrar
  a distância final. O mesmo vale para a métrica de cobertura, que mede outra coisa.
- **A regra `has_item` → `open_door` sem proximidade é um comportamento do motor, não do
  cenário**: qualquer fase com porta-e-chave no projeto abre a porta remotamente ao
  coletar a chave. Isso afeta o desenho de fases e a interpretação de "porta aberta" em
  qualquer experimento futuro.
- **Score com bônus tardios contamina seleção e comparação entre gerações**: o score que
  alimenta `best_score`/`mean_score` (e a seleção, via `history_item["score"]`) inclui
  recompensas aplicadas após o episódio. Comparar gerações por score mistura desempenho
  com novidade coletiva — um viés estrutural, não deste experimento apenas.
- **Métricas derivadas de trajetória sem persistência da trajetória não são re-auditáveis**:
  teleporte, preso e encontros dependem de dados por tick que não foram salvos. A
  auditoria só pôde validar os agregados, não recomputar essas três métricas do zero.
  Futuros runners deveriam persistir trajetórias (ou ao menos os eventos derivados) para
  permitir re-auditoria.

## 9. Como reproduzir (comandos/leitura, sem modificar nada)

```bash
# 1. Recomputar todas as agregações (scripts em /tmp, somente leitura):
python3 /tmp/auditoria_frente8.py > /tmp/auditoria_frente8.out
python3 /tmp/auditoria_frente8b.py
# Esperado: "DIVERGÊNCIAS results.json vs JSONL recomputado: 0"

# 2. Conferir o vencedor e a ausência de (11,11):
python3 -c "
import json
rows=[json.loads(l) for l in open('/home/hatch/workspace/experimento-chave-teleporte-12x12/results-individuals.jsonl')]
print([r for r in rows if r['reached_b']])
print('visitaram 11,11:', sum(1 for r in rows if '11,11' in r['visited_cells_list']))"

# 3. Ler a semântica de REACH (sem rodar nada):
#    src/neural_link_game/engine/objectives.py:239-243 e 372-393
#    src/neural_link_game/engine/phase_loader.py:244-247
#    src/neural_link_game/service/grid_phase.py:613-614
#    src/neural_link_game/domain/individual.py:41-49
#    Limiar: 0,45 (zona do goal) + 0,5 (colisor do agente) = 0,95.

# 4. Ler a regra da porta (sem rodar nada):
#    src/neural_link_game/engine/scenario.py:243-254 (InventoryCondition)
#    src/neural_link_game/engine/scenario_rules.py:37 (has_item -> InventoryCondition)
#    Conferir nos dados: door_open_tick - key_tick == 1 nos 5 coletores.

# 5. Conferir a granularidade das descobertas:
#    src/neural_link_game/engine/spatial_grid.py (MINI_GRID_SUBDIVISIONS = 10)
#    src/neural_link_game/engine/episode.py:971
```

## 10. O que precisa ser investigado ou corrigido posteriormente

1. **Decidir e documentar a semântica de vitória**: vitória por raio (0,95) vs entrada na
   célula (11,11). Se a intenção era "entrar em B", o objetivo REACH precisa de um
   critério de célula — ou o relatório precisa registrar a distância final de cada
   vitória. (Investigação futura; não alterar resultados passados.)
2. **Separar "porta aberta" de "chegou à porta"** nas tabelas futuras (já existem as duas
   colunas no README; manter e destacar que `doors_opened` é abertura remota).
3. **Registrar o score no instante do término** além do score pós-recompensas, ou
   documentar que o score do JSONL inclui bônus tardios; avaliar se a seleção deve usar
   o score pré- ou pós-recompensa.
4. **Justificar ou sensibilizar o limiar de preso (50 ticks)** e registrar a contagem em
   2–3 limiares (ex.: 30/50/100) para não depender de um único corte arbitrário.
5. **Persistir trajetórias ou eventos derivados** (teleportes, encontros, trechos presos)
   nos próximos experimentos, para permitir re-auditoria das métricas por tick.
6. **Separar os dois casos de `trapped_or_pursued`** (fugiu após ≥ 100 ticks vs ainda em
   alcance no fim) em campos distintos.
7. **Corrigir a descrição de descobertas** ("mini-célula", não "casinha") e registrar que
   `discoveries_new_validated` é tautológico quando toda validação chega como
   `late_validation`.
8. **Reavaliar o parâmetro "vida = 550"**: como o piso de score termina 89,5% das
   tentativas antes do teto, a "vida" efetiva é o piso de score — o desenho futuro deve
   tratar os dois limites explicitamente.
9. **Verificar os valores de penalidade por tick** para fechar a causa dos scores < −30
   em episódios `score_floor` (hipótese PROVÁVEL em §6).
