# Módulo 06 — Paredes, inimigos e armadilhas

**Frente forense 6 do experimento 12×12 (chave, porta, teleporte).**
Investigação e documentação somente. Nenhum código foi alterado, nenhum branch/commit/push/merge foi criado, nenhum experimento foi re-executado, nenhum resultado foi sobrescrito.

- **Repositório:** Kyra2214/NeuralLinkGame
- **Branch:** `experiment/key-door-teleport-12x12-2026-12-09`
- **HEAD declarado na tarefa:** `e9843de99db7763c4feeec1f1762498379de50a2`
- **HEAD observado no worktree local:** `04fd932d` (merge de `main`), com a branch `experiment/key-door-teleport-12x12-2026-12-09` ativa. Os arquivos do experimento estão presentes no worktree como arquivos não rastreados e foram verificados byte a byte contra o commit `e9843de9` (`git show e9843de9:<caminho> | diff - <arquivo>`): `scripts/run_key_door_teleport_12x12.py`, `src/neural_link_game/examples/key_door_teleport_12x12.py`, `tests/test_experiment_key_door_teleport_12x12.py`, `docs/experiments/key-door-teleport-12x12/results.json` e `map.json` são **idênticos** ao conteúdo de `e9843de9`. A divergência de HEAD, portanto, não afeta as conclusões — mas fica registrada aqui para que ninguém cite `e9843de9` como HEAD corrente do worktree sem checar.
- **Worktree lido:** `~/workspace/nlg-experimento-12x12` (somente leitura)
- **Resultados lidos:** `~/workspace/experimento-chave-teleporte-12x12/` (`results.json`, `results-individuals.jsonl` — 630 indivíduos, gerações 0–20 de 35 — e `map.json`)
- **Data da investigação:** 2026-12-09
- **Venv usado apenas para testes isolados de leitura/reprodução:** `~/workspace/nlg-musa-venv/bin/pytest` (o venv) / `python` (nenhum teste da suíte completa foi rodado; nenhum arquivo foi modificado)

## Classificação usada

Cada conclusão deste relatório carrega um destes rótulos:

- **CONFIRMADO** — demonstrado por código lido + dados, ou por reprodução isolada.
- **PROVÁVEL** — evidência forte e convergente, mas sem prova direta (falta um dado que só um re-run com instrumentação daria).
- **NÃO CONFIRMADO** — hipótese plausível sem evidência suficiente nos dados disponíveis.
- **REFUTADO** — os dados ou o código contradizem a hipótese.
- **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS** — a pergunta exige um dado que não foi salvo (trajetória por tick, posições de inimigos, célula exata do trecho preso) e a tarefa proíbe re-executar o experimento.

---

## 1. Objetivo

Explicar três resultados do experimento parcial (21/35 gerações, 630 indivíduos, seed 7, vida 550 ticks):

1. **319 indivíduos (50,6%) ficaram parados ≥ 50 ticks na mesma célula; 125 saíram (39,2%); média de 119 ticks parados.** Estão realmente presos pela geometria ou por decisões repetitivas? A física impede a saída? O agente percebe a estagnação? Colisões geram aprendizagem? O critério de 50 ticks do runner mede o aprisionamento corretamente?
2. **833 encontros com inimigos; 570 indivíduos (90,5%) encontraram ao menos um; 378 encontros (45,4%) terminaram em fuga; 479 indivíduos ficaram "presos/perseguidos". 0 mortes por inimigos.** A perseguição, a patrulha e a detecção funcionam conforme configurado? (A ausência de dano por contato **não** é falha: é desenho do motor — ver §5.2.)
3. **65 mortes por armadilhas (10,3%); 0 mortes por inimigos. A morte por armadilha travava a geração** e exigiu passos extras no runner (contorno no script, motor intacto). O problema está limitado ao runner ou afeta também o fluxo oficial (`EvolutionCoordinator` / `PopulationRunner`)?

---

## 2. Arquivos examinados

| Arquivo | Papel nesta frente |
|---|---|
| `scripts/run_key_door_teleport_12x12.py` (575 linhas) | Runner do experimento: critério de "preso", contagem de encontros, contorno da morte |
| `src/neural_link_game/examples/key_door_teleport_12x12.py` (277 linhas) | Desenho do mapa, inimigos, armadilhas, objetivos |
| `src/neural_link_game/engine/physics.py` (616 linhas) | Integração do movimento, resolução de colisão, limites do mundo |
| `src/neural_link_game/engine/scenario.py` (625 linhas) | `PatrolBehavior`, `ProximityPursuitBehavior`, `GuardBehavior`, armadilhas, teleporte |
| `src/neural_link_game/domain/scoring.py` (227 linhas) | `ScoreTracker`: o que vira score e o que só vira contagem |
| `src/neural_link_game/domain/sensors.py` (746 linhas) | `SelfStateSensor`, `ContactSensor`, `ProximitySensor`, `RaySensor`, sensores padrão do agente |
| `src/neural_link_game/domain/movement.py` | `DirectionalMovement`: velocidade e normalização da ação |
| `src/neural_link_game/domain/interactions.py` | `Health` (HP 3,0), `TrapState` (dano 1,0) |
| `src/neural_link_game/domain/individual.py` | Corpo do agente: raio do colisor 0,5, `Health()`, sensores padrão |
| `src/neural_link_game/domain/brain.py` | `NeuralNetwork`: `decide()` = `forward()` (feedforward, sem memória) |
| `src/neural_link_game/engine/episode.py` (3008 linhas) | `EpisodeRunner.step()`: ordem dos sistemas, inatividade, pressão de exploração, escala de velocidade |
| `src/neural_link_game/engine/objectives.py` | `ObjectiveSystem.update()`: `entity.died` → `phase_state = "failed"` |
| `src/neural_link_game/engine/world.py` | `begin_step` / `finish_step`: quando os eventos ficam visíveis |
| `src/neural_link_game/engine/population_runner.py` (336 linhas) | `step_all`, `_step_member`, `_record_finished`, `run_batch` |
| `src/neural_link_game/evolution/population.py` | `PopulationMember.status`: `"dead"` quando `deaths > 0`; `active_members` |
| `src/neural_link_game/evolution/evaluation.py` | `evaluate()`: recusa rankear com episódio `"running"` |
| `src/neural_link_game/evolution/coordinator.py` (747 linhas) | `complete_generation()` → `evaluator.evaluate()` |
| `src/neural_link_game/evolution/exploration.py` | `ExplorationPressureTracker`: −10 por intervalo sem descoberta |
| `src/neural_link_game/evolution/planning.py` | D9 `aimless_repetition` (janela de 10 passos) |
| `src/neural_link_game/service/grid_phase.py` | Construção da fase: raios, validação de comportamentos de inimigo |
| `src/neural_link_game/engine/phase_loader.py` | Criação do agente e dos inimigos a partir da fase |
| `src/neural_link_game/service/live_run.py` | Fluxo oficial ao vivo: `advance()` → `_finish()` → `complete_generation()` |
| `src/neural_link_game/evolution/experiment_lifecycle.py` | Fluxo temporal oficial: `step()` sobre `active_members` |
| `docs/experiments/key-door-teleport-12x12/results.json` | Totais do experimento parcial |
| `docs/experiments/key-door-teleport-12x12/results-individuals.jsonl` | 630 registros individuais (a base numérica deste relatório) |
| `docs/experiments/key-door-teleport-12x12/map.json` | Mapa executado |

Não foram examinados nesta frente (fora do escopo): memória coletiva, teleporte em detalhe, validação de descobertas e o motor de evolução (seleção/mutação) — exceto nos pontos em que tocam os três fenômenos acima.

---

## 3. Fluxo real encontrado

### 3.1 O que "preso" significa no runner — e o que o dado permite ver

O runner não grava a trajetória. Em `_extract_individual` (`scripts/run_key_door_teleport_12x12.py:142`), ele reconstrói a lista de células a partir de `episode.trajectory` (que existe em memória durante a geração, mas é descartada ao fim dela) e salva **apenas**:

- `visited_cells_list`: o **conjunto** de células visitadas, sem ordem e sem ticks;
- `stuck_max_run_ticks`: o tamanho do **maior trecho consecutivo na mesma célula** (`_longest_same_cell_run`, linhas 127–140);
- `stuck_recovered`: se esse trecho terminou antes do fim do episódio;
- `collisions`, `final_tick`, `score`, `reason`, etc.

Consequência direta: **não existe, nos arquivos salvos, nenhuma sequência de posições por tick**. Qualquer pergunta do tipo "o indivíduo oscilava entre as células A e B?" ou "em que célula ele ficou preso?" é, com os dados disponíveis, **não verificável**. A trajetória existiu em memória durante o experimento e foi descartada pela extração. Isso limita as seções 5.1 e 5.4 a proxies (colisões, células visitadas, tick final) e ao código.

O critério em si (`STUCK_MIN_TICKS = 50`, linha 97; `_cells_with_ticks`, linhas 117–125):

- célula = célula 12×12 do **centro** do agente (`world_to_grid_cell`, `examples/key_door_teleport_12x12.py:271` — `floor(x)`, `floor(y)`);
- "preso" = maior trecho com ≥ 50 amostras consecutivas na mesma célula.

Dois detalhes de medição encontrados no código (ambos pequenos, ambos sistemáticos):

1. **O spawn é contado duas vezes.** `_cells_with_ticks` acrescenta o spawn como tick 0 **e** percorre `episode.trajectory` inteira — mas `episode.trajectory` já começa no spawn (`engine/episode.py:442`: `self.trajectory = [self.agent.transform.position]`). O trecho inicial ganha 1 amostra a mais.
2. **"Ticks" são amostras, não intervalos.** Uma lista de células com L entradas cobre L−1 transições de tick. O maior trecho possível num episódio de `final_tick = 250` é 252 amostras. Há de fato 2 indivíduos com `stuck_max_run_ticks = 252` e `final_tick = 250` — o número "252 ticks parados" descreve 251 intervalos. O viés é de **+1 a +2** no valor reportado, sempre para cima.

