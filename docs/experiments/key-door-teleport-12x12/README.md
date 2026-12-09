# Experimento 12×12 — chave, porta, inimigos e teleporte

Data: 2026-12-09 · Branch: `experiment/key-door-teleport-12x12-2026-12-09`
(base `main` 04fd932d) · Seed: 7 · 30 indivíduos por geração ·
vida: 550 ticks/steps por episódio (teto; o episódio pode terminar antes por
vitória, morte ou piso de score −30).

## ⚠️ STATUS: PARCIAL — 21 de 35 gerações (0–20); 630 indivíduos

O experimento foi **interrompido por ordem do usuário** (encerramento com o
material no git mesmo com erros). Gerações 21–34 (14 gerações) **não
rodaram**. Todos os números abaixo são das **21 gerações concluídas
(0–20)** — nada das gerações pendentes foi estimado ou inventado.

Tempo: ~40 min para as 21 gerações (ritmo de ~50–190 s/geração, piorando
com o crescimento da memória coletiva).

## Mapa

Ver `map.json` (grade + ASCII + validação). A em (0,0), B em (11,11).
A chave (`gold-key`) está em (6,6); a porta (`block-0007`) em (10,11) é a
única entrada do cômodo de B — o outro vizinho ortogonal de B, (11,10), é
parede. Teleporte em par (`tp-1`): (9,4) ↔ (3,8), fora do cômodo.
Inimigos: 2× patrol, 1× pursue (alvo `$agent`, detecção 5,0). Armadilhas em
(8,4) e (4,8). Paredes formam corredores sem dividir o mapa.

```
A . . # . . . . . . . .
. . . # . . . # . . . .
. . . . . . . # . . . .
. . # # . . . . . . . .
. . . . . . E . X T . .
. . . . . . . . . . . .
. . . . . . K . . . E .
. . . . # . . . # # . .
. . . T X . . . . . . .
. . E . . . . . . . . .
. . . . . . . . . . . #
. . . . . . . . . . D B
```

## O que o motor já tinha / o que foi implementado

Motor (nada criado): `build_grid_phase` (montagem/validação da grade),
chave/porta (`door`/`key`, regra `has_item` → `open_door`), teleporte
(pares por `pair_id`), inimigos patrol/pursue (sem dano por contato),
armadilhas (única fonte de morte além de teleporte perigoso — nenhum aqui),
objetivos COLLECT/ACTIVATE/REACH, `EvolutionCoordinator` (a mesma API que
o `CoreService` usa por baixo de `experiments.create` /
`experiments.run_generation`), `CollectiveMemory` (descobertas + validação).

Implementado neste experimento (branch, sem tocar a `main`):

- `src/neural_link_game/examples/key_door_teleport_12x12.py` — o mapa, a
  cadeia de objetivos COLLECT → ACTIVATE → REACH (o `build_grid_phase` só
  cria `reach-point-b`) e a validação de alcançabilidade com a porta tratada
  como passável (o `path_exists` do motor devolve `False` por desenho, pois
  a porta fechada é a única passagem até B).
- `scripts/run_key_door_teleport_12x12.py` — runner de gerações discretas
  com amostragem por tick (porta/chave/inimigos) e extração de métricas por
  indivíduo e por geração. Inclui o passo extra de finalização de episódios
  de mortos por armadilha (ver limitações, item 6).
- `tests/test_experiment_key_door_teleport_12x12.py` — testes do cenário
  (montagem, chave/porta, teleporte nos dois sentidos, inimigos, fumaça do
  runner, regressão das 3 gerações com morte por armadilha).

## Definições das métricas

- **Cobertura**: células 12×12 distintas visitadas (da trajetória do
  agente), por geração (união) e acumulada; 144 no total. O mapa individual
  do motor usa mini-células 10×10 por célula — o nº de mini-células é
  registrado por indivíduo como referência.
