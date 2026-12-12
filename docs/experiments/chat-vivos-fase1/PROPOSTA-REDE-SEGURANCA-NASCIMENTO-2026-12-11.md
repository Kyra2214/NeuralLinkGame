# PROPOSTA — Rede de segurança no nascimento (Item 9)

**Data:** 2026-12-11
**Branch:** `fix/chat-vivos-2026-12-10` · **HEAD:** `ba314e41`
**Worktree:** `~/workspace/nlg-chat-vivos-worktree`
**Âmbito:** SOMENTE investigação + proposta de desenho. Nenhum código, teste ou
regra foi alterado; nenhum commit, push, merge ou PR. O fallback **não** foi
implementado — é uma decisão futura própria, e este documento **não escolhe**
entre as variantes: apresenta-as com prós e contras.

**Entradas lidas antes de investigar:** `AUDITORIA-COMPLETA-2026-12-11.md`,
`INVESTIGACAO-COORTE-TRAVADA-2026-12-11.md` (§7), `RELATORIO-ONDA2-FINAL-2026-12-11.md`,
`AUDITORIA-FINAL-C-B1-2026-12-11.md`, `REGRAS_DO_PROJETO.md` (§8/§9/§10),
`ARQUITETURA-2DB-PLUS-X.md`.

## 0. Veredito em uma frase

Confirmado: **não existe nenhuma rede de segurança no nascimento em nenhum dos
dois caminhos de execução** (temporal/app e exemplo 12×12). Qualquer exceção
levantada durante um nascimento — ou durante o registo da morte que o agenda —
propaga-se sem nenhum `try/except` até ao processo e mata a corrida no meio,
sem retomar. O único `except` do laço principal do exemplo é
`KeyboardInterrupt`. O caminho clássico ao vivo tem uma rede parcial
(`LiveRun.advance` regista a falha e aborta — mas a corrida morre na mesma);
o caminho temporal não tem nem essa.

---

## 1. Mapa de sítios de falha

Convenção: "consequência atual" = o que acontece **hoje**, sem fallback.
Linhas verificadas no HEAD `ba314e41`.

### 1.1 Caminho temporal (app) — `TemporalPopulationRunner` + `TemporalLiveRun`

| # | Sítio (ficheiro:linhas) | O que corre aí | Modos de falha possíveis | Consequência atual |
|---|---|---|---|---|
| T1 | `evolution/experiment_lifecycle.py:371-435` — `_release_current_tick` | `breed_replacement` do substituto; `runner.add_member`; registo em `_lineage_by_member` / `_generation_by_member` / `_parent_by_lineage` | (a) `ValueError` nascimento duplicado (`:383`, G7 — `member_id` já registado); (b) `ValueError` nascimento inicial sem slot (`:393`); (c) `ValueError` pai desconhecido (`:410`, G7); (d) tudo o que `breed_replacement` levantar (ver T5); (e) `ValueError` membro/brain duplicado em `add_member` (`engine/population_runner.py:97-120`) | Exceção propaga por `step` → `advance` → `core_service` → processo/corrida morre. O `BirthRequest` **já foi consumido** pelo scheduler (`release()` faz `pop(0)` e `record_birth` incrementa os contadores, `:184-206`) antes de `breed_replacement` correr — ou seja, o scheduler regista um vivo que nunca existiu (ver §4.1). |
| T2 | `evolution/experiment_lifecycle.py:552-566` — `step` | `step_all` → `_observe_finished` → `scheduler.advance(1)` → `_release_current_tick` → `_prune_terminated` | Qualquer exceção de T1, T3, T4, T6, T7; `RuntimeError` "Execução temporal pausada" (`:556`, intencional) | **Nenhum `try/except`.** Uma falha em qualquer fase aborta o tick inteiro e a corrida. Note-se que as fases anteriores do mesmo tick já correram (os episódios avançaram, mortes já foram registadas) — o estado fica a meio. |
| T3 | `evolution/experiment_lifecycle.py:452-472` — `_observe_finished` | Contagem de sucesso; `scheduler.record_death` por morte; `member.eliminated = True` | (a) `KeyError`: `self._lineage_by_member[member.member_id]` (`:460`, acesso direto) se um membro nunca foi registado (slot inicial ainda não libertado, estado restaurado inconsistente); (b) `ValueError` linhagem desconhecida em `record_death` (`:237`); (c) erro de contadores/validação em `record_death` | Propaga por `step` e mata a corrida. Agravante de ordem: `eliminated = True` só é atribuído **depois** de `record_death` retornar — se `record_death` levantar, a morte **não** fica marcada como observada e seria re-observada no próximo tick (se o processo sobrevivesse); o `BirthRequest` não é enfileirado, por isso a morte fica sem reposição até lá. |
| T4 | `evolution/experiment_lifecycle.py:218-226` — `scheduler.advance` / `release` (`:208-216`) | Liberta nascimentos vencidos (`record_birth`) | `LookupError` "Nenhum nascimento está elegível neste tick" (`record_birth`, `:187`) — **inalcançável pela via normal** (`release` só consome quando `scheduled_tick <= current`), mas alcançável se alguém chamar `record_birth`/`release` fora de ordem ou com `tick` explícito errado; `ValueError` em `advance` se `ticks < 0` (`:220`) | Propaga e mata a corrida. No `step`, `advance(1)` é chamado com o valor fixo 1, por isso o risco real aqui é baixo; o risco é de chamadores futuros, não do ciclo atual. |
| T5 | `evolution/breeding.py:224-340` — `breed_replacement` | Novo `EpisodeRunner`; cópia da fiação do pai (G1/P-G1); repositório individual de aprendizagem (`LearningMemoryRepository`, `:300-307`); mutação de parâmetros; mutação de topologia; `attach_brain`; `transfer_inheritance` | (a) `ValueError` seed inválido (`:242`); (b) `sqlite3.OperationalError` / `DatabaseError` ao criar/abrir o DB individual do filho (disco cheio, ficheiro bloqueado/corrompido, diretório sem escrita); (c) `ValueError` de `attach_brain` por dimensão incompatível (`domain/individual.py:150-153` — cérebro com `input_size` ≠ contrato; é o modo dos grupos A/B1/B2 pré-existentes da suíte); (d) `ValueError` de `transfer_inheritance` (`evolution/inheritance.py:314`, pai/filho nulo) ou erro interno de `build_inherited_map_records` (episódio do pai sem `individual_map`, registo herdado malformado); (e) erro do mutador (configuração inválida, RNG); (f) `ValueError` de `PopulationMember`/fábrica | Propaga por T1 e mata a corrida. **Ordem importa:** o DB individual do filho é criado **antes** de `attach_brain` (`:300-307` vs `:322`) — uma falha em `attach_brain` ou na herança deixa um ficheiro `<member_id>.sqlite3` órfão no diretório de aprendizagem (ver §4.3). |
| T6 | `evolution/experiment_lifecycle.py:474-550` — `_prune_terminated` | Arquiva o morto em `population.archived_members` e remove-o de `population.members` | (a) Erro ao ler `member.episode.score_tracker.score` (`:545`) se o episódio estiver num estado inconsistente; (b) erro de `cooperative_codecs.pop` (não esperado, mas sem guarda); (c) qualquer exceção na construção do registo de arquivo | Propaga por `step` e mata a corrida **depois** de o substituto já ter nascido — o nascimento foi bem-sucedido e perde-se na mesma. |
| T7 | `evolution/experiment_lifecycle.py:568-580` — `run` | Laço `while not completed` sobre `step` | Tudo o que `step` levantar; sem `max_ticks`, sem teto de falhas | **Nenhum `try/except`.** É o ponto de entrada "headless" do runner temporal; uma única falha termina a corrida. |
| T8 | `evolution/experiment_lifecycle.py:304-370` — `TemporalPopulationRunner.__init__` | Sincronização dos nascimentos iniciais; **`_release_current_tick()` no fim do `__init__`** (linha ~369) | Todos os modos de T1/T5, mas **na construção**: nascimento inicial sem slot, pai desconhecido, falha de `breed_replacement` do primeiro substituto | Mata a criação do runner — a app nem arranca a corrida. Um fallback que só exista dentro de `step` **não cobre** este sítio. |
| T9 | `service/live_run.py:626-644` — `TemporalLiveRun.advance` | `lifecycle.step()` + `_persist_lifecycle()` por passo | Tudo o que `step` levantar (T2); falha de `_persist_lifecycle` (ver T10) | **Nenhum `try` à volta de `lifecycle.step()`** (linha 633). Contraste com o caminho clássico (ver §1.3, C2): aqui nem sequer há registo da falha no diário de recuperação. |
| T10 | `service/live_run.py:602-624` — `_persist_lifecycle` | `pickle.dumps(self.population)` + `state_repository.save(state)` a cada passo | (a) Falha de pickle (objeto não serializável introduzido por um nascimento — ex.: cérebro com atributo novo, referência a ficheiro); (b) `OSError` ao gravar o estado (disco cheio, diretório removido); (c) falha ao destacar/restaurar os campos de runtime | O `try/finally` (`:610-618`) **só restaura os campos destacados**; a exceção propaga por `advance` e mata a corrida — mesmo que o `step` que a antecedeu tenha corrido bem. Ou seja, uma falha de **persistência** mata uma corrida **viva**. |
| T11 | `service/core_service.py:666-699` — `_experiments_live_step` | Cria o `TemporalLiveRun` (se for a primeira chamada) e chama `live.advance(steps)` | Tudo o que T8/T9 levantar; falha na criação do `LiveRun` (ex.: `BirthScheduler.from_dict` de estado salvo corrupto, `TemporalPopulationRunner.__init__`) | Já existe um `try/except` (`:682-687`): põe `session.live = None`, chama `_recover_population(session, exc)` e **volta a levantar**. É uma rede de *limpeza*, não de *continuação*: a sessão sobrevive como objeto, mas a corrida termina e o erro sobe ao chamador. É o comportamento "morrer com registo" — ver variante V0 no §3. |

