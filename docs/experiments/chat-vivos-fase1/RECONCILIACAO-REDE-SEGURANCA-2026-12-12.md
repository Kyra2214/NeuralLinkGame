# RECONCILIAÇÃO — Rede de segurança no nascimento (variantes V0–V4)

**Data:** 2026-12-12 · **Branch:** `fix/chat-vivos-2026-12-10` · **HEAD verificado:** `b1639a0e`
**Âmbito:** somente investigação + este documento + sondas de caracterização
(`tests/test_rede_seguranca_sonda.py`). Nenhum código funcional, teste existente
ou `REGRAS_DO_PROJETO.md` foi alterado; nenhum commit/push/merge/PR. **Nenhuma
variante V0–V4 é escolhida aqui** — a decisão é de Alexandre. A §8 traz uma
recomendação técnica fundamentada, explicitamente separada da escolha.

**Entradas:** `PROPOSTA-REDE-SEGURANCA-NASCIMENTO-2026-12-11.md` (V0–V4, políticas
P1–P6, classes F1–F8 — reutilizadas aqui sem as redefinir),
`INVESTIGACAO-COORTE-TRAVADA-2026-12-11.md`,
`DECISAO-COORTE-OPCOES-APROFUNDADAS-2026-12-11.md` (opções de coorte 1–5),
`DECISOES-1-2-G3-G2-2026-12-12.md` (decisão 1 = sucesso/G3, decisão 2 = dreno/G2),
`AUDITORIA-COMPLETA-2026-12-11.md` (G2/G3/G5/G7), `REGRAS_DO_PROJETO.md`
(§4 segredo de B, §6 persistência durável, §7 isolamento, §8 2db+x/cadência 5
ticks/seed 7, §10.1 expansão legada, §10.2 D3). Tudo foi reverificado no código
do HEAD `b1639a0e`; divergências face à proposta de 11/12 estão na §6.2.

## 0. Veredito em uma frase

Confirmado no código real e por sonda: **não há nenhum `try/except` em volta de
nenhum sítio de nascimento/reposição nem do ciclo principal** (temporal, exemplo
12×12 ou clássico) — qualquer exceção mata a corrida/processo; e o fantasma é
real: `release()` consome o pedido e incrementa os contadores **antes** de
`breed_replacement` correr, pelo que um "skip" sem reconciliação trava a coorte
até para pop=1, em silêncio (sonda §6.1). Logo, a pergunta da decisão não é só
"onde pôr o `try`" — é "onde pôr o `try` **+** como reconciliar contadores
**+** que disjuntor impede que uma falha sistemática vire esvaziamento silencioso".

---

## 1. (a) Mapa dos sítios de nascimento/reposição e do que cada exceção deixa para trás

Convenção: "deixa para trás" = estado já mutado quando a exceção propaga hoje
(sem rede). Linhas do HEAD `b1639a0e`.

### 1.1 Temporal (app) — `TemporalPopulationRunner` + `BirthScheduler`

| # | Sítio | Exceção típica | O que já ficou para trás |
|---|---|---|---|
| T1 | `evolution/experiment_lifecycle.py:184-206` `BirthScheduler.record_birth` (via `release` :208-216, `advance` :218-226) | `LookupError` sem elegível (inalcançável pela via normal); `KeyError` em `lineage_counters[request.lineage_root]` com estado restaurado corrupto | **Não-atómico:** `pending.pop(0)`, subida de `temporal_generation`, `live_by_lineage+1`, `live_by_generation+1` acontecem **antes** do `KeyError` e antes de `born.append` — fantasma parcial sem registo em `born`. Na via normal, ao retornar, pedido consumido + contadores + `born` já registam um vivo que ainda não existe (é a raiz do fantasma). |
| T2 | `experiment_lifecycle.py:371-435` `_release_current_tick` | `ValueError` duplicado (:383, G7), inicial sem slot (:393), pai desconhecido (:410, G7); tudo de `breed_replacement` (T5); `ValueError` duplicado em `runner.add_member` (`engine/population_runner.py:97-120`) | Scheduler já consumiu/contou (T1). Eventos anteriores do mesmo lote já viraram membros registados; eventos **posteriores do mesmo lote** já foram consumidos por `advance/release` para a tupla `released` e nunca são processados — um `except` por lote que não continue o `for` perde-os em silêncio. Slot inicial: só é `pop(0)` depois das guardas, mas se falhar depois, o slot sai de `_initial_slots` com `eliminated=False` e registos parciais. Reposição falhada: `_lineage_by_member/_generation_by_member/_parent_by_lineage` **não** ganham o filho; o pai morto continua retido como pai (não podado). |
| T3 | `evolution/breeding.py:224-340` `breed_replacement` | seed inválido; `sqlite3` ao criar DB individual do filho; mutação/topologia; `attach_brain` por dimensão; `transfer_inheritance` (`evolution/inheritance.py:296+`) | Ordem: episódio+fiação do pai (cursor de chat copiado, referências de dedup/aceite **partilhadas** com o pai) → **DB individual `<member_id>.sqlite3` criado** (`breeding.py:300-307`, só se o pai tiver `learning_memory`) → mutação → `attach_brain` → `PopulationMember` → `transfer_inheritance` (escreve mapa em memória do filho e **habilidades no DB individual do filho** via `inherit_validated_skills/refuted`). Falha tardia deixa ficheiro individual órfão (possivelmente já semeado com herança) e nenhum membro. **Não** escreve no banco de herança nem publica no chat (ver §1.4 para os limites exatos desta frase). |
| T4 | `experiment_lifecycle.py:452-472` `_observe_finished` (morte → agenda reposição) | `KeyError` `_lineage_by_member[member_id]` (:460, acesso direto); `ValueError` linhagem desconhecida em `record_death` (:237) | Membros anteriores do mesmo tick já registados/eliminados; sucessos já contados. `KeyError`: nada daquele membro foi marcado — re-observável. Falha dentro de `record_death`: `_parent_by_lineage` e `_terminal_status_by_member` já apontam para o morto, `eliminated` continua `False` (re-observável no tick seguinte) — mas `record_death` também não é atómico (decrementa vivos, `deaths.append`, `next_sequence+=1`, pode completar geração, reserva slot, só então `pending.append`): uma falha a meio + re-observação duplicaria morte/contadores. Na prática os passos internos são aritmética simples; o risco real é `MemoryError`/estado corrupto, não uma exceção de domínio esperada. |
| T5 | `experiment_lifecycle.py:474-550` `_prune_terminated` | erro ao ler `score_tracker.score`; `cooperative_codecs.pop` | Corre **depois** do nascimento do mesmo tick: sem rede por fase, uma falha de poda deita fora um nascimento bem-sucedido. Falha antes de `archived_members.append`: morto não podado, re-tentável no tick seguinte. Falha depois de `append`+`members.remove`: arquivo feito, membro fora — sem duplicação na re-tentativa (o membro já não está na lista). |
| T6 | `experiment_lifecycle.py:552-566` `step` / `:568-580` `run` | tudo de T2/T4/T5 + `step_all`; `RuntimeError` pausado (:556, intencional) | **Nenhum `try/except`.** Fases anteriores do tick já correram (episódios avançaram, mortes registadas, relógio `global_tick` avançado por `advance(1)` antes de `_release_current_tick`) — estado a meio, sem registo de falha. `run()` sem `max_ticks` não tem teto nem de ticks nem de falhas. |
| T7 | `experiment_lifecycle.py:304-370` `TemporalPopulationRunner.__init__` (chama `_release_current_tick()` no fim, :369) | todos os modos de T2/T3 na construção; população sem protótipo | Mata a criação do runner. Uma rede só dentro de `step` **não cobre** este sítio. Slots iniciais já sincronizados de `scheduler.born` ficam registados numa população que o chamador pode reutilizar sem saber. |
| T8 | `service/live_run.py:626-644` `TemporalLiveRun.advance`; `:602-624` `_persist_lifecycle`; `:546-600` `__init__` | tudo de `step`; pickle/`OSError` na persistência; falha na construção (incl. `_persist_lifecycle()` no fim do `__init__`) | Nenhum `try` em volta de `lifecycle.step()` (:633) nem registo de falha — ao contrário do clássico (`LiveRun.advance` :300-330: `fail_generation`+`abort`+re-raise). O `try/finally` de `_persist_lifecycle` só restaura campos destacados; a exceção propaga e mata uma corrida viva **depois** de um `step` bem-sucedido, deixando o estado restaurável obsoleto (o tick em memória já avançou). |
| T9 | `service/core_service.py:666-699` `_experiments_live_step` | construção de `TemporalLiveRun`; `live.advance` | Correção à proposta: o `try/except` (:682-687, `session.live=None` + `_recover_population` + re-raise) cobre **só `advance`**, não a construção `live_type(...)` (:677-680), que está fora do `try`. Falha de construção (T7/T8) propaga sem recuperação da sessão, com a população possivelmente já mutada por `begin_generation`/`wire_chat`. É rede de limpeza, não de continuação. |

