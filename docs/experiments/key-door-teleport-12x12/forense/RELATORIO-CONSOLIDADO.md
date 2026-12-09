# INVESTIGAÇÃO FORENSE PÓS-EXPERIMENTO 12×12 — RELATÓRIO CONSOLIDADO

**Data:** 2026-12-09 · **Repositório:** Kyra2214/NeuralLinkGame
**Branch investigada:** `experiment/key-door-teleport-12x12-2026-12-09`
**HEAD confirmado:** `e9843de99db7763c4feeec1f1762498379de50a2` (verificado por `git rev-parse` sobre `origin/` antes de qualquer análise)
**Natureza:** somente investigação e documentação. Nenhum código foi alterado, nenhum arquivo corrigido, nenhuma branch/commit/push/merge, nenhuma geração re-executada, nenhum resultado apagado ou sobrescrito. A memória coletiva original não foi tocada.
**Módulos:** 10 relatórios em `~/workspace/investigacao-forense-12x12/modulo-01-*.md` a `modulo-10-*.md` (3.606 linhas no total), um por frente, cada um com as 10 seções pedidas e conclusões classificadas.

## Ressalvas de base (afetam o que pôde ser verificado)

1. **Ponteiro local divergente, conteúdo idêntico.** O ponteiro local da branch estava em `04fd932d` (main pós-merge), não em `e9843de9`. Vários investigadores verificaram por `git diff` / sha256 que o conteúdo do worktree é byte a byte idêntico ao de `e9843de9` (`e9843de9` tem `04fd932d` como pai; o diff em `src/` é só a adição do arquivo de cenário do experimento). O motor examinado é, portanto, o que rodou. Registrado nos módulos 2, 4, 6, 8, 9 e 10.
2. **A memória coletiva SQLite do experimento se perdeu.** `/tmp/nlg-12x12-memory` (tmpfs) e `/tmp/nlg-12x12-run.log` não existem mais. Vários itens ficaram **NÃO VERIFICÁVEIS COM OS DADOS DISPONÍVEIS** por isso: composição das 1.071 descobertas por tipo, número de claims órfãos, candidatos nunca validados, isolamento por `experiment_id` no banco real, recontagem de validados por geração. O que dependia do banco foi verificado apenas em código ou em bancos sintéticos reconstruídos.
3. **A suíte completa NÃO foi executada nesta missão** (a tentativa anterior foi encerrada por SIGTERM após ~48 min sem saída; sem log preservado, é fato relatado, não verificável independentemente). Nada aqui declara a suíte aprovada.
4. **Os 14 testes novos do experimento foram executados pela Frente 10: 14 passed, 0 failed** (12 rápidos em 3,28 s; os 2 do runner em 441,62 s).

## Correção de premissa — o caso não é "o vencedor fez 142"

O enunciado tratava "1 vitória, melhor score 142, gen 0" como se fosse o mesmo indivíduo. **Não é** (Frentes 1, 2, 7, 8 — CONFIRMADO):

- O **vencedor** é `population-7-individual-001`: score **38** (3º lugar da geração 0), chave no tick 105, porta aberta no 106, B no tick 185, 0 teleportes, cérebro aleatório.
- O **score 142** é `individual-010`: um "fazendeiro de descobertas" que andou em linha reta pela coluna 0 coletando +2 por minicélula inédita (106 descobertas em apenas 12 células 12×12), morreu por `score_floor` e nunca pegou a chave.

O ranking premiou novidade, não vitória — e isso é o centro do caso.

## O resultado, em uma frase

A população não evoluiu porque **o sistema premia varredura de micro-novidade não-herdável, mata 89,5% dos episódios por um relógio invisível ao agente, e não possui nenhum canal pelo qual o conhecimento registrado chegasse à decisão** — de modo que cada geração recomeça cega, e a seleção preserva o comportamento errado.

---

## 1. As 10 respostas

### (1) Por que a população não evoluiu de forma observável?

**Resposta curta: não havia pressão seletiva na direção da missão, e a aptidão medida não era estacionária.** (Módulos 1, 3, 7)

