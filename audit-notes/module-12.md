# Auditoria independente — Módulo 12: configurações, CLI e exemplos

**Status:** parcialmente conforme; cinco novos achados reproduzidos (A35–A39)
**Repositório:** `Kyra2214/NeuralLinkGame`
**Branch de auditoria:** `audit/second-independent-2026-12-06`
**Branch auditada:** `fix/audit-independent-2026-12-06`
**SHA-base auditada:** `8b27be2dad716c8d9240c71eeb4e62854f3f193d`
**HEAD remoto de entrada da auditoria:** `0fc6f790cdbcc3403a9233c75a6341df2fb251d2`

## Estado Git e divergências documentais

Antes de iniciar as frentes, foram consultados `git status --short --branch`, `git rev-parse HEAD`, `git rev-parse '@{upstream}'`, `git ls-remote origin refs/heads/main`, `git ls-remote origin refs/heads/fix/audit-independent-2026-12-06`, `git ls-remote origin refs/heads/audit/second-independent-2026-12-06`, `git show --no-patch --format='%H %P %s' HEAD` e `git diff --name-status 8b27be2..HEAD -- src tests REGRAS_DO_PROJETO.md`.

Resultados na entrada: `main` remoto em `6dca6f508348ecd5dc6e530e23a003e7b44c3250`; branch auditada remota em `8b27be2dad716c8d9240c71eeb4e62854f3f193d`; branch de auditoria local, upstream e remota em `0fc6f790cdbcc3403a9233c75a6341df2fb251d2`. A árvore estava limpa. O HEAD de auditoria é descendente direto da base auditada; não há diferenças em `src/`, `tests/` ou `REGRAS_DO_PROJETO.md` entre a base e o HEAD de entrada. As alterações existentes na branch de auditoria eram documentais.

O Módulo 11 está publicado corretamente: `0fc6f790cdbcc3403a9233c75a6341df2fb251d2` tem como pai `16b1ab86562843e34341710d251e7eb370a4c07b`, mensagem `docs(audit): conclude module 11 cli max steps`, e altera somente o relatório principal, o progresso e `audit-notes/module-11.md`. O SHA local, upstream e remoto coincidia antes deste módulo.

Foi detectada divergência textual no relatório principal: a seção de metodologia/escopo ainda descrevia achados apenas até A13 e “A14 em diante”, apesar dos relatórios posteriores registrarem A14–A34. O progresso contém blocos `Próximo módulo` que refletem os estados históricos em que foram escritos; eles são superados pelos blocos cronologicamente posteriores e não contradizem o estado Git atual. A atualização documental deste módulo corrige a faixa de achados no relatório principal, confirma a publicação do Módulo 11 e registra Módulo 13 como pendente. Os registros históricos não foram apagados nem reescritos como se fossem atuais.

## Escopo e método

Foram examinadas seis frentes: (1) configurações, defaults e compatibilidade; (2) validação de argumentos e efeitos colaterais nas CLIs; (3) exploração e penalidades controladas por APIs e flags; (4) canais de informação sobre B; (5) exemplos oficiais e sua fidelidade às regras; e (6) população, limites, seleção e checkpoint/resume. Cada frente combinou inspeção estática com testes ou sondas reais. As sondas e relatórios temporários foram mantidos em `/tmp`; nenhum arquivo do projeto foi alterado durante a auditoria.

O escopo normativo foi `REGRAS_DO_PROJETO.md`, especialmente as seções de missão sem pistas, punições contextuais, exploração como processo central e limites das recompensas. As conclusões não tratam distância de B, rota ou ausência de descoberta global como medida de exploração válida ou inválida.

## Testes e comandos executados

A bateria consolidada focalizada foi executada com:

```bash
PYTHONPATH=/tmp/module12-pytest:src PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider \
  tests/test_core_config_logging_random_memory.py \
  tests/test_contextual_planning_configuration.py \
  tests/test_checkpoint_execution_settings.py \
  tests/test_sensor_layout.py tests/test_ray_sensor_geometry.py \
  tests/test_exploration_pressure.py tests/test_penalty_regime.py \
  tests/test_contextual_planning.py tests/test_contextual_planning_episode.py \
  tests/test_individual_planning.py tests/test_repetition.py \
  tests/test_evaluation_ranking.py tests/test_stable_ranking.py \
  tests/test_execution_budget.py tests/test_execution_budget_extended.py \
  tests/test_multi_generation_progression.py \
  tests/test_coordinator_run_generations_and_failure.py \
  tests/test_example_run_a_to_b_main_loop.py \
  tests/test_example_run_a_to_b_main_setup.py \
  tests/test_example_run_a_to_b_main_reports.py \
  tests/test_evolution_benchmark_validation_and_cli.py \
  tests/test_episode_benchmark_report_and_cli.py \
  tests/test_example_render_spatial_map_main.py \
  tests/test_examples_main.py tests/test_example_run_reference_main.py \
  tests/test_example_run_single_goal_main.py \
  tests/test_example_run_a_to_b_make_life.py \
  tests/test_generation_checkpoint_duration.py tests/test_core_service.py \
  tests/test_cli_expected_errors.py tests/test_cli_main.py
```

