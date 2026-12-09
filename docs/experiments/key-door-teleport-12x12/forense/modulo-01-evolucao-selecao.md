# Módulo 01 — Evolução e Seleção (Frente 1)

**Experimento:** `key-door-teleport-12x12-2026-12-09` — 21 de 35 gerações, 630 indivíduos, seed 7, 30 indivíduos/geração, vida 550 ticks, `score_floor` −30.
**Repositório:** Kyra2214/NeuralLinkGame, branch `experiment/key-door-teleport-12x12-2026-12-09`.
**Método:** somente leitura. Nenhum código alterado, nenhuma geração re-executada, nenhuma suíte rodada. Dois testes isolados e determinísticos foram executados (construção da população inicial e mecânica de recompensas da memória coletiva) sem modificar arquivos.

> **Ressalva de proveniência (importante).** O worktree local `~/workspace/nlg-experimento-12x12` está com HEAD `04fd932d` (main pós-merge), e os arquivos do experimento (`scripts/run_key_door_teleport_12x12.py`, `src/neural_link_game/examples/key_door_teleport_12x12.py`, `tests/test_experiment_key_door_teleport_12x12.py`) estão presentes como **adições não commitadas** — isto é, o conteúdo lido é o da branch do experimento, mas a confirmação do HEAD `e9843de9` citada na tarefa **não** foi reproduzível neste worktree (o commit não existe nele). Todas as citações `arquivo:linha` abaixo referem-se a esse worktree. O banco SQLite da memória coletiva (`/tmp/nlg-12x12-memory`) **não existe mais** (tmpfs apagado), de modo que nenhuma afirmação deste módulo depende dele.

---

## 1. Objetivo

Explicar por que não houve progresso direcional em 21 gerações: apenas 1 vitória (geração 0, cérebro aleatório), nenhum descendente repetindo-a, melhor score caindo de 142 (gen 0) para −20…44 nas gerações seguintes. Examinar criação dos cérebros, avaliação, cálculo de score, classificação, sobrevivência, elite, reprodução, mutação, diversidade e pressão seletiva — e, em especial, a diferença entre o score durante o episódio e o score após as recompensas tardias.

## 2. Arquivos examinados

| Arquivo | Papel |
|---|---|
| `scripts/run_key_door_teleport_12x12.py` | Runner do experimento; configura o coordenador e extrai os JSONs |
| `src/neural_link_game/evolution/population.py` | Criação da população inicial e dos cérebros |
| `src/neural_link_game/evolution/coordinator.py` | Orquestra geração: recompensas tardias → avaliação → seleção → reprodução |
| `src/neural_link_game/evolution/evaluation.py` | Ranking (`score` vs `stable`), `fitness_key`, diversidade |
| `src/neural_link_game/evolution/selection.py` | Sobrevivência (top 50%) e elite |
| `src/neural_link_game/evolution/breeding.py` | Reprodução: clone da elite + mutantes, sem cruzamento |
| `src/neural_link_game/evolution/mutation.py` | Mutação paramétrica (p=0,05, σ=0,1) |
| `src/neural_link_game/evolution/diversity.py` | Pool de 4 progenitores por distância genética |
| `src/neural_link_game/evolution/lifecycle.py` | Piso de score (−30) e limite de passos |
| `src/neural_link_game/evolution/reporting.py` | `GenerationReport` (origem de best/worst/mean nos JSONs) |
| `src/neural_link_game/evolution/stagnation.py` | Rastreador de estagnação |
| `src/neural_link_game/evolution/exploration.py` | Pressão de exploração (−10 por janela sem descoberta) |
| `src/neural_link_game/domain/scoring.py` | `ScorePolicy`, `ScoreTracker`, recompensa tardia, penalidades |
| `src/neural_link_game/engine/episode.py` | Passo do episódio, penalidades, `report_discovery`, fim de vida |
| `src/neural_link_game/engine/population_runner.py` | Execução lockstep dos episódios |
| `src/neural_link_game/memory/collective_memory.py` | Classificação/validação de descobertas e claims de recompensa |
| `src/neural_link_game/engine/spatial_grid.py` | Grade fina: minicélula = 1/10 de célula 12×12 |
| `~/workspace/experimento-chave-teleporte-12x12/results.json` | Agregados por geração |
| `~/workspace/experimento-chave-teleporte-12x12/results-individuals.jsonl` | 630 linhas, 1 por indivíduo |

