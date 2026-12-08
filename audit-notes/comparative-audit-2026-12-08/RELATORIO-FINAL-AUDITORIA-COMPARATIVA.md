# Auditoria comparativa do NeuralLinkGame — Relatório final

**Projeto:** NeuralLinkGame — https://github.com/Kyra2214/NeuralLinkGame
**Data:** 2026-12-08
**Auditora:** Muse, atuando como auditora técnica independente (segunda opinião)
**Natureza:** somente leitura. Nenhum arquivo do repositório foi alterado, nenhum commit, push, PR, merge ou banco de dados foi modificado. Testes e sondas foram executados apenas em worktrees/clones temporários em `/tmp`, com bancos SQLite temporários. O clone de trabalho em `~/workspace/nlg-audit-compare` permaneceu limpo (`git status` vazio ao fim).

## 1. Bases comparadas (SHAs exatos)

| Base | Branch | SHA | Descrição |
|---|---|---|---|
| Original | `main` | `962c421b2da03fb994c10b5ba52314ceb73327d3` | "Corrige nascimentos escalonados que nunca viravam membros ativos (#23)", 2026-12-07 |
| Em correção | `fix/key-door-chat-stall-audit-2026-12-07` | `004c4e9ad8809b310c0f0f83f2809af37a9927cb` | "Restore complete audit master plan", 2026-12-08 |
| Auditoria anterior (só referência) | `audit/independent-2026-12-08` | `eab446ea31574ce22ee745ffc1eb324f3de4fb23` | PR #24, aberta em 2026-12-08 — **não é objeto desta comparação** |

Merge-base entre `main` e a branch de correção: `962c421b` (a correção diverge exatamente do tip da `main`). A branch de correção está 80 commits à frente, 0 merges, 53 commits em 07/12 e 27 em 08/12.

**Relatórios das cinco frentes** (leitura integral antes desta síntese, em `~/workspace/auditoria-comparativa-neurallinkgame-2026-12-08/`):

- `01-vazamento-B-sensores-sanitizacao.md` — vazamento de B, sensores, sanitização
- `02-memoria-decisao-aprendizagem.md` — memória, decisão, aprendizagem em vida, hipóteses
- `03-autonomia-planejamento-generalizacao.md` — autonomia, planejamento, generalização, isolamento
- `04-testes-evidencias-regressoes.md` — testes, evidências, regressões
- `05-diff-plano-sequencia.md` — inventário do diff, plano mestre, sequência

**Verificação independente feita nesta síntese** (além das frentes): SHAs e diff conferidos no clone; os arquivos centrais `brain.py`, `scoring.py`, `exploration.py`, `memory/decision.py`, `individual_planning.py`, `semantic_memory.py` e `backup.py` têm diff zero entre as branches; `GoalVectorSensor.read()`/`nearest_target()` na branch de correção levantam `ValueError("GoalVectorSensor é proibido…")`; o diff de `collective_memory.py` é só namespace — `_agent_safe_payload` não foi tocado; `decide()` na branch mantém os dois `return decision.action` (linhas 1213 e 1251); o commit `b8936f1d` é ancestral da `main`.

## 2. Resumo das diferenças entre `main` e a branch de correção

| Medida | Valor |
|---|---|
| Commits à frente | 80 (0 merges) |
| Arquivos alterados | 133 — 87 adicionados, 46 modificados, **0 removidos** |
| Linhas | **+11.354 / −162** |
| `audit-notes/` | +8.325 linhas (**73,3%** do diff): 44 relatórios `audit-update-*` de inspeção, 31 relatórios `module-00-*` da Fase 0, MASTER-PLAN |
| `src/` | +1.484 / −145, 30 arquivos |
| `tests/` | +1.545 / −17, 25 arquivos (7 novos) |
| Arquivos novos em `src/` | **2, e só 2** — `domain/interface_contract.py` (contratos de interface) e `memory/experiment_namespace.py` (carimbo de namespace) |
| Testes coletados | main 2.247 → correção 2.342 (+98/−3) |
| Suíte completa executada por esta auditoria | main **2.247 passed**, correção **2.342 passed**, 0 falhas, 0 erros, 0 pulados (Frente 4) |

**O fato estrutural do diff:** toda a camada que decide o que o agente aprende, como é recompensado, como explora, como planeja e como lembra está **byte-idêntica** à `main`. O que mudou foi a camada que cerca esses comportamentos com identidade, classificação, namespace e observabilidade — mais uma proibição real (ver §4). Nenhum arquivo novo de cérebro, hipótese, planejamento, memória de trabalho, atenção, recompensa ou comunicação foi criado. Por cada linha de código de produção adicionada, foram adicionadas 5,6 linhas de documentação de auditoria.

