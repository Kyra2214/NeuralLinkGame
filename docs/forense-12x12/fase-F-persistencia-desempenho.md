# Fase F — Persistência e Desempenho (missão pós-forense 12×12)

**Data:** 2026-12-09 · **Branch:** `fix/forense-12x12-implementacao-2026-12-09` ·
**Base:** Fase E (`bc6c2fb6`) · **Repositório:** Kyra2214/NeuralLinkGame

Esta fase trata do que o experimento 12×12 PERDEU e do que o fez
DEMORAR: a memória coletiva SQLite e o `run.log` viviam em tmpfs e
desapareceram com ele — com eles, a composição das 1.071 descobertas,
os claims órfãos, os candidatos nunca validados, o isolamento por
`experiment_id` no banco real e qualquer recontagem por geração — e o
custo transacional do SQLite (3 conexões por relato de descoberta, sem
loteamento; `knowledge_version` O(N)/geração). Nada do que se perdeu
pode ser recuperado: não há fonte real desses dados, e este documento
não afirma o contrário. O que esta fase garante é que a perda não se
repete e que o custo medido cai sem sacrificar consistência.

## Estado das entregas

| Entrega | Estado |
|---|---|
| Conexão persistente + `round()` na `CollectiveMemory` (1 transação por tick) | Implementado / Testado / Validado em integração |
| `CollectiveMemory` incluída no loteamento de `PopulationRunner.step_all` | Implementado / Testado / Validado em integração |
| `knowledge_version` incremental O(1) | Implementado / Testado / Validado em integração |
| Marcação de claims em lote (`mark_rewards_applied`) | Implementado / Testado / Validado em integração |
| Deduplicação do payload da evidência (~3× → ~1× por evidência) | Implementado / Testado / Validado em integração |
| Índice em `validation_history(record_id)` | Implementado / Testado |
| `checkpoint()` do WAL + `table_counts()`/`database_size_bytes()`/`stats()` | Implementado / Testado |
| Artefatos duráveis: recusa de tmpfs + layout único + `finalize()` com manifesto | Implementado / Testado / Validado em integração |
| Guarda de durabilidade no exemplo `run_a_to_b_population.py` | Implementado / Testado |
| Re-run do experimento 12×12 completo | Pendente (fora do escopo desta fase; ver §8) |
| Recuperação dos artefatos perdidos do experimento 12×12 | Impossível — sem fonte (ver §1) |

## 1. Persistência — CAUSA RAIZ

**O que estava errado.** A investigação forense (RELATORIO-CONSOLIDADO
§2/§3, P1-4 e P3-2) registou a perda como facto, não como hipótese:

- `/tmp/nlg-12x12-memory` (tmpfs, ~800 MB) e `/tmp/nlg-12x12-run.log`
  não existem mais. O runner do experimento aceitava `--memory-dir` e
  o `results.json` regista `parameters.memory_dir =
  /tmp/nlg-12x12-memory` com a nota de que a memória foi para tmpfs
  "por amplificação de escrita".
- Com eles perderam-se: a composição das 1.071 descobertas por tipo, o
  número de claims órfãos, os candidatos nunca validados, o isolamento
  por `experiment_id` no banco real e as recontagens de validados por
  geração. A diversidade genética e a transmissão do vencedor ficaram
  NÃO VERIFICÁVEIS (os JSONs não guardam genomas, pais nem
  `diversity`); a trajetória por tick, a célula exata do travamento e a
  ordem temporal fina pós-teleporte também não foram persistidas.

**O que já existia e não foi usado.** A perda não foi falta de
infraestrutura — foi falta de ligação. O `CoreService` já construía
todos os repositórios sob `runs/<id>/` (durável, relativo à raiz do
projeto): `FileGenerationCheckpointRepository` (checkpoints com
`brain.to_dict()` + `parent_ids` + genealogia), `EpisodeMemoryRepository`
(trajetórias e eventos por episódio), `RunRecoveryJournal` (estado
temporal da rodada) e a `CollectiveMemory`. O runner do experimento
12×12 — que vive na branch do experimento e NÃO foi tocado nesta fase
— construiu o seu próprio coordenador só com a memória coletiva, em
`/tmp`, sem checkpoints, sem memória episódica e sem diário. Nenhum
desses quatro componentes é novo; o novo é o módulo que os constrói
juntos, no mesmo diretório durável, e recusa o tmpfs.

