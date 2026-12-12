# DECISÃO — Coorte travada: as 5 opções aprofundadas

**Data:** 2026-12-11
**Repositório:** Kyra2214/NeuralLinkGame
**Branch:** `fix/chat-vivos-2026-12-10`
**HEAD:** `ba314e41` (verificar com `git log -1`; nenhum código, teste ou regra foi alterado por esta investigação)
**Âmbito:** SOMENTE investigação e análise. Nenhuma opção escolhida, nenhuma decisão 1–8 executada, `REGRAS_DO_PROJETO.md` intocado. Nenhum push, merge, PR ou CI.
**Documento-base aprofundado:** `docs/experiments/chat-vivos-fase1/INVESTIGACAO-COORTE-TRAVADA-2026-12-11.md` (ler primeiro — prova de inalcançabilidade §4.1, causa raiz em `BirthScheduler.record_death`, agravante G3 §6, sem rede de segurança §7). Também consultados: `RELATORIO-ONDA2-FINAL-2026-12-11.md` e `AUDITORIA-COMPLETA-2026-12-11.md` (§1 G2/G3/G4/G5, §7 decisões 1–9).
**Regras duras respeitadas na análise:** `REGRAS_DO_PROJETO.md` §8 (arquitetura 2db+x; sem consulta por tick ao banco geral; sem fila; cadência de nascimento fixa a cada 5 ticks), §8.4 (`route_planning` sempre ligado, sem opção; seed 7 fixa), §4 (nada vaza B; B só é partilhado como célula validada por duas fontes, sem rota).

## 0. O problema em uma frase

A coorte temporal nunca completa com população ≥ 2 **por construção**: `record_death` (`evolution/experiment_lifecycle.py:240-251`) só fecha a coorte `g` quando, no instante de uma morte, `live_by_generation[g] == 0` **e** não há pendente de `g` — mas o invariante `vivos(g) + pendentes(g) = pop` faz com que, nesse instante, `vivos + pendentes = pop − 1`, só satisfazível se `pop = 1`. Reprodução: 527 mortes com pop 30 em 3.000 ticks, 0 gerações completas (investigação-base §2.1). Qualquer reparo muda a **semântica** de "coorte completa" — por isso é decisão de desenho de Alexandre, não correção.

**Consequência prática de não decidir:** o modo `GENERATIONS` do `TemporalPopulationRunner` (o que o app usa via `TemporalLiveRun`, `service/live_run.py:556-595`) continua sem terminar com pop ≥ 2, e o re-run do experimento 12×12 com flags ligadas (35 gerações, seed 7) continua bloqueado.

**O que este documento NÃO faz:** não escolhe nenhuma opção. A §8 traz uma nota técnica explicitamente marcada como tal, separada da comparação neutra.

---

## 1. Tabela comparativa pronta para decisão

Legenda: ✅ mantém · ⚠️ muda com custo · ❌ perde/inviabiliza · — não se aplica / sem efeito.
"Geração passa a significar" é a linha mais importante da tabela: é ela que Alexandre está a decidir.

| Dimensão | Opção 1 — mortes acumuladas | Opção 2 — congelar coorte | Opção 3 — janela fixa de tempo | Opção 4 — abandonar GENERATIONS | Opção 5 — sucesso conta como morte |
|---|---|---|---|---|---|
| **"Geração" passa a significar** | Janela de `pop` mortes (vivos de `g` sobrevivem ao fecho) | Conjunto fechado de `pop` originais que vivem e morrem juntos | Fatia de `W` ticks do relógio global | Nada (o conceito deixa de existir no temporal) | Não muda sozinha — só o que conta como "morte" |
| **Resolve o travamento?** | ✅ Sim, após `pop` mortes | ✅ Sim, quando o último original morre/termina | ✅ Sim, por construção (relógio) | ✅ Sim, trocando o critério de fim | ❌ **Não, sozinha** — o predicado continua inalcançável com só mortes |
| **Mudança de código** | Mínima e local: só o predicado em `record_death` (+ contador) | Média: `record_death` + retenção/libertação de pendentes + `_prune_terminated` | Média: novo relógio de fecho em `step()`; predicado de `record_death` vira contabilidade ou some | Maior âmbito: `DurationMode.GENERATIONS`, `completed_generations` e testes de coorte perdem o objeto | Mínima e local: `_observe_finished` |
| **Cadência de 5 ticks** | ✅ Mantida, sem tocar | ⚠️ Mantida como espaçamento, mas os nascimentos passam a vir em **lote** no fecho (30 nascimentos em 150 ticks) | ✅ Mantida | ✅ Mantida | ✅ Mantida (o substituto do vencedor consome um slot) |
| **Herança 2db+x / chat** | ✅ Sem mudança de mecânica; só muda a etiqueta `temporal_generation` do filho | ⚠️ Nascimento **atrasado** até ao fecho → herança e cursor de chat chegam mais tarde; mortos retidos mais tempo como pais | ✅ Sem mudança de mecânica; só muda a etiqueta | ✅ Sem mudança de mecânica | ⚠️ O vencedor passa a poder ser pai (se a decisão 1 o permitir) — é a única opção que muda **quem** herda de quem |
| **Segredo de B** | ✅ Nenhum efeito (portões de segredo intocados) | ✅ Nenhum efeito direto; conhecimento validado chega **mais tarde** ao recém-nascido | ✅ Nenhum efeito | ✅ Nenhum efeito | ✅ Nenhum efeito direto; ver §6.5 (o filho do vencedor herda o mapa validado do pai, como já desenhado) |
| **Seleção / avaliação** | ⚠️ "Geração" deixa de ser comparável como coorte: sobreviventes de `g` vivem em `g+1` | ✅ Gerações limpas e comparáveis (exatamente os `pop` originais cada) | ⚠️ "Geração" vira tempo, não linhagem: indivíduos nascidos no fim da janela quase não vivem nela | ❌ Perde-se a comparabilidade "por geração" entre corridas | — Sozinha não cria avaliação; combinada, muda **quem** é avaliado como progenitor |
| **Testes que mudam de sentido (reescrita explícita)** | 2–3 (`test_g4_cohort_stays_zero…`, `test_g6_pruning…` parcial) | 5–6 (todos os de nascimento imediato + G5 de espaçamento) | 6–7 (todos os que afirmam fecho por morte) | Todos os de coorte/duração GENERATIONS ficam sem objeto | 1 (`test_morte_nao_e_contada_como_sucesso…` muda de sentido) + novos |
| **Tempo por geração, pop 30, seed 7 (sonda §7)** | ~320 ticks; gen 0 fecha no tick 298 | ~320 ticks; gen 0 fecha no tick 315 (+150 ticks de lote de nascimentos) | `W` ticks, à escolha (`W`=200 → 200; `W`=1000 → 1000) | Depende do novo critério (≈11.200 ticks ou ≈1.050 mortes equivalem a 35 gens Op1) | — (não fecha nada sozinha) |
| **Pressupõe decisão 1 (sucesso)?** | Não para fechar por mortes; **sim** para não bloquear com vencedores | Não para fechar por mortes; **sim** para não bloquear com vencedores | Não (o relógio fecha mesmo com vencedores) | Não | **É a decisão 1** na sua forma mais direta |
| **Pressupõe decisão 2 (dreno)?** | Não para fechar; **sim** para o fim da corrida não se arrastar no dreno (G2) | Não para fechar; **sim**, e o congelamento de fila da decisão 2 é natural aqui | Não para fechar; **sim** para o dreno final | Depende do novo critério (se for por ticks, o dreno G2 continua a aplicar-se) | Não |

---

## 2. Opção 1 — Fechar a coorte por mortes acumuladas

**Definição (investigação-base §9):** a coorte `g` completa quando o número de mortes registadas de membros nascidos em `g` chega a `pop`, independentemente de quantos substitutos já nasceram em `g`. A partir daí, as reposições passam a pertencer a `g+1`.

### (a) Mudança exata de código

Ficheiro único: `src/neural_link_game/evolution/experiment_lifecycle.py`, função `BirthScheduler.record_death` (:227-262).

