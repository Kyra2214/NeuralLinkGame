# MÓDULO 04 — COLETA DA CHAVE E ABERTURA DA PORTA

**Frente:** 4 (Coleta da chave e abertura da porta)
**Experimento:** 12×12 chave–porta–teleporte (`key-door-teleport-12x12-2026-12-09`)
**Data da investigação:** 2026-12-09
**Natureza:** somente investigação e documentação. Nenhum código foi alterado, nenhum branch/commit/push/merge foi criado, nenhum experimento foi re-executado, nenhum resultado foi apagado ou sobrescrito. A suíte completa não foi rodada.

**Classificação usada em cada conclusão:** `CONFIRMADO` / `PROVÁVEL` / `NÃO CONFIRMADO` / `REFUTADO` / `NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS`.

---

## 1. Objetivo

Explicar o resultado **5 coletas de chave, 5 aberturas de porta, apenas 1 chegada à porta com a chave, 1 vitória**, e verificar duas teses:

1. O defeito numérico apontado pelo relatório do experimento: a física separa o indivíduo da chave a uma distância nominal de 0,7, mas o valor pode ser `0.7000000000000002`, e a comparação `<= 0.7` falha.
2. A regra `has_item → open_door`: a porta abre imediatamente após a coleta mesmo longe dela — determinar se é o comportamento pretendido pelo cenário ou se cria diferença entre abrir a porta e atravessá-la.

Os cinco eventos — **coletar a chave / abrir a porta / chegar à porta / atravessar a porta / alcançar B** — são tratados como eventos distintos ao longo de todo o módulo.

---

## 2. Arquivos examinados

### 2.1 Nota sobre o HEAD do worktree (discrepância registrada, sem efeito na investigação)

A tarefa indicava o HEAD confirmado `e9843de99db7763c4feeec1f1762498379de50a2`. O worktree local `~/workspace/nlg-experimento-12x12` estava com HEAD em `04fd932d` (merge da integração Musa, branch local `experiment/key-door-teleport-12x12-2026-12-09` apontando para `04fd932d`), enquanto `origin/experiment/key-door-teleport-12x12-2026-12-09` aponta para `e9843de9`. Verificado que:

- `e9843de9` existe no repositório e **seu pai é `04fd932d`** (`git rev-list --parents -n1 e9843de9` → `e9843de9 04fd932d`), ou seja, o commit do experimento só acrescenta os 9 arquivos do experimento sobre o `04fd932d`;
- os arquivos do experimento presentes no worktree (como não rastreados nesse HEAD) são **byte a byte idênticos** às versões de `e9843de9` (comparação por `git show e9843de9:<arquivo>` + `diff`): `scripts/run_key_door_teleport_12x12.py`, `src/neural_link_game/examples/key_door_teleport_12x12.py`, `tests/test_experiment_key_door_teleport_12x12.py`, `docs/experiments/key-door-teleport-12x12/results.json`, `docs/experiments/key-door-teleport-12x12/map.json`;
- portanto o **código do motor examinado é o mesmo** nos dois commits. A investigação é válida; a divergência de HEAD fica registrada aqui.

### 2.2 Código do motor e do cenário (leitura)

| Arquivo | Papel nesta frente |
|---|---|
| `src/neural_link_game/engine/objectives.py` | `_entities_touch` e a avaliação do objetivo COLLECT |
| `src/neural_link_game/engine/physics.py` | resolução de colisão círculo–círculo, impulso e separação |
| `src/neural_link_game/engine/episode.py` | ordem de atualização dentro de `step()` |
| `src/neural_link_game/engine/scenario.py` | `InventoryCondition`, `OpenDoorAction`, `ScenarioSystem.update` |
| `src/neural_link_game/engine/scenario_rules.py` | fábrica das regras `has_item` → `open_door` |
| `src/neural_link_game/engine/phase_loader.py` | componentes da chave (colisor, sem `PhysicsBody`) e spawn do agente |
| `src/neural_link_game/domain/individual.py` | `create_circle` — raio do colisor do agente |
| `src/neural_link_game/domain/physics_body.py` | massa / massa inversa |
| `src/neural_link_game/domain/interactions.py` | `Collectible`, `Inventory` |
| `src/neural_link_game/service/grid_phase.py` | raio da chave (`_Block.radius`) e montagem das entidades |
| `src/neural_link_game/examples/key_door_teleport_12x12.py` | cenário: blocos, regra da porta, cadeia de objetivos |
| `scripts/run_key_door_teleport_12x12.py` | runner: amostragem por tick e contagem das métricas |
| `tests/test_experiment_key_door_teleport_12x12.py` | testes do experimento (chave/porta) |
| `docs/experiments/key-door-teleport-12x12/RELATORIO-FINAL.md` | relatório do experimento (tese a verificar) |

### 2.3 Resultados (cópias em `~/workspace/experimento-chave-teleporte-12x12/`)

- `results.json` (21 gerações, 630 indivíduos, parcial: 21/35)
- `results-individuals.jsonl` (630 linhas, 1 por indivíduo)
- `map.json` (grade 12×12)

---

## 3. Fluxo real encontrado

### 3.1 Geometria real da chave e do agente

