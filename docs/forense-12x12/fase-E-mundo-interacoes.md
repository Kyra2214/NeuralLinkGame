# Fase E — Mundo e Interações (missão pós-forense 12×12)

**Data:** 2026-12-09 · **Branch:** `fix/forense-12x12-implementacao-2026-12-09` ·
**Base:** Fase D (`c751ac48`) · **Repositório:** Kyra2214/NeuralLinkGame

Esta fase trata do que o mundo FAZ e do que o agente PERCEBE dele: a
descoberta de B e a sua partilha com a população, a semântica de conclusão
da missão (decisão P2-3), os estados chave/porta, a representação aprendível
do teleporte, e os produtores de descoberta que faltavam (`enemy-found`,
`item-used`). Inimigos sem dano por contato NÃO foram alterados — é o
comportamento atual, não um bug (forense módulo 06); não há decisão de
design nesta fase para adicionar dano.

## Estado das entregas

| Entrega | Estado |
|---|---|
| Partilha de B após validação por 2 fontes (`validated_final_point` + semeadura no mapa) | Implementado / Testado / Validado em integração |
| REACH por célula (`reach_mode="cell"`) + epsilon 1e-9 no raio/proximidade | Implementado / Testado / Validado em integração |
| Estados chave/porta (`is_unlocked`, `UnlockDoorAction`, `AllCondition`, `proximity_radius`) | Implementado / Testado / Validado em integração |
| Validação de pares chave/porta em `build_grid_phase` | Implementado / Testado |
| Correção do ator de `door.opened`/`door.unlocked` (agente, não a porta) | Implementado / Testado / Validado em integração |
| Representação do teleporte (categoria 7, `TeleportedSensor`, descoberta da ligação) | Implementado / Testado / Validado em integração |
| Produtores `enemy-found` (+2) e `item-used` (+3) | Implementado / Testado / Validado em integração |
| Métricas separadas (funil da missão + contadores + teleporte) | Implementado / Testado |
| Cenário 12×12 corrigido (porta, pads, REACH por célula) | Implementado / Testado / Validado em integração |
| Correção do viés de colisão na publicação coletiva (pendência Fase C) | Implementado / Testado |
| Re-run do experimento 12×12 completo (35 gerações × 30 indivíduos) | Pendente (fora do escopo desta fase; ver §8) |

## 1. Descoberta e compartilhamento global de B — CAUSA RAIZ

**O que estava errado.** O registro `final-point-found` era contextual:
dois descobridores em estados de objetivo diferentes criavam DOIS
registros, e nenhum deles era visível à população — a localização de B,
mesmo após descoberta legítima, nunca chegava a ninguém. A Fase D
decidiu que os registros NÃO viajavam e deixou a política de visibilidade
para esta fase.

**O que foi decidido (D-E1).** A localização de B é conhecimento
espacial da POPULAÇÃO, não do indivíduo antes da descoberta:

- O registro é de identidade GLOBAL (como `spatial-cell`): dois
  descobridores em contextos diferentes validam o MESMO registro.
- A célula só é devolvida quando o registro está VALIDADO por duas
  fontes individuais distintas — o mesmo limiar de qualquer descoberta.
- Novo método `CollectiveMemory.validated_final_point(phase_id,
  phase_revision, authorization)` — exige a capability do avaliador
  (módulo 33) e devolve SÓ a célula `(x, y)`: sem state/action, sem
  rota, sem direção, sem vetor. O cache em memória guarda
  `(record_id, célula)` e re-verifica o status a cada chamada, então
  uma disputa posterior invalida o retorno.
- O episódio semeia a célula no mapa individual (origem `"memory"`):
  no `_ensure_individual_map_seeded`, re-verificação no máximo 1×/25
  ticks, e imediatamente após o próprio relato de B_FOUND (caso este
  relato seja a segunda fonte). A semeadura expande a célula semântica
  para as suas 100 minicélulas — o mapa individual é de minicélulas
  (10×); semear a coordenada semântica diretamente marcaria o lugar
  errado.
- O mapa do descobridor continua SEM a célula por visita (o portão do
  módulo 04 é mantido em `_record_spatial_visit`): a minicélula central
  de B nunca é registrada como visita. A partilha é o canal coletivo,
  não a visita.
- A célula de B NÃO viaja na herança: `build_inherited_map_records`
  herda só células VISITADAS, e a célula semeada é "conhecida" (origem
  `"memory"`), não visitada. O filho a recebe pela semeadura coletiva
  no nascimento, não pelo pai — conforme REGRAS §4.
