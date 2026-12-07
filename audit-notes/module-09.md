# Auditoria independente — Módulo 9: Executor A→B

**Status:** concluído e aguardando publicação documental  
**Repositório:** `Kyra2214/NeuralLinkGame`  
**Branch:** `audit/second-independent-2026-12-06`  
**SHA de entrada:** `77e97144076f53bd062a62d93802f8b07cbb8152`  
**Escopo:** executor populacional A→B em `examples/run_a_to_b_population.py`: criação de vidas, sanitização de observações, laço de rodadas, vitória, score observado pelo executor, seleção de Alfa, renascimento, herança, mutação, recompensas tardias, logs, resumo e comportamento diante de exceções.

## Conclusão executiva

**Status: parcialmente conforme.** O caminho real executa as vidas na ordem `observe → decide → step`; a vitória é reconhecida pela transição física/ambiental da vida para `status == "success"`, e não pela distância aproximada armazenada no resumo. A posição de B não foi encontrada como entrada sensorial, sinal de ação, score, chave de seleção ou critério de renascimento no executor examinado. A criação inicial, IDs, gerações, metadados de linhagem, mutação e memória 2+X foram exercitados pelos testes focalizados.

A seleção contínua de Alfa permanece a regra própria score-first já registrada como A26, e as recompensas tardias continuam sendo aplicadas depois do processamento das vidas e da seleção de Alfa daquela rodada, conforme A27. Esses pontos foram reexaminados neste módulo somente no caminho A→B e não são registrados novamente como achados novos.

Foi reproduzido um achado novo:

- **A33 (médio):** uma exceção não tratada durante a criação de uma vida deixa artefatos parciais — log, bancos SQLite, arquivos WAL/SHM e `.run.lock` — sem resumo final e sem cleanup explícito; a tentativa de reutilização do mesmo diretório é recusada pelo artefato deixado, antes de qualquer recuperação ou continuação documentada.

Nenhum código de produção, teste oficial, regra ou configuração foi alterado.

## Integridade, estado e método

A entrada do módulo foi verificada com árvore limpa e branch sincronizada:

```text
git status --short --branch
git rev-parse HEAD
git rev-parse '@{upstream}'
```

Resultado de entrada:

```text
## audit/second-independent-2026-12-06...origin/audit/second-independent-2026-12-06
77e97144076f53bd062a62d93802f8b07cbb8152
77e97144076f53bd062a62d93802f8b07cbb8152
```

Foram lidos `REGRAS_DO_PROJETO.md`, o executor completo, os testes específicos do executor e os relatórios dos Módulos 4, 6, 7 e 8. As sondas foram executadas em diretórios temporários sob `/tmp`; nenhuma foi adicionada ao repositório.

A primeira tentativa da bateria herdada mencionou `tests/test_example_run_a_to_b_population.py`, arquivo que não existe. O comando foi corrigido sem interpretar a falha de seleção como falha do código. A bateria correta foi executada com `PYTHONPATH=src`, `PYTHONDONTWRITEBYTECODE=1` e sem cache:

```text
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider \
  tests/test_example_run_a_to_b_main_loop.py \
  tests/test_example_run_a_to_b_main_setup.py \
  tests/test_example_run_a_to_b_main_reports.py \
  tests/test_example_run_a_to_b_make_life.py \
  tests/test_example_run_a_to_b_helpers.py
```

**Resultado: 152 passed em 4,03 s.**

Também foi executado um smoke real, com uma vida e duas rodadas:

```text
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python3 -m \
  neural_link_game.examples.run_a_to_b_population \
  --population-size 1 --max-population-steps 2 \
  --output "$TMP/result.json" --memory-dir "$TMP/memory"
```

O processo retornou código 1 por atingir `max_population_steps`, criou o resumo e o log, não produziu vencedor e registrou `population_steps=2`, `lives_created=1`, `winner=null` e `stop_reason="max_population_steps"`. A aproximação ou uma posição reportada não foi tratada como vitória.

