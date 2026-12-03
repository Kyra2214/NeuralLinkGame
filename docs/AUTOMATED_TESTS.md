# Testes automatizados do NeuralLinkGame

**Atualizado:** 2026-12-03  
**Branch de referência:** `main`  
**Fontes de execução:** GitHub Actions, workflows `.github/workflows/android-apk.yml` e `.github/workflows/learning-benchmark.yml`

Este documento explica o que a suíte verifica, o que foi efetivamente aprovado e o que continua fora do alcance dos testes. Ele é o índice de leitura dos testes; os detalhes históricos de cada execução permanecem em [TEST_RESULTS.md](TEST_RESULTS.md) e nas auditorias específicas.

## 1. Resultado mais recente confirmado

- **CI 47019221556: aprovado**, commit `f5ab0601642aeb43fa3fffe339e07bff8064904e`.
- Suíte Python: **510 aprovados, 0 falhas e 9 subtests aprovados** em 10,94 s.
- Android: APK debug compilado com `BUILD SUCCESSFUL`.
- Artefato atual publicado; 1 APK antigo removido.
- [Abrir execução mais recente](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019221556).

A execução imediatamente anterior, [47019019908](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019019908), também passou: 510 testes e 9 subtests. A tentativa [47019100492](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019100492) revelou uma expectativa desatualizada no teste dos metadados após a inclusão de `curiosity_enabled`; a asserção foi corrigida e o commit seguinte passou. O histórico da falha foi preservado.

## 2. O que o workflow executa

O workflow possui um job, **Testes e APK debug**, com estas etapas:

1. Checkout do repositório.
2. Configuração do Python 3.13.
3. Instalação do `pytest`.
4. Execução da suíte completa: `PYTHONPATH=src python -m pytest -q -rs`.
5. Configuração do Java 17.
6. Instalação do Android SDK 35 e Build Tools 35.0.0.
7. Configuração do Gradle 8.9.
8. Compilação de `:app:assembleDebug`.
9. Publicação do APK debug como artefato.

O workflow é acionado manualmente e por alterações em `android/**`, `src/**`, `tests/**`, `pyproject.toml` ou no próprio workflow, em `main` e em pull requests.

**O que ele não executa:** testes JUnit/Kotlin, instalação em aparelho, testes instrumentados Android, testes de interface, benchmark físico, simulação visual prolongada, teste de consumo/temperatura ou validação de release assinada.

## 3. Mapa de cobertura da suíte Python

Os arquivos em `tests/` são executados pela mesma chamada do pytest. Os grupos abaixo descrevem a intenção da cobertura por área. Um arquivo com testes não significa que toda a funcionalidade relacionada esteja comprovada em condições reais.