- **Agente:** `ModularIndividual.create_circle` é chamado em `phase_loader.py:101-112` **sem** `collider_radius` → padrão `0.5` (`domain/individual.py:42,49`). Raio do colisor do agente = **0,5**. (Confirmado em tempo de execução pelo script isolado: `raio colisor = 0.5`.)
- **Chave:** `_Block.radius` devolve `0.2` para `block_type == "key"` (`service/grid_phase.py:104-115`, ramo `if self.block_type == "key": return 0.2`); a propriedade `radius` vai para a entidade (`grid_phase.py:629-634`) e o `phase_loader.py:252-256` cria `CircleCollider(0.2)` + `Collectible`. Raio do colisor da chave = **0,2**. (Confirmado em tempo de execução: `raio colisor = 0.2`.)
- **Limiar de toque:** `0,5 + 0,2 = 0,7` em float64 é exatamente `0.7` (`0.5 + 0.2 == 0.7` → `True`). O número `0,7` do relatório está correto — ele é a soma dos dois raios reais, não o padrão `0,35 + 0,35` do fallback de `_entities_touch` (`engine/objectives.py:399-400`, usado só quando não há colisor).

### 3.2 Ordem de atualização dentro de um tick (`episode.py:894-946`, `step`)

```
world.begin_step()
agent.act(action, dt)                     # aplica a ação do cérebro
scenario.update(world, dt)                # regras (ex.: has_item -> open_door)
physics.update(world, dt)                 # integração + resolução de colisões
objectives.update(world, dt)              # avaliação COLLECT / ACTIVATE / REACH
recorder.record_observation(...) / record_action(...)
world.finish_step()
```

A ordem é **cenário → física → objetivos**. Isso é decisivo para os dois fenômenos:

- a **coleta** só é avaliada **depois** da separação física do mesmo tick;
- a **abertura da porta** só é avaliada no tick **seguinte** ao da coleta (a regra do cenário roda antes da coleta do mesmo tick).

### 3.3 A coleta (único caminho: objetivo COLLECT)

1. `ObjectiveSystem.update` (`engine/objectives.py:104-177`) avalia o objetivo `collect-gold-key` (pré-requisito dos demais).
2. No ramo `COLLECT` (`engine/objectives.py:244-266`): se `collectible.collected` já for verdadeiro, retorna `True`; senão, se `_entities_touch(agent, target)` for verdadeiro, marca `collected = True`, adiciona o item ao inventário (`inventory.add(collectible.item_id)`), desabilita a chave (`target.enabled = False`) e emite `item.collected`.
3. `_entities_touch` (`engine/objectives.py:395-403`):
   ```python
   return hypot(offset.x, offset.y) <= first_radius + second_radius
   ```
   Sem nenhuma tolerância (epsilon). É a **única** ocorrência de `_entities_touch` em `src/` e em `tests/` (além do próprio teste do experimento): não existe outro caminho de coleta. O `CarrySystem` (`engine/carry.py`) só opera sobre `Carryable`/`PickupEntityAction`, e a chave é `Collectible`, não `Carryable`; o cenário não declara nenhuma regra de `pickup` para a chave.

### 3.4 A separação física (por que a distância final é "0,7 ± 2e-16")

1. A chave **não tem `PhysicsBody`** (`phase_loader.py:252-256` — só `CircleVisual`, `CircleCollider`, `Collectible`). Logo sua massa inversa é `0.0`.
2. Em `PhysicsSystem._resolve_circle_circle` (`engine/physics.py:282-294`): se `overlap = r_a + r_b − distância > 0`, resolve; se `overlap <= 0`, **não faz nada** (não há contato a resolver — e, crucialmente, também não há coleta nesse tick se a distância ficar acima do limiar).
3. Em `_resolve_impulse` (`engine/physics.py:493-510`): `correction = normal * (penetration / total_inverse)`; o agente (`inv_a = 1/massa = 1,0`, `domain/physics_body.py`) recebe `-inv_a * correction` e a chave (`inv_b = 0`) recebe `0`. **O agente absorve 100% da correção**; a chave não se move.
4. Em aritmética exata, após a separação a distância agente–chave seria exatamente `0,7`. Em float64, a cadeia `delta → hypot → normal = delta/d → correction = normal*penetration → posição = posição − correction → hypot` acumula arredondamento de ~1–2 ULP, e o resultado cai **acima ou abaixo** de `0,7` conforme a direção — e é esse sinal que decide a coleta naquele tick, porque `_entities_touch` usa `<=` sem tolerância.

### 3.5 A abertura da porta (regra `has_item → open_door`)

