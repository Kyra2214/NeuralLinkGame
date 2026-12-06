# Auditoria independente — Módulo 2: mundo, terreno e movimentação

**Repositório:** `Kyra2214/NeuralLinkGame`  
**Versão auditada:** `8b27be2dad716c8d9240c71eeb4e62854f3f193d` (`docs(audit): close independent audit corrections`)  
**Checkout observado:** branch `audit/second-independent-2026-12-06`, `HEAD=0dc1ef04391786123b64b07261b6d946ed4a9974`, descendente do alvo.  
**Escopo:** somente mundo, terreno, células, coordenadas, movimento, limites, colisões, obstáculos, terrenos, sincronização coordenada/célula e consistência entre movimento físico e movimento registrado. Nenhum arquivo de produção, teste, configuração ou branch foi alterado; não houve commit nem push.

## Status

**PARCIALMENTE CONFORME.**

A integração básica de movimento, física, limites, colisões e registro de trajetória funcionou nos cenários executáveis desta auditoria. A conversão mundo→mini-grade e a escala de deslocamento por tick são coerentes nas sondas focalizadas. Contudo, há uma falha integralmente reproduzida na materialização de blocos retangulares rotacionados criados pelo editor de grade: para ângulos que alteram a bounding footprint, a posição do `Transform2D` é calculada pelo centro da footprint rasterizada, enquanto o colisor conserva as dimensões físicas originais. Isso desloca o obstáculo físico em relação à posição geométrica declarada no editor e pode fazer a colisão ocorrer em local diferente do terreno desenhado.

Não foi possível declarar conformidade integral porque esse caso é diretamente relevante para geometria de terreno/obstáculo e não está coberto pelos testes existentes lidos.

## Identificação da versão e integridade do workspace

- `git rev-parse HEAD`: `0dc1ef04391786123b64b07261b6d946ed4a9974`.
- `git show --no-patch 8b27be2...`: confirmou o commit alvo.
- `git merge-base --is-ancestor 8b27be2... HEAD`: sucesso; o alvo é ancestral do checkout.
- Comparação `git diff 8b27be2... --` nos quatro arquivos centrais auditados (`grid_phase.py`, `physics.py`, `spatial_grid.py`, `episode.py`): sem diferenças.
- `git status --short --branch` antes e depois das verificações: somente a branch de auditoria, sem arquivos modificados.

## Comandos executados

Todos os comandos abaixo foram somente de leitura, compilação/execução ou sondagem em memória:

1. `pwd; git status --short --branch; git rev-parse HEAD; git log -1 --oneline --decorate`.
2. `git show --no-patch --format=fuller 8b27be2...`.
3. `git merge-base --is-ancestor 8b27be2... HEAD` e `git log --all --decorate`.
4. Inventário de arquivos e busca estática com `find`, `rg` e leitura numerada (`nl -ba`) dos módulos de coordenadas, mundo, entidade, física, grade espacial, fase, episódio, indivíduo e carregador de fases.
5. Comparações de versão: `git diff --exit-code 8b27be2... -- <arquivo>` para os arquivos centrais.
6. Tentativa de suíte focalizada com `python3 -m pytest -q ...`; não executada porque `pytest` não está instalado (`No module named pytest`).
7. Execução alternativa sem pytest:
   `PYTHONPATH=src python3 -m unittest -q tests.test_tick_movement tests.test_physics_collision_geometry tests.test_physics_broadphase tests.test_world_boundary_sensor tests.test_episode_trajectory_recording`.
   Resultado: **8 testes executados, OK**.
8. Sondas Python independentes em memória para `world_to_cell`, movimento de alta velocidade contra parede, limites de mundo, círculo dentro de retângulo, materialização de obstáculo rotacionado e sincronização de trajetória/célula.
9. Busca de `A01` e de registros históricos relacionados a movimento/terreno em documentação e `docs/AUDITS.md`.

## Arquivos e funções examinados

