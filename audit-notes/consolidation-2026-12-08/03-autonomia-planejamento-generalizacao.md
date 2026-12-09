# Auditoria comparativa — Frente 3: autonomia, planejamento, generalização e isolamento de experimentos

**Projeto:** NeuralLinkGame — https://github.com/Kyra2214/NeuralLinkGame
**Data:** 2026-12-08
**Frente:** 3 de 5 (auditoria comparativa main × branch de correção)
**Natureza:** somente leitura. Nenhum arquivo do repositório foi alterado, nenhum commit/push/PR/merge foi feito, nenhum banco ou experimento foi modificado. Testes foram executados apenas em worktree temporária em `/tmp/nlg-front3` (cópia descartável da branch de correção) e em `/tmp/nlg-main` (cópia da main) para as sondas.

## Bases verificadas

| Base | SHA exato |
|---|---|
| `main` (`origin/main`) | `962c421b2da03fb994c10b5ba52314ceb73327d3` — "Corrige nascimentos escalonados que nunca viravam membros ativos (#23)", 2026-12-07 |
| Correção (`origin/fix/key-door-chat-stall-audit-2026-12-07`) | `004c4e9ad8809b310c0f0f83f2809af37a9927cb` — "Restore complete audit master plan", 2026-12-08 |
| Auditoria anterior (só referência) | `origin/audit/independent-2026-12-08`, PR #24 |

**Diff main→correção:** 133 arquivos, +11.354/−162 linhas, 80 commits à frente. **Nenhum desses 80 commits toca** `evolution/exploration.py`, `engine/individual_planning.py`, `evolution/planning.py`, `curriculum/novel.py`, `curriculum/generalization.py`, `curriculum/assessment.py`, `domain/brain.py`, `memory/decision.py` ou `memory/semantic_knowledge.py` (diff 0 em todos — verificado por `git diff`). Isso, por si só, já delimita o veredito desta frente: tudo o que depende desses arquivos não mudou.

**Método.** Leitura do relatório da primeira auditoria (`~/workspace/auditoria-neurallinkgame-2026-12-08/RELATORIO-FINAL-AUDITORIA-INDEPENDENTE.md` e `01–05`), do MASTER-PLAN na branch de correção e dos `audit-update-*` pertinentes; comparação de código com `git show origin/<branch>:<path>` e `git diff origin/main...origin/fix/key-door-chat-stall-audit-2026-12-07` arquivo a arquivo; verificação de fluxo de execução (não só nomes de módulos); execução de testes em worktree temporária; duas sondas executadas (ver §2). Cada achado traz arquivo+função+linha nos dois lados.

## 1. Resumo das classificações

| # | Achado da primeira auditoria | Classificação | Resumo em uma frase |
|---|---|---|---|
| F3.1 | Inv. 7 / A14 — pressão −10 pune exploração válida para o indivíduo | **PENDENTE** | `exploration.py` byte-idêntico; exploração válida só adia a cobrança, o relógio global nunca é zerado por ela — e o teste da branch consagra esse comportamento |
| F3.2 | A15 — descoberta global perto da origem reduz o intervalo a 1 passo e −10 passa a ser cobrado a cada tick | **NÃO APLICÁVEL** | Já estava corrigido na main antes da branch (commit `b8936f1d`, 2026-12-06); a primeira auditoria repetiu um achado da base antiga do módulo 04 sem revalidar na ponta da main |
| F3.3 | A16 — 10 passos imóveis com D9 geram −1 e −50 no mesmo tick (−51) | **NÃO APLICÁVEL** | Guarda anti-duplicação já existia na main (`b8936f1d`); sonda executada nas duas branches: só −1 no tick 10, nenhum tick com −51 |
| F3.4 | A17 — microdeslocamento de 2e-6/passo zera o contador de inatividade | **NÃO APLICÁVEL** | O limiar atual é `distance < 1e-4` nas duas branches; deslocamento de 2e-6 conta como parado |
| F3.5 | Inv. 7 (núcleo) — −50 por inatividade pune espera/observação e comando bloqueado | **PENDENTE** | Código intacto nas duas branches; `relevant_interaction` cobre só 4 eventos; `minimum_score = −30` continua matando o indivíduo com um único −50; teste consagra o comportamento |
| F3.6 | Planejamento e autonomia — `IndividualPlanner` é avaliador de movimento, não planejador | **PENDENTE** | Arquivos de planejamento com diff 0; sem busca, decomposição, pré-condição/efeito ou revisão por evidência; `contextual_planning_enabled=False` por padrão; Fase 4 não iniciada |
| F3.7 | Objetivos intermediários / agenda — `ObjectiveSystem` ativa e reivindica objetivos por regra, sem escolha neural | **PENDENTE** | Único diff em `engine/objectives.py` são tags `AccessClass.MISSION_SECRET`; ativação automática e claim sem negociação continuam; Fase 4 não iniciada |
| F3.8 | B define caminho/ritmo/prioridades — currículo e executor A→B impõem a missão | **PENDENTE** | `curriculum/` (exceto `skills.py`) com diff 0; `novel.py` exige fase-fonte com início, chegada e obstáculo; não há evidência de missão desconhecida |
| F3.9a | Transferência — avaliação de compatibilidade agora usa contratos semânticos | **PARCIAL** | `skills.py` (`732fd2ae`) compara `InterfaceContract` quando os perfis os declaram; sem contratos, volta a comparar nomes — e o contrato não prova comportamento |
| F3.9b | Transferência/generalização comportamental — 0 testes comportamentais | **PENDENTE** | Testes de generalização/transferência com diff 0 (3+1+4 testes, todos estruturais); `audit-update-generalization-*` confirma: "não há demonstração de transferência neural efetiva" |
| F3.10 | Aprendizagem em vida / plasticidade do cérebro | **PENDENTE** | `domain/brain.py` com diff 0; MLP feedforward, pesos imutáveis dentro da vida; nenhuma fase muda isso |
| F3.11 | Ciclo de hipóteses / experimentação autônoma / causalidade | **PENDENTE** | Não existe tipo, módulo ou ciclo de hipótese; único vestígio é `hypothesize_tool_material()`; `audit-update-*` de hipóteses/curiosidade são inventários, não implementações |
| F3.12 | Isolamento entre experimentos (inv. 3) — namespace de experimento | **PARCIAL** | Namespace real e testado nas memórias gerenciadas (`experiment_namespace.py`, `2e9467c1`); mas `experiment_id=None` é permitido em toda parte e os episódios do executor A→B e do rebind de fase não recebem o id |
| F3.13 | Receber ≠ aceitar ≠ usar — ciclo de aceitação de conhecimento (inv. 5/6, A19) | **PARCIAL** | Aceite semântico explícito existe e é testado, mas só é chamado por testes, nunca pelo fluxo real; `transition-evidence` recebido continua sendo gravado automaticamente na memória individual, sem aceite |
| F3.14 | Cooperação — payload cooperativo com contrato semântico (módulo 00-30) | **PARCIAL** | Contrato real (`10c121dd`): versão/largura/semântica verificadas, rejeição de contrato incompatível, 84 testes; mas o payload continua sendo um vetor numérico sem significado, destinatário, confirmação ou estado de compreensão |
| F3.15 | Replay de memória substitui a decisão neural (inv. 4/6) | **PENDENTE** | `decide()` e `memory/decision.py` com diff 0 (só campos de proveniência adicionados); o mecanismo de substituição continua intacto — está apenas desligado nos fluxos de produção, como já estava na main |
| F3.16 | Bloqueios que desativam sem resolver (paliativos) | **PENDENTE** (padrão) | A branch não introduziu novos desligamentos, mas também não removeu nenhum: `spatial_chat_decision_enabled=False`, `contextual_planning_enabled=False`, replay com policy `None` continuam sendo a forma como os riscos são "contidos" |