1. A regra vive na própria porta (`examples/key_door_teleport_12x12.py:96-112`): condição `{"type": "has_item", "item_id": "gold-key"}`, ação `{"type": "open_door", "door_entity_id": "block-0007"}`, `once: True`.
2. `ScenarioRuleFactory.build` (`engine/scenario_rules.py:38-41`) traduz `has_item` em `InventoryCondition`; `open_door` em `OpenDoorAction` (`scenario_rules.py:72-75`).
3. `InventoryCondition.evaluate` (`engine/scenario.py:243-251`): verifica apenas `inventory.contains(item_id)` do (primeiro) indivíduo habilitado. **Não há nenhuma verificação de distância, proximidade ou célula.**
4. `OpenDoorAction.execute` (`engine/scenario.py:294-324`): re-verifica o inventário contra `required_key_id` da porta e põe `state.is_open = True`, emitindo `door.opened`. Também **não verifica distância**.
5. Consequência mecânica, confirmada pelo código: **a porta abre no primeiro tick de cenário após a coleta, onde quer que o agente esteja**. Como o cenário roda antes dos objetivos no mesmo tick, a abertura ocorre sempre em `key_tick + 1`.
6. O objetivo `ACTIVATE` (`open-gold-door`, `engine/objectives.py:267-284`) completa-se quando `door.is_open` — também sem proximidade. Ou seja, **toda a cadeia "abrir a porta" é remota por construção**; só "atravessar a porta" e "alcançar B" exigem deslocamento.
7. A porta aberta deixa de bloquear: em `physics.py:132-139`, portas com `is_open` são excluídas da lista de retângulos colidíveis. Atravessar é, portanto, fisicamente possível após a abertura remota.

### 3.6 Chegar à porta, atravessar a porta, alcançar B (três coisas diferentes)

- **Chegar à porta (métrica do runner):** célula ortogonalmente adjacente à porta — `(9,11)` ou `(10,10)` — num tick `>= key_tick` (`examples/key_door_teleport_12x12.py:67`, `DOOR_APPROACH_CELLS`; `run_key_door_teleport_12x12.py:178-184`). Não exige entrar na célula da porta.
- **Atravessar a porta:** entrar na célula `(10,11)` (a porta, depois de aberta, não colide) e sair pelo outro lado. Não há métrica própria para isso no `results.json`; só é observável indiretamente pela lista de células visitadas (`visited_cells_list`).
- **Alcançar B:** `reached_b = (episode.status == "success")` (`run_key_door_teleport_12x12.py:250`), isto é, o grafo de objetivos completo. O objetivo REACH usa `_within_target` (`engine/objectives.py:372-393`): `distância <= 0,45 (raio da zona do goal, `grid_phase.py:614`) + 0,5 (raio do agente) = 0,95`. Por isso é possível vencer **sem pisar na célula (11,11)**: basta estar a menos de 0,95 do centro de B — o que acontece a partir da célula da porta.

---

## 4. Evidências no código (com arquivo:linha)

| # | Evidência | Local |
|---|---|---|
| E1 | `_entities_touch` usa `hypot(...) <= r1 + r2`, sem epsilon | `src/neural_link_game/engine/objectives.py:395-403` |
| E2 | COLLECT: ao tocar, `collected=True`, `inventory.add`, `target.enabled=False`, evento `item.collected` | `src/neural_link_game/engine/objectives.py:244-266` |
| E3 | `_resolve_circle_circle`: só resolve se `overlap > 0`; `normal = delta/distance` | `src/neural_link_game/engine/physics.py:282-294` |
| E4 | `_resolve_impulse`: correção dividida pela massa inversa; chave sem corpo → `inv_b = 0`, agente absorve tudo | `src/neural_link_game/engine/physics.py:493-510` |
| E5 | Ordem do tick: `scenario → physics → objectives` | `src/neural_link_game/engine/episode.py:928-936` |
| E6 | Raio do agente `0,5` (padrão de `create_circle`) | `src/neural_link_game/domain/individual.py:36-49`; spawn em `src/neural_link_game/engine/phase_loader.py:101-112` |
| E7 | Raio da chave `0,2` (`_Block.radius`, ramo `key`) | `src/neural_link_game/service/grid_phase.py:104-115` |
| E8 | Chave sem `PhysicsBody` (só `CircleVisual`, `CircleCollider`, `Collectible`) | `src/neural_link_game/engine/phase_loader.py:252-256` |
| E9 | `InventoryCondition`: só `inventory.contains(item_id)`, sem distância | `src/neural_link_game/engine/scenario.py:243-251` |
| E10 | `OpenDoorAction`: só re-verifica o inventário, sem distância | `src/neural_link_game/engine/scenario.py:294-324` |
| E11 | Regra da porta: `has_item gold-key → open_door block-0007`, `once: True` | `src/neural_link_game/examples/key_door_teleport_12x12.py:96-112` |
| E12 | Portas abertas excluídas dos retângulos colidíveis | `src/neural_link_game/engine/physics.py:132-139` |
| E13 | ACTIVATE completa com `door.is_open`, sem proximidade | `src/neural_link_game/engine/objectives.py:267-284` |
| E14 | REACH: `distância <= 0,45 + 0,5 = 0,95` do centro de B | `src/neural_link_game/engine/objectives.py:372-393`; raio do goal em `src/neural_link_game/service/grid_phase.py:612-614` |
| E15 | Subpassos da física: deslocamento máximo de 0,2 por subpasso; agente a velocidade 1,0 e `dt = 1/60` desloca ~0,017/tick → 1 subpasso por tick em geral | `src/neural_link_game/engine/physics.py:70-92` |
| E16 | Runner: `key_tick` = primeiro tick com a chave desabilitada; `door_open_tick` = primeiro tick com `DoorState.is_open` | `scripts/run_key_door_teleport_12x12.py:449-452` |
| E17 | Runner: `reached_door_with_key` = célula de `DOOR_APPROACH_CELLS` em tick `>= key_tick` | `scripts/run_key_door_teleport_12x12.py:178-184` |
| E18 | Runner: `reached_b = (episode.status == "success")` | `scripts/run_key_door_teleport_12x12.py:250` |
| E19 | O teste do experimento já fixa o comportamento: aproximação ortogonal por 30 ticks não coleta; diagonal coleta | `tests/test_experiment_key_door_teleport_12x12.py:155-190` |

