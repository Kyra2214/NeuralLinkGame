# Fase 0 — Módulo 0.5: contrato de namespace e isolamento de memória

## Auditoria

A memória populacional já separava arquivos por diretório, mas `PopulationMemoryManager` não persistia a identidade do experimento nem verificava essa identidade ao reabrir o diretório. Assim, um chamador poderia apontar outro experimento para o mesmo acervo e misturar herança, chat, slots e registros sem falha explícita.

Memórias legadas sem namespace continuam suportadas para não alterar silenciosamente experimentos históricos. Porém, um banco já marcado com `experiment_id` exige a mesma identidade; abrir sem identidade ou com outro experimento falha. Não é permitido anexar uma identidade retroativamente a um banco legado que já tenha histórico no heritage ou slots individuais.

## Implementação

`PopulationMemoryManager` agora aceita `experiment_id` opcional e grava a identidade em `heritage_metadata`. A validação ocorre durante a inicialização, antes da recuperação de consolidações e do alocador de slots. A presença de arquivos de slots individuais também conta como histórico, evitando que um namespace seja anexado após uma vida já iniciada.

A política é aditiva: chamadas existentes sem `experiment_id` continuam funcionando em diretórios legados sem marcador. Nenhum banco, histórico ou experimento existente foi apagado ou migrado automaticamente.

## Testes

Foram adicionadas regressões para:

- reabrir o mesmo diretório com o mesmo experimento;
- rejeitar outro `experiment_id` ou ausência de identidade em banco marcado;
- rejeitar a atribuição retroativa de identidade após criação de slot individual.

Execução focada: **64 passed, 19 subtests passed**.

Regressão ampliada de memória, herança, chat, persistência, isolamento e sensores:

```text
PYTHONPATH=src python3 -m pytest -q tests/test_collective_memory_boundaries.py tests/test_collective_memory_import_validation.py tests/test_collective_memory_integrity.py tests/test_episode_memory_repository.py tests/test_learning_memory.py tests/test_memory_retention.py tests/test_memory_sensor_integration.py tests/test_population_memory.py tests/test_population_memory_2_plus_x.py tests/test_population_memory_orphans_and_merge.py tests/test_chat_and_inherited_memory.py tests/test_world_knowledge_memory.py
```

Resultado real: **171 passed, 19 subtests passed in 1.60s**.

## Limitações

A proteção é aplicada ao `PopulationMemoryManager`; construtores de memórias isoladas usados diretamente ainda dependem de caminhos distintos fornecidos pelo chamador. A propagação universal do `experiment_id` aos envelopes, tabelas de chat/conhecimento e repositórios individuais permanece como trabalho posterior. O módulo não declara isolamento já demonstrado para chamadas legadas que deliberadamente compartilham o mesmo caminho sem namespace.