## 3. Fluxo real encontrado

1. **Cérebros iniciais.** `PopulationFactory.create` (`population.py:237-248,274-280`) cria 30 redes `NeuralNetwork` com `input_size=23`, `hidden_layers=(16, 12)`, `output_size=2` — **614 parâmetros** (confirmado por teste isolado) — cada uma com seed `7 + índice`, pesos aleatórios independentes. Nenhum conhecimento prévio, nenhuma herança.
2. **Episódio.** Cada indivíduo joga até 550 ticks ou até terminar antes por vitória, morte (armadilha) ou **piso de score**: `termination_reason` (`lifecycle.py:50-51`) encerra quando `life_score <= -30`. O score **durante** o episódio é quase só penalidade (ver §4): descobertas pagam **+0 durante o episódio** (detalhe no Módulo 07).
3. **Fim da geração.** `complete_generation` (`coordinator.py:445-454`) executa, **nesta ordem**: (a) `apply_pending_discovery_rewards` — soma +2 por descoberta validada ao score final; (b) `evaluate` — ranking; (c) `select` — top 50%; (d) `breed` — próxima geração.
4. **Ranking (modo `score`, o padrão).** `fitness_key = (score, completed, survived, -deaths, -wrong_paths, -steps, genetic_novelty)` (`evaluation.py:246-248`). O score bruto é o primeiro critério; **a conclusão da missão (`completed`) é apenas o segundo critério, de desempate**. O modo alternativo `stable` (que excluiria `discovery.new` e `exploration.pressure` por serem não-estacionários — `evaluation.py:14-16`) **não foi usado**: o script cria o coordenador sem `ranking_mode`, e o padrão é `"score"` (`coordinator.py`, `evaluation.py:195`).
5. **Seleção.** `survival_ratio=0.5` → 15 sobreviventes de 30 (`selection.py:86-91`); `elite_count=1` (`selection.py:16`).
6. **Reprodução.** `breeding.py:113-123`: o filho de índice 0 é um **clone intacto do 1º colocado** (elite); os outros 29 são mutantes de um pool de **4 progenitores** (`diversity.py:14`, seleção por pontos mais distantes a partir do 1º colocado), sorteados com pesos `[4,3,2,1]` — o 1º colocado tem peso 4/10. **Cruzamento desligado** (`breeding.py:179`, `"crossover": "disabled"`). Mutação: cada parâmetro tem 5% de chance de receber ruído gaussiano σ=0,1 (`mutation.py:13-16`), garantindo ao menos 1 parâmetro mutado; com 614 parâmetros, ~31 parâmetros por filho, em média.
7. **Estagnação.** `StagnationTracker` (paciência 10) é observado a cada geração (`coordinator.py`), mas o script **nunca lê o resultado** e não há parada nem ajuste por estagnação; `stop_on_stagnation` não é usado.
8. **Diversidade.** `measure_population_diversity` é calculada e registrada no relatório, mas **não influencia a seleção** — só o pool de progenitores (4 indivíduos) usa distância genética.

## 4. Evidências no código (com arquivo:linha)