### 3.2 Velocidade real do agente — o dado que reinterpreta o critério

A velocidade nominal do agente é `max_speed = 1,0` (`domain/individual.py:43,51`; `domain/movement.py:14`), mas o `EpisodeRunner` a reescala na construção (`engine/episode.py:617–629`, `_configure_mini_grid_movement`):

```
scale = 1 / (MINI_GRID_SUBDIVISIONS * fixed_delta_seconds)   # 1 / (10 * 1/60) = 6
directional.max_speed *= scale                                # 1,0 -> 6,0 u/s
```

`MINI_GRID_SUBDIVISIONS = 10` (`engine/spatial_grid.py:7`), `fixed_delta_seconds = 1/60` (`core/config.py:18`). Verificado empiricamente com teste isolado (ação fixa `(1,0)`): velocidade medida `6,0 u/s`, deslocamento `0,1 unidade/tick`. Ou seja:

- **o agente anda no máximo 0,1 célula por tick — 1 célula a cada 10 ticks em velocidade máxima**;
- a ação é **normalizada** (`domain/movement.py:29–42`): só a direção importa, a magnitude não. O movimento é tudo-ou-nada: ação nula (magnitude ≤ 1e-12) → parado; qualquer ação não-nula → velocidade máxima de 0,1/tick naquela direção.

Isso tem duas consequências para o critério de 50 ticks:

- **A favor do critério:** não existe "andar devagar". Um agente que se move livremente atravessa uma célula em ~10 ticks. Ficar 50 ticks na mesma célula equivale a ~5 células de esforço comandado sem sair dela. O critério é conservador contra o falso positivo "estava andando, só devagar".
- **Contra o critério:** 50 ticks na mesma célula não distinguem (a) empurrar uma parede/limite, (b) oscilar para lá e para cá **dentro** da célula (a 0,1/tick cabem 5 travessias de ida-e-volta numa célula em 50 ticks), (c) deslizar ao longo de uma parede sem trocar de célula. Os três são "ausência de progresso", mas têm causas diferentes — e o dado salvo não os separa.

Observação lateral: o docstring do runner afirma que "o agente anda no máximo ~1 célula por tick; só o teleporte salta". Isso está **errado por um fator de 10** (o máximo é ~0,1 célula/tick). O erro não contamina os números — o limiar de teleporte (salto ≥ 2 células entre ticks consecutivos) continua válido com folga de 20× — mas o docstring deve ser corrigido para não induzir a leitura errada do critério de preso.

### 3.3 Física: o que acontece quando o agente empurra uma parede

Ordem dentro de `EpisodeRunner.step()` (`engine/episode.py:894–947`):

1. `agent.act(action, delta)` — fixa `velocity = direção × 6,0`;
2. `scenario.update(...)` — comportamentos, regras, armadilhas, teleporte;
3. `physics.update(...)` — integra o movimento e resolve contatos;
4. `objectives.update(...)` — lê os eventos recentes e decide vitória/derrota;
5. `world.finish_step()` — despacha os eventos pendentes para `_recent_events`;
6. `score_tracker.consume(...)` — contabiliza os eventos do tick.

Resolução de contato parede/agente (`engine/physics.py:365–384`, `_resolve_circle_rectangle`):

- o agente é empurrado para fora da penetração (`_move_entity` ao longo da normal);
- a componente da velocidade **contra** a parede é zerada/refletida (`velocity_dot < 0` → subtrai `(1 + restituição) × velocity_dot` ao longo da normal);
- a componente **tangencial sobrevive**: empurrar uma parede em diagonal faz o agente **deslizar** ao longo dela.

Limites do mundo (`engine/physics.py:461–491`, `_resolve_bounds`) fazem o mesmo nas bordas do mapa. Contato agente↔inimigo (`engine/physics.py:282–301`, `_resolve_circle_circle`): impulso repartido pelo inverso das massas — **o inimigo empurra o agente e é empurrado por ele** (nenhum dos dois é estático: `phase_loader.py:258–262` dá `PhysicsBody()` ao inimigo; o agente também tem `PhysicsBody`, `domain/individual.py:52`).

Verificado empiricamente (teste isolado, ação `(1,0)` a partir do spawn `(0,5; 11,5)`): o agente avança 0,1/tick até `x = 2,5` — exatamente a face da parede `(3,0)` menos o raio 0,5 — e ali a velocidade vai a `(0, 0)` e passa a registrar **1 colisão por tick** (ticks 20–30: colisões 1, 6, 11). Esse é o comportamento "pressionando a parede" que os dados do experimento sugerem em larga escala (ver §5.1).

Não há "canto" na física que prenda o agente: a resolução é puramente local (empurra para fora + zera a velocidade normal). Um agente parado contra uma parede sai dela no tick seguinte se o cérebro comandar outra direção — não há atrito de estado, cola ou penalidade de movimento. O "preso", portanto, só pode ser (a) decisão repetitiva do cérebro (mesma direção contra o obstáculo, ou oscilação sem progresso líquido) ou (b) bloqueio dinâmico por um inimigo — nunca uma armadilha geométrica da física.

### 3.4 O que o agente percebe — e o que ele não percebe

Sensores efetivamente instalados no agente deste experimento (confirmado por teste isolado: `['self_state', 'rays', 'contact', 'proximity_enemy_key_door_trap']`, os padrões de `domain/sensors.py:715–731`):

| Sensor | O que entrega ao cérebro | Referência |
|---|---|---|
| `SelfStateSensor` (4 valores) | velocidade normalizada (vx, vy) + orientação (sin, cos da rotação) | `domain/sensors.py:178–207` |
| `RaySensor` (8 raios, alcance 6,0, 360°) | distância + categoria do primeiro obstáculo em cada direção | `domain/sensors.py:346–...`, categorias em `733–...` (parede 1, inimigo 2, chave 4, armadilha 5) |
| `ContactSensor` (1 bit) | 1,0 se houve `collision.resolved` com o agente **ou** `entity.died` do agente no tick anterior; 0,0 caso contrário | `domain/sensors.py:228–244` |
| `ProximitySensor` (2 valores) | distância normalizada + categoria do **alvo mais próximo** entre inimigo/chave/porta/armadilha (alcance 8,0); sem direção, sem identidade | `domain/sensors.py:272–314` |

O que **não** existe:

- **Nenhum sensor de progresso ou estagnação.** Nada mede "tempo desde a última célula nova", "deslocamento acumulado" ou "repetição de posição". O episódio até mantém contadores internos (`_stationary_steps`, `exploration_pressure`), mas nenhum deles entra na observação.
- **A observação não inclui score, tick, nem contador de parado.** A observação é sensores + decisão do chat (3) + mapa individual (20) + contexto de oferta/publicação (`engine/episode.py:669–692`). O cérebro não vê o próprio score.
- **O cérebro não tem memória entre ticks.** `NeuralNetwork.decide()` é `forward()` puro (`domain/brain.py:116–120`): MLP feedforward `(16, 12)`, tanh, sem estado recorrente. Ele não pode perceber **persistência** ("estou com velocidade zero há 50 ticks") porque cada decisão vê só o instante atual. A única "memória" espacial é o mapa individual (20 valores com as mini-células visitadas) — que diz *onde já esteve*, não *há quanto tempo está parado*.
- **O `ProximitySensor` não diz de que lado está o inimigo nem qual inimigo é.** Só distância + categoria do mais próximo. Um inimigo a 0,9 (em contato) e uma armadilha a 0,9 produzem entradas diferentes apenas pelo código de categoria (2 vs 5) — e se a armadilha for o alvo mais próximo, o inimigo em contato some da observação.

O que o agente **pode** perceber, em princípio, no instante atual, quando está pressionando uma parede: velocidade `(0, 0)` no `SelfStateSensor`, `ContactSensor = 1,0`, e raios curtos na direção da parede. Mas perceber o instante não é perceber a duração — e é a duração que define o aprisionamento.

### 3.5 Colisão e estagnação como sinal de aprendizagem: o que chega ao cérebro e o que só chega ao score

**Colisão — nada chega ao score, 1 bit chega ao cérebro.** `ScoreTracker.consume()` (`domain/scoring.py:123–126`): `collision.resolved` só incrementa `metrics.collisions`. Não há delta de score por colisão. O único caminho colisão → cérebro é o `ContactSensor` (1 bit, tick anterior).

**Repetição de célula — penalidade suspensa.** `ScorePolicy.repeated_cell = -30` existe como legado, mas `apply_repeated_cell_penalty()` **levanta `RuntimeError`** (`domain/scoring.py:166–171`) e `apply_penalty()` recusa `delta == -30` ou `kind == "cell.repeated"` (`domain/scoring.py:175–183`). O `to_dict()` registra `"repeated_cell_status": "suspended"` (linhas 212–214). A justificativa no código: "contagem de visitas não prova improdutividade". **Conclusão: no experimento, revisitar células não custa nada.**

**Inatividade — existe, mas é score, não sensação.** `engine/episode.py:1098–1131`: se o deslocamento for < 1e-4 por 10 ticks seguidos (sem interação relevante), aplica-se **−50 uma vez por surto** (`kind="inactivity.penalty"`), e publica-se um aviso "inactivity-warning" na memória coletiva. É um sinal forte de seleção (elimina por piso de score), mas o cérebro não o vê durante o episódio.

**Pressão de exploração — existe, em score.** `ExplorationPressureTracker` (`evolution/exploration.py`): sem descoberta própria, a primeira cobrança vem no passo 150 (−10) e depois a cada intervalo sem progresso (−10 por vez). Também é só score. (Detalhe: `valid_exploration` — entrar numa célula nova para o indivíduo — protege contra a cobrança; é por isso que indivíduos que exploram, mesmo sem chegar a B, sobrevivem mais.)

