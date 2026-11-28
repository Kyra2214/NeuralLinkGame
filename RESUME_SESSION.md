# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** `main`

## Estado real

- Repositório inspecionado: `Kyra2214/NeuralLinkGame`.
- Último checkpoint de implementação/documentação desta execução: `02d0bd0fa09df73270f04a895114d6665eb6a1bb`.
- Situação anterior à execução: somente documentação inicial; nenhum código Python, configuração de dependências, testes ou aplicação encontrados.
- Implementação funcional do produto: **0%**. A especificação documental não conta como funcionalidade implementada.
- Testes, compilações e validações automatizadas: reservados para a etapa final, conforme instrução do usuário. Não executar durante a implementação.

## Concluído nesta execução

- Inspeção do README, roadmap, visão, notas de arquitetura, branch e histórico recente.
- Criado `docs/FOUNDATION_SPEC.md` com perfis de uso, definições, ciclos, critérios de aceite, dados persistidos, versionamento e processo ADR.
- Criado este arquivo de retomada e `CHANGELOG.md`.

## Parcial / em andamento

- Fase 0: especificação inicial. A especificação foi escrita; falta atualizar os checkboxes/documentos de índice e conferir os registros.
- Fase 1: arquitetura e fundações. Ainda não iniciada.

## Próximo módulo

**Fase 1, submódulo 1: estrutura de pacotes Python e contratos fundamentais.**

Implementar a base mínima autoral com separação entre domínio, engine, renderização, editor, neural, evolução e persistência. Definir interfaces sem implementar prematuramente algoritmos ainda em aberto.

## Pendências importantes

- Não há `CHANGELOG.md` anterior; este arquivo inaugura o histórico.
- Não há código existente para preservar.
- Não há licença própria declarada. Não adicionar uma licença por suposição.
- Dependências gráficas ainda não escolhidas; evitar dependências até a análise específica.
- Arquitetura neural, aprendizado, evolução e política de memória coletiva continuam decisões abertas.
- Não declarar módulo validado sem executar a bateria final de testes, que está reservada.

## Últimos arquivos alterados

- `docs/FOUNDATION_SPEC.md`
- `CHANGELOG.md`
- `RESUME_SESSION.md` (este arquivo)

## Progresso após fundação Python

