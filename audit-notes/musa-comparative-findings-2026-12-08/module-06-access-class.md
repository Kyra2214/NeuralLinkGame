# Módulo 06 (F) — AccessClass efetiva em todos os consumidores

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** auditoria comparativa de 2026-12-08, §3.1 (F10), §6, §11 item 9; frente 04 (F10)
**Commit correspondente:** `f9b3c97a9e09a410995fcb6de72110065d78f0b8` (push único final, módulos 02–08, 2026-12-08)

## Problema original

`AccessClass` existia apenas como rótulo no envelope do evento: nenhum
consumidor a aplicava. Dois vazamentos concretos:

1. **EventBus sem autorização:** todo evento era entregue a todo
   assinante, inclusive eventos `MISSION_SECRET` (objetivos, `goal.reached`,
   `phase.won`) e `INDIVIDUAL` (`discovery.new/known`).
2. **ScoreTracker guardava o payload INDIVIDUAL inteiro:** `consume`
   armazenava o payload completo de `discovery.new/known` em
   `ScoreEvent.details` — incluindo `metadata` com consequência, célula,
   estado e ação — e esse conteúdo era serializado em checkpoints e
   avaliações. Um consumidor de contabilidade que só precisa de
   identidade e validação guardava o conteúdo da descoberta.

## Causa técnica

A classificação era produzida na emissão e nunca consultada na entrega
nem no consumo; e `consume` copiava o payload por inteiro em vez de
projetar os campos de que precisa.

## Solução implementada

### 1. Autorização no ponto de acesso do EventBus

`EventBus.subscribe(event_name, handler, *, allowed_access=...)`:
- Sem declaração, o handler recebe **apenas PUBLIC** (padrão fechado).
- Evento fora das classes declaradas **não é entregue** — e não é
  falha, é recusa silenciosa; o retry de falhas respeita a mesma regra.
- `allowed_access` vazio ou com valores que não são `AccessClass` é
  rejeitado na assinatura.

Os dois assinantes `"*"` de produção declaram explicitamente o seu papel:
- `EpisodeRecorder.attach` (gravação): **todas as classes** — é arquivo
  de auditoria do operador, nunca entregue a agentes.
- `LiveRunService._attach_collectors` (visão do operador): PUBLIC +
  INDIVIDUAL + RESTRICTED. Eventos MISSION_SECRET e DEBUG não são
  digeridos e não são recebidos.

### 2. ScoreTracker projeta o payload no consumo

`ScoreTracker.consume` guarda, para cada evento, só os campos de
contabilidade (`_ACCOUNTING_FIELDS`):
- `discovery.new/known`: `individual_id`, `discovery_id`, `context_id`,
  `globally_validated` — o campo `metadata` é descartado aqui.
- `entity.died`: só `entity_id`.

Invariante documentado no código: `ScoreEvent.details` nunca carrega
conteúdo INDIVIDUAL. Os consumidores existentes não perdem nada:
`individual_discovery_count` usa `discovery_id`/`record_id`,
`apply_late_discovery_reward` usa `record_id`, o diagnóstico usa só
`kind`/`delta`/`tick`.

### 3. O exemplo A→B lê a célula do identificador

`examples/run_a_to_b_population.py` lia a célula de
`details.metadata.consequence.cell`. Novo auxiliar
`_cell_from_discovery_id(discovery_id)`: extrai a célula de
`"spatial-cell:{x}:{y}"` — a célula é a identidade da descoberta, não o
conteúdo. Outros formatos devolvem `None`.

### Já efetivos antes do módulo (verificados, sem alteração)

- `CollectiveMemory.import_json` rejeita exportação de outro
  `experiment_id` (testado em `test_collective_memory_import_validation.py`).
- `FileIndividualRepository` valida `experiment_id`/`namespace` no save
  e no load; `IndividualSnapshot.from_dict`/`instantiate` rejeitam
  `allow_goal_guidance=true`.
