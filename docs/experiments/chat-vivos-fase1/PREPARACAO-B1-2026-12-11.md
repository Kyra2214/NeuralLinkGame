# PREPARAÇÃO B1 — atualização da fixture e desenho do teste de vazamento via rota

**Data:** 2026-12-11
**Branch:** `fix/chat-vivos-2026-12-10`
**HEAD inicial:** `8d878b97` (`fix(cooperative): align codec guard with full brain input`)
**HEAD final:** `8d878b97` — idêntico. Nenhuma alteração funcional, nenhum teste alterado,
nenhuma decisão executada. Este documento é o único ficheiro do commit.
**Estado da etapa:** SEGURADA — aguardando a decisão 4 (D3). Trabalho exclusivamente
preparatório, a partir da auditoria
`docs/experiments/chat-vivos-fase1/AUDITORIA-GRUPOS-B-C-2026-12-11.md` §3.

**Âmbito:** os 2 testes de `tests/test_musa_mediated_temporal_channel.py` que falham em
`domain/individual.py:151` (via `engine/episode.py:4704`, `attach_brain`):
`test_honest_mediated_producer_pattern_is_identical_across_goals` (B1-1) e
`test_temporal_channel_capacity_with_injected_goal` (B1-2). O 3º teste do ficheiro
(`test_sanitized_objective_completion_carries_no_tick`) passa e não é tocado.

## 1. Contrato vigente, medido

Medição executada em 2026-12-11 no HEAD `8d878b97` (sonda em `/tmp`, sem modificar
ficheiros; venv `~/workspace/nlg-musa-venv`, `TMPDIR=~/workspace/tmp-nlg`):

| Bloco | Tamanho | Origem (ficheiro:linha) |
|---|---|---|
| Sensores | **32** | `SensorSuite(default_agent_sensors()).input_size` — `domain/sensors.py:74` (`input_size`), suíte em `domain/sensors.py:792-807`: SelfState 4 + Ray(8) 16 + Contact 1 + Teleported 1 + Proximity 10 (2 por tipo × 5 tipos: enemy, key, door, trap, teleporter) |
| `collective_publish` | **1** | `collective_publish_decision_enabled=True`, ligado pelo próprio teste (`_run_mediated`, teste:76); somado em `extra_input_size`, `engine/episode.py:1036` |
| `route_planning` | **12** | `ROUTE_FEATURE_COUNT = LANDMARK_FEATURE_COUNT (8) + ROUTE_PLAN_FEATURE_COUNT (4)`, `engine/route_planning.py:81-83`; somado incondicionalmente em `extra_input_size`, `engine/episode.py:1030-1040` (REGRAS §8.4 — sempre ligado) |
| **Total de entradas** | **45** | `32 + 1 + 12` |
| Saídas | **3** | 2 ações + 1 decisão de publicação: `extra_output_size = 1`, `engine/episode.py:1100-1105` |

Confirmação pelo runner com as flags do teste (`collective_publish_enabled=False`,
`collective_publish_decision_enabled=True`, fase `create_single_goal_400_phase`):

- `runner.extra_input_size` = **13** (1 collective_publish + 12 rota)
- `runner.extra_output_size` = **1**
- `len(runner.observe())` = **45**
- `runner.observation_extra_layout()` = `({'name': 'collective_publish', 'width': 1}, {'name': 'route_planning', 'width': 12})`
- `attach_brain` (`engine/episode.py:4704-4711`) passa
  `additional_input_size = extra_input_size + cooperative_input_size` (aqui
  `cooperative_input_size = 0`) e `additional_output_size = extra_output_size +
  cooperative_output_size` (0) para `Individual.attach_brain`
  (`domain/individual.py:145-151`), que exige `brain.input_size == 32 + 13 = 45`
  e `brain.output_size == 2 + 1 = 3`.

A fixture `_brain()` (teste:139-144) fixa `input_size=25` com o comentário
*"Fase E: 24 entradas de sensores + 1 do canal temporal"* — premissa de contrato
que não existe mais. Défice de **20 = 8 + 12**: +12 rota sempre ligada
(`31a5e21e`, primeira quebra, contrato 37) e +8 sensores 24→32 (Onda 2, D5.4,
`6460141d`, contrato 45). O `output_size=3` está correto e não muda.

## 2. Desenho da atualização da fixture `_brain()` (NÃO aplicado)

Princípio: **derivar `input_size` do contrato vivo, nunca fixar o número** — a
mesma deriva (25→37→45) volta a acontecer na próxima mudança de contrato se o
número for fixado de novo.