- **Descobertas**: eventos `discovery.new` / `discovery.known` do
  `ScoreTracker`. Atenção: uma descoberta só vira `discovery.new` (+2)
  quando é inédita E validada por ≥2 indivíduos no mesmo contexto — a
  validação quase sempre chega depois do episódio, como recompensa tardia
  (`late_validation`). A extração é feita depois de `complete_generation`,
  que aplica essas recompensas; extrair antes zeraria as descobertas.
- **Teleporte**: salto de ≥2 células 12×12 entre dois ticks consecutivos
  (o agente anda no máximo ~1 célula por tick; só o teleporte salta).
- **Preso (stuck)**: mesma célula 12×12 por ≥50 ticks consecutivos.
  "Contornou" = o trecho preso terminou antes do fim do episódio.
- **Inimigos**: encontro = entrar no raio de detecção (5,0) de qualquer
  inimigo; "fugiu" = o encontro terminou porque o agente saiu do raio;
  "preso/perseguido" = encontro com ≥100 ticks, ou ainda em curso no fim
  do episódio com ≥50 ticks dentro do raio. Mortes por inimigo = 0 por
  desenho do motor (não há dano por contato).
- **Chave/porta/B**: tick da coleta, chegada à porta COM a chave (célula
  adjacente à porta num tick ≥ tick da coleta), tick da abertura, chegada
  em B (`status == "success"`, os três objetivos concluídos).
- **Morte por armadilha**: o `ScoreTracker` registra `entity.died` no tick
  da morte (`death_tick`).

## Resultados por geração (21 gerações, 630 indivíduos)

| gen | cobertura | desc (val) | tel (indiv.) | presos (recup.) | encontros (fugiu) | presos/perseg. | chaves | porta c/ chave | abriu | B | melhor | média |
|----:|----------:|-----------:|-------------:|----------------:|------------------:|---------------:|-------:|---------------:|------:|--:|-------:|------:|
| 0 | 88 (61,1%) | 302 (302) | 4 (3) | 9 (3) | 16 (2) | 14 | 1 | 1 | 1 | **1** | 142 | -23,53 |
| 1 | 65 (45,1%) | 54 (54) | 3 (2) | 8 (4) | 30 (1) | 30 | 0 | 0 | 0 | 0 | 44 | -42,73 |
| 2 | 54 (37,5%) | 233 (233) | 5 (2) | 11 (4) | 31 (3) | 29 | 0 | 0 | 0 | 0 | 42 | -26,83 |
| 3 | 60 (41,7%) | 62 (62) | 1 (1) | 26 (11) | 29 (2) | 27 | 1 | 0 | 1 | 0 | 12 | -31,20 |
| 4 | 33 (22,9%) | 80 (80) | 0 (0) | 21 (8) | 32 (11) | 27 | 0 | 0 | 0 | 0 | 18 | -27,67 |
| 5 | 43 (29,9%) | 18 (18) | 2 (1) | 24 (8) | 28 (13) | 23 | 0 | 0 | 0 | 0 | -9 | -29,83 |
| 6 | 49 (34,0%) | 67 (67) | 17 (11) | 16 (5) | 27 (6) | 23 | 0 | 0 | 0 | 0 | 20 | -22,80 |
| 7 | 52 (36,1%) | 28 (28) | 9 (8) | 21 (8) | 32 (8) | 25 | 0 | 0 | 0 | 0 | -14 | -31,80 |
| 8 | 80 (55,6%) | 26 (26) | 9 (5) | 12 (7) | 34 (17) | 25 | 1 | 0 | 1 | 0 | -18 | -32,33 |
| 9 | 69 (47,9%) | 7 (7) | 11 (6) | 16 (5) | 38 (19) | 27 | 1 | 0 | 1 | 0 | -20 | -33,90 |
| 10 | 70 (48,6%) | 17 (17) | 12 (9) | 16 (6) | 33 (19) | 19 | 0 | 0 | 0 | 0 | 1 | -32,90 |
| 11 | 56 (38,9%) | 25 (25) | 10 (10) | 21 (7) | 35 (16) | 22 | 0 | 0 | 0 | 0 | 17 | -29,77 |
| 12 | 59 (41,0%) | 1 (1) | 6 (6) | 10 (3) | 37 (14) | 24 | 0 | 0 | 0 | 0 | -1 | -41,67 |
| 13 | 58 (40,3%) | 47 (47) | 11 (10) | 21 (5) | 57 (36) | 16 | 0 | 0 | 0 | 0 | 0 | -28,00 |
| 14 | 53 (36,8%) | 16 (16) | 6 (6) | 12 (3) | 57 (33) | 19 | 0 | 0 | 0 | 0 | 1 | -31,07 |
| 15 | 60 (41,7%) | 4 (4) | 13 (13) | 14 (6) | 41 (18) | 20 | 1 | 0 | 1 | 0 | -1 | -31,90 |
| 16 | 42 (29,2%) | 14 (14) | 7 (7) | 12 (8) | 50 (27) | 19 | 0 | 0 | 0 | 0 | 13 | -27,93 |
| 17 | 48 (33,3%) | 1 (1) | 7 (7) | 13 (6) | 63 (40) | 20 | 0 | 0 | 0 | 0 | -1 | -28,77 |
| 18 | 50 (34,7%) | 11 (11) | 9 (9) | 16 (8) | 66 (40) | 20 | 0 | 0 | 0 | 0 | 19 | -23,87 |
| 19 | 74 (51,4%) | 37 (37) | 10 (10) | 11 (7) | 62 (38) | 25 | 0 | 0 | 0 | 0 | 7 | -30,73 |
| 20 | 63 (43,8%) | 21 (21) | 14 (14) | 9 (3) | 35 (15) | 25 | 0 | 0 | 0 | 0 | -1 | -31,20 |

