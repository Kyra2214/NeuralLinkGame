# Changelog

## 2026-12-05 — sincronização documental com o código

- Criada [matriz canônica de estado por fase](docs/STATUS.md), referenciada pelo README, índice, roadmap e retomada.
- Atualizados README, retomada e documentação operacional para a `main` no commit `ad11534`.
- Registrada a evidência CI 47541420431: 662 testes Python e 14 subtests aprovados em 17,18 s; APK debug compilado e publicado.
- Esclarecido que o workflow não executa JUnit/Kotlin, instrumentação, validação física, benchmarks em aparelho ou release.
- Corrigida a referência operacional de Chaquopy para 17.2.0, conforme o version catalog atual.
- Preservados registros CP anteriores como histórico; estados pendentes antigos não são a fotografia atual.
- Nenhum arquivo de código, teste, configuração ou workflow foi alterado.

---

## [Unreleased] - 2026-12-04

### CP-119 — eventos tardios, confirmação independente e contratos de editor
- Eventos reportados após `finish_step` passam a integrar o histórico recente do tick; a validação independente é consultada também para evidências posteriores.
- Regras de cenário em entidades genéricas e vínculos de teletransportador são validados pelo editor de grade; patrulha orienta para o próximo waypoint.
- Testes atualizados para o envelope JSON, metadados efetivos, rascunho canônico e recompensa pendente do primeiro observador.
- Commit de implementação: `f3953c6071946b6824e6491c324dbb1bd7f7ac8e`; CI ainda pendente.

## [Unreleased] - 2026-12-04

### CI: atualização de Actions e auditoria das falhas (CP-118)
- Atualizadas `actions/checkout` v4→v7 e `actions/setup-python` v5→v7 para remover o alerta de runtime Node.js 20.
- Registrada a linha de base de falhas e os critérios de encerramento em `docs/audits/AUDIT_CI_REPAIR_2026-12-04.md`.
- CI #591 disparado no PR #15 para validar a atualização; resultado pendente no momento deste registro.
- Nenhuma falha de teste foi mascarada e nenhum comportamento de reward/fitness/penalidades foi alterado.

## [Unreleased] - 2026-12-04

### Editor Android: árvore de entidades, camadas e referências (CP-116)
- Lista de entidades virou árvore expansível por grupos.
- Camadas podem ser reordenadas e excluídas com confirmação; blocos migram para Principal.
- Exclusão de entidades remapeia referências válidas e marca alvos removidos; avisos aparecem na hierarquia.
- Testes JUnit e contrato Python adicionados, não executados; sem build.


### Editor Android: playtest manual no próprio editor (CP-115)
- Adicionada sessão temporária a partir do rascunho atual, sem salvar a fase.
- Controles de executar/pausar, +1 tick, reiniciar, deslocamento manual e inspeção de entidades/objetivos.
- API de serviço `phases.test.start/move/step/restart/inspect/stop` usa o núcleo de física/cenário/objetivos.
- Testes Python e contrato Android adicionados, não executados; sem build.


### Editor Android: gatilhos e conexões visuais (CP-114)
- Adicionado construtor de regras por entidade com condições de proximidade, item e evento.
- Ações visuais para estado, evento, porta, ativação, coleta, soltar, empurrar e neutralização.
- Regras são preservadas em todos os tipos de entidade e conexões de eventos correspondentes aparecem tracejadas no canvas.
- Testes JUnit/Python e contrato adicionados, não executados; sem build.


### Editor Android: edição visual de sensores (CP-113)
- Inimigos exibem raio de detecção e cone FOV no canvas.
- Modos de arraste ajustam raio/ângulo com prévia; aplicar persiste os valores, cancelar descarta.
- Testes JUnit e contrato Python adicionados, não executados; sem build.


### Editor Android: edição visual de rotas (CP-112)
- Obstáculos móveis e inimigos podem entrar em modo de rota visual, com pontos por toque e prévia no canvas.
- Adicionados desfazer ponto, limpar, cancelar e aplicar; validação continua no `EditorDraft.updateBlock()`.
- Testes JUnit e contrato Python adicionados, não executados; sem build.


### Editor Android: desenho contínuo de caminhos (CP-111)
- Ferramenta Caminho desenha segmentos retos entre centros de células, inclusive diagonais, com espessura configurável.
- Toque cria segmento curto; arraste cria o segmento entre células. Paredes continuam com desenho retangular por arraste.
- Testes JUnit e contrato Python adicionados, não executados; sem build.


### Editor Android: biblioteca de prefabs reutilizáveis (CP-110)
- Criado repositório de modelos em `prefabs/` e API `prefabs.list/get/save/delete`.
- Android permite salvar seleção, listar, inserir por toque na grade e excluir com confirmação.
- IDs de grupos/pares de teletransportadores são remapeados ao inserir; referências externas/incompletas são recusadas.
- Testes Python/JUnit e contrato Android adicionados, não executados; sem build.


### Editor Android: grupos persistentes e rotação de grupos (CP-108/109)
- Adicionado `group_id` ao rascunho; IDs persistem em `metadata.grid_editor` e `PhaseEntity.group_id`.
- Seleção de um membro seleciona o grupo; agrupar/desagrupar, duplicação com identidade independente e rotação de 90° em torno do centro comum.
- Testes JUnit/Python e contratos adicionados, não executados; sem build.


### Editor Android: alinhamento e distribuição (CP-107)
- `EditorDraft` oferece alinhamento por seis âncoras e distribuição uniforme horizontal/vertical com validação de colisão, limites e A/B.
- Controles aparecem em seleção múltipla; distribuição exige três blocos.
- Removido argumento nomeado duplicado `targetEntityId` na cópia de bloco.
- Testes JUnit e contratos Python adicionados, não executados; sem build.


### Editor Android: hierarquia de entidades (CP-106)
- Adicionada lista horizontal selecionável de blocos por índice/tipo.
- Seleção sincroniza canvas e inspetor de propriedades; entidades em camadas ocultas/bloqueadas não podem ser selecionadas.
- Contrato automatizado adicionado, ainda não executado; sem build/validação física.


### Auditoria da Fase 17: desafios avançados e interações (CP-105)
- Confirmados runtime de armadilhas, saúde, inventário, chaves/portas, teletransportadores, patrulha/perseguição/guarda, CarrySystem e ObjectiveGraph.
- Registrada a semântica intencional de armadilha temporizada de disparo único e adicionado teste de contrato, ainda não executado.
- Documentadas limitações de interação manual, oclusão, combate e validação dos mapas compostos.
- Auditoria estática; sem testes, builds, benchmarks ou experimentos.


### Curriculum: retenção por linhagem e checkpoints finais (CP-104)
- Variações preservam metadados curriculares existentes, incluindo habilidades, coorte e transferência.
- Retenção agora é atribuída a descendentes atuais do demonstrador por meio do grafo de genealogia, sem cruzar habilidades entre indivíduos ou repetir avaliações concluídas.
- Estado curricular final (scheduler, habilidades, retenção, transferência e coortes) recebe checkpoint próprio.
- Split de treino/avaliação rejeita identidades de fase/revisão duplicadas ou ligadas a fontes inconsistentes.
- Testes de regressão adicionados, não executados; nenhum build/experimento realizado.


### Memória: importação, merge e validação de evidências (CP-103)
- `CollectiveMemory.import_json()` agora rejeita status `validated` sem duas fontes individuais distintas e evidências completas de state/action/consequence.
- Importações de candidatos agora combinam evidências de bancos distintos, recalculam validação e criam uma única reivindicação de +2 para a primeira evidência.
- Promoção de candidato com payload incompleto reconstrói state/action/consequence a partir da primeira evidência independente completa.
- Atualizada a documentação da arquitetura 2+X, dos bancos auxiliares por experimento e do TTL/arquivamento do chat.
- Testes de regressão adicionados, não executados; nenhum build ou experimento realizado.


### Evolução: generalização multi-execução e checkpoint temporal (CP-102)
- `PopulationEvaluator.evaluate_generalization()` agora agrega todas as repetições por fase, sem sobrescrever resultados de seeds/episódios anteriores; expõe contagens de execuções/sucessos e médias.
- Checkpoints de geração agora preservam `SimulationConfig.max_duration_seconds`; checkpoints antigos continuam compatíveis com o default `None`.
- Removida chave duplicada `hard_memory_limit_bytes` dos metadados de execução.
- Testes de regressão adicionados, não executados. Nenhum build ou experimento realizado.


### População: padrão de dez indivíduos e auditoria da Fase 13 (CP-101)
- Alinhado o executor A→B à população de referência: o padrão de `--population-size` passou de 5 para 10; valor explícito continua aceito.
- Auditoria confirmou isolamento de mundos/cérebros, seeds determinísticas, lockstep, lote headless, threads opcionais, execução cooperativa em duas fases, estados e limites de recursos.
- Visualização simultânea permanece na Fase 24; nenhum benchmark de paralelismo foi presumido.
- Auditoria estática, sem testes, builds ou experimentos.