**Regressão encontrada:** F3.17 — bypass de adoção retroativa de namespace no `CoreService` (`allow_legacy_namespace_adoption=True`), introduzido pela branch (`c85e087d`): a regra "banco legado com histórico não pode receber `experiment_id` retroativamente" é aplicada em `CollectiveMemory`/`PopulationMemoryManager`, mas explicitamente dispensada para o `WorldKnowledgeMemory` do fluxo gerenciado. Ver §7.

**Correção à primeira auditoria:** F3.2, F3.3 e F3.4 mostram que a primeira auditoria transportou três achados do módulo 04 (base `8b27be2d`, 2026-12-06) para a ponta da main sem revalidá-los — o commit `b8936f1d` ("fix: address phase 2 exploration and semantic findings", 2026-12-06, ancestral da main) já os havia corrigido na main antes da branch de correção. O mérito não é da branch; o erro de diagnóstico é da primeira auditoria. Ver §3.4.

## 2. Testes executados nesta frente (não apenas lidos)

Worktree temporária `/tmp/nlg-front3` (branch de correção, detached `004c4e9a`), venv `/tmp/nlg-cmp-venv` (pytest 9.2.0), `PYTHONPATH=/tmp/nlg-front3/src`:

```
94 passed in 3.42s
tests/test_penalty_regime.py, test_phase2_exploration_penalties_semantic.py,
test_exploration_pressure.py, test_collective_memory_boundaries.py,
test_cooperative_payload_contract.py, test_episode_collective_queries.py,
test_generalization_evaluation.py, test_skill_transfer_matrix.py,
test_curriculum_generalization_detector.py, test_semantic_knowledge.py,
test_collective_chat.py
```

**Sonda A16 (executada nas duas branches).** `EpisodeRunner` com fase `create_single_goal_400_phase()`, agente imóvel, `contextual_planning_enabled=True`, 15 passos:

- Branch: tick 10 → único evento `('aimless_repetition', -1)`; score final −1; **nenhum tick com −51**.
- Main (`/tmp/nlg-main`, `962c421b`): resultado idêntico — tick 10 → só `aimless_repetition −1`, score −1, nenhum −51.

A sonda também revelou um efeito colateral da guarda (ver F3.3): depois do primeiro D9, o −50 fica suprimido por todo o restante do período imóvel, porque `_stationary_penalty_applied` só é zerado por movimento ou interação relevante.

**O que NÃO foi executado:** suíte completa (2.342 testes alegados), nenhum experimento de população, nenhum treino, nenhum teste de transferência comportamental — porque não existe teste desse tipo para executar (F3.9b). Os números "passed" dos módulos 00-x são alegações dos próprios módulos; os 94 acima foram executados por esta frente.

## 3. Liberdade de exploração — penalidades e pressão

### F3.1 — A14: pressão −10 pune exploração válida para o indivíduo — PENDENTE

**Arquivo/função.**
- Main: `src/neural_link_game/evolution/exploration.py`, `ExplorationPressureTracker.advance()` (linhas ~80–117) e `threshold` (~39–60); `src/neural_link_game/engine/episode.py`, bloco de `valid_exploration` (main ~740–756; branch ~776–793).
- Branch: arquivos byte-idênticos — `git diff origin/main...origin/fix/... -- src/neural_link_game/evolution/exploration.py` retorna **0 linhas**. Nenhum commit dos 80 toca esse arquivo.

**Comportamento original (main).** O relógio da pressão é global: `record_green()` só é chamado em descoberta global (`episode.py:2113` na main; único call-site). Exploração válida para o indivíduo — célula nova para si (`individual_cell_was_unknown`) ou produção de informação (`produced_information`) — apenas **adia** a cobrança: `advance()` retorna `()` nesse tick, mas `steps_since_green` continua crescendo (`tick − reference_tick`, onde o referencial só muda com verde global ou com a graça inicial de 100 passos). Quando chega um tick sem exploração válida, `due = steps_since_green // threshold` cobra **todas** as parcelas vencidas de uma vez (catch-up).

**Alteração na branch.** Nenhuma. O mecanismo é o mesmo, linha por linha.

**Evidência de que NÃO resolve.** O próprio teste da branch **consagra** o adiamento-com-dívida, em vez de corrigi-lo — `tests/test_phase2_exploration_penalties_semantic.py:17-22` (`test_valid_individual_exploration_defers_global_pressure_penalty`, executado por esta frente, passou):

```python
tracker = ExplorationPressureTracker()
for tick in range(1, 151):
    assert tracker.advance(tick=tick, valid_exploration=True) == ()
assert tracker.steps_since_green == 50
assert tracker.advance(tick=151, valid_exploration=False) == (-10,)
```

150 ticks de exploração válida consecutiva deixam `steps_since_green == 50` e o primeiro tick sem ela cobra −10 imediatamente. Um indivíduo que explora o mapa inteiro sem encontrar o verde global acumula a dívida e é punido no primeiro tick em que para para observar. Isso é exatamente a violação do invariante 7 ("exploração/espera/observação/investigação não são desperdício") e da regra `REGRAS_DO_PROJETO.md` §2.5.