- **O score é dominado por descobertas tardias, não pela missão.** `ScorePolicy` (`domain/scoring.py:47-51`): `new_discovery=+2`, `known_discovery=0`, `death=-1`. Nenhum evento de objetivo (chave, porta, B) altera o score diretamente — o `consume` (`domain/scoring.py:105-130`) só pontua `discovery.new` (+2), `discovery.known` (0), `entity.died` (−1) e conta colisões. Chave/porta/B só rendem pontos **indiretamente**, se virarem descobertas validadas (ver Módulo 07).
- **O score que mata ≠ o score que ranqueia.** O piso é checado ao fim de cada passo com o score **do momento** (`engine/episode.py:1164-1202`, `lifecycle.py:50-51`); as recompensas tardias só são somadas **depois** que todos os episódios terminaram (`coordinator.py:454` antes de `evaluate`). Um indivíduo pode morrer por `score_floor` e terminar a geração com score final positivo.
- **O piso pode ser ultrapassado num só passo.** As penalidades aplicadas num passo são somadas antes da checagem de fim de vida: inatividade −50 (`engine/episode.py:1114-1115`, após 10 ticks parado), pressão de exploração −10 por janela (`engine/episode.py:1147-1148`, `evolution/exploration.py`), e a pressão pode disparar **várias** de −10 de uma vez quando o atraso acumulado vence (`exploration.py:113-123`, `while penalties_applied < due`). Repetição sem rumo (D9) também penaliza (`engine/episode.py:1447-1448`). A penalidade de −30 por repetição de célula está suspensa (`domain/scoring.py:173-186`).
- **A pressão de exploração quase nunca "zera" durante o episódio.** `record_green` (que reinicia o relógio) só é chamado quando a descoberta é `is_new` ou acabou de ser validada (`engine/episode.py:2731`) — e `is_new` é falso para praticamente todos os relatos durante o episódio (Módulo 07). `valid_exploration` (nova minicélula individual) apenas **adia** a cobrança naquele tick (`exploration.py:103-123`); o atraso acumulado é cobrado depois, de uma vez.
- **A vitória não é preservada como elite.** A elite é o 1º colocado por score (`breeding.py:76,113-119`), e o ranking põe score antes de `completed` (`evaluation.py:246-248`).
- **Sem cruzamento; pool de pais pequeno.** `breeding.py:179`, `diversity.py:14` (pool de 4), pesos `[4,3,2,1]` (`breeding.py:123`).

## 5. Evidências nos resultados (números reais dos JSONs)

**Decomposição exata do score (630/630 indivíduos):** `score = 2 × discoveries_new − penalidades`, com penalidades assumindo apenas 8 valores:

| Penalidade líquida | n | Mortes | Motivo |
|---|---|---|---|
| −30 | 411 | 0 | `score_floor` |
| −50 | 77 | 0 | `score_floor` |
| −60 | 50 | 0 | `score_floor` |
| −70 | 26 | 0 | `score_floor` |
| −1 | 45 | 1 | `objective_or_agent_failure` (morte) |
| −11 | 13 | 1 | morte + 1× pressão |
| −21 | 7 | 1 | morte + 2× pressão |
| −20 | 1 | 0 | **o vencedor da gen 0** |

Ou seja: 564/630 (89,5%) terminaram por `score_floor`; 65/630 por morte em armadilha (exatamente os 65 `objective_or_agent_failure`); 1 por vitória. O vencedor é o **único** indivíduo com penalidade −20 (2× pressão, sem morte, sem inatividade).

**O vencedor perdeu a elite para um falido (gen 0):**

| Indivíduo | Score | Descobertas | Células 12×12 | Motivo | Rank |
|---|---|---|---|---|---|
| `population-7-individual-010` | **142** | 106 | 12 | `score_floor` | 1º (elite) |
| `population-7-individual-023` | 84 | 57 | 18 | `score_floor` | 2º |
| `population-7-individual-001` (vencedor) | 38 | 29 | 22 | `objectives_completed` | 3º |

O indivíduo 010 andou em linha reta pela coluna 0 (células `0,0`–`0,11`, 110 minicélulas), morreu por piso no tick 122 — e foi o clone preservado intacto para a geração 1.

**O clone da elite não reproduziu o feito (prova de fitness não-estacionária).** O filho de elite da gen 1 (`g1-population-7-individual-000`, clone do cérebro do 010 — `breeding.py:116-119`, índice 0) fez **score −50, 0 descobertas, `score_floor`**. Genoma idêntico, fitness 142 → −50: o que pagou +212 em gen 0 foram minicélulas que, uma vez validadas, nunca mais pagam (ver Módulo 07). O próprio código admite a não-estacionariedade (`evaluation.py:14-16`, comentário sobre `discovery.new`).

**Score durante o episódio ≠ score final — distorção confirmada:**

