# Fase G — Validação Integrada (missão pós-forense 12×12)

**Data:** 2026-12-09 · **Repositório:** Kyra2214/NeuralLinkGame
**Branch:** `fix/forense-12x12-implementacao-2026-12-09` (base: Fase F `dcd7aed7`)
**Base de evidência:** `docs/forense-12x12/fase-A-*.md` a `fase-F-*.md`,
`~/workspace/investigacao-forense-12x12/RELATORIO-CONSOLIDADO.md` (módulos
01–10) e os testes das fases C, D, E e F, lidos antes de validar.
**Natureza:** validação em camadas (unitários → integração → multigeração
→ missão → regressão → compatibilidade) sobre o trabalho das fases A–F,
com evidência EXECUTADA. O experimento 12×12 completo NÃO foi
re-executado (fora do escopo, como nas fases A–F); a validação usa
cenários controlados e reproduzíveis, incluindo o cenário 12×12
corrigido da Fase E (`examples/key_door_teleport_12x12.py`).

## Estado das entregas

| Entrega | Estado |
|---|---|
| Testes unitários (suíte completa verde sobre a branch) | Implementado · Testado |
| Testes de integração (12 fluxos completos) | Implementado · Testado · Validado em integração |
| Testes de múltiplas gerações (cadeia de 3 gerações) | Implementado · Testado · Validado em integração |
| Testes da missão (ponta a ponta, sem moedas) | Implementado · Testado · Validado em integração |
| Cenários de regressão existentes | Testado (ver §5) |
| Compatibilidade (contrato serviço ↔ interface Android) | Implementado · Testado |
| Validação em dispositivo Android (execução real) | **Pendente** (ver §6) |
| Validação em CI | **Pendente** (não há execução de CI nesta fase) |
| Re-run do experimento 12×12 completo | **Pendente** (fora do escopo desta fase) |

"Validado em integração" aqui significa: testes focados novos + suíte
completa na branch (ver §8). "Validado em CI" só seria afirmado com uma
execução de CI correspondente — não há nenhuma nesta fase.

## 1. O que a validação encontrou — 2 bugs reais, corrigidos nesta fase

A validação em camadas encontrou 2 defeitos reais no funil da missão
(`EpisodeRunner.mission_funnel`, `src/neural_link_game/engine/episode.py`),
ambos no código de diagnóstico das fases anteriores. Os dois foram
corrigidos nesta fase, com testes de regressão próprios. Nenhum outro
bug foi encontrado; nenhuma falha foi escondida e nenhum critério foi
enfraquecido (ver §5 e §7).

### Bug G-1 — o funil só existia com memória coletiva ligada

**Sintoma (reproduzido antes da correção).** Uma corrida guiada no
cenário de porta SEM memória coletiva ligada coletava a chave
(`items_collected == 1`, `doors_unlocked == 1`, porta aberta) e o funil
relatava tudo a `None` — "nada aconteceu" apesar de a missão progredir:

```
funnel: {'key_collected_tick': None, 'door_unlocked_tick': None,
         'door_opened_tick': None, 'door_approached_tick': None,
         'door_crossed_tick': None, 'goal_found_tick': None,
         'goal_entered_tick': None}
```

**Causa raiz.** Os marcos `key_collected_tick`, `door_opened_tick`,
`door_unlocked_tick` e `goal_found_tick` eram registrados DENTRO dos
blocos `if self.discovery_classifier is not None ...` que relatam a
descoberta — o diagnóstico estava acoplado ao canal de publicação
coletiva. `door_approached/crossed` (não guardados diretamente)
falhavam em cascata, porque dependem de `door_unlocked/opened_tick`.
`goal_entered_tick` tinha o mesmo acoplamento no bloco de vitória.