**Teste que comprova o comportamento.** O teste acima (existente, executado, passou) prova o mecanismo; não existe teste que prove o contrário (nenhum teste afirma que exploração individual válida zera o relógio — porque ela não zera).

**Limitações que continuam.** A definição de "exploração válida" (`episode.py`) continua estreita: célula nova para o indivíduo **ou** item/porta via `produced_information`. Investigar, observar, atravessar células conhecidas ou esperar um ciclo não contam. A Fase 4 do MASTER-PLAN, item 5 — "Garantir que exploração legítima não seja confundida com inatividade" — é a dona formal do tema e **não foi iniciada**.

### F3.2 — A15: colapso do intervalo de pressão a 1 passo — NÃO APLICÁVEL

**Achado original (módulo 04, base `8b27be2d`).** Em `threshold`, a distância da descoberta global dividida por 2 podia reduzir o intervalo a 1 passo, e −10 passava a ser cobrado a cada tick.

**Estado na main (`962c421b`).** Já corrigido **antes** da branch, no commit `b8936f1d` ("fix: address phase 2 exploration and semantic findings", 2026-12-06, ancestral da main — verificado com `git merge-base --is-ancestor`). O `threshold` atual (`exploration.py:39-60`, idêntico nas duas branches) tem piso explícito:

```python
return max(
    self.minimum_threshold_steps,   # 50
    round(reference_distance / (2 * self.world_units_per_step)),
)
```

com o comentário: "nunca permita que uma descoberta próxima da origem reduza a cobrança a cada tick". Na base `8b27be2d` não havia `minimum_threshold_steps` (verificado por `git show 8b27be2d:.../exploration.py`).

**Teste.** `test_pressure_near_origin_has_a_temporal_floor` (`tests/test_phase2_exploration_penalties_semantic.py:11-14`, executado, passou): verde a 0,15 unidades da origem → `threshold == 50`.

**Por que NÃO APLICÁVEL e não RESOLVIDO.** A correção não veio da branch de correção nem do plano — veio de um commit da main anterior a ambos. A primeira auditoria classificou A15 como problema existente na main `962c421b` por ter importado o achado do módulo 04 sem revalidar na ponta. O diagnóstico estava errado no estado atual; não há nada para a branch resolver aqui.

### F3.3 — A16: dupla punição −51 no mesmo tick — NÃO APLICÁVEL

**Achado original (módulo 04, base `8b27be2d`).** 10 passos imóveis com D9 gerariam `aimless_repetition=−1` **e** `inactivity.penalty=−50` no mesmo tick.

**Estado na main e na branch — idêntico.** A guarda anti-duplicação já existe na main, também do commit `b8936f1d`. `engine/episode.py` (main ~711–717; branch ~747–753):

```python
repetition_penalty_applied = any(
    event.kind == "aimless_repetition" and event.tick == self.world.tick
    for event in self.score_tracker.events
)
if repetition_penalty_applied:
    # D9 já penalizou a mesma sequência contextual de dez passos;
    # não duplicar a cobrança de inatividade no mesmo comportamento.
    self._stationary_penalty_applied = True
```

A ordem dentro de `step()` garante a eficácia: `_assess_planning()` (D9, main `episode.py:596`, branch `~632`) roda **antes** do bloco de inatividade (main ~705, branch ~741) no mesmo tick, e D9 só existe quando `contextual_planning_enabled=True`. A penalidade D9 é −1 após 10 ações improdutivas (`evolution/planning.py:117-129, 211-218` — `penalty_per_unproductive_window = -1`, `penalty_window = 10`).

**Sonda executada (evidência direta, não só leitura).** Agente imóvel por 15 passos, planejamento contextual ligado, nas duas branches: tick 10 registrou apenas `('aimless_repetition', -1)`; score final −1; **nenhum tick com −51**. A primeira auditoria afirmou o −51 como fato na main `962c421b` sem reexecutar a sonda na ponta — a afirmação não se sustenta.

**Efeito colateral novo (não é regressão da branch — já estava na main).** A guarda não suprime só o mesmo tick: `_stationary_penalty_applied` só é zerado por movimento ou interação relevante, então, depois do primeiro D9, o −50 fica suprimido por **todo o restante do período imóvel** em modo contextual. Na sonda, 15 passos imóveis produziram apenas −1 no total. Em modo legado (o padrão, `contextual_planning_enabled=False`), o D9 nem dispara e o −50 dispara normalmente no passo 10 (teste existente `test_penalty_regime.py`, executado, passou). Ou seja: o mesmo comportamento estacionário custa −50 no modo padrão e −1 no modo contextual — uma incoerência de regime, não documentada, que a branch não endereça.

### F3.4 — A17: microdeslocamento zera o contador de inatividade — NÃO APLICÁVEL

**Achado original (módulo 04).** Deslocamento de 2e-6/passo zeraria o contador de inatividade (guarda `distance <= 1e-6`).

**Estado atual (ambas as branches).** O limiar é `distance < 1e-4` (`episode.py`, main ~705; branch ~741): um microdeslocamento de 2e-6 é **menor** que 1e-4 e conta como parado (`_stationary_steps += 1`). A brecha descrita não existe no código atual. Mesmo raciocínio de F3.2: diagnóstico da base antiga, não do estado atual.

### F3.5 — Invariante 7 (núcleo): −50 por inatividade — PENDENTE

**Arquivo/função.** `engine/episode.py`, bloco de inatividade (main 692–736; branch 728–775): `relevant_interaction` cobre só 4 eventos (`item.collected`, `door.opened`, `entity.activated`, `objective.completed`); 10 passos sem deslocamento (`distance < 1e-4`) e sem esses eventos → `apply_penalty(kind="inactivity.penalty", delta=-50, ...)` e publicação coletiva de `inactivity-warning` com a "lição" `"inactivity-without-action-causes-elimination"`.

**Alteração na branch.** Zero no mecanismo: o diff de `episode.py` (134 inserções) é só propagação de contexto/eventos (`experiment_id`, `decision_id`, `action_id`, `AccessClass`) — nenhum hunk toca o bloco de inatividade, `relevant_interaction`, o limiar de 10 passos ou o valor −50.

