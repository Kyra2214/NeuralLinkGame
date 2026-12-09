# Fase 0 — Módulo 0.4: persistência do envelope no registro episódico

## Auditoria

`EpisodeRecorder._record_event()` persistia somente `sequence`, `tick`, `name` e `payload`. Portanto, os campos universais de identidade, decisão, ação, consequência, classificação e proveniência eram perdidos ao serializar o episódio, embora existissem no `WorldEvent` em memória.

## Implementação

O gravador agora usa `WorldEvent.to_dict()` e persiste o envelope completo em cada item de `events`. A mudança é aditiva: `EpisodeRecorder.SCHEMA_VERSION` permanece 1, e registros antigos sem os metadados novos continuam representando o formato legado. Não houve alteração na semântica do payload nem no segredo de B.

## Testes

Foram adicionadas regressões em `tests/test_event_envelope.py` para publicar um evento com identidade, decisão, ação, consequência, classificação individual e proveniência, confirmar o round-trip JSON e demonstrar que o repositório preserva um `record_json` legado sem metadados do envelope.

Comando executado:

```text
PYTHONPATH=src python3 -m pytest -q tests/test_event_envelope.py tests/test_episode_trajectory_recording.py tests/test_episode_replay.py tests/test_sensor_layout.py
```

Resultado real: **53 passed in 0.42s**.

## Limitações

A persistência agora não perde metadados já presentes no evento, mas muitos produtores do motor ainda publicam apenas payload legado. A atribuição universal de ator/alvo/decisão/ação na origem, o `experiment_id` e a filtragem por `AccessClass` na memória/episódio são módulos posteriores.
