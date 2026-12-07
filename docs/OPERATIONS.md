# Operations

## Estado operacional vigente — 2026-12-06

Referência de runtime: `b82e99b2e3b9fce42c406f96fb9766050867dcd1` (a fotografia documental está sendo reconciliada na branch `audit/phase-3-document-reconciliation-2026-12-06`).

- Última evidência CI disponível: [47541420431](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47541420431), executada sobre o commit `ad11534`, não sobre a referência atual.
- Suíte Python: 662 testes e 14 subtests aprovados em 17,18 s.
- O workflow executou `PYTHONPATH=src python -m pytest -q -rs`, `:app:assembleDebug` e publicação do APK debug.
- O workflow executa `:app:testDebugUnitTest` em modo informativo (`continue-on-error: true`) e publica relatórios quando disponíveis; falhas JUnit/Kotlin não bloqueiam o job. Não executa testes instrumentados, instalação em aparelho, benchmark físico ou build/release assinado.
- Configuração observada: AGP 8.7.3, Kotlin 2.0.21, Chaquopy 17.2.0, Python 3.13, Gradle 8.14.8, Java 17, SDK 35, minSdk 24.
- O version catalog atual é `android/gradle/libs.versions.toml`; referências históricas a Chaquopy 17.0.0 e a builds ainda não validados são registros anteriores, não a configuração atual. Os blocos históricos abaixo não substituem os contratos canônicos de `REGRAS_DO_PROJETO.md`, `docs/STATUS.md` e `docs/DECISIONS.md`.

A matriz de implementação e lacunas por fase está em [STATUS.md](STATUS.md). As seções consolidadas abaixo preservam relatórios operacionais antigos; valores de versão, contagens de CI e estados pendentes nelas são históricos quando divergirem deste resumo vigente. Esta atualização documental não executou novamente a suíte nem o build.


> Documento consolidado. As seções abaixo preservam os documentos que formavam este grupo.


---

## Fonte consolidada: `ANDROID.md`

# Android

> **Atualização — 2026-12-04 (CP-117):** o editor Kotlin/Compose já inclui hierarquia, camadas, grupos, prefabs, desenho de caminhos, edição visual de rotas/sensores, regras de cenário e playtest manual. A ajuda contextual foi detalhada para cada ferramenta e a documentação ganhou um [índice navegável](INDEX.md). O CI #589 (execução 47363133607), disparado pela cobertura de ajuda contextual, está em andamento; não declarar testes ou APK aprovados até o resultado final. Builds debug anteriores passaram, mas não substituem JUnit/Kotlin, instrumentação ou validação física. Não há release publicada. Consulte [AUTOMATED_TESTS.md](OPERATIONS.md), [TEST_RESULTS.md](OPERATIONS.md) e [RESUME_SESSION.md](../RESUME_SESSION.md).

Resumo operacional da Fase 24. Decisão: `docs/DECISIONS.md`.

## Estado
O núcleo Python é embarcado no app via Chaquopy 3.13 e acessado pela fachada JSON `CoreService`. A interface Android Kotlin/Compose já contém galeria de fases, editor visual, laboratório, execução ao vivo e fluxo de experimentos. O CI compila APK debug; a validação em aparelho, JUnit/Kotlin e instrumentação precisam ser acompanhadas separadamente. Termux é um ambiente opcional para validar o núcleo, não o runtime do app.

## Arquitetura alvo
- **Núcleo (Python):** `domain`, `engine`, `evolution`, `persistence`, `lab`, `curriculum`, `cooperation`. Não contém código de interface.
- **Fachada de serviço:** API estável (iniciar/pausar/retomar experimento, ler estado e métricas, snapshots, importar/exportar bundles) com JSON como formato de troca.
- **Interface (Kotlin/Compose):** biblioteca de fases, editor por toque, visualizador de episódio/população, laboratório.
- **Hotspots (Kotlin, condicional):** somente após benchmark em aparelho real e com testes de paridade.

## Restrições do Android
- Processos em segundo plano são suspensos ou encerrados: usar serviço em primeiro plano e retomar do último checkpoint de geração.
- O sistema pode encerrar o app por pressão de memória, independentemente de `ExecutionBudget`.
- Armazenamento: diretório privado do app; importação/exportação de bundles pelo seletor de arquivos do sistema.
- Energia e temperatura: perfis de execução com menos workers e orçamento menor.
- Distribuição futura: APK/AAB assinado com as ABIs selecionadas em `nlgAbis`, acompanhado de SBOM e inventário nativo por ABI. A configuração atual não gera APKs separados por ABI.

## Pendências
Ver Fase 24 em `docs/PROJECT.md`.

## Armazenamento e pacotes portáteis (CP-074)

O projeto permanece em `filesDir/nlg-project`, no armazenamento privado do aplicativo. A aba **Dados** usa `OpenDocument` e `CreateDocument` (Storage Access Framework), sem permissão ampla de armazenamento. Na importação, a ponte copia a URI selecionada para `inbox/`, chama `bundles.verify` e somente então `bundles.import`; o arquivo temporário é removido mesmo em caso de erro. Na exportação, chama `bundles.export` em `exports/`, confere o caminho canônico dentro da raiz privada e copia o arquivo para a URI de destino. O núcleo continua responsável por validar o bundle, caminhos, integridade e colisões; importações não sobrescrevem dados.

**Validação:** código incluído nos APKs debug compilados nos CI #267–#271; o fluxo SAF de importação/exportação ainda não foi testado em dispositivo.

## Release, assinatura e SBOM por ABI (CP-078)

A configuração Gradle seleciona as ABIs empacotadas via `ndk.abiFilters` a partir de `android/gradle.properties` (não gera APKs separados por ABI na configuração atual) e permite assinatura de release por variáveis de ambiente `NLG_RELEASE_STORE_FILE`, `NLG_RELEASE_STORE_PASSWORD`, `NLG_RELEASE_KEY_ALIAS` e `NLG_RELEASE_KEY_PASSWORD`. Nenhum segredo é versionado; o procedimento está em `docs/OPERATIONS.md`. O SBOM aceita `scripts/create_sbom.py --android-gradle` para inventariar plugins/bibliotecas diretos do version catalog e Gradle Wrapper. O build debug já resolveu as dependências Gradle; porém, o gerador SBOM atual ainda não exporta o grafo transitivo nem as versões BOM-managed resolvidas. O inventário de bibliotecas carregadas precisa ser executado por ABI e anexado ao SBOM. **Status:** configuração escrita, sem build de release, assinatura ou SBOM de release executados.

## Benchmark em aparelhos reais (CP-077)

O protocolo reprodutível está em `docs/OPERATIONS.md`: três classes de aparelho, cenários isolados de MLP/sensores/física e geração completa, perfis móveis, execução com tela apagada e recuperação de checkpoint. Exige 3 aquecimentos + 10 medições por cenário, P50/P95, throughput, PSS/RSS, bateria e estado térmico. Nenhum resultado foi coletado nesta etapa; hotspots não devem ser portados antes das medições.

## Perfis adaptativos de recursos móveis (CP-076)

O diálogo de novo experimento oferece **Econômico** (até 8 indivíduos), **Equilibrado** (até 16) e **Desempenho** (até 32). O perfil é convertido no Android para o objeto `ExecutionBudget` enviado em `experiments.create`: `max_workers=1`, `max_population_size`, `max_population_steps`, `max_wall_seconds` e `max_memory_bytes`. O limite de memória parte de PSS atual do processo e acrescenta folga proporcional à memória disponível; não aplica `hard_memory_limit_bytes`/RLIMIT_AS. Battery Saver ou temperatura moderada reduzem um nível; temperatura severa força Econômico. A UI valida a população usando o perfil efetivo. O núcleo persiste os valores no manifesto e aplica os limites por geração tanto em execução rápida quanto ao vivo; se o orçamento for excedido, a geração parcial não é avaliada nem reproduzida. **Status:** integração escrita; os números são heurísticos e exigem benchmark/calibração em aparelho antes de serem considerados definitivos.

## Execução em segundo plano (CP-075)

`ExperimentForegroundService` executa no processo Android como foreground service `specialUse`, com notificação persistente, ação **Parar após geração** e `PARTIAL_WAKE_LOCK` mantido somente durante a execução para evitar suspensão da CPU com a tela apagada. A tela de Experimentos inicia a execução pela ação **Segundo plano**. O serviço envia broadcast interno de estado; a Activity restaura o ID/PID persistido ao voltar, ignora estado antigo após force-stop, e o cartão mostra o estado, bloqueia ações concorrentes e permite **Parar após geração** sem abrir a notificação; erros de orçamento/execução aparecem no Snackbar e deixam uma notificação de falha. O serviço consulta `experiments.status`, reativa sessões restauradas por `experiments.resume` e avança gerações por `experiments.run_generation`; se houver uma geração ao vivo aberta, continua pelo método `experiments.live_step` em lotes de até 500 passos, sem depender da Activity. O núcleo grava o checkpoint de entrada e abre o diário de recuperação antes da geração; ao concluir, grava a próxima população e fecha o diário. Se o processo morrer durante uma geração, a recuperação recomeça do último checkpoint íntegro, sem considerar a geração parcial concluída. O pedido de parada é persistido e aplicado na próxima fronteira de geração.

O manifesto declara `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_SPECIAL_USE`, `POST_NOTIFICATIONS` e `WAKE_LOCK`, com subtipo de uso especial descrito. O app solicita `POST_NOTIFICATIONS` antes de iniciar o serviço; se o usuário negar, o serviço ainda pode executar, mas a notificação pode ficar restrita ao Gerenciador de tarefas. A elegibilidade do subtipo `specialUse` precisa ser verificada em aparelho e na política de distribuição antes de publicar. **Status:** código escrito; build e validação em dispositivo não executados.

## Fachada de serviço (API v1)

`CoreService(project_root).handle(method, params)` devolve `{"ok": true, "result": ...}` ou `{"ok": false, "error": {"type", "message"}}`; `handle_json(texto)` faz o mesmo com JSON, para pontes que só trocam strings (Chaquopy → Kotlin). Métodos: `api.info`, `phases.list|gallery|get|validate|save|create_from_grid`, `bundles.export|verify|import`, `experiments.list|create|run_generation|live_step|live_frame|live_abort|status|history|resume|finish`.

- `phases.save` valida o documento e recusa sobrescrever sem `overwrite=true`; `phases.get` devolve o mesmo JSON versionado do disco, usado pelo editor por toque para reconstruir fases com metadados canônicos.
- Bundles: a interface Android copia o arquivo escolhido no seletor do sistema para `<projeto>/inbox/` e chama `bundles.verify`/`bundles.import` (sem sobrescrita); `bundles.export` grava em `<projeto>/exports/` e a interface o copia para o destino escolhido. `file_name` aceita apenas um nome simples (sem caminhos, sem ponto inicial, sem link simbólico), de modo que a ponte não alcança arquivos fora dessas pastas.