- **O ranking premia descoberta, não a missão — CONFIRMADO.** `fitness_key = (score, completed, …)` (`evaluation.py:246-248`); chave, porta e B valem **0 pontos diretos** (`scoring.py:47-51`). O vencedor (38) ficou em 3º; a elite preservada foi o fazendeiro de descobertas (142).
- **A aptidão não é estacionária — CONFIRMADO.** O clone exato da elite fez 142 → **−50** na geração 1, com 0 descobertas (mesmas 12 células, mesmo `final_tick` 122). O modo `"stable"`, criado exatamente para excluir esse efeito, existe mas **não foi usado** (padrão `score`). Segundo par confirma: gen1-009 (44) → gen2-000, 14/14 células idênticas, score 44 → −30. O próprio código declara isso (`evaluation.py:13-17`: "Um mesmo genoma não os reproduz em gerações seguintes").
- **O score que mata ≠ o score que ranqueia — CONFIRMADO.** Decomposição exata em 630/630 indivíduos: `score = 2×descobertas − penalidades`. **100% das descobertas são tardias** (`discoveries_new_late == discoveries_new` em 630/630): `is_new` é falso para 1ª e 2ª fontes durante o episódio (`episode.py:2647`); todo +2 é somado em `complete_generation` antes do ranking (`coordinator.py:454`). 16 indivíduos "mortos por piso" terminaram com score final positivo; existem scores de −70 apesar do piso de −30 (inatividade −50 e pressão −10 em rajada no mesmo tick).
- **Morrer cedo é recompensado — CONFIRMADO.** Gen 12: o melhor score (−1) era um indivíduo morto; gen 20: 8 dos 15 selecionados estavam mortos e 14/15 tinham 0 descobertas. Os coletores de chave das gerações 3/8/9/15 receberam 0 descobertas e scores −30/−21.
- **O episódio morre pelo relógio, não por avaliação — CONFIRMADO.** 564/630 (89,5%) por `score_floor`; resíduo −30 em 411 indivíduos = exatamente 3× −10 de pressão (ticks 150/200/250; mediana de `final_tick` = 250). "Vida 550" nunca limitou nada (final_tick máx. 527). Estagnação foi medida e ignorada — nada no script reage a ela.
- **Sem tendência de aprendizagem — CONFIRMADO.** Correlação geração×média de visitadas −0,195; geração×melhor score −0,472. Sobreposição máxima com a rota do vencedor cai 22 → 9 → 4 (gen 1–2) e nunca volta.
- **REFUTADO:** "faltou variação / mutação destrói os bons cérebros" — 614 parâmetros, ~31 mutados/filho (σ=0,1), elite intacta, sem cruzamento; o gargalo é a direção do critério, não a variação. Diversidade genética: **NÃO VERIFICÁVEL** (JSONs não guardam genomas, pais nem `diversity`); proxy comportamental (Jaccard 0,23→0,27–0,32) não mostra colapso.

### (2) O conhecimento está sendo transmitido corretamente?

**Resposta curta: o registro funciona; a transmissão para a decisão não existe.** (Módulo 2 — prioridade máxima)

| Elo da cadeia | Veredicto |
|---|---|
| Experiência | ✅ Funciona — trajetórias/eventos nos 630 indivíduos |
| Registro | ✅ Funciona — 1.071 descobertas validadas na memória coletiva |
| Consolidação | ✅ Funciona — validação por 2 fontes; +2 como recompensa tardia, 100% late |
| Herança | ⚠️ Parcial — **só pesos do cérebro**; mapa, memória, trajetória e histórico zerados no nascimento |
| Recuperação | ❌ Quebra — `memory_decision_policy = None` (`coordinator.py:411`); sem repositório episódico; mapa sensor desligado; `inherited_knowledge = ()` |
| Decisão | ❌ Quebra — toda decisão foi puramente neural sobre 23 sensores; os 3 ramos de memória em `episode.py:1552-1641` estavam mortos |
| Comportamento | ❌ Quebra — e anti-herdado (o clone do campeão perde a recompensa porque a novidade já foi consumida) |

**REFUTADO:** "herança de cérebro quebrada" e "memória coletiva não registrou nada". A herança de pesos funciona perfeitamente — o que se perde é a recompensa, porque ela era por novidade global já consumida.
**PROVÁVEL:** pool de 4 pais por distância genética dilui a linhagem do vencedor.
**NÃO VERIFICÁVEL:** se o vencedor foi pai (sem genealogia/`parent_ids` persistidos; o JSONL não os contém e não havia checkpoint); e o isolamento por `experiment_id` no SQLite real (verificado só em código: `experiment_id` obrigatório + carimbo de namespace, mas consultas sem filtro por experimento).

### (3) Os descendentes conseguem utilizar o conhecimento herdado?

**Não — por construção, neste experimento.** (Módulos 2 e 3)

- O cérebro é feedforward sem estado; `decide()` é um forward puro; **o cérebro não aprende dentro da vida**.
- `LearningMemory` nunca foi ligada nem lida.
- Sensor de mapa individual, chat espacial, planejamento contextual e recebimento coletivo estavam todos **desligados** (defaults do `EpisodeRunner`); observação de 23 entradas instantâneas.
- Os três mecanismos que poderiam levar conhecimento à decisão existem (`query_for_agent`, replay episódico, mapa sensorial/herança de registros) e **os três estavam desligados ou sem fonte** neste experimento.
- Consequência: cobertura coletiva de 127/144 células que nenhum cérebro jamais consultou; 65 mortes por armadilha e presos por geração sem queda (gen 3: 26) — a experiência negativa não tem onde ser registrada.

