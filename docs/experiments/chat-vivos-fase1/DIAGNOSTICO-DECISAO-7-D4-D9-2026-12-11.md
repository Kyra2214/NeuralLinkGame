# Diagnóstico — Decisão 7: valores de pontos e pressão (D4 / D9 / D10.1)

**Data:** 2026-12-11 · **Branch:** `fix/chat-vivos-2026-12-10` · **HEAD:** `ba314e41`
**Natureza: SOMENTE DIAGNÓSTICO. Nada foi alterado.** Nenhum valor, limiar,
tabela, código, teste ou regra mudou neste documento. Todas as opções do §6
dependem de escolha de Alexandre (decisão 7 da auditoria, §7).

**Fontes:** (a) código no HEAD `ba314e41`; (b) experimento parado
`~/workspace/experimento-12x12-fase2-2026-12-10/` — **só lido, não tocado**
(17 gerações, 510 indivíduos, parado por Alexandre às 08:23 de 2026-12-11;
`results.json`, `results-individuals.jsonl`, `RELATORIO.md`);
(c) `docs/experiments/chat-vivos-fase1/AUDITORIA-COMPLETA-2026-12-11.md`
(§3 D4/D9/D10.1; §6 regressão); (d)
`DIAGNOSTICO-FASE3-ONDA2-2026-12-11.md` (aprofundado aqui com recontagem
direta dos dados e novas simulações); (e) `RELATORIO-ONDA2-FINAL-2026-12-11.md`;
(f) simulações curtas em `/tmp/d7/` com as classes reais
(`ExplorationPressureTracker`, `IndividualLifePolicy`, `ScoreTracker`) —
nunca um experimento novo, nunca um re-run.

**Leitura prévia obrigatória deste documento:** REGRAS_DO_PROJETO.md §2
(punições), §3 (tabela oficial de pontuação) e §4 (seleção missão-primeiro).

## 0. Resumo executivo

| # | Pergunta | Resposta curta |
|---|---|---|
| D4 | Por que a vida acaba antes da cadeia? | Vida média **157,4 ticks** (mediana 152) vs. cadeia mínima **220 ticks** — e cadeia realista observada **325–335 ticks**. **75,1%** morreram antes do tick 220. |
| D4 | O que mata? | **Piso de score −30: 505/510 (99,0%)**. `max_steps` (550): **0 mortes** — irrelevante. Da morte por piso, **≥80% exige a inatividade −50** (a pressão sozinha não consegue matar antes do tick 250); só **19,6%** são compatíveis com morte só por pressão. |
| D4 | A receita cobre os custos? | Não: receita total **+377 pontos em 510 vidas (+0,74/indivíduo)**; score final médio **−51,1**. Em gerações 13–16 a receita é **zero** (0 descobertas novas). |
| D9 | O que `valid_exploration` pune? | Atravessar célula **conhecida** sem produzir 1 dos 3 eventos (`item.collected`, `door.opened`, `entity.activated`) dá `False` em **todos** os ticks — inclusive a caminho de um marco conhecido. |
| D9 | Efeito no experimento? | Gens 13–16: **120/120 nascem sabendo a chave E sabendo B**, coletam **1 chave em 120 vidas**, 0 descobertas novas, e o relógio de pressão nunca zera (nenhum `record_green`). |
| D10.1 | Célula espacial: +1 ou +2? | **Oficial: +1** (`scoring_table.py:64`). O +2 é só fallback legado (`scoring.py:55`) — mas o fallback **efetivamente paga +2** a tipos sem valor oficial (ver §5: `teleporter-link` paga +2 no score). |
| −30 | Penalidade ou piso? | **As três coisas existem como dado, e são distintas** (§1): (a) `ScorePolicy.repeated_cell = −30` — dado legado inalcançável; (b) `LifecyclePolicy.minimum_score = −30` — **o piso que mata**, não é penalidade; (c) a regra suspensa REGRAS §2.1 — nunca aplicada. |

**Conclusão do nexo (D4 + D9):** o gargalo é **vida**, não percepção — e
dentro da vida, o gargalo maior é a **inatividade −50** (≥80% das mortes
por piso a exigem), não a pressão −10 nem o teto de passos. Qualquer opção
da decisão 7 que não toque na inatividade só move o subgrupo de ~20% das
mortes compatíveis com pressão pura. E mesmo a vida resolvida não basta
sozinha: o portador da chave não tem rota até a porta (D3, decisão 4) —
6 dos 9 coletores nunca visitaram sequer uma célula de aproximação da porta.

---

## 1. Correções de registro (o que este diagnóstico corrige nos relatos anteriores)

### 1.1 Mortes por piso: 505/510, não 508/510

Contagem direta por `reason` em `results-individuals.jsonl` (510 linhas):

| `reason` | n | % |
|---|---|---|
| `score_floor` | **505** | 99,0% |
| `objective_or_agent_failure` | 3 | 0,6% |
| `objectives_completed` (vitória) | 2 | 0,4% |

A auditoria (§3 D4) escreveu "508/510 por piso" — agrupou as 3 falhas com
o piso. O diagnóstico Fase 3 já corrigia para 505; **esta recontagem
confirma 505**. Os 3 `objective_or_agent_failure` não são morte por piso
nem por `step_limit`.

### 1.2 Vida média: 157,4 ticks; o intervalo "131–212" exclui a geração 0

| | |
|---|---|
| Média geral (`final_tick`, 510 indivíduos) | **157,4 ticks** |
| Mediana | 152 |
| Mínimo / máximo | 10 / 335 |
| Média por geração | 66,9 (gen 0) → 211,8 (gen 16) |
| Média por geração, gens 1–16 | **131,3 – 211,8** |
| Morreram antes do tick 220 (cadeia mínima) | **383/510 (75,1%)** |
| Morreram antes do tick 150 (1ª cobrança de pressão) | 248/510 (48,6%) |
| Alcançaram tick ≥ 300 | 5/510; ≥ 400: **0**; ≥ 500: **0** |

O "131–212" da auditoria é o intervalo das médias por geração **excluída
a gen 0** (66,9). Nenhum indivíduo chegou perto do teto de 550 ticks.

