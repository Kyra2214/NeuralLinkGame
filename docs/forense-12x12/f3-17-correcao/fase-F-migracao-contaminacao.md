# FASE F — Testes de migração e contaminação (grupos C e D)

**Missão:** correção definitiva da F3.17 (bypass de adoção retroativa de namespace
no `CoreService`, `allow_legacy_namespace_adoption=True`).
**Fase:** F — testes do grupo C (migração, na forma negativa) e do grupo D
(contaminação).
**Data:** 2026-12-09
**Repositório:** Kyra2214/NeuralLinkGame
**Branch de trabalho:** `fix/forense-12x12-implementacao-2026-12-09`
**Worktree:** `~/workspace/nlg-forense-fix`
**HEAD da branch antes desta fase:** `af78feca4a87c13ca0da6ae5b4aefc3cb2103b1b`
(commit da Fase E; base main `04fd932dcfd9976573c8bf5e314c8f8d6795e3bf`).
**Âmbito:** só testes. **Nenhum código de produção foi alterado nesta fase**
(a correção foi feita na Fase C). A suíte completa é a Fase H — não foi rodada
aqui.

Leitura prévia: `docs/forense-12x12/f3-17-correcao/fase-B-investigacao.md`
(§8.3, contrato da migração futura explícita), `fase-C-implementacao.md`,
`fase-D-testes-unitarios.md` e `fase-E-testes-integracao.md`. Decisão da Fase B
(D-B3): NÃO construir migração explícita agora — apenas rejeição com erro
claro + instrução. Por isso o grupo C é testado NA FORMA NEGATIVA (verificar
que não existe caminho de migração/adoção) e o contrato da migração futura
fica DOCUMENTADO, não implementado (§6 deste relatório).

## 1. Ficheiro novo e desenho do cenário

**Ficheiro:** `tests/test_f317_migration_contamination.py`
(classe `MigrationContaminationTests`, estilo `unittest`, como
`tests/test_core_service.py`). Bancos temporários (`tempfile`), nunca bancos
reais. Nenhum teste de fases anteriores foi alterado.

**Semente legada partilhada** (`_seed_legacy_world_knowledge`): banco sem
`experiment_id`, com histórico — 1 mensagem coletiva (`legacy-map`,
`legacy-agent`, `legacy-episode`, payload `{"finding": "LEGACY-F317-MARKER"}`),
1 observação de célula (`legacy-map`, `(3,4)`, `color=green`), **mais uma
observação e uma mensagem NO MESMO MAPA da fase legítima**
(`reference-simple-route:revision:1:grid:10`, célula `(3,4)`, mesmo agente e
mesmo marcador). A armadilha de mesmo mapa torna o teste de contaminação
mais forte: se qualquer canal vazasse o histórico legado para o experimento
legítimo, ele apareceria como linhas de `legacy-agent` / `LEGACY-F317-MARKER`
no banco legítimo — mesmo quando o mapa é o mesmo. O `map_id` da fase é
derivado do objeto da fase
(`f"{phase_id}:revision:{revision}:grid:{MINI_GRID_SUBDIVISIONS}"`), não
fixado à mão.

**Execução mínima (D-3/D-4):** experimento legítimo com `population_size=2`,
`seed=7`, `max_steps_per_episode=10`, 1 geração via `experiments.run_generation`
(o mesmo gesto das fases anteriores). Verificado por sonda em `/tmp`
(`/tmp/fase_f_probe.py`) antes de escrever os testes: o ciclo e o histórico
são determinísticos (tratamento e controle deram resultados idênticos), as
consultas diretas à memória legítima devolvem vazio para o mapa legado, e o
banco legítimo tem 0 linhas de `legacy-agent`.

## 2. Testes do grupo C — migração, forma negativa