Resultado: **549 passed, 9 subtests passed em 25,29 s**. O pytest usado estava em `/tmp`; nenhuma dependência foi instalada no projeto. Frentes independentes também executaram baterias focadas adicionais: 76 testes e 5 subtestes de configuração/sensores; 59 testes de exploração/pressão/penalidades; 128 testes e 4 subtestes de ranking, orçamento, evolução e executor A→B; mais 21 testes de persistência/serviço. Esses resultados são das baterias de cada frente e podem se sobrepor à consolidada; não devem ser somados como contagem única.

Foram executados subprocessos reais dos CLIs para `--help`, limites inválidos, valores extremos, saída em diretórios temporários, regimes de penalidade e execução mínima dos exemplos. Também foram sondados em memória ou em arquivos temporários: `allow_goal_guidance` como booleano e string; restauração de sensores por snapshot; validação de `SimulationConfig`; colisões de `--output`; configurações de ranking em checkpoint/resume; limites de população e seleção; e erro de faixa em `storage_benchmark`. As saídas não foram gravadas no repositório.

## Defaults, formatos e compatibilidade

Não foi encontrado carregador de configuração YAML. Os caminhos examinados usam configurações tipadas em Python e `PhaseDocument` serializável, cujo campo `metadata` pode carregar configurações de sensores. `PhaseDocument.from_dict()` aplica `schema_version=1` e `metadata={}` quando esses campos são omitidos; o formato mínimo legado foi aceito nessa sonda.

Os defaults de `SimulationConfig` são `seed=0`, `fixed_delta_seconds=1/60`, `max_steps_per_episode=10.000` e `max_duration_seconds=None`. A validação impede seed booleana, passos não positivos e duração inválida, mas permite `fixed_delta_seconds=True`: `isfinite(True)` e a comparação com zero passam, e um passo real avança `elapsed_seconds` em `1.0`, em vez de `1/60`. `ProjectConfig` também aceita `schema_version=True` por equivalência de `True == 1`, e não valida que `simulation` seja `SimulationConfig`; não foi localizado consumidor de produção desses valores de `ProjectConfig`, portanto seu efeito a jusante não foi demonstrado.

Os sensores padrão não contêm `GoalVectorSensor`; o `RaySensor` padrão ignora entidade do tipo textual `goal`. A fábrica padrão não permite `proximity(goal)` sem autorização. Isso torna os defaults comuns coerentes com a regra de não orientar para B, mas não cobre configurações malformadas nem a restauração de snapshot.

## A35 — metadata textual `false` habilita orientação direta a B

**Severidade:** alta. **Status:** reproduzido. **Reexame relacionado:** A02 e M3-02; rota de configuração distinta, sem substituir o achado de restauração de snapshot.

`PhaseLoader` passa `bool(phase.metadata.get("allow_goal_guidance", False))` à construção de sensores. O campo de metadata não exige booleano. Como qualquer string não vazia é verdadeira em Python, a string JSON `"false"` autoriza `GoalVectorSensor` apesar de expressar visualmente a desativação. Uma fase temporária com sensor `goal_vector` foi carregada; com B a 3 unidades e alcance 8, a observação real foi `(0.375, 0.0, 0.375)`. Outra sonda com fase JSON por `FilePhaseRepository` também carregou o sensor para `"false"` e observou `(0.6, 0.0, 0.6)` com outra escala. A forma booleana `false` foi rejeitada; `true` funciona como autorização explícita.

O caminho padrão continua sem `goal_vector`, e a CLI A→B não oferece flag para ativá-lo. A falha viola materialmente a regra de missão sem pistas quando o consumidor carrega metadata configurável. A restauração de snapshot que reativa sensor de objetivo sem política vinculada à fase permanece coberta pelo M3-02/A02 e não é duplicada aqui.

## A36 — `ranking_mode=stable` é perdido ao salvar a próxima geração

**Severidade:** média. **Status:** reproduzido. **Reexame relacionado:** A24/SCO-03 e A26.

`begin_generation()` salva `ranking_mode` em `population.metadata["evolution_settings"]`. O dicionário criado para a população seguinte em `complete_generation()` não inclui esse campo. `restore_checkpoint()` só reconstrói o avaliador quando `ranking_mode` está presente; caso ausente, o novo coordinator conserva o default `score`.

