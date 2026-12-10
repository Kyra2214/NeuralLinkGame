# FASE I — Migração explícita de banco de conhecimento do mundo (D-5)

**Missão:** resolver o D-5, o único item delimitado/não provado do fecho da
F3.17.
**Fase:** I — migração explícita conforme o contrato da Fase B §8.3.
**Data:** 2026-12-10
**Repositório:** Kyra2214/NeuralLinkGame
**Branch de trabalho:** `fix/f3-17-d5-migracao-explicita-2026-12-10`
**Worktree:** `~/workspace/nlg-d5-worktree`
**Base:** main `a9cd7cc3` (PR #26 merged; verificado antes de começar).
**Âmbito:** ferramenta de operador + testes permanentes + documentação. Não
foram alteradas regras de aprendizagem, exploração, pontuação, herança ou
evolução. Sem push, sem merge (trabalho local, para revisão).

Leitura prévia: `docs/forense-12x12/f3-17-correcao/fase-B-investigacao.md`
(§8.3, contrato da migração futura explícita),
`fase-F-migracao-contaminacao.md` (§5 delimitação D-5, §6 contrato),
`AUDITORIA-FINAL-F3-17.md` (§6) e `REGRAS_DO_PROJETO.md` §7.

## 1. Definição confirmada do D-5 (fontes exactas)

O D-5 é o ponto da contaminação/migração sem prova porque não existia
migração explícita — a migração explícita, quando válida, deve conservar a
origem dos registos. Fontes:

- **Fase F §5** (`fase-F-migracao-contaminacao.md`): "D-5 não é testável
  agora e NÃO é declarado como provado. Não existe migração explícita
  implementada (decisão D-B3): não há ferramenta, função ou comando cuja
  conservação da origem se possa testar. O teste
  `test_f317_explicit_migration_preserves_origin_NOT_TESTABLE` fica no
  ficheiro como `unittest.skip` com a razão registada, para que a lacuna
  apareça em cada execução da suíte em vez de ficar só neste relatório. O
  requisito fica como parte do contrato futuro (§6, item 7): quando (e se)
  a migração explícita existir, o seu teste de contaminação associado deve
  provar que a origem dos registos é conservada."
- **Fase B §8.3** (`fase-B-investigacao.md`): contrato da migração explícita
  futura, em 7 itens — (1) ferramenta de operador, fora do fluxo gerenciado;
  (2) proveniência atestada, não verificada; (3) cópia validada, sem
  sobrescrever o original (snapshot consistente, cf.
  `ProjectBackup._read_consistent_bytes`, novo arquivo, `sha256` e contagens
  por tabela antes/depois; original intacto); (4) marca de adoção em
  metadata (`namespace_adoption = {"source": "operator-migration", "at":
  ..., "sha256_before": ..., "operator_note": ...}`); (5) idempotência
  (re-executar sobre um banco já carimbado pelo mesmo experimento é recusa
  explícita ou no-op registado, nunca re-carimbo); (6) log (origem, destino,
  hashes, operador); (7) teste de contaminação associado.
- **Auditoria final §6** (`AUDITORIA-FINAL-F3-17.md`): "D-5 continua
  delimitado, não provado — como declarado. Não é um defeito da correção; é
  uma lacuna explícita e assumida: se um dia existir migração explícita, a
  conservação da origem terá de ser provada então." O teste pulado era o
  único `skipped` da suíte (2.984 passed, 1 skipped, 68 subtests).
- **REGRAS §7** (antes desta fase): a reutilização de um banco legado com
  histórico "só pode acontecer por uma migração explícita futura".

## 2. Regra

A abertura normal continua a recusar bancos legados com histórico (a adoção
retroativa de namespace continua proibida, sem excepção automática). A única
forma de dar a um banco legado com histórico um novo `experiment_id` passa
a ser a migração explícita de operador — e essa migração conserva a origem
dos registos, regista a proveniência declarada e deixa o banco migrado
distinguível de um banco nativo para sempre (marca `namespace_adoption`).

## 3. Causa (porque o D-5 estava por provar)

Não havia implementação: a decisão D-B3 da Fase B foi deliberadamente não
construir a migração — apenas rejeição com erro claro + instrução. Sem
ferramenta, não havia o que testar; o teste ficou pulado por definição e o
item ficou delimitado como não provado. A lacuna era honesta, não um
defeito — mas era a única.

## 4. Correção (o que foi implementado)

### 4.1 Ferramenta de operador (novo ficheiro de produção)

`src/neural_link_game/lab/migrate_world_knowledge.py` — função
`migrate_world_knowledge(...)` + CLI
`python -m neural_link_game.lab.migrate_world_knowledge`, com
`MigrationError(ValueError)` e `MigrationResult` (dataclass congelada):

1. **Fora do fluxo gerenciado.** Só importa a biblioteca-padrão. Nenhum
   módulo de `src/` a importa — verificado por teste (só o próprio ficheiro
   menciona `migrate_world_knowledge`); em particular, `CoreService`,
   `WorldKnowledgeMemory`, `__main__` e `android_entry` não a conhecem.
2. **Proveniência atestada, não verificada.** O operador declara
   `source_experiment_id` (experimento de origem) e `operator_note`
   (motivo); a ferramenta regista a declaração na marca — não afirma uma
   proveniência que o banco não prova.
3. **Cópia validada, sem sobrescrever o original.** Lê a origem por snapshot
   consistente via API de backup do SQLite (o mesmo mecanismo de
   `ProjectBackup._read_consistent_bytes`), escreve num ficheiro NOVO
   (`O_EXCL` — nunca sobrescreve), verifica o `sha256` dos bytes escritos
   contra o snapshot antes de carimbar, e verifica as contagens por tabela
   antes/depois (todas iguais, excepto `world_knowledge_metadata`, +2: o
   carimbo e a marca; +1 se a origem já estava carimbada com o destino).
   Qualquer falha de verificação remove o ficheiro parcial. A origem nunca
   é alterada (bytes, contagens e ausência de carimbo verificados em teste).
4. **Marca de adoção em metadata.** Na mesma transacção que o carimbo
   `experiment_id`, grava `namespace_adoption` com `source =
   "operator-migration"`, `at` (UTC ISO-8601), `source_experiment_id`
   (declarado), `source_path`, `target_experiment_id`, `sha256_before`,
   `operator`, `operator_note` e `source_already_stamped`. Um banco nativo
   nunca tem esta chave — a adoção fica distinguível para sempre.
5. **Idempotência.** Re-executar a mesma migração (mesma origem, mesmo
   destino, mesmo id de destino, mesma origem declarada) é um no-op
   registado (`already_migrated=True`, bytes do destino inalterados, sem
   duplicar a marca). Qualquer outro destino existente é recusa explícita
   — nunca sobrescrita, nunca re-carimbo. Uma origem já carimbada com outro
   experimento nunca é re-migrada para um terceiro. Uma origem sem histórico
   e sem carimbo é recusada (não precisa de migração: a abertura normal
   carimba bancos vazios). Uma origem que não é um banco de conhecimento do
   mundo (sem a tabela `world_knowledge_metadata`, ou ficheiro inválido) é
   recusada sem criar destino.
6. **Log.** Cada migração (e cada repetição) acrescenta uma linha JSON ao
   log (`world-knowledge-migration-log.jsonl` junto ao destino, ou
   `--log-path` explícito) com evento, origem, destino, hashes, operador e
   contagens.
7. **Teste de contaminação associado** — ver §5 (o D-5).

Detalhe honesto sobre o `sha256_before`: é o hash do snapshot consistente
(os bytes exactos copiados para o destino antes do carimbo), não o hash do
ficheiro vivo de origem — a API de backup reconstrói a imagem do ficheiro e
o contador de alteração do cabeçalho difere (verificado: byte 24–27 do
cabeçalho; conteúdo lógico idêntico, contagens iguais, snapshot
determinístico). O relatório e os testes registam isto explicitamente em
vez de afirmarem uma igualdade que não existe.

### 4.2 Actualização da mensagem de erro da guarda (1 linha de produção)

`src/neural_link_game/memory/world_knowledge.py`: a mensagem de recusa
dizia que uma migração explícita futura "se existir" seria uma ferramenta
de operador — agora a migração existe, por isso a mensagem remete para
`REGRAS_DO_PROJETO.md` §7. Só a redacção mudou; o comportamento (recusa
com "retroativamente") é o mesmo e é coberto pelos testes existentes.

### 4.3 Actualização da enumeração do C-neg-1 (teste PINNED, não removido)

O teste `test_f317_no_migration_mechanism_exists` guardava que existia
exactamente UMA escrita de `experiment_id` em `world_knowledge_metadata`
em todo o `src/`. Com a ferramenta, passam a ser exactamente DUAS — o
INSERT canónico (só sem histórico) e o INSERT da ferramenta de operador
(sempre na mesma transacção que a marca de adoção, sobre um ficheiro novo,
nunca no fluxo gerenciado). A enumeração foi actualizada para exigir
exactamente essas duas, e o item (4) passa a admitir a ferramenta de
operador como a única excepção sancionada entre os ficheiros de migração
que tocam em conhecimento do mundo. O teste continua a falhar perante
qualquer terceira escrita ou qualquer outro ficheiro que toque em
conhecimento do mundo — a guarda não foi enfraquecida, foi actualizada
para a nova realidade com a excepção nomeada.

### 4.4 REGRAS §7

A regra "migração explícita futura" passa a "migração explícita (Fase I,
D-5 — a migração existe)", com a ferramenta, o contrato resumido e os
testes que a provam.