**O que NÃO foi recuperado.** Os dados perdidos não têm fonte: o banco
SQLite, o run.log, as trajetórias por tick e a genealogia da rodada
12×12 não existem em nenhum outro lugar (os JSONL guardam só
agregados por indivíduo). Nenhum número desta fase os reconstitui.

**Implementação (D-F1).** Novo módulo
`persistence/experiment_artifacts.py`:

- `filesystem_type()` / `is_ephemeral_filesystem()` — tipo do sistema
  de ficheiros via `/proc/mounts` (o ponto de montagem mais longo que
  contém o caminho); `None` quando não é determinável (sem
  `/proc/mounts`), caso em que não se pode provar que é efémero.
- `resolve_durable_directory()` — resolve, verifica e cria o
  diretório; recusa tmpfs/ramfs com `PersistenceError`, a menos que o
  operador declare explicitamente `allow_ephemeral=True` (e aceite a
  perda). `create=False` só valida, sem criar — para caminhos que só
  devem existir depois de todas as recusas.
- `ExperimentArtifacts` — layout único por experimento: `memory/`
  (`collective.sqlite3`, `world-knowledge.sqlite3`), `generations/`,
  `run_logs/`, `episodes/episode-memory.sqlite3`, `manifest.json`. Os
  construtores devolvem os mesmos repositórios do `CoreService`, sobre
  o mesmo diretório durável e verificado.
- `finalize()` — checkpoint do WAL (`PRAGMA wal_checkpoint(TRUNCATE)`)
  ANTES de qualquer leitura externa (sem ele, copiar o `.sqlite3`
  copia um banco incompleto, porque o conteúdo confirmado vive no
  `-wal`), fecho da memória, e `manifest.json` por publicação atómica
  (temporário + fsync + `os.replace` + fsync do diretório) com SHA-256
  e tamanhos dos ficheiros, contagens por tabela, `knowledge_version`,
  estatísticas de transações/rodadas e estado do diário. A ordem é
  deliberada e testada: a primeira leitura da versão (que escreve a
  linha guardada) corre ANTES do checkpoint, e o fecho corre ANTES de
  escrever o manifesto — senão o hash descreveria o ficheiro anterior
  à escrita.

**Mapa dado → casa durável (verificado no teste de integração).**

| Dado | Casa | Verificação |
|---|---|---|
| Memória coletiva (descobertas, evidências, validações) | `memory/collective.sqlite3` | reabertura após `finalize()` lê os registros validados |
| Claims (+ órfãos auditados) | tabelas `discovery_reward_claims` / `orphaned_reward_claims` no mesmo banco | `pending_rewards()` vazio após a geração; órfãos em `orphaned_rewards()` |
| Genealogia (`parent_ids`) | checkpoints `generations/generation-*.json` (`members[].parent_ids` + `genealogy`) | `load_latest()` devolve a população com os mesmos `member_id` e `parent_ids` |
| Genomas | checkpoints (`members[].brain`) | idem (cérebro serializado por membro) |
| Trajetórias e eventos | `episodes/episode-memory.sqlite3` (`individual_episodes`) | ≥ 1 linha por episódio terminado |
| Estado temporal | `run_logs/<id>.json` (diário: geração ativa, último checkpoint, `last_completed_generation`) | `read()` após 2 gerações |
| Reprodução | `manifest.json` + `knowledge_version` por geração | SHA-256 do banco == ficheiro em disco |