---

## 5. Evidências nos resultados (números reais dos JSONs)

### 5.1 Totais (`results.json`, 21 gerações, 630 indivíduos, parcial 21/35)

| Métrica | Valor |
|---|---|
| `keys_collected` | **5** (0,8% de 630) |
| `doors_opened` | **5** |
| `reached_b` | **1** (`first_b_generation: 0`) |
| `cumulative_coverage_cells` | 127/144 (88,19%) |
| `teleport_uses` | 166 |
| `enemy_deaths` | 0 |

Por geração, `keys_collected` / `doors_opened` / `reached_door_with_key` / `reached_b` (de `results.json:generations`): gen 0 → 1/1/1/1; gen 3 → 1/1/0/0; gen 8 → 1/1/0/0; gen 9 → 1/1/0/0; gen 15 → 1/1/0/0; todas as demais → 0/0/0/0. **Soma de `reached_door_with_key` = 1**, enquanto a soma de `doors_opened` = 5 — os dois contadores medem coisas diferentes (ver §5.3).

### 5.2 Os 5 indivíduos que pegaram a chave (`results-individuals.jsonl`)

| # | Indivíduo | Gen | key_tick | door_open_tick | Δ | reached_door | reached_door_tick | reached_b | score | final_tick | status / reason |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `population-7-individual-001` | 0 | 105 | 106 | +1 | **sim** | 174 | **sim** | 38 | 185 | success / `objectives_completed` |
| 2 | `g3-g2-g1-population-7-individual-006` | 3 | 146 | 147 | +1 | não | — | não | −30 | 397 | failure / `score_floor` |
| 3 | `g8-g7-g6-g5-g4-g3-g2-g1-population-7-individual-022` | 8 | 125 | 126 | +1 | não | — | não | −21 | 420 | failure / `objective_or_agent_failure` |
| 4 | `g9-g8-g7-g6-g5-g4-g3-g2-g1-population-7-individual-027` | 9 | 119 | 120 | +1 | não | — | não | −21 | 420 | failure / `objective_or_agent_failure` |
| 5 | `g15-g14-g13-g12-g11-g10-g9--0fe0471c0cd6-individual-019` | 15 | 208 | 209 | +1 | não | — | não | −30 | 350 | failure / `score_floor` |

Em **todos os 5 casos, `door_open_tick = key_tick + 1` exatamente** — a assinatura da ordem cenário→física→objetivos (§3.2/§3.5). Em todos os 5, os objetivos terminam como `collect-gold-key: completed, open-gold-door: completed` e (só no vencedor) `reach-point-b: completed`. Nenhum indivíduo abriu a porta sem ter a chave (`door_opened=true ∧ key_collected=false`: 0 casos) e nenhum coletor deixou de abrir a porta (`key_collected=true ∧ door_opened=false`: 0 casos).

### 5.3 Os 4 coletores que não chegaram à porta

- Nenhum dos 4 visitou a célula da porta `(10,11)` nem as células de aproximação `(9,11)`/`(10,10)` — `visited_cells_list` não contém nenhuma das três.
- Todos os 4 terminaram `stuck: true` (maior trecho parado de 104 a 142 ticks) e com score negativo; nenhum chegou perto de B.
- O nº 2 usou o teleporte 1 vez; os nº 3 e 4, 3 vezes cada; o nº 5, nenhuma. Ou seja: **abriram a porta à distância e depois ficaram presos/morreram por score longe dela** — a porta aberta não os ajudou, porque atravessá-la exige estar lá.

### 5.4 O vencedor (`population-7-individual-001`, geração 0)

- Cérebro ainda aleatório (geração 0, sem aprendizado): pegou a chave no tick 105, porta abriu no 106, chegou à porta (célula de aproximação `(10,10)`) no tick 174, venceu no tick 185, sem teleporte, sem ficar preso (`stuck_max_run_ticks: 22`).
- Visitou `(6,6)` (chave), `(10,10)` (aproximação), `(10,11)` (célula da porta) — **mas nunca visitou `(11,11)` (B)**. A vitória contou pelo raio de chegada de 0,95 (§3.6). Nenhum dos 630 indivíduos pisou em `(11,11)` (0 visitas).
- É o único dos 630 a visitar a célula da porta `(10,11)`.

### 5.5 Contagem de "quase pegou" — o que os dados permitem e o que não permitem

- Visitaram a célula da chave `(6,6)`: **5 indivíduos — exatamente os 5 coletores**. Visitaram `(6,6)` sem coletar: **0**.
- Visitaram alguma célula de aproximação da porta `(9,11)`/`(10,10)`: 27 indivíduos (a maioria sem a chave, portanto sem abrir nada).
- **Não há, nos JSONs, nenhum registro de trajetória por tick** (só `visited_cells_list` e os ticks dos eventos). Um indivíduo pode ter chegado a menos de 0,7 da chave sem entrar na célula `(6,6)` — por exemplo, parado em `(5,6)` ou `(6,5)` a 0,6 do centro da chave — e isso **não aparece nos dados**. Ver §6.4.