### 1.3 Gens 13–16 também nascem sabendo B (achado novo deste diagnóstico)

O diagnóstico Fase 3 registrou que gens 13–16 nascem sabendo a chave
30/30. A recontagem mostra que também nascem sabendo **B** 30/30:

| gen | `knows_key_at_birth` | `knows_b_at_birth` | chaves | descobertas novas | `known`/indiv. (média) | vida média |
|---|---|---|---|---|---|---|
| 11 | 30/30 | 0/30 | 2 | 1 | — | 153,2 |
| 12 | 30/30 | 0/30 | 4 | 1 | — | 173,0 |
| 13 | 30/30 | **30/30** | 0 | 0 | 153,6 | 186,0 |
| 14 | 30/30 | **30/30** | 0 | 0 | 165,2 | 203,1 |
| 15 | 30/30 | **30/30** | 0 | 0 | 162,3 | 199,3 |
| 16 | 30/30 | **30/30** | 1 | 0 | 178,9 | 211,8 |

B passou a ser conhecido ao nascer a partir da gen 13 — depois das 2
vitórias (gens 11 e 12) validarem B por 2 fontes (Fase E / REGRAS §4).
Ou seja: nas 4 últimas gerações a população nasce sabendo **onde estão a
chave e B**, e mesmo assim coleta **1 chave em 120 vidas**. O gargalo não
é o conhecimento — é a travessia com vida curta sob punição (D9) e sem
rota até a porta (D3).

### 1.4 A cadeia realista é 325–335 ticks, não 220

O 220 é o **mínimo teórico** (BFS verificado neste diagnóstico, §3.1).
Os 2 únicos vencedores levaram **325 e 335 ticks**:

| vencedor | `key_tick` | `door_open_tick` | `final_tick` | chave→porta | porta→B |
|---|---|---|---|---|---|
| gen 11 | 233 | 303 | 325 | 70 ticks | 22 ticks |
| gen 12 | 223 | 313 | 335 | 90 ticks | 22 ticks |

O gap real é, portanto, **~170 ticks** (335 − 157,4), não ~60. Qualquer
opção da decisão 7 deve ser julgada contra o gap de ~170 ticks, não
contra o de 60.

### 1.5 `teleporter-link` paga +2 no score, apesar de "0 pontos" (achado novo, §5)

O diagnóstico Fase 3 / H-G6 afirma "teleporte dá 0 pontos". Isso vale
para a **tabela oficial e para os claims** (sem valor oficial → sem claim).
Mas o **score** paga **+2** ao primeiro descobridor do link, via fallback
legado (`ScorePolicy.new_discovery = 2`, `scoring.py:55`) — provado por
sonda direta com `ScoreTracker.consume` neste diagnóstico (§5.2). Efeito
no experimento: ≤ +2 no total (um único link) — desprezível para o D4,
mas é uma divergência real entre tabela oficial e valor efetivo.

---

## 2. O piso −30: penalidade automática ou piso de vida? (distinção com evidências)

Há **três** "−30" no código. Confundi-los é o erro mais comum deste tema.
A auditoria de regressão (§6, item 1) já os distinguia; este diagnóstico
re-verifica cada um no HEAD `ba314e41`:

| # | O quê | Onde | O que é, com evidência |
|---|---|---|---|
| (a) | `ScorePolicy.repeated_cell = -30` | `domain/scoring.py:58` | **Dado legado, inalcançável como penalidade.** `apply_penalty` levanta `RuntimeError` para `delta == -30` ou `kind == REPEATED_CELL` (`scoring.py:234-238`); `apply_repeated_cell_penalty` levanta sempre (`scoring.py:229-233`). `to_dict()` expõe `repeated_cell: None` + `repeated_cell_status: "suspended"`. Guarda: `tests/test_phase2_exploration_penalties_semantic.py:28`. |
| (b) | `LifecyclePolicy.minimum_score = -30` | `evolution/lifecycle.py:24`; checagem `:50-52` | **O piso de vida — o que mata.** `termination_reason`: `if life_score <= minimum_score: return SCORE_FLOOR` (vitória tem prioridade, `:48-49`). Não é uma penalidade: nenhum ponto é subtraído; é o **critério de encerramento** da vida. É ele que aparece como `reason: score_floor` nos 505. |
| (c) | Regra REGRAS §2.1 (−30 na 3ª entrada, contextual) | REGRAS §2.1 | **Regra suspensa, nunca aplicada.** Não existe nenhum caminho de código que aplique −30 por repetição de célula. O regime é o contextual (§2.3: −1 após 10 repetições comprovadas). |

**Consequência para a decisão 7:** "mudar o −30" é ambíguo e precisa ser
qualificado na decisão:

- Mudar **(b)** (`minimum_score`) muda **quando a vida termina** — é o
  botão da D4. É o que as opções A/B do §6 fazem.
- Mudar **(a)** não muda **nada** no comportamento (só compatibilidade
  de checkpoints serializados).
- Reativar **(c)** seria reintroduzir a penalidade automática por visitas
  — proibida pela REGRAS §2.1 sem evidência contextual — e não é objeto
  desta decisão.

Configuração efetiva do experimento parado (`results.json`,
`parameters.life_policy`): `max_steps: 550`, `minimum_score: -30`
(o `max_steps` padrão da classe é 1.000, `lifecycle.py:23` — o experimento
usou 550).

---

## 3. D4 — A vida acaba antes da cadeia chave→porta→B (nexo causal quantificado)

### 3.1 A cadeia mínima: 220 ticks (BFS re-verificado)

Mapa `src/neural_link_game/examples/key_door_teleport_12x12.py`
(`ASCII_MAP`; A=(0,0), chave=(6,6), porta=(10,11), B=(11,11); porta
fechada como bloqueio, B só via porta). BFS com 4-vizinhança, executado
neste diagnóstico (`/tmp/d7/bfs.py`):

| Trecho | Células | Ticks (0,1 unid./tick) |
|---|---|---|
| A (0,0) → chave (6,6) | 12 | 120 |
| chave → aproximação da porta (9,11)/(10,10) | 8 | 80 |
| aproximação → B (11,11), porta aberta | 2 | 20 |
| **Total em linha reta, sem exploração nem desvio** | **22** | **220** |

