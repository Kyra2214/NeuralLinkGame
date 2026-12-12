# INVESTIGAÇÃO — Coorte fase 2: as quatro alternativas de encerramento

**Data:** 2026-12-12 · **Branch:** `fix/chat-vivos-2026-12-10` · **HEAD:** `b1639a0e`
**Âmbito:** somente leitura + este documento + sondas de caracterização
(`tests/test_coorte_fase2_sonda.py`, 15 testes). Nenhum código funcional,
teste existente ou `REGRAS_DO_PROJETO.md` foi alterado. Nenhum commit,
push, merge, PR ou CI. **Nenhuma alternativa foi escolhida** — a §10 traz
uma recomendação técnica fundamentada, explicitamente separada da decisão,
que é de Alexandre.
**Base:** `INVESTIGACAO-COORTE-TRAVADA-2026-12-11.md` (prova de
inalcançabilidade), `DECISAO-COORTE-OPCOES-APROFUNDADAS-2026-12-11.md`
(5 opções), `DECISOES-1-2-G3-G2-2026-12-12.md`,
`PROPOSTA-REDE-SEGURANCA-NASCIMENTO-2026-12-11.md`, `REGRAS_DO_PROJETO.md`
§4/§8, código real no HEAD acima, sondas
`tests/test_decisoes1_2_dreno_sonda.py`.

## 0. Método e estatuto da evidência

Três naturezas de evidência, separadas em todo o documento:

1. **Real** — `BirthScheduler`/`TemporalPopulationRunner` de produção
   executados (sondas `test_atual_*`, `test_fantasma_*`).
2. **Simulação em memória** — modelo `_Sim` nas sondas, que replica a
   cadência FIFO de 5 ticks, a ordem morte→nascimento do `step` e a
   receita da Onda 2. A receita foi identificada exatamente: vidas
   `randint(100, 200)`, seed 7, sorteadas no nascimento em ordem FIFO —
   reproduz byte a byte os números-base publicados (pop 30, 3.000 ticks:
   552 nascidos, 527 mortes, 25 vivos, 5 pendentes, 0 gerações; pop
   1/2/3/5 idem). As regras candidatas são modeladas por fora; passar na
   simulação prova a aritmética da regra no modelo, **não** prova o
   comportamento do runner real (ver testes necessários, §9).
3. **Roteirizado** — vidas fixas para isolar um mecanismo; prova
   possibilidade construtiva, não frequência.

## 1. Correções a afirmações anteriores (refutadas nesta fase)

Três afirmações das ondas anteriores **não se reproduzem** tal como
formuladas. Registá-las é parte da entrega:

1. **"29/30 membros da gen 0 vivos no fecho (97% de sobreviventes)" —
   leitura errada.** Na opção 1 limpa, a gen 0 fecha no tick 298
   (reproduzido), com 29 vivos etiquetados gen 0. Mas até lá **nasceram
   59 etiquetados gen 0** (30 iniciais + 29 reposições já nascidas,
   porque a cadência de 5 ticks liberta reposições enquanto os iniciais
   ainda nascem até ao tick 145 e depois sem parar). São 29/59 nascidos
   na janela vivos (49%) e apenas **3/30 originais iniciais** vivos
   (10%). A coorte da opção 1 não é "quase toda sobrevivente": é uma
   janela onde nascem ~2×pop e morrem pop. A conclusão qualitativa
   anterior (gerações sobrepostas, não comparáveis como coortes)
   mantém-se; o número 97% não.
2. **"Predicado antigo fecha a gen 1 no tick 410 após uma morte e
   congela o contador em 22/30" — não reproduzido numa só autoridade.**
   Modelando a coexistência como um único `record_death` com os dois
   predicados em OR e contador por geração de nascimento, seed 7, o
   predicado antigo **nunca** fecha antes do contador (fechos
   298/614/938, iguais aos da opção 1 limpa). Os números 410/22 eram
   artefacto de duas autoridades na sonda anterior (contador externo
   por geração corrente + scheduler a etiquetar pedidos por outra
   regra). O perigo de coexistir é real mas outro — fecho prematuro
   quando a coorte seguinte ainda tem poucos nascidos (§3A, demonstrado
   roteirizado) — e a remoção continua obrigatória, por razões mais
   precisas.
3. **"≈1.050 mortes equivalem a 35 gerações da opção 1" — errado.**
   Na simulação, a opção 1 fecha a 35.ª geração no tick 11.252 com
   **2.036 mortes totais** (as coortes antigas continuam a morrer e a
   contar no total). 1.050 = 35×30 é o número exato da **opção 2**
   (cada coorte tem exatamente pop mortes; 35.º fecho no tick 11.335).
   A equivalência em ticks (~11.200) estava certa; a de mortes não.

Confirmado sem alteração: causa raiz e prova de inalcançabilidade;
cadência G5 respeitada; sucesso nunca chama `record_death` (G3); dreno
sem teto (G2); sem rede de segurança no nascimento; decisões 1 e 2
sozinhas não resolvem (§8).

## 2. As quatro alternativas — definição precisa e onde mexem

