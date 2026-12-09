# Módulo 0.13 — journal de operação e recuperação idempotente multi-arquivo

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** identidade de operação, marcador durável por arquivo e diagnóstico após reabertura.

## Auditoria

A unidade 0.12 tornou o commit parcial observável apenas durante a chamada que falhava. Depois de reiniciar ou reconstruir a memória, não havia registro persistente comum que permitisse saber, pelo mesmo identificador, qual arquivo havia confirmado a operação. O depósito de experiências já possui cursores idempotentes, mas esse padrão não era aplicado à rodada multi-arquivo de `WorldKnowledgeMemory`.

Os usos de `round()` foram revalidados: a nova assinatura permanece compatível com chamadas existentes e aceita `operation_id` opcional. O journal foi limitado à fronteira da rodada; não foram alterados tick cooperativo, snapshots, aceitação de mensagens ou registros de experiência individuais.

## Implementação

- Adicionada a tabela aditiva `world_knowledge_operations` nos bancos principal e de chat.
- `round(operation_id=...)` aceita identidade explícita; quando omitida, gera um identificador único para a rodada externa.
- O marcador da operação é inserido dentro da transação de cada arquivo. Portanto, após reinício:
  - marcador nos dois arquivos significa `committed`;
  - marcador em apenas um arquivo significa `partial`;
  - ausência em todos significa `not_found`.
- Adicionado `operation_status(operation_id)`, que retorna status, arquivos confirmados, arquivos pendentes e registros por arquivo.
- `operation_id` já registrado é recusado antes de novas gravações, evitando replay silencioso e duplicação de dados. Rodadas aninhadas precisam compartilhar a mesma identidade.
- O protocolo é deliberadamente diagnóstico e conservador: não desfaz dados já confirmados nem executa retry automático de uma operação ambígua.

## Testes

Arquivo ampliado: `tests/test_world_knowledge_failure_recovery.py`.

- Journal confirmado nos dois bancos após rodada bem-sucedida.
- Journal parcial detectável após falha do segundo commit.
- Estado parcial preservado após fechar e reabrir a memória.
- Reuso de `operation_id` confirmado ou parcialmente confirmado é rejeitado.
- Diagnóstico continua serializável em JSON.
- Regressão focada: **38 passed** em `test_world_knowledge_failure_recovery.py`, `test_world_knowledge_round.py` e `test_message_lifecycle.py`.
- Compilação e `git diff --check`: aprovados.
- Suíte completa: **2.292 passed, 33 subtests passed** em 75,07 s.

## Limites restantes

O journal fornece identidade e detecção recuperável, mas não implementa transação distribuída, undo de dados já confirmados, retry automático semântico, outbox com payload completo, reconciliação de efeitos externos ou recuperação de uma operação parcialmente confirmada. O chamador precisa observar `operation_status()` e aplicar uma política explícita antes de iniciar uma nova operação.

Nenhuma coordenada, distância, direção, recompensa de proximidade ou estratégia específica de B foi introduzida. Bancos e históricos experimentais não foram apagados nem reescritos.

## Próxima unidade

Auditar os efeitos de arquivamento entre chat e `CollectiveExperienceDeposit`, especialmente quando o depósito está em arquivo separado, e verificar se cursor, lote e journal conseguem impedir duplicação ou perda após reinício. Essa unidade deve permanecer separada de aceitação individual e de snapshots.
