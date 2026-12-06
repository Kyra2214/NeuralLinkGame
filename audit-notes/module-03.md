# Auditoria independente — Módulo 3: sensores, observação e planejamento

**Repositório:** `Kyra2214/NeuralLinkGame`  
**Versão solicitada:** `8b27be2dad716c8d9240c71eeb4e62854f3f193d`  
**Checkout observado:** branch `audit/second-independent-2026-12-06`, `HEAD=94c8fed823466e54d9529154d56b9057b5120887`, descendente do commit-alvo.  
**Escopo:** somente sensores, `RaySensor`, `goal_vector`, sensores padrão e alternativos, configurações explícitas, planejamento, observações herdadas, execução individual/populacional e diferenças entre observação neural, trace e estado persistido.  
**Restrições:** nenhum arquivo de produção, teste, configuração ou branch foi alterado; não houve commit nem push. Este relatório é o único arquivo editado.

## Status

**PARCIALMENTE CONFORME.**

A composição padrão não expõe diretamente entidades `goal`; a configuração normal bloqueia `goal_vector` e `proximity` para `goal` sem autorização explícita; o carregamento normal da fase repassa essa autorização somente pelo metadata da própria fase; e os caminhos individual/populacional preservam a mesma observação usada pelo cérebro ao registrar a transição. As sondas confirmaram coincidência entre observação persistida, entrada do trace, entrada da experiência e vetor fornecido à decisão.

Não é possível declarar conformidade integral por duas falhas de defesa em profundidade relacionadas ao A02:

1. `RaySensor` ignora apenas `entity_type` presentes em `ignored_entity_types` (por padrão, `("goal",)`). Ele não ignora uma `CircularZone` com `ZoneKind.GOAL` quando o `entity_type` é outro. Uma zona de objetivo alternativa/manual foi detectada pelo raio e revelou direção/distância aproximada.
2. `_sensor_from_dict`, usado na restauração de snapshot, reconstitui `GoalVectorSensor` diretamente, sem exigir autorização explícita da fase. Uma configuração de snapshot com `{"type":"goal_vector"}` produziu vetor de direção real até B por esse caminho.

Esses dois casos não foram reproduzidos no carregamento normal de uma fase em que B é representado pelo tipo `goal`; nessa representação, `RaySensor` padrão retornou distância máxima e categoria zero para B. Portanto, a classificação é parcial, não integral, para A02.

## Comandos executados

Todos foram executados em modo somente leitura, compilação ou sondagem em memória:

1. `git status --short --branch` e inventário com `find`.
2. `git rev-parse HEAD`, `git show -s --format=... 8b27be2...` e `git diff --stat 8b27be2... HEAD`. O HEAD é descendente do alvo; o diff contém apenas documentação publicada das auditorias anteriores.
3. Busca estática com `grep` por `RaySensor`, `goal_vector`, sensores, observação, trace e planejamento.
4. Leitura de `domain/sensors.py`, `engine/episode.py`, `engine/population_runner.py`, `evolution/planning.py`, `engine/individual_planning.py`, `engine/individual_map.py`, `engine/phase_loader.py`, `engine/recording.py`, `domain/individual.py`, `domain/brain.py` e `domain/individual_snapshot.py`.
5. Leitura focalizada dos testes `test_ray_sensor_geometry.py`, `test_world_boundary_sensor.py`, `test_sensor_layout.py`, `test_contextual_planning*.py`, `test_individual_planning.py`, `test_observation_mask.py`, `test_memory_sensor_integration.py` e `test_episode_trajectory_recording.py`.
6. Execução focalizada: `PYTHONPATH=src python3 -m unittest -q tests.test_ray_sensor_geometry tests.test_world_boundary_sensor tests.test_sensor_layout tests.test_episode_trajectory_recording tests.test_contextual_planning`. Resultado: **19 testes executados, OK**.
7. Sondas Python independentes em memória para entidade `goal`, zona `ZoneKind.GOAL`, autorização de configuração, restauração de snapshot e consistência de observação/trace/persistência.
8. Verificação final de status após a escrita do relatório.

## Arquivos e funções examinados