### Auditoria da Fase 12: indivíduo neural e aprendizado individual (CP-100)
- Confirmado o ciclo neural, experiência por transição, métricas separadas, snapshots e persistência do cérebro.
- Documentados os produtores automáticos de descoberta e a ausência de chamadores de `report_wrong_path()`; colisões não são classificadas como erro semântico.
- Registrada a lacuna de integração da comparação antes/depois no laboratório e a visualização individual reservada à Fase 24.
- Auditoria estática, sem testes, builds, benchmarks ou experimentos.


### Cérebro neural: ciclo de vida e persistência (CP-099)
- Adicionados testes dedicados para inicialização determinística, clone independente, serialização/restauração, FileBrainRepository e NetworkInspector.
- Testes escritos, não executados conforme a instrução da missão.


### Sensores: auditoria de observação e registro (CP-098)
- Confirmada dimensão padrão de 26 entradas, configuração declarativa, máscaras determinísticas e registro da observação efetivamente entregue ao cérebro.
- Registrado que o overlay visual Android permanece pendente na Fase 24.


### Sensores: percepção opcional das bordas do mundo (CP-096)
- Adicionado WorldBoundarySensor com distâncias normalizadas às quatro bordas, configurável por agent_sensors.
- PhaseLoader injeta os limites reais da fase; a suite padrão de 26 entradas não muda.
- Testes de integração escritos, não executados.


### Ambiente de referência: auditoria da Fase 9 (CP-095)
- Auditoria confirmou mapas, sessão manual, controlador aleatório reproduzível, execução headless, limites de episódio, reinício e registros.
- Incluídos CP-093 (limite temporal) e CP-094 (trajetória persistida). Validação final permanece pendente.


### Episódios: persistência da trajetória (CP-094)
- EpisodeRecorder grava posição inicial e posição por tick no campo trajectory do JSON do episódio.
- Coordenadas, tick e identidade do indivíduo são validados.
- Teste de regressão adicionado, não executado.


### Episódios: limite de duração simulada (CP-093)
- Adicionado max_duration_seconds opcional e validado em SimulationConfig.
- EpisodeRunner diferencia time_limit de step_limit e inclui ambos os limites no evento de timeout e nos metadados do episódio.
- Testes de regressão escritos, não executados conforme a instrução da missão.


### Objetivos e lógica de fases: auditoria do grafo e runtime (CP-092)
- Confirmada a cobertura de tipos de objetivos, grupos/dependências all/any, condições, eventos, validação de ciclos e sessão manual sem cérebro.
- Documentadas as capacidades e a lacuna restante do editor visual de nós/inspeção Android.
- Auditoria sem alteração no código de produção. Testes/build não executados.


### Entidades de cenário: auditoria de comportamentos e regras (CP-091)
- Documentada a cobertura real do núcleo: patrulha, perseguição, guarda, estados, objetivos por entidade, condições de proximidade/inventário/evento e ações configuráveis.
- Registradas as limitações reais: perseguição sem oclusão por paredes; construtor visual de regras e overlays permanecem na Fase 24.
- Auditoria não exigiu alteração no código de produção. Testes/build não executados.

### Memória coletiva: confirmação independente de descobertas (MEM-02, parcial)
- Descobertas permanecem candidatas até duas fontes individuais distintas confirmarem o mesmo contexto com evidências próprias.
- Repetições do mesmo indivíduo não contam como confirmação independente; a validação manual também respeita o limiar.
- A recompensa +2 é reivindicada uma única vez para a primeira evidência quando a descoberta é promovida.
- O executor A→B aplica a reivindicação ao autor original e registra o ajuste tardio no log, inclusive após o encerramento da vida.
- Schema v3 migra registros antigos de fonte única para candidatos sem apagar o histórico. Testes adicionados, não executados.

### Memória coletiva: identidade canônica de evidência semântica (MEM-01, parcial)
- A consolidação agora identifica a evidência pela mensagem de origem (`sender_id`, `episode_id` e `message_id`), não pelo receptor que a interpretou.
- Receber a mesma mensagem em vários indivíduos deixa de multiplicar a contagem global de evidências; mensagens de origem diferentes permanecem independentes.
- Adicionado teste de regressão para dois receptores consolidando a mesma mensagem. Não executado; reservado à validação final.

### Editor de fases: auditoria das propriedades de piso (CP-090, parcial)
- Confirmado que o catálogo define width, height e color para floor; dimensões e cor já são editáveis, persistidas, validadas e carregadas como RectangleVisual.
- Não existe requisito catalogado para material/surface nem comportamento físico adicional; o piso continua overlay não bloqueante.
- safe_zone e platform cobrem as áreas especiais atualmente definidas. Testes/build/validação física permanecem pendentes.

### Editor de fases: paleta integrada ao canvas (CP-089, parcial)
- A faixa de ferramentas agora flutua sobre a parte inferior do canvas, com rolagem horizontal e seleção direta.
- A Biblioteca permanece como consulta de detalhes, mas não é necessária para escolher ferramentas.
- Previews de forma e cor são derivados do catálogo declarativo, com fallback para ferramentas sem entidade.
- Contrato estático adicionado. Testes e build não executados.

### Editor de fases: previews visuais na paleta (CP-088, parcial)
- A faixa de ferramentas exibe glifos e amostras de cor por tipo; a Biblioteca mostra forma e cor do catálogo declarativo.
- Os previews usam `shape` e `preview_color` do catálogo, mantendo a representação visual alinhada com os tipos do núcleo.
- Validação visual em aparelho e refinamentos de organização/interação da paleta permanecem pendentes; nenhum teste/build foi executado.


### Editor de fases: cores customizadas para piso e caminho (CP-087, parcial)
- `floor` e `path` agora aceitam cor hexadecimal `#RRGGBB` configurável no painel; `path` mantém espessura contínua.
- Catálogo declarativo, rascunho, serialização, `grid_phase.py`, validação semântica e renderização Android preservam e aplicam a cor.
- Testes Python/JUnit adicionados para round-trip e cores inválidas. Não executados; build Android não executado.
- Paleta integrada ao canvas e previews mais ricos continuam pendentes.


### Editor de fases: espessura contínua de caminhos (CP-086, parcial)
- `path` agora mantém comprimento/orientação da seleção em grade e usa espessura física contínua configurável em unidades do mundo.
- UI expõe o campo, mostra prévia durante posicionamento e desenha o overlay com dimensões físicas; rascunho e metadado preservam a espessura.
- `grid_phase.py` valida espessura, calcula dimensões físicas/limites rotacionados e gera o overlay sem bloquear navegação.
- Corrigido hit-test e culling de caminhos rotacionados para usar o centro e os limites físicos, sem confundir a caixa de seleção em grade com a faixa desenhada.
- Testes Python/JUnit adicionados para round-trip, dimensões, limites e não bloqueio. Não executados; build Android não executado.
- Propriedades avançadas de `floor` e paleta integrada ao canvas continuam pendentes.


### Editor de fases: seleção de pares de teletransportadores (CP-085, parcial)
- Adicionado vínculo direto recíproco por ID entre teletransportadores, seleção visual de `block-XXXX` no painel e ação de desvincular.
- O núcleo valida destinos diretos, preserva compatibilidade com `pair_id` e mantém pareamento automático por ordem para entradas restantes.
- Testes Python/JUnit adicionados para seleção, round-trip, fallback, reciprocidade e referências inválidas. Não executados; build Android não executado.


### Editor de fases: inimigos editáveis (CP-084, parcial)
- Adicionado `enemy` como ferramenta circular com comportamentos patrol, pursue e guard; propriedades de raio, rota, velocidade, ciclo, alvo, alvo protegido, alcance de detecção, FOV, raio de guarda e objetivo.
- Rotas de patrulha são desenhadas no canvas; rascunho, serialização, validação do grid e PhaseValidator preservam e verificam configurações/referências.
- `PhaseLoader` integra os comportamentos existentes e resolve `$agent` para o indivíduo criado quando solicitado.
- Testes Python/JUnit adicionados para comportamentos, round-trip, referências, alias e rejeição de dados inválidos. Não executados; build Android não executado.
- Permanecem pendentes: seleção explícita de pares de teletransportador e refinamento da paleta visual.


### Editor de fases: propriedades de armadilhas e zonas (CP-083, parcial)
- `trap` e `damage_zone` agora permitem editar raio, dano, gatilho (contato/proximidade/temporizado), alcance e atraso; `safe_zone` permite editar raio.
- Rascunho, serialização, validação do núcleo, hit-test, renderização e carregamento runtime preservam os valores; `TrapState`/`CircularZone` recebem as propriedades.
- Testes Python e JUnit adicionados para round-trip, runtime e valores inválidos. Não executados; build Android não executado.
- `enemy` e integração visual completa do catálogo continuam pendentes.