---

## 6. Causa-raiz confirmada ou hipótese ainda não confirmada

### 6.1 O defeito `0.7000000000000002` — **CONFIRMADO**

Demonstração numérica (script isolado `/tmp/forense_f4_separacao.py`, reproduzindo `Vector2` real, `_resolve_circle_circle` e `_resolve_impulse` com raios 0,5 + 0,2; e script `/tmp/forense_f4_engine.py`, com o motor real — `build_phase` + `PhaseLoader` + `PhysicsSystem.update` + `ObjectiveSystem.update`):

| Aproximação | Distância após a separação (motor real) | Coleta |
|---|---|---|
| Ortogonal leste/oeste/norte/sul | `0.7000000000000002` | **não** (4/4 direções) |
| Diagonal 45° (sudoeste e nordeste) | `0.6999999999999998` | **sim** (2/2) |
| Diagonal 30° / 60° | `0.7000000000000001` / `0.7000000000000005` | **não** |

Detalhes da demonstração:

- O valor exato do relatório, `0.7000000000000002`, foi **reproduzido** nas 4 direções ortogonais, para todas as penetrações testadas (0,1; 0,05; 0,01; 0,001; 0,0001; 1e-9) — o resultado **não depende da penetração**, só da direção/geometria.
- Varredura fina (2.000 penetrações de 0,0005 a 1,0): ortogonal leste **falha 2.000/2.000**; diagonal 45° falha **1/2.000**. O mecanismo é, portanto, sistemático no eixo e quase sempre favorável a 45°.
- No motor real, o agente colocado a 0,6 da chave nas 4 direções ortogonais termina a `0.7000000000000002`, com `coletada=False`, inventário vazio e chave habilitada; na diagonal 45°, termina a `0.6999999999998`, com `coletada=True`, `gold-key` no inventário e chave desabilitada.
- O teste do experimento já fixa esse comportamento (`tests/test_experiment_key_door_teleport_12x12.py:175-190`): 30 ticks empurrando em linha reta para leste a partir de `(5.5, 5.5)` nunca coletam; a aproximação diagonal coleta. Os 4 testes de chave/porta selecionados passam no worktree (`pytest -k "key_collection or door_blocks or door_rule"` → `4 passed`).

**Causa-raiz (CONFIRMADO):** a coleta exige `distância <= 0,7` **depois** que a física separa os corpos até exatamente `0,7` (em aritmética exata). Como a separação é feita em float64 sem tolerância em nenhum dos dois lados — nem na física (que separa até o limite exato), nem em `_entities_touch` (que compara com `<=` sem epsilon) —, a coleta no limite vira uma loteria de arredondamento de ±2 ULP decidida pela direção de aproximação. A geometria é de medida nula: só há coleta quando o arredondamento cai para baixo de `0,7` (ou quando o agente chega com sobreposição suficiente para que a distância *antes* da separação já... — não: a separação sempre ocorre antes da avaliação; ver §6.2).

### 6.2 A chave pode ficar permanentemente inalcançável? — **CONFIRMADO para aproximação axial sustentada; PROVÁVEL como mecanismo geral, NÃO CONFIRMADO para trajetórias reais arbitrárias**

- **CONFIRMADO (caso idealizado):** um agente que empurra a chave em linha reta pelos eixos, tick após tick, nunca coleta: a cada tick a física o devolve a `0.7000000000000002` e `_entities_touch` falha. É exatamente o que o teste `test_key_collection_cardinal_approach_is_blocked_at_the_touch_boundary` fixa (30 ticks sem coleta) e o que a varredura 2.000/2.000 mostra. Nesse regime, "falha para sempre" é literal.
- **PROVÁVEL (trajetórias reais):** cérebros reais emitem ações contínuas `(x, y)`; a direção de aproximação quase nunca é exatamente axial, e a posição do agente acumula arredondamentos próprios a cada tick. Cada tick em contato é uma nova tentativa com uma geometria ligeiramente diferente, então um agente que persiste empurrando a chave tem, em tese, chances repetidas de cair no lado favorável do arredondamento. Mas a taxa de sucesso por tick não foi medida (não há trajetória por tick nos dados) e o viés é estruturalmente contra o agente: a separação mira o limite exato, então ~metade das geometrias (ou mais, conforme a direção predominante) falha.
- **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS:** quantos indivíduos "quase pegaram" (chegaram perto sem coletar). A afirmação do relatório final — "o número real de 'quase pegou' é maior que 5" (`RELATORIO-FINAL.md:135`) — **não tem suporte nos JSONs**: só 5 indivíduos visitaram a célula `(6,6)` e todos os 5 coletaram (§5.5). É plausível (um agente pode rondar a chave nas células vizinhas), mas não é demonstrável sem as trajetórias por tick, que não foram persistidas. O relatório também diz "a coleta falha para sempre" (`RELATORIO-FINAL.md:135`); essa formulação é correta para a aproximação axial sustentada, mas superlativa para trajetórias reais — ver o parágrafo anterior.

### 6.3 `has_item → open_door` remoto — mecânica **CONFIRMADO**; intenção **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS**