### 1.2 Exemplo 12×12 — `examples/run_a_to_b_population.py`

| # | Sítio | Exceção típica | O que já ficou para trás |
|---|---|---|---|
| E1 | `run_a_to_b_population.py:255-492` `_make_life` | `acquire` (`memory/population_memory.py:780-800`); `load_inheritance` (:895+); SQLite dos 3 repositórios sobre o DB individual; `expand_brain`/`attach_brain`; mutadores | **Nenhum `try/except` no corpo, nenhuma limpeza.** `acquire` regista o slot como **ativo** antes de tudo o resto; falha posterior deixa slot ativo-abandonado (sonda §6.1): não aparece em `orphaned_slots` (consta como conhecido), retry com o mesmo `serial`/`individual_id` levanta "já possui memória ativa", `manager.close()` recusa. Retry com serial novo deixa o abandonado para trás e consome outro slot. Ver §1.4: `load_inheritance` e o arquivamento de chat **escrevem** antes de uma falha tardia. |
| E2 | `run_a_to_b_population.py:640-660` nascimentos iniciais em `main` | todos os modos de E1 no arranque | Fora do `try` do laço (:718). Mata o processo antes da 1.ª rodada; `next_serial` só incrementa **depois** de `_make_life` retornar, por isso um retry ingénuo reutilizaria o serial e colidiria com o slot ativo-abandonado de E1. `active` fica com população parcial sem registo. |
| E3 | `run_a_to_b_population.py:889-944` morte→`consolidate_and_release`→`_make_life`→`active[index]=replacement` | `KeyError`/`ValueError`/SQLite na consolidação (`population_memory.py:1175+`); todos os modos de E1 | Ordem decisiva: consolidação **antes** do nascimento. (i) Consolidação falha: `_make_life` nunca corre, `active[index]` continua o episódio morto (ignorado nas rondas seguintes por `status != "running"`) — slot permanentemente morto, população encolhe em silêncio mesmo se o processo sobrevivesse; conhecimento do morto **não** chegou à herança. A consolidação é idempotente por `consolidation_id` (transação + `INSERT OR IGNORE` + fase `committed→cleared` recuperável por `recover_committed_consolidations`), por isso re-tentar é seguro. (ii) `_make_life` falha depois: conhecimento do morto já está na herança (bem), mas o filho nunca nasce, `lineage_parent_by_id/lineage_records/next_serial/curiosity_scores` não são atualizados (só depois do retorno) e o slot fica morto na mesma. O `life_ended` já foi escrito em `individual-logs.jsonl`; nenhum `birth` nem registo de falha é escrito. |
| E4 | `run_a_to_b_population.py:718-1059` laço principal | E3 + `observe/decide/step` de qualquer indivíduo + escrita de logs/relatório + recompensas tardias/arquivo de chat | Único `except` é `KeyboardInterrupt` (:1059) + `finally` do `round_scope`. Não há `except Exception`: uma falha em qualquer indivíduo/ronda termina o experimento (5.000 rondas por omissão) sem retomar e sem `result.json`. |
| E5 | `run_a_to_b_population.py:1062-1075` fecho | `consolidate_and_release` do vencedor; escrita de `result.json` | Depois do laço (vitória/teto/interrupção). Falha aqui perde o artefacto final, não é nascimento em curso — registar como classe distinta (§3) para não confundir com falha de nascimento. Nota: após `KeyboardInterrupt`, o fecho **ainda corre** (consolidação do vencedor se houver + summary/result) — cancelamento não é "nada acontece". |

### 1.3 Clássico (barreira de geração) — contraste, não é o objeto

`EvolutionCoordinator.run_generation` (`evolution/coordinator.py:312-336`): o
`try` cobre só `run_batch`; `complete_generation` (:507+, que chama
`breeder.breed` :530) está **fora** do `try` — uma falha de nascimento clássico
(`breed`, `breeding.py:61-223`: sem progenitores, `attach_brain` por filho, DB
individual por filho) nem sequer passa por `fail_generation`/diário de
recuperação. `LiveRun.advance` clássico regista e aborta (morrer com registo).
Serve de modelo de registo, não de continuação. Nenhuma variante V0–V4, tal como
definidas na proposta, cobre o clássico — se Alexandre quiser simetria, é uma
extensão a decidir, não um dado adquirido.