- **Novo estado** no `BirthScheduler` (:120-136): `deaths_by_generation: dict[int, int]` — contador de mortes por geração de nascimento. Tem de entrar em `to_dict` (:264-283) e `from_dict` (:285-295), senão a retomada (`test_execucao_continua_e_pausada_retomada_sao_temporalmente_equivalentes`, `tests/test_experiment_lifecycle.py:159`) diverge.
- **Em `record_death`:** o bloco do predicado (:243-251) é **substituído** — não complementado (ver o achado novo em (g) sobre o perigo de o deixar):
  ```python
  # ANTES (:243-251)
  replacement_generation = generation
  pending_same_generation = any(item.temporal_generation == generation for item in self.pending)
  if self.live_by_generation.get(generation, 0) == 0 and not pending_same_generation:
      replacement_generation = generation + 1
      if generation not in self.completed_generations:
          self.completed_generations.append(generation)
          self.completed_generations.sort()
  # DEPOIS (conceitual)
  self.deaths_by_generation[generation] = self.deaths_by_generation.get(generation, 0) + 1
  replacement_generation = generation
  if self.deaths_by_generation[generation] >= self.population_size:
      replacement_generation = generation + 1
      if generation not in self.completed_generations:
          self.completed_generations.append(generation)
          self.completed_generations.sort()
  ```
  Detalhe de fronteira: a reposição **desta mesma morte** (a morte que fecha a coorte) já pertence a `g+1` — é o que o código acima faz, porque `replacement_generation` é decidido depois do incremento. A alternativa (a reposição da morte de fecho ainda ser `g`) é uma sub-decisão de um tick: muda só a etiqueta do primeiro filho da geração seguinte, não o fecho.
- **Nada muda** em `_reserve_slot` (:151-160), `record_birth` (:184-206), `release` (:208-218), `_duration_reached` (:437-444), `_should_finish` (:445-451), `_observe_finished` (:452-472), `_prune_terminated` (:474-550), `step` (:552-566) e `_release_current_tick` (:371-435). `live_by_generation` continua a ser mantido (passa a ser contabilidade sem papel no fecho) ou pode ser removido — remover é limpeza, não requisito.
- **Sub-decisão embutida:** o contador conta mortes por **geração de nascimento** (`birth_generation`, o argumento que `_observe_finished` já passa, :466-471). Contar por `self.temporal_generation` corrente daria o mesmo enquanto não há fecho, mas diverge depois do primeiro fecho — o contador tem de usar a geração de nascimento do morto, não a corrente.

### (b) Cadência de nascimento de 5 ticks

**Mantida, sem tocar.** `_reserve_slot` não é chamado de forma diferente; cada morte continua a agendar exatamente uma reposição a `tick + birth_interval` (:252), espaçada de 5 em 5. Nascimentos por tick: no máximo 1 a cada 5 ticks, como hoje (REGRAS §8.3 intacta).

### (c) Herança 2db+x e chat

**Nenhuma mudança de mecânica.** O filho continua a nascer por `breeder.breed_replacement` (`evolution/breeding.py:224-340`): cérebro do pai mutado, `transfer_inheritance` pai→filho (`evolution/inheritance.py:296` — mapa validado + habilidades validadas como contexto, nunca placar, rota ou recompensas), cursor de chat herdado do pai (`episode._collective_message_cursor = parent...`, `breeding.py` ~:290). O que muda é só a etiqueta: um filho nascido depois do fecho leva `temporal_generation = g+1` embora o seu pai (genético) tenha morrido em `g` — a genealogia (`generation = pai + 1`, `breeding.py:318`) não é afetada. O filho recebe, no nascimento, exatamente o que receberia hoje: o mapa validado do pai + o cursor de chat do pai (a semântica de recém-nascido — decisão 8, cursor 0 vs. `latest_message_id` — continua por resolver e é ortogonal a esta opção).

### (d) Risco para o segredo de B

**Nenhum.** Nenhum portão de segredo é tocado: `_secret_semantic_cells` (`engine/episode.py:1141`), `B_FOUND` nunca publicado (:1162), semeadura de locais validados só por duas fontes (`_seed_validated_shared_locations`, :1376), e a porta nunca é partilhada como marco validado (D3, REGRAS §10.2). A opção muda **quando** uma etiqueta muda, não **o que** viaja na herança ou no chat. A célula de B, quando validada coletivamente, continua a chegar ao filho pela mesma via desenhada (REGRAS §4) — nem mais cedo nem por outro caminho, porque o instante do nascimento não muda.

### (e) Efeito sobre a seleção

**Ponto prévio importante:** no modo temporal **não há seleção entre coortes** — o `TemporalPopulationRunner` nunca chama `complete_generation`/`breed` (`evolution/coordinator.py:507,788`); a seleção missão-primeiro estável (REGRAS §4) só existe no caminho do coordenador (`run_generation`, `coordinator.py:312`). No temporal, `completed_generations` só alimenta `_duration_reached` (modo GENERATIONS). Portanto esta opção muda, diretamente, **o que conta para a duração da corrida** — e, indiretamente, o que uma futura avaliação por coorte mediria.
Com a Opção 1, "geração" deixa de ser um conjunto de indivíduos e passa a ser **uma janela de `pop` mortes**: os sobreviventes de `g` continuam vivos (e a aprender, descobrir e partilhar) durante `g+1`, `g+2`, … — ver (g): com pop 30, 29 dos 30 membros de `g0` ainda estão vivos quando `g0` "fecha". Duas consequências para avaliação: (i) gerações sucessivas **sobrepõem-se** — não são amostras independentes nem comparáveis como coortes; (ii) um indivíduo longevo pode acumular descobertas que contam para várias "gerações" sem nunca ter morrido. Se Alexandre quiser, no futuro, comparar gerações (ex.: "a geração 5 descobriu mais do que a 4?"), a Opção 1 torna essa comparação pouco significativa. O genoma vencedor passa a poder ser pai a partir da primeira coorte completa — hoje nunca é (G3) — mas só se a decisão 1 também o permitir (ver §6).

### (f) Testes existentes que mudariam de sentido

| Teste | Veredito sob a Opção 1 |
|---|---|
| `test_g4_cohort_stays_zero_for_multi_member_population` (`tests/test_onda2_g4_g5_g6_g7.py:274`) | **Muda de sentido — reescrever.** É o teste que consagra o travamento: afirma `temporal_generation == 0` e `completed_generations == []` após 4 mortes com pop 2. Sob a Opção 1, após a 2.ª morte a gen 0 fecha. Não é ajuste — é a negação do que o teste afirma. |
| `test_g6_pruning_bounds_members_and_archives_history` (`test_onda2_g4_g5_g6_g7.py:296`) | **Parcial — reescrever a asserção** `record["temporal_generation"] == 0` para todos os arquivados: após o fecho, os arquivados de `g1` existem. O resto (poda, arquivo, contagens) mantém-se. |
| `test_g4_replacement_carries_genetic_generation_and_cohort` (`test_onda2_g4_g5_g6_g7.py:231`) | **Mantém-se**: 1 morte com pop 2 não fecha a coorte; o filho continua `temporal_generation == 0`. |
| `test_mortes_simultaneas_sao_fifo_e_nao_somem_quando_populacao_fica_vazia` (`tests/test_experiment_lifecycle.py:23`) | **Mantém-se** (FIFO + espaçamento de 5 não mudam; o teste não afirma nada sobre `completed_generations`). |
| `test_morte_do_primeiro_nao_fecha_coorte_com_nascimentos_iniciais_pendentes` (`test_experiment_lifecycle.py:125`) | **Mantém-se**: 1 morte com pop 5 não chega a 5. |
| `test_geracao_temporal_muda_so_depois_de_esvaziar_coorte`, `test_limite_de_geracoes_conta_coortes_completas_1_2_e_3`, `test_morte_agenda_reposicao_e_preserva_linhagem`, `test_limite_de_geracoes_preserva_nascimento_pendente`, `test_limite_de_geracoes_aguarda_nascimento_pendente_antes_de_encerrar`, `test_morte_nao_e_contada_como_sucesso_no_modo_ate_conclusao` (todos pop 1) | **Mantêm-se**: com pop 1, `pop` mortes = 1 morte — o novo predicado coincide exatamente com o antigo. |
| Testes G5 (`test_onda2_g4_g5_g6_g7.py:96-173`) | **Mantêm-se todos** (cadência intocada). |
| `test_serializacao_preserva_relogio_fila_e_sequencia`, `test_execucao_continua_e_pausada_retomada_sao_temporalmente_equivalentes` | **Mantêm-se se** `deaths_by_generation` for serializado em `to_dict`/`from_dict`; **falham** se o novo campo ficar fora da serialização (requisito de implementação, não de semântica). |

### (g) Sonda quantitativa (/tmp, receita da Onda 2: vida U(100,200), seed 7, `birth_interval=5`)

Sonda limpa (predicado antigo removido; pedido carrega a geração do morto no instante da morte): `/tmp/sonda-coorte-opcoes2.py` (modelo) + verificação do predicado antigo em linha.

