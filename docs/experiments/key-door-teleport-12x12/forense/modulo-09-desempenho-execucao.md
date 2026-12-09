# Módulo 09 — Desempenho e Execução (Frente 9)

**Investigação forense — experimento 12×12 (chave, porta, teleporte)**
Repositório: `Kyra2214/NeuralLinkGame`, branch `experiment/key-door-teleport-12x12-2026-12-09`.
Data da investigação: 2026-12-09. Somente leitura; nenhum código foi alterado,
nenhum experimento foi re-executado, nenhum arquivo de resultado foi modificado.

> **Divergência de checkout registrada antes de tudo.** O HEAD confirmado na
> tarefa era `e9843de99db7763c4feeec1f1762498379de50a2`, mas o worktree local
> `~/workspace/nlg-experimento-12x12` estava com o ponteiro do branch local em
> `04fd932d` (main) — `git rev-parse experiment/key-door-teleport-12x12-2026-12-09`
> retorna `04fd932d`, enquanto `origin/experiment/...` aponta para `e9843de9`.
> Os arquivos do experimento existem no worktree como não-rastreados e o
> conteúdo foi verificado byte a byte contra o commit: `diff` entre
> `scripts/run_key_door_teleport_12x12.py` do worktree e `git show
> e9843de9:scripts/run_key_door_teleport_12x12.py` não encontrou diferenças, e
> `src/neural_link_game/memory/collective_memory.py` do worktree é idêntico
> ao do commit. A investigação usou esses arquivos (e cópias extraídas com
> `git show` para `/tmp`). Nenhuma conclusão depende de arquivos que só
> existam num dos dois lados.

## 1. Objetivo

Explicar por que o tempo por geração cresceu de ~50 s para ~190 s ao longo das
21 gerações executadas (de 35 planejadas), com escrita pesada no SQLite e
memória coletiva chegando a centenas de MB em disco numa geração. Investigar,
em ordem: custo da `CollectiveMemory` (`classify_and_record`, `pending_rewards`,
consultas por episódio), transações e commits, crescimento das tabelas,
consultas repetitivas e varreduras, cópias desnecessárias de dados, uso de
memória do runner, impacto das 1.071 descobertas validadas, diferença
disco × tmpfs, e onde está o custo que explica 50 s → 190 s. Demonstrar com
números (perfil estático do caminho quente + micro-benchmarks isolados e
determinísticos). Não propor otimizações sem demonstrar onde está o custo.

## 2. Arquivos examinados

| Arquivo | Papel |
|---|---|
| `scripts/run_key_door_teleport_12x12.py` (575 linhas) | Runner do experimento; laço por tick, extração, escrita de `results.json`/`results-individuals.jsonl` |
| `src/neural_link_game/memory/collective_memory.py` (1.260 linhas) | `CollectiveMemory`: esquema SQLite, `classify_and_record`, `is_validated`, `query_for_agent`, `pending_rewards`, `knowledge_version`, `export_json` |
| `src/neural_link_game/engine/episode.py` | `report_discovery`, detecção de mudança de célula por tick, `_scheduled_collective_memory`, `query_collective_memory` |
| `src/neural_link_game/evolution/coordinator.py` | `begin_generation`, `complete_generation`, `apply_pending_discovery_rewards` |
| `src/neural_link_game/engine/spatial_grid.py` | `world_to_cell`: mini-grade 10×10 por célula 12×12 |
| `src/neural_link_game/evolution/genealogy.py`, `reporting.py` | Genealogia e histórico (candidatos a crescimento por geração — descartados, ver §6) |
| `~/workspace/experimento-chave-teleporte-12x12/results.json` | 21 gerações, tempos, contagens |
| `~/workspace/experimento-chave-teleporte-12x12/results-individuals.jsonl` | 630 linhas (30 indivíduos × 21 gerações) |
| `~/workspace/experimento-chave-teleporte-12x12/README.md`, `RELATORIO-FINAL.md` | Afirmações contemporâneas ao experimento ("~700 MB por geração", "50 s → 190 s") |

**Não encontrados (ausência registrada):** nenhum banco SQLite do experimento
foi preservado. `/tmp/nlg-12x12-memory` não existe mais; `/tmp/nlg-12x12-run.log`
citado no README também não existe; nenhum `*.sqlite3`/`*.db` em `~/workspace`
nem no worktree. Consequência: tamanhos reais de tabelas, contagens de linhas
e `PRAGMA index_list` do banco real são **NÃO VERIFICÁVEIS COM OS DADOS
DISPONÍVEIS** — os números de tamanho/volume abaixo vêm de um banco sintético
reconstruído com o volume real do experimento (§5.3), e estão marcados como tal.

