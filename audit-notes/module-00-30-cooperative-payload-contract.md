# Módulo 0.30 — contrato semântico do payload cooperativo

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base:** `4a556ea2a6c544f195a61eb3a37e545269b402e0`  
**Escopo:** preservar identidade semântica, versão e largura do payload numérico cooperativo no executor real e no snapshot do bus, sem antecipar estados de aceitação individual da Fase 2.

## Problema confirmado

`TeamMessage` carregava remetente, destinatário, canal, tick e uma tupla numérica de largura fixa, enquanto `CooperativeDecisionCodec` decodificava os valores apenas pela posição. A dimensão não identificava o significado das posições e o snapshot do bus não preservava esse contrato. Assim, mensagens com a mesma largura, mas semântica incompatível, poderiam ser entregues ao cérebro sem falha observável.

Essa lacuna pertence à Fase 0 porque o plano exige versionamento semântico de mensagens e ações, além de preservação durante snapshots e transferência.

## Correção implementada

`TeamMessage` agora aceita `payload_contract` aditivo, validando versão 1, largura igual ao payload e semântica não vazia. `to_dict()` e o snapshot do `TeamCommunicationBus` preservam esse campo sem modificar a versão pública existente do snapshot; snapshots legados continuam carregando mensagens sem contrato de modo explicitamente compatível.

`CooperativeDecisionCodec` expõe o contrato esperado do seu payload, publica mensagens com esse contrato e rejeita, antes da decodificação, uma mensagem que declara contrato diferente. Adaptadores legados que não possuem o campo continuam sendo aceitos sem que um contrato ausente seja promovido a conformidade.

Nenhum objetivo, recompensa, coordenada, direção, distância ou proxy de B foi adicionado. O payload cooperativo continua sendo saída escolhida pela rede, não uma ordem externa.

## Arquivos afetados

- `src/neural_link_game/cooperation/team.py`
- `src/neural_link_game/cooperation/codec.py`
- `tests/test_cooperative_payload_contract.py`
- `audit-notes/module-00-30-cooperative-payload-contract.md`
- `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md`

## Testes e verificações reais

A regressão cooperativa ampliada passou com **84 passed**. A suíte completa passou com **2.340 passed, 33 subtests passed** em **71,19 s**. A compilação dos arquivos alterados e `git diff --check` foram executados e aprovados.

## Limites e estado da Fase 0

O módulo cobre o payload do codec cooperativo e o bus em memória. Não cria envelope universal para todas as mensagens coletivas, não implementa destinatário/compreensão/aceitação duráveis e não resolve a recuperação persistente de falhas do `EventBus`. A Fase 0 permanece aberta.

**Próxima unidade:** revalidar o portão integrado e tratar somente a próxima lacuna comprovada, sem avançar para aceitação cognitiva ou aprendizagem da Fase 2.