- Latência documentada: dentro da mesma geração, só quem ainda relata
  descobertas recebe a célula em vida; os demais recebem no nascimento
  seguinte.
- A consequência de `_report_goal_found` continua sendo só
  `{event, tick}` — a célula NÃO entra no payload da descoberta. Ela
  viaja como parâmetro dedicado (`spatial_cell`) de
  `_report_goal_found` → `report_discovery` → `classify_and_record`,
  até a coluna dedicada `spatial_cell_json` do registro (migração
  idempotente por `PRAGMA table_info` + `ALTER TABLE`; NULL = sem
  célula; a primeira célula relatada vence). A coluna NÃO aparece nas
  saídas de `search()`/`export_json()` — o único leitor é
  `validated_final_point`. Com isso o teste da Fase B
  (`test_entering_b_cell_without_prerequisites_records_found_only`)
  continua passando sem alteração: o payload não carrega coordenadas
  em nenhuma parte, nem via `search()`. A célula também nunca entra na
  memória individual (furaria o portão de 2 fontes: o descobridor a
  ganharia no mapa pela própria memória) nem no bus (só
  identidade/validação). A decisão inicial desta fase — pôr a célula
  na consequência — foi REVERTIDA ao rodar a suíte completa: ela
  quebrava o teste da Fase B e espalhava a célula por payload,
  evidência e memória individual. A coluna dedicada é o desenho final.
  O bus continua sem ela (só identidade/validação) e `query_for_agent`
  continua sem ela (a sanitização remove coordenadas) — verificado em
  teste.

**O que NÃO foi fornecido:** rota pronta, sequência de movimentos,
direção, vetor até B, teleporte automático, caminho calculado, atalho
oculto. O agente continua navegando e explorando.

## 2. Conclusão da missão = evento real (decisão P2-3)

**Causa raiz (sonda empírica, 2026-12-09).** A vitória por raio foi
CONFIRMADA: o agente venceu no tick 176 em (10,590; 0,713), a 0,934 do
centro de B, sem entrar na célula (11,11). A conclusão era registrada
sem B_FOUND — por design do modo raio — e colidia com a métrica de
cobertura (a célula de B contava como não visitada apesar da vitória).

**Decisão (D-E2).** REGRAS §3.3 já diz: "Concluir é entrar efetivamente
em B, não aproximar-se dele". Implementado:

- Novo campo `ObjectiveDefinition.reach_mode: str = "radius"` (padrão
  preserva o comportamento atual); `"cell"` exige o centro do agente
  dentro da célula semântica 1×1 do alvo (a mesma célula que o episódio
  usa para B_FOUND, via `world_to_grid_cell`).
- O `reach-point-b` do cenário 12×12 corrigido usa `"cell"`: vencer
  passa a implicar cobertura de (11,11).
- Epsilon 1e-9 acrescentado a `_within_target` (modo raio),
  `ProximityCondition.evaluate` e `_condition_match` "proximity" — a
  mesma classe de defeito da coleta (Fase A): o limite exato em float64
  decidia pela direção de aproximação.
- Com o modo `"cell"`, B_FOUND e B_ENTERED acontecem no mesmo tick
  (dois eventos separados, +50 e +100); com o modo `"radius"`, a
  conclusão pode anteceder a entrada — o funil registra os dois marcos
  separadamente.
- REGRAS §3.3 ganhou um esclarecimento (não uma mudança de regra): os
  dois modos e qual deles conclui a missão.

## 3. Chave e porta — semântica correta

**Causas raiz (sondas empíricas + leitura de código).**

1. **Porta remota CONFIRMADA:** `is_open=True` no tick 4
   (`key_tick+1`), agente a 6,86 de distância. A regra única
   `has_item → open_door` abria à distância, sem proximidade e sem
   distinguir destrancar de abrir.
2. **`door-opened` nunca registrado como descoberta** (novo achado
   desta fase): a regra vive na porta, então `OpenDoorAction` marcava
   a PRÓPRIA PORTA como `actor_entity_id` — e o produtor do episódio,
   que filtra por `actor_entity_id == agent_id`, descartava a abertura.
   O ACTIVATE completava (lê `door.is_open` diretamente), mas a
   descoberta `door-opened` nunca existia no fluxo real.
3. **Célula da chave empurra o agente (pendência Fase D):** sem impacto
   semântico — a sonda mostrou que o empurrão não bloqueia a coleta
   (tolerância Fase A) nem a travessia (obstáculo de 0,2; o centro entra
   na célula na diagonal). Sem correção; documentado.