### (4) A seleção está favorecendo os indivíduos certos?

**Não.** (Módulos 1 e 7)

- A elite preservada foi o fazendeiro de descobertas (142), não o vencedor (38, 3º lugar). A vitória é só desempate após o score.
- A unidade premiada é a **minicélula** (grade 120×120 = 14.400 registros), não a célula 12×12: ind-010 fez 106 descobertas em 12 células. Recurso esgotável: 302 descobertas (gen 0) → médias de 0,0–1,2 nas gerações tardias.
- O primeiro observador recebe +2 **só após a 2ª fonte**; o validador recebe 0; o descobridor solitário recebe **0 para sempre**. 505/630 indivíduos com 0 descobertas.
- Claims validados entre gerações ficam **órfãos e nunca são pagos** (o membro da geração anterior não existe na população atual; `episode_memory=None` no experimento). Frequência **NÃO VERIFICÁVEL** (SQLite apagado).
- **REFUTADO:** "a recompensa chega ao indivíduo errado" (cadeia `record_id → member/episode_id → dedup` conferida em 3 pontos) e "eliminados perdem recompensas" na forma direta (a aplicação ocorre antes da seleção, inclusive mortos — 21 mortos receberam descobertas). A perda real é a inter-gerações.
- **PROVÁVEL:** o pico de 233 descobertas na gen 2 é validação atrasada de registros da gen 1, não exploração nova.

### (5) A exploração está sendo recompensada corretamente?

**Não.** (Módulos 3 e 7)

- A recompensa paga **micro-novidade**, não exploração do mapa: correlação visitadas×score = **−0,014**; visitadas×descobertas = 0,166. Seleção por score seleciona varredura de minicélulas em área pequena.
- `discoveries_known` (**87.261**) é ruído de re-reporte: o relato espacial dispara a cada entrada de minicélula sem checar novidade individual (`episode.py:964-970` ignora `individual_cell_was_unknown`); ex.: 152 `known` para 42 minicélulas distintas.
- O agente **não recebe nenhuma informação sobre onde já esteve** (Frente 3, C1 — CONFIRMADO): não pode distinguir célula nova de revisitada nem reconhecer que está preso.
- **REFUTADO:** "penalidade por passo/colisão/célula repetida" — não existem; a de −30 por célula repetida está suspensa (levanta `RuntimeError`).

### (6) O agente consegue aprender a sair de situações de aprisionamento?

**Não — ele nem percebe que está preso.** (Módulos 3 e 6)

- 319/630 (50,6%) presos ≥50 ticks; 125 recuperados (39,2%); média do maior trecho 119,1 ticks (mediana 111, máx. 252); sem tendência entre gerações (8–26/geração).
- Padrão dominante é **pressionar obstáculo**: 119 indivíduos com `colisões == final_tick` (1 colisão/tick, a vida toda); 26 nunca saíram de `(0,0)` (ex.: `g4-individual-020`, 250 ticks, 250 colisões, score −30); 9 morreram no tick 10 por inatividade (−50). Mínimo de colisões entre presos: 26.
- Causa imediata **PROVÁVEL**: decisão repetitiva do cérebro — a física não tem estado que prenda, o mapa é aberto (BFS), e o cérebro é feedforward sem sensor de estagnação, sem score na observação; colisão não custa score, repetição de célula está suspensa e a D9 (`aimless_repetition`) estava **desligada** (`contextual_planning_enabled=False`).
- **Furo da inatividade — CONFIRMADO:** deslocamento ≥ 1e-4 conta como atividade, i.e. empurrar a parede conta — presos vivem mais: 259 vs 184 ticks.
- **Geometria como causa: REFUTADA.** Perseguição como causa do aprisionamento: **REFUTADO** (presos entre perseguidos: 50,1% vs 50,6% base).
- **NÃO VERIFICÁVEL:** oscilação vai-e-volta entre células e a célula exata do travamento — a trajetória não foi salva (só conjunto de células + maior trecho).
- Achados de medição **CONFIRMADOS**: `stuck_max_run_ticks` exagera +1/+2 (spawn contado 2×; "252 ticks" num episódio de 250); e o docstring do runner erra por 10× — o agente anda no máx. **0,1 célula/tick** (6 u/s × 1/60 s; 1 célula/10 ticks), verificado empiricamente.

### (7) O defeito de coleta da chave é o único obstáculo mecânico relevante?