### Editor de fases: obstáculos móveis (CP-082, parcial)
- Adicionado `moving_obstacle` à ferramenta do editor, com rota por centros de células, velocidade e modo cíclico.
- A rota aparece no canvas e é serializada em coordenadas do mundo; o rascunho valida quantidade, distinção dos pontos e folga segura nas bordas.
- `grid_phase.py` aceita e valida o elemento; `PhaseValidator` verifica limites; `PhaseLoader` usa `PatrolPath`/`PatrolBehavior` já existentes.
- Testes Python e JUnit adicionados para persistência, carregamento, movimento e rejeição de rotas/configurações inválidas. Não executados; build Android não executado.
- `enemy` e propriedades específicas de armadilhas/zonas continuam pendentes.


### Editor de fases: auditoria de reabertura (CP-081)
- Corrigido `docs/ANDROID.md`: fases criadas pelo editor podem ser reabertas e atualizadas preservando ID e incrementando revisão quando `metadata.grid_editor` está presente.
- Fases antigas/externas sem o metadado canônico permanecem visualizáveis, mas não são reconstruídas por aproximação.
- Inspecionados fluxo Compose, rascunho, histórico, ViewModel, repositório Android, conversão Python, validação e codec. Nenhuma alteração de produção; testes/build não executados.


### Física 2D: sincronização da documentação (CP-080)
- `docs/PHYSICS.md` foi corrigido após inspeção do `PhysicsSystem`: colisão retângulo-retângulo e limites para corpos retangulares já existem; broad phase usa sweep-and-prune por AABB.
- Documentada a distinção entre subpassos de até 0,2 unidade e CCD analítica, que ainda não existe.
- Nenhuma alteração de código de produção; testes/benchmarks não executados nesta missão.


### Motor de simulação: orçamento explícito de ticks (CP-079, parcial)
- `SimulationRunner.advance_ticks(tick_budget)` executa uma quantidade explícita de ticks por ciclo de coordenação, mantendo o `fixed_delta_seconds` invariável.
- `advance_frame` continua disponível para execução em tempo real; o orçamento explícito não depende do relógio de parede.
- Adicionados testes de contrato para quantidade exata de ticks, pausa/retomada, orçamento zero e entradas inválidas. Os testes não foram executados nesta missão e estão reservados à validação final.
- Pendente: integrar o orçamento ao coordenador/UI, desacoplar descarte de quadros atrasados e completar auditoria/benchmark visual versus headless.

## [Unreleased] - 2026-12-03
### Sincronização documental e validação multi-geração
- Criado `docs/AUTOMATED_TESTS.md`, com escopo do workflow, mapa da suíte Python, resultado mais recente e lacunas de cobertura.
- Criada auditoria de sincronização documental em `docs/audits/AUDIT_DOCUMENTATION_SYNC_2026-12-03.md`.
- CI #267 corrigiu a configuração ABI/Chaquopy, mantendo `ndk.abiFilters` e removendo o bloco redundante de splits ABI; o APK debug atual inclui as ABIs selecionadas no `nlgAbis`, sem APKs separados por ABI. CI #268–#270 aprovaram a regressão multi-geração e o build APK debug.
- CI #270 aprovou a regressão multi-geração; CI #271 repetiu a suíte Python com 491 aprovados, 2 ignorados, 1 aviso e 9 subtests, compilou o APK debug e publicou o artefato.
- A regressão verifica execução e deslocamento em descendentes das gerações 1 e 2, sem injetar estratégias. Não comprova aprendizagem do objetivo.
- Atualizados README, roadmap, resultados de testes, Android e retomada. A regra vigente permite testes durante o desenvolvimento.
- Sem release; validação física Android e experimento quantitativo de aprendizagem permanecem pendentes.

# Changelog

## [Unreleased] - 2026-12-02
### Release multi-ABI, assinatura e SBOM Android (CP-078)
- Preparada seleção de ABIs via `nlgAbis`/`ndk.abiFilters` e assinatura release opcional via NLG_RELEASE_*; nenhum segredo/keystore é armazenado no repositório. O split de APK por ABI foi removido posteriormente por conflito com Chaquopy.
- Criado procedimento de release em docs/ANDROID_RELEASE.md.
- SBOM SPDX agora pode incluir plugins/bibliotecas diretos do version catalog Android, Kotlin stdlib, Chaquopy runtime e Gradle Wrapper via --android-gradle.
- O build debug já resolve o grafo Gradle, mas o gerador SBOM ainda não exporta BOM-managed/transitivas; inventário nativo permanece por ABI e com licenças NOASSERTION até confirmação.
- Licenças diretas documentadas: AndroidX/Kotlin/Gradle/AGP Apache-2.0, Chaquopy MIT, JUnit EPL-1.0.
- Sem build, assinatura, inventário de APK/AAB ou geração de SBOM executados.


## [Unreleased] - 2026-12-02
### Protocolo de benchmark Android (CP-077)
- Documentado protocolo de medições repetíveis para MLP, sensores/raios, física/colisões, geração completa, execução em segundo plano e recuperação.
- Definidas três classes de aparelhos, aquecimento, quantidade mínima de execuções, métricas P50/P95, throughput, PSS/RSS, bateria e estado térmico.
- Nenhum benchmark físico executado; seleção de hotspots e portabilidade Kotlin continuam bloqueadas até existirem medições reais.


## [Unreleased] - 2026-12-02
### Perfis adaptativos de recursos móveis (CP-076)
- Adicionados os perfis Econômico, Equilibrado e Desempenho à criação de experimentos, com limites máximos de população 8/16/32.
- Cada preset é convertido para `ExecutionBudget` com limite de população, passos, tempo por geração, memória residente e um worker serial.
- A geração ao vivo também aplica os limites de passos/tempo/RSS e o ciclo de vida de RLIMIT_AS; uma geração parcial não chega à avaliação/reprodução.
- O teto de memória usa PSS atual do processo e folga calculada pela memória disponível; Battery Saver/temperatura moderada reduzem um nível e temperatura severa força Econômico.
- A UI valida a população contra o perfil efetivo aplicado. Os limites são persistidos nos metadados do experimento pelo núcleo.
- Valores ainda são heurísticos, não calibrados por benchmark. Sem build/testes/teste físico nesta etapa.


## [Unreleased] - 2026-12-02
### Serviço Android em primeiro plano e retomada (CP-075)
- Criado `ExperimentForegroundService` com notificação persistente, `PARTIAL_WAKE_LOCK` durante a execução, ação para parar na fronteira da geração, recuperação do ID após recriação do processo e encerramento correto após o comando de parada.
- A tela de Experimentos ganhou a ação **Segundo plano** e sincroniza o estado ao reabrir e ignora estado antigo após force-stop; o cartão bloqueia ações concorrentes/exclusão e permite solicitar parada; falhas são reportadas no Snackbar e em notificação final. O serviço retoma sessões persistidas, executa gerações rápidas ou continua uma geração ao vivo sem depender da Activity.
- A retomada usa `experiments.resume`; o núcleo mantém checkpoint de entrada/diário de recuperação e grava a próxima população na conclusão da geração. Uma geração interrompida é retomada da última fronteira íntegra.
- Declarado foreground service `specialUse` e permissões Android correspondentes; a justificativa e a elegibilidade de distribuição ainda precisam de validação.
- Sem build/testes/teste em dispositivo nesta etapa, conforme a regra de validação somente ao final do roadmap.


## [Unreleased] - 2026-12-02
### Armazenamento Android e NLGBundle (CP-074)
- Adicionada aba Dados com exportação para destino escolhido no Storage Access Framework e importação a partir de arquivo selecionado.
- A importação verifica o pacote antes de adicioná-lo e não sobrescreve dados existentes; a cópia temporária em `inbox/` é removida ao final.
- A exportação gera o bundle em `exports/` no diretório privado e copia os bytes para o URI escolhido; caminhos são confinados ao projeto.
- Integração escrita diretamente no GitHub; build/testes e validação em dispositivo continuam pendentes.


## [Unreleased] - 2026-12-02
### Reparo de estabilidade e contratos do CI (#202/#203)
- Corrigida a escala mini-grid para respeitar o fator de velocidade da fase e manter uma mini-célula por tick em diferentes intervalos temporais; o experimento A-B agora usa fator explícito 1.0.
- Alertas de repetição são compartilhados por identificador opaco derivado do mapa/célula, sem coordenadas brutas no chat coletivo.
- O Observatório agora inclui as vidas no payload JSON, permitindo renderizar a linha do tempo, eventos, observações, ações e traces.
- Fixtures atualizadas para o sanitizador de mensagens, privacidade de episódios, tipos atuais do editor e assinatura ampliada da paleta Kotlin.
- CI #208 aprovado: 490 testes Python passaram, 2 foram ignorados, 1 aviso e 9 subtestes; compilação Gradle do APK debug concluída com sucesso e artefato publicado. JUnit e teste manual em dispositivo não foram executados.

## [Unreleased] - 2026-12-02
### Movimento visual contínuo no mapa ao vivo (CP-073)
- Interpolação linear dos marcadores entre estados recebidos, com duração adaptada à velocidade selecionada.
- Somente apresentação Android; ticks, cérebro, física, colisões, pontuação e trilhas reais permanecem inalterados.
- Sem build, testes ou simulação; commit sem disparo automático de CI conforme validação reservada ao marco final.