### 1.4 Contaminação: herança, chat, DB individual (resposta precisa)

A afirmação "nascimento falhado não contamina herança nem chat, mas deixa DB
individual órfão" é **verdadeira no temporal, só parcialmente no exemplo**:

- **Temporal:** `transfer_inheritance` lê o pai e escreve apenas no filho
  (memória + DB individual do filho); o banco de herança durável não é tocado no
  nascimento e nada é publicado no chat (cursor copiado como inteiro; dedup/
  aceite são referências partilhadas com o pai, mas não mutadas durante o
  nascimento). Falha ⇒ DB individual do filho órfão (se criado) + fantasma nos
  contadores. Nada mais.
- **Exemplo:** `load_inheritance` **escreve no banco de herança**:
  `INSERT OR IGNORE INTO individual_knowledge_refs` ligando `child_id` (e
  reconciliando `parent_id`) aos registos herdados, e
  `add_inherited_reference/snapshot` nos DBs individuais do pai e do filho —
  antes de `expand_brain/attach_brain`. Uma falha tardia deixa, portanto,
  referências de herança para um filho que nunca existiu (não cria
  `knowledge_records` novos nem altera payloads — contaminação de
  *referências/genealogia*, não de conteúdo). E `_make_life`, já perto do fim,
  chama `_archive_collective_chat` (escreve no depósito durável do chat,
  idempotente) antes de posicionar o cursor: falha depois disso deixa chat
  arquivado (benigno e idempotente, mas é uma escrita). A sonda §6.1 confirma o
  caso sem pai: herança byte-idêntica; com pai, as refs já lá estão.
- **DB individual:** temporal = ficheiro `<member_id>.sqlite3` órfão sem registo
  em lado nenhum; exemplo = slot **ativo-abandonado** no manager (pior para
  retry: bloqueia o mesmo id e o `close()`). Nenhuma política pode reutilizar
  um DB individual parcialmente escrito sem o validar ou apagar, e quem limpa
  (no `except`, no nascimento seguinte, nunca-com-registo) faz parte da decisão.

### 1.5 O fantasma, confirmado

`release()`→`record_birth` consome o `BirthRequest` (`pop(0)`) e incrementa
`live_by_lineage`, `live_by_generation`, `lineage_counters` e `born` **antes**
de `_release_current_tick` chamar `breed_replacement`. Se este falhar:
`pending` já não tem o pedido, os contadores contam um vivo inexistente,
`_lineage_by_member` não o conhece (nunca morrerá, nunca será podado), o pai
morto fica retido para sempre e `archived_members` nunca o recebe. Com pop=1 e
skip sem reconciliação: `live_by_generation={0:0, 1:1}`, zero ativos, zero
pendentes, `completed_generations=[0]` para sempre — a corrida nem termina nem
avança, sem nenhum erro visível (sonda, §6.1). É um travamento **novo**, criado
pelo fallback ingénuo, exatamente no único caso (pop=1) em que a coorte hoje
funciona. Não existe hoje nenhum método de reconciliação/rollback no scheduler.

---

## 2. (b) Matriz V0–V4 × critérios

Variantes como definidas na proposta §3.1: **V0** morrer com registo (sem rede
de continuação); **V1** rede estreita só no nascimento (`_release_current_tick`
/ `_make_life` em E3); **V2** redes por fase em `step` (observar-morte /
nascer / podar; no exemplo, consolidação e nascimento separados); **V3** rede
larga no `step`/`advance` inteiro; **V4** V1 no temporal + redes em E2/E3/E4 no
exemplo, sem tocar em `step`. Ponto comum assumido em V1–V4: `except Exception`
nunca `BaseException`; a rede vive no chamador do ciclo, nunca dentro de
`breed_replacement`/`_make_life` a devolver um substituto degradado escondido.