| pop | Tick do fecho da gen 0 | Tick do fecho da gen 1 | Tick do fecho da gen 2 | Sobreviventes de `g` vivos no fecho de `g` |
|---|---|---|---|---|
| 2 | 141 | 390 | 563 | gen 0: 1/2 (50%) |
| 5 | 198 | 434 | 703 | gen 0: 4/5 (80%) |
| 30 | 298 | 614 | 938 | gen 0: 29/30 (**97%**); gen 1: 28/30; gen 2: 27/30 |

Leitura: a gen 0 fecha com exatamente `pop` mortes (por definição), mas quase toda a coorte sobrevive ao próprio fecho — com pop 30, o fecho é um evento contabilístico que acontece enquanto 97% da coorte ainda está viva. Ritmo: ~320 ticks por geração com pop 30 → 35 gerações ≈ **11.200 ticks** (ordem de grandeza para o re-run 12×12; as vidas reais no 12×12 são mais curtas, ~150–210 ticks por morte por piso, por isso o número real pode ser menor).

**ACHADO NOVO desta investigação — o predicado antigo sabota a Opção 1 se não for removido.** Na primeira versão da sonda, mantive a chamada a `record_death` (com o predicado antigo ainda lá dentro) e apenas contei mortes por fora. Resultado com pop 30: o predicado antigo fechou a geração 1 **no tick 410, após uma única morte de gen 1** — porque, nesse instante, só um membro de gen 1 tinha nascido e `live_by_generation[1]` chegou a 0 com a sua morte. A partir daí nenhuma reposição foi etiquetada como gen 1, o contador da Opção 1 para gen 1 congelou em 22/30, e as mortes de gen 2 acumularam-se (996) sem nunca fechar nada: **um segundo travamento, silencioso, com `completed_generations` a crescer por via espúria** (`[1]` vindo do predicado antigo, não do contador). Conclusão: a Opção 1 exige a **remoção** do predicado antigo, não a sua convivência com o contador. A sonda limpa (predicado removido) fecha as 3 gerações normalmente (tabela acima).

### (h) Interação com as decisões 1 e 2

- **Decisão 1 (sucesso, G3): não pressuposta para fechar por mortes, mas necessária para não bloquear com vencedores.** O sucesso continua a não chamar `record_death` (`_observe_finished`, :452-472) — um vencedor ocupa o seu lugar de `live_by_generation` para sempre. Sob a Opção 1, se `k` dos `pop` membros vencerem e nunca morrerem, o contador de mortes de `g` fica tetado em `pop − k` e a coorte nunca fecha por essa via. E como `route_planning` está sempre ligado (REGRAS §8.4), o sucesso é mais provável do que sem rota — o agravante G3 pesa mais, não menos. Sem a decisão 1, a Opção 1 resolve o travamento por mortes mas deixa aberto o travamento por sucesso.
- **Decisão 2 (dreno, G2): não pressuposta para fechar, mas necessária para o fim da corrida.** Quando `len(completed_generations) >= limit`, `_should_finish` (:445-451) exige `not scheduler.pending` — mas `_observe_finished` continua a registar mortes durante o dreno e cada morte agenda um novo nascimento (AUDITORIA-COMPLETA §1 G2). A Opção 1 não toca nisto: a corrida pode fechar as 35 coortes e mesmo assim não terminar, se um pendente viver, morrer e gerar outro durante o dreno. A decisão 2 (congelar a fila no instante do limite, ou teto de ticks de dreno) continua a ser preciso para garantir o término.

---

## 3. Opção 2 — Congelar a coorte no início (sem reposição dentro da geração)

**Definição (investigação-base §9):** as reposições de mortes da coorte `g` são enfileiradas para a **próxima** geração (`g+1`), nunca para `g`. A coorte `g` completa quando todos os seus membros originais morreram (ou tiveram sucesso, conforme a decisão 1); só então os pendentes nascem, como geração `g+1`.

### (a) Mudança exata de código

`src/neural_link_game/evolution/experiment_lifecycle.py`, três pontos:

- **`record_death` (:227-262):** a reposição passa a ser sempre `replacement_generation = generation + 1`, e o fecho passa a ser avaliado sobre os **originais**: `live_by_generation[g] == 0` **e** não haver pendentes **de nascimento inicial** de `g` por libertar. O predicado atual falha por outra razão agora: os pendentes de `g` deixam de existir (as reposições são de `g+1`), por isso a condição `live==0` volta a ser alcançável — é exatamente o desenho G4 original, com a reposição desviada para a geração seguinte. Novo estado provável: um contador ou um conjunto de "originais por coorte" (os `pop` membros iniciais de `g` + os nascidos no lote de fecho de `g−1`), porque `live_by_generation` passa a contar só originais.
- **Retenção/libertação dos pendentes:** `release` (:208-218) / `advance` não podem libertar um pendente de `g+1` enquanto `g` não fechou. Duas implementações possíveis, com custos diferentes: (i) os pedidos ficam em `self.pending` com `scheduled_tick` por definir até ao fecho — mas `pending[0]` bloqueia o `release` FIFO de tudo o resto, e `_should_finish` (:445-451) lê `not scheduler.pending` como "fila drenada", o que muda de sentido; (ii) uma lista separada, ex. `held: list[BirthRequest]`, só movida para `pending` no fecho — mais limpa, mas é um novo campo com serialização em `to_dict`/`from_dict` e com semântica na retomada (`__post_init__`, :138-149, reconcilia o relógio de cadência com a fila — teria de reconciliar também a lista retida). Em qualquer variante, o `scheduled_tick` do lote só pode ser reservado **no fecho** (via `_reserve_slot`, :151-160), não na morte — na morte ainda não se sabe quando a coorte vai fechar.
- **`_prune_terminated` (:474-550) e `_observe_finished` (:452-472):** o morto fica retido como pai (`_parent_by_lineage`) até o sucessor nascer — hoje o intervalo é de ~5 ticks; com a Opção 2 alonga-se para a vida restante da coorte (até ~300 ticks com pop 30, ver (g)). `_prune_terminated` não precisa de mudar de lógica, mas a população retida cresce: ver (c). `_observe_finished` não muda para mortes; para o sucesso, ver §6.

### (b) Cadência de nascimento de 5 ticks

**Mantida como espaçamento, mudada como padrão.** `_reserve_slot` continua a garantir ≥ 5 ticks entre nascimentos consecutivos, mas os nascimentos deixam de estar espalhados pelo tempo e passam a vir **em lote no fecho da coorte**: com pop 30, 30 nascimentos espaçados de 5 em 5 = 150 ticks de rampa (do tick do fecho ao fecho+150) em que a população sobe de 0 para 30. A cadência fixa (REGRAS §8.3) continua a ser respeitada — o que muda é a distribuição: antes, 1 nascimento por morte, distribuído; agora, 0 nascimentos durante a coorte e 30 de rajada no fecho. O objetivo declarado da cadência ("não gerar fila na herança", REGRAS §8.3) continua a ser servido pelo espaçamento de 5 — mas a fila passa a existir noutro lugar: a lista de pedidos retidos (ver (a)) cresce até `pop` durante a coorte. Não é uma fila de mensagens (não viola §8.2, que proíbe fila de *chat*), mas é uma fila de nascimentos retidos que hoje não existe.

### (c) Herança 2db+x e chat

**Mecânica igual, timing diferente — e o timing aqui importa.** O filho continua a nascer por `breed_replacement` com `transfer_inheritance` e cursor de chat do pai (como na Opção 1). O que muda:

- **Herança atrasada:** o filho nasce até ~300 ticks depois da morte do pai (pop 30, sonda §7). O conhecimento do pai fica congelado no instante da morte; o chat publicado entre a morte do pai e o nascimento do filho **não** está no cursor herdado (`episode._collective_message_cursor = parent...`) — o filho nasce com um cursor desatualizado de uma coorte inteira. Hoje, com nascimento a ~5 ticks da morte, a perda é negligenciável; com a Opção 2, é estrutural: cada geração nasce sistematicamente atrasada em relação ao chat. A semeadura de locais validados (`_seed_validated_shared_locations`) continua a entregar o validado (2 fontes) ao recém-nascido, mas os aceites de chat não-validados e as descobertas recentes do coletivo chegam mais tarde ou nunca (decisão 8, ainda aberta, é ortogonal mas fica mais pesada).
- **Mortos retidos mais tempo:** `_prune_terminated` só poda o morto quando a linhagem já tem sucessor; com a Opção 2, os 30 mortos de uma coorte ficam em `population.members` até ao fecho — a lista de membros chega a 30 mortos retidos + 0 vivos no fim da coorte, e a 60 membros (30 mortos + 30 recém-nascidos) logo após o lote, antes da poda os arquivar. Isto enfraquece o limite que G6 impôs (`archived_members` como registos leves) e faz o pickle por passo (`TemporalLiveRun._persist_lifecycle`, `live_run.py:610-618`) carregar mais tempo os episódios mortos.
- **O que o filho recebe, e quando:** recebe o mesmo conteúdo que hoje (mapa validado do pai + habilidades validadas como contexto + cursor de chat do pai), mas **uma coorte depois** do que receberia hoje. A herança 2db+x como arquitetura (banco de herança consultado uma vez no nascimento; banco de chat para os vivos; banco individual que vai para a herança na morte — REGRAS §8.1) não muda; muda a latência entre morte e nascimento, que é o momento em que a herança viaja.

