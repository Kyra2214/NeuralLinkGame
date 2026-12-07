# Fase 0 — Módulo 0.6: namespace e classificação na fronteira da memória coletiva

## Auditoria

O `PopulationMemoryManager` passou a registrar `experiment_id`, mas `WorldKnowledgeMemory` ainda aceitava qualquer banco e o canal de mensagens não persistia classificação de acesso. A sanitização de payload removia coordenadas e aliases de B, porém não distinguia dados públicos, individuais, restritos ou segredo de missão.

## Implementação

`WorldKnowledgeMemory` agora:

- aceita `experiment_id` opcional e grava/valida o namespace no metadata do banco principal e do banco de chat separado;
- rejeita reabertura com outro experimento ou sem identidade quando o acervo já está marcado;
- rejeita anexar identidade retroativamente a banco legado com histórico;
- migra o schema de mensagens para adicionar `access_class` sem deslocar as colunas existentes;
- persiste e devolve a classificação no caminho normal e no cache de rodada;
- aceita mensagens `public` e mensagens `individual` somente com `recipient_id`;
- rejeita `restricted`, `mission_secret` e `debug` no canal coletivo.

O fluxo principal `run_a_to_b_population` passa o `experiment_id` ao gerenciador e ao `WorldKnowledgeMemory`. Chamadas legadas sem identidade permanecem funcionando em bancos não marcados.

## Testes

Regressão focada de schema, chat, cache, lifecycle, memória de mundo e namespace: **71 passed**.

Regressão ampliada de memória, sensores, exemplos, herança e integração: **207 passed, 19 subtests passed**.

## Limitações

`CollectiveMemory` e `CollectiveExperienceDeposit` ainda dependem do isolamento de caminho/gerenciador e não recebem diretamente `experiment_id`. Classes restritas não são armazenadas no canal coletivo; se forem necessárias, devem seguir um repositório privado/restrito próprio. A propagação universal de ator, decisão, ação e consequência aos produtores permanece pendente.
