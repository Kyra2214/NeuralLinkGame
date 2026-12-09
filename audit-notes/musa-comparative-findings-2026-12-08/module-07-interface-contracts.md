# Módulo 07 (G) — Contratos semânticos consultados

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** auditoria comparativa de 2026-12-08, §3.1 (F11), §6, §11 item 10; frente 04 (F11)
**Commit correspondente:** `f9b3c97a9e09a410995fcb6de72110065d78f0b8` (push único final, módulos 02–08, 2026-12-08)

## Problema original

`InterfaceContract` existia como dado declarativo, mas só era consultado
em snapshots. Em todos os outros pontos a compatibilidade era aceita por
nome, dimensão ou formato:

- `attach_brain`: só comparava `input_size`/`output_size`. Um cérebro
  treinado sob outro layout de sensores, com a mesma largura total,
  conectava silenciosamente e seus pesos eram reinterpretados.
- `expand_brain`: só comparava dimensões; nada garantia que as entradas
  antigas significassem o mesmo na interface nova.
- `SensorSuite.observe`: validava dimensão e finitude, não o contrato.
- `MemoryReplayPolicy`/`EpisodicReplayPolicy.select_action`: só comparavam
  `len(state)`/`len(action)` — um registro validado sob outra interface,
  com as mesmas dimensões, seria reproduzido.
- `attach_cooperative_codec`: só comparava dimensões.

## Causa técnica

O cérebro, a expansão, o replay e o codec não carregavam a identidade
semântica da interface; sem ela, não havia nada para consultar.

## Solução implementada

### 1. A interface passa a ser carregada e comparada por assinatura

`domain/interface_contract.py` ganhou `build_interface()` (sensores +
ação + blocos extras, na ordem da observação) e `interface_signature()`
(sha256 do JSON canônico). Igualdade de assinatura é igualdade semântica
completa — nome, versão, significado, largura, normalização e classe de
acesso. Dimensão igual não prova equivalência.

### 2. O cérebro carrega sua interface

`NeuralNetwork(interface=...)`: campo opcional, preservado por `clone()`,
`mutate()` e mutação topológica, serializado em `to_dict`/`from_dict`.
JSON antigo sem o campo carrega como `interface=None` (legado).

### 3. `attach_brain` consulta os contratos

`ModularIndividual.attach_brain(..., extra_inputs=..., allow_legacy_interface=False)`:
- Cérebro com interface: a assinatura completa precisa ser idêntica à
  do indivíduo (sensores + ação + extras); divergência recusa com as
  duas assinaturas.
- Cérebro sem interface: recusa, salvo `allow_legacy_interface=True`
  explícito no ponto de conexão.
- As verificações de dimensão continuam existindo (erros mais claros).

`EpisodeRunner.attach_brain` repassa o flag e o layout de extras do
episódio; `reset()` reanexa o mesmo cérebro ao episódio novo mantendo a
permissão que o attach original já tinha (a interface é idêntica).

### 4. `observe()` verifica a interface a cada tick

`EpisodeRunner._compute_observation` compara a assinatura da interface
atual com a do cérebro conectado: uma flag ligada depois do attach sem
expansão do cérebro falha alto (`RuntimeError`) em vez de reinterpretar
pesos. Cérebros legados sem interface não são verificáveis por este
caminho. `SensorSuite.observe` passou a validar a largura pelo
**contrato** do sensor, não pela dimensão declarada isolada.

### 5. `expand_brain` exige prefixo semântico

Com `source_interface`/`target_interface` declaradas, a origem precisa
ser prefixo do destino: mesmos contratos de sensores na mesma ordem,
mesmo contrato de ação (a largura pode crescer só pelas saídas novas),
mesmos blocos extras na mesma ordem. O resultado carrega a interface de
destino. Sem as interfaces, exige `allow_legacy_interface=True`.
`enable_spatial_chat_decision` identifica origem e destino pelo episódio;
`_make_life` e a fábrica de população carimbam o cérebro na criação.

### 6. Snapshots registram a interface completa

`IndividualSnapshot.capture(..., extra_inputs=...)` registra também os
blocos extras (antes só sensores + ação); `to_dict`/`from_dict` os
preservam. `instantiate` verifica o cérebro carregado contra o snapshot
e só aceita cérebro legado sem interface porque o snapshot o identifica
explicitamente (indivíduo, experimento, namespace, contratos validados).

### 7. Transferência: replay só sob a mesma assinatura

- `report_discovery` carimba `interface_signature` nos detalhes; o
  registro guarda o carimbo no payload (`classify_and_record`).
- `MemoryReplayPolicy` e `EpisodicReplayPolicy.select_action` recebem
  `interface_signature=` e só reutilizam registros/episódios com a
  mesma assinatura. Registros legados sem carimbo só valem para
  chamadores legados sem assinatura (None == None) — o comportamento
  antigo é preservado para código antigo, e o episódio (que sempre
  fornece sua assinatura) nunca reproduz registro sem carimbo.
