# Módulo 0.22 — integração da memória episódica gerenciada

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** ligar o `EpisodeMemoryRepository` ao contexto canônico de experimento do `CoreService` e comprovar a persistência no fluxo gerenciado, inclusive após reprodução, retomada e importação.

## Achado revalidado

No SHA-base `5d404cad43495cedd90e717be7b63fa765bacc00`, `_build_coordinator()` criava checkpoints e memória coletiva com `experiment_id`, mas não criava nem injetava um `EpisodeMemoryRepository`. Assim, `EvolutionCoordinator.begin_generation()` não instalava o callback de persistência episódica no caminho gerenciado do `CoreService`, apesar de o repositório suportar identidade por linha desde o módulo 0.21.

## Correção

- `CoreService._build_coordinator()` cria `runs/<experiment_id>/episode-memory.sqlite3` com `experiment_id` canônico e injeta a instância no coordenador.
- O coordenador gerenciado recebe conjuntamente `ExperimentRepository`, `experiment_id` e repositório episódico; a construção rejeita ausência ou incompatibilidade de identidade.
- `start_experiment()` valida o repositório episódico e sua identidade antes de gerar metadados ou criar o experimento.
- A retomada usa a mesma construção vinculada ao identificador canônico; não atribui mais o `experiment_id` diretamente depois do construtor.
- O handler de conclusão passou a ser um objeto chamável serializável, em vez de uma função local. Isso é necessário porque as sessões ao vivo serializam a população para recuperação; a regressão foi encontrada na suíte completa e corrigida antes da conclusão.
- Foram cobertos persistência real por geração, reabertura, rejeição de acesso como outro experimento, identidade em reprodução/restauração e importação compatível/incompatível. O modo standalone sem contexto continua funcionando nos testes próprios do repositório; bancos legados seguem sujeitos a `allow_legacy=True`.

O identificador está no banco exclusivo do experimento e em cada episódio gravado. Nenhum banco ou histórico de experimento preexistente foi migrado ou modificado nesta tarefa.

## Verificações

- Testes focados de persistência, serviço gerenciado, importação e retomada: **74 passed**.
- Suíte completa: **2.304 passed, 33 subtests passed** em 68,98 s.
- `python3 -m compileall -q src tests`: aprovado.
- `git diff --check`: aprovado.
- Teste de execução real: duas gerações gravadas no banco episódico, com todos os registros vinculados ao experimento A; reabertura vinculada a B rejeitada.

## Estado

A integração episódica gerenciada solicitada está concluída. Isso não encerra por si só a Fase 0. A reavaliação integrada dos cinco contratos permanece como etapa seguinte; o ciclo individual de aceitação, interpretação e incorporação continua fora de escopo, reservado à Fase 2.