- **CONFIRMADO:** a porta abre sem nenhuma condição de proximidade (E9/E10/E11), sempre em `key_tick + 1` (5/5 casos, §5.2), e o objetivo ACTIVATE completa-se remotamente (E13). A métrica "porta aberta" = 5 **não** mede chegada à porta; a métrica correta de chegada é `reached_door_with_key` = 1.
- **NÃO VERIFICÁVEL (intenção):** nenhum documento do cenário declara "a porta só abre se o agente estiver perto dela". O que existe:
  - *Indício de que a abertura remota diverge do pretendido:* o docstring do cenário diz "levar até a porta e abrir" e "D porta (abre só com a chave)"; a descrição do objetivo é "Abrir a porta do cômodo de B com a chave"; a pergunta do experimento é "Pegam a chave, abrem a porta e chegam em B?" — todas formuladas como sequência espacial. O próprio relatório final corrige a leitura ("a porta abre automaticamente no momento em que a chave é pega, mesmo longe dela", `RELATORIO-FINAL.md:113`) e o runner cria uma métrica separada (`reached_door_with_key`) justamente porque "porta aberta" não significa "chegou na porta".
  - *Indício em sentido contrário:* a regra foi escrita deliberadamente como `has_item`-puro — o motor oferece `ProximityCondition` (`engine/scenario.py:229-241`) e o autor não a usou; a regra é `once: True` e o `OpenDoorAction` re-verifica a chave, mostrando cuidado com a condição de posse, mas não com a de posição. Nada indica erro de digitação: a semântica implementada é exatamente a semântica declarada na regra.
  - **Veredicto:** a divergência entre "abrir a porta" e "atravessar a porta" é um fato do código e dos dados; se ela é um *defeito do cenário* ou uma *decisão de desenho* (abrir à distância como "destrancar"), só o autor do cenário pode dizer. Não se pode afirmar intenção a partir do código.
- **REFUTADO:** a hipótese de que a porta abriria sem a chave (por bug de condição): `InventoryCondition` + `OpenDoorAction` verificam o inventário duas vezes, e nos dados 0 indivíduos abriram a porta sem coletar.

### 6.4 Outras hipóteses avaliadas

| Hipótese | Veredicto |
|---|---|
| A coleta falha porque o agente não tem objetivo COLLECT declarado | **REFUTADO** — o cenário declara `collect-gold-key` (`examples/...:198-224`); os 5 coletores completaram o objetivo |
| A chave é coletada por outro sistema (ex.: `CarrySystem`/zona) que competiria com o COLLECT | **REFUTADO** — único caminho é o ramo COLLECT de `ObjectiveSystem`; `CarrySystem` exige `Carryable`; a chave não tem zona |
| A física empurra a chave para longe, tornando-a inalcançável | **REFUTADO** — a chave não tem `PhysicsBody` e nunca se move na separação (E8, E4) |
| A porta não abre porque a regra `once` já disparou antes | **REFUTADO** — `once` só dispara após a condição ser verdadeira; 5/5 coletores abriram a porta |
| Os 4 não-vencedores falharam por não conseguirem atravessar a porta fechada | **REFUTADO** — a porta estava aberta para os 4 (desde `key_tick+1`); eles nunca chegaram perto dela (não visitaram `(9,11)`, `(10,10)` nem `(10,11)`) |
| O vencedor venceu por aprendizado | **REFUTADO** — geração 0, cérebro aleatório; é o único vencedor e o único a visitar `(10,11)` |
| O baixo número de chaves (5) prova, sozinho, o defeito numérico | **NÃO CONFIRMADO** — o defeito é real no código (§6.1), mas os dados não registram quase-coletas (§6.2); a taxa de 5/630 também reflete exploração (só 5 visitaram `(6,6)`), inimigos, armadilhas e score_floor. O defeito é uma causa contribuinte demonstrada no código, não a causa quantificada do total |

---

## 7. Impacto no experimento

1. **A métrica "porta aberta" (5) é enganosa como medida de progresso espacial.** Ela mede posse da chave + 1 tick, não navegação até a porta. A leitura correta do funil é: **5 coletaram → 5 destrancaram (remoto) → 1 chegou à porta → 1 atravessou → 1 alcançou B**. O relatório final já faz essa correção (`RELATORIO-FINAL.md:113,137`); o `results.json` mantém os dois contadores separados, o que é correto — o risco está só na leitura da tabela ("porta = 5") sem a nota.
2. **O defeito numérico enviesa a taxa de coleta para baixo, em magnitude desconhecida.** É certo que ele elimina coletas em aproximação axial sustentada (§6.1); é incerto quanto ele custou no experimento real, porque não há trajetórias por tick para contar quase-coletas (§6.2). A taxa observada de 5/630 (0,8%) mistura esse defeito com exploração incompleta (só 5 indivíduos sequer visitaram `(6,6)`), inimigos, armadilhas e o piso de score.
3. **A abertura remota esvazia parcialmente a pergunta "abrem a porta?".** Como destrancar não exige ir até a porta, o experimento não testou "levar a chave até a porta" — testou "pegar a chave" e, separadamente, "navegar até a porta depois de tê-la". Os 4 coletores que falharam mostram que a segunda parte é o gargalo real (ficaram presos longe da porta com ela já aberta).
4. **A vitória é um artefato de raio, não de precisão de navegação.** O vencedor nunca pisou em `(11,11)`; venceu a 0,95 do centro de B a partir da célula da porta. Isso não invalida a vitória (é a regra do motor), mas significa que "chegar em B" no experimento tolera parar na porta.
5. **A única vitória veio de um cérebro aleatório (geração 0).** Não há sinal de aprendizado no funil chave→porta→B: as coletas das gerações 3, 8, 9 e 15 não progrediram até a porta. Com o funil tão estreito (5 coletas em 630), 21 gerações não bastam para distinguir "não aprendeu" de "não teve chance".