## 3. Fluxo real encontrado

### 3.1 O que acontece por tick, por indivíduo

1. O runner avança todos os membros com `runner.step_all(parallel=False)`
   (`scripts/run_key_door_teleport_12x12.py:409`) e, a cada passo, amostra
   distâncias aos 3 inimigos em Python puro (custo desprezível).
2. Dentro do passo do episódio (`episode.py`, `step`), **toda vez que o agente
   muda de mini-célula** (`current_cell != previous_cell`, `episode.py:964-970`),
   o episódio chama `report_discovery(f"spatial-cell:{x}:{y}", ...)` com
   `state` = observação completa (lista de floats), `action` e `consequence`
   com a célula. A mini-grade tem 10×10 subdivisões por célula 12×12
   (`spatial_grid.py:6-15`), ou seja, 120×120 mini-células; o agente muda de
   mini-célula com frequência — **63% dos ticks** (88.332 relatos / 139.864
   ticks, §5.1).
3. `report_discovery` (`episode.py:2565-`) faz, **nesta ordem, 3 aberturas de
   conexão SQLite separadas**, cada uma com seu `commit()` e `close()`:
   - `is_validated(...)` — 1 conexão (SELECT por `record_id`);
   - `classify_and_record(...)` — 1 conexão (1 transação com ~6–7 statements);
   - `is_validated(...)` novamente — 1 conexão.
4. A cada 5 ticks, `decide()` consulta a memória coletiva
   (`collective_query_interval_ticks = 5`, `episode.py:489`; `_scheduled_collective_memory`,
   `episode.py:2520-2543`; `query_collective_memory`, `episode.py:2544-2563` →
   `query_for_agent`, com cache de 5 ticks por contexto).

### 3.2 O que acontece por geração

- `begin_generation` (`coordinator.py:284-413`) calcula **uma vez por geração**
  `collective_memory.knowledge_version` (`coordinator.py:393-398`) e grava o
  valor como metadado do gravador de cada episódio.
- `complete_generation` (`coordinator.py:445-`) chama
  `apply_pending_discovery_rewards` (`coordinator.py:207-252`), que lê
  `pending_rewards()` (todos os claims não aplicados) e marca cada um como
  aplicado com `mark_reward_applied` (1 conexão/commit por claim aplicado).
- O runner escreve 30 linhas no JSONL e reescreve `results.json` inteiro por
  geração (25 KB — desprezível).

### 3.3 O que `classify_and_record` faz por chamada

`collective_memory.py:381-597`, dentro de **uma** conexão via `_connection()`
(`:189-199`, que abre conexão nova, dá `commit()` ao sair e fecha):

| Passo | Statements |
|---|---|
| `BEGIN IMMEDIATE` explícito (`:463`) | 1 |
| `INSERT OR IGNORE INTO discoveries ...` (`:464-478`) | 1 |
| `UPDATE discoveries SET last_seen_at..., observation_count+1` se já existia (`:479-488`) | 0–1 |
| `INSERT INTO discovery_evidence ... ON CONFLICT ... DO UPDATE` (`:488-512`) | 1 |
| `SELECT COUNT(DISTINCT individual_id) FROM discovery_evidence WHERE record_id=? AND independent_confirmation=1` (`:513-520`) | 1 |
| `SELECT status, payload_json FROM discoveries WHERE record_id=?` (`:521-525`) | 1 |
| Na promoção a validado: `UPDATE discoveries`, `INSERT OR IGNORE INTO validation_history`, `INSERT OR IGNORE INTO discovery_reward_claims ... SELECT ... LIMIT 1` (`:537-597`) | 0–3 |

**Commit por registro: confirmado.** Cada `classify_and_record` é 1 transação
com 1 commit; cada `is_validated` é 1 conexão com 1 commit (mesmo sendo só
leitura, `_connection()` faz `commit()` na saída). **Não há loteamento em
nenhum ponto do caminho quente.**

### 3.4 O que `knowledge_version` faz por geração

