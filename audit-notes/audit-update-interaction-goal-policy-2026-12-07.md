# Atualização da auditoria — reconciliação de proteção de B e lacunas de interação

**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo desta atualização:** leitura estática do código e dos testes existentes na branch. Nenhum teste foi executado nesta etapa. Nenhum arquivo de produção foi alterado.

## 1. Correção de classificação: duas brechas de B já têm correção no código desta branch

A auditoria anterior apontou M3-01 e M3-02 como abertas. A leitura direta do código atual encontrou implementação e regressões correspondentes:

- `domain/sensors.py`: `_is_goal_entity()` reconhece `entity_type == "goal"` e também `CircularZone.kind == ZoneKind.GOAL`. `RaySensor._prepare_targets()` e `ProximitySensor.nearest_target()` filtram essa semântica.
- `domain/individual_snapshot.py`: `_sensor_from_dict()` rejeita `goal_vector` por padrão e exige booleano explícito. `IndividualSnapshot.from_dict()` valida os sensores; `instantiate()` também exige autorização contextual.
- `tests/test_phase1_goal_leakage_regressions.py`: cobre zona GOAL com tipo textual alternativo, bloqueio do snapshot sem autorização, autorização explícita nas duas etapas, metadata booleana inválida e caminho A→B padrão sem GoalVectorSensor.
- `CORRECOES_FASE_01_VAZAMENTO_B_2026-12-06.md` registra a execução histórica de 41 testes focados e 2226 testes na suíte completa, mas esse registro pertence àquela execução e não foi reexecutado nesta atualização.

**Reclassificação:** M3-01 e M3-02 não devem continuar sendo descritos como ausentes no código atual desta branch. A implementação e testes existem. A validade comportamental ainda depende de execução atual e de revisão do contrato de autorização.

## 2. Risco remanescente: autorização de B por metadata da própria fase

`PhaseLoader` lê `phase.metadata["allow_goal_guidance"]` e aceita `True` booleano. `build_sensors_from_config()` então permite `GoalVectorSensor` ou `ProximitySensor("goal")`.

Isso é uma autorização explícita, não um bypass de snapshot. Porém, para a regra do projeto de que B não deve orientar a exploração, uma fase não deveria conseguir habilitar esse canal para o indivíduo apenas por metadata comum. A política de missão precisa prevalecer sobre a configuração de sensores. Se houver uso de depuração, deve ser separado da observação entregue ao cérebro e não ser serializável/herdável como sensor do agente.

**Teste requerido:** uma missão com B oculto e metadata `allow_goal_guidance=True` deve continuar sem fornecer vetor, distância ou direção ao cérebro. Qualquer ferramenta de observador/debug deve demonstrar isolamento do canal neural.

## 3. Chave/porta: validação ainda permite configurações ambíguas

Leitura de `domain/phase_validation.py::_validate_references()` encontrou:

- Porta com `key_id` vazio passa sem exigir chave.
- Uma chave pode ser referenciada por várias portas.
- Várias chaves podem compartilhar o mesmo `key_id`.
- Chaves órfãs não são rejeitadas.
- A validação tem dois blocos separados para porta/chave, com checagens parcialmente sobrepostas e critérios diferentes para o valor default `main-key`.
- O primeiro bloco trata chave ausente usando default `main-key`; o segundo só considera `key_id` explicitamente presente. A duplicação torna a regra difícil de auditar e propensa a divergência.

O contrato solicitado é de pares independentes e inequívocos. A validação precisa operar sobre o conjunto inteiro, construir uma relação um-para-um entre chaves e portas trancadas e rejeitar órfãos, duplicatas, ausência de referência obrigatória e referências ambíguas. Se portas sem chave forem uma categoria válida, isso precisa ser representado por estado/propriedade explícita e não por string vazia ambígua.

**Testes requeridos:** duas duplas válidas; chave órfã; porta trancada sem key_id; ID duplicado em chaves; duas portas apontando à mesma chave; key_id inexistente; porta já aberta sem chave; codec/editor/runtime concordantes.