### (d) Risco para o segredo de B

**Nenhum efeito direto.** Os portões de segredo (§2(d)) não são tocados. Efeito indireto, no sentido contrário ao de um vazamento: o conhecimento validado — incluindo a célula de B, quando validada por duas fontes — chega ao recém-nascido **mais tarde** (só no fecho da coorte seguinte), porque o nascimento é adiado. Não há caminho novo pelo qual B chegue mais cedo. A porta (D3) continua a só existir por contacto sensorial próprio.

### (e) Efeito sobre a seleção

**É a opção que preserva a intuição de "geração" como unidade de avaliação.** Cada geração tem exatamente os `pop` originais; gerações não se sobrepõem; um indivíduo pertence a uma e uma só geração. Se alguma vez houver avaliação por coorte (hoje não há, ver §2(e)), a Opção 2 é a única em que a comparação "geração 5 vs. geração 4" mede conjuntos disjuntos de indivíduos com vidas completas dentro da sua geração. Custo: a **população efetiva cai** durante a coorte — ver (g): com pop 30, a população fica ≤ 10 vivos durante 86 dos 170 ticks da coorte (metade da geração com um terço ou menos da população). Menos vivos significa menos exploração paralela, menos descobertas por tick e menos chat em circulação no fim de cada coorte — a pressão seletiva por geração fica mais fraca exatamente quando a coorte está a terminar. O genoma vencedor só pode ser pai se a decisão 1 o permitir (ver §6); sem ela, o vencedor nem sequer conta para o fecho.

### (f) Testes existentes que mudariam de sentido

| Teste | Veredito sob a Opção 2 |
|---|---|
| `test_mortes_simultaneas_sao_fifo_e_nao_somem_quando_populacao_fica_vazia` (`test_experiment_lifecycle.py:23`) | **Muda de sentido — reescrever.** Afirma nascimentos nos ticks 10 e 15 após mortes no tick 0. Sob a Opção 2, com pop 2 os dois originais morreram, a coorte fecha no tick 0 e o lote nasce nos ticks 5 e 10 — os ticks mudam e o significado do teste (FIFO imediato) muda. |
| `test_g4_replacement_carries_genetic_generation_and_cohort` (`test_onda2_g4_g5_g6_g7.py:231`) | **Muda de sentido — reescrever.** Afirma que após uma morte o filho nasce com `temporal_generation == 0`. Sob a Opção 2, após uma morte (pop 2) **não nasce ninguém** — o filho só nasce quando o segundo original morrer. O teste não tem objeto até ao fecho. |
| `test_g6_pruning_bounds_members_and_archives_history` (`test_onda2_g4_g5_g6_g7.py:296`) | **Muda de sentido — reescrever.** Afirma que após cada morte a população viva volta a 2. Sob a Opção 2, após a 1.ª morte a população viva é 1 e fica 1 até ao fecho. |
| `test_g5_full_queue_spacing_is_constant` (`test_onda2_g4_g5_g6_g7.py:109`) | **Muda de sentido — reescrever.** Afirma que a reposição de uma morte no tick 0 cai no tick 25 (próximo slot da cadência com a fila cheia). Sob a Opção 2, o slot só é reservado no fecho — o tick 25 deixa de ser o esperado. |
| `test_g5_simultaneous_deaths_are_fifo_and_spaced` (`test_onda2_g4_g5_g6_g7.py:129`) | **Muda de sentido — reescrever.** Afirma nascimentos nos ticks 15/20/25 após 3 mortes no tick 10. Sob a Opção 2, os 3 originais morreram no tick 10, a coorte fecha e o lote nasce nos ticks 15/20/25 — os ticks coincidem neste caso particular, mas o *motivo* muda (lote de fecho, não FIFO de reposições); com mortes espaçadas, divergem. |
| `test_g5_next_birth_tick_is_the_cadence_clock` (`test_onda2_g4_g5_g6_g7.py:156`) | **Reescrever.** Afirma `next_birth_tick == 20` após uma morte no tick 0. Sob a Opção 2, a morte não reserva slot — o relógio só avança no fecho. |
| `test_g4_cohort_stays_zero_for_multi_member_population` (`test_onda2_g4_g5_g6_g7.py:274`) | **Muda de sentido — reescrever.** Afirma coorte 0 após 4 mortes. Sob a Opção 2, após as 2 primeiras mortes (pop 2) a coorte fecha e os filhos nascem como gen 1 — o teste passa a afirmar o contrário do que afirma hoje. |
| `test_morte_do_primeiro_nao_fecha_coorte_com_nascimentos_iniciais_pendentes` (`test_experiment_lifecycle.py:125`) | **Mantém-se**: os nascimentos iniciais continuam a ser libertados a 5/10/15/20 como gen 0, e 1 morte não fecha a coorte de 5. |
| Testes pop 1 (`test_geracao_temporal_muda_so_depois_de_esvaziar_coorte`, `test_limite_de_geracoes_conta_coortes_completas_1_2_e_3`, `test_morte_agenda_reposicao_e_preserva_linhagem`, `test_limite_de_geracoes_preserva_nascimento_pendente`, `test_limite_de_geracoes_aguarda_nascimento_pendente_antes_de_encerrar`, `test_g4_cohort_advances_in_summary_for_single_member_population`) | **Mantêm-se**: com pop 1, a morte do único original fecha a coorte imediatamente e o lote (de 1) nasce no tick seguinte da cadência — comportamento idêntico ao atual. |
| `test_g5_empty_queue_waits_full_interval` (`test_onda2_g4_g5_g6_g7.py:96`) | **Mantém-se** (pop 1, mesmo raciocínio). |
| `test_g6_parent_is_kept_while_replacement_is_pending` (`test_onda2_g4_g5_g6_g7.py:330`) | **Mantém-se em espírito, reescrever em detalhe**: o pai continua retido enquanto a reposição está pendente — mas o intervalo alonga-se de ~5 para até ~300 ticks; as asserções de timing mudam. |

### (g) Sonda quantitativa (/tmp; mesma receita; `/tmp/sonda-coorte-opcoes2.py`)

| pop | Fecho gen 0 | Fecho gen 1 | Fecho gen 2 | Lote por fecho |
|---|---|---|---|---|
| 2 | tick 141 | tick 334 | tick 453 | 2 nascimentos |
| 5 | tick 198 | tick 397 | tick 571 | 5 nascimentos |
| 30 | tick 315 | tick 641 | tick 959 | 30 nascimentos |

População viva durante a gen 0 (pop 30, coorte de 170 ticks após a população estar completa no tick 145): desce de 26 (tick 145) para 22 (175), 16 (205), 8 (235), 5 (265), 3 (295); **≤ 10 vivos durante 86 ticks (metade da coorte)**; < 5 vivos a partir do tick 270; 1 vivo durante 1 tick. Após o fecho no tick 315, o lote de 30 nascimentos ocupa os ticks 320–465 (5 em 5). Ritmo: ~320 ticks por geração + 150 ticks de rampa → 35 gerações ≈ **11.200 ticks de coortes + rampas sobrepostas** (ordem de grandeza; a rampa da última geração não conta se o dreno a truncar — ver decisão 2).

### (h) Interação com as decisões 1 e 2

- **Decisão 1 (sucesso): não pressuposta para fechar por mortes, mas necessária para não bloquear com vencedores.** Se o sucesso não conta como fim de vida do original, um vencedor ocupa o seu lugar para sempre (G3) e a coorte nunca fecha — exatamente o agravante da investigação-base §6, agora com uma consequência mais visível: a população viva encolhe e **nunca** volta a crescer, porque não há reposições até ao fecho. Com `route_planning` sempre ligado, o sucesso é o caso provável, não o excecional.
- **Decisão 2 (dreno): o congelamento de fila da decisão 2 é natural aqui.** A Opção 2 já introduz uma lista de pedidos retidos; congelar a fila no instante do limite (`_should_finish`) é o mesmo mecanismo, aplicado no fim da corrida. Mas há uma interação nova: se o limite de gerações for atingido **a meio de uma coorte**, há `pop` pedidos retidos (ou menos) que nunca nascerão — a decisão 2 tem de dizer se o dreno os liberta (e nesse caso a última "geração" nasce sem ter fechado) ou os descarta (e nesse caso os mortos da última coorte ficam sem descendência). Sem a decisão 2, o dreno G2 continua sem teto como hoje.

