## Atualização de retomada — CI e memória coletiva (2026-12-04)

- Branch de correção ativa: `fix/ci-560-collective-memory`; PR de validação #15 aberto contra `main`.
- Fluxo acordado: corrigir e documentar na branch de correção; executar a suíte e o build; integrar à `main` somente após CI verde e revisão.
- Não trabalhar diretamente na `main` durante a correção.
- Auditoria de CI: `docs/audits/AUDIT_CI_REPAIR_2026-12-04.md`.
- Linha de base do PR antes desta atualização: CI #584 com 17 falhas; CI do PR #15 no commit `78e70175bb2bbc229d48d811ff539f172face86d` com 14 falhas.
- Infra CI: `.github/workflows/android-apk.yml` atualizou checkout v4→v7 e setup-python v5→v7; commit `d844bfe11b6f8c4db4588a07b73b92636c973b62`. CI #591 está sendo executado; não considerar o alerta resolvido antes de ler o log.
- Pendência: corrigir as falhas remanescentes por causa-raiz, sem alterar reward/fitness/penalidades nem desativar capacidades cognitivas.

---

# NeuralLinkGame: retomada de sessão

**Atualizado:** 2026-12-04  
**Branch autorizada para esta correção:** `fix/ci-560-collective-memory`  
**Estado:** protótipo em desenvolvimento. Não há release publicada.

## Regra de trabalho atual

- O objetivo é desenvolver um cérebro/motor agnóstico e reutilizável. A missão define o destino, mas a capacidade central é o que o agente aprende para descobrir como chegar lá: curiosidade, descoberta, conhecimento, memória, retenção, adaptação e transferência. Não injetar trajetórias, direções ou estratégias prontas.
- O protótipo 10×10/A→B é um laboratório de comportamento, não o produto final. Pokémon FireRed é um benchmark futuro desejado, não uma capacidade já implementada.
- Implementação diretamente no GitHub, sem depender de ZIP.
- **Testes durante o desenvolvimento são permitidos e desejados.** O GitHub Actions é o laboratório de regressão; adicionar cobertura comportamental quando houver uma lacuna real.
- Distinguir implementação, teste automatizado, build debug e validação física. Não declarar aprendizagem sem métricas de aprendizagem.
- Não preparar release, assinatura ou publicação como prioridade. APK debug é apenas artefato de desenvolvimento.
- Manter código e documentação separados conforme o verificador do projeto; configurações/relatos de experimentos pertencem à documentação, enquanto os testes automatizados do comportamento do produto permanecem em `tests/`.

## Estado atual confirmado

### CI e build

- **CI #279 aprovado**, commit `a1794c774acf3fb4f5ecac74b7a77f52aa87b7d2`: **495 testes Python aprovados, zero ignorados, zero warnings de pytest e 9 subtests aprovados**; APK debug compilado e publicado. [Execução #279](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47010056189).
- O warning ZIP foi capturado e validado explicitamente com `assertWarnsRegex`; os dois testes condicionados a Android foram convertidos em testes multiplataforma com API `resource` simulada. A simulação não substitui validação do kernel em aparelho.
- CI #278 registrou uma falha transitória no primeiro fixture dos testes de memória; a correção dos valores padrão foi validada pelo CI #279.
- CI #267 corrigiu a configuração ABI/Chaquopy e também compilou o APK debug. [Execução #267](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47002938176).
- CI #268 e #269 foram etapas intermediárias da regressão multi-geração. [#268](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47004877833) · [#269](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005123583).
- O workflow executa `pytest -q -rs` e compila APK debug. Não executa JUnit/Kotlin, instrumentação Android, instalação em aparelho, benchmark físico ou release.
- Os commits documentais posteriores ao código testado não acionam CI porque o filtro do workflow não inclui mudanças somente em documentação. Não atribuir a eles uma nova execução.

### Regressão multi-geração

Arquivo: `tests/test_multi_generation_progression.py`.

- Executa a geração 0, depois os descendentes da geração 1 e depois os descendentes da geração 2.
- Verifica produção das gerações 1, 2 e 3, tamanho populacional, parentesco e encerramento dos ciclos.
- Exige saída neural não nula e deslocamento físico não nulo em todos os indivíduos amostrados das gerações 1 e 2.
- Não injeta ações nem estratégias.
- **Limite:** comprova execução e movimento na amostra determinística, não aprendizagem de A→B, melhora de score, taxa de sucesso ou generalização.

Auditoria: [AUDIT_MULTI_GENERATION_REGRESSION_2026-12-03.md](docs/audits/AUDIT_MULTI_GENERATION_REGRESSION_2026-12-03.md).

## Documentação de referência

- [Guia de testes automatizados](docs/AUTOMATED_TESTS.md): o que a suíte verifica, o que o CI executa e lacunas.
- [Auditoria dos skips e warning](docs/audits/AUDIT_TEST_SKIPS_WARNING_2026-12-03.md): causa, correção, evidência e limites.
- [Resultados de testes](docs/TEST_RESULTS.md): números e histórico de execuções.
- [Roadmap](docs/ROADMAP.md): planejamento e estado por checkpoint.
- [Auditoria de sincronização documental](docs/audits/AUDIT_DOCUMENTATION_SYNC_2026-12-03.md): divergências e correções desta rodada.
- [Visão do projeto](docs/PROJECT_VISION.md) e [arquitetura](docs/ARCHITECTURE.md).
- [ADR-015: missão como objetivo, aprendizagem como capacidade central](docs/decisions/ADR-015-mission-vs-learning.md).
- [Protocolo de benchmark Android](docs/ANDROID_BENCHMARK_PROTOCOL.md): protocolo pronto, medições físicas pendentes.

## Ideias futuras registradas

- `docs/FUTURAS_IDEIAS.md` reúne propostas para perfis especializados de agentes e uma possível camada integradora de competências cognitivas.
- **Não implementar agora.** A prioridade é testar e auditar o cérebro atual, estabelecer uma linha de base de comportamento e desempenho e só então avaliar se essas ideias resolvem lacunas reais.
- A documentação também registra a preocupação com custo computacional e critérios para evitar duplicação de sistemas ou regressões de desempenho.

## Pendências técnicas prioritárias

1. Auditar reward/fitness: score é atualmente o critério primário, mas curiosidade, descoberta e conhecimento precisam ser avaliados como capacidades, não reduzidos à chegada ao destino.
2. Verificar se CuriosityArchive, memória episódica e conhecimento coletivo realmente entram no ciclo percepção → decisão → ação → consequência → atualização e se o conhecimento é retido e reutilizado.
3. Criar benchmarks separados para retenção, generalização e transferência, sem ensinar estratégia nem injetar trajetórias.
4. Corrigir a lógica real se a auditoria revelar falha de reward, seleção, herança, mutação, observação ou ação.
4. Validar em Android físico o editor, serviço foreground, recuperação, permissões, memória e estabilidade.
5. Executar testes JUnit/Kotlin e instrumentados; o workflow atual apenas compila o app.
6. Realizar benchmark em aparelhos reais antes de otimizar/portar hotspots.

## Estado Android

- CI #267–#279 compilou APK debug com sucesso nas execuções aprovadas; o CI #278 foi uma falha intermediária de teste, corrigida no #279.
- CP-074/075/076 têm integração implementada, mas o comportamento real de importação/exportação, execução em segundo plano, retomada, orçamento e adaptação térmica ainda precisa de validação física.
- CP-077 tem protocolo documental; não há medições reais.
- CP-078 trata de infraestrutura futura de release/SBOM. Não é prioridade e não existe release assinada/publicada.

## Histórico

Os detalhes históricos das fases e falhas anteriores foram preservados em:
- [AUDIT_CI_REPAIR_202_203_2026-12-02.md](docs/audits/AUDIT_CI_REPAIR_202_203_2026-12-02.md)
- [AUDIT_CP060_CP071_2026-12-02.md](docs/audits/AUDIT_CP060_CP071_2026-12-02.md)
- [AUDIT_CP075_ANDROID_FOREGROUND_RECOVERY_2026-12-02.md](docs/audits/AUDIT_CP075_ANDROID_FOREGROUND_RECOVERY_2026-12-02.md)
- [AUDIT_CP076_MOBILE_RESOURCE_PROFILES_2026-12-02.md](docs/audits/AUDIT_CP076_MOBILE_RESOURCE_PROFILES_2026-12-02.md)
- [AUDIT_CP077_ANDROID_BENCHMARK_PROTOCOL_2026-12-02.md](docs/audits/AUDIT_CP077_ANDROID_BENCHMARK_PROTOCOL_2026-12-02.md)
- [AUDIT_CP078_ANDROID_RELEASE_SBOM_2026-12-02.md](docs/audits/AUDIT_CP078_ANDROID_RELEASE_SBOM_2026-12-02.md)

> Notas antigas que diziam que os testes seriam adiados até o final do roadmap estão superadas. A regra vigente é testar durante o desenvolvimento, sem confundir testes automatizados com validação em aparelho.


## Atualização de trabalho: benchmark de aprendizagem

- Adicionado `src/neural_link_game/lab/evolution_benchmark.py`: harness multi-seed que executa o ciclo real de evolução e um controle aleatório reproduzível no mesmo mapa/horizonte.
- Adicionado `tests/test_evolution_benchmark.py`: cobre integração multi-seed, existência das métricas e rejeição de seeds duplicadas.
- Adicionado `docs/LEARNING_BENCHMARK.md`: comando de execução, desenho do controle, métricas e limites de interpretação.
- **Benchmark completo de referência executado** em 3 seeds, 6 gerações, 8 indivíduos e 160 passos. O harness passou e o artefato foi analisado; os resultados não demonstram aprendizagem consistente. Ver resultados e limites em `docs/LEARNING_BENCHMARK.md`.


## Benchmark multi-seed: estado atual