- Uma geração por chamada: o serviço em primeiro plano pode pausar entre gerações e, se o sistema encerrar o app, `experiments.resume` retoma do último checkpoint íntegro (diário de recuperação, depois último checkpoint válido).
- Cada experimento guarda checkpoints e diário em `runs/<experiment_id>/`; ids são validados (sem `../`).
- O orçamento (`budget`) aceita somente campos de `ExecutionBudget`.
- Limitação: não há cancelamento no meio de uma geração; o `ExecutionBudget` limita passos e tempo.

## Fronteira núcleo/interface

`python scripts/check_core_boundaries.py` verifica por AST que não existem pacotes `rendering`/`editor` no núcleo nem importações deles. Não há exceções declaradas.

## Projeto Gradle (`android/`)

Estrutura: `settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`, `gradle/libs.versions.toml` (catálogo de versões), `gradle/wrapper/gradle-wrapper.properties` e o módulo `app/` (Kotlin + Compose, `applicationId com.neurallinkgame.app`).

**Chaquopy (avaliação).** O catálogo atual fixa Chaquopy `17.2.0`, Kotlin `2.0.21` e Python `3.13`. A licença declarada nos POMs do Maven Central é MIT. A verificação completa das condições de uso da documentação, dos componentes redistribuídos pelo runtime e das licenças transitivas permanece aberta no roadmap; esta seção não deve ser interpretada como validação de release.

**Decisões do projeto.**
- Python embarcado 3.13 (`nlgPythonVersion`); o Python do computador de build precisa ter a mesma versão maior.menor (exigência do Chaquopy 17).
- ABIs padrão `arm64-v8a` e `x86_64` (`nlgAbis`); 32-bit fora por padrão.
- O núcleo não tem dependências de terceiros (`dependencies = []`), então não há bloco `pip`.
- A tarefa `syncNlgPython` copia `src/` (somente núcleo Python) para `app/build/nlg-python` e é ligada a `preBuild`.
- Ponte: `CoreBridge.kt` chama `neural_link_game.service.android_entry.handle_json(projeto, json)`; o projeto fica em `filesDir/nlg-project`. A `MainActivity` hospeda a navegação Compose e as telas do laboratório; `CoreBridge` permanece a fronteira de integração com o núcleo.

**Limitações.** O CI já compilou APKs debug com Java 17, Android SDK 35 e Gradle 8.14.8. Isso confirma o build, não a qualidade visual, testes Kotlin/JUnit, instrumentação, instalação ou comportamento em aparelho. Assinatura/release publicada não é prioridade; medições físicas e validação do serviço em primeiro plano continuam pendentes.

## Notas de portabilidade (Termux, Python 3.14.10)

Ao validar o núcleo no Termux:

- `os.link` não existe: a publicação sem sobrescrita usa `persistence/atomic_publish.py` (ver `docs/OPERATIONS.md`).
- `sys.platform` é `android`: o inventário de bibliotecas nativas lê `/proc/self/maps` e os medidores de memória só funcionam nesse valor.
- `/tmp` não permite escrita para o usuário do Termux: gravar relatórios e benchmarks em `~` (ou `$TMPDIR`).
- O plugin `anyio` do ambiente emite aviso de depreciação do pytest 9.2 (`CallSpec2`) e quebra com `-W error`; usar `-p no:anyio` se necessário. Não é do projeto.
- Execução: `PYTHONPATH=src python -m pytest -q` (o `pyproject.toml` não configura `pythonpath`).

## Interface Compose

Camadas da interface Compose em `android/app/src/main/kotlin/com/neurallinkgame/app/`:
`CoreBridge` (JSON) → `NlgRepository` (chamadas tipadas, erros do núcleo viram `CoreException`) → `NlgViewModel` (estado único `UiState`) → telas em `ui/`. `Models.kt` contém os parsers; as chaves lidas são cobertas por `tests/test_android_ui_contract.py`.

- **Fases:** galeria (inclui inválidas, com o erro), pré-visualização somente leitura das entidades sobre a área da fase e resultado de `phases.validate`.
- **Experimentos:** lista, criação (id restrito a letras, números, `_` e `-`; fase, população, semente, passos), executar uma geração por toque, retomar, finalizar, painel da população e do último ciclo. A geração não pode ser cancelada no meio.
- **Laboratório:** gráficos do histórico por geração (pontuação, taxas, diversidade, descobertas), somente leitura.
- **Melhorias:** tema da marca claro/escuro (`ui/NlgTheme.kt`), componentes comuns (`ui/Components.kt`), gráficos com eixos e traço tracejado, mapa da fase com grade/legenda/seleção por toque, barra de população, confirmação ao finalizar, validação de campos na criação, estado preservado na rotação e largura máxima em telas grandes. Informações nunca dependem só de cor (rótulo de texto ou traço). A compilação debug foi demonstrada no CI; JUnit/Kotlin e validação visual em aparelho continuam separados.
- **Editor de grade:** `Nova fase` → tamanho da grade → editor (`ui/PhaseSetupScreen.kt`, `ui/PhaseEditorScreen.kt`, rascunho imutável em `editor/EditorDraft.kt`). A faixa **Hierarquia de entidades** lista os blocos por índice/tipo; tocar em um item seleciona o bloco no canvas e abre suas propriedades no inspetor, respeitando camadas ocultas/bloqueadas. Seleções múltiplas podem ser alinhadas/distribuídas, agrupadas/desagrupadas, duplicadas e giradas como conjunto; os grupos são persistidos por `group_id` no documento de fase. A ferramenta **Caminho** cria segmentos retos contínuos entre centros de células por arraste, inclusive diagonais, com espessura configurável; toque cria um segmento curto. **Parede** desenha retângulos por arraste. Para obstáculos móveis e inimigos, o inspetor oferece **Editar rota visualmente**: toque na grade para acrescentar pontos, revise a prévia e aplique a rota. Para inimigos, **Editar sensor visualmente** mostra o raio de detecção e o cone FOV; arraste no modo Raio ou Campo de visão para ajustar e aplique. **Gatilhos e conexões** abre o construtor visual de condições e ações por entidade; conexões de eventos correspondentes aparecem como linhas tracejadas no canvas. **Testar fase** abre uma sessão manual temporária do rascunho, com executar/pausar, avanço de tick, reinício, controle discreto do agente, inspeção de entidades e objetivos. A biblioteca **Modelos** salva seleções como prefabs do projeto, permite inserir por toque na âncora da grade e excluir com confirmação. A hierarquia de entidades agrupa blocos por grupo expansível; camadas podem ser reordenadas e excluídas com migração dos blocos para Principal. Referências afetadas por exclusão são remapeadas ou sinalizadas no inspetor. Os modelos ficam em `prefabs/` e entram nos backups/NLGBundle. A regra fica no núcleo (`service/grid_phase.py`, método `phases.create_from_grid`): a interface envia nome, tamanho, A, B, camadas e blocos. Cada quadrado mede 1 unidade; toque coloca um bloco do tamanho configurado, arraste desenha um retângulo. A ferramenta “Células” permite selecionar quadrados individualmente por toque (alternando a seleção) ou por arraste retangular, até 10.000 células por seleção; isso é uma seleção temporária de edição, sem alterar a fase. “Objetos” seleciona blocos e também os pontos A/B: pontos podem ser movidos por arraste e excluídos; não podem ser duplicados porque existe somente um ponto de partida e um de chegada. Para blocos, o campo de ângulo aceita graus decimais entre 0° e menos de 360°, com controles de −15°, +15° e zeragem; a geometria rotacionada é considerada na ocupação das células, colisões, caminho e transformação do mundo. O histórico do editor permite desfazer e refazer até 100 snapshots; uma nova edição após desfazer cria um novo ramo e limpa o refazer. O painel de camadas permite criar e selecionar camadas, ocultar/mostrar e bloquear/desbloquear cada uma; blocos guardam `layer_id`, e as propriedades `visible`/`locked` são persistidas em `PhaseLayer`. Camadas ocultas não aparecem nem podem ser selecionadas, apagadas ou editadas; camadas bloqueadas permanecem visíveis, mas protegidas contra edição. A camada Principal também controla os marcadores A/B. Ocultar é somente visual: os blocos continuam participando da colisão e da alcançabilidade; bloquear é uma proteção do editor, não altera a física. O núcleo devolve `reachable=false` quando paredes/obstáculos fecham o caminho entre A e B (o app avisa, mas salva). Também reabre e atualiza fases criadas pelo editor quando `metadata.grid_editor` contém o rascunho canônico; a revisão é incrementada e a identidade da fase é preservada. Fases antigas ou externas sem esse metadado continuam visualizáveis, mas não são reconstruídas por aproximação nem reabertas no editor de grade.


**Validação da Fase 5 — 2026-12-06:** os testes Python direcionados de criação de grade, codec/schema, galeria, persistência, camadas, validação de limites/referências e playtest manual passaram (**124 passed**). Isso valida o núcleo e os contratos de dados, não a renderização ou a interação visual. O ambiente desta revisão não possui Gradle nem `gradlew`; build Android, JUnit/Kotlin, inspeção visual e teste em aparelho permanecem pendentes.
- **Compatibilidade do campo legado `chat_decision`:** `experiments.create`/`resume` ainda aceitam o booleano para restaurar cérebros/checkpoints antigos com a dimensão de rede original. A antiga oferta espacial por chat foi descontinuada: novas mensagens coletivas compartilham resultados/evidências sem vetores de ação ou coordenadas, e mensagens históricas com coordenadas não são entregues aos cérebros. O campo e as entradas/saídas antigas são mantidos por compatibilidade; não representam uma instrução espacial ativa.
- **Indicadores de aprendizado:** `experiments.learning` devolve, por geração e por vida, exploração, repetições, perdas, progresso espacial, fim da vida, conhecimento herdado e descendentes × pais, mais um veredito de tendência (`improving`/`worsening`/`inconclusive`/`insufficient_data`). É somente leitura. O Laboratório o exibe abaixo dos gráficos (`ui/LearningSection.kt`): veredito, métricas do primeiro e do último terço, gráficos, canais de conhecimento e filhos × pais; carrega ao abrir o Laboratório e em “Atualizar”.
- **Política de vida:** `experiments.create` aceita `life_policy` (`max_steps`, `minimum_score`); o serviço aplica a `IndividualLifePolicy` do núcleo a todos os indivíduos de cada geração, grava-a no manifesto e a relê em `experiments.resume`. Sem o parâmetro valem os padrões do núcleo. O diálogo “Novo experimento” envia os dois campos (valores iniciais iguais aos padrões do núcleo) e o cartão exibe a política em uso; o status do serviço devolve `life_policy`.
- **Pendências e limites:** o visualizador dedicado de episódio (trajetória/reprodução) ainda não existe porque a fachada v1 não expõe episódios. Importação/exportação pelo seletor do sistema (CP-074) e serviço em primeiro plano (CP-075) têm implementação descrita acima, mas precisam de validação em aparelho. O editor por toque e o playtest manual estão implementados; não os confundir com validação física concluída.

