# Módulo 36 — Mistura de dados entre experimentos via CollectiveMemory

**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** `a preencher no push final`
**Data:** 2026-12-09
**Problemas:** N3 (`consolidacao-04-adversarial-def.md`)
**Status:** REFUTADO para os caminhos com escopo (produção) · CONFIRMADO
  (latente) para o uso sem escopo — e CORRIGIDO no construtor

## Problema original

- **N3 — mistura de dados entre experimentos via `CollectiveMemory`.** O
  construtor valida `experiment_id`, mas não estava testada a leitura de
  linhas de outro experimento por um repositório configurado (nem a
  ausência de filtro por `experiment_id` nas consultas SQL de
  `query_for_agent`/`pending_rewards`).

## Evidência (sondas executáveis)

Sonda `probes-m30-38/m36_probe.py` (dois bancos com descobertas validadas e
marcadores distintivos `MARKER-EXP-A-7711` / `MARKER-EXP-B-8822`):

- **[1]** `query_for_agent` de B no contexto de A: **0 registros**; de A no
  contexto de B: **0**; `pending_rewards()` de B: só claims `b-*`.
- **[2]** Reabrir o banco de A com `experiment_id="exp-B"`: **recusado**
  ("Banco de memória já pertence a outro experimento...").
- **[3]** Reabrir o banco de A sem `experiment_id`: **recusado** (o carimbo
  `exp-A` diverge de `None`).
- **[4]** Banco legado sem escopo COM histórico, depois com `exp-C`:
  **recusado** (marcação retroativa proibida).
- **[5]** `import_json` cruzado (export de A → B): **recusado**
  ("Exportação de memória sem namespace compatível...").
- **[6]** Reabrir o banco de A com `exp-A`: OK, marcador presente.
- **[7]** O SQL de `query_for_agent`/`pending_rewards` NÃO menciona
  `experiment_id`: o isolamento é por ficheiro + carimbo de namespace na
  abertura (`ensure_experiment_namespace`), não por filtro por linha — e,
  com escopo declarado, o carimbo fecha todas as entradas.

**N3 REFUTADO** para os caminhos com escopo — que são todos os caminhos
de produção (`CoreService` e o exemplo de população passam sempre
`experiment_id`).

## Buraco adjacente confirmado (latente) e corrigido

- **A sonda complementar** (`/tmp/m36b.py`, resultado transcrito no
  relatório final) mostrou que DOIS leitores SEM ESCOPO no mesmo ficheiro
  misturam livremente: a descoberta validada e o claim +2 de um
  "experimento" aparecem no `query_for_agent`/`pending_rewards` do outro
  (2 registros, marcadores `MARKER-EXP1` + `MARKER-EXP2`). Sem identidade
  não há o que filtrar — as tabelas nem têm coluna de experimento — e o
  carimbo só vincula quando pelo menos um lado declara `experiment_id`.
  Não é um caminho de produção ativo (a mesma atenuante da F5), mas é a
  mesma classe de buraco que a F5 já propunha fechar ("tornar
  `experiment_id` obrigatório nos construtores, ou recusar `None` fora de
  um flag explícito") e que o módulo 27 fechou nos repositórios irmãos.

## Correção

- `memory/collective_memory.py` — `CollectiveMemory.__init__` exige agora
  `experiment_id` ou a declaração explícita `allow_unscoped=True`
  (ferramenta de operador / teste que assume o ficheiro como seu e aceita
  a mistura); sem nenhum dos dois, levanta `ValueError` antes de qualquer
  leitura/escrita. `allow_unscoped` não booleano levanta `TypeError`.
- `docs/ENGINE.md` — o exemplo de uso passa a declarar `experiment_id`.
- Migração mecânica de testes (59 sítios em 23 ficheiros, só testes):
  construções sem escopo passam a declarar `allow_unscoped=True` — o
  harness de teste é o papel de operador que assume o ficheiro. Nenhuma
  asserção de comportamento mudou; os testes que provam recusas
  cruzadas continuam a passar com escopo declarado.

## Testes

- Novo `tests/test_musa_cross_experiment_memory.py` (6 testes):
  - visões com escopo não cruzam (query + claims);
  - reabertura cruzada recusada (com outro experimento e sem escopo);
  - histórico legado não ganha namespace retroativamente;
  - import cruzado recusado;
  - construtor exige escopo sem o flag; `allow_unscoped` não booleano é
    `TypeError`;
  - residual documentado: dois leitores sem escopo no mesmo ficheiro
    continuam a misturar — travado como assunção explícita do flag.
- Focados: `test_musa_cross_experiment_memory.py` — **6 passed** (e os
  23 ficheiros migrados passam nos focados da secção de testes).
- Suíte completa: ver o relatório final da missão (módulos 35–38).

## Arquivos modificados

- `src/neural_link_game/memory/collective_memory.py` — escopo obrigatório
  no construtor (`allow_unscoped`).
- `docs/ENGINE.md` — exemplo com `experiment_id`.
- `tests/test_musa_cross_experiment_memory.py` — novo (6 testes).
- 23 ficheiros de teste — migração mecânica (`allow_unscoped=True` em 59
  construções sem escopo).

## Limites honestos

- O filtro por `experiment_id` nas consultas SQL, sugerido na missão,
  não foi implementado: não há coluna de experimento nas tabelas e, com
  escopo declarado, o carimbo por ficheiro já isola completamente — o
  filtro seria defesa em profundidade sem efeito observável. Se um dia
  dois experimentos partilharem um ficheiro por desenho (hoje proibido),
  será preciso a coluna + o filtro.
- Com `allow_unscoped=True`, a mistura continua possível por desenho —
  o flag é a declaração de que o operador assume o ficheiro. É o mesmo
  regime do `allow_legacy` dos repositórios de checkpoints (módulo 34).
- Quem abrir o SQLite diretamente continua a ler o acervo — fronteira
  do processo/ficheiros, tema do módulo 38.
