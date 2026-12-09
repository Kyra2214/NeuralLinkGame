# Módulo 33 — CollectiveMemory.search() / export_json() brutos exigem a capability do avaliador

**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** `a preencher`
**Data:** 2026-12-09
**Problemas:** C-NV1 (`consolidacao-04-adversarial-abc.md`)
**Status:** CONFIRMADO E RESOLVIDO

## Problema original

- **C-NV1 — `CollectiveMemory.search()` / `export_json()` brutos ao alcance
  do indivíduo.** O módulo 20 documentava as duas superfícies como "só de
  operador/laboratório" (`lab/repository.py:171` usa `export_json()` para o
  snapshot de conhecimento da geração), mas a restrição era uma convenção,
  não uma imposição: o objeto é alcançável a partir do
  `EpisodeRunner` (`runner.collective_memory`) e qualquer leitor em processo
  lia o acervo integral — contornando toda a sanitização dos módulos 01
  (payload sanitizado), 02 (`pending_rewards()` sem célula) e 26 (remoção de
  tick e de `discovery_id` da visão autorizada).
- O que faltava (relatório adversarial): conduzir um registro de descoberta
  pelo caminho público de escrita e chamar `search()`/`export_json()` como
  leitor não privilegiado. Feito pela sonda
  `probes-m30-38/m33_probe.py` (ver Reprodução).

## Causa raiz

- `search()` (`memory/collective_memory.py:749`, antes da correção) não tinha
  nenhum parâmetro de autorização e devolvia, sem filtros por padrão, todos
  os registros com payload integral (`state`/`action`/`consequence` com
  célula e tick), linhas de evidência e histórico de validação — incluindo
  registros `candidate` ainda não validados.
- `export_json()` (`:817`) devolvia o mesmo acervo integral, incluindo
  `reward_claim`, sem nenhuma autorização.
- A visão autorizada (`query_for_agent()`, `:595`) filtra por contexto exato
  e só devolve registros `validated` com payload sanitizado; `search()` não
  partilhava nenhuma dessas restrições. A separação operador/indivíduo
  existia só na documentação.

## Reprodução (antes de corrigir)

Sonda `probes-m30-38/m33_probe.py`: episódio de produção real (fase
`create_single_goal_400_phase`, A=(0,200), B=(300,200)), indivíduo
teleportado para (290,200) + caminhada até a vitória, descobertas conduzidas
pelo caminho público de escrita (`report_discovery` → `classify_and_record`).

- `search()` sem filtros: **86 registros brutos** — todos `candidate`
  (não validados), todos com `state` integral (23 floats), `consequence`
  com célula exata do caminho (`spatial-cell:2901:2000` … `2985:2000`) e
  tick (`ticks: [1 … 85]`).
- `export_json()`: o texto exportado contém as células do caminho
  (`'spatial-cell:29'` presente); não contém `objective-completion` nem
  `goal` como target — a vitória não vira descoberta neste caminho (o
  `phase_state != "won"` do `report_discovery` impede o `discovery.new`;
  ver módulo 31). O tick da vitória está presente como o tick do último
  registro do caminho (85): o último registro + a direção do trajeto
  (de `previous_cell` para `cell`) apontam para a célula seguinte — a de B.
- `query_for_agent()` no mesmo contexto: **0 registros** — a visão
  autorizada não vê nada enquanto a superfície bruta entrega tudo.
- Conclusão: a superfície bruta expõe o caminho integral de outro indivíduo
  (células + ticks + observações), incluindo registros não validados, e
  permite inferir a vizinhança de B a partir do fim do caminho vitorioso.
  **C-NV1 CONFIRMADO.**

## Correção

- `search()` e `export_json()` passam a exigir `authorization` — a capability
  selada do avaliador do módulo 23 (`EvaluatorAuthorization`,
  `is_evaluator_authorization`). Sem ela (ausente, `frozenset`, objeto
  arbitrário ou instância forjada — o construtor recusa token alheio) a
  chamada levanta `ValueError` antes de qualquer leitura ao banco.
  (`memory/collective_memory.py`: `_require_evaluator_authorization`,
  `search(..., authorization=None)`, `export_json(*, authorization=None)`.)
- O corpo de `export_json()` foi para `_export_json_raw()` (sem gate, só uso
  interno/operador autorizado).
- `knowledge_version` continua aberta sem capability: só o hash (20 hex)
  viaja, nenhum conteúdo — o coordenador já a grava como metadado do
  episódio e o laboratório a lê sem capability. O acervo bruto por trás do
  hash continua fechado por `export_json()`.