Velocidade: 1 minicélula/tick (`MINI_GRID_SUBDIVISIONS = 10`). Qualquer
exploração, desvio, colisão ou hesitação soma ticks acima dos 220.
Referência (Fase 3, H-G6): a rota via teleporte é **mais longa**
(A→pad A (10,4) = 14; pad B (1,8)→chave = 7; total 21 vs. 12 direto) —
o teleporte não encurtaria a cadeia mínima mesmo com arestas.

### 3.2 A vida efetiva: 157,4 ticks; o teto de 550 é irrelevante

- `max_steps_per_episode = 550` (`results.json`), mas **0 mortes por
  `step_limit`** e nenhum indivíduo passou de 335 ticks (§1.2).
- O teto só seria alcançado se o piso/pressão/inatividade não matassem
  antes — ou seja, o teto **não é o gargalo**. A opção "elevar o teto"
  (§6, opção F) sozinha não muda nada; só faz sentido combinada com
  piso/pressão/inatividade.

### 3.3 Decomposição da morte por piso: inatividade vs. pressão vs. max_steps

O `results-individuals.jsonl` não traz os eventos de score por tick, por
isso a decomposição abaixo é por **limites prováveis** (bounds), não por
atribuição direta — ver §7, medição M1, para o que falta para a
atribuição exata. Os limites usam três fatos do código:

1. **A 1ª cobrança de pressão não pode cair antes do tick 150**
   (`exploration.py:21-22`: graça 100 + limiar inicial 50; sem verde, a
   1ª cobrança é no tick 150 — verificado na simulação §3.4).
2. **Pressão sozinha não mata antes do tick 250**: são necessárias 3
   cobranças de −10 para chegar a −30, e a 3ª cai no tick 250 (150, 200,
   250). Mesmo somando o máximo teórico de sangria D9 (−1 por janela de
   10 ticks, §4.4) e a receita máxima sem B (+17 — §3.5), o score antes
   do tick 250 não cruza −30 sem um −50: −20 (pressão) −24 (−1s, 24
   janelas) +17 (receita) = −27 > −30.
3. **Um único −50 de inatividade mata qualquer um que não achou B**:
   a receita máxima sem B é +17, logo −50 leva o score a ≤ −33.

| Faixa de `final_tick` (mortes por piso) | n | % das 505 | Score final médio | Leitura |
|---|---|---|---|---|
| < 150 | 247 | 48,9% | −50,1 | **Inatividade, com certeza**: pressão impossível; média −50,1 é a assinatura de um único −50 |
| 150 – 249 | 159 | 31,5% | −62,7 | **Inatividade necessária**: pressão sozinha dá no máximo −20; média −62,7 ≈ −50 + −10 (+ −1s) |
| ≥ 250 | 99 | 19,6% | −36,6 | **Pressão pura plausível**: média −36,6 ≈ 3–4 cobranças de −10, sem −50 |
| **Total < 250 (inatividade necessária)** | **406** | **80,4%** | — | — |
| **Total ≥ 250 (pressão pura plausível)** | **99** | **19,6%** | — | — |

**Conclusão da decomposição:** `max_steps` contribui **0%**; a pressão
−10 é a causa compatível de no máximo **~20%** das mortes por piso; a
inatividade −50 é **necessária em ≥80%** delas. O piso −30 é o mecanismo
de encerramento em 99% dos casos, mas o **conteúdo** que empurra o score
até o piso é, na maioria, a inatividade.

Reforço independente: o histograma de score final das 505 mortes por
piso — 249 indivíduos entre −59 e −50 (um −50 + receita pequena), 164
entre −99 e −60 (dois −50, ou −50 + pressões), 84 entre −39 e −30
(pressão pura, 3–4 cobranças). O piso é atingido por **overshoot** de uma
cobrança grande (−50), não por erosão gradual de −10.

### 3.4 O relógio de pressão, isolado (simulação com a classe real)

`ExplorationPressureTracker` + `IndividualLifePolicy`, sem verde e sem
inatividade, vida 550 (`/tmp/d7/sim.py`):

| Piso | Morte por pressão pura | Cobranças até morrer |
|---|---|---|
| −30 (atual) | tick **250** | 3 × −10 (150, 200, 250) |
| −60 | tick **400** | 6 × −10 |
| −100 | **não morre** — `step_limit` no tick 550 | 9 × −10 = −90 |
| −150 | **não morre** — `step_limit` no tick 550 | 9 × −10 = −90 |

Com verdes (descoberta global nova, `record_green`): 1 verde no tick 100
→ morte ainda no tick 250; verdes em 50/150/250 → morte no tick 300;
verdes em 100/200/300 → morte no tick 350. Ou seja: **cada verde compra
no máximo ~50 ticks** — e em mapa coberto não há verdes (§3.5).

Estes são **tetos** de vida sob pressão pura: no experimento real a
inatividade corta antes (§3.3). Qualquer previsão do §6 que use estes
números sem o desconto da inatividade estaria superestimando o ganho.

### 3.5 A aritmética do score: receita +0,74 vs. custos −50/−10

Receita total nos 510 indivíduos (valores oficiais, §5):

| Fonte | Valor unitário | Total no experimento |
|---|---|---|
| Células espaciais novas (`spatial-cell`) | +1 | 42 × +1 = +42 |
| Chave coletada (`item-collected`) | +2 | 9 × +2 = +18 |
| Porta aberta (`door-opened`) | +2 | 3 × +2 = +6 |
| Destrancar = usar item (`item-used`) | +3 | 3 × +3 = +9 |
| Link de teleporte (`teleporter-link`, fallback) | +2 | 1 × +2 = +2 |
| Achar B (`final-point-found`) | +50 | 2 × +50 = +100 |
| Concluir (`phase-solution`) | +100 | 2 × +100 = +200 |
| **Total** | | **+377 (+0,74 por indivíduo)** |