| Área | O que os testes verificam | Exemplos de arquivos |
|---|---|---|
| Núcleo e contratos | Fronteiras entre núcleo e UI, serviço, compatibilidade de payloads, ciclo de mensagens e validação de documentos | `test_core_boundaries.py`, `test_core_service.py`, `test_android_ui_contract.py`, `test_chat_decision_compat.py`, `test_message_lifecycle.py`, `test_code_docs_separation.py` |
| Mundo, fases e objetivos | Criação/validação de fases, grade, catálogo, entidades, regras e ciclo de objetivos | `test_grid_phase.py`, `test_phase_layer_validation.py`, `test_reference_phase_validation.py`, `test_element_catalog_api.py`, `test_shared_objective_system.py`, `test_scenario_interaction_actions.py` |
| Física e movimento | Movimento por tick, colisões, broadphase, geometria de sensores e repetição | `test_tick_movement.py`, `test_physics_broadphase.py`, `test_ray_sensor_geometry.py`, `test_repetition.py` |
| Percepção e rede neural | Máscaras de observação, cálculos de referência, topologias e entradas/saídas neurais | `test_observation_mask.py`, `test_observation_mask_protocol.py`, `test_neural_reference_calculations.py`, `test_evolvable_topology.py`, `test_heterogeneous_topologies.py` |
| Aprendizado e análise | Indicadores por vida/geração, tendência, progresso, feedback e memória de experiência | `test_learning_analysis.py`, `test_progress_feedback.py`, `test_learning_memory.py`, `test_experience_deposit.py` |
| População e evolução | Criação, isolamento, execução cooperativa, papéis, seleção, reprodução e progressão entre gerações | `test_cooperative_population_runner.py`, `test_individual_lifecycle.py`, `test_role_specialization.py`, `test_multi_generation_progression.py`, `test_single_goal_experiment.py` |
| Memória individual/coletiva | Retenção, integridade, consulta contextual, limites de compartilhamento, conhecimento e persistência | `test_collective_memory_integrity.py`, `test_memory_retention.py`, `test_population_memory.py`, `test_world_knowledge_memory.py`, `test_world_knowledge_round.py` |
| Execução, orçamento e recuperação | Limites de execução, checkpoints, retomada, ciclo de vida de LiveRun e políticas de vida | `test_execution_budget.py`, `test_execution_budget_extended.py`, `test_run_recovery.py`, `test_checkpoint_execution_settings.py`, `test_live_run.py`, `test_service_life_policy.py` |
| Integridade e distribuição | Backup, restauração, bundles, migrações, integridade binária e SBOM | `test_project_integrity.py`, `test_project_restore_flow.py`, `test_portable_bundle.py`, `test_document_migrations.py`, `test_binary_integrity.py`, `test_sbom_manifest.py` |
| Laboratório e pesquisa | Benchmarks de episódio, protocolos, comparação de variantes e observabilidade | `test_episode_benchmark.py`, `test_research_protocol.py`, `test_research_memory_variant.py`, `test_skill_transfer_matrix.py`, `test_spatial_map_observatory.py` |

A lista é representativa, não substitui a descoberta automática do pytest. Para saber o número exato de testes executados em uma revisão, usar o log daquela execução do CI, não contar funções ou arquivos manualmente.

## 4. Regressão multi-geração: cobertura recém-adicionada

Arquivo: [`tests/test_multi_generation_progression.py`](../tests/test_multi_generation_progression.py).

O teste executa o caminho de produção do `EvolutionCoordinator.run_generation` em sequência:

- executa a geração 0 e obtém descendentes da geração 1;
- executa os indivíduos da geração 1 e produz a geração 2;
- executa os indivíduos da geração 2 e produz a geração 3;
- verifica tamanho populacional, número da geração e parentesco;
- verifica que todos os indivíduos da amostra determinística das gerações 1 e 2 chegaram ao limite de passos;
- verifica saída neural não nula e deslocamento físico não nulo nos descendentes executados.

O teste não injeta direção, ação ou trajetória, e não fornece uma estratégia para alcançar o objetivo. Ele prova que os descendentes passam pelo ciclo de execução e produzem movimento nesta amostra e configuração determinísticas.

**Não prova aprendizagem do objetivo A→B.** Não mede melhora de pontuação, taxa de sucesso, redução da distância ao objetivo, retenção ou generalização. O horizonte de três passos é um teste de regressão de execução, não um experimento suficiente para concluir aprendizagem.