`knowledge_version` (`collective_memory.py:883-891`) = `sha256` de
`_export_json_raw()` (`:908-943`), que **serializa o acervo inteiro para JSON
em memória**: todas as `discoveries` (com `json.loads` do `payload_json` de
cada uma) + **todas** as evidências de cada registro + todo o
`validation_history` de cada registro + o claim de cada registro. Custo O(N)
no total de linhas do banco, pago **1× por geração** — e o banco só cresce.
Detalhe adicional: `validation_history` **não tem índice por `record_id`**
(existem só `idx_discoveries_context`, `idx_evidence_record` e
`idx_discovery_rewards_pending`, `:225`, `:242`, `:263`), então cada
`SELECT ... FROM validation_history WHERE record_id=?` dentro da exportação
varre a tabela inteira — O(registros × validações) dentro de um custo que já
é O(evidências).

## 4. Evidências no código (com arquivo:linha)

1. **3 conexões/commits por descoberta relatada** — `episode.py:2627-2660`
   (`is_validated` → `classify_and_record` → `is_validated` dentro de
   `report_discovery`); `collective_memory.py:189-199` (`_connection` abre,
   comita e fecha a cada chamada); `:177-187` (`_connect` abre conexão nova,
   `isolation_level="IMMEDIATE"`).
2. **Relato a cada mudança de mini-célula, sem filtro de novidade individual
   prévia no SQLite** — `episode.py:964-970` (`if current_cell != previous_cell:
   ... self.report_discovery(...)`). O filtro `individual_map.knows` só decide
   a flag `individual_cell_was_unknown`, não evita o relato: mesmo célula já
   conhecida pela população gera `discovery.known` e passa pelo mesmo caminho
   SQLite completo.
3. **Commit por registro, sem lote** — `collective_memory.py:189-199` e
   `:463`; nenhum `executemany`, nenhum lote por geração em todo o caminho
   quente.
4. **Exportação integral por geração** — `coordinator.py:393-398` +
   `collective_memory.py:883-891` + `:908-943`.
5. **Amplificação de escrita ~3× do mesmo payload** — em
   `classify_and_record`: `evidence["state"/"action"/"consequence"]` vão para
   `state_json`/`action_json`/`consequence_json` **e** para dentro de
   `metadata_json` (`:488-512`, `metadata` contém `state`/`action`/
   `consequence`); `payload` com `state`/`action`/`consequence`/`metadata`
   vai para `discoveries.payload_json` (`:464-478`, `:448-456`). A observação
   completa (~60 floats: 4 sensores + 20 do mapa individual + extras,
   `episode.py:671-706`) é serializada em JSON 3 vezes por relato.
6. **Consulta por episódio com cache de 5 ticks** — `episode.py:489`,
   `:2520-2543`. `query_for_agent` (`collective_memory.py:625-658`) usa o
   índice `idx_discoveries_context` e subconsulta correlata
   `(SELECT MAX(generation) FROM discovery_evidence WHERE record_id=...)`
   coberta por `idx_evidence_record`.
7. **Índices existentes cobrem o caminho quente** — `collective_memory.py:225`
   (`idx_discoveries_context`), `:242` (`idx_evidence_record`), `:263`
   (`idx_discovery_rewards_pending`). Nenhum `SELECT` do caminho quente faz
   varredura completa de tabela.
8. **WAL sem nenhum ajuste de `synchronous`/`cache_size`** — só
   `PRAGMA journal_mode = WAL` (`collective_memory.py:203`) e
   `busy_timeout = 30000` (`:185`). Cada fechamento da **última** conexão
   faz checkpoint do WAL e remove o arquivo `-wal` (comportamento padrão do
   SQLite; verificado empiricamente no §5.3: após fechar, só resta o `.sqlite3`).
   Como `_connection()` nunca deixa uma conexão aberta, **cada operação paga
   abrir conexão + comitar + fechar + checkpoint do seu próprio WAL**.
9. **Genealogia e histórico não crescem com dados de episódio** —
   `genealogy.py:29-62` guarda só nós `(member_id, brain_id, generation,
   parent_ids)` (30/generation); `reporting.py:103-122` guarda relatórios
   agregados. Descartados como causa do crescimento de tempo.
10. **Tmpfs** — o runner aceita `--memory-dir` (`run_key_door_teleport_12x12.py:328-335`)
    e o `results.json` registra `parameters.memory_dir = /tmp/nlg-12x12-memory`
    com a nota de que a memória foi para tmpfs "por amplificação de escrita".
    `/tmp` nesta VM é tmpfs de **~800 MB** (`818.988k`, verificado com `mount`).

## 5. Evidências nos resultados (números reais)

### 5.1 Volume real do experimento (`results.json`, `results-individuals.jsonl`)