### 1.2 Caminho do exemplo 12×12 — `examples/run_a_to_b_population.py` (+ `memory/population_memory.py`)

| # | Sítio (ficheiro:linhas) | O que corre aí | Modos de falha possíveis | Consequência atual |
|---|---|---|---|---|
| E1 | `examples/run_a_to_b_population.py:255-492` — `_make_life` | `acquire` do DB individual; `load_inheritance`; construção de `SemanticMemory` / `LearningMemoryRepository` / `SemanticKnowledgeMemory` sobre o DB individual; `EpisodeRunner`; sanitização de sensores; expansão legada ou com interface do cérebro herdado (`_expand_brain_inputs` → `expand_brain`); mutação; mutação de topologia; `attach_brain`; metadados; cursor de chat | (a) `ValueError` em `acquire` (`population_memory.py:780-800`: indivíduo já com memória ativa; slot existente sem limpeza); (b) `ValueError` em `load_inheritance` (`:895+`: `child_memory` não pertence ao indivíduo ativo); erro de SQLite ao ler `heritage.sqlite3` / DB individual (disco, corrupção, `database is locked`); (c) `ValueError` de `expand_brain` (`evolution/brain_upgrade.py:121-197`: cérebro maior que o destino; contratos de sensores não-prefixo; contrato de ação mudado; extras fora de subsequência; `brain.input_size` ≠ largura da origem — Opção B; expansão sem interfaces sem `allow_legacy_interface`); (d) `ValueError` de `attach_brain` por dimensão (`domain/individual.py:150-153`); (e) falha do mutador de parâmetros/topologia; (f) `sqlite3` ao criar os três repositórios sobre o mesmo DB individual | **Nenhum `try/except` no corpo.** Qualquer falha propaga ao chamador. |
| E2 | `examples/run_a_to_b_population.py:~640` — nascimentos iniciais em `main` | `for _ in range(population_size): active.append(_make_life(...))` — **fora** do `try` do laço (o `try` só começa na linha ~718) | Todos os modos de E1, no arranque | Mata o processo antes da primeira rodada; nenhum artefacto de corrida é escrito (o `log_path` já existe, mas vazio). Um fallback só no laço não cobre este sítio. |
| E3 | `examples/run_a_to_b_population.py:~889-895` — morte → consolidação → nascimento, dentro do laço | `population_memory.consolidate_and_release(...)` (`:889`) e `_make_life(...)` (`:895`), seguidos de `active[index] = replacement` (`:944`) | (a) `KeyError` "Indivíduo não possui memória ativa" em `consolidate_and_release` (`population_memory.py:1175+`); (b) `ValueError` de validação (`generation`, `episode_id`); (c) `sqlite3` na exportação (`_export_for_consolidation`) ou na transação de herança (disco cheio a meio da escrita — a transação protege a atomicidade, mas a exceção propaga); (d) todos os modos de E1 em `_make_life` | O único `except` do laço é `KeyboardInterrupt` (`:1059`). Qualquer exceção mata o processo. **Ordem importa:** a consolidação corre **antes** do nascimento. Se a consolidação falhar, `_make_life` nunca corre e `active[index]` continua a apontar para o episódio morto — o slot fica permanentemente morto (nas rondas seguintes o episódio é ignorado por `status != "running"`), ou seja, a população encolhe em silêncio *mesmo que* o processo sobrevivesse. Se `_make_life` falhar **depois** de a consolidação ter corrido, o conhecimento do morto já está na herança mas o filho nunca nasce — a linhagem perde um ciclo e o slot fica morto na mesma. |
| E4 | `examples/run_a_to_b_population.py:718-1059` — laço principal `while winner is None` | `observe`/`decide`/`step` por indivíduo; deteção de morte; E3; recompensas tardias; relatório a cada 100 rondas; expiração de chat | (a) Tudo o que E3 levantar; (b) exceção em `observe`/`decide`/`step` de um indivíduo (cérebro, sensor, física — **não** é nascimento, mas mata o laço da mesma forma; ver §5, fronteira); (c) `OSError` ao escrever `individual-logs.jsonl` ou o relatório; (d) falha de `_apply_pending_discovery_rewards` / `_archive_collective_chat` | `try` com um único `except KeyboardInterrupt` (`:1059`) e `finally` que fecha o `round_scope`. **Não há `except Exception`.** Uma falha em qualquer indivíduo, em qualquer ronda, termina o experimento inteiro (5.000 rondas por omissão) sem retomar. |
| E5 | `examples/run_a_to_b_population.py:~1062-1075` — fecho (`finally` do laço + consolidação do vencedor) | `consolidate_and_release` do vencedor; escrita de `result.json` | Falha de consolidação/escrita no fecho | Corre depois de o laço terminar (vitória, teto ou interrupção); uma falha aqui perde o artefacto final, mas a corrida já acabou. Não é um sítio de nascimento em curso — regista-se apenas para o desenho do registo de falhas não confundir "falha no fecho" com "falha de nascimento". |
| E6 | `memory/population_memory.py:1175-~1415` — `consolidate_and_release` | Exportação do DB individual; transação idempotente em `heritage.sqlite3` (chave `consolidation_id`) | (a) `KeyError` indivíduo sem memória ativa; (b) `ValueError` validação; (c) `sqlite3.DatabaseError`/`OperationalError` (corrupção, disco cheio, lock — `timeout=30.0` em `_transaction`); (d) erro de `json.loads` de `payload_json` existente (registo corrompido prévio) | Propaga ao chamador (E3). A idempotência por `consolidation_id` torna **seguro voltar a tentar** a consolidação depois de uma falha transitória — o desenho do fallback pode (e deve) aproveitar isto; uma falha definitiva aqui não pode ser "engolida" fingindo que o conhecimento foi consolidado. |
| E7 | `memory/population_memory.py:895-~1170` — `load_inheritance` | Leitura do snapshot vivo do pai + reconciliação com `heritage.sqlite3` | (a) `ValueError` `child_memory` inválida; (b) `sqlite3` na leitura da herança; (c) `json.loads` de evidência corrompida; (d) `KeyError`/`IndexError` em snapshot malformado do pai | Propaga por E1. Uma falha aqui significa "o filho nasce sem herança" — que é exatamente a situação em que um fallback ingénuo ("nasce sem herança") seria tentador e errado sem decisão explícita (ver §3.2, política P4). |