- `interface_signature` entrou na allowlist pública de
  `access_policy.py`: é um hash do contrato, metadado público como
  `record_id`, e precisa sobreviver a `query_for_agent` para o replay
  funcionar. A política de decisão é `None` em produção (coordenador e
  exemplo), então o replay continua desligado; o que mudou é que ele não
  pode mais ser ligado de forma insegura.

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/domain/interface_contract.py` | `build_interface`, `interface_signature` |
| `src/neural_link_game/domain/brain.py` | `NeuralNetwork(interface=...)`, round-trip, `clone` preserva |
| `src/neural_link_game/domain/individual.py` | `observation_interface`, `attach_brain` com verificação de assinatura + legado explícito |
| `src/neural_link_game/domain/sensors.py` | `observe` valida a largura pelo contrato |
| `src/neural_link_game/engine/episode.py` | `observation_extra_layout/interface/signature`, verificação de deriva em `_compute_observation`, `attach_brain` repassa flag e extras, `report_discovery` carimba, `select_action` recebe assinatura, `reset` preserva permissão do reanexo, capturas de snapshot com extras |
| `src/neural_link_game/evolution/brain_upgrade.py` | `expand_brain` com interfaces e prefixo, carimbo do destino |
| `src/neural_link_game/evolution/population.py` | `enable_spatial_chat_decision` com interfaces; fábrica carimba na criação |
| `src/neural_link_game/evolution/topology.py` | mutação topológica preserva a interface |
| `src/neural_link_game/examples/run_a_to_b_population.py` | `_expand_brain_inputs` repassa interfaces; `_make_life` carimba e expande com interfaces |
| `src/neural_link_game/examples/run_single_goal.py` | cérebro carimbado na criação |
| `src/neural_link_game/lab/episode_benchmarks.py`, `lab/research.py` | cérebros carimbados / interface herdada na reconstrução |
| `src/neural_link_game/domain/individual_snapshot.py` | `capture`/`to_dict`/`from_dict` com `extra_inputs`; `instantiate` verifica o cérebro e aceita legado só via snapshot |
| `src/neural_link_game/memory/collective_memory.py` | payload guarda `interface_signature` |
| `src/neural_link_game/memory/access_policy.py` | `interface_signature` na allowlist pública |
| `src/neural_link_game/memory/decision.py` | as duas políticas exigem a mesma assinatura |
| Testes atualizados (mudança de comportamento intencional) | `test_modular_individual_behavior.py`, `test_body_profiles.py`, `test_episode_collective_queries.py`, `test_memory_sensor_integration.py`, `test_chat_decision_compat.py`, `test_example_run_a_to_b_helpers.py`, `test_example_run_a_to_b_make_life.py`, `test_cooperative_population_factory_interface.py`, `test_individual_planning.py`, `test_integration_consolidation.py` — cérebros carimbados com a interface do indivíduo/runner, ou `allow_legacy_interface=True` explícito onde o teste exerce a mecânica com dublês legados |
| `tests/test_musa_interface_contracts.py` | **criado** — 11 testes |
| `audit-notes/musa-comparative-findings-2026-12-08/module-07-interface-contracts.md` | **criado** — este documento |

## Testes novos

`tests/test_musa_interface_contracts.py` — 11 testes:

1. `attach_brain` aceita interface idêntica.
2. `attach_brain` recusa mesma largura com semântica diferente (versão
   do sensor alterada).
3. `attach_brain` recusa cérebro sem interface sem o flag; aceita com ele.
4. A interface sobrevive a `to_dict`/`from_dict`.
5. JSON legado sem interface carrega como `None`.
6. `expand_brain` exige prefixo e carimba o destino.
7. `expand_brain` recusa mudança semântica, interfaces incompletas e
   expansão sem identificação.
8. `MemoryReplayPolicy` só reutiliza sob a mesma assinatura (e legado
   só para chamador legado).
9. `report_discovery` carimba `interface_signature` no registro.
10. `observe()` recusa deriva de interface após o attach.
11. Restauração de snapshot verifica o cérebro carimbado e recusa o
    estrangeiro.

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree.

```text
PYTHONPATH=src python -m pytest -q
# 2395 passed, 33 subtests passed
```

Suíte completa, após corrigir o blast radius do fechamento por padrão:
cérebros criados em `run_single_goal`, benchmarks, research e nos testes
passaram a ser carimbados; expansões de teste com cérebros legados usam
`allow_legacy_interface=True` explícito; `reset()` preserva a permissão
do attach original no reanexo. Durante o módulo, dois erros foram do
próprio trabalho: a captura do `__init__` chamava o layout de extras
antes das flags existirem (corrigido para layout vazio, que é o correto
ali — o attach recaptura), e `_parse_interface_contracts` validava mas
descartava `extra_inputs` (corrigido para preservá-los).

## Limitações restantes

1. **Codec cooperativo:** a identidade do codec além da largura (o
   vocabulário de papéis, que define qual bit é qual papel) não entra na
   assinatura — o bloco cooperativo registra só a largura. Um codec com o
   mesmo formato mas vocabulário diferente passaria na verificação; a
   troca de vocabulário é um acordo de população, imposto pelo
   coordenador que constrói codec e cérebro juntos. Ver módulo 08.
2. **Registros históricos sem carimbo** nunca serão reproduzidos pelo
   episódio (que sempre fornece sua assinatura). É o comportamento
   seguro pretendido, não uma regressão: eles foram gravados sem
   identificação de interface.
3. **A política de decisão é `None` em produção** — o replay continua
   desligado; este módulo endurece o mecanismo, não o liga.