- 16 indivíduos terminaram por `score_floor` mas com **score final positivo** (gen 0: 5, gen 1: 1, gen 2: 5, gen 3: 1, gen 4: 2, gen 6: 2). Na gen 0, 29/30 morreram por piso e 5 deles ficaram positivos depois das recompensas tardias.
- Melhor score por geração: 142, 44, 42, 12, 18, −9, 20, −14, −18, −20, 1, 17, −1, 0, 1, −1, 13, −1, 19, 7, −1. Média por geração entre −22,8 e −42,7, sem tendência de alta. Correlação entre melhor score da geração e descobertas médias: **0,86** — o "melhor" acompanha a descoberta, não a missão.
- Média de descobertas por indivíduo: 10,1 (gen 0) → 1,8 → 7,8 → 2,1 → 2,7 → 0,6 → 2,2 → 0,9 → 0,9 → 0,2 → 0,6 → 0,8 → 0,0 → 1,6 → 0,5 → 0,1 → 0,5 → 0,0 → 0,4 → 1,2 → 0,7. O recurso de recompensa secou (Módulo 07).

**A missão não é selecionada — os coletores de chave provam:**

| Geração | Coletor de chave | Score | Descobertas | Motivo | Rank/30 |
|---|---|---|---|---|---|
| 0 | `individual-001` | 38 | 29 | vitória (B) | 3º |
| 3 | `individual-006` | −30 | 0 | `score_floor` | 9º |
| 8 | `individual-022` | −21 | 0 | morte | 4º |
| 9 | `individual-027` | −21 | 0 | morte | 2º |
| 15 | `individual-019` | −30 | 0 | `score_floor` | 20º |

Depois da gen 0, **nenhum** coletor de chave recebeu qualquer descoberta validada (0 em todos), ou seja, coletar a chave rendeu **0 pontos**. Os de gen 8 e 9 ficaram no topo só porque **morreram cedo** (penalidade −21 = morte −1 + 2× pressão), antes de acumular os −30 da pressão — morrer cedo ranqueia acima de sobreviver acumulando penalidade.

**Morrer pode ser a melhor estratégia de ranking:** na gen 12, o melhor score (−1) foi de um indivíduo **morto** por armadilha, com 0 descobertas; na gen 20, entre os 15 sobreviventes (top 15), **14 tinham 0 descobertas e 8 estavam mortos**. Correlação score~descobertas em 630 indivíduos: 0,62; score~células visitadas: **−0,01**; score~colisões: −0,03.

**Seleção existe, mas seleciona o comportamento errado.** Na gen 0, o top 15 tinha média de 18,9 descobertas vs 1,2 no bottom 15 — a seleção funcionou como filtro de "farming" de minicélulas. Nas gerações tardias o filtro não tem mais o que filtrar (gen 20: top 15 com média 1,1 descoberta).

## 6. Causa-raiz confirmada ou hipótese ainda não confirmada