| Critério | V0 morrer c/ registo | V1 só nascimento | V2 por fase | V3 step inteiro | V4 exemplo+advance |
|---|---|---|---|---|---|
| **Complexidade** | Mínima: registo durável antes de propagar (hoje o temporal nem isso tem) | Baixa: 1 rede + reconciliação de contadores + disjuntor | Média: 3 redes c/ políticas próprias + estados de reconciliação por fase | Média-alta disfarçada de baixa: 1 captura, mas taxonomia rigorosa e semântica de re-tentativa do tick inteiro | Média: duas superfícies assimétricas (temporal estreito, exemplo largo) p/ manter em sincronia |
| **Robustez (corrida sobrevive a falha isolada)** | Nula por desenho: morre sempre, mas alto e registado | Alta p/ falha de nascimento; nula p/ morte mal registada (T4), poda (T5), persistência (T8), construção (T7), iniciais (E2) | Alta nas 3 fases do tick + consolidação separada no exemplo; construção/persistência/iniciais precisam de rede própria explícita | Máxima cobertura nominal (incl. `step_all`), mas à custa de engolir o que não deve | Alta no exemplo; temporal continua exposto a T4/T5/T8 |
| **Risco de travamento silencioso** | Nenhum (falha ruidosa) | **Alto se skip sem reconciliação** (fantasma, §1.5) ou retry sem teto no dreno (G2); baixo com reconciliação+disjuntor (§4) | Igual a V1 no nascimento; adicional: morte repetidamente não registada (re-observação infinita) e poda repetidamente adiada têm de ter teto próprio | **Mais alto**: tick falhado a meio + "continuar no próximo" pode repetir/omitir fases sem sinal; `completed` pode ficar errado | No exemplo, slot morto silencioso se a rede do laço não repuser `active[index]`; temporal como V1 |
| **Falha ruidosa vs silenciosa** | Ruidosa sempre | Ruidosa só se registo+contadores em `summary/to_dict` forem obrigatórios; sem isso, skip é silêncio | Idem, mas por fase o registo diz onde falhou | Tendência silenciosa: um só `except` genérico apaga a distinção de fase | Mista |
| **Falhas isoladas (transitórias)** | Mata a corrida por azar (lock de SQLite, mutação pontual) — o problema enunciado fica por resolver | Resolve as de nascimento (retry P1 c/ cadência) | Resolve nascimento, morte e poda isoladas | Resolve tudo, incluindo o que devia matar | Resolve no exemplo; parcialmente no temporal |
| **Falhas sistemáticas (contrato F2, DB terminal, bug F6, segredo F7)** | Mata depressa e alto — comportamento correto p/ estas classes | Sem disjuntor: esvazia população em silêncio. Com disjuntor (§4): mata alto após teto | Idem V1; vantagem: assinatura por fase ajuda o disjuntor a distinguir sistemática de azar | Pior: mascara bug de `observe/decide/step` como "falha de tick" e pode enviesar seleção sem rasto | Idem V1 no temporal; no exemplo, rede larga no laço tem o risco de V3 se não for estreita |
| **Recuperação dos contadores** | Não precisa (processo morre; estado salvo é o anterior ao tick, se persistido) | Precisa de método novo no scheduler (`record_birth_failure`/re-enfileirar via `_reserve_slot`) — §2.1 | Precisa do mesmo + contadores por fase (mortes não registadas, podas adiadas) | Precisa de tudo + definir o que do tick parcial é desfeito/repetido (relógio já avançou, episódios já andaram) | Temporal como V1; exemplo precisa de contadores próprios (serial/slot/`active`) |
| **Observabilidade (sem vazar B)** | Registo de falha durável + propagação; hoje temporal não regista nada (T8) e clássico regista via `fail_generation` | Registo por tentativa + `failed_births`/quarentenas/disjuntor em `to_dict`/`summary` | Idem + campo `phase` fiável (a rede sabe a fase) | `phase` tem de ser inferida da exceção — frágil; risco de registar mensagem crua | Dois formatos a unificar, senão artefactos divergem |
| **Compat. GLOBAL_STEPS** (o "FIXED_STEPS": no código é `DurationMode.GLOBAL_STEPS`) | Termina por exceção, não por limite | Skip encolhe população mas o relógio termina a corrida; retry consome ticks do orçamento — registar | Idem; morte não registada não bloqueia o relógio | Tick falhado conta ou não conta p/ o limite? Tem de ser decidido | Idem V1 |
| **Compat. GENERATIONS** | Idem | **Não resolve** o travamento pop≥2 (predicado inalcançável); skip sem reconciliação trava até pop=1 | Idem V1 | Idem + risco de marcar `completed` num tick falhado | Idem V1 |
| **Compat. UNTIL_COMPLETION** (até objetivo) | Morre antes do objetivo | Se a linhagem que venceria for pulada/quarentenada, pode nunca completar — disjuntor/população mínima são a guarda; sucesso (G3) continua sem reposição | Idem | Idem + sucesso contado num tick depois falhado tem de ser idempotente (`_counted_successes` já ajuda) | Exemplo: vencedor é o critério; slot morto reduz hipóteses em silêncio sem registo |
| **Compat. temporal/app vs exemplo 12×12** | Ambos morrem com registo (a construir no temporal) | Simétrico se aplicado aos dois; proposta original deixava E2 de fora | Simétrico por construção (fases têm análogo nos dois) | Assimétrico: `step` temporal ≠ laço do exemplo | Assimétrico por desenho |
| **Cadência 5 ticks (§8.3)** | Intacta | Retry tem de passar por `_reserve_slot` (nunca "próximo tick"); skip consome o slot | Idem + morte re-observada agenda a partir do tick do registo, não do da morte — desvio a registar | Re-tentar o tick inteiro pode duplicar nascimentos do mesmo slot | Exemplo não tem cadência; temporal como V1 |
| **2db+x / sem fila / sem polling (§8.1-8.2)** | Intacto | Re-enfileirar usa `BirthScheduler.pending` existente; nenhuma fila nova; registo de falhas é auditoria, nunca fonte de verdade lida pelo ciclo | Idem | Idem, se não introduzir fila de "ticks falhados" | Idem |

### 2.1 Reconciliação transacional dos contadores — onde cada variante a coloca

Cadeia: **solicitação** (`record_death`→`BirthRequest`+slot) → **registo**
(`release/record_birth`: contadores+`born`) → **população viva**
(`breed_replacement`+`add_member`+`_lineage_by_member`) → **morte**
(`_observe_finished`→`record_death`) → **reposição** (novo ciclo) → **coorte**
(`completed_generations`) → **encerramento** (`_should_finish`: duração +
`not pending`). Hoje a transação quebra entre *registo* e *população viva*:
o registo acontece primeiro e não há rollback.

| Variante | Onde reconcilia | Como (desenho, não implementação) |
|---|---|---|
| V0 | Não reconcilia: a morte do processo é a reconciliação; exige só que o estado persistido anterior seja íntegro e o registo de falha durável | Registo antes de propagar; nada de continuar com contadores por reconciliar |
| V1 | No `except` de `_release_current_tick`, por evento (continuando o lote) | Método próprio no scheduler, ex. `record_birth_failure(event, policy)`: retry = decrementar vivos/`born` (ou marcar `born` como falhado, sem mentir) + re-enfileirar via `_reserve_slot(falha+birth_interval)` com nova `sequence`; skip/quarentena = decrementar vivos + registar população efetiva < `pop`. Alternativa "marcar fantasma como morto" contamina `deaths` com morte que não houve — não recomendada. Limpeza do DB individual órfão no mesmo `except` |
| V2 | V1 + nas redes de morte/poda | Morte: `eliminated` só após `record_death` com sucesso (já é assim) + teto de re-observações; poda: adiar sem duplicar arquivo (já é idempotente na prática, §1.1 T5) + teto de adiamentos. Cada fase reconcilia só os seus contadores |
| V3 | No `except` do `step`, sobre o tick inteiro | Tem de reconstruir que fases correram (relógio, mortes, nascimentos, poda) — sem marcadores de fase, a reconciliação é adivinhação; com marcadores, V3 degenera em V2 com captura única |
| V4 | Temporal como V1; exemplo no bloco E3 | Exemplo: consolidar (idempotente, re-tentável) separado de nascer; nascimento falhado tem de libertar/reutilizar o slot ativo-abandonado, decidir `next_serial` (novo serial + registo, nunca reutilizar o colidido) e repor `active[index]` com substituto ou registo explícito de slot perdido |

Invariante a declarar em qualquer variante de continuação: ou
`vivos + pendentes = pop` se mantém (retry), ou a divergência é **explícita e
registada** (população efetiva, linhagens quarentenadas) — nunca implícita.

---

## 3. (c) Políticas por classe de falha

