# Auditoria independente — Vazamento de B e invariantes 1–11

**Fatia:** 03 — Vazamento de B e invariantes 1–11
**Repositório:** https://github.com/Kyra2214/NeuralLinkGame
**Base auditada (main):** `962c421b2da03fb994c10b5ba52314ceb73327d3`
**Branch de comparação:** `origin/fix/key-door-chat-stall-audit-2026-12-07` (HEAD `004c4e9a`, contém `main`; +133 arquivos, +11.354 linhas segundo o diff)
**Método:** somente leitura. Clone próprio em `/tmp/nlg-bleak`; nenhuma alteração de arquivo, commit, push, PR ou banco de dados. Leitura integral de `REGRAS_DO_PROJETO.md`, do plano mestre (`audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md`, 631 linhas, extraído da branch via `git show`) e do código real em `src/neural_link_game/` (33.174 linhas Python), com greps dirigidos e leitura de funções. `pytest` não está instalado neste ambiente, por isso **nenhum teste foi executado por mim**; as afirmações sobre testes baseiam-se na leitura do código dos testes.
**Limite de método:** quatro levantamentos paralelos foram delegados a subagentes; apenas o de recompensas/penalidades foi entregue integralmente no meu contexto. Os de sensores, memória/chat e persistência concluíram, mas seus relatórios completos não chegaram a mim — **verifiquei diretamente essas três fatias no código** (as evidências citadas abaixo são todas de leitura própria), e assinalo onde uma conclusão depende de trecho que só li parcialmente.

## 0. Resumo executivo

**Não há vazamento de B no fluxo padrão A→B.** No caminho executado por `examples/run_a_to_b_population.py`, o `GoalVectorSensor` é removido, os raios ignoram a zona GOAL, a proximidade ignora entidades-objetivo, a seleção não usa distância e não há recompensa por aproximação. Isso está confirmado no código e coberto por testes de regressão.

**Mas o segredo de B não é uma propriedade da arquitetura — é uma propriedade da configuração.** Na `main`, existe um canal funcional e documentado que entrega direção e distância de B ao cérebro, bastando um booleano no metadata da fase (`allow_goal_guidance=true`). O próprio plano mestre (§2.2) proíbe introduzir `goal_vector` como atalho, e a branch de auditoria o remove por completo. Ou seja: **a `main` contradiz o plano mestre que ela mesma deveria implementar.**

Os 5 achados mais importantes:

1. **Vazamento comprovado por rota autorizada (inv. 1, 2):** `GoalVectorSensor.read()` devolve `(dx, dy, distância)` normalizados de B (`domain/sensors.py:221-237`); `build_sensors_from_config()` o constrói quando `allow_goal_guidance=true` (`domain/sensors.py:656-665`); `PhaseLoader` lê esse booleano do metadata da fase (`engine/phase_loader.py:50-52,89`). A branch de auditoria proíbe o sensor e a flag (`git diff` sensores). Vazamento real, não hipotético — só não está ligado no fluxo padrão.
2. **Sanitização por lista de nomes é furável por apelidos (inv. 2, 8):** `_COLLECTIVE_PRIVATE_KEYS` (`memory/world_knowledge.py:37-42`) e `_AGENT_PRIVATE_KEYS` (`memory/collective_memory.py:92-99`) removem chaves conhecidas, mas não conhecem `goal_vector`, `goal_position`, `goal_direction`, `goal_distance`, `target_position`, `destination`, `waypoint`, `cell_x`/`cell_y`, `bearing` nem `distance_to_goal`. Um payload com qualquer um desses nomes passa intacto; a branch amplia a lista. Não há política positiva (allowlist por classe de acesso) na `main` — não existe `AccessClass` em `src/` na `main`.
3. **A célula-objetivo é herdada como qualquer célula (inv. 4, risco real):** ao vencer, o agente registra a célula de B como visita espacial (`engine/episode.py:1322-1346`, `_record_spatial_visit`, sem exclusão de célula-objetivo) e ela vira conhecimento herdado (`spatial_map_knowledge`, `engine/episode.py:1291-1320`). O mapa individual alimenta o cérebro com extents/densidades direcionais (`engine/individual_map.py:105-150`), um gradiente em direção ao território conhecido — que inclui B. Não é uma rota explícita, mas é orientação indireta embutida no desenho, sem nenhum teste que a delimite.
4. **Replay coletivo é inerte por contradição interna — o que salva o inv. 4 por acidente (inv. 4, 5, 6):** `query_for_agent()` sanitiza `state`/`action` (`memory/collective_memory.py:601`), mas `MemoryReplayPolicy.select_action()` exige exatamente `payload["state"]` e `payload["action"]` (`memory/decision.py:51-63`). Em produção o replay coletivo nunca casa; além disso `run_a_to_b_population.py:380` e `evolution/coordinator.py:374` fixam `memory_decision_policy = None`. Conhecimento herdado não vira ordem — mas por dois mecanismos que se anulam, não por uma decisão arquitetural única e testada.
5. **Inatividade e pressão punem exploração válida (inv. 7, problema existente):** −50 após 10 passos parado mesmo com comando de movimento bloqueado (`engine/episode.py:705-726`, consagrado por teste); não existe "espera necessária". A pressão de −10 só adia a cobrança durante exploração válida e cobra tudo de uma vez depois (`evolution/exploration.py:101-109`; `engine/episode.py:740-753` define "exploração válida" de forma estreita: célula nova para o indivíduo ou item/porta). Contradiz `REGRAS_DO_PROJETO.md` §§2.2, 2.5 e 4.

## 1. Tabela de classificação por invariante