Terminologia: no código os modos são `GLOBAL_STEPS` (a tarefa chama-lhe
FIXED_STEPS; não existe esse nome no repo), `GENERATIONS` e
`UNTIL_COMPLETION` (`DurationMode`, `experiment_lifecycle.py:29-32`).
O predicado atual vive em `BirthScheduler.record_death` (`:240-251`) e
corre **em todos os modos temporais** — o scheduler não conhece o modo
de duração. Logo, qualquer alternativa muda etiquetas
(`temporal_generation`, `completed_generations`) também em
`GLOBAL_STEPS`/`UNTIL_COMPLETION`, não só em `GENERATIONS`, salvo se a
implementação passar o modo ao scheduler (mudança nova, a decidir
explicitamente — não presumir).

### Alternativa 1 — Mortes (fins de vida) acumuladas

**Definição precisa proposta:** cada geração `g` tem um alvo congelado
`cohort_target[g]` (= `population_size` no instante em que `g` é
inaugurada; para `g=0`, o inicial). `g` completa quando o número de
fins de vida registados de membros **nascidos em `g`** atinge o alvo.
A reposição do fim de vida que fecha já nasce em `g+1`; reposições de
sobreviventes de `g` que morrem depois do fecho nascem em `g+1`
(contador já ≥ alvo), nunca de volta em `g`. "Geração" passa a
significar **janela de pop fins de vida**, com ~2×pop nascimentos por
janela em regime (medido: 59 por janela, pop 30).

**Onde muda:** só `experiment_lifecycle.py`: `BirthScheduler` ganha
`terminal_by_generation` + `cohort_target` (serializados em
`to_dict`/`from_dict`, senão a retomada diverge); bloco `:243-251` de
`record_death` é **substituído** (§3A); recomenda-se ainda tornar a
geração do pedido autoritativa em `record_birth` (hoje o registo
`born` etiqueta `max(temporal_generation, pedido)` — `:184-206` — o que
faz um pedido antigo libertado tarde nascer com a etiqueta corrente;
no modelo, corrigir isto não muda os ticks de fecho 298/614/938, mas
elimina uma segunda autoridade de etiqueta, que foi a origem do
artefacto 410/22). Nada muda em `_reserve_slot`, `release`,
`_duration_reached`, `_should_finish`, `_prune_terminated`, `step`.

**Medido (simulação):** pop 30: fechos 298/614/938, ritmo ~320
ticks/geração, 35 gerações em 11.252 ticks, 2.036 mortes; população
viva mantém-se ~pop (integral indivíduo-ticks nos primeiros 315 ticks:
6.849). Pop 2: 141/390/563; pop 5: 198/434/703; pop 1: idêntico ao
atual (21 gerações/3.000 ticks, primeiro fecho 141). No máximo 2
etiquetas vivas em simultâneo (medido); ao tick 410, 8 vivos gen 0 +
21 gen 1.

**Segredo de B / herança:** nenhum portão tocado; nascimento continua
~5 ticks após a morte (mais fila), `transfer_inheritance` e cursor de
chat do pai como hoje; só muda a etiqueta do filho. 2db+x intacta:
o predicado lê só contadores do scheduler, nenhuma BD por tick, sem
fila nova. `route_planning` sem interação.

### Alternativa 2 — Coorte congelada (reposições para g+1, retidas)

**Definição precisa proposta:** os originais de `g` são um conjunto
fechado de pop membros (iniciais de `g=0`; lote retido nos fechos
seguintes). Reposições de mortes de `g` são **retidas** (não nascem)
até todos os originais de `g` terminarem e não haver nascimento
inicial de `g` pendente; nesse instante `g` completa e o lote de pop
nascimentos é agendado na cadência (slots de 5 em 5 a partir do
fecho). "Geração" = **conjunto fechado que vive e morre junto**;
nascidos=mortes=pop por geração, exato.

**Onde muda:** `record_death` (reposição sempre `g+1` retida; fecho
sobre originais); nova lista `held` no scheduler + serialização +
reconciliação na retomada (`__post_init__`); `release`/`advance` não
libertam retidos antes do fecho; `_should_finish` tem de distinguir
"fila drenada" de "retidos à espera de fecho" (hoje lê só `pending`);
`_prune_terminated` sem mudança de lógica, mas mortos-pais ficam
retidos até ao fecho (até ~300 ticks, pop 30) e `population.members`
chega a pop mortos + lote a nascer. É a maior mudança das três
primeiras.

**Medido (simulação):** pop 30: fechos 315/641/959, 35 gerações em
11.335 ticks — ritmo em ticks quase igual ao da opção 1 — mas com
**metade do trabalho vivo**: 1.050 mortes (vs 2.036), integral
indivíduo-ticks gen 0 = 4.164 (vs 6.849 na mesma janela; em 11.200
ticks, 155.002 vs 302.906). População desce de 26 (tick 145) a 0 no
fecho; ≤10 vivos durante 135 dos primeiros 315 ticks. Lote pós-fecho:
30 nascimentos em 150 ticks (população 0→30 em rampa).