Seis classes que não se podem confundir. Políticas P1 retry / P2 skip /
P3 quarentena / P4 cérebro padrão / P5 arquivar-e-seguir / P6 fatal-com-registo
são as da proposta §3.2. "Por variante" resume o que cada colocação de rede
consegue sequer aplicar; a política fina por causa (F1–F8) segue a tabela da
proposta §3.2, que esta reconciliação confirma sem alterações de fundo.

| Classe | Onde ocorre | O que deixa inconsistente | Política proposta (p/ decisão) | V0 | V1 | V2 | V3 | V4 |
|---|---|---|---|---|---|---|---|---|
| **1. Falha de nascimento** (inicial) | T7 construção, E2 arranque, nascimento inicial sem slot/duplicado | População parcial; slot inicial consumido; scheduler já contou | **P6 fatal com registo** por omissão: arrancar degradado sem decisão esconde erro de configuração/estado; P4 nunca no inicial. Se Alexandre quiser arranque degradado, é decisão própria com população efetiva registada | ✔ | ✘ não cobre | ✘ (precisa rede de construção) | ✘ | Parcial (E2) |
| **2. Falha de reposição** (substituto de um morto) | T2/T3, E3 `_make_life` | Fantasma nos contadores; pai retido; DB individual órfão/ativo-abandonado; slot morto no exemplo | Por causa: transitória identificada (lock F4, mutação F5) → **P1 retry 1× via cadência**; cérebro incompatível pontual F2 → P3 quarentena ou P4 **só com decisão própria** (mapa viaja ou não? proveniência `fallback_default_brain`); registo/linhagem F1, segredo F7, DB terminal F4, bug F6 → **P6**. P2 skip só com reconciliação+disjuntor, nunca nu | P6 sempre | ✔ núcleo | ✔ | ✔ mas grosseiro | ✔ |
| **3. Morte** (registo da morte que agenda reposição) | T4 `_observe_finished/record_death`; no exemplo, deteção de morte + consolidação E3 | Morte não registada ⇒ sem reposição; re-observação pode duplicar se `record_death` falhar a meio; consolidação falhada ⇒ conhecimento não chega à herança | Temporal: re-observar no tick seguinte (já suportado por `eliminated` tardio) com **teto de re-observações** → depois P6 (sintoma de corrupção F1). Exemplo: **re-tentar consolidação** (idempotente) com teto → P6; nunca "nascer sem herança" em silêncio; P5 só se a consolidação tiver sucesso e o nascimento falhar | P6 | ✘ | ✔ | ✔ grosseiro | Parcial (E3) |
| **4. Falha de inicialização** | `BirthScheduler.__post_init__/initial/from_dict`, `ExperimentDuration`, `TemporalLiveRun.__init__` (begin/wire/persist), `main` antes do laço (bancos, fase, arquivos) | Sessão/população meio-mutada sem corrida; estado salvo corrupto | **P6 fatal com registo, sempre.** Inicialização não tem "azar transitório" que justifique continuar degradado; estado restaurado corrupto é F1/F4 terminal. Exige fechar o buraco T9 (construção fora do `try` de recuperação) qualquer que seja a variante | ✔ (a construir) | ✘ | ✘ | ✘ | Parcial |
| **5. Erro de persistência** | T8 `_persist_lifecycle` (pickle/`OSError`), escrita de logs/`result.json` E4/E5, SQLite de herança/chat/coletivo | Corrida viva com estado restaurável obsoleto; artefacto final perdido; backup parcial deixa de refletir a corrida | **P6 por omissão** (sem persistência durável, §6 das REGRAS, continuar produz artefactos não confiáveis e um crash posterior perde mais). Alternativa degradada (continuar marcado, sem retoma) só com decisão explícita. Falha do **próprio registo de falhas** ⇒ proibido skip/retry nesse tick, exceção original propaga (sem registo, skip é silêncio) | ✔ | ✘ | ✘ (rede própria) | ✔ mas mistura c/ nascimento | Parcial |
| **6. Cancelamento de experimento** | `KeyboardInterrupt` E4; pausa `RuntimeError` T6; `abort()` temporal/clássico; orçamento `TimeoutError/MemoryError` clássico | Fecho parcial: exemplo ainda consolida vencedor e escreve summary; temporal `abort` pausa+persiste+fecha | **Nunca apanhar** `BaseException`/`KeyboardInterrupt`/`SystemExit`; `MemoryError` propaga (clássico mantém conversão p/ orçamento). Pausa é controlo intencional, não falha — nenhuma rede a pode converter em skip/retry. Cancelamento não conta p/ o disjuntor nem gera registo de "falha de nascimento" | ✔ | ✔ se `except Exception` | ✔ idem | ⚠ risco se `except` largo demais | ✔ idem |

Nunca engolir, em qualquer variante (proposta §3.4, confirmado): portões de
segredo de B (REGRAS §4/§10.2), validação declarada (Opção B, D1/D2, duração/
scheduler), corrupção/isolamento de DB (F3.17, REGRAS §7), disco cheio/escrita
durável falhada, F1 registo/linhagem por omissão (G7: erro alto, nunca perda
silenciosa), bugs F6, interrupção/recursos F8, falha ao escrever o registo.

**Observabilidade mínima** (qualquer variante de continuação, e V0): ficheiro
append-only durável por corrida (fora de `/tmp`, REGRAS §6) — temporal junto ao
`lifecycle-state.json`, exemplo junto a `individual-logs.jsonl` — uma linha por
tentativa falhada: tick/ronda, linhagem/pai/`member_id` tentado,
`birth_sequence`, fase, tipo de exceção, política aplicada (+retry count/
próximo slot), seed da tentativa, resumo de contadores do scheduler. **Nunca**
pesos, mapas, trajetórias, payloads, chaves `spatial-cell` ou coordenadas;
mensagem de exceção só sanitizada/allowlist (ou só o tipo + causa enumerada) —
uma exceção nascida num portão de segredo regista só o facto, nunca conteúdo.
Contadores (`failed_births`, por linhagem, quarentenas, disjuntor disparado)
entram em `to_dict`/`summary` e nos artefactos finais, para uma corrida que
continuou degradada nunca se apresentar como limpa.

---

## 4. (d) Disjuntor contra falhas sistemáticas de nascimento

**Necessário em qualquer variante de continuação (V1–V4); dispensável em V0**
(a primeira falha já mata alto). Sem ele, a falha sistemática mais provável —
incompatibilidade de cérebro/contrato F2, que na suíte já se reproduz
byte-idêntica no base (grupos A/B1/B2) — deixa de matar a corrida depressa e
passa a esvaziar a população linhagem a linhagem até "terminar" sem dados:
o pior dos dois mundos, porque produz um artefacto com ar de resultado.

