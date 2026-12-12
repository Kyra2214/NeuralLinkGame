# Relatório — Etapa A: alinhar benchmarks ao contrato de 44 entradas

Data: 2026-12-11

## Identificação

- Branch: `fix/chat-vivos-2026-12-10`
- HEAD inicial: `75fbb5420eec995c295c0dfe4f93d6a5ea3d8f95` (verificado no início da etapa)
- HEAD final: `df4b33ad017128aa25094d800f34ce180673b695` (hash do commit criado;
  ver `git log -1` para confirmação após o amend editorial do relatório,
  que mantém o mesmo commit único)
- Commit criado: `df4b33ad017128aa25094d800f34ce180673b695` — mensagem exata `fix(benchmarks): align brain dimensions with route planning inputs`
- Worktree: `~/workspace/nlg-chat-vivos-worktree`
- Log da suíte completa: `~/workspace/suite-etapa-a-2026-12-11.log`

## Diagnóstico

### Causa raiz

Duas metades da mesma causa, ambas nos consumidores que constroem cérebros
novos para um `EpisodeRunner`:

1. **Dimensionamento do cérebro só pelos sensores (32).** Em
   `src/neural_link_game/examples/run_single_goal.py:53` e em
   `src/neural_link_game/lab/episode_benchmarks.py:159` (`_build`), a rede
   era criada com
   `input_size = runner.agent.get_component(SensorSuite).input_size` (32).
   Mas `EpisodeRunner.attach_brain` (`engine/episode.py:4706`) exige
   `sensores + extra_input_size + cooperative_input_size`. Desde o commit
   `31a5e21e` o `route_planning` é sempre ligado e `extra_input_size` soma
   sempre `ROUTE_FEATURE_COUNT` (12) — medido nesta etapa: sensores 32,
   `extra_input_size` 12 (só rota; todos os demais blocos opcionais
   desligados nestes caminhos), `cooperative_input_size` 0, total 44.
   O `attach_brain` recusava com
   `ValueError: Cérebro espera 32 entradas, mas o contrato fornece 44`
   (`domain/individual.py:151`). A interface já estava correta nos dois
   pontos (`interface=runner.observation_interface()`, que inclui o bloco
   de rota) — só o `input_size` estava errado.
2. **Alimentação do cérebro só com os sensores (32).** Em
   `episode_benchmarks.py:200` (`_run`), a observação era montada com
   `runner.agent.observe(runner.world)`, que devolve só os sensores (32).
   Depois da correção (1), o cérebro passou a esperar 44 e o erro mudou
   para `ValueError: A rede espera 44 entradas, recebeu 32`
   (`domain/brain.py:127`). O caminho canónico é `runner.observe()`
   (`_compute_observation`, `engine/episode.py:972`), que monta sensores
   + blocos extras (rota sempre presente, último bloco) — exatamente como
   `EpisodeRunner.run_brain` faz. Esta segunda metade só apareceu depois
   de corrigir a primeira, porque antes o `attach_brain` falhava primeiro.

Origem das dimensões (investigada, não substituída por texto): o número 32
é `SensorSuite.input_size` em tempo de execução (não há literal `32` nos
ficheiros afetados); o 12 é `ROUTE_FEATURE_COUNT`
(`engine/route_planning.py:83` = landmarks + plano de rota), somado
incondicionalmente em `EpisodeRunner.extra_input_size`
(`engine/episode.py:1030-1040`) e anexado por último em
`observation_extra_layout` (`episode.py:1058`) e em `_compute_observation`
(`episode.py:1006-1008`). Nenhum `32` foi trocado por `44` por busca
textual: a correção usa a fórmula do contrato, que continua correta se os
blocos opcionais mudarem.

### Arquivos afetados

- `src/neural_link_game/examples/run_single_goal.py` — construção da rede
  do exemplo de um indivíduo (10 testes).
- `src/neural_link_game/lab/episode_benchmarks.py` — `_build` (construção
  da rede) e `_run` (alimentação da observação) do benchmark de episódio
  (4 testes em `test_episode_benchmark.py` + 1 falhado e 3 erros em setup
  em `test_episode_benchmark_report_and_cli.py`).

### Por que os benchmarks estavam incompatíveis

`run_single_goal.py` é idêntico ao do `a9cd7cc3`, onde
`route_planning_enabled` nem existia em `episode.py` e o bloco de rota não
era somado — dimensionar só pelos sensores era então correto. A remoção do
`route_planning` como opção (sempre ligado, `31a5e21e`) mudou o contrato
para 44 sem atualizar estes dois consumidores. O padrão canónico já
existia no resto do código (`evolution/population.py:184,256,468` e
`examples/run_a_to_b_population.py:336` usam
`sensores + episode.extra_input_size`); só estes dois pontos o ignoravam.