## Visão ao vivo

- Fluxo: “Iniciar” (ou “Continuar”) no cartão do experimento abre `LiveScreen`. O `NlgViewModel` chama `experiments.live_step` em laço (1 rodada por chamada nas velocidades Lento e 1 rodada; 5 e 25 nas rápidas), aplica cada quadro no `LiveWorld` (trilhas, quadrados pisados, entidades encontradas) e acrescenta as linhas do chat.
- Pausar não cancela a chamada em andamento: o quadro precisa ser aplicado para a trilha não ter buracos. Sair da tela mantém a geração no núcleo; ao voltar, `experiments.live_frame` devolve as trilhas completas e o chat recente.
- Entidades “encontradas” são calculadas na interface (alcance de 4 quadrados a partir de qualquer ponto da trilha); o núcleo não envia o que cada cérebro “enxerga”.
- Se o processo for encerrado no meio, `experiments.resume` volta ao início da geração (checkpoint de fronteira).

- **Obstáculos móveis no editor:** a biblioteca permite selecionar `moving_obstacle`; depois de posicionar e selecionar o bloco, informe a rota como `coluna,linha; coluna,linha` (centros de células, coordenadas a partir de 1), velocidade e opção de ciclo. A rota é desenhada no canvas, convertida para coordenadas do mundo e validada contra os limites seguros do corpo antes de salvar. O núcleo cria `PatrolPath`/`PatrolBehavior` e o motor físico integra o movimento.

- **Propriedades de armadilhas e zonas:** ao selecionar `trap` ou `damage_zone`, é possível editar raio, dano, acionamento por contato/proximidade/temporizado, alcance e atraso em segundos. `safe_zone` permite editar o raio. Os valores são persistidos no rascunho, enviados ao núcleo e carregados como `TrapState`/`CircularZone`; o raio personalizado também controla hit-test e desenho.

- **Inimigos no editor:** `enemy` agora pode ser inserido como entidade circular e configurado como patrulha, perseguição ou guarda. Patrulha usa rota; perseguição exige ID de alvo; guarda exige alvo e objeto protegido. Também são editáveis raio, velocidade, alcance de detecção, campo de visão, raio de guarda e objetivo. IDs aceitos incluem `start`, `goal`, `block-0001` e `$agent`; o loader resolve `$agent` para o indivíduo criado quando `spawn_individual` está ativo. Rotas são desenhadas no canvas e validadas dentro dos limites seguros.


**Validação da Fase 7 — 2026-12-06:** os testes Python direcionados de entidades, separação do indivíduo neural, estados, ações, regras, condições, objetivos compartilhados, patrulha, perseguição, guarda e ciclo de objetivos passaram (**83 passed**). Isso valida o núcleo, não a experiência visual. A perseguição não possui oclusão/raycast; patrulha e guarda são cinemáticas; não há sistema de combate; build/JUnit Kotlin e aparelho permanecem pendentes.

**Validação da Fase 8 — 2026-12-06:** os testes Python direcionados de grafo de objetivos, condições, dependências, objetivos compartilhados, eventos, validação, interações e sessão manual passaram (**135 passed**). Isso valida o runtime e os contratos do núcleo, não o editor visual de nós. O painel atual trabalha com JSON estruturado; build/JUnit Kotlin, inspeção visual completa do grafo e aparelho permanecem pendentes.

**Validação da Fase 9 — 2026-12-06:** os testes Python direcionados de mapas de referência, validação de fases, sessão manual, controlador aleatório, execução headless, limites de episódio, reinício, trajetórias, eventos e replay passaram (**170 passed, 5 subtests passed**). Isso valida a infraestrutura do ambiente, não aprendizagem A→B nem a experiência visual. Interface manual por toque, build/JUnit Kotlin, inspeção visual e aparelho permanecem pendentes.

**Validação da Fase 10 — 2026-12-06:** os testes Python direcionados de sensores direcionais e de borda, geometria de raios, observação, normalização, máscaras, layout sensorial, planejamento e integração com episódios/memória passaram (**156 passed, 5 subtests passed**). Isso valida o contrato de percepção no núcleo, não o overlay visual. Desenho de raios/alcances, playtest manual sem `SensorSuite`, build/JUnit Kotlin e aparelho permanecem pendentes.

- **Pares de teletransportadores:** no painel do teletransportador, selecione diretamente o ID do outro bloco (`block-0002`, por exemplo). O editor grava referências recíprocas e permite desvincular o par. O campo legado `pair_id` continua disponível para compatibilidade; destinos automáticos por ordem permanecem como fallback para teletransportadores sem vínculo explícito.

- **Caminhos com espessura contínua:** selecione `path` e ajuste a espessura em unidades do mundo (por exemplo, 0,25 ou 0,5). O editor preserva o comprimento e orientação do trecho, desenha a faixa com a espessura real, salva o valor no rascunho canônico e valida os limites físicos. `path` e `floor` continuam sendo overlays não bloqueantes para a navegação.

- **Estilo de piso e caminho:** `floor` e `path` aceitam cor hexadecimal `#RRGGBB`, editável no painel e renderizada no canvas. `path` mantém também a espessura contínua. Cores inválidas são recusadas pelo editor e pela validação semântica.

- **Paleta visual integrada (CP-089):** a seleção de ferramentas fica em uma faixa flutuante sobre a parte inferior do canvas, com rolagem horizontal e seleção direta. Cada ferramenta de elemento usa forma e cor de preview do catálogo declarativo; a Biblioteca continua disponível para consultar propriedades, mas não é necessária para selecionar uma ferramenta.


**Validação da Fase 6 — 2026-12-06:** os testes Python direcionados de catálogo declarativo, API `elements.catalog`, criação/conversão, camadas, validação semântica, referências, comportamentos de cenário, armadilhas e segurança populacional passaram (**143 passed**). Isso valida o núcleo e os contratos de dados, não a integração visual Android. Build, JUnit/Kotlin, inspeção da paleta/editor e teste em aparelho permanecem pendentes.


**Gradle do projeto:** o workflow e o Wrapper usam Gradle 8.14.8, com SHA-256 fixado em `gradle-wrapper.properties`. O AGP 8.7.3 exige no mínimo Gradle 8.9; a atualização permanece na linha 8.x.


**CI e cache Gradle:** a CI baixa a distribuição oficial Gradle 8.14.8, valida seu SHA-256 antes de executar e usa `gradle` no build. O cache de dependências é gerenciado por `actions/setup-java`. Não usamos `gradle/actions/setup-gradle`, cuja anotação de versão fora de data é emitida mesmo quando o resumo está desativado.


## Diagnóstico de depreciações Gradle (CP-129)

A tarefa `:app:assembleDebug` é executada com `--warning-mode all` para identificar a origem e a localização de cada uso de API Gradle obsoleta. O aviso agregado de incompatibilidade com Gradle 9.0 não identifica sozinho o plugin ou script responsável; não se deve atualizar AGP, Kotlin ou Chaquopy por tentativa. A correção deve ser baseada nas mensagens detalhadas do build e validada por nova CI.

---

## Fonte consolidada: `ANDROID_BENCHMARK_PROTOCOL.md`

# Protocolo de benchmark Android NeuralLinkGame

**Estado:** protocolo preparado; nenhuma medição executada.
**Data:** 2026-12-02
**Dependência:** CP-076 (perfis adaptativos de recursos móveis).
**Regra:** não alterar algoritmos nem portar hotspots antes de obter medições reproduzíveis em aparelhos reais.

## 1. Matriz mínima de aparelhos

Executar em pelo menos três classes físicas, sempre anotando modelo/SoC e versão Android:

| Classe | RAM física | Objetivo |
|---|---:|---|
| Entrada | 4 GB ou menor | verificar limites conservadores e estabilidade |
| Intermediário | 6–8 GB | calibrar perfil Equilibrado |
| Alto desempenho | 12 GB ou mais | identificar teto útil sem aquecimento excessivo |

Registrar também ABI, versão do app/commit, nível de API, estado da bateria, Battery Saver, espaço livre, temperatura térmica reportada pelo Android e se a tela está ligada ou apagada.

## 2. Cenários controlados

Usar a mesma fase versionada, mesma revisão, mesma semente e mesma configuração de simulação entre comparações. Não misturar resultados de fases com geometrias diferentes.

1. **MLP:** propagações forward repetidas com a mesma arquitetura e vetor de entrada; medir latência por chamada e throughput.
2. **Sensores/raios:** mesma posição, orientação, quantidade de raios e conjunto de obstáculos; medir tempo de observação por tick.
3. **Física/colisões:** mesma população, entidades e cenário; medir tempo por passo físico e custo de resolução de contatos.
4. **Geração completa:** executar população e fase idênticas, com os perfis Econômico, Equilibrado e Desempenho; medir duração total, passos da população, indivíduos/segundo e memória de pico.
5. **Segundo plano:** repetir uma geração com tela apagada e serviço foreground ativo; observar wake lock, notificação, consumo de bateria e estado térmico.
6. **Recuperação:** encerrar o processo durante uma geração e confirmar que a retomada começa no último checkpoint íntegro, sem contar a geração parcial como concluída.

## 3. Procedimento

- Fazer 3 execuções de aquecimento não contabilizadas por cenário.
- Fazer pelo menos 10 execuções medidas, sem alterar a semente/fase/configuração entre comparações.
- Alternar a ordem dos perfis para reduzir viés por temperatura acumulada.
- Deixar o aparelho retornar a uma condição térmica estável entre lotes.
- Não executar carregando em um lote e desconectado no outro; registrar a condição e manter igual.
- Registrar P50, P95, mínimo e máximo de latência; duração de geração; throughput; PSS/RSS disponível; limite de memória aplicado; temperatura térmica antes/depois; variação de bateria.
- Anotar falhas, orçamento excedido, ANR, encerramento pelo sistema e recuperação.

## 4. Critérios para escolher hotspots

Um hotspot só pode ser candidato a Kotlin quando:

- aparecer de forma consistente no P95 em mais de uma execução;
- representar parcela material do tempo total (meta inicial: pelo menos 15%);
- não for dominado por I/O, serialização, persistência ou espera do sistema;
- houver benchmark isolado e benchmark ponta a ponta;
- for possível definir paridade numérica, determinismo por seed e contrato de fallback Python.

Prioridade de medição: forward da MLP, sensores/raios, física/colisões e ciclo completo da geração. Não presumir que a MLP seja o gargalo antes de medir.

## 5. Segurança e aceitação

