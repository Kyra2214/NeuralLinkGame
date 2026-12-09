# Auditoria de integração Manus↔Musa — Frente G (Etapa 4)

**Projeto:** NeuralLinkGame — https://github.com/Kyra2214/NeuralLinkGame
**Data:** 2026-12-08
**Frente:** G — Integração entre os módulos da Manus e da Musa
**Natureza:** somente leitura. Nenhum arquivo do repositório foi alterado, nenhum commit, push, PR, merge ou banco foi modificado. O clone `~/workspace/nlg-audit-compare` permaneceu limpo (`git status` vazio ao fim). Diff e leituras por `git show`/`git diff` no clone; suíte executada numa cópia temporária em `/tmp/nlg-consol-g-test` (removida ao fim), com worktree temporária `/tmp/nlg-consol-g` (removida ao fim).

## Bases verificadas (SHAs exatos)

| Base | Branch | SHA |
|---|---|---|
| Original | `main` | `962c421b2da03fb994c10b5ba52314ceb73327d3` |
| Manus | `fix/key-door-chat-stall-audit-2026-12-07` | `004c4e9ad8809b310c0f0f83f2809af37a9927cb` (80 commits) |
| Consolidada (Manus + Musa) | `fix/musa-comparative-findings-2026-12-08` | `1c6888b0c225775cca8f9c9d7d2997e3544103fa` (15 commits acima da base Manus: 13 de implementação + 2 de preenchimento de SHA) |

Diff total `main` → consolidada: 205 arquivos, +27.280/−520. Diff Manus → consolidada: 97 arquivos, +15.992/−424. Nenhum arquivo removido em `src/` ou `tests/`.

## Veredicto central

**As proteções da Musa se sustentam sobre a base da Manus — com duas exceções concretas, uma caída e uma em risco, e uma reversão deliberada de desenho que precisa de confirmação.**

- **Sustentam-se:** a proibição do `GoalVectorSensor`, o envelope `AccessClass` com classificação explícita (00-25), o namespace por experimento, os contratos de interface (00-29) e o journal do `EventBus` (00-31) são premissas reais da Manus, confirmadas presentes na branch consolidada, e a Musa constrói sobre elas por reuso (não por duplicação): um único ponto de decisão de sanitização, uma única função de visão autorizada, uma única classificação de identificadores.
- **Premissa caída:** a afirmação do relatório do módulo 07 de que "o episódio (que sempre fornece sua assinatura) nunca reproduz registro sem carimbo" é **falsa no caminho de replay episódico** — ver §1.4 e §3.4. O portão de interface só foi fiado no replay coletivo; no replay episódico, que é o caminho ligado por padrão no coordenador, o portão é vazio.
- **Premissa em risco:** o isolamento por namespace que os módulos 01/04/09/11/20 assumem continua furado pela regressão F3.17, revalidada presente — ver §2.
- **Reversão de desenho:** o módulo 08 inverteu uma decisão explícita da Manus (00-30): o contrato cooperativo, que era aditivo e compatível com legados, passou a ser obrigatório e recusado sem ele — ver §3.1. Não é bug; é mudança de desenho que precisa de confirmação do usuário, porque quebra snapshots v1.
- **O veredicto estrutural da comparativa (§12) continua valendo integralmente:** fora do perímetro de proteção, nada mudou — ver §1.

---

## 1. A Musa assume a Fase 0 da Manus como base — revalidação

### 1.1 Arquivos centrais vs `main` 962c421b — VEREDICTO: PARCIALMENTE CONFIRMADO (com correção ao enunciado original)

O enunciado original dizia "byte-idênticos à main". Na branch consolidada isso **não é mais verdade para 3 dos 7 arquivos** — mas todas as diferenças são da Musa, e todas são proteção/identidade, não cognição. O controle confirma: o diff Manus → `main` nesses arquivos é zero; todo o diff `main` → consolidada é Musa.

| Arquivo | Diff `main` → consolidada | Natureza da mudança | Cognição alterada? |
|---|---|---|---|
| `src/neural_link_game/domain/brain.py` | +24/−0 | Módulo 07: campo `interface` no `NeuralNetwork`, validado no construtor, propagado em `copy()`/`to_dict()`/`from_dict()` | Não — MLP idêntico, sem plasticidade |
| `src/neural_link_game/domain/scoring.py` | +82/−39 | Módulo 05: remoção de `apply_progress_feedback`/`report_wrong_path`, `path.wrong` sem efeito; módulo 06: projeção contábil `_accounting_details` | Não — o escore +2 de vitória (`new_discovery: int = 2`, `scoring.py:47`) e a política restante estão intactos |
| `src/neural_link_game/memory/decision.py` | +16/−0 | Módulo 07: parâmetro `interface_signature` em `MemoryReplayPolicy`/`EpisodicReplayPolicy.select_action` | Não — o mecanismo de substituição continua; só ganhou um filtro (ver §1.4, onde o filtro falha no caminho episódico) |
| `src/neural_link_game/evolution/exploration.py` | 0 | — | Não |
| `src/neural_link_game/engine/individual_planning.py` | 0 | — | Não |
| `src/neural_link_game/memory/semantic_memory.py` | 0 | — | Não |
| `src/neural_link_game/persistence/backup.py` | 0 | — | Não |

