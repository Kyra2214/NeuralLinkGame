# Módulo 05 (E) — Penalizações por caminho e distância: removidas

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** auditoria comparativa de 2026-12-08, §3.1 (F9), §6, §11 item 7; frente 01 (F9)
**Commit correspondente:** `f9b3c97a9e09a410995fcb6de72110065d78f0b8` (push único final, módulos 02–08, 2026-12-08)

## Problema original

Dois mecanismos latentes puniam o indivíduo por não se aproximar de B:

- `ScoreTracker.apply_progress_feedback`: +1 ao reduzir a distância até
  o alvo, −1 sem reduzir — recompensa/punição por proximidade, proibida
  pelo plano (§2.2), guardando a distância nas evidências.
- `EpisodeRunner.report_wrong_path` + `ScoreTracker.consume`: −1 por
  "caminho errado" julgado por um controlador externo, com contagem em
  `metrics.wrong_paths` que ainda pesava no ranking de seleção
  (`evolution/evaluation.py`).

Nenhum dos dois tinha chamadores em produção: eram armas carregadas à
espera de um único chamado futuro.

## Causa técnica

A API de score expunha a distância até B como entrada legítima de
avaliação, e o evento `path.wrong` era consumido como punição sem
nenhuma validação contextual do que seria um "caminho errado".

## Solução implementada

**Remoção, não tranca por exceção.** Os métodos proibidos deixam de
existir, então nenhum código futuro pode reativá-los por engano:

1. `ScoreTracker.apply_progress_feedback` — **removido**.
2. `EpisodeRunner.report_wrong_path` — **removido**.
3. `ScoreTracker.consume` — o ramo `path.wrong → −1 + contagem` foi
   **removido**: um evento `path.wrong` vindo de gravação antiga ou
   produtor externo não tem mais efeito de score nem de contagem. O
   evento continua visível no fluxo de eventos do mundo; só não pune.
4. Compatibilidade preservada sem efeito: os tipos de evento
   `path.wrong` / `progress.feedback` continuam existindo para
   registros antigos (documentados como aposentados); os campos
   `ScorePolicy.wrong_path` e `IndividualMetrics.wrong_paths`
   permanecem para checkpoints serializados, sempre com valor zero
   na prática. O ranking (`evolution/evaluation.py`) continua
   subtraindo `wrong_paths`, que agora é sempre 0 — nenhuma alteração
   ali foi necessária.

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/domain/scoring.py` | `apply_progress_feedback` removido; ramo `path.wrong` removido de `consume`; `ScorePolicy.wrong_path` e os tipos de evento marcados como aposentados |
| `src/neural_link_game/engine/episode.py` | `report_wrong_path` removido |
| `tests/test_domain_experience_scoring_movement.py` | `test_consume_*` atualizado para o comportamento aposentado; `test_progress_feedback_*` removido (o método não existe mais) |
| `tests/test_episode_collective_queries.py` | 3 testes de `report_wrong_path` removidos (o método não existe mais) |
| `tests/test_musa_path_penalties.py` | **criado** — 4 testes |
| `audit-notes/musa-comparative-findings-2026-12-08/module-05-path-penalties.md` | **criado** — este documento |

As alterações nos dois arquivos de teste existentes são mudanças de
comportamento intencionais, documentadas nos próprios testes e neste
relatório — não mascaramento de falha.

## Testes novos

`tests/test_musa_path_penalties.py` — 4 testes:

1. `apply_progress_feedback` não existe mais em `ScoreTracker`.
2. `report_wrong_path` não existe mais em `EpisodeRunner`.
3. Eventos `path.wrong` e `progress.feedback` consumidos não alteram
   score, não geram eventos e não contam.
4. Exploração sem aproximar de B não é punida: 20 passos laterais
   (sem reduzir a distância) não geram nenhum evento
   `progress.feedback`/`path.wrong` e o score permanece 0.

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree.

```text
PYTHONPATH=src python -m pytest -q tests/test_musa_path_penalties.py \
    tests/test_domain_experience_scoring_movement.py \
    tests/test_episode_collective_queries.py \
    tests/test_evaluation_ranking.py tests/test_experiment_repository.py
# 95 passed
```

Suíte completa será rodada ao final de todos os módulos (plano de push
único). Durante este módulo, o primeiro erro foi de importação no teste
novo (`WorldEvent` vive em `engine.events`, não em `domain.world_events`)
— erro do teste, corrigido sem tocar no código de produção.

## Limitações restantes

1. **Fora do escopo deste módulo (achados F3.1/F3.5, Fase 4 do
   plano):** a penalidade de −50 por inatividade e a pressão de
   exploração de −10. Elas não são mecanismos de caminho/distância até
   B — são baseadas em tempo — e têm testes próprios que as consagram;
   alterá-las aqui seria escopo fora dos achados do módulo E. O
   indivíduo continua podendo ser punido por ficar parado ou por não
   descobrir nada em 100 passos; isso é uma decisão pendente da Fase 4,
   não deste módulo.
2. **O termo `−wrong_paths` no ranking** (`evolution/evaluation.py`)
   continua no código, inerte (sempre 0). Se um dia `wrong_paths`
   voltar a ser contado por outro mecanismo, o ranking voltaria a
   punir — qualquer reintrodução de contagem deve revisar o ranking.