## Arquivos e funções examinados

- `run_a_to_b_population.py:_make_life`: IDs, bancos individuais, herança, sensores, arquitetura 2+X, cérebro, mutação, topologia, política de vida e metadados.
- `run_a_to_b_population.py:main`: defaults, isolamento de diretórios, criação da população, laço, seleção, renascimento, relatórios, resumo e encerramento.
- `run_a_to_b_population.py:_apply_pending_discovery_rewards`: aplicação idempotente de recompensas a vidas ativas ou já encerradas.
- `tests/test_example_run_a_to_b_main_loop.py`: ordem de tick, vitória, morte, Alfa, renascimento, arquivo comportamental, recompensa tardia e exceção de `KeyboardInterrupt`.
- `tests/test_example_run_a_to_b_main_setup.py`: defaults, caminhos, rejeição de diretório/log existentes e isolamento por experimento.
- `tests/test_example_run_a_to_b_main_reports.py`: relatórios, resumo, linhagem, topologia e métricas.
- `tests/test_example_run_a_to_b_make_life.py`: sanitização de sensores, memória, cérebro, herança e metadados.
- `tests/test_example_run_a_to_b_helpers.py`: expansão, memória coletiva, linhagem e recompensas tardias.
- `REGRAS_DO_PROJETO.md`: missão sem pistas, exploração, penalidades, descoberta e herança.

## Caminho real do executor

A fábrica remove `GoalVectorSensor`, elimina `goal` de alvos de proximidade e adiciona `goal` à lista de entidades ignoradas pelos raios. O destino continua disponível ao ambiente para verificar a conclusão, mas não entra na observação da vida. A entrada neural é composta pelos sensores sanitizados e pelos sensores de memória; não há direção, distância ou coordenadas de B fornecidas pelo executor.

Cada rodada abre um escopo de mundo e congela os candidatos a Alfa antes de processar vidas. Para cada item ativo, a ordem observada no código é:

```text
observation = episode.observe()
action = episode.decide(observation)
episode.step(action)
```

Após o `step`, o executor registra curiosidade, passagem pela célula e eventos de descoberta. Se a vida estiver em `success`, ela é atribuída a `winner` e o laço interno é interrompido; não há registro de `life_ended` nem renascimento dessa vida. Ao fim do laço, a vida vencedora é consolidada e o resumo calcula `distance_remaining` apenas como métrica de relatório.

Para vidas que terminam sem sucesso, o executor registra score, status, razão, passos, posição e distância restante no resumo/log. Em `score_floor`, seleciona o primeiro candidato elegível dentre os que existiam no início da rodada, ordenados por:

```text
(score_tracker.score, curiosity_score, -world.tick)
```

A distância a B não participa dessa chave. O cérebro do Alfa ou uma amostra do arquivo comportamental é herdado, sofre mutação paramétrica e, em alguns casos, mutação topológica. O filho recebe geração, `alpha_parent_id`, `parent_score`, razão de nascimento, parâmetros mutados e topologia nos metadados. Vidas terminadas por timeout ou outra razão não `score_floor` não herdam o cérebro por essa regra e dão origem a uma nova linhagem, embora sua memória seja consolidada; essa diferença foi observada, mas não foi convertida em novo achado porque a política de reprodução/herança já foi auditada nos Módulos 6 e 7.

A consolidação ocorre antes da criação da substituta. Depois de todas as vidas da rodada, `_apply_pending_discovery_rewards` é chamado uma vez. Portanto, uma validação tardia aplicada nesse ponto não retroage a escolha de Alfa já feita na mesma rodada; ela pode influenciar rodadas posteriores por alterar score de vidas ativas ou registros de vidas encerradas. Essa é a ordem de A27, reexaminada sem duplicação.

## Sondas independentes e resultados

### Posição e distância de B