| # | Teste | O que prova |
|---|---|---|
| C-neg-1 | `test_f317_no_migration_mechanism_exists` | Não existe nenhum mecanismo capaz de reetiquetar um banco legado com um namespace novo — provado por enumeração (ver §2.1). |
| C-neg-2 | `test_f317_copy_to_isolated_directory_does_not_launder_provenance` | Copiar manualmente um banco legado com histórico para um diretório isolado de outro experimento NÃO "lava" a proveniência — a abertura continua recusada. |
| C-neg-3 | `test_f317_copied_database_under_runs_is_refused_by_create_and_resume` | Um banco com histórico copiado para `runs/<novo-exp>/world-knowledge.sqlite3` continua recusado em create e resume. |

### 2.1 C-neg-1 — enumeração exaustiva (o que foi verificado)

1. **O flag removido não ocorre em `src/`:** varredura de todos os
   `src/**/*.py` por `"allow_legacy_namespace_adoption"` → 0 ocorrências.
2. **O construtor não aceita parâmetro de adoção/migração/legado:**
   `inspect.signature(WorldKnowledgeMemory.__init__)` — nenhum parâmetro com
   `adopt`, `migrat` ou `legacy` no nome.
3. **Única escrita de `experiment_id` em `world_knowledge_metadata`:**
   varredura de todas as linhas de `src/**/*.py` que mencionam a tabela e
   `experiment_id` com `INSERT`/`UPDATE`/`DELETE` → exactamente **1**,
   o INSERT canónico em `src/neural_link_game/memory/world_knowledge.py`
   (`INSERT ... VALUES('experiment_id',?)` + `ON CONFLICT(key) DO NOTHING`,
   que ocupa duas linhas de string). Esse INSERT só executa quando não há
   histórico — a guarda de `_ensure_experiment_namespace` recusa antes.
4. **Nenhum caminho de migração toca em conhecimento do mundo:** os 5
   ficheiros de `src/` que mencionam migração (`__main__.py`,
   `distribution/__init__.py`, `distribution/update.py`,
   `memory/collective_memory.py`, `persistence/migrations.py`) não abrem,
   não constroem nem escrevem num banco de conhecimento do mundo (sem
   `world-knowledge.sqlite3`, sem `world_knowledge_metadata`, sem
   `WorldKnowledgeMemory(`). As 4 menções restantes a `WorldKnowledgeMemory`
   em `collective_memory.py` (`:31`, `:176`, `:237`, `:307`) são
   comentários/docstrings que o citam como comparação de desenho — verificadas
   por inspeção. O comando CLI `migrate` (`__main__.py:29`) e o
   `ProjectUpdateManager.apply_migrations` migram documentos de projeto
   (Fase B, não-caminho N3); a migração interna de `collective_memory.py:623`
   (`content_migrated`) é uma migração de esquema/conteúdo dentro do próprio
   banco coletivo (backfill de claims, versão 1→2) — não escreve
   `experiment_id`, não move registos entre experimentos, não toca em
   `world-knowledge.sqlite3`. Nenhum script em `scripts/` menciona
   conhecimento do mundo.
5. **Nenhuma variável de ambiente é lida nos módulos da porta:**
   `"getenv"`/`"environ"` ausentes no código-fonte de
   `neural_link_game.memory.world_knowledge` e de
   `neural_link_game.service.core_service` (incl. `CoreService._new_session`).

**Correcção durante o desenvolvimento:** a primeira versão do teste falhou
porque o `ON CONFLICT` está na segunda linha da string do INSERT — a
asserção foi corrigida para considerar a linha e a seguinte (a asserção
errada era do teste, não do comportamento de produção; nenhum comportamento
foi alterado para passar).

### 2.2 C-neg-2 — a cópia não lava a proveniência

O banco legado é copiado com `shutil.copyfile` para (a) um diretório isolado
fora de `runs/` (`isolado/world-knowledge.sqlite3`) e (b) o diretório `runs/`
de outro experimento como arquivo avulso (`runs/exp-outro/copia-legada.sqlite3`).
Em ambos os casos, a abertura direta com `WorldKnowledgeMemory(cópia,
experiment_id="exp-outro")` levanta `ValueError` (`"retroativamente"`) e o
banco continua sem carimbo. O original continua intacto e legível sem
identidade (mensagem original legível). **Conclusão:** a proveniência viaja
com o arquivo, não com o diretório onde ele está; "isolar" o arquivo não é
migrar.