**O que a correção efetivamente fez de real:**

- **Proibiu o `GoalVectorSensor`** de forma vinculante (módulo 00-24, commit `0f26d943`): `read()`/`nearest_target()` levantam erro, `allow_goal_guidance=true` é rejeitado em configuração, snapshot e loader, `proximity(goal)` idem. Sonda executada nas duas versões comprova.
- **Ampliou a sanitização do chat coletivo** (módulo 00-01, commit `e2283cc7`): os 14 aliases da primeira auditoria são removidos; sonda reproduzida na `main` vaza, na correção não vaza.
- **Criou identidade e proveniência de verdade:** `WorldEvent` com `AccessClass`, `experiment_id`, `decision_id`/`action_id`; namespace de experimento em todos os bancos de memória, com rejeição de banco de outro experimento; `InterfaceContract` com assinatura canônica, validado em snapshots; contrato do payload cooperativo.
- **Tornou falhas visíveis:** `PartialCommitError`, journal de operações multi-arquivo, journal de falhas do `EventBus`, `close()`/`flush` que não descartam mais em silêncio; episódios do serviço passaram a ser persistidos (módulo 00-22).
- **Executou e passou a suíte completa nas duas branches** (Frente 4, primeira execução completa registrada: 2.247 e 2.342 passed).

**O que não mudou em nada:** cérebro, recompensas/penalidades, pressão de exploração, planejamento, replay de memória, memórias semânticas, mapa herdado, backup, avaliação/ranking. Fases 1–7: **zero unidades implementadas**. Portão da Fase 0: **aberto**, sem teste de portão, com 8 módulos implementados depois da última revalidação (00-23).

## 3. Tabela consolidada — achados da primeira auditoria e estado atual

Legenda: **RESOLVIDO** = correção comprovada · **PARCIAL** = houve melhoria, lacuna restante · **PENDENTE** = não corrigido · **REGRESSÃO** = a correção introduziu problema novo · **NÃO COMPROVADO** = evidência insuficiente · **NÃO APLICÁVEL** = diagnóstico anterior incorreto no estado atual.

As frentes dividiram os achados com granularidades diferentes (Frente 1: 20 itens; Frente 2: 13; Frente 3: 17, com sobreposições). A tabela abaixo consolida sem dupla contagem; o detalhe por frente está nos relatórios de cada frente.

### 3.1 Vazamento de B, sensores e sanitização

| Achado | Estado | Evidência |
|---|---|---|
| `GoalVectorSensor` + `allow_goal_guidance` (rota autorizada) | **RESOLVIDO** | Sonda executada: main devolve `(0.375, 0.0, 0.375)`; correção levanta `ValueError` em configuração, snapshot e leitura direta (00-24) |
| `ProximitySensor` para `goal` | **RESOLVIDO** | Rejeitado em configuração e snapshot; divergência `_sensor_from_dict` fechada (00-24) |
| Raios/proximidade excluem GOAL em runtime | **NÃO APLICÁVEL** | Já estava correto na main |
| Sanitização do chat coletivo (aliases) | **PARCIAL** | Aliases da 1ª auditoria removidos (sonda); apelidos novos (`goal` escalar, `hint: [3.0, 0.0]`, texto livre com coordenadas) passam — denylist maior, mesmo mecanismo |
| Sanitização da `CollectiveMemory` (`_agent_safe_payload`, `query_for_agent`) | **PENDENTE** | Denylist byte-idêntica; sonda devolve `goal_distance`/`bearing`/`destination` intactos |
| `pending_rewards()` devolve payload bruto | **PENDENTE** | Byte-idêntico; sonda devolve `state`/`action`/`cell`/`goal_distance`/`next_observation`; teste existente consagra a exposição de coordenadas |
| `next_observation` da `phase-solution` | **PENDENTE** | `episode.py:821-828` inalterado; chega ao agente via `query_for_agent` |
| Célula-objetivo herdada no acervo espacial | **PENDENTE** | `_record_spatial_visit`, mapa individual e herança inalterados; nenhum módulo 00-x a tocou |
| `apply_progress_feedback` (±1 por distância a B) | **PENDENTE** | `scoring.py` byte-idêntico; sem chamadores em `src/`, mas testado como comportamento válido |
| `report_wrong_path` (−1 por "caminho errado") | **PENDENTE** | Inalterado; testes seguem exercendo-o como válido |
| Política positiva por classe de acesso (`AccessClass`) | **PARCIAL** | Rótulos e envelope existem; **nenhum consumidor filtra**; modo estrito é opt-in por `experiment_id` — e o executor A→B não o repassa |
| Contratos semânticos de sensores/ações (`InterfaceContract`) | **PARCIAL** | Validado na restauração de snapshot; `observe()` e `expand_brain` não o consultam |
| Payload cooperativo opaco | **PENDENTE** | Contrato verifica versão/largura/texto livre; nada impede codificar B nos floats |
| `WorldBoundarySensor` (posição absoluta) | **PENDENTE** | Inalterado; risco, não defeito provado |
| `LearnedSkillSensor` (ação sugerida sem decisão de uso) | **PENDENTE** | Inalterado; fora da Fase 0 |
| Canal de oferta espacial | **PENDENTE** | Sem produtor (morto); nenhuma barreira para reativação |
| `ChatMemory` legado sem sanitização | **PENDENTE** | Inalterado; sem uso em `src/` |
| Vitória vira `discovery.new` +2 gravado com reward e herdado | **PENDENTE** | Cadeia avaliador→memória→herança inalterada |
| `interpret()` com confiança 1,0 | **PENDENTE** | `semantic_knowledge.py:180` inalterado |
| Publicação só-de-aliases levanta `ValueError` no passo | **NÃO COMPROVADO** | Aresta fail-closed nova; crash em fluxo real não demonstrado |