**Não. Há pelo menos quatro outros defeitos mecânicos relevantes, um deles no motor e geral.** (Módulos 4, 5, 6, 8)

1. **Coleta no limite exato sem tolerância — CONFIRMADO.** Raios reais: agente 0,5 + chave 0,2 = 0,7 exato em float64. A chave não tem `PhysicsBody`, então na separação círculo–círculo o agente absorve 100% da correção e a chave não se move. Em aritmética exata a distância final seria 0,7; em float64 cai acima ou abaixo conforme a direção — e `_entities_touch` (`objectives.py:395-403`) usa `<=` **sem tolerância**, depois da física no mesmo tick (ordem `scenario → physics → objectives`, `episode.py:928-936`). Demonstração reproduzida duas vezes (script isolado com os `Vector2` reais e com o motor real): **ortogonal → `0.7000000000000002`, coleta falha (4/4 direções; varredura de 2.000 penetrações: 2.000/2.000 falhas)**; **diagonal 45° → `0.6999999999998`, coleta funciona**; diagonais 30°/60° falham (`0.7000000000000001`). Nuance: "falha para sempre" vale literalmente para aproximação axial sustentada; para trajetórias reais é PROVÁVEL como mecanismo. A afirmação do relatório final de que "o número real de quase pegou é maior que 5" é **NÃO VERIFICÁVEL** — só 5 indivíduos visitaram a célula `(6,6)` e todos os 5 coletaram; trajetórias por tick não foram persistidas.
2. **Abertura remota da porta — mecânica CONFIRMADA; intenção NÃO VERIFICÁVEL.** `InventoryCondition` e `OpenDoorAction` verificam só o inventário — **nenhuma condição de proximidade**. A porta abre sempre em `key_tick + 1` (5/5 casos) e o objetivo ACTIVATE completa-se remotamente. "Porta aberta" (5) ≠ "chegou à porta" (1). O texto do cenário sugere sequência espacial ("levar até a porta e abrir"), mas a regra foi escrita deliberadamente como `has_item`-puro (o motor oferece `ProximityCondition` e ela não foi usada). Funil correto: 5 coletaram → 5 destrancaram → 1 chegou à porta → 1 atravessou → 1 alcançou B.
3. **Corrida de 1 tick na finalização por morte — CONFIRMADO e reproduzido (defeito do motor, geral).** `ScoreTracker` vê `entity.died` no tick N (após `finish_step`), `ObjectiveSystem` só veria no tick N+1, e `PopulationMember.status` vira `"dead"` imediatamente, tirando o membro de `active_members` antes do tick N+1 → episódio fica `"running"` para sempre → `complete_generation` levanta `RuntimeError("Todos os episódios precisam terminar antes do ranking.")`. Reproduzido isoladamente com o fluxo oficial: após a morte, `episode.status: running`, `member.status: dead`, `active_members: 0`; após 1 passo extra, `failure` e `complete_generation` OK. **Afeta o fluxo oficial** (`run_batch`, `live_run`, `experiment_lifecycle`), não só o script — qualquer fase com `entity.died` pode travar uma geração. O contorno do runner mascara, não corrige. 65 mortes (10,3%), todas com exatamente **1 passo extra** e `final_tick = death_tick + 1` (65/65). Morrer exige 3 acionamentos (HP 3, dano 1); acionamentos não-letais dão **zero** de score.
4. **Pad de teleporte grudado na armadilha — PROVÁVEL (defeito de desenho de mapa).** Cada pad está a exatamente 1,0 unidade da armadilha vizinha = limite exato de contato (0,5+0,5); Health 3,0, dano 1,0 → 3 acionamentos matam. **64 das 65 mortes são de usuários de teleporte (45,7% vs 0,2%)**; 55/64 morreram após o primeiro teleporte (mediana +39 ticks); 0/490 não-usuários visitaram células de armadilha. Ressalva: sem log de `trap.triggered` por indivíduo, fica PROVÁVEL, não CONFIRMADO.
5. **REACH vence sem entrar em B — CONFIRMADO (semântica do motor, não erro de medição).** REACH vence quando `dist ≤ 0,45 (zona do goal) + 0,5 (colisor do agente) = 0,95` do centro de B (`objectives.py:239-243, 372-393`; `phase_loader.py:244-247`). O vencedor visitou (10,10) e (10,11), nunca (11,11) — como nenhum dos 630. A distância final exata ("~0,9") é **NÃO VERIFICÁVEL** (JSONL não guarda posições); o dedutível é o intervalo [0,5; 0,95]. Colisão conceitual: cobertura é mais exigente que vitória para a célula de B.

### (8) O teleporte está sendo utilizado de forma inteligente?

**Não — por acidente, não por decisão.** (Módulo 5)