**D9 `aimless_repetition` — desligada neste experimento.** A penalidade por repetição contextual (janela de 10 passos, `evolution/planning.py:130–142, 217–242`, aplicada em `engine/episode.py:1447–1459`) só roda quando `contextual_planning_enabled` é verdadeiro. O padrão do `EpisodeRunner` é `False` (`engine/episode.py:552`), o runner do experimento nunca liga o flag, e o `breeding` apenas o propaga (`evolution/breeding.py:226`). **No experimento 12×12, D9 nunca disparou.** É o único mecanismo que penalizaria *sequências repetitivas de ações* — e estava fora.

**Morte — −1; acionamento de armadilha não-letal — 0.** `ScorePolicy.death = -1` (`domain/scoring.py:51`); `trap.triggered` não é consumido pelo `ScoreTracker` (não aparece em `consume()`). Pisar numa armadilha e sobreviver (HP 3 → 2 → 1) não altera o score em nada. O agente só "descobre" a armadilha quando morre — e aí o episódio acabou.

**Piso de score — o verdadeiro executor.** `IndividualLifePolicy(max_steps=550, minimum_score=-30)`: score ≤ −30 encerra o episódio como `failure`/`score_floor`. É por essa via que a estagnação mata: −50 de inatividade, ou −10 repetidos de pressão de exploração, empurram o score para o piso. 564 dos 630 episódios (89,5%) terminaram por `score_floor`.

### 3.6 Inimigos: o que foi configurado

Do desenho (`examples/key_door_teleport_12x12.py:130–140`):

| Entidade | Comportamento | Velocidade | Alcance de detecção | Rota (mundo: x = col+0,5; y = 12−(row+0,5)) |
|---|---|---|---|---|
| `block-0011` | `patrol` | 1,0 u/s | 5,0 (declarado, **ignorado** pela patrulha) | (6,5; 7,5) ↔ (8,5; 7,5) |
| `block-0012` | `pursue`, alvo `$agent` | 1,5 u/s | 5,0 | sem rota (sem fallback) |
| `block-0013` | `patrol` | 0,8 u/s | 5,0 (declarado, **ignorado**) | (2,5; 2,5) ↔ (2,5; 4,5) |

Sem nenhum `guard`: `GuardBehavior` (`engine/scenario.py:154–213`) existe no motor, mas **não foi configurado para nenhum inimigo** neste cenário. Não há, portanto, evidência de guarda a procurar — e nenhuma foi procurada nos dados.

Mecânica dos comportamentos (`engine/scenario.py`):

- **`PatrolBehavior`** (linhas 42–91): vai-e-volta entre os pontos da rota (`loop=False` → ping-pong; `_advance_target`, linhas 82–91). **Não lê `detection_range`, não persegue, não detecta o agente.** A velocidade declarada é a velocidade do corpo (`body.velocity = offset × speed/distância`).
- **`ProximityPursuitBehavior`** (linhas 93–152): se o alvo está a ≤ `detection_range` (5,0) e dentro do campo de visão (360° aqui), move-se para ele a 1,5 u/s e marca o estado `ALERT`; fora do alcance, executa o `fallback` — que é `None` aqui (a rota é vazia, `phase_loader.py:276–284`) — e **para** (`body.velocity = Vector2()`, linhas 143–152). O perseguidor é, portanto, uma sentinela imóvel até o agente entrar no raio de 5,0.
- **Sem dano.** Nenhum código de inimigo aplica dano: o dano só existe em `TrapState`/`Health.apply_damage` (`engine/scenario.py:441–520`, `_process_traps`) e em zona de perigo (`engine/physics.py:513–520`, `_process_zones`). A colisão agente↔inimigo resolve-se apenas como impulso físico (`engine/physics.py:282–301`).

Fiação (`service/grid_phase.py:333–390` valida `behavior ∈ {patrol, pursue, guard}`, exige rota ≥ 2 pontos para patrulha e `target_entity_id` para perseguição; `engine/phase_loader.py:258–293` instala `BehaviorComponent` + `PhysicsBody` + colisor de raio 0,4). Raios: agente 0,5 (`domain/individual.py:42`) + inimigo 0,4 = **0,9 de distância de contato** — número que reaparece nos dados (§5.2).

### 3.7 Armadilhas: o que foi configurado

Duas armadilhas (`examples/key_door_teleport_12x12.py:142–145`): `block-0014` em (col 8, row 4) → mundo (8,5; 7,5); `block-0015` em (col 4, row 8) → mundo (4,5; 3,5). Propriedades: `damage: 1.0`, `trigger: "contact"`. O motor completa com os padrões (`service/grid_phase.py:311–330`): raio da zona 0,5; `trigger_range` 1,0.

Mecânica (`engine/scenario.py:441–520`, `_process_traps`):

- o gatilho dispara quando a distância agente↔armadilha ≤ `zona (0,5) + raio do agente (0,5) = 1,0` — ou seja, **a partir da célula vizinha**, sem que o centro do agente entre na célula da armadilha;
- **uma armadilha representa um disparo por ciclo de ocupação**: após disparar, `trap.armed = False`; só rearma quando **nenhum** agente está na área (linhas 475–484). Com um agente por mundo, é preciso sair e voltar para sofrer o 2º e o 3º acionamentos;
- cada acionamento tira 1,0 de HP (`Health.apply_damage`, `domain/interactions.py:135–139`; HP máximo 3,0, `domain/interactions.py:118–120`); no 3º acionamento, `health.current` chega a 0 e o cenário emite `entity.died` com `cause: "trap"` (linhas 494–520);
- `trap.triggered` é emitido a cada acionamento, mas **não altera score nem episódio**.

Logo: **morrer por armadilha exige pisar na mesma armadilha (ou nas duas, alternando) três vezes**. Não é "um passo em falso" — é reincidência.

### 3.8 A morte por armadilha e o travamento da geração — o fluxo exato

A cadeia causal completa, verificada por leitura de código **e** por reprodução isolada (§5.3):

1. **Tick N, `scenario.update`**: a armadilha dispara pela 3ª vez; `entity.died` é emitido no `EventBus` — mas fica **pendente**, não visível ainda.
2. **Tick N, `objectives.update`** (`engine/episode.py:932`, antes do `finish_step`): `ObjectiveSystem.update()` (`engine/objectives.py:77–92`) procura `entity.died` em `world.recent_events_for(...)` — que ainda contém **os eventos do tick N−1**, porque `_recent_events` só é substituído em `finish_step` (`engine/world.py:391–413`). A morte é invisível aqui. `phase_state` continua `"running"`.
3. **Tick N, `world.finish_step()`** (`engine/episode.py:946`): despacha os pendentes; `_recent_events` passa a incluir `entity.died`.
4. **Tick N, `score_tracker.consume()`** (`engine/episode.py:947`): vê `entity.died`, aplica −1 e incrementa `metrics.deaths` para 1 (`domain/scoring.py:115–122`).
5. **Tick N, fim de `step()`**: o `status` do episódio é decidido por `phase_state` — que ainda é `"running"` — e por `life_end` (o piso de score quase nunca é atingido só com −1). **`episode.status` permanece `"running"`** (`engine/episode.py:1172–1245`).
6. **Mas `PopulationMember.status` não é `episode.status`.** A propriedade (`evolution/population.py:35–40`) devolve `"dead"` sempre que `metrics.deaths > 0`, **antes** de consultar o episódio. O membro sai de `active_members` (`evolution/population.py:69–70`) no mesmo tick em que morre.
7. **O loop do runner nunca mais pisa esse membro.** Tanto o loop do experimento (`scripts/run_key_door_teleport_12x12.py:407`, `while population.active_members`) quanto o oficial (`engine/population_runner.py:171`, `run_batch`; `service/live_run.py:308–313`, `advance`) só avançam membros ativos. Sem o tick N+1, `objectives.update` nunca vê o `entity.died` e o episódio fica `"running"` para sempre.
8. **`complete_generation()` explode.** `coordinator.complete_generation` (`evolution/coordinator.py:445`) chama `evaluator.evaluate()`, que recusa: `RuntimeError("Todos os episódios precisam terminar antes do ranking.")` (`evolution/evaluation.py:204`).

O contorno do runner (`scripts/run_key_door_teleport_12x12.py:460–490`) dá manualmente os passos extras (em geral 1) chamando `observe()`/`decide()`/`step()` + `_record_finished()` diretamente no membro morto — o que faz `objectives.update` do tick N+1 finalmente ver o `entity.died` e falhar a fase. O contorno é correto e mínimo (usa o próprio passo do motor), mas **mascara** um defeito do motor: ele só existe porque o passo N+1 não acontece pelo fluxo normal.

Detalhe que confirma o diagnóstico: o contorno é necessário **mesmo quando a morte já é conhecida** — ele não depende de sorte, e sim da ordem fixa dos sistemas dentro do tick.

## 4. Evidências no código (com arquivo:linha)

### 4.1 Presos — critério e medição

- `scripts/run_key_door_teleport_12x12.py:97` — `STUCK_MIN_TICKS = 50`.
- `scripts/run_key_door_teleport_12x12.py:117–125` — `_cells_with_ticks`: spawn como tick 0 + toda a `trajectory` (que já começa no spawn) → dupla contagem do spawn.
- `scripts/run_key_door_teleport_12x12.py:127–140` — `_longest_same_cell_run`: maior trecho na mesma célula; `stuck = run_len >= 50`.
- `scripts/run_key_door_teleport_12x12.py:239–241` — `stuck_recovered = stuck and run_end < last_tick`.
- `scripts/run_key_door_teleport_12x12.py:142–233` — `_extract_individual` salva só o conjunto `visited_cells_list` e o maior trecho; a trajetória ordenada por tick é descartada.
- `src/neural_link_game/engine/episode.py:617–629` — `_configure_mini_grid_movement`: `max_speed` 1,0 → 6,0 u/s (escala `1/(10 × 1/60)`).
- `src/neural_link_game/engine/episode.py:442` — `trajectory` começa no spawn.
- `src/neural_link_game/domain/movement.py:29–42` — `apply_action` normaliza a direção; magnitude da ação não afeta a velocidade.
- `src/neural_link_game/domain/movement.py:12–14` — comentário "60 u/s e tick de 1/60 s → uma célula por tick" refere-se a um `max_speed` de 60, não ao 1,0 efetivo — fonte provável da afirmação "1 célula por tick" no docstring do runner.
- `src/neural_link_game/engine/physics.py:365–384` — `_resolve_circle_rectangle`: empurra o agente para fora e zera a velocidade normal; a tangencial sobrevive (deslizamento).
- `src/neural_link_game/engine/physics.py:461–491` — `_resolve_bounds`: mesmo tratamento nos limites do mundo.
- `src/neural_link_game/engine/physics.py:282–301` — `_resolve_circle_circle`: impulso repartido; inimigo empurra e é empurrado.
- `src/neural_link_game/engine/physics.py:493–...` — `_resolve_impulse`: correção posicional proporcional ao inverso das massas.
- `src/neural_link_game/examples/key_door_teleport_12x12.py:271–276` — `world_to_grid_cell`: célula pelo `floor` do centro do agente.