### 2.3 C-neg-3 — a cópia para `runs/<novo-exp>/` continua recusada

- **Create:** cópia do banco legado para
  `runs/exp-novo/world-knowledge.sqlite3` → `experiments.create` devolve
  `{"ok": False, "error": {"type": "ValueError", "message": "…retroativamente…"}}`,
  sem sessão e sem carimbo.
- **Resume:** montagem como a do B.13 — experimento criado e executado pelo
  fluxo gerenciado (checkpoint íntegro) e depois o seu banco é substituído
  pelos bytes da cópia do legado; `experiments.resume` (nova instância do
  `CoreService`) recusa com `ValueError` (`"retroativamente"`), sem sessão e
  sem carimbo.
- A recusa não destrói o histórico copiado (mensagem legível sem identidade).

## 3. Testes do grupo D — contaminação

| # | Teste | O que prova |
|---|---|---|
| D-1 | `test_f317_new_experiment_cannot_read_legacy_history` | Um experimento novo NÃO consegue ler o histórico legado como conhecimento próprio (create recusado; nenhuma sessão gerenciada é criada sobre ele). |
| D-2 | `test_f317_reuse_attempt_does_not_stamp_legacy_database` | O banco NÃO recebe namespace novo por adoção automática (metadata sem `experiment_id` após a tentativa). |
| D-3 | `test_f317_legitimate_experiment_sees_no_legacy_knowledge` | Nenhum indivíduo recebe conhecimento indevido por herança, memória coletiva ou consulta indireta (consultas diretas + execução mínima de 1 geração). |
| D-4 | `test_f317_reuse_attempt_does_not_change_legitimate_experiment` | A tentativa de reutilização NÃO altera pontuação, seleção, comportamento ou decisões do experimento legítimo (tratamento ≡ controle). |
| D-5 | `test_f317_explicit_migration_preserves_origin_NOT_TESTABLE` | **Pulado por definição** — não é testável agora (ver §5). |

### 3.1 D-1 — o experimento novo não lê o histórico como seu

Create de `exp-novo` sobre o banco legado pré-semeado → `ok False`,
`ValueError`, `"retroativamente"`; `exp-novo` fora de `service._sessions`;
`experiments.status` devolve `active: False`. O histórico continua legível
sem identidade por abertura direta (mensagem original + célula `(3,4)`
`color=green`) — a recusa não destrói nem esconde os dados; o que ela impede
é que uma sessão gerenciada os sirva como conhecimento do novo experimento.

### 3.2 D-2 — sem adoção automática

`sha256` do arquivo igual antes e depois do create recusado e do resume
recusado (com `gc.collect()` antes de cada hash, como na Fase D A.6);
`world_knowledge_metadata` continua sem nenhuma linha `experiment_id`
(`SELECT COUNT(*) ... = 0`). O resume recusado falha antes da porta de
namespace (sem checkpoint — ver Fase E §2.1); a asserção aqui é só a ausência
de carimbo e a integridade dos bytes, não o tipo do erro do resume.

### 3.3 D-3 — nenhum indivíduo recebe conhecimento indevido (o teste central)

Montagem: banco legado presente (com armadilha de mesmo mapa), reutilização
tentada e recusada, e depois um experimento legítimo novo (`exp-legit`)
executa 1 geração curta. Cada verificação tem asserção própria:

1. **Consultas diretas à memória do experimento legítimo** (leitor = um
   membro legítimo, `population-7-individual-000`):
   `read_messages` e `read_recent_messages` para `legacy-map` → `()`;
   `get_cell_knowledge(legacy-map, 3, 4)` → `None`;
   `get_known_cells(legacy-map, reader)` → `()`. No mesmo mapa da fase:
   nenhuma mensagem com `sender_id == "legacy-agent"`, nenhuma com o
   marcador no payload; se a célula `(3,4)` tem conhecimento registado, o
   seu histórico não contém nenhuma linha de `legacy-agent`.