| Métrica | Valor |
|---|---|
| Gerações executadas / planejadas | 21 / 35 |
| Tempo total das 21 gerações | **2.165,9 s (~36 min)** |
| Tempo por geração, mín / máx | **49,6 s (gen 2)** / **193,9 s (gen 13)**; gen 0 = 96,8 s |
| Médias por bloco | gens 0–6: **61,7 s**; gens 7–13: **114,9 s**; gens 14–20: **132,8 s** |
| `report_discovery` estimado (new + known) | **88.332** (1.071 new + 87.261 known); **~4.206/geração** |
| Ticks totais (soma de `final_tick`) | **139.864** → relato em **63%** dos ticks |
| Conexões SQLite do caminho quente | ~88.332 × 3 ≈ **265.000** aberturas + commits no total; ~12.600/geração |
| `query_for_agent` executadas (estimado) | ~139.864 / 5 ≈ **28.000** no total; ~1.330/geração |
| `knowledge_version` (export integral) | 21× (1 por geração) |
| Claims de recompensa (máx.) | 1.071 (1 por descoberta validada) |
| Correlação tempo × evidência acumulada | **r = 0,618** |
| Correlação tempo × índice da geração | r = 0,596 |
| Correlação tempo × `mean_final_tick` | **r = 0,122** (fraca — a carga por geração não explica o crescimento) |
| Correlação tempo × `discoveries_known` da geração | r = 0,402 |

Série completa de `elapsed_seconds` por geração (0–20): 96,8; 70,3; 49,6; 54,5;
53,9; 56,0; 50,6; 65,8; 92,0; 86,7; 68,0; 120,3; 177,6; 193,9; 178,5; 161,7;
142,7; 129,9; 141,8; 65,5; 109,8. **A série é ruidosa e não monótona**: a gen 19
cai para 65,5 s com carga (`discoveries_known` = 4.488, `mean_final_tick` =
211,1) semelhante à da gen 13 (193,9 s; known = 5.212; tick médio = 256,1).
A narrativa "50 s → 190 s" é uma simplificação: houve tendência de alta com
grande variância, e a gen 0 já custou 96,8 s.

### 5.2 Perfil estático do caminho quente (contagem por tick)

Por tick de um indivíduo ativo (média de ~222 ticks/indivíduo/geração,
30 indivíduos ⇒ ~6.660 ticks/geração):

| Operação | Frequência/geração | Conexões SQLite |
|---|---|---|
| `report_discovery` (mudança de mini-célula) | ~4.206 | ~12.618 (3 cada) |
| `query_for_agent` (1 a cada 5 ticks) | ~1.330 | ~1.330 |
| `knowledge_version` (export integral) | 1 | 1 (+ leitura de todas as linhas) |
| `pending_rewards` + `mark_reward_applied` | 1 + nº de claims aplicados | 1 + nº aplicado |
| Amostragem de inimigos no runner | ~6.660 × 3 `hypot` | 0 |

Ou seja: **~14.000 conexões SQLite por geração**, das quais ~90% vêm de
`report_discovery`.

### 5.3 Micro-benchmarks isolados (banco sintético reconstruído, /tmp)

Método: `CollectiveMemory` real, em `/tmp/bench-m9/`, com o volume real do
experimento (88.332 linhas de evidência, 1.071 registros distintos,
`state` = 60 floats, `action` = 4 floats — ver scripts
`/tmp/bench-m9/bench2.py` e `bench3.py`). As linhas foram inseridas em lote
por estágio para isolar o componente que depende do tamanho do banco do
custo fixo por transação. **Caveat: a VM é compartilhada (1,5 CPU) e estava
sob carga de outros processos durante as medições (load average 3,5–11,4;
dois processos Java e um `pytest` alheio rodando em paralelo). Os valores
absolutos estão inflados pela contenção; o que vale é a tendência por estágio
e a comparação entre medições.**

| Linhas de evidência | Triplo* (200×) | ms/triplo | `knowledge_version` | `query_for_agent` (200×) | Banco |
|---|---|---|---|---|---|
| 0 | 0,68 s | 3,4 | 0,60 s | 0,09 s | 2,3 MB |
| 20.000 | 1,00 s | 5,0 | 2,30 s | 0,11 s | 33,2 MB |
| 40.000 | 0,80 s | 4,0 | 4,30 s | 0,17 s | 64,2 MB |
| 60.000 | 0,80 s | 4,0 | 8,30 s | 0,39 s | 95,1 MB |
| 88.332 | 0,89 s | 4,5 | **8,82 s** | 0,11 s | **139,3 MB** |