**O que isso implica:** as proteções da Musa protegem uma estrutura que **continua sendo um solver A→B**. O cérebro é o mesmo MLP sem plasticidade; a recompensa é o mesmo escore do avaliador; a exploração continua punida; o planejamento continua sendo um avaliador de movimento; a memória continua podendo substituir a decisão neural. Os únicos 2 arquivos novos de `src/` criados pela Musa são `memory/access_policy.py` (módulo 01, política) e `cooperation/secrecy_gate.py` (módulo 12, portão comportamental) — nenhum arquivo novo de cérebro, hipótese, planejamento, memória de trabalho, atenção ou recompensa. `curriculum/` tem diff zero Manus → consolidada: B continua definindo currículo, ritmo e prioridades pelo executor A→B.

### 1.2 O portão da Fase 0 continua aberto — CONFIRMADO

- O MASTER-PLAN repete "A Fase 0 permanece aberta" em todos os módulos 0.24–0.31 (último registro, §10) e nenhum teste de portão existe: busca por `phase_0_gate`/`gate.*phase_0` em `tests/` e `audit-notes/` retorna zero ocorrências.
- O critério de saída da Fase 0 no plano (§5) — "nenhuma API genérica pode violar regra normativa; todo dado tem identidade, classificação e versão; tipo desconhecido não desaparece silenciosamente" — continua sendo decisão humana sobre relatórios, não teste executável. Os módulos 01–20 avançam nos três pontos, mas nenhum deles cria o teste de portão (recomendação 1 da comparativa, §11, continua sem dono).
- Nenhuma revalidação de portão foi feita após os módulos 00-24–00-31 nem após os módulos 01–20: a última revisão de portão registrada é a 0.23 (`audit-notes/module-00-23-integrated-phase0-gate-review.md`).

### 1.3 Fases 1–7 com zero unidades — CONFIRMADO

Nenhum commit da Musa toca temas das fases 1–7; nenhum teste novo cobre plasticidade, hipótese, planejamento, transferência comportamental ou aprendizagem em vida. Os 284 testes novos são todos `test_musa_*` de proteção/fronteira (ver §5).

### 1.4 O replay continua substituindo a decisão neural — CONFIRMADO, com achado novo

Os dois `return decision.action` continuam em `engine/episode.py:1560` (replay coletivo) e `:1598` (replay episódico) — mesmas linhas 1213/1251 da base Manus, deslocadas. A correlação decisão→ação continua quebrada no replay: `_track_selected_action(decision.action, decision_id=None, ...)` em `episode.py:1544` e `:1581` (item 6 do §8 da comparativa, intacto).

**Achado novo desta frente (G-1): o portão de interface do módulo 07 não foi fiado no caminho episódico.**

- O relatório do módulo 07 afirma: "o episódio (que sempre fornece sua assinatura) nunca reproduz registro sem carimbo" e "Registros históricos sem carimbo nunca serão reproduzidos pelo episódio".
- O código contradiz a afirmação no caminho episódico. Em `decide()` (`engine/episode.py:1569-1574`), a chamada episódica **não passa `interface_signature=`**:
  ```python
  decision = self.episodic_replay_policy.select_action(
      observation, neural_action, episodes, context_id=context_id,
  )
  ```
  enquanto a chamada coletiva passa (`episode.py:1530-1534`, `interface_signature=self.observation_interface_signature()`).