- Nenhum cenário pode ultrapassar silenciosamente o ExecutionBudget; exceder um limite deve impedir avaliação/reprodução parcial.
- Não aceitar ANR, corrupção de fase/experimento, perda do último checkpoint íntegro ou duplicação de geração.
- Não aceitar estado térmico severo sustentado como comportamento normal do perfil Desempenho.
- O serviço deve liberar o PARTIAL_WAKE_LOCK ao terminar/parar.
- Validar a recuperação com tela apagada e após encerramento do processo, distinguindo encerramento pelo sistema de force-stop explícito do usuário.
- Os perfis só deixam de ser heurísticos depois de calibração nas três classes de aparelho.

## 6. Planilha de evidências por execução

Registrar uma linha por cenário/perfil/aparelho com:

- aparelho, SoC, RAM, ABI, Android/API e commit;
- cenário, fase/revisão, seed, população, passos por episódio e perfil efetivo;
- max_workers, max_population_steps, max_wall_seconds, max_memory_bytes;
- P50/P95 de latência, duração de geração, passos e indivíduos/segundo;
- PSS/RSS inicial/final/pico, temperatura térmica inicial/final e bateria inicial/final;
- status, stop_reason, orçamento excedido, checkpoint restaurado e observações.

**Nenhuma linha de resultado foi preenchida nesta auditoria:** não há acesso a um aparelho físico de benchmark nesta etapa.

---

## Fonte consolidada: `ANDROID_RELEASE.md`

# Release Android: assinatura, ABIs e evidências

**Estado:** configuração preparada; nenhum APK/AAB de release foi compilado ou assinado.

## Assinatura

O build de release lê somente estas variáveis de ambiente:

- NLG_RELEASE_STORE_FILE
- NLG_RELEASE_STORE_PASSWORD
- NLG_RELEASE_KEY_ALIAS
- NLG_RELEASE_KEY_PASSWORD

Configure as quatro variáveis no ambiente local protegido ou como secrets do pipeline. Se somente parte delas estiver presente, a configuração Gradle falha. Não salve keystore, senha ou alias secreto em git, gradle.properties, local.properties ou documentação.

A keystore deve ser criada e custodiada pelo responsável pela publicação. O projeto não gera nem inventa uma chave de assinatura. Faça backup offline e mantenha a chave de upload separada de credenciais de serviço.

## Artefatos

ABIs selecionadas em `android/gradle.properties`: `arm64-v8a` e `x86_64`. A propriedade `nlgAbis` alimenta `ndk.abiFilters` em `defaultConfig`.

- APK: `gradle :app:assembleRelease` gera um APK com as ABIs selecionadas, não APKs separados por ABI na configuração atual.
- Android App Bundle: executar gradle :app:bundleRelease a partir da pasta android, usando Gradle 8.9.
- O repositório contém gradle-wrapper.properties, mas ainda não inclui gradlew/gradlew.bat e gradle-wrapper.jar; usar instalação Gradle 8.9 ou concluir o wrapper antes de depender de ./gradlew.
- Para alterar ABIs, usar -PnlgAbis=arm64-v8a,x86_64 ou a lista autorizada para a distribuição.

**Importante:** o bloco Gradle `splits { abi { ... } }` foi removido em 2026-12-03 porque conflitava com o requisito `ndk.abiFilters` do Chaquopy. A configuração atual compila/empacota as ABIs listadas em `nlgAbis` no APK; o AAB pode ser otimizado pelo mecanismo de entrega do Android App Bundle. Não afirmar que APKs separados por ABI estão configurados até que isso seja reintroduzido e validado sem conflito.

## Verificação obrigatória de release

1. Confirmar que a assinatura está presente e válida com apksigner verify --verbose --print-certs.
2. Validar o AAB com bundletool validate.
3. Registrar SHA-256 de cada artefato e associar ao commit.
4. Gerar SBOM SPDX com python scripts/create_sbom.py --android-gradle e inventário nativo por ABI usando scripts/inventory_native_libraries.py; combinar os JSON com --native-inventory repetido.
5. Confirmar manualmente licenças e avisos de componentes observados em cada ABI; não converter NOASSERTION em licença presumida.
6. Instalar APKs em aparelhos correspondentes e validar inicialização, armazenamento, serviço foreground e recuperação de checkpoint.

## Segurança

- Não versionar keystore nem credenciais.
- Não distribuir APK unsigned como release.
- A assinatura de upload deve permanecer estável entre atualizações da mesma aplicação.
- O pacote de release deve incluir avisos de licenças e SBOM correspondente aos binários exatos.
- A build de debug anterior não é evidência de release assinada.

**Pendências:** fornecer/configurar keystore no ambiente do publicador, executar Gradle, validar assinatura, produzir APK/AAB com as ABIs selecionadas e verificar a distribuição efetiva, inventariar bibliotecas realmente empacotadas e validar em aparelhos.

---

## Fonte consolidada: `AUTOMATED_TESTS.md`

# Testes automatizados do NeuralLinkGame

**Atualizado:** 2026-12-03
**Branch de referência:** `main`
**Fontes de execução:** GitHub Actions, workflows `.github/workflows/android-apk.yml` e `.github/workflows/learning-benchmark.yml`

Este documento explica o que a suíte verifica, o que foi efetivamente aprovado e o que continua fora do alcance dos testes. Ele é o índice de leitura dos testes; os detalhes históricos de cada execução permanecem em [TEST_RESULTS.md](OPERATIONS.md) e nas auditorias específicas.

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

- [Histórico de resultados](OPERATIONS.md)
- [Auditoria da regressão multi-geração](AUDITS.md)
- [Auditoria de elitismo e benchmark](AUDITS.md)
- [Auditoria dos skips e warning](AUDITS.md)
- [Auditoria da sincronização documental](AUDITS.md)
- [Protocolo de benchmark Android](OPERATIONS.md)
- [Retomada da sessão](../RESUME_SESSION.md)
- [Workflow de CI](../.github/workflows/android-apk.yml)


## 10. Benchmark multi-seed de aprendizagem

Foi adicionado `src/neural_link_game/lab/evolution_benchmark.py`, com teste em `tests/test_evolution_benchmark.py`. O harness executa populações neurais por várias gerações em seeds independentes e compara episódios de controle usando `RandomController`, com o mesmo mapa e horizonte. O controle não recebe posição do objetivo nem trajetória. O relatório registra taxa de sucesso, score e progresso espacial para o controle, além das métricas por geração e tendências já fornecidas pelo analisador.

O teste automatizado usa uma configuração pequena para validar integração e formato do relatório. **Ele não é o benchmark de referência e não comprova aprendizagem.** O experimento completo ainda precisa ser executado e analisado. Instruções, parâmetros e limitações: [LEARNING_BENCHMARK.md](OPERATIONS.md).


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


## 14. Capacidades cognitivas sempre ativas

Curiosidade e observação de novidade fazem parte do comportamento padrão do executor A→B. Não há parâmetro CLI para desligar curiosidade, memória, exploração ou outras capacidades cognitivas. A instrumentação registra métricas e resultados, mas não oferece interruptores para desativar capacidades do agente.

A comparação de aprendizagem deve observar o comportamento natural do sistema ao longo das gerações e em cenários diferentes, sem criar uma variante artificial com capacidades desligadas. O arquivo `CuriosityArchive` permanece integrado e é observado a cada transição da experiência.

O commit `0cfa8d5` removeu a opção temporária `--curiosity/--no-curiosity`; o commit `f5bb781` alinhou o teste de metadados ao contrato sem esse campo. A validação do CI para esses commits está em andamento ou será registrada após conclusão.

---

## Fonte consolidada: `TEST_RESULTS.md`

## 2026-12-04 — auditoria e atualização do runtime do CI (CP-118)

