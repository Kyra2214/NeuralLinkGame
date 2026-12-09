# Módulo 34 — Checkpoint legado sem experiment_id não mistura experimentos

**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** `a preencher`
**Data:** 2026-12-09
**Problemas:** N1 (`consolidacao-04-adversarial-def.md`)
**Status:** CONFIRMADO E RESOLVIDO

## Problema original

- **N1 — mistura de experimentos via checkpoint com `allow_legacy=True` em
  produção.** `CoreService._build_coordinator()` construía
  `FileGenerationCheckpointRepository(..., allow_legacy=True)`
  (`service/core_service.py:945-948`): um checkpoint legado sem
  `experiment_id` era aceite explicitamente por um repositório de outro
  experimento.
- O que faltava (relatório adversarial): sonda com checkpoint artesanal sem
  `experiment_id` carregado por um repositório com `experiment_id="exp-B"`
  e `allow_legacy=True`, verificando se `load_latest` filtra por
  fase/revisão. Feito pela sonda `probes-m30-38/m34_probe.py`.

## Causa raiz

- `_validate_experiment()` (`persistence/generation_checkpoint_repository.py`)
  aceitava silenciosamente `document_experiment_id is None` quando
  `allow_legacy=True` — o escape hatch de recuperação era o padrão de
  produção. `load_latest()` filtra só por fase/revisão
  (`latest_checkpoint_id` → `list_checkpoints`), por isso um legado com
  geração maior era escolhido como "o mais recente" do experimento errado.
- Segundo defeito, encontrado pela própria sonda: `list_checkpoints()`
  capturava `(OSError, ValueError, TypeError, json.JSONDecodeError)`, mas
  `_validate_experiment()` levanta `PersistenceError` (que não é
  `ValueError`) — com `allow_legacy=False`, um único arquivo legado no
  diretório quebrava a listagem inteira e, por ela, `latest_checkpoint_id()`
  e `EvolutionCoordinator.restore_interrupted_run()`. Ou seja, o modo
  estrito era inutilizável onde houvesse legados.

## Reprodução (antes de corrigir)

Sonda `probes-m30-38/m34_probe.py`: checkpoint real de exp-A degradado
para o formato legado (schema v1, sem `payload_sha256`, sem
`experiment_id`, geração 5) plantado em `exp-B/generations/`, ao lado de
um checkpoint genuíno de exp-B (geração 0).

- `[1] load(legado)` com `allow_legacy=True`: **ACEITE** — cérebros
  idênticos aos de exp-A; `experiment_id` do documento carregado: `None`.
- `[2] latest_checkpoint_id`: `generation-0001` (o legado) — `load_latest()`
  devolveu os cérebros de exp-A.
- `[3] load(legado)` com `allow_legacy=False`: recusado
  ("Checkpoint legado sem experiment_id…") — o controlo confirma que a
  recusa existe; o problema era o padrão de produção.
- `[3] list_checkpoints()` com `allow_legacy=False`: **crash** com
  `PersistenceError` não capturado (segundo defeito).
- **N1 CONFIRMADO:** a população estrangeira era adotada e tornava-se o
  checkpoint "mais recente" de exp-B.

## Correção

- **Produção sem legado silencioso:** `CoreService` constrói o repositório
  sem `allow_legacy=True` (o padrão `False` passa a valer).
  (`service/core_service.py`.)
- **Adoção explícita e auditável:** novo
  `adopt_legacy_checkpoint(checkpoint_id, phase)` — carrega o legado
  (envelope + digest + fase validados como em `load()`), recusa
  checkpoints que já têm `experiment_id` (esses usam `load()`) e
  repositórios sem `experiment_id`, e devolve a população já vinculada ao
  experimento de destino com o documento carimbado (`adopted_from_legacy`,
  `adopted_experiment_id`, proveniência com `adopted_into_experiment`).
  O próximo `save()` da população adotada já nasce vinculado. O arquivo em
  disco **não** é reescrito — a adoção é um acto de leitura, não uma
  migração destrutiva; nada histórico é apagado ou alterado.
- **`load()` refatorado** para partilhar a leitura (`_read_checkpoint_document`)
  e a reconstrução (`_population_from_document`) com a adoção — sem mudar
  nenhuma validação existente (envelope, digest v2, fase, experimento).
- **`list_checkpoints()` captura `PersistenceError`:** arquivos legados ou
  de outro experimento aparecem como `valid=False` com o erro, sem derrubar
  a listagem — conforme a docstring ("sem ocultar arquivos corrompidos") —
  e `latest_checkpoint_id()`/`restore_interrupted_run()` voltam a funcionar
  com legados presentes.
- `allow_legacy=True` continua a existir no repositório como escape hatch
  de recuperação explícita para ferramentas de operador, documentado como
  tal no `__init__`; a produção não o usa.

## Testes

- Novo `tests/test_musa_legacy_checkpoint_mixing.py` (7 testes):
  - legado carrega só com `allow_legacy=True` explícito (cérebros de exp-A);
  - recusado por padrão (`allow_legacy=False`);
  - `load_latest()` salta o legado (gen 5) e devolve o genuíno (gen 0);
  - `list_checkpoints()` lista o legado como inválido com erro, sem crash;
  - `adopt_legacy_checkpoint()` carimba a adoção, vincula os episódios a
    exp-B, não reescreve o arquivo em disco, e o `save()` seguinte já nasce
    vinculado;
  - adoção recusa checkpoint vinculado e repositório sem escopo;
  - `CoreService._build_coordinator()` constrói o repositório com
    `allow_legacy is False`.
- Existentes tocados pela refatoração: `test_persistence_evolution_gaps.py`,
  `test_generation_checkpoint_duration.py`, `test_musa_recovery_binding.py`,
  `test_core_service.py`, `test_coordinator_run_generations_and_failure.py`,
  `test_multi_generation_progression.py` — **100 passed**.
- Suíte completa: **2.767 passed, 68 subtests, 0 falhas** (base 2.760 + 7
  testes novos do módulo 34; 270,57 s).

## Arquivos modificados

- `src/neural_link_game/persistence/generation_checkpoint_repository.py` —
  `adopt_legacy_checkpoint()`, refatoração de `load()`
  (`_read_checkpoint_document`, `_population_from_document`),
  `list_checkpoints()` captura `PersistenceError`, `allow_legacy`
  documentado como escape hatch de recuperação.
- `src/neural_link_game/service/core_service.py` — produção sem
  `allow_legacy=True`.
- `tests/test_musa_legacy_checkpoint_mixing.py` — novo (7 testes).

## Limites honestos

- A adoção carimba o documento **em memória**; o arquivo legado em disco
  continua sem `experiment_id` e continua listado como inválido no modo
  estrito — é o comportamento desejado (nada histórico é reescrito), mas
  significa que cada retoma de um legado exige a adoção explícita de novo;
  não há registo persistente da adoção além do próximo `save()`.
- `adopt_legacy_checkpoint()` confia no envelope e no digest v2 (quando
  presentes); um legado v1 não tem digest — um arquivo v1 forjado com
  conteúdo arbitrário seria adotado como qualquer checkpoint v1 sempre foi
  carregado. A integridade de v1 continua sem garantia (pré-existente).
- A correção fecha a mistura **pela API do repositório**; quem abrir o JSON
  diretamente continua a poder misturar ficheiros à mão — fronteira do
  processo/ficheiros, tema do módulo 38.
