# Módulo 0.16 — observabilidade de tipos de mensagem desconhecidos

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** preservar tipos de mensagem não reconhecidos no recebimento do executor, sem permitir descarte silencioso ou incorporação automática.

## Auditoria

O arquivamento coletivo já preservava tipos de mensagem não agregados em `discrete_events`, e `WorldKnowledgeMemory` mantinha o payload sanitizado no chat. Porém, `_ingest_collective_messages()` tratava qualquer tipo que não fosse conhecido, `inactivity-warning`, `repeated-cell-warning` ou `transition-evidence` como um `continue` silencioso.

Isso quebrava o contrato da Fase 0 de que tipos desconhecidos não desaparecem silenciosamente. Também confundia a fronteira arquitetural: receber um registro não deve significar que ele foi interpretado, aceito ou incorporado ao conhecimento individual.

A inspeção também confirmou uma lacuna separada, fora deste módulo: evidências `transition-evidence` ainda podem ser convertidas diretamente em `individual_memory` em alguns modos de recebimento. O ciclo durável de examinar, aceitar, rejeitar, adiar, interpretar, incorporar, recuperar e usar pertence à Fase 2 e não foi antecipado.

## Implementação

`EpisodeRunner` agora:

- preserva cada mensagem recebida de tipo desconhecido em `unhandled_collective_messages`;
- expõe essas mensagens para diagnóstico sem incluí-las em `collective_chat_knowledge`;
- contabiliza `unknown_messages` e `messages_received`;
- não interpreta, aceita nem grava automaticamente mensagens desconhecidas na memória individual;
- não contabiliza como recebida uma mensagem desconhecida publicada pelo próprio indivíduo;
- propaga o estado durante a clonagem interna do episódio.

A mudança é aditiva e não altera o contrato de arquivamento, o TTL, o cursor, a sanitização do segredo de B ou o namespace experimental.

## Testes

Regressão adicionada em `tests/test_collective_chat.py`, verificando que um tipo futuro com payload desconhecido permanece observável, não vira conhecimento aceito e não é incorporado automaticamente.

Comando focado:

```text
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider \
  tests/test_collective_chat.py tests/test_episode_collective_queries.py \
  tests/test_collective_memory_boundaries.py tests/test_world_knowledge_failure_recovery.py
```

Resultado: **58 passed**.

Também foram aprovados:

- `PYTHONPATH=src python3 -m compileall -q src tests`;
- `git diff --check`.

A suíte completa será executada antes do commit.

## Limites e preservação

Este módulo não cria um ciclo de aceitação individual, não altera a política de interpretação semântica, não muda a forma de incorporar `transition-evidence`, não implementa snapshots nem transação distribuída e não transforma desconhecimento em conhecimento utilizável.

A lacuna de estados individuais de exame/aceitação/rejeição/adiamento/incorporação/uso foi registrada como dependência da Fase 2. Nenhuma configuração de experimento, banco ou histórico foi alterada.

Nenhuma coordenada, direção, distância, recompensa de proximidade ou estratégia específica de B foi introduzida.

## Próxima unidade

Revalidar o portão integrado da Fase 0: identidade, classificação, namespace, versionamento semântico e falhas recuperáveis nos caminhos de persistência e recuperação. Se os contratos já estiverem satisfeitos com evidência de fluxo real, encerrar formalmente a Fase 0; caso contrário, tratar somente a próxima lacuna pertencente à Fase 0.