### 3.2 Memória, decisão, aprendizagem em vida, hipóteses

| Achado | Estado | Evidência |
|---|---|---|
| Replay de memória substitui a decisão neural (`decide()`) | **PENDENTE** | `memory/decision.py` e `domain/brain.py` inalterados; os dois `return decision.action` continuam; só ganhou rastreabilidade |
| Contradição sanitização × `MemoryReplayPolicy` (replay coletivo inerte) | **PENDENTE** | Reproduzida por sonda **na branch**: `query_for_agent` remove `state`/`action`, `select_action` devolve `None` |
| Replay episódico substitui a decisão | **PENDENTE** | Caminho vivo e inalterado; desligado no `CoreService`, ligado por padrão no coordenador |
| Separação memória/percepção/decisão | **PENDENTE** | Não existe modo "memória como entrada/conselho"; alternativa é replay ou nada |
| Ingestão coletiva automática (receber = incorporar) | **PARCIAL** | Tipos desconhecidos agora preservados (00-16); `transition-evidence` continua gravado direto em modo contínuo |
| Ciclo durável de aceitação de conhecimento | **PENDENTE** | Aceite continua `set` em memória, perdido no reinício; Fase 2 não iniciada |
| Proveniência e integridade das memórias | **PARCIAL** | Grande avanço real: proveniência em eventos, `experiment_id` em todos os bancos, validação de registro episódico |
| Persistência e recuperação de falhas | **PARCIAL** | `close()`/`flush` não descartam em silêncio; journal do `EventBus` em memória, sem retry automático; `runs/` fora do backup |
| Episódios do serviço não persistidos (sub-item) | **RESOLVIDO** | `CoreService` agora injeta `EpisodeMemoryRepository` (00-22) |
| Compatibilidade semântica | **PARCIAL** | `InterfaceContract` cobre sensores/ações/snapshots; conteúdo semântico da memória continua agregado sem escopo (A18 intacto) |
| Aprendizagem em vida / plasticidade | **PENDENTE** | `brain.py` inalterado; zero código de plasticidade/recorrência/latente/atenção em `src/`; commits sobre o tema são só documentação |
| Hipóteses / experimentação / transferência | **PENDENTE** | Único vestígio continua `hypothesize_tool_material()`; Fase 3 não iniciada |
| Conhecimento herdado (aceitar ≠ compreender ≠ usar) | **PENDENTE** | Herança sem ciclo de aceite; relações herdadas entram em `features()` automaticamente |
| Isolamento entre experimentos (memória) | **PARCIAL** | Guardas de namespace em todos os bancos; `experiment_id` opcional e válvulas `allow_legacy*` |

### 3.3 Autonomia, planejamento, generalização, isolamento