**Implementação (D-E3).**

- `DoorState.is_unlocked`: porta sem chave exigida nasce destrancada;
  porta com chave nasce trancada; porta aberta nasce destrancada. Um
  valor explícito (p.ex. restaurado de snapshot) é respeitado.
- Nova `UnlockDoorAction` + fábrica `"unlock_door"`: destranca sem
  abrir (só a posse da chave), evento `door.unlocked`, idempotente.
- `OpenDoorAction` com `proximity_radius: float | None = None`
  (`None` = longo alcance legado, explícito): com a chave, destranca
  primeiro (emite `door.unlocked`) e só abre se a proximidade for
  satisfeita — a porta destrancada longe do agente continua fechada.
  O ator dos dois eventos é o AGENTE (quem segura a chave), não a
  entidade dona da regra.
- Nova `AllCondition` + fábrica `"all"`: conjunção recursiva das
  condições do motor (`proximity`/`has_item`/`event`).
- Cenário 12×12 corrigido com DUAS regras: `has_item → unlock_door`
  (destranca ao coletar, tick chave+1) e
  `all(has_item, proximity(porta, $agent, 1.5)) → open_door` com
  `proximity_radius` 1,5 (abre só perto — 1,5 cobre os 8 vizinhos).
- Validação em `build_grid_phase` (`_validate_key_door_links`): porta
  com `key_id` precisa de exatamente uma chave com o mesmo id; nenhum
  `key_id` repetido entre chaves; regras da porta: `has_item` deve
  nomear o `key_id` da porta e `open_door`/`unlock_door` devem mirar a
  própria porta. Par ambíguo ou inválido é erro de configuração, não
  mecânica de jogo.
- Validador de fases (`phase_validation.py`): condição `"all"`
  (recursiva), ação `"unlock_door"`, `proximity_radius` positivo e
  finito.
- Produtor novo: `item-used` (+3) ao destrancar com a chave — uma
  única vez por chave e por vida. `enemy-found` (+2) quando um inimigo
  entra a ≤ 8,0 do agente (primeira vez por vida/inimigo) — o envelope
  de percepção do sensor de proximidade. `enemy-defeated` continua sem
  produtor: não existe mecânica de derrota em nenhum cenário; não foi
  inventado combate.
- ACTIVATE continua completando com `door.is_open`; sem objetivo
  artificial "open_door".
- Estados e métricas separados (ver §6): coletou ≠ abriu ≠ chegou ≠
  atravessou ≠ alcançou B.

## 4. Teleporte e armadilhas

**Causas raiz (sondas empíricas).**