- `src/neural_link_game/domain/sensors.py`: `SensorSuite.observe`, `SelfStateSensor`, `GoalVectorSensor`, `ProximitySensor`, `RaySensor.trace/read/_prepare_targets/_cast_targets`, `WorldBoundarySensor`, sensores padrão e `build_sensors_from_config`.
- `src/neural_link_game/engine/phase_loader.py`: `PhaseLoader.load`, autorização `allow_goal_guidance`, criação de entidades goal e zonas.
- `src/neural_link_game/engine/episode.py`: `_compute_observation`, cache por tick, `_observation_for_step`, `step`, `decide`, planejamento, mapa individual, experiência e gravação.
- `src/neural_link_game/engine/population_runner.py`: `_step_member`, `_step_cooperative`, captura anterior à publicação e caminhos serial/paralelo.
- `src/neural_link_game/evolution/planning.py` e `engine/individual_planning.py`: intenção, alvo conhecido/desconhecido, evidência, janela de 10 ações e penalidade D9.
- `src/neural_link_game/engine/individual_map.py`: mapa herdado/aceito/visitado e características neurais.
- `src/neural_link_game/engine/recording.py`: observações, ações, traces, estados e serialização.
- `src/neural_link_game/domain/individual_snapshot.py`: serialização/restauração de sensores.
- `src/neural_link_game/examples/run_a_to_b_population.py`: sanitização adicional dos sensores no experimento A→B.

## Comportamentos conformes observados

### Sensores padrão e configuração

`default_agent_sensors()` produz `SelfStateSensor`, `RaySensor` com oito raios/360 graus e `ignored_entity_types=("goal",)`, `ContactSensor` e `ProximitySensor` somente para `enemy`, `key`, `door` e `trap`. Não há `goal_vector` no default.

`default_agent_sensor_config()` também não inclui `goal_vector`. `build_sensors_from_config` rejeita `goal_vector` quando `allow_goal_guidance=False` e rejeita `proximity` contendo `goal` na mesma condição. A sonda real confirmou ambos os `ValueError`. Com `allow_goal_guidance=True`, `goal_vector` é construído deliberadamente; isso é uma configuração explícita de fase, não um vazamento padrão.

No `PhaseLoader`, o valor vem de `bool(phase.metadata.get("allow_goal_guidance", False))`. Para fases normais, a entidade goal criada pelo loader possui `entity_type="goal"` e `CircularZone(..., ZoneKind.GOAL)`. Nessa configuração, o `RaySensor` default ignorou a entidade e retornou `(1.0, 0.0)` no raio único apontado para B.

No exemplo A→B populacional, `_make_life` ainda remove qualquer `GoalVectorSensor`, retira `goal` dos alvos de proximidade e adiciona `goal` ao conjunto ignorado do `RaySensor`. Essa sanitização é efetiva para o caminho do exemplo, mas é uma defesa específica da fábrica, não uma garantia global contra snapshots e entidades goal alternativas.

### Geometria e observação

A leitura da `SensorSuite` valida tamanho e finitude de cada sensor. Os testes geométricos existentes passaram para círculos, tangência, origem dentro do alvo, retângulos rotacionados/escalados e misses paralelos. `SensorSuite.input_size` e `body_profile.sensor_schema` refletem a ordem efetiva dos sensores.

O mapa individual usa somente células herdadas, visitadas nesta vida ou aceitas de chat. A leitura de `IndividualSpatialMap.features` não consulta mapa global. O planejamento usa o mapa individual e não consulta a posição ou direção de B. `ContextualPlanning` considera alvo conhecido/desconhecido, evidências e ameaças observadas; ausência de descoberta isolada não gera penalidade. A janela é de 10 ações e a penalidade padrão D9 é `-1` após dez repetições comprovadas, enquanto a troca de plano não apaga automaticamente a sequência.

### Observação neural, trace e estado persistido (A09)

`EpisodeRunner.decide` converte a entrada em tupla, registra essa mesma entrada no brain trace via `forward_with_trace`, guarda-a em `_last_decision_observation` e usa a mesma fonte em `step`. `step` registra a observação, ação e `ExperienceStep`; a observação seguinte é calculada somente após a transição.

Sonda real:

- observação inicial: tamanho 23;
- após `observe()` e `decide(observation)`, `record_json.observations[-1].values == observation`: **verdadeiro**;
- `network_traces[-1].trace.outputs == action`: **verdadeiro**;
- `ExperienceStep.observation == observation`: **verdadeiro**;
- `ExperienceStep.next_observation` coincidiu com nova observação pós-transição.