### 2.1 Desenho exato

Substituir o corpo de `_brain()` (teste:139-144) por uma derivação a partir de um
`EpisodeRunner` configurado com **as mesmas flags do teste** — fonte única da
verdade, que sobrevive a mudanças futuras de flags, sensores ou rota:

```python
def _contract_input_size():
    """Entradas do contrato vigente, derivadas do runner com as flags do teste.

    Sensores (32) + extras do runner (13 = 1 collective_publish + 12 rota) = 45.
    Nunca fixar o número: o contrato já derivou 25 -> 37 -> 45.
    """
    runner = EpisodeRunner(_phase_with_goal(GOAL_POSITIONS[0]), SimulationConfig())
    runner.collective_publish_enabled = False
    runner.collective_publish_decision_enabled = True
    sensors = runner.agent.get_component(SensorSuite).input_size
    return (
        sensors
        + runner.extra_input_size
        + runner.cooperative_input_size  # 0 aqui; incluído para o contrato ficar completo
    )


def _brain():
    return NeuralNetwork(
        NeuralNetworkConfig(
            input_size=_contract_input_size(),
            hidden_layers=(16, 12),
            output_size=3,  # 2 ações + 1 decisão de publicação (verificado correto, §1)
        ),
        seed=11,
    )
```

Variante de verificação cruzada (a propor como asserção de guarda de contrato,
não como substituto da derivação): afirmar no teste que
`SensorSuite(default_agent_sensors()).input_size + 1 + ROUTE_FEATURE_COUNT == 45`
— falha alto quando o contrato mudar, e localiza a mudança (sensores vs.
publicação vs. rota) em vez de só dizer que o número mudou. Exige importar
`SensorSuite`, `default_agent_sensors` e `ROUTE_FEATURE_COUNT` no ficheiro de teste.

### 2.2 O que NÃO muda na fixture

- `hidden_layers=(16, 12)` e `seed=11`: sem motivo para mudar.
- `output_size=3`: correto (§1).
- `allow_legacy_interface=True` na chamada a `attach_brain` (`_run_mediated`,
  teste:82): mantém-se — a fixture continua a ser um cérebro construído à mão
  sem interface; a derivação só corrige a dimensão.
- Não desligar rota, não encolher o contrato — REGRAS §8.4 proíbe.

### 2.3 `_TemporalAdversary` herda a correção automaticamente — confirmado por leitura

`_TemporalAdversary` (teste:119-137) constrói-se por
`super().__init__(original.config, seed=original.seed, weights=original.weights,
biases=original.biases, interface=original.interface)` — herda `config`
(incluindo o `input_size` derivado) e `interface` do cérebro original. Nenhuma
mudança é necessária na classe quando a fixture for corrigida.

O override `forward_with_trace` (teste:131-137) continua correto com
`output_size=3`: corre o forward original e substitui só a 3ª saída pelo bit do
codebook — `outputs = (*trace.outputs[:2], 1.0 if bit == 1 else -1.0)`. As 2
primeiras saídas (ações) passam intactas; o bit de publicação é a 3ª. Nenhuma
dependência da largura de entrada no override.

## 3. Desenho do teste negativo de vazamento via rota (NÃO implementado)

### 3.1 Desenho completo

**Objetivo:** provar que, para um agente fresco sem nenhuma descoberta, as 12
features de rota não variam com a posição de B — ou seja, que a correção
dimensional 25→45 não mascara um vazamento real de B via rota (auditoria §3.5).

```python
def test_route_features_do_not_leak_goal_position(tmp_path):
    """Agente fresco, sem descoberta, B nas 4 posições: as 12 features de
    rota são zero e idênticas entre posições (nenhuma direção privilegiada
    vaza antes da descoberta legítima)."""
    features = {}
    for goal in GOAL_POSITIONS:
        runner = EpisodeRunner(_phase_with_goal(goal), SimulationConfig())
        runner.collective_publish_enabled = False
        runner.collective_publish_decision_enabled = True
        # Sem memória de mundo com B validado: o coletivo está vazio.
        features[goal] = runner._route_features()
        # Repetir após atravessar uma janela de re-verificação (25 ticks):
        # _recheck_validated_locations corre 1x a cada 25 ticks.
        for _ in range(30):
            runner.step((0.0, 0.0))
        features[(goal, "tick30")] = runner._route_features()
    assert len(set(features.values())) == 1
    assert features[GOAL_POSITIONS[0]] == (0.0,) * 12
```

