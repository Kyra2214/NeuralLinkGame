# Fase 0 — Propagação explícita de identidade na origem

## Auditoria

A unidade anterior propagou e validou o namespace experimental em `CollectiveMemory` e `CollectiveExperienceDeposit`. A fronteira seguinte do plano exigia propagar ator, decisão, ação e consequência onde a origem é conhecida. `World.emit_event` encaminhava o contexto experimental e de episódio, mas não encaminhava os demais metadados do envelope. O runtime tampouco atribuía IDs de decisão/ação às saídas de `EpisodeRunner` ou aos registros correspondentes.

A auditoria distinguiu decisões explícitas do indivíduo de eventos automáticos produzidos por cenário, física e objetivos. O `TeamCommunicationBus` cooperativo continua separado do EventBus do mundo; sua operação não é, por si só, uma decisão neural. Valores de ação iguais não demonstram causalidade, e efeitos ambientais não podem ser atribuídos a uma decisão neural sem vínculo explícito.

O plano mestre não atribui numeração formal a esta unidade. O nome sequencial deste relatório serve apenas para rastreamento.

## Implementação

- `World.emit_event` agora encaminha, quando fornecidos explicitamente, `actor_id`, `target_id`, `decision_id`, `action_id`, `consequence`, `access_class`, `schema_version` e `provenance`, preservando o contexto de experimento e episódio.
- `EpisodeRunner` gera IDs sequenciais de decisão e ação no escopo do episódio. Os traces recebem o ID da inferência neural; o registro de ação só se vincula à decisão quando `step()` recebe a mesma tupla de ação devolvida por `decide()` no mesmo tick. Igualdade de valores não é usada para inferir causalidade.
- As escolhas neurais de publicação coletiva e de aceitação/recusa de mensagem registram ator, decisão, ação, consequência observada e proveniência `neural-output` quando chamadas pelo fluxo de decisão. Chamadas sem contexto de decisão não recebem atribuição neural presumida.
- Replay de memória coletiva ou episódica recebe seu próprio `action_id`, fonte e proveniência de política de memória; não herda o `decision_id` do trace neural calculado antes da seleção do replay.
- `EpisodeRecorder` persiste os IDs opcionais nos registros de ação e trace. Campos ausentes continuam omitidos, mantendo o formato aditivo e a compatibilidade legada.
- As comparações de reprodutibilidade dos exemplos normalizam os novos IDs exclusivos por execução, sem suprimir os demais dados comparados.

Eventos ambientais automáticos não foram enriquecidos com ator/decisão/ação por inferência. Não foi criada uma alegação universal de causalidade entre decisão e efeito físico; os metadados de consequência registram apenas resultados explícitos na origem conhecida.

## Arquivos

Produção:

- `src/neural_link_game/engine/world.py`
- `src/neural_link_game/engine/recording.py`
- `src/neural_link_game/engine/episode.py`

Testes:

- `tests/test_event_envelope.py`
- `tests/test_episode_collective_queries.py`
- `tests/test_individual_map.py`
- `tests/test_example_run_reference_main.py`
- `tests/test_example_run_single_goal_main.py`

## Testes

- Testes focados de envelope, decisão/replay, mapa individual e políticas de replay: **62 passed**.
- Suíte completa: **2.281 passed, 33 subtests passed** (65,31 s).
- `git diff --check`: sem erros na verificação pré-documentação; será repetido antes do commit.

## Limites e próximo passo

A correlação entre `decide()` e `step()` é intencionalmente restrita à identidade da tupla retornada e ao mesmo tick. Uma ação externa ou uma tupla recriada com valores iguais não é atribuída à inferência por semelhança. Eventos automáticos de cenário, física e objetivos continuam sem IDs causais presumidos. Este módulo não implementa os estados duráveis de entrega, exame, aceitação, recusa, adiamento, incorporação e uso, nem altera o barramento cooperativo.

Não foram introduzidas coordenadas, direções, distâncias, rotas, recompensas de proximidade ou estratégias específicas de missão. Bancos e históricos experimentais não foram modificados.

**Próxima unidade prevista pela ordem do plano mestre:** definir e auditar semântica/versionamento de sensores, ações, snapshots e mensagens (item 4 da Fase 0). A política de falhas observáveis/integridade transacional da Fase 0 ainda precede os portões das fases subsequentes; os estados duráveis de conhecimento continuam planejados em sua fase própria, sem antecipar ou misturar escopo.
