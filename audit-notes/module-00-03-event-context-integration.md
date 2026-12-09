# Fase 0 — Módulo 0.3: identidade de episódio no fluxo real de eventos

## Auditoria

O envelope universal existia apenas como contrato do `EventBus`. `World.emit_event()` ainda publicava somente tick, nome e payload, e `EpisodeRunner` criava seu `episode_id` depois que o `World` já havia sido carregado. Assim, eventos de runtime não carregavam identidade de episódio.

## Implementação

- `World` ganhou `configure_event_context()` para definir `experiment_id`/`episode_id` dos próximos eventos, validando texto não vazio.
- `World.emit_event()` encaminha esse contexto ao `EventBus`.
- `EpisodeRunner` configura o `episode_id` imediatamente após criá-lo.
- Eventos de bootstrap emitidos antes da configuração não são reescritos, preservando a semântica histórica.
- Foram adicionadas regressões para bootstrap versus runtime e para o `EpisodeRunner` real.

## Testes

O comando inicial citou `tests/test_world_and_events.py`, inexistente nesta árvore. O comando válido executado foi:

```text
PYTHONPATH=src python3 -m pytest -q tests/test_event_envelope.py tests/test_episode_trajectory_recording.py tests/test_phase1_goal_leakage_regressions.py
```

Resultado real: **21 passed in 0.27s**.

## Limitações

O `experiment_id` ainda não é fornecido pelo `EpisodeRunner`, pois o executor não recebe essa identidade em sua API atual. A integração do contexto de experimento, propagação de ator/alvo/decisão/ação e persistência do envelope no registro episódico permanecem módulos posteriores. Não se declara o portão universal concluído.