**Por que continua existindo.** (1) Esperar/observar/investigar sem deslocar continua sendo punido com −50; não existe "espera necessária" no código. (2) O teste `tests/test_penalty_regime.py:95-113` (`test_stationary_nonzero_command_does_not_prevent_inactivity_penalty`, executado, passou) **consagra** o comportamento: comando de movimento bloqueado (`act` mockado para não fazer nada) por 10 passos → −50. (3) Agravante intacto: `evolution/lifecycle.py:24,52-56` — `minimum_score = -30` encerra a vida; um único −50 mata o indivíduo salvo se já acumulou ≥ +20 (arquivo com diff 0 entre as branches). (4) A proteção D9 contextual continua opt-in (`contextual_planning_enabled=False` por padrão, main `episode.py:271`, branch `~289`).

**Classificação.** PENDENTE — o achado central da primeira auditoria sobre exploração (§5.4 do relatório final) permanece integralmente válido na branch de correção. A Fase 4 é a dona formal do tema e não foi iniciada.

## 4. Planejamento e autonomia

### F3.6 — O "planejador" é um avaliador de movimento — PENDENTE

**Arquivo/função.** `engine/individual_planning.py:96-224` (`IndividualPlanner.declare()`/`assess()`); `evolution/planning.py:111-282` (`ContextualPlanning`, `PlanIntent`/`PlanEvaluation`). **Diff 0 entre main e branch em ambos os arquivos** — nenhum commit dos 80 os toca.

**Comportamento original (igual nas duas branches).** `declare()` escolhe uma célula-alvo a partir da ação neural e do modo; `assess()` verifica se a célula seguinte ficou mais perto do alvo (distância de Manhattan) e o `ContextualPlanning` pontua coerência — e penaliza repetição (`aimless_repetition`, `episode.py:1008-1047` na main). Não há busca, decomposição hierárquica, pré-condição/efeito, modelo de mundo, nem revisão de plano por evidência nova. O `audit-update-long-horizon-planning-strategy-revision-2026-12-07.md` (só na branch, inventário) confirma: "não há contrato para o indivíduo declarar 'quero testar esta hipótese'... e depois avaliar o resultado específico dessa intenção" e "o contador de replanejamentos não prova aprendizagem estratégica".

**O que a branch mudou.** Nada no mecanismo. O único material novo sobre planejamento são os `audit-update-*` (documentos de inventário) e a especificação da Fase 4 no MASTER-PLAN (itens 1–5, portão: "o indivíduo pode escolher como investigar e organizar seu trabalho sem receber pistas sobre B"). Especificar não é implementar: **nenhuma unidade das Fases 1–7 foi implementada** — o MASTER-PLAN §10 vai até o módulo 00-31 e declara "A Fase 0 permanece aberta" após cada unidade; "CI: não iniciado. PR/merge: não iniciado" (§10).

**Teste.** Não existe teste de planejamento estratégico (busca, revisão por evidência, decomposição) em nenhuma das branches. Os testes existentes (`test_individual_planning.py`, `test_contextual_planning_configuration.py`) testam a mecânica do avaliador, não planejamento.

**Consequência para a pergunta central.** A autonomia continua sendo: o cérebro escolhe uma direção por tick; um avaliador externo julga se o movimento foi "produtivo" e pune se não foi. Isso é o oposto de "o indivíduo formula estratégias próprias": a estratégia é imposta pela métrica do avaliador (aproximar-se de uma célula-alvo, produzir descoberta global), e desvios dela são punidos (F3.1, F3.5).

### F3.7 — Objetivos e agenda: ativação automática, sem escolha neural — PENDENTE

**Arquivo/função.** `engine/objectives.py`, `ObjectiveSystem.update()` (branch ~58–160). O executor percorre todos os objetivos, verifica pré-requisitos, tenta `claim()` no quadro compartilhado (`update()` ~102–106, `claim_lease_ticks=60`) e ativa automaticamente o objetivo elegível. Não há etapa de escolha neural entre objetivos elegíveis, nem negociação de papéis/tarefas.

**Alteração na branch.** O diff de `engine/objectives.py` tem 13 linhas, **todas** adicionando `access_class=AccessClass.MISSION_SECRET` aos eventos emitidos (`objective.started`, `objective.attempt_failed`, `objective.failed`, `objective.completed`, `phase.won`, `phase.restarted`, `phase.failed`, `item.collected`). Isso é marcação de sigilo de eventos (tema da frente 1), não autonomia: nenhuma linha muda quem escolhe, reivindica ou prioriza objetivos. O `audit-update-autonomous-intermediate-goals-agenda-2026-12-07.md` confirma: "o indivíduo não escolhe explicitamente qual tarefa reivindicar", "não há ciclo geral de motivação e revisão da agenda", e o status `pending/active/completed/failed` "não identifica se o objetivo foi imposto pela missão, sugerido por outro indivíduo, escolhido voluntariamente, criado como hipótese ou aceito como tarefa de equipe".

**Teste.** Nenhum teste de escolha de objetivo pelo indivíduo, negociação de claim ou revisão de agenda existe em nenhuma branch.

### F3.8 — B define o caminho, o ritmo e as prioridades — PENDENTE

**Evidência.** (1) `curriculum/routes.py` (`AlternativeRouteGenerator`), `progression.py`, `orchestrator.py` e `novel.py` têm diff 0 — o currículo é o mesmo. (2) `curriculum/novel.py:31-99` (`NovelObstacleGenerator.generate()`): a "novidade" exige uma fase-fonte com entidade `start`, entidade `goal` e obstáculos, e apenas reposiciona obstáculos fora de um raio de segurança do segmento A→B. Generalização, aqui, é variação de mapa **dentro da mesma família A→B** — não ambiente desconhecido. (3) O executor canônico é `examples/run_a_to_b_population.py`: fase fixa, objetivo fixo, e a população é avaliada por chegar a B. (4) O MASTER-PLAN Fase 4, itens 1–2 ("separar missão externa de agenda individual", "permitir objetivos intermediários próprios") não foi iniciada; o `audit-update-autonomous-intermediate-goals-agenda` registra que a separação missão/agenda "deve ser preservada" como princípio, sem mecanismo que a realize.

**Veredito parcial.** B continua definindo não só o sucesso, mas o currículo (a sequência de fases), o ritmo (a pressão por descoberta global em janelas de 100/50 passos) e as prioridades (o que conta como "exploração válida" e como "interação relevante" é definido pelo executor, não pelo indivíduo).

## 5. Generalização e transferência

### F3.9a — Avaliação de transferência agora usa contratos semânticos — PARCIAL

**Arquivo/função.** `src/neural_link_game/curriculum/skills.py`, `SkillTransferRegistry` — commit `732fd2ae` ("feat(contracts): version sensor and action interfaces"). O diff (+35/−4) adiciona `_sensor_contracts()` e altera a verificação de sensores requeridos: quando os perfis de origem e destino declaram `sensor_contracts`, a compatibilidade é verificada por `contract_id` (`InterfaceContract`); quando não declaram, o código volta a comparar **nomes** (`_has_sensor`, por prefixo).