- `LiveRunService._digest_events` já filtrava eventos `discovery.*` pelo
  `individual_id` do membro; agora a filtragem também acontece no bus.

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/engine/events.py` | `subscribe(..., allowed_access=...)`, padrão fechado PUBLIC; `_deliver` e `retry_failed` respeitam a autorização |
| `src/neural_link_game/engine/recording.py` | `attach` declara todas as classes (papel de auditoria) |
| `src/neural_link_game/service/live_run.py` | coletor declara PUBLIC+INDIVIDUAL+RESTRICTED |
| `src/neural_link_game/domain/scoring.py` | `_ACCOUNTING_FIELDS` + `_accounting_details`; `consume` projeta discovery/morte |
| `src/neural_link_game/examples/run_a_to_b_population.py` | `_cell_from_discovery_id`; leitura da célula pelo `discovery_id` |
| `tests/test_event_failure_journal.py` | assinatura declara RESTRICTED (mudança de comportamento intencional) |
| `tests/test_musa_access_class.py` | **criado** — 7 testes |
| `audit-notes/musa-comparative-findings-2026-12-08/module-06-access-class.md` | **criado** — este documento |

## Testes novos

`tests/test_musa_access_class.py` — 7 testes:

1. Padrão fechado: assinante sem declaração recebe só PUBLIC (a fila
   despacha tudo; a entrega é filtrada).
2. Handler declarado recebe exatamente as classes declaradas.
3. `allowed_access` vazio ou com não-`AccessClass` é rejeitado.
4. Retry de falha respeita a autorização (evento nunca entregue não
   gera falha).
5. `consume` projeta discovery/morte: `metadata`, `cause` e `zone_id`
   descartados; score correto (2 − 1).
6. `_cell_from_discovery_id`: extrai a célula; outros formatos → `None`.
7. Episódio real com descobertas: nenhum evento de score guarda
   `metadata`/`cell`/`consequence`; só campos de contabilidade.

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree.

```text
PYTHONPATH=src python -m pytest -q tests/test_musa_access_class.py \
    tests/test_event_dispatch_failures.py tests/test_event_failure_journal.py \
    tests/test_event_envelope.py tests/test_domain_experience_scoring_movement.py \
    tests/test_collective_memory_import_validation.py \
    tests/test_example_run_a_to_b_helpers.py tests/test_integration_consolidation.py \
    tests/test_musa_path_penalties.py tests/test_musa_goal_cell.py \
    tests/test_musa_phase_solution.py tests/test_musa_pending_rewards.py \
    tests/test_musa_collective_sanitization.py
# 164 passed
```

Suíte completa será rodada ao final de todos os módulos (plano de push
único). Durante este módulo, o teste de episódio real falhou primeiro
porque um `EpisodeRunner` cru não tem `discovery_classifier` (é ligado
pelo coordenador/exemplo) — erro do teste, corrigido para o ambiente
completo via `_make_life`, sem tocar no código de produção.

## Limitações restantes

1. **A gravação de episódios guarda envelopes completos**, incluindo
   eventos MISSION_SECRET/INDIVIDUAL. É o padrão de arquivo de
   auditoria (como `export_json`): a gravação é lida pelo operador, não
   por agentes. Quem reprocessar gravações para alimentar cérebros
   deve sanitizar na leitura — nenhuma leitura desse tipo existe hoje.
2. **`world.recent_events` continua acessível ao runner** com todos os
   eventos do tick; a proteção é por consumidor (`consume` projeta,
   `individual_diagnostics` usa só kind/delta). Um consumidor novo que
   leia `recent_events` e guarde payloads recriaria o vazamento — a
   regra é: projetar no ponto de acesso, como feito aqui.
3. **A classe DEBUG** é tratada como restrita pelo padrão fechado, mas
   não há ainda uma política separada de quem pode assinar DEBUG além
   de declaração explícita.