| # | Invariante (conforme missão §5) | Classificação | Resumo de uma linha |
|---|---|---|---|
| 1 | B permanece exclusivamente no avaliador | **Problema existente** (rota autorizada); confirmado no fluxo padrão | Avaliador (`engine/objectives.py`) é separado, mas `GoalVectorSensor` + `allow_goal_guidance` entregam B ao cérebro por configuração |
| 2 | Nenhum vazamento de B por APIs genéricas ou caminhos indiretos | **Problema existente** | Sanitização por nomes furável por apelidos; mapa herdado e `phase-solution` são canais indiretos sem barreira positiva |
| 3 | Experimentos permanecem isolados | **Parcial** | Isolamento por diretório/arquivo; `experiment_id` não existe em `memory/`, `persistence/` nem `engine/episode.py` na `main` |
| 4 | Conhecimento herdado não vira ordem ou rota obrigatória | **Parcial** | Não há imposição explícita; replay coletivo inerte e `policy=None`; mas mapa herdado e `LearnedSkillSensor` orientam sem decisão de uso |
| 5 | Receber conhecimento ≠ aceitá-lo ou compreendê-lo | **Parcial** | Chat espacial tem decisão neural aceitar/ignorar; sensores semânticos e herança alimentam o cérebro automaticamente, sem exame |
| 6 | Aceitar conhecimento ≠ utilizá-lo | **Parcial** | Aceite de mapa vira features automaticamente; replay exige match exato (distância 0); não há estágio "aceito mas não usado" para o semântico |
| 7 | Exploração, espera, observação e investigação não são desperdício | **Problema existente** | −50 por parado com comando; pressão −10 com catch-up; critério estreito de exploração válida |
| 8 | Memórias preservam proveniência e evidências | **Parcial** | Proveniência (autor, geração, episódio, tick, evidência) é registrada e validação exige 2 fontes; mas `interpret()` dá confiança 1,0 a 1 mensagem e `next_observation` da solução sobrevive à sanitização |
| 9 | Compatibilidade semântica não é inferida só por nomes ou dimensões iguais | **Parcial** (corrigido após os levantamentos paralelos — ver §17) | Envelopes versionados e checagem de dimensão são fortes e testados; mas não existe contrato semântico (`interface_contract.py` ausente) e `action_schema` é string livre |
| 10 | Falhas de persistência não apagam silenciosamente informações | **Parcial** | Falhas levantam exceção (não são engolidas); mas commit parcial entre 2 arquivos é possível e a janela de perda do WAL `NORMAL` é documentada, sem journal de reparo |
| 11 | Sem recompensas/penalidades que revelem indiretamente a localização de B | **Parcial** | Caminho vivo limpo (sem recompensa por proximidade; fitness binário); mas `apply_progress_feedback` (±1 por distância) e `report_wrong_path` (−1) existem como código-morto/latente |

## 2. Invariante 1 — B exclusivamente no avaliador

### 2.1 O que está certo (fluxo padrão)

- O avaliador é `ObjectiveSystem` (`engine/objectives.py:26-57,197-377`): avalia condições de objetivos no mundo e emite `objective.completed` / `phase.won`. Nenhum campo de objetivo ou status é incluído na observação do cérebro (`engine/episode.py:375-398`, `_compute_observation`: sensores + decisão de chat + mapa individual + contexto de oferta + flag de publicação).
- `individual_progress()` retorna só o binário (`evolution/evaluation.py:46-56`): `1.0 if completed else 0.0`, com comentário explícito de que aproximação espacial "não é evidência autorizada".
- `goal_position()` (`lab/learning_analysis.py:45-58`) e o `_progress()` por distância (`lab/learning_analysis.py:118-133`) vivem só na análise do pesquisador (`service/core_service.py:714-725`, `_experiments_learning`; `lab/evolution_benchmark.py:35,91`). Não alimentam cérebro, score ou seleção. Ressalva científica (não de segredo): o progresso por distância a B é usado como indicador de "aprendizagem" — métrica derivada de B, legítima para o pesquisador, mas que não deve ser lida como prova de aprendizagem (plano mestre §2.4).
- O fluxo A→B sanitiza ativamente (`examples/run_a_to_b_population.py:276-295`): remove `GoalVectorSensor`, força `ignored_entity_types ∪ {"goal"}` nos raios e retira `"goal"` dos alvos de proximidade. Comentário no local: "O destino existe para o motor verificar a vitória, mas não entra nas observações."

### 2.2 O problema comprovado: a rota autorizada

`domain/sensors.py:197-237` — `GoalVectorSensor` é um sensor funcional que devolve direção e distância de B:

```python
# sensors.py:221-237
def read(self, world, observer_id):
    ...
    delta = nearest.transform.position - observer.transform.position
    distance = hypot(delta.x, delta.y)
    ...
    return (delta.x / scale, delta.y / scale, distance / scale)
```

`domain/sensors.py:656-665` — `build_sensors_from_config()` constrói o sensor quando a fase autoriza:

```python
elif sensor_type == "goal_vector":
    if not allow_goal_guidance:
        raise ValueError("goal_vector exige autorização explícita da fase; ...")
    sensors.append(GoalVectorSensor(max_distance=float(max_distance)))
```

`engine/phase_loader.py:50-52,89,104-106` — a autorização vem do metadata da fase, validada como booleano explícito (a falha antiga do `bool("false")`, registrada em `audit-notes/module-12.md:72`, foi corrigida na `main` — o teste `tests/test_phase1_goal_leakage_regressions.py:52-58` cobre valores não-booleanos). E `domain/individual_snapshot.py:132-142,171-179,257-260` — snapshots com `goal_vector` só são restaurados com `allow_goal_guidance=True` em `from_dict` **e** em `instantiate`.

Isto é um vazamento comprovado por construção: qualquer fase (ou snapshot) com `"allow_goal_guidance": true` + `"agent_sensors": [{"type": "goal_vector"}]` entrega B ao cérebro. Não encontrei nenhuma fase de referência que o habilite (`examples/reference_maps.py` não define a flag), e o fluxo A→B o remove — por isso classifico como **problema existente na rota genérica, confirmado ausente no fluxo padrão**, e não como vazamento ativo em produção. Mas ele contradiz diretamente o plano mestre §2.2 ("Não introduzir `goal_vector` … como atalhos para orientar o indivíduo") e `REGRAS_DO_PROJETO.md` §1 ("Nunca fornecer … direção, distância, rota, posição").

**A branch de auditoria fecha a rota:** no diff `main → origin/fix/key-door-chat-stall-audit-2026-12-07`, `GoalVectorSensor.read()` e `nearest_target()` passam a levantar `ValueError("GoalVectorSensor é proibido…")`, `build_sensors_from_config()` rejeita `allow_goal_guidance=true`, e `proximity` para `"goal"` passa a ser sempre proibido. A branch também introduz `InterfaceContract` com `access_class` em `SensorDescriptor`. Ou seja, a correção existe — **não está na `main`**.

Inconsistência menor, mesmo tema: `_sensor_from_dict` (`domain/individual_snapshot.py:261`) restaura `ProximitySensor` sem verificar `"goal"` em `target_types`, ao contrário do caminho de configuração. É inócuo hoje porque `ProximitySensor.read()`/`nearest_target()` (`domain/sensors.py:251-283`) excluem entidades-objetivo por `_is_goal_entity()` independentemente da configuração — mas a divergência entre os dois caminhos mostra que a barreira vive em três lugares diferentes, não num só.

## 3. Invariante 2 — Sem vazamento por APIs genéricas ou indiretos

### 3.1 Sanitização por lista de nomes (o mecanismo atual)

Duas listas independentes fazem o mesmo trabalho com conjuntos diferentes:

- `memory/world_knowledge.py:37-42` — `_COLLECTIVE_PRIVATE_KEYS`: remove `action`, `vector`, `coordinates`, `position`, `x`, `y`, `cell`, `area`, `route`, `path`, `waypoints`, `direction`, `heading` etc. Aplicada na publicação (`_validate_message`, `:780-812` — e `area-discovery` é rejeitada por inteiro) e em todas as leituras (`:451,906,981,1009`).
- `memory/collective_memory.py:92-99` — `_AGENT_PRIVATE_KEYS`: conjunto parecido (inclui `state`, `observation`, `previous_cell`, `entry_direction`), aplicado em `query_for_agent` (`:601`).

O que **não** está em nenhuma das duas listas na `main`: `goal`, `goal_vector`, `goal_position`, `goal_direction`, `goal_distance`, `target`, `target_position`, `target_direction`, `target_distance`, `destination`, `destination_position`, `waypoint` (singular — só `waypoints` está), `objective_location`, `objective_position`, `objective_direction`, `objective_distance`, `distance_to_goal`, `distance_to_target`, `bearing`, `cell_x`, `cell_y`, `target_x`/`target_y` (estes dois últimos estão, mas `cell_x` não). A sanitização é por **nome exato da chave** (normalizado: minúsculas, `-`/espaço → `_`): qualquer apelido novo passa, e valores numéricos sob chaves inocentes (ex.: uma lista `[3.0, 0.0]` sob `"hint"`, ou texto `"vá para (3,4)"` sob `"lesson"`) passam sem qualquer exame semântico. Não há allowlist nem classificação positiva de campos desconhecidos: o default é **permitir**.

A branch confirma o diagnóstico: o diff de `world_knowledge.py` amplia a lista com exatamente esses apelidos (`goal_vector`, `goal_position`, `goal_direction`, `goal_distance`, `target_position`, `destination`, `waypoint`, `objective_location`, `distance_to_goal`, `bearing` etc.) e o plano mestre §10 registra que o módulo 0.1 fez isso após revalidação — mas observa que "ainda não demonstra uma política positiva baseada em classificação de acesso para campos desconhecidos". Na `main`, `grep -rn "AccessClass\|access_class" src/` retorna **zero** ocorrências: a classificação de acesso só existe na branch (`engine/events.py`, `AccessClass` com `MISSION_SECRET`).

### 3.2 Canais indiretos verificados

- **Raios e proximidade (confirmado limpo):** `RaySensor` ignora `"goal"` por padrão (`domain/sensors.py:313-320`) e `_prepare_targets` exclui qualquer entidade com `CircularZone(ZoneKind.GOAL)` mesmo com outro `entity_type` (`:366-376`, via `_is_goal_entity`, `:188-195`). `ProximitySensor` exclui entidades-objetivo (`:251-270`). Teste `tests/test_phase1_goal_leakage_regressions.py:77-84` cobre zona GOAL com tipo textual alternativo (`"beacon"`). Ressalva: a categoria do raio (`_entity_category_code`, `domain/sensors.py:704-717`) atribui código 3 a `"goal"` — irrelevante na prática porque o alvo nunca é incluído, mas o código de categoria de B existe no vocabulário do sensor.
- **Mapa individual herdado (risco real, §5 abaixo).**
- **`phase-solution` (risco real, §6 abaixo).**
- **Chat espacial (canal morto na `main`, §6 abaixo).**
- **Observabilidade do pesquisador:** `lab/render_spatial_map.py` e `core_service._experiments_learning` expõem B ao pesquisador, não ao agente — fora do escopo do invariante, desde que os artefatos não sejam realimentados como entrada do cérebro. Não encontrei realimentação.

## 4. Invariante 3 — Experimentos isolados

**Parcial.** O isolamento na `main` é por **diretório/gerenciador**, não por identidade obrigatória por registro:

- `grep -rln "experiment_id" src/neural_link_game/` retorna apenas `service/core_service.py`, `lab/*`, `evolution/coordinator.py`, `distribution/portable.py`, `examples/run_a_to_b_population.py`, `__main__.py`. **Zero ocorrências** em `memory/*.py`, `persistence/*.py` e `engine/episode.py`. `CollectiveMemory.__init__(database_path)` (`memory/collective_memory.py:122-128`) e `WorldKnowledgeMemory.__init__` (`memory/world_knowledge.py:120-...`) não recebem `experiment_id`.
- O que isola, na prática: cada execução usa arquivos SQLite próprios (slots individuais em `population_memory.py:752-780`, `acquire()`; bancos separados por experimento no `lab/repository.py` / `coordinator`). E `episode.py:1217-1221` (`query_episodic_memory`) consulta só episódios do próprio indivíduo; `spatial_map_knowledge` filtra por `map_id` (`episode.py:1291-1320`).
- O que falta: um registro importado, um banco reutilizado ou um `map_id` colidido atravessa a fronteira sem que nenhum campo o impeça — exatamente o que o plano mestre §9 admite ("não foi demonstrado vazamento normal entre experimentos; foi identificada dependência de isolamento por diretório/manager e ausência de identidade obrigatória em cada registro"). A branch cria `memory/experiment_namespace.py` e passa `experiment_id` a `CollectiveMemory`, `WorldKnowledgeMemory`, `experience_repository`, `generation_checkpoint_repository` e `individual_repository`, com rejeição de importação de outro experimento (`collective_memory.py`, diff: `if document.get("experiment_id") != self.experiment_id: raise ValueError`). Correção existente, fora da `main`.
- Agravante: `WorldKnowledgeMemory` aceita `map_id` arbitrário por chamada (`publish_message`, `read_messages`) sem vínculo com experimento; e o chat é lido por `map_id` (`episode.py:1929-1943`). Dois experimentos com o mesmo `phase_id`/revisão e o mesmo diretório de trabalho compartilhariam o mapa.

## 5. Invariante 4 — Herança não vira ordem ou rota obrigatória

### 5.1 O mecanismo da célula-objetivo herdada (risco, não ordem explícita)

Cadeia completa, verificada no código:

1. Ao entrar numa célula nova, `_record_spatial_visit` (`engine/episode.py:1322-1346`) registra a visita no mapa individual, na `WorldKnowledgeMemory` (`record_cell_observation`, atributos `{"block_id": "x:y", "observed": True}`) e na memória individual (`kind="spatial-cell"`, payload com `cell: {"x","y"}`). **Não há exclusão da célula-objetivo**: quando o agente vence, o passo da vitória passa por esse registro antes do teste de `phase_state == "won"` (`episode.py:575-595` registra a célula; `:779-800` marca a vitória). A célula de B entra no acervo espacial como qualquer outra.
2. A herança carrega essas células: `spatial_map_knowledge` (`episode.py:1291-1320`) reúne `spatial-cell` herdadas (`inherited_knowledge`) + locais; `_ensure_individual_map_seeded` (`:456-475`) semeia o mapa individual com elas.
3. O cérebro recebe o mapa como 20 features (`engine/individual_map.py:105-150`): posição normalizada (2), extensão de células conhecidas contíguas em 8 direções (8) e densidade de células conhecidas em 8 setores (8). Se a região conhecida inclui B, os extents/densidades apontam para ela — um gradiente em direção ao território já explorado, que contém o objetivo. O cérebro não recebe "vá para B", mas recebe uma bússola estatística para onde já se andou — e onde se andou inclui onde se venceu.

Isto é **tensão de desenho, não defeito isolado**: `REGRAS_DO_PROJETO.md` §4 determina que "o indivíduo nasce com o conhecimento espacial herdado". O problema é que nada distingue a célula-objetivo das demais, nada marca "esta célula só se conhece porque alguém venceu aqui", e nenhum teste delimita o quanto o mapa herdado pode orientar. A distinção entre "mapa herdado legítimo" e "proxy de B" não existe no código — é o ponto cego central desta fatia. Recomendação: excluir a célula-objetivo do acervo espacial herdável, ou marcá-la com proveniência de vitória e excluí-la das features do mapa, com teste que meça o ganho de um cérebro com mapa herdado vs. sem ele num mapa novo.

### 5.2 Por que não há ordem explícita (o que funciona)

- Não há campo de rota/ordem na herança semântica: `load_inheritance` (`memory/population_memory.py:867-...`) agrega contagens de evidência (`semantic-context`, `learned-skill`, `semantic-relation`, `transition-evidence`) com limiares de validação (`learned-skill` vira `validated` só com ≥3 sucessos e mais sucessos que falhas).
- O replay coletivo é inerte (ver §7): a sanitização remove `state`/`action` antes do replay.
- `run_a_to_b_population.py:380` e `evolution/coordinator.py:123,374,676` fixam `memory_decision_policy = None` — o replay coletivo está desligado no fluxo principal.
- O replay episódico (`memory/decision.py:88-176`, `EpisodicReplayPolicy`) só reutiliza episódios **próprios** e, por padrão, só de sucesso (`successful_episodes_only=True`, `maximum_state_distance=0.0` — match exato de observação). É memória própria, não ordem herdada — mas note: replay de episódio de sucesso no estado exato da vitória **é** a reprodução da trajetória vencedora, passo a passo, quando os estados se repetem. Com distância 0 o alcance é estreito; se o limiar for afrouxado no futuro, vira rota.

### 5.3 `LearnedSkillSensor`: orientação automática sem decisão de uso

`domain/sensors.py:92-121` — o sensor consulta a habilidade validada mais forte para o contexto sensorial atual e injeta **os dois componentes da ação associada** na observação (`(confiança, ação[0], ação[1])`). Não há decisão neural de consultar ou não: a sugestão de ação entra em toda observação. O docstring diz "sem impor a ação", mas impor não é o critério — o critério é que conhecimento aceito alimenta a decisão sem estágio de uso. A ação sugerida foi validada em contexto sem B (os sensores de contexto excluem B no fluxo A→B), o que limita o dano, mas a arquitetura não distingue "habilidade sobre porta" de "habilidade que resolve a missão".

## 6. Invariantes 5 e 6 — Receber, aceitar e usar

**Chat espacial — decisão existe, canal está morto.** `_spatial_chat_decision_features` (`engine/episode.py:1378-1400`) codifica a primeira oferta pendente como `(1.0, dx, dy)` relativos à célula ofertada; `_spatial_offer_context_features` (`:1402-1433`) dá distância, se a célula já é conhecida, etc.; `_resolve_spatial_chat_choice` (`:1435-1460`) aceita (`>0`) ou ignora (`<=0`) por saída neural; `accept_collective_map_message` (`:1465-1514`) incorpora a célula ao mapa com proveniência completa (`shared_by`, `shared_at_tick`, `message_id`, geração/episódio/tick do remetente) e `ignore_collective_map_message` (`:1516-1535`) registra a recusa. Isto é o desenho correto dos invariantes 5/6 para o chat espacial. **Porém** `_pending_collective_map_messages` só é inicializado (`:257`) e carregado no `reset()` (`:2269,2338`) — não encontrei nenhum produtor que o popule na `main` (nenhuma atribuição além da inicialização; as mensagens ingeridas em `_ingest_collective_messages`, `:1633-1781`, vão para `_collective_chat_knowledge` / evidência semântica / overlay, nunca para ofertas de mapa). O canal de oferta espacial com vetor para a célula é código-morto na `main` — e é um vetor para uma célula que pode ser a de B, caso um dia seja ligado sem filtrar a célula-objetivo. Verificar antes de reativar.

**Chat semântico — receber é automático.** `_ingest_collective_messages` interpreta toda mensagem recebida (`_interpret_collective_semantic_message` → `SemanticKnowledgeMemory.interpret`, `memory/semantic_knowledge.py:86-215`) e a evidência vira overlay/features (`CollectiveSemanticSensor`, 4 sinais agregados) sem decisão de aceite por mensagem. A distinção receber/examinar/aceitar/incorporar/usar (plano mestre §7, critério 5) não existe como estados distinguíveis nesse caminho — só existe para o mapa espacial. `interpret()` ainda atribui `confidence = 1.0` a qualquer mensagem cujo `outcome` não seja `partial/unknown/uncertain` (`semantic_knowledge.py:193-196`): uma única mensagem vira "fato" com confiança máxima no nível semântico (a validação de 2 fontes existe na `CollectiveMemory`, não aqui).

**Herança — receber é automático.** `load_inheritance` carrega no nascimento, sem decisão do filho; os sensores semânticos (`SemanticMemorySensor`, `LearnedSkillSensor`, `CollectiveSemanticSensor`) leem a herança em toda observação. Não há "aceito, mas não uso" para conhecimento semântico herdado.

## 7. Invariante 7 — Exploração, espera, observação e investigação não são desperdício

(Esta seção incorpora integralmente o levantamento do subagente de recompensas/penalidades, cujas evidências confirmei por greps próprios.)

