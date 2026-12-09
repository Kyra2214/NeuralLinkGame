# Módulo 10 — Testes e reprodução

**Frente 10 da investigação forense do experimento 12×12.**
**Data da auditoria:** 2026-12-09 · **Branch:** `experiment/key-door-teleport-12x12-2026-12-09`
**Commit auditado:** `e9843de99db7763c4feeec1f1762498379de50a2` (conteúdo confirmado por
sha256 dos arquivos no worktree local `~/workspace/nlg-experimento-12x12`, que está com
HEAD em `04fd932d` — main — mas contém os arquivos do experimento como untracked,
byte-idênticos ao commit `e9843de9`).
**Natureza:** somente investigação e documentação. Nenhum código, teste ou dado foi
alterado. Os únicos testes executados foram os 14 do próprio arquivo do experimento,
com `pytest -p no:cacheprovider`, escrevendo apenas em diretórios temporários; o
`git status` ao fim é idêntico ao do início (4 entradas untracked, nenhuma modificação).

## 1. Objetivo

Verificar os 14 testes novos em `tests/test_experiment_key_door_teleport_12x12.py`:
identificar exatamente o que cobrem e o que **não** cobrem (teste por teste, contra
cenário/mapa, cadeia de objetivos, teleporte, inimigos, armadilhas, métricas do runner
e validação de caminho com porta). Não declarar a suíte completa aprovada: ela não foi
executada após as alterações deste experimento. Listar o que seria necessário para
reproduzir o experimento e o que hoje impede a reprodução exata.

## 2. Arquivos examinados

| Arquivo | Papel |
|---|---|
| `tests/test_experiment_key_door_teleport_12x12.py` (350 linhas, 14 testes) | Objeto da auditoria |
| `scripts/run_key_door_teleport_12x12.py` | Runner exercitado por 2 dos 14 testes |
| `src/neural_link_game/examples/key_door_teleport_12x12.py` | Cenário exercitado pelos testes |
| `docs/experiments/key-door-teleport-12x12/RELATORIO-FINAL.md` §7.7 | Afirmação "os 14 testes novos passaram; suíte completa pendente" |
| `docs/experiments/key-door-teleport-12x12/README.md` ("Pendente") | Afirmação "os 14 testes novos passam, mas a suíte inteira não foi executada" |
| `docs/experiments/key-door-teleport-12x12/results.json` (`parameters`) | Parâmetros registrados da rodada (seed, memória, políticas) |
| `pyproject.toml` | Dependências do projeto (nenhuma de runtime; Python ≥ 3.11) |
| `~/workspace/nlg-experimento-12x12/.pytest_cache/v/cache/lastfailed` | Artefato de cache pré-existente (ver §5.4) |

## 3. Fluxo real encontrado

- Os 14 testes usam um agente guiado por waypoints (controlador direto sobre
  `EpisodeRunner.step`, com `_drive` até 0,15 unidades do alvo) e asserções com folga
  para os empurrões dos inimigos. Nada neles depende de sorte, exceto os 2 testes do
  runner, que rodam o experimento real (seed 7) e dependem de determinismo do motor.
- 12 testes são rápidos (unidade/integração do cenário, sem evolução): montagem do mapa,
  cadeia de objetivos, chave, porta, teleporte, inimigos.
- 2 testes rodam o runner de verdade (`run_experiment` importado do script por
  `importlib`): 3 gerações × 30 indivíduos (regressão da morte por armadilha) e
  1 geração × 4 indivíduos × 60 passos (fumaça de métricas).
- O arquivo não testa o `results.json`/`results-individuals.jsonl` produzidos na
  rodada real, nem as métricas agregadas do runner (stuck, teleporte, encontros,
  descobertas), nem determinismo entre duas execuções.

## 4. Evidências no código (com arquivo:linha)

Testes citados como `tests/test_experiment_key_door_teleport_12x12.py:<linha>`.