### 4.2 Percepção de estagnação (ausência)

- `src/neural_link_game/domain/sensors.py:178–207` — `SelfStateSensor`: só velocidade instantânea + orientação.
- `src/neural_link_game/domain/sensors.py:228–244` — `ContactSensor`: 1 bit, só o tick anterior.
- `src/neural_link_game/domain/sensors.py:272–314` — `ProximitySensor`: distância + categoria do alvo mais próximo; sem direção e sem identidade.
- `src/neural_link_game/domain/sensors.py:715–731` — `default_agent_sensor_config` / `default_agent_sensors`: os 4 sensores acima; nenhum de progresso/estagnação.
- `src/neural_link_game/domain/brain.py:116–120` — `decide()` = `forward()`: rede feedforward, sem estado entre ticks.
- `src/neural_link_game/engine/episode.py:669–692` — `_compute_observation`: sensores + chat + mapa individual; sem score, sem tick, sem contador de parado.
- `src/neural_link_game/engine/episode.py:1098–1131` — inatividade: 10 ticks com deslocamento < 1e-4 → −50 (1× por surto) + aviso coletivo. Sinal de score, invisível ao cérebro.
- `src/neural_link_game/evolution/exploration.py:100–133` — `ExplorationPressureTracker.advance`: −10 por intervalo sem descoberta (primeira cobrança no passo 150 sem verde). Sinal de score.
- `src/neural_link_game/engine/episode.py:552` — `contextual_planning_enabled = False` (padrão); o runner do experimento nunca o liga → D9 `aimless_repetition` (`engine/episode.py:1447–1459`; `evolution/planning.py:217–242`, janela 10) nunca dispara aqui.
- `src/neural_link_game/domain/scoring.py:123–126` — colisão só conta (`metrics.collisions`), sem delta de score.
- `src/neural_link_game/domain/scoring.py:166–183` — penalidade por repetição de célula suspensa (`RuntimeError`).
- `src/neural_link_game/domain/scoring.py:50–51` — `repeated_cell: -30` (legado) e `death: -1`.

### 4.3 Inimigos

- `src/neural_link_game/examples/key_door_teleport_12x12.py:130–140` — 2× `patrol`, 1× `pursue` (`target_entity_id: "$agent"`), 0× `guard`; `detection_range: 5.0` nos três; velocidades 1,0 / 1,5 / 0,8.
- `src/neural_link_game/engine/scenario.py:42–91` — `PatrolBehavior`: ping-pong na rota; não lê detecção.
- `src/neural_link_game/engine/scenario.py:93–152` — `ProximityPursuitBehavior`: persegue a ≤ 5,0 com FOV 360°; sem alvo, `fallback` (aqui `None`) → para.
- `src/neural_link_game/engine/scenario.py:154–213` — `GuardBehavior`: existe, não configurado neste cenário.
- `src/neural_link_game/service/grid_phase.py:333–390` — validação: raio padrão do inimigo 0,4; rota obrigatória para patrulha; alvo obrigatório para perseguição.
- `src/neural_link_game/engine/phase_loader.py:258–293` — instalação do inimigo: colisor 0,4, `PhysicsBody()`, `BehaviorComponent`.
- `src/neural_link_game/domain/individual.py:42` — colisor do agente: raio 0,5 (contato agente↔inimigo a 0,9).
- `src/neural_link_game/scripts/run_key_door_teleport_12x12.py:97–100` — `ENCOUNTER_MIN_TICKS_TRAPPED = 100`, `ENCOUNTER_MIN_TICKS_TRAPPED_AT_END = 50`, `DETECTION_RANGE = 5.0` (definições do runner, não do motor).
- `src/neural_link_game/scripts/run_key_door_teleport_12x12.py:171–175` — `trapped`: encontro com duração ≥ 100 **ou** encontro não encerrado com duração ≥ 50 no fim do episódio. Um encontro de 150 ticks que terminou em fuga **também** conta como `trapped`.

### 4.4 Armadilhas e finalização

- `src/neural_link_game/examples/key_door_teleport_12x12.py:142–145` — 2 armadilhas, `damage: 1.0`, `trigger: "contact"`.
- `src/neural_link_game/service/grid_phase.py:311–330` — padrões da armadilha: raio 0,5, `trigger_range` 1,0.
- `src/neural_link_game/domain/interactions.py:87–114` — `TrapState`; linhas 118–139 — `Health` (máximo 3,0; `apply_damage` devolve `True` ao zerar).
- `src/neural_link_game/engine/scenario.py:441–520` — `_process_traps`: gatilho a distância ≤ 1,0; um disparo por ocupação; rearma só com a área livre; 3º disparo → `entity.died` (`cause: "trap"`).
- `src/neural_link_game/engine/episode.py:930–947` — ordem do tick: `scenario` → `physics` → `objectives` → `finish_step` → `score_tracker.consume`.
- `src/neural_link_game/engine/world.py:391–413` — `finish_step`: só aqui os eventos pendentes viram `_recent_events`.
- `src/neural_link_game/engine/objectives.py:77–92` — `update()`: `entity.died` do agente → `_fail(world, "agent_died")` → `phase_state = "failed"` (linhas 462–...).
- `src/neural_link_game/evolution/population.py:35–40` — `PopulationMember.status`: `"dead"` se `deaths > 0`, antes de consultar o episódio; linhas 69–70 — `active_members` = membros com status `"running"`.
- `src/neural_link_game/evolution/evaluation.py:204` — `RuntimeError("Todos os episódios precisam terminar antes do ranking.")`.
- `src/neural_link_game/engine/population_runner.py:83–136` — `step_all` / `_step_member`: só pisa membros ativos; linhas 289–307 — `_record_finished`; linhas 171–215 — `run_batch` repete `while self.population.active_members` e **não** chama `complete_generation` (quem chama é o chamador — e é lá que a explosão acontece).
- `src/neural_link_game/service/live_run.py:303–313` — `advance()`: loop sobre `active_members`; linhas 360–375 — `_finish()` → `coordinator.complete_generation()`.
- `src/neural_link_game/evolution/experiment_lifecycle.py:400` — `step()`: `step_all` só `if self.population.active_members`.
- `src/neural_link_game/scripts/run_key_door_teleport_12x12.py:407` — loop do experimento sobre `active_members`; linhas 460–490 — contorno dos passos extras (até 5, em geral 1); linhas 51–52 do docstring — o travamento foi reproduzido na geração 2, seed 7.

---

## 5. Evidências nos resultados

Base: `results-individuals.jsonl` (630 indivíduos; gerações 0–20). Todos os números abaixo foram recomputados a partir do JSONL nesta investigação; os totais conferem com `results.json` (630 indivíduos, 21 gerações, 5 chaves, 5 portas, 1 chegada a B, 166 teleportes).

### 5.1 Os 319 presos — o que os números sustentam

| Medida | Valor |
|---|---|
| Presos (`stuck`, ≥ 50 amostras na mesma célula) | **319 / 630 (50,6%)** |
| Presos que voltaram a mudar de célula (`stuck_recovered`) | 125 (39,2% dos presos) |
| Presos até o fim do episódio | 194 (60,8% dos presos) |
| Maior trecho preso — média (só presos) | **119,1 ticks** (mediana 111; máx. 252) |
| Distribuição do maior trecho (presos) | 50–99: 142 · 100–149: 93 · 150–199: 53 · 200–249: 29 · ≥ 250: 2 |
| Presos terminados por `score_floor` | 310 / 319 (97,2%); 9 por morte |
| Células visitadas — média presos vs não-presos | 11,1 vs 12,5 |
| Colisões — média presos vs não-presos | **199,4 vs 116,1** (total 99.713) |
| Presos por geração | 8–26 por geração, sem tendência (gen 0: 9; gen 3: 26; gen 20: 9) — não há aprendizado de "não ficar preso" ao longo das gerações |
| Presos que coletaram a chave | 4 (de 5 chaves no total) |
| Presos que chegaram a B | 0 |

**O padrão dominante é "pressionando um obstáculo", não "perdido no vazio".** As evidências convergem:

- **119 indivíduos (18,9% do total) têm `collisions == final_tick` exatamente** — uma colisão por tick, em todos os ticks da vida. Outros 225 (35,7%) têm colisões em ≥ 90% dos ticks. Entre os presos, o mínimo de colisões é 26 e só 1 preso tem menos de 50 colisões. Um agente que se move livremente não colide a cada tick; um agente que empurra uma parede (ou o limite do mundo, ou um inimigo) colide.
- **26 indivíduos nunca saíram da célula de spawn `(0,0)`** (`visited_cells == 1`, conjunto `['0,0']`). Dois exemplos extremos: `g4-g3-g2-g1-population-7-individual-020` e `g6-g5-g4-g3-g2-g1-population-7-individual-011` — `final_tick = 250`, `collisions = 250`, `stuck_max_run_ticks = 252`, `score = -30`, `reason = score_floor`. O agente nasceu no canto (0,0), empurrou o canto por 250 ticks e morreu pelo piso de score. (O valor 252 > 250 é o viés de contagem do §3.1.)
- **9 indivíduos terminaram no tick 10 com score −50**, visitando 1 célula, com 20 colisões (2 por tick — canto: parede + limite). Ex.: `population-7-individual-003` (geração 0). São cérebros cuja ação é nula ou empurra o canto desde o nascimento: 10 ticks parados disparam a penalidade de inatividade (−50) e o piso de score encerra o episódio no tick 10. É a assinatura mais limpa de "decisão repetitiva desde o tick 0".
- **Os presos exploraram antes de travar.** A média de 11,1 células visitadas entre os presos (contra 12,5 dos não-presos) e os aglomerados de conjuntos de 5 células — 38 indivíduos visitaram exatamente `{(0,0),(0,1),(0,2),(0,3),(0,4)}` (descida reta pela coluna 0) e 31 visitaram exatamente `{(0,0),(0,1),(1,1),(1,2),(2,2)}` — mostram que o travamento, na maioria dos casos, acontece **depois** de um deslocamento inicial curto, não no nascimento. (A célula exata do travamento não está salva: os conjuntos acima são as células visitadas na vida inteira, não o local do trecho preso.)
- **Não há sinal de "beco geométrico".** O mapa, por desenho, não tem compartimento fechado: com a porta tratada como passável, A alcança chave, porta e B (`examples/key_door_teleport_12x12.py:197–222`, `validate()`); as paredes "não fecham o mapa em duas partes" (comentário nos `BLOCKS`, linha ~90). O único compartimento é o cômodo de B, cuja única entrada é a porta — e nenhum indivíduo preso chegou à porta sem a chave. **REFUTADO**, para este mapa, que a geometria estática prenda o agente: qualquer célula é alcançável e abandonável por movimento; o que falta é a decisão de sair.

**Classificações desta seção:**

- **CONFIRMADO** — 319 presos (50,6%), 125 recuperados, média 119,1: os números do enunciado conferem exatamente no JSONL.
- **CONFIRMADO** — o travamento é dominado por contato contínuo com obstáculo (colisões ≈ 1/tick; 119 indivíduos com colisão em todos os ticks; 26 sem sair de `(0,0)`).
- **PROVÁVEL** — a causa imediata é decisão repetitiva do cérebro (mesma direção contra parede/limite, ou ação nula), não geometria: a física não tem estado que prenda (§3.3), o mapa não tem beco (§3.1/§5.1), e os casos extremos começam no tick 0 com ação constante no canto. Falta a prova direta (as ações por tick não foram salvas).
- **REFUTADO** — "a geometria do mapa prende o agente": BFS e desenho mostram mapa aberto; nenhum preso está num compartimento fechado.
- **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS** — (a) oscilação vai-e-volta entre duas células (a trajetória não foi salva; o critério de 50 ticks na mesma célula é cego a ela); (b) em que célula cada indivíduo travou; (c) se o indivíduo estava "girando/pensando" (a rotação nem sequer muda com o movimento — círculos não rotacionam na física — e não há registro de ações).

**Falsos positivos e falsos negativos do critério de 50 ticks:**

- **Falso positivo possível (PROVÁVEL que exista em pequeno número, NÃO CONFIRMADO caso a caso):** um agente que oscila dentro de uma célula (até 5 travessias de ida-e-volta em 50 ticks a 0,1/tick) ou desliza ao longo de uma parede sem trocar de célula conta como "preso" sem estar imóvel. O dado de colisões sugere que a maioria estava de fato pressionando um obstáculo (velocidade zerada pela física), mas o critério, sozinho, não distingue "imóvel contra a parede" de "em movimento sem progresso líquido".
- **Falso positivo improvável:** "parado mas pensando/girando". O cérebro decide a cada tick, mas não há ação de "girar" que consuma ticks sem mover: qualquer ação não-nula move a 0,1/tick; a rotação do corpo não é atuada. Um agente "pensando" com ação nula está, fisicamente, parado — e o critério o classifica corretamente como sem progresso.
- **Falso negativo (NÃO VERIFICÁVEL):** oscilação entre duas células adjacentes com período < 50 ticks nunca dispara o critério, embora o progresso líquido seja zero. Procura por proxy não achou candidatos fortes: **0** indivíduos não-presos com ≤ 3 células visitadas e vida ≥ 400 ticks, e **0** não-presos com ≤ 5 células e vida ≥ 300 ticks. Mas uma oscilação num circuito de 6+ células é invisível a esse proxy — a trajetória faria falta.
- **Viés de medição (CONFIRMADO):** o valor `stuck_max_run_ticks` exagera em +1 a +2 amostras (dupla contagem do spawn, §3.1). Efeito pequeno (≤ 4% num trecho de 50), mas sistemático e sempre para cima — e é ele que produz os "252 ticks" em episódios de 250.

### 5.2 Inimigos — perseguição ativa, patrulha ativa, dano ausente por desenho

| Medida | Valor |
|---|---|
| Encontros totais (entrar no raio 5,0) | **833** |
| Encontros terminados em fuga (sair do raio) | **378 (45,4%)** |
| Encontros terminados por fim de episódio | 455 (54,6%) |
| Indivíduos com ≥ 1 encontro | **570 / 630 (90,5%)** |
| Indivíduos com flag `enemy_trapped_or_pursued` | **479 / 630 (76,0%)** |
| Ticks dentro do raio — total | 89.081 (média 156,3 entre os que encontraram; máx. 489) |
| Indivíduos que chegaram à distância de contato (≈ 0,9) | 229 (36,3%); 216 com `enemy_min_distance` ≈ 0,90 |
| Encontros por indivíduo | 0: 60 · 1: 453 · 2: 43 · 3: 34 · 4: 19 · 5: 14 · 6: 5 · 8: 2 |
| Mortes por inimigos | **0** |

**Correção importante ao enunciado:** "em 479 casos o indivíduo ficou sendo perseguido até o fim" não é o que o dado diz. A flag `enemy_trapped_or_pursued` (`scripts/run_key_door_teleport_12x12.py:171–175`) é verdadeira quando há **qualquer** encontro com duração ≥ 100 ticks **ou** um encontro não encerrado com ≥ 50 ticks no fim do episódio — e um encontro de 150 ticks que terminou em fuga **também** conta. Dos 453 indivíduos com exatamente 1 encontro, só 80 fugiram e 429 têm a flag — ou seja, a maioria dos "presos/perseguidos" é de encontros longos (≥ 100 ticks) que depois podem até ter terminado em fuga, não necessariamente de perseguição até o fim do episódio. O número correto de encontros encerrados por fim de episódio é 455 (de 833), e o de indivíduos com a flag é 479. São medidas diferentes e não devem ser confundidas.

**A perseguição está ativa (CONFIRMADO, por código + teste isolado + dados):**

- O perseguidor (`block-0012`) fica imóvel enquanto o agente está longe: em teste isolado com o agente parado no spawn, ele permaneceu em `(10,5; 5,5)` por 200 ticks — comportamento esperado sem alvo no raio (`engine/scenario.py:143–152`, fallback `None`).
- 229 indivíduos (36,3%) chegaram a `enemy_min_distance` ≈ 0,9 — a distância exata de contato físico (0,5 + 0,4). Distâncias mínimas de 0,895–0,9 repetem-se em 216 indivíduos: não é "passar perto", é **contato mantido**. 64 das 65 mortes por armadilha também têm `min_distance ≤ 0,95` (ver §5.3).
- A duração média de 156 ticks dentro do raio, com máximo de 489 (quase um episódio inteiro), mostra proximidade prolongada — mas atenção: o perseguidor é **4× mais lento que o agente** (1,5 u/s contra 6,0 u/s). Um agente que se move livremente escapa com facilidade; a proximidade prolongada indica, na maioria dos casos, um agente que **não se move** (preso por outros motivos) com o inimigo ao lado, e não um inimigo que imobiliza o agente.

**A patrulha funciona conforme configurado (CONFIRMADO por teste isolado):** com o agente parado no spawn, `block-0011` moveu-se de `(6,5; 7,5)` a `(8,15; 7,5)` em 100 ticks (1,0 u/s × 100/60 ≈ 1,67 — confere) e voltou para `(7,18; 7,5)` no tick 200 (ping-pong, `loop=False`); `block-0013` foi de `(2,5; 2,5)` a `(3,82; 2,5)` e retornou a `(3,86; 2,5)` — subiu até o fim da rota (4,5) e voltou. As rotas declaradas são percorridas e invertidas como desenhado.

**Guarda: não há o que verificar.** Nenhum inimigo usa `GuardBehavior` neste cenário; não há evidência de guarda nos eventos nem era esperada.

**0 mortes por inimigos — por desenho, não por falha (CONFIRMADO):** não existe nenhum caminho de dano de inimigo para agente no código (só armadilha e zona de perigo aplicam dano). A "fuga" de 45,4% é, portanto, fuga de **proximidade**, não de dano: o encontro termina quando o agente sai do raio de 5,0 — o que, a 6,0 u/s contra 1,5 u/s, é fácil assim que o agente decide se mover.

**A perseguição explica o aprisionamento? REFUTADO como explicação geral.** Entre os 479 indivíduos com a flag de perseguido, 240 são presos (50,1%) — praticamente a taxa base de presos (50,6%). Entre os 60 indivíduos que nunca encontraram um inimigo, 31 são presos (51,7%). A proximidade de inimigos **não** está associada a ficar preso. O que os inimigos fazem, neste experimento, é acompanhar (e às vezes empurrar) agentes que já estão parados por decisão própria.

**Classificações desta seção:**