### 4.1 Quando deve abrir (desenho p/ decisão; valores são de Alexandre)

Três contadores independentes, porque "sistemática" tem três formas:

1. **Por linhagem:** N falhas consecutivas da mesma linhagem (retry esgotado
   conta como uma falha da linhagem, não duas) → quarentena P3 dessa linhagem
   ou P6, conforme a causa. Apanha pai legado/corrompido isolado sem matar a
   corrida inteira.
2. **Global consecutivo:** M falhas de nascimento consecutivas sem nenhum
   nascimento bem-sucedido pelo meio, em qualquer linhagem → **P6 fatal com
   registo**. Apanha deriva de contrato/DB a morrer: se nada nasce, continuar
   é só gastar ticks. Um sucesso pelo meio reinicia este contador — é o que
   protege uma corrida saudável com azar esparso.
3. **Global por taxa com denominador mínimo:** falhas / tentativas numa janela
   deslizante de **tentativas de nascimento** (não de ticks — ticks sem
   nascimento não são evidência), só avaliado após um mínimo de tentativas na
   janela, acima de um limiar → P6. Apanha sistemática intermitente que o
   contador consecutivo não vê (ex.: metade dos pais com contrato errado).

Classes fatais por natureza (F1, F6, F7, F4 terminal, §3) **não esperam pelo
disjuntor**: são P6 à primeira. O disjuntor governa só as classes que a
política decidiu tolerar (transitórias, F2 pontual, F5). Cancelamento e pausa
nunca contam (§3, classe 6).

### 4.2 O que acontece quando abre

- **Parar o experimento (P6 com registo) é o comportamento recomendado** para
  os contadores globais: persistir estado + registo de falhas, propagar erro
  alto com a assinatura da falha. A corrida morre, mas morre *diagnosticável*
  e sem produzir resultado falso.
- **Degradar** (parar de nascer e deixar terminar com a população restante,
  ou quarentenar em massa) é P2 em massa com outro nome: a corrida "termina"
  por duração com população dizimada e métricas incomparáveis. Só aceitável
  com decisão explícita e marca de degradação nos artefactos — não como
  comportamento por omissão do disjuntor.
- Quarentena por linhagem (contador 1) é a única degradação local defensável
  sem parar tudo, e mesmo essa exige: registo durável, população efetiva
  declarada, semântica na coorte (§5) e serialização em `to_dict/from_dict`.

### 4.3 Como não mascarar bug real nem matar corrida saudável por azar

- **Assinatura da falha:** contar separadamente por (fase, tipo de exceção,
  causa enumerada). Falhas heterogéneas esparsas não somam para o mesmo
  contador global como se fossem uma sistemática; a mesma assinatura repetida
  é o sinal forte. Sem assinatura, o disjuntor ou dispara tarde (mascara) ou
  cedo (mata por azar acumulado de causas distintas).
- **Sucesso reinicia o consecutivo; taxa exige denominador mínimo.** Azar
  isolado (1 lock, 1 mutação) nunca abre nada: retry P1 absorve, e mesmo sem
  retry um sucesso seguinte zera o contador 2. Valores de N/M/janela/limiar
  devem ser relativos a `pop` e ao ritmo de nascimentos (pop 30 nasce ~1×/5
  ticks; um teto pensado p/ pop 2 dispara à toa em pop 30 e vice-versa) —
  daí serem parâmetros explícitos da decisão, não constantes escondidas.
- **Retry não inflaciona:** uma tentativa + o seu retry são um episódio de
  falha da linhagem; contar os dois duplicaria a velocidade de abertura e
  puniria exatamente a política que se quer encorajar nas transitórias.
- **Sem reabertura automática / sem half-open silencioso:** aberto o disjuntor
  global, a corrida parou; não há "tentar outra vez daqui a X ticks" a
  esconder uma sistemática atrás de uma pausa. Retomar é decisão do operador
  com o registo na mão.
- **Estado do disjuntor é observável e persistido** (`to_dict/summary` +
  registo): uma corrida que sobreviveu a falhas mostra quantas, de que
  assinatura, e quão perto esteve de abrir. Sem isto, o disjuntor mascara
  por omissão mesmo quando não dispara.

---

## 5. (e) Dependências com a coorte e com as decisões 1/2

### 5.1 Coorte (opções 1–5 do aprofundamento)

Facto de partida: com o predicado atual, GENERATIONS pop≥2 nunca termina
(investigação da coorte); **nenhuma variante V0–V4 resolve isso** — rede de
segurança e semântica de coorte são decisões distintas. O que a rede não pode
é cristalizar uma semântica de coorte por acidente nem criar o travamento
pop=1 do fantasma.

| Opção de coorte | Pressuposto que a rede faz | Sensibilidade ao fantasma/skip |
|---|---|---|
| 1. Fechar por mortes acumuladas | Reconciliação conta mortes, não vivos; skip de nascimento não é morte e não pode contar p/ fechar | **Menos sensível:** fantasma em `live_by_generation` deixa de bloquear o fecho (mas continua a mentir nos contadores e na população efetiva — reconciliar na mesma). Exige remover o predicado antigo, não coexistir (achado do aprofundamento) |
| 2. Congelar coorte (reposições p/ g+1, lote no fecho) | Nascimento falhado no lote atrasa/impede o arranque de g+1; retry dentro do lote consome slots de cadência do lote | **Mais sensível:** fantasma retém a coorte; quarentena de uma linhagem deixa g+1 incompleta por desenho — tem de ser declarado |
| 3. Janela fixa de tempo | Nenhum sobre mortes/vivos; só etiquetas | Insensível ao fecho (relógio fecha), mas skip encolhe população dentro da janela em silêncio sem registo |
| 4. Abandonar GENERATIONS | Nenhum; duração por ticks/mortes/vitória | Fantasma só afeta contadores/população efetiva; se o critério for mortes totais, skip não pode contar como morte |
| 5. Sucesso conta como morte (= decisão 1) | Só combinada com 1 ou 2; sozinha não fecha nada | Sem ela, vencedor ocupa `live_by_generation` p/ sempre e qualquer skip somado agrava o bloqueio |

**Decidir junto:** (i) skip/quarentena contam para quê na coorte e na
população efetiva — sem isto, P2/P3 não têm semântica; (ii) retry é a única
política quase ortogonal à coorte (preserva `vivos+pendentes=pop`), por isso
V1/V2+P1 pode avançar antes da decisão de coorte, mas P2/P3/P4 não devem ser
implementados antes dela; (iii) qualquer que seja a opção, a reconciliação do
fantasma (§2.1) é pré-requisito, não consequência.

