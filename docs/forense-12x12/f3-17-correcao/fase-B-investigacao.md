# FASE B — Investigação completa e correção da premissa documental (correção definitiva da F3.17)

**Missão:** correção definitiva da F3.17 (bypass de adoção retroativa de namespace
no `CoreService`, `allow_legacy_namespace_adoption=True`).
**Fase:** B — investigação + correção documental + decisão de desenho da correção.
**Nenhum código de produção foi alterado nesta fase** (a implementação é a Fase C).
**Data:** 2026-12-09
**Repositório:** Kyra2214/NeuralLinkGame
**Branch de trabalho:** `fix/forense-12x12-implementacao-2026-12-09`
**Worktree:** `~/workspace/nlg-forense-fix`
**HEAD da branch nesta fase:** `f7201aa12cca6e545d1dd5add8a0f8295d1d917d` (commit da Fase A;
base main `04fd932dcfd9976573c8bf5e314c8f8d6795e3bf`).
**Dossiê corrigido:** `docs/forense-12x12/f3-17-dossie/` (4 arquivos; ver §7).

## 1. Método e base

- Ponto de partida: relatório da Fase A
  (`docs/forense-12x12/f3-17-correcao/fase-A-auditoria.md`) e os 4 arquivos do
  dossiê, lidos integralmente.
- Inspeção integral, no código atual da branch (HEAD `f7201aa1`, idêntico a
  `12435bd6` em todo o `src/` — o commit da Fase A só acrescentou documentação):
  `memory/experiment_namespace.py`, `memory/world_knowledge.py`,
  `service/core_service.py`, `memory/collective_memory.py`,
  `memory/population_memory.py`, `memory/experience_deposit.py`, todo o
  diretório `memory/`, todos os chamadores de `WorldKnowledgeMemory` (grep
  exaustivo em `src/`, `tests/`, `lab/`, `examples/`), os fluxos
  `experiments.create` e `experiments.resume` completos, o mecanismo de
  criação/abertura/recuperação dos bancos SQLite, e os testes de namespace,
  isolamento e migração.
- Verificação executada, não declarada: os 4 testes de namespace rodados no
  ambiente localizado (ver §9); o teste de regressão do módulo 00-26 rodado
  (ver §7.2). Nenhum arquivo de produção foi modificado (`git status` limpo
  antes da escrita deste relatório e das correções do dossiê).
- Discrepâncias da Fase A respeitadas: (D-1) o caminho correto é
  `src/neural_link_game/service/core_service.py` — não existe
  `src/neural_link_game/core/core_service.py`; (D-3) resolvida nesta fase — o
  ambiente de testes foi localizado (ver §9).

## 2. O que o código diz hoje (confirmado no HEAD `f7201aa1`)

### 2.1 O flag e a guarda

| Ponto | Arquivo:linha | Conteúdo |
|---|---|---|
| Definição do parâmetro (padrão `False`) | `memory/world_knowledge.py:130` | `allow_legacy_namespace_adoption: bool = False` em `WorldKnowledgeMemory.__init__` |
| Validação (bool + exige `experiment_id`) | `world_knowledge.py:134-136` | `ValueError` se não-bool ou `True` sem `experiment_id` |
| Guarda de arquivo único | `world_knowledge.py:156-162` | com o flag, `chat_database_path` tem de ser o mesmo arquivo |
| Armazenamento | `world_knowledge.py:163` | `self.allow_legacy_namespace_adoption = ...` |
| **Única leitura de decisão** | `world_knowledge.py:222` | `if has_history and not self.allow_legacy_namespace_adoption: raise ValueError("Banco legado com histórico não pode receber experiment_id retroativamente; use um banco isolado.")` |
| INSERT do carimbo | `world_knowledge.py:227-231` | `INSERT INTO world_knowledge_metadata(key,value) VALUES('experiment_id',?) ON CONFLICT(key) DO NOTHING` |
| Único `=True` em produção | `service/core_service.py:984` | dentro de `CoreService._new_session` (definição `:974`), literal hard-coded |
| Regra canónica sem exceção | `memory/experiment_namespace.py:27-64` | `ensure_experiment_namespace()` — sem parâmetro de exceção; rejeição incondicional com histórico (`:58-63`) |

Números de linha confirmados iguais aos do dossiê (base `9b8b96d7`): não houve
deriva entre `9b8b96d7`, `12435bd6` e `f7201aa1` nestes arquivos.

### 2.2 A regra nos outros bancos — sem válvula

- `memory/population_memory.py:710-724`: rejeita outro experimento e rejeita
  adoção retroativa com histórico em `knowledge_records`,
  `knowledge_evidence`, `consolidation_batches` ou arquivos
  `individual-*.sqlite3` ("use um diretório isolado"). **Não tem o parâmetro.**