Foi feita uma segunda chamada deliberada de `decide` com um vetor falso constante `(0.123, ...)`, diferente do cache obtido por `observe()`. O vetor falso foi o input do trace e foi o vetor persistido no passo seguinte. Isso demonstra que a persistência segue a entrada realmente usada pela decisão, e não uma observação stale do cache.

No caminho populacional, `PopulationRunner._step_member` usa `observe → decide → step`; em modo cooperativo, `_step_cooperative` captura observações/decisões de todos antes de publicar outputs e depois executa os passos. A leitura estática não encontrou divergência entre a fonte usada pelo cérebro e a transição persistida nesses caminhos.

**Reavaliação A09:** **não reproduzido** nos caminhos individual, cooperativo lido e sonda individual com trace. A conclusão é comportamentalmente positiva, limitada à execução focalizada e aos tipos de cérebro disponíveis.

## Achados

### M3-01 — Zona de objetivo alternativa vaza presença/direção por `RaySensor`

**Severidade:** Alta em qualquer caminho que aceite entidades/zonas com tipos alternativos; baixa no loader padrão atual.  
**Classificação:** **Parcialmente reproduzido**.  
**Relação:** reavaliação de A02; canal sensorial alternativo.

#### Evidência estática

Em `domain/sensors.py`, `RaySensor._prepare_targets` filtra por `entity.entity_type in self.ignored_entity_types` antes de examinar componentes. Depois, qualquer `CircularZone` é convertido em alvo geométrico e recebe categoria baseada no `entity_type`. O filtro não consulta `zone.kind`.

Em `phase_loader.py`, o loader padrão cria B como `entity_type="goal"`, motivo pelo qual o default atual funciona para a representação normal. Porém, o contrato de `RaySensor`/`WorldPort` permite outras entidades com `CircularZone(ZoneKind.GOAL)`.

#### Sonda real independente

Foi criado em memória um mundo com agente em `(0,0)` e entidade `z` em `(3,0)`, `entity_type="zone"`, `CircularZone(0.5, ZoneKind.GOAL)`, sem alterar arquivos. Com `RaySensor(ray_count=1, max_distance=10, field_of_view_degrees=0)`, o resultado foi:

- `RayHit.distance = 2.5`;
- `RayHit.category = 6`;
- leitura `(0.25, 1.0)`.

A mesma sonda com entidade normal `entity_type="goal"` retornou distância máxima e categoria zero. A zona alternativa, portanto, revelou que B estava na direção do raio e a distância aproximada até sua borda.

#### Esperado versus observado

**Esperado:** qualquer representação semântica de objetivo (`entity_type="goal"` ou `CircularZone.kind == ZoneKind.GOAL`) deve ser invisível aos sensores não autorizados.  
**Observado:** somente o nome textual do tipo é ignorado; uma zona semanticamente goal com outro tipo é tratada como obstáculo genérico.

#### Impacto e escopo

O caso não é reproduzido pelo `PhaseLoader` normal atual, que fixa `entity_type="goal"`; por isso a classificação é parcial. É, contudo, uma falha real de defesa em profundidade para fases alternativas, entidades montadas diretamente, restaurações ou extensões que usem `ZoneKind.GOAL` com outro tipo. O vazamento não fornece coordenada absoluta, mas fornece direção e distância por sondagem de raios, contrariando a regra de não fornecer pista equivalente sobre localização de B.

### M3-02 — Restauração de snapshot reativa `GoalVectorSensor` sem autorização de fase

**Severidade:** Alta.  
**Classificação:** **Integralmente reproduzido no caminho de restauração de sensor**; inconclusivo quanto à existência de uma chamada de restauração completa em produção que aceite snapshot não confiável.  
**Relação:** A02; bypass de configuração explícita.

#### Evidência estática

`build_sensors_from_config` exige `allow_goal_guidance=True` para construir `GoalVectorSensor`. Entretanto, `domain/individual_snapshot.py` implementa `_sensor_from_dict` com o ramo direto:

`if sensor_type == "goal_vector": return GoalVectorSensor(...)`

Esse ramo não recebe fase, metadata, política de autorização ou flag equivalente. `_sensor_to_dict` também serializa o tipo sem registrar uma autorização vinculante.