\* Triplo = `is_validated` + `classify_and_record` + `is_validated`, exatamente
como `report_discovery` faz.

Outras medições:

- **Repetição do triplo a 88.332 linhas, minutos depois: 9,4 ms/triplo**
  (`bench3.py`) contra 4,5 ms na medição anterior — **variação de 2× no mesmo
  banco, mesmo código**, acompanhando a carga da VM. Sensibilidade à contenção
  confirmada empiricamente.
- **Primeira tentativa (caminho integral, `bench.py`): ~27–35 ms/triplo sob
  load average 11,4** — 7.811 linhas inseridas em ~4,5 min antes de o teste
  ser interrompido por lentidão. Naquele ritmo, os ~4.206 triplos de uma
  geração custariam **~145 s só de `report_discovery`**, ordem de grandeza das
  gerações mais lentas (177–194 s). A diferença para os 3,4–5 ms do teste em
  estágios é quase toda contenção de CPU (11,4 de load em 1,5 CPU ≈ 7,6× de
  sobrescrita), não tamanho do banco.
- **Tamanho do banco sintético ao fim: 139,3 MB** para 88.332 evidências com
  payloads de 60 floats. O número real de registros distintos é desconhecido
  (só se sabe que ≥ 1.071 validações; as mini-células distintas visitadas
  podem ser vários milhares, pois a identidade espacial é global —
  `_record_identity` usa `"spatial-global"` para `spatial-cell:*`,
  `collective_memory.py:69-91`).
- **WAL some ao fechar**: após o último `close()`, não resta arquivo `-wal`
  (verificado) — cada operação paga o checkpoint do seu próprio WAL.

### 5.4 O que os números dizem, somados

Custo por geração atribuível ao caminho quente, nas taxas do benchmark em
estágios (VM contida, ~4–5 ms/triplo):

- `report_discovery`: 4.206 × ~4,5 ms ≈ **19 s** (fixo por geração).
- `knowledge_version`: **0,6 s (gen 0) → 8,8 s (gen 20)** (cresce linearmente).
- `query_for_agent`: 1.330 × ~0,5 ms ≈ **0,7 s**.
- `pending_rewards` + marks: < 1 s (≤ 1.071 claims, 1×/geração).

**Crescimento explicado pelo tamanho do banco: ~+13 s por geração**
(+8 s de `knowledge_version`, +~5 s de triplo mais lento). **Crescimento
observado: +144 s** (49,6 s na gen 2 → 193,9 s na gen 13). O tamanho do banco
explica **menos de 10%** do crescimento observado. O restante não é explicado
por nenhuma quantidade que cresça monotonicamente com o banco — e a série
ruidosa (gen 19 = 65,5 s) aponta para um fator exógeno variável.

## 6. Causa-raiz confirmada ou hipótese ainda não confirmada

### CONFIRMADO — O custo fixo dominante é o SQLite transacional por descoberta

Cada mudança de mini-célula (~4.206/geração) custa 3 conexões + 3 commits +
~7 statements, sem loteamento. A ~4–5 ms medidos, são ~19 s por geração de
custo fixo; sob contenção de CPU esse mesmo caminho mediu 27–35 ms
(~145 s/geração). É o maior termo do tempo por geração em qualquer cenário
medido. Evidência: `episode.py:964-970` + `:2627-2660`;
`collective_memory.py:189-199`, `:381-597`; §5.3.

### CONFIRMADO — `knowledge_version` é O(N) por geração e cresce linearmente

Exportação integral do acervo (todas as descobertas + todas as evidências +
históricos + claims) serializada para JSON e hasheada, 1× por geração.
Medido: 0,60 s → 8,82 s entre 0 e 88.332 linhas. É o único custo
**demonstradamente** proporcional ao tamanho do banco. Evidência:
`coordinator.py:393-398`; `collective_memory.py:883-891`, `:908-943`; §5.3.
(Peso pequeno no total — ~9 s na gen 20 — mas é o único crescimento
estrutural medido.)

### CONFIRMADO — Amplificação de escrita ~3× do payload da observação

O mesmo `state`/`action`/`consequence` é gravado em `state_json` +
`action_json` + `consequence_json` + dentro de `metadata_json` + dentro de
`discoveries.payload_json`. Evidência: `collective_memory.py:448-456`,
`:464-512`. Contribui para o volume em disco, não para o tempo por tick
(escrita em tmpfs).