**Segredo de B / herança:** nenhum vazamento novo; o efeito é atraso —
o filho nasce até ~300 ticks após a morte do pai, com cursor de chat
do pai congelado na morte: nasce sistematicamente atrasado face ao
chat publicado entretanto (a semeadura de validados continua a
entregar o validado por duas fontes; aceites não validados chegam
tarde ou nunca — decisão 8 fica mais pesada). Conhecimento validado,
incluindo B quando validado, chega mais tarde, nunca mais cedo.
2db+x como arquitetura intacta; a latência morte→nascimento, que é
quando a herança viaja, alonga-se estruturalmente. Mortos retidos
como pais alongam também o pickle por passo do `TemporalLiveRun`.

### Alternativa 3 — Janela fixa de tempo W

**Definição precisa proposta:** `g` completa quando o relógio global
cruza `(g+1)×W`; vivos são reetiquetados para `g+1` sem renascer;
pendentes têm de ser reetiquetados ou nascer com a etiqueta corrente
(decidir — hoje `record_birth` já etiqueta pela corrente, mas
`live_by_generation` conta pela etiqueta do pedido: sem corrigir,
os contadores divergem da etiqueta). "Geração" = **fatia de W ticks**.

**Onde muda:** parâmetro novo `generation_window_ticks` (validado,
exposto em `experiments.create`, serializado); fecho novo em
`TemporalPopulationRunner.step` (ou método chamado por ele) com
reetiquetagem de `member.temporal_generation` e
`_generation_by_member` dos vivos — hoje a etiqueta só é atribuída no
nascimento; predicado de `record_death` removido/reduzido a
contabilidade. Variante híbrida tempo-OU-mortes é a união dos diffs
1+3 e exige decidir o destino do contador quando a janela fecha
primeiro.

**Medido (simulação, pop 30):** W=200 fecha com 14 mortes (menos de
metade da pop); W=320 com 36; W=500 com 66; W=1000 com 158. Não há W
neutro: W < vida típica ⇒ maioria muda de geração sem morrer; W ≫
vida ⇒ várias linhagens completas por "geração". 35 gerações =
35×W ticks por construção (7.000/17.500/35.000 para W=200/500/1000).
Fecha mesmo com todos vencedores/sucesso congelado (única que dispensa
a decisão 1 para o fecho) e mesmo se ninguém morrer.

**Segredo/herança:** mecânica e timing intactos; só etiquetas. Um
indivíduo pode nascer em `g`, viver 10 ticks e acordar em `g+1`;
proveniência geracional dos registos herdados fica ambígua. É a que
mais se afasta do desenho G4 documentado e da noção de geração como
linhagem do 12×12. E **não fica decidida sem o valor de W**, que é uma
segunda decisão embutida.

### Alternativa 4 — Abandonar GENERATIONS temporal

**Definição precisa:** `DurationMode.GENERATIONS` deixa de guardar o
fim; duração por `GLOBAL_STEPS` (já existe), `UNTIL_COMPLETION` (já
existe) ou critério novo por mortes totais (ramo novo em
`_duration_reached`; contador `scheduler.deaths` já existe).
"Geração temporal" deixa de existir; a geração genética do caminho
clássico (`coordinator.py`) não é afetada.

**Onde muda:** maior âmbito, sobretudo remoção: enum/`from_dict`
(rejeitar ou traduzir `{"mode": "generations"}` em
`experiments.create`), ramo GENERATIONS de `_duration_reached`,
predicado de `record_death`, `completed_generations`/
`temporal_generation`/`live_by_generation` como campos mortos ou
removidos com migração de estados salvos, `summary()`. Na forma
mínima ("deixar de usar") quase não há código novo — o trabalho é
redefinir o experimento: "35 gerações" traduz-se para ~11.252 ticks
(equivalência opção 1) ou 2.036 mortes totais (idem) ou 1.050 mortes
(equivalência opção 2) — traduções diferentes conforme a régua, ou
seja, a decisão não desaparece, muda de sítio.

**Segredo/herança/cadência:** intactos. Perde-se comparabilidade por
geração entre pops diferentes: 10.000 ticks com pop 30 contêm ~5× as
mortes/aprendizagem de pop 5; mortes totais é o critério substituto
menos sensível a pop, mas sem noção de coorte. Testes de coorte ficam
sem objeto (remoção explícita, não ajuste).

## 3. Problemas obrigatórios

### A. Predicado antigo: remover, não coexistir

**O que a execução mostrou.** (i) Seed 7, coexistência OR numa só
autoridade: predicado antigo redundante, nunca fecha antes do contador
(sonda `test_sim_hibrido_seed7_*`). (ii) Roteirizado: ele **pode**
fechar uma geração com contador muito abaixo do alvo. Mecanismo: a
geração `g+1` inaugura-se com exatamente **1** nascido (a reposição da
morte que fechou `g`); o inflow seguinte depende de mortes dos
sobreviventes de `g`. Se esse primeiro membro morrer antes de o
segundo nascer — sobreviventes longos, sucesso congelado (G3),
nascimento falhado (§3E), pop a encolher — então
`live_by_generation[g+1]==0` sem pendente de `g+1` e o predicado antigo
fecha `g+1` com contador 1/pop, a reposição salta para `g+2`, e
`completed_generations` passa a contar uma geração que nunca cumpriu a
definição nova. Em `GENERATIONS`, o limite pode ser atingido por
fechos espúrios. Sonda roteirizada pop 3: híbrido completa `[0, 1]`
com contador de gen 1 = 1/3; opção 1 limpa completa só `[0]`
(`test_sim_hibrido_fecho_prematuro_roteirizado`).

