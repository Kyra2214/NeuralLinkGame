# Auditoria da Fase 11: cérebro neural

**Data:** 2026-12-06  
**Branch:** `audit/phase-11-neural-brain-validation-2026-12-06`  
**Base:** `main` em `6dca6f5`

## Escopo auditado

Foram inspecionados `domain/brain.py`, `domain/brain_inspector.py`, `domain/individual_snapshot.py`, `neural/`, `persistence/brain_repository.py`, os contratos de sensores/ações e as integrações do executor padrão. A auditoria cobriu cálculo neural, dimensões, inicialização, clonagem, mutação, topologias, serialização, snapshots, persistência, isolamento e compatibilidade com observações.

## Evidência executada

Os seguintes comandos foram executados localmente com `PYTHONPATH=src python3 -m pytest -q`:

- `tests/test_neural_network_lifecycle.py`, `tests/test_neural_reference_calculations.py`, `tests/test_evolvable_topology.py`, `tests/test_individual_component_contract.py`, `tests/test_sensor_layout.py`, `tests/test_observation_mask.py`: **22 passed** em 0,52 s.
- `tests/test_individual_lifecycle.py`, `tests/test_individual_diagnostics.py`, `tests/test_individual_component_contract.py`, `tests/test_json_document_contract.py`, `tests/test_binary_integrity.py`, `tests/test_persistence_migrations_main.py`: **71 passed** em 0,45 s.
- `tests/test_example_run_a_to_b_make_life.py`, `tests/test_integration_consolidation.py`, `tests/test_heterogeneous_topologies.py`, `tests/test_topology_mutation_edges.py`, `tests/test_memory_sensor_integration.py`: **74 passed** em 7,10 s.

Esses números são resultados desta execução local e não são resultados de CI.

## Constatações

- **Implementado e testado:** rede feedforward autoral com ativações declaradas, dimensões estáveis, validação de entradas/parâmetros, inicialização determinística por seed, cálculo com trace, clone independente e mutação determinística.
- **Implementado e testado:** serialização versionada e restauração de configuração, pesos, biases e seed; `FileBrainRepository` usa escrita temporária e substituição atômica; `NetworkInspector` expõe camadas, parâmetros e ativações sem alterar o cérebro.
- **Implementado e testado:** snapshots de indivíduo preservam a identidade do cérebro e restauram estado corporal/sensores; a dimensão sensorial permanece parte explícita do contrato.
- **Implementado e testado:** topologias evolutivas e interfaces heterogêneas são rejeitadas quando incompatíveis; os testes de integração confirmam que o executor padrão não injeta `GoalVectorSensor` nas vidas A→B e que os raios/proximidade não usam `goal` como alvo nesse caminho.
- **Não comprovado:** funcionamento do Android, JUnit/Kotlin, aparelho físico, desempenho, aprendizagem, resolução de desafios complexos ou competência geral. Nenhum desses itens foi executado nesta fase.

## Regra de B e limitação encontrada

O cérebro neural não possui campo próprio para B e recebe somente a tupla de observação fornecida pelo contrato. No caminho padrão auditado, a construção de vidas remove `GoalVectorSensor`, e os testes acima verificam essa proteção.

Permanece, contudo, uma limitação de fronteira: `GoalVectorSensor` ainda pode ser construído por configuração de baixo nível (`build_sensors_from_config`) e restaurado por `IndividualSnapshot`. Esse caminho é capaz de expor direção e distância relativas até a chegada. Não foi alterado nesta fase porque a implementação padrão já remove o sensor e a correção exigiria decidir explicitamente se a API de baixo nível deve rejeitar ou apenas marcar esse sensor como reservado a cenários autorizados. Portanto, a ausência de vazamento está **validada parcialmente**, não como invariância para qualquer configuração arbitrária.

## Conclusão da fase

A Fase 11 está **tecnicamente validada nos testes Python direcionados**, com a limitação de configuração de `GoalVectorSensor` registrada acima. Isso não equivale a declarar aprendizagem ou capacidade de resolver missões. A branch contém documentação da auditoria; não houve alteração de código de produção, testes, `main`, CI ou merge.