- **Uso por acidente — CONFIRMADO.** Primeiro teleporte: mediana tick 89 (105/140 entre 80–100); distância A→pad (3,8) = 8,54 unidades ≈ 85 ticks a 0,1/tick. A assimetria (9,4) 122 vs (3,8) 44 é geometria, não preferência.
- **Não existe representação aprendível da ligação — CONFIRMADO.** Raios mostram categoria 6 ("outra coisa"); proximidade ignora teleporte; nenhum sensor lê `entity.teleported`; nenhuma descoberta/memória registra a ligação; sensor de mapa desligado. Sem sensor, memória ou descoberta da ligação, o uso deliberado é impossível por construção.
- **Cooldown e rearme funcionam corretamente — CONFIRMADO.** Desarme de origem+destino, rearme só fora da sobreposição e após cooldown 1, sem retrigger sobre o pad; menor intervalo entre usos do mesmo indivíduo = 17 ticks; `dangerous: False`. **REFUTADO:** cooldown/rearme quebrado.
- **Teleporte aumenta deslocamento, não exploração orientada — PROVÁVEL.** Usuários: 17,41 vs 10,21 células; único acesso ao NE (3,69 vs 0,01 células); mas 23 fazem pingue-pongue entre os pads e nenhum chega a B.
- **REFUTADO:** teleporte ajudou a chegar a B/chave (vencedor: 0 teleportes; nenhum portador de chave teleportou antes da coleta).
- **NÃO CONFIRMADO:** salto de usos na geração 6 (2→17) ser aprendizagem — sem linhagem única dominante.
- **NÃO VERIFICÁVEL:** ordem temporal fina (o que o agente fez logo após cada teleporte) — `visited_cells_list` é ordenada alfabeticamente, trajetória não persistida.
- **Inimigos — tudo CONFIRMADO como configurado; 0 mortes por dano é desenho, não falha.** 833 encontros, 378 fugas (45,4%), 570 com encontro. Correção de interpretação: a flag `trapped_or_pursued` (479) conta também encontros ≥100 ticks que terminaram em fuga; "479 perseguidos até o fim" está errado (encontros encerrados por fim de episódio: 455). Patrulha verificada ao vivo (rotas percorridas e invertidas); perseguidor parado fora do alcance por desenho (sem fallback); contato físico a ≈0,9 em 229 indivíduos. Sem `GuardBehavior` configurado. Perseguidor é 4× mais lento que o agente (1,5 vs 6,0 u/s) — só interage com agentes já parados. Correlação morte↔perseguido 65/65: **NÃO CONFIRMADO** como causal (explicação alternativa por exposição: mortos são exploradores, 14,3 células em média).

### (9) As métricas representam corretamente o comportamento?

**As contagens sim; a semântica, não — e a semântica é o que engana.** (Módulo 8)

- **0 divergências — CONFIRMADO.** Todas as agregações por geração foram recomputadas a partir do JSONL (cobertura, descobertas, teleporte, presos, encontros, chave, porta, B, scores, completion/survival, mean_final_tick, status_reasons, totais) e a consistência interna dos 630 registros foi verificada. Totais conferidos: 1.071 descobertas, 166 teleportes, 319 presos (125 recuperados), 5 chaves, 5 portas abertas, 1 chegada em B, 65 mortes, cobertura acumulada 127/144 (88,19%), 833 encontros, 378 fugas.
- **O que engana — CONFIRMADO:**
  - "5 portas abertas" ≠ chegada à porta (só 1 chegou); `door_open − key = 1` nos 5 casos.
  - "Descobertas" são **mini-células** (grade 120×120), não casinhas 12×12; a frase "entrar numa casinha nova" está **REFUTADA** na granularidade. `discoveries_new_validated` (= 1.071, todas `late_validation`) não acrescenta informação.
  - Score contamina a leitura de aprendizagem: melhor score da gen 0 (142) é de um indivíduo que **falhou**; o vencedor fez 38. O score inclui bônus tardios pós-episódio — 79 indivíduos com `reason == score_floor` têm score final > −30. A queda do melhor score entre gerações reflete saturação de novidade coletiva (**PROVÁVEL**).
  - "51% presos" depende do limiar de 50 ticks (30→411, 60→275, 100→177).
  - `trapped_or_pursued` (479) mistura fuga após 100+ ticks com preso no fim — separação **NÃO VERIFICÁVEL** (JSONL sem lista de encontros).