### 5.2 Decisão 1 (sucesso/G3) e decisão 2 (dreno/G2)

- **Decisão 1:** a rede não deve "resolver" G3 por acidente (tratar sucesso
  como morte dentro de um `except`, ou quarentenar o vencedor). Se A1
  (sucesso≡morte p/ reposição) for escolhida, nasce uma nova classe de
  reposição — a do vencedor como pai — e a falha desse nascimento segue
  exatamente a política da classe 2 (§3), incluindo disjuntor; a rede herda a
  semântica sem alteração própria. Se o sucesso continuar sem reposição,
  UNTIL_COMPLETION/GENERATIONS continuam bloqueáveis por vencedores e a rede
  não o pode esconder. **Pode decidir-se depois** da rede, desde que a rede
  declare que não toca no sucesso.
- **Decisão 2:** interação direta e obrigatória — **durante o dreno, retry
  P1 e P4 são proibidos** em qualquer variante: `_should_finish` exige
  `not pending`, re-enfileirar no dreno reintroduz o G2 pela porta do
  fallback e a corrida nunca termina. No dreno só P2/P3/P5 (com reconciliação)
  ou P6. Isto vale seja qual for a opção de dreno (congelar fila, teto D,
  dreno por vidas): a rede precisa de saber "estou no dreno" (duração atingida)
  como entrada da política. **Decidir junto**, pelo menos esta regra; a opção
  de dreno em si pode vir depois.
- Ordem segura: registo V0 + reconciliação + disjuntor + regra do dreno são
  pré-requisitos de qualquer continuação; coorte e decisão 1 podem fechar
  depois se P2/P3/P4 ficarem retidos até lá.

---

## 6. (f) Causas confirmadas vs hipóteses; afirmações refutadas

### 6.1 Confirmado (código HEAD `b1639a0e` + sonda)

Sonda nova `tests/test_rede_seguranca_sonda.py` (caracterização, propósito
documentado no cabeçalho), corrida com
`TMPDIR=~/tmp-nlg PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/python -m pytest tests/test_rede_seguranca_sonda.py -q`
(o comando da tarefa com `python` não existe nesta VM; usou-se o venv do
projeto): **3 passed em 2,44 s.**

1. `test_fantasma_pop1_skip_sem_reconciliacao_trava_coorte` — runner real
   pop=1, breeder que levanta: exceção propaga por `step()` (sem rede);
   `pending=[]`, `completed_generations=[0]`, `live_by_generation={0:0,1:1}`,
   `born` com `1.1` inexistente, pai retido não podado, zero ativos; 50 steps
   de "skip ingénuo" depois: relógio avança, `completed=False`, coorte 1 nunca
   fecha. **Fantasma e travamento pop=1 confirmados.**
2. `test_scheduler_puro_release_consome_antes_do_nascimento` — nível puro:
   `release/advance` já consumiu e contou antes de qualquer nascimento; não
   existe método de reconciliação/rollback no scheduler.
3. `test_make_life_falha_tardia_deixa_slot_ativo_abandonado` — `_make_life`
   com falha injetada em `attach_brain`: slot individual criado e **ativo**,
   `orphaned_slots==()`, mesmo id não readquirível, `close()` recusa, herança
   byte-idêntica (caso sem pai).

Confirmado também por leitura direta: nenhum `try/except` em
`experiment_lifecycle.py` nem `breeding.py` (grep: zero ocorrências);
`_make_life` sem `try`; laço do exemplo só `KeyboardInterrupt`;
`TemporalLiveRun.advance` sem `try`/registo; `complete_generation` fora do
`try` de `run_generation`; ordem consolidação→nascimento em E3; DB individual
criado antes de `attach_brain` nos dois caminhos.

### 6.2 Refutado / corrigido face à proposta de 11/12 e ao enunciado

1. **"V0 é o estado atual do caminho app"** — só parcialmente: o `try` de
   recuperação em `core_service` cobre `advance`, **não a construção** do
   `TemporalLiveRun` (T9). Falha de inicialização temporal não tem nem a rede
   de limpeza. E o temporal não regista a falha em lado nenhum, logo nem
   "morrer com registo" existe hoje nesse caminho.
2. **"Nascimento falhado não contamina herança nem chat"** — verdade no
   temporal; **falso no exemplo com pai**: `load_inheritance` grava
   `individual_knowledge_refs` (filho e pai) na herança e referências nos DBs
   individuais antes de uma falha tardia, e `_archive_collective_chat` escreve
   no depósito do chat (§1.4). Não contamina conteúdo/payloads, contamina
   referências/genealogia. A política de limpeza tem de o saber.
3. **"DB individual órfão"** — no exemplo não é um órfão detetável: é um slot
   **ativo-abandonado**, invisível a `orphaned_slots`, que bloqueia retry com
   o mesmo id e o `close()` (sonda 3). "Limpar órfãos" não chega; é preciso
   libertar o registo ativo no manager.
4. **"FIXED_STEPS"** — não existe esse modo no código; é
   `DurationMode.GLOBAL_STEPS` (mais `GENERATIONS` e `UNTIL_COMPLETION`).
5. Linhas da proposta (HEAD `ba314e41`) conferem no essencial em `b1639a0e`;
   a auditoria completa (G7) descreve o comportamento **antigo** de descarte
   silencioso já corrigido para erro alto — não confundir com o estado atual.

### 6.3 Hipóteses (não provadas; não decidir sobre elas sem medir)

- Frequência real de cada classe F1–F8 em corrida longa: não há registo de
  falhas hoje, logo qualquer teto do disjuntor escolhido sem instrumentação
  prévia (V0) é um palpite. Hipótese razoável, não facto: F2 sistemática é o
  risco dominante; F4 transitória é rara.
- Que retry P1 recupere a maioria das transitórias em 1 tentativa: plausível
  p/ lock de SQLite, não medido; lock persistente (outro processo) não se
  resolve com retry e deve cair no disjuntor.
- Que P4 (cérebro padrão) preserve valor científico da linhagem: depende de
  o mapa viajar ou não e é decisão de desenho, não facto técnico.
- Custo de desempenho do registo por tentativa: desprezável por construção
  (só em falha), mas não medido; o registo nunca pode entrar no caminho por
  tick (§8.2).

---

## 7. (g) Testes necessários para validar a variante escolhida