- Fase 0: especificação documental concluída.
- Fase 1: estrutura e contratos escritos; validação final pendente. Pacotes criados: core, domain, engine, rendering, editor, neural, evolution e persistence.
- Arquivos de código: pyproject.toml, .gitignore, src/neural_link_game/**.
- Documentação: FOUNDATION_SPEC.md, ARCHITECTURE.md, DEPENDENCIES.md, ADR-001.
- Último checkpoint de código/documentação: 77308a3275cc8b02e9f7f0bed6a8abf5592ff2f4.
- Próximo módulo executável: Fase 2, Game Engine 2D mínimo. Não executar testes/compilações antes da fase final.

## Fase 2 em andamento

- Implementação-base: World, WorldEntity, EventBus, WorldSnapshot, SimulationClock, SimulationRunner, run_headless e EpisodeRecorder.
- Apresentação: Camera2D, Grid2D e TkGameWindow (Tkinter carregado sob demanda).
- A integração completa entre renderer e world ainda não está concluída.
- Nenhum teste, build ou compilação foi executado, conforme a regra de execução. Validação reservada para a etapa final.
- Último checkpoint de engine: 909d6fe35c19b9d83457d407600ca925f835ac8d.
- Próximo submódulo: integração de renderização básica com o mundo e documentação operacional da engine, sem executar testes.

- Integração visual adicionada: `WorldApplication` conecta `SimulationRunner`, `TkGameWindow` e `TkWorldRenderer`. Marcadores genéricos são somente visualização de depuração, não substituem Body/Visual da Fase 3.
- Último checkpoint de engine/renderização: 3e9c61218f872f6893427e2a2a42e1b51fc12592.
- Próximo submódulo: Fase 3, composição de entidades por componentes e corpo circular modular.

## Fase 3 em andamento

- Implementado ComponentHost, Transform2D intrínseco, CircleVisual, CircleCollider, SensorSuite, DirectionalMovement e ModularIndividual.
- Corpo visual e colisor têm raios independentes; o colisor calcula seu centro pelo Transform e acompanha escala.
- O cérebro é opcional e recebe somente observações pela interface BrainPort. O indivíduo pode ser criado sem cérebro.
- Snapshots do mundo agora preservam subclasses/componentes por cópia profunda. Componentes com recursos externos precisarão de política específica no futuro.
- ADR-002 registra a decisão. Validação permanece reservada para a etapa final.
- Último checkpoint documental desta etapa: 8a0413ce5592bb493850ec076cda278485dbe87b.
- Próximo submódulo: finalizar a integração do ciclo individual com World e preparar a etapa de física (Fase 4).

## Fase 4 em andamento

- PhysicsBody, RectangleCollider, CircularZone e PhysicsSystem implementados.
- Colisões suportadas: círculo-círculo, círculo-retângulo orientado e limites do mundo.
- Resolução inclui correção posicional, impulso normal e atrito círculo-círculo; zonas emitem eventos de perigo e chegada.
- WorldApplication aceita PhysicsSystem opcional. Fábricas de cenários físicos criadas em engine/physics_scenarios.py.
- Limitações documentadas: sem CCD, polígonos ou colisão retângulo-retângulo.
- Testes e validações não executados e continuam reservados para o final.
- Último checkpoint de implementação: 79ec33e6df6abc0cde5afe4a02e8a18795e82df8.
- Próximo submódulo: integrar física com os contratos de movimento/colisão e preparar zonas/objetivos para o editor, sem iniciar testes.

## Fase 5 em andamento

- PhaseDocument/schema 1, PhaseLayer, PhaseEntity e Transform persistível implementados.
- Codec JSON versionado e FilePhaseRepository com escrita atômica implementados.
- PhaseEditorModel implementa seleção simples/múltipla, posicionar, mover, girar, duplicar, excluir, copiar/colar, propriedades, camadas, undo e redo.
- Interface gráfica do editor ainda não foi criada; os checkboxes visuais continuam pendentes.
- ADR-004 e docs/PHASE_FORMAT.md registram o formato inicial. Schema não contém ainda objetivos e regras avançadas.
- Nenhum teste ou compilação executado; validação reservada para o final.
- Próximo submódulo: interface gráfica do editor com grade, viewport, seleção e painel de propriedades.

## Editor visual (Fase 5)

- Interface Tkinter criada em editor/tk_editor.py, renderer em editor/renderer.py e comando `python -m neural_link_game.editor --project-dir .`.
- Grade, zoom, pan, seleção de células e entidades, seleção múltipla, posicionamento, arrastar, rotação, snap/free, duplicar, copiar/colar, excluir, propriedades, camadas, undo/redo e persistência estão implementados em código.
- Guia: docs/EDITOR.md. A paleta ainda usa tipos básicos; a biblioteca completa vem na Fase 6.
- A interface não foi executada nem visualmente validada. Não executar testes/compilações antes da fase final.
- Último checkpoint de UI: a640b1c3bb8291aef49cc298038c2e933bb74f94.
- Próximo submódulo: integrar validação do editor com o modelo de fase e preparar a biblioteca de elementos (Fase 6).

## Fase 6 em andamento

- Catálogo declarativo de elementos no domínio: pisos, caminhos, paredes, obstáculos estáticos/móveis, armadilhas, zonas, início, chegada, portas, chaves, teletransportadores e plataformas.
- Previews e paleta conectados ao catálogo; propriedades tipadas e padrões por tipo.
- PhaseValidator verifica propriedades, rotas, IDs e referências entre teletransportadores e portas/chaves.
- PhaseLoader converte fases validadas em entidades do World com componentes visuais, colisores e estados de runtime.
- Componentes de estado criados para coleta, portas, teletransportadores, patrulha e armadilhas. Comportamentos ativos ainda não implementados; seguem nas Fases 7 e 8.
- ADR-005 e docs/ELEMENT_CATALOG.md registram arquitetura e limites.
- Validação final não executada; nenhuma compilação ou teste executado.
- Último checkpoint de integração: 99711f40e98bae23c51bd5d9dac7aa86630580e0.
- Próximo submódulo: implementar comportamentos de entidades do cenário e objetivos próprios (Fase 7).

## Fase 7 em andamento

- ScenarioEntity separado de ModularIndividual; estados e objetivos próprios implementados.
- Comportamentos: PatrolBehavior, ProximityPursuitBehavior e GuardBehavior.
- ScenarioSystem executa comportamentos e regras em cada passo fixo.
- Regras configuráveis via propriedades JSON: condições proximity/event e ações set_state, emit_event, open_door, activate_entity.
- PhaseLoader carrega inimigos e comportamentos; PhaseValidator verifica referências e estruturas.
- WorldApplication aceita ScenarioSystem; PhysicsSystem ignora collider de porta aberta.
- Limites: sem raycast/oclusão na perseguição; objetivos compostos ficam na Fase 8.
- Guia: docs/SCENARIO_ENTITIES.md. Nenhum teste/compilação executado.
- Próximo submódulo: sistema de objetivos, condições compostas e eventos de fase (Fase 8).

## Fase 8 em andamento

- ObjectiveGraph persistido em PhaseDocument: tipos reach, collect, activate, survive, eliminate, avoid e transport.
- Grupos all/any, dependências, pré-condições, pós-condições e condições por proximidade/evento/estado/item/porta/tempo/colisão/morte.
- PhaseValidator verifica referências, ciclos e campos de condição.
- ObjectiveSystem emite eventos de início, conclusão, falha, vitória, falha de fase e reinício.
- PhaseLoader pode criar agente circular sem cérebro no ponto inicial; ManualPhaseSession e ManualPhaseTester permitem testar lógica sem população.
- Editor possui painel JSON para o grafo de objetivos; construtor visual de nós ainda pendente.
- WorldApplication reinicia física e objetivos junto com o mundo.
- Guia: docs/OBJECTIVES.md. Nenhum teste/compilação executado.
- Próximo submódulo: primeiro ambiente de referência, percurso até chegada, controles manuais e controlador aleatório (Fase 9).

## Fase 9 em andamento

- Mapas de referência: create_simple_route_phase e create_alternative_route_phase.
- PhaseLoader cria indivíduo circular sem cérebro no start.
- EpisodeRunner executa passos fixos headless, objetivos, sucesso/falha/timeout, reinício e gravação.
- Observação inicial contém posição própria normalizada e velocidade, sem posição da chegada. Ação é vetor direcional contínuo; (0,0) freia.
- RandomController reproduzível e CLI em examples.run_reference.
- ManualPhaseTester oferece controle por teclado sem população neural.
- Guia: docs/REFERENCE_ENVIRONMENT.md. Nenhum episódio foi executado; testes/validação reservados ao final.
- Próximo submódulo: sensores e contrato de percepção do indivíduo (Fase 10).

## Fase 10 em andamento

- Contrato Sensor + SensorDescriptor e SensorSuite com dimensão estável, concatenação e validação de valores finitos.
- Suite padrão do círculo: SelfState (4), RaySensor 8 raios (16), Contact (1), GoalVector (3), Proximity (2), total 26.
- RaySensor detecta círculos, retângulos e zonas circulares; ProximitySensor filtra tipos; GoalVector só retorna vetor dentro do alcance.
- ModularIndividual usa sensores padrão; EpisodeRunner passa a observação da suite ao controlador e grava os valores.
- Limites: GoalVector sem oclusão; sem visão por pixels; prévia visual dos sensores ainda pendente.
- Guia: docs/SENSORS.md. Nenhum teste/compilação executado.
- Próximo submódulo: cérebro neural autoral e contrato de decisão (Fase 11).

## Fase 11 em andamento

- MLP feedforward autoral em Python padrão: 26 entradas padrão, camadas ocultas 16/12, 2 saídas direcionais, tanh.
- Ativações tanh/relu/sigmoid/linear; inicialização Xavier com seed; propagação direta e NetworkTrace.
- Clone, parâmetros planos, serialização versionada e FileBrainRepository atômico.
- NetworkInspector mostra pesos, biases, pré-ativações e ativações.
- ModularIndividual.attach_brain valida input_size/output_size; EpisodeRunner.run_brain executa com cérebro.
- Decisão ADR-007: evolução populacional será o primeiro mecanismo de aprendizado; sem backpropagation; sem recorrência na primeira rede. Atualização evolutiva fica na Fase 14.
- Experimentos e cálculos de referência não executados; testes reservados ao final.
- Próximo submódulo: ciclo individual de observar/decidir/agir, pontuação e registros (Fase 12).
