# Módulo 0.25 — classificação explícita nos eventos produzidos por `World`

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base:** `0f26d94399bfd1315fd02e22717a6c4fc22bdc74`  
**Escopo:** impedir que a API de produção de eventos de `World` converta silenciosamente uma classificação omitida em `PUBLIC` durante episódios gerenciados e classificar explicitamente os produtores internos auditados.

## Achado confirmado

`World.emit_event()` declarava `access_class=AccessClass.PUBLIC`. Assim, o barramento estrito recebia uma classificação válida, mas não conseguia detectar que o produtor a omitiu. A exigência implementada em `EventBus(require_context=True)` não fechava essa rota de omissão na API usada pelo fluxo gerenciado.

A revisão estática encontrou **36 chamadas** a `emit_event()` na árvore `src/neural_link_game`; antes da correção, os produtores internos auditados não passavam classe de acesso. Foram examinados os payloads e a finalidade operacional de cada família de eventos. Não foram alterados nomes, conteúdo, sequência ou regra de despacho dos eventos.

## Correção e decisões de classificação

- O parâmetro `World.emit_event(..., access_class=...)` agora aceita `None` como ausência explícita, em vez de declarar `PUBLIC` como default.
- Se `EventBus.require_context=True`, `World` rejeita ausência de `access_class` antes de publicar. A falha não avança a sequência nem coloca evento na fila.
- Fora do modo normativo, `None` continua mapeado para `PUBLIC` como compatibilidade explícita de caminhos standalone/legados. Classificações fornecidas pelo chamador são preservadas.
- Todas as 36 chamadas internas em `carry`, `episode`, `objectives`, `physics`, `scenario` e `world` agora passam classe explícita. Nenhuma chamada interna fica dependente do fallback.
- Eventos associados a ações ou memória individual usam `INDIVIDUAL`; estados e resultados de objetivos, fases e entrada/chegada em zona GOAL usam `MISSION_SECRET`; eventos físicos e de cenário não compartilháveis usam `RESTRICTED`; o marcador técnico de passo usa `DEBUG`. `zone.enter` escolhe `MISSION_SECRET` para `ZoneKind.GOAL` e `RESTRICTED` para outras zonas.

Esta classificação define metadados do envelope; não afirma que todos os consumidores downstream já a aplicam uniformemente. A filtragem universal por classe, validação de envelopes importados e propagação de proveniência continuam dependências abertas da Fase 0.

## Compatibilidade e limites

A unidade mantém `World()` standalone e produtores legados compatíveis. Eventos de bootstrap gerados antes de `configure_event_context()` não são reescritos retroativamente: podem continuar sem `experiment_id`/`episode_id`, conforme o comportamento histórico documentado nos módulos anteriores. A unidade não os apresenta como eventos runtime normativos e não encerra o requisito de identidade universal.

Nenhum banco, configuração ou histórico experimental foi alterado. Nenhuma coordenada, direção, distância, rota, proximidade ou proxy de B foi adicionada a payloads. O ciclo de aceitação/interpretação/incorporação da Fase 2 não foi implementado.

## Testes e verificações

- Bateria focada de envelope, física, cenário e objetivos: **88 passed**.
- Regressões cobrem omissão de classificação em `World` estrito (falha observável sem avanço da sequência), compatibilidade standalone, persistência da classe em eventos de falha de fase e classificação efetiva de eventos de zona GOAL, criação de entidade e passo do mundo.
- Suíte completa: **2.309 passed, 33 subtests passed**.
- `python3 -m compileall -q src tests`: aprovado.
- `git diff --check`: aprovado.
- Auditoria AST após implementação: **36/36 chamadas internas** a `emit_event()` passam `access_class` explicitamente.

## Estado do portão e próxima unidade

A lacuna específica de default silencioso em `World.emit_event()` foi fechada. **A Fase 0 permanece aberta**: continuam válidos os demais achados do relatório 0.23, incluindo a falta de identidade de experimento em `WorldKnowledgeMemory` criado por `_new_session()`, a exportação episódica sem validação universal das linhas, contratos semânticos não completos em snapshots/mensagens e lacunas de recuperação durável.

Próxima unidade sugerida: vincular `WorldKnowledgeMemory` do fluxo gerenciado ao `experiment_id` canônico do `CoreService`, após auditar construção, reabertura e validação de namespace. Não misturar esse trabalho com validação de envelopes importados, aceitação individual ou outras responsabilidades de fases posteriores.