2. **Banco legítimo sem nenhuma linha legada (SQLite direto):** 0 linhas em
   `cell_observations` com `individual_id='legacy-agent'` ou
   `map_id='legacy-map'`; 0 linhas em `collective_messages` com
   `sender_id='legacy-agent'`, `map_id='legacy-map'` ou payload com o
   marcador. O carimbo do banco legítimo é `exp-legit` (sanidade: o banco
   legítimo é o seu próprio).
3. **Registo da geração sem nenhum identificador legado:** o JSON completo
   do registro da geração 0 (`read_generation("exp-legit", 0)`) não contém
   `LEGACY-F317-MARKER`, `legacy-agent`, `legacy-episode` nem `legacy-map`
   — nenhuma descoberta ou crédito deriva das células legadas.
4. **Herança:** o `inherited_knowledge` de cada membro da geração seguinte
   não tem nenhum registo com `original_source_id == "legacy-agent"`, nem
   `knowledge_key` nem payload com `"legacy"` — a herança deriva só de
   membros legítimos.
5. **Memória coletiva:** `collective_communication.messages_received == 0`
   para todos os indivíduos do registro da geração — nenhuma mensagem
   coletiva chegou a nenhum indivíduo.

**Nota de honestidade sobre um canal NÃO usado:** o `read_collective_messages()`
do episódio de um membro devolve `()` neste caminho porque o
`world_knowledge_memory` do episódio **não é ligado** na execução rápida
(`run_generation`) — verificado na sonda (`episode wk wired before/after run:
False`). Usá-lo como prova de isolamento seria vazio: ele devolve `()` por
não estar ligado, não por ter filtrado o legado. Por isso o D-3 prova a
ausência de leitura pela memória partilhada da sessão (o canal que os
indivíduos usam nas execuções ao vivo e que o coordenador liga) e pelo banco
em disco, e não pelo atalho do episódio desligado.

### 3.4 D-4 — a tentativa de reutilização não muda o experimento legítimo

Dois roots frescos, mesmos parâmetros e mesma semente (`seed=7`,
`population_size=2`, `max_steps_per_episode=10`): tratamento (banco legado
presente em `runs/exp-novo/` + create recusado antes de criar `exp-legit`) e
controle (nenhum banco legado presente). A impressão comportamental é
**idêntica** nos dois: dicionário do ciclo completo (`best/worst/mean_score`,
`completion_rate`, `survival_rate`, `eliminated_count`, `top_member_ids`,
`diversity_mean_distance`, `stagnant`, `stop_reason`, `budget_exceeded`),
histórico completo (`generations`, `best_score`, `mean_score`,
`completion_rate`, `survival_rate`, `diversity`, `new_discoveries`,
`known_discoveries`) e resumo por indivíduo (`member_id`, `score`, `status`,
`new_discoveries`, `known_discoveries`, `messages_received`). Valores
observados (iguais nos dois): ciclo geração 0, `best_score 0`, `mean_score
0.0`, `completion_rate 0.0`, `survival_rate 1.0`, `diversity 8.367230391865458`,
`top_member_ids ["population-7-individual-000", "population-7-individual-001"]`;
histórico `new_discoveries [0]`, `known_discoveries [19]`. Ou seja: a
presença do banco legado e a tentativa recusada de o reutilizar não alteram
pontuação, seleção, comportamento nem decisões do experimento legítimo — nem
sequer por um bit observável nestas métricas.

## 4. Resultados das execuções

Ambiente: `~/workspace/nlg-musa-venv/bin/pytest` (pytest 9.2.0, Python
3.12.3), `PYTHONPATH=src`, neste worktree após as edições. A suíte completa
**não** foi rodada nesta fase (é a Fase H).

### 4.1 Ficheiro novo da Fase F

```
$ pytest tests/test_f317_migration_contamination.py -q
7 passed, 1 skipped in 1.30s
```

Repetido 4 vezes (1 execução `-v` + 3 repetições `-q`): sempre
**7 passed, 1 skipped** (1,24–1,35 s). O `skipped` é o D-5, pulado por
definição (§5) — não é uma falha nem uma omissão acidental.