Custos: soma dos scores finais = **−26.041** (média −51,1 por indivíduo).
A receita cobre **1,4%** do custo total. Em gerações tardias a receita é
**zero**: gens 13–16 têm 0 descobertas novas, logo 0 verdes, 0 renda de
célula — o indivíduo nasce com o mapa, não há nada novo para descobrir
(cobertura acumulada 133/144), e o relógio cobra −10 a cada 50 ticks por
isso (§4).

Melhor score por geração: nunca acima de **−20** (gen 11); gen 16, a de
maior vida média (211,8), tem melhor score **−1** (o coletor da gen 16,
que morreu com −61 — ver §3.6). Média por geração entre −42 e −57.

### 3.6 Os 9 coletores de chave: a cadeia morre depois da chave

| gen | `key_tick` | `final_tick` | ticks após a chave | porta | B | score | `reason` |
|---|---|---|---|---|---|---|---|
| 2 | 225 | 263 | 38 | não | não | −50 | `score_floor` |
| 10 | 203 | 222 | 19 | não | não | −60 | `score_floor` |
| 11 | 240 | 253 | 13 | não | não | −60 | `score_floor` |
| 11 | 233 | 325 | 92 | sim (303) | **sim** | −20 | `objectives_completed` |
| 12 | 231 | 265 | 34 | não | não | −30 | `score_floor` |
| 12 | 267 | 268 | 1 | não | não | −30 | `score_floor` |
| 12 | 223 | 335 | 112 | sim (313) | **sim** | −21 | `objectives_completed` |
| 12 | 238 | 250 | 12 | não | não | −30 | `score_floor` |
| 16 | 165 | 278 | 113 | sim (248) | não | −61 | `score_floor` |

- `key_tick`: 165–267 (mediana 231). Coletar a chave já consome quase
  toda a vida média (157,4).
- Depois da chave faltam **no mínimo 100 ticks** (8 células até a porta
  + 2 até B). Só 3 coletores tiveram ≥ 92 ticks após a chave; 2 chegaram
  a B. O 3º (gen 16, o mais rápido a achar a chave — tick 165) abriu a
  porta no tick 248 e **morreu por piso no 278, a 20 ticks de B em linha
  reta** — mas vagou 30 ticks após abrir a porta sem chegar a B, logo
  sobreviver mais **não garante** a chegada (§6, opção B).
- Os 6 coletores sem porta tiveram apenas **1–38 ticks** após a chave.
  Para chegar à porta precisariam de mais **42–99 ticks** (70–90 é o
  observado chave→porta nos vencedores). Nenhuma opção que compre menos
  de ~+50 ticks de vida muda o destino deles.
- A seleção não salva quem chega perto: coletar a chave sem abrir a
  porta conta 1 marco, igual para todos — não há gradiente de "chegou
  perto da porta" (auditoria §3 D4; REGRAS §4 proíbe distância até B
  como critério — a porta ≠ B, mas a fronteira precisa ser declarada;
  ver §6, opção H).

**Nexo causal (D4), em uma frase:** com vida efetiva ~157 ticks, cadeia
mínima de 220 (realista 325–335), receita ~+0,74/indivíduo e um −50 de
inatividade que mata sozinho, a taxa de chaves/portas **não pode** subir
por melhorias de sensor/chat sozinhas — é um problema de valores
(vida, piso, pressão, renda), não de percepção.

---

## 4. D9 — A pressão pune a exploração legítima lenta

### 4.1 O que `valid_exploration` considera "exploração válida" (código)

`engine/episode.py:2385-2387` (HEAD `ba314e41`):

```python
valid_exploration = (
    individual_cell_was_unknown
) or bool(produced_information(self._evaluator_events(), self.agent_id))
```

**Termo 1 — `individual_cell_was_unknown`** (`episode.py:1814-1818`):

```python
individual_cell_was_unknown = (
    current_cell != previous_cell
    and not self.individual_map.knows(current_cell)
)
```

A minicélula atual é diferente da anterior **e** desconhecida para o
indivíduo. Atravessar células **conhecidas** — herdadas ao nascer ou
aceitas via chat — dá `False` em **todos** os ticks. Como a herança semeia
a célula semântica inteira (100 minicélulas), um recém-nascido que
atravessa o mapa herdado não produz **nenhum** tick válido por esse termo.

**Termo 2 — `produced_information`** (`engine/individual_planning.py:44-45,
78-84`): só os 3 nomes `item.collected`, `door.opened`,
`entity.activated` (pelo próprio indivíduo). **Descobertas não contam**:
nem `discovery.new` nem `discovery.known`. Teleporte, destrancar,
armadilha, conclusão de objetivo e morte também não contam.

**Consequência:** um indivíduo que nasce sabendo onde está a chave e
caminha com propósito por território conhecido até ela tem
`valid_exploration = False` em todos os ticks da travessia — e o relógio
cobra por isso. É exatamente o caso das gens 13–16 (§1.3).

### 4.2 O relógio de pressão (mecanismo completo)

`evolution/exploration.py` (`ExplorationPressureTracker`):

| Parâmetro | Valor | Onde |
|---|---|---|
| Janela inicial de graça | 100 ticks | `:21` `initial_grace_steps = 100` |
| 1ª cobrança (sem verde) | tick 150 | `:22` `initial_threshold = 50` |
| Cobrança por limiar | **−10** | `:20` `penalty_per_threshold = -10` |
| Limiar mínimo | 50 ticks | `:23` `minimum_threshold_steps = 50` |
| Limiar adaptativo | `max(50, round(distância_média_das_descobertas / 0,2))` | `:43-58` (`threshold`) — sem amostras, vale 50 |
| Máximo numa vida de 550 sem verde | 9 cobranças = **−90** | ticks 150, 200, …, 550 |

**O detalhe que agrava (dívida adiada, nunca perdoada)** —
`exploration.py:78-109` (`advance`):

```python
self.steps_since_green = max(0, tick - reference_tick)
...
if valid_exploration:
    return ()          # não cobra, MAS NÃO zera steps_since_green
due = self.steps_since_green // self.threshold
```