| Achado | Estado | Evidência |
|---|---|---|
| Pressão −10 pune exploração válida (A14, catch-up) | **PENDENTE** | `exploration.py` byte-idêntico; teste da branch consagra o adiamento-com-dívida |
| A15 — intervalo de pressão colapsa a 1 passo perto da origem | **NÃO APLICÁVEL** | Já corrigido na main por `b8936f1d` (2026-12-06); a 1ª auditoria importou o achado sem revalidar |
| A16 — dupla punição −51 no mesmo tick | **NÃO APLICÁVEL** | Guarda anti-duplicação já existia na main (`b8936f1d`); sonda executada nas duas branches: nenhum tick com −51 |
| A17 — microdeslocamento zera contador de inatividade | **NÃO APLICÁVEL** | Limiar atual é `distance < 1e-4` nas duas branches; 2e-6 conta como parado |
| −50 por inatividade pune espera/observação e comando bloqueado | **PENDENTE** | Código intacto; `minimum_score = −30` continua matando com um único −50; teste consagra o comportamento |
| Planejamento (`IndividualPlanner` é avaliador de movimento) | **PENDENTE** | Arquivos de planejamento com diff 0; sem busca, decomposição ou revisão por evidência; Fase 4 não iniciada |
| Objetivos intermediários / agenda (ativação automática, sem escolha neural) | **PENDENTE** | Único diff em `objectives.py` são tags `AccessClass`; ativação e claim automáticos continuam |
| B define caminho/ritmo/prioridades (currículo, executor A→B) | **PENDENTE** | `curriculum/` com diff 0 (exceto `skills.py`); "novidade" é variação de mapa dentro da mesma família A→B |
| Transferência — avaliação por contratos | **PARCIAL** | `skills.py` compara `InterfaceContract` quando declarados; sem contratos, volta a comparar nomes |
| Transferência/generalização comportamental | **PENDENTE** | Testes com diff 0, todos estruturais; 0 testes comportamentais; documentos da branch confirmam: "não há demonstração de transferência neural efetiva" |
| Aprendizagem em vida / plasticidade | **PENDENTE** | `brain.py` diff 0 |
| Ciclo de hipóteses / experimentação autônoma | **PENDENTE** | Não existe tipo, módulo ou ciclo de hipótese |
| Isolamento entre experimentos | **PARCIAL** | Namespace real nas memórias gerenciadas; `experiment_id=None` permitido; episódios do A→B e rebind de fase não recebem o id |
| Receber ≠ aceitar ≠ usar (ciclo de aceitação) | **PARCIAL** | Aceite semântico existe, mas só é chamado por testes; `transition-evidence` entra sem aceite |
| Cooperação — payload com contrato | **PARCIAL** | Contrato real (00-30, 84 testes); payload continua vetor numérico sem significado, destinatário ou confirmação |
| Replay substitui decisão neural | **PENDENTE** | Mecanismo intacto; só desligado nos fluxos de produção, como já estava na main |
| Bloqueios que desativam sem resolver (paliativos) | **PENDENTE** | Nenhum desligamento removido: `spatial_chat_decision_enabled=False`, `contextual_planning_enabled=False`, replay com policy `None` continuam sendo a contenção |

### 3.4 Correção à primeira auditoria (registro honesto)

Três achados da primeira auditoria (A15, A16, A17 — pressão, dupla punição, microdeslocamento) **já estavam corrigidos na `main`** pelo commit `b8936f1d` ("fix: address phase 2 exploration and semantic findings", 2026-12-06, ancestral da `main` — verificado nesta síntese). A primeira auditoria os importou do módulo 04 (base `8b27be2d`) sem revalidar na ponta da `main`. O mérito não é da branch de correção; o erro de diagnóstico é da primeira auditoria. Isso não invalida a primeira auditoria no essencial, mas mostra que importar achados sem revalidar na ponta produz falsos positivos — o mesmo método que o MASTER-PLAN usa ao não citar os módulos 01–12.

## 4. Problemas efetivamente resolvidos

São poucos, mas dois são substantivos e comprovados por execução, não por alegação:

1. **`GoalVectorSensor` e `proximity(goal)` proibidos** (00-24). A rota autorizada de B deixou de ser convenção de configuração e passou a ser proibição executável em configuração, snapshot, loader e leitura direta. Sonda executada nas duas versões. É eliminação arquitetural, não camada.
2. **Sanitização do chat coletivo para os aliases conhecidos** (00-01). Os 14 aliases da primeira auditoria são removidos recursivamente; sonda reproduzida na `main` vaza, na correção não vaza. Os 14 testes parametrizados são regressões verdadeiras de mudança real de comportamento.
3. **Episódios do serviço passaram a ser persistidos** (00-22). Defeito comprovado da primeira auditoria, corrigido no fluxo gerenciado.
4. **Suíte completa verde nas duas branches** (Frente 4). Não é correção de um achado, mas é evidência nova: a primeira auditoria não havia executado a suíte completa; agora existe execução independente — main 2.247 passed, correção 2.342 passed, 0 falhas.

**Critério global de aceite:** dos 20, só **1 passou a confirmado** — o nº 7 (sensores/ações com semântica versionada). Os demais: 13 parciais, 4 sem validação, 2 não implementados (na `main` eram 0 confirmados, 13 parciais, 6 sem validação, 1 não implementado).