**Guarda no exemplo.** `examples/run_a_to_b_population.py` valida o
`--memory-dir` (e o diretório de saída, sem o criar) com
`resolve_durable_directory()` e ganhou o flag
`--allow-ephemeral-memory-dir`. O default já era durável
(`artifacts/<experimento>/memory`). No fim da rodada, faz checkpoint
do WAL e regista no `result.json` a `knowledge_version`, as contagens
por tabela, o tamanho do banco e as estatísticas da memória coletiva.
O `CoreService` NÃO ganhou a recusa: os seus testes usam
`tempfile.TemporaryDirectory()` (tmpfs) como raiz do projeto, e a raiz
é configurada pelo operador — a guarda vive no ponto onde um humano
escolhe um caminho (o CLI e o `ExperimentArtifacts`), não no serviço.

## 2. Loteamento SQLite — CAUSA RAIZ

**O que estava errado (forense módulo 09, CONFIRMADO).** Por relato de
descoberta, `Episode.report_discovery` pagava 3 conexões SQLite com
commit (`is_validated` → `classify_and_record` → `is_validated`,
`episode.py:2627-2660`; `_connection()` abria/comitava/fechava a cada
chamada): ~4.206 relatos/geração → ~12.600 commits/geração, ~265.000
no total, sem loteamento em nenhum ponto. Cada fechamento da ÚLTIMA
conexão fazia ainda o checkpoint do seu próprio WAL. Medido pela
forense em banco sintético: 3,4–5,0 ms por triplo em condições
moderadas (~19 s/geração), 27–35 ms sob contenção de CPU (~145
s/geração).

**O padrão já existia — incompleto.** `WorldKnowledgeMemory` já tem
`persistent_connection=True` (default), `round()` (SAVEPOINT por
operação, 1 commit por rodada, rollback da rodada em caso de exceção)
e `stats()` — e `PopulationRunner.step_all` já entra nas rodadas via
`_round_memories()`, com a docstring a prometer que "as gravações na
memória coletiva viram uma transação só". Só que `_round_memories()`
só recolhia `world_knowledge_memory`: a coletiva nunca entrava na
rodada. A promessa da docstring era falsa para a memória coletiva.

**Implementação (D-F2).** `memory/collective_memory.py`, seguindo o
desenho de `WorldKnowledgeMemory` (não um desenho novo):

- `persistent_connection: bool = True` (default, como a memória do
  mundo): UMA conexão por instância, `check_same_thread=False` (os
  workers partilham-na, serializados pelo `RLock` que já existia).
  `persistent_connection=False` restaura o modo anterior (uma conexão
  por operação) e existe para medir a diferença no mesmo código.
- `round()` reentrante: a rodada mais externa faz `BEGIN IMMEDIATE`
  na conexão partilhada; cada operação corre num SAVEPOINT (uma
  operação que falha desfaz só ela); a saída confirma tudo junto ou
  desfaz a rodada inteira em caso de exceção. Sem conexão persistente,
  a rodada é só contada e cada operação confirma na hora.
- `_connection()` reescrito sobre `_acquire()`: fora de uma rodada,
  uma transação por operação confirmada na saída (a durabilidade por
  operação NÃO muda); dentro de uma rodada, SAVEPOINT/RELEASE sem
  commit. Os `BEGIN IMMEDIATE` explícitos de `classify_and_record`,
  `set_validation` e `import_json` passaram a ser condicionais
  (`if not connection.in_transaction`), porque dentro de uma rodada a
  transação já está aberta.
- `PopulationRunner._round_memories()` passa a recolher também
  `collective_memory` (deduzida por identidade): cada `step_all`
  (um tick para todos os membros) é uma rodada da memória coletiva.
- Como todos os membros partilham a MESMA conexão, dentro da rodada
  cada relato enxerga as gravações dos outros membros do mesmo tick —
  a promoção por duas fontes funciona dentro da rodada exatamente como
  funcionava com commits por relato (testado: a segunda fonte valida
  dentro da mesma rodada). A única diferença é de durabilidade: uma
  queda no meio da rodada perde no máximo os relatos daquele tick,
  nunca uma geração inteira.
- `mark_rewards_applied(record_ids)` — uma só transação para todos os
  claims aplicados; o coordenador (`apply_pending_discovery_rewards`)
  passou a marcar no fim do ciclo em vez de uma conexão/commit por
  claim. O crédito já feito é idempotente (histórico, `ScoreTracker`
  e memória episódica deduzem por `record_id`), por isso um erro a
  meio do ciclo deixa os claims pendentes para a próxima tentativa sem
  duplo crédito.