**Porquê remover:** dois predicados = duas definições de "completa" no
mesmo `record_death`; o antigo não é um caso especial do novo (fecha
com contador de 1 a pop−1 sempre que `nascidos(g) < pop` e todos
morreram sem pendente), nem o novo é caso especial do antigo. Manter
ambos torna `completed_generations` uma mistura inauditável das duas
semânticas e reintroduz travamento/fecho espúrio exatamente nos casos
limite (sucesso, falha, pop variável) que a decisão tem de cobrir.
**Caminhos a mudar:** bloco `:243-251` de `record_death` substituído
pelo contador (não complementado); `live_by_generation` fica como
contabilidade/diagnóstico sem papel no fecho (ou sai); etiqueta de
`record_birth` alinhada ao pedido (segunda autoridade eliminada);
testes que consagram o travamento reescritos explicitamente
(`test_g4_cohort_stays_zero_for_multi_member_population`,
`test_g6_pruning_*` parcial). Referência anterior reproduzida e
corrigida: fecho limpo gen 0 no tick 298, 29 vivos etiquetados gen 0
— mas 59 nascidos na janela, 3 originais (§1.1).

### B. Reposição e mortes simultâneas — cenários testados

Real = scheduler/runner de produção; Sim = modelo. Contador de mortes
≠ nascidos em **todos** os cenários: nascidos incluem iniciais e
reposições libertadas; mortes contam fins de vida; a fila separa os
dois por ≥5 ticks e por backlog; sucesso (hoje) não é morte nem gera
nascimento; nascimento falhado regista `born` sem membro (§3E). Na
opção 1 em regime: 59 nascidos vs 30 mortes por janela no fecho.

| Cenário | Hoje (real) | Alt 1 | Alt 2 | Alt 3 | Alt 4 |
|---|---|---|---|---|---|
| Uma morte | Reposição +5 ou atrás da fila; coorte não fecha (pop≥2) | Contador +1; fecha só na pop-ésima | Retida p/ g+1; pop viva −1 | Reposição normal; janela manda | Reposição normal |
| Várias mortes mesmo tick | FIFO, slots 5/5/5; não fecha | Cada uma conta; a que atinge o alvo fecha, reposições seguintes já g+1 | Todas retidas; se eram os últimos originais, fecha e lote agenda | Idem hoje | Idem hoje |
| Toda a pop morre | Não fecha; pendentes todos gen 0 (sonda real pop 3: slots 15/20/25) | Fecha se mortes da janela ≥ alvo (em geral sim) | Fecha; lote nasce em rampa de pop×5 ticks, pop viva 0 entretanto | Não fecha por isso; espera W | Nada fecha; critério de fim decide |
| Reposição atrasada (fila) | Real: morte no tick 0 com iniciais pendentes nasce no tick 25 (pop 5) | Atraso não afeta contador (conta na morte, não no nascimento) | Atraso estrutural até ao fecho + rampa | Atraso não afeta janela | Idem hoje |
| Reposição simultânea | Agendamento nunca simultâneo (cadência); libertação simultânea só em salto de relógio (real: `release(tick=25)` liberta 5) — no runner `advance(1)`, máx. 1/tick | Idem | Lote espaçado 5/5, nunca simultâneo | Idem hoje | Idem hoje |
| Fila de nascimentos | FIFO = ordem de agendamento (slots monótonos); cabeça bloqueia | Idem; pendentes de g e g+1 coexistem na fila | Fila + lista retida nova; retidos não bloqueiam FIFO se separados | Pendentes atravessam a fronteira da janela (reetiquetar: decidir) | Idem hoje |
| Nascimento bem-sucedido | Etiqueta = max(corrente, pedido) | Idem salvo correção recomendada (pedido autoritativo) | Nasce só no lote; etiqueta g+1 exata | Etiqueta da janela corrente | Etiqueta sem significado |
| Nascimento falhado | Exceção mata a corrida (sem rede); se apanhada e ignorada, fantasma (§3E) | Fantasma não conta mortes: fecho por contador sobrevive, mas pop viva encolhe e `live_by_generation` mente | Pior: fantasma no lote = coorte seguinte nasce pop−1 com alvo pop; sem reconciliação, fecho seguinte bloqueado ou alvo errado | Janela fecha na mesma; fantasma contamina contadores | Critério por ticks/vitória sobrevive; por mortes, idem alt 1 |

### C. População variável

**Facto de produção:** `population_size` é fixo por corrida — nenhum
caminho em `src/` o altera depois de `BirthScheduler.initial`
(`core_service.py:598` fixa-o na criação). "População variável" hoje é
só **população viva efetiva** variável: rampa inicial 0→pop em
(pop−1)×5 ticks, encolhimento por sucesso congelado, por falha de
nascimento, e (alt 2) por desenho até 0. Aumentar/diminuir pop a meio
exigiria API nova; as semânticas abaixo são a especificação que essa
API teria de respeitar, por alternativa:

- **Começa com 1:** alt 1 e 2 coincidem com hoje (fecho a cada morte;
  21 gerações/3.000 ticks na receita). Alt 3 difere (fecha em W, não
  na morte aos 141). Alt 4: sem gerações.
- **Começa com 2:** alt 1 fecha 141/390/563 (janela de 2 mortes, 3
  nascidos/janela); alt 2 fecha 141/334/453 (2 originais/janela);
  alt 3 fecha em W; hoje nunca fecha.
- **Aumenta a meio (hipotético):** alt 1 com alvo congelado fecha com
  o alvo antigo (janela mais curta face à pop nova) — alvo tem de ser
  congelado por geração, senão o limiar mexe a meio da contagem; alt 2:
  linhagens novas só entram na coorte seguinte (originais fechados);
  alt 3: indiferente; alt 4: indiferente.
- **Diminui a meio (hipotético):** alt 1 com alvo antigo pode ficar
  inalcançável se linhagens forem removidas sem fim de vida registado
  — remoção tem de contar como terminal ou reajustar o alvo com
  registo; alt 2: original removido sem terminal bloqueia o fecho
  para sempre (mesma exigência); alt 3/4 por ticks: imunes.
- **Sobreviventes de coortes anteriores coexistem:** alt 1 sim, por
  desenho (máx. 2 etiquetas vivas medido; indivíduos nascidos na
  janela anterior vivem na seguinte); alt 2 não (fecho exige zero
  vivos da coorte; só mortos-pais retidos coexistem como registos);
  alt 3 não por etiqueta (reetiquetados), sim por idade real; alt 4
  pergunta sem objeto.
- **Nasce enquanto outro morre:** ordem do `step` real é
  `step_all → _observe_finished (mortes enfileiram) → advance/release
  (nascimentos) → _prune_terminated`. Quem morre no tick t só é
  reposto ≥t+5 (mais fila); quem nasce em t não age nem morre em t.
  Nenhuma alternativa muda esta ordem; alt 2 apenas adia o nascimento
  para o lote.

"Geração completa" nesses casos: alt 1 = alvo congelado de fins de
vida atingido, haja os sobreviventes que houver; alt 2 = zero
originais vivos; alt 3 = relógio; alt 4 = nada.

### D. Modos de experimento — o que cada alternativa muda, explicitamente

| Modo | Alt 1 | Alt 2 | Alt 3 | Alt 4 |
|---|---|---|---|---|
| `GENERATIONS` | Passa a terminar: limite × janelas de pop fins de vida (+ dreno G2) | Passa a terminar: limite × coortes fechadas (+ dreno; retidos da última coorte: decidir libertar/descartar) | Passa a terminar em limite×W (+ dreno) | Modo removido/traduzido; corrida definida noutro critério |
| `GLOBAL_STEPS` | Fim igual (tick limite + dreno); etiquetas/completed passam a avançar (hoje só pop 1) — mudança observável em `summary`/arquivo, não no fim | Fim igual; mas população viva encolhe por desenho e lote pode ficar retido no limite — dreno tem de decidir retidos | Fim igual; etiquetas viram a cada W | Sem mudança se for o critério escolhido |
| `UNTIL_COMPLETION` | Fim igual por contador de sucessos; etiquetas avançam por mortes | Idem, com encolhimento | Idem, etiquetas por W | Sem mudança se for o critério |
| Clássico (coordenador, barreira) | Sem mudança — não usa `BirthScheduler` | Sem mudança | Sem mudança | Sem mudança (geração genética intacta) |
| Exemplo 12×12 (`run_a_to_b_population`) | Sem mudança direta — sem scheduler/coorte; "35 gerações" do re-run é do modo temporal, não do exemplo | Idem | Idem | Re-run tem de ser redefinido no novo critério |
| Reposição/sucesso/encerramento | Reposição 1:1 e cadência intactas; sucesso continua congelado sem decisão 1 (§4) | Reposição deixa de ser imediata (retida) em **todos** os modos temporais — é a mudança de comportamento mais larga fora de GENERATIONS | Reposição intacta | Reposição intacta |

Nada disto é silencioso se a implementação registar em
`REGRAS_DO_PROJETO.md`/docs que "geração temporal" mudou de significado
e reescrever os testes listados em §9 — é exatamente por isso que a
escolha é de Alexandre e não uma correção.

### E. Segurança dos contadores — fantasma e reconciliação transacional

**Demonstrado no runner real** (sondas `test_fantasma_*`, pop 1,
`GENERATIONS`): `scheduler.advance`/`release` consome o pedido
(`pop(0)`), incrementa `live_by_generation`/`live_by_lineage`, regista
`born` — tudo **antes** de `_release_current_tick` chamar
`breed_replacement`. Injetada a falha aí: exceção propaga (hoje mata a
corrida — sem rede). Se um chamador futuro a apanhar e continuar sem
reconciliar (skip ingénuo), fica o fantasma: `born=[1, 1.1]`,
`live_by_generation={0:0, 1:1}`, `pending=[]`, nenhum membro `1.1`.
Com `limit=2`, 50 ticks depois continua sem completar — o fantasma
nunca morre, logo a coorte seguinte nunca fecha, **mesmo com pop=1**,
o único caso que hoje funciona. Nuance medida: com `limit=1` a corrida
"completa" com o fantasma dentro, porque `_should_finish` só exige
fila vazia — completar ≠ estado consistente.