### 1.3 Caminho clássico (barreira de geração) — para contraste, não é o objeto

| # | Sítio | Estado atual | Relevância para o Item 9 |
|---|---|---|---|
| C1 | `evolution/coordinator.py:312-336` — `run_generation` | `run_batch` dentro de `try`; em exceção chama `fail_generation` (regista no `recovery_journal`, `:503-505`) e **volta a levantar** (`TimeoutError` por orçamento incluído). `complete_generation` (`:507+`) chama `breed` (`evolution/breeding.py:61-223`), que levanta `RuntimeError` se a seleção não deixar progenitores (`:85`) e `ValueError` de `attach_brain` por filho — **sem** `try` próprio; a exceção sobe a `run_generation`/`run_generations` e mata a corrida. | É o único caminho com registo estruturado de falha (`fail_generation` + diário de recuperação). Serve de modelo para o registo de auditoria do fallback (§3.4), mas **não** é uma rede de continuação: a geração morre na mesma. |
| C2 | `service/live_run.py:288-330` — `LiveRun.advance` (clássico) | `try` à volta do laço; em `MemoryError` converte para `TimeoutError`; em `Exception` chama `fail_generation`, `abort()` e **volta a levantar**. | Mostra o padrão "morrer com registo + limpeza" já aceite no projeto. O `TemporalLiveRun.advance` (T9) nem sequer tem isto. |
| C3 | `engine/population_runner.py:179-261` — `run_batch` | Só apanha `MemoryError` (com limite rígido) e converte em paragem por orçamento; tudo o resto propaga. `_step_member` (`:344-374`) e `_step_cooperative` (`:245-330`) não têm isolamento por membro: uma exceção em `observe`/`decide`/`step` de **um** indivíduo aborta o `step_all` de **todos**. | Fora do âmbito do nascimento, mas o desenho do fallback tem de decidir explicitamente se a rede cobre só o nascimento ou o `step` inteiro (ver §3.1, variante V3) — porque hoje um `step_all` falhado impede `_observe_finished` de registar as mortes desse tick. |

### 1.4 Sítios adjacentes confirmados como **fora** do mapa de nascimento

- `PopulationRunner._step_member` / `_step_cooperative` (C3): falha de um indivíduo vivo, não de nascimento. Isolamento por membro é outro item, não este.
- `EpisodeRunner.observe/decide/step` em geral: idem.
- `_persist_lifecycle` (T10) é incluído porque corre dentro de `advance` imediatamente após o nascimento e uma falha sua mata uma corrida viva — mas a política para falha de persistência é distinta da de falha de nascimento (§3.2, P7).
- O `success` no temporal (G3, decisão 1) não agenda nascimento nenhum — não há falha de nascimento associada; regista-se apenas que o fallback não deve "resolver" G3 por acidente (ex.: tratar sucesso como morte).

---

## 2. Taxonomia dos modos de falha (o que pode correr mal, por causa)

| Classe | Exemplos (sítios) | Natureza | Frequência esperada |
|---|---|---|---|
| F1. Erro de registo/linhagem (G7) | Nascimento duplicado, pai desconhecido, nascimento inicial sem slot, linhagem desconhecida em `record_death`, `KeyError` em `_lineage_by_member` (T1, T3) | **Estado inconsistente** entre scheduler e população. Quase sempre sintoma de bug ou de estado restaurado corrupto, não de azar. | Rara; se acontecer uma vez, tende a repetir-se. |
| F2. Cérebro incompatível | `expand_brain` recusado (contratos não-prefixo, ação mudada, extras fora de ordem, Opção B), `attach_brain` por dimensão, codec cooperativo por dimensão (T5, E1, C1) | **Sistemática** quando é deriva de contrato (ex.: os grupos A/B1/B2 pré-existentes: 32 vs 44, 25 vs 45). Afeta **todos** os nascimentos com o mesmo contrato, não um só. | Sistemática se for contrato; pontual se for um pai legado isolado (já coberto pelo ramo legado, REGRAS §10.1). |
| F3. Herança | `transfer_inheritance` / `build_inherited_map_records` / `load_inheritance` / `consolidate_and_release` (T5, E1, E6, E7) | Mista: transitória (lock de SQLite, disco) ou estrutural (registo corrompido, snapshot malformado, portão de segredo). | Rara; a estrutural tende a repetir-se para a mesma linhagem. |
| F4. DB / I/O | `sqlite3.OperationalError` / `DatabaseError` (DB individual, herança, chat, coletivo), `OSError` disco cheio, pickle de `_persist_lifecycle` (T5, T10, E1, E6) | **Infraestrutura.** Transitória (lock) ou terminal (disco cheio, corrupção). Continuar sem DB íntegro produz artefactos em que não se pode confiar. | Transitória ocasional; terminal rara mas decisiva. |
| F5. Mutação / topologia | Mutador de parâmetros ou de topologia levanta (T5, E1) | Pontual, por pai (depende do cérebro do pai e da seed). | Rara e por linhagem. |
| F6. Programação / invariante | `AssertionError` (só resta o estreitamento de tipo em `brain_upgrade.py:144`), `TypeError`, `IndexError`, `RuntimeError` inesperado | Bug. Engolir esconde o bug e deixa o estado por definir. | Rara; por definição imprevisível. |
| F7. Validação / segredo / isolamento | Rejeição de banco legado com histórico (F3.17, REGRAS §7), portão semântico de segredo (H-G2/D7), validação de fase (D1/D2) | **Guarda de segurança.** Levantar é o comportamento correto; nunca é "azar". | Só dispara quando a guarda está a fazer o seu trabalho. |
| F8. Recursos / interrupção | `MemoryError`, `KeyboardInterrupt`, `SystemExit`, `BaseException` em geral | O processo está a ser parado ou sem recursos. | — |