- **CONFIRMADO** — 833 encontros, 378 fugas (45,4%), 570 indivíduos com encontro, 479 com a flag, 0 mortes por inimigos: todos os números conferem no JSONL.
- **CONFIRMADO** — patrulha percorre as rotas declaradas e inverte (teste isolado + código).
- **CONFIRMADO** — perseguição ativa (contato a 0,9 em 229 indivíduos; perseguidor parado fora do alcance por desenho).
- **CONFIRMADO** — ausência de dano por contato é desenho do motor, não falha de execução.
- **REFUTADO** — "inimigos causam o aprisionamento": sem associação entre flag de perseguido e preso.
- **NÃO CONFIRMADO** — se o perseguidor já empurrou algum agente para dentro de uma armadilha ou contra uma parede em caso concreto: a física permite (impulso), os dados não registram posições de inimigos, e a correlação morte↔perseguido (§5.3) admite outra explicação.
- **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS** — trajetórias dos inimigos durante o experimento (não salvas); duração individual de cada encontro (só totais e a flag foram salvos).

### 5.3 Armadilhas e o defeito de finalização

| Medida | Valor |
|---|---|
| Mortes por armadilha (`deaths`) | **65 / 630 (10,3%)** |
| `death_tick` | média 159,6 (mín. 102; máx. 419) |
| `final_tick − death_tick` | **1 em 65/65** |
| `death_processing_steps` (passos extras do contorno) | **1 em 65/65** (0 em todos os não-mortos) |
| Motivo de fim dos mortos | `objective_or_agent_failure` em 65/65 |
| Mortes por geração | gen 2: 1 · gen 5: 1 · gen 6: 8 · gen 8: 2 · gen 9: 1 · gen 10: 1 · gen 11: 3 · gen 12: 2 · gen 13: 4 · gen 14: 4 · gen 15: 5 · gen 16: 6 · gen 17: 5 · gen 18: 8 · gen 19: 6 · gen 20: 8 (nenhuma nas gens 0, 1, 3, 4, 7) |
| Mortos que também estavam presos | 9 / 65 |
| Mortos com flag de perseguido | **65 / 65** |
| Mortos com `enemy_min_distance ≤ 0,95` | 64 / 65 |
| Mortos que visitaram a célula da armadilha `(8,4)` | 16 / 65; célula `(4,8)`: **0 / 65** |
| Células visitadas — média dos mortos | 14,3 (acima da média geral ~11,8) |

**Exemplos concretos:**

- `g2-g1-population-7-individual-026` (geração 2 — a primeira morte do experimento, mesma geração citada no docstring do runner): `death_tick = 185`, `final_tick = 186`, `death_processing_steps = 1`, 17 células visitadas, 3 teleportes, `enemy_ticks_in_range = 144`, `enemy_min_distance = 0,9`, `score = 17`. Um explorador (visitou 17 células, teleportou 3 vezes, score positivo) que morreu no tick 185 e só teve o episódio encerrado pelo passo extra do runner.
- `g5-g4-g3-g2-g1-population-7-individual-024` e `g6-g5-g4-g3-g2-g1-population-7-individual-000`: `death_tick = 200`, `final_tick = 201`, trajetórias idênticas de 16 células (incluindo as duas células de teleporte `(9,4)` e `(3,8)` e a vizinhança da armadilha), `enemy_ticks_in_range = 160`. O segundo é descendente do primeiro (o `member_id` carrega a linhagem) — o mesmo comportamento que morre na armadilha foi herdado.
- Nenhum morto visitou a célula `(4,8)` (armadilha `block-0015`) e só 16 visitaram `(8,4)` — o que **não** significa que as mortes vieram de outra causa: o gatilho dispara a 1,0 unidade do centro da armadilha, ou seja, a partir da célula vizinha. Na reprodução isolada (§5.3, abaixo), a morte ocorreu com o agente em `(8,5; 8,33)` — centro na célula `(8,3)`, vizinha à armadilha `(8,4)`. "Visitou a célula da armadilha" é um proxy inválido para "pisou na armadilha".

**Quem morre é quem explora.** Os mortos visitaram em média 14,3 células (contra 11,8 da população) e só 9/65 estavam presos. A morte por armadilha é o preço da exploração neste mapa: as armadilhas ficam em `(8,4)` e `(4,8)`, no caminho natural entre o spawn e a chave/teleportes, e o agente não recebe **nenhum** sinal de score por pisar nelas sem morrer (§3.5). Como a morte exige 3 acionamentos, cada morto pisou em armadilha ao menos 3 vezes — e nas duas primeiras nada aconteceu no score.

**A correlação morte↔perseguido (65/65) — NÃO CONFIRMADA como causal.** É estatisticamente forte demais para ser acaso (a taxa base de perseguidos é 76%), mas há uma explicação por exposição: mortos são exploradores de vida longa, que cruzam o mapa, encontram inimigos no caminho e passam perto deles (`min_distance ≤ 0,95` em 64/65). Duas hipóteses competem e os dados não as separam: (a) o perseguidor empurra o agente para a armadilha (possível pela física, mas o perseguidor é 4× mais lento e o agente precisaria estar parado ou indo na direção da armadilha); (b) exposição comum — quem anda muito encontra inimigos **e** armadilhas. Sem posições por tick, fica como hipótese.

**Reprodução isolada do defeito (CONFIRMADO):** script em `/tmp/repro_trap_death.py` (não modifica o repositório; usa só a API pública do motor — `PopulationFactory`, `EvolutionCoordinator`, `PopulationRunner`, episódio com ações roteadas até a armadilha `block-0014` e de volta, 3 vezes). Resultado:

```
retorno 3: pos (8.5, 8.32) hp 0.0 deaths 1 status running | member.status dead | active 0
--- estado apos a morte ---
episode.status: running | member.status: dead | active_members: 0 | deaths: 1
phase_state: running | score: -21
complete_generation: RuntimeError reproduzido: Todos os episódios precisam terminar
antes do ranking.
--- apos 1 passo extra ---
episode.status: failure | member.status: dead | phase_state: failed
reason: objective_or_agent_failure
complete_generation apos passo extra: OK
```

Detalhe instrutivo: a primeira versão do script **não** reproduziu o defeito — porque o laço de navegação continuava pisando o membro após a morte, e o passo seguinte curava o episódio sozinho (é exatamente o que o contorno do runner faz). A reprodução fiel exige respeitar o portão de `active_members`, como `step_all` faz. Isso confirma o mecanismo do §3.8 com precisão de um tick: **a morte só é "processada" no tick seguinte, que nunca chega pelo fluxo normal**.

**O defeito afeta o fluxo oficial (CONFIRMADO):** `PopulationRunner.run_batch` (`engine/population_runner.py:171`) e `LiveRun.advance` (`service/live_run.py:308–313`) usam o mesmo laço `while population.active_members` e terminam chamando `coordinator.complete_generation()` (`service/live_run.py:360–375`), que explode em `evaluation.py:204` com qualquer episódio `"running"`. `ExperimentLifecycle.step` (`evolution/experiment_lifecycle.py:400`) tem o mesmo portão. **Qualquer** fase com morte por `entity.died` (armadilha, zona de perigo, teleporte perigoso — `engine/scenario.py:594`, `engine/physics.py:513–520`) pode travar uma geração oficial, não só o runner do experimento. A única válvula de escape acidental é o piso de score: se o score já estiver ≤ −30 no tick da morte, o episódio termina por `score_floor` no mesmo tick e o defeito não se manifesta — o que explica por que nem toda morte trava a geração em outros fluxos, e por que o defeito passou despercebido até a geração 2 deste experimento.

**Classificações desta seção:**

- **CONFIRMADO** — 65 mortes por armadilha (10,3%); todas precisaram de exatamente 1 passo extra; `final_tick = death_tick + 1` em 65/65.
- **CONFIRMADO** — o defeito de finalização (morte → episódio `"running"` + membro `"dead"` → `RuntimeError` em `complete_generation`), reproduzido isoladamente com o fluxo oficial (`PopulationFactory` + `EvolutionCoordinator` + `PopulationRunner`).
- **CONFIRMADO** — o defeito atinge o fluxo oficial (`run_batch`, `live_run`, `experiment_lifecycle`), não só o script do experimento.
- **CONFIRMADO** — morrer exige 3 acionamentos (HP 3, dano 1); acionamentos não-letais não alteram o score.
- **PROVÁVEL** — mortos são exploradores (14,3 células em média) e a morte é o preço da exploração sem sinal de perigo.
- **NÃO CONFIRMADO** — perseguidor empurrando o agente para a armadilha como causa das mortes (correlação 65/65 com explicação alternativa por exposição).

---

## 6. Causa-raiz confirmada ou hipótese ainda não confirmada

### 6.1 Presos — causa-raiz

**CONFIRMADO — decisão repetitiva do cérebro contra obstáculo, sem contrapeso sensorial ou de score.**

A cadeia é: (1) o cérebro é feedforward e não vê duração, score ou tempo (§3.4); (2) a única coisa que ele percebe de uma colisão é 1 bit no tick anterior; (3) colidir não custa score (§3.5); (4) revisitar células não custa score (penalidade suspensa); (5) a única penalidade de repetição contextual (D9) estava desligada; (6) a física permite sair no tick seguinte — nada prende o agente, exceto a próxima decisão dele. O resultado observável é o cérebro que encontra uma direção "boa" (por exemplo, a que maximiza novidade local ou que herdou dos pais) e a repete contra uma parede até o piso de score encerrar o episódio — 310 dos 319 presos terminaram por `score_floor`.

**PROVÁVEL — o mecanismo de seleção amplifica o comportamento.** Como colidir é gratuito e explorar rende +2 por célula nova, cérebros que "vão sempre para a mesma direção" colhem as descobertas do caminho inicial e depois ficam pressionando a parede até o piso — sem pressão seletiva contra isso dentro do episódio. Entre gerações, a taxa de presos não cai (8–26 por geração, sem tendência), o que sugere que a seleção não está eliminando o traço — ou que ele reaparece por mutação com facilidade. (A dinâmica evolutiva em si é frente de outra investigação; aqui fica como hipótese.)

**REFUTADO — geometria, física e inimigos como causas do aprisionamento.** Mapa aberto (BFS), física sem estado de prisão, e independência estatística entre preso e perseguido (§5.2).