- Harness: `src/neural_link_game/lab/evolution_benchmark.py`.
- Testes: `tests/test_evolution_benchmark.py`, aprovados no CI #273.
- Execução manual remota: workflow `.github/workflows/learning-benchmark.yml`, com artefato JSON.
- Guia: `docs/LEARNING_BENCHMARK.md`.
- **Elitismo validado no CI:** `elite_count=1` por padrão, com teste que exige cópia exata do melhor genoma sem mutação. A suíte Python, build APK debug, publicação do artefato e limpeza de APKs antigos passaram na [execução GitHub Actions 47012633445](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47012633445). A eficácia do elitismo ainda precisa ser medida por novo benchmark.
- **Auditoria conceitual registrada:** ADR-015 separa missão, processo de aprendizagem e resultado. A missão é a ordem; conhecimento e descoberta são a capacidade central. Score continua primário no ranking atual e precisa ser auditado, não presumido como métrica suficiente de inteligência.


## Estado de CI e auditoria atualizado em 2026-12-03

- A alteração de elitismo e o novo teste de preservação do melhor genoma foram incluídos no commit `5689272`; a suíte Python passou.
- A execução [47012633445](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47012633445) terminou com sucesso: testes Python, build APK debug, publicação e remoção dos artefatos APK antigos.
- O build é debug; isso não substitui testes instrumentados ou validação em aparelho físico.
- A inspeção de `evolution/evaluation.py` confirmou que o ranking usa `score` como primeiro critério; conclusão, sobrevivência, mortes, caminhos errados, passos e novidade genética entram depois. O sinal de curiosidade do `CuriosityArchive` mede novidade de estados/transições, mas a auditoria ainda precisa rastrear sua integração efetiva no fitness e no ciclo de decisão.
- Não alterar o fitness para privilegiar chegada nem novidade bruta sem hipótese e teste controlado. Avaliar utilidade do conhecimento, retenção e reutilização em tarefas novas.


## Auditoria de avaliação, penalidades e curiosidade (2026-12-03)

- Auditoria estática registrada em `docs/audits/AUDIT_EVALUATION_PENALTIES_CURIOSITY_2026-12-03.md`.
- `PopulationEvaluator` ordena por score primeiro; conclusão, sobrevivência, mortes, caminhos errados, passos e novidade genética vêm depois. O elitismo preserva o melhor do ranking atual, não necessariamente o melhor aprendiz.
- `CuriosityArchive` é integrado ao executor específico A→B: novidade de estados/transições não entra no `ScoreTracker`; desempata candidatos depois do score e influencia o `BehaviorArchive` com fração menor que um ponto. Não é uma competência de curiosidade integrada genericamente ao `EvolutionCoordinator`.
- O executor A→B usa `legacy` como padrão quando o regime não é informado. O regime contextual desliga as penalidades legacy, enquanto o planejamento contextual é uma opção independente e vem desativada por padrão. A configuração efetiva de cada experimento precisa ser confirmada por seus metadados/argumentos.
- **Nenhuma alteração de código ou comportamento foi feita nesta auditoria.** Próximo passo: testes controlados de ranking, matriz de penalidades, intenção versus repetição improdutiva, sinal de curiosidade e efeito sobre seleção de pais; depois medir retenção e reutilização.


### Testes de avaliação e curiosidade — CI 2026-12-03

- Adicionados `tests/test_evaluation_ranking.py` e `tests/test_curiosity_archive.py`.
- [CI 47016910963](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47016910963) aprovado: 502 testes e 9 subtests aprovados, zero falhas; APK debug compilado/publicado; um APK antigo removido.
- O teste de ranking confirma score primário e conclusão/sobrevivência como desempate. Os testes de curiosidade cobrem novidade, revisitas, persistência e limite do arquivo.
- A auditoria está em `docs/audits/AUDIT_EVALUATION_PENALTIES_CURIOSITY_2026-12-03.md`; cobertura em `docs/AUTOMATED_TESTS.md`; resultado em `docs/TEST_RESULTS.md`.
- Próximo foco: matriz de penalidades e validação da intenção declarada com planejamento contextual ligado. Depois, experimento controlado para saber se curiosidade altera a escolha de pais e melhora retenção/reutilização. Nenhuma alteração de fitness ou penalidades foi feita.


## Auditoria adicional de penalidades e planejamento (2026-12-03)

- Confirmado em `src/neural_link_game/examples/run_a_to_b_population.py`: `penalty_regime` tem padrão `legacy`; `contextual_planning` tem padrão `false`.
- Os controles são independentes. Ligar `--contextual-planning` sem escolher `--penalty-regime contextual` pode manter ativas as penalidades legacy (-30 terceira entrada, -50 inatividade e pressão de exploração) junto com D8/D9.
- `EpisodeRunner.step()` aplica as penalidades legacy com base nas condições físicas/descobertas, sem consultar se existe uma missão/intenção declarada. D8/D9 é executado separadamente quando o planejamento contextual está ligado.
- Ambos os valores são registrados nos metadados/resumo do experimento; conferir os argumentos gravados antes de interpretar uma execução.
- Auditoria detalhada: `docs/audits/AUDIT_EVALUATION_PENALTIES_CURIOSITY_2026-12-03.md`, seção 8. Commit: `8ea1d2f3d4bf426452994ba545a25a6bebbf0f98`.
- Próximo passo: adicionar testes de matriz para as quatro combinações (legacy/contextual × planejamento desligado/ligado) e teste de persistência dos parâmetros efetivos. Não alterar fitness ou penalidades de produção até esses testes e a análise das execuções existentes.


## Fechamento da auditoria de penalidades — 2026-12-03

- Matriz de quatro combinações aprovada: `legacy/contextual` × planejamento contextual desligado/ligado.
- Teste de configuração e pontuação: [CI 47018454242](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018454242), 509 testes + 9 subtests aprovados.
- Teste explícito dos metadados individuais: [CI 47018466991](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018466991), 510 testes + 9 subtests aprovados.
- Ambos os CIs compilaram o APK debug e removeram 1 APK antigo.
- `run_a_to_b_population.py` agora registra `penalty_regime` e `contextual_planning_enabled` nos metadados do episódio e nos registros individuais `completed_lives` / `life_ended`.
- Documentação atualizada: `docs/AUTOMATED_TESTS.md`, `docs/TEST_RESULTS.md` e `docs/audits/AUDIT_EVALUATION_PENALTIES_CURIOSITY_2026-12-03.md`.
- **Frente de penalidades encerrada nesta rodada.** Não alterar score/fitness ou adicionar mais uma leva de testes unitários agora.

### Próxima etapa recomendada: experimento comportamental integrado

Executar um cenário controlado e pequeno, com registros claros, para observar três comportamentos: (1) exploração declarada que obtém informação, (2) repetição sem informação e (3) tentativa bloqueada por obstáculo. Comparar avaliações e consequências sem ensinar rotas nem ações. Depois disso, avançar para um experimento A/B de curiosidade ligada/desligada, acompanhando seleção de pais, retenção e reutilização de conhecimento. Não iniciar o workflow remoto separado de benchmark sem autorização explícita.


## Controle de curiosidade e próxima comparação A/B — 2026-12-03

- `run_a_to_b_population.py` agora aceita `--curiosity` (padrão, mantém comportamento atual) e `--no-curiosity` (desliga apenas o sinal de novidade usado no desempate auxiliar e no `BehaviorArchive`).
- A opção é registrada em `curiosity_enabled` no resumo do experimento, nos metadados do episódio e em cada registro individual de vida.
- CIs [47018984864](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018984864), [47019019908](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019019908) e [47019221556](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019221556) passaram: 510 testes + 9 subtests cada; APK debug compilado. A tentativa [47019100492](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019100492) falhou por asserção desatualizada após adicionar o campo `curiosity_enabled`; corrigida no commit `f5ab060` e validada em seguida.
- Documentação sincronizada em `docs/AUTOMATED_TESTS.md`, `docs/TEST_RESULTS.md` e `docs/audits/AUDIT_EVALUATION_PENALTIES_CURIOSITY_2026-12-03.md`.
- **A/B ainda não executado.** Próxima ação: executar pares com mesma seed/configuração e diretórios isolados, começando com uma seed como smoke; só depois ampliar para várias seeds. Comparar mudanças na escolha de progenitores, progresso, sucesso, retenção e reutilização. Não iniciar o workflow remoto separado de benchmark sem autorização explícita.


## Diretriz permanente: capacidades sempre ativas — 2026-12-03

O usuário definiu que não quer interruptores para ligar/desligar capacidades cognitivas. Curiosidade, memória, exploração e demais capacidades previstas devem permanecer ativas. Não adicionar flags CLI, configurações ou modos que desliguem essas capacidades.

A opção temporária `--curiosity/--no-curiosity` foi removida nos commits `0cfa8d5` e `f5bb781`; o `CuriosityArchive` continua observando todas as transições. O metadado redundante `curiosity_enabled` foi retirado. A documentação foi corrigida para remover o plano de A/B com curiosidade desligada.

Próximo foco: observar o comportamento natural do agente em um experimento integrado, com capacidades ativas, registrando curiosidade, progresso, retenção e reutilização. Comparar cenários e seeds sem desligar subsistemas.


## Decisão arquitetural: autonomia dentro da missão — 2026-12-03

- ADR-016 registra o fluxo definitivo: usuário prepara/seleciona o mapa, define o objetivo e pressiona **GO**; o Neural decide sozinho como tentar cumprir a missão.
- O usuário não ensina rotas, ações, sequências ou estratégias e não precisa controlar cada decisão.
- **Todas as capacidades cognitivas ficam sempre ativas.** Não criar flags, opções, modos ou configurações para desligar curiosidade, memória, exploração, descoberta ou aprendizagem.
- A autonomia é cognitiva e operacional **dentro do escopo autorizado**. O Neural não inicia missões sozinho, não muda o mapa/objetivo/configuração e não ultrapassa permissões definidas pelo usuário.
- Avaliar com ambientes, objetivos, seeds e métricas, mantendo o cérebro completo ativo. Se não chegar a B, investigar a causa sem ensinar o caminho.
- Esta decisão substitui qualquer plano anterior de A/B com curiosidade ligada/desligada. Não executar comparações que desliguem capacidades.
- Referência: [ADR-016](docs/decisions/ADR-016-autonomia-dentro-da-missao.md).

## CI mais recente confirmado — execução #299