Só `record_green` zera o relógio (`:60-71`: `steps_since_green = 0`,
`penalties_applied = 0`). Um tick com `valid_exploration=True` apenas
**retorna sem cobrar** — o contador continua crescendo desde o último
verde (ou desde a graça inicial de 100). No primeiro tick inválido,
**toda a dívida acumulada é cobrada de uma vez**. Simulação com a classe
real (§3.4): válido até o tick 200 e inválido depois → morte no tick 250
com −30 — os 100 ticks válidos anteriores não perdoaram nada, só
adiaram. Consequência: um indivíduo que explora bem por 140 ticks e
depois precisa de 100 ticks para atravessar território conhecido até um
marco paga a dívida integral — o bom comportamento anterior não o protege.

**Quando `record_green` dispara** — `episode.py:4647` (dentro de
`report_discovery`, `:4645-4660`): só quando a descoberta é
`spatial-cell` **e** (`is_new` **ou** `became_globally_validated`).
`is_new` exige classificação nova **e** validação independente por 2ª
fonte (`episode.py:4540-4560`). Em mapa coberto (0 descobertas novas em
gens 13–16), **o verde nunca dispara** — o relógio corre desde a graça
inicial até a morte, sem nenhum reset.

### 4.3 Medições (reaproveitadas da Fase 3 e re-verificadas no código)

| Medição | Valor |
|---|---|
| Relógio puro, sem exploração válida, ticks 1–550 | **9 cobranças de −10, total −90** (Fase 3, teste `test_d9_pressao_por_tick_sem_exploracao_valida`) |
| Episódio: andar com propósito por rota conhecida, 140 ticks | **−40** (4 × −10, ticks 161, 200, 250, 300) — deslocamento constante de 0,1/tick, progresso líquido 1,0 a cada 10 ticks, ou seja, **não** é inatividade (Fase 3, teste `test_d9_caminhar_rota_conhecida_e_punido_no_episodio`) |
| Gens 13–16 no experimento parado | 120/120 nascem sabendo chave e B; **1 chave em 120 vidas**; 0 descobertas novas; 153–179 `known`/indivíduo (§1.3) |

### 4.4 As outras duas cobranças que interagem com a D9

**Inatividade −50** (`episode.py:2326-2367`; constantes `:138-139`):
`INACTIVITY_WINDOW_TICKS = 10`, `INACTIVITY_PROGRESS_DISTANCE = 0,3`.
Progresso = deslocamento **líquido** ≥ 0,3 unidades de mundo nos últimos
10 passos, ou interação relevante no tick (coletar, abrir, ativar,
concluir). Sem progresso por 10 passos seguidos, dispara −50 uma vez por
episódio de parada (o flag `_stationary_penalty_applied` rearma só após
progresso). **Empurrar a porta fechada sem a chave é indistinguível de
"parado"** para este medidor (deslocamento ~0, sem evento de interação) —
e não há sensor que diga "porta trancada, falta a chave" (auditoria §3
D9). É o −50 que mata ≥80% das vidas (§3.3); a D9 aqui é a pressão
`exploration.pressure` **mais** esta inatividade.

**Repetição contextual −1 (D9 propriamente dita)**
(`evolution/planning.py:111-143, 217-242`; `episode.py:2807-2815`):
−1 após **10 repetições comprovadas consecutivas** (`penalty_window = 10`,
`penalty_per_unproductive_window = -1`). Ação com propósito zera a
sequência; ação neutra ou obstruída também zera — colidir repetidamente
**não** acumula D9 (auditoria §3 D9, confirmado). Para matar sozinha
precisaria de 30 janelas = 300 ticks — **não é a causa da morte prematura**;
é sangria lenta. Não há penalidade de −1 por visitar células conhecidas
nem −30 automático por visitas conhecidas (auditoria §3 D9, confirmado).

### 4.5 Inconsistência a registrar (H-G7 × D9)

O mesmo re-caminhar conta como descoberta para o **fitness** (H-G7:
`individual_discovery_count` soma `discovery.new` **e** `discovery.known`;
99,94% do contado é `known`) mas **não** conta como exploração válida
para a **pressão** (D9). O comportamento é premiado num relógio e punido
no outro. Qualquer decisão em H-G7 (decisão 6) ou D9 (decisão 7) deve
olhar para os dois lados — mudar só um lado aprofunda a incoerência.

---

## 5. D10.1 — Valor oficial vs. valor efetivo de cada ponto/pressão

### 5.1 Tabela oficial (única fonte normativa)

`domain/scoring_table.py:64-77` (`OFFICIAL_DISCOVERY_REWARDS`) e REGRAS §3.1:

| Tipo | Oficial | Produtor no experimento |
|---|---|---|
| `spatial-cell` (descobrir áreas) | **+1** | sim |
| `item-collected` (descobrir itens) | +2 | sim |
| `door-opened` / `entity-activated` (mecanismos) | +2 | sim |
| `item-used` (usar um item) | +3 | sim (`door.unlocked`) |
| `trap-found` (descobrir armadilha) | +2 | sim (`episode.py:1354, 2067`) |
| `enemy-found` | +2 | não (sem produtor) |
| `enemy-defeated` | +10 | não (sem produtor) |
| `final-point-found` (achar B) | +50 | sim |
| `phase-solution` (concluir) | +100 | sim |
| conhecida (`discovery.known`) | **+0** | sim |

### 5.2 Valor efetivo no código — onde diverge da tabela

