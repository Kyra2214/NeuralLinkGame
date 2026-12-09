# Fase 0 — Módulo 0.1: barreira do segredo de B na memória coletiva

**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** impedir que mensagens coletivas entreguem orientação espacial ou aliases semânticos equivalentes sobre B.

## Auditoria

A auditoria `audit-notes/module-03.md` confirmou que `RaySensor` já reconhece zonas `ZoneKind.GOAL` independentemente do tipo textual da entidade e que a restauração de snapshots exige autorização booleana explícita para `GoalVectorSensor`. A auditoria complementar da memória coletiva identificou uma lacuna diferente: `WorldKnowledgeMemory` sanitizava payloads por uma lista de nomes conhecidos, mas não cobria aliases semânticos de objetivo, direção, distância, destino e waypoint.

O problema confirmado era de defesa em profundidade no canal chat/memória coletiva: um produtor poderia publicar `goal_vector`, `goal_position`, `goal_distance`, `destination` ou campos equivalentes aninhados e o filtro nominal preservaria esses dados para leitura, arquivo e herança.

## Causa raiz e arquitetura anterior

A função `_sanitize_collective_payload()` removia recursivamente chaves presentes em `_COLLECTIVE_PRIVATE_KEYS`. A política era recursiva, mas a taxonomia estava incompleta e dependia somente de aliases previamente enumerados. Assim, a proteção para `position` não implicava proteção para `goal_position` ou `target_position`.

## Implementação

`src/neural_link_game/memory/world_knowledge.py` foi atualizado para incluir aliases semânticos de orientação/localização:

- vetor, posição, direção e distância de objetivo;
- posição, direção e distância de alvo;
- destino e posição/direção/distância do destino;
- waypoint;
- localização, posição, direção e distância do objetivo;
- bearing e distâncias equivalentes.

A sanitização recursiva existente foi preservada. O avaliador externo continua podendo conhecer B para verificar sucesso; o conteúdo não é adicionado à observação neural nem à memória coletiva disponível ao indivíduo.

## Testes

Foi adicionada uma regressão parametrizada em `tests/test_collective_memory_boundaries.py`. Para cada alias, o teste publica o campo dentro de uma estrutura aninhada e confirma que a leitura mantém apenas a evidência segura e remove o campo sensível e seus descendentes.

Comandos executados:

```text
PYTHONPATH=src python3 -m pytest -q tests/test_collective_memory_boundaries.py tests/test_phase1_goal_leakage_regressions.py
```

Resultado real: **34 passed in 0.49s**.

## Arquivos alterados

- `src/neural_link_game/memory/world_knowledge.py`
- `tests/test_collective_memory_boundaries.py`
- `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md`
- `audit-notes/module-00-01-secret-b.md`

## Contrato fechado

Nenhum payload coletivo pode transportar, por nomenclatura direta ou alias conhecido, coordenadas, vetor, direção, distância, destino, waypoint ou localização privilegiada de B, inclusive em estruturas aninhadas. A ausência de uma chave proibida no payload sanitizado não prova, sozinha, que campos desconhecidos sejam seguros; tipos e campos não classificados continuam sendo uma pendência explícita do módulo 0.2.

## Limitações e riscos remanescentes

Esta entrega não implementa ainda uma política positiva baseada em classificação de acesso/proveniência para campos desconhecidos, não analisa texto livre que codifique uma rota e não prova isolamento entre experimentos. Esses itens pertencem aos contratos universais, isolamento e observabilidade das fases seguintes. Nenhuma mudança foi feita em `main`, configuração de experimentos, bancos ou dados históricos.
