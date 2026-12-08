# Módulo 0.31 — journal recuperável de falhas do EventBus

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base:** `10c121dd2b1a819e7741fb117868829767a392e0`  
**Escopo:** tornar falhas de entrega do `EventBus` serializáveis e restauráveis, preservando retry explícito sem declarar atomicidade global.

## Problema confirmado

O `EventBus` isolava exceções de handlers e mantinha `DispatchFailure` apenas em memória. Após reinício do processo, os eventos que falharam e a evidência de falha desapareciam, embora a arquitetura exigisse recuperação observável e o módulo 0.23 registrasse a volatilidade como lacuna da Fase 0.

## Correção implementada

`WorldEvent.from_dict()` agora valida e reconstrói envelopes serializados. `DispatchFailure.to_dict()` fornece uma representação JSON-safe que preserva evento, destinatário lógico, tipo e mensagem do erro. `EventBus.failures_snapshot()` exporta um journal versionado; `restore_failures_snapshot()` restaura as falhas sem apagá-las e deixa o retry resolver handlers registrados posteriormente.

A correção não faz retry automático, não presume que um handler ausente foi bem-sucedido e não descarta falhas quando o retry continua falhando. A identidade do handler continua sendo o nome qualificado; mudanças de código que alterem esse nome precisam de diagnóstico externo. O módulo não declara transação distribuída entre EventBus e bancos.

## Arquivos afetados

- `src/neural_link_game/engine/events.py`
- `tests/test_event_failure_journal.py`
- `audit-notes/module-00-31-event-failure-journal.md`
- `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md`

## Testes e verificações reais

A regressão focada de eventos e recuperação passou com **23 passed**. A suíte completa passou com **2.342 passed, 33 subtests passed** em **71,52 s**. `py_compile` e `git diff --check` foram aprovados.

## Limites e estado da Fase 0

O journal é uma fronteira serializável de diagnóstico e retry; ainda é responsabilidade do chamador persistir o documento em armazenamento durável e garantir que o handler restaurado seja compatível. Não há atomicidade distribuída, retry automático ou reconciliação com outros bancos. A Fase 0 permanece aberta.

**Próxima unidade:** revalidar o portão integrado e seguir para a próxima lacuna comprovada sem implementar aceitação cognitiva da Fase 2.