**Observação importante sobre F2:** a evidência da suíte mostra que incompatibilidade
de cérebro é o modo de falha **mais provável de ser sistemático** (os grupos
A/B1/B2 são exatamente isto, e reproduzem-se byte-idênticos no base). Qualquer
fallback que "pule o nascimento e siga" sem um disjuntor transforma uma deriva
de contrato — que hoje mata a corrida depressa e alto — numa corrida que
esvazia a população em silêncio e "termina" sem dados. Ver §3.3 (disjuntor).

---

## 3. Desenho do fallback

### 3.1 Onde deve viver o `try/except` — variantes (neutro; nenhuma escolhida)

| Variante | Descrição | Prós | Contras |
|---|---|---|---|
| **V0 — Morrer com registo (estado atual do caminho app; a melhorar)** | Nenhum `try` novo no ciclo. Apenas garantir que **toda** a falha de nascimento deixa um registo de auditoria durável antes de propagar (hoje o temporal nem isso tem — T9 não regista nada; o clássico regista via `fail_generation`). | Zero risco de mascarar bugs; zero mudança de semântica de cadência/coorte/herança; é o comportamento que as decisões G7 ("erro alto, nunca perda silenciosa") já consagraram. | Não resolve o problema enunciado: a corrida continua a morrer a meio e o restart começa do zero. |
| **V1 — Rede estreita: só `_release_current_tick`** | Um `try/except` à volta da chamada a `breed_replacement` (+ `add_member`) dentro de `_release_current_tick` (T1), e o equivalente à volta de `_make_life` em E3. Tudo o resto continua fatal. | Menor blast radius; a semântica do scheduler, da coorte e da cadência fica quase intacta (só a reconciliação de contadores do §4.1 é precisa); fácil de testar; não toca em `step_all` nem na morte. | Não cobre morte mal registada (T3), poda (T6), persistência (T10), construção (T8) nem nascimentos iniciais (E2). Uma falha em `record_death` continua a matar a corrida. |
| **V2 — Redes por fase dentro de `step`** | Três redes separadas em `TemporalPopulationRunner.step`: (a) à volta de `_observe_finished` (política de morte); (b) à volta de `_release_current_tick` (política de nascimento, igual a V1); (c) à volta de `_prune_terminated` (política de poda). O equivalente no exemplo: redes separadas para `consolidate_and_release` e para `_make_life` em E3. | Cada fase tem a sua política e o seu registo; uma falha de poda (que corre depois do nascimento) já não deita fora um nascimento bem-sucedido; a falha de morte pode ser re-tentada no tick seguinte porque `eliminated` só é marcado após sucesso (ver §4.2). | Mais estados de reconciliação (três pontos de falha em vez de um); a ordem das fases passa a fazer parte do contrato; exige definir o que acontece quando a fase (a) falha repetidamente (a morte fica por registar e a reposição por agendar). |
| **V3 — Rede larga: `step` inteiro (+ `advance`)** | Um `try/except` à volta de todo o corpo de `step` (e um à volta de `lifecycle.step()` em `TemporalLiveRun.advance`), com classificação da exceção por fase/tipo para decidir a política. | Um só ponto de captura; cobre T2–T7 e T10 num só lugar; é o único que cobre também falhas de `step_all` se a decisão for cobri-las. | O mais grosso: sem uma taxonomia rigorosa (§3.2) engole falhas de `observe`/`decide`/`step` de indivíduos vivos e mascara bugs (F6); um `step` falhado a meio deixa estado parcial (episódios avançados, mortes registadas, nascimentos por libertar) e a política de "continuar no próximo tick" tem de definir o que é re-tentado e o que não é; interage com `_should_finish`/`completed` (um passo falhado não pode marcar a corrida como terminada). |
| **V4 — Rede no laço do exemplo + rede no `advance` temporal (sem rede no `step`)** | V1 no temporal + redes em E2/E3/E4 no exemplo, sem tocar em `step`. | Cobre os dois caminhos de execução sem redesenhar o `step`; o exemplo e o temporal ficam simétricos. | Deixa T3/T6/T10 por cobrir; no exemplo, a rede no laço (E4) tem o mesmo risco de V3 se for larga demais — tem de ser estreita (só à volta do bloco morte→nascimento, não à volta de `observe`/`decide`/`step`). |

**Ponto comum a V1–V4:** o `except` deve ser `except Exception`, **nunca**
`except BaseException` — `KeyboardInterrupt`, `SystemExit` e `MemoryError`
(neste último caso, manter o tratamento existente de `run_batch`/orçamento;
no temporal, `MemoryError` deve propagar, não ser engolido) ficam de fora.

**Ponto comum a V1–V4:** a rede **não** deve viver em `breed_replacement` /
`_make_life` por dentro (isto é, não apanhar a exceção no sítio onde ela nasce
e devolver um substituto degradado). O nascimento ou sucede por inteiro ou
falha por inteiro; a decisão de política pertence ao chamador do ciclo
(`_release_current_tick` / E3), que é quem conhece o scheduler, a cadência e
a linhagem. Um `try` dentro de `breed_replacement` esconderia do ciclo que o
nascimento falhou e deixaria os contadores do scheduler por reconciliar.

### 3.2 Políticas por tipo de falha — o que fazer com o nascimento que falhou

Políticas candidatas (a aplicar por classe da §2; a escolha final é decisão):

| Política | Descrição | Quando faz sentido | Custo |
|---|---|---|---|
| **P1. Pular e tentar no próximo tick (re-enfileirar)** | O `BirthRequest` volta à fila (novo `sequence`, novo slot de cadência via `_reserve_slot`) com o mesmo `parent_id`; o pai morto fica retido como pai (o `_prune_terminated` já só poda quando há sucessor — o que é precisamente o que permite o retry). | F1 transitória, F3/F4 transitória (lock), F5 pontual. | A linhagem fica com um vivo a menos durante o retry; retries repetidos alongam a retenção do morto (custo G6: o morto fica em `population.members` até o sucessor nascer). Precisa de teto (ver §3.3). |
| **P2. Pular sem substituto (perder a reposição)** | O nascimento falhado é registado e descartado; a linhagem fica com um vivo a menos permanentemente (até outra morte noutra linhagem, que não a repõe). | Falha estrutural por linhagem (F3 estrutural, F5 repetida) quando a linhagem é considerada irrecuperável. | A população encolhe; o invariante `vivos + pendentes = pop` quebra-se (ver §4.1) e tem de ser reconciliado explicitamente; no modo GENERATIONS, a coorte fica com um membro fantasma se os contadores não forem ajustados. |
| **P3. Quarentenar a linhagem** | A linhagem é marcada como falhada (registo durável + `summary()`); nenhuma reposição futura é agendada para ela; as outras linhagens continuam. | Falha estrutural repetida da mesma linhagem (F2 por pai legado isolado, F3 estrutural, F5 repetida) — isola o dano sem matar a corrida. | É um novo estado do scheduler (`quarantined_lineages`) com persistência em `to_dict`/`from_dict` e semântica a definir: a quarentena é permanente ou expira? Conta para o predicado de coorte? Precisa de decisão própria. |
| **P4. Re-tentar com cérebro padrão (cérebro novo, sem herança de cérebro)** | O filho nasce com cérebro aleatório novo (o equivalente temporal de `new_random_lineage` do exemplo) em vez do cérebro mutado do pai. | F2 pontual (um pai cujo cérebro não expande) — é a única política que **salva o nascimento** em vez de o perder. | **A mais delicada.** A herança de mapa/conhecimento (`transfer_inheritance`) pode ainda correr a partir do pai morto — mas se a falha foi na herança (F3), não há o que herdar; se a falha foi no cérebro, herdar o mapa de um pai cujo cérebro foi descartado mistura proveniências. A proveniência tem de registar `birth_reason = fallback_default_brain` (ou equivalente) e a decisão tem de dizer se o mapa viaja ou não. Sem decisão, **não** implementar. |
| **P5. Arquivar o morto e seguir sem substituto** | Variante de P2 com a diferença de que a consolidação/arquivo do morto é garantida antes de descartar a reposição (no exemplo, `consolidate_and_release` corre sempre, mesmo que `_make_life` falhe a seguir). | Quando a prioridade é preservar o conhecimento do morto na herança, mesmo perdendo o substituto. | No temporal, o arquivo do morto (`_prune_terminated`) só acontece quando há sucessor — sem sucessor, o morto fica retido para sempre (ou até a quarentena o libertar); é preciso definir o arquivo sem sucessor. |
| **P6. Matar o processo (fatal, com registo)** | A exceção propaga depois de escrever o registo de falha (V0). | **Sempre** para F7 (segredo/validação/isolamento), F4 terminal (disco cheio, corrupção de DB), F6 (bug) e F2 sistemática (após o disjuntor, §3.3). | É o comportamento atual; perde a corrida. |

