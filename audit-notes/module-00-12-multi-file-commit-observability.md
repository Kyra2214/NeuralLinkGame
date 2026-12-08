# Módulo 0.12 — observabilidade de commit parcial entre arquivos SQLite

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** tornar identificável o estado parcial quando `WorldKnowledgeMemory` usa bancos principal e de chat distintos.

## Auditoria

A `round()` abre uma transação por arquivo e confirma as conexões em ordem. Quando o primeiro `COMMIT` termina e o segundo falha, não existe rollback SQLite capaz de desfazer o primeiro arquivo. O comportamento local já revertia a conexão que falhou e relançava uma exceção, mas não expunha quais arquivos haviam sido confirmados nem qual estado deveria ser reconciliado.

A unidade não trata os dois arquivos como uma transação atômica global. Ela explicita a fronteira entre atomicidade por arquivo, rollback local e consistência parcial observável.

## Implementação

- Criada `PartialCommitError`, uma exceção SQLite estruturada com:
  - `committed`: arquivos já confirmados;
  - `rolled_back`: arquivos revertidos;
  - `failed`: arquivo cujo commit falhou;
  - `cause`: erro SQLite original.
- `_leave_round()` agora registra, por rodada, `commit_status`, `committed_files`, `rolled_back_files` e `failed_file` em `stats()["last_round"]`.
- O status distingue `committed`, `rolled_back`, `failed` e `partial`.
- Em caso de commit parcial, o erro estruturado é relançado após o rollback possível das conexões restantes, sem esconder a causa original.
- As informações de diagnóstico são listas e permanecem serializáveis em JSON.

## Testes

Arquivo ampliado: `tests/test_world_knowledge_failure_recovery.py`.

- Injeta falha no segundo `COMMIT` com dois bancos SQLite.
- Confirma que o banco de chat, primeiro na ordem atual, permanece persistido.
- Confirma que o banco principal é revertido.
- Confirma os atributos da `PartialCommitError` e o diagnóstico em `stats()["last_round"]`.
- Regressão focada: **37 passed** em `test_world_knowledge_failure_recovery.py`, `test_world_knowledge_round.py` e `test_message_lifecycle.py`.
- Suíte completa: **2.291 passed, 33 subtests passed** em 73,52 s.
- Compilação do arquivo alterado e `git diff --check`: aprovados.

## Limites restantes

Esta unidade não implementa atomicidade distribuída, journal/outbox persistente, reconciliação automática por operation ID, retry semântico de uma rodada já parcialmente confirmada, tick cooperativo, snapshots ou aceitação individual de mensagens. A exceção torna o estado parcial observável; a política de recuperação e idempotência entre arquivos permanece uma unidade posterior.

Nenhuma coordenada, distância, direção, recompensa de proximidade ou estratégia específica de B foi introduzida. Bancos e históricos experimentais não foram apagados nem reescritos.

## Próxima unidade

Definir o protocolo de recuperação/idempotência para estado parcial multi-arquivo, preferencialmente com identidade de operação e registro recuperável, sem alegar transação global onde SQLite não a fornece.