- `memory/collective_memory.py:776`: usa o helper partilhado
  (`ensure_experiment_namespace`, import `:22`), sem válvula. O seu flag
  próprio é outro (`allow_unscoped`, `:155,189-202`, "ferramenta de
  operador/teste").
- `memory/experience_deposit.py:71`: usa o helper partilhado, sem válvula.
- `memory/experiment_namespace.py`: o helper não tem parâmetro de exceção.

### 2.3 Os outros repositórios do mesmo `_new_session` não têm escape

Em `_build_coordinator` (`core_service.py:944-973`), construídos no mesmo
fluxo gerenciado: `FileGenerationCheckpointRepository` (`:956-958`),
`EpisodeMemoryRepository` (`:959-961`) e `CollectiveMemory` (`:966-968`) —
nenhum recebe escape equivalente. O bypass vale **só** para
`WorldKnowledgeMemory`, só via `CoreService`.

### 2.4 Assimetria interna do fluxo gerenciado (achado da Fase B)

`_experiments_create` chama `_build_coordinator` **antes** de `_new_session`
(`core_service.py:602-614`). Se `runs/<id>/collective.sqlite3` for um banco
legado com histórico, o `CollectiveMemory` (helper sem válvula) levanta
`ValueError` em `_build_coordinator` e a criação falha **antes** de chegar ao
`WorldKnowledgeMemory`. Ou seja: o fluxo gerenciado **já falha fechado** para
o banco coletivo-irmão (`collective.sqlite3`) na mesma condição em que adota
silenciosamente o `world-knowledge.sqlite3`. A exceção do 00-26 não é apenas
inconsistente com os outros bancos — é inconsistente **dentro do mesmo fluxo
e da mesma chamada**. Este facto reforça a decisão D-B1/D-B2 (§8): o fecho
alinha o `WorldKnowledgeMemory` com um comportamento que o fluxo gerenciado
já exibe para os demais bancos.

## 3. Chamadores de `WorldKnowledgeMemory` — inventário exaustivo

Grep: `WorldKnowledgeMemory(` em todo o repo. **Produção: 3 construções.**

| # | Local | Flag | Notas |
|---|---|---|---|
| P1 | `service/core_service.py:981-985` (`_new_session`) | `True` (hard-coded) | Único ponto de produção que liga o flag. Chamado por `_experiments_create` (`:614`) e `_experiments_resume` (`:909`). |
| P2 | `examples/run_a_to_b_population.py:589-593` | ausente (`False`) | Fluxo direto; usa `chat_database_path` distinto (o que por si só inviabilizaria a adoção, `world_knowledge.py:156-162`); recusa diretório com dados (`:577-580`, `_memory_dir_has_data`). |
| P3 | `lab/storage_benchmark.py:52` | ausente (`False`) | Benchmark em diretório temporário (`tempfile.mkdtemp`, apagado no fim, `:100`); `options` só com `persistent_connection`/`synchronous` (`:40-43`). O `sqlite3.connect` direto em `:86` é só contagem de linhas após o fecho — leitura, não adoção. |

Nenhuma outra construção em `src/`: `lab/replay.py`, `lab/repository.py`,
`lab/observation.py`, `lab/benchmarks.py`, `lab/dashboard.py`,
`service/live_run.py` (só recebe a memória por parâmetro — `wire_chat`,
`:60,90,553`), `engine/population_runner.py` e `engine/episode.py` (só
atributo `world_knowledge_memory`, nunca constroem), `persistence/` (nenhuma
construção; `experiment_artifacts.py:193` só resolve o caminho
`memory/world-knowledge.sqlite3` para manifesto/métricas) não constroem
`WorldKnowledgeMemory`. Não há imports com alias (grep por
`import.*WorldKnowledgeMemory` fora da importação canónica: vazio).

**Testes:** ~90 construções em `tests/`, quase todas sem `experiment_id`
(bancos temporários novos). Só 5 testes passam o flag ou exercitam a adoção
via fluxo gerenciado — inventário completo no §3.3 do dossiê, **corrigido**
nesta fase (ver §7.2): o dossiê listava 4 e omitia o 5.º.

## 4. Todos os caminhos pelos quais um banco pode ganhar namespace ou ser adotado

Condição de disparo (provada pelo código, `world_knowledge.py:199-245`): a
adoção só acontece na **abertura** de um arquivo que já existe, sem carimbo
(`experiment_id` ausente em `world_knowledge_metadata`) e com histórico em
pelo menos uma de `cell_observations`, `collective_messages`,
`world_knowledge_operations`. O único write da adoção é o `INSERT` de
`:227-231`. Não há nenhum outro ponto de escrita de `experiment_id` em
`world_knowledge_metadata` no repo (grep confirma: só `:227-231` e a
inicialização de `schema_version` em `_initialize`).

### 4.1 Caminhos de adoção (o bypass dispara)

| # | Caminho | Como o banco chega a `runs/<exp>/world-knowledge.sqlite3` | Dispara hoje? |
|---|---|---|---|
| A1 | `experiments.create` via `CoreService.handle` → `_experiments_create` (`:586-618`) → `_new_session` (`:614`) | Banco pré-semeado manualmente (cópia de arquivo, `sqlite3`, outro fluxo) antes do create; o manifesto do experimento **não** pode existir (`repository.create_experiment` levanta `FileExistsError` se `experiments/<id>/` existir — `lab/repository.py:45-46`) | **Sim — provado pela sonda B do dossiê (§5) e pelo teste do módulo 00-26 (§7.2).** É o caminho que a premissa antiga excluía. |
| A2 | `experiments.resume` via `handle` → `_experiments_resume` (`:851-914`) → `_new_session` (`:909`) | Banco legado no `runs/<id>/` de um experimento cujo manifesto existe (ex.: criado por versão anterior do `CoreService` sem marcador, ou copiado para lá) | **Sim** — mesmo `_new_session`, mesmo flag. Caminho de maior risco de compatibilidade; sem teste dedicado de resume-com-legado (o teste do 00-26 cobre resume **após** adoção pelo create, não resume direto sobre legado). |
| A3 | Abertura direta de `WorldKnowledgeMemory` com o flag | Qualquer chamador que passe `allow_legacy_namespace_adoption=True` | **Sim, em princípio** — mas nenhum chamador de produção o faz excepto o `CoreService` (P1). Em `src/`, só testes passam `True`. |
| A4 | Reabertura da **mesma sessão** / novo `CoreService` sobre banco já adotado | Banco já carimbado pelo próprio experimento | Não é adoção: o carimbo já é o do experimento (`INSERT ... ON CONFLICT DO NOTHING`, re-leitura confirma). Comportamento preservado pelo fecho. |

### 4.2 Não-caminhos (verificados, não assumidos)

| # | Candidato | Veredicto |
|---|---|---|
| N1 | `ProjectBackup.create/restore` (`persistence/backup.py`) | **Não é caminho.** `create` só inclui `_DEFAULT_DIRECTORIES` (`:17-20`: `phases`, `generations`, `knowledge`, `experiments`, `checkpoints`, `prefabs`, `templates`, `.neural_link_game`) — `runs/` não está incluído. `restore` valida cada caminho com `_validate_archive_path` (`:263-269`): `path.parts[0]` tem de estar em `_DEFAULT_DIRECTORIES`; um backup com `runs/...` é rejeitado em `inspect` antes de restaurar. `restore` com `overwrite=False` recusa ainda sobrescrever arquivo existente (`:196-197`). |
| N2 | `PortableBundleManager` export/import (`distribution/portable.py`) | **Não é caminho.** `_BUNDLE_ROOTS = {"phases", "experiments", "generations", "knowledge", "checkpoints"}` (`:32`); `runs/` não é exportável (`export_project`, `:44-130`) nem importável (`_safe_archive_path` rejeita raiz fora do conjunto, `:371-381`). Arquivos extra só podem ir para `knowledge/external/` (`:119-121`). |
| N3 | `ProjectUpdateManager.restore_backup_to_new_project` / `apply_migrations` (`distribution/update.py`) | **Não é caminho.** Delega em `ProjectBackup.restore` (N1); `apply_migrations` migra documentos de projeto, sem tocar em `world-knowledge.sqlite3` (grep: 0 ocorrências). |
| N4 | `ExperimentArtifacts.finalize` / `collect_persistence_metrics` (`persistence/experiment_artifacts.py`) | **Não é caminho.** Só lê hashes/métricas e escreve `manifest.json` em diretório de saída; copia o banco para `memory/world-knowledge.sqlite3` **no diretório de artefatos** (`:323`), nunca para `runs/<exp>/`. Não constrói `WorldKnowledgeMemory`. |
| N5 | `lab/legacy_redaction.py` (módulo 38) | **Não é caminho.** Migra ficheiros de episódio JSON para `_legacy_restricted/` + visão redigida; não toca em SQLite nem no flag; não é chamada por nenhum fluxo. |
| N6 | Leitura direta por SQLite (`examples/render_spatial_map.py:19,108`, `persistence/integrity.py:103`, `lab/storage_benchmark.py:86`) | **Não é caminho.** Abertura `mode=ro` (somente leitura) ou contagem após fecho; nenhuma escrita de metadata, nenhum carimbo. |
| N7 | `experiments.replay` / `observability.run_replay` (`lab/observability.py:321`, `lab/replay.py`) | **Não é caminho.** Reexecuta episódio gravado via `EpisodeReplay`; não constrói `WorldKnowledgeMemory` nem abre `world-knowledge.sqlite3`. |
| N8 | `experiments.delete` (`core_service.py:925-940`) | **Não é caminho de adoção** — remove `runs/<id>/` inteiro (`shutil.rmtree`, `:939`); um create posterior com o mesmo id começa limpo. |
| N9 | Cópia manual de arquivo para `runs/<exp>/world-knowledge.sqlite3` | **É o gesto que alimenta A1/A2, não um caminho próprio.** Qualquer arquivo colocado nesse caminho (cópia, `sqlite3`, `cp`) é adotado na abertura gerenciada seguinte se tiver histórico sem carimbo. É por isso que a "barreira do diretório" não é verificação de proveniência (§6). |

**Conclusão da enumeração:** depois de remover o flag do `CoreService`
(D-B1) e o parâmetro do `WorldKnowledgeMemory` (D-B2), **não resta nenhum
caminho de adoção em `src/`**: A1 e A2 passam a recusar (a guarda de
`world_knowledge.py:222` volta a valer); A3 deixa de existir (o parâmetro
some); A4 não é adoção. Os não-caminhos N1–N8 não escrevem namespace e não
precisam de alteração. A prova de ausência de bypass alternativo na Fase C
é, por isso, um grep + 2 testes de API (ver §8.5).

## 5. Os fluxos gerenciados completos

### 5.1 `experiments.create` (`core_service.py:586-618`)

1. `_experiment_id(params)`; recusa se o experimento já está ativo
   (`:588-589`).
2. Carrega a fase (`:595`); `_build_coordinator` (`:602-606`) — cria
   `runs/<id>/` e os demais bancos; **aqui o `CollectiveMemory` já falha
   fechado sobre banco legado com histórico** (§2.4).
3. Cria a população; `coordinator.start_experiment` (`:611-613`) — recusa se
   o manifesto `experiments/<id>/` já existe (`FileExistsError`,
   `lab/repository.py:45-46`).
4. `_new_session` (`:614`) → `WorldKnowledgeMemory(runs/<id>/world-knowledge.sqlite3,
   experiment_id=..., allow_legacy_namespace_adoption=True)` (`:981-985`).
   **Se o arquivo foi pré-semeado com histórico sem carimbo, a adoção
   acontece aqui, na criação — não na retomada.**
5. `configure_message_lifecycle` com arquivador no depósito (`:991-994`).

Pré-condição do bypass em create: manifesto ausente **e** arquivo
pré-existente com histórico sem carimbo. A sonda B do dossiê (§5) executou
exactamente este gesto e o create devolveu `ok=True` com o carimbo
`exp-novo` gravado.

### 5.2 `experiments.resume` (`core_service.py:851-914`)

1. Recusa se já ativo (`:854-855`); lê o manifesto — tem de existir
   (`read_manifest`, `:856`).
2. `_build_coordinator` (`:881-884`) — mesma falha fechada do
   `CollectiveMemory` antes de `_new_session`.
3. Restaura a população: `lifecycle-state.json` (pickle, `:885-897`) ou
   `coordinator.restore_interrupted_run` (`:898`) ou
   `_restore_latest_checkpoint` (`:900`, `:1021-1031` — restaura **só** a
   população a partir de checkpoint de geração; **não toca** em
   `world-knowledge.sqlite3`).
4. `_new_session` (`:909`) — mesmo flag, mesma adoção se o banco for legado
   com histórico.

### 5.3 Superfície de erro

`handle`/`handle_json` (`core_service.py:173-200`) capturam qualquer exceção
e devolvem `{"ok": False, "error": {"type": ..., "message": ...}}` — o
`ValueError` da guarda chega ao chamador como resposta JSON, não como
exceção. `android_entry.py` expõe o mesmo `handle` por JSON. Não há parâmetro
de API, configuração ou variável de ambiente que desligue o flag (o valor é
um literal em `:984`).

### 5.4 Criação/abertura/recuperação dos bancos SQLite

- Quem cria o arquivo: o construtor de cada memória (`WorldKnowledgeMemory.__init__`
  cria o diretório-pai, `:164-165`, e `sqlite3.connect` em `_open`, `:255-258`,
  cria o arquivo; `_initialize`, `:840-902`, cria as tabelas com
  `CREATE TABLE IF NOT EXISTS` e garante `schema_version`).
- Quem verifica o namespace: `_ensure_experiment_namespace`, chamado no fim
  do `__init__` (`:192-195`) — **depois** de `_initialize()` preservar os
  dados antigos intactos. A verificação é por abertura, não por criação: um
  banco novo (arquivo inexistente) nunca dispara a guarda.
- Ordem das operações em `_new_session`: `run_root.mkdir` → construtor
  (cria/verifica) → `configure_message_lifecycle`. Não há passo de migração,
  cópia de segurança, quarentena ou log antes da adoção.

## 6. Resolução da divergência documental

### 6.1 O que cada documento diz

| Documento | Posição | Texto |
|---|---|---|
| `audit-notes/module-00-05-memory-experiment-isolation.md:7` | **Regra, sem exceção** | "Não é permitido anexar uma identidade retroativamente a um banco legado que já tenha histórico no heritage ou slots individuais." Exceções documentadas: nenhuma. |
| `audit-notes/module-00-06-memory-access-namespace.md:13` | **Regra, sem exceção** | "rejeita anexar identidade retroativamente a banco legado com histórico;" (extensão ao `WorldKnowledgeMemory`). |
| `audit-notes/musa-comparative-findings-2026-12-08/module-36-cross-experiment-memory.md:76` | **Regra, sem exceção** (formulação mais recente) | "histórico legado não ganha namespace retroativamente;" |
| Código: `experiment_namespace.py:58-63`, `world_knowledge.py:222-226`, `population_memory.py:720-724` | **Regra, sem exceção** | A guarda do helper partilhado **não tem parâmetro de exceção**; a rejeição é incondicional com histórico. |
| `audit-notes/module-00-26-managed-world-knowledge-experiment-namespace.md:17` | **Exceção** | "A chamada gerenciada ativa `allow_legacy_namespace_adoption=True` apenas para o banco único em `runs/<experiment_id>/world-knowledge.sqlite3`. A identidade vem do contexto canônico do serviço, não do conteúdo arbitrário da memória." + "a correção precisou distinguir essa migração confiável e aditiva dos usos standalone ou externos que não têm o mesmo contexto canônico." |
| `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md:568` (§10, módulo 0.26) | **Exceção** | "o serviço usa um opt-in restrito de adoção do legado no arquivo único `runs/<experiment_id>/world-knowledge.sqlite3`." O plano **não regista a F3.17 como problema** (divergência D5, `consolidacao-04-integracao-manus-musa.md:175`; decisão D-1, `:223`, pendente, de maior prioridade). |
| `audit-notes/consolidation-2026-12-08/RELATORIO-FINAL-AUDITORIA-COMPARATIVA.md:169,218` | **Regressão, recomendação P0** | F3.17 definida como regressão; "Remover `allow_legacy_namespace_adoption=True` do `CoreService` ou documentá-la como migração explícita com teste de contaminação — não como flag silenciosa no caminho gerenciado." |
| `audit-notes/consolidation-2026-12-08/03-autonomia-planejamento-generalizacao.md:270-278` | **Regressão** | "sem que o módulo correspondente (00-26) ou o MASTER-PLAN justifiquem por que o `WorldKnowledgeMemory` do serviço merece a exceção que os outros bancos não têm." |
| `REGRAS_DO_PROJETO.md` | **Ausência** | Grep por `namespace`, `experiment_id`, `isolamento`: **0 ocorrências** (re-verificado neste HEAD). A regra não está no documento de regras do projeto. |

### 6.2 Veredicto: prevalece a regra sem exceção

**A versão A (regra sem exceção) prevalece; a versão B (exceção do 00-26 /
MASTER-PLAN) é rejeitada como justificação, pelos seguintes motivos,
todos verificados no código:**

1. **A restrição alegada não é verificada pelo código.** "Apenas para bancos
   gerenciados anteriormente" não é testável: `_ensure_experiment_namespace`
   (`world_knowledge.py:201-242`) não distingue um banco criado por uma
   versão anterior do `CoreService` de qualquer outro banco legado sem
   marcador colocado em `runs/<exp>/world-knowledge.sqlite3`. A única
   barreira é o caminho do diretório — e o caminho é um facto de colocação
   de arquivo, não uma prova de proveniência (ver N9, §4.2). Um banco
   copiado de outro experimento para esse caminho é adotado da mesma forma.
2. **A alegação "apenas acrescenta o marcador, sem misturar" omite o efeito
   de leitura.** É literalmente verdadeira sobre a escrita, mas o histórico
   antigo passa a ser servido como conhecimento do novo experimento (provado
   pelo teste PINNED e reproduzido pela sonda B). O 00-26 não menciona
   contaminação entre experimentos nem regista a exceção como risco.
3. **Nenhum dos dois documentos justifica a assimetria.** Por que o
   `WorldKnowledgeMemory` merece a exceção que `CollectiveMemory`,
   `PopulationMemoryManager` e `CollectiveExperienceDeposit` não têm? O
   00-26 e o MASTER-PLAN não respondem — e a assimetria é ainda interna ao
   fluxo gerenciado (§2.4): o `CollectiveMemory` do mesmo `_new_session`
   já falha fechado na mesma condição.
4. **A exceção nunca foi uma decisão do usuário.** A recomendação P0 da
   auditoria comparativa e a decisão D-1 (pendente, maior prioridade)
   mantêm o fecho como decisão pendente; o usuário agora a autorizou com
   esta missão de correção definitiva. O 00-26 registou a adoção como
   comportamento desejado no seu teste de regressão — esse teste é um dos
   5 a inverter na Fase C (§8.4), não uma autoridade que sobreviva ao fecho.
5. **A política aditiva original não exige a exceção.** O módulo 00-05
   permite **usar** bancos legados sem identidade (chamadas sem
   `experiment_id` continuam funcionando); só proíbe **anexar-lhes uma
   identidade retroativamente** com histórico. A justificação do 00-26
   ("não bloquear bancos gerenciados anteriormente") confunde as duas
   metades: o que a regra exige para esses bancos é usá-los sem identidade
   ou isolá-los — não re-etiquetá-los.

**Consequências documentais (para as fases C/H, não feitas aqui):**
registar a regra em `REGRAS_DO_PROJETO.md`; anotar o módulo 00-26 e o
MASTER-PLAN §568 com a resolução (a exceção foi removida; a divergência D5
e a decisão D-1 ficam resolvidas pelo fecho); manter a formulação da regra
do módulo 36 como a canónica mais recente. **"Invariante 3"** (invocado em
`03-autonomia-planejamento-generalizacao.md:276`) continua sem definição
localizada — não foi encontrado em nenhum documento pesquisado; regista-se
como lacuna persistente, sem afirmar equivalência com o item F2-13
("Isolamento entre experimentos", status PARCIAL).

## 7. Correção da premissa do dossiê

### 7.1 Correção 1 — o bypass NÃO é exclusivo de retomada (antes/depois)

**Antes (premissa incorreta, presente no dossiê e nas auditorias citadas):**
o bypass "só dispara em reuso/retomada" / "só é relevante no caso de
reuso/retomada" / "ativo apenas em reuso/retomada".

**Depois (condição real, provada pelo código e pela reprodução):**
o bypass dispara em **qualquer abertura gerenciada de um banco pré-existente
sem carimbo e com histórico** — `experiments.create` (banco pré-semeado em
`runs/<exp-novo>/world-knowledge.sqlite3`, provado pela sonda B do dossiê,
§5, e pelo teste do módulo 00-26, §7.2) **e** `experiments.resume`. A
condição de disparo é o **estado do arquivo no momento da abertura**
(pré-existente + sem carimbo + com histórico), não o verbo da API. "Execuções
novas com diretório novo" continuam inertes — essa metade da premissa estava
correta e mantém-se.

**Porque a formulação antiga era enganadora:** "reuso/retomada" foi lido
como "só quando se retoma", mas `experiments.create` sobre um diretório
pré-semeado é também reuso do arquivo — e é o gesto mais fácil de executar
por acidente (basta um arquivo copiado para `runs/<exp>/` antes do create).
A sonda B já provava isto no dossiê (§5.2c: "o bypass acontece no fluxo
gerenciado real (`experiments.create` → `_new_session` → flag `True`)"),
mas as secções de síntese (§6.1 F3, §6.4 C) e de contrato (§9) mantinham a
formulação restritiva, contradizendo a própria evidência do dossiê.

**Locais corrigidos nesta fase:**
- `F3-17-DOSSIE.md` §6.1 F3 e §6.4 C: "só dispara em reuso/retomada" →
  condição real (create + resume, qualquer abertura gerenciada de banco
  pré-existente sem carimbo com histórico).
- `F3-17-DOSSIE.md` §1.3: a citação da consolidação-04 ("alcance do bypass
  restrito a reuso/retomada") mantida como citação, com anotação de que a
  formulação é imprecisa.
- `evidencia-contrato.md` §4.3 (citação da consolidação-04) e §9: mesma
  anotação/correção.
- Nova secção §9 no `F3-17-DOSSIE.md` com o antes/depois explícito (esta
  secção, replicada no dossiê).

### 7.2 Correção 2 — o dossiê errou o inventário de testes: HÁ um teste commitado que exercita o flag via `CoreService`

**Antes (afirmação incorreta do dossiê):** "Nenhum teste commitado exercita
o flag via `CoreService`" (`F3-17-DOSSIE.md` §3.3.1; repetido em
`evidencia-testes-reproducao.md` §5.1) e "Não existe teste que exercite
`allow_legacy_namespace_adoption=True` no caminho do `CoreService` com
banco legado contaminado" (citação da comparativa,
`03-autonomia-planejamento-generalizacao.md:282`, reproduzida em
`evidencia-contrato.md` §4.2 e `evidencia-testes-reproducao.md` §1.1).

**Depois (facto verificado nesta fase, por leitura e execução):** existe —
`tests/test_core_service.py:215`,
`test_managed_world_knowledge_adopts_legacy_history_and_reopens_in_namespace`
(o teste de regressão do módulo 00-26):

1. Cria um banco legado sem `experiment_id` em
   `runs/world-knowledge-exp-a/world-knowledge.sqlite3` e publica uma
   mensagem (`legacy-map` / `legacy-agent`, payload `{"finding": "must survive"}`).
2. Chama `experiments.create` via `CoreService.handle` e **afirma** que a
   mensagem legada sobrevive legível (`read_messages` devolve o id) e que o
   carimbo `experiment_id` foi gravado (SQL direto).
3. Executa `experiments.run_generation`, fecha, cria novo `CoreService` e
   chama `experiments.resume`, afirmando novamente identidade e mensagem
   preservadas.

Executado nesta fase no ambiente localizado: **1 passed em 1,40 s**
(`~/workspace/nlg-musa-venv/bin/pytest`, `PYTHONPATH=src`). Ou seja, o
bypass gerenciado não só existe como está **consagrado como comportamento
desejado** por um teste da suíte — e é precisamente o teste que a Fase C
tem de inverter (não um teste novo a criar do zero). A sonda B do dossiê
era, portanto, uma duplicação em `/tmp` de um gesto que a suíte já cobre —
a lacuna real não é a ausência de teste do caminho gerenciado, mas a
**ausência de teste de `experiments.resume` direto sobre banco legado**
(resume sem create prévio que adote) e a **ausência de teste de
contaminação** (a jusante, em indivíduos/decisão/pontuação).

**Locais corrigidos nesta fase:**
- `F3-17-DOSSIE.md` §3.1 (tabela: 4 → 5 testes) e §3.3.1: inventário e
  lacuna corrigidos; §6.2 item 5: "acrescentar o teste de create" →
  "inverter o teste do 00-26 (create) e acrescentar o teste de resume
  direto sobre legado".
- `evidencia-testes-reproducao.md` §1.1 e §5.1: mesma correção.
- `evidencia-contrato.md` §4.2: a citação da comparativa anotada como
  refutada pelo teste do 00-26.

### 7.3 O que NÃO muda com estas correções

- A regra violada, o ponto da violação (`core_service.py:984`), o mecanismo
  (único `INSERT`, §2.5 do dossiê), os limites do bypass (banco já carimbado
  recusado mesmo com o flag) e a ausência de teste de contaminação mantêm-se
  exactamente como documentados. As correções apertam o âmbito (create
  incluído) e o inventário de testes (5.º teste encontrado); não alteram
  nenhuma outra conclusão do dossiê.

## 8. Desenho da correção (a implementar na Fase C)

### 8.1 Decisões de desenho

| # | Decisão | Justificação |
|---|---|---|
| D-B1 | Remover `allow_legacy_namespace_adoption=True` de `CoreService._new_session` (`core_service.py:981-985`) — a construção passa a ser `WorldKnowledgeMemory(run_root / "world-knowledge.sqlite3", experiment_id=experiment_id)`. | É o ponto da violação; é a recomendação P0 da auditoria comparativa. Sem isto, nada mais fecha. |
| D-B2 | **Remover o parâmetro `allow_legacy_namespace_adoption` do `WorldKnowledgeMemory` por completo** — assinatura (`world_knowledge.py:130`), validações (`:134-136`, `:156-162`), atributo (`:163`) e a condição em `:222`, que passa a rejeição incondicional: `if has_history: raise ValueError(...)`. | Com D-B1, o parâmetro fica sem nenhum chamador legítimo. Mantê-lo é manter a superfície de bypass: uma linha em qualquer chamador futuro reabre a F3.17 silenciosamente. O helper partilhado (`experiment_namespace.py`) e os bancos-irmãos já aplicam a regra sem exceção — o `WorldKnowledgeMemory` alinha-se com eles. Quebra de compatibilidade externa: só código fora do repo que passasse o kwarg (keyword-only); nenhum conhecido; os 3 chamadores de produção em repo estão enumerados (§3). |
| D-B3 | **Sem migração explícita nesta correção: apenas rejeição com erro claro + instrução.** Não construir ferramenta de migração agora. | (a) A proveniência é **inverificável por desenho**: um banco sem carimbo não carrega marcador, manifesto ou log que distinga "criado por versão anterior do `CoreService` para este exp" de "copiado de outro experimento". Qualquer migração "explícita" apenas deslocaria a mesma confiança não verificada para um comando de operador — não a resolveria. (b) **Não existe inventário de bancos afectados**: `runs/` não está no repo (nem no `.gitignore` — é artefacto local de execução); nenhum run de produção conhecido depende da adoção silenciosa. O risco de compatibilidade é hipotético; o risco de contaminação é provado. (c) Os bancos-irmãos já falham fechado na mesma condição, no mesmo fluxo (§2.4) — a consistência exige o mesmo aqui. (d) A rejeição **não destrói dados**: o arquivo original fica intacto; o operador pode copiá-lo para fora, inspeccioná-lo ou apagar `runs/<id>/world-knowledge.sqlite3` para começar limpo. |
| D-B4 | A mensagem de erro ganha remediação, mantendo o prefixo estável. | A mensagem canónica ("Banco legado com histórico não pode receber experiment_id retroativamente; use um banco isolado.") é citada em documentos e casada por testes (`match="retroativamente"`). Fase C: manter o prefixo e acrescentar a instrução (caminho do arquivo + as duas opções: mover o banco para fora de `runs/<id>/` ou apagá-lo para começar limpo). Os testes passam a casar o prefixo. |
| D-B5 | Se o usuário identificar depois runs legados reais a preservar, a migração será um passo separado, deliberado, com o contrato do §8.3 — nunca automática, nunca no fluxo gerenciado. | Preserva a porta sem reabrir o bypass: a decisão fica registada, mas o trabalho só se faz com evidência de necessidade. |

### 8.2 Matriz de comportamento por caso (após o fecho)

`_new_session` é o único ponto de abertura gerenciada; create e resume
partilham a matriz. A ordem de avaliação em `_ensure_experiment_namespace`:
carimbo divergente → (sem carimbo + `experiment_id`) → histórico → carimbo.

| Estado do banco `runs/<exp>/world-knowledge.sqlite3` | `experiments.create` | `experiments.resume` |
|---|---|---|
| Inexistente | Cria novo, carimba com o `experiment_id` — sem alteração | Manifesto existe mas banco ausente: cria novo e carimba — sem alteração (a retomada não depende do banco pré-existir) |
| Carimbado com o **mesmo** experimento | Reabre normalmente (`ON CONFLICT DO NOTHING`, re-leitura confirma) — sem alteração | Idem — sem alteração. É o caso da retomada legítima: **nenhuma perda de dados** |
| Carimbado com **outro** experimento | `ValueError` "já pertence a outro experimento" — sem alteração (já recusado mesmo com o flag) | Idem — sem alteração |
| Legado **sem histórico** (tabelas vazias) | Adota (carimba) — sem alteração; política aditiva preservada (módulo 00-05) | Idem — sem alteração |
| Legado **com histórico**, sem carimbo | **`ValueError` "não pode receber experiment_id retroativamente; use um banco isolado." + instrução (D-B4)** — antes: adoção silenciosa | **Idem** — antes: adoção silenciosa |

**Retomada legítima preservada:** um experimento criado e executado pelo
`CoreService` actual já tem o banco carimbado com o seu `experiment_id`
(o create carimba na primeira abertura); a retomada reabre o mesmo carimbo
e não é afectada. A única retomada que passa a falhar é a de um run cujo
banco nunca foi carimbado e tem histórico — isto é, exactamente o caso que
a regra proíbe. Não há inventário de tais runs no repo; se existirem em
projectos locais, o erro instrui o operador (D-B4) e a migração do §8.3
fica disponível como passo posterior.

**Precedência de erros em create:** `_build_coordinator` corre antes de
`_new_session`; um `collective.sqlite3` legado com histórico faz a criação
falhar primeiro, com a mensagem do helper partilhado. A Fase C deve
preservar esta ordem (não reordenar as construções).

### 8.3 Contrato da migração explícita futura (se o usuário a pedir depois)

Não a construir agora (D-B3), mas o contrato fica definido para que a Fase C
não tenha de o inventar e para que uma eventual migração não reintroduza o
bypass:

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
7. **Teste de contaminação** associado, se a migração for adoptada como
   caminho suportado (requisito da recomendação P0).

### 8.4 Testes a inverter / criar na Fase C

| # | Teste | Acção na Fase C |
|---|---|---|
| T1 | `tests/test_fase_g_validacao_integrada.py:1062` `test_f317_legacy_namespace_adoption_bypass_still_open_PINNED` | **Inverter** (o próprio docstring o exige): a abertura COM flag deixa de existir; a reabertura de legado com histórico com `experiment_id` novo passa a ser recusada; o limite (banco carimbado recusado) mantém-se. Renomear (deixa de ser PINNED do bypass aberto). |
| T2 | `tests/test_world_knowledge_round.py:313` `test_legacy_world_knowledge_history_requires_explicit_adoption` | **Inverter**: a adoção com o flag passa a ser recusada (`ValueError`, `match="retroativamente"`); a verificação do carimbo persistido passa a afirmar que **não** há carimbo. |
| T3 | `tests/test_world_knowledge_round.py:346` `test_legacy_namespace_adoption_requires_explicit_single_database_context` | **Remover/reescrever**: testa guardas de um parâmetro que deixa de existir (D-B2). Substituir por teste de que o construtor já não aceita o kwarg (`TypeError`) ou eliminar. |
| T4 | `tests/test_core_service.py:215` `test_managed_world_knowledge_adopts_legacy_history_and_reopens_in_namespace` | **Inverter** (achado da Fase B, §7.2): `experiments.create` sobre banco legado pré-semeado passa a devolver `{"ok": False, "error": {"type": "ValueError", ...}}` e o banco fica sem carimbo; `experiments.resume` idem. O gesto do teste (pré-semear + create + resume) é reutilizado — só as asserções mudam. |
| T5 | **Novo:** `experiments.resume` directo sobre banco legado | O caminho de maior risco (§4.1 A2) não tem teste dedicado: manifesto existe, banco legado com histórico sem carimbo, resume directo → `ok: False` + `ValueError`. (O T4 cobre resume **após** create; T5 cobre resume sem create prévio.) |
| T6 | **Novo:** `experiments.create` com banco legado pré-semeado (gesto da sonda B) | Coberto pela inversão do T4; se o T4 for reestruturado, manter este gesto como teste próprio. |
| T7 | **Delimitar:** teste de contaminação | Continuar sem prova de contaminação a jusante (legibilidade ≠ uso por indivíduos). Fase C: ou acrescenta o teste (indivíduo do novo experimento recebe ou não o conhecimento adotado na decisão/pontuação) ou regista explicitamente a delimitação. Não declarar contaminação provada sem ele. |
| T8 | Testes que **não** mudam | `test_world_knowledge_round.py:303` (namespace imposto na reabertura), `test_musa_cross_experiment_memory.py:82` (legado não ganha namespace), e os testes de reabertura do mesmo experimento. |

### 8.5 Como será comprovada a ausência de bypass alternativo (Fase C)

1. `grep -rn "allow_legacy_namespace_adoption" src/` → **0 ocorrências**
   (o nome some do código de produção).
2. `grep -rn "WorldKnowledgeMemory(" src/` → exactamente 3 construções
   (§3), nenhuma com adoção; a do `CoreService` sem o kwarg.
3. T4 + T5 + T6 verdes (create e resume recusam legado com histórico).
4. Suíte completa verde (2.962 testes na Fase G; a Fase C roda-a e regista
   o número final).
5. `git diff` da Fase C revisto: só `world_knowledge.py`,
   `core_service.py`, testes e documentação — nenhum outro ponto de escrita
   de `experiment_id` em `world_knowledge_metadata` (o único é
   `world_knowledge.py:227-231`, que a Fase C mantém para o caso sem
   histórico).

## 9. Ambiente de testes localizado (D-3 da Fase A — resolvida)

- **Ambiente:** `~/workspace/nlg-musa-venv/bin/pytest` — **pytest 9.2.0,
  Python 3.12.3**, o mesmo usado no relatório da Fase G e no dossiê
  (`PYTHONPATH=src`). Localizado por inspecção de `~/workspace/`:
  `nlg-musa-venv/` existe com `bin/pytest`; `python3 -m pytest` do sistema
  continua sem pytest (confirmado: `No module named pytest`).
- **Validação executada nesta fase, neste worktree (HEAD `f7201aa1`):**
  os 4 testes de namespace passaram — `4 passed in 1.51s` — e o teste de
  regressão do módulo 00-26 passou — `1 passed in 1.40s`. `git status`
  limpo após as execuções (os testes usam `tmp_path`; nenhum arquivo do
  repo foi alterado).
- **Worktrees anteriores:** `~/workspace/nlg-musa-worktree` e
  `~/workspace/nlg-experimento-12x12` existem (checkouts antigos, não
  usados aqui); `~/.venv` não existe.
- **Não é bloqueio:** a Fase C pode correr a suíte completa neste ambiente.
  Registo para a Fase C: a suíte completa (2.962 testes, ~626 s segundo a
  Fase G) **não** foi rodada nesta fase — fora do âmbito de uma fase de
  investigação documental.

## 10. Limitações e riscos

1. **Contaminação histórica não delimitada por execução.** O fecho impede
   adoções futuras; não desfaz adoções já ocorridas nem prova que nenhuma
   ocorreu em runs anteriores — não há log do caminho (§2.5 do dossiê).
   Sem teste de contaminação (T7), o fecho prova "a porta fechou", não
   "nada passou por ela antes".
2. **Inventário de runs legados desconhecido.** `runs/` é artefacto local,
   fora do repo. Se existirem projectos locais com bancos gerenciados
   anteriores sem marcador e com histórico, o primeiro create/resume após
   o fecho falha com `ValueError` — comportamento correcto pela regra, mas
   uma quebra de compatibilidade para quem dependia da adoção silenciosa.
   A mensagem com remediação (D-B4) e o contrato de migração (§8.3) são as
   mitigações; não há como inventariar esses bancos a partir do repo.
3. **"Invariante 3" sem definição localizada** (§6.2) e **F2-13 continua
   PARCIAL** — o fecho da F3.17 não fecha o item F2-13 por si só.
4. **Segredo semântico cooperativo contra codificador adaptativo** continua
   não provado (limite herdado, fora do âmbito da F3.17).
5. **Decisão D-1 / divergência D5** ficam resolvidas pelo fecho em si, mas
   o registo no MASTER-PLAN e no módulo 00-26 é trabalho documental das
   fases C/H, não desta fase.
6. **Âmbito do fecho:** só `WorldKnowledgeMemory`. Os outros bancos já
   estavam fechados; nenhuma outra válvula `allow_legacy*` em
   `persistence/` (`experience_repository.py:210`,
   `generation_checkpoint_repository.py:30`,
   `individual_repository.py:23`) é este flag — são escapes de leitura
   explícita de registos legados, com padrão `False`, e o `CoreService`
   não os liga.

## 11. Checklist para a Fase C (implementação)

- [ ] D-B1: remover o flag de `_new_session` (`core_service.py:984`).
- [ ] D-B2: remover o parâmetro do `WorldKnowledgeMemory` (`world_knowledge.py:130,134-136,156-163,222`).
- [ ] D-B4: mensagem de erro com remediação, prefixo estável.
- [ ] T1–T4: inverter os 4 testes existentes (PINNED, round :313, round :346,
      core_service :215).
- [ ] T5–T6: acrescentar resume directo sobre legado (+ create pré-semeado
      se não ficar coberto por T4).
- [ ] T7: teste de contaminação ou delimitação explícita.
- [ ] T8: confirmar que os testes da regra (:303, módulo 36) não mudam.
- [ ] Provas do §8.5 (grep zero, 3 construções, suíte completa).
- [ ] Documentação: regra em `REGRAS_DO_PROJETO.md`; anotação no módulo
      00-26 e no MASTER-PLAN §568 (D5/D-1 resolvidas); actualizar
      `docs/forense-12x12/fase-G-validacao-integrada.md` §5 se referir o
      bypass como aberto.
- [ ] Commit + push pela procedimento de snapshot (ver Fase A §8); cartão
      de aprovação por push; sem merge à main sem autorização explícita.

## 12. Conclusão

**A Fase C pode começar.** A investigação está completa: todos os caminhos
de adoção foram enumerados (A1–A4; N1–N9 verificados como não-caminhos), a
divergência documental foi resolvida a favor da regra sem exceção, a
premissa do dossiê foi corrigida em dois pontos materiais (o bypass também
acontece em `experiments.create`; existe um 5.º teste que exercita o flag
via `CoreService`), o desenho da correção está decidido (remover o flag do
`CoreService` **e** o parâmetro do `WorldKnowledgeMemory`; rejeição apenas,
sem migração automática; matriz de comportamento e provas de ausência de
bypass alternativo definidas) e o ambiente de testes foi localizado e
validado. Nenhum código de produção foi alterado nesta fase.