**Tabela de política proposta (para decisão — nenhuma linha está escolhida):**

| Classe | P1 retry | P2 skip | P3 quarentena | P4 cérebro padrão | P6 fatal |
|---|---|---|---|---|---|
| F1 registo/linhagem | Só se for transitória e identificada como tal; por omissão, **não** (sintoma de corrupção de estado) | Não — esconde a dessincronização | Possível, com alarme | Não | **Predefinida: fatal com registo** (é o que G7 já decidiu: "erro alto, nunca perda silenciosa") |
| F2 cérebro incompatível | Não (repetir a mesma expansão dá o mesmo erro) | Possível, 1× | Possível após 1 falha | **Única que salva o nascimento** — decidir | Fatal após disjuntor (§3.3) |
| F3 herança | Sim, se transitória (lock) | Possível | Possível se estrutural | Não (sem herança não há mapa) | Fatal se estrutural e repetida |
| F4 DB/I-O transitória | Sim, com teto | Não | Não | Não | — |
| F4 DB/I-O terminal | Não | Não | Não | Não | **Fatal** |
| F5 mutação/topologia | Sim, 1× com outra seed | Possível | Possível se repetida | Possível (cérebro novo evita o mutador) | Fatal se repetida |
| F6 bug | Não | Não | Não | Não | **Fatal** |
| F7 segredo/validação/isolamento | Não | Não | Não | Não | **Fatal, sempre** |
| F8 recursos/interrupção | Não | Não | Não | Não | **Fatal, sempre** (nem sequer apanhar) |

### 3.3 Disjuntor (circuit breaker) — obrigatório em qualquer variante de continuação

Sem disjuntor, V1–V4 convertem uma falha sistemática numa corrida que se
esvazia em silêncio. O desenho tem de incluir, como parâmetro explícito (valores
por decidir):

- **Teto de falhas consecutivas** por linhagem (ex.: N falhas seguidas na mesma
  linhagem → quarentena P3 ou fatal P6) e **teto global** por corrida (ex.: M
  falhas no total, ou M% dos nascimentos tentados → fatal P6 com registo).
- **Janela:** os contadores são por corrida inteira ou por janela deslizante de
  ticks? (Por corrida é mais simples; por janela evita que falhas esparsas
  legítimas ao longo de 5.000 rondas disparem o disjuntor.)
- **Comportamento ao disparar:** fatal com registo (P6) é o predefinido
  proposto; a alternativa (parar de nascer e deixar a corrida terminar com a
  população restante) deixa uma corrida sem nascimentos que "termina" por
  duração — o que é uma forma silenciosa de P2 em massa e deve ser rejeitada
  salvo decisão explícita.
- **Contadores no `summary()`/`to_dict()`:** `failed_births`, `failed_births_by_lineage`,
  `quarantined_lineages`, `circuit_breaker_tripped` — para a app e os artefactos
  mostrarem que houve falhas, mesmo que a corrida tenha continuado.

### 3.4 O que NUNCA pode ser engolido silenciosamente

1. **Segredo de B** — qualquer falha nos portões de segredo (H-G2/D7:
   `_secret_semantic_cells`, `_payload_cell_is_secret`, `build_inherited_map_records`
   a excluir células secretas, semeadura de B validado): se o portão falhar, o
   nascimento não pode prosseguir "sem o portão". Fatal.
2. **Falha de validação** — `expand_brain` Opção B (cérebro declarado
   não-conforme), validação de fase (D1/D2), validação de `ExperimentDuration` /
   `BirthScheduler` (`__post_init__`): são guardas, não azar. Fatal (ou P4
   apenas para o caso legado já coberto por REGRAS §10.1, nunca para o caso
   declarado).
3. **Corrupção / isolamento de DB** — `sqlite3.DatabaseError`, rejeição F3.17
   (banco com histórico a ser adotado, REGRAS §7), `heritage.sqlite3`
   ilegível: continuar produziria artefactos em que não se pode confiar. Fatal.
4. **Disco cheio / falha de escrita durável** — inclui falha de
   `_persist_lifecycle` por `OSError` (T10): sem persistência, o estado
   restaurável fica obsoleto e o backup parcial (§5) deixa de refletir a
   corrida. Fatal (ou, no mínimo, corrida marcada como degradada e sem
   retoma — decidir).
5. **Erros de registo/linhagem (F1)** — por omissão, fatal (G7). Uma
   dessincronização scheduler↔população engolida propaga-se a todos os
   nascimentos seguintes da linhagem.
6. **Bugs (F6)** — `AssertionError`, `TypeError`, `IndexError` inesperado:
   fatal. Engolir transforma um bug local num viés silencioso na seleção.
7. **Interrupção / recursos (F8)** — nunca apanhar `BaseException`.
8. **Falha na escrita do próprio registo de auditoria** — se o registo de
   falha não puder ser escrito, a falha original não pode ser "resolvida"
   por skip/retry: sem registo, o skip é silêncio. Fatal (ou, no mínimo,
   o skip é proibido nesse tick e a exceção original propaga).

### 3.5 O que deve ser registado (log / arquivo de nascimento falho)

**Formato proposto (para decisão):** um ficheiro append-only por corrida,
durável, fora de `/tmp` (REGRAS §6):

- Temporal/app: `runs/<experiment_id>/run_logs/birth-failures.jsonl`
  (ou o diretório de artefactos do experimento, ao lado do `lifecycle-state.json`).
- Exemplo 12×12: `<output>/birth-failures.jsonl`, ao lado de
  `individual-logs.jsonl`.

**Conteúdo mínimo por registo** (uma linha JSON por tentativa falhada):

| Campo | Conteúdo |
|---|---|
| `tick` / `population_round` | Tick global (temporal) ou ronda (exemplo) da tentativa |
| `lineage_root`, `parent_id`, `member_id` tentado | Identidade da linhagem e do nascimento |
| `birth_sequence` | Sequência do scheduler (rastreabilidade) |
| `exception_type`, `exception_message` | Tipo + `str(exc)` **sanitizado** (ver abaixo) |
| `phase` | `observe_finished` / `release` / `prune` / `persist` / `consolidate` / `make_life` / `init` |
| `policy_applied` | `retry` / `skip` / `quarantine` / `default_brain` / `fatal` (+ `retry_count`, `next_scheduled_tick` se retry) |
| `seed_used` | Seed do nascimento tentado (reprodutibilidade, seed 7 fixa no resto) |
| `scheduler_state` | `pending`, `live_by_generation`, `live_by_lineage` (resumo, não o scheduler inteiro) |
| `legacy_expansion` | Se aplicável (proveniência do cérebro) |