**Totais (21 gerações):** cobertura acumulada 127/144 (**88,19%**);
descobertas 1.071 (todas validadas); teleportes 166 usos (140 indivíduos);
chaves 5; portas abertas 5; chegadas à porta com chave 1; chegadas em B 1;
mortes por inimigo 0.

## Respostas às 8 perguntas (21 gerações, 630 indivíduos)

1. **Cobertura** — União por geração: 33–88 células (22,9–61,1% de 144).
   Acumulada: 127/144 = **88,19%**. Média por indivíduo: 11,81 células
   (máx. 30); mini-células do mapa individual: média 97,5. A cobertura por
   geração NÃO cresce com as gerações (gen 0 teve a maior, 61,1%) — não há
   tendência de melhora; a população explora por acaso, não por aprendizado
   acumulado visível.
2. **Descobertas** — **1.071** `discovery.new`, **todas validadas** (100%).
   Por geração: 1–302 (gen 0: 302; gen 2: 233; demais ≤80). O nº alto da
   gen 0/2 reflete mini-células inéditas para a população; depois, quase
   tudo já é conhecido. Todas as descobertas medidas vieram como recompensa
   tardia (`late_validation`) — nenhuma `discovery.new` "ao vivo" durante o
   episódio (ver limitações, item 5).
3. **Teleporte** — **166 usos** por **140 indivíduos (22,2%)**. Destinos:
   (9,4): 122 usos; (3,8): 44 usos — o teleporte em (3,8) é usado ~3×
   mais como origem (a região inferior-esquerda é mais visitada). Pico na
   gen 6 (17 usos). Nenhum destino fica dentro do cômodo de B (verificado).
4. **Paredes/travamento** — **319 indivíduos (50,6%)** ficaram presos (≥50
   ticks na mesma célula); **125 (39,2% dos presos) contornaram** (voltaram
   a mudar de célula antes do fim). Trecho preso médio: 119,1 ticks.
   Colisões totais (parede + inimigo, indistinguíveis no `ScoreTracker`):
   99.713 (~158 por indivíduo). O travamento é o comportamento dominante:
   metade da população passa ≥50 ticks parada na mesma célula.