**Órfão confirmado, contaminação negada:** em `breed_replacement`
(`breeding.py:224-340`) o DB individual do filho
(`<member_id>.sqlite3`) é criado **antes** de `attach_brain` e de
`transfer_inheritance`. Falha nesse intervalo deixa o ficheiro órfão
(sonda real: falha de dimensão em `attach_brain`, órfão presente).
Herança não contamina: `transfer_inheritance` só lê o pai e escreve
nas estruturas em memória do filho descartado; a herança durável só é
escrita na consolidação da morte. Chat não contamina: cursor é cópia
de inteiro em memória, nada é publicado no nascimento. O órfão é lixo
durável e um risco de retry (mesmo `member_id` pode colidir com o
ficheiro parcial) — nunca reutilizar sem validar/apagar.

**Reconciliação transacional proposta (sem implementar):** o
nascimento tem de ser uma transação com estados explícitos —
`solicitado → reservado (slot) → materializado (membro criado) →
registado (contadores/população)`, ou `→ falhado (reconciliado)`.
Concretamente: (1) `release` não incrementa contadores nem regista
`born` antes de o membro existir — ou regista em estado "pendente de
confirmação" com método `confirm_birth`/`record_birth_failure` no
scheduler; (2) falha reconcilia atomicamente: decrementa
`live_by_generation`/`live_by_lineage`, marca o registo `born` como
falhado (nunca apagar em silêncio nem inventar uma morte em `deaths`),
liberta ou quarentena o DB individual órfão com registo, e decide
retry (novo slot via `_reserve_slot`, cadência respeitada, teto de
tentativas/disjuntor) vs skip (pop viva encolhe com registo) vs fatal
— política da rede de segurança, decisão própria; (3) morte só marca
`eliminated=True` depois de `record_death` confirmar (já é assim —
preservar); (4) fecho de coorte só lê contadores reconciliados;
(5) dreno proíbe retry (re-enfileirar no dreno reintroduz G2);
(6) estado reconciliado entra em `to_dict`/`from_dict` e `summary`
(`failed_births`, quarentenas), senão a retomada ressuscita o fantasma.
Sem isto, **qualquer** alternativa ganha um travamento novo via falha:
alt 2 é a mais sensível (alvo pop com lote pop−1), alt 1 a menos
(conta fins de vida, não vivos), alt 3/4-por-ticks imunes no fecho mas
não na consistência dos registos.

## 4. Sucesso combinado — ortogonal, não é quinta alternativa

Contar sucesso como fim de vida **é ortogonal** às quatro: muda o que
conta como terminal, não a definição de coorte. Combina assim:

- **Alt 1 + sucesso terminal:** coorte fecha com pop fins de vida
  (mortes + sucessos). Sem ele, k vencedores congelados tetam o
  contador em pop−k — medido: taxa de sucesso 0,5 simulada, alt 1 sem
  contar sucesso completa **0** gerações em 3.000 ticks; contando,
  fecha normalmente (sonda `test_sim_sucesso_*`). É a combinação
  natural com a decisão 1 variante A1/5b (conta **e** repõe, vencedor
  como pai — `_parent_by_lineage` já aponta para o vencedor,
  `breed_replacement` não verifica `status`; filho mutado, não clone).
- **Alt 2 + sucesso terminal:** coorte fecha quando todos os originais
  morreram **ou** venceram; sem ele, um vencedor bloqueia o fecho e a
  população encolhe sem nunca repor — o agravante mais visível.
  Medido idem: 0 gerações sem contar, fecha contando.
- **Alt 3 + sucesso:** redundante para o fecho (relógio fecha com
  vencedores congelados, medido); só interessa a metade "vencedor
  deixa descendência".
- **Alt 4 + sucesso:** idem — só descendência; critério por mortes
  totais sem contar sucesso pode nunca atingir o alvo se todos
  vencerem.
- **Sub-variante conta-mas-não-repõe (5a):** liberta o lugar na coorte
  mas encolhe a população a cada vitória e deixa o destino do vencedor
  por definir (fica vivo? arquiva?) — `_prune_terminated` hoje exclui
  sucesso explicitamente. Não recomendada como forma final.
- **Efeito no dreno a não esquecer:** sucesso que repõe enfileira um
  nascimento; em `UNTIL_COMPLETION`, o alvo pode ser atingido com esse
  pendente na fila e `_should_finish` atrasa o fim até ele nascer
  (dreno). Conta-mas-não-repõe não tem esse efeito. Decidir junto com
  a decisão 2.
