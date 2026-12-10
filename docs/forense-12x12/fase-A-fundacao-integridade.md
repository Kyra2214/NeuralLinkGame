# Fase A — Fundação e Integridade (missão pós-forense 12×12)

**Data:** 2026-12-09 · **Repositório:** Kyra2214/NeuralLinkGame
**Branch:** `fix/forense-12x12-implementacao-2026-12-09` (base: main `04fd932d`)
**Base de evidência:** `~/workspace/investigacao-forense-12x12/` (relatório consolidado
e módulos 01, 03, 04, 06, 07, 08) + `REGRAS_DO_PROJETO.md`.
**Natureza:** implementação dos itens P0-2, P0-3, P0-4 (parcial) e do diagnóstico de
estagnação da lista priorizada do relatório consolidado (§3). Nada fora do escopo
da Fase A foi alterado: sem mudança de critério de seleção, sem canal
conhecimento→decisão, sem punição nova, sem alteração de cenário.

## Estado das entregas

| Item | Entrega | Estado |
|---|---|---|
| 1. Ciclo de vida após morte | Correção centralizada + testes | **Implementado · Testado · Validado em integração** |
| 2. Precisão numérica na coleta | Tolerância 1e-9 em `_entities_touch` + testes | **Implementado · Testado · Validado em integração** |
| 3. Identidade canônica das descobertas | Identidade semântica 1×1 + testes | **Implementado · Testado · Validado em integração** |
| 4. Estagnação | Diagnóstico + sinal observável (sem punição) | **Implementado (instrumentação) · Testado** — nenhuma mudança de comportamento; **Pendente** decisão de limiares/uso na Fase C |

"Validado em integração" aqui significa: reproduções isoladas antes/depois +
testes focados + suíte completa na branch (ver §6). O experimento 12×12 NÃO foi
re-rodado nesta fase.

---

## 1. Ciclo de vida após morte — CONFIRMADO, defeito do motor, geral

### Causa raiz

Ordem fixa dentro de `EpisodeRunner.step()` (`engine/episode.py`):

```
scenario.update()   # a armadilha dispara pela 3ª vez; entity.died emitido (pendente)
physics.update()
objectives.update() # lê world.recent_events — ainda os eventos do tick N-1
world.finish_step() # só aqui os pendentes viram _recent_events
score_tracker.consume()  # vê entity.died: -1, metrics.deaths = 1
```

`ObjectiveSystem.update()` (`engine/objectives.py`) só falha a fase ao ver
`entity.died` em `recent_events` — no tick N ele ainda não está lá. O
`ScoreTracker`, que roda depois de `finish_step`, vê a morte no mesmo tick e
`PopulationMember.status` (`evolution/population.py`) devolve `"dead"` sempre
que `metrics.deaths > 0`, **antes** de consultar o episódio. O membro sai de
`active_members` no mesmo tick; nenhum loop oficial (`PopulationRunner.run_batch`,
`LiveRunService.advance`, `ExperimentLifecycle.step`) volta a pisar nele; o
tick N+1 nunca acontece; o episódio fica `"running"` para sempre e
`complete_generation` levanta
`RuntimeError("Todos os episódios precisam terminar antes do ranking.")`
(`evolution/evaluation.py`).

Reproduzido antes da correção (script isolado, fase 8×8 com armadilha, 3
acionamentos): no tick da morte, `episode.status=running`,
`member.status=dead`, `active_members=()`, `evaluate` → `RuntimeError`.
O contorno do runner do experimento (passos extras manuais) mascara o defeito;
a correção é no motor/fluxo oficial.

### Correção (centralizada, sem exceções por módulo)