- [GitHub Actions 47019726389](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47019726389), commit `f5bb7818cbee905f95f46c588c01cddcbb0c4667`: **510 testes Python aprovados, 9 subtests aprovados, zero falhas**.
- APK debug compilado com sucesso e artefato publicado; 1 APK antigo removido, preservando o atual.
- Há avisos de depreciação das actions/Node no workflow, mas nenhum warning de pytest foi reportado na saída da suíte.
- Limite: build debug não substitui testes Kotlin/JUnit, instrumentação ou validação em aparelho físico.


## Auditoria de integração entre memória, curiosidade e decisão — 2026-12-03

- Nova auditoria estática: `docs/audits/AUDIT_MEMORY_CURIOSITY_DECISION_INTEGRATION_2026-12-03.md`.
- CuriosityArchive mede novidade estatística, não valida utilidade semântica. BehaviorArchive usa curiosidade como contribuição inferior a um ponto e escolhe pais arquivados aleatoriamente.
- No executor A→B, `memory_decision_policy` e `episodic_replay_policy` são nulos; portanto, o caminho de replay de ações validadas não é usado nessa execução. Isso preserva a decisão neural, mas exige comprovar a influência do conhecimento por contexto/percepção.
- O executor ainda inicia `individual_map_sensor`, `enriched_chat_decision` e `contextual_planning` desativados por padrão. Isso precisa ser reconciliado com a diretriz de capacidades sempre ativas. Não remover opções nem mudar dimensões de rede sem revisar herança e compatibilidade.
- Nenhuma alteração de código de produção foi feita nesta auditoria. Próxima etapa: rastrear e testar a cadeia percepção → decisão → ação → consequência → atualização, mantendo todas as capacidades ativas e sem impor ações/rotas.
- CI #299 permanece como última validação de código: 510 testes Python + 9 subtests; APK debug compilado; 1 APK antigo removido. Esta atualização é documental e não foi apresentada como novo CI.


### Complemento da auditoria de memória — sensores já entram na rede

- Revisão complementar confirmou que `_make_life()` acrescenta sempre `SemanticMemorySensor`, `LearnedSkillSensor` e `CollectiveSemanticSensor` à observação neural no executor A→B, tanto em legacy quanto em 2+X.
- O replay externo de ações continua desativado (`memory_decision_policy = None`), mas isso não bloqueia os sensores: a memória informa a rede; não comanda o agente.
- Novo teste de integração `tests/test_memory_sensor_integration.py`: verifica sinais semânticos/habilidades validadas na observação neural e que a ação continua sendo produzida pela rede. CI #301 ainda estava em execução no momento deste registro: https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47020837006.
- Auditoria refinada: `docs/audits/AUDIT_MEMORY_CURIOSITY_DECISION_INTEGRATION_2026-12-03.md`.
- Ainda falta provar herança + recuperação em contexto + efeito comportamental útil entre gerações. As opções de mapa individual, contexto enriquecido e planejamento contextual serão avaliadas separadamente contra ADR-016; não fazer alterações dimensionais apressadas.


### Atualização após CI #301 e novo teste de herança — 2026-12-03

- CI #301 ([47020837006](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47020837006)) terminou com sucesso: suíte Python, build APK debug, publicação do artefato e limpeza de APKs antigos aprovados.
- O teste anterior comprova sensores de memória semântica/habilidades na observação e ação neural não prescrita.
- Novo teste em `tests/test_memory_sensor_integration.py`, commit `7e9eb7b812f730d3f80069dadb8eeeef2822c82f`: geração 0 aprende via `SemanticMemory` e `LearningMemoryRepository`, consolida com `PopulationMemoryManager`; geração 1 herda, recupera no mesmo contexto e recebe os sinais na observação usada pela rede.
- CI #302 ([47021332133](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021332133)) foi disparado e estava enfileirado na última consulta. Não declarar aprovado até verificar o resultado.
- Mesmo com esse teste aprovado, ainda não estará provado que o conhecimento herdado melhora o comportamento em ambiente real ou aumenta a taxa de sucesso. O próximo passo, depois do CI, é medir influência comportamental sem impor ações/rotas e sem desligar capacidades.

- CI #302 falhou em uma expectativa de escala do teste (o sensor retorna média normalizada 0,4, não recompensa bruta 4,0) e no cleanup da memória ativa do filho. Corrigido no commit `c32efbb`: expectativa ajustada e filho consolidado/liberado ao final. Nenhum código de produção mudou.
- CI #303 ([47021441765](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021441765)) foi enfileirado para validar a correção. Aguardar resultado antes de afirmar transferência entre gerações comprovada.

 
### Atualização CI #303 — 2026-12-03