- **CONFIRMADO — Causa-raiz prioritária 1: o ranking premia descoberta validada, não a missão, e a conclusão (`completed`) só desempata.** O vencedor da gen 0 ficou em 3º; a elite foi um indivíduo falido por piso. Chave/porta/B valem 0 pontos diretos. (`evaluation.py:246-248`, `domain/scoring.py:47-51`, dados da gen 0.)
- **CONFIRMADO — Causa-raiz prioritária 2: fitness não-estacionária — a recompensa é um recurso esgotável de uso único.** Cada minicélula paga +2 uma única vez, ao primeiro observador, após validação por um segundo indivíduo. O clone exato do melhor genoma (142) fez −50 na geração seguinte. O modo de ranking `stable`, criado justamente para excluir esse efeito, não foi usado. (`evaluation.py:14-16,195`, `breeding.py:116-119`, gen 1 ind-000.)
- **CONFIRMADO — Causa-raiz prioritária 3: o score que mata o episódio é outro número que o score que ranqueia.** O piso de −30 é aplicado ao score sem recompensas tardias (quase só penalidades); o ranking usa o score pós-recompensa. 16 indivíduos "mortos por piso" terminaram positivos; scores finais de −50/−60/−70 existem apesar do piso de −30, porque penalidades de −50 (inatividade) e múltiplos −10 (pressão) caem no mesmo tick. (`lifecycle.py:50-51`, `coordinator.py:454`, `engine/episode.py:1114-1148`, decomposição exata em 630/630.)
- **CONFIRMADO — Causa-raiz 4: morrer cedo é recompensado pelo ranking.** A morte (−1) interrompe o acúmulo de pressão (−10 a cada 50 ticks sem descoberta); sobreviventes acumulam −30 e morrem por piso. Gen 12: melhor indivíduo era um morto; gen 20: 8 dos 15 selecionados estavam mortos. (Dados + `evaluation.py:246-248` — `survived` só desempata, depois do score.)
- **CONFIRMADO — Causa-raiz 5: a pressão de exploração pune, mas não ensina a explorar.** O relógio da pressão quase nunca zera durante o episódio (só `record_green`, que exige validação — rara no episódio), e a cobrança atrasada dispara acumulada. O resultado prático é um imposto de −30 sobre quase todos (411/630 terminaram exatamente em −30), não um gradiente que distinga bons de maus exploradores. (`evolution/exploration.py:103-123`, `engine/episode.py:2731`.)
- **CONFIRMADO — Estagnação medida, ignorada.** O rastreador existe e o melhor score não melhora após a gen 0, mas nada no experimento reage a isso (sem parada, sem mudança de parâmetros). (`evolution/stagnation.py`, `scripts/run_key_door_teleport_12x12.py` — laço manual sem leitura de `stagnation`.)
- **PROVÁVEL — O gargalo não é a mutação nem o tamanho do pool.** Mutação de ~31/614 parâmetros por filho (σ=0,1 sobre desvio-padrão inicial ~0,25) é perturbação moderada; elite intacta preserva o melhor; pool de 4 pais com pesos 4/3/2/1 concentra a reprodução, mas a gen 1 ainda produziu 44 de melhor score e 37 descobertas num filho — há variação suficiente; o que falta é **direção** no critério, não variação. (Classificação PROVÁVEL porque a variação genética em si não foi medida — ver abaixo.)
- **NÃO VERIFICÁVEL COM OS DADOS DISPONÍVEIS — Diversidade genética e transmissão dos mais aptos.** Os JSONs não guardam pesos, genomas, distâncias genéticas nem o pool de pais por geração (o `GenerationReport` até contém `diversity`, mas os JSONs do experimento não a incluem). Não é possível afirmar se a diversidade genética diminuiu, se o cérebro do vencedor foi ou não progenitor, nem quantos filhos cada pai teve. Proxy comportamental: a similaridade média (Jaccard) dos conjuntos de células visitadas foi 0,23 (gen 0), 0,64 (gen 1), 0,32 (gen 5), 0,28 (gen 10), 0,27 (gen 20) — **não há evidência de colapso comportamental**, mas isso não prova nada sobre os genomas.
- **NÃO CONFIRMADO — Se cruzamento (recombinação) ajudaria.** O cruzamento está desligado por desenho (`breeding.py:179`); sem experimento comparativo não se pode afirmar que ligá-lo resolveria — o critério de seleção é o gargalo anterior.
- **REFUTADO — "A evolução não funcionou porque faltou variação ou porque a mutação destrói os bons cérebros."** A elite é clonada intacta; a gen 1 ainda gerou um indivíduo com 37 descobertas; e o clone exato do melhor genoma regrediu por causa do critério, não da mutação.

## 7. Impacto no experimento

O experimento mediu, na prática, **a capacidade de farmar minicélulas inéditas numa grade de 120×120**, não a capacidade de resolver chave→porta→B. A única vitória foi sorte de cérebro aleatório (gen 0) e o mecanismo de seleção **expulsou ativamente** o comportamento vencedor da posição de elite e nunca voltou a premiar coleta de chave (0 pontos em 4 coletores posteriores). Após o esgotamento das minicélulas próximas da origem, o ranking passou a ordenar indivíduos por **quem acumulou menos penalidade de pressão / morreu mais cedo** — um critério sem relação com a missão. As 21 gerações, portanto, não testaram aprendizagem da tarefa: testaram a exaustão de um recurso de recompensa.

## 8. Impacto potencial no projeto