Sonda de execução: a geração 0 foi iniciada com `stable`; após completar e salvar a próxima geração, `evolution_settings` não continha `ranking_mode`. Um coordinator novo, criado com default, retomou em `score`. Na população controlada, o sobrevivente efetivo em `score` foi `g1-m12-stable-resume-individual-000`, enquanto o contrafactual `stable` reteve `g1-m12-stable-resume-individual-003`. Portanto, o estado de checkpoint/resume pode alterar silenciosamente a política de seleção e o sobrevivente quando uma execução configurada explicitamente como `stable` continua em coordinator novo. Não foi demonstrado no executor A→B, que usa sua política própria, nem afeta o default histórico `score`.

## A37 — colisão de `--output` sobrescreve banco ou log do A→B

**Severidade:** média. **Status:** reproduzido. **Reexame relacionado:** A33, cenário diferente.

A CLI A→B verifica se o arquivo `--output` existe e se o `individual-logs.jsonl` derivado do diretório de saída existe. Não verifica se `--output` coincide com um arquivo interno criado depois em `--memory-dir`, nem impede que o arquivo de saída tenha o nome reservado do log.

Foram reproduzidos dois casos em diretórios temporários limpos:

1. `--output=<memory-dir>/collective.sqlite3`: a execução usa esse caminho como banco SQLite coletivo e, no fim, escreve nele o resumo JSON. Ao abrir o arquivo final com SQLite, a sonda obteve `DatabaseError: file is not a database`.
2. `--output=<output-parent>/individual-logs.jsonl`: durante a execução, o caminho recebeu eventos JSONL; ao fim, o resumo JSON foi gravado no mesmo arquivo e substituiu os eventos. A execução terminou sem aviso nem traceback.

É diferente de A33: o relatório anterior tratava artefatos parciais após exceção na criação de vida; aqui a execução termina pelo limite normal e sobrescreve um artefato por colisão de caminhos definidos pelo operador.

## A38 — booleano aceito como intervalo temporal

**Severidade:** baixa/média. **Status:** reproduzido.

`SimulationConfig(fixed_delta_seconds=True)` não é rejeitado. `EpisodeRunner.step()` acumula um segundo simulado por chamada, embora o tipo/documentação da configuração represente um intervalo temporal numérico e o default seja `1/60`. Isso pode alterar drasticamente a duração simulada, temporização e comportamento do episódio por uma configuração de tipo incompatível. É achado independente de A34, que cobre `survival_ratio` em `SelectionPolicy`; não foi observado que o CLI principal serializa esse booleano para `SimulationConfig`.

## A39 — erro de faixa em `storage_benchmark` termina com traceback

**Severidade:** baixa. **Status:** reproduzido.

A entrada `--individuals 0` é parseada como inteiro; `run_storage_benchmark()` rejeita a faixa levantando `ValueError`, mas `main()` não a converte para erro argparse nem a captura. A CLI termina com código 1 e traceback (`ValueError: individuals deve ser inteiro positivo.`), enquanto entrada não inteira como `--rounds bad` é rejeitada pelo argparse com código 2 e mensagem curta. No caso testado, validação ocorreu antes da criação do diretório de trabalho/relatório. É defeito de consistência/ergonomia do CLI de laboratório, não evidência de execução incorreta da simulação A→B.

## Reexame de configurações, CLI e exemplos