- **+2/0 confirmado:** `ScorePolicy.new_discovery=2`, `known_discovery=0` (`domain/scoring.py:36-37`); validação por 2 fontes distintas (`memory/collective_memory.py:333,424`; `engine/episode.py:2000-2062` exige `state/action/consequence`); recompensa tardia deduplicada por `record_id` (`scoring.py:102-127`).
- **−30 suspenso por desenho:** `apply_repeated_cell_penalty()` e `apply_penalty(kind="cell.repeated" ou delta==-30)` levantam `RuntimeError` (`domain/scoring.py:129-147`); `to_dict()` expõe `repeated_cell_status: "suspended"` (`:203-208`). Conforme a regra.
- **D9 −1 confirmado, mas opt-in:** `evolution/repetition.py:113-133` e `evolution/planning.py:170-230` implementam a avaliação contextual (ação com propósito zera; neutra/obstruída zera; trocar de plano não apaga). Mas `contextual_planning_enabled=False` por padrão (`engine/episode.py:271`) — a proteção D9 só existe no fluxo do exemplo/coordenador.
- **−50 inatividade: problema existente.** `engine/episode.py:705-726`: `distance < 1e-4 and not relevant_interaction` acumula passos parados; `relevant_interaction` cobre só 4 eventos (`item.collected`, `door.opened`, `entity.activated`, `objective.completed`). **O comando de movimento não é considerado** — empurrar uma parede (comando ≠ 0, deslocamento ≈ 0) conta como parado, e o teste `tests/test_penalty_regime.py:95-113` (`test_stationary_nonzero_command_does_not_prevent_inactivity_penalty`) **consagra** esse comportamento. Não existe noção de "espera necessária": esperar 10 ticks observando é punido. Agravante: `evolution/lifecycle.py:24,52-56` — `minimum_score = -30` encerra a vida; um único −50 mata o indivíduo salvo se já acumulou ≥ +20. Contradiz `REGRAS_DO_PROJETO.md` §2.2 e a própria D9, onde o mesmo caso é `OBSTRUCTED`/neutro (`evolution/repetition.py:125-128`).
- **Pressão −10: proteção é adiamento, não isenção.** `evolution/exploration.py:101-109`: com `valid_exploration`, `advance()` retorna `()` mas `steps_since_green` continua crescendo; no primeiro tick sem exploração válida, todas as parcelas vencidas são cobradas de uma vez (catch-up; teste `tests/test_phase2_exploration_penalties_semantic.py:17-22` documenta a semântica). E "exploração válida" (`engine/episode.py:740-753`) é só célula nova para o indivíduo ou `produced_information()` (item/porta/entidade). Investigar, observar, atravessar células conhecidas ou aguardar não contam. Em tensão com §§2.5 e 4 das Regras.
- **Recompensa por proximidade: código-morto; "caminho errado": latente** — ver §9.

## 8. Invariante 8 — Proveniência e evidências

**Parcial, com base boa.** O que funciona: `discovery_evidence` exige `state/action/consequence` + metadados e validação por 2 fontes distintas antes de `validated` (`memory/collective_memory.py:380-500`); `knowledge_evidence` guarda `evidence_hash, individual_id, generation, episode_id, tick, outcome, evidence_json` (`memory/population_memory.py:852-884`, `query_inherited_evidence`); mensagens carregam `sender_id/generation/episode_id/tick` e o aceite registra tudo (`episode.py:1465-1514`); `WorldKnowledgeMemory.record_cell_observation` é append-only por construção (`memory/world_knowledge.py:637-716`, "nunca apaga nem sobrescreve evidência anterior").

Lacunas:
- `phase-solution` (`engine/episode.py:779-800`): a descoberta de vitória guarda `consequence: {"phase_state": "won", "next_observation": [...]}` — a observação completa no instante da vitória. `query_for_agent` sanitiza `state`/`action`, mas **`next_observation` não está nas listas privadas** e sobrevive no payload entregue (`collective_memory.py:601` aplica `_agent_safe_payload`, que não conhece a chave). Hoje o replay não a usa (precisa de `state`/`action`), mas o dado — a assinatura sensorial exata do estado de vitória — está no acervo coletivo entregue ao agente. É o vazamento indireto mais sutil encontrado: não é a coordenada de B, é a **impressão digital sensorial do momento de B**.
- `SemanticKnowledgeMemory.interpret()` dá confiança 1,0 a uma única mensagem (ver §6).
- `CollectiveMemory` guarda `discovery_id` como `"phase-solution:<phase>:<rev>"` — o próprio identificador diz ao consultante que aquela fase foi resolvida e por quem, mesmo com o payload sanitizado.

## 9. Invariante 11 — Recompensas/penalidades que revelem B

**Parcial — caminho vivo limpo, código latente contraditório.**

- **Não há recompensa por proximidade no caminho vivo.** `ScoreTracker.apply_progress_feedback(delta ∈ {-1,+1}, distance_before, distance_after)` existe (`domain/scoring.py:151-180`, docstring: "Registra +1 ao aproximar-se do alvo ou −1 sem reduzir a distância"), mas **não tem nenhum chamador em `src/`** — só o teste `tests/test_domain_experience_scoring_movement.py:209-227`. `progress_feedback_target` (`engine/episode.py:199`) é sempre `None` e só é copiado no respawn (`:2252,2318`). Manter esse método é manter um atalho proibido pelo plano mestre §2.2 à distância de uma chamada.
- **"Caminho errado" −1 latente:** `ScorePolicy.wrong_path = -1` (`domain/scoring.py:38,90-92`); `report_wrong_path(reason)` (`engine/episode.py:2157-2180`) emite `path.wrong` com qualquer string, sem validação contextual do que é "errado". Nenhum chamador interno em `src/` (só testes). Se um controlador externo o chamar, viola `REGRAS_DO_PROJETO.md` §2.5 ("não existe punição por caminho errado quando o indivíduo não recebeu a localização do objetivo") — e `wrong_paths` ainda pesa no ranking (`evolution/evaluation.py:77,231`).
- **Fitness não usa distância** (ver §2.1). Atenuantes menores: ambas as chaves de fitness incluem `-steps` (`evaluation.py:77,231`), desincentivando trajetórias longas de exploração; `curiosity.py:79` (`intrinsic_reward`) não entra no score, só em relatório.
- **Morte −1** (`entity.died`, `scoring.py:40,93-95`) não revela B.

## 10. Invariante 9 — Compatibilidade semântica

**Parcial (classificação corrigida — ver §17).** `expand_brain` (`evolution/brain_upgrade.py:10-41`) é puramente dimensional: preserva pesos, acrescenta entradas novas com peso 0 e saídas com Xavier. A correção semântica depende da **convenção** documentada em `episode.py:385-388` ("novas entradas ficam sempre ao final para que a expansão preserve o significado") — convenção, não contrato verificado. `SensorSuite.observe` (`domain/sensors.py:51-66`) só verifica **tamanho** e finitude da saída de cada sensor. `SensorDescriptor` na `main` tem só `name/output_size/description` — sem versão, unidade, normalização ou classe de acesso (a branch adiciona `semantic_version/unit/normalization/parameters/access_class` + `InterfaceContract`). `attach_cooperative_codec` (`episode.py:483-491`) verifica só dimensões (`local_input_size`, `action_size`), não semântica. O `cooperation/codec.py` não tem versionamento de payload na `main` (a branch adiciona contrato e rejeição de versão incompatível).

