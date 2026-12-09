# Fase 0 — Módulo 0.2: envelope universal de evento e classificação de acesso

**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** definir um envelope versionado e extensível para identidade, atores, decisões, consequências, proveniência e classificação de acesso.

## Auditoria

`WorldEvent` continha apenas `sequence`, `tick`, `name` e `payload`. O barramento mantinha ordem FIFO, mas não havia contrato comum para identificar experimento, episódio, ator, alvo, decisão, ação, consequência, proveniência ou política de exposição. Metadados adicionais poderiam ser descartados ou codificados de forma inconsistente por cada produtor.

## Implementação

`src/neural_link_game/engine/events.py` agora define:

- `AccessClass` com `public`, `individual`, `restricted`, `mission_secret` e `debug`;
- campos opcionais de identidade de experimento/episódio, ator, alvo, decisão e ação;
- consequência estruturada, versão semântica e proveniência;
- validação de sequência, tick, nome, classificação e schema;
- `WorldEvent.to_dict()` preservando campos desconhecidos dentro do payload;
- `EventBus.publish(..., **metadata)` com allowlist explícita de metadados e falha observável para metadados não reconhecidos.

A assinatura legada `publish(tick, event_name, payload)` continua válida e assume `AccessClass.PUBLIC` para preservar compatibilidade dos produtores atuais. O envelope é aditivo; ele ainda não foi propagado automaticamente a todos os emissores do motor.

## Testes

Novo arquivo: `tests/test_event_envelope.py`, cobrindo identidade/classificação, compatibilidade legada, rejeição de metadados desconhecidos e validação de schema/classificação.

O primeiro comando planejado citou `tests/test_world_event_bus.py` e `tests/test_episode_events.py`, que não existem nesta árvore, portanto nenhum teste foi executado por esse comando. O fallback executado foi:

```text
PYTHONPATH=src python3 -m pytest -q tests/test_event_envelope.py tests/test_collective_chat.py tests/test_phase1_goal_leakage_regressions.py
```

Resultado real: **22 passed in 0.29s**.

## Limitações e próximo passo

O módulo fecha o contrato puro, mas não permite declarar que todo o fluxo já carrega a identidade universal: produtores existentes ainda usam a chamada legada e o envelope não foi persistido no episódio ou encaminhado automaticamente à memória. Essa integração será tratada em um módulo posterior, sem mascarar a diferença entre componente implementado e componente conectado.

Não houve alteração em `main`, bancos, configuração de experimentos, CI, PR ou merge.