- **Testes (Frente 10): 14 passed, 0 failed.** Cobrem: mapa/forma, cadeia COLLECT→ACTIVATE→REACH, validação de caminho com porta fechada, coleta diagonal, porta (bloqueio/abertura/vitória guiada), teleporte nos dois sentidos, presença/comportamento dos inimigos, e a regressão da morte por armadilha (3 gerações, seed 7). **Não cobrem:** nenhuma métrica do runner (stuck, teleporte, encontros, descobertas), REACH por raio, abertura remota da porta, dinâmica de inimigos, armadilhas além do travamento, memória coletiva/validação tardia, motivos de fim, determinismo, nem consistência results.json × JSONL. **Um teste fixa o bug da coleta ortogonal como comportamento esperado.** Reprodução exata exige: checkout do branch em `e9843de9`, seed 7, venv `~/workspace/nlg-musa-venv` (Python 3.12), comando do runner documentado no módulo 10, e recriação da memória coletiva do zero (~40 min para 21 gerações).

### (10) Quais são as causas-raiz prioritárias?

Em ordem de impacto sobre o resultado do experimento (detalhe e dependências na lista de correções, §3):

1. **Seleção por novidade não-herdável e não-estacionária** (score = 2× minicélulas inéditas; vitória vale 0; modo `stable` não usado) — a elite preserva o comportamento errado e o clone do campeão perde a recompensa.
2. **Conhecimento sem canal até a decisão** (3 mecanismos existem, 3 desligados/sem fonte) — cada geração recomeça cega; o cérebro não aprende dentro da vida.
3. **Relógio invisível** (pressão −10 nos ticks 150/200/250 + inatividade −50 com furo) mata 89,5% dos episódios por volta do tick 250, antes de qualquer exploração longa.
4. **Coleta no limite exato sem tolerância** (`<= 0.7` em float64; ortogonal falha 2.000/2.000).
5. **Corrida de 1 tick na finalização por morte** (defeito do motor, afeta o fluxo oficial).
6. **Abertura remota da porta** (só `has_item`, sem proximidade) — esvazia a métrica e a própria ideia de "levar a chave até a porta".
7. **Teleporte sem representação + pads grudados nas armadilhas** (64/65 mortes via teleporte, PROVÁVEL).
8. **Recompensa 100% tardia entrando no ranking + claims órfãos + re-relato espacial** (87.261 `known`, 98,8% re-observações).
9. **Custo transacional do SQLite** (3 conexões/commits por relato; ~265.000 commits; `knowledge_version` O(N)/geração) + contenção de CPU — 50 s → 190 s por geração (ver §2, Frente 9).
10. **Métricas que confundem eventos diferentes** (porta aberta ≠ chegada; descoberta = minicélula; score de falha > score de vitória) e artefatos perdidos (SQLite, run.log, trajetória por tick, genealogia).

---

## 2. Frente 9 — Desempenho: por que 50 s → 190 s por geração

- **Custo fixo transacional dominante — CONFIRMADO.** ~4.206 relatos de descoberta por geração (88.332 no total: 1.071 new + 87.261 known — 98,8% re-observações), um a cada mudança de mini-célula (`episode.py:964-970`), cada um pagando **3 conexões SQLite com commit** (`is_validated` → `classify_and_record` → `is_validated`, `episode.py:2627-2660`; `_connection()` abre/comita/fecha a cada chamada, `collective_memory.py:189-199`). São ~12.600 commits/geração, ~265.000 no total, **sem loteamento em nenhum ponto**.
- Medido em banco sintético reconstruído com o volume real (88.332 evidências, 1.071 registros, state de 60 floats): o triplo custa **3,4–5,0 ms** → **~19 s/geração** em condições moderadas; sob contenção de CPU desta VM compartilhada mediu **27–35 ms** → **~145 s/geração**, ordem de grandeza das gerações mais lentas (177–194 s).
- O único custo **demonstradamente proporcional ao tamanho do banco** é o `knowledge_version` (exportação integral do acervo + hash, 1×/geração em `begin_generation`, `coordinator.py:393`): medido **0,60 s → 8,82 s** entre 0 e 88.332 linhas. O banco sintético final tem **139,3 MB**.
- **Conta final: o crescimento dependente do tamanho do banco explica só ~+13 s dos +144 s observados** (gen 2: 49,6 s → gen 13: 193,9 s). A série é ruidosa e não monótona (gen 19 volta a 65,5 s; correlação tempo × `mean_final_tick` é só 0,122, mas × evidência acumulada é 0,618), apontando para **contenção exógena de CPU como fator principal — PROVÁVEL** — mas a carga durante o experimento não pode ser verificada (`run.log` e banco perdidos com o tmpfs).
- **REFUTADO:** varreduras completas no caminho quente (índices `idx_discoveries_context`, `idx_evidence_record`, `idx_discovery_rewards_pending` cobrem as consultas); `query_for_agent` (~0,7 s/geração), `pending_rewards` e genealogia/histórico como drivers.
- **NÃO VERIFICÁVEL:** "~700 MB escritos por geração", tamanhos/contagens reais das tabelas e índices do banco original, carga da VM durante o experimento. **NÃO CONFIRMADO:** crescimento 50→190 s explicado integralmente pelo crescimento do banco.
- Amplificação ~3× do payload (state/action/consequence gravados em `state_json`+`metadata_json`+`payload_json`); commit por registro sem lote — **CONFIRMADO**.