- Além disso, nenhum código carimba episódios com a assinatura: `EpisodicReplayPolicy.select_action` (`memory/decision.py:133`) lê `episode.get("interface_signature")` no nível superior do dicionário, mas `EpisodeMemoryRepository.search()` (`persistence/experience_repository.py:285-331`) devolve dicionários cujas chaves são as colunas da tabela (`episode_id`, `individual_id`, `generation`, `phase_id`, `outcome`, `score`, `final_tick`, `metrics`, `experience`, `initial_state`, `final_state`, `recorded_at`, `experiment_id`) — **nenhuma `interface_signature`**. O único carimbo existente é em registros de descoberta (`episode.py:2577`, `details["interface_signature"]`), que alimenta o caminho coletivo via `collective_memory.py:397-399`, não o episódico.
- Consequência: no caminho episódico, o parâmetro cai no default `None` e `episode.get("interface_signature")` é sempre `None` — `None == None` passa sempre. O portão é **vazio**: episódios gravados sob qualquer interface (ou sem nenhuma) são elegíveis a replay, exatamente o que o módulo 07 afirma impedir.
- Nenhum teste cobre `EpisodicReplayPolicy` com `interface_signature`: `tests/test_musa_interface_contracts.py:159-180` testa só `MemoryReplayPolicy`; `tests/test_replay_policies.py` não menciona a assinatura.
- Exposição real: o replay episódico é **ligado por padrão no coordenador** — `evolution/coordinator.py:83` (`memory_replay_enabled: bool = True`) e `:416-417` (instala `EpisodicReplayPolicy` quando habilitado). O executor A→B de referência desliga-o explicitamente (`examples/run_a_to_b_population.py:445`, `episode.episodic_replay_policy = None`) e o `CoreService` usa `memory_replay_enabled=False` (`service/core_service.py:956`), de modo que os fluxos gerenciado e A→B não estão expostos — mas qualquer uso direto do coordenador com o default está, e o faz sem nenhum teste que vigie o portão.
- Classificação: **premissa do módulo 07 caída no caminho episódico** (o caminho coletivo está corretamente fiado). Não invalida o módulo 07 como um todo, mas invalida a sua afirmação de cobertura ("nunca reproduz registro sem carimbo") e o status "RESOLVIDO" da compatibilidade semântica do replay episódico.

### 1.5 Penalidades e escalar de vitória — CONFIRMADO intactos

- −50 por inatividade vivo em `engine/episode.py:1090` (`kind="inactivity.penalty", delta=-50`), com guarda de 10 passos imóveis (`episode.py:1086-1093`); pressão de exploração viva via `ExplorationPressureTracker` (`episode.py:1111-1124`, `evolution/exploration.py` com diff zero). `minimum_score = −30` vivo (`evolution/lifecycle.py:24`). O princípio do plano §2.2 ("Não confundir imobilidade com ausência de atividade cognitiva") continua violado pelo código — divergência registrada no §4.
- `run_a_to_b_population.py:472` (texto de ajuda) confirma: "ambos os regimes aplicam -50/pressão".
- Escalar +2 de vitória intacto (`domain/scoring.py:47`); `phase_state: "won"` continua sinalizando vitória (residual documentado nos módulos 02–04).

### 1.6 Proibição do `GoalVectorSensor` — CONFIRMADO intacto

`domain/sensors.py:265` e `:268` continuam levantando `ValueError("GoalVectorSensor é proibido: B não pode orientar a exploração.")` em `read()`/`nearest_target()`. A premissa central da Manus sobre a qual a Musa constrói está de pé.

---

## 2. Regressão F3.17 — revalidação

### Veredicto: PRESENTE E ABERTA — revalidada com arquivo:linha

- `service/core_service.py:971`: `allow_legacy_namespace_adoption=True` em `_new_session()`, na construção do `WorldKnowledgeMemory` do fluxo gerenciado:
  ```python
  world_knowledge = WorldKnowledgeMemory(
      run_root / "world-knowledge.sqlite3",
      experiment_id=experiment_id,
      allow_legacy_namespace_adoption=True,
  )
  ```
- A guarda que o flag desliga está em `memory/world_knowledge.py:222-230`: banco com histórico (`cell_observations`, `collective_messages` ou `world_knowledge_operations` com linhas) e sem marcador só pode receber `experiment_id` retroativamente se `allow_legacy_namespace_adoption` for verdadeiro; caso contrário levanta `ValueError("Banco legado com histórico não pode receber experiment_id retroativamente; use um banco isolado.")`.
- O flag é o **único** `allow_legacy_namespace_adoption=True` em `src/`; o default do parâmetro é `False` (`world_knowledge.py:130`). Nenhum módulo 01–20 o tocou. O relatório do módulo 20 o revalida aberto (`module-20`, linhas 128 e 255-256).

### Impacto sobre o isolamento que os módulos da Musa assumem

- **Alcance do bypass:** o flag só é relevante no caso de reuso/retomada — quando `runs/<experiment_id>/world-knowledge.sqlite3` já existe com histórico e sem marcador (banco pré-namespace, ou retomada com o mesmo `experiment_id` após o banco ter sido criado por outro fluxo). Em execuções novas com diretório novo, o flag é inerte. O caso em que ele morde é justamente o caso de recuperação/retomada — o que o módulo 20 auditou.
- **O banco atingido é exatamente o banco coletivo:** `WorldKnowledgeMemory` guarda `collective_messages` (chat coletivo) e `cell_observations` (observações espaciais) — as tabelas verificadas pela guarda (`world_knowledge.py:215-219`). Ele alimenta:
  - o arquivamento do chat no depósito durável (`examples/run_a_to_b_population.py:121`, `_archive_collective_chat` via `read_all_messages`);
  - a ingestão de mensagens coletivas pelo episódio (`engine/episode.py:637`, `_ingest_collective_messages`).