- `src/neural_link_game/core/coordinates.py`: `Vector2`, `Transform2D`, conversões local↔mundo, finitude e escala/rotação.
- `src/neural_link_game/engine/world.py`: `World.add_entity`, `set_transform`, ciclo `begin_step`/`finish_step`, snapshots/restores e eventos.
- `src/neural_link_game/engine/entity.py`: `WorldEntity` e composição de componentes.
- `src/neural_link_game/engine/spatial_grid.py`: `world_to_cell`, `cell_center_world`, `MINI_GRID_SUBDIVISIONS=10`.
- `src/neural_link_game/engine/physics.py`: `WorldBounds`, `PhysicsSystem.update`, subpassos, broadphase, colisões círculo/círculo, círculo/retângulo, retângulo/retângulo, limites e zonas.
- `src/neural_link_game/service/grid_phase.py`: `GridBlock`, `footprint_width/height`, `covers`, `_blocks_overlap`, `path_exists` e `build_grid_phase`.
- `src/neural_link_game/engine/phase_loader.py`: `_create_entity`, coliders, corpos estáticos/dinâmicos, rotas de obstáculos móveis e zonas.
- `src/neural_link_game/engine/episode.py`: `EpisodeRunner.__init__`, `_normalize_spawn_inside_world`, `_configure_mini_grid_movement`, `step`, `_agent_cell`, `_record_spatial_visit` e registro da trajetória.
- `src/neural_link_game/domain/individual.py`: `ModularIndividual.act`, conversão de ação em velocidade e integração posterior pela física.
- `src/neural_link_game/engine/recording.py`: `EpisodeRecorder.record_position` e serialização da trajetória.
- Testes: `test_tick_movement.py`, `test_physics_collision_geometry.py`, `test_physics_broadphase.py`, `test_world_boundary_sensor.py`, `test_episode_trajectory_recording.py`, `test_mini_grid.py` e partes relevantes de `test_grid_phase.py`.

## Comportamentos verificados sem achado

### Coordenadas, Transform e limites de entrada

`Vector2` rejeita coordenadas não finitas; `scaled` e `rotated` também rejeitam parâmetros não finitos. `Transform2D` rejeita rotação não finita e escala zero. Isso evita NaN/inf silenciosos nas operações geométricas básicas.

`WorldBounds` exige quatro valores finitos e área positiva. O `PhysicsSystem` corrige círculos pelos limites considerando raio e retângulos considerando os quatro vértices do colisor. A sonda com círculo de raio `0,25` no ponto `(0,1; 0,1)` dentro de limites `[0,1]×[0,1]` corrigiu a posição para `(0,25; 0,25)` e produziu contatos de borda nos dois eixos.

### Movimento físico e escala por tick

`ModularIndividual.act` converte a ação direcional em velocidade; a física integra `velocity * delta_seconds`. Em `EpisodeRunner`, `_configure_mini_grid_movement` escala a velocidade para `1/10` unidade por tick, independentemente de `fixed_delta_seconds`.

Os testes e a sonda confirmaram:

- ação `(3,4)`, velocidade máxima 60 e `delta=1/60` produz deslocamento `(0,6; 0,8)`;
- ação nula mantém o indivíduo imóvel;
- no `EpisodeRunner`, uma ação `(1,0)` produz exatamente `0,1` unidade nos deltas testados;
- a trajetória em memória e `EpisodeRecorder` recebem a posição pós-física do mesmo tick.

### Colisão e tunneling

O `PhysicsSystem` usa subpassos de no máximo `0,2` unidade estimada. A regressão de um indivíduo que avançaria uma célula contra uma parede parou o centro em `x=0,75`, compatível com parede iniciando em `x=1` e raio do agente `0,25`; não atravessou o obstáculo. A geometria círculo/retângulo com rotação e escala não uniforme passou, assim como a broadphase sweep-and-prune e os limites.