### Levantamento de todos os consumidores que assumiam 32 entradas

Varredura de todos os pontos que constroem cérebros novos e de todos os
`attach_brain` (`src`, `scripts`, `tests`):

- **Assumiam 32 e foram corrigidos (2):** `run_single_goal.py:53`,
  `episode_benchmarks.py:159` (+ `_run`, linha 200, observação parcial).
- **Já corretos, não tocados:** `evolution/population.py` (fórmula
  completa + `expand_brain`), `examples/run_a_to_b_population.py:336`
  (fórmula completa), `curriculum/orchestrator.py:102` (reutiliza
  `member.brain.clone()`), `engine/episode.py:4842` (reanexo do mesmo
  cérebro no `reset`), `domain/individual_snapshot.py:273` (restauração
  com a interface do snapshot), `evolution/breeding.py:167,312`,
  `lab/research.py:318` (reutilizam `previous.input_size`), testes de
  contrato/interface (`test_musa_interface_contracts.py`,
  `test_modular_individual_behavior.py`) que usam
  `ModularIndividual.attach_brain` direto — ali `additional_input_size`
  é 0 por definição, logo sensores-só é o contrato correto.
- **Não são desta etapa, não tocados:** grupo B cooperativo
  (`engine/population_runner.py:39-44`, `evolution/coordinator.py:678`)
  e grupo C (`evolution/brain_upgrade.py:181`).

## Correções

1. `run_single_goal.py` — `input_size` passa a ser
   `SensorSuite.input_size + runner.extra_input_size + runner.cooperative_input_size`
   (44) e `output_size` passa a ser
   `action_size + runner.extra_output_size + runner.cooperative_output_size`
   (2; os termos extras são 0 neste caminho, sem mudança de comportamento).
   A fórmula é exatamente a que `EpisodeRunner.attach_brain` verifica.
2. `episode_benchmarks.py::_build` — mesma fórmula de `input_size` /
   `output_size` na construção da rede do benchmark.
3. `episode_benchmarks.py::_run` — observação passa de
   `runner.agent.observe(runner.world)` (só sensores, 32) para
   `runner.observe()` (observação completa do episódio, 44), o mesmo
   caminho de `EpisodeRunner.run_brain`.

### Contratos preservados

- `route_planning` continua sempre ligado; não foi desligado, tornado
  opcional, nem removido; as 12 entradas continuam presentes e por último.
- Arquitetura sensorial inalterada; dimensão real do cérebro não reduzida
  (32 → 44, não o inverso); inicialização de pesos e entradas inalterada
  (mesma `NeuralNetwork`/`NeuralNetworkConfig`, mesma seed por indivíduo).
- Nenhuma compatibilidade silenciosa: `attach_brain` continua a recusar
  dimensionamento errado com `ValueError`; nenhuma guarda foi relaxada.
- A instrumentação do benchmark é preservada: `runner.observe()` chama
  `SensorSuite.observe` internamente, por isso a etapa `sensores` e a
  subdivisão por sensor continuam a ser medidas; os testes de
  instrumentação (`test_instrumentation_is_restored`,
  `test_report_has_workload_result_and_stage_breakdown`) passam.

### Comportamentos não modificados

- Topologia oculta (16, 12), seeds, fases de referência, CLI do benchmark
  e do exemplo, formato do relatório e do registro JSON: inalterados.
- Nenhum ficheiro de teste foi alterado; nenhum skip, mock artificial,
  tolerância ampliada ou redução de cobertura.
- `REGRAS_DO_PROJETO.md` não foi alterado (§8: route_planning sempre
  ligado, seed 7 fixa).
- O ficheiro não commitado
  `docs/experiments/chat-vivos-fase1/AUDITORIA-COMPLETA-2026-12-11.md`
  não foi tocado (nem descartado, nem sobrescrito, nem commitado).

## Testes

### Reprodução antes de corrigir

Comando (worktree, `TMPDIR=/home/hatch/tmp-nlg`, `PYTHONPATH=src`):

```sh
/home/hatch/workspace/nlg-musa-venv/bin/python -m pytest \
  tests/test_episode_benchmark.py \
  tests/test_episode_benchmark_report_and_cli.py \
  tests/test_example_run_single_goal_main.py -q -p no:cacheprovider
```

Resultado: **15 failed, 17 passed, 3 errors em 2,52 s** — lista idêntica
à da Onda 2 (4 + 1 + 10 falhados; 3 erros em setup no ficheiro de
relatório/CLI). Erro: `ValueError: Cérebro espera 32 entradas, mas o
contrato fornece 44`.