## 5. Testes (permanentes)

### 5.1 D-5 — substituído, não removido

O teste pulado `test_f317_explicit_migration_preserves_origin_NOT_TESTABLE`
foi substituído no mesmo ficheiro
(`tests/test_f317_migration_contamination.py`) pelo teste permanente
`test_f317_explicit_migration_preserves_origin`, que prova que a migração
válida conserva a origem dos registos:

- origem intacta (mesmos bytes, sem carimbo) e destino com o carimbo do
  experimento de destino;
- contagens por tabela iguais antes/depois (excepto metadata, +2);
- marca de proveniência legível com origem declarada, hashes e operador;
- registos migrados lidos com a origem intacta — mensagem com o mesmo
  `message_id`, `sender_id == "legacy-agent"`, payload com o marcador, e
  célula `(3,4)` verde — incluindo a armadilha de mesmo mapa;
- banco migrado aceite pelo fluxo gerenciado (`experiments.create` +
  `run_generation` com o id de destino).

### 5.2 Suíte nova da migração explícita

`tests/test_f317_explicit_migration.py` (7 testes):

| Teste | O que prova |
|---|---|
| `test_legitimate_migration_preserves_records_and_source` | Migração legítima preserva os registos; origem intacta (bytes, contagens, sem carimbo) |
| `test_destination_has_correct_identity_and_provenance_mark` | Destino com a identidade correta; origem e proveniência registadas (marca + log) |
| `test_repeat_migration_is_idempotent_and_logged` | Repetição não duplica nem corrompe (no-op registado, bytes iguais) |
| `test_migration_from_unproven_origin_is_refused` | Origem não comprovada recusada: já carimbada com outro experimento, sem histórico, ficheiro inválido, origem inexistente, destino igual à origem — destino nunca criado |
| `test_migrated_database_not_reusable_by_another_experiment` | Banco migrado não reutilizável por outro experimento (abertura directa recusada, create gerenciado sobre cópia recusado, re-migração para outro id recusada) |
| `test_migration_is_operator_only_not_in_managed_flow` | Só a ferramenta menciona a migração em `src/`; fluxo gerenciado não a conhece e continua a recusar o legado |
| `test_cli_migrates_and_reports_json` | O CLI do operador migra, devolve JSON, repetição é no-op (exit 0), recusa dá exit 2 |