- **Segredo de B:** filho do vencedor herda o mapa validado do pai
  pelas vias desenhadas (validado por duas fontes, filtro de segredo);
  nenhuma rota/sequência viaja (REGRAS §4). Não é vazamento novo; é a
  herança a funcionar para quem encontrou B. Se Alexandre quiser que
  nem a célula validada viaje do vencedor, é sub-decisão nova.

Com `route_planning` sempre ligado e 540 chegadas a B em 1.050 vidas
no experimento completo anterior, sucesso não é caso-limite: alt 1 ou 2
sem decisão 1 trocam o travamento por mortes pelo travamento por
sucesso.

## 5. Causas confirmadas vs hipóteses não comprovadas

**Confirmadas por execução/código:** inalcançabilidade pop≥2 e causa
raiz; receita e números-base; fechos e composição das alt 1/2/3 na
simulação (aritmética da regra); fecho prematuro do predicado antigo
em cenário roteirizado; sucesso congelado bloqueia alt 1/2 na
simulação e ocupa `live_by_generation` no real (sondas decisões 1-2);
fantasma pop=1 e órfão de DB individual no runner real; herança/chat
não contaminados por nascimento falhado; `population_size` imutável
em produção; predicado corre em todos os modos temporais.

**Hipóteses não comprovadas:** que os ritmos simulados (vidas
U(100,200)) se mantenham no 12×12 real (vidas ~150-210 por piso,
mortalidade por score, sucesso frequente — o ritmo real pode ser mais
rápido e o sucesso muda a composição); que alt 2 atrase a aprendizagem
na proporção do integral indivíduo-ticks (metade) — plausível, não
medido no mundo real; frequência do fecho prematuro híbrido em
produção (possibilidade provada, frequência não — seed 7 não o
dispara); qualquer afirmação sobre seleção/avaliação por coorte (hoje
não existe no temporal — `completed_generations` só alimenta a
duração).

## 6. Dependências

- **Rede de segurança de nascimento:** pré-requisito de consistência
  para qualquer alternativa (§3E). Sem reconciliação, a primeira falha
  de nascimento ou mata a corrida (hoje) ou cria fantasma (rede
  ingénua). A decisão da coorte e a da rede têm de ser tomadas juntas,
  mesmo que implementadas em vagas separadas.
- **Decisão 1 (sucesso/G3):** necessária com alt 1/2 (§4); opcional
  para o fecho com alt 3/4, necessária em qualquer caso para o
  vencedor deixar descendência.
- **Decisão 2 (dreno/G2):** necessária com todas — fechar coortes não
  garante terminar: `_should_finish` exige fila vazia e mortes durante
  o dreno enfileiram nascimentos novos sem teto. Congelar a fila no
  limite custa ≤pop×5 ticks (medido na onda anterior). Alt 2 acrescenta
  a pergunta dos retidos no limite.
- **Prova de que 1 e 2 sozinhas não resolvem:** o predicado
  `:240-251` é byte-idêntico desde a investigação da coorte; decisão 1
  muda o que conta como morte mas mantém reposição na mesma geração —
  o invariante `vivos+pendentes=pop−1` no instante da verificação
  sobrevive; decisão 2 só atua depois de `_duration_reached`, que em
  `GENERATIONS` pop≥2 nunca acontece. Juntas removem os agravantes,
  não o predicado. Falta a decisão nova: o que é "coorte completa".

## 7. Sondas criadas e resultado

`tests/test_coorte_fase2_sonda.py` — 15 testes, propósito e estatuto
(real/simulação/roteirizado) no docstring do módulo:

```
cd ~/workspace/nlg-chat-vivos-worktree && TMPDIR=~/tmp-nlg PYTHONPATH=src python -m pytest tests/test_coorte_fase2_sonda.py -q
...............                                                          [100%]
15 passed in 1.73s
```

(`python` do venv `~/workspace/nlg-musa-venv`; sem ele no PATH o
comando falha com `python: command not found` nesta shell — registado,
não é falha das sondas.) Cobertura: receita-base real pop 30; mortes
simultâneas/toda a pop; reposição atrasada e libertação em salto;
pop 1 vs 2; alt 1 fecho/composição/35 gerações; híbrido seed 7 e
roteirizado; alt 2 fecho/encolhimento/integral; alt 3 janelas;
sucesso ortogonal; pop 1 nas alternativas; fantasma pop 1
limit 2 e limit 1; órfão de DB individual.

## 8. Testes necessários para validar cada alternativa se escolhida

Comuns: reescrever explicitamente (nunca ajustar em silêncio) os testes
que consagram o travamento; serialização/retomada com os campos novos
(`test_serializacao_*`, `test_execucao_continua_*`); nascimento falhado
reconciliado (fantasma impossível) em pop 1 e pop≥2; sucesso terminal
combinado; dreno congelado no limite; segredo de B inalterado (testes
negativos existentes continuam a passar sem enfraquecer).

- **Alt 1:** fecho após pop fins de vida (pop 1/2/30, mortes
  simultâneas, toda a pop, sobreviventes antigos a morrer depois do
  fecho nascem em g+1 e não reabrem g); alvo congelado por geração;
  contador por geração de nascimento (não corrente); etiqueta do
  pedido autoritativa; `GENERATIONS limit=35` termina no runner real
  (não só simulação); etiquetas em `GLOBAL_STEPS`/`UNTIL_COMPLETION`
  conforme decidido.
