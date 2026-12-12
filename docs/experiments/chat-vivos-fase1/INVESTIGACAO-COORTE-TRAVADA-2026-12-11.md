# INVESTIGAÇÃO — Coorte nunca avança com população ≥ 2 (modo GENERATIONS)

**Data:** 2026-12-11
**Repositório:** Kyra2214/NeuralLinkGame
**Branch:** `fix/chat-vivos-2026-12-10`
**HEAD inicial:** `1d3596c9` — **HEAD final:** ver `git log -1` (só este documento foi acrescentado; nenhum código, teste ou regra foi alterado)
**Âmbito:** SOMENTE investigação. Nenhuma correção implementada, nenhuma opção escolhida, nenhuma das decisões 1–8 executada, `REGRAS_DO_PROJETO.md` intocado. Nenhum push, merge, PR ou CI.
**Método:** três investigadores independentes, somente leitura (sondas em `/tmp`, removidas ou efémeras): (1) reprodução em dois níveis; (2) ciclo de vida e cadência de nascimento; (3) condições de término de geração.

## 1. Veredito em uma frase

**Confirmado, e mais forte do que o diagnóstico da Onda 2:** com população ≥ 2 a coorte temporal nunca completa — não é improvável, é **impossível por construção**. O processo não trava nem crasha: mortes e nascimentos continuam sem parar, mas `temporal_generation` fica em 0 para sempre e o modo GENERATIONS nunca termina. População 1 avança normalmente.

## 2. Reprodução (evidências)

### 2.1 Nível A — `BirthScheduler` puro (receita da Onda 2; seed 7, vida U(100,200), 3.000 ticks, `birth_interval=5`)

| pop | nascimentos | mortes | vivos no fim | pendentes | `temporal_generation` | gerações completadas |
|-----|-------------|--------|--------------|-----------|----------------------|----------------------|
| 1 | 22 | 21 | 1 | 0 | 21 | **[0..20] (21)** |
| 2 | 43 | 41 | 2 | 0 | 0 | **[]** |
| 3 | 62 | 59 | 3 | 0 | 0 | **[]** |
| 5 | 101 | 96 | 5 | 0 | 0 | **[]** |
| 30 | 552 | 527 | 25 | 5 | 0 | **[]** |

Mesmo com 527 mortes (pop 30), nenhuma geração completa. 10 seeds × 10.000 ticks, pop 2 e 5: **0 gerações completas em todas as 20 corridas**. Invariante `vivos + pendentes = pop` mantido em todos os ticks (assert na sonda).

### 2.2 Nível B — `TemporalPopulationRunner` real, modo GENERATIONS

Fiação de produção (como `tests/test_onda2_g4_g5_g6_g7.py::_wired_temporal`): mapa `create_single_goal_400_phase`, seed 7, `spatial_chat_decision=True`, `wire_chat`, `IndividualLifePolicy(max_steps=550, minimum_score=-30)`, `duration=GENERATIONS, limit=2`, `BirthScheduler.initial(pop)`, `PopulationBreeder()`.

| pop | ticks | parede | nasc. | mortes | vivos | pend. | `temporal_gen` | completadas | terminou? |
|-----|-------|--------|-------|--------|-------|-------|----------------|-------------|-----------|
| 1 | 444 | 33,7 s | 3 | 2 | 1 | 0 | 2 | **[0, 1]** | **Sim** (mortes nos ticks 249 e 439) |
| 2 | 1.500 (cap) | 160,3 s | 10 | 8 | 2 | 0 | 0 | **[]** | **Não** |
| 3 | 1.200 (cap) | 162,6 s | 28 | 25 | 3 | 0 | 0 | **[]** | **Não** |

Pop 2 em 1.500 ticks (≈3,4× os 444 ticks que bastaram a pop 1 para 2 gerações): 8 mortes, 10 nascimentos, população viva sempre 2, `completed_generations` vazio do início ao fim. Membros morrem, substitutos nascem e são podados/arquivados normalmente (`archived=8` em pop 2, `25` em pop 3) — o bloqueio é lógico, não é deadlock, erro ou exceção.

**Limite da reprodução:** o Nível B usou o mapa 400×400 da fiação de teste (não o 12×12) e a vida real observada foi ~190–475 ticks; o Nível A cobre a receita exata da Onda 2 e o Nível B cobre o runner real. Ambos concordam.

