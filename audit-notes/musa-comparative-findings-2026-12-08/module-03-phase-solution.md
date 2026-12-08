# Módulo 03 (C) — `next_observation` e `phase-solution`

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** auditoria comparativa de 2026-12-08, §3.1 (F7), §6, §11 item 4; frente 01 (F7, F18); relatórios dos módulos 01 e 02 (dependências)
**Commit correspondente:** `f9b3c97a9e09a410995fcb6de72110065d78f0b8` (push único final, módulos 02–08, 2026-12-08)

## Problema original

Ao vencer, o `EpisodeRunner` guardava a observação posterior à vitória
na consequência da descoberta coletiva `phase-solution`
(`engine/episode.py:821-828` na base):

```python
"consequence": {
    "phase_state": "won",
    "next_observation": list(next_observation),  # impressão digital sensorial do local de B
    "tick": self.world.tick,
},
```

Essa observação é a leitura dos sensores **no local de B**. Como
evidência coletiva, ela fluía por `report_discovery` para três lugares:

1. **Memória coletiva** — `classify_and_record` a armazenava no banco;
   a entrega era fechada nos módulos 01/02, mas o dado continuava
   armazenado e entregue pelo `search()`/exportação.
2. **Memória individual** — `record_knowledge` com `evidence` contendo
   os `details` completos (hoje inerte em produção:
   `individual_memory` nunca é atribuído no `EpisodeRunner`, mas o
   caminho existe e seria herdado se ligado).
3. **Evento `discovery.new`** — payload com `"metadata": details`
   (access_class INDIVIDUAL), visível a qualquer consumidor de eventos.

## Causa técnica

A `phase-solution` misturava duas coisas diferentes num só registro:
o fato da vitória (que pode ser coletivo) e a observação sensorial
posterior (que é experiência do indivíduo). A transição vencedora já
estava registrada como aprendizado real em `ExperienceStep` e em
`learning_memory.record_outcome(observation, action, reward)` — a
`next_observation` na consequência coletiva não acrescentava
aprendizado, só a impressão digital de B.

## Solução implementada

### 1. Remoção na origem

`src/neural_link_game/engine/episode.py` (vitória): a consequência da
`phase-solution` agora é só `{"phase_state": "won", "tick": ...}`. A
evidência da vitória continua sendo `state` + `action` (exigidos por
`classify_and_record`) — a transição vencedora está completa sem a
observação seguinte.

### 2. Guarda na fronteira de `report_discovery`

No início de `report_discovery`, qualquer `next_observation` dentro de
`consequence` é descartado da cópia local de `details` — antes da
memória coletiva, da memória individual e do evento `discovery.new`.
Isso cobre qualquer produtor futuro que volte a passar o campo, e é a
garantia de que a evidência coletiva **nunca** carrega uma observação
posterior, seja da vitória ou de outra descoberta.

### 3. O que NÃO foi removido (aprendizado real preservado)

- `ExperienceStep.next_observation` (`domain/experience.py`): a
  transição do próprio indivíduo (observação → ação → recompensa →
  observação seguinte) continua completa — é dado da experiência dele.
- `learning_memory.record_outcome` / `semantic_memory.record_outcome`:
  observação → ação com recompensa, inalterados.
- O campo `next_observation` como nome de campo continua existindo no
  pipeline de experiência/curiosidade; só a evidência **coletiva** não
  pode carregá-lo.

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/engine/episode.py` | `phase-solution` sem `next_observation`; guarda na entrada de `report_discovery` |
| `tests/test_musa_phase_solution.py` | **criado** — 2 testes (guarda + vitória real) |
| `audit-notes/musa-comparative-findings-2026-12-08/module-03-phase-solution.md` | **criado** — este documento |

Nenhum teste existente foi alterado.

## Testes novos

`tests/test_musa_phase_solution.py` — 2 testes:

1. A guarda descarta `next_observation` na entrada de
   `report_discovery` (registro coletivo sem o campo; `query_for_agent`
   e `pending_rewards` limpos).
2. Vitória real: o agente caminha de A até B e vence; a
   `phase-solution` registrada não contém `next_observation` em nenhum
   caminho de entrega — e a experiência do indivíduo mantém a transição
   completa (`ExperienceStep` com `next_observation` de mesma dimensão
   da observação). A fase do teste usa B a 30 unidades de A (mesmo mapa
   e objetivo; a 300 unidades seria inalcançável em 400 passos, pois o
   agente anda ~0,1 unidade por tick).

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree.

```text
PYTHONPATH=src python -m pytest -q tests/test_musa_phase_solution.py \
    tests/test_musa_pending_rewards.py tests/test_musa_collective_sanitization.py \
    tests/test_integration_consolidation.py
# 46 passed
```

Suíte completa será rodada ao final de todos os módulos (plano de push
único). Durante este módulo, o teste de vitória falhou primeiro por
`timeout` (B a 300 unidades é inalcançável em 400 passos) e depois por
`ExperienceBuffer` não ser indexável — ambos erros do teste, corrigidos
sem tocar no código de produção.

## Limitações restantes

1. **`search()`/exportação ainda guardam o payload completo** no banco
   (decisão dos módulos 01/02: acervo de auditoria de fidelidade total).
   Com a remoção na origem e a guarda, nenhum registro **novo** de
   `phase-solution` contém `next_observation`; registros antigos de
   bancos históricos não foram reescritos (e não devem ser — ver limites
   da missão).
2. **Célula-objetivo herdada (F8)** continua pendente: é do módulo 04
   (D). A vitória ainda registra a célula de B como visita espacial
   comum (`_record_spatial_visit`).
3. **A recompensa +2 da vitória** continua atrelada ao sucesso (módulo
   02): o escalar informa *que* houve sucesso, sem dizer *onde* B está.