- **Consequência para cada módulo que assume isolamento por experimento:**
  - **Módulo 01 (sanitização):** o sanitizador classifica *conteúdo*, não *proveniência*. Conhecimento de um experimento anterior, re-etiquetado como do experimento atual, passa pela sanitização como se fosse do experimento atual — o conteúdo secreto continua bloqueado, mas a origem falsa não é detectada. A premissa "o que chega ao agente pertence a este experimento" cai no caso de reuso.
  - **Módulo 04 (célula-objetivo / herança):** o filtro de células secretas é genérico (por alvos da fase), então o *segredo de B* sobrevive à contaminação; mas conhecimento não-secreto do experimento A passa a ser herdado como se fosse do experimento B — a premissa de isolamento da herança cai.
  - **Módulos 09/11 (entrega e representações espaciais):** decidem por classe e conteúdo; não verificam se o `experiment_id` do registro foi adotado retroativamente. Nada neles detecta a re-etiquetagem.
  - **Módulo 20 (auditoria de fronteiras):** auditou export/import, recuperação e acesso a entidades, mas deixou F3.17 explicitamente aberta — a fronteira "adoção retroativa de namespace" continua sendo o único caminho de contaminação entre experimentos sem teste de contaminação (a comparativa já registrava: "sem teste de contaminação").
- **Contraste com os outros bancos:** `CollectiveExperienceDeposit` e `EpisodeMemoryRepository` não recebem o flag no fluxo gerenciado (`core_service.py:943-949` passa só `experiment_id`; o `FileGenerationCheckpointRepository` recebe `allow_legacy=True` em `:943`, válvula distinta, de leitura de checkpoints legados). F3.17 é, portanto, um bypass **específico do banco coletivo** — o banco que os módulos 01–20 mais protegem.
- **Agravante de desenho:** o MASTER-PLAN (§10, módulo 0.26, linha 568) apresenta o opt-in como decisão deliberada e restrita ("Para não bloquear bancos gerenciados anteriormente..."), sem nenhuma advertência de que ele derrota a regra que o próprio plano descreve. O plano não registra F3.17 como problema — ver §4, divergência D5.

---

## 3. Duplicação e conflitos Manus × Musa

### 3.1 Conflito confirmado: módulo 08 reverte a decisão de compatibilidade legada do módulo 00-30

- **Decisão da Manus (00-30):** `payload_contract` aditivo; "Mensagens legadas sem contrato continuam distinguíveis e compatíveis" (MASTER-PLAN §10, módulo 0.30). O codec rejeitava só contratos *incompatíveis declarados*.
- **Decisão da Musa (08):** contrato **obrigatório** — `cooperation/team.py:71`: `raise ValueError("payload_contract é obrigatório: mensagem cooperativa sem semântica declarada é recusada.")`. Publicar sem contrato é recusado no bus; snapshots v1 com mensagem sem contrato não carregam mais.
- **Prova nos testes:** dois testes da Manus foram **invertidos**, não adaptados:
  - `test_legacy_message_without_contract_remains_explicitly_decodable` → `test_message_without_contract_is_refused_at_publish` (`tests/test_cooperative_payload_contract.py`);
  - `test_v1_bus_snapshot_loads_messages_as_legacy` → `test_v1_bus_snapshot_with_legacy_message_is_refused` (mesmo arquivo).
- **Classificação:** conflito real de desenho, não duplicação. A reversão é defensável (um canal sem contrato é um canal opaco — a tese do módulo 08), mas quebra compatibilidade com snapshots v1 e com qualquer publicador legado, e contradiz o que o plano registra como decisão da 00-30. **Precisa de confirmação explícita do usuário** (decisão pendente D-2, §6).

### 3.2 Conflito parcial: módulo 13 remodela o journal da Manus (00-31)

- A Manus (00-31) desenhou o journal com `DispatchFailure` serializável contendo o evento inteiro e `failures_snapshot()`/`restore_failures_snapshot()` com round-trip.
- A Musa (13) trocou o tipo dos registros de recusa para `ContentRefusal` (só metadados, sem campo de evento) e excluiu falhas de conteúdo não-PUBLIC dos snapshots (contadas em `excluded_secret_failures`). É quebra de API intencional e documentada no `IMPLEMENTACAO-RESUMO.md` (pontos de atenção na integração). O teste `test_event_failure_journal.py` foi adaptado (declaração de `allowed_access={AccessClass.RESTRICTED}` no subscribe, módulo 06) sem enfraquecer asserções — a asserção de round-trip do evento RESTRICTED continua.
- Classificação: **override intencional e documentado**, não duplicação. A contrapartida (falhas de conteúdo secreto perdem o retry ao cruzar um snapshot) é assumida nos relatórios dos módulos 13/15.