### CONFIRMADO — Commit por registro, sem loteamento

Ver §3.3. Evidência: `collective_memory.py:189-199`, `:463`.

### PROVÁVEL — Contenção de CPU da VM compartilhada como principal fator do crescimento 50 s → 190 s

A série de tempos é ruidosa e não monótona (gen 19 volta a 65,5 s); o mesmo
benchmark variou 2× em minutos (4,5 → 9,4 ms/triplo) e 6–8× entre janelas de
carga (3,4–5 ms vs 27–35 ms sob load 11,4 em 1,5 CPU). O caminho quente é
quase todo overhead fixo por chamada (abrir conexão, comitar, fechar,
checkpoint de WAL) — exatamente o tipo de custo que a contenção de CPU
multiplica. **Mas a carga da VM durante o experimento em si é NÃO VERIFICÁVEL**
(`run.log` perdido, sem métricas de carga preservadas), por isso fica como
PROVÁVEL, não CONFIRMADO.

### NÃO CONFIRMADO — "O banco cresceu e por isso cada operação ficou mais lenta"

Refutado na forma forte: o triplo medido passou de 3,4 ms (banco vazio) para
4,0–5,0 ms (88 mil linhas) — praticamente plano, graças aos índices
(`idx_evidence_record` cobre o `COUNT(DISTINCT ...)` por registro e
`idx_discoveries_context` cobre `query_for_agent`). O crescimento
dependente de tamanho medido é de ~+13 s/geração, não ~+144 s. O que cresce
de verdade com o banco é só o `knowledge_version` (+8 s).

### REFUTADO — Varreduras completas no caminho quente

Nenhum `SELECT` do caminho quente varre tabela: `is_validated` usa a PK,
o `COUNT(DISTINCT)` usa `idx_evidence_record`, `query_for_agent` usa
`idx_discoveries_context`. A única varredura é a de `validation_history`
(sem índice por `record_id`) dentro de `_export_json_raw`, que só roda 1×
por geração via `knowledge_version` — custo secundário dentro dos 8,8 s.

### REFUTADO — `query_for_agent` ou `pending_rewards` como drivers

`query_for_agent`: plano com o tamanho do banco, ~0,5 ms, ~1.330 chamadas/
geração ≈ 0,7 s. `pending_rewards`: ≤ 1.071 claims, 1×/geração, < 1 s.
Genealogia/histórico: nós de poucos campos, 30/geração (§4, item 9).

### NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS

- **"~700 MB escritos por geração"** (README.md:248): sem o banco, sem o
  `run.log`, sem contadores de escrita. O banco sintético reconstruído tem
  139,3 MB de **tamanho final** para o experimento inteiro — volume escrito
  (WAL + checkpoints + reescritas de índice) é maior que o tamanho final, mas
  não há como quantificar o fator sem os artefatos. "Centenas de MB em disco"
  é plausível (PROVÁVEL, pelo benchmark); "700 MB por geração" não pode ser
  confirmado nem refutado.
- **Tamanhos e contagens reais das tabelas** (`discoveries`,
  `discovery_evidence`, `validation_history`, `discovery_reward_claims`) e
  `PRAGMA index_list` do banco real: banco não preservado.
- **Carga da VM durante o experimento**: sem `run.log`, sem métricas.
- **Número real de registros distintos** (só o piso de 1.071 é conhecido):
  afeta o tamanho final do banco e o comprimento médio das varreduras por
  registro no `COUNT(DISTINCT)`, mas o benchmark com 1.071 registros (82
  evidências/registro em média) já cobre o caso mais desfavorável para essa
  varredura.

## 7. Impacto no experimento

- **O experimento parou em 21/35 gerações por lentidão.** Tempo total:
  2.165,9 s (~36 min). Nas taxas das gerações 12–14 (~180 s), as 14 gerações
  restantes custariam ~40 min adicionais; nas taxas das gerações 18–20
  (~105 s), ~25 min. A interrupção foi uma decisão de prazo, não um erro —
  mas o resultado parcial (21 gerações) é o que existe.
- **O custo fixo por geração (~19 s de SQLite transacional nas taxas
  medidas, muito mais sob contenção) é pago mesmo quando nada é aprendido**:
  87.261 dos 88.332 relatos (98,8%) são `discovery.known` — re-observações de
  células já conhecidas — e cada uma paga o caminho SQLite completo.
  Só 1.071 relatos produziram validação nova.