## 3. Há três "gerações" — o achado é só sobre uma

| Caminho | Onde vive | Condição de término | Alcançável? |
|---|---|---|---|
| **A. Coordenador (genética)** — `EvolutionCoordinator.run_generation` / `run_generations` | `evolution/coordinator.py:312-338`, `:788-811` → `engine/population_runner.py:179-261` | `run_batch` corre `while self.population.active_members` (`:209`); termina quando **todos** os membros têm `status != "running"` (`population.py:110-111`). Cada episódio termina sempre: `life_policy` (piso −30 / `max_steps`, `evolution/lifecycle.py:32-54`) ou `world.tick >= config.max_steps_per_episode` (`engine/episode.py:2511-2513`, padrão 10.000). | **Sim, para qualquer pop** (só falha por orçamento → `TimeoutError`, `coordinator.py:328-333`). Não há nascimentos a meio da geração. |
| **B. Temporal (coorte)** — `TemporalPopulationRunner` + `DurationMode.GENERATIONS` | `evolution/experiment_lifecycle.py` — é o que o app usa (`service/live_run.py:556-595` `TemporalLiveRun`; `service/core_service.py:602-629`) e o que o diagnóstico da Onda 2 cita | Ver §4. | **Não, para pop ≥ 2. Sim, para pop = 1 (se o membro morrer).** |
| **C. Experimento 12×12** — `examples/run_a_to_b_population.py` | `main()`: `while winner is None`, `max_population_steps` padrão 5.000; morte → substituição in-place (`active[index] = replacement`) | Não tem término de geração; "geração" ali é só linhagem. Termina por vitória ou pelo teto de 5.000 passos. | N/A — não é o modo GENERATIONS. |

## 4. Causa raiz exata — `BirthScheduler.record_death`, `evolution/experiment_lifecycle.py:240-258`

A lista `completed_generations` só cresce num sítio. `_duration_reached` (`:437-444`) no modo GENERATIONS só termina quando `len(completed_generations) >= limit`, e `_should_finish` (`:445-451`) ainda exige a fila drenada (`not scheduler.pending`).

```python
# experiment_lifecycle.py:240-251
self.live_by_generation[generation] = max(0, self.live_by_generation.get(generation, 0) - 1)
replacement_generation = generation
pending_same_generation = any(item.temporal_generation == generation for item in self.pending)
if self.live_by_generation.get(generation, 0) == 0 and not pending_same_generation:
    replacement_generation = generation + 1
    ... completed_generations.append(generation)
```

A coorte `g` só completa quando, **no instante de uma morte**, `vivos(g) == 0` **e** `pendentes(g) == 0`. A conclusão **só é avaliada dentro de `record_death`**; `release()` (`:208-218`) e `record_birth` (`:184-206`) nunca a reavaliam. A reposição é sempre enfileirada (`:252-261`), e o nascimento volta a incrementar `live_by_generation[g]` — a reposição "ressuscita" o contador.

### 4.1 Prova de inalcançabilidade (pop ≥ 2)

**Invariante:** em cada instante, `vivos(g) + pendentes(g) = pop` (geração corrente). Cada morte move 1 unidade vivo→pendente; cada nascimento move 1 pendente→vivo. No instante da verificação, a morte corrente já decrementou `vivos` mas a reposição ainda não foi enfileirada, por isso `vivos + pendentes = pop − 1`. A condição exige `vivos + pendentes = 0`, logo **só é satisfazível se `pop = 1`**.

Os dois disjuntos cobrem-se mutuamente:
- **Mortes escalonadas:** `pending` vazio ⇒ `live == N`; a morte deixa `live == N−1 ≥ 1` ⇒ falha `live == 0`.
- **Mortes simultâneas/aglomeradas:** a última morte encontra `pending_same_generation == True` (as N−1 reposições acabadas de enfileirar) ⇒ falha a segunda condição.

O espaçamento entre mortes é irrelevante — a prova não depende de ticks, só do conteúdo da fila. A cadência de 5 ticks **alarga** a janela do segundo bloqueio (o pendente vive ≥ 5 ticks), mas o travamento existiria mesmo com intervalo 0 para mortes simultâneas. O único escape teórico seria o piso `max(0, …)` da linha 240, que no caminho do runner nunca dispara, porque `_observe_finished` só regista a morte de um membro nascido e ainda não eliminado, exatamente uma vez.

