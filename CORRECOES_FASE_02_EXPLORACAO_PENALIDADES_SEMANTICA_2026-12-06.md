# Correções da Fase 2 — Exploração, penalidades e semântica

**Data:** 2026-12-06
**Branch:** `fix/phase-2-exploration-penalties-2026-12-06`
**Base:** commit publicado da Fase 1 `e920095b50a2957accc173d212945166f1adb92d`
**Escopo executado:** A14–A17, A23/DOC-04 e A19, conforme a prioridade autorizada na conversa.

## Limites

A branch da Fase 1, `fix/audit-findings-2026-12-06`, foi usada como base e não foi modificada. A branch de auditoria e a `main` também não foram alteradas. Não foram tratados A18, A20, A21, A22, A24–A34 ou A36–A39; esses itens permanecem para etapas próprias.

## Correções

### A14 — pressão durante exploração individual válida

O `EpisodeRunner` agora calcula a novidade individual antes de registrar a visita no mapa. Quando a ação entra em uma célula ainda desconhecida para a vida, ou produz informação relevante, o tracker recebe `valid_exploration=True`. A pressão continua medindo o tempo decorrido, mas não transforma esse passo exploratório legítimo em penalidade de ausência de descoberta global.

### A15 — conversão de distância para intervalo temporal

O limiar derivado de distância agora converte unidades do mundo em passos usando `world_units_per_step`. O runner configura a unidade coerente com a mini-grade (`1 / MINI_GRID_SUBDIVISIONS`). Também existe um piso temporal explícito de 50 passos, impedindo que uma descoberta muito próxima de A gere `-10` em cada tick seguinte. Os parâmetros são registrados em `to_dict()`.

### A16 — não duplicação D9/inatividade

Quando D9 aplica `aimless_repetition` à sequência contextual de dez passos, o runner marca a sequência como já penalizada e não aplica adicionalmente `inactivity.penalty=-50` ao mesmo comportamento. Movimento ou interação relevante reinicia o estado de inatividade normalmente.

### A17 — microdeslocamento

O limiar de imobilidade passou de `1e-6` para `1e-4` unidade. Deslocamentos geometricamente desprezíveis, como `2e-6` por passo, permanecem inatividade; o movimento normal da mini-grade continua acima desse limiar.

### A23/DOC-04 — suspensão universal de -30

`ScoreTracker.apply_penalty` rejeita `delta=-30` independentemente da etiqueta textual usada pelo chamador. A serialização deixou de apresentar `repeated_cell=-30` como contrato aplicável: o campo fica explicitamente `None`, acompanhado de `legacy_repeated_cell=-30` e `repeated_cell_status="suspended"` para compatibilidade e rastreabilidade.

### A19 — aceite explícito para conhecimento semântico recebido

Mensagens coletivas recebidas continuam disponíveis no chat, mas não são interpretadas automaticamente por `SemanticKnowledgeMemory`. O destinatário deve chamar `accept_collective_semantic_message(message_id)`. A aceitação é idempotente, rejeita o próprio remetente e impede promoção semântica automática de uma única alegação recebida.

### DOC-05 relacionado

A descrição da opção `--penalty-regime` foi corrigida para refletir o runtime: ambos os regimes aplicam pressão e inatividade; `contextual` mantém o -30 suspenso e habilita o planejamento D9.

## Testes

Foi criado `tests/test_phase2_exploration_penalties_semantic.py`, cobrindo piso temporal, proteção de exploração válida, bloqueio universal de -30 e aceite semântico explícito. Testes existentes que codificavam o contrato antigo foram atualizados apenas onde a expectativa conflitava diretamente com a correção: unidade temporal do tracker, não duplicação D9/-50, serialização explícita do legado e aceite do destinatário.

Comandos executados:

- `PYTHONPATH=src /tmp/neural-link-game-test-venv/bin/python -m pytest -q tests/test_phase2_exploration_penalties_semantic.py tests/test_exploration_pressure.py tests/test_penalty_regime.py tests/test_progress_feedback.py tests/test_individual_planning.py tests/test_domain_experience_scoring_movement.py tests/test_semantic_knowledge.py tests/test_collective_chat.py` — **105 passed**.
- `PYTHONPATH=src /tmp/neural-link-game-test-venv/bin/python -m pytest -q` — **2.230 passed, 33 subtests passed** em 61,10 s.

A suíte completa foi executada com sucesso antes do commit e da publicação.

## Classificação

| Achado | Status atual |
|---|---|
| A14 — pressão pode penalizar exploração individual válida | **Corrigido no caminho do EpisodeRunner** |
| A15 — descoberta próxima reduz pressão a um tick | **Corrigido** |
| A16 — D9 e -50 duplicam a mesma inatividade | **Corrigido** |
| A17 — microdeslocamento evita inatividade | **Corrigido para o limiar auditado** |
| A23 — alias aplica -30 | **Corrigido** |
| DOC-04 — `repeated_cell=-30` parece contrato aplicável | **Corrigido documentalmente na serialização** |
| A19 — mensagem semântica recebida é interpretada sem aceite | **Corrigido com aceite explícito do destinatário** |
| DOC-05 — help obsoleto sobre `contextual` | **Corrigido** |

## Próximos passos de entrega

O commit específico de implementação é `b8936f1` (`fix: address phase 2 exploration and semantic findings`). A publicação e a confirmação do SHA remoto serão registradas após o push. Nenhuma etapa posterior será iniciada automaticamente.