- **Teleporte sem representação CONFIRMADA:** categoria 6 ("outra
  coisa"); a proximidade não incluía teleporter; `ContactSensor` após
  teleporte = `(0.0,)` — o agente não tinha como saber que
  teletransportou.
- **Geometria pad–armadilha CONFIRMADA:** distância 1,000 nos dois
  pares = o limite EXATO de contato (0,5 + 0,5). Pousar no pad era
  pisar na armadilha. Defeito de configuração do mundo, não
  consequência legítima — corrigido no mundo (ver abaixo).
- **64/65 mortes via teleporte é PROVÁVEL, não CONFIRMADO:** a
  causalidade individual não foi provada em todos os casos. As métricas
  desta fase contam dano/morte até 10 ticks após um teleporte como
  CORRELAÇÃO, não causalidade — e o relatório não afirma que toda morte
  ligada ao teleporte foi causada pelos pads.

**Implementação (D-E4).**

- Categoria própria `"teleporter": 7` nos raios e na proximidade;
  divisor de normalização 6,0 → 7,0 (constante `_CATEGORY_SCALE`).
  "Outro" passa de 1,0 para 6/7; a armadilha, de 5/6 para 5/7.
  Mudança de codificação documentada; o teste de fronteira
  (`test_musa_data_boundary_audit.py`) foi atualizado com justificativa.
- Proximidade padrão passa a incluir `"teleporter"`.
- Novo `TeleportedSensor` (1 bit, na suíte padrão): 1,0 se o agente foi
  teletransportado no passo anterior. Sensor PRÓPRIO, separado do
  `ContactSensor` — teleporte não é contato nem morte; confundir os
  três num só bit ensinaria ao cérebro uma equivalência falsa.
- **Interface de observação: 23 → 24 entradas.** Decisão documentada
  (ver §7): o tamanho do cérebro é derivado da suíte
  (`population.py`), então nada no núcleo fixa 23; os testes que
  afirmavam 23 foram atualizados com justificativa (Fases C e D,
  `test_body_profiles`, `test_interactions_scenario_sensors_physics`).
  O serializador de snapshots (`individual_snapshot.py`) ganhou o tipo
  `"teleported"` (sem ele, `experiments.create` falhava).
- Descoberta da ligação: `report_discovery(
  "teleporter-link:<fase>:<rev>:<min>-<max>")` com ids de entidade
  ordenados — um registro por ligação, as duas direções — consequência
  `{event:"entity.teleported", source, destination, tick}`, SEM valor
  na tabela: só conhecimento, sem claim.
- Consequências de aprendizagem: `entity.teleported` como positiva e
  `trap.triggered` como negativa (episódio + `learning_memory`).
  Uma falha isolada de armadilha não cria linha (só corrige habilidade
  existente) — o contrato da Fase C é mantido.
- **Pads movidos no cenário corrigido:** A (9,4) → (10,4) e B (3,8) →
  (1,8). Distâncias à armadilha agora 2,0 e 3,0 (margem ≥ 1,0 sobre o
  limite 1,0); mesmos quadrantes e papéis. Nenhuma janela artificial
  de segurança foi criada; o teleporte não foi proibido.
- **Correção do viés de colisão na publicação coletiva (pendência da
  Fase C):** o mesmo filtro de deslocamento da memória individual vale
  na publicação — deslizar ao longo da parede colide em todo tick E
  desloca o agente; publicar esses ticks como falha envenenava a
  evidência coletiva. `entity.teleported`, `trap.triggered` e
  `door.unlocked` entram no vocabulário publicado.

## 5. Inimigos, paredes e armadilhas

- **Inimigo sem dano por contato CONFIRMADO:** HP 3,0 após 30 ticks em
  contato; 0 mortes. Comportamento atual, não bug — NENHUM dano por
  contato foi adicionado (não há decisão de design nesta fase).
- O sistema representa as consequências reais: a parede impede a
  passagem (o deslize ao longo dela é distinguido do empurrão sem
  saída), a armadilha tem consequências (dano/morte, `trap.triggered`
  como evidência negativa), o inimigo tem comportamento quando existe
  (patrulha/perseguição) e é descoberto quando entra no envelope de
  percepção.
- Tentativa ≠ competência: a validação de habilidades continua exigindo
  3 sucessos com mais sucessos que falhas (Fase C).

## 6. Métricas separadas (D-E5)

`IndividualMetrics` ganha contadores brutos via `ScoreTracker.consume`
(sem pontuação): `items_collected`, `doors_unlocked`, `doors_opened`,
`teleports_used`, `traps_triggered`. O diagnóstico do episódio ganha:

- `mission_funnel` — ticks do primeiro marco de cada estado: chave
  coletada, porta destrancada, porta aberta, chegada à porta (célula
  vizinha-8 da porta com a porta destrancada — a chegada pode ser na
  diagonal, e a porta abre a 1,5 sem exigir célula ortogonal),
  travessia (célula do agente == célula da porta com a porta aberta),
  B_FOUND, B_ENTERED.
- `teleport_metrics` — usos, usos para região desconhecida (a célula
  de destino era nova para o indivíduo neste tick) e danos/mortes até
  10 ticks após um teleporte (correlação, não causalidade).

Uso ≠ útil ≠ seguro ≠ contribuição. As métricas são diagnóstico, não
seleção.

## 7. Decisões técnicas (resumo)

| Decisão | Justificativa |
|---|---|
| D-E1 — B partilhado só após validação por 2 fontes, via mapa coletivo (origem `"memory"`) | O segredo de B é protegido antes da descoberta; depois dela, a localização é conhecimento legítimo da população. Sem rota/direção/vetor. |
| D-E1b — sem cache persistente entre chamadas de `validated_final_point` além de `(record_id, célula)` com re-verificação de status | O custo é uma consulta indexada (limitada pelo throttle de 25 ticks); o cache nunca serve uma célula cuja validação foi retirada. |
| D-E2 — REACH por célula para concluir a missão; raio preservado como modo legado | REGRAS §3.3 já exigia entrar efetivamente em B; o modo raio colidia com a cobertura. |
| D-E3 — destrancar ≠ abrir; abrir exige proximidade quando configurada; longo alcance legado explícito | A regra `has_item` pura abria à distância; a separação registra cada transição com o seu evento e o seu tick. |
| D-E3b — `OpenDoorAction` destranca ao abrir (com a chave) | Compatibilidade: cenários legados com uma só regra `has_item → open_door` continuam funcionando (destrancar + abrir no mesmo tick). |
| D-E4 — `TeleportedSensor` dedicado na suíte padrão (23 → 24 entradas) | Teleporte não é contato nem morte; confundir os três num bit ensinaria uma equivalência falsa. O tamanho do cérebro é derivado da suíte; os testes de interface foram atualizados com justificativa. A alternativa (estender o `ContactSensor`) foi rejeitada pela confusão semântica; a alternativa (sensor só em fases com teleporte) foi rejeitada porque qualquer fase pode conter um teleporte. |
| D-E4b — categoria 7 com divisor 7,0 | A categoria própria exige reescala; a codificação antiga (6,0) não comportava o novo código. |
| D-E5 — funil + contadores brutos, sem pontuação | Coletou ≠ abriu ≠ chegou ≠ atravessou ≠ alcançou B; teleporte usado ≠ útil ≠ seguro. |

## 8. Arquivos alterados

- `src/neural_link_game/domain/objectives.py` — `reach_mode` + validação + round-trip.
- `src/neural_link_game/engine/objectives.py` — REACH por célula + epsilon 1e-9.
- `src/neural_link_game/domain/interactions.py` — `DoorState.is_unlocked`.
- `src/neural_link_game/engine/scenario.py` — `AllCondition`, `UnlockDoorAction`, `OpenDoorAction` (proximidade + destrancar + ator = agente), epsilon na proximidade.
- `src/neural_link_game/engine/scenario_rules.py` — fábrica `all`/`unlock_door`/`proximity_radius`.
- `src/neural_link_game/domain/phase_validation.py` — condição `all` recursiva, ação `unlock_door`, `proximity_radius`.
- `src/neural_link_game/service/grid_phase.py` — `_validate_key_door_links`.
- `src/neural_link_game/domain/sensors.py` — categoria 7, divisor 7,0, teleporter na proximidade, `TeleportedSensor`, suíte padrão 24 entradas.
- `src/neural_link_game/domain/individual_snapshot.py` — serialização do `TeleportedSensor`.
- `src/neural_link_game/memory/collective_memory.py` — identidade global de `final-point-found`, `validated_final_point`, coluna dedicada `spatial_cell_json` + migração (Fase B preservada: o payload nunca carrega a célula).
- `src/neural_link_game/engine/episode.py` — `_report_goal_found` sem célula na consequência, parâmetro dedicado `spatial_cell` em `report_discovery`, semeadura + re-verificação 1×/25 ticks, produtores `enemy-found`/`item-used`/`teleporter-link`, consequências teleporte/armadilha, filtro de colisão na publicação coletiva, funil + métricas no diagnóstico.
- `src/neural_link_game/domain/scoring.py` — contadores `items_collected`/`doors_unlocked`/`doors_opened`/`teleports_used`/`traps_triggered`.
- `src/neural_link_game/memory/learning_memory.py` — vocabulário `entity.teleported`/`trap.triggered`.
- `src/neural_link_game/examples/key_door_teleport_12x12.py` — NOVO (cenário corrigido; a branch do experimento não foi tocada).
- `REGRAS_DO_PROJETO.md` — esclarecimentos §3.3 (modos REACH) e §4 (partilha de B).
- `tests/test_fase_e_mundo_interacoes.py` — NOVO (31 testes).
- Testes existentes atualizados (mudança deliberada de interface, com justificativa): `tests/test_fase_c_aprendizagem_individual.py` (23→24, 50→51, fatias), `tests/test_fase_d_memoria_coletiva_heranca.py` (fatias, índice do mapa), `tests/test_body_profiles.py` (23→24), `tests/test_interactions_scenario_sensors_physics.py` (TeleportedSensor na suíte), `tests/test_musa_data_boundary_audit.py` (5/6→5/7), `tests/test_musa_mediated_temporal_channel.py` (cérebro 24→25 entradas; medição do canal mediado isolada do auto-compartilhamento e do `inactivity-warning`), `tests/test_world_boundary_sensor.py` (23→24), `tests/test_snapshot_interface_contracts.py` (contratos `teleported` + `proximity_enemy_key_door_trap_teleporter`), `tests/test_episode_collective_queries.py` (stub com `record_cell_observation`), `tests/test_individual_diagnostics.py` (reseta o mock coletivo após o passo, como já fazia com o da memória do mundo).

## 9. Limitações, riscos e pendências

- **Re-run do experimento 12×12 não feito nesta fase.** Os testes do
  experimento na branch `experiment/key-door-teleport-12x12-2026-12-09`
  precisarão de atualização antes (coleta ortogonal — Fase A —, regra
  da porta e REACH por célula). O cenário corrigido vive nesta branch;
  o re-run é trabalho futuro, fora do escopo.
- **64/65 mortes via teleporte continua PROVÁVEL, não CONFIRMADO.**
  As métricas contam correlação (10 ticks); a causalidade individual
  não foi provada em todos os casos.
- **Latência da partilha de B:** dentro da mesma geração, só quem
  ainda relata descobertas recebe a célula em vida; os demais recebem
  no nascimento seguinte.
- **Interface de observação mudou (23 → 24) e a escala de categorias
  mudou (6 → 7).** Cérebros/checkpoints treinados sob a interface
  antiga não são reutilizáveis sem retratamento. O tamanho do cérebro é
  derivado da suíte, então nada no núcleo fixa 23 — mas qualquer
  código externo que fixe 23 precisa de atualização.
- **`ActivateEntityAction` tem o mesmo padrão de ator da porta**
  (a regra vive na entidade; o evento marca a entidade como ator) —
  o produtor `entity-activated` do episódio filtra por
  `actor_entity_id == agent_id` e pode descartar ativações via regra
  (ex.: a neutralização do guarda). Não corrigido nesta fase (fora do
  escopo chave/porta/teleporte/B); registrado como pendência.
- **Regressão F3.17** continua aberta (pendência herdada).
- A célula da chave empurra o agente na física (pendência Fase D):
  sem impacto semântico, sem correção — documentado no §3.
- O funil "chegada à porta" usa a vizinhança-8 (inclui diagonais);
  as `DOOR_APPROACH_CELLS` do experimento (ortogonais) continuam
  válidas como subconjunto para o cômodo de B.

## 10. Testes

Novo arquivo `tests/test_fase_e_mundo_interacoes.py` — **31 testes**,
todos passando:

- REACH por célula vs. raio (inclui a vitória sem B_FOUND no modo
  raio, que motivou a decisão), validação e round-trip do modo.
- Estados chave/porta: derivação de `is_unlocked`, `unlock_door`
  idempotente, `open_door` com proximidade, longo alcance legado,
  regras via `ScenarioSystem` (destranca longe, abre perto, ator =
  agente), `AllCondition`, fábrica de regras.
- Validação chave/porta: `key_id` duplicado, porta sem chave, regra
  com chave errada, regra mirando outra porta, par válido.
- Teleporte: categoria 7 nos raios, reescala 5/6→5/7 e 1,0→6/7 ("outro"),
  proximidade, bit do sensor sem confusão com contato, suíte de 24
  entradas + round-trip de snapshot, vocabulário de aprendizagem.
- Partilha de B: duas fontes, identidade global, sem autorização =
  recusa, `query_for_agent` sem a célula, semeadura no mapa do
  terceiro (origem `"memory"`), sem visita do descobridor.
- Produtores e métricas: `enemy-found` (+2 via claim), `item-used` e
  `door-opened` via regra, ligação de teleporte sem claim, publicação
  coletiva sem colisão de deslize.
- Integração 12×12: fluxo completo chave → destranca (tick+1) →
  aproxima → abre → atravessa → B (célula) → vitória, com o funil
  ordenado e as métricas separadas.

Suíte completa final: **2.920 passed, 68 subtests passed, 0 falhas**
(13m22s, 2026-12-09). Base após a Fase D: 2.889 passed; +31 testes
novos da Fase E = 2.920.

A primeira execução completa (2.913 passed, 7 failed) revelou 7
falhas fora do arquivo novo — todas investigadas e resolvidas sem
reduzir a suíte (ver o relatório final): 4 eram atualizações de
interface ligadas à mudança 23→24 (contratos de snapshot, sensor de
fronteira, cérebro do canal temporal 24→25); 1 era um stub incompleto
(`record_cell_observation`); 1 era imprecisão do teste (o diagnóstico
não lê fontes globais, mas o passo que o antecede semeia o mapa — o
mock coletivo passou a ser zerado após o passo); 1 era a medição do
canal temporal contando mensagens de outros canais
(`inactivity-warning`, `transition-evidence` na mesma fila FIFO); e 1
era um conflito real de desenho — a célula de B na consequência
quebrava o teste de segredo da Fase B — resolvido com a coluna
dedicada `spatial_cell_json` (ver §1).