### 4.2 Casos-limite verificados (pop = 2, controlado)

- **Morte simultânea (ambos no tick 100):** não completa — a 1.ª morte já enfileira a reposição em gen 0; a 2.ª vê `pending_same_generation == True`. Consagrado por teste existente (`tests/test_experiment_lifecycle.py: test_mortes_simultaneas_sao_fifo…`).
- **Mortes espaçadas 6 ticks (> `birth_interval` = 5) e 200 ticks:** não completa em nenhum dos dois.
- **Nascimentos iniciais pendentes:** enquanto houver um pendente da gen 0, nenhuma morte fecha a coorte (teste existente `test_morte_do_primeiro_nao_fecha_coorte_com_nascimentos_iniciais_pendentes`).
- **Geração à espera de membro já substituído:** não existe espera por membro específico — `_should_finish` só espera a fila drenar. O morto permanece em `population.members` até o sucessor nascer (`_prune_terminated` só poda quando a linhagem já tem sucessor), mas isso não bloqueia nada.
- **Relógio de cadência adiantado:** `_reserve_slot` pode agendar reposições para além de morte+5 ticks em rajadas de mortes — irrelevante para o predicado, que não olha para ticks.

### 4.3 Classificação

**Condição de término inalcançável por desenho** (caminho B, pop ≥ 2). Não é bug de implementação pontual: o predicado implementa fielmente o desenho G4 documentado no cabeçalho de `experiment_lifecycle.py:1-16` ("enquanto houver um membro dessa coorte vivo, seus substitutos permanecem nela") e é coberto por testes para pop = 1; a impossibilidade para pop ≥ 2 é uma consequência emergente do invariante, nunca examinada. Não é contrato inconsistente — código, docstring e testes concordam entre si; o que falta é a consequência. **Não há bug simples e inequívoco** — qualquer reparo muda a semântica da coorte (o predicado de conclusão), o que é decisão de desenho, não correção.

## 5. O que NÃO é a causa (verificado e descartado)

- **Cadência de nascimento G5 — implementada e respeitada.** `experiment_lifecycle.py:151-160` (`_reserve_slot`: `scheduled = max(earliest, next_birth_tick)`; `next_birth_tick = scheduled + birth_interval`); `record_death` (`:227-262`) agenda sempre `tick + birth_interval` (`:252`), nunca o tick da morte; nascimentos iniciais escalonados 0, 5, 10, … (`:166-182`); `__post_init__` (`:138-149`) repara o relógio na retomada. `live_run.py:561,590`: `birth_interval=5` por omissão. Teste-guarda existente: `tests/test_experiment_lifecycle.py:138-144` (pop=1, morte no tick 0 → reposição na geração 1 no tick 5). O commit da correção G5 (`fdf2b2a6`) é ancestral do HEAD.
- **Reposição 1:1 — sem perdas silenciosas.** Cada `record_death` faz exatamente um `pending.append` e cada `record_birth` consome exatamente um. Nenhuma morte fica sem reposição e nenhuma reposição nasce sem uma morte (fora os N nascimentos iniciais). O que falha não é a reposição — é o **fecho da coorte**.
- **Fila de herança — não existe como estrutura.** A herança viaja por dois caminhos síncronos, sem enfileiramento: (a) no temporal, `transfer_inheritance` dentro de `breed_replacement` (`evolution/breeding.py:224-~340`); (b) no exemplo, `consolidate_and_release` (`memory/population_memory.py:1175`, síncrono, idempotente por `consolidation_id`) na morte + `load_inheritance` no nascimento. A "fila" que a cadência evita aglomerar é `BirthScheduler.pending` (fila de nascimentos).
- **Ciclo do exemplo `run_a_to_b_population.py` — sem travamento.** Sem `BirthScheduler`, sem cadência de 5 ticks, sem fecho de coorte: morte detectada em `:~830-880` → `consolidate_and_release` (`:889`) → `_make_life` (`:895`) → `active[index] = replacement` (`:944`), no mesmo tick/rodada. A geração genética do filho é `parent_generation + 1` (`:887`, `:930`).

## 6. Agravante separado: o sucesso também nunca fecha a coorte (G3, decisão 1)