Exceção positiva: `persistence/phase_codec.py:13-26` — `encode_phase`/`decode_phase` verificam `schema_version` contra `PHASE_SCHEMA_VERSION` e rejeitam divergência. E `individual_snapshot.py:131-135` rejeita `schema_version` fora de `{1,2}`. O padrão existe em dois lugares; falta nos sensores, nos cérebros herdados e nas mensagens cooperativas.

## 11. Invariante 10 — Falhas de persistência

**Parcial.** O que funciona: os repositórios usam `isolation_level="IMMEDIATE"`, `PRAGMA journal_mode=WAL`, `busy_timeout`, e o padrão `_connection` faz `commit` ou `rollback` + `raise` (`persistence/experience_repository.py:40-52`; `memory/collective_memory.py:130-150`). Não encontrei `except: pass` que engula falha de escrita nos caminhos auditados (os `except sqlite3.Error: pass` são em fechamento de conexão, `world_knowledge.py:80`, e em rollback de emergência, `:299-302`).

O que falta:
- **Commit parcial entre arquivos:** `WorldKnowledgeMemory` mantém duas conexões (mundo + chat). `_leave_round` (`memory/world_knowledge.py:264-312`) confirma arquivo por arquivo em laço; se o segundo `COMMIT` falha depois do primeiro confirmado, o erro é registrado e levantado — **não é silencioso, mas o estado fica parcial sem journal nem reparo**. A branch cria `PartialCommitError` com os conjuntos `committed/rolled_back/failed` para tornar o parcial explícito — sintoma de que o problema é reconhecido e ainda sem solução transacional.
- **Janela de perda documentada:** o docstring de `WorldKnowledgeMemory` (`:95-108`) admite que, com `synchronous=NORMAL` em WAL, "um desligamento abrupto do aparelho pode perder as últimas transações confirmadas". É uma escolha documentada, não um bug escondido — mas contradiz o invariante lido ao pé da letra ("falhas não podem apagar silenciosamente informações") para o modo padrão, que é o modo usado em produção/Android.
- **Sem journal de recuperação multi-DB:** `persistence/run_recovery.py` e `atomic_publish.py` (`link_or_copy_no_overwrite`, rename sem sobrescrever) cobrem publicação de arquivo único; não há protocolo de commit/rollback distribuído entre os bancos de memória, chat, episódios e checkpoints — o plano mestre §4.6 já lista isso como pendente.

## 12. Conformidade com REGRAS_DO_PROJETO.md

| Regra | Veredicto no código da `main` |
|---|---|
| §1 Missão sem pistas | **Violada na rota genérica** (`GoalVectorSensor` + `allow_goal_guidance`); cumprida no fluxo padrão A→B |
| §2.1/2.3 Punições com proteção contextual | **Cumprida** para −30 (suspensa) e D9 −1 (contextual, opt-in); **violada** para −50 (sem noção de espera; comando bloqueado conta como parado) |
| §2.4 Pressão por descoberta global | **Parcial**: valores e janela corretos; semântica de catch-up e critério estreito contradizem §§2.5 e 4 |
| §3 Bônus +2/0 e conclusão sem valor inventado | **Cumprida** (+2 com 2 fontes; 0 redescoberta; conclusão registrada sem bônus numérico — `mark_completed` não soma pontos) |
| §4 Exploração como processo central | **Em tensão**: pressão e inatividade penalizam exploração sem descoberta imediata; `-steps` no fitness desincentiva trajetórias longas |
| §5 Obediência permanente | **Não cumprida como propriedade**: as regras vivem em documentação e em barreiras pontuais (fail-closed em 3 lugares), não num mecanismo único verificável |

## 13. Comparação main × branch de auditoria (o que a branch já corrige)

A branch `fix/key-door-chat-stall-audit-2026-12-07` (que contém a `main`) corrige, no código, exatamente os pontos centrais desta fatia — o que valida o diagnóstico do plano mestre e, ao mesmo tempo, mostra que a `main` está atrás dele:

1. `GoalVectorSensor` proibido e `allow_goal_guidance=true` rejeitado (`domain/sensors.py`).
2. Aliases de B ampliados na sanitização coletiva (`memory/world_knowledge.py`).
3. `AccessClass`/`MISSION_SECRET` e envelope universal de evento (`engine/events.py`, `engine/world.py` — fim do default `PUBLIC` silencioso no modo gerenciado).
4. `experiment_id` obrigatório/validado em memórias e repositórios (`memory/experiment_namespace.py`, `collective_memory.py`, `world_knowledge.py`, `experience_repository.py`, etc.).
5. `InterfaceContract` com versão/semântica/unidade/classe de acesso (`domain/interface_contract.py`, `domain/sensors.py`).
6. `PartialCommitError` explicita commit parcial de rodada (`memory/world_knowledge.py`).

O que a branch **não** corrige (pelo diff inspecionado): a célula-objetivo no acervo espacial herdado; o `next_observation` da `phase-solution`; o `apply_progress_feedback` morto; o `report_wrong_path` latente; a inatividade −50; a pressão com catch-up; o canal de oferta espacial morto; a confiança 1,0 de `interpret()`. O plano mestre §10 já registra que a Fase 0 permanece aberta (módulo 0.23: portão aberto; módulo 0.25: próxima lacuna é a classificação explícita no envelope do `World`).

## 14. Recomendações (ordem de prioridade)