### 3.3 Sem duplicação: a Musa unificou onde a Manus tinha dois mecanismos

- **Sanitizadores (módulo 01):** uma única denylist unificada `PRIVATE_KEYS` (`memory/access_policy.py:184`, "união das listas antes duplicadas"); `_agent_safe_payload = sanitize_for_agent` (`memory/collective_memory.py:98`) — alias, não segundo sanitizador. O cabeçalho de `access_policy.py:27` e `:226` declara explicitamente "para não haver uma segunda denylist". Nenhuma segunda denylist existe em `src/` (busca por `denylist`/`DENYLIST` só encontra `access_policy.py` e comentários).
- **Classificação de conteúdo:** `classify_payload()` é reusada pelos módulos 10, 13, 15, 16, 17, 18 e 19 (sem segunda classificação — declarado em cada relatório e confirmado no código: `authorized_event_view()` em `engine/events.py` é a função pública única da regra de entrega).
- **Definição de entidade-objetivo:** a Musa unificou `_is_goal_entity` — o duplicado local em `domain/sensors.py` virou alias da definição única em `engine/entity.py:is_goal_entity` (módulo 20, diff de `sensors.py`).

### 3.4 Deriva de desenho: o módulo 07 criou uma terceira família de válvulas `allow_legacy*`

- A comparativa criticava o padrão Manus de "dois sistemas, não um" (modo estrito opt-in + válvulas `allow_legacy*` em 5 arquivos). A Musa **reproduziu o padrão**: `allow_legacy_interface` (módulo 07) aparece como parâmetro em `domain/brain.py:73` (docstring), `domain/individual.py:661-687`, `evolution/brain_upgrade.py:41-52`, `examples/run_a_to_b_population.py:105-111` e `engine/episode.py` (attach/expand).
- Atenuante verificado: **nenhum código de produção passa `allow_legacy_interface=True`** (só docstrings o mencionam). O default é `False` em todos os pontos. O risco é latente, não ativo — mas o padrão que a comparativa apontou como problema estrutural agora tem três famílias (`allow_legacy`, `allow_legacy_namespace_adoption`, `allow_legacy_interface`) em vez de duas.
- Nota de cobertura: `tests/test_chat_decision_compat.py` passou a chamar `expand_brain(..., allow_legacy_interface=True)` — o teste continua provando o mesmo comportamento, mas agora exercita o caminho legado, não o caminho carimbado.

### 3.5 Adaptação, não conflito: `EventBus` fail-closed (módulo 06)

- Na base Manus, `subscribe` **não tinha** parâmetro de autorização (`engine/events.py:120` na base Manus: `def subscribe(self, event_name, handler)`). A Musa introduziu `allowed_access` com default fechado (só PUBLIC, `engine/events.py:900-925`). Não há default Manus a ser contrariado — é preenchimento de uma lacuna documentada ("nenhum consumidor filtra", comparativa §3.1).
- O opt-in do produtor da Manus (00-25) foi preservado: `require_context: bool = False` continua o default (`engine/events.py:867`); em modo standalone, `None` mantém o fallback PUBLIC. A Musa mitigou esse fallback por outro lado (módulo 10: verificação de conteúdo na entrega, que recusa conteúdo secreto mesmo com classe declarada PUBLIC).

### 3.6 Adaptação, não conflito: autorização do `ContactSensor` (módulo 17)

- `domain/sensors.py` declara `_CONTACT_SENSOR_ACCESS = frozenset({AccessClass.RESTRICTED, AccessClass.MISSION_SECRET})` e o sensor lê via `world.recent_events_for(...)`. É autorização do **código** do sensor (a saída é um bit; nenhum campo chega ao cérebro), documentada no próprio código como follow-up (redação por campo) e não como bypass silencioso. Não conflita com desenho da Manus — nenhum desenho da Manus previa autorização por sensor — mas cria um precedente: código de sensor passa a deter autorização MISSION_SECRET. Decisão pendente D-6, §6.

### 3.7 O que a Musa corrigiu que a Manus já tinha corrigido de outro jeito — nenhum caso

Não foi encontrada duplicação de correção: nenhum módulo 01–20 reimplementa algo que um módulo 00-x já resolvia. Os casos próximos são os §3.1 e §3.2 (reversão/override, não duplicação) e o §3.3 (unificação, não duplicação). A única sobreposição parcial é o módulo 07 estender os contratos de interface (00-29, só snapshots) para `attach_brain`/`observe()`/`expand_brain`/replay — extensão declarada, não reimplementação.

---

## 4. MASTER-PLAN vs estado consolidado — divergências concretas