---

## 8. Impacto potencial no projeto

1. **O padrão é sistêmico, não específico da chave.** Qualquer objetivo COLLECT de um item circular contra um agente circular cai no mesmo limite exato: a física separa até `r1 + r2` e `_entities_touch` compara com `<=` sem tolerância. O mesmo padrão `<=` sem epsilon existe em `_within_target` (REACH, `objectives.py:393`) e nas condições de proximidade (`objectives.py:334`, `scenario.py:241`). O REACH de B só não mordeu aqui porque o raio de chegada (0,95) é folgado em relação à geometria; um alvo com raio justo sofreria o mesmo problema.
2. **A correção ingênua tem dois lados possíveis** (a investigar, não a aplicar aqui): tolerância epsilon em `_entities_touch` (ex.: `<= r1 + r2 + 1e-9`), ou separar até ligeiramente *dentro* do limite, ou coletar no momento da detecção de sobreposição (antes da separação). Cada uma muda a semântica de "tocar" e precisa de teste de regressão — o teste `test_key_collection_cardinal_approach_is_blocked_at_the_touch_boundary` hoje **fixa o comportamento defeituoso** e teria de ser atualizado junto com qualquer correção (ele próprio diz isso no docstring).
3. **Regras `has_item` sem proximidade são uma armadilha de desenho.** O motor oferece `ProximityCondition`, mas nada obriga o autor do cenário a combiná-la com `has_item`. Cenários futuros que pretendam "usar o item no local" precisam declarar a conjunção explicitamente (ou o motor precisa de uma condição composta documentada). Sem isso, qualquer cenário de "levar X até Y" mede destrancar, não deslocamento.
4. **Métricas de funil devem separar "destrancar" de "chegar".** O runner deste experimento já o faz (`door_opened` vs `reached_door_with_key`); a lição é manter essa separação em experimentos futuros e nunca colapsar as duas colunas numa só.
5. **Persistir trajetórias (ou ao menos a distância mínima à chave por indivíduo) é necessário para quantificar quase-coletas.** Sem isso, defeitos de fronteira como este são demonstráveis no código mas não quantificáveis nos dados — exatamente a situação deste módulo (§6.2).

---

## 9. Como reproduzir (comandos/leitura, scripts isolados em /tmp, sem modificar nada)

Worktree de leitura: `~/workspace/nlg-experimento-12x12` (não modificar; `git status` deve permanecer com apenas os arquivos do experimento já presentes como não rastreados). Venv: `~/workspace/nlg-musa-venv/bin/python` e `pytest`.

### 9.1 Reprodução puramente numérica (sem o motor)

```bash
~/workspace/nlg-musa-venv/bin/python /tmp/forense_f4_separacao.py
```

Script: `/tmp/forense_f4_separacao.py`. Reproduz `_resolve_circle_circle` + `_resolve_impulse` com os `Vector2` reais e raios 0,5 + 0,2, para aproximações ortogonais e diagonais e 2.000 penetrações. Saída esperada: ortogonal → `0.7000000000000002`, `toque=False`, **2.000/2.000 falhas**; diagonal 45° → `0.6999999999999998`, `toque=True`, 1/2.000 falhas.

### 9.2 Reprodução com o motor real (sem rodar o experimento)

```bash
~/workspace/nlg-musa-venv/bin/python /tmp/forense_f4_engine.py
```

Script: `/tmp/forense_f4_engine.py`. Monta a fase com `build_phase()`, carrega com `PhaseLoader().load(..., spawn_individual=True)`, teletransporta o agente para 0,6 da chave em 8 direções e executa `PhysicsSystem.update` → `ObjectiveSystem.update` (a ordem real do tick). Saída esperada: raios `0.5` / `0.2`; ortogonais → distância `0.7000000000000002`, `coletada=False`; diagonal 45° → `0.6999999999999998`, `coletada=True`, `gold-key` no inventário, chave desabilitada. (O script usa `issue_evaluator_authorization()`, a mesma capability que `Episode` usa, porque `ObjectiveSystem.update` emite eventos `MISSION_SECRET`.)

### 9.3 Testes isolados do experimento (curtos, determinísticos)

```bash
cd ~/workspace/nlg-experimento-12x12
PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/pytest tests/test_experiment_key_door_teleport_12x12.py -q -k "key_collection or door_blocks or door_rule"
```

Resultado obtido nesta investigação: **`4 passed`** (coleta diagonal; bloqueio cardinal por 30 ticks; porta bloqueia sem chave e abre com chave; regra exige o mesmo `key_id`). Não rodar a suíte completa (fora do escopo desta frente).

### 9.4 Rechecagem dos números nos JSONs