- `stats()` / `reset_stats()` no mesmo formato de
  `WorldKnowledgeMemory.stats()` (totais, por rodada, última rodada):
  `connections_opened`, `operations`, `transactions`, `rollbacks`,
  `classifications`, `commit_seconds`, `db_seconds`.
- `close()` / `__enter__` / `__exit__`: fechar a última conexão faz o
  checkpoint do WAL.
- **O `synchronous` NÃO foi tocado** (continua FULL, o padrão do
  SQLite): nenhum enfraquecimento de consistência foi usado para
  ganhar desempenho. O ganho vem de menos conexões/commits, não de
  fsyncs mais fracos.

## 3. `knowledge_version` incremental — CAUSA RAIZ

**O que estava errado (forense módulo 09, CONFIRMADO).** A propriedade
era `sha256` da exportação INTEGRAL do acervo (`_export_json_raw`:
todas as descobertas + todas as evidências + históricos + claims),
paga 1× por geração em `begin_generation` (`coordinator.py:393`).
Medido: 0,60 s (banco vazio) → 8,82 s (88.332 linhas). Era o único
custo demonstradamente proporcional ao tamanho do banco.

**Implementação (D-F3).** Versão incremental, guardada em
`memory_metadata` (`knowledge_version`):

- Cada mutação encadeia `sha256(versão_anterior:mutação)` NA MESMA
  transação da mutação (`_bump_knowledge_version`): se a transação
  for desfeita, a versão volta com ela. Mutação aqui é
  `classify_and_record` (por relato), `set_validation`,
  `import_json` (só quando algo mudou de facto — re-importar o mesmo
  documento não altera a versão) e marcação/baixa de claims.
- A leitura é um SELECT na linha guardada — O(1) em qualquer tamanho
  de banco. A igualdade com o hash da exportação integral só vale na
  PRIMEIRA leitura de um banco sem a linha guardada (aí a leitura
  calcula o hash integral uma vez e guarda-o); depois disso, a versão
  descreve o conteúdo pelo encadeamento. A garantia que se mantém é a
  que importa: a versão muda se e só se o conteúdo muda, e é estável
  entre aberturas sem mutação.
- As migrações de esquema que ALTERAM conteúdo (1→2: backfill de
  claims; 2→3: rebaixamento de validados legados) apagam a linha
  guardada, forçando um recálculo integral na próxima leitura (uma só
  vez por banco).
- O teste antigo (`test_knowledge_version_stays_open_and_is_only_a_
  fingerprint`) continua a passar sem alteração: lê a versão pela
  primeira vez e compara com o hash da exportação — a igualdade na
  primeira leitura é preservada por desenho.

## 4. Volume em disco — CAUSA RAIZ

**O que estava errado (forense módulo 09, CONFIRMADO).** Amplificação
~3× do payload da observação: o mesmo `state`/`action`/`consequence`
era gravado em `state_json` + `action_json` + `consequence_json` +
dentro de `metadata_json` + dentro de `payload_json` do registro. O
banco sintético final tinha 139,3 MB.

**Implementação (D-F4).**

- `metadata_json` da evidência já NÃO duplica `state`/`action`/
  `consequence` (já vivem nas suas colunas próprias). O digest da
  evidência é calculado SOBRE A FORMA ARMAZENADA — por isso a
  importação continua a validar: linhas legadas guardam o `metadata`
  completo e o digest antigo; linhas novas guardam o `metadata`
  reduzido e o digest novo (testado com um documento legado construído
  à mão). `search()` continua a expor `state`/`action`/`consequence`
  por evidência (campos separados) e o `payload_json` do registro
  (um por registro) mantém o `metadata` completo, como antes.
- Índice `idx_validation_history_record` em
  `validation_history(record_id)` (forense módulo 09 §10 item 6): a
  exportação integral varria a tabela por registro — O(registros ×
  validações) dentro de um custo que já era O(evidências).