- `ExperimentRepository` (serviço do operador) detém a sua própria capability
  (`self._authorization = issue_evaluator_authorization()`) e apresenta-a em
  `export_json()` no snapshot de conhecimento da geração
  (`lab/repository.py:171`). Cérebros/sensores nunca recebem a capability.
- Migração intencional de testes que usavam as superfícies brutas sem
  autorização (o auditor é o papel de avaliador legítimo):
  `tests/test_collective_discovery_two_source_validation.py`
  (2 sítios `search()`), `tests/test_collective_memory_import_validation.py`
  (9 sítios `export_json()`), `tests/test_musa_phase_solution.py`
  (2 sítios `search()`), `tests/test_musa_data_boundary_audit.py`
  (3 sítios da memória coletiva — `export_json()`/`search()`; os sítios de
  `EpisodeMemoryRepository.search()/export_json()` não foram tocados, é
  outra classe e não está sob o gate), `tests/test_experiment_repository.py`
  (o stub `SimpleNamespace(export_json=...)` agora exige a keyword
  `authorization`, travando o fio no teste). Nenhuma mudança de
  comportamento de produção além do gate.

## Testes

- Novo `tests/test_musa_collective_search_export.py` (5 testes):
  - `search()` sem autorização / com `frozenset` / `object()` / string /
    instância forjada → `ValueError`; com a capability devolve o registro
    bruto (célula presente — o teste prova que o gate é o que separa).
  - `export_json()` com a mesma matriz; com a capability devolve o JSON com
    o tick bruto.
  - `knowledge_version` funciona sem capability e é só o hash do export
    bruto (sem "2901", sem "tick").
  - Reprodução rápida da sonda: 3 registros `candidate` com células+ticks —
    `query_for_agent()` e `pending_rewards()` devolvem `()`; `search()` sem
    autorização é recusado; com autorização vê células e ticks. Após
    validação por segunda fonte, a visão autorizada continua sanitizada
    (payload sem `state`, sem célula, sem tick) e o claim sem célula.
  - O snapshot do laboratório continua a funcionar com a capability do
    próprio repositório.
- Focados: `test_musa_collective_search_export.py` +
  `test_collective_discovery_two_source_validation.py` +
  `test_collective_memory_import_validation.py` +
  `test_experiment_repository.py` + `test_musa_phase_solution.py` +
  `test_musa_data_boundary_audit.py` + `test_musa_goal_cell.py` +
  `test_musa_interface_contracts.py` — **108 passed**.
- Suíte completa: **2.760 passed, 68 subtests, 0 falhas** (base 2.755 + 5
  testes novos do módulo 33; 338,77 s).

## Arquivos modificados

- `src/neural_link_game/memory/collective_memory.py` — gate por capability
  em `search()`/`export_json()`; `_export_json_raw()`; `knowledge_version`
  documentada como hash aberto.
- `src/neural_link_game/lab/repository.py` — `ExperimentRepository` detém a
  capability do avaliador e apresenta-a no snapshot (`export_json()`).
- `tests/test_musa_collective_search_export.py` — novo (5 testes).
- `tests/test_collective_discovery_two_source_validation.py` — migração
  (capability em 2 sítios `search()`).
- `tests/test_collective_memory_import_validation.py` — migração (capability
  em 9 sítios `export_json()`).
- `tests/test_musa_phase_solution.py` — migração (capability em 2 sítios
  `search()`; o auditor é o papel de avaliador).
- `tests/test_musa_data_boundary_audit.py` — migração (capability em 3
  sítios da memória coletiva; `EpisodeMemoryRepository` não tocado).
- `tests/test_musa_goal_cell.py` — migração (capability em 1 sítio
  `search()`).
- `tests/test_musa_interface_contracts.py` — migração (capability em 1
  sítio `search()`).
- `tests/test_experiment_repository.py` — stub do snapshot exige
  `authorization`.

## Limites honestos

- A capability fecha a **auto-autorização pela API pública** (módulo 23):
  não é mais expressável com valores públicos. Não é fronteira contra
  código determinado em processo — quem importa o emissor cunha a
  capability, e quem abre o SQLite (`runs/<id>/collective.sqlite3`)
  diretamente lê o acervo. Essa fronteira do processo é o tema do módulo 38;
  aqui fecha-se o caminho do indivíduo pela API, que era o C-NV1.
- `import_json()` já exigia `experiment_id` igual (namespace) e não foi
  alterado; a importação de um export bruto continua a ser uma operação de
  operador (o export só sai com a capability).
- A sonda confirma a exposição e o gate; não foi testado um indivíduo real a
  tentar contornar o gate por outros objetos (o gate é o mesmo mecanismo do
  módulo 23, já testado contra auto-autorização por `frozenset`).