- [CI #303](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021441765), commit `c32efbb38f6db63afd81b3361fc97bd252ecec7e`: **513 testes Python aprovados, 9 subtests, zero falhas**; build APK debug, publicação do artefato e limpeza de APKs antigos aprovados.
- O teste `test_parent_knowledge_is_inherited_retrieved_by_context_and_reaches_child_brain` comprova: registro pelo pai → consolidação → herança para filho → recuperação pelo contexto → sinais na observação neural. A rede ainda decide a ação; a memória não injeta uma ação.
- Limite: teste comprova integração do dado, não ganho de desempenho ou conclusão de missão.
- Próximo passo: auditar a integração de produção do executor A→B e planejar uma medição comportamental natural da utilidade do conhecimento herdado, sem desligar capacidades, injetar ações ou impor rotas. Não executar o benchmark remoto EXP-005 sem autorização explícita.

 
### Prova adicional do executor real A→B — CI #305 em andamento

- Após CI #303, foi acrescentado `test_population_executor_wires_inherited_memory_into_real_child_life` em `tests/test_memory_sensor_integration.py`.
- Diferente do teste anterior, este usa a função real `_make_life()` do executor A→B para criar pai e filho. O pai registra evidência/habilidade, consolida sua memória; o filho nasce pelo mesmo caminho de produção, recebe herança e os sensores reais expõem os sinais no contexto observado.
- Verifica também que a decisão permanece neural e não usa replay de ação.
- Commit atual: `c06104902efeff7e7c125947699b56319c6ef97d`; [CI #305](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021923304) está em execução. Não declarar aprovado até o resultado final.
- CI #304 foi disparado no commit imediatamente anterior, contendo o mesmo teste e uma importação depois removida por limpeza; #305 valida o commit final.


### Atualização — CI #305 aprovado e registro por passo real

- CI #305 ([47021923304](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021923304)), commit `c06104902efeff7e7c125947699b56319c6ef97d`: **sucesso completo**. Suíte Python, build Android debug, publicação do APK e limpeza de APKs antigos aprovados.
- `test_population_executor_wires_inherited_memory_into_real_child_life` cobre o nascimento real do pai/filho via `_make_life()`, herança populacional e sensores de memória na observação neural do filho.
- Auditoria de `EpisodeRunner.step()` confirmou gravação automática de memória semântica e de habilidade em cada passo real. Novo teste `test_real_episode_step_records_semantic_and_action_memory` protege esse caminho com gravadores espiões e um `step()` real.
- Commit do novo teste: `22fff5a5acad8eeb635a9bcca9a677b208398a2f`; CI #306 ainda precisa terminar.
- A cadeia técnica está melhor coberta: experiência por passo → consolidação/herança → nascimento real do descendente → sinais na observação neural. Ainda falta evidência comportamental de que o conhecimento herdado melhora escolhas, progresso ou taxa de conclusão.
- Não desligar capacidades cognitivas, não injetar ações/rotas e não executar EXP-005 sem autorização explícita.


### Capacidades A→B sempre ativas — CI #307/#308 pendente

- O executor A→B foi alterado para usar sempre memória 2+X, sensor de mapa individual, decisão de chat enriquecida e planejamento contextual. Os argumentos CLI de liga/desliga dessas capacidades e a seleção legacy/2+X foram removidos do fluxo principal.
- Dimensões adicionais esperadas: 28 entradas (20 mapa + 3 chat + 5 contexto de oferta) e 2 saídas (decisão de chat + modo de planejamento).
- `expand_brain()` expande cérebros herdados antigos: entradas novas recebem peso zero e saídas novas são inicializadas deterministicamente; as saídas físicas antigas permanecem preservadas. Não há redução de dimensões. O fluxo fica estável porque todas as vidas novas usam a mesma configuração completa.
- Regime de penalidade continua independente e não foi alterado; não implementar ainda a ideia futura de isentar ações durante missão.
- Testes novos verificam capacidades sempre ativas no `_make_life()` e expansão de cérebro legado para as dimensões completas. Commits: `b706c8d4`, `0d8a0427`, `952697d2`. CI #307/#308 falharam porque `tests/test_integration_consolidation.py` ainda passava opções CLI antigas; o teste foi atualizado para usar os novos padrões. CI #310 (commit `21d53127f47a6890ecad58e6ea093d74edb11e69`) valida a correção.

## Retomada após CI #310 — 2026-12-03

- CI #310 ([47023089662](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47023089662)), commit `21d53127f47a6890ecad58e6ea093d74edb11e69`: **516 testes Python aprovados e 9 subtests aprovados**; APK debug compilado/publicado e limpeza de APKs antigos concluída.
- A correção do teste de integração após CI #302 foi validada em CI #303; a herança de conhecimento do pai ao filho e sua recuperação contextual chegam à observação neural.
- O teste de executor real confirma que o A→B usa memória 2+X, mapa individual, chat enriquecido e planejamento contextual sempre ativos. Cérebros herdados antigos são expandidos preservando as entradas/saídas físicas existentes.
- O smoke de integração executa três indivíduos por até 100 rodadas e verifica a geração do resumo/logs. Ele é uma verificação curta de funcionamento, não um experimento de aprendizagem nem prova de conclusão A→B.
- Atenção à configuração: o smoke passa explicitamente `--penalty-regime contextual`; o CLI ainda mantém `legacy` como padrão quando esse argumento é omitido. Não confundir o smoke contextual com uma validação do padrão legacy.
- A cadeia de integração de memória está protegida por testes, mas a utilidade comportamental do conhecimento herdado ainda não foi demonstrada em escolhas, progresso ou taxa de conclusão.
- Próxima etapa: planejar e executar a avaliação comportamental integrada com capacidades sempre ativas, sem rotas/ações prescritas. O experimento remoto EXP-005 continua aguardando autorização explícita; não o disparar automaticamente.


## Retomada de execução autônoma do Roadmap — 2026-12-04

- **Branch:** `main`.
- **Checkpoint mais recente:** `30ee689c4b7793a200d2c1f7240e2edd4014746b` (registro documental CP-079).
- **CP-079, parcial:** `SimulationRunner.advance_ticks(tick_budget)` foi adicionado para executar um orçamento explícito de ticks lógicos por ciclo, sem alterar `fixed_delta_seconds`. `advance_frame` permanece compatível com execução em tempo real.
- Arquivos alterados: `src/neural_link_game/engine/runner.py`, `tests/test_simulation_tick_budget.py`, `docs/decisions/ADR-013-simulation-speed-and-headless-execution.md`, `docs/ROADMAP.md`, `CHANGELOG.md` e este arquivo.
- Commits do checkpoint: código `e4369bacee96c7409fed5fe1f9cfbe4335705ef8`; testes `1dad573c8edd5ace24981bf8a235ed90ad0b2d84`; ADR `223c7ae8826896acd0cd6d133a3a9bab5ee81063`; Roadmap `1bc95fac1b642ddddab5928a77732d9737e30423`; Changelog `30ee689c4b7793a200d2c1f7240e2edd4014746b`.
- **Validação:** testes, builds e benchmarks não foram executados conforme a instrução desta missão. A validação final continua pendente.
- **Pendências CP-079:** integração do orçamento à coordenação/UI, política de quadros visuais atrasados e comparação visual/headless. Não declarar a ADR-013 concluída.
- **Próximo submódulo:** auditar a integração de renderização/câmera e o caminho headless, depois continuar os itens da Fase 2 e avançar em ordem no Roadmap.
- **Limitação operacional:** a limpeza local do Termux não foi executada pelo assistente; só a pasta `/NeuralLinkGame-Audit` do Dropbox foi removida. O usuário ainda precisa executar localmente a limpeza autorizada, preservando o repositório e `.git`.


## Atualização da auditoria do Roadmap — 2026-12-04 (CP-080)

- **Último checkpoint:** `10eda3c4ae72e30ed73fd1a809b75f4ddbe92067`.
- CP-079 continua parcial: orçamento de ticks implementado em `SimulationRunner`; auditoria confirmou que o caminho populacional já usa `LiveRun.advance(steps)` e Android oferece 1/5/25 ticks por chamada com interpolação visual. Testes novos não executados.
- Auditoria da Fase 2: `World`, `SimulationClock`, `SimulationRunner`, `EventBus`, `EpisodeRecorder`, `run_headless`, coordenadas, grade lógica e câmera do editor foram encontrados no código. O motor headless não importa UI/renderização; a fronteira é protegida por `scripts/check_core_boundaries.py`. A janela de simulação permanece dependente da integração Android da Fase 24.
- Auditoria da Fase 3: `WorldEntity`, `ComponentHost`, `ModularIndividual`, componentes visuais/físicos independentes, cérebro opcional e contratos de observação/ação já existem. Não houve alteração de produção nesta inspeção.
- Auditoria da Fase 4: `PhysicsSystem` já contém colisões círculo-círculo, círculo-retângulo, retângulo-retângulo e limites; broad phase sweep-and-prune por AABB; subpassos até 0,2 unidade. `docs/PHYSICS.md` foi corrigido para refletir isso e distinguir subpassos de CCD analítica.
- CP-080 foi documental; nenhum teste, build ou benchmark foi executado.
- **Próximo submódulo:** Fase 5, editor visual básico. Inspecionar integração Kotlin, persistência/validação de fase, fluxo de abrir/salvar e lacunas reais antes de alterar código.
- **Termux:** a limpeza local continua pendente porque o assistente não tem controle remoto sobre a sessão Termux. A limpeza Dropbox foi concluída.


## Atualização da auditoria do editor — 2026-12-04 (CP-081)

- **Último checkpoint:** `b8691ec3fc8c7d002d5dc586a64c25140cb3ddf4`.
- Fase 5 auditada: `PhaseEditorScreen`, `EditorDraft`, `DraftHistory`, `NlgViewModel`, `NlgRepository`, `grid_phase.py`, `PhaseValidator`, `PhaseGallery` e `phase_codec.py`.
- Confirmado suporte de edição/reabertura para fases criadas pelo editor com `metadata.grid_editor`: o rascunho canônico é restaurado, ID preservado e revisão incrementada ao salvar.
- Fases legadas/externas sem `metadata.grid_editor` permanecem visualizáveis; não são convertidas por aproximação. `docs/ANDROID.md` foi corrigido.
- Funcionalidades do editor já encontradas: grade, zoom/pan, A/B, seleção de células/objetos, edição individual e em grupo, rotação arbitrária, offsets subcelulares, clipboard, undo/redo, camadas, validação e salvamento.
- Nenhum código de produção alterado no CP-081; testes e build Android não executados.
- **Próximo submódulo:** Fase 6, biblioteca de elementos e entidades de cenário. Inspecionar catálogo declarativo, schemas de propriedades, tipos do editor, loader/runtime e integração visual; identificar o primeiro requisito realmente ausente e implementá-lo.


## Atualização Fase 6 — obstáculos móveis (CP-082)

- **Último checkpoint:** `6f67fb4f2f43e647af30f493c343ff5af4a99015`.
- Implementado suporte `moving_obstacle` no editor: ferramenta, rota por células (coordenadas 1-based na UI), velocidade, loop, desenho no canvas e persistência canônica.
- Núcleo `grid_phase.py` valida rota, velocidade, loop e limites seguros; `PhaseValidator` também verifica bounds; `PhaseLoader` já conecta `PatrolPath`/`PatrolBehavior` ao corpo retangular e à física.
- Testes Python e JUnit adicionados para criação, round-trip, carregamento, movimento, rota curta/repetida, velocidade/loop inválidos e pontos fora dos limites. **Não executados**; builds não executados.
- Arquivos alterados: `EditorDraft.kt`, `PhaseEditorScreen.kt`, `grid_phase.py`, `phase_validation.py`, `tests/test_grid_phase.py`, novo `MovingObstacleDraftTest.kt`, `docs/ANDROID.md`, `docs/ROADMAP.md`, `CHANGELOG.md` e este arquivo.
- **Próximo submódulo:** Fase 6, propriedades editáveis de armadilhas e zonas (raio, dano, trigger contact/proximity/timed, alcance e atraso; zona segura com raio). Depois continuar com inimigos e demais itens do catálogo.
- Nenhuma suíte, build ou benchmark executado durante esta missão.


## Atualização Fase 6 — armadilhas e zonas (CP-083)

- **Último checkpoint:** `6fdcad6ec3125c3c891122cbbb4459b2d4c7a085`.
- `GridBlock`/`EditorDraft` agora preservam raio customizado, dano, trigger, trigger_range e delay_seconds; `safe_zone` mantém raio editável.
- `PhaseEditorScreen` expõe os campos no painel; o raio é usado na renderização e no hit-test. `grid_phase.py` valida os valores e os transfere para o documento; `PhaseLoader` mapeia para `TrapState` e `CircularZone`.
- Testes Python/JUnit adicionados para round-trip, runtime e entradas inválidas. Não executados; nenhum build.
- Arquivos alterados: `EditorDraft.kt`, `PhaseEditorScreen.kt`, `grid_phase.py`, `tests/test_grid_phase.py`, novo `HazardPropertiesDraftTest.kt`, `docs/ANDROID.md`, `docs/ROADMAP.md`, `CHANGELOG.md` e este arquivo.
- **Próximo submódulo:** Fase 6, inimigos (`enemy`) no editor: ferramenta, propriedades de comportamento patrol/pursue/guard, rota/alvo/alcance/FOV/raio de guarda/objetivo, persistência, validação e visualização da rota. Depois seguir para referências/entidades restantes e catálogo/paleta integrada.


## Atualização Fase 6 — inimigos editáveis (CP-084)

- **Último checkpoint:** `db8e8249ea5b820b30233f0b45a998290451dcc6`.
- `enemy` adicionado ao catálogo/editor como entidade circular; a UI expõe patrulha, perseguição e guarda, com raio, rota, velocidade, ciclo, alvo, objeto protegido, alcance de detecção, FOV, raio de guarda e objetivo.
- `EditorDraft` valida requisitos por comportamento, salva/restaura propriedades e bloqueia rotas inseguras. `grid_phase.py` valida os campos e gera entidades; `PhaseValidator` verifica FOV, rota, limites e referências.
- `PhaseLoader` integra `PatrolBehavior`, `ProximityPursuitBehavior` e `GuardBehavior`; alias `$agent` é resolvido após criar o indivíduo quando `spawn_individual=True`.
- Testes Python/JUnit adicionados para os três comportamentos, round-trip, referências, alias e erros. Não executados; nenhum build.
- Arquivos alterados: `EditorDraft.kt`, `PhaseEditorScreen.kt`, `grid_phase.py`, `phase_validation.py`, `phase_loader.py`, `tests/test_grid_phase.py`, novos `EnemyDraftTest.kt`, docs Android/Roadmap/Changelog e este arquivo.
- **Próximo submódulo Fase 6:** referências/seleção explícita de pares de teletransportador, depois overlays floor/path (espessura contínua) e paleta integrada ao canvas. Não avançar para Fase 7 antes de completar os itens pendentes da Fase 6.


## Atualização Fase 6 — pares de teletransportadores (CP-085)

- **Último checkpoint:** `aed8f3412ca960ab027a47930c5b6aa4bdd1d8a9`.
- `EditorDraft` agora cria/remove vínculos recíprocos por `target_entity_id`; o painel mostra IDs de outros teletransportadores e permite selecionar o destino diretamente.
- `grid_phase.py` aceita destinos diretos, valida existência/tipo/reciprocidade e preserva `pair_id` legado e pareamento automático por ordem para entradas sem vínculo explícito.
- Testes Python/JUnit adicionados para pares diretos, round-trip, fallback automático, destino inválido e desvinculação. Não executados.
- Arquivos alterados: `EditorDraft.kt`, `PhaseEditorScreen.kt`, `grid_phase.py`, `tests/test_grid_phase.py`, novo `TeleporterPairSelectionTest.kt`, docs Android/Roadmap/Changelog e este arquivo.
- **Próximo submódulo Fase 6:** propriedades e espessura contínua de `floor`/`path` (overlays não bloqueantes), depois refinamento da paleta e pré-visualizações. A Fase 6 permanece aberta até fechar esses itens.


## Atualização Fase 6 — espessura contínua de caminhos (CP-086)

- **Último checkpoint:** `d3e66dd68b844fc62746c5b931a86a74c2cb154a`.
- `GridBlock` distingue dimensões de seleção em células das dimensões físicas de `path`; espessura configurável em unidades do mundo.
- `EditorDraft` valida, serializa e restaura espessura; `grid_phase.py` valida, calcula dimensões físicas, aplica limites rotacionados e gera `PhaseEntity` com largura/altura reais. `path` continua não bloqueante.
- Android expõe o campo, pré-visualiza a espessura durante posicionamento e desenha o overlay usando dimensões físicas.
- Testes Python/JUnit adicionados para round-trip, dimensões, limites e não bloqueio. Não executados; nenhum build.
- Arquivos alterados: `EditorDraft.kt`, `PhaseEditorScreen.kt`, `grid_phase.py`, `tests/test_grid_phase.py`, novo `PathThicknessDraftTest.kt`, docs Android/Roadmap/Changelog e este arquivo.
- **Próximo submódulo Fase 6:** propriedades específicas de `floor` (material/surface/color ou propriedades previstas no catálogo) e depois refinamento da paleta visual integrada ao canvas e previews de todos os elementos.


## Atualização Fase 6 — cores customizadas de piso/caminho (CP-087)

- **Último checkpoint:** `3d0d32f3ca54003ae2579481ae37dd472b46c62d`.
- `ElementCatalog` descreve `color` para `floor`/`path`; `EditorDraft` persiste `colorOverride`, valida `#RRGGBB` e serializa/restaura; `PhaseEditorScreen` oferece campo e renderiza a cor.
- `grid_phase.py` valida e aplica a cor na entidade visual; `PhaseValidator` valida formato hexadecimal. `path` conserva a espessura contínua CP-086.
- Testes Python/JUnit adicionados para round-trip e cores inválidas. Não executados; nenhum build.
- Arquivos alterados: `elements.py`, `phase_validation.py`, `grid_phase.py`, `EditorDraft.kt`, `PhaseEditorScreen.kt`, `tests/test_grid_phase.py`, novo `SurfaceStyleDraftTest.kt`, docs Android/Roadmap/Changelog e este arquivo.
- **Próximo submódulo Fase 6:** paleta visual totalmente integrada ao canvas, com previews/ícones por tipo e seleção direta sem depender do diálogo Biblioteca. Depois revisar os itens restantes da Fase 6 antes de avançar.


## Atualização Fase 6 — previews visuais na paleta (CP-088)

- **Último checkpoint:** `b71a16a1f5e97d7580e8ae50a7f18406893c6a8e`.
- A faixa de ferramentas exibe glifo e amostra de cor por tipo; a Biblioteca usa `shape` e `previewColor` do catálogo para pré-visualizar cada elemento.
- A faixa inclui formas circulares, retangulares e a linha de caminho; os tipos executáveis têm correspondência visual.
- Validação visual em aparelho, testes e build não executados. O código está publicado na branch `main`.
- Arquivos alterados: `PhaseEditorScreen.kt`, `docs/ANDROID.md`, `docs/ROADMAP.md`, `CHANGELOG.md` e este arquivo.
- **Próximo submódulo:** revisar a Fase 6 linha a linha contra o código para identificar itens ainda parciais (paredes/obstáculos, plataformas/áreas especiais, identificadores e referências, duplicação de grupos, validação de referências e catálogo). Implementar pendências reais antes de avançar à Fase 7.


## Retomada da execução autônoma — 2026-12-04 (MEM-01/MEM-02)

- **Branch autorizada:** main.
- **Último checkpoint de código/documentação:** 06380c862ea94048f42e85d01cce86e271a5686e.
- **MEM-01:** consolidação de relações semânticas usa remetente + episódio de origem + message_id como identidade estável. A mesma mensagem recebida por vários indivíduos deixa de se multiplicar como evidência global. Teste de regressão adicionado.
- **MEM-02:** memória coletiva schema v3. Descobertas começam como candidatas e só são promovidas após evidências elegíveis de dois individual_id distintos no mesmo contexto. Repetições do mesmo indivíduo não confirmam; validação manual também respeita o limiar.
- O EpisodeRunner consulta o estado validado antes de emitir discovery.new, evitando recompensa prematura. A reivindicação de +2 é criada uma vez para a primeira evidência e aplicada pelo EvolutionCoordinator ou pelo executor A→B, inclusive quando a vida autora já terminou.
- A migração v2→v3 preserva o histórico, marca evidências antigas de registros com duas fontes distintas e rebaixa registros legados de fonte única para candidate. Recompensas históricas não são apagadas.
- **Arquivos MEM-01:** src/neural_link_game/memory/population_memory.py; tests/test_semantic_message_evidence_identity.py; docs/POPULATION_MEMORY_2_PLUS_X.md; docs/ROADMAP.md; CHANGELOG.md.
- **Arquivos MEM-02:** src/neural_link_game/memory/collective_memory.py; src/neural_link_game/engine/episode.py; src/neural_link_game/evolution/coordinator.py; src/neural_link_game/examples/run_a_to_b_population.py; tests/test_collective_memory_boundaries.py; tests/test_collective_discovery_two_source_validation.py; docs/MEMORY.md; docs/ROADMAP.md; CHANGELOG.md.
- **Validação:** nenhum teste, build ou benchmark foi executado nesta etapa, conforme a instrução atual. Testes MEM-01/MEM-02, migração v2→v3, fluxo de recompensa tardia e regressões relacionadas permanecem reservados à validação final.
- **Percentual:** não declarado. O Roadmap contém fases parciais e pendências de integração/validação que ainda precisam ser auditadas integralmente.
- **Próximo submódulo do Roadmap oficial:** propriedades avançadas de floor (Fase 6). A auditoria da memória mostrou que a main não contém o seed_global_world_knowledge observado na branch divergente; a herança atual carrega referências do pai, não o catálogo global. Não importar a implementação divergente sem nova comparação.
- **Dados de experimentos:** não foram lidos, alterados, importados ou reutilizados. A branch divergente do PR #12 permanece intocada.


## Fase 6 — paleta integrada ao canvas (CP-089, implementação publicada)

- A faixa de ferramentas foi movida para dentro do canvas, como dock flutuante inferior com rolagem horizontal.
- Seleção de ferramenta permanece direta e acessível; a Biblioteca não é necessária para escolher.
- Forma/cor de preview são lidas do catálogo declarativo para ferramentas com entidade; ferramentas de edição usam fallback visual.
- Próximo: propriedades avançadas de floor.
- Testes/build não executados; contrato estático adicionado e reservado à validação final.


## Retomada após CP-089 — 2026-12-04

- **Branch:** main.
- **Checkpoint de implementação:** 06380c862ea94048f42e85d01cce86e271a5686e.
- **CP-089:** paleta flutuante dentro do canvas, seleção direta por chip, rolagem horizontal, previews shape/cor derivados do catálogo e fallback para ferramentas de edição.
- **MEM-01:** identidade canônica de evidência semântica pela mensagem original. Commit f98a2cf12efaee58da254f9699b9bdc6e94161cd.
- **MEM-02:** confirmação independente em duas fontes, migração schema v3 e recompensa tardia ao primeiro autor. Commits e684227628f1f344176c092e89880ccd7d139c94 e 98655d1abe3cf5de7dc36c74544c6cc219830c80.
- **Arquivos CP-089:** PhaseEditorScreen.kt, tests/test_android_ui_contract.py, docs/ANDROID.md, docs/ROADMAP.md, CHANGELOG.md.
- **Validação:** nenhum teste, build ou inspeção em aparelho executado. O contrato estático e todos os testes CP-089/MEM-01/MEM-02 ficam reservados à validação final.
- **Próximo módulo:** propriedades avançadas de floor, em seguida revisão dos itens restantes da Fase 6 antes de avançar para a Fase 7.


## CP-090 — auditoria de propriedades de piso e Fase 6

- O contrato de floor no catálogo é width, height e color. O editor já expõe dimensões no painel geral e cor no painel específico; EditorDraft serializa, grid_phase.py valida e PhaseLoader carrega RectangleVisual com os três valores.
- Não há requisito material/surface no Roadmap, catálogo ou runtime. Não foi adicionado efeito físico especulativo. Floor permanece overlay não bloqueante.
- safe_zone e platform são as áreas especiais atualmente definidas; não há outro tipo de área especial exigido no modelo.
- A Fase 6 está implementada em código até CP-090, mas continua [~] até validação final de testes, build e inspeção em aparelho.
- Próximo: auditar Fase 7 requisito por requisito, identificar lacunas de entidades, estados, regras, objetivos e comportamentos, e implementar as pendências reais.
- Testes/build não executados conforme instrução atual.


## CP-091 — auditoria da Fase 7 (2026-12-04)

- **Resultado:** núcleo de entidades de cenário implementado; nenhum gap de produção foi confirmado nesta auditoria.
- **Arquivos auditados:** domain/scenario_components.py, engine/entity.py, engine/scenario.py, engine/scenario_rules.py, engine/phase_loader.py, domain/phase_validation.py, tests/test_scenario_interaction_actions.py e docs/SCENARIO_ENTITIES.md.
- **Capacidades:** entidade separada do indivíduo; estados; objetivos próprios; patrulha, perseguição com alcance/FOV/fallback, guarda com retorno; condições proximity/has_item/event; ações set_state/emit_event/open_door/activate_entity/pickup/drop_carried/push/neutralize.
- **Limites:** perseguição sem raycast/oclusão; regras continuam declaradas em JSON; construtor visual e overlays de rota/percepção ficam na Fase 24.
- **Checkpoint documental:** CP-091. Testes e build não executados, reservados à validação final.
- **Próximo:** auditoria da Fase 8 (ObjectiveGraph, ObjectiveSystem, pré/pós-condições, grupos, dependências, eventos e sessão manual).


## CP-092 — auditoria da Fase 8 (2026-12-04)

- **Resultado:** modelo declarativo, runtime, validação e sessão manual já implementados no núcleo.
- **Arquivos auditados:** domain/objectives.py, engine/objectives.py, domain/phase.py, domain/phase_validation.py, engine/phase_loader.py, persistence/phase_codec.py, docs/OBJECTIVES.md e ADR-006.
- **Cobertura:** 7 tipos de objetivo; grupos all/any; dependências; pré/pós-condições; 8 tipos de condição; eventos objective.started/completed/failed, phase.won/failed/restarted; ManualPhaseSession com snapshot e reinício.
- **Pendência real:** editor visual de nós e painel Android de inspeção/edição do grafo. Não confundir a serialização JSON com interface visual concluída.
- **Validação:** testes/build não executados, reservados à etapa final.
- **Próximo:** auditoria da Fase 9, ambiente de referência.


## CP-093 — limite temporal por episódio (2026-12-04)

- **Implementado:** SimulationConfig.max_duration_seconds opcional, positivo e finito; EpisodeRunner calcula tempo simulado pelo tick fixo e encerra com motivo time_limit, distinto de step_limit.
- **Registro:** metadados e evento episode.timeout incluem duração/limite temporal e limite de passos.
- **Arquivos:** core/config.py, engine/episode.py, tests/test_episode_time_limit.py, docs/REFERENCE_ENVIRONMENT.md, docs/ROADMAP.md, CHANGELOG.md.
- **Compatibilidade:** configurações antigas sem duração explícita continuam usando o limite de passos.
- **Validação:** testes adicionados, não executados; nenhuma compilação executada.
- **Próximo:** terminar auditoria dos requisitos restantes da Fase 9.

## CP-094 — persistência da trajetória (2026-12-04)

- **Implementado:** EpisodeRecorder.record_position e campo trajectory no registro JSON, com posição inicial no tick 0 e posição por tick.
- **Integração:** EpisodeRunner registra coordenadas após cada passo; EpisodeResult continua expondo a trajetória em memória.
- **Arquivos:** engine/recording.py, engine/episode.py, tests/test_episode_trajectory_recording.py, docs/REFERENCE_ENVIRONMENT.md, docs/ROADMAP.md, CHANGELOG.md.
- **Validação:** teste escrito, não executado; nenhum build executado.
- **Próximo:** concluir auditoria Fase 9 e avançar para Fase 10.

## CP-095 — auditoria da Fase 9 (2026-12-04)

- **Resultado:** ambiente de referência e execução de episódio implementados no núcleo.
- **Arquivos auditados:** examples/reference_maps.py, engine/controllers.py, engine/episode.py, engine/objectives.py, engine/recording.py, core/config.py e docs/REFERENCE_ENVIRONMENT.md.
- **Cobertura:** mapas, indivíduo sem cérebro, controle manual, controlador aleatório reproduzível, timeout por passos/duração, vitória/falha/morte, reset e persistência de trajetória/eventos/observações/ações.
- **Limite:** controle manual visual por toque fica na Fase 24; testes e builds ficam reservados à validação final.
- **Próximo:** auditoria da Fase 10, sensores e contrato de observação.

## CP-096 — sensor de bordas do mundo (2026-12-04)

- **Implementado:** WorldBoundarySensor opcional, quatro saídas normalizadas para bordas esquerda/superior/direita/inferior.
- **Integração:** PhaseLoader injeta bounds de PhaseDocument; configuração por metadata agent_sensors.
- **Compatibilidade:** suite padrão continua com 26 valores, sem alterar dimensões de cérebros existentes.
- **Arquivos:** domain/sensors.py, engine/phase_loader.py, tests/test_world_boundary_sensor.py, docs/SENSORS.md, docs/ROADMAP.md, CHANGELOG.md.
- **Validação:** testes escritos, não executados; build não executado.
- **Próximo:** completar auditoria da Fase 10.

## CP-097 — validação estrita da configuração do sensor de bordas

- Removida conversão prematura para float na fábrica do sensor, que transformava booleanos em números válidos antes da validação de domínio.
- A validação do próprio WorldBoundarySensor agora recebe o valor original e rejeita bool/non-finite/non-positive.
- Teste de regressão adicional escrito, não executado.


## CP-098 — auditoria da Fase 10 (2026-12-04)

- **Resultado:** contrato sensorial, configuração, normalização, percepção parcial e registro de observação implementados no núcleo.
- **Arquivos auditados:** domain/sensors.py, domain/observation.py, domain/individual.py, engine/episode.py, engine/phase_loader.py, contracts.py e docs/SENSORS.md.
- **Padrão:** 26 entradas. Sensor de bordas opcional, sem quebrar compatibilidade. Visualização debug Android é a pendência explícita da Fase 24.
- **Observações:** máscara/codec/expansões ocorrem em ordem definida; recorder armazena o vetor que alimenta a decisão.
- **Validação:** testes/build não executados, reservados à fase final.
- **Próximo:** auditoria da Fase 11, cérebro neural autoral.

## CP-099 — auditoria e testes de ciclo de vida da MLP (2026-12-04)

- **Resultado:** núcleo da MLP, propagação, ativações, inicialização, mutação de parâmetros, cópia, serialização, persistência atômica e inspeção implementados.
- **Arquivos auditados:** domain/brain.py, domain/brain_inspector.py, persistence/brain_repository.py, tests/test_neural_reference_calculations.py e docs/NEURAL_NETWORK.md.
- **Novos testes:** tests/test_neural_network_lifecycle.py (seed, clone, round-trip, repositório e inspector).
- **Limite arquitetural:** MLP feedforward sem estado recorrente; evolução dos pesos ocorre na Fase 14, sem backpropagation.
- **Validação:** testes não executados, reservados à etapa final.
- **Próximo:** auditoria da Fase 12, aprendizado individual.

## CP-100 — auditoria da Fase 12 (2026-12-04)

- Branch: `main`. Auditoria estática da Fase 12 concluída; sem testes, builds, benchmarks ou experimentos.
- Núcleo confirmado: ciclo observar/decidir/agir/consequência, ExperienceBuffer, ScoreTracker e métricas independentes, gravação de trajetória/eventos/observações/ações/traces, snapshots individuais e persistência separada do cérebro.
- Descobertas automáticas: célula nova, item coletado, porta aberta, entidade ativada, objetivo concluído e solução da fase. Classificação contextual depende da memória conectada.
- `report_wrong_path()` existe, mas nenhum chamador foi localizado; não inferir erro a partir de colisão.
- `EpisodeComparison` compara score, conclusão, passos e distância; integração do fluxo de comparação no laboratório ainda pendente. Visualização individual fica na Fase 24.
- Auditoria: `docs/audits/AUDIT_PHASE12_INDIVIDUAL_LEARNING_2026-12-04.md`.
- Próximo: auditoria da Fase 13, população e execução paralela.


## CP-101 — auditoria da Fase 13 (2026-12-04)

- Corrigido `src/neural_link_game/examples/run_a_to_b_population.py`: população ativa padrão agora é 10, alinhada a `PopulationFactory.REFERENCE_SIZE` e à referência do Roadmap. `--population-size` ainda permite valor explícito.
- Auditoria confirmou isolamento de indivíduos, seeds determinísticas, lockstep, lote headless, threads opcionais, execução cooperativa em duas fases, estados e limites de recursos.
- Visualização simultânea/seleção visual permanece na Fase 24; nenhum benchmark de paralelismo foi executado.
- Sem testes, builds ou experimentos. Auditoria: `docs/audits/AUDIT_PHASE13_POPULATION_2026-12-04.md`.
- Próximo: auditoria da Fase 14, avaliação, seleção e evolução.


## CP-102 — auditoria da Fase 14 (2026-12-04)

- `PopulationEvaluator.evaluate_generalization()` corrigido para agregar repetições da mesma fase, sem sobrescrever resultados. Relatório agora inclui `run_count`, `runs_by_phase`, `successes_by_phase`, score médio por fase e taxa de sucesso por execução; fase conta como concluída apenas se todas as repetições tiverem sucesso.
- `FileGenerationCheckpointRepository` agora persiste `SimulationConfig.max_duration_seconds`; checkpoints antigos sem a chave mantêm `None`.
- Removida chave duplicada `hard_memory_limit_bytes` dos metadados do coordenador.
- Testes escritos: `tests/test_generalization_evaluation.py` e `tests/test_generation_checkpoint_duration.py`. Não executados conforme a regra atual; nenhum build/benchmark/experimento executado.
- Auditoria: `docs/audits/AUDIT_PHASE14_EVOLUTION_2026-12-04.md`.
- Próximo: auditoria da Fase 15, memória individual e memória coletiva.


## CP-103 — auditoria da Fase 15 (2026-12-04)

- `CollectiveMemory.import_json()` agora exige fase/descoberta/contexto identificados; status `validated` exige duas fontes individuais distintas e state/action/consequence próprios em cada evidência independente.
- Importação agora combina candidatos de bancos diferentes: ao atingir duas fontes, promove o registro, acrescenta histórico e cria reivindicação única de +2 para a primeira evidência. Reimportação é idempotente.
- Promoção automática reconstrói payload inicial incompleto a partir da primeira evidência independente completa.
- Documentada a estrutura: dois bancos centrais (`heritage.sqlite3`, `chat.sqlite3`), X slots individuais e `collective.sqlite3` auxiliar isolado por experimento; TTL do chat é duas rodadas e a ingestão é contínua.
- Testes escritos: `tests/test_collective_memory_import_validation.py`, atualização de `tests/test_collective_discovery_two_source_validation.py` e `tests/test_population_memory_2_plus_x.py`. Não executados.
- Auditoria: `docs/audits/AUDIT_PHASE15_MEMORY_2026-12-04.md`.
- Próximo: auditoria da Fase 16, curriculum e generalização.


## CP-104 — auditoria da Fase 16 (2026-12-04)

- `PhaseVariationGenerator` agora mescla proveniência sem apagar `skills`, `cohort` ou metadados de transferência da fase-fonte.
- `RetentionTracker` distingue membro demonstrador e descendente avaliado; a agenda usa `GenealogyGraph.ancestors()` para alcançar descendentes atuais, associa apenas a habilidade correta ao membro e marca a demonstração de origem como avaliada após a observação.
- `CurriculumTrainingOrchestrator` grava checkpoint curricular final depois da última geração, preservando scheduler, ledger, retenção, transferência e coortes.
- `PhaseDatasetSplitter` rejeita mesmo `phase_id` apontando para fontes diferentes e duplicata de `(phase_id, revision)`.
- Validação estrita de flags booleanas/identidades em retenção, transferência e coortes.
- Testes escritos: `tests/test_curriculum_phase16_regressions.py`. Não executados.
- Auditoria: `docs/audits/AUDIT_PHASE16_CURRICULUM_2026-12-04.md`.
- Próximo: auditoria da Fase 17, desafios avançados e interações.


## CP-105 — auditoria da Fase 17 (2026-12-04)

- Auditoria estática confirmou runtime de armadilhas/saúde, teletransportadores, rotas cíclicas, inimigos patrol/pursue/guard, chaves/portas, CarrySystem, regras e ObjectiveGraph com dependências/grupos/ciclos.
- Armadilhas contact/proximity rearmam quando a zona esvazia; timed é deliberadamente single-shot nesta versão. Adicionado `tests/test_timed_trap_lifecycle.py` para preservar o contrato; não executado.
- Limites: sem comandos neurais dedicados de pegar/soltar/empurrar; perseguição sem oclusão; patrulha/guarda cinemáticas; sem sistema de combate; mapas compostos/navegabilidade não executados.
- Nenhuma alteração de produção nesta auditoria. Nenhum teste/build/benchmark/experimento executado.
- Auditoria: `docs/audits/AUDIT_PHASE17_ADVANCED_CHALLENGES_2026-12-04.md`.
- Próximo: auditoria da Fase 18, editor avançado e experiência de criação.


## CP-106 — início da Fase 18: hierarquia de entidades (2026-12-04)

- `PhaseEditorScreen.kt` agora mostra a faixa horizontal `Hierarquia de entidades`, com índice/tipo de cada bloco.
- Seleção pela lista sincroniza o destaque no canvas e carrega todas as propriedades no inspetor; itens ocultos/bloqueados são desabilitados.
- Adicionado contrato `test_editor_entity_hierarchy_lists_blocks_and_selects_the_inspector_target` em `tests/test_android_ui_contract.py`; não executado.
- Auditoria: `docs/audits/AUDIT_PHASE18_EDITOR_2026-12-04.md`.
- Próximo: alinhamento/distribuição e operações de grupo.


## CP-107 — alinhamento e distribuição do editor (2026-12-04)

- `EditorDraft.alignBlocks()` implementa esquerda/centro X/direita/topo/centro Y/base com bounds físicos e rotação.
- `EditorDraft.distributeBlocks()` distribui 3+ blocos horizontal/verticalmente preservando limites externos.
- Ambas as operações validam camadas, grade, A/B e colisões e preservam o rascunho original em caso de erro.
- UI expõe comandos em seleção múltipla; distribuição requer três blocos.
- Removido argumento nomeado duplicado `targetEntityId` no `GridBlock.copy()` do inspetor.
- Testes JUnit e contratos Python adicionados, não executados. Auditoria: `docs/audits/AUDIT_PHASE18_ALIGNMENT_DISTRIBUTION_2026-12-04.md`.
- Próximo: grupos persistentes e prefabs/modelos reutilizáveis.


## CP-108/109 — grupos persistentes e rotação (2026-12-04)

- `GridBlock.groupId` é persistido em `toParams()/fromParams()`, `metadata.grid_editor` e `PhaseEntity.group_id` via `grid_phase.py`.
- Agrupar/desagrupar, seleção de grupo como unidade, duplicação com novos IDs de grupo e rotação de 90° ao redor do centro comum.
- Validação mantém limites, camadas editáveis, A/B e ausência de sobreposição; runtime não interpreta grupo.
- Testes JUnit/Python e contratos adicionados, não executados. Auditoria: `docs/audits/AUDIT_PHASE18_GROUPS_2026-12-04.md`.
- Próximo: biblioteca de prefabs/modelos reutilizáveis.


## CP-110 — biblioteca de prefabs reutilizáveis (2026-12-04)

- Criado `FilePrefabRepository` em `prefabs/` (schema 1) e endpoints `prefabs.list/get/save/delete` no `CoreService`.
- Android: salvar seleção como modelo, abrir biblioteca, inserir por toque na âncora da grade, excluir com confirmação.
- `NlgRepository`/`NlgViewModel` carregam, salvam, removem e preparam inserção; `EditorDraft.insertPrefab()` coloca os blocos na camada ativa.
- Inserção remapeia IDs de grupo e de pares de teletransportadores; salvamento converte links diretos em `pair_id` e exige o par completo. Geometria é validada no serviço; armazenamento não depende da camada de serviço.
- Prefabs já entram em backup/NLGBundle. Testes Python/JUnit e contrato Android adicionados, não executados.
- Auditoria: `docs/audits/AUDIT_PHASE18_PREFABS_2026-12-04.md`.
- Próximo: desenho dedicado de caminhos/paredes e edição visual de sensores/áreas de percepção.


## CP-111 — desenho contínuo de caminhos (2026-12-04)

- `EditorDraft.addPathSegment()` cria segmentos retos entre centros de células, com ângulo/offsets e espessura configurável; suporta diagonais.
- Ferramenta Caminho usa toque para segmento curto e arraste para segmento entre células. Parede já desenha retângulo por arraste.
- Testes JUnit e contrato Python adicionados, não executados. Auditoria: `docs/audits/AUDIT_PHASE18_PATH_DRAWING_2026-12-04.md`.
- Próximo: edição visual de rotas de patrulha.


## CP-112 — edição visual de rotas de patrulha (2026-12-04)

- Inspetor de obstáculo móvel/inimigo inicia modo visual; toques adicionam pontos, canvas mostra prévia.
- Desfazer ponto, limpar, cancelar e aplicar; validação de rota fica em `EditorDraft.updateBlock()`.
- Testes JUnit e contrato Python adicionados, não executados. Auditoria: `docs/audits/AUDIT_PHASE18_ROUTE_EDITOR_2026-12-04.md`.
- Próximo: edição visual de sensores/áreas de percepção.


## CP-113 — edição visual de sensores (2026-12-04)

- Inimigos têm modo Sensor visual com raio de detecção e cone FOV desenhados no canvas.
- Modos Raio/Campo de visão ajustam por arraste; aplicar salva `detection_range`/`fov_degrees`, cancelar descarta.
- Testes JUnit e contrato Python adicionados, não executados. Auditoria: `docs/audits/AUDIT_PHASE18_SENSOR_EDITOR_2026-12-04.md`.
- Próximo: editor visual de gatilhos e conexões entre eventos.


## CP-114 — gatilhos visuais e conexões entre eventos (2026-12-04)

- `GridBlock.rules` e modelos `EditorScenarioRule/Condition/Action` serializam condições e ações no rascunho Android.
- Inspetor cria/edita/remove regras: proximity, has_item, event; ações set_state, emit_event, open_door, activate_entity, pickup, drop_carried, push, neutralize.
- `grid_phase.py` propaga `properties.rules` para todos os tipos de entidade; canvas desenha conexões tracejadas entre emissores/receptores de evento.
- Payload JSON e ações adicionais são preservados ao editar a ação principal. `PhaseValidator` continua responsável pela validação final.
- Testes JUnit/Python e contrato adicionados, não executados. Auditoria: `docs/audits/AUDIT_PHASE18_EVENT_RULE_EDITOR_2026-12-04.md`.
- Próximo: ferramenta de teste da fase dentro do editor, com pausa, reinício e inspeção.


## CP-115 — playtest manual dentro do editor (2026-12-04)

- Criada API `phases.test.start/move/step/restart/inspect/stop`; sessão temporária baseada no rascunho atual, sem persistir a fase.
- Núcleo usa PhaseLoader, ManualPhaseSession, PhysicsSystem, ScenarioSystem e ObjectiveSystem.
- Android: executar/pausar, +1 tick, reiniciar, D-pad em passos de 0,25, canvas com entidades/colisores, inspeção e objetivos.
- Testes Python de API e contrato Android adicionados, não executados. Auditoria: `docs/audits/AUDIT_PHASE18_PLAYTEST_2026-12-04.md`.
- Próximo: hierarquia em árvore, reorganização de camadas e referências após exclusão.


## CP-116 — hierarquia, camadas e referências (2026-12-04)

- Lista de entidades substituída por árvore expansível por `group_id`, com seleção do grupo.
- Camadas podem ser reordenadas; excluir camada move seus blocos para Principal e exige confirmação. Principal protegida.
- `removeBlocks()` remapeia referências de teleporte, guarda e regras; alvos removidos viram `__missing__:` e `brokenReferenceCount()` sinaliza no inspetor, inclusive pares de teletransportadores incompletos.
- Testes JUnit e contrato Python adicionados, não executados. Auditoria: `docs/audits/AUDIT_PHASE18_HIERARCHY_LAYERS_2026-12-04.md`.
- Próximo: ajuda contextual, documentação navegável e revisão final da Fase 18.

### Evidência mais recente de CI

- CI #591 no commit `d844bfe11b6f8c4db4588a07b73b92636c973b62`: 637 aprovados, 11 falhas e 14 subtests aprovados. Build Android não iniciou.
- A atualização de Actions removeu o alerta de depreciação Node.js 20.
- O commit `8761c17e9e58240207f37b7918b5f48bba1e0864` configura o nome inicial de branch do Git no runner para eliminar a dica de `master`; aguardar execução de validação.
- As 11 falhas remanescentes estão agrupadas em `docs/audits/AUDIT_CI_REPAIR_2026-12-04.md`.
- Próximo passo: corrigir com ambiente de desenvolvimento que permita executar a suíte completa localmente e validar cada correção antes do novo CI. Não fazer merge enquanto houver qualquer falha.


### CP-119 — correções de causa-raiz aplicadas, aguardando CI

- Commit de código/testes: `f3953c6071946b6824e6491c324dbb1bd7f7ac8e`.
- Eventos reportados após `finish_step` agora entram no histórico recente do tick; o validador de descobertas é consultado para a segunda fonte.
- Regras de cenário, vínculo de teletransportadores, orientação de patrulha e contratos de serialização/editor foram corrigidos/alinhados.
- O teste de descoberta valida recompensa pendente atribuída ao primeiro observador após confirmação independente.
- A execução CI correspondente ainda não foi localizada; nenhum resultado local foi executado nesta sessão. Não integrar à `main` até CI verde.
- Configuração para suprimir a dica de branch inicial do Git: commit `b6b67b8bc9d6fcfe1162127940c1909bd3296d5a`; validar em CI.

## CP-120 — correções após CI #596 (2026-12-04)

- Branch de trabalho: `fix/ci-560-collective-memory`; a `main` permanece intocada.
- CI #596 executado na branch correta, commit `42a70d8af1f778c3f7644e2d6e212fb3546d1a0c`: 639 aprovados, 8 falhas, 14 subtests aprovados. O build Android foi ignorado porque a suíte Python falhou.
- Causas confirmadas:
  1. Três contratos Android ainda exigiam strings/estrutura anteriores à hierarquia agrupada e aos fluxos atuais de prefab/porta.
  2. `_block()` barrava teletransportadores sem IDs explícitos antes do pareamento automático, embora a etapa final já suporte auto-pair em pares.
  3. `report_discovery()` confundia confirmação coletiva com descoberta inédita individual, permitindo ao segundo observador receber +2 imediatamente.
- CP-120 aplicado:
  - `src/neural_link_game/service/grid_phase.py`: removida a rejeição prematura; pares e referências continuam validados em `build_grid_phase()`.
  - `src/neural_link_game/engine/episode.py`: `discovery.new` exige que o registro seja novo e já tenha confirmação independente. A confirmação pelo segundo observador não gera score imediato; claim fica com o primeiro.
  - `tests/test_android_ui_contract.py`: asserts atualizados para `hierarchyRows`, inserção real de prefab por toque e ação `open_door` com Abrir/Fechar.
- Não houve alteração dos valores de reward/fitness/penalidades e nenhum teste foi removido ou desativado.
- Documentação CP-120: `docs/audits/AUDIT_CI_REPAIR_2026-12-04.md`, `docs/TEST_RESULTS.md`, `CHANGELOG.md`.
- **Validação pendente:** novo CI na branch CP-120. Não houve execução local nesta sessão. O APK não foi compilado. Não fazer merge à `main` até testes sem falhas/avisos relevantes, build debug aprovado e revisão da divergência do PR.

## CP-121 — correções após CI #597 (2026-12-04)

- CI #597: branch correta `fix/ci-560-collective-memory`, commit testado `ce9db6dd9aaa9942ce4b934e01545e71b33ed807`; **645 aprovados, 2 falhas e 14 subtests aprovados**. Falha na suíte Python impediu build Android/APK.
- Hierarquia: o teste literal estava desatualizado; o código seleciona o grupo inteiro quando aplicável e usa seleção individual como fallback. Contrato atualizado sem alterar a interface.
- Teletransportadores: mensagem agora diferencia mistura de entradas com e sem `pair_id`; grupo nomeado continua exigindo exatamente dois membros.
- Commits CP-121 aplicados na mesma branch. Nova CI obrigatória; não integrar à `main` até CI verde e sem alertas. Sem mudanças em reward/fitness/penalidades e sem desativar testes.


## CP-122 — ajuste após CI #598 (2026-12-04)

- CI #598 executou o commit `34aa14c0aa337cc0c20a6130f8f6a4e28257153e`: 646 aprovados, 1 falha, 14 subtests aprovados.
- Falha única: comparação sensível a maiúsculas/minúsculas na mensagem de erro para mistura de teletransportadores identificados e sem par. A regra de validação estava correta.
- CP-122 altera a inicial da mensagem para minúscula, preservando o comportamento. Nova CI pendente; build APK ainda não executado. Não fazer merge à `main` até CI verde e sem alertas.


## CP-123 — compilação Android após CI #599

- CI #599: suíte Python aprovada; compilação APK debug falhou com referências Kotlin não resolvidas a `abs`, `cos` e `sin` em `PhaseEditorScreen.kt`.
- CP-123 adiciona imports de `kotlin.math.abs`, `kotlin.math.cos` e `kotlin.math.sin` usados pelo cálculo geométrico do editor.
- Alertas observados no log: depreciação Node.js 20 em `actions/setup-java@v4` e `gradle/actions/setup-gradle@v4`, além de aviso `punycode`. Ainda é necessário eliminar alertas e validar nova CI. Não fazer merge.


## Retomada CI #600 / CP-124 (2026-12-04)

- CI #600 aprovada na branch `fix/ci-560-collective-memory`, SHA `5955b76f276dc68c3ff987d7e15d0849960e2a44`: 647 testes e 14 subtests aprovados; APK debug compilado e publicado (artefato ID 15860829265).
- Ainda havia alertas no log: `setup-java@v4` depreciada, Node.js 20 em setup-java/setup-gradle/upload-artifact e depreciações `punycode`/ `url.parse()`.
- CP-124 atualiza workflow para `actions/setup-java@v6`, `gradle/actions/setup-gradle@v6` e `actions/upload-artifact@v6`. Nenhuma mudança de código do jogo.
- Próximo passo obrigatório: executar workflow Android APK selecionando `fix/ci-560-collective-memory`, depois inspecionar o log completo e confirmar zero falhas e zero warnings. Não integrar à main antes disso.
- PR #15 permanece draft: https://github.com/Kyra2214/NeuralLinkGame/pull/15


## CP-117 — ajuda contextual e documentação navegável (2026-12-04)

- A ajuda contextual do editor foi preservada e detalhada para cada ferramenta da paleta: seleção, células, sensores, pontos A/B, piso, caminho, parede, obstáculos, armadilhas, zonas, chaves, portas, teletransportadores, caixas, inimigos e rotas.
- Os textos distinguem overlays não bloqueantes de entidades físicas e explicam ações importantes, como vínculo recíproco de teletransportadores, seleção temporária de células e aplicação de rota/sensor.
- Criado `docs/INDEX.md`, índice navegável por tarefa e subsistema.
- Reescrito `docs/USER_GUIDE.md` para refletir o fluxo atual do editor Android, playtest, camadas, hierarquia, prefabs e ferramentas CLI; removidas afirmações obsoletas de que o editor por toque não existe.
- README agora aponta para o índice, guia do usuário e guia Android.
- Adicionado contrato em `tests/test_android_ui_contract.py` para exigir ajuda específica em todas as ferramentas.
- Arquivos alterados: `PhaseEditorScreen.kt`, `tests/test_android_ui_contract.py`, `docs/INDEX.md`, `docs/USER_GUIDE.md`, `README.md`, `RESUME_SESSION.md`.
- **Validação:** testes e build ainda não executados nesta etapa; executar o contrato Python focado e a suíte Android/Python compatível antes de marcar a Fase 18 como concluída.
- **Próximo:** revisar o contrato do editor e os documentos de extensão; depois executar a validação final da Fase 18, incluindo testes JUnit/Kotlin e build Android quando o ambiente permitir.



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


## CP-129 — identificar avisos Gradle antes de corrigir (2026-12-04)

- CI #608: SHA `7962ff5f0535d3c5f5d41ffd348e17a1e0b95de2`; 648 testes + 14 subtests passaram, `BUILD SUCCESSFUL`, APK debug publicado (artefato `15879375831`). Check sem annotations.
- Ainda assim, o log de build reportou APIs obsoletas incompatíveis com Gradle 9.0. O aviso resumido não identifica origem.
- Workflow agora usa `--warning-mode all` para expor cada depreciação na próxima CI. Inspecionar o log e corrigir apenas causas demonstradas; não migrar versões de plugins por tentativa.
- PR #15 continua aberto e draft; branch deve permanecer `fix/ci-560-collective-memory`. Não fazer merge até nova CI verde, sem avisos e branch atualizada.


## CP-130 — diagnóstico de avisos CI #610 e correções de toolchain (2026-12-05)

- CI #610 no commit `2a2e148b4d0b719a810aa77a97b0128159cc086a` passou: 648 testes Python + 14 subtests, `BUILD SUCCESSFUL` e APK debug publicado (artefato `15881895884`).
- A leitura do log completo confirmou os avisos restantes: `actions/github-script@v7` ainda usa Node.js 20; `com.chaquo.python.OutputDirTask.run` acessa `Task.project` durante execução; AGP 8.7.3 emite avisos Groovy para `isCrunchPngs`, `isUseProguard` e `isWearAppUnbundled`.
- CP-130 atualiza `actions/github-script` para v8 (Node.js 24) e Chaquopy para 17.2.0. O changelog oficial de Chaquopy 17.1 registra correções de avisos de depreciação para Gradle 10; 17.2 é a versão atual e mantém suporte ao AGP 8.7.3 e Python 3.13.
- Os avisos internos do AGP não foram suprimidos nem mascarados. A atualização do AGP será avaliada separadamente após validar o novo Chaquopy, pois envolve compatibilidade do plugin Android/Kotlin.
- **Validação pendente:** rodar workflow Android APK em PR/dispatch com este HEAD, confirmar 648+ testes, APK debug, ausência do aviso Node 20 e do `Task.project`; registrar se os avisos AGP persistem. Não fazer merge à `main` enquanto houver avisos sem classificação.

## CP-131 — validação da atualização Chaquopy/GitHub Script (2026-12-05)

- `.github/workflows/android-apk.yml`: `actions/github-script@v7` → `@v8`.
- `android/gradle/libs.versions.toml`: Chaquopy `17.0.0` → `17.2.0`.
- Ambos os arquivos foram atualizados na branch `fix/ci-16-python-failures-2026-12-04`; commits individuais já criados pelo GitHub Contents API.
- Nenhum código do jogo, reward, fitness, penalidades ou testes foi alterado. A atualização ainda não foi validada por CI; manter como pendente até execução completa.