## [Unreleased] - 2026-12-02
### Pareamento explícito de teletransportadores (CP-072)
- Editor com ID de par; validação exige exatamente dois elementos por ID e cria destinos recíprocos independentes da ordem de criação.
- Compatibilidade com rascunhos antigos sem IDs preservada; propriedades vazias continuam omitidas na serialização do rascunho para preservar o contrato anterior.
- Regressões Python/Kotlin escritas, NÃO executadas.

## [Unreleased] - 2026-12-02
### Editor por grade: chave, porta, teletransportador e caixa (CP-071)
- Adicionados os quatro tipos à paleta Android, renderização e rascunho persistido com propriedades específicas.
- phases.create_from_grid converte os tipos em entidades do runtime; porta/caixa bloqueiam navegação, chave/teletransportador não. Referências de chave/porta são validadas e teletransportadores são ligados em pares recíprocos.
- Propriedades editáveis: key_id, estado da porta, destino perigoso/recarga e coleta automática/impulso máximo. Marcadores A/B podem compartilhar células com elementos não bloqueantes.
- Regressões Python/Android escritas, NÃO executadas. Sem build/testes/simulações.

## [Unreleased] - 2026-12-02
### Auditoria de causas terminais e penalidades (CP-070)
- Documentados os caminhos de -30 por terceira entrada na célula, -10 por pressão de exploração a cada limiar, -1 por caminho errado, morte por armadilha, morte por teletransportador perigoso e falha de objetivo.
- `episode_reason` diferencia falha de objetivo/agente, piso de pontuação e limite de passos; causa terminal deve ser confirmada pelos eventos do episódio.
- Inspeção somente estática. Nenhuma regra alterada; sem testes/build/simulação.

## [Unreleased] - 2026-12-02
### Auditoria estática da decisão neural e ação física (CP-069)
- Rastreado o fluxo de `forward_with_trace`, clonagem, mutação, reprodução, conexão do cérebro e execução dos membros ativos. Nenhum desvio específico de geração ou defeito estático de conexão foi encontrado.
- Confirmado que o corpo circular normaliza vetores acima de 1e-12; saída pequena não significa movimento lento. O gatilho de inatividade exige ação física ≤1e-4 e deslocamento ≤1e-6 por dez passos.
- Confirmado que `CoreService` desliga replay episódico e não liga replay de ação coletiva no aplicativo.
- Inspecionados também integração física por subpassos, resolução de colisões e reset de episódio. Reset cria corpo/estado de movimento novo, reconecta o mesmo cérebro e preserva políticas/configurações. Nenhum defeito estático definitivo foi encontrado.
- Fortalecida a regressão `test_descendants_receive_neural_actions_and_move_after_generation_zero`: agora exige movimento de todos os membros em 1→3 e ausência de replay no serviço. Escrita, NÃO executada.
- Auditoria somente documental. Causa raiz dos descendentes imóveis ainda não confirmada. NÃO executado: testes, build, benchmark ou simulação.

## [Unreleased] - 2026-12-02
### Diagnóstico da política de vida no quadro ao vivo (CP-068, parcial)
- O quadro expõe `penalty_regime`, política de vida efetiva (`max_steps`/`minimum_score`) e `episode_reason`.
- Rastreio do serviço: experimento novo sem parâmetro `life_policy` recebe `IndividualLifePolicy()` (1000 passos, piso -30); retomada lê o manifesto e também recorre ao padrão do núcleo se ausente.
- No regime legacy, dez ticks sem deslocamento e com ação praticamente nula aplicam -50; a política padrão então encerra por `score_floor` no mesmo tick. É uma causa plausível para o relato se os descendentes estiverem emitindo ação nula, mas ainda não foi observado em execução.
- Apenas telemetria; sem alteração de movimento, pontuação ou sobrevivência. NÃO executado nem validado.

## [Unreleased] - 2026-12-02

### Diagnóstico de imobilidade e penalidade (CP-067, parcial)
- O quadro ao vivo classifica a causa observável de imobilidade: ação neural/física nula, contato bloqueando deslocamento, ausência de deslocamento sem contato ou movimento normal.
- Expõe se a penalidade de inatividade já foi aplicada. A inspeção estática confirmou que a penalidade legada de -50 exige 10 passos sem deslocamento e com ação praticamente nula; ação não nula bloqueada por colisão não aciona esse gatilho.
- Apenas telemetria. Pontuação, movimento, sobrevivência e decisões neurais não foram alterados. NÃO executado nem validado.


### Evolução: diagnóstico de decisão e movimento dos descendentes (CP-061, parcial)
- `EpisodeRunner` mantém a última ação física e o deslocamento efetivamente produzido em cada tick.
- O quadro ao vivo expõe modo e velocidade efetiva de movimento, norma da observação, saída neural bruta, origem/registro de eventual ação recuperada da memória, ação física selecionada, magnitude, deslocamento e contador de imobilidade por indivíduo. Isso separa entrada sem sinal, cérebro silencioso, substituição da ação por memória e bloqueio físico.
- Adicionado teste de regressão que conclui a geração 0 e acompanha as gerações 1, 2 e 3, verificando observações, saídas neurais finitas e deslocamento físico.
- A auditoria confirmou que `PopulationBreeder` clona/muta e conecta os cérebros e que `PopulationRunner` executa observação, decisão e passo nas gerações seguintes. **Causa concreta encontrada e corrigida:** `_configure_mini_grid_movement()` dividia a velocidade-base por 10, embora a distância desejada por tick seja 0,1 unidade de mundo. Isso deixava o deslocamento em apenas 0,001667 unidade por tick com `fixed_delta_seconds=1/60`, 60 vezes menor que a mini-célula esperada. É um defeito de escala concreto que pode explicar a aparência de imobilidade; ainda não foi confirmado como causa única do sintoma específico das gerações posteriores. A velocidade agora é convertida por `1 / (subdivisions * fixed_delta_seconds)`, produzindo 0,1 unidade por tick no fator padrão. A confirmação empírica ainda depende da execução final dos testes e da simulação.
- Teste existente de uma mini-célula por tick e nova regressão com `fixed_delta_seconds` de 1/30, 1/60 e 1/120 adicionados/atualizados, NÃO executados. Nenhuma simulação, build ou benchmark executado.

### Evolução: distinguir imobilidade por colisão (CP-066, parcial)
- O quadro ao vivo agora expõe a velocidade física atual de cada indivíduo e os contatos de colisão que envolvem seu corpo, incluindo entidade atingida, causa e penetração.
- Inclui o indicador `movement_blocked_by_contact`, derivado de ação não nula, deslocamento praticamente nulo e contato no último passo. Não injeta movimento, não altera a escolha neural e não muda pontuação ou regras de sobrevivência.
- Objetivo: separar diagnóstico de cérebro sem saída, conversão de ação em velocidade e bloqueio físico. Implementação estática concluída; nenhuma execução, teste, build ou simulação foi realizada.

### Editor Android: base de posicionamento contínuo (CP-060, parcial)
- `GridBlock` agora carrega `offsetX`/`offsetY` contínuos em unidades de célula, normalizados em `[-0.5, 0.5)`; valores antigos continuam equivalentes a zero.
- O editor expõe os dois deslocamentos nas propriedades do bloco, aplica validação finita/intervalar e desenha o centro com os offsets.
- O payload JSON envia `offset_x`/`offset_y`; o núcleo Python valida os valores, usa o centro deslocado na entidade física, aplica limites geométricos e amplia a rasterização de pathfinding para capturar células vizinhas.
- Clipboard e operações por cópia preservam os campos porque clonam o `GridBlock`; a edição livre ainda é por propriedades numéricas, não por arraste subcelular.
- Fase 6: API `elements.catalog` passou a expor o catálogo declarativo do domínio, incluindo categoria, forma, cor de prévia, suporte a rotação e contratos tipados de propriedades; o cliente Android ganhou modelos/parser, método de repositório e carregamento no estado do app. Testes Python e JUnit adicionados, NÃO executados. A biblioteca do editor Android agora consulta o catálogo remoto e apresenta os 16 tipos, categorias, formas e contratos de propriedades; `wall`, `obstacle` e `damage_zone` já podem ser selecionados a partir dela. Piso, caminho e plataforma também foram ligados ao modelo do editor, renderização, validação de bloqueio e conversão de fase; pisos/caminhos são overlays não bloqueantes, plataformas são sólidas. Testes Python/JUnit adicionados, NÃO executados. Armadilha e zona segura também foram adicionadas como formas circulares, com hit-test circular, raio padrão do catálogo, limites geométricos e persistência para o `PhaseLoader`; zonas circulares não bloqueiam pathfinding nem recebem rotação sem efeito. Testes Python/JUnit adicionados, NÃO executados. Elementos restantes continuam sinalizados como “Em integração”.
- CP-060 avançou: `moveBlock`/`moveBlocks` agora verificam limites geométricos reais e colisões por células cobertas, incluindo células vizinhas alcançadas por offsets; criação de blocos, duplicação individual, rotação, edição de propriedades, clipboard e duplicação em grupo usam a mesma colisão geométrica. O canvas Android agora converte o arraste em delta fracionário de célula e move blocos/grupos sem encaixe forçado, normalizando a parte inteira no par `col`/`row` e a fração em `offset_x`/`offset_y`. Regressões JUnit para colisão subcelular, limites, deslocamento fracionário, normalização e grupo adicionadas, NÃO executadas.
- Testes Kotlin/Python adicionados, NÃO executados. Nenhum build ou benchmark executado.



