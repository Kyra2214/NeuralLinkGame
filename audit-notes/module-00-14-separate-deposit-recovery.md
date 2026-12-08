# Módulo 0.14 — recuperação do arquivamento em depósito separado

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** arquivamento TTL entre `WorldKnowledgeMemory` e `CollectiveExperienceDeposit` quando os arquivos SQLite são distintos.

## Auditoria

O depósito já possuía cursor persistente por mapa, `INSERT OR IGNORE` para eventos discretos e agregação idempotente por cursor. Esse desenho permite recuperar o intervalo entre o commit do depósito e a exclusão da mensagem no chat: se o processo cair depois do primeiro commit, a mensagem permanece no chat, o cursor já avançou e uma nova tentativa não duplica o depósito; depois a exclusão pode ser concluída.

Foram encontrados dois problemas na integração real. Primeiro, `WorldKnowledgeMemory` escolhia `archive_in_transaction()` apenas porque o método existia no arquivador, mesmo quando o depósito estava em outro arquivo; nesse caso, a conexão do chat tentava consultar tabelas que só existiam no depósito. Segundo, após reabrir a memória, `configure_message_lifecycle()` não reconstruía os mapas já persistidos, impedindo a retomada do TTL e a exclusão recuperadora.

## Implementação

- O caminho `archive_in_transaction()` agora só é usado quando o `path` do depósito coincide com `chat_database_path`.
- Para depósito em arquivo separado, o arquivador externo continua usando sua própria transação e o cursor persistente como marcador idempotente.
- Ao configurar o ciclo de vida após reinício, os mapas existentes são carregados de `collective_messages` e recebem novas filas de marcas de rodada.
- A transação conjunta para chat e depósito no mesmo arquivo foi preservada sem alteração.

## Testes

Arquivo ampliado: `tests/test_world_knowledge_failure_recovery.py`.

O teste de regressão injeta falha no `DELETE` do chat depois do commit do depósito separado, verifica que o cursor avançou sem duplicação, fecha e reabre a memória, reativa o TTL e confirma que a mensagem é removida na tentativa seguinte e que o depósito mantém exatamente um evento.

- Regressão focada: **53 passed** em recuperação, rodada, ciclo de mensagens, depósito e arquitetura 2+X.
- Suíte completa: **2.293 passed, 33 subtests passed** em 72,52 s.
- Compilação e `git diff --check`: aprovados.
- A suíte completa será registrada após a execução final desta unidade.

## Limites restantes

A unidade não implementa transação distribuída entre arquivos, outbox global ou undo de um depósito já confirmado. A consistência é eventual e recuperável por cursor; o estado intermediário permanece observável pela presença simultânea da mensagem no chat e do cursor avançado no depósito.

Nenhuma coordenada, distância, direção, recompensa de proximidade ou estratégia específica de B foi introduzida. Bancos e históricos experimentais não foram apagados nem reescritos.

## Próxima unidade

Auditar a reconciliação explícita entre o journal de `WorldKnowledgeMemory` e o cursor do depósito, verificando se uma operação de arquivamento pode ser correlacionada por identidade estável sem duplicar eventos nem confundir aceitação individual com arquivamento coletivo.