- **Novo `ObjectiveSystem.finalize_pending_death(world)`**
  (`engine/objectives.py`): verifica `entity.died` do agente nos eventos
  recentes (mesma leitura autorizada de `update`) e, se a fase ainda está
  `"running"`, falha com `agent_died`. Retorna `True` se finalizou.
  - **Morte processada uma única vez:** depois de `_fail`, `phase_state`
    deixa de ser `"running"` e chamadas seguintes são não-op.
  - **Vitória no mesmo tick preservada:** se `update` já decidiu `"won"`
    antes da morte ficar visível, nada é finalizado aqui (a vitória foi
    decidida pela ordem existente cenário→física→objetivos).
  - **Nenhuma duplicação de evento de encerramento:** `phase.failed` é
    emitido uma única vez por `_fail` (testado: exatamente 1 no registro).
- **`EpisodeRunner.step()`** (`engine/episode.py`): chama
  `finalize_pending_death` logo após `world.finish_step()`. Se houve morte,
  despacha os eventos reportados (`world.dispatch_reported_events`, sem
  consumir) para que o `phase.failed` entre no registro do tick.
  - Detalhe que quase virou regressão: a primeira versão chamava
    `_dispatch_reported_events()` (que consome no `ScoreTracker`).
    `ScoreTracker.consume` deduz por sequência de evento — consumir o
    `phase.failed` (sequência maior) primeiro faria o `entity.died`
    (sequência menor) ser ignorado pelo consumo principal, e a morte
    perderia o −1 e o `metrics.deaths`. A versão final despacha sem
    consumir; o consumo principal, logo depois, conta a morte exatamente
    uma vez (score −1, `deaths == 1`).
- **`ManualPhaseSession.step()`** (`engine/objectives.py`): mesma
  finalização após `finish_step` — a corrida existia também no fluxo manual.

### O que NÃO mudou (decisão documentada)

- `PopulationMember.status` continua devolvendo `"dead"` quando
  `deaths > 0`, mesmo com o episódio em `"failure"`. É a semântica
  pré-existente (`dead_members` vs `failed_members`); o par terminal
  consistente agora é `member.status == "dead"` + `episode.status ==
  "failure"` (antes: `"dead"` + `"running"`). Alterar o `status` do
  membro mudaria `summary()` e testes existentes sem necessidade.
- Nenhuma ação, recompensa ou decisão neural ocorre após a morte: o membro
  sai de `active_members` com o episódio encerrado; `step()` retorna
  `False` e congela o tick; o histórico é registrado uma única vez
  (`_record_finished` + flag `episode_recorded`).

### Testes

`tests/test_fase_a_fundacao_integridade.py`:
`test_death_by_trap_ends_episode_in_the_same_tick`,
`test_no_action_reward_or_decision_after_death`,
`test_death_is_finalized_once_and_recorded_once`,
`test_dead_member_is_consistent_and_generation_completes`
(população real via `PopulationFactory`, `run_batch` com `all_finished`,
`evaluate` e `complete_generation` sem `RuntimeError`),
`test_manual_session_finalizes_death_in_the_same_tick`.

---

## 2. Precisão numérica na coleta — CONFIRMADO, 2.000/2.000 falhas ortogonais

### Causa raiz

`_entities_touch` (`engine/objectives.py`) usava
`hypot(...) <= r1 + r2` sem tolerância. A chave não tem `PhysicsBody`, então
na separação círculo–círculo o agente absorve 100% da correção e a chave não
se move; em aritmética exata a distância final seria 0,7, mas em float64 cai
em `0.7000000000000002` (ortogonal) ou `0.6999999999999998` (diagonal 45°).
A coleta no limite virava loteria de arredondamento decidida pela direção.

Reproduzido antes da correção: agente a oeste da chave, 30 ticks para leste
→ distância final `0.7000000000000002`, COLLECT continua `ACTIVE`, chave
habilitada.

### Correção

- **`_TOUCH_EPSILON = 1e-9`** em `objectives.py`, somado ao limite de
  `_entities_touch`. 1e-9 cobre o erro observado (2 ULP ≈ 2e-16) com folga
  de ~5.000× e continua ordens de magnitude abaixo de qualquer distância de
  jogo (passo 0,1/tick, parede ≥ 1,0 unidade). Não permite coleta através
  de obstáculo, fora do alcance real, através de parede nem de objeto
  inacessível — só absorve o ruído float64 do limite exato.