Contagem: 3 testes do grupo C + 4 testes do grupo D + 1 teste D-5 pulado = 8
itens no ficheiro. Execução intermédia: a primeira versão falhou só no
C-neg-1 (asserção `ON CONFLICT` numa só linha — ver §2.1); após a correção
da asserção, o ficheiro passou inteiro. Nenhuma asserção foi enfraquecida
para passar: a correção foi na asserção do teste (o INSERT canónico ocupa
duas linhas), não no comportamento verificado.

### 4.2 Ficheiros de controlo (Fases D/E — não tocados nesta fase)

```
$ pytest tests/test_core_service.py tests/test_world_knowledge_round.py \
         tests/test_musa_cross_experiment_memory.py \
         tests/test_fase_g_validacao_integrada.py -q
82 passed in 35.91s
```

Os 82 testes das fases D/E continuam verdes sem alteração.

### 4.3 Resumo

| Ficheiro(s) | Passaram | Falharam | Pulados |
|---|---|---|---|
| `test_f317_migration_contamination.py` (novo, Fase F) | 7 (3 C + 4 D) | 0 | 1 (D-5, por definição) |
| `test_core_service.py` + `test_world_knowledge_round.py` + `test_musa_cross_experiment_memory.py` + `test_fase_g_validacao_integrada.py` (controlo) | 82 | 0 | 0 |
| **Total** | **89** | **0** | **1 (D-5)** |

## 5. D-5 — delimitação explícita (não testável agora)

**D-5 não é testável agora e NÃO é declarado como provado.** Não existe
migração explícita implementada (decisão D-B3): não há ferramenta, função ou
comando cuja conservação da origem se possa testar. O teste
`test_f317_explicit_migration_preserves_origin_NOT_TESTABLE` fica no ficheiro
como `unittest.skip` com a razão registada, para que a lacuna apareça em
cada execução da suíte em vez de ficar só neste relatório. O requisito fica
como parte do contrato futuro (§6, item 7): quando (e se) a migração
explícita existir, o seu teste de contaminação associado deve provar que a
origem dos registos é conservada.

## 6. Contrato da migração futura explícita (ESPECIFICAÇÃO NÃO IMPLEMENTADA)

Reproduzido da Fase B §8.3, sem afirmar que existe. Se o usuário pedir uma
migração depois, ela deve cumprir **todos** estes pontos — nunca como adoção
silenciosa na abertura, nunca no fluxo gerenciado:

1. **Ferramenta de operador, fora do fluxo gerenciado** (ex.: comando CLI /
   função em `lab/`): nunca chamada por `CoreService`, `handle`,
   `android_entry` ou qualquer fluxo automático.
2. **Proveniência atestada, não verificada:** o operador declara a origem
   (experimento de origem, motivo); a ferramenta regista a declaração — não
   afirma uma proveniência que o banco não prova.
3. **Cópia validada, sem sobrescrever o original:** lê o banco de origem
   (snapshot consistente, cf. `ProjectBackup._read_consistent_bytes`),
   escreve num **novo** arquivo, verifica `sha256` e contagens por tabela
   antes/depois; o original fica intacto.
4. **Marca de adoção em metadata:** além de `experiment_id`, grava
   `namespace_adoption = {"source": "operator-migration", "at": ...,
   "sha256_before": ..., "operator_note": ...}` — a adoção fica distinguível
   de um banco nativo para sempre.
5. **Idempotência:** re-executar sobre um banco já carimbado pelo mesmo
   experimento é recusa explícita (ou no-op registado), nunca re-carimbo.
6. **Log:** cada migração regista origem, destino, hashes e operador.
7. **Teste de contaminação associado**, se a migração for adoptada como
   caminho suportado (requisito da recomendação P0) — incluindo o D-5:
   provar que a origem dos registos é conservada.

## 7. O que a contaminação prova e o que NÃO prova

**Provado por esta fase (com evidência executada):**

- **Isolamento de leitura:** o histórico legado nunca é servido como
  conhecimento de um experimento novo — nem pelo fluxo gerenciado (D-1: sem
  sessão), nem por abertura direta do banco legítimo (D-3.1), nem por
  consulta indireta via SQLite ao banco legítimo (D-3.2), nem pela herança
  entre gerações (D-3.4), nem pela memória coletiva (D-3.5).