| Item | Oficial | Efetivo | Veredicto |
|---|---|---|---|
| `spatial-cell` | +1 | **+1** (`scoring.py:146-164`, `_discovery_delta` → `reward_for_discovery`) | **Conforme.** O +2 é só o fallback legado, nunca aplicado a este tipo. |
| `item-collected`, `door-opened`, `entity-activated`, `item-used`, `trap-found`, `final-point-found`, `phase-solution` | +2/+2/+2/+3/+2/+50/+100 | idênticos | **Conforme.** |
| conhecida | +0 | +0 (`scoring.py:56`) | **Conforme.** |
| `teleporter-link` | **sem valor (None)** — "0 pontos" (Fase 3, H-G6) | **+2** via fallback | **DIVERGE.** `ScoreTracker._discovery_delta` (`scoring.py:146-164`): tipo sem valor oficial → `fallback = policy.new_discovery = 2` (`scoring.py:55`). Sonda direta neste diagnóstico: `discovery.new` de `teleporter-link` paga **+2**; tipo desconhecido qualquer também paga +2. |
| Qualquer tipo futuro sem entrada na tabela | sem valor (REGRAS §3.1, regra 10: "não inventar valores") | **+2** via fallback | **DIVERGE em desenho.** O fallback paga +2 a tudo que não reconhece — exatamente o que a regra 10 proíbe. |
| `repeated_cell` −30 | suspenso (REGRAS §2.1) | **inalcançável** (`scoring.py:229-238`) | Conforme como dado; ver §2(a). |
| Piso de vida | — (não é ponto) | **−30** (`lifecycle.py:24, 50-52`) | É o encerramento, não penalidade; ver §2(b). |
| Inatividade | −50 após 10 passos sem progresso (REGRAS §2.2) | **−50** (`episode.py:2364`) | Conforme. |
| Pressão de exploração | −10 por limiar (REGRAS §2.4) | **−10** (`exploration.py:20`) | Conforme. |
| Repetição contextual (D9) | −1 após 10 repetições comprovadas (REGRAS §2.3) | **−1** (`planning.py:129`) | Conforme. |

**Sobre o D10.1 em si:** a leitura (a) da Fase 3 está correta — **+1 é o
oficial**; o enunciado original "inédita +2" está desatualizado; nada
precisa mudar no código para a célula espacial. O que este diagnóstico
acrescenta é que o **fallback +2 existe e paga de fato** (+2 ao
`teleporter-link`, +2 a qualquer tipo desconhecido). O impacto no D4 é
desprezível (≤ +2 por experimento — um único link), mas a divergência é
real e a decisão 7 deve dizer o que fazer com o fallback: mantê-lo (e
aceitar que tipos sem valor pagam +2 no score, sem claim), zerá-lo, ou
restringi-lo. **Não** é o mesmo que mudar `spatial-cell` para +2 — são
duas decisões distintas.

---

## 6. Opções (decisão 7) — com efeitos previstos e riscos

**Base das previsões:** (i) recontagem direta dos 510 indivíduos (§1–§3);
(ii) simulação do relógio de pressão com as classes reais (§3.4);
(iii) a decomposição por limites do §3.3. **Limite geral:** nenhuma
previsão de "quantas chaves/B a mais" pode ser exata sem re-run — a
sobrevivência extra só vira chegada se o cérebro caminhar com propósito,
e o dataset não prova isso (o coletor da gen 16 vagou 30 ticks após abrir
a porta sem chegar a B). As previsões abaixo dizem o que é **certo** (vida
extra, em ticks) e o que é **condicional** (conversão em chaves/B).

**Legenda de confiança:** ● medido/simulação exata · ◐ bound a partir dos
dados · ○ palpite condicionado (precisa de re-run).