---

## 4. Opção 3 — Fechar a coorte por janela fixa de tempo

**Definição (investigação-base §9):** cada geração dura um número fixo de ticks `W` (ou até um teto de mortes, o que ocorrer primeiro — variante híbrida, ver (a)); ao fim da janela, os vivos são avaliados como estão, os mortos já foram repostos normalmente, e a próxima geração começa com a população corrente reetiquetada.

### (a) Mudança exata de código

`src/neural_link_game/evolution/experiment_lifecycle.py`, dois pontos, e um parâmetro novo:

- **Novo parâmetro:** `generation_window_ticks: int` (nome a decidir) — provavelmente em `BirthScheduler` ou em `ExperimentDuration` (modo GENERATIONS). É um **parâmetro livre novo**, sem valor no código atual: alguém tem de escolher `W` (ver (g) — o comportamento muda radicalmente com `W`). Teria de ser exposto em `experiments.create` como `birth_interval` já é (`core_service.py`, via `TemporalLiveRun`, `live_run.py:556-595`), validado (≥ 1) e serializado em `to_dict`/`from_dict`.
- **Novo fecho em `TemporalPopulationRunner.step` (:552-566)** (ou num `_close_generation_if_due` chamado por `step`): quando `scheduler.global_tick` cruza um múltiplo de `W`, a geração corrente é acrescentada a `completed_generations` e `scheduler.temporal_generation += 1`. Os membros vivos **não** renascem — só a sua etiqueta muda: `member.temporal_generation` e `_generation_by_member` têm de ser atualizados para os vivos (hoje a etiqueta só é atribuída no nascimento, em `_release_current_tick`, :371-435), e `population.temporal_generation` (`population.py:28,67`) acompanha.
- **`record_death` (:227-262):** o predicado de fecho (:243-251) **deixa de ser o guarda da conclusão** — é removido ou reduzido a contabilidade (`live_by_generation` passa a diagnóstico). As reposições continuam a ser enfileiradas em `g` (a geração corrente no instante da morte).
- **Variante híbrida (tempo OU mortes):** o fecho dispara no que ocorrer primeiro — `global_tick` cruzar `W` **ou** o contador de mortes da Opção 1 chegar a `pop`. É a Opção 3 + Opção 1 combinadas; o código é a união dos dois diffs. A variante precisa de decidir o que acontece ao contador de mortes quando a janela fecha primeiro (reinicia? mantém-se?).
- **`_duration_reached` (:437-444) não muda** (continua a contar `len(completed_generations)`); `_should_finish` (:445-451) não muda.

### (b) Cadência de nascimento de 5 ticks

**Mantida, sem tocar.** Nascimentos continuam 1:1 por morte, espaçados de 5. A janela só reetiqueta; não agenda nem atrasa nascimentos.

### (c) Herança 2db+x e chat

**Nenhuma mudança de mecânica nem de timing.** O filho nasce ~5 ticks após a morte do pai, com `transfer_inheritance` e cursor do pai, como hoje. O que muda é só a etiqueta: um indivíduo pode nascer em `g`, viver 10 ticks, e acordar em `g+1` porque a janela virou — sem ter morrido nem renascido. Consequência para a herança: a **proveniência geracional** dos registos herdados fica ambígua — um filho herda do pai o mapa validado (correto), mas a etiqueta `temporal_generation` do filho passa a dizer menos sobre a sua linhagem: dois irmãos de pais diferentes, nascidos no mesmo tick, podem ter etiquetas diferentes se a janela virou entre os nascimentos, e um indivíduo muda de geração a meio da vida. O banco individual (REGRAS §8.1) continua a ir para a herança na morte, independentemente da etiqueta — a arquitetura 2db+x não é afetada.

### (d) Risco para o segredo de B

**Nenhum.** Nenhum portão de segredo é tocado; nenhum fluxo de conhecimento muda — só etiquetas. A célula de B continua a chegar pelas vias desenhadas, no mesmo instante.

### (e) Efeito sobre a seleção

**É a opção que mais se afasta do desenho G4 documentado** (cabeçalho de `experiment_lifecycle.py:1-16`: "enquanto houver um membro dessa coorte vivo, seus substitutos permanecem nela") **e da intuição do experimento 12×12** (onde "geração" é linhagem, não relógio). "Geração" passa a significar "fatia de tempo": indivíduos nascidos no fim da janela têm pouca vida antes da avaliação/re-etiquetagem, e indivíduos nascidos no início têm uma vida inteira. Qualquer comparação entre gerações mede janelas de tempo com composições diferentes, não coortes. Como hoje não há avaliação por coorte no temporal (§2(e)), o efeito imediato é só na duração da corrida — mas se a Opção 3 for escolhida, fica registado que "35 gerações" no 12×12 passa a significar "35 × `W` ticks", e qualquer leitura futura dos resultados tem de saber disso.

### (f) Testes existentes que mudariam de sentido

| Teste | Veredito sob a Opção 3 |
|---|---|
| `test_geracao_temporal_muda_so_depois_de_esvaziar_coorte` (`test_experiment_lifecycle.py:34`) | **Muda de sentido — reescrever.** Afirma que a reposição nasce como gen 1 após a morte (pop 1). Sob a Opção 3, a reposição nasce como gen 0 e só vira gen 1 quando a janela virar. |
| `test_limite_de_geracoes_conta_coortes_completas_1_2_e_3` (`test_experiment_lifecycle.py:76`) | **Muda de sentido — reescrever.** Afirma fecho por morte. Sob a Opção 3, mortes não fecham nada. |
| `test_limite_de_geracoes_preserva_nascimento_pendente` (`test_experiment_lifecycle.py:139`) | **Muda de sentido — reescrever.** Afirma `completed_generations == [0]` após uma morte (pop 1). Sob a Opção 3, é `[]` até à janela. |
| `test_limite_de_geracoes_aguarda_nascimento_pendente_antes_de_encerrar` (`test_experiment_lifecycle.py:206`) | **Muda de sentido — reescrever.** O runner GENERATIONS com limite 1 nunca completa por morte; só completa quando a janela vira. |
| `test_morte_nao_e_contada_como_sucesso_no_modo_ate_conclusao` (`test_experiment_lifecycle.py:178`) | **Muda de sentido — reescrever.** Afirma `completed_generations == [0]` após uma morte. Sob a Opção 3, é `[]`. |
| `test_g4_cohort_advances_in_summary_for_single_member_population` (`test_onda2_g4_g5_g6_g7.py:256`) | **Muda de sentido — reescrever.** Afirma gen 1 após uma morte. Sob a Opção 3, gen 1 só após `W` ticks. |
| `test_g4_cohort_stays_zero_for_multi_member_population` (`test_onda2_g4_g5_g6_g7.py:274`) | **Mantém-se por acidente, não por desenho**: o teste corre poucos ticks; se `W` for maior do que a duração do teste, a coorte continua 0 — mas pela razão errada (janela ainda não virou). Se `W` for pequeno, falha. |
| `test_g4_replacement_carries_genetic_generation_and_cohort` (`test_onda2_g4_g5_g6_g7.py:231`) | **Mantém-se** (o filho continua `temporal_generation == 0` após uma morte — até à janela). |
| `test_mortes_simultaneas_sao_fifo…`, `test_morte_do_primeiro_nao_fecha_coorte…`, testes G5, `test_g6_pruning…` | **Mantêm-se** (nascimentos e poda não mudam; a asserção `temporal_generation == 0` nos arquivados mantém-se até à primeira janela). |
| `test_duracao_tem_tres_modos_exclusivos` (`test_experiment_lifecycle.py:48`) | **Mantém-se**, mas passa a ser insuficiente: o modo GENERATIONS ganha um parâmetro (`W`) sem o qual não funciona — o teste teria de o cobrir. |

### (g) Sonda quantitativa (/tmp; mesma receita; `/tmp/sonda-coorte-opcoes.py`, função `run_op3`)

Pop 30, 3 gerações, por valor de `W` (mortes e vivos no instante do fecho; as mortes contam todas as mortes até esse tick, incluindo reposições):