1. **Fechar a rota autorizada (P0):** portar da branch a proibição de `GoalVectorSensor`/`allow_goal_guidance` e remover `apply_progress_feedback` (ou marcá-lo explicitamente como proibido com teste de ausência de chamadores). Sem isso, o invariante 1 depende de disciplina de configuração.
2. **Trocar denylist por política positiva (P0):** classificar todo campo/evento/mensagem por classe de acesso (`MISSION_SECRET` por padrão para qualquer coisa derivada de B) e rejeitar o desconhecido — a lista de nomes sempre ficará atrás de um apelido novo.
3. **Excluir ou marcar a célula-objetivo no acervo herdado (P0):** não semear o mapa individual com a célula de B, ou marcá-la com proveniência de vitória e excluí-la das features; medir o ganho do mapa herdado como controle.
4. **Sanitizar `next_observation` da `phase-solution` (P1):** remover a observação do instante da vitória do payload coletivo (ou, no mínimo, da chave `consequence` entregue ao agente).
5. **Alinhar inatividade com a D9 (P1):** comando sem deslocamento (obstruído) não conta como parado; criar a noção de espera justificada antes de cobrar −50; reavaliar o piso de score (−30) diante de uma única penalidade de −50.
6. **Pressão: perdoar em vez de adiar (P1):** exploração válida deve zerar o intervalo, não acumular dívida; ampliar `valid_exploration` para investigação/observação sem nova célula.
7. **Resolver a contradição do replay (P1):** decidir se o replay coletivo existe — se sim, definir um formato de evidência sanitizado que ele possa usar; se não, remover `MemoryReplayPolicy` do caminho de decisão em vez de deixá-lo inerte.
8. **Namespace de experimento obrigatório (P1):** portar `experiment_namespace` da branch; sem ele, o isolamento é convenção de diretório.
9. **Contratos semânticos versionados (P2):** portar `InterfaceContract`; `expand_brain` deve verificar schema de sensores, não só dimensão.
10. **Journal transacional multi-arquivo (P2):** registrar e reparar commit parcial em vez de apenas levantá-lo; reavaliar `synchronous=NORMAL` como padrão no Android.

## 15. Resposta à pergunta central (nesta fatia)

Não manteria o plano como está na `main` — manteria a **direção** do plano mestre, que diagnostica corretamente o problema central (o segredo de B é hoje uma convenção de configuração, não uma propriedade arquitetural), mas mudaria a ordem: **primeiro fechar o canal funcional (`goal_vector`), a política positiva de acesso e a célula-objetivo herdada; só depois investir em envelopes, namespaces e contratos**. A branch de auditoria já faz a primeira metade desse trabalho; a segunda metade — mapa herdado, `phase-solution`, penalidades de exploração — não está em nenhuma das duas branches e é onde mora o risco residual real.

## 16. Evidências e referências

- Plano mestre: `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md` (branch), §§2.1, 2.2, 2.4, 7 (critérios 1, 5, 9, 13, 14), 9, 10 (módulos 0.1, 0.23, 0.25).
- Regras normativas: `REGRAS_DO_PROJETO.md` §§1–5.
- Testes de referência lidos (não executados): `tests/test_phase1_goal_leakage_regressions.py`, `tests/test_collective_memory_boundaries.py`, `tests/test_penalty_regime.py`, `tests/test_progress_feedback.py`, `tests/test_phase2_exploration_penalties_semantic.py`, `tests/test_replay_policies.py`, `tests/test_world_boundary_sensor.py`.
- Auditoria anterior relevante: `audit-notes/module-03.md` (sonda `goal_vector` → `(0.375, 0.0, 0.375)`), `audit-notes/module-12.md:72` (falha do `bool("false")`, já corrigida na `main`).

## 17. Suplemento — corroborações e correções dos levantamentos paralelos

Após a primeira versão deste relatório, chegaram os relatórios completos dos três sublevantamentos paralelos (sensores/percepção, memória/herança/chat, persistência/experimentos). Todos foram conferidos por mim contra o código antes de incorporar. Onde divergem da minha primeira classificação, a correção está assinalada.

### 17.1 Sonda empírica: o sanitizador deixa passar apelidos de B (inv. 2 — comprovação executada)

O levantamento de memória executou uma sonda (em diretório temporário, sem escrita no repositório): publicar `{"goal_distance": 5, "bearing": 1.2, "destination": {"x": 3, "y": 4}}` e ler de volta devolve `{'bearing': 1.2, 'destination': {}, 'goal_distance': 5, 'result': 'ok'}` — só o `x`/`y` aninhado foi removido. Ou seja, a falha da lista de nomes (§3.1) não é teórica: **o filtro deixa passar `goal_distance`, `bearing` e `destination` em execução**. Nenhum emissor atual do código emite essas chaves, por isso continua sendo defeito comprovado no filtro e risco latente no fluxo — não vazamento ativo. A branch fecha exatamente essa lacuna (amplia a lista com esses apelidos).

### 17.2 `pending_rewards` devolve payload bruto, sem sanitização (inv. 2, 8)

`memory/collective_memory.py:710-727` — `pending_rewards()` faz `reward["payload"] = json.loads(reward.pop("payload_json"))` sem aplicar `_agent_safe_payload`. O teste `tests/test_integration_consolidation.py:157` afirma `payload["consequence"]["cell"] == {"x": 7, "y": 200}`. É caminho de pesquisa/recompensa, não de entrega ao agente — mas é um caminho que expõe coordenadas sem passar pelo filtro. Soma-se ao `next_observation` da `phase-solution` (§8) como segunda rota de payload não sanitizado no acervo coletivo.

### 17.3 Inventário sensorial e novos riscos (inv. 1, 2)

- Entradas padrão (círculo): 23 — `SelfStateSensor` (4) + `RaySensor` 8×2 (16) + `ContactSensor` (1) + `ProximitySensor` (2) (`domain/sensors.py:695-704`). Retângulo soma `BodyDimensionsSensor` (2) → 25. Confirmado limpo de B no default.
- `WorldBoundarySensor` (`domain/sensors.py:522-565`): 4 distâncias às bordas em eixos globais — **não carrega B, mas entrega posição absoluta**; com fase fixa, permite memorizar onde B fica. Não está no default e nenhuma fase do repo o usa (só testes). Risco, não defeito provado.
- `GoalVectorSensor` pode ser construído diretamente (`GoalVectorSensor()`, sem guarda no `__init__`/`read`) — a barreira existe só nos caminhos de configuração/snapshot.
- Testes executados pelo levantamento de sensores (via `unittest`, `pytest` ausente): `tests/test_objective_conditions.py` + `tests/test_world_boundary_sensor.py`, 22 testes OK.

### 17.4 A ponte avaliador → memória é mais completa do que eu descrevi (inv. 11, 2)

- Ao vencer, `report_discovery("phase-solution:…")` emite `discovery.new`, pago com **+2** (`domain/scoring.py:82-100`); `reward = score − previous_score` inclui esse +2 (`engine/episode.py:838`) e `learning_memory.record_outcome(observation, action, reward)` (`:845-860`) grava o contexto vencedor com o `reward` que contém o +2 da vitória — e os descendentes herdam essa memória. Não é coordenada de B, mas é **informação de sucesso de B saindo do avaliador via memória/herança**, exatamente um dos mecanismos listados no objetivo fundamental.
- **Ranking padrão dilui B:** `PopulationEvaluator.__init__(ranking_mode="score")` (`evolution/evaluation.py:189-196`) e `coordinator.py:75,82` — no modo `score`, `completed` é só desempate depois do score; um não-completador com muitas descobertas supera um completador com score baixo. O modo `stable` (B em primeiro na chave reavaliável) existe, mas não é o default.
- Recomendação adicional do levantamento de sensores: ou não converter vitória em `discovery.new` pontuada, ou excluir esse evento do `reward` gravado em `learning/semantic_memory`.