- PR de validação: [#15](https://github.com/Kyra2214/NeuralLinkGame/pull/15), branch `fix/ci-560-collective-memory`.
- Linha de base do PR no commit `78e70175bb2bbc229d48d811ff539f172face86d`: 633 testes aprovados, 14 falhas e 14 subtests aprovados. A suíte falhou antes das etapas Android.
- O log apontou aviso de depreciação Node.js 20 em `actions/checkout@v4` e `actions/setup-python@v5`.
- Atualização para checkout v7 e setup-python v7 no commit `d844bfe11b6f8c4db4588a07b73b92636c973b62`.
- CI #591 disparado para esse commit; resultado ainda não validado neste registro.
- Auditoria e agrupamento das falhas: [AUDIT_CI_REPAIR_2026-12-04.md](AUDITS.md).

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


> **Estado atual em 2026-12-03:** o resultado de código mais recente confirmado é o CI #273. Consulte [AUTOMATED_TESTS.md](OPERATIONS.md) para entender a cobertura e os limites dos workflows.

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

Os resultados detalhados e as limitações estão em [AUDIT_MULTI_GENERATION_REGRESSION_2026-12-03.md](AUDITS.md).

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

As 11 falhas estão detalhadas em [AUDIT_CI_REPAIR_2026-12-04.md](AUDITS.md). Não houve alterações em reward, fitness ou penalidades e nenhum teste foi desativado.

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

---

## Fonte consolidada: `PERFORMANCE.md`

# Desempenho e perfil de sensores

## Objetivo

Melhorar o custo por passo de simulação sem alterar a semântica da simulação. Otimizações não podem reduzir silenciosamente quantidade de raios, alcance, campo de visão, precisão geométrica, frequência de observação ou determinismo.

## Protocolo de benchmark no Termux

Após sincronizar a branch principal, executar os comandos da seção de validação abaixo. Os JSONs são artefatos locais de comparação e podem ser anexados ao relatório de teste.

## Critérios de aceitação

- Suíte completa sem regressões.
- Testes de sensores cobrindo círculos, zonas, retângulos, rotação/escala, origem dentro do colisor, empate e ausência de colisão.
- Saídas de leitura e rastreamento preservadas para cenários determinísticos equivalentes.
- Ganho medido em mais de uma fase, sem reduzir precisão ou carga de trabalho.
- Relatório registra ambiente, comandos, resultados e commit testado.

## Validação de referência

```bash
export PYTHONPATH=src
python -m pytest -q
python -m neural_link_game.lab.episode_benchmarks --phase simple --individuals 20 --steps 300 --output ~/bench_simple.json
python -m neural_link_game.lab.episode_benchmarks --phase alternative --individuals 20 --steps 300 --output ~/bench_alternative.json
python -m neural_link_game.lab.episode_benchmarks --phase exploration --individuals 20 --steps 300 --output ~/bench_exploration.json
python -m neural_link_game.lab.episode_benchmarks --phase compound --individuals 20 --steps 300 --output ~/bench_compound.json
```


## Prioridade atual

Após a repetição do benchmark `alternative` (1,403 ms/passo, mediana de três rodadas), a regressão medida anteriormente não foi reproduzida. A segunda otimização do RaySensor permanece mantida. **Novas micro-otimizações do RaySensor ficam pausadas temporariamente**: o desempenho atual é suficiente para avançar na arquitetura e não há gargalo comprovado que justifique sacrificar tempo de desenvolvimento funcional.

A prioridade passa a ser aumentar a quantidade de experiência executada por segundo de tempo real:

- controle explícito da velocidade de execução por quantidade de ticks lógicos;
- passo temporal fixo preservado, sem aumentar o delta para "acelerar";
- renderização desacoplada da frequência de simulação;
- execução headless sem inicializar UI ou recursos gráficos;
- medição de throughput, população simultânea, memória e impacto da renderização.

O relógio fixo, o runner, o headless e a separação de pacotes já aparecem na implementação/documentação; não serão considerados concluídos apenas por existirem. O próximo trabalho é auditar sua integração e validar os contratos. Otimizações de sensores, física ou rede serão retomadas quando benchmarks de carga completa apontarem um limite concreto. Decisão detalhada: [ADR-013](DECISIONS.md).

## Armazenamento (SQLite) por rodada

A memória coletiva mantém uma conexão persistente por arquivo, usa `synchronous=NORMAL` e agrupa as gravações de cada rodada numa transação (`WorldKnowledgeMemory.round()`). Contadores: `WorldKnowledgeMemory.stats()` e o campo `storage` do quadro ao vivo. Medição no aparelho, com carga sintética declarada:

```bash
export PYTHONPATH=src
python -m neural_link_game.lab.storage_benchmark --individuals 20 --rounds 300 --repeat 3 --directory <pasta do app> --output ~/bench_storage.json
```

Ressalva: com `synchronous=NORMAL` em WAL, um desligamento abrupto do aparelho pode perder as últimas transações confirmadas, sem corromper o banco.

---

## Fonte consolidada: `HARDWARE_REQUIREMENTS.md`

# Requisitos de hardware e limites operacionais

## Requisitos conhecidos

- Python 3.11 ou superior, conforme pyproject.toml.
- Dependências externas obrigatórias: nenhuma na configuração atual do pacote.
- SQLite é fornecido pela biblioteca padrão do Python.

## Perfil mínimo provisório para desenvolvimento

Os valores abaixo são recomendações conservadoras para abrir o projeto, editar fases e executar experimentos pequenos. Não são requisitos medidos nem promessa de desempenho:

- CPU ARM64 moderna, com 2 núcleos disponíveis.
- 4 GB de RAM disponíveis para o sistema e aplicação.
- 1 GB de espaço livre para o app e pequenos artefatos.
- Android 7.0 (API 24) ou superior, com ABI arm64-v8a ou x86_64 (Chaquopy 17).

## Perfil recomendado provisório para laboratório

Para populações maiores, traces neurais por tick e experimentos longos:

- 4 ou mais núcleos disponíveis.
- 8 a 16 GB de RAM.
- Armazenamento com espaço dimensionado pela retenção dos episódios e snapshots.
- Armazenamento separado para backups.

Esses valores são orientação inicial. Não usar esta seção como especificação de produção. Existe uma única medição de física em aparelho Android (ver "Medições registradas"); não há ainda benchmarks de RAM, renderização, rede neural, sensores nem volume de dados.

## Medições registradas

Aparelho do desenvolvedor (modelo não registrado), Termux, Python 3.14.10. Comando: `python -m neural_link_game.lab.benchmarks --entities 200 --steps 300`.

| Versão | Tempo por passo (física) |
| --- | --- |
| Fase estreita só com candidatos do broadphase | 7,4 ms (2,22 s em 300 passos) |

Escopo e limites: 200 agentes circulares parados, em grade com espaçamento de 3,0 e raio de colisão de 0,45; sem paredes, retângulos, limites do mundo ou zonas; 0 pares candidatos de 19.900 possíveis no último passo, portanto sem resolução de contatos. Mede só `PhysicsSystem.update`: não inclui rede neural, sensores, objetivos, memória, evolução nem renderização. Uma execução por versão, sem controle de temperatura ou de carga do aparelho. Serve para comparar versões do código, não como desempenho de jogo.

## Limites e controle

ExecutionBudget permite configurar max_population_steps, max_wall_seconds, max_workers, max_population_size, max_entities_per_world e max_memory_bytes por execução. O limite de memória é amostrado antes e depois de cada tick da população: o RSS é lido de /proc (kernel do Android). Ao exceder, a geração parcial não é avaliada nem reproduzida. Esse mecanismo é um teto operacional amostrado, não um limite rígido do sistema operacional: alocações transitórias dentro de um tick podem ultrapassar o valor antes da próxima amostragem. Ambientes sem medidor suportado recusam executar com max_memory_bytes configurado.

`hard_memory_limit_bytes` aplica um limite rígido pelo sistema operacional (`core/hard_memory_limit.py`), complementar ao teto amostrado: no Android usa `RLIMIT_AS`, que limita o espaço de endereçamento **virtual** (não o RSS), exige valor acima da memória virtual atual do processo e é restaurado ao fim da execução; fora do Android a aplicação é recusada com `HardMemoryLimitUnavailable`. Alocações recusadas chegam como `MemoryError`; o `PopulationRunner` encerra a geração com `stop_reason="hard_memory_limit"`, sem avaliá-la nem reproduzi-la. Por limitar espaço virtual, o valor deve ter folga (threads, mmaps, bibliotecas). A efetividade em aparelho Android não foi medida. O sistema também pode encerrar o app por pressão de memória, independentemente deste limite. Os dados brutos não são removidos por política automática; o usuário mantém controle sobre retenção e backup.

## Plano de medição

A validação final deverá repetir a medição acima com agentes em movimento e executar neural_link_game.lab.benchmarks (física) e neural_link_game.lab.episode_benchmarks (episódio completo) em aparelho Android e registrar:
- CPU, RAM máxima e tempo por geração em populações pequenas, médias e grandes (`neural_link_game.lab.episode_benchmarks` mede sensores + rede neural + motor por indivíduo; resultados em aparelho ainda não registrados);
- custo da broad phase e quantidade de pares candidatos;
- custo de renderização por quantidade de entidades;
- tamanho por episódio, geração, trace e snapshot;
- duração de backup e auditoria em bancos pequenos e grandes;
- comportamento ao atingir limites e ao restaurar um checkpoint.

---

## Fonte consolidada: `DATA_INTEGRITY_BACKUP.md`

# Integridade, backup e restauração

## Escopo da primeira entrega da Fase 21

- JsonIntegrityScanner percorre JSONs de fases, gerações, conhecimento e experimentos, reportando arquivos ilegíveis, sintaxe inválida e valores não finitos; fases são também decodificadas e submetidas ao PhaseValidator.
- Bancos SQLite encontrados nas áreas monitoradas são abertos em modo somente leitura e verificados com PRAGMA integrity_check e foreign_key_check. A varredura é somente leitura: nunca remove ou repara arquivos automaticamente.
- ProjectBackup cria um ZIP portátil com manifesto e SHA-256 por arquivo, preservando diretórios de fases, gerações, conhecimento e experimentos.
- ProjectBackup.inspect valida tipo/schema, lista completa, caminhos, tamanhos e checksums antes de qualquer restauração.
- ProjectBackup.restore prepara os arquivos em staging e recusa sobrescrever arquivos existentes por padrão. A opção overwrite=True exige decisão explícita do chamador.
- O backup rejeita symlinks e caminhos absolutos/traversal.

## Uso

```python
from neural_link_game.persistence.backup import ProjectBackup
from neural_link_game.persistence.integrity import JsonIntegrityScanner

backup = ProjectBackup("./meu-projeto")
backup.create("./backups/antes-do-experimento.nlgbak")

report = JsonIntegrityScanner("./meu-projeto").scan()
if not report.is_valid:
    for issue in report.issues:
        print(issue.path, issue.code, issue.message)

# Primeiro inspecione o backup. A restauração não sobrescreve por padrão.
backup.inspect("./backups/antes-do-experimento.nlgbak")
backup.restore("./backups/antes-do-experimento.nlgbak")
```

## Limites conhecidos

- O scanner cobre JSONs e integridade estrutural SQLite; a validação semântica do banco de conhecimento (regras de descoberta, evidências e recompensas) ainda precisa de verificadores de domínio específicos. Arquivos binários do laboratório precisam de verificadores próprios.
- Backup é acionado explicitamente pela API; agendamento automático e política de retenção ficam para submódulos posteriores.
- Não foi executado teste, benchmark ou restauração real nesta etapa. Os testes foram escritos e ficam reservados para a validação final.
- O scanner identifica integridade sintática e valores JSON não finitos, mas não substitui validação semântica específica de fase, checkpoint ou conhecimento.


## Recuperação de gerações interrompidas

EvolutionCoordinator aceita RunRecoveryJournal opcional. Com um repositório de checkpoints configurado, grava a fronteira de geração antes de iniciar o lote, registra falhas capturadas durante a execução e avança o ponteiro somente depois de salvar o checkpoint da geração seguinte. Se o processo for encerrado abruptamente, o diário permanece com status running e aponta para o checkpoint anterior à execução.

Na retomada, configure o mesmo diário no coordenador e chame restore_interrupted_run(phase). A restauração utiliza a verificação SHA-256 do FileGenerationCheckpointRepository e exige a mesma fase e revisão. A retomada recomeça da fronteira da geração, não do tick exato de cada indivíduo. Isso evita fingir que existe checkpoint intraepisódio quando ele ainda não foi implementado.

O diário registra falhas e exceções da execução do lote. Falhas posteriores ao lote deixam a execução marcada como running, permitindo a mesma retomada conservadora a partir da fronteira íntegra.


## Orçamento e recuperação de execução

ExecutionBudget permite limitar passos de população, tempo de parede, quantidade de workers e memória residente amostrada. O limite de memória é verificado antes/depois de cada tick; ao exceder, a geração parcial não é avaliada nem reproduzida. Ao atingir o limite antes de todos os episódios terminarem, o coordenador interrompe a geração com TimeoutError e não avalia nem reproduz uma população parcial. Com RunRecoveryJournal configurado, a falha fica registrada e a geração pode ser reiniciada a partir do checkpoint de fronteira. O teto de memória é operacional e amostrado, não uma quota rígida do kernel; alocações transitórias dentro de um tick podem ultrapassar o limite antes da verificação seguinte.

## Broad phase de colisões

PhysicsSystem calcula AABBs dos círculos e retângulos e usa sweep-and-prune no eixo X, filtrando sobreposição no eixo Y. Somente pares candidatos seguem para os resolvedores geométricos já existentes. last_candidate_pairs e last_possible_pairs ficam disponíveis para instrumentação. A correção geométrica permanece na narrow phase.

A validação direcionada da Fase 4 executada em 2026-12-06 aprovou 50 testes de movimento, colisões, geometria, limites, broad phase e cenários de interação. Os cenários preparados de círculo-círculo, círculo-parede, limites do mundo e zona de perigo também passaram diretamente. Isso não substitui medições de desempenho, comparação com algoritmo anterior, inspeção visual ou validação em aparelho; esses itens permanecem reservados à validação final.


## Auditoria lógica da memória coletiva

CollectiveMemoryIntegrityAuditor verifica o schema versionado, integridade SQLite, referências, hashes de contexto/registro e hashes das evidências. JsonIntegrityScanner delega a auditoria lógica quando identifica as tabelas da memória coletiva. Toda a leitura ocorre em modo somente leitura; nenhuma descoberta, evidência, validação ou recompensa é reparada ou descartada automaticamente.

## Hardware

Consultar [Requisitos de hardware](OPERATIONS.md). Os perfis são provisórios e explicitamente não medidos. A validação final deverá preencher os benchmarks antes de qualquer recomendação de produção.


## Harness de benchmark

O módulo neural_link_game.lab.benchmarks (núcleo, sem interface) mede o custo da física com populações sintéticas. O comando deve ser executado somente na etapa final de validação, por exemplo:

```bash
# física (núcleo):
python -m neural_link_game.lab.benchmarks --entities 100 --steps 300 --output benchmarks/physics.json
```

Não há resultados publicados ainda.


## Migração de documentos versionados

O módulo `neural_link_game.persistence.migrations` oferece migração explícita para:
- checkpoint de geração schema 1 para schema 2, incluindo digest SHA-256 do payload;
- snapshot individual schema 1 para schema 2, preservando o corpo circular legado e adicionando defaults do envelope atual.

Exemplo, sempre gravando em um novo destino:

```bash
python -m neural_link_game.persistence.migrations generations/legacy.json generations/migrated.json
```

A origem nunca é alterada. O destino existente é recusado. Schemas desconhecidos não são inferidos. A migração SQLite da memória coletiva schema 1→2 ocorre na inicialização do repositório, dentro de transação, adicionando claims de recompensa sem apagar descobertas/evidências. A migração SQLite ainda deve ser precedida por backup do banco. Outros formatos só devem ganhar migradores quando existir regra semântica e fixture legada representativa.


## Limites de armazenamento de backup

ProjectBackup aceita `max_file_bytes` e `max_total_bytes` (padrões de 512 MiB por arquivo e 2 GiB por backup). Os limites são conferidos antes da leitura e novamente sobre os snapshots produzidos, além de serem aplicados durante a inspeção do ZIP antes de extrair conteúdo. Entradas simbólicas no ZIP e staging simbólico são recusados. Esses limites protegem o armazenamento/extração, não representam um limite de RAM do processo.


## Integridade de artefatos binários

O módulo `neural_link_game.persistence.binary_integrity` cria e verifica manifestos SHA-256 para arquivos binários selecionados explicitamente. O verificador é somente leitura; não tenta reparar, substituir ou apagar artefatos.

Crie um manifesto informando cada caminho relativo ao projeto:

```bash
nlg binary-manifest --project-dir ./meu-projeto \
  --file assets/model.bin --file assets/brand.png
```

O manifesto padrão é salvo em `.neural_link_game/binary-manifest.json`. Para verificar:

```bash
nlg verify-binaries --project-dir ./meu-projeto
```

Também é possível informar `--output` e `--manifest`. Os caminhos precisam permanecer dentro do projeto; links simbólicos, traversal, arquivos ausentes, tamanho divergente e SHA-256 divergente são recusados/reportados. Limites padrão: 512 MiB por arquivo, 2 GiB no total, 20.000 entradas e 2 MiB para o manifesto. O manifesto atesta consistência em relação aos hashes nele registrados; não é assinatura digital nem prova de origem/autenticidade.

## Publicação sem sobrescrita (Android/Termux)

Backups, pacotes portáteis, manifestos binários, importações e atualizações gravam em arquivo temporário e publicam com `persistence/atomic_publish.link_or_copy_no_overwrite`. Ele usa `os.link` quando disponível. Se hard links não estiverem disponíveis, grava primeiro em um temporário no mesmo diretório, sincroniza os dados e publica com `renameat2(RENAME_NOREPLACE)`, que torna o destino visível atomicamente sem substituir arquivos existentes. Se o sistema não oferecer esse mecanismo, a operação falha de forma fechada e remove o temporário, sem expor uma cópia parcial. O diretório também é sincronizado quando o sistema permite.

## Benchmark de episódio completo

`neural_link_game.lab.episode_benchmarks` mede o ciclo real de um indivíduo (sensores, rede neural e motor) sobre uma fase de referência, com um `EpisodeRunner` por indivíduo e uma rede de pesos aleatórios reproduzíveis decidindo a ação a cada passo:

```bash
python -m neural_link_game.lab.episode_benchmarks --individuals 20 --steps 300 --output ~/bench_episode.json
```

Opções: `--phase` (`simple`, `alternative`, `exploration`, `compound`), `--hidden` (camadas ocultas, padrão `16,12`), `--seed`, `--repeats` (rodadas sem instrumentação; usa a mediana) e `--episode-max-steps` (ao terminar, o episódio é reiniciado e o reinício é cronometrado à parte). O custo total por passo vem de passagens sem instrumentação; a divisão por etapa vem de uma passagem extra com cronômetros nos métodos do motor, e o relatório informa a razão entre as duas. Mede um indivíduo por vez, sequencialmente: não mede paralelismo, backup nem I/O de persistência. É núcleo puro, sem dependência de interface.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.

---

## Fonte consolidada: `DEPENDENCIES.md`

# Dependências e licenças

## Runtime

Nenhuma dependência externa de runtime Python foi adicionada. O código utiliza a biblioteca padrão do Python 3.11+. A licença do runtime Python é PSF-2.0; componentes da biblioteca padrão podem carregar avisos próprios que acompanham a distribuição Python.

| Componente | Uso | Origem/licença |
|---|---|---|
| Python 3.11+ e biblioteca padrão | Runtime, JSON, ZIP, SQLite, concorrência, arquivos e utilitários | Python Software Foundation License 2.0; verificar avisos da distribuição utilizada |
| SQLite | Persistência local | Biblioteca SQLite em domínio público; a distribuição Python pode incluir avisos de terceiros adicionais |

## Build e empacotamento

| Dependência | Uso | Escopo | Licença |
|---|---|---|---|
| setuptools | Backend de build definido em `pyproject.toml` | Desenvolvimento/build, não runtime | MIT |

O projeto não copia nem incorpora código-fonte do setuptools. A ferramenta é declarada apenas como backend de empacotamento e será instalada pelo ambiente de build quando necessário.

## Interfaces gráficas e ciência de dados

NumPy, Matplotlib e outras bibliotecas ainda não foram adicionadas. A escolha será feita antes da implementação dos respectivos subsistemas, após avaliar manutenção, compatibilidade, licença e obrigações de distribuição.

## Dependências Android declaradas

| Componente | Versão declarada | Escopo | Licença declarada |
|---|---:|---|---|
| Android Gradle Plugin | 8.7.3 | build | Apache-2.0 |
| Kotlin / plugins Android e Compose | 2.0.21 | build/runtime | Apache-2.0 (com exceções de terceiros no ecossistema Kotlin, verificar inventário final) |
| AndroidX Core KTX | 1.15.0 | runtime | Apache-2.0 |
| AndroidX Activity Compose | 1.9.3 | runtime | Apache-2.0 |
| AndroidX Lifecycle | 2.8.7 | runtime | Apache-2.0 |
| Compose BOM | 2024.12.01 | gestão de versões | Apache-2.0 |
| Compose UI/Foundation/Material3 | geridos pelo BOM | runtime | Apache-2.0; versões exatas precisam ser extraídas do grafo Gradle resolvido |
| Kotlinx Coroutines Android | 1.9.0 | runtime | Apache-2.0 |
| Chaquopy Gradle plugin/runtime | 17.0.0 | build/runtime | MIT |
| Gradle Wrapper | 8.9 | build | Apache-2.0 |
| JUnit | 4.13.2 | testes | EPL-1.0 |

As licenças acima foram identificadas a partir dos projetos upstream e metadados publicados. Referências: [licença Chaquopy](https://chaquo.com/chaquopy/license/), [POM Chaquopy 17.0.0](https://central.sonatype.com/artifact/com.chaquo.python.runtime/chaquopy/17.0.0), [licença Kotlin](https://github.com/JetBrains/kotlin/blob/master/license/LICENSE.txt), [FAQ Kotlin/Apache 2.0](https://kotlinlang.org/docs/faq.html), [licença JUnit 4](https://github.com/junit-team/junit4/blob/main/LICENSE-junit.txt), [licenças Android Open Source](https://source.android.com/docs/setup/about/licenses).

**Limite:** este quadro cobre componentes diretos declarados no version catalog, não o grafo transitivo resolvido. O CI já executou builds debug com Gradle 8.9, mas o grafo resolvido ainda não foi exportado nem incorporado ao SBOM; as versões BOM-managed e bibliotecas transitivas continuam sem inventário confirmado. Chaquopy é open-source e sem restrições de licença desde a versão 12.0.1; a versão fixada no projeto é 17.0.0.

## Política

- Não adicionar dependência sem necessidade demonstrável.
- Não usar biblioteca pronta para substituir o cérebro, o aprendizado ou a evolução autorais.
- Registrar versão, finalidade, escopo e licença de cada dependência adicionada.
- Reavaliar licenças antes de empacotar ou distribuir o aplicativo.
- O código original do NeuralLinkGame é distribuído sob MIT, conforme `LICENSE`; avisos das dependências permanecem separados.


## Interface

A interface é Kotlin/Compose (módulo `android/`), fora do pacote Python. O núcleo Python não contém código de interface (`scripts/check_core_boundaries.py`). Dependências Gradle/AndroidX e o runtime Chaquopy devem ser inventariados na release.


## Inventário para a distribuição atual

- Runtime Python: sem dependências pip externas declaradas.
- Interface: Kotlin/Compose (Android), fora do pacote Python.
- Build: setuptools, licença MIT.
- NumPy, Matplotlib e frameworks neurais: não declarados nem necessários ao runtime atual.
- O intérprete Python é embarcado no app pelo Chaquopy; não é copiado para o pacote NeuralLinkGame.

Antes de gerar o APK/AAB, registrar versões exatas do Python embarcado, do Chaquopy e do setuptools usados na construção, preservar seus avisos de licença e gerar uma lista de componentes de software (SBOM). O inventário desta etapa cobre o que o repositório declara diretamente; não substitui a verificação dos pacotes da distribuição operacional. As ferramentas de build e suas dependências transitivas devem ser registradas no SBOM do ambiente de release.


## SBOM declarado

O script `scripts/create_sbom.py` gera um inventário SPDX 2.3 das dependências declaradas e dos componentes externos conhecidos. Use `--android-gradle` para incluir plugins/bibliotecas diretos do version catalog e Gradle Wrapper; itens geridos pelo BOM e dependências transitivas ainda não são extraídos do grafo resolvido pelo gerador atual; o build debug já ocorreu, mas a exportação do grafo para o SBOM continua pendente. Com `--include-installed`, também registra as distribuições Python instaladas no ambiente atual, com versão, referência PURL e licença declarada quando disponível:

```bash
python scripts/create_sbom.py
# somente em ambiente Python isolado de release:
python scripts/create_sbom.py --include-installed
```

A saída padrão é `dist/SBOM.spdx.json`. O documento inclui o próprio projeto (MIT), Python (PSF-2.0), SQLite (blessing) e o backend setuptools (MIT). O modo `--include-installed` deve ser usado somente dentro de um ambiente virtual limpo e dedicado à release. Ele inventaria todas as distribuições Python presentes nesse ambiente, sem afirmar que cada uma é dependência direta do aplicativo. O gerador continua sem descobrir componentes do sistema ou bibliotecas nativas instaladas fora do Python; esses itens precisam ser registrados por ABI Android.

## Bibliotecas nativas

O inventário por ABI é gerado por `scripts/inventory_native_libraries.py` e pode ser incorporado ao SBOM com `--native-inventory`. Para incluir dependências diretas Android do version catalog e Gradle Wrapper, acrescente `--android-gradle`; versões BOM-managed e transitivas ainda não estão representadas no SBOM, embora o build debug já tenha resolvido o grafo Gradle; falta exportar e integrar esse grafo. Ver `docs/OPERATIONS.md`. Detalhes, componentes esperados e pendências em `docs/OPERATIONS.md`.

---

## Fonte consolidada: `DISTRIBUTION.md`

# Distribuição e pacotes portáteis

## Identidade e versão

Nome do produto: **NeuralLinkGame**. A versão atual do núcleo Python é obtida de `neural_link_game.__version__`. O artefato distribuível é o APK/AAB Android. A linha de distribuição é experimental e não promete compatibilidade binária entre versões.

## Instalação

No Android o núcleo é empacotado no APK pelo Gradle (`android/`). Para validar o núcleo no Termux a partir do código-fonte:

```bash
python -m pip install .
neural-link-game init --project-dir ./meu-projeto --examples
```

O pacote registra os comandos `nlg`, `neural-link-game` e `neural-link-game-examples`. A CLI também oferece `gallery`, `validate-phase` e `bundle verify`. Consulte [Guia do usuário](EDITOR.md).

## Pacote portátil NLGBundle

O formato de transporte usa ZIP UTF-8 com um arquivo `neural_link_game_bundle.json` na raiz. O manifesto declara:

- `kind`: `neural-link-game-portable-bundle`.
- `schema_version`: versão do formato do pacote.
- Versão da aplicação e instante de criação.
- Lista de arquivos com caminho relativo, tamanho em bytes e SHA-256.

As áreas permitidas são `phases/<phase_id>.json`, `HISTORY.md<experiment_id>/...`, `generations/...`, `knowledge/...` e `checkpoints/...`. Por padrão, o pacote preserva fases, experimentos e dados globais nessas três últimas áreas. A opção `--no-project-data` limita o pacote a fases e experimentos. Bases e arquivos configurados fora das áreas do projeto não são descobertos automaticamente. Para transportar arquivos externos de forma explícita, repita `--external-file NOME=CAMINHO`; o conteúdo é copiado para `knowledge/external/NOME` dentro do pacote e, na importação, para a mesma área relativa do projeto de destino. O caminho de origem pode estar fora do projeto, mas precisa apontar para um arquivo regular e não pode conter links simbólicos. Diretórios externos não são varridos implicitamente.

Bancos SQLite com extensão `.db`, `.sqlite` ou `.sqlite3` são copiados pelo mecanismo de snapshot da API SQLite, incluindo transações confirmadas ainda presentes no WAL. Arquivos auxiliares `-wal`, `-shm` e `-journal` não são transportados separadamente. O manifesto registra tamanho e SHA-256 do snapshot resultante.

## Segurança da importação

Antes de escrever arquivos, o importador:
1. Confere o tipo e a versão do manifesto.
2. Rejeita caminhos absolutos, traversal, separadores não canônicos e áreas desconhecidas.
3. Rejeita links simbólicos, entradas duplicadas e diretórios ZIP explícitos.
4. Impõe limites de quantidade e tamanho dos arquivos.
5. Confere tamanho e SHA-256 de cada entrada.
6. Valida semanticamente os documentos de fase, manifestos/JSONs de experimento e cabeçalhos SQLite dos bancos transportados.
7. Confere conflitos com os arquivos existentes.

A importação nunca sobrescreve dados. Em caso de conflito, o operador deve escolher outro projeto de destino ou resolver manualmente a colisão. O pacote não deve ser considerado um backup completo de bancos de dados externos, arquivos fora das áreas permitidas ou arquivos que estejam fora das pastas selecionadas. Arquivos externos adicionados com `--external-file` são cópias de transporte com destino relativo explícito, não sincronização nem vínculo com a localização original.

## Compatibilidade e migração

- A versão do pacote é independente da versão do schema de fase e do schema de experimento.
- Versões de pacote desconhecidas são recusadas.
- Fases devem passar pelo registro de migrações antes de serem persistidas.
- Dados de experimento não são convertidos automaticamente entre schemas.
- Migrações devem preservar o original, produzir saída verificável e ser documentadas.
- Atualizações da aplicação não removem dados do usuário. Faça backup antes de atualizar.
- `update-check` é somente leitura e lista migrações elegíveis.
- `migrate` exige seleção explícita e grava documentos migrados em `.neural_link_game/migrations/`, preservando os originais.
- `backup create` gera backup completo com manifesto/SHA-256 e snapshot consistente de SQLite. Projeto inexistente é erro (código 2, nada é criado); a pasta-pai do destino só é criada depois das validações.
- `backup verify` verifica o backup sem restaurar.
- `restore-backup` restaura em uma nova pasta e recusa destino existente; não mescla dados. Um backup ausente ou inválido não deixa pasta criada. `backup restore` cria a raiz do projeto se ela não existir.
- A CLI converte erros esperados (arquivo ou pasta ausente, destino existente, backup/pacote/manifesto recusado) em `Erro: ...` no `stderr` com código 2; erros inesperados mostram traceback.

## Política de release experimental

O projeto já inclui `scripts/create_release_manifest.py`, que não compila o código. Depois de concluir a validação final, o fluxo de release será (o APK/AAB assinado é gerado pelo Gradle e copiado para `dist/`):

```bash
cd android && gradle assembleRelease bundleRelease   # APK/AAB assinado (pendente: wrapper e assinatura)
cd .. && mkdir -p dist && cp android/app/build/outputs/**/*.apk android/app/build/outputs/**/*.aab dist/
python scripts/create_sbom.py --include-installed
python scripts/create_release_manifest.py
```

O ambiente de build deve ser novo e isolado, contendo somente as ferramentas necessárias. O gerador SPDX 2.3 inclui dependências declaradas, componentes conhecidos e as distribuições Python instaladas no ambiente, com versões e referências PURL quando disponíveis. Bibliotecas nativas continuam exigindo inventário por ABI Android (`docs/OPERATIONS.md`). O script de release lê nome/versão de `pyproject.toml`, registra o commit Git quando disponível e gera `dist/release-manifest.json` e `dist/SHA256SUMS.txt` para o APK/AAB e o SBOM existente; recusa o release se faltar o pacote Android ou o SBOM. Não execute esse fluxo antes das duas auditorias e da validação final.

- Não publicar como estável até concluir as duas auditorias e a validação final do roadmap.
- Cada release deve registrar versão, commit, requisitos, dependências e limitações conhecidas.
- Publicar checksums SHA-256 para artefatos distribuídos.
- Não incluir dados pessoais, bancos locais do mantenedor ou experimentos privados nos pacotes de exemplo.
- Mudanças incompatíveis devem ser destacadas nas notas de versão.

## Licença

O código original do NeuralLinkGame é distribuído sob a licença MIT, conforme o arquivo [LICENSE](../LICENSE). As dependências mantêm suas próprias licenças e avisos. A licença do projeto não substitui os termos do Python embarcado (Chaquopy) ou das ferramentas de build.

---

## Fonte consolidada: `NATIVE_LIBRARIES.md`

# Bibliotecas nativas no Android

O NeuralLinkGame não distribui bibliotecas nativas próprias: o núcleo usa a biblioteca padrão do Python. As bibliotecas abaixo vêm do **Python embarcado no app (Chaquopy, Python 3.13)** e entram no inventário de release por ABI Android (`arm64-v8a`, `x86_64`).

## Como inventariar

Para cada ABI de release, com o mesmo Python embarcado no app (ou no Termux, como ambiente de validação do núcleo):

```bash
python scripts/inventory_native_libraries.py --output dist/native-libraries-<abi>.json
python scripts/create_sbom.py --include-installed --android-gradle \
  --native-inventory dist/native-libraries-arm64-v8a.json \
  --native-inventory dist/native-libraries-x86_64.json
```

O inventário registra versões reportadas por `sqlite3`, `ssl`, `zlib` e `pyexpat`; os módulos de extensão sondados; e, via `/proc/self/maps`, cada biblioteca realmente carregada com tamanho e SHA-256.

O SBOM recebe cada biblioteca como pacote com SHA-256 e `licenseDeclared: NOASSERTION`. Licenças não são inferidas. Com `--android-gradle`, também inclui os plugins e dependências diretas do version catalog; dependências transitivas e versões geridas pelo BOM permanecem pendentes até a resolução Gradle.

## Componentes esperados (a confirmar na release)

A tabela lista o que o CPython costuma trazer. Ela é uma expectativa de trabalho, não um inventário verificado; cada linha deve ser confirmada contra o inventário JSON e os avisos do runtime Chaquopy.

| Componente | Usado por | Licença esperada | Observação |
|---|---|---|---|
| SQLite | `sqlite3` (memória, backups) | domínio público | Versão reportada em `reported_versions.sqlite` |
| OpenSSL | `ssl`/`hashlib` | Apache-2.0 (3.x) | Pode não ser carregado no uso offline típico |
| zlib | `zipfile` (bundles, backups) | Zlib | Versão em `reported_versions.zlib` |
| libexpat | `pyexpat` | MIT | Não usado diretamente pelo projeto |
| libc / runtime C | todo o processo | depende do Android/ABI | Registrar `platform.libc` |

## Pendências

- Executar o inventário em cada ABI do app e anexar os JSON à release.
- Confirmar licenças e avisos de cada biblioteca observada e dos componentes redistribuídos pelo Chaquopy.
- Nenhum inventário do APK foi executado até agora; o script e a integração com o SBOM foram apenas escritos.

---

## Fonte consolidada: `OBSERVABILITY.md`

# Laboratório de experimentos e observabilidade

## Iniciar um experimento

O coordenador evolutivo pode gravar cada geração em `<project-dir>/HISTORY.md<experiment_id>/`. A metadata inicial registra versão do código, fingerprint da fase, seed e parâmetros da simulação, topologia neural, seleção, mutação, diversidade, estagnação e fingerprint da memória coletiva.

```python
from neural_link_game.lab import ExperimentRepository
from neural_link_game.evolution.coordinator import EvolutionCoordinator

repository = ExperimentRepository(project_dir)
coordinator = EvolutionCoordinator(
    checkpoint_repository=checkpoint_repository,
    collective_memory=collective_memory,
)
coordinator.start_experiment(
    repository,
    experiment_id="labyrinth-baseline",
    name="Baseline: labirinto",
    initial_population=population,
    notes="Primeira execução reproduzível",
)
final_population, cycles = coordinator.run_generations(
    population,
    generation_count=50,
    seed=2026,
)
coordinator.finish_experiment()
```

Também é possível fornecer `experiment_repository` e `experiment_id` diretamente ao construtor do coordenador, desde que o manifesto já tenha sido criado.

## Dados registrados

Cada geração contém:
- score, conclusão, sobrevivência, diversidade e ranking;
- métricas individuais: passos/ações, tempo, distância, colisões, caminhos errados e mortes;
- descobertas novas e conhecidas, com indivíduo, geração, tick, contexto e evidências;
- trajetórias completas;
- snapshots de pesos/biases e topologia de cada cérebro;
- deltas de parâmetros entre cada descendente e seus progenitores diretos;
- referência ao registro bruto do episódio, que contém observações sensoriais, ações e ativações/pre-ativações de cada camada;
- snapshot versionado da memória coletiva, com evidências, validações, confiança, origem e recompensas.

O registro do episódio inclui seed, passo temporal fixo, limite de passos, ID/revisão da fase, fingerprint SHA-256 do conteúdo, versão do código, versão da memória coletiva, indivíduo, cérebro, geração e configuração da rede. A gravação de ativações neurais por tick aumenta o volume dos arquivos.

## Diagnóstico individual (vida)

`EpisodeRunner.individual_diagnostics()` devolve, somente para leitura, o que esta vida sabe e sofreu: células conhecidas por origem (`memory`: herança e memória própria; `chat`: oferta coletiva aceita; `own`: visitada nesta vida; vale a origem da primeira informação), células visitadas, ofertas espaciais pendentes, penalidades por tipo (contagem e total), regime de penalidades e resumo do planejamento. O resultado vai para o metadata `individual_diagnostics` do registro do episódio e para `life_ended`/`recent_lives` do executor. Não consulta nem altera o mapa global, a memória coletiva ou o cérebro; a visualização da população e o observatório do mapa espacial permanecem inalterados.

## Painel

O painel do laboratório será implementado na interface Android (Fase 24) sobre `ExperimentDashboard` e `ExperimentRepository`, que fornecem experimentos, geração/população, métricas individuais, histórico de score/conclusão, descobertas e origens, comparação entre experimentos, inspeção de episódios/pesos, exportação JSON/CSV e reprodução de episódio.

## Reprodução determinística

`EpisodeReplay` recebe o registro bruto e a `PhaseDocument` correspondente. Exige correspondência de `phase_id`, revisão e fingerprint SHA-256, então reaplica as ações gravadas com a seed e o passo temporal registrados. Quando a trajetória original é fornecida, compara coordenadas com tolerância numérica de (10^{-9}).

A reprodução aplica os comandos registrados, incluindo decisões originalmente provenientes de memória coletiva/episódica. Ela não recalcula as decisões neurais nem substitui a execução com o cérebro original; os traces e snapshots originais permanecem disponíveis para inspeção.

## Exportação e retenção

- `ExperimentRepository.export_json(...)` exporta manifesto, gerações e episódios brutos.
- `export_raw_csv(...)` exporta métricas tabulares individuais por geração.
- `export_episode_json(...)` exporta um episódio isolado.
- Os arquivos de pesos ficam em `brains/`, os registros em `episodes/`, snapshots de conhecimento em `knowledge/`.

Não há compactação automática nem exclusão automática de dados brutos. O usuário controla a retenção do laboratório.

## Limites

- O histórico expõe melhor score e taxa de conclusão; demais séries ficam disponíveis na API para novas visualizações.
- A comparação mostra metadados e séries lado a lado em relatório estruturado, sem análise estatística inferencial.
- A reprodução é determinística por ações gravadas, seed e versão exata da fase; divergências de versão de código podem alterar a física, e são registradas no artefato.
- A gravação ainda não foi executada ou validados. Testes/builds/validação continuam reservados para o final do roadmap.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.

---

## Fonte consolidada: `LEARNING_BENCHMARK.md`

# Benchmark de aprendizagem multi-seed

**Estado:** benchmark de referência executado duas vezes; a segunda execução corrigida terminou com sucesso em 2026-12-03 (Actions #2). Aprendizagem consistente ainda não demonstrada.
**Código:** `src/neural_link_game/lab/evolution_benchmark.py`
**Teste de integração:** `tests/test_evolution_benchmark.py`

## Objetivo

Avaliar a evolução no percurso de referência em execuções independentes e comparar a população neural com um controle aleatório reproduzível. O benchmark mede o que acontece; não injeta rotas, movimentos, pesos ou estratégias para forçar sucesso.

## Execução

Na raiz do repositório:

```bash
PYTHONPATH=src python -m neural_link_game.lab.evolution_benchmark \
  --seeds 11,23,37 \
  --generations 6 \
  --population-size 8 \
  --max-steps 160 \
  --output artifacts/learning-benchmark.json
```

Parâmetros:
- `--seeds`: seeds independentes e sem duplicatas.
- `--generations`: mínimo de 3 para permitir análise de tendência.
- `--population-size`: indivíduos por população.
- `--max-steps`: horizonte igual por episódio neural e aleatório.
- `--output`: caminho do relatório JSON.

## Execução pelo GitHub Actions

Também é possível executar sem terminal: abra a aba **Actions** do repositório, selecione **Benchmark de aprendizagem**, clique em **Run workflow**, ajuste os parâmetros e inicie. O workflow publica o JSON como artefato `NeuralLinkGame-learning-benchmark` por 30 dias. Ele é manual e separado do CI de regressão.

## Controle aleatório

O controle usa `RandomController`, que recebe a observação normal do episódio e produz duas ações aleatórias com seed fixa. Ele não recebe a posição do objetivo nem uma rota. Cada seed executa o mesmo número de episódios do tamanho da população, no mesmo mapa e com o mesmo limite de passos.

O controle é uma referência simples, não um modelo perfeito de ausência de inteligência. Ele não deve ser confundido com uma baseline estatística definitiva nem com um grupo neural sem seleção.

## Métricas registradas

- Por geração: score médio/máximo/mínimo, taxa de sucesso, progresso espacial médio/máximo, passos, exploração e taxa de repetição.
- Entre gerações: comparação de descendentes com seus pais e tendência descritiva das métricas.
- Diversidade genética: a avaliação do ciclo de evolução já registra diversidade por população; o relatório de aprendizagem também mantém os dados individuais e seus vínculos parentais.
- Controle aleatório: score médio, taxa de sucesso e progresso médio por seed.
- Diversidade genética média por geração, lida do histórico real do experimento e agregada no relatório.

## Interpretação e limites

- Uma execução isolada não prova aprendizagem.
- O veredito `improving` é uma tendência descritiva calculada pelo analisador existente, não uma prova causal.
- Não exigir melhora monotônica a cada geração.
- Comparar a tendência entre seeds, a população inicial e o controle aleatório.
- Progresso espacial mede a melhor aproximação ao alvo, não necessariamente uma rota válida ou conclusão.
- Este benchmark usa o percurso de referência atual. Generalização para mapas não vistos, retenção após troca de tarefa e transferência de habilidades continuam como experimentos separados.
- A implementação do benchmark e seu teste automatizado não significam que o experimento completo já foi executado ou que o cérebro já demonstrou aprendizagem.

## Critério para avançar

Antes de considerar a aprendizagem demonstrada, executar o benchmark completo com mais seeds e horizonte adequado, analisar os relatórios individuais e agregados, verificar a consistência dos resultados e investigar qualquer divergência entre score, progresso e taxa de sucesso. Se a população neural não superar o controle ou não apresentar tendência consistente, a próxima tarefa é auditar reward, seleção, mutação, herança, observação e ação, não ajustar o teste para passar.


## Correção metodológica: política de encerramento equivalente

O benchmark aplica explicitamente a mesma `IndividualLifePolicy` padrão (piso de pontuação -30 e limite de vida 1000 passos) aos episódios neurais e ao controle aleatório. O limite de passos da simulação continua sendo aplicado igualmente aos dois grupos. Isso evita comparar episódios neurais encerrados pelo piso com controles que continuam até o timeout.

A pontuação bruta ainda não deve ser comparada diretamente: a população neural recebe recompensas de descoberta coletiva, enquanto o controle aleatório não usa esse canal. Para a comparação principal, priorizar progresso espacial e taxa de sucesso, registrando essa diferença como limitação. O benchmark corrigido precisa ser executado novamente antes de qualquer conclusão científica.


## Resultado da execução de referência corrigida (2026-12-03)

Execução: [Actions #2](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47012094119), commit `13ec8d1`, 3 seeds (11, 23, 37), 6 gerações, 8 indivíduos e 160 passos por episódio. O artefato JSON foi publicado e analisado.

- Progresso espacial médio da geração inicial neural: 0,1887 (18,87%).
- Progresso espacial médio do controle aleatório: 0,0173 (1,73%).
- Taxa de conclusão do objetivo: 0% tanto na população neural quanto no controle.
- Vereditos descritivos por seed: `worsening`, `inconclusive`, `improving`.
- A média do score cai entre a primeira e a última geração nas três seeds; score e progresso espacial não caminham juntos.
- Os canais de herança de conhecimento, reutilização de ações e mensagens ficaram inativos nesta configuração (`active=false`, contadores zero). Isso é uma característica do experimento atual, não evidência isolada de defeito desses subsistemas.

O progresso médio inicial superior ao controle é apenas um sinal de aproximação espacial; não demonstra que a evolução aprendeu, pois nenhum indivíduo concluiu o objetivo e as tendências entre seeds não são consistentes. A pontuação bruta não deve ser comparada diretamente com o controle devido às recompensas de descoberta coletiva exclusivas da população neural.

## Correção evolutiva após auditoria

A auditoria de `SelectionPolicy` e `PopulationBreeder` confirmou que o padrão anterior era `elite_count=0`. Portanto, todos os indivíduos da nova geração eram recriados como descendentes mutados, sem cópia intacta do melhor genoma. O padrão foi alterado para `elite_count=1`; a cópia elitista é registrada como `elite=true`, sem mutação. O teste de regressão verifica que o genoma do filho elitista é idêntico ao do melhor progenitor.

Essa alteração protege o melhor genoma segundo o ranking atual, cujo critério primário continua sendo score. Ela não resolve o possível desalinhamento entre score de descoberta e progresso para o objetivo. A próxima execução precisa validar o efeito do elitismo e a auditoria seguinte deve avaliar o reward/fitness, sem substituir silenciosamente o critério científico por progresso espacial.