## [Unreleased] - 2026-12-02

### Auditoria do posicionamento livre no editor Android (CP-059, análise)
- Confirmado que `EditorDraft.GridBlock` e `GridCell` usam coordenadas inteiras; `PhaseEditorScreen` converte o toque em célula por `floor()` e desenha o bloco a partir do footprint inteiro.
- `EditorDraft.toParams()` serializa `col` e `row` inteiros. `grid_phase._block()` rejeita coordenadas não inteiras, e `build_grid_phase()` deriva a posição física do centro do footprint, sem consumir offset livre.
- O modelo geral `PhaseDocument`/`Transform2D` aceita posição contínua, mas essa capacidade ainda não atravessa o fluxo do editor em grade.
- Decisão: não implementar um deslocamento apenas visual. O recurso exige mudanças coerentes em serialização, modelo Kotlin/Python, geometria/limites/colisões, hit-testing, renderização, pathfinding, clipboard, edição em grupo, undo/redo e salvamento/reabertura.
- Nenhum teste, build ou benchmark foi executado.

## [Unreleased] - 2026-12-02

### Editor Android: rotação arbitrária de blocos (CP-058, parcial)
- O campo “Ângulo °” aceita valores decimais de 0° até menos de 360°; o modelo Kotlin e o núcleo Python já representam e validam ângulos arbitrários.
- A interseção entre bloco rotacionado e células, o footprint, a validação de sobreposição, o pathfinding e o `Transform2D.rotation_radians` preservam a orientação no mundo.
- Adicionados controles de rotação incremental de −15°/+15° e zeragem do ângulo, sem remover a entrada numérica precisa nem o giro rápido de 90°.
- Testes JUnit/Python para ângulos arbitrários já existem e NÃO foram executados; build Android não executado.

## [Unreleased] - 2026-12-02

### Editor Android: edição dos pontos A/B (CP-057, parcial)
- A ferramenta “Objetos” agora seleciona os pontos únicos A/B além dos blocos, com destaque visual do ponto selecionado.
- Arrastar um ponto selecionado move sua posição; a operação reutiliza a validação do rascunho para respeitar limites, unicidade entre A/B, colisões com blocos e proteção da camada Principal.
- O ponto selecionado pode ser excluído pela ação contextual; não há duplicação de A/B porque o modelo exige exatamente um ponto de partida e um de chegada.
- Testes Kotlin adicionados para reposicionamento, rejeição de posições inválidas e exclusão sem afetar o outro marcador. NÃO executados; build Android não executado.

## [Unreleased] - 2026-12-02

### Editor Android: seleção independente de células (CP-056, parcial)
- Adicionada ferramenta “Células”, separada da seleção de objetos/blocos.
- Toque alterna a seleção de uma célula; arraste seleciona um retângulo inclusivo, limitado à grade. A seleção pode ser limpa sem alterar o documento da fase.
- A seleção possui teto de 10.000 células para evitar alocação excessiva em grades grandes; seleções maiores são recusadas.
- Testes unitários Kotlin adicionados para alternância, retângulo, recorte de borda e limite. NÃO executados; build Android não executado.

## [Unreleased] - 2026-12-02

### Editor Android: histórico de refazer (CP-055, parcial)
- O histórico do rascunho foi extraído para `DraftHistory`, com pilhas simétricas de undo/redo e limite de 100 snapshots por trilha.
- Desfazer move o estado atual para a pilha de refazer; refazer restaura o snapshot seguinte e repõe o estado anterior na pilha de desfazer.
- Uma nova edição depois de desfazer limpa a trilha de refazer, evitando reaplicar alterações de um ramo abandonado.
- Os botões “Desfazer” e “Refazer” refletem a disponibilidade das respectivas pilhas no editor.
- Testes unitários Kotlin adicionados para ciclo undo/redo, ramificação, histórico vazio e limite. NÃO executados; build Android não executado.

## [Unreleased] - 2026-12-02

### Editor Android: camadas visuais, visibilidade e bloqueio (CP-054, parcial)
- O editor permite criar e selecionar camadas, alternar visibilidade e bloquear/desbloquear edição.
- Blocos recebem `layer_id`; camadas e propriedades `visible`/`locked` são enviadas pelo editor e persistidas pelo `grid_phase.py` no `PhaseDocument.layers` existente.
- Camadas ocultas não são desenhadas nem selecionáveis/editáveis; camadas bloqueadas não permitem criação, movimento, rotação, atualização ou exclusão. A camada Principal também protege/oculta os marcadores A/B.
- Ocultar é apenas visual: blocos ocultos continuam participando da colisão e da análise de alcançabilidade. Bloquear é uma regra do editor e não altera a física.
- Testes Kotlin e Python adicionados para persistência, validação, visibilidade e bloqueio. NÃO executados; build Android não executado.
- Próximo submódulo da Fase 5: completar refazer (undo/redo) e seguir a ordem do Roadmap.

## [Unreleased] - 2026-12-02

### Editor Android: painel contextual de propriedades (CP-053, parcial)
- A ferramenta Selecionar agora exibe propriedades do bloco único selecionado: tipo (parede, obstáculo ou perigo), largura, altura, posição e rotação.
- `EditorDraft.updateBlock()` aplica alterações de tipo/dimensões somente se a forma rotacionada permanecer dentro da grade, não cobrir A/B e não sobrepor outros blocos.
- Testes JUnit adicionados para edição válida e recusa de dimensões conflitantes. NÃO executados; build Android não executado.
- Propriedades avançadas de cada tipo e painel completo de entidades permanecem pendentes.

## [Unreleased] - 2026-12-02

### Editor Android: copiar e colar conjuntos de blocos (CP-052, parcial)
- Adicionada área de transferência local ao editor. “Copiar” captura todos os blocos selecionados; “Colar” recria o conjunto preservando tipo, dimensões, rotação e posições relativas, com deslocamento incremental para permitir colagens sucessivas.
- `EditorDraft.pasteBlocks()` recusa cópias fora da grade, sobre A/B, sobre blocos existentes ou acima do limite máximo, sem alterar o rascunho em caso de erro.
- Testes JUnit adicionados para preservação de arranjo/rotação e rejeição de colagem fora dos limites. NÃO executados; build Android não executado.

## [Unreleased] - 2026-12-02

### Editor Android: seleção múltipla e edição em grupo (CP-051, parcial)
- A ferramenta Selecionar agora alterna a seleção de vários blocos por toque e destaca todos os selecionados.
- `EditorDraft` adicionou `moveBlocks`, `duplicateBlocks` e `removeBlocks`, preservando posições relativas e validando limites, A/B, sobreposição e limite máximo de blocos.
- O editor permite arrastar um bloco selecionado para mover o grupo, duplicar o conjunto mantendo o arranjo e excluir os itens selecionados. Rotação continua disponível quando há apenas um bloco selecionado.
- Testes JUnit adicionados para movimentação, duplicação e remoção em grupo. NÃO executados; build Android não executado.

## [Unreleased] - 2026-12-02

### Editor Android: rotação de blocos integrada ao núcleo (CP-050, parcial)
- `GridBlock` passou a guardar `rotationDegrees` (0/90/180/270) e calcular sua ocupação real na grade. O editor oferece “Girar 90°” para o bloco selecionado e desenha a rotação ao redor do centro da área ocupada.
- `EditorDraft.toParams()` envia `rotation_degrees`; `service/grid_phase.py` valida os ângulos, considera a footprint rotacionada na colisão com A/B e na busca de caminho e cria `Transform2D.rotation_radians`, aproveitando a física retangular rotacionada já suportada pelo motor.
- Testes JUnit e Python adicionados para footprint, bloqueio de caminho, persistência do transform e rejeição de ângulos inválidos. NÃO executados; build Android não executado.
- Limite atual: rotação em passos de 90°; ângulos arbitrários, seleção múltipla, copiar/colar, propriedades e camadas permanecem pendentes.

## [Unreleased] - 2026-12-02

### Editor Android: seleção e operações sobre blocos (CP-049, parcial)
- `EditorDraft` agora oferece movimentação de blocos com preservação de tipo/tamanho e validação de limites, A/B e sobreposição; duplicação em célula adjacente com verificação de espaço; e exclusão por índice selecionado.
- `PhaseEditorScreen` ganhou ferramenta Selecionar, destaque visual do bloco, arraste para mover e ações Duplicar/Excluir. A ferramenta Mover continua dedicada ao pan/zoom da câmera.
- Adicionados testes unitários JUnit para movimento, colisão, duplicação e remoção. Testes e build NÃO executados conforme o prompt mestre.
- Fase 5 segue parcial: rotação, seleção múltipla, copiar/colar, propriedades, camadas, edição completa de fases existentes e refazer ainda pendentes.