## 5. Problemas parcialmente resolvidos

- **Sanitização por nomes:** maior, mas o mecanismo (denylist) não mudou; um sanitizador foi ampliado, o outro nem tocado.
- **Política por classe de acesso:** existe como rótulo e envelope, mas nenhum consumidor filtra; modo estrito opt-in e fragmentado.
- **Contratos semânticos:** reais em snapshots e em parte da transferência; `observe()` e `expand_brain` não os consultam; fallback nominal continua.
- **Proveniência e integridade:** o maior avanço da branch — eventos com identidade, namespace em todos os bancos, validação de registros — mas aceite sem proveniência durável e validação estrutural, não semântica.
- **Persistência e recuperação:** falhas agora visíveis em vez de silenciosas; journal em memória, sem retry automático, sem atomicidade entre arquivos; backup continua sem `runs/`.
- **Isolamento de experimentos:** namespace real nas memórias gerenciadas; `experiment_id` opcional em toda parte; episódios do executor A→B e rebind de fase sem o id.
- **Ingestão coletiva:** tipos desconhecidos preservados em vez de descartados; `transition-evidence` continua incorporado sem aceite.
- **Cooperação:** payload com contrato versionado; continua vetor numérico sem significado, destinatário ou confirmação.
- **Transferência estrutural:** contratos quando declarados; sem contratos, nomes.

## 6. Problemas pendentes

A lista é longa e é o centro do relatório. Resumindo por grupo:

- **Canais indiretos de B intocados:** célula-objetivo herdada, `next_observation` da vitória, `pending_rewards()` com payload bruto, recompensa de vitória +2 herdada, `apply_progress_feedback` e `report_wrong_path` latentes e testados como válidos. Com os sensores fechados, a célula-objetivo herdada é agora o canal indireto mais forte — e nenhum módulo 00-x a tocou.
- **Memória decide no lugar do cérebro:** replay coletivo e episódico com mecanismo intacto; replay coletivo inerte por contradição interna (sanitização remove exatamente o que a política exige); não existe modo "memória como entrada".
- **Sem aprendizagem em vida, sem hipótese, sem planejamento:** `brain.py`, `scoring.py`, `exploration.py`, planejadores — diff zero. Nenhuma fase 1–7 iniciada.
- **Exploração punida:** −50 por inatividade e pressão −10 com catch-up intactos; exploração válida só adia a dívida; ficar parado observando pode custar a vida (`minimum_score = −30`).
- **B define currículo, ritmo e prioridades:** executor A→B, currículo e métricas do avaliador inalterados.
- **Aceitação de conhecimento:** sem ciclo durável, sem chamador real no fluxo, sem teste de transferência comportamental ou de ciclo de hipótese (zero testes novos nesses temas).
- **Lacunas do plano sem dono:** A14–A16, A18, A19 (adiado para Fase 2), A21–A27, A33, A36, M2-01, DOC-01–05 — todos confirmados intocados no diff; `README.md`/`docs/` com 0 linhas no diff.

## 7. Regressões encontradas

**Uma regressão confirmada:**

- **F3.17 — bypass de adoção retroativa de namespace no `CoreService`** (commit `c85e087d`, `allow_legacy_namespace_adoption=True`). A branch criou a regra "banco legado com histórico não pode receber `experiment_id` retroativamente" e, no mesmo movimento, abriu uma exceção explícita nela no fluxo gerenciado. Conhecimento de um experimento anterior pode ser re-etiquetado como pertencente ao experimento atual e passar a alimentar indivíduos dele — contaminação cruzada com carimbo de legitimidade. Escopo restrito (só `WorldKnowledgeMemory`, só via `CoreService`), sem teste de contaminação.

**Nenhuma regressão funcional encontrada na execução da suíte:** os 2.244 testes comuns passam nas duas branches; as 3 remoções de teste são intencionais e cobertas por substitutos. Ressalva de escopo: a suíte não cobre aprendizagem, transferência, cooperação real nem Android — "sem regressão na suíte" não é "sem regressão no produto".

**Não comprovado (não classificado como regressão):** a aresta fail-closed da publicação só-de-aliases (F20) — em tese, aborta o passo com exceção em vez de descartar a mensagem; crash em fluxo real não demonstrado.

## 8. Novos problemas identificados

Problemas que não existiam na `main` — ou existiam em forma mais fraca — e foram criados pelo próprio trabalho de correção:

1. **Proibição por exceção explosiva** em vez de remoção do tipo: `GoalVectorSensor` continua importável/construível; falha em `read()` no meio do episódio, não na montagem/validação.
2. **Modo normativo opt-in com legados em toda parte:** dois sistemas, não um — fluxo gerenciado estrito, resto permissivo por default; `allow_legacy=True` em 5 arquivos de `src/`; cada novo call-site que esquecer `experiment_id` nasce permissivo sem aviso.
3. **Observabilidade sem durabilidade:** journal do `EventBus` em memória, `retry_failed()` sem chamador em produção, `PartialCommitError` sem handler — falha visível, não recuperada; crash perde o journal.
4. **`EventBus` engole exceções de handlers:** na `main` a exceção propagava e abortava o despacho; na branch é capturada e registrada num journal volátil que ninguém é obrigado a ler. Se um handler de barreira falhar, nada mais aborta.
5. **Denylist maior, falsa sensação de fechamento:** 34 testes passando sobre a lista ampliada criam evidência de "B protegido" para uma propriedade que continua sendo "B protegido contra os nomes que conhecemos".
6. **Correlação decisão→ação quebrada no replay:** a ação replayada recebe `decision_id=None`, justamente no caso que a proveniência deveria auditar.
7. **Plano como ponto único de falha, agravado:** o incidente do MASTER-PLAN (commit `74f9aeed` truncou 620→11 linhas; `004c4e9a` restaurou 631 linhas 28 segundos depois) aconteceu durante a execução e nenhuma proteção foi introduzida depois; 34 dos 80 commits reescrevem o plano inteiro; cabeçalho continua afirmando "nenhuma correção iniciada"; estado do §10 congelado no módulo 00-08.
8. **Namespace em três camadas** (diretório + marcador SQLite + `experiment_id`), com opt-in de adoção retroativa — mais acoplamento, mais caminhos de bypass, nenhuma fase prevê unificação.
9. **Incoerência de regime estacionário:** o mesmo comportamento (10 passos imóvel) custa −50 no modo legado (padrão) e −1 no modo contextual, porque a guarda D9 suprime o −50 por todo o período imóvel. Nenhum documento explica qual é o custo "certo".
10. **Episódios sem identidade e aceite sem chamador:** o executor A→B e o rebind de fase constroem `EpisodeRunner` sem `experiment_id`; o ciclo de aceitação existe como API testada, mas ninguém o chama no fluxo real ("mecanismo sem fiação").

## 9. Avaliação da qualidade dos testes

**Forte onde a correção é real.** Os testes de vazamento de B (17, executados) e de fronteiras coletivas (20, executados) são testes de comportamento — publicar→ler, construir→falhar — e falhariam na `main`. A suíte completa foi executada por esta auditoria nas duas branches e está verde (2.247 e 2.342 passed, 0 falhas). A alegação do módulo 00-31 ("2.342 passed, 33 subtests") foi **confirmada por execução independente**. Os 98 testes novos concentram-se onde a correção atuou: identidade/namespace (39), envelope (14), aliases de B (14), contratos (13), recuperação de falhas (9) — 91% em 6 temas da Fase 0.

**Fraca onde a correção é só rótulo.** Não existe teste que prove que um evento `MISSION_SECRET` **não chega** a um consumidor que não deveria lê-lo — porque nenhum consumidor filtra. Não existe teste que prove que um `EpisodeRunner` sem `experiment_id` opera em modo permissivo **e que isso é detectado**. Não existe teste de ausência de chamadores de `apply_progress_feedback`/`report_wrong_path`. Não existe teste de portão da Fase 0 — o portão continua sendo revalidado por relatório (00-17, 00-23).

**Ausências que continuam.** Zero testes novos para: generalização/transferência comportamental, hipóteses, ciclo de aceitação, penalidades (Módulo 4), A18, A21–A23, A27, A36. Não existe teste de loop fechado percepção → decisão neural real → ação → consequência → memória → nova decisão com cérebro não-scriptado. Testes consagram comportamentos que violam as regras do projeto (o −50 com comando bloqueado; o adiamento-com-dívida da pressão). `README.md`/`STATUS.md` continuam citando "662 testes, commit ad11534"; sem `conftest.py`, sem marcadores, sem `--fail-under`; 0 linhas de diff em `.github/`, `docs/`, `README.md`, `CHANGELOG.md`.

**O que os testes provam e o que não provam.** Provam: barreira de B nas rotas cobertas, identidade de envelope, rejeição de namespace incompatível, validação estrutural de registros, contrato de interface em snapshots. Não provam: que a substituição por replay seja arquiteturalmente correta (os testes travam a especificação atual), que o ciclo de aceitação exista, que haja aprendizagem em vida ou hipótese, que a recuperação sobreviva a um crash real, que o isolamento se mantenha com as válvulas `allow_legacy*` ligadas.

## 10. Avaliação do plano mestre e da sequência de implementação