**O que melhorou de fato.** A compatibilidade puramente nominal ganhou um caminho correto — desde que os contratos estejam presentes. É a única mudança de código desta frente que toca generalização.

**Por que só PARCIAL.** (1) O fallback nominal continua sendo o comportamento padrão para perfis sem contratos — e os perfis existentes não declaram contratos (a verificação por contrato só acontece `if contracts is not None`). (2) Um contrato verifica identidade, versão, largura, semântica declarada e unidade — não verifica se o cérebro **se comporta** de forma transferível no corpo de destino. É checagem estrutural de perfil, não evidência de transferência. (3) `action_schema` continua sendo string livre (`domain/individual.py:94-96`, sem mudança).

### F3.9b — Transferência comportamental: 0 evidências — PENDENTE

**Testes.** `tests/test_generalization_evaluation.py` (3 testes: agregação de runs, membros sem runs, identidade de fase), `tests/test_skill_transfer_matrix.py` (1 teste de matriz de compatibilidade), `tests/test_curriculum_generalization_detector.py` (4 testes de detecção de overfitting por gap de coorte). **Diff 0 nos três arquivos** entre main e branch; todos os testes são estruturais (agregação, matriz, detector de gap) — nenhum executa um cérebro treinado num corpo/contexto e mede seu desempenho em outro. Foram executados por esta frente (dentro dos 94) e passaram — o que prova que o detector e a matriz funcionam, não que haja transferência.

**Confirmação documental.** O `audit-update-generalization-transfer-semantic-abstraction-2026-12-07.md` (branch, inventário) conclui: "não há demonstração de transferência neural efetiva entre corpos/contextos", "o ledger comprova conclusão de objetivos, não descoberta de mecanismo ou capacidade transferível", e "não há evidência de que o teste de transferência atual valide comportamento, pesos ou aprendizagem no corpo de destino". O `audit-update-scientific-validity-learning-chance-memorization-transfer-2026-12-07.md` vai na mesma direção: os resultados "devem distinguir exploração, retenção, generalização, uso de hipótese e causalidade demonstrada" — distinção que não existe nas métricas atuais.

**Conclusão.** A branch adicionou validação estrutural (contratos) sobre a mesma avaliação de transferência. Não há um único experimento, teste ou métrica nova que demonstre um indivíduo se comportando melhor num ambiente desconhecido por ter aprendido em outro. A pergunta "o que mudou de fato vs. só validação em A→B?" responde-se: só validação.

### F3.10 — Aprendizagem em vida / plasticidade — PENDENTE

**Arquivo.** `domain/brain.py` — `NeuralNetwork`, MLP feedforward de dimensionalidade fixa (`SCHEMA_VERSION = 1`), sem recorrência, sem estado, sem plasticidade em vida. **Diff 0.** Dentro de uma vida, os pesos são imutáveis; "aprender" continua sendo evolução entre gerações (mutação gaussiana + seleção) e replay tabular. Nenhuma das 8 fases do plano introduz recorrência, plasticidade, atenção ou memória de trabalho — e nenhuma foi iniciada além da Fase 0 (que também não trata disso). Sem aprendizagem em vida, não há "formação e revisão de hipóteses" nem "adaptação de comportamento" no sentido da missão: há apenas seleção de cérebros que já nasceram com o comportamento certo.

### F3.11 — Ciclo de hipóteses / experimentação autônoma — PENDENTE

Não existe tipo, módulo ou ciclo de hipótese no código das duas branches. O único vestígio é `hypothesize_tool_material()` (`memory/semantic_knowledge.py:248`, arquivo com diff 0). Os documentos `audit-update-autonomous-experimentation-hypotheses-curiosity-2026-12-07.md` e `audit-update-autonomous-experimentation-curiosity-causal-cycle-2026-12-07.md` são inventários que concluem a ausência: "não há um ciclo geral de investigação hipotético-experimental demonstrado pelos contratos inspecionados"; "uma nova assinatura, uma recompensa positiva, conclusão de objetivo ou descendente com desempenho superior são evidências de naturezas diferentes. Nenhuma delas, isoladamente, prova que o indivíduo descobriu uma regra causal." A Fase 3 do plano ("Aprendizagem, hipótese e transferência") não foi iniciada. Classificação PENDENTE — e, rigorosamente, o problema sequer tem substrato para ser "parcialmente" corrigido ainda.

## 6. Isolamento entre experimentos

### F3.12 — Namespace de experimento — PARCIAL

**O que a branch construiu (real).** Novo `src/neural_link_game/memory/experiment_namespace.py` (67 linhas, commit `2e9467c1` — "Enforce namespaces for collective experiment memory"): `ensure_experiment_namespace()` grava `experiment_id` em `experiment_metadata` e rejeita (a) reabrir um banco marcado por outro experimento e (b) marcar retroativamente um banco com histórico. Integrado em:

- `memory/collective_memory.py` (diff +20): `__init__(..., experiment_id=None)` + `ensure_experiment_namespace()` em `_initialize()` + rejeição de import com `experiment_id` divergente (`import_json`, ~854–857).
- `memory/population_memory.py` (diff +32): mesma regra no banco de herança e nos slots individuais.
- `memory/world_knowledge.py` (diff +322, commit `c85e087d`): `_ensure_experiment_namespace()` para os bancos "main" e "chat".
- `memory/experience_deposit.py` (+61) e `persistence/experience_repository.py` (+133) com regras análogas.
- Fluxo gerenciado: `service/core_service.py` constrói `CollectiveMemory`, `EpisodeMemoryRepository` e `FileGenerationCheckpointRepository` com `experiment_id=...`; `examples/run_a_to_b_population.py` (diff +11) passa `experiment_id` a `PopulationMemoryManager`, `CollectiveMemory`, `WorldKnowledgeMemory` e `CollectiveExperienceDeposit`; `evolution/coordinator.py` exige `experiment_repository` e `experiment_id` juntos (~113–123).

**Testes.** `tests/test_collective_memory_boundaries.py` ganhou testes de fronteira (executados por esta frente, dentro dos 94): rejeição de publicação legada, sanitização de linhas legadas no chat, isolamento de consulta episódica. Os testes passam e provam o mecanismo **no caminho testado**.

**Por que só PARCIAL — as quatro lacunas.**