- `test_map_builds_with_expected_shape_and_ids` (:88): fase 12×12, `START == (0,0)`,
  `GOAL == (11,11)`, `KEY_CELL == (6,6)`, `DOOR_CELL == (10,11)`, porta `block-0007`,
  chave `block-0008`, 3 inimigos, 2 teleportes.
- `test_map_ascii_matches_grid_params` (:109): ASCII 12×12, posições de A, B, K, D, T, E.
- `test_objectives_are_chained_collect_open_reach` (:123): objetivos
  `collect-gold-key` → `open-gold-door` (pré-requisito: chave) → `reach-point-b`
  (pré-requisito: porta); alvo do REACH é a entidade `goal`.
- `test_reachability_validation_is_explicit_about_the_closed_door` (:134): motor
  `path_exists` com porta fechada = `False`; alcançáveis com porta passável (chave,
  porta, B) = `True`; chave alcançável com porta fechada = `True`.
- `test_grid_params_do_not_overlap_blocks_or_cover_a_or_b` (:147): `build_grid_phase`
  não rejeita os `GRID_PARAMS`.
- `test_key_collection_adds_gold_key_to_inventory` (:157): aproximação **diagonal**
  coleta a chave, desabilita a entidade e adiciona `gold-key` ao inventário.
- `test_key_collection_cardinal_approach_is_blocked_at_the_touch_boundary` (:174):
  aproximação **ortogonal** NÃO coleta (agente para a 0,7000000000000002; `_entities_touch`
  usa `<=` sem tolerância). O teste **fixa o bug como comportamento esperado**.
- `test_door_blocks_without_key_and_opens_with_key` (:192): sem chave, 60 ticks contra
  a porta não entram na célula (10,11); com chave, coleta, volta, porta abre,
  atravessa até B, `phase_state == "won"`, `status == "success"`.
- `test_door_rule_requires_the_same_key_id` (:224): regra `has_item`/`gold-key` →
  `open_door` na porta `block-0007` (checagem estática das propriedades).
- `test_teleporter_works_both_ways` (:239): pisar em (9,4) leva para perto de (3,8) e
  vice-versa, com saída do pad e rearme (cooldown 1).
- `test_enemies_present_with_patrol_and_pursue` (:260): 3 inimigos, comportamentos
  `patrol, patrol, pursue`; o `pursue` tem alvo `$agent` e `detection_range == 5.0`;
  as 3 entidades existem no mundo.
- `test_teleport_destinations_are_outside_b_room` (:274): destinos (9,4) e (3,8) fora
  do cômodo; vizinhos ortogonais de B são só {(10,11), (11,10)}. É um teste estático
  de constantes, não do motor.
- `test_runner_completes_three_generations_despite_trap_death` (:285): roda 3 gerações
  reais (seed 7, 30 indivíduos, 550 passos); exige `generations == 3`,
  `generations[0]["reached_b"] == 1`, 90 linhas no JSONL, ao menos uma morte na
  geração 2, nenhum `status == "running"`, `death_processing_steps >= 0`. Lento
  (~3 min, segundo o docstring).
- `test_smoke_runner_runs_one_small_generation_and_produces_metrics` (:322): roda 1
  geração (4 indivíduos, 60 passos); exige arquivos gerados, 4 linhas no JSONL,
  `coverage_cells >= 1`, `coverage_pct > 0`, presença de `best_score`/`mean_score`.
- Auxiliares: `_runner` (:54, seed 7, 550 passos), `_place` (:63, teleporte do agente
  para depuração), `_drive` (:72, guia até < 0,15 do alvo), `_door` (:85).

## 5. Evidências nos resultados

### 5.1 Execução dos 14 testes nesta auditoria (venv `~/workspace/nlg-musa-venv`, Python 3.12.3)

| Grupo | Comando | Resultado |
|---|---|---|
| 12 testes sem runner | `PYTHONPATH=src …/bin/pytest tests/test_experiment_key_door_teleport_12x12.py -k "not runner" -q -p no:cacheprovider` | **12 passed em 3,28 s** |
| 2 testes do runner | `PYTHONPATH=src …/bin/pytest tests/test_experiment_key_door_teleport_12x12.py -k "runner" -q -p no:cacheprovider` | **2 passed em 441,62 s (7 min 21 s)** |
| **Total** | | **14 passed, 0 failed** |