**O plano descreve corretamente o que falta.** O MASTER-PLAN nomeia os subsistemas certos (ciclo de aceitação na Fase 2, hipótese na Fase 3, exploração legítima na Fase 4, comunicação com destinatário na Fase 5) e registra honestamente, em vários módulos, as lacunas que ficaram. O ciclo "implementar → revalidar → implementar a lacuna" funcionou duas vezes (00-17, 00-23 encontraram lacunas reais em vez de carimbar aprovação). A ordem interna da Fase 0 seguiu, em linhas gerais, a sequência do §5.

**A execução, porém, ficou inteiramente na Fase 0 — e a Fase 0 não fecha.** 31 módulos, 2 revisões de portão (ambas "portão aberto"), 8 módulos implementados depois da última revalidação sem nova revalidação, nenhum teste de portão, nenhum critério de saída operacional. O plano não define o que fecharia o portão após os módulos 00-24–00-31. Uma fase com 31 unidades e sem critério de saída não é uma fase em andamento — é um programa que não termina. As Fases 1–7 têm zero unidades; o plano está sendo executado como se a Fase 0 fosse o projeto inteiro.

**Dependências violadas ou invertidas.** A Fase 2 depende de atomicidade que não existe (falha agora visível, não resolvida); a Fase 1 depende de contratos que existem como metadado, mas o cérebro continua interpretando observação por posição; a Fase 3 depende de plasticidade em vida, que não está em nenhuma fase como mecanismo; a Fase 5 depende de um modelo de mensagem que não existe (só um contrato sobre um vetor numérico). A validação científica continua no fim (Fase 7), e o backlog de validação continua sendo texto.