## 5. Medições antes/depois (números reais)

Benchmark: `/tmp/bench-fase-f/bench.py` (o script vive em `/tmp`,
efémero, como na forense; os números são desta VM partilhada, 1,5 CPU,
e variam com a carga — a forense já tinha medido a mesma sensibilidade:
o triplo variou 2× em minutos no mesmo banco). "Antes" = código da
Fase E; "depois" = esta fase, mesmo script, 3 corridas.

| Medida | Antes | Depois | |
|---|---|---|---|
| Triplo por relato (`is_validated` + `classify` + `is_validated`, 2.000 relatos) | 17,035 s — **8,518 ms/relato** | **0,579 / 0,653 / 0,704 ms/relato** (com `round()`, 19 relatos/rodada) | ~12× |
| Triplo sem rodada (só conexão persistente) | — (não existia) | 0,748 / 0,807 ms/relato | ~11× vs. antes |
| Custo extrapolado por geração (4.206 relatos) | **35,8 s** | **2,4–3,0 s** (com rodada) / 3,1–3,4 s (sem rodada) | ~12× |
| Transações por 2.000 relatos (com rodada) | ~6.000 (3 por relato) | **107** (106 rodadas + 1 init) | ~56× |
| Conexões abertas por 2.000 relatos | ~6.000 | **1** | |
| `knowledge_version` a 88.332 linhas de evidência | **4,386 s** (0,843 s a 20k; 1,989 s a 40k — O(N)) | **0,01 ms/leitura** (200 leituras; 0,000 s à resolução de 1 ms em todas as fases) | O(N) → O(1) |
| Tamanho do banco, mesmos 2.000 relatos (state 60 floats) | 2.805.760 bytes | 1.912.832 bytes | **−32%** |
| Mini-rodada real (coordenador, 2 gerações × 4 indivíduos × 30 passos) | 8,662 s — 4,331 s/geração | 3,891 s e 4,597 s (2 corridas) — 1,946–2,298 s/geração; **60 rodadas, 68 transações para 216 classificações** | ~2× |

Leitura honesta dos números: em tmpfs o fsync é barato, por isso a
maior parte do ganho do triplo vem da conexão persistente (abrir +
comitar + fechar era o custo fixo dominante) e a rodada acrescenta
pouco tempo de parede aqui — mas é a rodada que corta as transações
de 2.001 para 107, e é o número de transações (não o tempo em tmpfs)
que manda num disco real, onde cada commit paga um fsync. O valor
"antes" de 8,518 ms está dentro do intervalo medido pela forense
(3,4–5,0 ms moderado; 27–35 ms sob contenção). A mini-rodada é
pequena e ruidosa (3,9 s vs. 4,6 s nas duas corridas "depois"); o
número estrutural dela é o de transações: 68 para 216 classificações
(antes: ~650 commits). O crescimento 50 s → 190 s por geração do
experimento NÃO fica explicado integralmente por esta fase — a forense
já tinha mostrado que o tamanho do banco explica só ~+13 s dos +144 s
e que a contenção de CPU é o fator PROVÁVEL principal; o que esta fase
remove é o custo fixo demonstrado (~19 s/geração em condições
moderadas, até ~145 s sob contenção).

## 6. Decisões técnicas (resumo)

