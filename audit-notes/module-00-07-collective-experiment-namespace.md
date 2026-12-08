# Fase 0 — Namespace direto em `CollectiveMemory` e `CollectiveExperienceDeposit`

## Auditoria

O módulo 0.6 já propagava `experiment_id` para `WorldKnowledgeMemory`, mas os construtores de `CollectiveMemory` e `CollectiveExperienceDeposit` ainda não recebiam nem persistiam essa identidade. O isolamento dependia de diretórios/caminhos escolhidos pelos chamadores; chamadas diretas podiam abrir o mesmo SQLite sob namespaces diferentes. O formato de exportação de `CollectiveMemory` também não declarava a identidade do experimento, permitindo que o chamador tentasse importar dados em outro contexto.

O plano mestre não atribui numeração formal a este submódulo. O registro abaixo o identifica pela Fase 0 e pelo assunto, sem alterar a numeração oficial existente.

## Implementação

- Criado `memory/experiment_namespace.py`, helper comum que valida identificadores e persiste `experiment_id` na tabela `experiment_metadata` do SQLite.
- `CollectiveMemory` e `CollectiveExperienceDeposit` agora aceitam `experiment_id` opcional e validam o namespace persistido ao abrir o banco. Uma identidade divergente, ausência de identidade ao reabrir banco marcado ou associação retroativa de banco legado com histórico são rejeitadas.
- A identidade é propagada pelo fluxo `run_a_to_b_population` e por `CoreService` para ambas as memórias coletivas. O uso de um mesmo banco SQLite para as duas tabelas preserva um namespace único.
- Exportação de `CollectiveMemory` inclui `experiment_id`; importação exige correspondência exata entre namespace de origem e destino.
- A compatibilidade sem `experiment_id` permanece disponível para bancos legados não marcados. Não houve migração destrutiva, remoção de histórico ou mudança nas regras do ambiente.
- Foram ajustados testes legados sem ampliar a produção: a fixture de `PopulationMemoryManager` aceita os argumentos atuais; IDs de teste não contêm a forma numérica que o detector reserva; e testes de reprodutibilidade desconsideram `episode_id` também nos envelopes dos eventos, pois o identificador é único por execução.

## Arquivos

Produção:

- `src/neural_link_game/memory/experiment_namespace.py`
- `src/neural_link_game/memory/collective_memory.py`
- `src/neural_link_game/memory/experience_deposit.py`
- `src/neural_link_game/examples/run_a_to_b_population.py`
- `src/neural_link_game/service/core_service.py`

Testes:

- `tests/test_population_memory_2_plus_x.py`
- `tests/test_collective_memory_import_validation.py`
- `tests/test_core_service.py`
- `tests/test_example_run_a_to_b_main_setup.py`
- `tests/test_example_run_a_to_b_main_loop.py`
- `tests/test_event_envelope.py`
- `tests/test_example_run_reference_main.py`
- `tests/test_example_run_single_goal_main.py`

## Testes

- Regressão focada de namespace, importação/exportação e integração: **55 passed**.
- Suíte completa: **2.278 passed, 33 subtests passed** (63,18 s).
- `git diff --check`: sem erros.
- Antes dos ajustes mínimos de fixtures/testes, a suíte limpa da base remota apresentava 57 falhas nas mesmas categorias legadas; após o alinhamento, a suíte completa passou sem falhas.

## Limites e próximo passo

Este submódulo fecha a identidade de experimento nas duas memórias coletivas e na fronteira de importação/exportação. Não implementa os estados duráveis de recebimento, exame, aceitação, recusa, adiamento, incorporação e uso; também não completa a propagação universal de ator, decisão, ação e consequência nos produtores de eventos. Essas frentes continuam sujeitas aos portões e à ordem do plano mestre.

Não foram adicionadas coordenadas, direções, distâncias, rotas ou recompensas de proximidade de B, nem soluções específicas para a missão. Os bancos e históricos experimentais existentes não foram modificados.

**Próxima unidade planejada:** propagar ator/decisão/ação/consequência na origem, conforme a próxima etapa já indicada no plano mestre. Ela só será iniciada após o commit e a confirmação do push deste submódulo.