## 4. Interação neural: o contrato do indivíduo ainda é somente movimento

`ModularIndividual.action_size` deriva de `DirectionalMovement` ou `DifferentialDriveMovement`; o contrato padrão é `direction_xy_v1` com duas saídas. `act()` aplica movimento/direção ou controle diferencial. Não há ação geral de interação no contrato de ação do cérebro.

O runtime possui `InventoryCondition`, `OpenDoorAction` e regras de cenário. São mecanismos executados pelo `ScenarioSystem` quando uma regra configurada é satisfeita; não constituem uma escolha neural geral de interagir com um alvo percebido.

Também não foi localizado um `InventorySensor`. O snapshot persiste `inventory_items`, mas persistência de inventário não significa que o cérebro observe o próprio inventário.

**Consequência:** o motor pode representar chave, inventário e porta, mas ainda não oferece a interface neural geral que permita ao indivíduo decidir tentar uma interação ao alcance. Adicionar uma regra automática para abrir a porta ao coletar a chave violaria o contrato solicitado.

**Direção de projeto:** ação geral de interação com alvo/contexto percebido, resolução pela capacidade/regra da entidade no mundo e resultado retornado como experiência. Inventário próprio deve ser observável sem revelar associações secretas nem B. Chave coletada apenas habilita; não abre.

## 5. Pipeline de chat: aceite explícito existe, mas a ingestão ainda é fechada por nomes

A implementação atual confirma que `accept_collective_semantic_message()` é explícito e `_interpret_collective_semantic_message()` só interpreta mensagens aceitas. Porém:

- `send_collective_chat()` valida tipos por conjunto fixo de nomes.
- `_ingest_collective_messages()` também usa conjunto fixo `chat_types`.
- Mensagens fora dos tipos conhecidos avançam o cursor e podem ser ignoradas sem estado de rejeição recuperável.
- O método de ingestão guarda mensagens recebidas em memória local, mas a classificação e o aceite continuam ligados aos tipos semânticos conhecidos.
- `transition-evidence` segue um fluxo agregado separado e pode alimentar overlay conforme flags, sem equivaler a conhecimento factual aceito.

**Requisito:** envelope genérico deve ser capturado e preservado mesmo quando o tipo é desconhecido. Classificação pode decidir que um evento é operacional, privado ou candidato a compartilhamento, mas não pode impedir a captura nem apagar mensagem desconhecida silenciosamente. A política de compartilhamento e o aceite individual precisam ser estados explícitos.

## 6. Estado dos testes e limites desta atualização

- Encontrado: `tests/test_phase1_goal_leakage_regressions.py` e testes de conhecimento semântico.
- Não encontrado por busca textual nesta revisão: teste focalizado que imponha integridade um-para-um para todos os pares de chaves/portas.
- Não encontrado: contrato de ação neural de interação e sensor de inventário.
- Não foi executado pytest, unittest, Android/JUnit, build ou simulação nesta atualização.
- Nenhuma alteração de produção, CI, PR, merge ou alteração de `main`.

## 7. Próxima sequência de regressões

1. Criar testes para a política de missão prevalecer sobre `allow_goal_guidance`.
2. Criar matriz de integridade um-para-um chave/porta e testar editor/codec/runtime.
3. Criar teste de contrato de ação geral e observação de inventário, incluindo chave correta/incorreta e tentativa sem chave.
4. Criar teste de evento/mensagem com tipo inédito que percorra captura e armazenamento sem allowlist.
5. Testar aceite, rejeição, confiança, proveniência e consulta semântica em fluxo ponta a ponta.
6. Executar testes focados e depois a suíte completa; registrar exatamente comandos e resultados.

**Conclusão:** a proteção por tipo alternativo de zona e a restauração de snapshot têm implementação e regressões existentes, mas falta revalidar execução e fechar a política de autorização. As lacunas mais concretas agora são a política de missão sobre B, integridade global dos pares, ação neural geral de interação, observação do inventário e ingestão extensível sem perda silenciosa.