| Decisão | Justificativa |
|---|---|
| D-F1 — um diretório durável único por experimento; tmpfs recusado por padrão, contornável só por declaração explícita | A perda de 12×12 foi uma escolha de caminho (`--memory-dir /tmp/...`), não falta de infraestrutura. A recusa no ponto da escolha impede a repetição; o escape hatch existe para testes (tmpfs) e para o operador que aceita a perda. |
| D-F2 — loteamento pelo desenho existente (`WorldKnowledgeMemory.round()` + `PopulationRunner._round_memories`) em vez de um desenho novo | O padrão já existia, testado, com semântica de rollback definida; a coletiva só não participava dele. Reutilizá-lo torna a docstring do `step_all` finalmente verdadeira. |
| D-F2b — `persistent_connection=True` por padrão; `synchronous` continua FULL | O mesmo default da memória do mundo; o ganho vem de menos conexões/commits, não de fsyncs mais fracos. Nenhuma consistência foi sacrificada por desempenho. |
| D-F3 — `knowledge_version` incremental por encadeamento na mesma transação; igualdade com o hash da exportação só na primeira leitura | O(N) por geração era o único crescimento estrutural medido. O encadeamento preserva "muda se e só se o conteúdo muda" e a estabilidade entre aberturas; a primeira leitura continua igual ao hash da exportação, por isso o teste antigo passa. |
| D-F4 — `metadata_json` sem duplicar `state`/`action`/`consequence`; digest calculado sobre a forma armazenada | −32% no banco com a mesma informação (os campos vivem nas suas colunas). O digest sobre a forma armazenada mantém a importação de linhas legadas válida. |
| D-F5 — `finalize()` fecha a memória e escreve o manifesto depois do checkpoint | O hash do manifesto tem de descrever o ficheiro final; qualquer escrita depois do checkpoint (a primeira leitura da versão, o fecho do WAL) o invalidaria. A ordem é: ler a versão → checkpoint → métricas → fechar → escrever. |

## 7. Arquivos alterados

- `src/neural_link_game/memory/collective_memory.py` — conexão persistente (`persistent_connection`, `check_same_thread=False`), `round()` + SAVEPOINT por operação, `stats()`/`reset_stats()`, `close()`, `checkpoint()` (WAL), `table_counts()`, `database_size_bytes()`, `knowledge_version` incremental + `_bump_knowledge_version` (em `classify_and_record`, `set_validation`, `import_json`, marcação/baixa de claims) + invalidação na migração, `mark_rewards_applied()` em lote, dedup do `metadata_json`, índice `idx_validation_history_record`.
- `src/neural_link_game/engine/population_runner.py` — `_round_memories()` passa a incluir `collective_memory` (a docstring já o prometia).
- `src/neural_link_game/evolution/coordinator.py` — `apply_pending_discovery_rewards` marca os claims aplicados em lote no fim do ciclo.
- `src/neural_link_game/persistence/experiment_artifacts.py` — NOVO: `filesystem_type()`, `is_ephemeral_filesystem()`, `resolve_durable_directory()`, `ExperimentArtifacts` (layout, construtores dos repositórios, métricas, `finalize()` com manifesto).
- `src/neural_link_game/examples/run_a_to_b_population.py` — guarda de durabilidade do `--memory-dir` e do diretório de saída + flag `--allow-ephemeral-memory-dir` + checkpoint/fecho da memória coletiva e secção `collective` no resumo final.
- `REGRAS_DO_PROJETO.md` — §6 novo (persistência durável dos artefatos).
- `tests/test_fase_f_persistencia_desempenho.py` — NOVO (20 testes).
- Testes existentes atualizados (mudança deliberada, com justificativa): `tests/test_integration_consolidation.py` (o smoke do runner aceita explicitamente o tmpfs do pytest) e `tests/test_example_run_a_to_b_main_loop.py` (`launch()` e duas chamadas diretas passam `--allow-ephemeral-memory-dir`; o teste do diretório não vazio passa-o para continuar a provar a recusa por diretório não vazio, e não por tmpfs).

## 8. Limitações, riscos e pendências

- **Re-run do experimento 12×12 não feito nesta fase.** O cenário
  corrigido vive na branch de correção (Fase E) e o runner na branch do
  experimento — que NÃO foi tocada. Para o re-run: construir o
  coordenador com `ExperimentArtifacts` (ou, no mínimo, com o
  `--memory-dir` dentro do diretório durável de resultados, sem
  `--memory-dir /tmp/...`), a memória coletiva com conexão persistente
  (agora o default) e `finalize()` no fim. O `PopulationRunner` já
  loteia a coletiva por tick sem mais nenhuma alteração.
- **Os artefatos perdidos do experimento 12×12 não foram
  recuperados.** Não há fonte: o banco, o run.log, as trajetórias por
  tick e a genealogia daquela rodada não existem em mais nenhum lugar.
  A diversidade genética e a transmissão do vencedor daquela rodada
  continuam NÃO VERIFICÁVEIS.