1. **`experiment_id=None` é permitido em toda parte.** Todos os construtores aceitam `None` e, com `None`, nenhuma regra se aplica. O isolamento é opt-in do fluxo gerenciado, não uma propriedade do sistema. Qualquer construção direta (`CollectiveMemory(path)`, `EpisodeRunner(phase, config)` sem o kwarg) continua sem identidade — e o próprio MASTER-PLAN §10 (módulo 00-21) admite: "o repositório ainda pode ser usado standalone sem identidade".
2. **Os episódios do executor A→B não recebem o id.** `examples/run_a_to_b_population.py:263` constrói `EpisodeRunner(phase, config, individual_id=individual_id)` **sem** `experiment_id`, embora a variável `experiment_id` exista no mesmo arquivo (linhas 475, 504–519) e seja passada às memórias. Resultado: as memórias do experimento são namespaced, mas os eventos dos episódios que as alimentam carregam `experiment_id=None`. O módulo 00-20 afirma que "a identidade agora percorre o fluxo gerenciado principal" — no executor canônico, ela não percorre os episódios.
3. **O rebind de fase perde o id.** `curriculum/orchestrator.py:95-100` (`_rebind_population_phase`, usado na troca de fase — isto é, no momento da transferência) constrói `EpisodeRunner` novo sem `experiment_id`; o arquivo inteiro não menciona `experiment_id` nenhuma vez. Justamente no ponto em que a identidade entre experimentos/fases mais importa, ela é descartada. `evolution/population.py:216` faz certo (passa `experiment_id=...`); `episode.py:2410-2414` (`fresh()`) propaga o id — mas só se o episódio original o tinha.
4. **Bypass de adoção legada no fluxo gerenciado (ver F3.17).**

**Veredito.** Isolamento de **memórias** no fluxo gerenciado: resolvido no escopo testado. Isolamento de **experimentos** como propriedade do sistema (episódios, rebind, construções diretas): pendente. PARCIAL.

## 7. Comunicação e cooperação

### F3.13 — Receber ≠ aceitar ≠ usar — PARCIAL

**O que existe (e já existia na main).** O ciclo de aceite semântico é real como mecanismo: `EpisodeRunner.accept_collective_semantic_message()` (main `episode.py:1606-1616`; branch `~1715`) adiciona o id ao conjunto de aceites e interpreta a mensagem via `SemanticKnowledgeMemory.interpret()`; `_interpret_collective_semantic_message()` (main ~1618–1630) só interpreta mensagens aceitas e não repetidas; o aceite é **não-durável** (conjuntos `_accepted_collective_semantic_message_ids` / `_interpreted_collective_message_ids` em memória, perdidos no reinício — fato já apontado na primeira auditoria, sem mudança).

**A lacuna central: quem aceita?** `accept_collective_semantic_message` é chamado **apenas em testes** (`tests/test_phase2_exploration_penalties_semantic.py:54,56` e `tests/test_semantic_knowledge.py:154`) — nenhum call-site em `src/` nas duas branches. No fluxo real, nenhuma decisão neural aceita ou rejeita mensagem semântica. A única decisão neural de comunicação existente é a do **chat espacial** (`_resolve_spatial_chat_choice`, main `episode.py:1433`, branch `~1523`, via saída extra da rede) — e ela é opt-in (`spatial_chat_decision_enabled=False` por padrão). Ou seja: o ciclo receber→aceitar→usar existe como API manual testada, não como comportamento do agente.

**A19 continua: `transition-evidence` é incorporado automaticamente.** O módulo 00-16 documenta explicitamente que "em certos modos, `transition-evidence` recebido ainda é convertido diretamente em memória individual sem um ciclo durável universal de exame, aceitação, rejeição, adiamento, incorporação, recuperação e uso" e que a lacuna foi "documentada, mas não implementada neste módulo para não antecipar escopo da Fase 2". Verificado no código: `_ingest_collective_messages()` (main `episode.py:1633`, branch `~1742`) — no modo padrão, a evidência recebida é agregada em `_collective_context_evidence` e gravada em `individual_memory.record_knowledge(kind="transition-evidence", ...)` sem nenhuma etapa de aceite; no modo batch/overlay vira sobreposição somente-leitura (`add_collective_overlay`), o que é o comportamento correto — mas é o modo não-padrão. O teste `test_semantic_chat_requires_receiver_acceptance` (executado, passou) prova o aceite para o chat semântico; **não existe teste** que prove aceite para `transition-evidence`.

**O que a branch acrescentou de real aqui.** Módulo 00-16: tipos de mensagem desconhecidos deixam de ser descartados silenciosamente e passam a ser observáveis/arquivados (`test_collective_chat.py::test_unknown_received_message_type_is_observable_without_auto_acceptance`, executado, passou). Isso é progresso de observabilidade na fronteira de recebimento — não é o ciclo de aceitação.

### F3.14 — Contrato semântico do payload cooperativo — PARCIAL

**O que a branch construiu (real).** Módulo 00-30, commit `10c121dd` ("Audit cooperative payload semantic contract"):
- `cooperation/team.py`: `TeamMessage` ganha `payload_contract` (opcional), validado em `__post_init__` (versão 1, largura igual ao payload, semântica não vazia); `to_dict()` e o snapshot do bus preservam o campo.
- `cooperation/codec.py:76-86`: `CooperativeDecisionCodec.payload_contract` (`{id, version: 1, width, semantics}`); `encode_observation` rejeita mensagem cujo contrato declarado difere do esperado, antes de decodificar; `publish` anexa o contrato.
- Teste: `tests/test_cooperative_payload_contract.py`, 84 passed alegados pelo módulo; executado por esta frente dentro dos 94 — passou.

**Por que só PARCIAL.** (1) O contrato declara que o vetor tem N dimensões ordenadas com uma semântica — mas o payload continua sendo um **vetor numérico sem significado**: não há vocabulário simbólico, tipo de mensagem, intenção, referência a objeto, tarefa, evidência, confiança, pedido, oferta, recusa ou confirmação no envelope neural (`audit-update-social-cooperation-coordination-communication-2026-12-07.md`, §65). "Cooperar, hoje, é trocar vetores" — continua verdade. (2) Não há destinatário, confirmação de leitura/entendimento nem estado de consumo individual no protocolo neural; mensagens podem ser repetidas na observação durante a janela de validade. (3) O próprio módulo 00-30 declara os limites: "não cria envelope universal para todas as mensagens coletivas, não implementa destinatário/compreensão/aceitação duráveis". (4) Não há evidência de experimento empírico que demonstre benefício líquido da cooperação (mesmo audit-update, item 9). A Fase 5 do plano (itens 3–4: comunicação com destinatário/confirmação/compreensão; negociação de papéis) não foi iniciada.