### 17.5 Memória/herança/chat — achados que confirmam e ampliam §§5–6, 8

- **Herança espacial (inv. 4):** confirmado por teste — `tests/test_integration_consolidation.py:167-184` (`test_child_knows_cells_of_the_whole_lineage`): o neto conhece as células dos ancestrais. O levantamento classifica o invariante 4 como problema existente; mantenho "Parcial" na minha numeração (missão §5: inv. 4 = herança não vira ordem/rota obrigatória — não há ordem explícita), mas registro a divergência: pelo critério mais estrito (qualquer coordenada herdada = violação), é problema existente.
- **Proveniência (inv. 8):** base forte confirmada — validação por 2 fontes distintas, `evidence_id == SHA-256(canonical)`, `CollectiveMemoryIntegrityAuditor` (`memory/integrity.py:45-147`), depósito com cursor idempotente. Gaps adicionais: o conhecimento consolidado colapsa para um único `original_source_id` (só `learned-skill` preserva `contributors_json`); **o aceite não é durável** — `_accepted_collective_semantic_message_ids` / `_interpreted_collective_message_ids` (`engine/episode.py:251-258`) são `set`s em memória, perdidos no reinício; a recusa semântica não deixa registro (só a recusa de mapa deixa, `kind="collective-map-choice"`).
- **Canal legado sem sanitização:** `ChatMemory` (`memory/population_memory.py:509-627`) aceita payload arbitrário (ex.: `{"x": 1}`) — sem nenhum uso em `src/` (só testes). Superfície morta, não vazamento ativo; remover ou sanitizar antes de qualquer reuso.
- **Tipos desconhecidos descartados silenciosamente:** em `_ingest_collective_messages` (`engine/episode.py:1697-1700`), mensagens fora das listas são descartadas sem registro; a branch preserva em `_unhandled_collective_messages` + contador. Relevante para o inv. 10 e para o critério 3 do plano mestre §7.
- **Cooperação (inv. 8):** `TeamMessage`/`TeamCommunicationBus` não têm campo de ordem/rota; mas o payload cooperativo é `tuple[float, ...]` opaco — nada impede a rede de codificar direção/coordenada nos floats — e o `EventBus` da `main` (`engine/events.py:9-73`) aceita qualquer dict, sem `experiment_id`/`access_class`/proveniência. A branch adiciona `payload_contract` (versão 1) e `AccessClass`.
- Testes da fatia executados pelo levantamento (venv próprio com pytest): **55 passed, 19 subtests passed** (`test_collective_memory_boundaries`, `test_collective_chat`, `test_chat_and_inherited_memory`, `test_collective_discovery_two_source_validation`, `test_semantic_message_evidence_identity`, `test_cooperative_decision_codec`, `test_team_cooperation`, `test_replay_policies`, `test_population_memory_2_plus_x`).

### 17.6 Persistência/experimentos — achados que ampliam §§4, 10, 11

- **Backup padrão não cobre o estado vivo por experimento (inv. 10, defeito comprovado de cobertura):** `persistence/backup.py:18-21` — `_DEFAULT_DIRECTORIES` não inclui `runs/`, `individuals/` nem `brains/`; os dois chamadores (`__main__.py`, `distribution/update.py:224-229`) também não incluem `runs/`. Ou seja, `runs/<id>/` (`collective.sqlite3`, `world-knowledge.sqlite3`, `experience-deposit.sqlite3`, `lifecycle-state.json`) **nunca entra no backup**.
- **Prefab sem fsync e listagem que oculta corrupção (inv. 10):** `persistence/prefab_repository.py:129-140` — `write_text` + `replace` sem `fsync` de arquivo nem diretório; `list:99-103` faz `except (OSError, ValueError, KeyError, TypeError): continue` — prefabs corrompidos somem sem registro. Mesmo padrão em `lab/repository.py:list_experiments:249-256`.
- **Episódios não persistidos no serviço (inv. 3, 10):** `CoreService._build_coordinator` (`service/core_service.py:931-951`) não passa `episode_memory_repository`; `coordinator.episode_memory` é `None` e o `completion_handler` que chama `save_episode` nunca é ligado (`evolution/coordinator.py:377-386`). Só `lab/research.py:324-341` o injeta. Os episódios do serviço principal simplesmente não são persistidos — sem erro, sem registro. A branch corrige criando `EpisodeMemoryRepository(run_root / "episode-memory.sqlite3", experiment_id=...)`.
- **`action_schema` é string livre (inv. 9):** `domain/individual.py:94-96` — `"direction_xy_v1"` ou `"custom"` sem versão; `curriculum/skills.py:53` usa default `"unknown"`. Dois schemas iguais com semântica diferente são indistinguíveis.
- **Reinterpretação silenciosa de checkpoint (inv. 9):** `persistence/generation_checkpoint_repository.py:181-183` — "Checkpoints anteriores à decisão por chat não têm a chave: valem como desligada" (`chat_decision` default `False` sem aviso); `load:180-196` reconstrói a população a partir de `first_brain.config` sem comparar o layout de observação com a fase atual.
- **`SemanticKnowledgeMemory.features()` agrega a tabela inteira sem filtro de fase/contexto/experimento** (`memory/semantic_knowledge.py:264`) — compatibilidade puramente nominal nesse caminho.
- **Correção de classificação (inv. 9):** o levantamento de persistência classifica o inv. 9 como **Parcial** — envelopes versionados (`json_document.py:32`, `phase_codec.py`, checkpoints com `payload_sha256`) e checagem de dimensão em vários pontos (`brain.py:109`, `individual.py:130-140`, `population.py:253-262`) são fortes e testados; falta o contrato semântico. Adoto **Parcial** no lugar do meu "Problema existente" inicial; a tabela do §1 e o §10 foram corrigidos.
- **Nota de numeração:** o levantamento de memória adotou mapeamento próprio dos invariantes (4 = B só no avaliador; 5 = proveniência; 6 = receber ≠ aceitar; 8 = cooperação). Este relatório segue a ordem da missão §5 (4 = herança não vira rota; 5 = receber ≠ aceitar; 6 = aceitar ≠ usar; 8 = proveniência). As evidências são as mesmas; só as etiquetas diferem.