## [Unreleased] - 2026-12-02

### Observatório com histórico integral das vidas (CP-048, implementação em andamento)
- O repositório episódico existente já persistia o `record_json` completo no encerramento de cada vida. O Observatório agora lê esse registro em modo SQLite somente leitura, sem duplicar nem migrar os dados.
- `render_spatial_map.py` aceita `--episodes-database` opcional e carrega eventos, observações, ações, traces neurais, metadados, métricas, resultado, pontuação e estados inicial/final.
- A página HTML ganhou histórico por vida, com filtros por indivíduo, geração e episódio e linha do tempo ordenada por tick. O mapa espacial global e seus filtros continuam preservados.
- Adicionados testes em `tests/test_spatial_map_observatory.py` para leitura completa e renderização. NÃO executados conforme o prompt mestre; não houve build ou benchmark.
- Uso: acrescentar `--episodes-database <caminho-do-sqlite-episodico>` ao comando documentado em `docs/SPATIAL_MAP_OBSERVATORY.md`.
- Próximo submódulo: voltar à próxima pendência executável do Roadmap oficial, sem antecipar validação final.

## [Unreleased] - 2026-12-02

### Fronteira entre memória individual e coletiva (CP-047, implementação em andamento)
- A consulta episódica agora filtra sempre pelo ID do próprio indivíduo. A flag `shared_episodic_memory` permanece somente para compatibilidade com checkpoints antigos e não amplia a consulta.
- A consulta `CollectiveMemory.query_for_agent()` remove estados/observações brutas, ações, vetores, coordenadas, posições, direções e rotas. O acervo completo de evidências permanece preservado para auditoria do pesquisador.
- O replay de ações da memória coletiva foi desligado no `EvolutionCoordinator`; `memory_replay_enabled` continua disponível para replay episódico privado.
- O canal `WorldKnowledgeMemory` filtra recursivamente campos de ação e localização na publicação e na leitura, inclusive mensagens antigas. Mensagens novas `area-discovery` são recusadas; descobertas de novas células passam a ser comunicadas como `experience-note`, sem coordenadas. Mensagens antigas desse tipo permanecem armazenadas, mas não são entregues aos cérebros.
- `CollectiveExperienceDeposit` também sanitiza eventos arquivados e linhas de base herdadas, sem alterar os registros históricos originais.
- Adicionados `tests/test_collective_memory_boundaries.py` cobrindo consulta privada, filtragem de evidências, rejeição de mensagens espaciais e sanitização de mensagens/depósitos antigos. Testes NÃO executados conforme o prompt mestre; builds e benchmarks também não executados.
- Próximo submódulo: Observatório com histórico integral de cada vida (observações, ações, eventos e resultados), preservando a separação entre dados do pesquisador e conhecimento disponível aos agentes.

## [Unreleased] - 2026-11-30

### Ciclo de vida da mensagem e histórico do chat: C3, C1, C2 e C4 (CP-046)
- Origem: `docs/CORRECOES_CHAT_E_TURNOS.md`, módulos M3 e M4. A implementação foi validada na suíte completa após a aplicação do ZIP CP046.
- C3 (resolvido pela leitura do código): no serviço ao vivo `individual_memory` não é atribuída, mas a descoberta já chega ao banco geral porque o coordenador liga `collective_memory.classify_and_record` como `discovery_classifier`, que roda em `report_discovery` antes de publicar `area-discovery`. Para o remetente continuar com a informação mesmo se ninguém a ler, `engine/episode.py` ganhou `_record_own_publication`, chamado antes de publicar `repeated-cell-warning`, `inactivity-warning` e `interaction-result` (só quando há `individual_memory`, isto é, no 2+X). `transition-evidence` já passava por `semantic_memory.record_outcome`. No serviço ao vivo, o que não tem banco individual é garantido pelo arquivamento antes de apagar (C1).
- C1 (`memory/world_knowledge.py`): `configure_message_lifecycle(ttl_rounds=2, archiver=...)`. A mensagem publicada na rodada *r* fica legível nas rodadas *r+1* a *r+TTL* e é apagada no fim da rodada *r+TTL*, dentro da transação da rodada (depois do descarregamento da fila de V4). Desvio do plano escrito: o TTL conta **rodadas** (marca do último `message_id` por rodada e mapa), não a coluna `tick`, porque o `tick` da mensagem é o da vida de cada indivíduo e reinicia a cada nascimento; não serve de relógio comum. Antes de apagar, o `archiver` recebe as mensagens; se ele falha, a rodada inteira é desfeita e nada é apagado. IDs nunca reiniciam. Desligado por padrão (`None`), para não mudar quem não pediu; padrão do parâmetro: `DEFAULT_MESSAGE_TTL_ROUNDS = 2`. Contadores novos em `stats()["chat"]`: `expired` e `archived`.
- Ligações: `service/core_service.py` configura o TTL e o arquivamento no depósito `runs/<experimento>/experience-deposit.sqlite3` ao criar a sessão (antes o chat do serviço ao vivo nunca era apagado). `examples/run_a_to_b_population.py` configura o TTL nas duas arquiteturas, abre uma rodada por volta do laço (antes avançava os indivíduos sem `round()`) e deixou de ler e apagar em lote a cada 100 rodadas; manteve só o arquivamento periódico, que é idempotente.
- C2: no 2+X, `collective_receive_mode` passou de `batch` para `continuous`. Para não mudar o efeito da evidência recebida (sobreposição somente leitura, sem gravar na memória individual), foi criado `EpisodeRunner.collective_evidence_overlay` (preservado no reset do episódio); o modo `batch` continua existindo e com o mesmo efeito. O recebimento a cada rodada ativa a leitura do chat em `observe()`/`decide()` no 2+X, o que pode alterar o comportamento dos indivíduos em relação ao `batch`; não medido.
- C4: `WorldKnowledgeMemory.read_recent_messages` (`ORDER BY message_id DESC LIMIT ?`, devolvido em ordem crescente, respeitando destinatário) e `EpisodeRunner.recent_collective_messages`; `collective_chat_history` passou a devolver as mensagens mais recentes, não as mais antigas.
- Efeitos declarados: leitores só enxergam a mensagem por TTL rodadas; quem nasce depois não a recebe (o cursor começa em `latest_message_id`) e herda a linha de base pelo depósito (2+X). O quadro do serviço ao vivo lê o chat a cada rodada, então enxerga tudo com TTL ≥ 1.
- Testes: suíte completa verde — 439 aprovados, 2 ignorados, 9 subtests aprovados e 1 aviso; o smoke de 3 indivíduos por 100 rodadas também passou. `scripts/check_code_docs_separation.py` rodou: sem referências a experimentos no código. O aviso é a entrada ZIP duplicada `knowledge/facts.json` no teste de integridade.
- Correções finais: o arquivador é acionado na rodada correta e sua falha desfaz a rodada; a memória coletiva usa banco próprio no runner 2+X e serializa transações concorrentes; o mapa individual continua isolado do mapa global apesar da leitura contínua do chat.
- Pendente: medição antes/depois (M1); V5 só após medir; conferir em execução real o efeito de `continuous` no 2+X e compilar/testar o app Android no CI.

### Custo por tick e chat por rodada: V1, V2, V3 e V4 (CP-044/CP-045)
- Origem: `CORRECOES_CHAT_E_TURNOS.md` (leitura de código; nada medido). Feito em uma única passada; um ZIP cobre as duas checkpoints.
- V1 (`engine/episode.py`): `step()` reaproveita a observação calculada pelo `observe()` do mesmo tick (`_observation_cache`, chave com tick, versão do estado individual e flags dos sensores). A observação do próximo estado, no fim do `step`, calcula só os sensores. Com codec cooperativo o cache não é usado (a observação depende do barramento da rodada). Aceitar ou ignorar oferta do chat invalida o cache.
- V2: no máximo uma leitura do chat por indivíduo por tick (`_chat_ingested_tick`). `observe()` lê; `decide()` só lê se ninguém observou neste tick. Efeito colateral declarado: a observação do próximo estado gravada no fim do `step` já não ingere o chat; o `observe()` do tick seguinte ingere, então ações não mudam, mas o estado seguinte gravado pode não trazer mensagem que chegou entre os dois pontos.
- V3 (`memory/world_knowledge.py`): dentro de `round()`, `read_messages` faz uma consulta por mapa e serve todos os leitores da memória (cursor, destinatário e limite respeitados; cada leitor recebe cópia própria do payload). Publicações da rodada entram no cache; o cache some ao fechar a rodada. Sem conexão persistente o comportamento anterior é mantido.
- V4: `queue_message` e `publish_collective_message(deferred=True)`; `transition-evidence` vai para a fila e é gravada em lote ao sair da rodada (uma operação). Fora de rodada, publica na hora. Rodada com erro descarta a fila; `close()` grava o que sobrar. Efeito declarado: a evidência só aparece para os leitores na rodada seguinte. Contadores novos em `stats()["chat"]` (`cache_loads`, `cache_hits`, `buffered`, `flushed`).
- Testes escritos, NÃO executados (regra do prompt mestre): `tests/test_turn_cost.py`, `tests/test_chat_round_cache.py`.
- Pendente: medir antes/depois (`lab/storage_benchmark`), V5 (cooperativo sequencial; só após medir), itens C1 a C4 do documento de correções.

