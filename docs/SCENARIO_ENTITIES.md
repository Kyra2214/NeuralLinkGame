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

Condições disponíveis: proximidade (incluindo o alias `$agent`), posse de item e evento com origem opcional.

Ações disponíveis: alterar estado, emitir evento com payload, abrir/fechar porta (respeitando chave exigida), ativar/desativar entidade, pegar objeto, soltar objeto carregado, empurrar alvo com impulso limitado pelo componente e neutralizar entidade. Regras podem executar uma vez ou repetir. O validador verifica estrutura, referências, tipos e valores antes de carregar a fase.

## Execução

`WorldApplication` aceita um `ScenarioSystem` opcional e executa comportamentos antes da física em cada passo fixo. Eventos do passo anterior ficam disponíveis em `World.recent_events` para condições baseadas em eventos.

## Reprodutibilidade e limites

- O `ScenarioSystem` percorre as entidades na ordem estável do mundo; comportamentos e regras usam estado local e eventos do próprio mundo.
- Patrulha percorre pontos em loop ou alterna direção nas extremidades; perseguição usa alcance e FOV angular; guarda protege uma entidade e retorna ao raio de guarda.
- Perseguição não faz raycast/oclusão por paredes. Patrulha e guarda atualizam velocidade cinemática, resolvida pelo sistema de física.
- As regras são declaradas como JSON no documento da fase; a interface visual de edição de regras e overlays de rota/percepção permanece no escopo de editor Android/Fase 24.

## Limites

- A perseguição inicial usa distância e campo de visão, sem raycast/oclusão por paredes.
- Guardas e patrulhas usam movimento cinemático por velocidade, resolvido pela física.
- Objetivos são armazenados, mas sua conclusão composta e dependências pertencem à Fase 8.
- Regras configuráveis ainda são inseridas como JSON no painel de propriedades; um construtor visual de regras é trabalho futuro.