O plano (`audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md`, 631 linhas) **não foi atualizado** por nenhum commit da Musa nem da Manus após 00-31. Contém **0 ocorrências** de `musa`, `module-01` … `module-20` ou `comparative`. Divergências concretas (não é reescrita do plano — apenas registro):

| # | Afirmação do plano | Estado consolidado | Linha(s) |
|---|---|---|---|
| D1 | Cabeçalho: "Nenhuma correção de produção ou teste foi iniciada." | **Falsa.** 95 commits de implementação na branch (80 Manus + 15 Musa), 27.280 linhas adicionadas vs `main`, suíte executada repetidamente. | 7 |
| D2 | Cabeçalho: "Base consolidada: `a5a8bca1…`" | **Não é ancestral da `main`** (já registrado na comparativa §10); a branch está em `1c6888b0`. | 6 |
| D3 | §9: "Não foi executada suíte de testes nesta consolidação." | **Falsa.** Suítes executadas: Manus 2.342, Musa até 2.619 (esta frente reexecutou: 2.619 passed, §5). | §9 |
| D4 | §10 congelado no módulo 0.31; "Próxima unidade: revalidar o portão integrado e selecionar somente a próxima lacuna comprovada" | **Cadeia abandonada.** O trabalho seguinte foram os módulos 01–20 da Musa, que não constam no plano, sem revalidação de portão antes deles. O plano não registra nenhuma das 20 unidades. | §10, fim |
| D5 | §10, módulo 0.26: o opt-in de adoção de legado é apresentado como decisão deliberada e restrita, sem advertência | **Omite a regressão.** O mesmo opt-in é a regressão F3.17 (comparativa §7), revalidada aberta (§2). O plano não a registra como problema nem como risco. | 568 |
| D6 | §5, portão da Fase 0: "todo dado tem identidade, classificação e versão" | **Não atendido.** Eventos de bootstrap continuam sem identidade (o próprio plano admite, linha 559); nenhum teste de portão existe (§1.2). Os módulos 01–20 avançam, mas o portão continua sem critério executável. | 207-213, 559 |
| D7 | §2.2: "Não confundir imobilidade com ausência de atividade cognitiva." | **Princípio violado pelo código.** −50 por 10 passos imóveis continua em `engine/episode.py:1090`; `minimum_score = −30` continua em `evolution/lifecycle.py:24`. | 36-42 |
| D8 | §7, critério 4: "Dados privados, coletivos e restritos têm política uniforme em todos os caminhos." | **Não atendido.** Residuais documentados pelos próprios módulos: `DEBUG` sem política própria de assinatura; `read_all_messages` (arquivamento/operador) sem visibilidade por envelope; `world.events` com acesso direto (o atributo não é barreira); nome do evento, sequência e tick visíveis na visão redigida. | 302-325 |
| D9 | §7, critério 7: "Sensores e ações têm semântica versionada e compatibilidade comprovada." | **Parcialmente atendido, com ressalva registrada pelo próprio módulo 07:** o vocabulário de papéis do codec cooperativo não entra na assinatura — um codec com o mesmo formato mas vocabulário diferente passa na verificação. E o portão episódico é vazio (§1.4). | 302-325 |
| D10 | §7, critérios 9, 10, 11: espera/investigação, hipóteses, transferência | **Não atendidos, sem mudança.** −50/pressão intactos (§1.5); zero unidades de hipótese ou transferência comportamental (§1.3). | 302-325 |
| D11 | §3.1, P0 "Recuperação e isolamento": checkpoints/snapshots sem identidade universal | **Parcialmente atendido.** 00-29/07 vincularam snapshots e cérebros; mas F3.17 (§2) mantém o bypass de isolamento no banco coletivo. | 82-103 |

**O que o plano acerta e a Musa confirma:** o diagnóstico do §3.1 (vazamento por API genérica, experiências filtradas/não classificadas, isolamento por diretório sem identidade obrigatória) foi confirmado na execução — os módulos 01–20 encontraram e fecharam caminhos que o plano não nomeava (`recent_events`, retorno de `dispatch_pending()`, identificadores de envelope, acesso a entidades). O plano erra no **registro do estado**, não no diagnóstico.

---

## 5. Testes da Manus — quebrados ou enfraquecidos?

### 5.1 Suíte completa executada por esta frente — RESULTADO REAL

```text
cd /tmp/nlg-consol-g-test   # cópia temporária da branch consolidada 1c6888b0
PYTHONPATH=src /home/hatch/workspace/nlg-musa-venv/bin/python -m pytest -q -p no:cacheprovider
# 2619 passed, 66 subtests passed in 218.05s (0:03:38), exit 0, 0 falhas
```