`_observe_finished` (`experiment_lifecycle.py:452-480`) só chama `record_death` para `status in {"dead","failure","timeout"}` (uma vez por membro, guardado por `eliminated=True`). **Sucesso (`status == "success"`) só incrementa `successful_count`; NÃO chama `record_death`, NÃO é eliminado** — o vencedor ocupa o seu lugar de `live_by_generation` para sempre e nunca é podado (`_prune_terminated` exclui `success` explicitamente). Consequência: mesmo com pop = 1, se o único membro vencer em vez de morrer, a coorte também nunca completa por essa via. Verificado: pop = 1 com linhagem imortal → 0 gerações em 3.000 ticks; pop = 2 com uma linhagem imortal → 0 gerações. Isto é o caso do sucesso, não o da morte, e está documentado no comentário de `_prune_terminated` ("o sucesso no temporal não agenda reposição (G3, segurado aguardando a decisão 1)").

## 7. Sem rede de segurança no nascimento — confirmado no HEAD atual

- `TemporalPopulationRunner.step` (`:552-566`) e `_release_current_tick` (`:371-435`): **nenhum `try/except`**. Nascimento duplicado e pai desconhecido levantam `ValueError` alto (G7, `:~385-410`: "Erro alto, nunca perda silenciosa") e propagam.
- `TemporalLiveRun.advance` (`live_run.py:626-644`): **nenhum `try` à volta de `lifecycle.step()`** (linha 633); o único `try/finally` é em `_persist_lifecycle` (`:610-618`, só para o pickle).
- `breed_replacement` (`breeding.py:224-~340`): sem `try/except`; validações são `raise ValueError`.
- `_make_life` (`run_a_to_b_population.py:255-~470`): **nenhum `try/except`** no corpo. No `main`, o único `except` do laço é `KeyboardInterrupt` (`:1059`); qualquer exceção em `consolidate_and_release` (`:889`) ou `_make_life` (`:895`) mata o processo sem fallback.
- `BirthScheduler.record_birth` (`:184-206`): levanta `LookupError` sem nascimento elegível; `record_death` levanta `ValueError` para linhagem desconhecida. Nenhum chamador os captura.

## 8. Cadeia de chamadas do ciclo temporal (morte → nascimento → geração)

`TemporalLiveRun.advance` (`live_run.py:626-644`) → `TemporalPopulationRunner.step` (`experiment_lifecycle.py:552-566`):
1. `runner.step_all()` — avança os episódios vivos.
2. `_observe_finished` (`:452-472`): para cada membro com `status in {"dead","failure","timeout"}` e ainda não `eliminated`, regista o status terminal, chama `scheduler.record_death(linhagem, member_id, tick=global_tick, birth_generation=...)`, depois `member.eliminated = True`.
3. `scheduler.advance(1)` liberta nascimentos vencidos (`release`, `:208-216` → `record_birth`, `:184-206`) e `step` repassa-os a `_release_current_tick` (`:371-435`), que cria o substituto via `breeder.breed_replacement` (novo episódio, cérebro do pai mutado, `transfer_inheritance` pai→filho, cursor de chat herdado do pai) e faz `runner.add_member(member)`.
4. `_prune_terminated` (`:474-550`, G6): o morto só sai de `population.members` quando a linhagem já tem sucessor; enquanto a reposição está pendente, o morto fica retido como pai. Vira registo leve em `population.archived_members`.
5. `_should_finish` (`:445-450`): só encerra quando a duração foi atingida **e** `not scheduler.pending` (dreno da fila, G2).

## 9. Opções de desenho para resolver — nenhuma escolhida

Todas as opções mudam a semântica de "coorte completa" e, por isso, são decisão de Alexandre. A reparação exige uma decisão **nova** sobre o que significa "coorte completa", fora da lista 1–8 como está escrita: o predicado em si (G4) não é nenhuma das decisões 1–8; a decisão 1 (G3, sucesso) só mudaria o que conta como morte, e a decisão 2 (G2, dreno final) só o comportamento ao atingir o limite — o invariante `vivos + pendentes = pop` sobreviveria a ambas. O diagnóstico da Onda 2 diz que o achado "depende das decisões 1 e 2", mas a análise mostra que, como estão formuladas, nenhuma das duas repara o predicado.