Resultados:
- [CI #268](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47004877833): primeira cobertura multi-geração.
- [CI #269](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005123583): exigência de ação neural e deslocamento físico nos descendentes da geração 1.
- [CI #270](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940): cobertura estendida à execução da geração 2 e produção da geração 3.
- [CI #271](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47007323355): repetiu a suíte Python e a compilação debug após ajuste de comentário da configuração ABI; aprovado.

## 5. Interpretação dos estados

- **Aprovado:** o teste foi executado e passou na revisão/execução citada.
- **Ignorado (skipped):** o pytest reconheceu o teste, mas não o executou conforme sua condição; não conta como aprovação.
- **Avisos de pytest:** o aviso de entrada ZIP duplicada foi eliminado do resumo sem ocultar o comportamento: o teste agora usa `assertWarnsRegex` para exigir que o aviso intencional ocorra durante a criação do arquivo adulterado. No CI #279, pytest terminou com **0 warnings**.
- **Ignorados (skipped):** os dois testes de `RLIMIT_AS` estavam condicionados a Android. Foram substituídos por testes multiplataforma que simulam o módulo `resource` e a plataforma Android, verificando aplicação/restauração e rejeição de limite abaixo da memória virtual. Isso testa a lógica de integração sem alterar os limites reais do runner.
- **Avisos de plataforma CI:** ainda podem aparecer mensagens de depreciação das próprias GitHub Actions/Node.js; são avisos de manutenção do workflow, não warnings emitidos pelo pytest.
- **Build debug aprovado:** o Gradle compilou o APK debug. Isso não equivale a teste funcional em Android.
- **Pendente:** não há evidência de execução correspondente ou o teste depende de aparelho/ambiente não usado pelo CI.

## 6. Cobertura do limite rígido de memória

Arquivo: [`tests/test_hard_memory_limit.py`](../tests/test_hard_memory_limit.py).

Os antigos dois testes exclusivos de Android agora executam em qualquer runner, usando um módulo `resource` falso isolado por teste. Eles verificam aplicação do `RLIMIT_AS`, restauração do par de limites anterior ao sair do context manager e rejeição de limite menor que a memória virtual atual.

**Limite da evidência:** os testes simulam a API do sistema operacional. Não comprovam que o kernel Android do aparelho aceita o limite, nem substituem teste físico/Termux. A execução real no Android continua pendente.

## 7. Lacunas atuais

1. **Aprendizagem mensurável:** experimento multi-seed, com horizonte adequado, comparando score, taxa de sucesso e distância ao objetivo entre gerações, sem ensinar trajetórias.
2. **Baseline de controle:** comparação com comportamento aleatório ou controle equivalente, para separar movimento casual de aprendizagem.
3. **Generalização:** fases não vistas, transferência e retenção ao longo de gerações.
4. **Android/Kotlin:** executar JUnit e testes instrumentados; o workflow atual apenas compila o APK.
5. **Dispositivo real:** validar editor, execução em segundo plano, recuperação, permissões, Doze, memória e estabilidade.
6. **Desempenho físico:** preencher o protocolo de benchmark em aparelhos de classes diferentes.
7. **Release:** não faz parte da validação atual; o projeto permanece protótipo em desenvolvimento e não há release publicada.

## 8. Como reproduzir localmente

Na raiz do repositório:

```bash
PYTHONPATH=src python -m pytest -q
```

Para executar somente a regressão multi-geração:

```bash
PYTHONPATH=src python -m pytest tests/test_multi_generation_progression.py -q
```

O resultado local só deve ser registrado com ambiente, versão do Python/pytest, commit, comando e saída real. Não copiar números de CI para uma execução local.

## 9. Documentos relacionados

- [Histórico de resultados](TEST_RESULTS.md)
- [Auditoria da regressão multi-geração](audits/AUDIT_MULTI_GENERATION_REGRESSION_2026-12-03.md)
- [Auditoria de elitismo e benchmark](audits/AUDIT_EVOLUTION_ELITISM_BENCHMARK_2026-12-03.md)
- [Auditoria dos skips e warning](audits/AUDIT_TEST_SKIPS_WARNING_2026-12-03.md)
- [Auditoria da sincronização documental](audits/AUDIT_DOCUMENTATION_SYNC_2026-12-03.md)
- [Protocolo de benchmark Android](ANDROID_BENCHMARK_PROTOCOL.md)
- [Retomada da sessão](../RESUME_SESSION.md)
- [Workflow de CI](../.github/workflows/android-apk.yml)


## 10. Benchmark multi-seed de aprendizagem

Foi adicionado `src/neural_link_game/lab/evolution_benchmark.py`, com teste em `tests/test_evolution_benchmark.py`. O harness executa populações neurais por várias gerações em seeds independentes e compara episódios de controle usando `RandomController`, com o mesmo mapa e horizonte. O controle não recebe posição do objetivo nem trajetória. O relatório registra taxa de sucesso, score e progresso espacial para o controle, além das métricas por geração e tendências já fornecidas pelo analisador.

O teste automatizado usa uma configuração pequena para validar integração e formato do relatório. **Ele não é o benchmark de referência e não comprova aprendizagem.** O experimento completo ainda precisa ser executado e analisado. Instruções, parâmetros e limitações: [LEARNING_BENCHMARK.md](LEARNING_BENCHMARK.md).


O benchmark completo também pode ser disparado manualmente pelo workflow `.github/workflows/learning-benchmark.yml`: abra GitHub Actions, escolha **Benchmark de aprendizagem**, clique em **Run workflow**, informe seeds/gerações/tamanho/horizonte e baixe o artefato `NeuralLinkGame-learning-benchmark`. Esse workflow separado não roda em cada commit e não altera o CI de regressão normal.


## 11. Regressão de preservação elitista

`tests/test_multi_generation_progression.py` agora verifica também o padrão real de `SelectionPolicy`: um genoma elitista por geração. O teste executa uma geração completa e exige que o primeiro descendente seja marcado `elite=true`, tenha zero parâmetros mutados e preserve exatamente os parâmetros do melhor progenitor do ranking. Isso protege a cópia do genoma, mas não garante que o score seja um substituto adequado para progresso ou conclusão do objetivo.


## 12. Auditoria de avaliação e curiosidade (2026-12-03)

Novos testes adicionados:

- `tests/test_evaluation_ranking.py`: garante que score é o primeiro critério do ranking e que conclusão/sobrevivência só desempata quando o score é igual.
- `tests/test_curiosity_archive.py`: verifica novidade de estado/transição, redução do sinal em revisitas, persistência e limite de assinaturas do arquivo.

**Validação:** CI [47016910963](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47016910963) aprovado: 502 testes e 9 subtests aprovados, sem falhas. O mesmo workflow compilou/publicou o APK debug e removeu um APK antigo.

**Limite:** estes testes validam contratos do ranking e o funcionamento isolado do arquivo de curiosidade. Não demonstram que a curiosidade melhora a seleção de pais ou produz retenção/transferência de conhecimento. Esses experimentos continuam pendentes.


## 13. Matriz de penalidades e metadados por vida (2026-12-03)

Arquivos: `tests/test_contextual_planning_configuration.py` e `src/neural_link_game/examples/run_a_to_b_population.py`.

A matriz cobre as quatro combinações independentes de `penalty_regime` (`legacy`/`contextual`) e `contextual_planning` (desligado/ligado), verificando os eventos negativos esperados em cada combinação. Também confirma que o planejamento contextual permanece ativo quando o regime de penalidade é contextual.

O executor A→B agora registra os valores efetivos nos metadados do episódio e em cada registro individual de vida encerrada (`completed_lives` e evento JSON `life_ended`). Assim, o histórico de uma vida preserva o regime de penalidade e o estado do planejamento, sem depender apenas do resumo global.

Validação:
- [CI 47018454242](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018454242): **509 passed, 9 subtests passed**; APK debug compilado; 1 APK antigo removido.
- [CI 47018466991](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018466991): **510 passed, 9 subtests passed**; APK debug compilado; 1 APK antigo removido.

Limite: a matriz valida o contrato do executor e as regras de pontuação em episódios controlados. Não comprova que toda forma de investigação intencional seja sempre produtiva, nem substitui experimento comportamental multi-seed.


## 14. Controle experimental de curiosidade (2026-12-03)

O executor A→B agora aceita `--curiosity` e `--no-curiosity` (`--curiosity` é o padrão). A opção desliga somente o cálculo/acúmulo do sinal de novidade usado como critério auxiliar na seleção e no arquivo comportamental; não altera sensores, ações, mutações, memória ou regras de penalidade. O modo efetivo é registrado no resumo do experimento e nos metadados de cada vida.

Validação do código:
- [CI 47018984864](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018984864): 510 testes + 9 subtests aprovados; APK debug compilado.
- [CI 47019019908](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019019908): 510 testes + 9 subtests aprovados; APK debug compilado.
- [CI 47019221556](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019221556): 510 testes + 9 subtests aprovados; APK debug compilado; 1 APK antigo removido.

**Ainda não foi executado o experimento A/B.** A existência do controle não prova que a curiosidade melhora seleção, retenção ou desempenho. Para uma comparação válida, manter seed, tamanho da população, horizonte, arquitetura de memória e penalidades idênticos; usar diretórios de saída e memória separados. O benchmark remoto separado não foi iniciado.