| `W` | Gen 0 fecha no tick | Mortes até aí | Vivos no fecho | Gen 1 fecha | Gen 2 fecha |
|---|---|---|---|---|---|
| 200 | 200 | 14 | 27 | 400 (51 mortes) | 600 (88 mortes) |
| 500 | 500 | 66 | 28 | 1000 (158 mortes) | 1500 (250 mortes) |
| 1000 | 1000 | 158 | 24 | 2000 (345 mortes) | 3000 (527 mortes) |

Leitura: com `W`=200, a gen 0 fecha com apenas 14 mortes de 30 — menos de metade da coorte morreu; a "geração" é sobretudo uma reetiquetagem de sobreviventes. Com `W`=1000, fecha com 158 mortes (mais de 5× `pop`) — vários ciclos de reposição cabem numa só "geração". **Não há `W` neutro**: `W` pequeno → gerações são fatias arbitrárias com pouca morte; `W` grande → gerações contêm várias linhagens completas. E `W` tem de ser escolhido em relação à vida esperada (~100–200 ticks na sonda; ~150–210 ticks de vida efetiva no 12×12 por piso, AUDITORIA-COMPLETA §D4): se `W` for menor do que a vida típica, a maioria dos membros muda de geração sem nunca ter morrido. Para 35 gerações: `W`=200 → 7.000 ticks; `W`=500 → 17.500; `W`=1000 → 35.000. O valor de `W` é, por si só, uma decisão — esta opção não fica decidida sem ele.

### (h) Interação com as decisões 1 e 2

- **Decisão 1 (sucesso): não pressuposta.** O relógio fecha a coorte mesmo que todos os membros vençam — é a única opção que resolve o travamento por sucesso sem precisar da decisão 1. (O vencedor continua sem descendência até a decisão 1 dizer o contrário — mas já não bloqueia o fecho.)
- **Decisão 2 (dreno): não pressuposta para fechar, mas necessária para o fim.** Idêntico à Opção 1: quando o limite é atingido, `_should_finish` exige a fila drenada e o dreno continua sem teto (G2). A Opção 3 não o resolve.

---

## 5. Opção 4 — Abandonar o modo GENERATIONS temporal

**Definição (investigação-base §9):** o modo GENERATIONS do `TemporalPopulationRunner` deixa de ser o critério de fim de corrida; a duração passa a ser por ticks totais, por número total de mortes, ou por vitória (como o exemplo 12×12: `while winner is None` + teto de passos).

### (a) Mudança exata de código

É a opção de **maior âmbito**, e é sobretudo uma remoção:

- **`DurationMode.GENERATIONS` (`experiment_lifecycle.py:31`)** perde o papel de guarda: ou é removido do enum, ou fica como variante morta. Se for removido, `ExperimentDuration.from_dict` (:63-82) deixa de o aceitar — e `experiments.create` (`core_service.py:585-616`, via `TemporalLiveRun`, `live_run.py:556-595`) tem de rejeitar ou traduzir `{"mode": "generations"}`.
- **`_duration_reached` (:437-444):** o ramo GENERATIONS (`len(self.scheduler.completed_generations) >= limit`) some; os ramos `GLOBAL_STEPS` (já existe) e `UNTIL_COMPLETION` (já existe) passam a ser os únicos. Se o novo critério for **número total de mortes**, é um ramo novo: `len(self.scheduler.deaths) >= limit` — o campo `deaths` já existe no scheduler (:136, registado em `record_death`, :242), por isso o contador já está lá; só falta o ramo.
- **`record_death` (:227-262):** o predicado de fecho (:243-251) some (ou fica como contabilidade sem leitor). `completed_generations` deixa de crescer — e `to_dict`/`from_dict` passam a carregar um campo morto (ou ele é removido, com migração de estados salvos que o contenham).
- **`BirthScheduler.temporal_generation`, `live_by_generation`, `record_birth` (:184-206)** deixam de ter leitores no runner; `population.temporal_generation` (`population.py:28,67`) e o `summary()` correspondente ficam sem significado no temporal. O caminho do coordenador (geração genética, `coordinator.py:312,507,788`) **não** é afetado — as "gerações" genéticas continuam a existir; só a coorte temporal é abandonada.
- **Nota:** dois dos três modos de duração **já existem** — `GLOBAL_STEPS` e `UNTIL_COMPLETION`. A Opção 4, na sua forma mínima, é "deixar de usar GENERATIONS" e não escrever código novo, exceto a remoção/tradução. O trabalho é de redefinição, não de implementação.

### (b) Cadência de nascimento de 5 ticks

**Mantida, sem tocar.** Nascimentos continuam 1:1 por morte, espaçados de 5, seja qual for o critério de fim. A cadência é independente da duração.

### (c) Herança 2db+x e chat

**Nenhuma mudança de mecânica nem de timing.** O filho nasce ~5 ticks após a morte do pai, com `transfer_inheritance` e cursor do pai. O que muda é só que a etiqueta `temporal_generation` deixa de existir (ou de significar alguma coisa): o filho recebe o mesmo conteúdo, mas sem etiqueta de coorte — a proveniência geracional nos registos (`archived_members`, `history` de nascimento em `breeding.py:330`) perde a componente temporal e fica só com a geração genética (`generation = pai + 1`). A arquitetura 2db+x não é afetada.

### (d) Risco para o segredo de B

**Nenhum.** Nenhum portão de segredo é tocado; nenhum fluxo de conhecimento muda.

### (e) Efeito sobre a seleção

**Perde-se a comparabilidade "por geração" entre corridas.** Hoje, "35 gerações" é a unidade em que o experimento 12×12 foi definido (plano de correções, 35 gerações, seed 7). Sem gerações temporais, não há unidade comum entre uma corrida com pop 30 e outra com pop 5: 10.000 ticks com pop 30 contêm ~5× mais mortes (e mais aprendizagem) do que 10.000 ticks com pop 5. O critério substituto tem de ser escolhido com isto em mente:
- **Por ticks totais (`GLOBAL_STEPS`, já existe):** simples, mas a quantidade de aprendizagem por corrida varia com `pop` e com a mortalidade.
- **Por número total de mortes (ramo novo):** é o mais próximo da Opção 1 sem gerações — 1.050 mortes equivalem, em ordem de grandeza, a 35 gerações Opção 1 com pop 30 (35 × 30) — mas sem a noção de coorte.
- **Por vitória (`UNTIL_COMPLETION`, já existe):** é o critério do exemplo 12×12 (`while winner is None`), mas uma corrida pode nunca terminar se ninguém vencer — e o teto de passos volta a ser preciso.
Em qualquer caso, **o experimento 12×12 com flags ligadas precisa de ser redefinido**: "35 gerações" tem de ser traduzido para o novo critério, e essa tradução é ela própria uma decisão (ver §8).

### (f) Testes existentes que mudariam de sentido

| Teste | Veredito sob a Opção 4 |
|---|---|
| Todos os que afirmam fecho de coorte por morte: `test_geracao_temporal_muda_so_depois_de_esvaziar_coorte`, `test_limite_de_geracoes_conta_coortes_completas_1_2_e_3`, `test_limite_de_geracoes_preserva_nascimento_pendente`, `test_limite_de_geracoes_aguarda_nascimento_pendente_antes_de_encerrar`, `test_morte_nao_e_contada_como_sucesso_no_modo_ate_conclusao`, `test_g4_cohort_advances_in_summary_for_single_member_population`, `test_g4_cohort_stays_zero_for_multi_member_population` | **Ficam sem objeto — remover ou reescrever como testes do novo critério.** Não é ajuste: o conceito que afirmam deixa de existir. |
| `test_duracao_tem_tres_modos_exclusivos` (`test_experiment_lifecycle.py:48`) | **Muda de sentido — reescrever.** Afirma três modos mutuamente exclusivos; sob a Opção 4 são dois (ou três com o novo critério de mortes). |
| `test_mortes_simultaneas_sao_fifo…`, `test_morte_do_primeiro_nao_fecha_coorte…`, testes G5, `test_g4_replacement_carries_genetic_generation_and_cohort` (parcial: a asserção `temporal_generation == 0` fica sem significado), `test_g6_pruning…` (parcial: `temporal_generation == 0` nos arquivados), `test_serializacao…`, `test_execucao_continua…` | **Mantêm-se** na parte de nascimento/poda/serialização; as asserções sobre `temporal_generation`/`completed_generations` têm de ser removidas ou redefinidas. |
| Testes do app que criam experiências com `duration: {"mode": "generations"}` (ex.: `test_g5_birth_interval_configurable_via_experiments_create` usa `global_steps`; verificar por grep os que usam `generations`) | **Falham ou têm de ser traduzidos** se o modo deixar de ser aceite. |

### (g) Sonda quantitativa