**Rastreabilidade quebrada.** O MASTER-PLAN contém **0 ocorrências** de `module-01`, `module-02` ou `audit-update` — nunca cita os módulos 01–12 nem os 44 `audit-update-*` que produziram os achados A14–A39. Achados sem dono nominal no plano continuam sem tratamento. A base declarada do plano (`a5a8bca1`) não é ancestral da `main`. A branch `-v2` (correção key-door real, `57903402`, `phase_validation`) continua divergente: nenhum arquivo de `phase_validation` aparece no diff — fundir só uma das branches perde a outra, e nada no plano resolve a precedência. A branch `audit/independent-2026-12-08` (PR #24) é uma terceira linha divergente.

**A divisão proposta pela primeira auditoria continua sem implementação:** Fase 0a fechável com portão executável em teste; Fase 0b para versionamento/migração; atomicidade mínima antes da memória coletiva; validação científica como trilha contínua, não como fase final.

## 11. Recomendações objetivas para o próximo passo

Em ordem de prioridade, antes de qualquer nova fase:

1. **Congelar a Fase 0 com um teste de portão executável (P0).** Um arquivo, um teste por contrato fundamental (nenhuma API entrega B; todo dado tem identidade/classificação/versão; tipo desconhecido não some; falha parcial não diverge silenciosamente). Sem isso, "Fase 0 fechada" continuará sendo decisão humana sobre relatórios. Revalidar o portão após os módulos 00-24–00-31 antes de qualquer novo módulo 00-x.
2. **Decidir o destino das três branches divergentes (P0).** `fix/key-door-chat-stall-audit-2026-12-07`, `-v2` (correção key-door real) e `audit/independent-2026-12-08` (PR #24). Fundir só uma perde as outras; nada no plano resolve a precedência.
3. **Fechar a regressão F3.17 (P0).** Remover `allow_legacy_namespace_adoption=True` do `CoreService` ou documentá-la como migração explícita com teste de contaminação — não como flag silenciosa no caminho gerenciado.
4. **Unificar os sanitizadores e sanitizar `pending_rewards()` e `next_observation` (P0).** `_agent_safe_payload` deve compartilhar a política do chat; aplicar o sanitizador unificado em `pending_rewards()`; remover `next_observation` do payload coletivo da `phase-solution`. Sondas P2/P2b das frentes viram testes de regressão.
5. **Excluir ou marcar a célula-objetivo no acervo herdado (P0).** Não semear o mapa individual com a célula de B, ou marcá-la com proveniência de vitória e excluí-la das features; teste que meça o ganho de um cérebro com mapa herdado vs. sem ele num mapa novo.
6. **Fazer `AccessClass` valer e tornar o modo estrito o default (P0/P1).** Um consumidor que recebe `MISSION_SECRET` sem ser o avaliador deve falhar; `EpisodeRunner` sem `experiment_id` deve falhar ou registrar explicitamente o modo permissivo; `_make_life` deve repassar o `experiment_id` que já recebe; fiar o `experiment_id` até os episódios (`run_a_to_b_population.py:263`, `curriculum/orchestrator.py:95`).
7. **Resolver a contradição do replay coletivo e a memória como entrada (P0, decisão arquitetural).** Ou o replay coletivo recebe um formato de evidência sanitizado que `select_action()` possa usar, ou `MemoryReplayPolicy` sai de `decide()`; e definir o modo em que a memória devolve conselho com confiança como features da observação, nunca substituição silenciosa. Corrigir a correlação `decision_id` da ação replayada.
8. **Retirar ou redefinir o −50 e a pressão com catch-up (P1).** Exploração válida para o indivíduo deve **zerar** o relógio (não adiar); ficar parado observando não pode custar a vida. É mudança de poucas linhas e pré-requisito do portão da Fase 4, item 5. Remover ou trancar `apply_progress_feedback` e `report_wrong_path`, com teste de ausência de chamadores.
9. **Plasticidade em vida como componente de primeira classe, antes da Fase 3 (P1).** Definir o mecanismo (ex.: atualização de pesos por erro de predição próprio dentro do episódio) com seu próprio teste de portão; sem ele, a Fase 3 será evolução + replay com outro nome.
10. **Proteger o plano contra perda e corrigir o registro (P1).** Parar de reescrever o MASTER-PLAN inteiro a cada módulo; versionar/congelar escopo; atualizar o cabeçalho e o estado do §10; marcar A15/A16/A17 como corrigidos na `main` por `b8936f1d`; atualizar `README.md`/`STATUS.md` (2.342 testes na correção, 2.247 na `main`).
11. **Escrever as regressões que continuam faltando e um teste comportamental mínimo de transferência (P1/P2).** D9/−50, pressão sobre exploração válida, A18, A21–A23, A36, A27; cérebro treinado em A→B avaliado num mapa novo sem re-treino, com controle (cérebro virgem no mesmo mapa); um teste de ciclo de vida de hipótese. Sem eles, os critérios 10 e 11 não têm como sair de "sem validação".

## 12. Veredicto final sobre a evolução arquitetural

**Estamos eliminando limitações arquiteturais reais no perímetro da Fase 0 — e apenas adicionando camadas de validação e proteção sobre uma estrutura que continua limitada fora dele.**

A resposta à pergunta central não é um "só camadas" puro, porque a proibição do `GoalVectorSensor` é eliminação de verdade: a rota autorizada de B deixou de existir como mecanismo, não apenas como convenção. O namespace de experimento, a validação de exportação, os contratos de interface e a observabilidade de falhas também são trabalho real e, em vários pontos, o trabalho certo. Um solver A→B íntegro é pré-requisito de um motor geral, não desvio.

Mas o perímetro é o ponto. Fora dele, **nada mudou**: o cérebro é o mesmo MLP sem plasticidade; a recompensa é o mesmo score do avaliador; a exploração continua punida; o planejamento continua sendo um avaliador de movimento; a memória continua podendo substituir a decisão neural; não existe hipótese, transferência comportamental ou aprendizagem em vida; B continua definindo currículo, ritmo e prioridades através do executor A→B. Os 2 únicos arquivos novos de `src/` são um descritor de contrato e um carimbo de namespace. 73% do diff é documentação. As Fases 1–7 têm zero unidades, e a Fase 0 — que deveria ser o trampolim — não fecha e continua se expandindo.

A metáfora mais precisa, vinda das frentes: a branch construiu um **cartório** — identidade, carimbos, contratos, journals — em volta de um agente que continua sem **cognição**. O cartório é bom e era necessário. Mas nenhum carimbo faz o indivíduo formular uma hipótese, escolher uma investigação ou aprender dentro da vida. E o cartório tem um buraco no seu próprio centro: a classificação de acesso que ninguém aplica, o modo estrito que o executor de referência não liga, e os canais indiretos de B (célula herdada, observação de vitória, recompensa de vitória) que nenhum teste vigia.

**Se a medida for "o sistema está mais íntegro e auditável", sim, evoluiu — e no ponto central, evoluiu de verdade. Se a medida for "o agente está mais autônomo, mais capaz de generalizar e mais livre para investigar", a resposta é não: nessa medida, `main` e a branch de correção são o mesmo projeto.**

O próximo passo não é mais uma camada. É fechar o portão da Fase 0 com um teste executável, decidir as branches, fechar os canais indiretos de B e a regressão de namespace — e só então construir a primeira capacidade cognitiva (plasticidade em vida ou memória como entrada), com um teste que prove que ela existe. Até lá, o plano produz um solver A→B cada vez melhor instrumentado, não um motor de inteligência geral.