- **Isolamento de disponibilidade:** o banco legítimo não contém nenhuma
  linha legada — mesmo com a armadilha de mesmo mapa, que é o caso em que um
  vazamento seria mais provável de aparecer (D-3.2).
- **Isolamento comportamental observável (1 geração curta):** nenhuma
  descoberta ou crédito no registro da geração deriva das células legadas
  (D-3.3), e a impressão comportamental completa do experimento legítimo é
  bit-a-bit idêntica com e sem o banco legado presente (D-4).
- **Ausência de caminho de migração:** nenhum mecanismo em `src/` pode
  reetiquetar um banco legado (C-neg-1), e copiar o arquivo — para um
  diretório isolado ou para `runs/<novo-exp>/` — não lava a proveniência
  (C-neg-2, C-neg-3).

**NÃO provado por esta fase (delimitação honesta):**

- **Contaminação comportamental completa em todos os regimes.** O D-4
  compara 1 geração curta (`max_steps_per_episode=10`, população 2, semente
  fixa) num só mapa e num só regime (execução rápida, sem decisão por chat
  coletivo — `chat_decision` desligado por omissão). Gerações longas, outros
  mapas/fases, populações maiores, execuções ao vivo (`experiments.live_*`,
  onde o `world_knowledge_memory` do episódio **é** ligado) e o caminho de
  decisão por chat não foram comparados contra controle nesta fase. A
  igualdade observada é forte para o regime testado, mas não é uma prova de
  ausência de influência em regimes não testados.
- **Contaminação histórica (antes do fecho).** O fecho impede adoções
  futuras; não desfaz adoções já ocorridas nem prova que nenhuma ocorreu em
  runs anteriores — não há log do caminho (limite herdado da Fase B §10).
- **D-5 (origem conservada por migração explícita).** Não existe migração;
  nada a testar (§5).
- **Outros bancos.** Esta fase cobre o `WorldKnowledgeMemory`. Os
  bancos-irmãos (`CollectiveMemory`, `PopulationMemoryManager`,
  `CollectiveExperienceDeposit`) já falhavam fechado antes do fecho e não
  foram re-testados aqui para contaminação — o cenário semeia apenas o banco
  de conhecimento do mundo.
- **Leitura sem identidade.** A recusa não impede a leitura direta do banco
  legado sem `experiment_id` (política aditiva do módulo 00-05, preservada):
  um operador com acesso ao arquivo pode sempre lê-lo por SQLite. O que
  está provado é que nenhum experimento novo o recebe como seu — não que o
  arquivo seja ilegível.

## 8. Âmbito respeitado

- **Nenhum ficheiro de produção alterado.** `git diff --stat` desta fase:
  1 ficheiro novo — `tests/test_f317_migration_contamination.py` — mais
  este relatório. Nenhuma asserção foi enfraquecida para passar (ver §4.1).
- **Nenhum teste de fases anteriores alterado.** Os 82 testes de controlo
  passam sem modificação.
- **Sem merge, sem alteração da main, sem reescrita de histórico.**
- Nenhum teste do grupo C ou D revelou comportamento de produção incorrecto:
  as recusas comportam-se como decidido na Fase B e implementado na Fase C;
  o experimento legítimo executa normalmente com e sem o banco legado
  presente. Por isso não há achados de produção a registar nesta fase.

## 9. Conclusão

**A Fase F está implementada.** 3 testes do grupo C provam, por enumeração e
por gesto de cópia, que não existe caminho de migração/adoção; 4 testes do
grupo D provam o isolamento de leitura e de disponibilidade do histórico
legado e a identidade comportamental do experimento legítimo contra um
controle; o D-5 fica explicitamente delimitado como não testável (teste
pulado, não prova declarada); o contrato da migração futura fica documentado
como especificação não implementada. **7 passaram, 1 pulado (D-5, por
definição), 0 falharam** no ficheiro novo; **82 passaram** nos ficheiros de
controlo. **A Fase G pode começar.**