- **Alt 2:** nenhum nascimento antes do fecho; lote espaçado 5/5;
  mortos-pais retidos e podados após o lote; retidos serializados e
  retomados; `_should_finish` com retidos no limite; população a 0 no
  fecho não quebra `step_all`/chat; cursor de chat do filho = cursor
  do pai na morte (atraso documentado e medido).
- **Alt 3:** fecho em W com/sem mortes/só sucessos; reetiquetagem de
  vivos e pendentes consistente (`live_by_generation` = etiquetas);
  W validado/exposto/serializado; híbrido se escolhido: contador
  reinicia ou não, testado.
- **Alt 4:** `generations` rejeitado/traduzido em `experiments.create`
  e em estados salvos; critério substituto termina (ticks/mortes/
  vitória com teto); `summary` sem geração temporal enganadora;
  testes de coorte removidos explicitamente.
- **Sucesso combinado (qualquer alt):** vencedor conta, repõe, é pai
  (`parent_ids`), é arquivado após sucessor; `successful_count` sem
  dupla contagem; dreno em `UNTIL_COMPLETION` com reposição do
  vencedor; filho mutado vs clone conforme sub-decisão.

## 9. Recomendação técnica fundamentada (recomendar ≠ escolher)

> **Isto é uma recomendação técnica, não a decisão. Alexandre pode
> escolher outra alternativa e a análise acima aplica-se tal como
> está. Nada foi implementado.**

**Recomendo apresentar primeiro a alternativa 1 — fechar por pop fins
de vida acumulados, com o predicado antigo removido — combinada com
sucesso a contar e repor (decisão 1, vencedor como pai), dreno
congelado no limite (decisão 2) e reconciliação transacional do
nascimento falhado (rede de segurança).** E registar explicitamente,
em `REGRAS_DO_PROJETO.md` quando implementado, que "geração temporal"
passa a significar **janela de pop fins de vida**, não coorte.

Porquê, com evidência:

1. **Preserva o que o projeto é.** NeuralLinkGame é uma rede de
   autoaprendizado: vivos a partilhar no chat, herança no nascimento,
   exploração contínua. A alt 1 mantém a população viva ~pop, a
   cadência de 5 ticks, o nascimento ~5 ticks após a morte e a herança
   sem atraso. A alt 2, a única com coortes comparáveis, custa metade
   do trabalho vivo medido (integral 155k vs 303k indivíduo-ticks em
   11.200 ticks; 1.050 vs 2.036 mortes), leva a população a 0 em cada
   fecho, atrasa herança/chat até ~300 ticks e retém mortos-pais — e
   hoje **não há avaliação por coorte no temporal** que aproveite a
   comparabilidade que ela compra. Se um dia houver, a alt 2 pode ser
   revisitada com esse custo conhecido.
2. **Menor mudança, menor risco.** Um bloco numa função + dois campos
   serializados; testes pop 1 intactos; cadência, dreno, poda, chat,
   herança e segredo de B intocados. Alt 2 mexe em retenção, libertação,
   dreno e retomada; alt 3 exige escolher W (segunda decisão) e
   reetiquetar vivos; alt 4 obriga a redefinir o experimento e perde a
   unidade "geração" em que o re-run 12×12 está definido.
3. **Termina no ritmo planeado.** 35 gerações em ~11.252 ticks na
   simulação (ritmo ~320/geração, pop 30) — o re-run 12×12 com flags
   ligadas fica desbloqueado sem redefinir a unidade, desde que
   sucesso conte (senão o travamento muda de causa) e o dreno congele
   (senão fechar não é terminar).
4. **Custos assumidos e nomeados:** gerações sobrepostas (máx. 2
   etiquetas vivas), ~59 nascidos por janela de 30 mortes, comparação
   "geração 5 vs 4" mede janelas de fins de vida, não coortes
   disjuntas. Quem ler resultados futuros tem de saber isto — daí o
   registo nas regras.

Se a prioridade de Alexandre for comparabilidade entre gerações acima
de população viva contínua, a alternativa a escolher é a 2, com os
custos medidos acima. Se for terminar a qualquer custo semântico, a 3
com W explícito. A 4 só se "geração" deixar de ser unidade do
experimento — nesse caso, traduzir 35 gerações por ~11.252 ticks ou
2.036 mortes (régua alt 1), não 1.050.

## 10. Estado do repositório

HEAD `b1639a0e`, branch `fix/chat-vivos-2026-12-10`. Ficheiros novos
desta investigação: este documento e `tests/test_coorte_fase2_sonda.py`
(não commitados — o coordenador commita). Docs de auditoria não
commitados intocados. `REGRAS_DO_PROJETO.md` intocado. Próxima ação:
decisão de Alexandre sobre o significado de "coorte completa"
(§2/§9), junto com decisão 1 (sucesso), decisão 2 (dreno) e rede de
segurança (§6) — sem ela, `GENERATIONS` pop≥2 continua sem terminar e
o re-run 12×12 de 35 gerações continua bloqueado.