- O teste do experimento que fixava o bug como comportamento esperado
  (`test_key_collection_cardinal_approach_is_blocked_at_the_touch_boundary`,
  branch `experiment/key-door-teleport-12x12-2026-12-09`) **não foi alterado
  nesta branch** — ele não existe nela. Ele é superseded por
  `test_key_collection_cardinal_approach_collects_at_touch_boundary` neste
  arquivo de testes (a coleta ortogonal passa a funcionar). **Pendente:**
  atualizar o teste original na branch do experimento antes de re-rodar o
  experimento contra o motor corrigido (ele falhará contra o motor novo,
  por desenho — o próprio docstring dele prevê a atualização).

### Testes

Coleta ortogonal (30 ticks para leste → `COMPLETED`, chave desabilitada,
`gold-key` no inventário), coleta diagonal, limites unitários de
`_entities_touch` (0.7000000000000002 e 0.7000000001 tocam; 0.700001 e 0,71
não tocam; sobreposição toca; fallback sem colisor 0,35+0,35 com a mesma
tolerância), sem coleta a 0,71, sem coleta através de parede (60 ticks
empurrando, agente não atravessa a parede, chave habilitada).

### Fora de escopo (identificado, não alterado)

O mesmo padrão `<=` sem epsilon existe em `_within_target` (REACH) e nas
condições de proximidade (`objectives.py`, `scenario.py`) — o REACH de B só
não mordeu no experimento porque o raio de chegada (0,95) é folgado. Fica
como pendência de investigação (forense módulo 04 §10 item 4).

---

## 3. Identidade canônica das descobertas — CONFIRMADO

### Causa raiz

A unidade premiada era a **minicélula** da grade fina 120×120
(`world_to_cell`, `MINI_GRID_SUBDIVISIONS = 10`): o relatório espacial
(`episode.py`, `report_discovery(f"spatial-cell:{x}:{y}")`) usava a
minicélula como `discovery_id`, e `_record_identity`
(`memory/collective_memory.py`) trata `spatial-cell:*` como fato global —
uma minicélula = um registro = um claim de +2. No experimento, o indivíduo
010 fez **106 descobertas em apenas 12 células 12×12** (score 142) andando
em linha reta pela coluna 0.

Reproduzido antes da correção: dois agentes varrendo as mesmas 9 minicélulas
de uma célula semântica → **9 registros espaciais distintos + 9 claims de +2**.
Depois da correção: **1 registro (`spatial-cell:5:5`) + 1 claim**.

### Correção

- **`spatial_grid.py`**: novos `world_to_grid_cell(x, y)` e
  `minicell_to_grid_cell(cell)` — a célula semântica 1×1 do mundo. A
  minicélula continua sendo a unidade de movimento e do mapa individual.
- **`episode.py`**: o relatório espacial usa a célula semântica como
  identidade (`spatial-cell:{sx}:{sy}`); `consequence.cell` e
  `previous_cell` passam a ser semânticos. O relato continua disparando a
  cada entrada de minicélula (o re-relato como `known` não foi alterado —
  ver pendências).
- **Portão de segredo semântico** (`_secret_semantic_cells()`): a célula
  semântica que contém um alvo de objetivo é secreta para descobertas.
  Necessário porque, com a identidade semântica, publicar a célula de B a
  revelaria na granularidade da descoberta — inclusive no tick da vitória,
  quando o agente entra na célula de B e o episódio é vencido no mesmo
  passo. A visita em si continua na experiência do próprio indivíduo
  (`ExperienceStep`/`learning_memory`), que não passa por aqui; o mapa
  individual e as ofertas de chat continuam com o portão por minicélula
  (`_secret_cells()`), inalterados.
- **Digest opaco preservado (módulo 21):** o bus continua carregando
  `discovery-ref:<sha256 da identidade>[:16]` — agora do id semântico.
  Estável por célula, opaco, sem coordenada em claro. A célula de B nunca
  é relatada, então seu digest nunca aparece.