### 5.3 Resultados das execuções

Ambiente: `~/workspace/nlg-musa-venv/bin/pytest` (pytest 9.2.0, Python
3.12.3), `PYTHONPATH=src`, neste worktree.

- Ficheiros da migração:
  `tests/test_f317_migration_contamination.py tests/test_f317_explicit_migration.py`
  — **15 passed, 0 skipped** (o `skipped` da Fase F desapareceu).
- Ficheiros de controlo (Fases D/E, não tocados, mais os da migração):
  `test_core_service.py test_world_knowledge_round.py
  test_musa_cross_experiment_memory.py test_fase_g_validacao_integrada.py`
  + os dois ficheiros da migração — **97 passed** (82 de controlo + 15 da
  migração).
- Suíte completa: **2.992 passed, 68 subtests passed, 0 failed, 0 skipped,
  em 3.658,40 s (1:00:58)** (`TMPDIR=~/workspace/nlg-d5-tmpdir`,
  `PYTHONPATH=src`, `pytest tests/ -q`; log em
  `~/workspace/nlg-d5-tmpdir/full-suite.log`). Base pós-merge: 2.984 passed,
  1 skipped, 68 subtests — o delta é exactamente +8 passed / −1 skipped
  (7 testes novos + o D-5 pulado substituído por um teste permanente).