A inspeção e os testes de `_make_life` confirmaram a remoção do vetor de objetivo, a filtragem de proximidade e a exclusão de `goal` nos raios. A sonda de smoke produziu apenas encerramento por limite global; o resumo expôs a distância restante, mas não a utilizou para concluir a missão. No laço, vitória depende exclusivamente de `episode.status == "success"` imediatamente após `episode.step(action)`. Não foi encontrada leitura de `GOAL` para score, ação, Alfa ou renascimento; `GOAL` aparece na métrica de distância do resumo e do registro de vida encerrada.

Isso não prova aprendizagem, causalidade de trajetória, melhora de score ou conclusão da missão em campanha evolutiva. Confirma somente a separação entre verificação final do objetivo e sinais usados pelo executor para condução/seleção.

### Seleção, herança e metadados

Os testes focalizados reproduziram empate por curiosidade, exclusão de cérebros não neurais, exclusão de vidas mortas e recém-nascidos dos candidatos da rodada, seleção de Alfa distinto do membro substituído, fallback para nova linhagem, uso probabilístico do arquivo comportamental e aumento de mutação após estagnação. Também confirmaram:

- IDs `a-to-b-individual-XXXXXX` e `a-to-b-brain-XXXXXX` coerentes com o serial;
- geração inicial zero e geração do filho igual à geração do pai mais um quando há pai;
- `alpha_parent_id`, `parent_score_at_birth`, `birth_reason`, `mutation_strength`, `topology_mutation`, `mutated_parameters`, camadas ocultas e `life_serial` nos metadados;
- cérebro do progenitor não mutado no lugar;
- herança de registros consolidáveis na memória individual 2+X;
- consolidação antes da substituição.

Essas evidências demonstram integração técnica e coerência de registros nos casos cobertos, não aprendizagem útil nem melhoria causal de comportamento.

### Vitória física versus distância do resumo

Os testes substituem uma vida controlável para marcar `status="success"` após `step`, verificando que a rodada termina, que a vida seguinte não é passada depois da vitória na mesma rodada e que o resumo marca `stop_reason="victory"`. O campo `distance_remaining` é calculado depois, a partir da posição final. Assim, o valor aproximado do relatório não é o predicado de vitória. Não foi realizado um experimento físico de aproximação arbitrária com o runner completo que chegasse perto de B sem satisfazer a colisão/objetivo; essa é uma limitação, não uma falha reproduzida.

### Descoberta tardia

Os testes do laço confirmam que as recompensas pendentes são chamadas depois do processamento/renascimento das vidas da rodada, uma vez por rodada, e que são idempotentes por `record_id`. Uma vida ativa recebe o evento no `ScoreTracker`; uma vida encerrada recebe ajuste no registro de resumo e o evento é anexado ao log. O executor atualiza `last_discovery_round` quando há promoção tardia, mas não reconstrói a escolha de Alfa daquela rodada. Isso confirma a ordem específica já documentada como A27; não é um novo achado A33.

### Exceção e artefatos — A33

**Classificação:** médio — recuperação operacional/limpeza de execução interrompida.  
**Status:** reproduzido em sonda independente durante criação de vida.

A sonda substituiu temporariamente `_make_life` por uma função que levanta `RuntimeError("creation-failure")`, após a preparação real de diretórios, locks e bancos. Com `--population-size 1`, a execução levantou a exceção, não criou `result.json` e deixou:

```text
individual-logs.jsonl
memory/.run.lock
memory/chat.sqlite3
memory/chat.sqlite3-shm ou WAL conforme o backend
memory/collective.sqlite3
memory/collective.sqlite3-shm
memory/collective.sqlite3-wal
memory/heritage.sqlite3
memory/world-knowledge.sqlite3
```

Na mesma sondagem, uma segunda tentativa com outro arquivo de saída e o mesmo diretório foi recusada antes da execução, inicialmente porque `individual-logs.jsonl` já existia. O lock e os bancos parciais também fazem parte do estado residual. O `finally` do executor fecha apenas o escopo de rodada; o fechamento de `memory_lock` ocorre no caminho normal após a escrita do resumo. Não há bloco de cleanup para exceções gerais durante preparação/criação.