**Correção (esta fase, `episode.py`).** Os marcos passaram a ser
registrados incondicionalmente a partir dos eventos do avaliador
(`item.collected`, `door.opened`, `door.unlocked`, entrada na célula de
B, vitória na célula de B); só o RELATO da descoberta continua a exigir
o classificador. O laço de cada evento é único: o marco é incondicional
e o relato é o condicionado. Nenhuma pontuação, nenhum evento e nenhuma
descoberta mudaram — só o diagnóstico.

### Bug G-2 — vitória por raio marcava "entrou em B" sem entrar

**Sintoma (reproduzido antes da correção).** No modo `reach_mode=
"radius"`, vencer a 0,93 do centro de B — fora da célula (11,11) —
marcava `goal_entered_tick: 1`, afirmando uma entrada que nunca
aconteceu. Isto contradiz a decisão P2-3 ("concluir é entrar
efetivamente em B") e o §6 da Fase E ("com o modo 'radius', a conclusão
pode anteceder a entrada — o funil registra os dois marcos
separadamente").

**Causa raiz.** `goal_entered_tick` era marcado em TODA vitória dentro
do bloco guardado pelo classificador, sem verificar se o agente estava
na célula de B.

**Correção (esta fase, `episode.py`).** No bloco de vitória, o marco só
é registrado quando a célula semântica atual do agente é uma célula de
objetivo (`_current_grid_cell in _goal_semantic_cells()`). No modo
`"cell"`, vencer implica estar na célula — comportamento inalterado
(verificado pelos testes da Fase E, que passam sem alteração). No modo
`"radius"`, vencer fora da célula deixa `goal_entered_tick` a `None` e
`goal_found_tick` a `None`, como a semântica exige. O evento
`phase-solution` (+100, conclusão efetiva) continua a ser relatado em
toda vitória, nos dois modos — só o rótulo do funil foi corrigido.

## 2. Testes de integração — fluxos completos (§1 do escopo)

Arquivo novo `tests/test_fase_g_validacao_integrada.py` (22 testes,
**22 passed**, ~13 s). Cada item do escopo tem um teste com evidência
executada (não só declaração):

| Item do escopo | Teste | Evidência medida |
|---|---|---|
| Descoberta chega à memória do agente | `test_discovery_reaches_agent_memory` | ≥ 5 minicélulas visitadas conhecidas com origem `"own"`; repositório com linhas candidato |
| Compartilhamento pontuado uma única vez | `test_sharing_is_scored_only_once` | 2ª fonte cria UM claim (+1, 1º observador); 3ª fonte não cria outro; aplicado, não volta; reaplicar não ressuscita |
| Agente aprende a usar mecanismo | `test_agent_learns_to_use_teleporter` | Teleporte real: `teleports_used == 1`, bit `TeleportedSensor == 1`, `ContactSensor == 0`, linha candidato com `entity.teleported`; habilidade validada muda a decisão do mesmo cérebro fixo, `last_memory_decision is None` |
| Coleta → destranca → aproxima → abre (registos separados) | `test_door_funnel_records_separate_steps_with_matching_score` | Ticks distintos e ordenados; métricas separadas (1/1/1); claims `item-used` +3 e `door-opened` +2 pagos uma única vez, +5 exatos, idempotentes |
| Usa teleporte, observa e aprende a relação | (mesmo teste do teleporte) | Descoberta da ligação sem claim; sensor dedicado; habilidade validada |
| Evento chega a chat/memória/aprendizagem | `test_event_reaches_chat_memory_and_learning` | `enemy-found` validado (claim +2 ao 1º observador); 2 mensagens de chat recebidas sem coordenadas; aprendizagem própria com linhas candidato |
| Experiência validada transmitida | `test_validated_experience_is_transmitted_to_newborn` | Dois descobridores validam B no 12×12; recém-nascido conhece (115, 5) com origem `"memory"`, 0 visitas |
| Descendente usa herdado sem rota pronta | `test_descendant_uses_inherited_without_ready_route` | Habilidade herdada muda a decisão do filho; nenhum `"route"`/`"direction"`/`"sequence"`/`"vector"`/`"path"` no mapa herdado nem nas habilidades exportadas |
| B compartilhado sem sequência de movimentos | `test_b_shared_without_movement_sequence` | `validated_final_point` devolve SÓ o tuplo `(7, 0)`; nenhuma visão devolve rota/direção/vetor |
| Entra em B e conclui | `test_full_mission_without_coins` (§4) | Funil ordenado, `goal_found == goal_entered`, centro dentro de (11,11) |
| Morto não age nem recebe recompensa nova | `test_dead_member_does_not_act_and_earns_nothing_new` | Após a morte por armadilha: `step()` devolve `False`, tick e placar congelam, 0 eventos novos |
| Recompensa tardia de descoberta feita em vida | `test_late_reward_of_while_alive_discovery_is_applied_once` | Ver §3 (nuance registada com honestidade) |

**Precisão registada no teste de chat/memória/aprendizagem:** o passo
parado do encontro em si não cria linha de aprendizagem (contrato da
Fase C — só a consequência positiva ou a correção de hipótese criam
linha); o que fica registado é a exploração própria do agente a seguir
ao encontro. O teste afirma isto explicitamente, em vez de fingir que
o passo parado ensina.

## 3. Testes de múltiplas gerações (§2 do escopo)

| Item do escopo | Teste | Evidência medida |
|---|---|---|
| Herança real (experiências alteram decisões) | `test_three_generation_skill_chain_changes_decision` | Habilidade do avô atravessa o pai e muda a DECISÃO do neto (`decide()[0] > 0`, controlo sem herança `(0, 0)`); `map_cells_carried_forward >= 1` |
| Estratégias comprovadas disponíveis | (mesmo teste + `test_knowledge_is_not_score_across_generations`) | `inherited_skills() >= 1` no neto, com proveniência do avô |
| Evidência negativa utilizável | `test_negative_evidence_persists_to_grandchild` | Estratégia refutada pelo avô continua refutada no neto (sensor nunca sugere; 6 sucessos para validar contra 3 do controlo — saldo (1, 6) após a falha isolada do neto) |
| Conhecimento ≠ pontuação | `test_knowledge_is_not_score_across_generations` | Neto com mapa e habilidades herdadas: placar 0, `validated_skill_count == 0`, `stats()["validated"] == 0` |
| Seleção não dominada por acúmulo de descobertas | `test_selection_not_dominated_by_discovery_accumulation` | Ranking estável: indivíduo com a chave (1 marco) acima do fazendeiro com 140 pontos de descobertas; `stable_score` do fazendeiro == 0; modo legado `"score"` inverte a ordem (documenta o contraste) |
| Memória coletiva íntegra | `test_collective_memory_integrity_across_generations` | Export → import preserva registro validado e claim pendente; `knowledge_version` estável entre reaberturas; re-importar não muda a versão |
| Estado temporal recuperável | `test_temporal_state_recoverable_across_coordinators` | Novo coordenador retoma do checkpoint (mesmos membros/pais), corre a 2ª geração, diário avança 0 → 1; manifesto com SHA do ficheiro e versão do banco reaberto |

**Achado lateral documentado no teste temporal (não é bug, é o caminho
suportado):** recarregar a população com o `load_latest` cru do
repositório e correr a geração seguinte num coordenador novo FALHA
(`ValueError: Progenitores ainda não registrados`) — a genealogia vive
no documento do checkpoint e só `EvolutionCoordinator.restore_checkpoint`
a repõe (`GenealogyGraph.from_dict`). O teste usa o caminho suportado e
regista o outro como não-suportado. Quem recuperar uma rodada deve usar
`restore_checkpoint` (ou `restore_interrupted_run`), não `load_latest`
direto.

## 4. Testes da missão (§3 do escopo)

`test_full_mission_without_coins` — ponta a ponta no cenário 12×12
corrigido, guiado pelos mesmos waypoints do teste de integração da
Fase E:

- **Sem moedas como requisito:** nenhuma entidade com tipo `coin`, nenhum
  `"coin"` no grafo de objetivos, nenhum evento de score com `coin`.
- **Descobrir B:** a chave é coletada, a porta destranca/abre, o agente
  atravessa e entra em B.
- **Compartilhar localização:** B_FOUND e B_ENTERED existem como
  registos; após a 2ª fonte, os claims nascem para o 1º descobridor.
- **Ausência de rota pronta:** só a célula é partilhada (ver §2).
- **Navegação autônoma:** o agente é guiado por waypoints externos no
  teste (o motor não tem navegação autónoma — o que se valida é o fluxo
  da missão, não um planeador); a exploração continuada é medida: as
  células visitadas crescem depois da coleta da chave.
- **Uso aprendido dos mecanismos:** chave → destranca → abre → atravessa,
  com os marcos separados (ver §2, teste da porta).
- **Entrada efetiva em B e conclusão correta:** `phase_state == "won"`,
  `completed is True`, centro do agente dentro de (11,11),
  `goal_found_tick == goal_entered_tick`.
- **Pontuação correspondente:** `final-point-found` +50 e
  `phase-solution` +100, exatamente +150 ao aplicar os dois claims, uma
  única vez cada.

**Coordenadas de B (para evitar leituras erradas):** a célula devolvida
por `validated_final_point` é `(11, 0)` — coordenadas do mundo
(col 11, y 0). B é (11, 11) no mapa (col 11, linha 11 a contar do topo).
A minicélula central de B é (115, 5). A primeira versão deste teste
afirmava (11, 11) e falhou por isso; a correção é de coordenadas, não
de semântica.

## 5. Cenários de regressão (§4 do escopo)

> **Adendo — correção definitiva da F3.17 (2026-12-09, Fase G):** o estado "F3.17 — regressão aberta" descrito nesta secção (§5) e nas pendências do §9 era o estado **na data desta validação integrada (pré-correção)**. O bypass foi removido na Fase C da missão de correção definitiva (commit `3e32b162`); o teste PINNED citado abaixo foi substituído pelo teste permanente `test_f317_legacy_namespace_adoption_is_rejected` (Fase D); o fecho foi regressado na Fase G (`docs/forense-12x12/f3-17-correcao/fase-G-regressao.md`). O texto original desta secção é preservado como registo histórico da revalidação que motivou a correção.

Rodados com foco antes da suíte completa (mesma branch, mesmo venv):

- `test_curriculum_phase16_regressions.py` +
  `test_combined_skills_regression.py` +
  `test_android_ui_contract.py` +
  `test_fase_a_fundacao_integridade.py` — **70 passed** (23,91 s).
- Fases A–F + regressões + contrato Android (9 ficheiros) — **178
  passed** (43,52 s), após a correção do funil (G-1/G-2).
- **F3.17 — regressão aberta, revalidada presente nesta fase.**
  Sonda executada (ver `test_f317_legacy_namespace_adoption_bypass_still_open_PINNED`):
  um banco `WorldKnowledgeMemory` legado (com histórico, SEM carimbo de
  experimento) é recusado sem o flag ("não pode receber experiment_id
  retroativamente") e RE-CARIMBADO com o flag
  (`allow_legacy_namespace_adoption=True`, como faz
  `CoreService._new_session`, `core_service.py:984`) — o histórico
  antigo (agente `agente-antigo`, episódio `ep-antigo`) fica legível
  como conhecimento do novo experimento (`exp-novo`), com o carimbo
  substituído. Âmbito verificado: o bypass só vale para bancos SEM
  carimbo (um banco já carimbado com outro experimento é recusado mesmo
  COM o flag) e só para `WorldKnowledgeMemory` (a `CollectiveMemory` não
  tem o flag). O teste fixa o comportamento atual para que o fecho da
  regressão tenha de o inverter. Decisão de fecho continua pendente do
  usuário (remover o flag do `CoreService` ou documentá-lo como
  migração explícita com teste de contaminação), como registado nas
  auditorias de 2026-12-08.
- **Determinismo (P3-3):** `test_guided_door_mission_is_deterministic`
  — duas execuções guiadas idênticas produzem o mesmo funil e a mesma
  posição final. Foi este teste que revelou o bug G-1 (o funil vinha
  todo a `None` sem coletiva).
- **Funil sem coletiva e vitória por raio:**
  `test_mission_funnel_without_collective_memory` e
  `test_radius_win_does_not_claim_b_entered` — testes de regressão dos
  bugs G-1 e G-2.
- Nenhuma falha foi escondida: a primeira rodada focada da Fase G teve
  5 falhas, todas investigadas e resolvidas com causa identificada (ver
  §7); a suíte completa foi rodada depois da correção (ver §8).

## 6. Compatibilidade (§5 do escopo)

- **Contrato serviço ↔ interface Android:**
  `test_android_contract_covers_corrected_12x12_phase` — a fase 12×12
  corrigida passa pelo mesmo contrato que a interface lê
  (`CoreService`: `phases.save` / `phases.gallery` / `phases.get` /
  `phases.validate` + erros estruturados): galeria com as chaves lidas
  pela UI (`phase_id`, `name`, `revision`, `entity_count`,
  `objective_count`, `valid`, `error`), documento com `size`
  12×12 e entidades com `entity_id`/`entity_type`/`properties`/
  `transform.position.{x, y}`, validação `valid is True`, sem issues.
  A porta corrigida chega à interface como entidade `door`.
- **O que NÃO foi validado (declarado explicitamente):**
  - **Execução em dispositivo Android: NÃO validada.** Não há APK, emulador
    nem dispositivo nesta VM; nenhum teste afirma comportamento em
    Android além do contrato de serviço acima. A validação em dispositivo
    continua pendente e só pode ser feita com hardware/emulador real.
  - **Validação em CI: NÃO validada.** Não há execução de CI nesta fase.
  - **Re-run do experimento 12×12 completo (35 gerações × 30 indivíduos):
    NÃO feito** — fora do escopo, como nas fases A–F. Os testes do
    experimento na branch `experiment/key-door-teleport-12x12-2026-12-09`
    continuam por atualizar antes de qualquer re-run (coleta ortogonal,
    regra da porta, REACH por célula).
  - **Compatibilidade de cérebros/checkpoints antigos:** a interface de
    observação é de 24 entradas base (51 com aprendizagem) desde a Fase E;
    cérebros treinados sob a interface de 23 entradas continuam sem
    reutilização sem retratamento (pendência herdada da Fase E).

## 7. Falhas encontradas durante a fase (todas investigadas)

Primeira rodada focada da Fase G: 17 passed, 5 failed — nenhuma foi
escondida ou contornada por enfraquecimento:

| Falha | Causa identificada | Resolução |
|---|---|---|
| `test_event_reaches_chat_memory_and_learning` — 0 linhas de aprendizagem | O passo parado do encontro não cria linha (contrato da Fase C, correto) | Teste ajustado com a precisão documentada: a aprendizagem vem da exploração própria a seguir ao encontro |
| `test_validated_experience_is_transmitted_to_newborn` — `(11, 0) != (11, 11)` | Coordenadas do mundo vs. do mapa (ver §4) | Asserção corrigida para `(11, 0)` |
| `test_full_mission_without_coins` — `ObjectiveGraph` sem `statuses` | O teste lia `statuses` no grafo; vivem no `ObjectiveSystem` do episódio | Asserção reescrita sobre `to_dict()` do grafo |
| `test_temporal_state_recoverable_across_coordinators` — `Progenitores ainda não registrados` | `load_latest` cru não repõe a genealogia; o caminho suportado é `restore_checkpoint` (ver §3) | Teste reescrito para o caminho suportado; o outro registado como não-suportado |
| `test_guided_door_mission_is_deterministic` — funil todo a `None` | **Bug G-1** (funil acoplado à memória coletiva) | **Corrigido em `episode.py`** + testes de regressão |
| (sonda) vitória por raio marcava `goal_entered` | **Bug G-2** (ver §1) | **Corrigido em `episode.py`** + teste de regressão |

## 8. Testes

**Arquivo novo:** `tests/test_fase_g_validacao_integrada.py` — 22 testes,
**22 passed** (focados, ~13 s).

**Correção de produção:** `src/neural_link_game/engine/episode.py` —
funil da missão desacoplado da memória coletiva (G-1) e `goal_entered`
só com entrada efetiva na célula de B (G-2). Diff: 111 inserções, 83
remoções, restrito aos blocos do funil; nenhum evento, pontuação,
descoberta ou semântica de vitória foi alterado.

**Suíte completa final:** `PYTHONPATH=src ~/workspace/nlg-musa-venv/bin/pytest tests -q`
— **2.962 passed, 68 subtests passed, 0 falhas** (626,32 s, 2026-12-09).
Base após a Fase F: 2.940 passed → +22 testes novos da Fase G, exatamente.
A linha de base pré-correção rodada no início desta fase (antes dos testes
da Fase G e antes da correção do funil) também deu 2.940 passed, 68
subtests, 0 falhas (841,34 s) — a correção do funil não quebrou nenhum
teste existente.

## 9. Limitações, riscos e pendências

- **F3.17 continua aberta** (ver §5) — decisão de fecho pendente do usuário.
- **Re-run do experimento 12×12 não feito** (ver §6).
- **Validação Android em dispositivo e CI pendentes** (ver §6).
- **A recompensa tardia de descoberta feita em vida continua a ser paga
  ao autor morto** (desenho confirmado pela forense §1, não um bug
  desta fase): o teste da Fase G prova que é paga uma única vez e que
  NÃO entra no ranking estável (`stable_score` exclui `discovery.new`),
  por isso não distorce a seleção. Se o usuário quiser mudar esta
  semântica (morto não receber nem o tardio), é decisão de desenho —
  o teste terá de ser atualizado junto.
- **Casamento exato de contexto (herdado das fases C/D):** a habilidade
  herdada só é sugerida quando o contexto sensorial casa exatamente; a
  generalização por similaridade continua a ser trabalho futuro.
- **Sem prova de segredo total contra codificador adaptativo** (módulo
  12): os canais são contextuais e os valores vivem em [-1, 1], mas a
  limitação continua a valer para qualquer canal de memória.
- **Regressão F3.17** continua aberta (pendência herdada, ver §5).
- **A célula da chave empurra o agente na física** (pendência das fases
  D/E): sem impacto semântico, sem correção — documentado.
- **`ActivateEntityAction` tem o mesmo padrão de ator da porta**
  (pendência da Fase E): o produtor `entity-activated` pode descartar
  ativações via regra. Não corrigido nesta fase.
- **O crescimento 50 s → 190 s por geração não está explicado
  integralmente** (pendência da Fase F): a instrumentação por geração
  continua por fazer na próxima rodada, agora com `stats()` disponível.
- **Os artefatos perdidos do experimento 12×12 não foram recuperados**
  (pendência da Fase F): não há fonte.

## 10. Arquivos alterados

- `src/neural_link_game/engine/episode.py` — funil da missão
  desacoplado da memória coletiva (G-1) e `goal_entered_tick` só com
  entrada efetiva na célula de B (G-2).
- `tests/test_fase_g_validacao_integrada.py` — **novo:** 22 testes.
- `docs/forense-12x12/fase-G-validacao-integrada.md` — este relatório.