## 8. Bloqueios que apenas desativam funcionalidade

A pergunta do briefing era se as correções são arquiteturais ou apenas desligamentos. Balanço:

**A branch não introduziu novos desligamentos.** Suas mudanças são aditivas (contratos, namespaces, observabilidade). Nenhum recurso foi desligado por ela.

**Mas a branch também não removeu nenhum desligamento pré-existente — e eles continuam sendo a contenção real dos riscos desta frente:**

| Risco | Como é "contido" hoje (main e branch) | Por que é paliativo |
|---|---|---|
| Replay de memória substitui a decisão neural (F3.15) | `memory_decision_policy = None` no executor A→B (`run_a_to_b_population.py:380`), no coordenador (`coordinator.py:153,411,712`) e `episodic_replay_policy = None` (`run_a_to_b_population.py:410`) | O mecanismo em `decide()` está intacto (`memory/decision.py` diff 0; `episode.py` branch ~1181–1200 só ganhou campos de proveniência). Basta ligar a policy — como `lab/research.py:78` faz — e a substituição volta. Desligar não é corrigir: o correto seria a memória entrar como **entrada** da decisão, nunca como substituta |
| Chat espacial decide errado / vaza | `spatial_chat_decision_enabled=False` por padrão (main `episode.py:259`, branch `~277`) | A decisão neural de aceitar/ignorar só existe quando o recurso é ligado; no padrão, não há decisão nenhuma |
| Planejamento contextual pune errado | `contextual_planning_enabled=False` por padrão (main `:271`, branch `~289`) | O avaliador de movimento com D9 só existe opt-in; o modo padrão usa o regime legado com −50 |
| Memória coletiva incorpora sem aceite | `memory_replay_enabled=False` no `CoreService` (comentário: "cada cérebro decide sozinho") | A ingestão automática de `transition-evidence` (F3.13) continua ativa no `EpisodeRunner` |

**F3.15 — Replay de memória substitui a decisão neural: PENDENTE.** `EpisodeRunner.decide()` (branch ~1118–1200): se `memory_decision_policy` estiver definida e `select_action()` devolver uma ação, ela é executada no lugar da ação neural, com evento `memory.action_replayed`. `memory/decision.py` (classe `MemoryReplayPolicy`, `:29`) tem diff 0. A primeira auditoria já havia classificado o replay coletivo como inerte por contradição interna e o individual como substitutivo; a branch não tocou em nenhum dos dois — apenas adicionou `actor_id`/`action_id`/`provenance`/`access_class` ao evento emitido. Rastreabilidade melhorou; o problema arquitetural, não.

### F3.17 — REGRESSÃO: adoção retroativa de namespace no `CoreService`

**Arquivo/função.** `memory/world_knowledge.py`, `_ensure_experiment_namespace()` (branch ~205–240), commit `c85e087d` ("Bind managed world knowledge to experiment namespace"); `service/core_service.py`, `_new_session()` — `WorldKnowledgeMemory(..., experiment_id=experiment_id, allow_legacy_namespace_adoption=True)`.

**Comportamento.** A regra geral da branch é: banco com histórico e sem marcação **não pode** receber `experiment_id` retroativamente ("use um banco isolado") — aplicada em `CollectiveMemory`, `PopulationMemoryManager` e `experiment_namespace.py`. Mas `WorldKnowledgeMemory` aceita a flag `allow_legacy_namespace_adoption`, e o `CoreService` — o fluxo gerenciado principal — a liga (`True`). Com ela, um banco legado com histórico é **carimbado retroativamente** com o `experiment_id` da sessão (`world_knowledge.py:224-240`: se `has_history and not allow_legacy...: raise`, caso contrário `INSERT ... ON CONFLICT DO NOTHING`).

**Por que é regressão e não só lacuna.** Antes da branch, não havia namespace — portanto não havia regra a violar. A branch criou a regra e, no mesmo movimento, abriu uma exceção explícita nela no caminho gerenciado, sem que o módulo correspondente (00-26) ou o MASTER-PLAN justifiquem por que o `WorldKnowledgeMemory` do serviço merece a exceção que os outros bancos não têm. O efeito prático: conhecimento de um experimento anterior pode ser re-etiquetado como pertencente ao experimento atual e passar a alimentar indivíduos dele — contaminação cruzada com carimbo de legitimidade. Escopo restrito (só `WorldKnowledgeMemory`, só via `CoreService`), mas é uma regressão introduzida pela branch contra o invariante 3 que ela mesma se propôs a fechar.

**Teste.** Não existe teste que exercite `allow_legacy_namespace_adoption=True` no caminho do `CoreService` com banco legado contaminado — os testes de fronteira cobrem a rejeição, não a exceção.

## 9. Novos problemas identificados (não estavam na primeira auditoria)

1. **Três achados da primeira auditoria estavam desatualizados na ponta da main (F3.2–F3.4).** A15, A16 e A17 foram corrigidos na main pelo commit `b8936f1d` (2026-12-06) e a primeira auditoria os repetiu como problemas atuais. Isso não invalida a primeira auditoria no essencial, mas mostra que o método "importar achados de auditoria anterior sem revalidar na ponta" produz falsos positivos — o mesmo método que o MASTER-PLAN usa ao não citar os módulos 01–12.
2. **Incoerência de regime estacionário (F3.3).** O mesmo comportamento (10 passos imóvel) custa −50 no modo legado (padrão) e −1 no modo contextual, porque a guarda D9 suprime o −50 por todo o período imóvel. Nenhum documento explica qual é o custo "certo" de ficar parado.
3. **Bypass de adoção retroativa no `CoreService` (F3.17).** Regressão introduzida pela branch (ver §8).
4. **Episódios sem identidade no executor A→B e no rebind de fase (F3.12).** As memórias foram namespaced; os episódios que as alimentam, não — justamente nos dois fluxos onde transferência acontece.
5. **Aceite semântico sem chamador real (F3.13).** O ciclo de aceitação existe como API testada, mas ninguém o chama no fluxo real. É o padrão "mecanismo sem fiação": o teste passa, o comportamento não existe.

## 10. Avaliação da qualidade dos testes (nesta frente)