### Testes

Mapeamento minicélula→semântica; mesma célula semântica paga 1× (2 agentes,
9 minicélulas → 1 registro + 1 claim de +2 ao primeiro observador); células
distintas pagam 1× cada; mapa individual mantém granularidade de minicélula;
digest no bus opaco e estável por célula (e diferente entre células);
célula semântica de B nunca registrada numa corrida vitoriosa
(`spatial-cell:30:200` ausente, `spatial-cell:10:200` presente, minicélula
de B fora do mapa individual).

### Pendências (não alteradas nesta fase)

- **Re-relato espacial:** o relato ainda dispara a cada entrada de
  minicélula (agora com o mesmo id semântico → `discovery.known`, sem novo
  registro). Os 87.261 eventos `known` do experimento e o custo de escrita
  no SQLite por reentrada continuam — é o item P3-1 do relatório
  consolidado (loteamento), fora da Fase A.
- **Claims órfãos entre gerações e recompensa 100% tardia:** inalterados.
  A identidade semântica reduz o universo de registros (144 por fase, não
  14.400), mas a validação por 2 fontes, o pagamento tardio em
  `complete_generation` e os claims órfãos seguem como antes — dependem da
  decisão de critério de seleção (P0-1, fora da Fase A).

---

## 4. Estagnação — diagnóstico + instrumentação mínima (sem punição)

### Diagnóstico (causa raiz, com evidência)

O agente **não pode perceber que está preso**, por construção:

- A observação é instantânea (23 entradas: sensores + nada mais, com as
  flags desligadas no experimento); o cérebro é feedforward, sem estado
  entre ticks (`brain.py: decide() = forward()`); não há sensor de
  progresso/estagnação, nem score, tick ou contador de parado na observação.
- Os únicos sinais de estagnação existentes são **de score, invisíveis ao
  cérebro**: inatividade −50 (`episode.py`, 10 ticks com deslocamento
  < 1e-4 e sem interação relevante) e pressão de exploração −10
  (`ExplorationPressureTracker`, sem descoberta validada). A D9
  (`aimless_repetition`, `planning.py`) só existe com planejamento
  contextual ligado — desligado no experimento. A penalidade de −30 por
  repetição de célula está suspensa (`scoring.py` levanta `RuntimeError`).
- A física não prende: a resolução de contato empurra o agente para fora e
  preserva a componente tangencial (deslize); não há atrito de estado, cola
  ou canto geométrico. O travamento é decisão repetitiva do cérebro — o
  padrão dominante no experimento foi pressionar obstáculo (119 indivíduos
  com colisão em todos os ticks; 26 sem sair de `(0,0)`).

**Distinções observáveis** (o que o episódio consegue medir sem inferir
intenção — e o que não consegue):

| Situação | Observável? | Como se distingue |
|---|---|---|
| Espera intencional | Não (intenção) | Ação nula + sem deslocamento — idêntica a observar, planejar sem plano declarado, ou não decidir nada útil |
| Observação | Não (intenção) | Idem acima; sem ação de "observar" nem sensor de atenção |
| Planejamento | Parcial | Só com planejamento contextual ligado (`planning_summary`); desligado, indistinguível de espera |
| Interação sem deslocamento | Sim | Evento `item.collected`/`door.opened`/`entity.activated`/`objective.completed` no tick |
| Tentativa repetida sem resultado | Sim (fato) | Mesma ação, sem troca de célula, entradas repetidas na célula (`_cell_entry_counts`) |
| Colisão contínua com obstáculo | Sim | `collision.resolved` com o agente em ticks seguidos + ação não-nula + deslocamento ~0 |
| Repetição improdutiva | Parcial | D9 (`aimless_repetition`) só com planejamento ligado; sem ele, só o fato (repetição de célula/ação) |
| Ausência de decisão útil | Não (intenção) | Fato observável é só "ação nula sem interação" — a utilidade da decisão não é mensurável de fora |