O impacto é operacional: uma falha de criação pode deixar uma execução sem resultado canônico, com dados incompletos e sem procedimento interno de retomada/limpeza; a política de “não reutilizar” evita sobrescrita, mas também impede uma nova tentativa no mesmo diretório até intervenção externa. A sonda não afirma corrupção de SQLite nem perda de dados previamente consolidados; ela demonstra somente o conjunto de artefatos parciais e a ausência de resumo/cleanup no caminho de exceção.

Uma tentativa adicional de substituir a vida por um objeto incompleto falhou ainda antes do `step`, ao acessar `status`; por isso não foi usada como evidência de uma falha interna do `EpisodeRunner`. O caso de criação acima é suficiente e reproduzível contra a preparação real do executor.

## Reavaliação histórica

- **A02 e M3-01/M3-02:** o executor A→B atual sanitiza sensores na fábrica; não foram registrados como novos achados. Os caminhos alternativos de restauração/sensores permanecem conclusões históricas dos Módulos 1–3 e não foram reabertos aqui.
- **A14–A17:** pressão, D9 e inatividade são executados dentro da `EpisodeRunner` usada pelo A→B, mas não foram reauditados neste módulo. O texto da CLI que descreve `contextual` como desligando pressão e `-50` permanece a inconsistência documental DOC-05/Achados anteriores, não A33.
- **A26:** a escolha própria de Alfa do A→B é score-first com curiosidade e desempate por idade do mundo; distância a B não participa. Reconfirmado, sem novo identificador.
- **A27:** recompensas tardias são aplicadas após o processamento das vidas e da escolha da rodada; podem afetar seleções posteriores, não retroagir a escolha já feita. Reconfirmado, sem novo identificador.
- **A28–A32:** não foram repetidos; foram apenas considerados para evitar misturar expansão de cérebro ou persistência de checkpoint com o escopo do executor.
- **Herança e memória:** os testes confirmam integração, IDs e metadados, mas não evidenciam aprendizagem, melhoria de score, trajetória ou missão concluída. Essa limitação permanece explícita e não é transformada em achado novo.

## Limitações

1. A bateria foi focalizada em cinco arquivos de testes e totalizou 152 testes; não é a suíte completa.
2. O smoke real usou apenas uma vida e duas rodadas, terminando por limite global; não houve campanha evolutiva longa, vitória física real ou comparação estatística entre seeds.
3. As sondas de posição/distância usaram inspeção, testes controláveis e o smoke real; não foi executado um controlador adversarial completo que se aproximasse arbitrariamente de B sem cumprir o objetivo físico.
4. Não foram repetidos Módulos 1–8. Reavaliações históricas foram limitadas à visibilidade causal no executor A→B.
5. A sonda A33 forçou exceção em `_make_life`; não simulou kill de processo, queda de energia ou corrupção de SQLite. Ela demonstra artefatos parciais e ausência de resultado/cleanup no caminho de exceção da função.
6. Não foram auditados Módulos 10–13, nem foram feitas correções.

## Conclusão objetiva

O executor A→B está tecnicamente integrado nos caminhos cobertos: esconde B das observações normais, processa cada vida em ordem determinística, verifica vitória pelo estado do episódio, registra vidas e metadados, renasce, seleciona Alfa, aplica mutação/herança e persiste o resumo. A posição/distância de B aparece como métrica posterior, não como orientação ou critério de seleção no caminho examinado.

O módulo permanece parcialmente conforme devido a **A33**, a falha operacional reproduzida em que exceções durante a criação deixam artefatos incompletos sem resumo e bloqueiam a reutilização imediata do diretório. A26 e A27 foram confirmados novamente como achados históricos do caminho A→B, sem duplicação. Nenhuma correção foi aplicada.

**Módulo 9 concluído documentalmente. O Módulo 10 permanece pendente e não foi iniciado.**