### Opção 1 — Fechar a coorte por mortes acumuladas (contar mortes, não vivos)
**Definição:** a coorte `g` completa quando o número de mortes registadas de membros nascidos em `g` chega a `pop` (o tamanho da coorte), independentemente de quantos substitutos já nasceram em `g`. A partir daí, as reposições passam a pertencer a `g+1`.
- **Consequências arquiteturais:** muda só o predicado em `record_death` (contador de mortes por geração em vez de `live==0 AND sem pendente`); o resto do scheduler (cadência, FIFO, dreno) fica intacto. É a mudança mais local.
- **Impacto no nascimento/herança/aprendizagem:** nenhum na mecânica de nascimento (1:1 mantido, cadência de 5 ticks mantida); muda só a etiqueta de geração do substituto. A herança continua 1× no nascimento via `breed_replacement`; o chat continua por cursor. O genoma vencedor passa a poder ser pai (G3) a partir da primeira coorte completa — hoje nunca é.
- **Compatibilidade:** 2db+x — compatível, o predicado lê só contadores do scheduler, nenhuma BD é consultada para decidir o término. Route planning sempre ligado — compatível; a rota só afeta quando ocorrem mortes/sucessos dentro da vida, não o predicado.
- **Comportamento esperado em produção:** com pop N, a geração avança após N mortes (ex.: pop 30 → 30 mortes fecham a gen 0). O modo GENERATIONS passa a terminar. Efeito colateral a ponderar: os substitutos nascidos antes do fecho pertencem a `g` mas sobrevivem a ela — a "coorte" deixa de ser um conjunto de indivíduos que vivem e morrem juntos e passa a ser uma janela de N mortes.
- **Testes a atualizar:** os testes que consagram o comportamento atual para pop ≥ 2 (`test_mortes_simultaneas_sao_fifo…`, `test_morte_do_primeiro_nao_fecha_coorte_com_nascimentos_iniciais_pendentes`) mudariam de sentido e precisariam de reescrita explícita, não de ajuste silencioso.

### Opção 2 — Congelar a coorte no início (sem reposição dentro da geração)
**Definição:** as reposições de mortes da coorte `g` são enfileiradas para a **próxima** geração (`g+1`), nunca para `g`. A coorte `g` completa quando todos os seus membros originais morreram (ou tiveram sucesso, conforme a decisão 1); só então os pendentes nascem, como geração `g+1`.
- **Consequências arquiteturais:** muda `record_death` (reposição sempre na geração seguinte) e o sentido de `live_by_generation` (passa a contar só os originais); `record_birth`/`release` passam a libertar pendentes só após o fecho. É uma mudança de semântica maior que a Opção 1, mas preserva a intuição "coorte = conjunto que vive e morre junto".
- **Impacto no nascimento/herança/aprendizagem:** a população viva **encolhe** durante a geração (mortes sem reposição imediata) — com pop 30 e mortes espaçadas, a coorte pode ficar com 1 vivo durante centenas de ticks; a cadência de 5 ticks passa a aplicar-se ao lote de nascimentos do fecho, não a cada morte. A herança continua 1× no nascimento, mas o pai (`_parent_by_lineage`) fica retido mais tempo como morto-à-espera (o `_prune_terminated` já retém o morto até o sucessor nascer — o intervalo alonga-se). A aprendizagem coletiva durante a vida fica mais pobre no fim da coorte (menos vivos para partilhar).
- **Compatibilidade:** 2db+x — compatível (mesma separação: predicado só lê contadores). Route planning — compatível; sem interação com o predicado.
- **Comportamento esperado em produção:** gerações bem delimitadas e comparáveis (cada geração tem exatamente os N originais); o modo GENERATIONS termina. Custo: pressão seletiva por geração fica mais fraca no fim de cada coorte (população efetiva cai) e o tempo de relógio por geração cresce (espera pelo último original morrer).

### Opção 3 — Fechar a coorte por tempo (janela temporal fixa por geração)
**Definição:** cada geração dura um número fixo de ticks (ou até um teto de mortes, o que ocorrer primeiro); ao fim da janela, os vivos são avaliados como estão, os mortos já foram repostos normalmente, e a próxima geração começa com a população corrente reetiquetada.
- **Consequências arquiteturais:** o término deixa de depender de mortes; `_duration_reached` passa a olhar para o relógio (ou relógio + contador de mortes). O predicado de `record_death` deixa de ser o guarda da conclusão — pode ser removido ou reduzido a contabilidade.
- **Impacto no nascimento/herança/aprendizagem:** nascimento e herança não mudam (1:1, cadência de 5 ticks, herança 1×); muda só o que conta como "geração" para seleção/avaliação. A aprendizagem por geração fica com horizontes desiguais (indivíduos nascidos no fim da janela têm pouca vida antes da avaliação).
- **Compatibilidade:** 2db+x — compatível. Route planning — compatível.
- **Comportamento esperado em produção:** o modo GENERATIONS termina sempre, por construção, mesmo que ninguém morra. Custo: "geração" deixa de significar "coorte que morreu" e passa a significar "janela de tempo" — é a opção que mais se afasta do desenho G4 documentado e da intuição do experimento 12×12 (onde a geração é linhagem, não relógio).