**NÃO VERIFICÁVEL — oscilação entre células como subpopulação de "presos".** O critério é cego a ela e a trajetória foi descartada. É plausível que parte dos 311 não-presos (e parte dos 125 "recuperados") sejam osciladores — mas não há como contar.

### 6.2 Inimigos — causa-raiz

**CONFIRMADO — o sistema de inimigos funciona como configurado; o "problema" é de desenho de cenário, não de execução.** Patrulha patrulha, perseguidor persegue quando o agente entra no raio e para quando ele sai, detecção a 5,0 é a do runner e a do motor, e não há dano porque ninguém o configurou. O perseguidor ser 4× mais lento que o agente (1,5 contra 6,0 u/s) é uma decisão de parâmetros do cenário: um predador que nunca alcança uma presa em movimento só interage com presas paradas — o que explica os encontros de 100–489 ticks: são encontros com agentes já presos por outros motivos, não perseguições que prendem.

**NÃO CONFIRMADO — se encontros longos distorcem o aprendizado.** O agente percebe o inimigo apenas como "alvo mais próximo a distância d" (sem direção). Um inimigo em contato (0,9) ao lado de um agente preso contra a parede pode estar, do ponto de vista do cérebro, indistinguível de uma parede. Se o cérebro aprende "aqui não se passa", ele pode estar aprendendo com o inimigo, com a parede, ou com os dois. Sem registro de observações por tick, não dá para separar.

### 6.3 Armadilhas e finalização — causa-raiz

**CONFIRMADO — condição de corrida de um tick entre dois leitores do mesmo evento.** `ScoreTracker.consume()` vê `entity.died` no tick N (após `finish_step`); `ObjectiveSystem.update()` só o veria no tick N+1 (antes do `finish_step`, lê os eventos do tick anterior); e `PopulationMember.status` expõe a morte imediatamente (`deaths > 0` → `"dead"`), retirando o membro de `active_members` antes do tick N+1. Três leituras do mesmo fato com três latências diferentes — e o portão de `active_members` congela o episódio no estado inconsistente. A correção pertence ao motor (ver §10), não ao runner: o contorno do experimento é um remendo correto, mas local.

**CONFIRMADO — armadilhas matam por reincidência sem aviso.** Três acionamentos, zero sinal de score nos dois primeiros, gatilho por proximidade a partir da célula vizinha. O agente não tem como aprender "armadilha" antes de morrer por ela — exceto pelo `ProximitySensor` (categoria 5, distância, sem direção) e pelos raios.

---

## 7. Impacto no experimento

1. **A métrica "preso" (51%) mede ausência de progresso, não imobilidade.** Com o critério atual, "preso" mistura três fenômenos distintos — pressionar parede, oscilar dentro da célula, deslizar sem trocar de célula — e o relatório do experimento os soma. A leitura correta é: *metade dos indivíduos passou ≥ 50 ticks sem trocar de célula 12×12*; a decomposição por mecanismo exige trajetória salva. O número em si (319) está certo; a interpretação "ficaram presos" deve ser qualificada.
2. **A cobertura acumulada de 88% (127/144 células) foi atingida apesar de metade da população travar** — porque os presos, em média, visitaram 11,1 células antes de travar e os 125 recuperados voltaram a explorar. O experimento não foi invalidado pelo travamento; mas a ausência de aprendizado entre gerações na taxa de presos (sem tendência em 21 gerações) sugere que o travamento não está sendo selecionado contra — e, sem sinal de score para colisão/repetição, não há motivo para que fosse.
3. **As 65 mortes custaram exatamente 65 passos extras no total** (1 cada) e não corromperam os resultados — o contorno funcionou. Mas sem ele, o experimento teria abortado na geração 2. Qualquer re-análise que rode o fluxo oficial sem o contorno vai encontrar o mesmo `RuntimeError`.
4. **Os encontros com inimigos (833) são, na maioria, artefato de agentes parados.** 455 encontros terminaram por fim de episódio e a duração média em alcance (156 ticks) reflete agentes presos com o inimigo ao lado, não perseguições. A métrica "fuga 45%" não mede capacidade de fuga: fugir é fácil (agente 4× mais rápido); o que ela mede, na prática, é se o agente voltou a se mover antes do fim do episódio.
5. **O viés de +1/+2 no `stuck_max_run_ticks` e o erro "1 célula por tick" no docstring** não alteram as conclusões, mas devem ser corrigidos antes que outro módulo cite esses números como exatos.

## 8. Impacto potencial no projeto

1. **O defeito de finalização é geral e silencioso.** Qualquer fase com `entity.died` (armadilha, zona de perigo, teleporte perigoso) pode deixar um episódio `"running"` com membro `"dead"` e travar `complete_generation` — no fluxo oficial, não só no script do experimento. É um defeito de **integridade do ciclo de vida**, não do experimento. Prioridade alta: ele transforma uma morte legítima num aborto de geração.
2. **A invariante quebrada é "membro fora de `active_members` ⇒ episódio terminado".** Hoje ela é falsa para mortes. Qualquer código que assuma essa invariante (relatórios de geração, `summary()`, `all_finished`, checkpoints, recuperação) herda o problema. O `summary()` do experimento, por exemplo, reportou `all_finished` a partir de `active_members` — verdadeiro por construção, mesmo com episódios `"running"` dentro.
3. **Não há sensor de estagnação no agente.** Se o projeto quer um motor que aprenda a sair de becos, o cérebro precisa perceber a estagnação (velocidade zero persistente, tempo desde a última novidade, ou deslocamento acumulado) — hoje ele só vê o instante. Isso é uma lacuna de **observabilidade**, não de recompensa: mesmo que se crie uma penalidade de score para "preso", o cérebro feedforward não conseguiria associá-la ao comportamento sem uma entrada que a represente.
4. **Colisão e repetição são gratuitas por decisão explícita — mas a decisão tem custo medido agora.** A suspensão da penalidade de −30 por repetição de célula e a ausência de custo por colisão foram decisões de projeto documentadas (módulo 05, "visitas não provam improdutividade"). Os dados deste experimento quantificam o preço: metade da população passa ≥ 50 ticks sem progredir, e a seleção não elimina o traço em 21 gerações. Se o projeto quiser manter a gratuidade, deve aceitar o travamento como comportamento de equilíbrio; se quiser eliminá-lo, o ponto de intervenção é o sinal (sensor + D9 ligada), não a geometria.
5. **O perseguidor é decorativo contra agentes em movimento.** A 1,5 u/s contra 6,0 u/s, ele só interage com agentes parados. Se a intenção do cenário era pressão predatória, os parâmetros (ou a mecânica — por exemplo, dano por contato, que hoje não existe) precisam ser revistos. Se a intenção era só presença/ameaça ambiental, o comportamento atual está adequado — mas então as métricas de "encontro" e "fuga" não devem ser lidas como medidas de evasão.
6. **A armadilha como professor é muda.** Três acionamentos sem sinal até a morte significa que a única "lição" da armadilha é a eliminação. Para um motor que deve aprender com o ambiente, um sinal não-letal (score, ou ao menos um evento percebido pelo cérebro — hoje `trap.triggered` não chega a nenhum sensor) é pré-requisito.

---

## 9. Como reproduzir (comandos/leitura, sem modificar nada)

Tudo abaixo é somente leitura, exceto os scripts em `/tmp` (fora do repositório). Nenhum comando escreve no worktree, nos resultados ou na memória coletiva original.

**Conferir os números deste relatório a partir do JSONL:**

```bash
python3 - << 'EOF'
import json, collections, statistics
rows = [json.loads(l) for l in open(
    '/home/hatch/workspace/experimento-chave-teleporte-12x12/results-individuals.jsonl')]
print("presos:", sum(r['stuck'] for r in rows), "recuperados:", sum(r['stuck_recovered'] for r in rows))
print("media do maior trecho (presos):", round(statistics.mean(
    r['stuck_max_run_ticks'] for r in rows if r['stuck']), 1))
print("encontros:", sum(r['enemy_encounters'] for r in rows),
      "fugas:", sum(r['enemy_encounters_fled'] for r in rows))
print("mortes:", sum(r['deaths'] for r in rows),
      "passos extras:", collections.Counter(r['death_processing_steps'] for r in rows))
print("final-death:", collections.Counter(
    r['final_tick'] - r['death_tick'] for r in rows if r['death_tick'] is not None))
EOF
```

**Verificar que os arquivos do worktree são os do commit `e9843de9`:**

```bash
cd ~/workspace/nlg-experimento-12x12
for f in scripts/run_key_door_teleport_12x12.py \
         src/neural_link_game/examples/key_door_teleport_12x12.py \
         tests/test_experiment_key_door_teleport_12x12.py; do
  git show e9843de9:"$f" | diff -q - "$f" && echo "IDENTICO: $f"
done
```

**Medir a velocidade real do agente (teste isolado, ~3 s):**

```bash
cd ~/workspace/nlg-experimento-12x12
PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/python -c "
from neural_link_game.examples.key_door_teleport_12x12 import build_phase
from neural_link_game.engine.episode import EpisodeRunner
from neural_link_game.core.config import SimulationConfig
from neural_link_game.domain.movement import DirectionalMovement
from neural_link_game.domain.physics_body import PhysicsBody
phase, _ = build_phase()
ep = EpisodeRunner(phase=phase, config=SimulationConfig(seed=7, max_steps_per_episode=550),
                   individual_id='test-agent')
print('max_speed efetivo:', ep.agent.components.try_get(DirectionalMovement).max_speed)
for i in range(1, 21):
    ep.observe(); ep.step((1.0, 0.0))
    if i % 5 == 0:
        p = ep.agent.transform.position
        print(f'tick {i}: pos=({p.x:.2f},{p.y:.2f}) vel={ep.agent.components.try_get(PhysicsBody).velocity} coll={ep.score_tracker.metrics.collisions}')
"
# Esperado: velocidade (6.0, 0.0), 0,1 unidade/tick, parada em x=2,5 (face da parede)
# com 1 colisao por tick a partir do contato.
```