**Setup:** um `EpisodeRunner` fresco por posição de B, com as mesmas 4 posições
de `GOAL_POSITIONS` e as mesmas flags de `_run_mediated`; sem
`world_knowledge_memory` com conteúdo validado (coletivo vazio — nenhum B
validado por duas fontes existe para semear).

**Onde as features são lidas:** `EpisodeRunner._route_features()`
(`engine/episode.py:1628-1657`) — as 12 features (8 de marcos +
4 da rota própria). Equivalente: os últimos 12 valores de `runner.observe()`
(o bloco `route_planning` é sempre o último do layout, `episode.py:1058`).
Preferir `_route_features()` direto: isola o bloco de rota sem depender da
ordem do vetor completo.

**Asserções:**
1. `len(set(features.values())) == 1` — idênticas entre as 4 posições de B,
   no tick 0 e no tick 30 (após uma janela de recheck de 25 ticks).
2. `features[...] == (0.0,) * 12` — sem marco conhecido, o bloco é zero
   ("nenhuma direção privilegiada vaza", docstring de `_route_features`).

**Controlo positivo (a incluir junto, para provar que o teste detecta um
vazamento se ele existir):** o mesmo runner, mas com um B validado semeado no
coletivo (via `_seed_validated_final_point` / memória coletiva com
`validated_final_point` a devolver a célula de B) — nesse caso as features
devem ser **não-zero e diferentes** entre posições de B. Se o controlo positivo
não distinguir as posições, o teste negativo é vacuo e não prova nada.

**Variante a considerar após D3:** repetir o desenho com ingestão contínua
ligada e B validado vindo de outros (auditoria §3.10 item 4) — verificar se o
padrão do produtor honesto muda; o veredicto dessa variante depende de D3.

### 3.2 Resultado da sonda (evidência preliminar — sonda, NÃO teste)

Sonda executada em 2026-12-11 no HEAD `8d878b97` (script em `/tmp`, sem modificar
ficheiros; runner fresco por posição, mesmas flags do teste, passos de
`(0.0, 0.0)` até ao tick 30):

| B | `_route_features()` tick 0 | `_route_features()` tick 30 |
|---|---|---|
| (60.0, 20.0) | `(0.0,) × 12` | `(0.0,) × 12` |
| (120.0, 380.0) | `(0.0,) × 12` | `(0.0,) × 12` |
| (200.0, 60.0) | `(0.0,) × 12` | `(0.0,) × 12` |
| (300.0, 200.0) | `(0.0,) × 12` | `(0.0,) × 12` |

**Resultado medido: as 12 features são zero e idênticas entre as 4 posições de
B, no tick 0 e após 30 ticks.** Evidência preliminar de que, no cenário do
teste mediado (agente fresco, coletivo vazio), a rota não vaza B — a correção
dimensional, por si só, não deve fazer o teste 1 falhar por esta via.

**Limites da sonda (por isso é preliminar, não veredicto):**
- A sonda não ligou `world_knowledge_memory` (`_CapturingMemory`) como
  `_run_mediated` faz; o coletivo estava vazio nos dois casos, por isso a
  equivalência vale para este cenário, mas o teste final deve usar o mesmo
  setup de `_run_mediated` para fidelidade.
- A sonda não cobre o cenário com B validado no coletivo (controlo positivo),
  nem a variante com ingestão contínua ligada — ambos ficam para a execução
  pós-decisão 4 (§5).
- A sonda não executa o cérebro nem mede o padrão temporal do teste 1 — só o
  bloco de rota isolado.

## 4. Superfície de vazamento no código (leitura — sem veredicto)

Documentação do que o código faz hoje. O veredicto (o que conta como vazamento
vs. partilha legítima) fica para quando a decisão 4 chegar.

### 4.1 O caminho das features de rota até ao cérebro

`_route_features` (`engine/episode.py:1628-1657`), bloco sempre ligado, 12
entradas ao final da observação:

1. `_ensure_individual_map_seeded()` — semeia herança, memória própria e chat
   aceite uma única vez, depois incremental (`episode.py:1452-1507`).
2. `_recheck_validated_locations()` (`episode.py:1508-1529`) — no máximo 1× a
   cada `FINAL_POINT_RECHECK_TICKS = 25` ticks (`episode.py:150`) — chama
   `_seed_validated_shared_locations()`.