#### Sonda real independente

A chamada direta de restauração em memória com `{"type":"goal_vector","max_distance":8}` retornou um `GoalVectorSensor`. Em mundo com B a `(3,0)` e agente a `(0,0)`, sua leitura foi `(0.375, 0.0, 0.375)`, isto é, direção e distância normalizadas de B. A construção equivalente pela configuração pública, sem `allow_goal_guidance`, foi rejeitada por `ValueError`.

#### Esperado versus observado

**Esperado:** toda restauração deve preservar a política de sensores da fase e rejeitar ou neutralizar `goal_vector` quando a fase não autorizou orientação.  
**Observado:** a restauração confia no documento de sensor e reativa o canal diretamente.

#### Impacto e escopo

A sonda prova o bypass no componente de restauração, mas não prova que um usuário externo consegue injetar esse snapshot no fluxo completo sem passar por validações superiores; por isso a classificação operacional é “integralmente reproduzido no caminho alternativo, com integração final inconclusiva”. Mesmo que o snapshot seja considerado interno/confiável, a ausência de uma autorização vinculante permite divergência entre configuração da fase, perfil herdado e sensor efetivamente restaurado.

## Reavaliação de A02

**Resultado: parcial.** O vazamento básico anterior não se reproduziu no default normal: `goal_vector` não é padrão, `proximity(goal)` é bloqueado, entidade `goal` é ignorada pelo RaySensor e o exemplo A→B sanitiza sensores adicionais. Contudo, A02 não pode ser fechado como não reproduzido porque M3-01 e M3-02 extraem direção/distância de B por caminhos alternativos não autorizados pela regra de missão sem pistas.

## Reavaliação de achados relacionados

- **A09 — observação neural divergente da persistida:** não reproduzido. A mesma observação fornecida à decisão é usada no trace, na gravação e na experiência; a próxima observação é pós-transição.
- **Planejamento contextual/D9:** não foi observado uso de posição oculta de B. O módulo trabalha com intenção, mapa individual, evidência, célula atual/anterior e eventos observáveis. Os 19 testes focalizados relacionados a sensores/planejamento passaram.
- **Observação herdada/memória:** a leitura de `IndividualSpatialMap` e dos sensores semânticos indica que herança fornece contexto sensorial/agregado e células conhecidas, não coordenadas de B. O teste de integração de memória existente foi lido, mas não executado por depender de `pytest`/fixtures temporárias.

## Limitações

1. `pytest` não está instalado neste ambiente; a suíte completa e os testes que dependem de pytest não foram executados. Foram executados 19 testes focados via `unittest`, todos OK.
2. Não foi feito build Android, renderização, teste de dispositivo, replay completo ou execução de uma população longa.
3. A sonda M3-01 usa uma entidade alternativa montada diretamente, porque o loader padrão usa `entity_type="goal"`; ela demonstra a lacuna do contrato genérico, não uma falha do caso padrão atual.
4. A sonda M3-02 chama o restaurador de sensor diretamente. Não foi demonstrado um caminho de importação completo que aceite um snapshot arbitrário sem validação externa.
5. O trace neural foi testado com `NeuralNetwork` real. Controladores customizados que não implementem `forward_with_trace` seguem o ramo `brain.decide` e não produzem trace neural equivalente; não foi afirmado que esse ramo tenha a mesma observabilidade detalhada.
6. A auditoria não alterou nem criou testes para registrar as sondas; todos os resultados foram obtidos em processos Python efêmeros.
7. Não foram inferidos dados de B a partir de registros históricos; as extrações positivas de M3-01/M3-02 foram sondas novas e independentes.

## Conclusão

O núcleo do Módulo 3 está coerente nos cenários padrão focalizados: sensores padrão não apontam para B, configurações públicas exigem autorização explícita para orientação de objetivo, planejamento não consulta localização oculta e observação neural/trace/estado persistido coincidem no fluxo individual e populacional examinado.

O status permanece **parcialmente conforme**. O A02 foi apenas parcialmente resolvido: o caso normal não vazou, mas uma zona semanticamente goal com tipo alternativo ainda é detectada pelo RaySensor, e a restauração de snapshot reativa `GoalVectorSensor` sem autorização. Esses achados são reportados sem proposta de correção e sem alterar produção, testes ou configuração.

---

**Fim do relatório.**