Além de manter verdes as sondas de caracterização reescritas para o novo
comportamento (o fantasma tem de deixar de existir sob a política escolhida),
com injeção de falha em cada sítio do §1. Nenhum teste pode enfraquecer
guardas existentes (G7, F3.17, Opção B, D3, segredo de B).

**Comportamento por política:** falha injetada em `breed_replacement` →
continua/retry na cadência/registo escrito com fase e política; falha em
`record_death` → re-observação sem duplicar morte nem reposição; duplicado/
pai desconhecido G7 → continua alto ou quarentena registada, nunca silêncio;
falha em `_prune_terminated` → nascimento do tick não se perde; falha em
`_make_life` após consolidação → slot reposto ou perda registada, herança do
morto preservada; falha em `consolidate_and_release` → retry idempotente ou
fatal registado, nunca nascer sem herança em silêncio; falha no nascimento
inicial/construção → fatal registado, nunca população parcial muda; falha em
`_persist_lifecycle` → política de persistência cumprida e estado não
corrompido; lote `released` com falha no meio → eventos seguintes processados
ou registados, nunca consumidos em silêncio.

**Negativos (nunca engolir):** Opção B cérebro declarado não-conforme, portão
de segredo, rejeição F3.17, `sqlite3.DatabaseError` corrupção, disco cheio,
F1 registo/linhagem, bug injetado (`TypeError`/`AssertionError`),
`KeyboardInterrupt`/`MemoryError` propagam sempre; falha ao escrever o registo
de falhas ⇒ exceção original propaga e não há skip.

**Disjuntor:** sistemática injetada (todos os pais dimensão errada) → abre e
mata alto após o teto, população não esvazia em silêncio; falhas isoladas
esparsas com sucessos pelo meio → nunca abre; mesma linhagem repetida →
quarentena só dela; assinaturas heterogéneas esparsas → não somam como
sistemática; retry não conta a dobrar; estado do disjuntor em
`to_dict/from_dict` e nos artefactos.

**Invariantes:** cadência ≥5 ticks após retry e após skip (slot consumido);
pop=1 falha+política → coorte completa como antes (sem fantasma); pop≥2
`vivos+pendentes=pop` ou divergência explícita registada; falha durante o
dreno → nenhum re-enfileiramento, corrida termina; herança sem refs novas
p/ filho inexistente (ou limpeza registada) e chat sem publicação do falhado;
nenhum DB individual órfão/ativo-abandonado sem registo, retry não colide;
`to_dict→from_dict` preserva quarentenas/contadores/disjuntor; seed 7 + mesma
falha injetada ⇒ mesma sequência de registos/nascimentos (determinismo);
fiação de chat/aprendizagem do filho seguinte intacta (G1 não regressa);
registo de falha sem coordenadas/payloads/pesos (teste de sanitização,
incluindo exceção nascida num portão de segredo).

---

## 8. (h) Recomendação técnica fundamentada (recomendar ≠ escolher)

**Recomendo V2 estreita + V0 sempre**, nesta forma mínima coerente:

1. **Registo antes de tudo (V0 como base, não como alternativa):** toda a
   falha de nascimento/morte/poda/persistência/inicialização deixa registo
   durável sanitizado + contadores em `to_dict/summary`, mesmo quando a
   política é fatal. Sem isto, qualquer continuação é silêncio e qualquer
   teto do disjuntor é palpite (§6.3). Inclui fechar o buraco T9 (construção).
2. **Redes por fase (V2), estreitas:** morte, nascimento e poda separados no
   temporal; consolidação e nascimento separados no exemplo (E3); construção/
   iniciais e persistência com política fatal própria. **Não V3** (engole
   `step_all` e mascara bugs; a reconciliação do tick inteiro é adivinhação),
   **não V4** (assimetria sem ganho: deixa T4/T5/T8 expostos no temporal),
   **V1 sozinha é insuficiente** (morte mal registada e poda continuam a
   matar a corrida e a deitar fora nascimentos bons), **V0 sozinha não
   resolve** o problema enunciado (corrida morre por azar transitório).
3. **Políticas:** P1 retry 1× via cadência só p/ transitória identificada;
   P3 quarentena só por linhagem repetida; P6 p/ F1/F6/F7/F4-terminal/
   inicialização/persistência/cancelamento-nunca-apanhado; **P2 skip nunca
   nu** (só com reconciliação+disjuntor+semântica de coorte); **P4 retido**
   até decisão própria (mapa viaja ou não, proveniência). No dreno: sem
   retry/P4 (§5.2).
4. **Reconciliação no scheduler** (método próprio, §2.1) + limpeza do DB
   individual (ficheiro órfão no temporal, slot ativo no exemplo) no mesmo
   `except`, por evento, continuando o lote.
5. **Disjuntor de três contadores com assinatura** (§4), abertura global =
   parar alto com registo, nunca degradar em silêncio.

Se Alexandre preferir o passo mínimo: **V1 + registo V0 + reconciliação +
disjuntor** já elimina o fantasma e o esvaziamento silencioso no nascimento,
aceitando que morte/poda/persistência continuam fatais — é defensável como
primeira entrega, desde que declarado. O que não é defensável em nenhuma
variante: `try/except: continue` sem reconciliação, sem registo ou sem
disjuntor — troca uma morte ruidosa e diagnosticável por um travamento ou
esvaziamento silencioso com ar de resultado.

**Decisões que ficam para Alexandre:** variante (V0–V4 ou a forma V2+V0
acima); políticas por classe, em especial P4 e consolidação falhada; tetos/
janela/limiar do disjuntor e comportamento ao abrir; forma da reconciliação
(método no scheduler vs outra); localização/formato do registo; persistência
fatal vs degradada; quarentena existe/permanente/conta p/ coorte; e a ordem
face a coorte e decisões 1/2 (§5).

---

## 9. Estado do repositório e encerramento

- HEAD `b1639a0e`, branch `fix/chat-vivos-2026-12-10`. Sem commit, push,
  merge, PR ou CI. Código funcional, testes existentes e
  `REGRAS_DO_PROJETO.md` intocados; os dois docs de auditoria não commitados
  não foram tocados.
- Acrescentados apenas: este documento e `tests/test_rede_seguranca_sonda.py`
  (3 sondas, 3 passed — §6.1). O coordenador commita.
- Nenhuma variante V0–V4 escolhida; nenhuma decisão 1/2/coorte executada.
- **Próxima ação: aguardar a decisão de Alexandre** (§8). Até lá, qualquer
  exceção no nascimento continua a matar a corrida no meio, sem retomar.