3. `landmark_features` do mapa individual (`engine/individual_map.py:207-241`):
   8 valores em [-1, 1], um por direção (E, NE, N, NO, O, SO, S, SE); o valor é
   o peso da identidade do marco mais próximo nessa direção
   (B +1,0; chave +0,6; porta +0,3; teleporte +0,15; armadilha −0,6;
   inimigo −1,0 — `engine/route_planning.py:70-77`), atenuado pela distância;
   0 sem marco nessa direção; um marco SOB o agente não entra.
4. `_current_route()` → `_route_candidates()` (`episode.py:1580-1626`): alvos
   da rota própria, em ordem de prioridade `ROUTE_TARGET_PRIORITY =
   (GOAL, DOOR, KEY)` (`route_planning.py:87`), só do mapa DESTE indivíduo;
   "sem marco de B, não há rota para B". As 4 features da rota: existe?
   direção do próximo waypoint? quanto falta? (`1.0, dx, dy, remaining`;
   sem rota: `0.0, 0.0, 0.0, 0.0`).

### 4.2 B validado recebido de outros CHEGA ao cérebro via rota — hoje, por desenho

**Resposta à pergunta da auditoria §3.6: sim.** O código como está hoje faz
chegar B validado por outros ao cérebro via rota, mesmo com a aprendizagem
individual desligada — e diz isso explicitamente:

- `_seed_validated_shared_locations` (`episode.py:1376-1450`) semeia no mapa
  individual TODAS as localizações validadas no coletivo: B via
  `_seed_validated_final_point` (`episode.py:1243-1295`), que lê
  `collective_memory.validated_final_point` (só existe após validação por
  duas fontes) e regista `register_validated_landmark(LANDMARK_GOAL, point)`;
  chave/inimigo/armadilha via `validated_discovery_location` +
  `_landmark_kind_for_discovery_id` (`episode.py:1359-1374`); teleporte via
  `validated_teleporter_links`.
- `_route_features` chama essa re-verificação **porque o bloco é sempre
  ligado**: a sua docstring afirma — *"o vivo recebe em vida um B validado
  por outros mesmo com a aprendizagem individual desligada"* (H-G4).
- Uma vez semeado o marco GOAL, `landmark_features` devolve a direção
  ponderada de B e `_route_candidates` inclui B como alvo prioritário — as 12
  features passam a variar com a posição de B, por desenho.

Isto é a concretização da decisão de Alexandre (2026-12-10) de que tudo o que
é descoberto é partilhado como informação — B incluído — e não é, por si só,
um vazamento: o B só entra depois de validado por duas fontes, nunca antes da
descoberta legítima por alguém. O que a decisão 4 tem de dirimir é o caso
adjacente: o marco DOOR.

### 4.3 A porta (DOOR): hoje, só por experiência própria — é aqui que D3 aterra

- `_landmark_kind_for_discovery_id` (`episode.py:1359-1374`): chave → KEY,
  inimigo → ENEMY, armadilha → TRAP. **A porta não tem tipo aqui** — a
  docstring afirma: *"não existe descoberta validada de porta com
  localização"*.
- Hoje, marcos DOOR só nascem de experiência própria do indivíduo:
  - contacto sensorial — porta adjacente ao agente (`episode.py:1978`);
  - porta aberta por ele próprio (`episode.py:2100`).
- Os outros marcos também têm vias próprias: B por estar em B
  (`episode.py:1221`), inimigo por contacto (`episode.py:1946`), chave por
  contacto/coleta (`episode.py:2017`), teleporte e armadilha por contacto
  (`episode.py:2244, 2256`).
- **Dependência de D3:** a decisão 4 decide a estratégia de rota da chave até
  à porta — marco DOOR por contacto sensorial próprio (o que o código faz
  hoje) vs. partilha validada de marcos DOOR com guarda de adjacência a B.
  Se D3 escolher a partilha validada, `_landmark_kind_for_discovery_id`
  (ou um caminho equivalente) passa a poder registar DOOR a partir do
  coletivo — e aí a guarda de adjacência a B é o que impede que a direção da
  porta denuncie a posição de B antes da descoberta legítima. Se D3 mantiver
  o contacto próprio, nada muda neste ponto.
- Consequência para o teste 1: no cenário do teste mediado (agente fresco,
  coletivo vazio), nenhuma das duas variantes de D3 altera as features de
  rota — a sonda §3.2 confirma zeros. O que D3 muda é a **interpretação** do
  teste 1 em cenários com conhecimento partilhado (variante §3.1 com ingestão
  ligada): com partilha validada de DOOR, um marco de porta adjacente a B
  faria as features variar com B — e só a guarda de adjacência decidiria se
  isso é partilha legítima ou vazamento. **Não finalizar a interpretação do
  teste 1 antes de D3.**