- **O modo de ranking `score` é inadequado para qualquer tarefa com recompensa de descoberta não-estacionária.** O modo `stable` existe no código (`evaluation.py:189-191`) e foi desenhado para este problema, mas nada no fluxo padrão o ativa. Qualquer experimento futuro que use `EvolutionCoordinator` com o padrão herda o mesmo viés.
- **A elite por score bruto é uma armadilha quando o score mistura recompensas esgotáveis e penalidades de sobrevivência.** Preservar o "melhor" pode preservar um comportamento já sem valor reprodutível (o clone 142→−50).
- **O piso de score como critério de morte, combinado com penalidades em rajada, cria o incentivo perverso de morrer cedo.** Isso contamina qualquer leitura de `survival_rate` e de `best_score` como sinais de aprendizagem.
- **A ausência de genomas/diversidade nos artefatos do experimento torna a evolução inauditável depois do fato.** Sem pesos ou distâncias salvas, frentes como esta ficam limitadas a proxies comportamentais.

## 9. Como reproduzir (comandos/leitura, sem modificar nada)

```bash
# 1. Decomposição exata do score (somente leitura dos JSONs)
python3 - <<'EOF'
import json, collections
rows=[json.loads(l) for l in open('/home/hatch/workspace/experimento-chave-teleporte-12x12/results-individuals.jsonl')]
print(sorted(collections.Counter(r['score']-2*r['discoveries_new'] for r in rows).items()))
# vencedor vs elite na gen 0
g0=sorted([r for r in rows if r['generation']==0], key=lambda x:-x['score'])
for i,r in enumerate(g0[:3]): print(i+1, r['member_id'], r['score'], r['discoveries_new'], r['reason'])
# clone da elite na gen 1
print([ (r['score'],r['discoveries_new'],r['reason']) for r in rows if r['generation']==1 and r['member_id'].endswith('individual-000')])
EOF
# 2. Ranking e elite (leitura)
grep -n "fitness_key = " -A 4 ~/workspace/nlg-experimento-12x12/src/neural_link_game/evolution/evaluation.py
grep -n "child_brain = parent.brain.clone" ~/workspace/nlg-experimento-12x12/src/neural_link_game/evolution/breeding.py
# 3. Tamanho do cérebro / mutação esperada (teste isolado, determinístico, sem escrita)
cd ~/workspace/nlg-experimento-12x12 && PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/python -c "
from neural_link_game.examples.key_door_teleport_12x12 import build_phase
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.core.config import SimulationConfig
phase,_=build_phase()
pop=PopulationFactory().create(phase, population_size=30, seed=7, experiment_id='key-door-teleport-12x12', simulation_config=SimulationConfig(seed=7, max_steps_per_episode=550))
b=pop.members[0].brain; print(b.config.input_size, b.config.hidden_layers, b.config.output_size, len(list(b.flatten_parameters())) )"
# 4. Ordem de complete_generation (recompensa antes do ranking)
grep -n "apply_pending_discovery_rewards(population)" -A 2 ~/workspace/nlg-experimento-12x12/src/neural_link_game/evolution/coordinator.py
```

## 10. O que precisa ser investigado ou corrigido posteriormente

1. **Decidir o critério de seleção antes de qualquer novo experimento:** usar `ranking_mode="stable"` ou um critério que ponha conclusão da missão (e progresso nela) antes de recompensas esgotáveis; testar em experimento curto e comparar.
2. **Salvar genomas (ou ao menos distâncias genéticas, pool de pais e `diversity` do relatório) nos artefatos do experimento** — sem isso, diversidade e transmissão são inauditáveis.
3. **Revisar o piso de score:** penalidades em rajada (−50 de inatividade, múltiplos −10 de pressão num tick) furam o piso e tornam `score_floor` um motivo de morte ruidoso; avaliar separar "morte por inatividade/pressão" de "score de ranking".
4. **Revisar o incentivo de morrer cedo:** morte (−1) não pode valer mais que sobreviver acumulando pressão; avaliar custo de morte compatível com a tarefa ou sobrevivência como critério primário.
5. **Investigar se a pressão de exploração deve zerar o relógio com descoberta *individual* (não validada)** — hoje ela quase nunca zera durante o episódio, virando imposto fixo de −30.
6. **Verificar, com o SQLite de um próximo experimento (o atual foi apagado), a composição das penalidades por tipo** (`inactivity.penalty` vs `exploration.pressure` vs `aimless_repetition`) — os JSONs só permitem a soma.
