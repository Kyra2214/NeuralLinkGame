# Fase 0 — Recuperação observável do despacho de eventos

## Auditoria

A auditoria de falhas observáveis confirmou que `EventBus.dispatch_pending()` removia o evento da fila antes de executar os handlers. Uma exceção interrompia os handlers seguintes e não deixava registro recuperável do destinatário que falhou. No `World.finish_step()`, a exceção também impedia a atualização de `recent_events`, podendo deixar a visão do mundo no tick anterior.

O escopo desta unidade foi deliberadamente limitado ao barramento de eventos. O fechamento de `WorldKnowledgeMemory`, a fila de chat e a consistência entre múltiplos arquivos SQLite permanecem unidades posteriores do mesmo item 5 da Fase 0.

## Implementação

- Criado `DispatchFailure`, registro imutável com evento, nome do handler, tipo e mensagem da exceção.
- `EventBus.dispatch_pending()` agora isola cada handler: uma falha não impede os demais handlers específicos nem os wildcard de receberem o mesmo evento.
- A entrega do evento continua sendo contabilizada em `dispatch_pending()`, enquanto a falha fica disponível em `EventBus.failures` para observabilidade.
- Adicionado `retry_failed()`, que tenta novamente somente os destinatários que falharam. Handlers que já receberam o evento com sucesso não são chamados novamente pelo retry.
- O comportamento mantém a identidade original do evento e não cria coordenadas, direções, distâncias, recompensas de proximidade ou estratégias relacionadas a B.

## Arquivos

Produção:

- `src/neural_link_game/engine/events.py`

Testes:

- `tests/test_event_dispatch_failures.py`

## Testes

```text
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider \
  tests/test_event_dispatch_failures.py tests/test_event_envelope.py \
  tests/test_individual_map.py
```

Resultado: **25 passed em 0,43 s**.

## Limites

A unidade não implementa dead-letter persistente, journal de múltiplos bancos, retry entre processos ou atomicidade do tick cooperativo. O registro de falhas permanece em memória e deve ser integrado ao protocolo de recuperação/persistência próprio em uma unidade posterior.

A fila de eventos ainda pode ser perdida se o processo terminar antes de o chamador persistir o relatório de falha; isso permanece aberto no escopo de integridade transacional. O retry exige que o mesmo handler continue inscrito e identifica o destinatário pela qualificação registrada.

**Próxima unidade:** corrigir a semântica de flush/close de `WorldKnowledgeMemory`, preservando lotes pendentes após falha e propagando erro de commit. A consistência multi-arquivo continuará separada.
