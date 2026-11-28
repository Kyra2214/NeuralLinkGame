# Entidades e comportamentos do cenário

## Separação de responsabilidades

Entidades do cenário são instâncias de `ScenarioEntity` com estado, objetivo, comportamento e regras. Indivíduos da população são `ModularIndividual`, com sensores, ações e cérebro opcional. Uma entidade de cenário não recebe cérebro neural por padrão.

## Comportamentos iniciais

- `PatrolBehavior`: percorre uma rota e alterna o sentido nas extremidades.
- `ProximityPursuitBehavior`: detecta uma entidade-alvo por distância e campo de visão e a persegue; pode retornar à patrulha.
- `GuardBehavior`: protege uma entidade/posição, persegue um alvo próximo e retorna à área protegida.
- `ScenarioSystem`: atualiza comportamentos e regras na ordem estável das entidades do mundo.

## Estado e objetivos

`ScenarioStateComponent` registra estados inactive, active, alert, defeated e completed. `ObjectiveComponent` armazena objetivos próprios, com tipo, alvo e dados. Estados de portas, itens, armadilhas e teletransportadores ficam em componentes separados.

## Regras configuráveis

As propriedades JSON `rules` podem conter condições e ações:
- condição `proximity`: alvo e raio;
- condição `event`: nome do evento e origem opcional;
- ação `set_state`: altera estado da entidade;
- ação `emit_event`: publica evento com payload;
- ação `open_door`: abre/fecha uma porta;
- ação `activate_entity`: ativa/desativa outra entidade.

Regras podem executar uma vez ou repetir. O validador verifica estrutura, referências, tipos e valores antes de carregar a fase.

## Execução

`WorldApplication` aceita um `ScenarioSystem` opcional e executa comportamentos antes da física em cada passo fixo. Eventos do passo anterior ficam disponíveis em `World.recent_events` para condições baseadas em eventos.

## Limites

- A perseguição inicial usa distância e campo de visão, sem raycast/oclusão por paredes.
- Guardas e patrulhas usam movimento cinemático por velocidade, resolvido pela física.
- Objetivos são armazenados, mas sua conclusão composta e dependências pertencem à Fase 8.
- Regras configuráveis ainda são inseridas como JSON no painel de propriedades; um construtor visual de regras é trabalho futuro.