Os testes do runner escrevem somente em `tmp_path` (saídas descartáveis) e usam
memória coletiva temporária; nenhuma alteração no repo ou nos resultados originais.
Observação: o tempo real (7 min 21 s para os 2 testes) superou a estimativa de "~3 min"
do docstring do teste de 3 gerações — o ritmo depende do crescimento da memória
coletiva e da carga da máquina; não é um valor fixo.

### 5.2 Mapa teste por teste: o que cobre e o que NÃO cobre

| Teste | Cobre | NÃO cobre |
|---|---|---|
| `test_map_builds_with_expected_shape_and_ids` | Forma 12×12, ids de porta/chave, contagens de inimigos/teleportes | Posições de paredes, armadilhas e rotas de inimigos; raios (teleporte, armadilha) |
| `test_map_ascii_matches_grid_params` | ASCII ↔ grade nas posições marcadas | Que o ASCII é o mapa efetivamente carregado pelo motor em execução (o teste lê a constante, não o mundo) |
| `test_objectives_are_chained_collect_open_reach` | Cadeia e pré-requisitos (estrutura) | Que a cadeia se comporta em execução com cérebros reais; que REACH vence por raio 0,95 sem entrar em (11,11) |
| `test_reachability_validation_is_explicit_about_the_closed_door` | Validação de caminho com porta fechada/aberta (o ponto central da investigação do motor) | O `path_exists` do motor isoladamente (é exercido via `validate()`); rotas alternativas |
| `test_grid_params_do_not_overlap_blocks_or_cover_a_or_b` | Ausência de sobreposição/blocos sobre A/B | Qualquer outra validação de `build_grid_phase` |
| `test_key_collection_adds_gold_key_to_inventory` | Coleta diagonal, inventário, desativação da chave | Coleta ortogonal (ver próximo teste: ela falha); coleta por cérebro neural (só por waypoint) |
| `test_key_collection_cardinal_approach_is_blocked_at_the_touch_boundary` | **Documenta o bug** do limite 0,7 sem tolerância | Não corrige; nenhum teste conta quantos indivíduos do experimento real perderam a chave por isso |
| `test_door_blocks_without_key_and_opens_with_key` | Bloqueio sem chave; abertura com chave; vitória completa guiada até B | **Que a porta abre à distância**: o teste leva o agente até a porta depois da coleta, então não distingue "abriu porque chegou" de "abriu porque tem a chave". A abertura remota (confirmada no Módulo 08) não tem teste. |
| `test_door_rule_requires_the_same_key_id` | Regra estática `has_item` → `open_door` com o mesmo `key_id` | Comportamento dinâmico da regra (proximidade — inexistente — ou `once`) |
| `test_teleporter_works_both_ways` | Teleporte nos dois sentidos, rearme após sair do pad | A heurística de detecção de teleporte do runner (salto ≥ 2 células); teleporte sob empurrão de inimigo; teleporte com cooldown em sequência rápida |
| `test_enemies_present_with_patrol_and_pursue` | Presença, comportamentos, alvo e alcance de detecção | **Qualquer dinâmica de inimigo**: perseguição efetiva, empurrão, bloqueio, ausência de dano por contato, métricas de encontro do runner |
| `test_teleport_destinations_are_outside_b_room` | Constantes de destino fora do cômodo (estático) | Nada do motor; é uma asserção sobre literais |
| `test_runner_completes_three_generations_despite_trap_death` | Regressão do travamento por morte em armadilha (geração 2, seed 7); 3 gerações completam; JSONL com 90 linhas; `reached_b == 1` na gen 0 | Métricas agregadas além de `reached_b` e tamanho da população; gerações 3–20; o conteúdo das 90 linhas (só contagem e `status != running`) |
| `test_smoke_runner_runs_one_small_generation_and_produces_metrics` | Fumaça: arquivos gerados, 4 linhas, cobertura > 0, presença de `best_score`/`mean_score` | **Valores** de qualquer métrica (só existência e `coverage >= 1`); stuck, teleporte, encontros, descobertas, chave, porta, B |