| # | Opção | O que muda | Efeito previsto (números) | Riscos |
|---|---|---|---|---|
| **A** | **Piso −30 → −60** (só `minimum_score`, `lifecycle.py:24`) | A vida termina 30 pontos depois | ● Pressão pura: morte no tick 400 em vez de 250 (**+150 ticks de teto**). ◐ No experimento real: **341/505** mortes por piso tinham score final em (−60,−30] — não morreriam naquele tick; a vida extra é o tempo até a próxima cobrança, **≤ 50 ticks (mediana ~25)**. ◐ **B: continua 2** — nenhum coletor ganha o suficiente: os 6 sem porta precisavam de +42 a +99 ticks após a chave; o coletor da gen 16 tinha score −61 e **não** seria salvo por −60. | Afrouxa o que conta como "viver" — o piso é também critério de morte para a seleção (sobrevivência é o último desempate do ranking missão-primeiro). Ganho pequeno pelo preço de mexer no critério de morte. |
| **B** | **Piso −30 → −100** | A vida termina 70 pontos depois | ● Pressão pura: **não morre** — sobrevive aos 550 ticks (9 cobranças = −90). ◐ No experimento real: **505/505** mortes por piso tinham score > −100 (mín. −81) — todas sobreviveriam ao tick registrado; a 2ª inatividade (−50) mata (score ≈ −100). ◐ **B: 2, talvez 3** — o único caso mensurável é o coletor da gen 16 (morreu com −61, 30 ticks após abrir a porta): sobreviveria ao tick 278, mas **vagou 30 ticks sem chegar a B**, logo a chegada é condicional, n=1, fraca. | O piso deixa de matar por pressão dentro de 550 ticks — vira quase só a inatividade (2 paradas) a encerrar vidas; vidas longas sem pressão seletiva de sobrevivência; mais computação por geração. |
| **C** | **Abrandar a pressão** (−10 → −5 por limiar; ou intervalo 50 → 100; ou graça 100 → 200) | Menos −10 acumulados por vida | ● −5/limiar: morte por pressão pura no tick 400. ● Intervalo 100: 1ª cobrança no tick 200, morte na 3ª no tick 400. ● Graça 200: morte no tick 350. ◐ No experimento real: só as **99 mortes (19,6%)** compatíveis com pressão pura são afetadas; os ≥80% mortos por inatividade **não mudam**. ◐ **B: continua 2.** | A pressão existe para estimular novidade global; abrandá-la tira o estímulo — e em mapa coberto quase não há novidade a estimular (o que resta é re-caminhar). Risco baixo de dano, ganho baixo. |
| **D** | **Redefinir `valid_exploration`** — incluir progresso em direção a marco conhecido / rota vigente (ou `discovery.known`, ou 1ª entrada pessoal) | Atravessar conhecido *com destino* passa a ser exploração válida | ● O relógio deixa de cobrar a travessia conhecida: nas gens 13–16 a pressão tenderia a **zero**. ◐ No experimento real: os únicos coletores plausivelmente mortos só por pressão são os 3 com score final **exatamente −30** (ticks 250/265/268); mesmo com +50–100 ticks extras eles **não chegam à porta** (tinham 1–34 ticks após a chave; faltam 70–90). ◐ **B: continua 2** — remove o imposto, não cria a chegada. | Precisa definir "progresso em direção a marco" (distância à rota? waypoint seguinte?) — nova definição, novo limiar. Risco de isentar errância que por acaso segue uma rota (a rota é proposta, não seguida — o cérebro pode ignorá-la). Variante `discovery.known` esvazia o relógio (em mapa coberto ele nunca mais cobraria). Interage com H-G7: se re-caminhar contar na pressão, a coerência com o fitness aumenta — mas o propósito do relógio (novidade *global*) muda de sentido. |
| **E** | **Renda: célula espacial +1 → +2** (mudar a tabela oficial + REGRAS §3.1) | Mais + por célula nova | ● Dobra a renda de exploração. ◐ No experimento real: **efeito zero nas gens 13–16** (0 descobertas novas — não há o que dobrar); nas gens iniciais, +1/indivíduo em média (28 novas na gen 0) — atrasa o piso em **no máximo 1 cobrança (~50 ticks)** para poucos indivíduos. ◐ **B: continua 2.** | Dobra a renda de novidade sem tocar no custo que mata (inatividade). "Farm de novidade": atenuado porque a seleção é missão-primeiro (score bruto não decide o ranking) — o farm afetaria sobrevivência/teto, não a ordem de seleção. Nota: +2 já é o valor efetivo do fallback (§5.2) — esta opção alinharia a tabela com o fallback, não criaria um valor novo. |
| **F** | **Teto `max_steps` 550 → maior (ex.: 1000)** | Teto mais alto | ● **Zero, sozinho**: 0 mortes por `step_limit`, máximo observado 335 ticks. Só faz sentido **combinado** com A/B/C/D — sem mexer no piso/pressão, o teto é irrelevante. | Nenhum, sozinho — mas também nenhum ganho. Custo de computação por geração se combinado com vidas mais longas. |
| **G** | **Inatividade −50 → menor (ex.: −20) ou janela 10 → 20 passos** | Uma parada deixa de matar sozinha | ◐ É o **único** botão que toca os ≥80% de mortes que exigem o −50: com −20, uma parada leva o score a ~−20 > −30 — seriam necessárias 2 paradas (ou parada + pressão) para morrer. ○ **Efeito em B: não mensurável neste dataset** — não há dado sobre o timing da 2ª parada nem sobre o que o indivíduo faria com a vida extra. É a opção de maior efeito potencial **e** de maior incerteza. | O −50 é o principal sinal de "morte" do sistema; enfraquecê-lo deixa indivíduos parados viverem até o teto, enfraquece o sinal de sobrevivência para a seleção e pode deixar comportamento travado persistir por gerações. É também o botão mais distante do espírito da REGRAS §2.2 (a inatividade é punição por comportamento improdutivo comprovado, não por falta de sorte). |
| **H** | **Gradiente de missão na seleção** (crédito parcial por chegar perto da porta *com* a chave — não é distância até B) | A seleção favorece quem avança na cadeia, mesmo sem concluir | ● **Zero efeito em vida/ticks** — não é um valor de pontos/pressão. ○ Efeito em seleção: não mensurável sem re-run; criaria pressão seletiva pela cadeia onde hoje há um degrau (chave = 1 marco, igual para todos os coletores). | É desenho de avaliação (Fase B), não valor. "Perto da porta" precisa de definição declarada que não seja distância até B (REGRAS §4). Sem ela, reintroduz pela porta dos fundos o que a regra proíbe. |
| **I** | **Manter como está** | Nada muda | ● **B segue ~0,4% (2/510), chaves ~1,8% (9/510)**. A seleção continua sem material para trabalhar: 9 chaves em 510 vidas não sustentam evolução da cadeia. | Zero risco de regressão; aceita explicitamente que a cadeia é quase impossível nas condições atuais. |

**Combinações (não são opções separadas, são somas):**

- **A/B + D** fecha o gap pelos dois lados (viver mais + não ser punido
  no trajeto conhecido) — é a combinação que a Fase 3 sugeriu como a que
  "fecha o gap", mas o ganho em B continua **condicional** (§6, ressalva
  geral): a vida extra só vira chegada se o cérebro usar a rota, e o
  dataset não prova isso.
- **B + G** (piso −100 + inatividade menor) é a combinação de maior vida
  extra, e também a de maior afrouxamento do sinal de morte — os dois
  botões que matam seriam afrouxados ao mesmo tempo.
- **E + qualquer uma**: a renda só ajuda as gerações iniciais; em mapa
  coberto é zero. Não muda o resultado de nenhuma combinação nas gens
  tardias.
- **F só faz sentido dentro de uma combinação** com A/B/C/D/G.
- **D interage com a decisão 4 (D3)**: mesmo com vida e sem pressão, o
  portador da chave continua sem rota até a porta — 6/9 coletores nunca
  visitaram uma célula de aproximação da porta. Vida sem localização da
  porta é vida vagando.