5. **Inimigos** — **833 encontros**; **570 indivíduos (90,5%)** tiveram ao
   menos 1 encontro; **378 encontros (45,4%) terminaram em fuga** (o agente
   saiu do raio); **479 indivíduos (76,0%)** tiveram ao menos um encontro
   "preso/perseguido" (≥100 ticks, ou em curso no fim com ≥50 ticks).
   Ticks totais dentro do raio: 89.081. Distância mínima média: 2,44.
   **Mortes por inimigo: 0** — por desenho do motor (não há dano por
   contato). Atenção: o critério "preso/perseguido" é largo — inclui todo
   encontro ainda em curso quando o episódio termina por piso de score —,
   por isso o número é alto; não significa 76% "encurralados" no sentido
   físico.
6. **Chave** — **5 coletas em 630 indivíduos (0,8%)**, tick médio da coleta
   140,6; gerações com coleta: 0, 3, 8, 9, 15 (1 cada). **Chegaram à porta
   COM a chave: 1** (só a geração 0). **Portas abertas: 5** — todas as
   coletas abriram a porta, porque a regra `has_item` dispara assim que a
   chave é coletada, mesmo longe da porta. 27 indivíduos visitaram as
   células adjacentes à porta; só 5 visitaram a célula da chave (6,6).
7. **B** — **1 chegada em 630 (0,16%)**, na **geração 0**; nenhuma chegada
   nas gerações 1–20. Taxa de chegada por geração: 3,33% na gen 0, 0% em
   todas as demais. Primeira (e única) geração com chegada: **0**.
8. **Evolução** — Melhor score por geração: 142 (gen 0), 44, 42, depois
   -20..20 — **sem tendência de melhora**; o melhor score global (142) é
   da geração 0 e nunca foi repetido. Score médio por geração: -22,8 a
   -41,67 (sempre negativo). Motivos de fim: piso de score 564 (89,5%),
   falha de objetivo/morte 65 (10,3%), vitória 1 (0,2%). Tick final médio:
   222 de 550 (mediana 250) — os episódios terminam cedo, em geral pelo
   piso de score, não pelo teto de 550. **Não há evidência de aprendizado
   direcional em 21 gerações**: cobertura, chaves, chegadas e scores não
   melhoram com as gerações.

## O dado estranho da geração 0 — verificado, não é bug de medição

`reached_b=1, keys_collected=1, doors_opened=1` já na geração 0, com cérebros
aleatórios. Conferido indivíduo por indivíduo no `results-individuals.jsonl`:

- **Quem:** `population-7-individual-001`, `status=success`,
  `reason=objectives_completed`, score 38 (após recompensas tardias; -20
  antes delas), tick final 185, 22 células visitadas, 29 descobertas,
  **0 teleportes**.
- **Caminho (células, em ordem, da trajetória):**
  (0,0) → (0,1) → (1,1) → (1,2) → (2,2) → (3,2) → (4,2) → (4,3) →
  (5,3) → (5,4) → (5,5) → (6,5) → **(6,6) chave** → (7,6) → (7,7) →
  (7,8) → (8,8) → (8,9) → (9,9) → (9,10) → (10,10) → (10,11) porta → B.
  Caminho contínuo, sem saltos, sem teleporte — **sorte de um cérebro
  aleatório que caminhou em zigue-zague até a chave e dali até a porta**,
  não um artefato de medição.
- **Tempos:** chave coletada no tick 105; porta aberta no tick 106 (a regra
  dispara ao coletar); chegada à porta com a chave no tick 174; vitória no
  tick 185.
- **Nuance honesta:** a trajetória registrada **não inclui a célula (11,11)
  de B**. A vitória contou a partir da célula da porta (10,11) porque o
  objetivo REACH usa raio da zona (0,45) + raio do agente (0,5) = 0,95 —
  o agente venceu a 0,9 unidades do centro de B, sem pisar na célula de B.
  Nenhum dos 630 indivíduos registrou visita à célula (11,11).
- **Inimigos:** 1 encontro, 158 ticks dentro do raio, 0 fugas — o inimigo
  pursue o perseguiu da chave até a porta. Ele chegou a B *apesar* da
  perseguição, não por evitá-la.