**Furo da inatividade — CONFIRMADO com evidência nova (sonda nesta fase):**
deslocamento ≥ 1e-4 conta como atividade. Empurrar a parede **em linha
reta** dá deslocamento exatamente 0,0 e a penalidade −50 dispara aos 10
ticks (30 ticks → score −50). Empurrar a parede **na diagonal** desliza
ao longo dela (0,0707/tick, 30 colisões em 30 ticks) e conta como
atividade: 30 ticks, `stationary_steps == 0`, score 0. É o mecanismo por
trás de "presos vivem mais que os não-presos" (259 vs 184 ticks): agitação
local sem progresso de célula evita o −50. **Nada foi mudado aqui:** fechar
o furo (definir atividade por troca de célula) mudaria quando o −50 se
aplica — é mudança de punição, fora da Fase A. Fica registrado como
pendência com evidência (ver abaixo).

**Conclusão da investigação:** nada muda em comportamento nesta fase além
do diagnóstico e da instrumentação. O sistema aprende com consequências;
nenhuma punição automática foi implementada e nenhum deslocamento é exigido.

### Instrumentação mínima

- **`EpisodeRunner.stagnation_signal`** (somente leitura, `engine/episode.py`):
  `kind` + contadores brutos do último tick e do histórico curto.
  - `moving` — deslocou-se e trocou de célula semântica recentemente.
  - `moving_without_progress` — desloca-se mas está há ≥ 20 ticks na mesma
    célula 1×1 (atravessar uma célula a 0,1/tick leva no máximo ~15 ticks
    na diagonal; 20 é o limite conservador).
  - `interacting` — sem deslocamento, com interação relevante no último tick.
  - `pushing_obstacle` — ação não-nula, sem deslocamento, colisão em ticks
    seguidos.
  - `idle` — ação nula e sem deslocamento (espera/observação/ausência de
    decisão útil — indistinguíveis).
  - `stationary` — ação não-nula, sem deslocamento e sem colisão registrada.
  - Contadores: `stationary_steps`, `ticks_in_current_cell`,
    `consecutive_collision_ticks`, `entries_in_current_cell`,
    `last_displacement`, `last_action`, `collided_last_tick`,
    `relevant_interaction_last_tick`, `aimless_repetition_penalties`,
    `planning_enabled`, `planning`.
- Contadores mantidos em `step()` (2 leituras por tick, sem efeito em score,
  observação ou ação); o sinal vai para `individual_diagnostics()` (metadados
  do registro da vida), como base observável para a Fase C.
- O sinal **não** entra na observação neural (mudaria a interface do cérebro
  e o significado das entradas) — decisão para a Fase C.

### Testes

Sinal antes do primeiro passo (`idle`, zerado); `idle` (5 ticks parado);
`pushing_obstacle` (15 ticks contra parede, −50); `moving`;
`moving_without_progress` (oscilação 24 ticks numa célula);
`interacting` (tick da coleta da chave); evidência do furo da inatividade
(deslize diagonal: 30 ticks, 0 de penalidade); sinal só de leitura e
presente em `individual_diagnostics()`.

### Pendências

- Decidir na Fase C: limiares de uso do sinal, se ele entra na observação,
  e se/como fechar o furo da inatividade (atividade por troca de célula).
- D9 (`aimless_repetition`) continua dependendo de planejamento contextual
  ligado; sem ele, repetição improdutiva só é observável como fato, não
  como avaliação.

---

## 5. Arquivos alterados

| Arquivo | Mudança |
|---|---|
| `src/neural_link_game/engine/objectives.py` | `finalize_pending_death()`; `_TOUCH_EPSILON = 1e-9` em `_entities_touch`; finalização na `ManualPhaseSession.step()` |
| `src/neural_link_game/engine/episode.py` | Finalização da morte após `finish_step()`; identidade semântica da descoberta + `_secret_semantic_cells()`; contadores e `stagnation_signal`; `stagnation` em `individual_diagnostics()` |
| `src/neural_link_game/engine/spatial_grid.py` | `world_to_grid_cell()` e `minicell_to_grid_cell()` |
| `tests/test_fase_a_fundacao_integridade.py` | **Novo:** 24 testes (5 ciclo de vida, 5 coleta, 6 identidade, 8 estagnação) |
| `docs/forense-12x12/fase-A-fundacao-integridade.md` | Este relatório |