**Ordem sugerida (não decidida):** D10.1 primeiro (é a confirmação mais
barata — §5.2 mostra que a resposta é "+1 oficial, e o fallback +2 precisa
de uma decisão própria"), depois D9 (D), depois D4 (A/B/C/G) — porque os
valores determinam se a cadeia é sequer *possível*, e sem vida suficiente
nenhuma habilidade validada (decisão 6) ou rota de teleporte muda o
resultado. Esta ordem é a mesma sugerida pela Fase 3 (§ "Decisões
pendentes").

---

## 7. O que NÃO pode ser afirmado a partir deste dataset + medições necessárias

### 7.1 Limites deste diagnóstico

1. **A decomposição inatividade × pressão (§3.3) é por limites, não por
   atribuição direta.** O `results-individuals.jsonl` não traz eventos de
   score por tick. O "≥80% exige inatividade" é um bound provado (pressão
   sozinha não alcança −30 antes do tick 250), não uma contagem de
   "morreu por X". A contagem exata exige a medição M1.
2. **Nenhum ganho em B é garantido por nenhuma opção isolada.** Todas as
   previsões de B do §6 são "continua 2" ou "2, talvez 3 (fraco)". A
   conversão de vida extra em chegada depende de comportamento (seguir a
   rota, não vagar) que o dataset não mede — ver M3.
3. **Os efeitos de G (inatividade) e H (gradiente) são os mais incertos.**
   G toca o maior grupo de mortes mas não há dado sobre 2ª parada; H não
   toca a vida e só se mede por re-run com seleção.
4. **Os números valem para este mapa/seed/população** (12×12, seed 7,
   pop 30, 17 gerações). Outro mapa (mais aberto, cadeia mais curta)
   mudaria o gap 220 vs. 157 — a estrutura (piso × inatividade ×
   pressão) é geral, os números não.

### 7.2 Testes e medições necessários para validar a futura escolha

| # | Medição / teste | O que estabelece | Quando |
|---|---|---|---|
| M1 | **Log de eventos de score por tick e por indivíduo** (qual cobrança matou quem: `inactivity.penalty`, `exploration.pressure`, `aimless_repetition`, com tick e score pré/pós) num re-run curto | Transforma o bound "≥80% exige inatividade" (§3.3) em contagem exata; diz quantas mortes cada botão da decisão 7 realmente move | Antes de escolher entre A/B/C/G — é a medição que falta para decidir com números, não com bounds |
| M2 | **Re-run de variável única** por opção (mesmo mapa/seed/pop, N gerações): medir `mean_final_tick`, chaves, portas, B, score médio, e a distribuição de mortes por causa (com M1) | Efeito real de cada opção isolada, sem confundimento; em particular: A/B (piso) e G (inatividade) | Depois da escolha — uma opção por vez, nunca várias juntas no primeiro re-run |
| M3 | **Métrica de adesão à rota após a chave** (fração de ticks com movimento que reduz a distância ao waypoint da rota; tempo chave→porta por indivíduo) | Se a vida extra vira chegada (o pressuposto de todas as previsões de B do §6) — hoje só há 2 vencedores e 1 quase-vencedor como evidência | Junto com M2; sem ela, um ganho em vida pode ser confundido com ganho em missão |
| M4 | **Teste unitário do fallback +2** (`ScoreTracker.consume` com `discovery.new` de tipo sem valor oficial — `teleporter-link`, tipo desconhecido) afirmando o valor efetivo atual (+2) | Documenta a divergência do §5.2 como comportamento testado, para que a decisão sobre o fallback (manter/zerar/restringir) tenha um teste a atualizar | Antes da decisão sobre o fallback; é o teste que falta para o D10.1 ficar fechado |
| M5 | **Sonda de `valid_exploration` por variante** (episódio controlado, como o teste D9 da Fase 3): rota conhecida com marco / `discovery.known` / 1ª entrada pessoal — medir cobranças por variante | Qual variante de D resolve o imposto sobre a travessia conhecida sem esvaziar o relógio (em especial: a variante `discovery.known` nunca mais cobraria em mapa coberto) | Antes de implementar D; decide entre as sub-variantes sem re-run |
| M6 | **Medição da 2ª parada** (tempo até o 2º −50 após progresso; fração de indivíduos que param 2× numa vida) num re-run curto | O que G realmente compraria: se a 2ª parada vem logo, G compra pouco; se demora, G compra muito | Antes de escolher G — sem ela, G é a opção de maior incerteza do §6 |
| M7 | **Suíte completa no HEAD pós-decisão** (com `TMPDIR=~/tmp-nlg`) | Que a opção escolhida não regrediu nada (em especial: o guarda `test_phase2_exploration_penalties_semantic.py:28` e os testes de medição Fase 3, que devem ser atualizados para os novos valores) | Após implementar a escolha, antes de qualquer re-run longo |

### 7.3 O que este diagnóstico NÃO recomenda (por falta de base)

- Não afirmar que "piso −60 resolve o D4": o §6-A mostra que o ganho
  real é ≤ 50 ticks e **nenhum** coletor observado chega à porta com ele.
- Não afirmar que "piso −100 dá B=3": o único caso (gen 16) vagou 30
  ticks após abrir a porta sem chegar a B — a chegada é condicional.
- Não tratar `max_steps` como botão do D4: 0 mortes por teto.
- Não confundir os três "−30" do §2 ao escrever a decisão — a decisão
  deve nomear `minimum_score` (b), não "o −30".

---

## Apêndice — método e reprodutibilidade

- **Recontagens:** `python3` sobre
  `~/workspace/experimento-12x12-fase2-2026-12-10/results-individuals.jsonl`
  (510 linhas) e `results.json` — contagens por `reason`, `final_tick`,
  `score`, `key_tick`, `knows_key_at_birth`, `knows_b_at_birth`,
  `discoveries_new/known`. Nenhum arquivo do experimento foi tocado.
- **BFS:** `/tmp/d7/bfs.py` — grade 12×12 do `ASCII_MAP`
  (`key_door_teleport_12x12.py`), 4-vizinhança, paredes e porta fechada
  como bloqueios. Resultados: A→chave 12, chave→aproximação 8,
  aproximação→B 2; via teleporte 21 vs. 12 direto.
- **Simulações do relógio:** `/tmp/d7/sim.py` — importa as classes reais
  do HEAD (`evolution/exploration.py`, `evolution/lifecycle.py`,
  `domain/scoring.py`) e executa o `advance()`/`termination_reason()`/
  `consume()` sem simular o mundo. Resultados no §3.4 e §5.2 (sonda do
  fallback: `teleporter-link` → +2, tipo desconhecido → +2,
  `spatial-cell` → +1).
- **Linhas citadas:** verificadas no HEAD `ba314e41` por `grep -n`
  (exploration.py, lifecycle.py, scoring.py, scoring_table.py,
  episode.py, individual_planning.py, planning.py). As linhas da
  auditoria/Fase 3 que mudaram de número entre HEADs foram re-verificadas
  aqui; os números deste documento são os do HEAD atual.
- **Arquivos alterados nesta investigação:** somente este documento
  (`docs/experiments/chat-vivos-fase1/DIAGNOSTICO-DECISAO-7-D4-D9-2026-12-11.md`).
  Nenhum código, teste, regra ou valor foi alterado.
