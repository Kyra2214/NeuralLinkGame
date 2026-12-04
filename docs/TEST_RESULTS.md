## 2026-12-04 — auditoria e atualização do runtime do CI (CP-118)

- PR de validação: [#15](https://github.com/Kyra2214/NeuralLinkGame/pull/15), branch `fix/ci-560-collective-memory`.
- Linha de base do PR no commit `78e70175bb2bbc229d48d811ff539f172face86d`: 633 testes aprovados, 14 falhas e 14 subtests aprovados. A suíte falhou antes das etapas Android.
- O log apontou aviso de depreciação Node.js 20 em `actions/checkout@v4` e `actions/setup-python@v5`.
- Atualização para checkout v7 e setup-python v7 no commit `d844bfe11b6f8c4db4588a07b73b92636c973b62`.
- CI #591 disparado para esse commit; resultado ainda não validado neste registro.
- Auditoria e agrupamento das falhas: [AUDIT_CI_REPAIR_2026-12-04.md](audits/AUDIT_CI_REPAIR_2026-12-04.md).

**Estado:** CI ainda vermelho na linha de base; não declarar correção concluída. O APK debug não foi compilado nessa execução porque a suíte Python falhou. Nenhuma alteração em reward, fitness ou penalidades.

---

## 2026-12-03 — Remoção de interruptor de curiosidade

O usuário definiu que as capacidades cognitivas devem permanecer sempre ativas. Foram removidos `--curiosity`/`--no-curiosity`, o parâmetro interno correspondente e o metadado redundante `curiosity_enabled`. O `CuriosityArchive` continua sendo observado normalmente em todas as transições. O teste de metadados por vida voltou a validar apenas o regime de penalidade e o planejamento contextual.

Commits: `0cfa8d5021a2da2a33647333291e21021d0dae19` e `f5bb7818cbee905f95f46c588c01cddcbb0c4667`.

**Diretriz de projeto:** não criar interruptores para desligar capacidades cognitivas. Experimentos futuros devem observar o sistema com suas capacidades ativas, usando cenários, sementes e métricas para avaliar comportamento, sem desativar curiosidade, memória ou exploração.

CI de validação desta correção: pendente no momento do registro.

---

## 2026-12-03 — Controle de curiosidade no experimento A→B

**Commits:** `4dc2762664a4681d0c9342179669496c959498de`, `7deabe879919e226134ca5ca2a8be9a85efabbc7`, `dac15499b9d8354bfc54855b89a8e6c8fac6ee0f` e correção de teste `f5ab0601642aeb43fa3fffe339e07bff8064904e`.

| Execução | Resultado da suíte | APK debug |
|---|---|---|
| [47018984864](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018984864) | 510 passed, 9 subtests passed | Aprovado |
| [47019019908](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019019908) | 510 passed, 9 subtests passed | Aprovado |
| [47019100492](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019100492) | 509 passed, 1 failed, 9 subtests passed | Não iniciado |
| [47019221556](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019221556) | 510 passed, 9 subtests passed | Aprovado |

A falha 47019100492 ocorreu porque o contrato de teste ainda esperava dois campos, enquanto o registro por vida passou a incluir também `curiosity_enabled`. A expectativa foi atualizada; a execução seguinte passou. A falha intermediária permanece registrada para transparência.

O executor agora permite `--no-curiosity` para desativar o sinal de novidade sem alterar o padrão atual, que continua ligado. A configuração é gravada no resumo do experimento e nos metadados de cada vida. **Nenhum experimento A/B foi executado ainda**, portanto não há conclusão sobre a utilidade causal da curiosidade.

---

## 2026-12-03 — Matriz de penalidades e metadados individuais

**Commits:** `6bb92f52499fd1e5016f1d98805cd5c2f2a7b694` e `9dcc357da487960360cc2ce026d4f918770df311`.

| Execução | Testes Python | Subtests | APK debug | Limpeza |
|---|---:|---:|---|---|
| [47018454242](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018454242) | 509 aprovados | 9 aprovados | Compilado | 1 APK antigo removido |
| [47018466991](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018466991) | 510 aprovados | 9 aprovados | Compilado | 1 APK antigo removido |

A primeira execução validou a persistência da configuração efetiva em cada vida. A segunda incluiu o teste que verifica explicitamente os valores retornados pelos metadados individuais (`penalty_regime` e `contextual_planning_enabled`). Ambas terminaram com sucesso, sem falhas. A suíte Python foi executada pelo workflow Android APK, que também compilou e publicou o APK debug.

A matriz testa as quatro combinações entre regime legacy/contextual e planejamento contextual desligado/ligado. O registro individual evita que análises futuras confundam vidas executadas com configurações diferentes.

**Limite:** aprovação de teste automatizado não prova aprendizagem, nem que qualquer investigação declarada será sempre recompensada. A próxima validação precisa observar comportamento em experimento integrado.

---

## 2026-12-03 — Benchmark de aprendizagem #2 e auditoria de elitismo

**Execução:** [GitHub Actions #2](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47012094119)  
**Commit executado:** `13ec8d1ef93b6a65fbbe04b51d28ed7ffbed75b7`  
**Configuração:** 3 seeds (11, 23, 37), 6 gerações, 8 indivíduos, 160 passos/episódio. Artefato JSON publicado (13.261 bytes).

| Indicador | Resultado |
|---|---:|
| Progresso espacial médio inicial neural | 18,87% |
| Progresso espacial médio do controle aleatório | 1,73% |
| Taxa de conclusão neural | 0% |
| Taxa de conclusão aleatória | 0% |
| Vereditos por seed | 1 piorando, 1 inconclusiva, 1 melhorando |

Scores médios da geração 0 para a geração 5: seed 11, 57,5 → 8,0; seed 23, 13,0 → -34,5; seed 37, -2,25 → -34,0. A tendência de score piora nas três seeds, enquanto o progresso espacial não apresenta tendência consistente. O progresso espacial inicial acima do controle é um sinal descritivo, não prova de aprendizagem ou conclusão.

A auditoria do código identificou `SelectionPolicy.elite_count=0` como padrão: todos os indivíduos da geração seguinte eram mutados. Alterado para `elite_count=1`, preservando uma cópia intacta do melhor genoma segundo o ranking. Adicionado teste de regressão que verifica linhagem, marcação de elite, zero mutações e igualdade exata dos parâmetros. O ranking continua usando score como critério primário; portanto, a alteração não resolve eventual desalinhamento entre recompensa de descoberta e progresso do objetivo.

A execução #2 validou a correção da política de encerramento equivalente do controle aleatório. A pontuação bruta ainda não é comparável diretamente, pois a população neural recebe recompensas de descoberta coletiva ausentes no controle. Os canais de conhecimento herdado, reutilização de ações e mensagens permaneceram inativos nesta configuração; isso não prova defeito desses subsistemas.

**Validação pendente após esta alteração:** CI automático da branch main e nova execução do benchmark para medir o efeito do elitismo padrão. Não declarar aprendizagem até observar conclusão do objetivo e tendências consistentes em múltiplas seeds.

---

# Resultados de testes

## 2026-12-03 — CI #279: remoção dos dois skips e do warning de pytest

**Commit executado:** `a1794c774acf3fb4f5ecac74b7a77f52aa87b7d2`.  
**Execução:** [GitHub Actions #279](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47010056189)

| Indicador | Resultado |
|---|---:|
| Testes Python aprovados | **495** |
| Testes ignorados | **0** |
| Falhas | **0** |
| Avisos de pytest | **0** |
| Subtests aprovados | **9** |
| Duração da suíte | 11,70 s |
| Compilação Android debug | **BUILD SUCCESSFUL** |
| Publicação do APK debug | Aprovada |

Os dois testes antes ignorados em Linux eram condicionados a `sys.platform == "android"`. Foram reescritos com um módulo `resource` simulado para executar e verificar aplicação/restauração de `RLIMIT_AS` e rejeição de limite insuficiente em qualquer plataforma. A simulação não substitui validação do kernel em aparelho Android.

O warning do ZIP foi tratado com `assertWarnsRegex`: o teste continua exigindo o aviso esperado ao criar a entrada duplicada usada para detectar adulteração, mas o pytest não o reporta como warning não tratado. O CI #279 terminou com zero warnings de pytest.

O CI #278 falhou durante a primeira versão do novo teste porque o fixture simulado exigia argumentos sem valores padrão. A falha foi observada, corrigida no commit seguinte e a revisão corrigida passou no CI #279. A falha intermediária fica registrada para preservar o histórico.

**Nota:** podem existir avisos de depreciação emitidos pelas versões das GitHub Actions/Node.js no log do workflow. Eles são distintos dos warnings do pytest e não impediram o job de passar.

## 2026-12-03 — CI #277: identificação dos skips

**Commit executado:** `296e9c50f4df345198a536b22d1149bc9c688bb9`.  
**Execução:** [GitHub Actions #277](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47009678345)

O workflow passou a usar `pytest -q -rs` para exibir a razão dos testes ignorados. Foram identificados dois testes em `tests/test_hard_memory_limit.py`, ambos condicionados a `RLIMIT_AS` aplicado somente no Android. A suíte teve 493 aprovados, 2 ignorados e 9 subtests aprovados.

## 2026-12-03 — CI #276: captura do warning ZIP

**Commit executado:** `52215bea0e0b663675d9f96a2c39e0eac024443a`.  
**Execução:** [GitHub Actions #276](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47009667561)

O teste de backup passou a capturar e validar o `UserWarning` de nome ZIP duplicado com `assertWarnsRegex`. A suíte passou com 493 aprovados, 2 ignorados e 9 subtests. O aviso não tratado do pytest desapareceu. A razão dos dois skips foi exibida pelo CI #277.

## 2026-12-03 — CI #273: benchmark multi-seed integrado

**Commit executado:** `8af8edb80133c0ee74a5a42ea8c8c2f0256f383d`.  
**Execução:** [GitHub Actions #273](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47008699729)

| Indicador | Resultado |
|---|---:|
| Testes Python aprovados | **493** |
| Testes ignorados | 2 |
| Falhas | 0 |
| Avisos | 1 |
| Subtests aprovados | 9 |
| Duração da suíte | 10,83 s |
| Compilação Android debug | **BUILD SUCCESSFUL** |
| Publicação do APK debug | Aprovada |

O CI #273 executou o novo teste de integração do benchmark multi-seed e compilou/publicou o APK debug. O harness foi validado em configuração pequena; o benchmark experimental completo ainda não foi executado. O aviso ZIP conhecido continua associado ao teste de integridade que cria uma entrada duplicada intencionalmente.


> **Estado atual em 2026-12-03:** o resultado de código mais recente confirmado é o CI #273. Consulte [AUTOMATED_TESTS.md](AUTOMATED_TESTS.md) para entender a cobertura e os limites dos workflows.

## 2026-12-03 — CI #271: confirmação após sincronização Android

**Commit executado:** `235456ba58757dcbb72c457060084d988ac23e90` (alteração somente de comentário em `android/gradle.properties`).  
**Execução:** [GitHub Actions #271](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47007323355)

| Indicador | Resultado |
|---|---:|
| Testes Python aprovados | **491** |
| Testes ignorados | 2 |
| Falhas | 0 |
| Avisos | 1 |
| Subtests aprovados | 9 |
| Duração da suíte | 18,77 s |
| Compilação Android debug | **BUILD SUCCESSFUL** |
| Publicação do APK debug | Aprovada |

O CI #271 repetiu a suíte Python, compilou `:app:assembleDebug` e publicou `NeuralLinkGame-debug-apk`. O commit que disparou o workflow apenas esclareceu o comentário sobre `ndk.abiFilters`; não alterou o comportamento do aplicativo.

## 2026-12-03 — Histórico de CI recente

- [CI #267](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47002938176): suíte Python, build Android debug e publicação do artefato aprovados após correção da configuração Chaquopy/ABI.
- [CI #268](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47004877833): primeira regressão multi-geração aprovada.
- [CI #269](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005123583): regressão fortalecida para exigir saída neural e deslocamento físico nos descendentes da geração 1.
- [CI #270](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940): regressão estendida para execução dos descendentes da geração 2 e produção da geração 3.
- [CI #271](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47007323355): repetiu a suíte e o build debug após atualização de comentário da configuração Android.

Os resultados detalhados e as limitações estão em [AUDIT_MULTI_GENERATION_REGRESSION_2026-12-03.md](audits/AUDIT_MULTI_GENERATION_REGRESSION_2026-12-03.md).

---

## 2026-11-30 — Validação CP046 (ciclo de vida das mensagens)

**Executor:** sandbox; execução local com `pytest` real, Python 3.12. O build Android e a
execução em aparelho continuam sendo responsabilidades do CI Android; esta validação não
substitui o CI.

Comando executado:

```bash
PYTHONPATH=src pytest -q
```

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 439 |
| Falhas | 0 |
| Testes ignorados | 2 |
| Subtests aprovados | 9 |
| Avisos | 1 |
| Duração | 10,99 s |

As três falhas iniciais da CP046 foram corrigidas: a leitura contínua do chat foi
distinguida da consulta ao mapa espacial global; as transações concorrentes da memória
coletiva foram separadas do banco de herança e serializadas por instância; e a
reconfiguração do TTL passou a preservar mapas acompanhados, garantindo arquivamento antes
da expiração e rollback quando o arquivador falha. O aviso permanece sendo a entrada ZIP
duplicada `knowledge/facts.json` no teste de integridade.

Também foi executado o smoke populacional de 3 indivíduos e 100 rodadas: **1 aprovado**.
O mapa do observatório desta validação está em
`artifacts/cp046-experiment/spatial-map.html`, gerado em modo somente leitura a partir de
165 células globais e 3 indivíduos registrados.

## 2026-11-30 — Validação CP042 (tela do app: pontos 1 e 2)

**Executor:** sandbox Claude; execução local, não é CI; `pytest` real instalado (`pytest` 9.x, Python 3.12). Não é o Python 3.13 do Chaquopy nem o Termux.
**Escopo:** contrato entre o serviço e o app para `chat_decision` e `experiments.learning`; **não** é a suíte completa.

| Conjunto | Resultado |
|---|---:|
| `tests/test_android_ui_contract.py` | 18 aprovados |
| Esse arquivo mais `test_core_service`, `test_live_run`, `test_chat_decision_compat`, `test_service_life_policy`, `test_learning_analysis`, `test_project_integrity`, `test_code_docs_separation`, `test_core_boundaries` | 52 aprovados, 0 falhas |
| `scripts/check_code_docs_separation.py`, `scripts/check_core_boundaries.py` | aprovados |

O Kotlin não foi compilado nem executado; nada neste registro vale para o app em aparelho.

## 2026-11-30 — Validação CP041 (SQLite por rodada)

**Executor:** sandbox Claude; execução local, não é CI. O ambiente não tinha `pytest` nem rede, então a suíte rodou por um executor substituto mínimo (descobre `unittest.TestCase` e funções `test_*` com `tmp_path`, `monkeypatch`, `parametrize`, `raises`, `approx`), que não faz parte do projeto. Os números coincidem com os do CP040 (380 antes dos testes novos), mas **a execução com o `pytest` real ainda precisa ser repetida no Termux**.
**Escopo:** ponto 4 (conexão persistente, `synchronous=NORMAL`, uma transação por rodada, contadores).

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 394 |
| Falhas | 0 |
| Testes ignorados | 2 |
| Testes novos | 14 (`tests/test_world_knowledge_round.py`) |
| Duração | cerca de 10 s |

Verificação dos testes novos: ao forçar a gravação a confirmar na hora (desligando a transação por rodada), 7 dos 14 falham; o código foi restaurado em seguida.

### Medição no sandbox (não é aparelho Android)

Execução ao vivo pelo serviço, 30 indivíduos, 80 rodadas, disco do sandbox:

| Configuração | ms/rodada (mediana) | conexões abertas | transações/rodada |
|---|---:|---:|---:|
| anterior, sem `chat_decision` | 17,16 | 188 | 0,91 |
| novo, sem `chat_decision` | 17,14 | 1 | 0,22 |
| anterior, com `chat_decision` | 48,58 | 8096 | 1,16 |
| novo, com `chat_decision` | 18,06 | 1 | 0,30 |

Sem `chat_decision` o tempo da rodada não muda (o armazenamento era cerca de 1 ms dela). Com `chat_decision`, o ganho vem de abrir uma conexão só. O `synchronous=NORMAL` quase não pesa neste disco; o efeito dele depende do `fsync` do aparelho e precisa ser medido lá.

## 2026-11-30 — Validação CP040 (NeuralLinkGame-CP040-chat-decisao)

**Executor:** sandbox Claude; execução local, não é CI.
**Escopo:** primeira execução dos testes dos CP-038 e CP-039 (escritos sem execução), mais os testes do CP-040.

Comando executado:

```bash
PYTHONPATH=src python3 -m pytest tests -q -p no:cacheprovider
```

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 380 |
| Falhas | 0 |
| Testes ignorados | 2 |
| Subtests aprovados | 9 |
| Avisos | 1 |
| Duração | 11,92 s |

O aviso é o mesmo da validação anterior (entrada ZIP duplicada `knowledge/facts.json`).

### Achados durante a validação

- `tests/test_live_run.py::test_one_round_per_call_and_batch_of_rounds` já falhava no zip do CP-039: assumia que nenhum indivíduo termina em 7 rodadas, mas a política de vida do CP-038 encerra vidas pelo piso de pontuação. A asserção foi ajustada, não o código.
- O piso de pontuação (-30) encerra vidas pelo caminho `live_step` do serviço (`reason='score_floor'`, pontuação -36). Teste: `test_score_floor_ends_a_life_in_the_live_service_path`. Vale para o serviço em Python; não foi medido em aparelho Android.
- Testes novos: `tests/test_chat_decision_compat.py` (6).


## 2026-12-03 — Auditoria de ranking e curiosidade

**Executor:** GitHub Actions, workflow Android APK, push no commit `0b53f541`.  
**Execução:** [47016910963](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47016910963).  
**Escopo:** dois novos arquivos de teste para contratos do ranking evolutivo e funcionamento do CuriosityArchive.

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 502 |
| Subtests aprovados | 9 |
| Falhas | 0 |
| Duração da suíte Python | 10,92 s |
| APK debug | compilado e publicado |
| Limpeza de APKs antigos | 1 APK antigo removido |

Novos testes:
- `tests/test_evaluation_ranking.py`: score primário; conclusão/sobrevivência como desempate.
- `tests/test_curiosity_archive.py`: novidade inicial, redução por revisita, persistência e limite de assinaturas.

**Interpretação:** os contratos automatizados passaram. Isso não demonstra aprendizagem consistente, utilidade da curiosidade, transferência de conhecimento ou estabilidade em aparelho físico.


## 2026-12-03 — CI #299: capacidades sempre ativas

**Execução:** [47019726389](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019726389), commit `f5bb7818cbee905f95f46c588c01cddcbb0c4667`.

| Indicador | Resultado |
|---|---:|
| Testes Python | 510 aprovados |
| Subtests | 9 aprovados |
| Falhas | 0 |
| APK debug | compilado e publicado |
| APKs antigos | 1 removido; artefato atual preservado |

A execução valida a remoção do interruptor temporário de curiosidade e a correção da expectativa de metadados. A suíte não reportou warnings de pytest. Permanecem avisos de depreciação de ferramentas/actions no workflow. O build é debug e não substitui validação Kotlin/JUnit, instrumentação ou aparelho físico.

**Decisão de projeto:** todas as capacidades cognitivas permanecem ativas. Não criar comparações A/B desligando curiosidade ou qualquer outra capacidade. Avaliar por cenários, objetivos, seeds e métricas com o cérebro completo.


## 2026-12-03 — CI #301: integração dos sensores de memória

**Execução:** [47020837006](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47020837006), commit `ea2eefae97d0a534bb0fffa526da0a43c25d13d3`.

- Suíte Python: aprovada.
- Build APK debug: aprovado.
- Publicação do APK: aprovada.
- Limpeza de APKs antigos: aprovada.

O teste `tests/test_memory_sensor_integration.py` verifica que a memória semântica e habilidades validadas aparecem na observação neural e que a ação continua sendo gerada pela rede. Não prova, isoladamente, transferência entre gerações.

## 2026-12-03 — CI #302: herança de conhecimento entre gerações

**Execução:** [47021332133](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021332133), commit `7e9eb7b812f730d3f80069dadb8eeeef2822c82f).

Foi adicionado um teste de integração que usa o fluxo real de memória populacional: geração 0 registra evidência semântica e uma habilidade validada; o conhecimento é consolidado; geração 1 herda os registros; os sensores recuperam o conhecimento no contexto correspondente e o incluem na observação neural. O teste também verifica que a rede continua decidindo a ação.

**Estado no momento desta atualização:** execução enfileirada; resultado ainda não confirmado.


### Correção da primeira execução da prova de herança

O CI #302 ([47021332133](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021332133)) falhou em uma asserção do teste: o sensor expõe recompensa média normalizada (0,4 para recompensa 4,0), e não o valor bruto. O encerramento do teste também não liberava a memória ativa do filho. O teste foi corrigido para respeitar a escala real e consolidar/liberar o filho antes de fechar o gerenciador.

A correção está no commit `c32efbb38f6db63afd81b3361fc97bd252ecec7e`. CI #303 ([47021441765](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021441765)) foi enfileirado para validar a correção. Nenhum código de produção foi alterado.

 
## 2026-12-03 — CI #303: herança contextual de memória entre gerações

**Execução:** [GitHub Actions #303](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021441765)  
**Commit testado:** `c32efbb38f6db63afd81b3361fc97bd252ecec7e`

| Indicador | Resultado |
|---|---:|
| Testes Python aprovados | **513** |
| Falhas | **0** |
| Subtests aprovados | **9** |
| Duração da suíte | 10,9 s |
| Build Android debug | **BUILD SUCCESSFUL** |
| Publicação do APK | Aprovada |
| Limpeza de APKs antigos | Aprovada |

O teste de integração exercita a consolidação de conhecimento semântico e habilidade validada na geração 0, a herança pela `PopulationMemoryManager` para a geração 1, a recuperação contextual pelos sensores e a chegada dos sinais à observação neural. Também verifica que a ação continua sendo produzida pela rede, sem replay de ação imposto pela memória.

**Limite:** comprova o caminho técnico de transferência e recuperação. Não demonstra ainda melhora comportamental, maior progresso ou maior taxa de conclusão da missão.


## 2026-12-03 — Cobertura do caminho real de nascimento no executor A→B

Foi acrescentado `test_population_executor_wires_inherited_memory_into_real_child_life`. O teste cria pai e filho por meio da função de produção `_make_life()`, registra e consolida conhecimento do pai, deixa o executor carregar a herança no nascimento do filho e verifica os sinais recuperados pelos sensores reais na observação neural. Também confirma que a ação não é reproduzida como comando pela memória.

Commit: `c06104902efeff7e7c125947699b56319c6ef97d`.  
[CI #305](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021923304): em andamento; resultado ainda não confirmado.

Este teste fecha uma lacuna do teste anterior, que montava os sensores manualmente. Ainda não mede ganho comportamental.


## 2026-12-03 — CI #305: nascimento real com memória herdada

[GitHub Actions #305](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021923304), commit `c06104902efeff7e7c125947699b56319c6ef97d`, terminou com sucesso. A suíte Python, build Android debug, publicação do APK e limpeza de APKs antigos foram aprovados. O teste `test_population_executor_wires_inherited_memory_into_real_child_life` usa `_make_life()` para criar pai e filho pelo executor A→B, verifica herança e sinais de memória na observação do descendente, sem impor replay de ação.

## 2026-12-03 — Registro de memória por passo real: CI #306 pendente

Foi adicionado `test_real_episode_step_records_semantic_and_action_memory`. Ele executa `EpisodeRunner.step()` e verifica que o caminho real chama os gravadores semântico e de habilidade com observação, ação/recompensa e identidade da vida. O teste usa gravadores espiões, sem alterar a lógica de produção.

Commit: `22fff5a5acad8eeb635a9bcca9a677b208398a2f`. CI #306 foi disparado automaticamente; aguardar o resultado antes de marcar o teste como aprovado.

## 2026-12-04 — CI #591: runtime atualizado, regressões remanescentes

**Commit:** `d844bfe11b6f8c4db4588a07b73b92636c973b62`  
**Execução:** [GitHub Actions #591](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47364914639)

| Indicador | Resultado |
|---|---:|
| Testes Python aprovados | 637 |
| Falhas | 11 |
| Subtests aprovados | 14 |
| Aviso Node.js 20 em Actions | Não apareceu |
| Build Android debug | Não iniciado; suíte falhou |

A atualização de checkout v7 e setup-python v7 eliminou o alerta de runtime Node.js 20. O log ainda exibiu a dica do Git sobre o nome inicial `master`; a configuração para `init.defaultBranch=main` foi adicionada no commit `8761c17e9e58240207f37b7918b5f48bba1e0864`, aguardando CI próprio.

As 11 falhas estão detalhadas em [AUDIT_CI_REPAIR_2026-12-04.md](audits/AUDIT_CI_REPAIR_2026-12-04.md). Não houve alterações em reward, fitness ou penalidades e nenhum teste foi desativado.

**Estado:** vermelho; correção ainda em andamento. Não integrar o PR à `main`.

---


## 2026-12-04 — CP-119: correções de causa-raiz (validação pendente)

- Commit: `f3953c6071946b6824e6491c324dbb1bd7f7ac8e`.
- Corrigido o acúmulo de eventos publicados após o fechamento do passo, para que evidências relatadas sejam incluídas no conjunto recente do tick.
- Corrigida a consulta de validação independente para fontes subsequentes.
- Corrigidos contratos do envelope JSON, metadados, rascunho canônico do editor, regras de cenário, teletransportadores e orientação da patrulha.
- Atualizado o teste de recompensa para verificar a criação de claim pendente em nome do primeiro observador somente após a segunda fonte independente.
- Nenhuma alteração em reward/fitness/penalidades; nenhum teste desativado.
- CI para o commit ainda não apareceu na lista de execuções. Aguardar execução antes de afirmar que os testes passaram.

## 2026-12-04 — CI #596 e correções CP-120 (validação pendente)

- [CI #596](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47368036480), commit `42a70d8af1f778c3f7644e2d6e212fb3546d1a0c`: **639 aprovados, 8 falhas, 14 subtests aprovados**. A suíte Python falhou e o build APK não iniciou.
- As oito falhas foram agrupadas em três contratos Android desatualizados, quatro cenários de pareamento de teletransportadores e um caso de recompensa atribuída ao segundo observador antes da hora.
- CP-120 removeu a validação prematura dos teletransportadores para permitir o pareamento automático já implementado; preserva a validação final de pares e referências.
- CP-120 impede que a confirmação independente por um segundo indivíduo emita recompensa imediata para ele. A recompensa continua pendente em nome do primeiro observador, sem alterar o valor +2 ou qualquer regra de fitness/penalidade.
- Os três contratos Android agora verificam a hierarquia agrupada, a inserção de prefab por toque e a ação `open_door` conforme o código Kotlin atual.
- Alterações em `grid_phase.py`, `episode.py` e `test_android_ui_contract.py`. Nenhum teste desativado.
- **Estado:** CP-120 ainda não validado por execução de CI. Build Android e validação física não realizados.

## 2026-12-04 — CI #597 e correções CP-121 (validação pendente)

- [CI #597](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47375490440), commit `ce9db6dd9aaa9942ce4b934e01545e71b33ed807`: **645 aprovados, 2 falhas, 14 subtests aprovados**. A suíte Python falhou e as etapas Android/APK foram ignoradas.
- CP-121 atualiza o contrato da hierarquia para refletir a seleção de grupo com fallback individual e melhora o erro para mistura de teletransportadores com e sem `pair_id`.
- Correções aplicadas na branch `fix/ci-560-collective-memory`; nova execução ainda necessária. Nenhuma alteração em reward/fitness/penalidades; nenhum teste desativado.


## 2026-12-04 — CI #598 e CP-122 (validação pendente)

- [CI #598](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47376011478), commit `34aa14c0aa337cc0c20a6130f8f6a4e28257153e`: **646 aprovados, 1 falha, 14 subtests aprovados**.
- A única falha foi diferença de capitalização na mensagem de erro da validação de teletransportadores; a rejeição funcional já estava correta.
- CP-122 ajusta somente a capitalização inicial para corresponder ao contrato de teste. Build Android/APK não iniciado por interrupção na suíte Python. Aguardar nova CI.


## 2026-12-04 — CI #599 e CP-123 (validação pendente)

- [CI #599](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47376403854), commit `7458244267ad6dbb548e22b9f17cab4ff97f05f2`: suíte Python aprovada; falha em `Compilar APK debug` por imports ausentes de `kotlin.math.abs`, `cos` e `sin` em `PhaseEditorScreen.kt`.
- CP-123 adiciona os imports necessários. Nenhuma mudança em reward/fitness/penalidades ou desativação de testes.
- O log ainda apresenta alertas de depreciação Node.js 20 (`setup-java@v4`, `setup-gradle@v4`) e `punycode`; não considerar CI sem alertas. APK ainda não produzido.


## 2026-12-04 — CI #600 aprovada e atualização de Actions CP-124

- Execução [CI #600](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47377016177), commit `5955b76f276dc68c3ff987d7e15d0849960e2a44`: **647 testes aprovados, 14 subtests aprovados**, `BUILD SUCCESSFUL` e APK debug publicado (artefato ID 15860829265).
- O build passou, mas o log ainda mostrou alertas de depreciação de Node.js 20/ações antigas e avisos `punycode`/ `url.parse()`.
- CP-124 atualiza `setup-java@v4` para `@v6`, `setup-gradle@v4` para `@v6` e `upload-artifact@v4` para `@v6`, mantendo Java 17 e Gradle 8.9 naquele momento; CP-126 atualiza o Gradle para 8.14.8.
- Aguardando nova execução para validar ausência de alertas; não confundir CI #600 verde com critério final de CI sem alertas.


## CP-125 — sincronização da branch com main (2026-12-04)

- A branch `fix/ci-560-collective-memory` foi sincronizada com `main` por merge commit `118447d6f828ff0afb2e11075ffe7fccfda247ed`.
- Preservadas as alterações da correção e incorporadas as atualizações da `main` em README, documentação Android, índice, guia do usuário, ajuda contextual do editor e contratos correspondentes.
- Os conflitos semânticos nos arquivos compartilhados (`RESUME_SESSION.md`, `PhaseEditorScreen.kt` e `tests/test_android_ui_contract.py`) foram reconciliados mantendo os dois conjuntos de alterações.
- Comparação após sincronização: branch 51 commits à frente e 0 atrás; GitHub informa `mergeable=true`. A `main` não foi alterada.
- **Validação pendente:** não há execução de CI associada ao novo HEAD nesta verificação. A CI #602 validou o ancestral anterior, não este merge commit. Não considerar a sincronização validada por testes nem fazer merge à `main` até nova CI verde e sem alertas.


## CP-126 — atualização do Gradle para remover aviso de versão obsoleta (2026-12-04)

- Atualizada a versão usada pelo workflow `gradle/actions/setup-gradle@v6` de Gradle 8.9 para 8.14.8.
- Atualizado `android/gradle/wrapper/gradle-wrapper.properties` para `gradle-8.14.8-bin.zip` e fixado o SHA-256 oficial da distribuição binária (`94da89692fc3ca6d2d0ce6bb48548762ea0f1897ba444286f5c7f3759c7af651`).
- Mantidos AGP 8.7.3, Kotlin 2.0.21 e Java 17. A documentação Android confirma Gradle 8.9 como mínimo para AGP 8.7; a atualização permanece na linha Gradle 8 para evitar migração de major.
- **Validação pendente:** a atualização ainda precisa passar pela CI completa. Não afirmar que o aviso foi eliminado nem que o APK foi validado até a execução no novo HEAD terminar com sucesso.


## CP-127 — remoção da anotação do setup-gradle e uso do Wrapper (2026-12-04)

- A execução CI #606 confirmou que `gradle/actions/setup-gradle@v6` ainda emite uma anotação de versão fora de data para Gradle 8.14.8: a action compara a linha 8.x com a linha principal 9.x e não oferece opção para suprimir a anotação. A opção `add-job-summary` não controla essas anotações.
- Para evitar mascarar o aviso ou fazer migração major de AGP/Kotlin/Chaquopy sem testes, removido `gradle/actions/setup-gradle@v6` do workflow.
- A compilação passa a usar diretamente `./gradlew`, com distribuição 8.14.8 e SHA-256 fixado no Wrapper; `actions/setup-java@v6` passa a gerenciar cache Gradle (`cache: gradle`).
- A CI #606 executou 648 testes Python com sucesso, mas a compilação falhou ao resolver o marcador `org.jetbrains.kotlin.android:2.0.21` nos repositórios de plugins. O erro não identificou incompatibilidade Gradle/AGP; a resolução será reavaliada na próxima execução.
- A atualização para Gradle 9 e AGP/Kotlin compatíveis permanece fora do escopo desta correção porque exige migração de plugins e validação específica do Chaquopy.
- **Validação pendente:** a nova execução deve confirmar resolução de dependências, build APK e ausência de anotações. Não considerar o aviso eliminado antes da CI terminar.


## CP-128 — instalação verificada do Gradle sem anotação de versão (2026-12-04)

- A CI #607 falhou porque o repositório não contém o script `android/gradlew`; não se deve presumir que o Wrapper executável exista apenas porque `gradle-wrapper.properties` existe.
- Substituída a tentativa de chamar `./gradlew` por download explícito da distribuição oficial Gradle 8.14.8, validação do SHA-256 oficial e execução do binário `gradle` instalado no runner.
- `actions/setup-java@v6` mantém o cache de dependências Gradle. `gradle/actions/setup-gradle@v6` permanece removido porque sua anotação de versão fora de data é sempre emitida para versões da linha 8 quando a linha principal 9 está disponível.
- Não houve alteração de AGP, Kotlin, Chaquopy, lógica do jogo ou testes.
- **Validação pendente:** executar a CI completa no novo HEAD; confirmar 648+ testes, APK debug publicado e ausência da anotação. A falha #607 foi somente `./gradlew: No such file or directory`, após os 648 testes Python passarem.


## 2026-12-04 — CI #608 e diagnóstico CP-129

- [CI #608](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47403291266), commit `7962ff5f0535d3c5f5d41ffd348e17a1e0b95de2`: **648 testes aprovados e 14 subtests aprovados**; Gradle 8.14.8 concluiu `BUILD SUCCESSFUL`; APK debug publicado como artefato `15879375831`.
- O check do GitHub terminou `success`, com zero annotations. O log do Gradle, porém, registrou que recursos obsoletos foram usados e que o build será incompatível com Gradle 9.0.
- CP-129 habilita `--warning-mode all` no build CI para expor cada aviso e a origem (script/plugin) em vez de ocultar o diagnóstico. A mensagem agregada não basta para atribuir a causa.
- A CI #608 também imprimiu `yes: standard output: Broken pipe` ao aceitar licenças Android via pipe; isso não interrompeu a etapa nem o build. Será avaliado separadamente após identificar os avisos Gradle.
- **Não fazer merge:** ainda falta identificar e corrigir os usos obsoletos, documentar a causa concreta e executar CI completa sem avisos relevantes.