- **O `knowledge_version` por geração impõe um custo quadrático acumulado**
  (soma de O(N) por geração): ~0,6 + 2,3 + 4,3 + 8,3 + 8,8 s nos estágios
  medidos — pequeno por geração, mas é o único termo que garante que
  gerações tardias sejam sempre mais lentas que as iniciais, mesmo sem
  nenhuma outra mudança.
- **Risco de capacidade do tmpfs**: `/tmp` tem ~800 MB; o banco sintético
  reconstruído já ocupa 139 MB, e o relato contemporâneo fala em centenas de
  MB numa geração — a margem até o teto do tmpfs é estreita para as 14
  gerações restantes (não verificado: sem o banco real).
- **A variância (49,6 s ↔ 193,9 s) torna o tempo por geração imprevisível**,
  o que compromete qualquer planejamento de prazo para as gerações 21–34.

## 8. Impacto potencial no projeto

- O padrão "1 conexão + 1 commit por evento, 3× por relato" existe em todo
  uso de `CollectiveMemory` via `Episode.report_discovery` — não é específico
  do experimento 12×12. Qualquer experimento longo com descoberta espacial
  densa (grade fina de 10×10 por célula) paga ~4.200 transações por geração
  de 30 indivíduos × ~220 ticks, e o custo escala com ticks × indivíduos,
  não com aprendizado.
- `knowledge_version` como exportação integral + hash é um custo O(N) por
  geração embutido em `begin_generation` para **todo** coordenador com
  memória coletiva — cresce com o tempo de vida do experimento, não com a
  geração corrente.
- A amplificação ~3× do payload e a ausência de índice em
  `validation_history(record_id)` aumentam volume em disco e o custo da
  exportação; são secundários, mas baratos de verificar numa próxima frente.
- O uso de tmpfs de ~800 MB para o banco de uma rodada longa é um risco
  operacional: se o banco + WAL ultrapassar o teto, a escrita falha no meio
  da geração (não observado neste experimento — risco, não fato).

## 9. Como reproduzir (comandos/leitura, sem modificar nada)

Tudo abaixo é somente leitura do repositório; os benchmarks escrevem só em
`/tmp/bench-m9/` (efêmero) e não tocam no worktree nem nos resultados.

```bash
# 1. Confirmar o branch/commit e que o worktree corresponde ao commit
cd ~/workspace/nlg-experimento-12x12
git rev-parse experiment/key-door-teleport-12x12-2026-12-09 origin/experiment/key-door-teleport-12x12-2026-12-09
git show e9843de9:scripts/run_key_door_teleport_12x12.py | diff - scripts/run_key_door_teleport_12x12.py

# 2. Tempos por geração e contagens (results.json / JSONL)
python3 -c "
import json
d = json.load(open('/home/hatch/workspace/experimento-chave-teleporte-12x12/results.json'))
for g in d['generations']:
    print(g['generation'], g['elapsed_seconds'], g['discoveries_new'], g['discoveries_known'], g['mean_final_tick'])
print('total report_discovery =', sum(g['discoveries_new'] + g['discoveries_known'] for g in d['generations']))
"

# 3. Caminho quente: relato por mudança de célula + 3 conexões
grep -n "current_cell != previous_cell" -A 12 src/neural_link_game/engine/episode.py
sed -n '2627,2660p' src/neural_link_game/engine/episode.py   # is_validated -> classify -> is_validated
sed -n '189,199p' src/neural_link_game/memory/collective_memory.py  # _connection: abre, comita, fecha
sed -n '393,398p' src/neural_link_game/evolution/coordinator.py    # knowledge_version por geração
sed -n '883,943p' src/neural_link_game/memory/collective_memory.py  # knowledge_version + export integral

# 4. Benchmark em estágios (banco sintético com o volume real; ~80 s)
~/workspace/nlg-musa-venv/bin/python /tmp/bench-m9/bench2.py
# Repetição do triplo a 88k linhas (sensibilidade à carga da VM):
~/workspace/nlg-musa-venv/bin/python /tmp/bench-m9/bench3.py
# Comparar a carga da VM durante a medição:
uptime

# 5. Confirmar a ausência do banco original (nada a inspecionar)
ls /tmp/nlg-12x12-memory /tmp/nlg-12x12-run.log 2>&1
find ~/workspace /tmp -maxdepth 3 -name '*.sqlite3' 2>/dev/null
```