**Verificar a patrulha ao vivo (teste isolado, ~5 s):** mesmo padrão acima, com o agente parado (`ep.step((0.0, 0.0))`), lendo `ep.world.get_entity('block-0011'|'block-0012'|'block-0013').transform.position` nos ticks 0, 25, 50, 100 e 200. Esperado: `block-0011` vai-e-volta em `(6,5; 7,5)↔(8,5; 7,5)`; `block-0013` em `(2,5; 2,5)↔(2,5; 4,5)`; `block-0012` parado em `(10,5; 5,5)`.

**Reproduzir o defeito de finalização (teste isolado, ~7 s):** o script `/tmp/repro_trap_death.py` (criado nesta investigação; não faz parte do repositório) constrói a fase com `PopulationFactory` (1 membro), anda com ações roteadas até a armadilha `block-0014` e de volta 3 vezes, respeitando o portão de `active_members`, e chama `coordinator.complete_generation()`. Saída esperada: após a morte, `episode.status: running`, `member.status: dead`, `active_members: 0`, e `RuntimeError: Todos os episódios precisam terminar antes do ranking.`; após 1 passo extra do motor, `episode.status: failure` e `complete_generation` OK. (Atenção: se o laço de navegação continuar pisando o membro morto, o defeito se autocura e a reprodução falha — esse é o próprio mecanismo.)

**Leituras diretas que sustentam cada conclusão:** ver §4 (arquivo:linha). Em particular, a cadeia da morte lê-se em sequência em `engine/episode.py:930–947` → `engine/world.py:391–413` → `engine/objectives.py:77–92` → `evolution/population.py:35–40,69–70` → `evolution/evaluation.py:204`.

---

## 10. O que precisa ser investigado ou corrigido posteriormente

**Correções (motor — fora do escopo desta frente, listadas para decisão do usuário):**

1. **[Alta] Fechar a condição de corrida da morte.** Opções (a decidir com o dono do motor): (a) `objectives.update` ler também os eventos pendentes do tick corrente; (b) `EpisodeRunner.step` reavaliar o fim do episódio **após** `score_tracker.consume` (ex.: se `deaths > 0`, falhar a fase no mesmo tick); (c) `PopulationMember.status` não devolver `"dead"` enquanto `episode.status == "running"` — ou, inversamente, `active_members` incluir membros mortos com episódio `"running"` até que ele termine. Qualquer das três restaura a invariante "fora de `active_members` ⇒ episódio terminado". **Não corrigir só no runner do experimento**: o defeito é do motor e afeta `run_batch`, `live_run` e `experiment_lifecycle`.
2. **[Média] Corrigir o docstring do runner** ("~1 célula por tick" → "~0,1 célula por tick; 1 célula a cada 10 ticks") e o viés de contagem do trecho preso (não duplicar o spawn em `_cells_with_ticks`; reportar intervalos, não amostras).
3. **[Média] Salvar a trajetória (ou um resumo dela) nos resultados.** Sem a sequência de células por tick, a próxima investigação forense vai esbarrar no mesmo muro: oscilação entre células, célula exata do travamento e trajetórias de inimigos são hoje inverificáveis. Sugestão mínima: salvar por indivíduo a lista de células com ticks de entrada/saída dos trechos ≥ 10 ticks, mais a posição do inimigo mais próximo por amostra — custo pequeno, valor forense alto.
4. **[Média] Dar ao cérebro um sinal de estagnação** (sensor de velocidade persistente / tempo desde a última novidade / deslocamento acumulado) **antes** de criar qualquer penalidade nova: sem entrada observável, o cérebro feedforward não pode aprender a associação. Ligar a D9 (`contextual_planning_enabled`) é o passo de menor custo nessa direção, mas ela penaliza repetição de *sequência de ações*, não estagnação posicional — avaliar se basta.
5. **[Baixa] Sinal não-letal de armadilha.** Hoje `trap.triggered` não chega ao score nem a nenhum sensor. Se a intenção é que o agente aprenda a evitar armadilhas, algum sinal (score pequeno, ou leitura no `ContactSensor`/`ProximitySensor`) precisa existir.
6. **[Baixa] Revisar os parâmetros do perseguidor** (1,5 u/s contra 6,0 u/s do agente) ou a ausência de dano por contato, se a intenção do cenário era pressão predatória real. Como está, o perseguidor só interage com agentes já parados.

**Investigações pendentes (não corrigir sem antes investigar):**

7. **Decompor os 319 presos por mecanismo** (pressionar parede vs oscilar na célula vs deslizar) — exige re-run com trajetória salva (item 3). Sem isso, qualquer afirmação sobre "o cérebro oscila" é especulação.
8. **A correlação morte↔perseguido (65/65).** Testar a hipótese do empurrão: re-run com instrumentação registrando, nos 20 ticks anteriores a cada morte, a posição do perseguidor e o vetor de contato. Se o perseguidor estiver em contato e empurrando na direção da armadilha, a hipótese (a) se confirma; se não, fica a exposição comum (b).
9. **Por que a taxa de presos não cai entre gerações.** Verificar se a seleção está (a) sem pressão contra o traço (score não pune colisão/repetição), (b) com pressão insuficiente (o piso de score elimina, mas a reprodução repõe o traço), ou (c) se o traço é vantajoso no início (colhe descobertas do caminho inicial). É questão de dinâmica evolutiva, fora desta frente.
10. **Os 9 indivíduos que morrem no tick 10 por inatividade.** Confirmar se são cérebros com ação nula desde o nascimento (pesos que saturam a saída em ~0) ou cérebros que comandam uma direção bloqueada desde o tick 0 — o dado salvo não distingue (20 colisões em 10 ticks sugerem o segundo caso, canto com 2 contatos/tick).
11. **Falsos negativos do critério de preso.** Com trajetória salva, procurar circuitos fechados (ciclos de 2–6 células repetidos sem progresso) entre os 311 não-presos — em especial os de vida longa e poucas células visitadas.

---

## Resumo das conclusões classificadas

| # | Conclusão | Classificação |
|---|---|---|
| 1 | 319 presos (50,6%), 125 recuperados (39,2%), média 119,1 ticks | **CONFIRMADO** |
| 2 | O travamento é dominado por contato contínuo com obstáculo (colisões ≈ 1/tick; 26 sem sair de `(0,0)`) | **CONFIRMADO** |
| 3 | Causa imediata: decisão repetitiva do cérebro, não geometria | **PROVÁVEL** |
| 4 | A geometria do mapa prende o agente | **REFUTADO** |
| 5 | Inimigos causam o aprisionamento | **REFUTADO** |
| 6 | Oscilação vai-e-volta entre células como subpopulação de presos; célula exata do travamento; "girando/pensando" | **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS** |
| 7 | Falsos positivos do critério existem em pequeno número (oscilação intra-célula / deslizamento) | **PROVÁVEL** (sem caso individual confirmado) |
| 8 | Não há candidatos fortes a falso negativo pelo proxy (0 não-presos com ≤ 3 células e vida ≥ 400) | **CONFIRMADO** (para o proxy; oscilação em circuito maior segue não verificável) |
| 9 | `stuck_max_run_ticks` exagera em +1/+2 (dupla contagem do spawn) | **CONFIRMADO** |
| 10 | O agente anda no máx. 0,1 célula/tick; docstring do runner erra por 10× | **CONFIRMADO** |
| 11 | Não existe sensor de progresso/estagnação; cérebro feedforward não percebe duração | **CONFIRMADO** |
| 12 | Colisão não custa score; repetição de célula suspensa; D9 desligada neste experimento | **CONFIRMADO** |
| 13 | Inatividade (−50) e pressão de exploração (−10) existem, mas só em score | **CONFIRMADO** |
| 14 | Patrulha percorre as rotas declaradas e inverte | **CONFIRMADO** |
| 15 | Perseguição ativa; perseguidor parado fora do alcance por desenho | **CONFIRMADO** |
| 16 | 0 mortes por inimigos é desenho do motor, não falha | **CONFIRMADO** |
| 17 | 833 encontros, 378 fugas (45,4%), 570 com encontro, 479 com a flag — números conferem | **CONFIRMADO** |
| 18 | "479 perseguidos até o fim" é leitura errada da flag (inclui encontros longos que terminaram em fuga) | **CONFIRMADO** (correção de interpretação) |
| 19 | 65 mortes por armadilha; todas com exatamente 1 passo extra; `final_tick = death_tick + 1` | **CONFIRMADO** |
| 20 | Defeito de finalização (corrida de 1 tick) reproduzido com fluxo oficial | **CONFIRMADO** |
| 21 | Defeito atinge o fluxo oficial (`run_batch`, `live_run`, `experiment_lifecycle`) | **CONFIRMADO** |
| 22 | Morrer exige 3 acionamentos; acionamentos não-letais não alteram o score | **CONFIRMADO** |
| 23 | Mortos são exploradores (14,3 células em média) | **PROVÁVEL** |
| 24 | Perseguidor empurra o agente para a armadilha (causa das mortes) | **NÃO CONFIRMADO** (correlação 65/65 com explicação alternativa por exposição) |
| 25 | Sem GuardBehavior configurado; nada a verificar sobre guarda | **CONFIRMADO** |

**Causas-raiz prioritárias:**

1. **Condição de corrida de 1 tick na finalização por morte** (`entity.died` visível ao score no tick N, aos objetivos só no tick N+1, e o membro sai de `active_members` no tick N) — defeito do motor, geral, reproduzido. É a única causa-raiz desta frente que trava execuções.
2. **Cérebro cego à estagnação** (sem sensor, sem memória entre ticks, sem score na observação) + **colisão e repetição gratuitas** (D9 desligada, −30 suspenso) — é por isso que metade da população trava e a seleção não elimina o traço em 21 gerações.
3. **Armadilha muda até matar** (3 acionamentos sem sinal) + **perseguidor 4× mais lento que o agente** — dois parâmetros de cenário que tornam, respectivamente, a morte imprevisível para o agente e a perseguição irrelevante para agentes em movimento.