Não há sonda de fecho para a Opção 4 — não há nada para fechar. A quantificação relevante é a **equivalência** com as 35 gerações do re-run planeado, usando as sondas das Opções 1–3 como régua (pop 30, seed 7, vida U(100,200)):

| Critério substituto | Valor equivalente a 35 gerações (Opção 1) | Observação |
|---|---|---|
| Ticks totais | ≈ **11.200 ticks** (35 × ~320) | Ordem de grandeza; vidas reais no 12×12 são mais curtas, por isso o valor real pode ser menor. |
| Mortes totais | ≈ **1.050 mortes** (35 × 30) | Independente do ritmo; conta aprendizagem por morte, não por tempo. |
| Vitórias | 1 vitória (ou `completion_target`) | Pode nunca acontecer; precisa de teto. |

Estes números são equivalências de ordem de grandeza, não promessas: o re-run real tem vidas de ~150–210 ticks e mortalidade por piso, não U(100,200).

### (h) Interação com as decisões 1 e 2

- **Decisão 1 (sucesso): não pressuposta.** Se o critério for ticks ou mortes, o sucesso não bloqueia o fim da corrida. Se o critério for vitória (`UNTIL_COMPLETION`), o sucesso **é** o critério — e a questão "o vencedor deixa descendência?" (segunda metade da decisão 1) continua aberta, mas já não bloqueia nada.
- **Decisão 2 (dreno): depende do novo critério.** Se for por ticks (`GLOBAL_STEPS`), o dreno G2 continua a aplicar-se tal como hoje: ao atingir o limite, `_should_finish` exige a fila drenada e o dreno continua sem teto. Se for por mortes totais, o dreno tem o mesmo problema (mortes durante o dreno geram nascimentos). A Opção 4 não resolve G2 sozinha — só muda o que dispara o dreno.

---

## 6. Opção 5 — Contar o sucesso como morte para efeitos de coorte

**Definição (investigação-base §9):** `status == "success"` passa a chamar `record_death` (ou equivalente) para efeitos de contagem da coorte, sem agendar reposição imediata — ou seja, resolve só o bloqueio por sucesso (§6 da investigação-base).

### (a) Mudança exata de código

`src/neural_link_game/evolution/experiment_lifecycle.py`, função `_observe_finished` (:452-472) — e só ela, na forma mínima:

```python
# ANTES (:452-472, resumido)
if member.status == "success" and member.member_id not in self._counted_successes:
    self._counted_successes.add(member.member_id)
    self.successful_count += 1
if member.status in {"dead", "failure", "timeout"} and not member.eliminated:
    ...
    self.scheduler.record_death(lineage, member.member_id,
        tick=self.scheduler.global_tick,
        birth_generation=self._generation_by_member.get(member.member_id))
    member.eliminated = True
# DEPOIS — variante 5a (conta, não repõe): o sucesso decrementa
# live_by_generation e conta para o fecho, mas NÃO enfileira reposição
# e NÃO marca eliminated (o vencedor continua vivo). Isto exige que
# record_death ganhe um parâmetro (ex.: enqueue: bool = True) ou que
# o decremento/contagem seja extraído para um método próprio, porque
# record_death hoje faz sempre as duas coisas (conta + enfileira).
# Variante 5b (conta E repõe, com o vencedor como pai): o sucesso chama
# record_death normalmente e _parent_by_lineage passa a apontar para o
# vencedor — o filho nasce do vencedor. É a decisão 1 na íntegra.
```

Duas sub-variantes, que são decisões diferentes:
- **5a — conta, não repõe:** o vencedor liberta o seu lugar na coorte mas não deixa descendente imediato; a população viva **encolhe** a cada sucesso (o mesmo efeito do modo (a) da auditoria G3). O vencedor continua vivo e a jogar? Ou é retirado? A investigação-base não define — e `_prune_terminated` (:474-550) **exclui `success` explicitamente** ("o sucesso no temporal não agenda reposição (G3, segurado aguardando a decisão 1)"), por isso a variante 5a precisa também de decidir o destino do vencedor (fica vivo? é arquivado?).
- **5b — conta e repõe, vencedor como pai:** o sucesso é tratado exatamente como uma morte para `record_death` (a reposição nasce do vencedor, com `transfer_inheritance` do vencedor). É a decisão 1 completa: o genoma vencedor reproduz-se.

### (b) Cadência de nascimento de 5 ticks

**Mantida.** Na variante 5a, o sucesso não consome slot de cadência (não há nascimento); na variante 5b, a reposição do vencedor consome um slot como qualquer outra (`_reserve_slot`, :151-160).

### (c) Herança 2db+x e chat

- **5a:** nenhuma mudança — o vencedor não deixa descendente, por isso nada viaja. O chat do vencedor continua a circular enquanto ele viver (ele não é eliminado).
- **5b:** é a única opção que muda **quem** herda de quem. O filho do vencedor recebe, por `transfer_inheritance`, o mapa validado do vencedor — incluindo, se validada coletivamente, a célula de B (ver (d)) — e o cursor de chat do vencedor. O cérebro do filho é o do vencedor mutado (`breed_replacement`). Isto é o que G3 chama "o genoma vencedor nunca é pai" — a variante 5b resolve-o. A arquitetura 2db+x não muda: a herança continua a viajar uma vez, no nascimento, do pai (agora vencedor) para o filho.

### (d) Risco para o segredo de B

**Nenhum efeito direto em 5a. Em 5b, um ponto a registar, não um vazamento:** o filho do vencedor herda o mapa validado do pai — e o pai, por definição, encontrou B. Mas a célula de B só entra no mapa do filho pelas vias já desenhadas: ou como conhecimento coletivo validado por duas fontes (`_seed_validated_shared_locations`, REGRAS §4 — "quando a descoberta de B é validada por duas fontes individuais distintas, a célula de B passa a ser conhecimento espacial da POPULAÇÃO"), ou como visita própria do pai filtrada pelos portões de segredo (`_secret_semantic_cells`, `build_inherited_map_records` com filtro de segredo, AUDITORIA-COMPLETA H-G2/D7). A Opção 5b não cria um caminho novo para B chegar ao filho — cria um filho de um pai que conhece B, o que é o desenho normal da herança. O que **não** pode viajar (e não viaja): rota até B, sequência de movimentos, direção ou vetor (REGRAS §4). Se Alexandre quiser que o filho do vencedor **não** herde a célula de B mesmo validada, isso é uma sub-decisão nova, fora da Opção 5.

### (e) Efeito sobre a seleção

Sozinha, **nenhum**: a Opção 5 não cria avaliação nem muda o que conta como geração. Combinada com a Opção 1 ou 2, muda **quem** é contado como progenitor: o vencedor passa a contar para o fecho da coorte e (variante 5b) a reproduzir-se. No temporal continua a não haver seleção entre coortes (§2(e)) — o efeito é sobre a linhagem, não sobre um ranking.

### (f) Testes existentes que mudariam de sentido

| Teste | Veredito sob a Opção 5 |
|---|---|
| `test_morte_nao_e_contada_como_sucesso_no_modo_ate_conclusao` (`test_experiment_lifecycle.py:178`) | **Muda de sentido — reescrever.** O nome diz tudo: afirma que morte não conta como sucesso no modo `UNTIL_COMPLETION`. Sob a Opção 5, o sucesso passa a contar como morte para a coorte — o teste tem de distinguir "conta para o fecho da coorte" de "conta para `successful_count`" (que continua separado). |
| `test_g4_cohort_stays_zero_for_multi_member_population` (`test_onda2_g4_g5_g6_g7.py:274`) | **Mantém-se** (só há mortes no teste, nenhum sucesso) — mas deixa de ser o teste do travamento: o travamento por mortes continua lá. |
| Todos os outros testes de coorte | **Mantêm-se** (nenhum sucesso neles). Faltam testes novos: sucesso com pop 1 fecha a coorte (5a/5b); sucesso com pop ≥ 2 conta para o fecho combinado; vencedor como pai (5b) — `child.parent_ids == (vencedor,)` e `transfer_inheritance` do vencedor. |

### (g) Sonda quantitativa

Não há sonda de fecho para a Opção 5 sozinha — **por definição, ela não fecha nada sem mortes**. A quantificação é uma prova negativa, já feita na investigação-base §4.1 e confirmada nas sondas desta investigação: com pop 30 e só mortes, 527 mortes em 3.000 ticks deram 0 gerações completas (sonda BASE, `/tmp/sonda-coorte-opcoes.py`); a Opção 5 não toca nesse caminho. O que a Opção 5 muda é quantificável noutra dimensão: no experimento 12×12 completo (35×30, seed 7, main `a9cd7cc3`), houve **540 chegadas a B** em 1.050 indivíduos (investigação-base, MEMORY.md) — ou seja, o sucesso não é raro; é o caso comum. Sem a Opção 5 (ou a decisão 1), qualquer opção de fecho que dependa de mortes fica bloqueada numa fração substancial das coortes em que há vencedores — e como `route_planning` está sempre ligado, essa fração tende a crescer com a aprendizagem.