**Regra de sanitização do registo:** o registo **nunca** inclui pesos,
mapas, trajetórias, `payload`s de conhecimento, chaves `spatial-cell` nem
qualquer coordenada — só o tipo da exceção e a mensagem. As mensagens
atuais (`brain_upgrade`, `attach_brain`) carregam só dimensões, mas nada
garante isso para exceções futuras; o desenho deve passar a mensagem por
um sanitizador (ou, mais conservador, registar só `exception_type` +
um resumo enumerado da causa). Em particular, **nenhuma mensagem de
exceção pode vazar B**: se a exceção nascer num portão de segredo, o
registo guarda só o facto ("secret gate failed") e não o conteúdo.

**Além do ficheiro:** os contadores de falhas entram em `summary()` /
`to_dict()` do runner e do scheduler (`failed_births`, quarentenas,
disjuntor), para a app os mostrar e para os artefactos finais os incluírem.
O `birth` bem-sucedido já é registado em `individual-logs.jsonl` (exemplo)
e em `scheduler.born` (temporal); o registo de falha é o complemento, não
um substituto.

---

## 4. Interação com cadência, coorte e 2db+x

### 4.1 Cadência de 5 ticks (REGRAS §8.3) — o relógio não pode ser furado pelo fallback

- **Retry (P1) tem de passar por `_reserve_slot`.** Um nascimento falhado
  não pode ser re-tentado "já no próximo tick": o re-enfileiramento pede
  `tick_da_falha + birth_interval` e o relógio `next_birth_tick` avança
  (`scheduled + birth_interval`), exatamente como uma morte. Re-tentar
  imediatamente violaria §8.3 e re-aglomeraria nascimentos (e, por arrasto,
  mortes e escritas na herança — que é o que a cadência existe para evitar).
- **Skip (P2) consome o slot.** O `BirthRequest` falhado já reservou um slot;
  descartá-lo não devolve o slot ao relógio — o próximo nascimento continua
  a ≥ 5 ticks do anterior. "Devolver" o slot seria furar a cadência por
  outra via.
- **O relógio de cadência é estado do scheduler** (`next_birth_tick`,
  `pending`, `next_sequence`): qualquer política que re-enfileire tem de o
  fazer **através** de `record_death`-equivalente/`_reserve_slot`, nunca por
  `pending.append` direto (que saltaria o relógio e a sequência).
- **Durante o dreno final (G2, decisão 2 pendente), re-enfileirar é proibido.**
  `_should_finish` exige `not scheduler.pending`; um retry durante o dreno
  volta a encher a fila e a corrida nunca termina — o fallback reintroduziria
  o G2 por outra porta. Política proposta para o dreno: só P2/P3/P5 (skip ou
  quarentena), nunca P1/P4. Isto tem de ficar explícito no desenho, porque
  é o ponto onde o fallback e a decisão 2 se tocam.

### 4.2 Predicado de coorte (investigação da coorte travada, §4) — o fantasma

O problema central de reconciliação: `release()`/`record_birth` **consomem
o pedido e incrementam os contadores antes** de `breed_replacement` correr.
Se o nascimento falhar depois disso, o scheduler acredita que existe um vivo
que nunca nasceu:

- `live_by_generation[g]` fica +1 (fantasma) e `live_by_lineage[linhagem]`
  fica +1; `born` regista um nascimento sem membro; `_lineage_by_member`
  **não** regista o membro (o registo só acontece após `breed_replacement`
  retornar), por isso uma morte futura desse "membro" nunca chega a
  `_observe_finished` — o fantasma nunca morre e nunca é podado.
- Consequência para o predicado de coorte (que já é inalcançável para
  pop ≥ 2): com um fantasma, `live_by_generation[g] == 0` fica ainda mais
  inalcançável, e para **pop = 1** — o único caso em que a coorte hoje
  avança — um único nascimento falhado com skip **trava a coorte para
  sempre** (o fantasma ocupa o lugar do vivo). Ou seja, o fallback, se não
  reconciliar os contadores, cria um travamento novo onde hoje não há nenhum.
- **Reconciliação obrigatória em qualquer política de continuação:** ao
  descartar um nascimento falhado (P2/P3) ou ao re-enfileirar (P1), os
  contadores têm de ser ajustados explicitamente — ou decrementando
  `live_by_generation`/`live_by_lineage` e removendo o registo de `born`
  (o que é uma mutação do scheduler fora dos seus métodos atuais e precisa
  de um método próprio, ex.: `record_birth_failure`), ou marcando o
  fantasma como morto sem reposição (o que contamina `deaths` com uma morte
  que não aconteceu). Nenhuma das duas é "grátis": a primeira mexe no
  scheduler, a segunda mente nos dados. **É decisão.**