### Opção 4 — Abandonar o modo GENERATIONS temporal (usar outro critério de duração)
**Definição:** o modo GENERATIONS do `TemporalPopulationRunner` deixa de ser o critério de fim de corrida; a duração passa a ser por ticks totais, por número total de mortes, ou por vitória (como o exemplo 12×12: `while winner is None` + teto de passos).
- **Consequências arquiteturais:** maior âmbito — `DurationMode.GENERATIONS`, `_duration_reached` e `completed_generations` perdem o papel de guarda; os testes de conclusão de coorte (pop = 1) deixam de ter objeto. É uma desistência do conceito de coorte temporal, não um reparo dele.
- **Impacto no nascimento/herança/aprendizagem:** nascimento/herança/aprendizagem não mudam; muda só quando a corrida para e o que se mede. Perde-se a comparabilidade "por geração" entre corridas com pops diferentes.
- **Compatibilidade:** 2db+x e route planning — compatíveis e independentes.
- **Comportamento esperado em produção:** a corrida termina por um critério alcançável (tempo ou mortes totais). Custo: o experimento 12×12 com flags ligadas (35 gerações, seed 7) — que pressupunha gerações temporais — precisaria de ser redefinido em termos do novo critério.

### Opção 5 — Contar o sucesso como morte para efeitos de coorte (só o agravante G3)
**Definição:** `status == "success"` passa a chamar `record_death` (ou equivalente) para efeitos de contagem da coorte, sem agendar reposição imediata — ou seja, resolve só o bloqueio por sucesso (§6).
- **Consequências arquiteturais:** mínima e local (`_observe_finished`), mas **não resolve o achado principal**: com pop ≥ 2 e só mortes, o predicado continua inalcançável (§4.1). Só faz sentido combinada com a Opção 1 ou 2.
- **Impacto:** o vencedor deixa de ocupar para sempre o seu lugar de `live_by_generation`; é a decisão 1 (G3) na sua forma mais direta. Sem ela, qualquer opção de fecho continua bloqueada por um vencedor — e route planning sempre ligado torna o sucesso mais provável (melhor navegação → mais chegadas a B).
- **Compatibilidade:** 2db+x e route planning — compatíveis.
- **Comportamento esperado em produção:** a coorte pode fechar mesmo com vencedores; o que acontece ao vencedor (fica como pai? é arquivado?) é a decisão 1 propriamente dita e fica por definir aqui.

## 10. Anomalia observada, fora do âmbito (só registada)

Na reprodução Nível B, pop 3: a linhagem `"3"` ciclou 20 vezes em ~260 ticks com mortes exatamente a cada 14 ticks (19, 33, 47, 61, …, 243, 250, 257) antes de estabilizar em vidas longas; as linhagens `"1"`/`"2"` viveram ~250 ticks desde o início. Causa não investigada (não era o objeto da tarefa). O achado principal (coorte em 0) não depende dela.

## 11. Estado do repositório e encerramento

- HEAD inicial e final: `1d3596c9` (só este documento foi acrescentado; confirmar com `git log -1`).
- Nenhuma alteração funcional, nenhum teste alterado, `REGRAS_DO_PROJETO.md` intocado.
- Os ficheiros de auditoria não commitados (`AUDITORIA-COMPLETA-2026-12-11.md`, `AUDITORIA-GRUPOS-B-C-2026-12-11.md`) ficam como estavam.
- Nenhuma das 8 decisões pendentes foi executada; nenhuma opção das §9 foi escolhida.
- **Próxima ação: aguardar a decisão de Alexandre** — qual a semântica de "coorte completa" (Opções 1–4, e a Opção 5 combinada para o sucesso/G3). Sem essa decisão, o modo GENERATIONS com pop ≥ 2 continua sem terminar, e a re-execução do experimento 12×12 com flags ligadas (35 gerações) continua bloqueada por este achado.