### 5.3 O que NENHUM dos 14 testes cobre (lacunas)

1. **Métricas do runner**: `stuck` (limiar 50), detecção de teleporte (salto ≥ 2),
   encontros/fugas/`trapped_or_pursued`, descobertas (new/validated/late/known),
   `death_tick` vs `final_tick`, `mean_final_tick`, `completion_rate`,
   `survival_rate`. A auditoria do Módulo 08 recomputou essas agregações a partir do
   JSONL e encontrou 0 divergências — mas isso foi feito **fora** da suíte; nenhum
   teste automatizado faria essa reconciliação novamente.
2. **Semântica de REACH por raio**: nenhum teste verifica que a vitória ocorre a
   ≤ 0,95 do centro de B sem entrar em (11,11), nem que a célula (11,11) nunca é
   visitada numa vitória. O teste de porta atravessa até o **centro** de B, passando
   longe do limiar.
3. **Abertura remota da porta**: nenhum teste coleta a chave longe da porta e observa
   `is_open` sem se aproximar dela.
4. **Armadilhas além do travamento**: dano por contato, morte como única fonte de
   `entity.died`, `death_processing_steps == 1` — só o efeito colateral (travamento)
   é testado, não o mecanismo.
5. **Inimigos além da presença**: nenhum teste de dinâmica (perseguição, empurrão,
   ausência de dano) nem das métricas de encontro.
6. **Descobertas e memória coletiva**: validação por 2 indivíduos, `late_validation`,
   recompensa +2, saturação de novidade — nada testado.
7. **Piso de score (−30) e teto de 550 passos**: nenhum teste verifica os motivos de
   fim de episódio nem que o teto de 550 nunca amarrou.
8. **Determinismo/reprodução**: nenhum teste roda o mesmo experimento duas vezes e
   compara. O teste de 3 gerações **fixa implicitamente** valores da seed 7
   (`reached_b == 1` na gen 0, morte na gen 2) — é a única âncora de reprodutibilidade
   existente, e ela cobre só 3 das 21 gerações.
9. **Consistência results.json × JSONL**: nenhum teste.
10. **O experimento completo (35 gerações)**: inexistente como teste; o teste mais
    longo cobre 3 gerações.

### 5.4 Suíte completa: fato, não veredicto

- **A suíte completa (~2.807 testes na main, segundo o RELATORIO-FINAL §7.7; ~2.300
  funções `def test_` por contagem direta em `tests/`, a diferença sendo
  parametrização) NÃO foi executada após as alterações deste experimento.**
  O RELATORIO-FINAL §7.7 e o README ("Pendente") declaram isso explicitamente.
  **Não declaro a suíte aprovada nem reprovada — declaro-a não executada.**
- A tentativa de rodá-la foi encerrada por SIGTERM após ~48 min sem saída, segundo o
  relato da missão recebido por esta auditoria. **Não há log preservado dessa
  tentativa** (`/tmp/nlg-12x12-run.log` e `/tmp/nlg-12x12-memory`, citados no README,
  não existem mais — `/tmp` é efêmero); portanto o SIGTERM é registrado aqui como
  **fato relatado, não verificado independentemente** por esta frente.
- Artefato sem explicação verificável: `.pytest_cache/v/cache/lastfailed` no worktree
  contém `{"tests/test_experiment_key_door_teleport_12x12.py": true}`. A chave é o
  arquivo (não um nó de teste), o que sugere erro de coleta ou execução interrompida,
  mas **não é possível determinar quando, por quem ou por que** essa entrada foi
  escrita — e as execuções desta auditoria usaram `-p no:cacheprovider`, logo não a
  alteraram. Classificação: **NÃO VERIFICÁVEL**.