---

## 3. Lista priorizada de correções propostas (SEM implementar nenhuma)

Ordem = impacto no experimento × risco de mascarar o fenômeno. Dependências indicadas. Nada aqui foi implementado.

### P0 — Sem estas, o próximo experimento mede o mesmo artefato

| # | Correção | Depende de | Por quê (evidência) |
|---|---|---|---|
| P0-1 | **Decidir o critério de seleção antes de qualquer novo experimento: usar o modo `stable` (excluir recompensas de descoberta do ranking) ou ranking missão-primeiro (vitória > chave > porta > exploração)** | Nada (decisão de desenho) | O ranking atual premia novidade não-herdável; a elite foi o fazendeiro (142), não o vencedor (38). Sem isso, qualquer outro conserto é medido pela régua errada. |
| P0-2 | **Tolerância numérica em `_entities_touch` (epsilon) e/ou coleta por raio com margem** | Nada | Ortogonal falha 2.000/2.000 por `0.7000000000000002 > 0.7`. Um teste atual fixa o bug como comportamento esperado — atualizar o teste junto. |
| P0-3 | **Corrigir a corrida de 1 tick na finalização por morte** (`entity.died` visto pelo `ScoreTracker` no tick N, `ObjectiveSystem` só no N+1, membro sai de `active_members`) | Nada (defeito do motor) | Afeta o fluxo oficial (`run_batch`, `live_run`, `experiment_lifecycle`), não só o runner do experimento. O contorno do runner mascara, não corrige. |
| P0-4 | **Separar a unidade de descoberta da unidade de exploração: recompensar célula 12×12 (ou registrar minicélula e célula separadamente) e parar o re-relato espacial** | P0-1 (o critério decide o que a unidade vale) | 87.261 `known` são ruído; 106 descobertas em 12 células fizeram o score 142. Sem isso, "exploração" continua sendo varredura local. |

### P1 — Para que o conhecimento chegue à decisão

| # | Correção | Depende de | Por quê |
|---|---|---|---|
| P1-1 | **Ligar um canal conhecimento→decisão**: `memory_decision_policy`, sensor de mapa individual, replay episódico ou recebimento coletivo — um deles, com os portões de segredo B intactos (módulos 10/21–29) | Revisão de segredo (não reintroduzir vazamento de B) | Hoje os 3 mecanismos existem e os 3 estão desligados/sem fonte; o cérebro decide sobre 23 entradas instantâneas. |
| P1-2 | **Sinal de estagnação**: sensor de progresso/estagnação na observação + fechar o furo da inatividade (deslocamento ≥1e-4 conta como atividade) + religar D9 (`aimless_repetition`) ou equivalente | P1-1 (o sinal precisa chegar à decisão para valer) | 319 presos (51%); colisão não custa nada; presos vivem mais que os demais (259 vs 184 ticks). |
| P1-3 | **Tratar claims órfãos entre gerações e a recompensa tardia**: pagar claims ao genoma/linhagem (não ao membro efêmero) ou excluir recompensa tardia do ranking (ver P0-1) | P0-1 | Claims validados entre gerações nunca são pagos; 100% das descobertas são tardias e entram no ranking. |
| P1-4 | **Persistir genealogia (`parent_ids`), genomas/diversidade e a memória coletiva fora de tmpfs; persistir trajetória e eventos por tick** | Nada (infra de artefatos) | Sem isso, transmissão do vencedor, diversidade e recontagens são NÃO VERIFICÁVEIS — como aconteceu nesta investigação. |

### P2 — Mecânicas do cenário e métricas

| # | Correção | Depende de | Por quê |
|---|---|---|---|
| P2-1 | **Porta: exigir proximidade além de `has_item`** (usar `ProximityCondition`, que o motor oferece) e separar as métricas: coletou / abriu / chegou à porta / atravessou / alcançou B | Decisão de desenho (a regra atual pode ser intencional) | Hoje "porta aberta" (5) não mede navegação; a porta abre em `key_tick + 1` mesmo longe. |
| P2-2 | **Teleporte: dar representação aprendível** (categoria nos raios, sensor de `entity.teleported`, descoberta da ligação) **e afastar os pads das armadilhas** (hoje a 1,0 = limite exato de contato; 64/65 mortes via teleporte, PROVÁVEL) | P1-1 (a representação precisa do canal) | Sem representação, uso deliberado é impossível por construção; hoje o teleporte é o principal vetor de mortalidade. |
| P2-3 | **Definir REACH por célula ou documentar o raio**: vitória hoje vale a 0,95 do centro de B sem pisar em (11,11); ou mudar a métrica de cobertura para "zona de chegada" | Decisão de desenho | Colisão conceitual vitória × cobertura: ninguém visitou (11,11) e houve vitória. |
| P2-4 | **Corrigir as métricas do runner**: `stuck_max_run_ticks` (+1/+2, spawn contado 2×), `trapped_or_pursued` (mistura fuga com preso), docstring da velocidade (0,1 célula/tick, não 1) | Nada | Números certos, semântica errada — a auditoria encontrou 0 divergências nas contagens, mas as leituras enganam. |