## 10. O que precisa ser investigado ou corrigido posteriormente

1. **Medir o experimento com instrumentação, não inferir**: na próxima rodada,
   registrar por geração (a) tempo dentro de `report_discovery` /
   `classify_and_record` / `knowledge_version` (profiling por fase),
   (b) `load average` e CPU da VM, (c) tamanho do banco + WAL + contagem de
   linhas por tabela ao fim de cada geração. Sem isso, a partilha entre
   "custo do banco" e "contenção da VM" continua indeterminada.
2. **Preservar o banco**: copiar `collective.sqlite3` (com `wal_checkpoint`)
   para o diretório de resultados ao fim da rodada, em vez de deixá-lo num
   tmpfs efêmero. É o artefato que esta frente mais sentiu falta.
3. **Verificar o fator de escrita real** ("~700 MB por geração"): medir bytes
   escritos (ex.: `/proc/<pid>/io`, `write_bytes`) numa rodada curta, com o
   banco em disco e em tmpfs, para confirmar ou refutar a afirmação do README.
4. **Reavaliar o relato por mudança de mini-célula**: 98,8% dos relatos são
   `known` e pagam o caminho completo. Investigar (sem implementar aqui) se
   o relato pode ser evitado ou adiado para células já validadas — mas só
   após medir quanto do tempo por geração é de fato esse caminho (item 1).
5. **Reavaliar `knowledge_version` por geração**: exportação integral +
   hash a cada `begin_generation`. Investigar alternativas (hash incremental,
   versão por contador) — após medir (item 1).
6. **Índice em `validation_history(record_id)`** e deduplicação do payload
   (3 cópias por relato): verificar custo real antes de mudar; são
   secundários pelos números desta frente.
7. **Capacidade do tmpfs**: antes de rodar as gerações 21–34, verificar o
   teto de `/tmp` (~800 MB nesta VM) contra o tamanho projetado do banco.
8. **Não re-executar a suíte completa como parte desta frente**: a tentativa
   posterior de rodar a suíte completa foi encerrada por SIGTERM após ~48 min
   sem saída (contexto registrado na tarefa; fora do escopo desta frente, que
   não rodou a suíte nem re-executou gerações).

## Resumo das conclusões classificadas

| Conclusão | Classificação |
|---|---|
| Custo fixo dominante: ~4.206 relatos/geração × 3 conexões/commits, ~19 s/geração nas taxas medidas, até ~145 s sob contenção | **CONFIRMADO** |
| `knowledge_version` = exportação integral O(N) 1×/geração, 0,6 s → 8,8 s | **CONFIRMADO** |
| Amplificação ~3× do payload da observação no SQLite | **CONFIRMADO** |
| Commit por registro, sem loteamento, em todo o caminho quente | **CONFIRMADO** |
| Contenção de CPU da VM compartilhada como principal fator do crescimento 50 s → 190 s | **PROVÁVEL** |
| "Centenas de MB em disco" ao fim do experimento | **PROVÁVEL** (139,3 MB medidos no banco sintético) |
| Crescimento 50 s → 190 s explicado integralmente pelo crescimento do banco | **NÃO CONFIRMADO** (medido: ~+13 s; observado: ~+144 s; série ruidosa) |
| "~700 MB escritos por geração" | **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS** |
| Tamanhos/contagens reais das tabelas e índices do banco original | **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS** |
| Carga da VM durante o experimento | **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS** |
| Varreduras completas de tabela no caminho quente | **REFUTADO** |
| `query_for_agent` / `pending_rewards` / genealogia / histórico como drivers | **REFUTADO** |

**Causa do crescimento 50 s → 190 s (resposta curta):** o tempo por geração é
dominado por um custo fixo — ~4.206 relatos de descoberta por geração, cada um
pagando 3 conexões SQLite com commit (`report_discovery` → `is_validated` +
`classify_and_record` + `is_validated`), sem loteamento — que mede ~19 s em
condições moderadas e ~145 s sob a contenção de CPU observada nesta VM
compartilhada. Sobre ele soma-se um único termo que cresce de fato com o
banco, o `knowledge_version` (exportação integral por geração, 0,6 s → 8,8 s).
O crescimento dependente do tamanho do banco explica só ~+13 s dos +144 s
observados; o restante é ruído de contenção exógena (série não monótona, gen 19
de volta a 65,5 s), cuja magnitude durante o experimento não pode ser
verificada porque o `run.log` e o banco foram perdidos com o tmpfs.
