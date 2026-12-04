# Android

> **Atualização — 2026-12-04 (CP-117):** o editor Kotlin/Compose já inclui hierarquia, camadas, grupos, prefabs, desenho de caminhos, edição visual de rotas/sensores, regras de cenário e playtest manual. A ajuda contextual foi detalhada para cada ferramenta e a documentação ganhou um [índice navegável](INDEX.md). O CI #589 (execução 47363133607), disparado pela cobertura de ajuda contextual, está em andamento; não declarar testes ou APK aprovados até o resultado final. Builds debug anteriores passaram, mas não substituem JUnit/Kotlin, instrumentação ou validação física. Não há release publicada. Consulte [AUTOMATED_TESTS.md](AUTOMATED_TESTS.md), [TEST_RESULTS.md](TEST_RESULTS.md) e [RESUME_SESSION.md](../RESUME_SESSION.md).

Resumo operacional da Fase 24. Decisão: `docs/decisions/ADR-012-android-hybrid.md`.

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
Ver Fase 24 em `docs/ROADMAP.md`.

## Armazenamento e pacotes portáteis (CP-074)

O projeto permanece em `filesDir/nlg-project`, no armazenamento privado do aplicativo. A aba **Dados** usa `OpenDocument` e `CreateDocument` (Storage Access Framework), sem permissão ampla de armazenamento. Na importação, a ponte copia a URI selecionada para `inbox/`, chama `bundles.verify` e somente então `bundles.import`; o arquivo temporário é removido mesmo em caso de erro. Na exportação, chama `bundles.export` em `exports/`, confere o caminho canônico dentro da raiz privada e copia o arquivo para a URI de destino. O núcleo continua responsável por validar o bundle, caminhos, integridade e colisões; importações não sobrescrevem dados.

**Validação:** código incluído nos APKs debug compilados nos CI #267–#271; o fluxo SAF de importação/exportação ainda não foi testado em dispositivo.

## Release, assinatura e SBOM por ABI (CP-078)

A configuração Gradle seleciona as ABIs empacotadas via `ndk.abiFilters` a partir de `android/gradle.properties` (não gera APKs separados por ABI na configuração atual) e permite assinatura de release por variáveis de ambiente `NLG_RELEASE_STORE_FILE`, `NLG_RELEASE_STORE_PASSWORD`, `NLG_RELEASE_KEY_ALIAS` e `NLG_RELEASE_KEY_PASSWORD`. Nenhum segredo é versionado; o procedimento está em `docs/ANDROID_RELEASE.md`. O SBOM aceita `scripts/create_sbom.py --android-gradle` para inventariar plugins/bibliotecas diretos do version catalog e Gradle Wrapper. O build debug já resolveu as dependências Gradle; porém, o gerador SBOM atual ainda não exporta o grafo transitivo nem as versões BOM-managed resolvidas. O inventário de bibliotecas carregadas precisa ser executado por ABI e anexado ao SBOM. **Status:** configuração escrita, sem build, assinatura ou SBOM de release executados.

## Benchmark em aparelhos reais (CP-077)

O protocolo reprodutível está em `docs/ANDROID_BENCHMARK_PROTOCOL.md`: três classes de aparelho, cenários isolados de MLP/sensores/física e geração completa, perfis móveis, execução com tela apagada e recuperação de checkpoint. Exige 3 aquecimentos + 10 medições por cenário, P50/P95, throughput, PSS/RSS, bateria e estado térmico. Nenhum resultado foi coletado nesta etapa; hotspots não devem ser portados antes das medições.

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

**Chaquopy (avaliação).** Fontes consultadas em 2026-11-28: a licença declarada nos POMs do Maven Central é MIT; a versão 17.0.0 está publicada no Maven Central (30/11/2025) e suporta Python 3.10 a 3.14, APIs 24 ou superior e dispositivos com páginas de 16 KB (wheels antigos podem falhar; recomenda-se Python 3.13+). A página de versões da documentação já lista a 17.2 (Python 3.10 a 3.15, AGP 7.3 a 9.5), mas a presença da 17.2 no Maven Central **não foi confirmada**; por isso o projeto fixa a 17.0.0. Não foram verificadas as condições de uso da documentação além do campo de licença dos POMs, nem os componentes redistribuídos pelo runtime (a verificação de licenças permanece como item aberto do roadmap).