### Política de vida na tela de criação (CP-043)
- Diagnóstico: o serviço aceitava `life_policy` (CP-038), mas o app nunca a enviava; todo experimento criado pelo app usava os padrões do núcleo sem que o usuário visse ou pudesse mudar.
- Kotlin: o diálogo “Novo experimento” ganhou a seção “Vida do indivíduo” com “Passos por vida” (inteiro ≥ 1) e “Piso de pontuação” (inteiro, normalmente negativo; teclado de texto porque o numérico de alguns aparelhos não tem o sinal de menos). Os campos já vêm com os padrões do núcleo (1000 e -30), e um teste confere que coincidem com `IndividualLifePolicy`. O valor segue em `experiments.create` como `life_policy`. O texto de apoio avisa que vale o menor entre os passos por vida e os passos por episódio. O cartão mostra a política em uso.
- Serviço (aditivo, API v1 mantida): `status`/`create`/`resume` devolvem `life_policy` (ativo: lido do coordenador; finalizado: do manifesto, `null` em experimentos anteriores ao CP-038).
- Testes: três novos em `tests/test_android_ui_contract.py`; 57 de 57 junto com os testes de serviço, política de vida, chat e separação código/documentação. Kotlin não compilado nem executado em aparelho.
- Pendente: o app não altera a política de um experimento já criado; calibrar valores com execuções reais (a causa do -1478 continua hipótese).

### Tela de configuração e indicadores de aprendizado no app (CP-042)
- Diagnóstico: o núcleo já aceitava `chat_decision` (CP-040) e já expunha `experiments.learning` (CP-039), mas o app não enviava o primeiro nem lia o segundo; só dava para usar os dois por chamada direta ao serviço.
- Ponto 2 (decisão por chat), Kotlin: `ExperimentsScreen` ganhou o interruptor “Decisão por chat” no diálogo de criação (desligado por padrão; o texto de apoio muda com o estado e avisa que a rede ganha 3 entradas e 1 saída e que o app não altera a opção depois de criado). O valor segue por `NlgViewModel.create` → `NlgRepository.create` → `experiments.create`. O cartão mostra “Chat nas decisões” quando o núcleo informa que está ligado. A retomada não precisa do parâmetro: o manifesto já guarda o valor (CP-040).
- Ponto 1 (indicadores), Kotlin: `NlgRepository.learning`, `NlgViewModel.loadLearning` (estado `learning` por experimento), `parseLearning` e modelos em `Models.kt`, e `ui/LearningSection.kt`, exibida no Laboratório abaixo dos gráficos: veredito de tendência em texto e cor (melhora, piora, inconclusivo, dados insuficientes), o aviso de que é correlação, cada métrica com valor do primeiro e do último terço e a direção por extenso, gráficos de progresso até o alvo, células distintas e repetição/piso, canais de conhecimento usados e a comparação filhos × pais da última geração. Os indicadores carregam ao abrir o Laboratório e no botão “Atualizar”, não a cada geração, porque a análise lê todas as gerações gravadas.
- Serviço (aditivo, API v1 mantida): `experiments.create`/`status`/`resume` passam a devolver `chat_decision` (sessão ativa: lido dos indivíduos; experimento finalizado: lido do manifesto), para o app mostrar o estado real e não o que ele enviou.
- Testes: seis novos em `tests/test_android_ui_contract.py` (chaves lidas por `parseLearning`, inclusive sem gerações; paridade entre os rótulos de métricas do Kotlin e `HIGHER_IS_BETTER`; `chat_decision` ativo/finalizado/padrão; presença dos elementos na tela e no repositório). Executados: 18 de 18 no arquivo e 52 de 52 junto com os testes de serviço, aprendizado e separação código/documentação. A suíte completa não foi repetida neste checkpoint.
- Não executado: o Kotlin não foi compilado (sem Android SDK/Gradle neste ambiente), nem rodado em aparelho. Só foi conferido o balanceamento de chaves e parênteses. Pode haver ajustes de API do Compose no primeiro build.
- Pendente: `life_policy` na tela de criação (ponto 5 ainda não exposto); calibrar o limiar de 5% com dados reais; medir se a decisão por chat melhora algo em execução real.

### SQLite: conexão persistente, `synchronous=NORMAL` e uma transação por rodada (CP-041)
- Diagnóstico: a memória coletiva (`WorldKnowledgeMemory`) abria e fechava uma conexão SQLite por operação (com dois PRAGMAs a cada abertura) e confirmava cada gravação sozinha com `synchronous` no padrão (FULL). Além disso, `_chat_connection` usava a conexão só como gerenciador de contexto, que confirma mas não fecha. Medido na execução ao vivo do serviço (30 indivíduos, 80 rodadas): 1,2 a 1,6 conexões abertas por rodada; com `chat_decision` ligado, 8096 conexões em 80 rodadas.
- Implementação (`memory/world_knowledge.py`): uma conexão persistente por arquivo (compartilhada quando chat e conhecimento estão no mesmo arquivo), `synchronous=NORMAL`, `busy_timeout` e `foreign_keys` aplicados uma vez. `round()` agrupa as gravações da rodada numa transação por arquivo, confirmada ao sair; se o bloco falha, a rodada é desfeita; cada gravação usa SAVEPOINT, então uma operação que falha não desfaz as demais. Fora de `round()` cada operação confirma na hora, como antes. O bloqueio protege cada operação, não a rodada inteira (threads do executor gravam enquanto a rodada está aberta). `close()` confirma e fecha; a memória reabre sob demanda e as conexões são fechadas na coleta de lixo.
- Integração: `PopulationRunner.step_all` abre a rodada das memórias compartilhadas dos membros (vale para a execução rápida e para a ao vivo); `LiveRun.advance` abre a rodada em torno do passo e da leitura do chat.
- Contadores: `WorldKnowledgeMemory.stats()` (leituras, gravações, linhas, transações, reversões, conexões abertas, tempo no banco e tempo de confirmação; total, média por rodada e última rodada) e `reset_stats()`. O quadro ao vivo traz o campo aditivo `storage` (API v1 mantida). O tempo de abrir/fechar conexão no modo anterior não entra em `db_seconds`; o tempo real por rodada é o do relógio.
- Compatibilidade: `persistent_connection=False` restaura o modo anterior (conexão por operação, `synchronous=FULL`) e existe para comparar no mesmo código. Nenhuma tabela mudou; bancos existentes abrem como antes.
- Efeito de `synchronous=NORMAL` em WAL: um desligamento abrupto do aparelho pode perder as últimas transações confirmadas, sem corromper o banco. Quem preferir o comportamento anterior passa `synchronous="FULL"`.
- Medição: `lab/storage_benchmark.py` (`python -m neural_link_game.lab.storage_benchmark --directory <pasta do app>`), carga sintética declarada nos parâmetros, três configurações (anterior, persistente com FULL, padrão).
- Testes: `tests/test_world_knowledge_round.py` (14).
- Pendente: a medição em aparelho Android (o `fsync` depende do armazenamento do aparelho) e confirmar o custo por rodada pelo campo `storage` numa execução real.


### Decisão por chat nas decisões, com compatibilidade (CP-040)
- Diagnóstico: o serviço nunca ligava `spatial_chat_decision_enabled` e o recebimento do chat ficava `off`; ligar só a flag não teria efeito (sem ofertas pendentes) e mudaria o tamanho da rede (+3 entradas, +1 saída), quebrando cérebros e checkpoints salvos. Além disso, aceitar uma oferta exigia a memória 2+X do executor de exemplo, que o serviço não tem.
- Implementação: `evolution/brain_upgrade.py` (`expand_brain`: entradas novas com peso 0, então o movimento fica idêntico; saídas novas por seed) substitui a cópia do executor de exemplo, que agora a reutiliza. `PopulationFactory.create(spatial_chat_decision=...)` dimensiona a rede e grava `neural_interface.chat_decision`; reprodução e carga de checkpoint propagam o campo (ausente = desligado, então checkpoints antigos carregam como antes). `enable_spatial_chat_decision(population)` amplia uma população existente de forma idempotente e determinística. Recusa a combinação com a interface cooperativa.
- Serviço (aditivo, API v1 mantida): `chat_decision` em `experiments.create` e `experiments.resume` (o parâmetro vale sobre o manifesto); o manifesto grava `chat_decision`; com ele ligado, `LiveRun` liga o recebimento contínuo do chat; a recuperação após falha reaplica a ampliação. Padrão: desligado, comportamento anterior preservado.
- `accept_collective_map_message` passa a funcionar sem memória individual (só persiste quando ela existe); a aceitação continua valendo para o mapa da vida.
- Ponto 5 provado em execução (no serviço): `reason='score_floor'`, pontuação -36 com piso -30. O piso encerra vidas pelo caminho do app. Teste: `test_score_floor_ends_a_life_in_the_live_service_path`. Prova limitada ao serviço em Python, não ao aparelho.
- `tests/test_live_run.py` assumia que ninguém morre em 7 rodadas; a política do CP-038 passou a encerrar vidas, e a asserção foi ajustada.
- Testes: `tests/test_chat_decision_compat.py` (6). Suíte completa executada: 380 passaram, 2 ignorados. Primeira execução dos testes de CP-038/CP-039.
- Pendente: tela do app para ligar `chat_decision`; medir se a decisão por chat melhora algo em execução real.