```bash
python3 -c "
import json
rows=[json.loads(l) for l in open('/home/hatch/workspace/experimento-chave-teleporte-12x12/results-individuals.jsonl')]
print('coletores:', sum(r['key_collected'] for r in rows))
print('portas abertas:', sum(r['door_opened'] for r in rows))
print('chegadas a porta c/ chave:', sum(r['reached_door_with_key'] for r in rows))
print('B:', sum(r['reached_b'] for r in rows))
print('visitaram (6,6) sem coletar:', sum(1 for r in rows if '6,6' in r['visited_cells_list'] and not r['key_collected']))
print('visitaram (11,11):', sum(1 for r in rows if '11,11' in r['visited_cells_list']))
for r in rows:
    if r['key_collected']:
        print(r['member_id'], 'key_tick', r['key_tick'], 'door_open_tick', r['door_open_tick'])
"
```

### 9.5 Leitura direta dos pontos-chave

```bash
grep -n "_entities_touch" -A 8 ~/workspace/nlg-experimento-12x12/src/neural_link_game/engine/objectives.py
grep -n "_resolve_circle_circle" -A 12 ~/workspace/nlg-experimento-12x12/src/neural_link_game/engine/physics.py
sed -n '928,936p' ~/workspace/nlg-experimento-12x12/src/neural_link_game/engine/episode.py
sed -n '243,251p;294,324p' ~/workspace/nlg-experimento-12x12/src/neural_link_game/engine/scenario.py
```

---

## 10. O que precisa ser investigado ou corrigido posteriormente

1. **Decidir a correção do limite de coleta** (não aplicada aqui): epsilon em `_entities_touch`, separação até dentro do limite, ou coleta na detecção de sobreposição. Exige atualizar o teste que hoje fixa o comportamento defeituoso (`test_key_collection_cardinal_approach_is_blocked_at_the_touch_boundary`) e medir regressão nos demais objetivos COLLECT/REACH. — *Correção pendente, fora do escopo desta frente.*
2. **Decidir com o autor do cenário se a abertura remota é pretendida.** Se não for, a regra da porta precisa de uma condição de proximidade (ex.: `ProximityCondition` à porta combinada com `has_item`) — o que muda a semântica do objetivo ACTIVATE e invalida a comparação com os números deste experimento (5 portas abertas passariam a ser contadas só com chegada). — *Decisão pendente do autor; NÃO VERIFICÁVEL por esta frente.*
3. **Re-rodar o experimento com persistência de trajetória** (ou ao menos distância mínima agente–chave por indivíduo e por tick) para quantificar quase-coletas e medir o custo real do defeito numérico. Sem isso, a afirmação "quase pegou > 5" continua sem suporte. — *Investigação futura; exige nova execução, fora do escopo.*
4. **Verificar se o mesmo limite exato morde o REACH em cenários com raio justo** (ex.: alvo com zona pequena e agente grande) e nas condições `proximity` — mesmo padrão `<=` sem epsilon. — *Investigação futura.*
5. **Avaliar o gargalo pós-coleta:** 4/5 coletores ficaram presos longe da porta com ela aberta (score_floor / falha de objetivo). Isso é pergunta para a frente de navegação/travamento, não para esta — mas o funil mostra que, mesmo corrigida a coleta, o experimento precisa entender por que ninguém volta à porta. — *Encaminhar à frente competente.*
6. **Registrar a divergência de HEAD** (§2.1): o worktree local tem a branch do experimento apontando para `04fd932d` e os arquivos do experimento como não rastreados, enquanto `origin/experiment/...` está em `e9843de9`. Não afeta esta investigação (conteúdo idêntico), mas deve ser alinhado antes de qualquer trabalho que dependa do HEAD da branch. — *Verificação de repositório pendente.*

---

## Resumo dos veredictos

- **Defeito `0.7000000000000002`: CONFIRMADO.** Raios reais 0,5 (agente) + 0,2 (chave) = 0,7; a física separa até o limite exato e `_entities_touch` compara com `<=` sem tolerância. Reproduzido com o valor exato nas 4 direções ortogonais (2.000/2.000 falhas na varredura) e com o motor real (ortogonal falha, diagonal 45° coleta a `0.6999999999998`). O teste do experimento já fixa esse comportamento e passa.
- **`has_item → open_door`: mecânica CONFIRMADA como remota** — sem nenhuma condição de proximidade em `InventoryCondition` nem em `OpenDoorAction`; a porta abre sempre em `key_tick + 1` (5/5 casos). **Intenção NÃO VERIFICÁVEL:** o cenário não declara requisito de proximidade; há indícios textuais de que a sequência pretendida era espacial ("levar até a porta e abrir"), mas a regra escrita é deliberadamente `has_item`-pura. Só o autor pode decidir se é defeito ou desenho.
- **Causas-raiz prioritárias:** (1) coleta no limite exato sem tolerância — o agente só coleta quando o arredondamento float64 cai abaixo de 0,7; (2) abertura remota da porta, que faz "porta aberta" (5) não medir "chegou à porta" (1); (3) gargalo pós-coleta — 4/5 coletores ficaram presos longe da porta já aberta.
- **Funil correto:** 5 coletaram → 5 destrancaram (remoto) → 1 chegou à porta → 1 atravessou → 1 alcançou B (geração 0, cérebro aleatório, sem pisar em `(11,11)` — vitória pelo raio de chegada de 0,95).
- **Arquivo deste módulo:** `~/workspace/investigacao-forense-12x12/modulo-04-chave-porta.md`
