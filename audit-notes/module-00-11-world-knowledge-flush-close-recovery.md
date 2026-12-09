# Módulo 0.11 — recuperação de flush/close da memória coletiva

**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** `WorldKnowledgeMemory`, preservação de lote pendente e propagação de falhas no fechamento.

## Auditoria

A implementação anterior removia `_pending_chat` antes de executar os `INSERT`s em lote. Se a escrita falhasse, o contexto SQLite podia fazer rollback, mas a fila em memória já havia sido apagada. O caminho `close()` também capturava falhas de flush e de `COMMIT` sem sinalizar ao chamador; assim, o objeto podia parecer fechado com persistência incompleta.

A auditoria revalidou que o caminho de saída normal de `round()` continua responsável pelo flush e que falhas da rodada devem desfazer a transação da rodada. A unidade não altera o contrato de rollback de uma rodada explicitamente falha e não trata atomicidade entre múltiplos arquivos SQLite.

## Implementação

- `_flush_pending_chat()` agora copia o lote, executa a escrita e só limpa `_pending_chat` depois que o contexto de escrita termina com sucesso. Uma falha deixa o lote disponível para retry explícito.
- `_leave_round()` não limpa mais o lote quando a saída normal da rodada falha durante o flush; o lote permanece recuperável também nesse caminho.
- `close()` não descarta mais o lote quando o flush falha.
- `close()` acumula a primeira falha de flush ou `COMMIT`, tenta rollback do handle que não confirmou, fecha os handles e relança a falha depois da limpeza de recursos. Portanto, fechamento não é declarado silenciosamente bem-sucedido.
- Exceções de execução recuperáveis são propagadas; interrupções do processo não são convertidas em falhas silenciosas.

## Testes

Novo arquivo: `tests/test_world_knowledge_failure_recovery.py`.

- Falha injetada no writer mantém o lote em `_pending_chat`.
- Falha injetada no flush durante `close()` é observável e mantém o lote recuperável.
- Falha injetada no flush durante a saída de `round()` é observável e mantém o lote recuperável.
- Regressão focada: **36 passed** em `test_world_knowledge_failure_recovery.py`, `test_world_knowledge_round.py` e `test_message_lifecycle.py`.
- Suíte completa: **2.290 passed, 33 subtests passed** em 71,10 s.
- `git diff --check` aprovado antes da documentação.

## Limites restantes

Esta unidade não implementa commit distribuído entre os arquivos principal e de chat, journal de recuperação, reconciliação multi-arquivo, tick cooperativo, aceitação individual de mensagens, snapshots ou qualquer mecanismo específico de orientação para B. Nenhuma coordenada, distância, direção, recompensa de proximidade ou estratégia herdada foi introduzida; bancos e históricos experimentais não foram apagados ou reescritos.

## Próxima unidade

Tratar separadamente a consistência multi-arquivo de `WorldKnowledgeMemory` quando `database_path` e `chat_database_path` são distintos, com protocolo de recuperação/diagnóstico de estado parcial. A unidade seguinte deve preservar o escopo do plano mestre e não acumular mudanças deste módulo.