Essa verificação não é uma prova de CCD analítica para todo valor de aceleração/velocidade; o próprio algoritmo é subpassado, não uma solução contínua exata.

### Conversão entre mundo e células

`world_to_cell` usa `floor(x*10 + 1e-9)` e o mesmo para Y. Os casos positivos testados foram coerentes: `(0,0)→(0,0)`, `(0,099;0,099)→(0,0)`, `(0,1;0,1)→(1,1)` e `(1,2)→(10,20)`. `cell_center_world((13,27))` retorna `(1,35;2,75)` e volta à mesma célula.

No episódio real, início `(0,5;200,0)` foi `(5,2000)`; após um tick com movimento para a direita, a posição `(0,6;200,0)` foi `(6,2000)`, enquanto `trajectory` e `record_json.trajectory` registraram exatamente `(0,6;200,0)` no tick 1.

### A01 / achado anterior pertinente

A documentação histórica descreve o defeito anterior de escala do movimento: a velocidade era reduzida de forma incompatível com a unidade de mini-célula, aparentando imobilidade. Nesta versão, a implementação de `_configure_mini_grid_movement` usa `1/(MINI_GRID_SUBDIVISIONS*fixed_delta_seconds)`, e a sonda independente confirmou `0,1` unidade por tick nos deltas `1/30`, `1/60` e `1/120`.

**Classificação da reavaliação do A01:** **não reproduzido nesta versão** para o contrato de movimento por mini-célula. A conclusão comportamental é limitada aos cenários executados; não foi possível rodar a suíte pytest completa por ausência da dependência.

## Achados

### M2-01 — Centro físico de bloco retangular rotacionado diverge do centro da geometria declarada

**Severidade:** Média/Alta para fases do editor que usam rotação; baixa para blocos não rotacionados.  
**Classificação:** **Integralmente reproduzido** por leitura estática e sonda independente.  
**Categoria:** geometria do mundo, terreno/obstáculo, sincronização editor→mundo→colisão.

#### Evidência estática

Em `src/neural_link_game/service/grid_phase.py`:

- `GridBlock.footprint_width`/`footprint_height` calculam uma bounding footprint inteira para o retângulo rotacionado (`:90-101`).
- `build_grid_phase` calcula a posição da entidade usando `block.footprint_width` e `block.footprint_height` (`:617-620`):
  `block.col + block.footprint_width / 2 + offset` e equivalente em Y.
- O `PhaseEntity` preserva, entretanto, as dimensões físicas originais em `properties` (`:662-664`) e a rotação original em `Transform2D` (`:669-672`).

Em `src/neural_link_game/engine/phase_loader.py`, `wall`, `obstacle`, `platform` e outros bloqueadores recebem `RectangleCollider(width,height)` com as dimensões de `properties` (`:164-173`), e o `PhysicsSystem` gira esse retângulo em torno do `Transform2D.position`. Portanto, para rotação que aumenta a footprint, o centro do retângulo físico não é o centro da forma original desenhada na grade.

#### Cenário reproduzido

Entrada da grade:

- mundo `10×10`;
- bloco `wall`, `col=4`, `row=4`, `w=2`, `h=1`, `rotation_degrees=37,5`;
- `offset_x=offset_y=0`.

A `GridBlock` calculou `footprint_width=3` e `footprint_height=3`. O `build_grid_phase` gravou `Transform2D.position=(5,5;4,5)`.

Pela convenção documentada no mesmo módulo — célula 1×1, `row` cresce para baixo e `y = linhas - (row + altura/2)` — o centro do retângulo físico original 2×1 deveria ser:

- `x = 4 + 2/2 = 5,0`;
- `y = 10 - (4 + 1/2) = 5,5`.

A diferença observada é `(+0,5; -1,0)`. O carregador criou um `RectangleCollider(2,1)` no centro deslocado, com vértices mundiais observados aproximadamente:

`(5,011027;3,494562)`, `(6,597734;4,712085)`, `(5,988973;5,505438)`, `(4,402266;4,287915)`.