## 6. Limitações (honestas)

- **Um ficheiro de cada vez.** A ferramenta migra um único ficheiro de
  banco de conhecimento do mundo (o caso em que o chat partilha o mesmo
  ficheiro). Um banco com `chat_database_path` separado não é tratado —
  recusa-se implicitamente porque só se migra o ficheiro indicado; o
  operador teria de migrar cada ficheiro separadamente (não testado).
- **Proveniência atestada, não verificada.** A origem declarada é a palavra
  do operador; a ferramenta não prova que o banco veio desse experimento —
  é o que o contrato exige (§8.3 item 2), mas não é uma verificação.
- **Histórico anterior ao fecho.** Como na Fase F, a migração não desfaz
  adoções já ocorridas nem prova que nenhuma ocorreu em runs anteriores.
- **Regimes não re-testados.** O D-5 prova a conservação da origem dos
  registos e a aceitação pelo fluxo gerenciado (1 geração curta, mesmo
  regime da Fase F). Não é uma prova de ausência de influência em regimes
  não testados (gerações longas, outros mapas, execução ao vivo) — a
  delimitação da Fase F §7 mantém-se para esses regimes.
- **Concorrência.** A ferramenta é de operador, de execução única; não há
  protecção contra duas migrações simultâneas para o mesmo destino além do
  `O_EXCL` (a segunda falha com recusa explícita).

## 7. Âmbito respeitado

- Nenhuma regra de aprendizagem, exploração, pontuação, herança ou evolução
  foi alterada. Nenhum teste PINNED foi removido sem substituição: o C-neg-1
  foi actualizado (não removido) e o teste pulado D-5 foi substituído pelo
  teste permanente no mesmo ficheiro.
- Nenhuma nova excepção automática foi criada: a migração é explícita e de
  operador; a abertura normal continua a recusar sem excepção.
- Sem merge, sem alteração da main, sem reescrita de histórico. Commits
  locais nesta branch (ver §8).

## 8. Commits (locais, sem push)

| Commit | Conteúdo |
|---|---|
| `7afd9ea2` | `feat(f3-17-d5)`: ferramenta de operador + suíte nova (7 testes) |
| `de19094a` | `test(f3-17-d5)`: D-5 provado (substitui o pulado) + C-neg-1 actualizado |
| `81713ebc` | `docs+fix(f3-17-d5)`: REGRAS §7 + mensagem da guarda + este relatório |

## 9. Conclusão

**O D-5 está resolvido.** A migração explícita existe, cumpre os 7 itens
do contrato da Fase B §8.3, e o seu teste de contaminação associado prova
que a origem dos registos é conservada — lendo os registos migrados e a
marca de proveniência. O único `skipped` da suíte desapareceu: o ficheiro
da Fase F passa a **8 passed, 0 skipped**, e a suíte da migração
acrescenta **7 passed**. A abertura normal continua fechada; só o operador,
deliberadamente, migra — e a migração deixa rasto.