## 6. Testes — resultados reais

- **Focados (Fase A):** `pytest tests/test_fase_a_fundacao_integridade.py -q` →
  **24 passed**.
- **Arquivos existentes mais afetados** (objetivos, memória coletiva,
  episódio, diagnóstico, coordenador, avaliação, lifecycle, consolidação):
  225 passed.
- **Suíte completa:** `PYTHONPATH=src pytest tests -q` → **2.831 passed, 68
  subtests passed, em 249,17 s** (base na main: 2.807 passed — exatamente
  +24, os testes novos da fase; 0 falhas).
- **Reproduções isoladas antes/depois** (`/tmp/repro_fase_a.py`,
  `/tmp/repro_morte_fina.py`, `/tmp/sonda_estagnacao.py` — não commitados):
  morte (antes: `running` + `RuntimeError`; depois: `failure` no mesmo tick,
  `deaths == 1`, `evaluate` OK); coleta (antes: 0.7000000000000002, sem
  coleta; depois: `COMPLETED`); identidade (antes: 9 registros + 9 claims
  numa célula; depois: 1 + 1).

## 7. Limitações e riscos

1. **A morte no mesmo tick da vitória** preserva a vitória (ordem existente).
   É uma decisão de precedência, não um fato medido — se o autor do cenário
   quiser "morte vence vitória no mesmo tick", é mudança de regra.
2. **`_TOUCH_EPSILON` é absoluto (1e-9).** Para raios muito diferentes
   (ex.: entidades gigantes), o erro float64 escala com a magnitude; 1e-9
   cobre raios da ordem de unidades. Se surgirem entidades com raios de
   centenas de unidades, reavaliar com tolerância relativa.
3. **A identidade semântica muda o que `query_for_agent` e os relatórios
   contam como "descoberta".** Experimentos antigos que comparem contagens
   de descobertas entre branches (minicélula vs semântica) não são
   comparáveis — o universo passou de 14.400 para 144 registros por fase.
   Bancos de memória coletiva antigos (com registros `spatial-cell` de
   minicélula) continuam legíveis, mas os ids antigos não colidem com os
   novos: a mesma área pode pagar de novo uma vez, sob o novo id, em
   experimentos que reutilizem o banco. Recomenda-se banco novo por
   experimento (já é a prática).
4. **O sinal de estagnação é diagnóstico, não verdade de intenção.**
   `idle` não prova espera intencional; `moving_without_progress` usa o
   limite de 20 ticks, que é conservador mas arbitrário — a Fase C deve
   validá-lo contra dados reais antes de usá-lo para qualquer decisão.
5. **O furo da inatividade continua aberto** (decisão explícita desta fase).
   Agentes que deslizam/oscilam sem progredir de célula continuam evitando
   o −50.

## 8. Pendências (fora da Fase A)

- Atualizar `test_key_collection_cardinal_approach_is_blocked_at_the_touch_boundary`
  na branch `experiment/key-door-teleport-12x12-2026-12-09` (falhará contra o
  motor corrigido até ser atualizado).
- `_within_target` (REACH) e condições de proximidade com o mesmo padrão `<=`
  sem epsilon.
- Re-relato espacial (`discovery.known` por reentrada de minicélula) e custo
  de escrita no SQLite (P3-1).
- Claims órfãos entre gerações; recompensa 100% tardia; critério de seleção
  (P0-1) — dependem de decisão de desenho, fora da Fase A.
- Fechar o furo da inatividade; limiares e uso do sinal de estagnação
  (Fase C).
- Re-rodar o experimento 12×12 (não é objetivo desta fase).