### Após a correção (1) — dimensionamento

Mesmo comando: **5 failed, 27 passed, 3 errors em 45,63 s**. Os 10 testes
de `run_single_goal` passaram. Os 8 restantes do benchmark falhavam com o
novo erro `ValueError: A rede espera 44 entradas, recebeu 32` — o que
revelou a segunda metade da causa (observação parcial em `_run`).

### Após a correção (2) — observação completa

Mesmo comando: **35 passed em 45,41 s** — os 15 testes e os 3 erros do
grupo A resolvidos.

### Regressão direcionada

Comando: mesmo ambiente, 16 ficheiros — planeamento
(`test_route_planning.py`, `test_individual_planning.py`,
`test_contextual_planning*.py`), compatibilidade do cérebro
(`test_musa_interface_contracts.py`, `test_interface_contracts.py`,
`test_modular_individual_behavior.py`, `test_individual_component_contract.py`),
sensores (`test_sensor_layout.py`, `test_world_boundary_sensor.py`,
`test_ray_sensor_geometry.py`, `test_memory_sensor_integration.py`) e
benchmarks (`test_lab_benchmarks_and_metadata.py`,
`test_evolution_benchmark.py`,
`test_evolution_benchmark_validation_and_cli.py`,
`test_examples_main.py`, `test_example_run_reference_main.py`).

Resultado: **183 passed, 5 subtests passed em 107,65 s (0:01:47)**.

### Pendências antigas confirmadas inalteradas (não corrigidas)

`tests/test_musa_cooperative_semantic_secrecy.py`,
`tests/test_musa_mediated_temporal_channel.py`,
`tests/test_example_run_a_to_b_make_life.py`: **5 failed, 43 passed em
132,46 s (0:02:12)** — exatamente os mesmos 5 (grupo B: 4 cooperativos;
grupo C: 1 `brain_upgrade`, `AssertionError` em
`evolution/brain_upgrade.py:181`). Nem corrigidos, nem piorados.

### Suíte completa

Comando (worktree, `TMPDIR=/home/hatch/tmp-nlg`, `PYTHONPATH=src` — o mesmo
da Onda 2):

```sh
/home/hatch/workspace/nlg-musa-venv/bin/python -m pytest -q -p no:cacheprovider
```

Log: `~/workspace/suite-etapa-a-2026-12-11.log`.

Resultado: **5 failed, 3.141 passed, 1 skipped, 68 subtests passed, 0
errors, em 3.595,95 s (0:59:55), exit code 1** (o exit 1 vem das 5
falhas restantes, todas pré-existentes — ver abaixo).

Comparação com a Onda 2 (efetivo após a correção F317: 3.123 passed, 20
failed, 3 errors, 1 skipped): **+18 passed, −15 failed, −3 errors**; o
total executado é o mesmo (3.147 testes). As 5 falhas restantes são
exatamente os grupos B (4) e C (1) — nenhuma falha nova, nenhum erro novo.

Nota de execução: a primeira tentativa da suíte completa foi interrompida
aos ~44% por um reinício do runtime (log parcial sem resumo final, sem
`EXIT=`); a corrida registada acima é uma corrida completa nova, do zero,
até ao fim.

## Auditoria

- Diff revisto (`git diff`): 2 ficheiros, +35/−5 linhas — só
  dimensionamento do cérebro (2 pontos) e alimentação da observação (1
  ponto), com comentários que citam o contrato. Nenhuma regra funcional
  alterada; nenhum ficheiro de teste alterado.
- Regressões encontradas durante a etapa: 1 — a observação parcial em
  `_run`, mascarada antes pelo falhanço do `attach_brain`; corrigida na
  mesma etapa (correção 3 acima), sem simular aprovação.
- Estado do repositório após o commit: limpo (`git status` só mostra o
  ficheiro não commitado `AUDITORIA-COMPLETA-2026-12-11.md`, intocado por
  decisão); branch `fix/chat-vivos-2026-12-10`, um commit à frente de
  `75fbb542`; sem push, merge, PR ou CI.
- Pendências antigas (fora da Etapa A, não corrigidas): grupo B (4
  testes cooperativos, `ValueError` em `engine/population_runner.py:44`),
  grupo C (1 teste, `AssertionError` em `evolution/brain_upgrade.py:181`).

## Próxima ação

Aguardar autorização para a próxima etapa. Não foram executadas etapas
futuras: as 8 decisões de desenho e as pendências G2/G3, H-G3/D8, D3,
C-B1/C-B2, H-G5/H-G6/H-G7/D4/D9, C-B11 continuam pendentes de decisão.