- Relevância: o experimento **não alterou nenhum arquivo do motor** (só adicionou
  cenário, script, testes e documentos), o que reduz — mas não elimina — o risco de
  regressão na suíte completa. A adição de `src/neural_link_game/examples/
  key_door_teleport_12x12.py` e dos 14 testes é o único código novo no caminho de
  importação da suíte.

## 6. Causa-raiz confirmada ou hipótese ainda não confirmada

| Conclusão | Classificação | Base |
|---|---|---|
| Os 14 testes passam nesta auditoria (12 em 3,28 s; 2 do runner em 441,62 s) | **CONFIRMADO** | Execução direta (§5.1) |
| Os 14 testes cobrem cenário/mapa/cadeia/teleporte/inimigos (presença) e a regressão da morte por armadilha | **CONFIRMADO** | Leitura teste por teste (§4, §5.2) |
| Os 14 testes NÃO cobrem métricas do runner, REACH por raio, abertura remota da porta, dinâmica de inimigos, descobertas/memória coletiva, motivos de fim, determinismo nem consistência JSON×JSONL | **CONFIRMADO** | Ausência verificada no arquivo (§5.3) |
| A suíte completa não foi executada após as alterações do experimento | **CONFIRMADO** | RELATORIO-FINAL §7.7 + README "Pendente" |
| A tentativa de rodar a suíte completa foi encerrada por SIGTERM após ~48 min sem saída | **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS** (fato relatado) | Sem log preservado; relato da missão |
| A entrada `lastfailed` apontando o arquivo de testes do experimento indica uma falha anterior | **NÃO VERIFICÁVEL** | Artefato de cache sem contexto (quando/por quê desconhecidos) |
| O teste de 3 gerações ancora a reprodutibilidade da seed 7 nas 3 primeiras gerações | **CONFIRMADO** | Asserções `reached_b == 1` (gen 0) e morte na gen 2 (§4) |
| A ausência de alteração no motor reduz o risco de regressão na suíte completa | **PROVÁVEL** | Nenhum arquivo do motor foi alterado (RELATORIO-FINAL §3 + `git show e9843de9 --stat`: só cenário, script, testes e docs) |

## 7. Impacto no experimento

- Os 14 testes **sustentam o cenário** (o mapa é o pretendido, a cadeia funciona, o
  teleporte funciona nos dois sentidos, a regressão da morte por armadilha está
  coberta), mas **não sustentam as métricas**: tudo o que o Módulo 08 auditou
  (agregações, semântica de porta/REACH/descobertas/score) não tem nenhum teste
  automatizado. Se o runner mudar, nada acusará a mudança — a auditoria manual deste
  módulo foi o único controle.
- O teste que fixa o bug da coleta ortogonal como comportamento esperado (§4,
  `test_key_collection_cardinal_approach...`) é um risco de fossilização: um futuro
  conserto do motor quebrará esse teste por desenho (o próprio teste avisa que deve
  ser atualizado), o que é correto como documentação, mas exige atenção na hora da
  correção.
- A afirmação do relatório "os 14 testes novos passaram" foi **confirmada** nesta
  auditoria — mas com ressalva de tempo: os 2 testes do runner levaram 7 min 21 s
  aqui, contra "~3 min" estimados. Em CI ou máquina carregada, esses testes são os
  primeiros candidatos a timeout.

## 8. Impacto potencial no projeto

- **A suíte completa é o portão de integração e está sem veredicto**: qualquer
  integração do branch do experimento (ou de trabalho derivado dele) sem rodar a
  suíte completa assume um risco não quantificado. O fato de o experimento não tocar
  o motor mitiga, mas a suíte inclui os 14 testes novos e o novo módulo de exemplo —
  e o tempo de execução (~48 min até o SIGTERM, sem saída) sugere que a suíte pode
  ter um problema de duração/robustez próprio, independente deste experimento.
- **Testes de experimento sem testes de métricas** são um padrão a corrigir: futuros
  runners deveriam ter um teste de reconciliação (gerar N gerações pequenas e
  recomputar os agregados a partir do JSONL), um teste de determinismo (mesma seed,
  duas vezes) e testes de semântica (REACH por raio, abertura remota da porta).
