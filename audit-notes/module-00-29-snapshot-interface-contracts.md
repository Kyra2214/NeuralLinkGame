# Módulo 0.29 — contratos semânticos em snapshots individuais

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base:** `4af253251bf9ae7686fafc0067828691b0a49a25`  
**Escopo:** preservar e verificar os contratos semânticos versionados de sensores e ação durante a serialização e restauração de `IndividualSnapshot`, sem antecipar aceitação individual ou aprendizagem da Fase 2.

## Problema confirmado

`SensorSuite` e `BodyProfile` já expunham `InterfaceContract`, contendo identidade, versão, largura, semântica, unidade, normalização, parâmetros e classificação de acesso. O snapshot individual, porém, persistia apenas a configuração dos sensores. Na restauração, uma configuração com a mesma dimensão poderia ser interpretada com significado diferente sem uma comparação verificável; o contrato de ação também não era preservado no snapshot.

Essa lacuna pertence à Fase 0 porque o portão exige semântica/versionamento verificáveis após snapshot e transferência. Dimensão e nome não são prova de compatibilidade semântica.

## Correção implementada

- `IndividualSnapshot.capture()` agora persiste `interface_contracts` com os contratos completos dos sensores na ordem efetiva e o contrato de ação do `BodyProfile`.
- `to_dict()` mantém os contratos no envelope do snapshot, sem descartar campos semânticos.
- `from_dict()` valida a estrutura dos contratos, reconstrói os sensores declarados e compara assinaturas canônicas completas, incluindo semântica, unidade, normalização, parâmetros e classe de acesso.
- A restauração rejeita contrato de sensor divergente mesmo quando nome e largura permanecem iguais.
- A restauração rejeita identidade ou versão de ação divergente para os corpos circular e retangular.
- Snapshots sem `interface_contracts` continuam aceitos somente como compatibilidade legada explícita; eles não são tratados como evidência de conformidade semântica.
- Nenhuma coordenada, direção, distância, recompensa de proximidade ou estratégia específica de B foi introduzida. A barreira de B existente permanece intacta.

## Arquivos afetados

- `src/neural_link_game/domain/individual_snapshot.py`
- `tests/test_snapshot_interface_contracts.py`
- `audit-notes/module-00-29-snapshot-interface-contracts.md`
- `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md`

## Testes e verificações reais

- Focados do módulo e compatibilidade de corpos: **12 passed**.
- Regressão de snapshots, persistência, migrações, contratos e barreira de B: **68 passed**.
- Suíte completa: **2.335 passed, 33 subtests passed** em **76,29 s**.
- `py_compile` dos arquivos alterados: aprovado.
- `git diff --check`: aprovado.

## Limites e estado da Fase 0

O módulo valida contratos sensório-motores no snapshot individual. Não implementa envelope semântico de payload de mensagens cooperativas, validação universal de todos os registros heterogêneos, journal durável de falhas do `EventBus` ou os estados de recebimento/exame/aceitação/incorporação da Fase 2. A Fase 0 permanece aberta.

**Próxima unidade:** revalidar os contratos restantes do portão integrado e tratar somente a próxima lacuna comprovada, priorizando registros heterogêneos sem envelope universal ou a recuperação durável de falhas conforme o plano mestre e a evidência atual.