- **O crescimento 50 s → 190 s por geração não está explicado
  integralmente** (ver §5): a forense atribui o restante a contenção
  exógena de CPU (PROVÁVEL, carga não verificável). Esta fase remove o
  custo fixo demonstrado; a instrumentação por geração (tempo dentro
  de `report_discovery`/`knowledge_version`, carga da VM, tamanho do
  banco por geração — forense módulo 09 §10 item 1) continua por fazer
  na próxima rodada, agora com `stats()` disponível para a ler.
- **Uma queda no meio de uma rodada perde os relatos daquele tick.**
  É o preço do loteamento (antes: cada relato era confirmado na hora).
  A geração interrompida não vale — a mesma semântica que a memória do
  mundo já tinha — e o diário de recuperação + checkpoints permitem
  retomar da última fronteira íntegra.
- **A versão incremental é sensível à história, não só ao conteúdo:**
  dois bancos com o mesmo conteúdo mas histórias de mutação diferentes
  têm versões diferentes (o encadeamento inclui a versão anterior).
  Para comparar conteúdos, use `export_json()`; a versão serve para
  detectar MUDANÇA, não igualdade de conteúdo.
- **O `CoreService` não recusa tmpfs na raiz do projeto** (os seus
  testes usam `tempfile.TemporaryDirectory()`): a guarda vive no CLI e
  no `ExperimentArtifacts`. Se a raiz do projeto for tmpfs em produção,
  os `runs/` perdem-se na mesma — documentado, não impedido.
- **Regressão F3.17** continua aberta (pendência herdada).

## 9. Testes

Novo arquivo `tests/test_fase_f_persistencia_desempenho.py` — **20
testes**, todos passando:

- Loteamento: 200 relatos em rodadas de 19 → 11 transações, 1
  conexão, 200 classificações; validação por duas fontes DENTRO da
  mesma rodada; rollback da rodada em exceção (nada persiste, a
  memória continua utilizável); rodada reentrante (1 commit);
  sem conexão persistente a rodada é só contada (10 operações → 10
  transações); checkpoint recusado dentro de rodada.
- `knowledge_version`: primeira leitura == hash da exportação;
  muda com mutação, estável sem ela, estável entre reaberturas;
  responde com a exportação quebrada (prova de O(1)); acompanha
  claims e imports; re-import não a altera.
- Dedup: `metadata_json` sem `state`/`action`/`consequence`,
  `search()` continua a expor os três campos por evidência,
  export→import preserva registros/evidências/validação, documento
  legado (metadata completo + digest antigo) importa.
- Claims em lote: 5 claims → 1 transação; `mark_reward_applied`
  singular preservado.
- Durabilidade: `/tmp` detetado como tmpfs e recusado por padrão,
  aceite com o flag; `ExperimentArtifacts.finalize()` escreve
  `manifest.json` cujo SHA-256 == ficheiro em disco e cuja reabertura
  lê os registros validados.
- Integração: 2 gerações × 4 indivíduos com artefactos duráveis —
  checkpoints com genomas/`parent_ids`/genealogia recarregáveis,
  memória episódica com trajetórias, claims aplicados em lote
  (`pending_rewards()` vazio), diário com `last_completed_generation`
  == 1, 60 rodadas e 68 transações para 216 classificações.

Suíte completa final (2026-12-09, após a correção dos 19 testes de
`test_example_run_a_to_b_main_setup.py` para o novo guarda de
durabilidade): **2.940 passed, 68 subtests passed, 0 failed**,
em 833,40 s (13m53s). Base após a Fase E: 2.920 passed; +20 testes
novos da Fase F, exatamente os 20 do ficheiro novo. Nenhuma
regressão: a primeira execução completa detetou os 19 falhos
(causados pelo guarda tmpfs nas invocações de `main()` sob
`tmp_path`), corrigidos reordenando a validação em `main()` (erros
de uso primeiro; validação sem criar diretórios) e passando
`--allow-ephemeral-memory-dir` nas invocações de teste.