**O que é bom.** Os testes de regressão da Fase 0 são focados, nomeiam o defeito e passam quando executados (94/94 nesta frente, incluindo os de fronteira de isolamento e os de contrato cooperativo). Dois deles são honestos a ponto de provar o problema: `test_valid_individual_exploration_defers_global_pressure_penalty` documenta o adiamento-com-dívida, e `test_semantic_chat_requires_receiver_acceptance` documenta que o aceite é manual.

**O que é fraco.** (1) Não existe teste comportamental de transferência, planejamento estratégico, hipótese ou aprendizagem em vida — porque não existe o comportamento para testar. A suíte mede contratos, não inteligência. (2) Testes consagram comportamentos que violam as regras do projeto (`test_penalty_regime.py` consagra o −50 com comando bloqueado). (3) A exceção `allow_legacy_namespace_adoption=True` não tem teste de contaminação. (4) Os números de suíte completa dos módulos 00-x (2.340–2.342 passed) são alegações não revalidadas por esta frente; apenas os 94 testes do escopo foram executados aqui.

## 11. Avaliação do plano mestre e da sequência de implementação

O MASTER-PLAN é preciso ao diagnosticar e ao especificar — Fase 4, item 5 (exploração legítima ≠ inatividade), Fase 5, item 3 (comunicação com destinatário/confirmação/compreensão sem presumir aceitação) e os portões de saída das Fases 3–5 descrevem corretamente o destino. Mas, nesta frente, **a execução ficou inteiramente na Fase 0**: 31 módulos, portão revalidado duas vezes (00-17, 00-23) e ainda aberto após o 00-31, e **zero unidades das Fases 1–7**. Os temas desta frente (penalidades, planejamento, hipótese, transferência, aceitação cognitiva) pertencem às Fases 2–4 e foram explicitamente adiados pelos próprios módulos ("não antecipar escopo da Fase 2", "ciclo de aceitação individual continua reservado à Fase 2").

A sequência tem um problema adicional de honestidade: o MASTER-PLAN §10 registra o estado por módulo, mas o portão da Fase 0 foi revalidado pela última vez no 00-23 e **8 módulos foram implementados depois sem nova revalidação**. E a rastreabilidade achado→correção continua quebrada: o plano nunca cita os módulos 01–12, de modo que A14–A17 não existem como requisitos rastreados — o que explica, em parte, por que três deles foram corrigidos na main sem que ninguém registrasse, e por que o quarto (A14) continua pendente sem dono.

## 12. Recomendações objetivas para o próximo passo

1. **F3.5/F3.1 primeiro, antes de qualquer Fase 2.** Retirar ou redefinir o −50 e a pressão com catch-up: exploração válida para o indivíduo deve **zerar** o relógio (não adiar), e ficar parado observando não pode custar a vida. É o pré-requisito do portão da Fase 4, item 5 — e é uma mudança de 20 linhas, não uma fase. Enquanto punir investigação, nenhum subsistema cognitivo construído sobre ela será confiável.
2. **Fechar a regressão F3.17.** Remover `allow_legacy_namespace_adoption=True` do `CoreService` ou, se a retomada de runs exigir, documentá-la como migração explícita com teste de contaminação — não como flag silenciosa no caminho gerenciado.
3. **Fiar o `experiment_id` até os episódios.** Passar `experiment_id` ao `EpisodeRunner` em `run_a_to_b_population.py:263` e em `curriculum/orchestrator.py:95` (`_rebind_population_phase`); tornar `experiment_id` obrigatório nos construtores do fluxo gerenciado (manter `None` só para uso standalone explícito).
4. **Ligar o aceite à decisão neural.** Fazer `_resolve_spatial_chat_choice` (ou equivalente) decidir o aceite semântico no fluxo real, com teste de ponta a ponta; e submeter `transition-evidence` ao mesmo ciclo — hoje ele entra sem aceite.
5. **Definir "plano" antes de construir a Fase 4.** O portão da Fase 4 exige escolher como investigar; o `IndividualPlanner` atual não é um planejador. Decidir se plano = sequência de hipóteses+ações (proposta da primeira auditoria) e só então implementar — sem isso, a Fase 4 repetirá o padrão desta frente: validação sobre um nome.
6. **Um teste comportamental de transferência antes da Fase 3.** Cérebro treinado em A→B avaliado num mapa novo sem re-treino, com controle (cérebro virgem no mesmo mapa). Sem essa medida, a Fase 3 não terá como saber se funciona.
7. **Corrigir o registro.** Atualizar a primeira auditoria (ou o MASTER-PLAN) marcando A15/A16/A17 como corrigidos na main por `b8936f1d` — para que a próxima frente não reimporte falsos positivos.

## 13. Veredicto final sobre a evolução arquitetural

**Estamos adicionando camadas de validação e proteção sobre uma estrutura que continua limitada — com duas exceções reais, ambas fora do núcleo desta frente.**

O que a branch de correção efetivamente fez, nesta frente: (a) criou um namespace de experimento real e testado para as memórias gerenciadas; (b) criou um contrato semântico real para o payload cooperativo; (c) tornou tipos de mensagem desconhecidos observáveis em vez de descartados; (d) adicionou proveniência (ator/ação/decisão) aos eventos do episódio. Tudo isso é trabalho de **integridade e observabilidade** — necessário, bem executado, e nenhum pouco suficiente para a pergunta central.

O que **não mudou em nada**: o agente continua sendo punido por explorar e por ficar parado; não existe planejamento, hipótese, aprendizagem em vida ou transferência comportamental; o replay continua podendo substituir a decisão neural (só está desligado); o aceite de conhecimento continua sem chamador real; B continua definindo currículo, ritmo e prioridades através do executor A→B e das métricas do avaliador.

A metáfora mais precisa: a branch construiu um sistema de **cartório** — identidade, carimbos, contratos, journals — em volta de um agente que continua sem **cognição**. O cartório é bom e era necessário. Mas nenhum carimbo faz o indivíduo formular uma hipótese, escolher uma investigação ou aprender dentro da vida. Enquanto as Fases 2–4 não saírem do papel — e enquanto o −50 e a pressão com catch-up continuarem punindo exatamente os comportamentos que essas fases precisam — a arquitetura evolui na direção da **conformidade**, não na direção da **inteligência geral**.

**Evolução real, mas lateral.** Se a medida for "o sistema está mais íntegro e auditável", sim, evoluiu. Se a medida for "o agente está mais autônomo, mais capaz de generalizar e mais livre para investigar", a resposta é não — nessa medida, main e branch de correção são o mesmo projeto.