### P3 — Desempenho e cobertura de testes

| # | Correção | Depende de | Por quê |
|---|---|---|---|
| P3-1 | **Loteamento das escritas da memória coletiva** (1 transação por episódio/lote em vez de 3 commits por relato; ~265.000 commits no experimento) + `knowledge_version` incremental ou menos frequente | Nada (medido: triplo 3,4–5,0 ms por relato; ~19 s/geração em condições moderadas) | Custo fixo dominante; o banco sintético final tem 139,3 MB. Não explica sozinho 50→190 s (contenção de CPU é PROVÁVEL como fator principal), mas é o custo demonstrado. |
| P3-2 | **Instrumentar a próxima rodada por fase + carga da VM e preservar banco e logs fora de tmpfs** | P1-4 | Sem isso, o crescimento de tempo fica NÃO VERIFICÁVEL, como ficou aqui. |
| P3-3 | **Cobertura de testes**: métricas do runner, REACH por raio, abertura remota da porta, recompensa tardia/validação, dinâmica de inimigos, determinismo, consistência results.json × JSONL — e **rodar a suíte completa na branch do experimento** (pendente desde a entrega) | P0-2, P2-1 (testes dos comportamentos corrigidos) | Hoje 14 testes passam, mas nenhum cobre métricas nem os mecanismos centrais do caso; um deles fixa o bug da coleta como esperado. |

---

## 4. O que NÃO foi concluído nesta investigação (fica pendente)

- Diversidade genética e transmissão do vencedor (sem genomas/pais persistidos).
- Isolamento por `experiment_id` no banco real; composição das 1.071 descobertas por tipo; nº de claims órfãos; candidatos nunca validados (SQLite perdido).
- Se o salto de usos do teleporte na geração 6 foi aprendizagem (sem linhagem dominante identificável).
- Se a porta remota é defeito ou decisão de desenho (só o autor do cenário pode dizer).
- Se o crescimento 50→190 s é integralmente explicado pelo banco (conta fecha só ~+13 s dos +144 s; contenção de CPU é PROVÁVEL, carga não verificável).
- Trajetória por tick, célula exata de travamento, ordem temporal fina pós-teleporte (não persistidas).
- Suíte completa na branch do experimento (pendente; tentativa anterior encerrada por SIGTERM sem log).

## 5. Arquivos desta investigação (somente local — nada foi para o git)

- `~/workspace/investigacao-forense-12x12/RELATORIO-CONSOLIDADO.md` — este relatório
- `~/workspace/investigacao-forense-12x12/modulo-01-evolucao-selecao.md` — Frente 1
- `~/workspace/investigacao-forense-12x12/modulo-02-heranca-aprendizagem.md` — Frente 2 (prioridade máxima)
- `~/workspace/investigacao-forense-12x12/modulo-03-exploracao-comportamento.md` — Frente 3
- `~/workspace/investigacao-forense-12x12/modulo-04-chave-porta.md` — Frente 4
- `~/workspace/investigacao-forense-12x12/modulo-05-teleporte.md` — Frente 5
- `~/workspace/investigacao-forense-12x12/modulo-06-paredes-inimigos-armadilhas.md` — Frente 6
- `~/workspace/investigacao-forense-12x12/modulo-07-descobertas-recompensas.md` — Frente 7
- `~/workspace/investigacao-forense-12x12/modulo-08-qualidade-metricas.md` — Frente 8
- `~/workspace/investigacao-forense-12x12/modulo-09-desempenho-execucao.md` — Frente 9
- `~/workspace/investigacao-forense-12x12/modulo-10-testes-reproducao.md` — Frente 10

Fontes primárias: branch `experiment/key-door-teleport-12x12-2026-12-09` (`e9843de9`), `docs/experiments/key-door-teleport-12x12/` (README, map.json, results.json, results-individuals.jsonl, RELATORIO-FINAL.md, investigacao-motor-2026-12-09.md), cenário, runner e testes do experimento.