- **O SIGTERM sem log** é um problema de processo: tentativas longas sem saída
  incremental (`-v`, log em arquivo durável) não deixam evidência do ponto de falha.
  A próxima tentativa da suíte completa deveria rodar com saída em arquivo no
  workspace e progresso visível.

## 9. Como reproduzir (comandos/leitura, sem modificar nada)

```bash
# --- Reproduzir os 14 testes (verificado nesta auditoria) ---
cd ~/workspace/nlg-experimento-12x12
PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/pytest \
  tests/test_experiment_key_door_teleport_12x12.py -q -p no:cacheprovider
# Esperado: 14 passed (12 em ~3 s; 2 do runner em ~7 min).

# --- Reproduzir o experimento (35 gerações; a rodada original parou em 21) ---
# Branch e commit:
git checkout experiment/key-door-teleport-12x12-2026-12-09  # HEAD e9843de9
# Comando (docstring de scripts/run_key_door_teleport_12x12.py):
PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/python \
  scripts/run_key_door_teleport_12x12.py \
  --generations 35 --population 30 --seed 7 --max-steps 550 \
  --output-dir docs/experiments/key-door-teleport-12x12 \
  --memory-dir /tmp/nlg-12x12-memory
# Dependências: Python 3.12 (venv ~/workspace/nlg-musa-venv); o projeto não
# declara dependências de runtime (pyproject.toml: dependencies = []); pytest
# só para os testes. Tempo esperado: ~40 min para 21 gerações (50–190 s/geração,
# piorando com a memória coletiva); ~1 h+ para as 35.

# --- Verificar a suíte completa (pendente; NÃO rodar sem combinar antes) ---
PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/pytest tests/ -q -p no:cacheprovider
# Atenção: a tentativa anterior foi encerrada por SIGTERM após ~48 min sem saída.
# Rode com saída em arquivo durável e progresso visível, ex.:
#   ... pytest tests/ -q > ~/workspace/suite-12x12.log 2>&1
```

## 10. O que precisa ser investigado ou corrigido posteriormente

1. **Rodar a suíte completa** após as alterações do experimento, com log durável e
   progresso visível, antes de qualquer integração. Registrar duração, resultado e o
   ponto exato de falha, se houver — e investigar o SIGTERM anterior (timeout do
   ambiente? OOM? travamento em teste específico?) com evidência, não com relato.
2. **Esclarecer a entrada `lastfailed`** do `.pytest_cache` (qual execução a gerou e
   por quê); se for resíduo de execução interrompida, limpar o cache e documentar.
3. **Adicionar testes de métricas do runner**: reconciliação results.json × JSONL em
   gerações pequenas; determinismo (mesma seed, duas execuções, mesmos agregados);
   semântica de REACH por raio (vitória sem entrar em (11,11)); abertura remota da
   porta (coletar longe e observar `is_open`); `death_processing_steps == 1` e
   `final_tick − death_tick == 1`.
4. **Adicionar testes de dinâmica de inimigos** (perseguição/empurrão/bloqueio e
   ausência de dano) e de armadilha (dano por contato), hoje só cobertos por presença.
5. **Revisar o teste que fixa o bug da coleta ortogonal** quando o motor ganhar
   tolerância em `_entities_touch` (o teste já prevê a atualização).
6. **Reduzir o custo dos 2 testes do runner** (7 min 21 s aqui) ou marcá-los como
   lentos (`pytest.mark.slow`), para não travar a suíte completa por timeout.
7. **Preservar artefatos de reprodução**: log do runner e memória coletiva (ou ao
   menos seu hash/estado final) em local durável, com o comando exato usado — hoje
   `/tmp/nlg-12x12-run.log` e `/tmp/nlg-12x12-memory` se perderam, e a reprodução
   exata depende de recriar a memória coletiva do zero (o `results.json` registra
   `memory_dir: /tmp/nlg-12x12-memory`, que não existe mais).