- **Por que só ele?** É o único dos 5 coletores de chave que depois foi
  até a porta. Os outros 4 coletaram (gens 3, 8, 9, 15) e nunca voltaram
  à porta — e nenhum outro indivíduo sequer chegou perto com a chave.
  Em 21 gerações, a cadeia completa (chave → porta → B) aconteceu 1 vez,
  por acaso, na geração 0.

## O que deu certo / errado / pendente

**Deu certo:** cenário monta e valida como desenhado; porta bloqueia sem
chave e abre com ela (testes); teleporte funciona nos dois sentidos
(testes); 21 gerações rodaram de ponta a ponta com métricas por indivíduo
e por geração; 14 testes novos passam (incl. regressão das 3 gerações);
resultados determinísticos (repetição da gen 0 devolve os mesmos números).

**Deu errado (erros encontrados, todos documentados, nenhum mascarado):**

1. **Coleta da chave falha no limite exato do toque em aproximações
   ortogonais**: a física separa o agente até a distância exata
   0,5 + 0,2 = 0,7, e o float resultante (0,7000000000000002) faz
   `_entities_touch` (`<=`, sem tolerância) devolver `False` para sempre.
   Na diagonal a coleta funciona. A chave é coletável, mas aproximações
   pelos eixos nunca coletam — viés para baixo na taxa de chaves (0,8%).
2. **Re-arme do teleporte exige sair do raio** (0,4 + raio do agente 0,5):
   parado sobre o pad no limite, o link nunca rearma.
3. A porta abre por regra `has_item` assim que a chave é coletada, mesmo
   longe dela (desenho do exemplo de referência) — "porta aberta" ≠ "agente
   na porta"; a chegada à porta é medida separadamente.
4. Recompensas de descobertas validadas entre gerações podem se perder se
   o indivíduo não estiver na população corrente
   (`apply_pending_discovery_rewards` só alcança membros atuais).
5. **Descobertas "ao vivo" não existem**: `is_new` exige inédito E
   validado no momento do relato — o primeiro observador sempre recebe
   `discovery.known` (+0); o +2 só chega como recompensa tardia após
   `complete_generation`. Por isso a extração é feita depois dele.
6. **Morte por armadilha travava a geração**: o morto sai de
   `active_members` (`member.status == "dead"`) no mesmo passo em que o
   `ScoreTracker` registra `entity.died`, mas o episódio só processa a
   morte no passo seguinte — que nunca chega. `complete_generation`
   levantava `RuntimeError` (reproduzido na geração 2, seed 7; o caminho
   discreto do próprio motor, `run_generation → run_batch`, tem a mesma
   condição de parada). O runner dá o passo extra do próprio motor (em
   geral 1; `death_processing_steps` por indivíduo; 65 mortes, todas
   finalizadas assim). Nenhum código do motor foi alterado.
7. **Lentidão**: a memória coletiva (SQLite) escreve ~700 MB por geração
   parcial no disco do workspace — a rodada foi movida para tmpfs
   (`--memory-dir`); mesmo assim o ritmo piorou de ~50 s para ~190 s por
   geração com o crescimento do banco. 65 mortes por armadilha no total
   (10,3% dos indivíduos; tick médio da morte ~160).

**Pendente (não feito):**

- Gerações 21–34 (14 gerações) — experimento parcial.
- **Suíte completa não rodada** (ordem de encerramento: não rodar de novo;
  os 14 testes novos passam, mas a suíte inteira não foi executada após
  estas mudanças).
- A decisão sobre corrigir os itens 1, 2 e 6 no motor pertence a outra
  missão; aqui só foram medidos e contornados no runner quando necessário.
- Cópia dos resultados fora do repo: `~/workspace/experimento-chave-teleporte-12x12/`.

## Arquivos

- `map.json` — grade, ASCII e validação.
- `results.json` — resultados por geração + totais (**parcial: 21 gens**).
- `results-individuals.jsonl` — uma linha por indivíduo por geração (630).
- `run.log` — log do runner (em `/tmp/nlg-12x12-run.log` nesta execução;
  a memória coletiva ficou em `/tmp/nlg-12x12-memory`, tmpfs — não está no
  repo).
- `README.md` — este arquivo.