### Indicadores de aprendizado entre gerações (CP-039)
- Diagnóstico: o relatório de geração só trazia pontuação, taxas e diversidade; nada dizia se descendentes exploram melhor, repetem menos ou usam conhecimento herdado. As informações já estavam gravadas (trajetória, métricas, pais, descobertas), faltando agregá-las; o diagnóstico da vida e os contadores de comunicação não eram guardados.
- Implementação (somente leitura, sem persistência paralela): `lab/learning_analysis.py` calcula por vida células distintas, entradas repetidas e taxa de repetição, eficiência (células/passos), perdas por tipo de penalidade, progresso espacial (melhor aproximação do alvo REACH, 0 a 1), motivo do fim (chegada, piso, limite de passos), células herdadas/de chat, mensagens recebidas e ações reaproveitadas; por geração, médias e taxas; descendentes × pais (delta de pontuação, células e progresso e fração acima dos pais); canais de conhecimento ativos ou não; tendência (primeiro × último terço das gerações) com veredito `improving`/`worsening`/`inconclusive` e `insufficient_data` com menos de 3 gerações. O veredito é correlacional e diz isso.
- Gravação: `ExperimentRepository.record_generation` passou a guardar em cada indivíduo `diagnostics` e `collective_communication` (campos aditivos; gerações antigas continuam legíveis e apenas não trazem perdas nem origem das células).
- Fachada (aditivo; API v1 mantida): `experiments.learning` (somente leitura; usa o alvo da fase do manifesto quando ela existe).
- Testes: `tests/test_learning_analysis.py`.
- Pendente: tela no app para exibir os indicadores (Kotlin/Models/Repository), rodar em execução real para ver se há melhora mensurável e decidir o limiar de 5% com dados.

### Política de vida individual integrada ao serviço (CP-038)
- Diagnóstico: `IndividualLifePolicy` (piso de pontuação -30, limite de passos por vida) só era atribuída no executor de exemplo. O serviço (`CoreService` → `EvolutionCoordinator` → `LiveRun`) nunca a definia, então no app as vidas só terminavam em `max_steps_per_episode` (10 000) e as penalidades se acumulavam (origem provável das pontuações como -1478).
- Correção (reuso, sem segunda política): `EvolutionCoordinator` ganhou o parâmetro `life_policy` e `begin_generation` o aplica a todo indivíduo de cada geração (população inicial, descendentes e populações restauradas de checkpoint); a política usada fica nos metadados do episódio. O serviço aceita `life_policy` (`max_steps`, `minimum_score`) em `experiments.create`; ausente = padrões do núcleo (`IndividualLifePolicy()`), campos desconhecidos ou valores inválidos são recusados antes de criar o experimento. A política é gravada no manifesto (`metadata.life_policy`) e relida em `experiments.resume`; experimentos antigos sem o campo passam a usar os padrões do núcleo ao serem retomados.
- Distinção mantida: eliminação por piso de pontuação (política de vida) e penalidade contextual por ações improdutivas são mecanismos independentes; nada nas penalidades foi alterado.
- Nascimento e herança: dentro de uma geração a vida encerrada permanece encerrada; o descendente nasce na reprodução da geração seguinte, com a herança já existente. Experiências e descobertas continuam sendo gravadas na memória coletiva durante a vida.
- Testes: `tests/test_service_life_policy.py`, incluindo a prova em execução de que o piso de pontuação encerra vidas no serviço.
- Pendente: demonstrar em execução que o piso encerra vidas no app, medir o efeito sobre a distribuição de pontuações (ponto 1) e confirmar que a regra por geração não penaliza descobertas tardias.

## [Unreleased] — CP-120: correções de CI após execução #596 (2026-12-04)

- `grid_phase.py`: removida a exigência prematura de `pair_id` ou `target_entity_id` individual; dois teletransportadores sem vínculo explícito podem chegar ao pareamento automático. A validação final continua rejeitando quantidade ímpar, grupos incompletos, destino inexistente, autorreferência e vínculo direto não recíproco.
- `episode.py`: confirmação independente agora é separada da autoria da descoberta. O segundo observador pode validar a memória, mas não recebe a recompensa +2 imediata; o claim permanece associado ao primeiro observador e segue o fluxo de recompensa tardia.
- Contratos Android ajustados à hierarquia agrupada `hierarchyRows`, à inserção de prefab acionada pelo toque na grade e à ação de porta `open_door` com controles Abrir/Fechar.
- CI #596: 639 aprovados, 8 falhas, 14 subtests; falhas diagnosticadas antes desta correção. CP-120 aguarda novo CI. Sem alteração de reward/fitness/penalidades e sem desativar testes.

## [Unreleased] — CP-121: correções residuais após CI #597 (2026-12-04)

- Atualizado o contrato de hierarquia Android para verificar a seleção de grupos e o fallback de seleção individual, sem modificar a UI.
- Melhorada a mensagem de validação para teletransportadores que misturam entradas com e sem `pair_id`; grupos identificados ainda exigem exatamente dois membros.
- CI #597 registrou 645 testes aprovados, 2 falhas e 14 subtests aprovados; build Android não executado devido à falha Python. Aguardar nova CI.


## [Unreleased] — CP-122: ajuste residual após CI #598 (2026-12-04)

- Ajustada a capitalização inicial da mensagem de validação de teletransportadores para corresponder ao contrato de teste (`todos` minúsculo); a regra de validação permanece inalterada.
- CI #598: 646 aprovados, 1 falha e 14 subtests aprovados. A suíte Python falhou e o build Android não foi iniciado. CP-122 aguarda nova CI.


## [Unreleased] — CP-123: corrigir imports Kotlin após CI #599

- `PhaseEditorScreen.kt`: adicionados imports explícitos de `kotlin.math.abs`, `cos` e `sin`, usados no cálculo geométrico do editor.
- CI #599: suíte Python aprovada, compilação APK debug falhou por referências matemáticas não importadas. Alertas de depreciação Node.js 20 (`setup-java@v4`, `setup-gradle@v4`) e `punycode` também registrados. Aguardar CI sem falhas/alertas.


## [Unreleased] — CP-124: atualizar Actions para Node.js 24

- Atualizado `actions/setup-java` de v4 para v6, `gradle/actions/setup-gradle` de v4 para v6 e `actions/upload-artifact` de v4 para v6, removendo dependência de runtimes Node.js 20 dessas etapas e atualizando a cadeia de upload que emitia depreciação de `punycode`.
- CI #600 passou com 647 testes, 14 subtests, build APK bem-sucedido e artefato publicado, mas ainda apresentou alertas; CP-124 aguarda nova CI para validar ausência de warnings. Sem alterações de lógica, reward, fitness ou penalidades.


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


## [Unreleased] — CP-129: diagnóstico explícito de avisos Gradle (2026-12-04)

- CI #608 passou com 648 testes, 14 subtests, `BUILD SUCCESSFUL` e APK publicado, mas o Gradle informou uso de APIs obsoletas para Gradle 9.0.
- O workflow passa a executar o build com `--warning-mode all` para revelar cada depreciação e permitir corrigir a origem real, sem mascarar o aviso nem atualizar plugins às cegas.
- Documentado o resultado e o critério de bloqueio de merge em `docs/ANDROID.md`, `docs/TEST_RESULTS.md`, `docs/audits/AUDIT_CI_REPAIR_2026-12-04.md` e `RESUME_SESSION.md`.
- Próximo passo: analisar a nova CI e aplicar correções pontuais comprovadas. Nenhuma mudança em lógica do jogo ou testes.


## [Unreleased] — CP-130/131: atualizar toolchain e eliminar avisos de runtime (2026-12-05)

- CI #610 confirmou 648 testes Python + 14 subtests, build Gradle bem-sucedido e APK debug publicado, mas ainda apontou `actions/github-script@v7` executando Node.js 20 e acesso a `Task.project` dentro de `com.chaquo.python.OutputDirTask.run`.
- Atualizado `actions/github-script` para v8, que executa em Node.js 24.
- Atualizado Chaquopy de 17.0.0 para 17.2.0; a linha 17.1 corrigiu avisos de depreciação para preparar o plugin para Gradle 10, e 17.2 mantém suporte ao AGP 8.7.3/Python 3.13.
- Os avisos de propriedades Groovy internas do AGP (`isCrunchPngs`, `isUseProguard`, `isWearAppUnbundled`) permanecem sob investigação; não foram ocultados. A atualização precisa passar pela CI antes de ser considerada concluída.
