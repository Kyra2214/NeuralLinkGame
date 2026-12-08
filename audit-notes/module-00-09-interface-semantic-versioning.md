# Fase 0 — Semântica e versionamento de sensores, ações e perfis

## Auditoria

A unidade anterior propagou identidade explícita de ator, decisão, ação e consequência na origem dos eventos. A próxima dependência do plano mestre exigia definir semântica/versionamento de sensores, ações, snapshots e mensagens.

A inspeção confirmou que `SensorDescriptor` declarava apenas `name`, `output_size` e `description`, enquanto `BodyProfile.sensor_schema` persistia somente pares de nome e dimensão. Não havia contrato para versão semântica, unidade, normalização, parâmetros efetivos, ordem/significado dos canais ou classificação de acesso. Assim, dois sensores com a mesma dimensão podiam ser tratados como equivalentes mesmo com significados diferentes.

Também foi confirmado que `SkillTransferRegistry` aceitava sensores por nome exato ou prefixo (`proximity_*`) e pelo schema de ação, sem comparar versão, parâmetros ou semântica. Isso permitia classificar compatibilidade estrutural superficial como elegibilidade sensório-motora.

O módulo não implementa interação neural geral, inventário, aceitação individual de mensagens, migração completa de snapshots ou correção da allowlist de chat. Essas frentes permanecem nos módulos posteriores do plano mestre e não foram misturadas.

## Implementação

- Criado `domain/interface_contract.py` com `InterfaceContract`, contrato declarativo para sensor ou ação contendo identidade, versão, largura, semântica, unidade, normalização, parâmetros e `access_class`.
- Cada contrato possui serialização determinística e assinatura SHA-256 de sua forma canônica. A assinatura permite detectar alteração de significado, parâmetros, normalização ou classificação sem depender apenas da dimensão.
- `SensorDescriptor` agora valida nome/dimensão e expõe seu `InterfaceContract`; `SensorSuite.contracts` retorna os contratos na ordem efetiva da observação.
- `BodyProfile` mantém `sensor_schema` legado, mas exporta `sensor_contracts` e `action_contract`. Perfis legados continuam serializáveis com contratos de fallback explicitamente marcados como semântica legada, sem fingir que possuem detalhamento histórico inexistente.
- Schemas de ação existentes no formato `*_vN` são convertidos em contratos versionados por `action_contract()`. Schemas sem versão explícita são rejeitados ao construir `BodyProfile`.
- `ModularIndividual.body_profile` propaga os contratos dos descritores reais, preservando a ordem dos sensores.
- `SkillTransferRegistry` usa contratos completos quando ambos os perfis os fornecem: exige os sensores requeridos e compara suas assinaturas. O fallback nominal continua disponível somente para perfis legados sem `sensor_contracts`, preservando compatibilidade de leitura, mas não cria compatibilidade semântica nova.
- Nenhum contrato recebe coordenadas, direção, distância ou recompensa de proximidade de B. A classificação de acesso existe no contrato, mas este módulo não expõe dados privados nem autoriza sensores privilegiados.

## Arquivos

Produção:

- `src/neural_link_game/domain/interface_contract.py`
- `src/neural_link_game/domain/sensors.py`
- `src/neural_link_game/domain/body_profile.py`
- `src/neural_link_game/domain/individual.py`
- `src/neural_link_game/curriculum/skills.py`

Testes:

- `tests/test_interface_contracts.py`

## Testes

Bateria focada antes da documentação:

```text
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider \
  tests/test_interface_contracts.py tests/test_body_profiles.py \
  tests/test_skill_transfer_matrix.py tests/test_sensor_layout.py \
  tests/test_curriculum_serialization_and_generators.py \
  tests/test_modular_individual_behavior.py \
  tests/test_retention_consolidation_and_serialization.py
```

Resultado: **127 passed em 0,84 s**.

Também foi executada a compilação dos arquivos de produção alterados com `python3 -m compileall -q`, sem erro, e `git diff --check`, sem erro.

## Limites

Este módulo fecha a representação versionada e a comparação semântica dos contratos de interface, mas ainda não faz o ciclo completo de persistência/restauração dos contratos dentro de `IndividualSnapshot`, checkpoints temporais ou mensagens. A criação/restauração de sensores continua usando os caminhos existentes; sensores desconhecidos ainda devem ser tratados no módulo específico de extensibilidade e snapshots.

A presença de um contrato compatível demonstra compatibilidade declarada de interface, não transferência de pesos, aprendizagem, retenção, generalização ou uso efetivo. A avaliação de habilidades continua reportando explicitamente que pesos não são copiados automaticamente.

Perfis sem `sensor_contracts` são aceitos por compatibilidade histórica e recebem contratos de fallback. Esses contratos não recuperam semântica que não foi persistida; servem para tornar a ausência explícita e impedir que a nova API quebre leitores antigos.

**Próxima unidade prevista pela ordem do plano mestre:** política de falhas observáveis e integridade transacional da Fase 0. A integração completa dos contratos em snapshots, mensagens e migrações deverá ser tratada quando essa ordem alcançar as respectivas dependências, sem antecipar escopo.