**Decisões do projeto.**
- Python embarcado 3.13 (`nlgPythonVersion`); o Python do computador de build precisa ter a mesma versão maior.menor (exigência do Chaquopy 17).
- ABIs padrão `arm64-v8a` e `x86_64` (`nlgAbis`); 32-bit fora por padrão.
- O núcleo não tem dependências de terceiros (`dependencies = []`), então não há bloco `pip`.
- A tarefa `syncNlgPython` copia `src/` (somente núcleo Python) para `app/build/nlg-python` e é ligada a `preBuild`.
- Ponte: `CoreBridge.kt` chama `neural_link_game.service.android_entry.handle_json(projeto, json)`; o projeto fica em `filesDir/nlg-project`. A `MainActivity` hospeda a navegação Compose e as telas do laboratório; `CoreBridge` permanece a fronteira de integração com o núcleo.

**Limitações.** O CI já compilou APKs debug com Java 17, Android SDK 35 e Gradle 8.14.8. Isso confirma o build, não a qualidade visual, testes Kotlin/JUnit, instrumentação, instalação ou comportamento em aparelho. Assinatura/release publicada não é prioridade; medições físicas e validação do serviço em primeiro plano continuam pendentes.

## Notas de portabilidade (Termux, Python 3.14.10)

Ao validar o núcleo no Termux:

- `os.link` não existe: a publicação sem sobrescrita usa `persistence/atomic_publish.py` (ver `docs/DATA_INTEGRITY_BACKUP.md`).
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

- **Pares de teletransportadores:** no painel do teletransportador, selecione diretamente o ID do outro bloco (`block-0002`, por exemplo). O editor grava referências recíprocas e permite desvincular o par. O campo legado `pair_id` continua disponível para compatibilidade; destinos automáticos por ordem permanecem como fallback para teletransportadores sem vínculo explícito.

- **Caminhos com espessura contínua:** selecione `path` e ajuste a espessura em unidades do mundo (por exemplo, 0,25 ou 0,5). O editor preserva o comprimento e orientação do trecho, desenha a faixa com a espessura real, salva o valor no rascunho canônico e valida os limites físicos. `path` e `floor` continuam sendo overlays não bloqueantes para a navegação.

- **Estilo de piso e caminho:** `floor` e `path` aceitam cor hexadecimal `#RRGGBB`, editável no painel e renderizada no canvas. `path` mantém também a espessura contínua. Cores inválidas são recusadas pelo editor e pela validação semântica.

- **Paleta visual integrada (CP-089):** a seleção de ferramentas fica em uma faixa flutuante sobre a parte inferior do canvas, com rolagem horizontal e seleção direta. Cada ferramenta de elemento usa forma e cor de preview do catálogo declarativo; a Biblioteca continua disponível para consultar propriedades, mas não é necessária para selecionar uma ferramenta.


**Gradle do projeto:** o workflow e o Wrapper usam Gradle 8.14.8, com SHA-256 fixado em `gradle-wrapper.properties`. O AGP 8.7.3 exige no mínimo Gradle 8.9; a atualização permanece na linha 8.x.


**CI e cache Gradle:** a CI baixa a distribuição oficial Gradle 8.14.8, valida seu SHA-256 antes de executar e usa `gradle` no build. O cache de dependências é gerenciado por `actions/setup-java`. Não usamos `gradle/actions/setup-gradle`, cuja anotação de versão fora de data é emitida mesmo quando o resumo está desativado.


## Diagnóstico de depreciações Gradle (CP-129)

A tarefa `:app:assembleDebug` é executada com `--warning-mode all` para identificar a origem e a localização de cada uso de API Gradle obsoleta. O aviso agregado de incompatibilidade com Gradle 9.0 não identifica sozinho o plugin ou script responsável; não se deve atualizar AGP, Kotlin ou Chaquopy por tentativa. A correção deve ser baseada nas mensagens detalhadas do build e validada por nova CI.