**Confirma o número declarado** (2.619 passed, 66 subtests, IMPLEMENTACAO-RESUMO.md). Aritmética fechada: base Manus 2.342 − 7 casos removidos como mudança intencional (módulo 05: 1 teste de `apply_progress_feedback` + 3 testes de `report_wrong_path`, um deles parametrizado ×4) + 284 testes novos = **2.619**. Coleta independente confirma: `pytest --collect-only tests/test_musa_*.py` → **284 tests collected**.

### 5.2 Nenhum teste da Manus foi quebrado — 22 arquivos de teste não-Musa alterados, todos por adaptação ou mudança intencional

Nenhum arquivo de teste foi removido. As 18 linhas de `assert` removidas em testes não-Musa estão todas contabilizadas:

| Alteração | Arquivos | Natureza |
|---|---|---|
| Remoção de `apply_progress_feedback` / `report_wrong_path` (módulo 05) | `test_domain_experience_scoring_movement.py`, `test_episode_collective_queries.py` | **Mudança intencional de comportamento**: asserções de exposição/punição viraram asserções de ausência (`wrong_paths == 0`, `path.wrong` sem efeito). 7 casos removidos, contabilizados em §5.1. |
| Contrato cooperativo obrigatório (módulo 08) | `test_cooperative_payload_contract.py`, `test_cooperative_codec_edges.py`, `test_team_bus_and_board.py`, `test_team_cooperation.py`, `test_cooperative_decision_codec.py`, `test_cooperative_population_factory_interface.py` | **Inversão intencional** de 2 testes (§3.1) + adição de contrato válido nos demais (helper `_contract`). Nenhuma asserção de comportamento enfraquecida — o comportamento novo é mais restritivo. |
| Carimbo de interface nos cérebros (módulo 07) | `test_episode_collective_queries.py`, `test_chat_decision_compat.py`, `test_body_profiles.py`, `test_memory_sensor_integration.py`, `test_modular_individual_behavior.py`, `test_integration_consolidation.py`, `test_individual_planning.py` | **Adaptação**: cérebros de teste passam `interface=runner.observation_interface()`; fake `_ReplayPolicy` aceita `interface_signature=None`. Nenhuma asserção removida. Ressalva: `test_chat_decision_compat.py` usa `allow_legacy_interface=True` (§3.4). |
| Sanitização de `pending_rewards()` (módulo 02) | `test_episode_collective_queries.py` (asserção `rewards[0]["payload"]["consequence"]["cell"] == {"x": 7, "y": 200}` removida) | **Mudança intencional**: asserção de exposição virou asserção de ausência. |
| Journal do EventBus (módulos 06/13) | `test_event_failure_journal.py` | **Adaptação**: subscribe declara `allowed_access={AccessClass.RESTRICTED}`; asserção de round-trip mantida. |
| Esquema v2 do EpisodeRecorder (módulo 16) | `test_episode_replay.py`, `test_episode_memory_repository.py` | **Adaptação**: versão rejeitada passa de 2 para 3. |
| Autorização em leitura ao vivo (módulo 17) | `test_interactions_scenario_sensors_physics.py` | **Adaptação**: helper `_events` declara autorização completa; nenhuma asserção alterada. |
| Acesso a entidades (módulo 20) | `test_objective_conditions.py`, `test_episode_collective_queries.py` (fixtures) | **Adaptação**: harness usa `get_entity_for` / conteúdo PUBLIC genuíno (`zone_id: "door-1"` em vez de `"goal"`). |
| `run_a_to_b` / helpers | `test_example_run_a_to_b_helpers.py`, `test_example_run_a_to_b_main_loop.py`, `test_example_run_a_to_b_make_life.py` | **Adaptação** às novas assinaturas/comportamentos (interface, autorização). |

**Veredicto do item 5:** nenhum teste da Manus foi quebrado ou enfraquecido silenciosamente. Todas as mudanças em testes existentes são adaptações a comportamentos novos mais restritivos ou inversões intencionais documentadas (módulos 05, 08, 13). A única ressalva de cobertura é a do §3.4 (um teste passa a exercitar o caminho legado de interface).

---

## 6. Decisões pendentes do usuário reveladas por esta frente