### (h) Interação com as decisões 1 e 2

- **Decisão 1 (sucesso): a Opção 5 É a decisão 1, na sua forma mais direta.** Não a pressupõe — **é** ela. A decisão 1, como formulada na AUDITORIA-COMPLETA §7 ("o sucesso encerra a vida como a morte para fins de reposição/coorte? O genoma vencedor pode ser pai?"), tem duas metades, e a Opção 5 tem duas variantes que correspondem a elas: 5a responde à primeira metade (encerra para a coorte) e 5b responde às duas (encerra e reproduz). Escolher a Opção 5 sem dizer 5a ou 5b deixa a decisão 1 por metade.
- **Decisão 2 (dreno): não pressuposta.** A Opção 5 não toca no dreno; combinada com a Opção 1 ou 2, herda a necessidade da decisão 2 tal como descrita em §2(h)/§3(h).
- **Combinações:** a investigação-base já o dizia e as sondas confirmam — **a Opção 5 só faz sentido combinada com a Opção 1 ou 2**. Opção 5 + Opção 1: a coorte fecha com `pop` eventos terminais (mortes + sucessos). Opção 5 + Opção 2: a coorte fecha quando todos os originais morreram **ou** venceram. Opção 5 + Opção 3: redundante para o fecho (o relógio já fecha), útil só para a descendência do vencedor (5b). Opção 5 + Opção 4: só faz sentido na variante 5b (descendência do vencedor), porque o fecho deixa de existir.

---

## 7. Método das sondas e números de base

Sondas em `/tmp/sonda-coorte-opcoes.py` e `/tmp/sonda-coorte-opcoes2.py` (efémeras, não commitadas; o repositório não foi tocado). Método: `BirthScheduler` real importado do worktree (`sys.path` para `~/workspace/nlg-chat-vivos-worktree/src`), vidas U(100,200), seed 7, `birth_interval=5` — a receita da investigação-base §2.1. As sondas das Opções 1–3 modelam o predicado novo por fora do scheduler (o código não foi alterado); a sonda da Opção 1 limpa remove o predicado antigo do modelo, depois de a primeira versão ter demonstrado que o deixar ligado produz um segundo travamento (§2(g)).

Números de base (reprodução da investigação-base, confirmados nesta investigação):

| pop | Mortes em 3.000 ticks | Gerações completas (hoje) |
|---|---|---|
| 2 | 41 | 0 |
| 5 | 96 | 0 |
| 30 | 527 | 0 |

Experimento 12×12 completo (referência, MEMORY.md): 540 chegadas a B em 1.050 indivíduos; 698 chaves apanhadas; 625 portas abertas. O sucesso é frequente — o agravante G3 não é um caso-limite.

---

## 8. A pergunta de decisão para Alexandre

**O que ele precisa de escolher:** uma só coisa, mas com três partes inseparáveis:

1. **O que é "coorte completa"?** — uma das quatro semânticas (ou uma combinação explícita):
   - **(1)** `pop` mortes de membros nascidos na coorte (a coorte sobrevive ao próprio fecho — 97% vivos com pop 30);
   - **(2)** todos os `pop` originais mortos (ou vencidos) — gerações limpas, mas a população encolhe durante a coorte e os nascimentos vêm em lote;
   - **(3)** `W` ticks de relógio — e, neste caso, **o valor de `W`** (200? 500? 1000? — ver §4(g): o comportamento muda radicalmente com `W`);
   - **(4)** abandonar o conceito — e, neste caso, **o critério substituto** (ticks totais? mortes totais? vitória?) **e a tradução de "35 gerações"** para esse critério (≈11.200 ticks ou ≈1.050 mortes, em ordem de grandeza).
2. **O que acontece ao sucesso?** (decisão 1 / Opção 5, variantes 5a ou 5b) — o sucesso conta para o fecho? O vencedor deixa descendência? Sem isto, as opções 1 e 2 continuam bloqueadas sempre que há vencedores — e houve 540 chegadas a B no último experimento completo.
3. **O que acontece no dreno final?** (decisão 2) — congelar a fila no instante do limite, ou teto de ticks de dreno? Sem isto, a corrida pode fechar as 35 coortes e mesmo assim não terminar.

**O que acontece se não escolher:** nada muda — e é isso o problema. O modo GENERATIONS com pop ≥ 2 continua sem terminar (a coorte fica em 0 para sempre, por construção, não por azar), o re-run 12×12 de 35 gerações com flags ligadas continua bloqueado, e o genoma vencedor continua sem nunca ser pai no modo temporal. Não há paliativo: as decisões 1 e 2, como estão formuladas, **não** resolvem o predicado (§9 da investigação-base) — é preciso esta decisão nova sobre o que "coorte completa" significa.

---

## 9. Nota técnica — marcada explicitamente como recomendação, separada da comparação neutra

> **Isto é uma recomendação técnica do investigador, não parte da comparação neutra acima. Alexandre não precisa de a seguir; a tabela da §1 e as §§2–6 são neutras e bastam para decidir.**

Se fosse preciso escolher pelo menor custo de implementação, menor número de testes a reescrever e menor mudança no comportamento observável do sistema, a combinação seria **Opção 1 (com o predicado antigo removido) + Opção 5b (sucesso conta e repõe, vencedor como pai) + decisão 2 (congelar a fila no limite)**. Razões técnicas, não de preferência: (i) a Opção 1 é o único diff de uma função com testes pop-1 intactos; (ii) a 5b resolve o G3 na mesma passada e é a única variante que dá descendência ao vencedor, que é o ponto do projeto (o genoma que encontra B deve reproduzir-se); (iii) sem a decisão 2, qualquer das opções pode fechar as coortes e mesmo assim não terminar. O maior risco técnico desta combinação é o da §2(e): "geração" passa a ser uma janela de mortes com 97% de sobreviventes, por isso qualquer leitura futura de "geração 5 vs. geração 4" tem de saber disso — e a Opção 2 seria a escolha se a comparabilidade entre gerações for mais importante do que o custo de implementação. Esta nota não altera nada na comparação neutra; se Alexandre preferir outra combinação, a análise das §§2–6 aplica-se tal como está.

---

## 10. Estado do repositório e ficheiros verificados

- Nenhuma alteração funcional, nenhum teste alterado, `REGRAS_DO_PROJETO.md` intocado. HEAD `ba314e41` (confirmar com `git log -1`).
- Ficheiros lidos para os diffs conceituais: `src/neural_link_game/evolution/experiment_lifecycle.py` (na íntegra — `BirthScheduler` :120-295, `TemporalPopulationRunner` :297-607), `src/neural_link_game/evolution/breeding.py:224-340` (`breed_replacement`, cursor de chat, `transfer_inheritance`), `src/neural_link_game/evolution/inheritance.py:296` (`transfer_inheritance`), `src/neural_link_game/service/live_run.py:60-78` (`wire_chat`) e `:556-660` (`TemporalLiveRun`), `src/neural_link_game/engine/episode.py:1141,1162,1376` (portões de segredo), `tests/test_experiment_lifecycle.py` (na íntegra) e `tests/test_onda2_g4_g5_g6_g7.py:96-360` (G4/G5/G6/G7).
- Linhas citadas no código atual: `record_death` :227-262 (predicado :240-251); `_reserve_slot` :151-160; `record_birth` :184-206; `release` :208-218; `initial` :166-182; `__post_init__` :138-149; `_duration_reached` :437-444; `_should_finish` :445-451; `_observe_finished` :452-472; `_prune_terminated` :474-550; `step` :552-566; `_release_current_tick` :371-435; `to_dict`/`from_dict` :264-295.
- Sondas: `/tmp/sonda-coorte-opcoes.py` (BASE + Opção 3; primeira versão da Opção 1 com o defeito documentado em §2(g)) e `/tmp/sonda-coorte-opcoes2.py` (Opções 1 e 2 corrigidas; inclui a demonstração do predicado antigo a fechar a gen 1 no tick 410). Efémeras; remover ou manter em `/tmp` é indiferente — os números estão todos neste documento.
- Próxima ação: aguardar a decisão de Alexandre (§8). Nenhuma implementação deve começar antes dela; quando começar, os testes listados nas §§2(f)–6(f) têm de ser reescritos explicitamente, não ajustados em silêncio.