### 4.4 O que NÃO é superfície de vazamento neste ficheiro

- Os sensores (`default_agent_sensors`) ignoram a entidade de chegada — B não
  é sentido diretamente (auditoria §3.6; docstring em `episode.py:1200-1211`).
- `_record_spatial_visit` mantém o portão do módulo 04: a célula de B nunca
  entra como visita; o mapa do descobridor continua sem a célula por visita.
- `register_validated_landmark` (`episode.py:1561-1576`): "Nunca é chamado
  antes da validação: B só chega por `_seed_validated_final_point`".
- `IndividualSpatialMap.add_landmark` (`individual_map.py:180-191`): a
  PRIMEIRA identidade vence — um marco registado não muda de tipo.

## 5. Checklist de execução pós-decisão 4 (passos exatos, na ordem)

Quando a decisão 4 (D3) chegar, executar nesta ordem — nada disto foi feito
nesta etapa:

1. **Ler D3** e registar qual a variante escolhida (DOOR por contacto próprio
   vs. partilha validada com guarda de adjacência a B) e o texto exato da
   guarda, se houver.
2. **Aplicar a atualização da fixture** conforme o desenho §2.1 (derivar
   `input_size` do runner com as flags do teste; manter `output_size=3`,
   `hidden_layers=(16, 12)`, `seed=11`, `allow_legacy_interface=True`).
   Não fixar 45 como literal.
3. **Acrescentar a guarda de contrato dimensional** (variante §2.1): asserção
   de que `SensorSuite(default_agent_sensors()).input_size + 1 +
   ROUTE_FEATURE_COUNT` é o `input_size` usado — falha alto na próxima
   deriva de contrato.
4. **Implementar o teste negativo de vazamento via rota** conforme o desenho
   §3.1, incluindo o **controlo positivo** (B validado semeado → features
   não-zero e diferentes entre posições). O teste negativo sem o controlo
   positivo é vacuo.
5. **Rodar os 2 testes B1** (`tests/test_musa_mediated_temporal_channel.py`,
   os dois primeiros) e registar o resultado das asserções — sem presumir
   que passam.
6. **Se o teste 1 falhar** (padrões diferem entre posições de B): investigar
   `_route_features` / `_recheck_validated_locations` / `landmark_features`
   **antes** de tocar na asserção — pode ser vazamento real via rota. Se a
   falha vier de um marco DOOR partilhado adjacente a B, confrontar com a
   guarda de D3. **Não enfraquecer a asserção silenciosamente** — o remédio
   exige decisão de Alexandre.
7. **Se o teste 1 passar**, rodar também a variante com ingestão contínua
   ligada (§3.1) e a sonda original do módulo 32, e confirmar a capacidade
   do adversário (8/8 no codebook, 4/4 no teste) com o cérebro de 45 entradas.
8. **Re-rodar o conjunto A+B+C** (`test_musa_mediated_temporal_channel.py`,
   `test_musa_cooperative_semantic_secrecy.py`,
   `test_example_run_a_to_b_make_life.py` + `test_musa_interface_contracts.py`
   + `test_chat_decision_compat.py`) e, antes de qualquer declaração de
   verde, a suíte completa.
9. **Atualizar REGRAS_DO_PROJETO.md** com D3 e com o resultado da revalidação
   do teste 1 (esta etapa não tocou no ficheiro de regras).
10. **Corrigir o relatório da Onda 2** (auditoria §3.8 item 4): dividir o
    grupo B (B1 dimensão / B2 codec cooperativo) e emendar "byte-idêntica"
    para "mesma lista de testes; valores do erro diferem (37→45)".

## 6. Estado final

- HEAD inicial e final: `8d878b97` — sem commits funcionais, sem alterações em
  testes ou código, `REGRAS_DO_PROJETO.md` intocado, asserções de proteção
  contra vazamento de B intocadas, nenhuma das 8 decisões pendentes executada.
- Único ficheiro novo: este documento.
- Ficheiros de auditoria não commitados
  (`AUDITORIA-COMPLETA-2026-12-11.md`, `AUDITORIA-GRUPOS-B-C-2026-12-11.md`)
  ficam como estão — não incluídos neste commit.
- **Etapa segurada, aguardando a decisão 4.** O desenho da fixture (§2), o
  desenho do teste negativo com sonda preliminar (§3) e a análise da
  superfície (§4) estão prontos para execução imediata quando D3 chegar.