A sonda foi executada diretamente contra `build_grid_phase` e `PhaseLoader`, sem modificar a árvore. O problema não aparece em 0° e em rotações de 90° no mesmo grau, porque nesses casos a footprint coincide com a dimensão rotacionada em células; ele aparece nos ângulos arbitrários em que a bounding footprint é maior que o centro geométrico original.

#### Esperado versus observado

**Esperado:** o retângulo físico deve permanecer centrado no centro geométrico do bloco declarado (`col + width/2`, `row + height/2`, convertido para o eixo Y do mundo), com a rotação aplicada em torno desse centro. A footprint rasterizada deve servir para validação de ocupação/pathfinding, não para alterar silenciosamente o centro físico.

**Observado:** a posição do `Transform2D` usa o centro da bounding footprint (`footprint_width/height`), enquanto o colisor usa `width/height` originais. O obstáculo renderizado/colidível é deslocado em relação ao bloco que o editor descreve. `path_exists`/`covers` também raciocinam sobre a footprint e podem aprovar/rejeitar células com base numa geometria cuja posição física final não coincide com a forma carregada.

#### Impacto

- parede/obstáculo pode bloquear uma região diferente daquela desenhada;
- um agente pode atravessar o local visualmente ocupado ou ser bloqueado antes/depois do esperado;
- a validação de limites e a alcançabilidade podem não representar exatamente a fase física carregada;
- registros de colisão e trajetória ficam corretos em relação ao mundo físico executado, mas o mundo físico já está deslocado em relação ao contrato do editor.

#### Escopo da reprodução

A reprodução é determinística e não depende de `pytest`. Os testes existentes de rotação (`test_grid_phase.py`) verificam footprint, persistência do ângulo e transformação, mas não comparam o centro físico esperado com o centro da forma original nem carregam uma colisão contra o bloco rotacionado. Assim, o achado não é apenas uma possibilidade estática: a diferença numérica foi observada no objeto `PhaseEntity` e no colisor carregado.

## Limitações

1. `pytest` não está instalado; os testes que importam pytest, inclusive a maior parte de `test_grid_phase.py` e `test_mini_grid.py`, não puderam ser executados nesta máquina.
2. Foram executados 8 testes focalizados via `unittest`, todos OK, e várias sondas Python independentes. Isso não substitui a suíte completa.
3. Não foi executado build Android, renderização em aparelho, teste de toque, benchmark, replay completo ou teste de aprendizagem.
4. A análise de terrenos foi feita sobre a implementação disponível de editor de grade, carregador e física; não há um catálogo separado de terreno com semântica física adicional nesta versão auditada.
5. A física usa subpassos de até `0,2` unidade estimada, não CCD analítica. Os cenários avaliados não demonstram ausência de tunneling para todos os extremos de aceleração, escala, rotação e múltiplos corpos.
6. A busca documental encontrou referências históricas a A01 e ao defeito de escala; o relatório anterior completo não está na árvore publicada do commit alvo. A reavaliação foi feita com base nos registros presentes e na implementação observada.
7. Nenhum arquivo além de `audit-notes/module-02.md` foi editado nesta auditoria.

## Conclusão

O núcleo auditado executa movimento por tick, conversão de ações em velocidade, subpassos físicos, limites, colisões básicas, sincronização de trajetória e registro pós-movimento de forma coerente nos cenários focalizados. O achado anterior de escala de mini-célula (A01, conforme o registro histórico disponível) não foi reproduzido.

O Módulo 2, porém, não pode ser considerado integralmente conforme porque `build_grid_phase` desloca blocos retangulares com rotação arbitrária ao usar o centro da footprint rasterizada como posição do colisor. O achado **M2-01** foi integralmente reproduzido com diferença numérica de `(+0,5;−1,0)` em um bloco 2×1 a 37,5°. O relatório não propõe nem aplica correção, conforme a restrição da auditoria.