| # | Decisão | Contexto |
|---|---|---|
| D-1 | **F3.17: remover `allow_legacy_namespace_adoption=True` do `CoreService` ou documentá-lo como migração explícita com teste de contaminação?** | §2. É a única premissa de isolamento furada. Recomendação 3 da comparativa (§11, P0) continua sem dono. Enquanto existir, os módulos 01/04/09/11/20 assumem um isolamento que o fluxo gerenciado não garante no caso de reuso/retomada. |
| D-2 | **Confirmar a reversão do módulo 08 contra a decisão 00-30?** | §3.1. Contrato cooperativo obrigatório quebra snapshots v1 sem contrato e publicadores legados. Se confirmada, o plano (§10, 0.30) e o relatório 00-30 precisam registrar a reversão; se não, é preciso um caminho de migração para mensagens legadas. |
| D-3 | **Fiar o portão de interface no replay episódico (G-1) ou declarar o replay episódico intencionalmente sem portão?** | §1.4. Opções: (a) passar `interface_signature` em `decide()` (`episode.py:1569`) e carimbar episódios na gravação; (b) documentar que o replay episódico, ligado por padrão no coordenador, reutiliza episódios sem verificação de interface. O status "RESOLVIDO" da compatibilidade semântica do replay episódico depende desta decisão. |
| D-4 | **O MASTER-PLAN continua sendo o registro vivo?** | §4. Cabeçalho, §9 e §10 estão falsos/desatualizados; 11 divergências listadas. Decidir: atualizar o plano (congelar escopo, registrar 00-24–00-31 e 01–20, corrigir D1/D3/D5), ou declará-lo superseded pelos relatórios de módulo e pela comparativa. |
| D5 | **A Fase 0 fecha com os módulos 01–20, ou o que falta?** | §1.2. O portão continua sem teste executável; a cadeia "próxima unidade" do plano foi abandonada. Decidir o critério de fechamento (recomendação 1 da comparativa) antes de qualquer nova unidade 00-x ou 21+. |
| D-6 | **Aceitar autorização MISSION_SECRET em código de sensor (`ContactSensor`) ou financiar redação por campo?** | §3.6. Precedente: código de sensor detém autorização secreta. A alternativa (redação por campo) é follow-up documentado, não implementado. |
| D-7 | **Política para válvulas `allow_legacy*`?** | §3.4. Três famílias agora (`allow_legacy`, `allow_legacy_namespace_adoption`, `allow_legacy_interface`). Decidir se o padrão opt-in continua aceitável ou se há plano de unificação/remoção — o padrão é o mesmo que a comparativa apontou como "dois sistemas, não um". |
| D-8 | **Destino das branches divergentes (recomendação 2 da comparativa, ainda aberta).** | Observado neste trabalho: além de `main`, Manus (`004c4e9a`) e consolidada (`1c6888b0`), existe no origin a branch `musa-pre-consolidacao-2026-12-08` (vista no `fetch`; conteúdo não examinado por esta frente). Quatro linhas divergentes agora. |
| D-9 | **Follow-up pendente anterior, não resolvido por esta frente:** contar no digest a primeira visão por membro (`discovery.known` com `globally_validated=False`) para restaurar as linhas de descoberta ao vivo (módulos 10–11). | Registrado no IMPLEMENTACAO-RESUMO.md; causa pré-existente à base `004c4e9a`, fora do escopo desta frente. |

---

## Resumo executivo (resposta ao pedido)

**Premissas confirmadas:** proibição do `GoalVectorSensor` (`sensors.py:265,268`); envelope `AccessClass` + classificação explícita (00-25); namespace por experimento (exceto §2); contratos de interface como base (00-29); journal do `EventBus` como base (00-31); sanitização unificada sem duplicação; suíte verde com o número declarado (2.619 passed, 66 subtests, 0 falhas, reexecutado por esta frente).

**Premissas caídas:**
1. **G-1 — o portão de interface do módulo 07 no replay episódico:** o episódio não fornece sua assinatura nesse caminho (`episode.py:1569-1574`); episódios nunca carregam `interface_signature` no nível superior; nenhum teste cobre o caso. O portão é vazio onde o coordenador o deixa ligado por padrão.
2. **O enunciado "arquivos centrais byte-idênticos à main":** `brain.py`, `scoring.py` e `decision.py` mudaram — mas só com proteção/identidade, sem cognição; `exploration.py`, `individual_planning.py`, `semantic_memory.py` e `backup.py` seguem byte-idênticos. A tese ("solver A→B protegido, não motor geral") sai reforçada, não enfraquecida.
3. **O MASTER-PLAN como registro do estado:** 11 divergências concretas (§4); cabeçalho e §9 falsos; §10 congelado em 0.31.

**Premissa em risco:** isolamento por namespace — **F3.17 continua presente e aberta** (`service/core_service.py:971`, `allow_legacy_namespace_adoption=True`; guarda em `memory/world_knowledge.py:222-230`). É o único bypass de isolamento sem teste de contaminação, atinge exatamente o banco coletivo que os módulos 01/04/09/11/20 protegem, e morde no caso de reuso/retomada do fluxo gerenciado. O plano o apresenta como decisão deliberada, sem advertência.

**Estado da regressão F3.17:** **ABERTA, revalidada nesta frente, fora do escopo dos módulos 01–20.** Nenhum módulo a tocou; o relatório do módulo 20 a registra aberta. A decisão sobre ela (D-1) é a pendência de maior prioridade desta frente, seguida pela confirmação da reversão do módulo 08 (D-2) e pelo reparo ou declaração do portão episódico (D-3).