- **Interação com a decisão de coorte pendente:** o predicado de conclusão
  ("o que é uma coorte completa") ainda não foi decidido (Opções 1–5 da
  investigação). O desenho do fallback **não deve cristalizar** uma
  semântica de coorte: deve declarar a sua hipótese (ex.: "o fantasma conta
  como vivo até reconciliação explícita") e ser revisto quando a decisão de
  coorte chegar. Em particular, a Opção 1 (fechar por mortes acumuladas)
  é a menos sensível a fantasmas (conta mortes, não vivos); a Opção 2
  (congelar a coorte) é a mais sensível (um fantasma retém a coorte).
- **Sucesso (G3, decisão 1):** o fallback não toca no sucesso — um membro
  com `status == "success"` continua sem `record_death` e sem reposição.
  Se a decisão 1 vier a contar o sucesso como morte, o fallback herda essa
  semântica sem alteração própria.

### 4.3 Arquitetura 2db+x (REGRAS §8.1/§8.2) — o que contamina e o que não contamina

- **O nascimento falhado NÃO contamina o banco de herança.** No temporal,
  `transfer_inheritance` só lê o pai e escreve nas estruturas **em memória**
  do filho; a herança durável só é escrita em `consolidate_and_release`, na
  morte. Um filho descartado a meio não escreveu nada na herança. No
  exemplo, `load_inheritance` só lê. **Isto é uma garantia do desenho atual
  e o fallback deve preservá-la:** nenhuma política pode escrever na herança
  em nome de um nascimento falhado (ex.: "consolidar parcialmente o filho"
  é proibido).
- **O banco de chat também não é contaminado.** O filho herda o cursor de
  chat do pai por cópia de um inteiro (`_collective_message_cursor`) e as
  referências de dedup/aceite; nada é publicado no chat durante o nascimento
  (a publicação só acontece em `decide`/`step`, em vida). Um nascimento
  falhado não publicou nada e não avançou nenhum cursor.
- **O DB individual é o ponto frágil.** No temporal, o DB individual do filho
  (`<member_id>.sqlite3`) é criado **antes** de `attach_brain` e da herança
  (T5): uma falha tardia deixa um ficheiro órfão. No exemplo, `acquire`
  cria o slot antes de `load_inheritance`. Consequências: (a) o slot/ficheiro
  órfão tem de ser libertado ou reutilizado explicitamente — `acquire`
  levanta `RuntimeError` se o ficheiro do slot existir sem confirmação de
  limpeza, por isso um retry ingénuo com o mesmo `member_id` pode falhar
  por causa do órfão da tentativa anterior; (b) um retry com **novo**
  `member_id` deixa o órfão para trás (lixo durável que cresce a cada falha);
  (c) a política tem de dizer quem limpa o órfão e quando (no `except`, no
  próximo nascimento, ou nunca — com registo). **Nenhuma política pode
  reutilizar um DB individual parcialmente escrito sem o validar ou apagar.**
- **Sem consulta por tick, sem fila (§8.2):** o fallback não pode introduzir
  polling ao banco geral nem uma fila de mensagens. O re-enfileiramento de
  P1 usa a fila **existente** do scheduler (`BirthScheduler.pending`) — que
  é fila de nascimentos, não fila de mensagens — e não cria nenhuma outra.
  Um desenho que enfileirasse "tentativas de nascimento" numa estrutura
  nova, fora do scheduler, violaria o espírito de §8.2 e duplicaria a
  semântica de `pending`.
- **Fonte de verdade:** os bancos fixos continuam a ser a fonte de verdade;
  o registo de falhas (§3.5) é um artefacto de auditoria, não uma fonte de
  verdade — nunca deve ser lido pelo ciclo para decidir nascimentos.

### 4.4 O nascimento pulado contamina a herança? (resposta direta)

- **Não, se o filho for descartado por inteiro** (é o que V1–V4 propõem): a
  herança do pai continua intacta no pai (que fica retido até haver sucessor)
  e na herança durável; o próximo filho da mesma linhagem volta a herdar do
  mesmo pai. A única "contaminação" é **por omissão**: a linhagem perde um
  ciclo de vida (o filho que não nasceu não viveu, não descobriu, não
  consolidou nada na morte — o conhecimento que ele produziria não existe).
- **Sim, se P4 (cérebro padrão) herdar o mapa do pai:** aí o filho nasce com
  conhecimento de um pai cujo cérebro foi descartado — a proveniência
  (`legacy_expansion` / `lineage_inheritance`) tem de distinguir este caso,
  ou a genealogia mente. É por isso que P4 precisa de decisão própria.
- **No exemplo, sim, por outra via:** se `consolidate_and_release` falhar
  (E3), o conhecimento do morto **não** chega à herança — e se o filho
  nascer na mesma (política ingénua "nasce sem herança"), nasce sem o
  conhecimento que deveria ter. A política para falha de consolidação tem
  de ser decidida em separado da política para falha de nascimento: as
  opções são (a) fatal, (b) re-tentar a consolidação (é idempotente por
  `consolidation_id` — seguro), (c) nascer sem essa herança com registo
  explícito. A opção (b) é a única que não perde dados nem mata a corrida;
  a opção (c) é a que mais contamina silenciosamente a linhagem seguinte.

---

## 5. Retomada — o que o fallback muda e o que não muda

- **O que muda:** hoje, um crash por exceção mata a corrida e o restart
  começa do zero; com um fallback de continuação (V1–V4), as falhas
  cobertas pelas políticas **deixam de matar a corrida** — a corrida
  continua degradada (população menor, linhagem em quarentena, ou filho com
  cérebro padrão) em vez de parar. O número de corridas perdidas por
  exceções de nascimento cai para as falhas classificadas como fatais (§3.2).
- **O que NÃO muda:** o fallback **não** é retoma. Se o processo morrer
  (falha fatal, `KeyboardInterrupt`, a VM reiniciar, `MemoryError`), o
  restart continua a começar do zero: o backup existente (hook
  `nlg-12x12-backup`, snapshots a cada 10 gerações) **preserva dados
  parciais mas não retoma a corrida** — facto já estabelecido e não alterado
  por este item. A retoma completa (re-hidratar scheduler + população +
  bancos a partir do `lifecycle-state.json` / artefactos e continuar) é
  **outro escopo** e fica marcada como fora de escopo aqui.
- **Interação parcial que fica registada:** o fallback **reduz a pressão**
  sobre a retoma (menos corridas morrem), mas **aumenta a exigência** sobre
  o estado persistido: um estado salvo a meio de um fallback (ex.: linhagem
  em quarentena, contadores reconciliados, registo de falhas) tem de ser
  restaurável por `BirthScheduler.from_dict` + `TemporalPopulationRunner`
  com `restored_state` — hoje o `to_dict`/`from_dict` do scheduler **não**
  inclui quarentenas nem contadores de falhas, por isso, se a retoma vier a
  ser implementada, o estado do fallback tem de lá entrar. É um requisito
  de compatibilidade futura, não uma implementação de retoma.
- **Persistência a cada passo (T10):** o fallback não deve tornar a
  persistência opcional. Se `_persist_lifecycle` falhar, a corrida em
  memória pode continuar mas o estado restaurável fica obsoleto — e, sem
  retoma, isso significa que um crash posterior perde mais do que perderia.
  A política para falha de persistência (P7) é decidir em separado: fatal
  (predefinido proposto) ou continuar marcado como degradado.

---

## 6. O que é implementável sem decisão

**Resposta direta: praticamente nada que mude comportamento.**

- **O fallback em si (qualquer `try/except` que altere o controlo do ciclo)
  exige decisão de Alexandre:** variante (V0–V4), políticas por classe
  (§3.2, incluindo P4), tetos do disjuntor (§3.3), formato e localização do
  registo (§3.5), reconciliação de contadores (§4.2) e política de
  consolidação falhada (§4.4). Nenhum destes pontos pode ser "preenchido"
  por omissão sem escolher.
- **Implementável sem decisão (preparação, sem mudança de comportamento):**
  1. **Testes de caracterização** — testes que provam o comportamento atual
     (uma falha injetada no nascimento mata o processo/corrida) e fixam a
     taxonomia da §2. Não mudam código de produção e dão a rede de segurança
     para a implementação futura. Ver §7.
  2. **Esquema do registo de falhas** (§3.5) como documento/formato — sem o
     escrever em produção.
  3. **V0 parcial — registo antes de morrer:** garantir que uma falha de
     nascimento no temporal deixa um registo durável antes de propagar (hoje
     nem isso existe — T9). Isto é uma melhoria de auditoria, não de
     continuação, e é o candidato mais próximo de "implementável sem decisão"
     — mas mesmo aqui há uma escolha (onde vive o ficheiro, §3.5), por isso
     fica registado como **provavelmente implementável sem decisão, a
     confirmar por Alexandre**, e não como facto.
- **Não implementável sem decisão:** qualquer retry/skip/quarentena/cérebro
  padrão, qualquer disjuntor, qualquer reconciliação de contadores, qualquer
  limpeza de DB individual órfão.

---

## 7. Testes necessários para validar a futura implementação

Cada teste deve existir **antes** ou **com** a implementação; nenhum teste
pode enfraquecer uma guarda existente (G7, F3.17, Opção B, D3).

### 7.1 Testes de comportamento do fallback (por política)

| # | Teste | O que prova |
|---|---|---|
| T-F1 | Injetar `ValueError` em `breed_replacement` (breeder mock que levanta) durante `TemporalPopulationRunner.step` | O ciclo continua no tick seguinte; a população não fica com o slot morto para sempre; o registo de falha foi escrito com `phase=release`, `policy_applied` e contadores do scheduler. |
| T-F2 | Injetar falha em `record_death` (linhagem desconhecida) em `_observe_finished` | Conforme a política decidida: ou a morte é re-observada no tick seguinte (porque `eliminated` só é marcado após sucesso) ou o processo morre com registo — e nunca fica num estado intermédio silencioso. |
| T-F3 | Injetar nascimento duplicado (`ValueError`, G7) em `_release_current_tick` | A guarda G7 continua a levantar alto quando a política é fatal; se a política for quarentena, a linhagem é quarentenada **com registo** e as outras continuam. |
| T-F4 | Injetar `LookupError` de `record_birth` (chamada fora de ordem) | O comportamento definido para T4 — e prova que a via normal (`advance`) nunca o dispara. |
| T-F5 | Injetar falha em `_prune_terminated` (ex.: `score_tracker` inconsistente) | O nascimento bem-sucedido do mesmo tick não se perde por causa da poda. |
| T-F6 | Injetar falha em `_make_life` no exemplo (morte → consolidação OK → nascimento falha) | O slot não fica permanentemente morto sem registo; a consolidação do morto não se perde; o `active[index]` tem o comportamento decidido. |
| T-F7 | Injetar falha em `consolidate_and_release` no exemplo | A política decidida para consolidação falhada (§4.4): re-tentativa idempotente, ou fatal com registo — nunca "nasce sem herança" em silêncio. |
| T-F8 | Injetar falha no nascimento inicial (construção do runner / arranque do exemplo) | O comportamento decidido para T8/E2: arranque falha alto com registo, ou arranca degradado — e nunca arranca com população parcial sem registo. |
| T-F9 | Injetar falha em `_persist_lifecycle` (pickle / escrita) após um `step` bem-sucedido | A corrida em memória sobrevive ou morre conforme a política P7 decidida; o estado restaurável não fica corrompido (o `finally` restaura os campos). |

### 7.2 Testes negativos — o que NÃO pode ser engolido

| # | Teste | O que prova |
|---|---|---|
| T-N1 | Injetar `ValueError` de `expand_brain` Opção B (cérebro declarado não-conforme) | O processo **morre** (fatal) com registo; nenhum filho nasce com esse cérebro. |
| T-N2 | Injetar falha no portão de segredo (`_secret_semantic_cells` / filtro de herança) | O processo **morre**; nenhum filho nasce sem o portão. |
| T-N3 | Injetar rejeição F3.17 (banco legado com histórico) | O processo **morre**; o banco original fica intacto. |
| T-N4 | Injetar `sqlite3.DatabaseError` (corrupção) no DB individual / herança | O processo **morre** com registo; nenhum skip/retry acontece. |
| T-N5 | Injetar `KeyboardInterrupt` / `MemoryError` durante o nascimento | Propagam sempre; o fallback nunca os apanha (`except Exception`, nunca `BaseException`). |
| T-N6 | Injetar falha sistemática de cérebro (todos os pais com dimensão errada — o caso 32 vs 44) | O disjuntor dispara: a corrida **morre alto** após o teto, em vez de esvaziar a população em silêncio. |

### 7.3 Testes de invariantes (cadência, coorte, 2db+x, determinismo)

| # | Teste | O que prova |
|---|---|---|
| T-I1 | Falha + retry (P1) com mortes em rajada | O próximo nascimento bem-sucedido está a ≥ `birth_interval` (5) ticks do anterior — a cadência não é furada pelo retry. |
| T-I2 | Falha + skip (P2) com pop = 1 | A coorte **não** fica travada pelo fantasma: `live_by_generation` foi reconciliado e a coorte completa como antes (o caso que hoje funciona não pode regressar). |
| T-I3 | Falha + skip/quarentena, pop ≥ 2 | O invariante `vivos + pendentes = pop` (por geração corrente) mantém-se **ou** a divergência é explícita e registada (população efetiva < pop com justificação). |
| T-I4 | Falha durante o dreno final (duração atingida, fila por drenar) | Nenhum retry re-enfileira durante o dreno; a corrida termina (G2 não regressa pelo fallback). |
| T-I5 | Falha de nascimento, depois inspecionar `heritage.sqlite3` (hash/conteúdo) | O banco de herança está **idêntico** a antes da tentativa — o nascimento falhado não escreveu nada. |
| T-I6 | Falha de nascimento, depois listar DBs individuais | Nenhum ficheiro `<member_id>.sqlite3` órfão fica para trás sem registo — ou foi limpo, ou foi reutilizado com validação, e o comportamento está registado. |
| T-I7 | Falha de nascimento, depois `to_dict` → `from_dict` → retoma do scheduler | O estado do fallback (quarentenas, contadores de falhas) sobrevive à serialização — ou está documentado que não sobrevive e porquê. |
| T-I8 | Mesma seed (7) + mesma falha injetada, duas corridas | A sequência de registos de falha e de nascimentos é **idêntica** — o fallback não introduz não-determinismo (a seed do retry, se existir, é derivada deterministicamente). |
| T-I9 | Falha de nascimento com `spatial_chat_decision` / `individual_learning` ligados | O filho seguinte (retry ou próxima linhagem) continua com a mesma fiação de chat/política de vida (G1 não regressa pelo fallback). |

### 7.4 Testes de caracterização (implementáveis já, sem decisão)

- Provar que hoje uma falha injetada em `breed_replacement` / `_make_life`
  mata o processo (o teste falha quando o fallback existir — é o ponto de
  partida, não o destino).
- Provar que hoje `TemporalLiveRun.advance` não regista a falha em lado
  nenhum (T9) — o teste fixa o comportamento atual para a futura V0.
- Provar que hoje um `BirthRequest` consumido por `release()` não volta à
  fila se `breed_replacement` falhar (o fantasma da §4.2 existe e é
  observável via `scheduler.born` vs `population.members`).

---

## 8. Decisões que este documento deixa a Alexandre (resumo)

1. **Variante de colocação da rede:** V0 (morrer com registo) vs V1 (só
   nascimento) vs V2 (por fase) vs V3 (step inteiro) vs V4 (laço do exemplo +
   advance temporal).
2. **Políticas por classe** (§3.2): em particular P4 (cérebro padrão — sim ou
   não, e com mapa ou sem mapa) e a política para consolidação falhada (§4.4).
3. **Disjuntor:** tetos por linhagem e global, janela, comportamento ao
   disparar (§3.3).
4. **Reconciliação de contadores:** como se desfaz o fantasma (§4.2) —
   método próprio no scheduler vs morte marcada.
5. **Registo de falhas:** localização, formato, sanitização (§3.5).
6. **Falha de persistência (P7):** fatal ou degradado.
7. **Quarentena (P3):** existe? Permanente ou temporária? Conta para a coorte?
8. **Confirmação de V0 parcial:** o registo-antes-de-morrer no temporal pode
   avançar sem as outras decisões?

## 9. Estado do repositório e encerramento

- HEAD inicial e final: `ba314e41` (confirmar com `git log -1`).
- Nenhuma alteração funcional, nenhum teste alterado, `REGRAS_DO_PROJETO.md`
  intocado. Só este documento foi acrescentado.
- Nenhuma das decisões pendentes (1–8, coorte, G2/G3, H-G3/D8, C-B1/C-B2,
  H-G5/H-G6/H-G7/D4/D9, C-B11) foi executada; nenhuma opção deste documento
  foi escolhida.
- **Próxima ação: aguardar a decisão de Alexandre** (§8). Sem ela, qualquer
  exceção no nascimento continua a matar a corrida no meio, sem retomar.