- **Penalidades e exploração — A14–A17, DOC-04/DOC-05, EXP-03/EXP-04, A23:** o executor A→B continua usando `contextual` por padrão, com planejamento contextual ligado internamente. A mensagem do CLI ainda diz que `contextual` desliga pressão e -50, mas a matriz de runtime/testes e uma sonda real do loop mostram pressão e inatividade independentes de `penalty_regime`. A sonda controlada percorreu células individualmente novas sem nova descoberta global e recebeu `exploration.pressure=-10` nos ticks 150 e 200; isso confirma o risco A14, não cria novo ID. A mesma sequência pode receber D9 e -50 sob condições distintas, conforme A16. A penalidade canônica de -30 por terceira entrada continua suspensa; a API genérica ainda aceita um alias alternativo com delta -30, já documentado em A23. `apply_progress_feedback` não foi usado nem chamado nesta auditoria.
- **D9:** percurso scripted com saída `plan_mode=explore` recebeu `-1` após reentradas em uma janela recente. A sonda não demonstra que esse circuito produziu informação sensorial nova nem que constituía investigação legítima; fica como hipótese contextual, sem novo achado confirmado.
- **B e sensores — A02/M3-01/M3-02:** defaults e fábrica A→B removem `GoalVectorSensor`, excluem `goal` de proximidade e forçam sua exclusão dos raios. A CLI A→B rejeita `--goal-vector` como argumento desconhecido. Persistem os caminhos alternativos já reportados: snapshot pode restaurar sensores de objetivo; uma `CircularZone(GOAL)` com rótulo textual `zone` pode contornar filtro baseado no tipo textual; metadata textual truthy agora é registrada em A35. Métricas de B/distância impressas por exemplos são pós-execução e voltadas ao operador; não foi encontrada sua reinjeção em observação neural ou ranking.
- **Exemplos:** `run_reference` usa seed 0 e limite 10.000; `run_single_goal` usa seed 7 e limite 10.000, com runner genérico em regime `legacy` e planejamento contextual desligado; o A→B populacional usa seed 7, população 10, limite de 5.000 rodadas globais, regime `contextual`, planejamento contextual ligado pela fábrica e vidas limitadas a 400 passos. Um smoke do A→B com população 1/uma rodada terminou por `max_population_steps`, sem vitória. Os exemplos são experimentos distintos; a diferença entre o runner genérico e A→B reexamina EXP-04, sem novo achado por si só.
- **Bench e documentação:** `bench_episode.json` ainda registra `input_size=26` e `GoalVectorSensor`; o benchmark atual executado pela CLI reportou 23 entradas sem esse sensor. A origem temporal/paramétrica do arquivo não foi determinada. `docs/ENGINE.md` ainda menciona `--contextual-planning` no executor A→B, embora a opção não exista no parser atual; `docs/AUDITS.md` registra que as opções deixaram de ser públicas. São divergências documentais/artefato, sem prova de vazamento atual. DOC-05 já cobre o texto de regime enganoso e não é duplicado.
- **Seleção, população e limites — A24–A27, A34:** `PopulationEvaluator()` usa `score` por default; `stable` é opt-in e pode selecionar sobreviventes diferentes. A sonda com scores 100/80/60/40 e trajetórias exploratórias crescentes selecionou 000/001 em `score` e 003/002 em `stable`. A→B não usa `PopulationEvaluator`/`SelectionOperator`; sua chave de Alfa não inclui distância a B. `ExecutionBudget` é ilimitado por default e pode impor limite explícito; o executor populacional aceita população positiva sem teto próprio explícito. Sem contrato que exija teto ou evidência de dano em carga extrema, esses fatos não foram promovidos a achados. A validação incidental de `survival_ratio` para tipos incomparáveis (A34) foi reproduzida novamente, sem novo ID.
- **Criação de artefatos antes de validar:** as sondas da CLI A→B para população zero/fração, máximo global inválido, seed fracionária, regime desconhecido e experiment-id inválido produziram erro argparse amigável, sem traceback e sem criar a raiz de saída/memória. A colisão de saída (A37) ocorre porque ambos os caminhos ainda não existem durante essa validação inicial.

## Limitações

1. A suíte completa do projeto não foi executada; a bateria consolidada cobre regressões focadas selecionadas.
2. O checkout de entrada era o HEAD de documentação `0fc6f79`, não o SHA literal da base `8b27be2`; ancestralidade e ausência de diferenças em código, testes e regras foram verificadas.
3. A autorização de B foi reproduzida com fases e sensores temporários; não foi executada campanha evolutiva longa para demonstrar que um agente seguiu o vetor.
4. A restauração de snapshot foi sondada com sensores construídos para demonstrar a política ausente; não foi demonstrado que o fluxo padrão A→B importe snapshots externos.
5. A perda de ranking mode foi testada com uma população determinística e coordinator/checkpoint reais, mas não em campanha de aprendizagem longa.
6. A colisão de caminhos foi reproduzida em diretórios vazios temporários. O impacto observado é a substituição do artefato no caminho explicitamente fornecido pelo operador.
7. A hipótese de falso positivo D9 não prova que a revisita tenha produzido conhecimento novo; foi mantida fora dos achados confirmados.
8. Não foram feitos build Android, teste de carga extrema, campanha multi-seed longa ou medição de aprendizagem/sucesso de missão.

## Conclusão objetiva

O Módulo 12 está **parcialmente conforme**. Os defaults e o caminho normal da CLI A→B não orientam os indivíduos para B, e as entradas inválidas da CLI principal são rejeitadas antes da criação de artefatos. Entretanto, foram reproduzidos cinco problemas novos: A35 (alta), autorização de `goal_vector` por metadata textual `"false"`; A36 (média), perda de `ranking_mode=stable` no checkpoint da próxima geração; A37 (média), colisão de `--output` que sobrescreve banco/log; A38 (baixa/média), booleano aceito como passo temporal; A39 (baixa), traceback para faixa inválida no benchmark de armazenamento. A14–A17, A23–A27, A33, A34, DOC-04/DOC-05 e M3-01/M3-02 foram reexaminados nos limites descritos, sem duplicação dos identificadores.

Nenhum arquivo de produção, teste oficial, regra ou configuração foi alterado. O Módulo 13 permanece pendente e não foi iniciado nesta etapa.
