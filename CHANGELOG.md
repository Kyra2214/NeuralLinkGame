# Changelog

## [Unreleased] - 2026-11-28

### Fase 10: visualização de sensores em depuração
- Adicionado `rendering/sensor_debug.py`: `SensorDebugFrame` (raios, ligações a alvos, alcances, leituras por sensor, contato), `build_sensor_debug_frame`, `format_readout` e `SensorDebugPainter`.
- `RaySensor.trace`/`RayHit` expõem a geometria dos raios e passam a ser a fonte única de `RaySensor.read`; `GoalVectorSensor` e `ProximitySensor` ganharam `nearest_target`, reutilizado por `read` e pela depuração (comportamento de leitura inalterado).
- `TkWorldRenderer.show_sensors`/`toggle_sensors`; tecla S nos visualizadores neural e populacional.
- Adicionado `tests/test_sensor_debug.py`; não executado (reservado à validação final).

### Benchmark de episódio completo (CP-014)
- Adicionado `lab/episode_benchmarks.py` (`python -m neural_link_game.lab.episode_benchmarks`): roda `EpisodeRunner` + `NeuralNetwork` sobre as fases de referência e divide o custo por passo em etapas (sensores, rede, física, cenário, objetivos, registro, pontuação, experiência etc.), com detalhe por tipo de sensor. Adicionado `tests/test_episode_benchmark.py`. Documentado em `docs/DATA_INTEGRITY_BACKUP.md`.
- Primeira leitura (x86 Linux, Python 3.12, fase `simple`, rede 26→16→12→2; não é medição de aparelho): sensores ≈ 70–76% do custo por passo nas quatro fases, dos quais `RaySensor` ≈ 84–90%; `observe` é chamado 3× por passo (laço de decisão, início e fim de `EpisodeRunner.step`); rede neural ≈ 6%; física ≈ 10%. A confirmar no aparelho.

### Documentação (CP-013)
- Atualizados `README.md`, `docs/ROADMAP.md`, `docs/ANDROID.md` (notas de portabilidade do Termux), `docs/HARDWARE_REQUIREMENTS.md` (medições registradas), `docs/DATA_INTEGRITY_BACKUP.md` (publicação sem sobrescrita) e `docs/NATIVE_LIBRARIES.md` (execução no Termux). Sem mudança de código.

### Desempenho da física (CP-012)
- Perfil no Termux (200 entidades): `PhysicsSystem.update` percorria todos os pares O(n²) a cada passo e chamava `_pair_key` (`sorted` + tupla) em 19.900 pares por passo (~50% do tempo), mesmo sem candidatos do broadphase.
- `engine/physics.py`: os laços da fase estreita passam a visitar só os candidatos (mapa de adjacência), na mesma ordem de antes; `_pair_key` sem `sorted`. Resultado idêntico ao anterior em comparação com 5 sementes × 80 passos (41.420 contatos, círculos, retângulos e paredes estáticas). No ambiente de teste do desenvolvimento: 5,5 → 1,5 ms por passo (200 entidades). Medir de novo no aparelho.

### Inventário nativo no Android (CP-011)
- No Termux (Python 3.14.10) `sys.platform` é `android`, então `scripts/inventory_native_libraries.py` gerou 0 arquivos e a limitação “não implementada”. Passa a usar `/proc/self/maps` também em `android`.

### Compatibilidade Android/Termux (CP-010)
- Primeira execução no Termux (Python 3.14.10): 21 falhas, todas por `os.link` inexistente (`AttributeError`) na publicação sem sobrescrita.
- Adicionado `persistence/atomic_publish.py` (`link_or_copy_no_overwrite`): usa `os.link` quando existe; senão cria o destino com `O_EXCL` e copia, sem nunca sobrescrever. Usado em `persistence/backup.py`, `persistence/binary_integrity.py`, `distribution/portable.py` e `distribution/update.py`.
- Adicionado `tests/test_atomic_publish.py`.

### Correções encontradas na primeira execução da suíte (CP-009)
- Primeira execução real dos testes (Python 3.12): 13 falhas e 1 erro de coleta; todas corrigidas. Resultado após as correções: 159 passaram.
- `engine/scenario.py`: adicionadas `PickupEntityAction`, `DropCarriedAction`, `PushEntityAction` e `NeutralizeEntityAction`, importadas por `scenario_rules.py` mas nunca definidas (impedia importar o motor).
- `evolution/breeding.py`: `cooperative_interface` nulo nos metadados quebrava a reprodução (`NoneType.get`); também afetava a retomada de experimentos.
- `engine/objectives.py`: SURVIVE e AVOID devolviam `False` enquanto o tempo não se completava, o que contava como falha imediata; agora devolvem `None` (em andamento).
- `engine/population_runner.py`: leitura tolerante de `shared_objective_board`.
- `memory/decision.py`: a retenção episódica ordena por geração antes de `recorded_at`.
- `distribution/portable.py`: assinatura SQLite com barra dupla (`\\x00` literal) recusava todo banco válido; checksum verificado antes do tamanho; `verify` passou a devolver `file_count` e `issues`.
- `persistence/phase_gallery.py`: `PersistenceError` de JSON inválido agora é capturado (documento inválido aparece como entrada inválida).
- `tests/test_project_initializer.py`: import de `ProjectUpdatePlanner`. Adicionado `tests/test_scenario_interaction_actions.py`.

### Fase 24: projeto Gradle Android (CP-008)
- Adicionado `android/` (Gradle Kotlin DSL): `settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`, `gradle/libs.versions.toml`, `gradle-wrapper.properties` e módulo `app` (Compose, `minSdk 24`, Chaquopy 17.0.0, Python 3.13, ABIs `arm64-v8a`/`x86_64` configuráveis por `-PnlgAbis`).
- Tarefa `syncNlgPython` empacota o núcleo sem `editor/`, `rendering/` e o painel Tk.
- `CoreBridge.kt` (JSON, fora da thread principal) e `service/android_entry.py` (uma `CoreService` por pasta de projeto); `MainActivity` mostra `api.info` como verificação de integração.
- `docs/ANDROID.md`: seção do projeto Gradle com a avaliação do Chaquopy (licença MIT nos POMs do Central, versões e ABIs) e limitações. `.gitignore` ignora artefatos do Gradle.
- Nada foi compilado nem executado; `gradle-wrapper.jar` e `gradlew` não foram gerados.

### Fase 24: fronteira sem exceções e fachada completa (CP-007)
- `WorldApplication` movida de `engine/application.py` para `rendering/application.py` (importadores no editor atualizados; `engine` deixa de depender de `rendering`).
- `lab/benchmarks.py` passa a medir somente a física (sem interface); o custo de emissão de comandos do renderer foi para `rendering/benchmarks.py` (`python -m neural_link_game.rendering.benchmarks`). Documentação de benchmarks atualizada.
- `neural_link_game.lab` deixou de reexportar `TkExperimentDashboard` (o `__getattr__` preguiçoso ainda contava como importação de interface pelo verificador); importar de `neural_link_game.lab.tk_dashboard`.
- `scripts/check_core_boundaries.py`: `ALLOWED_CORE_TO_UI` vazio. Conferência estática (AST) executada ao final do submódulo: sem violações; nenhum teste foi executado.
- `CoreService`: novos métodos `phases.gallery|get|validate|save` e `bundles.export|verify|import`; bundles trafegam por `exports/` e `inbox/` com nomes simples (sem caminhos), sem sobrescrita.
- Testes adicionados em `tests/test_core_service.py` e `tests/test_core_boundaries.py`; não executados (reservados à validação final).

### Fase 24: fronteira núcleo/interface e fachada de serviço
- Adicionado `scripts/check_core_boundaries.py` (AST): núcleo sem Tkinter/`rendering`/`editor`; interface com Tkinter somente preguiçoso; exceções declaradas para `engine/application.py` e `lab/benchmarks.py`.
- `phase_codec` movido para `persistence/phase_codec.py`; `editor/phase_codec.py` virou reexport de compatibilidade; `persistence` e `distribution` passam a importar do novo local.
- `neural_link_game.lab` expõe `TkExperimentDashboard` sob demanda (`__getattr__`), sem importar a interface ao carregar o laboratório.
- Adicionado `neural_link_game.service.CoreService` (API v1, JSON, uma geração por chamada, retomada por checkpoint, erros estruturados).
- Adicionados `tests/test_core_service.py` e `tests/test_core_boundaries.py`; não executados.

### Fase 24: Android (planejamento e compatibilidade de plataforma)
- Roadmap ganhou a Fase 24 (Android) e o item 13 da ordem macro; criados `docs/ANDROID.md` e `docs/decisions/ADR-012-android-hybrid.md` (núcleo Python, interface Kotlin/Compose, hotspots em Kotlin somente após medição).
- `memory_usage` e `hard_memory_limit` reconhecem `sys.platform == "android"`; testes adicionados, não executados.

### Fase 23: inventário de bibliotecas nativas
- Adicionado `scripts/inventory_native_libraries.py` (versões reportadas, módulos de extensão, bibliotecas mapeadas em Linux/Windows com SHA-256; limitação declarada em macOS) e `docs/NATIVE_LIBRARIES.md`.
- `scripts/create_sbom.py` aceita `--native-inventory` (repetível) e registra bibliotecas como pacotes com checksum e licença NOASSERTION.
- Adicionado `tests/test_native_inventory.py`; não executado. Nenhum inventário foi gerado ainda.

### Fase 21: limite rígido de memória
- Adicionado `core/hard_memory_limit.py` (RLIMIT_AS reversível no Linux; Job Object no Windows, irreversível; recusa explícita em macOS/outros) e `ExecutionBudget.hard_memory_limit_bytes`.
- `PopulationRunner.run_batch` aplica/restaura o limite, converte `MemoryError` em `stop_reason="hard_memory_limit"` e registra o mecanismo no resumo; metadata do laboratório registra o limite.
- Adicionado `tests/test_hard_memory_limit.py`; não executado. Caminho Windows sem execução em Windows.

### Fases 7 e 11: reconciliação e experimentos numéricos
- Itens de configuração/visualização de rotas e áreas de percepção da Fase 7 reconciliados com o editor existente (`[ ]` → `[~]`).
- Itens da Fase 11 sobre mecanismo de aprendizado/atualização de parâmetros reconciliados com `ParameterMutation` (evolução de pesos).
- Adicionado `tests/test_neural_reference_calculations.py` com cálculos manuais, referência independente para quatro ativações, limites Xavier, ida e volta de parâmetros e determinismo da mutação; não executado.

### Fase 22: validação de configuração de pesquisa
- `ResearchVariantSettings` agora valida `memory_replay_maximum_state_distance` construindo a política correspondente, impedindo que uma configuração inválida passe silenciosamente para o runner.

### Fase 23: distribuição e ecossistema
- Adicionado CLI unificado `nlg` / `neural-link-game` com inicialização de projetos, editor, laboratório, exemplos, galeria somente leitura, validação de fases e operações de pacote portátil.
- Registrados entry points instaláveis no `pyproject.toml`.
- Adicionado inicializador não destrutivo de projetos e instalador idempotente de quatro mapas de referência.
- Adicionado `PortableBundleManager` com manifesto versionado, hashes SHA-256, snapshots consistentes de SQLite, validação semântica de fases, verificação sem extração e importação sem sobrescrita.
- NLGBundle agora inclui opcionalmente `generations/`, `knowledge/` e `checkpoints/`, com opção CLI para excluir os dados globais.
- Adicionada cobertura automatizada para round-trip, conflitos, traversal e integridade de checksum; testes ainda não executados.
- Adicionados guia do usuário, catálogo de fases demonstrativas, guia técnico de extensões, direção visual inicial com asset SVG `brand.svg` e política de distribuição/compatibilidade.
- Adicionados `update-check`, migração explícita para cópias versionadas, backup completo com snapshot SQLite, verificação e restauração em nova pasta sem sobrescrita.
- Adicionados `scripts/create_sbom.py` (SPDX 2.3 de dependências declaradas e modo opcional de inventário das distribuições instaladas no venv de release, com versões/PURL) e `scripts/create_release_manifest.py` (manifesto/checksums SHA-256 que exige wheel, sdist e SBOM antes de aceitar o release).
- Aplicada paleta compartilhada da marca pelo adaptador central de janelas Tk, cobrindo também visualizador de episódios neurais e teste manual de fases; estilos ttk ampliados para abas, grupos, seletores, progresso, escalas, rolagem e separadores. Ícone de aplicativo PNG 32×32 embutido no tema sem dependências externas.
- Definida licença MIT para o código original do projeto.
- Adicionados testes de inicialização, galeria, pacotes portáteis, snapshots SQLite, migrações, restauração e validade dos quatro mapas demonstrativos; não executados conforme o plano de validação final.
- PhaseValidator agora reconhece `$agent` como alvo válido de regras de proximidade; importação/backup/migração rejeitam componentes de caminho com symlinks.
- Planejamento de migrações evita reapresentar cópias v2 já geradas e sinaliza saídas existentes sem sobrescrevê-las.
- Corrigida a localização dos metadados `classifiers` no `pyproject.toml`, movendo-os de `project.urls` para `project.classifiers`.
- Corrigida documentação do README que ainda dizia não haver licença, embora `LICENSE` MIT já estivesse presente.
- Pacotes portáteis aceitam arquivos externos selecionados explicitamente via API/CLI, mapeados para `knowledge/external/`; caminhos inseguros e colisões são rejeitados. Cobertura adicionada, ainda não executada.
- SBOM SPDX agora pode inventariar as distribuições Python presentes no ambiente virtual isolado de release, incluindo versões, PURLs e expressões/licenças disponíveis.
- Adicionado `BinaryArtifactVerifier` e comandos `binary-manifest` / `verify-binaries` para inventário e verificação SHA-256 somente leitura de arquivos binários selecionados; sem reparo ou exclusão automática.
- ResearchMatrixRunner agora calcula diferenças pareadas por seed, intervalo bootstrap percentil de 95% e teste bilateral de permutação por inversão de sinais (exato até 16 pares e Monte Carlo acima disso); amostras insuficientes são explicitadas e não há correção para múltiplas comparações. Nenhum experimento foi executado.
- Adicionada `MemoryRetentionPolicy`, integrada ao EpisodeRunner/EvolutionCoordinator e configurável por variante de pesquisa; filtra replay por idade de geração, confiança e limite por contexto sem apagar registros persistidos.
- ExecutionBudget ganhou `max_memory_bytes`; o PopulationRunner amostra RSS/Working Set antes e depois de cada tick e aborta a geração se o teto operacional for excedido. O limite não é uma quota rígida do kernel, e isso permanece documentado. O teste do limite amostrado foi adicionado, ainda sem execução.
- Manifesto de release exige pelo menos um wheel, um sdist e `SBOM.spdx.json`; diretórios de distribuição e destinos de SBOM com links simbólicos são recusados.
- Ampliado o tema ttk para abas, grupos, seletores, barras de progresso, escalas, rolagem e separadores.
- Corrigido o resumo final do roadmap, que estava desatualizado e contradizia o estado detalhado das Fases 20 a 23.
- Atualizados README, changelog, roadmap e retomada para refletir o estado real do projeto em 2026-11-28, incluindo o ícone PNG 32×32 embutido nas janelas Tk e as pendências restantes de distribuição.
- Sequência final desta atualização: `e0f8a96` aplicou o ícone às janelas Tk; `91661cd` documentou o recurso; `e7e6cae` marcou a identidade do ícone como concluída; `1ed9735` registrou o ícone embutido na documentação.

Alterações relevantes do NeuralLinkGame são registradas aqui em ordem cronológica inversa.

## 2026-11-28

- Fase 22: PopulationRunner sincroniza commits do quadro compartilhado na fronteira do tick e aborta conclusões pendentes se a execução do tick falhar.
- Fase 22: EpisodeRunner mantém observações cooperativas codificadas também na experiência/replay, incluindo próximo estado, evitando divergência de dimensão da memória.

- Fase 22: adicionada ObservationMask determinística para visibilidade fixa/dropout por membro e tick, aplicada ao caminho real de observação do episódio.
- Fase 22: ResearchMatrixRunner aceita factories isoladas para memória episódica/coletiva e registra configurações de replay por variante.
- Fase 22: SkillTransferMatrixEvaluator compara compatibilidade de demonstrações entre famílias de desafios e registra bloqueios/razões sem afirmar transferência de pesos.

- Fase 22: quadro de objetivos compartilhados integrado ao ObjectiveSystem; claims temporários evitam trabalho duplicado, conclusão é sincronizada e falhas liberam claims.
- Fase 22: papéis por membro agora podem ser codificados em one-hot na entrada neural, persistidos/reproduzidos por geração e medidos com RoleSpecializationEvaluator.

- Fase 22: criado ResearchMatrixRunner para comparar variantes com seeds/fase/população/gerações equivalentes e registrar scores, sucesso, diversidade, topologias, resultados negativos e limitações em JSON.

- Fase 22: mutação topológica opcional integrada ao breeder: adicionar/remover neurônios e podar/reativar conexões, mantendo caminhos para todas as saídas.
- Fase 22: avaliação, diversidade e persistência de checkpoints agora aceitam topologias heterogêneas; distância genética heurística ainda requer comparação experimental.

- Fase 22: integração opcional da comunicação à MLP e ao PopulationRunner; população evolutiva preserva dimensões cooperativas e executa mensagens em duas fases síncronas para evitar dependência da ordem/thread.

- Fase 22: criada infraestrutura inicial de cooperação com mensagens TTL/bounded, quadro de objetivos compartilhados com leases e papéis declarativos por membro; integração neural e avaliação empírica pendentes.

- Fase 21: ProjectBackup agora aplica limites configuráveis de tamanho por arquivo e total e rejeita entradas ZIP que representem links simbólicos.

- Fase 21: adicionadas migrações explícitas não destrutivas para checkpoints v1→v2 e snapshots individuais v1→v2; origem preservada e destino existente recusado.
- Fase 21: corrigida validação de group_id deslocada indevidamente para PhaseLayer, que não possui esse campo; a regra agora valida PhaseEntity.

- Fase 21: ExecutionBudget também limita tamanho da população e quantidade de entidades por mundo; coordenador rejeita workloads acima dos limites declarados.
- Fase 21: criado harness reproduzível para benchmark de física e emissão de comandos do renderer; não executado durante a implementação.

- Fase 21: adicionada auditoria lógica somente leitura da memória coletiva: schema, referências, hashes de contexto, registros e evidências; integrada ao scanner geral.
- Fase 21: documentados perfis provisórios de hardware e plano de benchmarks sem declarar medições inexistentes.
- Fase 21: documentado o uso dos checkpoints automáticos de fronteira e retomada após interrupção pelo diário durável.

- Fase 21: broad phase sweep-and-prune por AABB reduz pares enviados à resolução geométrica e expõe contadores de candidatos/pares possíveis.
- Fase 21: ExecutionBudget limita passos de população, tempo de parede e workers; gerações incompletas não são avaliadas nem reproduzidas.

- Fase 21: scanner ampliado para decodificar e validar fases semanticamente e verificar SQLite em modo somente leitura com integrity_check e foreign_key_check.

- Fase 21: adicionado JsonIntegrityScanner para inspeção somente leitura de JSON em fases, gerações, conhecimento e experimentos.
- Fase 21: adicionado ProjectBackup com manifesto, SHA-256 por arquivo, inspeção prévia, rejeição de caminhos inseguros/symlinks e restauração conservadora sem sobrescrita padrão.
- Fase 21: testes de integridade e backup escritos, reservados para validação final.

- Fase 20: SkillLedger registra body_id, action_schema e schema sensorial na evidência; SkillTransferRegistry avalia compatibilidade de navegação, prevenção de perigos e aproximação de itens entre perfis corporais sem copiar pesos automaticamente.

- Fase 20: criado o perfil sensório-motor BodyProfile e o segundo corpo experimental retangular, com visual/colisor independentes e controle diferencial de duas saídas neurais.
- Fase 20: adicionados BodyDimensionsSensor e suite retangular própria; PhaseLoader seleciona o corpo por metadata da fase e a população dimensiona a MLP pela interface do indivíduo.
- Fase 20: snapshots individuais schema 2 preservam corpo retangular, rodas e sensores, mantendo leitura de snapshots circulares schema 1.
- Fase 20: motor físico passou a resolver contatos retângulo-retângulo, retângulo-círculo e limites do mundo; validação empírica e testes permanecem reservados para a etapa final.

- Fase 19: laboratório integrado ao coordenador, com metadata de experimento, snapshots da memória coletiva, métricas por geração/indivíduo, trajetórias, traces neurais por tick, snapshots/deltas de pesos, comparação, gráficos históricos, exportação JSON/CSV e replay por seed/fingerprint de fase. Painel Tk e documentação em `docs/OBSERVABILITY.md`; ainda sem execução/validação.
- Fase 18: editor ampliado com hierarquia, alinhamento/distribuição, desenho de caminhos/parede, rotas de patrulha visuais, edição/preview de sensores e regras, teste manual em janela filha, biblioteca com miniaturas/metadata, pastas/categorias, prefabs, templates e importação/exportação versionada com registry de migrações. Ainda não executado nem validado.
- Fase 17: adicionados mapas de referência de exploração/retorno e enigma composto, combinando chave/porta condicional, neutralização de guarda, transporte de caixa e chegada. Mapas adicionados, ainda não executados.
- Fase 17: armadilhas agora suportam contato, proximidade e temporização com dano/vida; teletransportadores suportam destinos perigosos e cooldown/rearmamento; rotas de patrulha podem ser cíclicas.
- Fase 17: adicionados inventário de chaves, portas condicionais, caixas carregáveis/empurráveis, ações de regra para pegar/soltar/empurrar/neutralizar e conclusão de transporte com soltura automática. Documentação em `docs/ADVANCED_CHALLENGES.md`. Integração ainda sem testes/builds.
- Fase 16: conectados ao orquestrador os protocolos de retenção e transferência, com reintrodução determinística de fases arquivadas após intervalo, reavaliação de objetivos explícitos e evidência de transferência entre fase-fonte/alvo.
- Fase 16: adicionado `OverfittingDetector` e coleta de resultados por coorte (treino, avaliação e mapa inédito), com relatório de gaps e sinalização de dependência excessiva de mapas decorados.
- Fase 16: adicionado `SkillLedger`, que registra evidências por indivíduo/fase/revisão/geração e só considera uma habilidade demonstrada quando os objetivos explicitamente associados foram concluídos; o histórico acompanha os metadados/checkpoints do curriculum.
- Fase 16: criado `CurriculumTrainingOrchestrator`, que conecta o scheduler ao ciclo evolutivo, seleciona fases por dificuldade entre gerações, preserva os cérebros ao recriar episódios e persiste o estado do curriculum nos metadados/checkpoints de fronteira. A integração permanece sem testes/builds até a validação final.
- Fase 15: coletas de itens, abertura de portas e ativação de entidades pelo agente agora produzem descobertas contextuais com evidências de estado/ação/consequência; eventos de porta e ativação são emitidos somente em transições reais.
- Fase 16: `DifficultyScheduler` ajusta dificuldade gradualmente por janelas de sucesso, com histerese entre avanço/regressão e estado serializável para retomada.
- Fase 16: `NovelPhaseGenerator` cria layouts inéditos de avaliação com obstáculos reposicionados deterministicamente e corredor livre em torno do segmento início-chegada; falha explicitamente se não houver espaço suficiente.
- Fase 16: `PhaseDatasetSplitter` separa treino e avaliação agrupando variantes pela fase-fonte, evitando vazamento de variantes correlacionadas entre conjuntos.
- Fase 16: iniciado `neural_link_game.curriculum` com gerador determinístico de variações de fases e `AlternativeRouteGenerator` para criar corredores alternativos deslocando obstáculos; posição da chegada e geometria de elementos variam pela dificuldade, com identidade e proveniência da variante preservadas. Dificuldade zero mantém a posição original da chegada.

- Fase 14: implementados avaliação objetiva, ranking, seleção de progenitores, elitismo configurável, mutação determinística, reprodução, medição de diversidade, detecção de estagnação, genealogia e relatórios por geração.
- Fase 14: implementado o coordenador do ciclo evolutivo e checkpoints atômicos com população, cérebros, linhagem, avaliação, seleção, diversidade, estagnação e histórico. Retomada restaura as configurações de seleção/mutação/diversidade/estagnação e a geração exata do rastreador.
- Fase 14: checkpoints existentes não são sobrescritos pelo mesmo identificador; o carregamento valida IDs e topologias. Cruzamento permanece desativado na primeira versão.
- Fase 14: o coordenador salva checkpoint antes de executar cada geração e na fronteira para a geração seguinte; uma interrupção permite reiniciar a geração atual sem alegar salvamento de estado parcial.
- Fase 15: criada memória episódica individual em SQLite, com experiências, eventos, métricas, snapshots e exportação/importação.
- Fase 15: persistência episódica conectada ao encerramento do episódio, gravando cada indivíduo assim que termina, sem esperar o fim do lote populacional.
- Fase 15: criada memória coletiva contextual em SQLite, com deduplicação por fase/revisão/contexto, evidências, proveniência, status de validação/refutação/disputa, busca e exportação/importação JSON.
- Fase 15: EpisodeRunner pode classificar descobertas pela memória coletiva e despachar imediatamente eventos explícitos para score/gravador; EvolutionCoordinator conecta a memória coletiva e pode persistir episódios concluídos.
- Fase 15: adicionada consulta de descobertas validadas estritamente no mesmo contexto; os bancos SQLite agora fecham conexões em todos os caminhos de operação.
- Fase 15: EpisodeRunner expõe consulta ao histórico episódico do próprio indivíduo e consulta à memória coletiva validada do contexto atual.
- Fase 15: `MemoryReplayPolicy` reutiliza ações coletivas validadas em estados sensoriais correspondentes; qualquer ação conflitante dentro do limite configurado aciona fallback neural.
- Fase 15: `EpisodicReplayPolicy` pode reutilizar transições do próprio indivíduo somente de episódios bem-sucedidos, com recompensa não negativa e contexto pré-ação idêntico; tentativas malsucedidas não são reproduzidas.
- Fase 15: cada transição episódica persiste o contexto pré-ação, permitindo replay pessoal sem confundir estados de objetivos diferentes.
- Fase 15: o histórico episódico consultado para replay pessoal é carregado uma vez por episódio, evitando consultas repetidas ao SQLite durante cada passo.
- Fase 15: consultas limitadas priorizam episódios e descobertas vistos mais recentemente; exportações completas mantêm o acervo integral.
- Fase 15: reiniciar um episódio preserva os conectores de memória e o callback de persistência, sem perder a integração após o reset.
- Fase 15: o ID único do episódio agora também faz parte dos metadados do registro serializado, conectando evidências coletivas ao episódio de origem.
- Fase 15: eventos explícitos de descoberta/erro não podem mais alterar pontuação ou memória após o episódio ser finalizado.
- Fase 15: reivindicações idempotentes de recompensa para candidatos validados tardiamente são atribuídas à primeira evidência e aplicadas antes da avaliação/seleção; registros históricos também recebem o ajuste após a seleção.
- Fase 15: o banco coletivo migra do schema 1 para 2 preservando reivindicações pendentes e aplicadas; exportação/importação mantém o estado dessas recompensas.
- Fase 15: conclusão bem-sucedida de uma fase passa a gerar automaticamente a primeira descoberta contextual validada, preservada mesmo se o score global do indivíduo for negativo.
- Fase 15: objetivos concluídos antes do fim da fase também geram descobertas validadas; contexto de replay inclui a assinatura pré-ação dos estados dos objetivos.
- Fase 15: coletas bem-sucedidas de itens (`item.collected`) geram descobertas contextuais com estado, ação e consequência, independentemente da conclusão posterior da fase; aberturas de portas pelo agente também geram descobertas contextuais (`door.opened`), com evento semântico emitido apenas na transição fechada→aberta; ativações de entidades pelo agente (`entity.activated`) também são registradas somente na transição desativada→ativada; classificação e recompensa continuam sob controle da memória coletiva.
- ADR-008 documenta as escolhas da primeira política evolutiva.
- ADR-009 documenta a separação entre memória episódica e coletiva, o contexto obrigatório, a validação explícita e os limites de recompensa tardia.
- Fase 14: adicionada preservação ativa de diversidade por seleção farthest-first de até quatro progenitores entre os sobreviventes; política persistida e restaurada nos checkpoints.
- Fase 14: elitismo, quando ativado, preserva os indivíduos de maior ranking; a escolha farthest-first é aplicada ao conjunto usado para reprodução por mutação.
- Atualizados README, arquitetura, documentação de população, MEMORY.md, roadmap e RESUME_SESSION.md. Integração/validação final continua pendente; nenhum teste ou build foi executado.


- Criada a especificação funcional e técnica inicial em `docs/FOUNDATION_SPEC.md`: perfis de uso, vocabulário, ciclos de execução, critérios de aceite, dados persistidos, estratégia de versionamento e processo ADR.
- Registradas explicitamente como abertas as escolhas de arquitetura neural, aprendizado, evolução e validação de descobertas.
- Iniciada a execução do roadmap pela conclusão documental da Fase 0.

- Fase 0 marcada como concluída no roadmap após registrar todos os seis itens de especificação pendentes em `docs/FOUNDATION_SPEC.md`.
- README e notas de arquitetura atualizados para apontar a especificação e o processo ADR.

- Criada a fundação Python em `src/neural_link_game`, com pacotes separados, contratos Protocol, configuração, coordenadas, aleatoriedade nomeada, logging, erros tipados e envelope JSON versionado.
- Criado `docs/ARCHITECTURE.md`, ADR-001 e `docs/DEPENDENCIES.md`. Runtime segue sem dependências externas; setuptools é somente backend de build.
- Registrada a pendência de validação da fundação para a etapa final, sem executar testes ou compilações.

- Implementada a base do mundo 2D: entidades com IDs estáveis, ciclo de vida, snapshots, barramento de eventos e atualização por passos.
- Implementados relógio de passo fixo, controle de execução/pausa/passo/reinício, execução headless e gravador versionado de episódios.
- Implementados câmera 2D, grade lógica e adaptador de janela Tkinter. Integração visual completa e validação final ainda pendentes.

- Integrada a execução visual mínima: `WorldApplication` conecta janela Tkinter, runner, renderer e câmera; entidades são desenhadas como marcadores de depuração e a grade é renderizada no viewport.

- Implementado ComponentHost e ModularIndividual com CircleVisual, CircleCollider, SensorSuite e DirectionalMovement.
- WorldEntity agora aceita composição por componentes; snapshots preservam subclasses e componentes por cópia profunda.
- Renderer de depuração exibe corpo visual e colisor em camadas separadas.
- Registrada a decisão em ADR-002. Integração física e sensores concretos permanecem nas fases seguintes.

- Implementado PhysicsBody com massa, velocidade, aceleração, restituição, atrito e estado estático.
- Implementados RectangleCollider orientado, WorldBounds e PhysicsSystem com colisões círculo-círculo, círculo-retângulo e limites.
- Implementadas zonas circulares de perigo/segurança/objetivo e eventos de contato, morte e chegada.
- Integrada a opção de PhysicsSystem ao WorldApplication e adicionadas fábricas de cenários para validação final.
- Registrados modelo e limitações em docs/PHYSICS.md e ADR-003. Nenhuma validação foi executada.

- Criado PhaseDocument com camadas, entidades, Transform, propriedades, dimensões e validação de referências.
- Criados codec JSON versionado e FilePhaseRepository com gravação atômica e proteção de phase_id.
- Criado PhaseEditorModel com seleção múltipla, mover, girar, duplicar, excluir, copiar/colar, propriedades, camadas e undo/redo.
- Documentado o schema em docs/PHASE_FORMAT.md e registrada a decisão ADR-004. Interface gráfica do editor ainda pendente.

- Criado editor visual Tkinter com grade, seleção de células/objetos, zoom, pan, posicionamento, seleção múltipla, mover, girar, duplicar, copiar/colar, excluir, propriedades e camadas.
- Adicionados atalhos de teclado, undo/redo e fluxo de criar/abrir/salvar fases pelo repositório local.
- Criado renderer específico do editor e documentação de uso em docs/EDITOR.md. Interface ainda não executada; validação reservada ao final.

- Criado catálogo declarativo de elementos no domínio com propriedades tipadas, valores padrão, categorias e previews.
- Criado PhaseValidator com validação de tipos, limites, rotas e referências de teletransportadores/portas/chaves.
- Criado PhaseLoader para converter fases validadas em entidades e componentes de runtime.
- Adicionados componentes de estado para coletáveis, portas, teletransportadores, patrulhas e armadilhas, além de corpo visual retangular.
- Renderer do mundo passou a desenhar corpos e colisores retangulares separadamente. Engine não depende mais do pacote editor.
- Registrado ADR-005 e guia docs/ELEMENT_CATALOG.md. Comportamentos ativos avançados continuam pendentes.

- Criados ScenarioEntity, estados, objetivos, BehaviorComponent e RuleSetComponent.
- Implementados comportamentos de patrulha, perseguição por proximidade/campo de visão e guarda de área/objeto.
- Implementadas condições de proximidade/evento e ações para estado, evento, porta e ativação de entidade.
- PhaseLoader agora carrega inimigos e comportamentos a partir das propriedades da fase; ScenarioSystem integrado ao WorldApplication.
- PhysicsSystem respeita portas abertas. Regras e referências são validadas antes do carregamento.
- Documentado em docs/SCENARIO_ENTITIES.md; validação final não executada.

- Adicionado ObjectiveGraph com tipos de objetivo, grupos all/any, dependências, pré-condições e pós-condições, persistido no arquivo de fase.
- PhaseValidator agora verifica referências, dependências, ciclos, condições e durações de objetivos.
- Implementado ObjectiveSystem para reach, collect, activate, survive, eliminate, avoid e transport, com estados e eventos de fase.
- Implementada sessão manual sem população neural; PhaseLoader pode criar agente circular sem cérebro no ponto inicial.
- Criado painel JSON de objetivos no editor e comando ManualPhaseTester com controle por teclado.
- Reinício agora restaura mundo, física e objetivos. Documentado em docs/OBJECTIVES.md e ADR-006; validação final pendente.

- Criados dois mapas de referência com início, chegada, obstáculos e objetivo de alcançar a saída.
- Implementado EpisodeRunner headless com limite de passos, objetivo padrão de chegada, sucesso/falha/timeout, reinício e registro de trajetória, observações, ações e eventos.
- Criado RandomController reproduzível e comando para executar episódios de referência.
- ManualPhaseTester permite controle por teclado de indivíduo sem cérebro. Observações básicas não incluem posição da chegada.
- Documentado em docs/REFERENCE_ENVIRONMENT.md. Nenhum episódio/teste executado durante a implementação.

- Implementados SelfStateSensor, RaySensor, ContactSensor, GoalVectorSensor e ProximitySensor.
- SensorSuite declara dimensões/descriptors, concatena observações em ordem estável e rejeita valores/dimensões inválidos.
- Indivíduos circulares recebem suite padrão de 26 valores; EpisodeRunner entrega observações reais dos sensores aos controladores e registra o vetor.
- Raios detectam colisores e zonas circulares; chegada é percebida por vetor relativo dentro do alcance, sem rota pronta.
- Documentado em docs/SENSORS.md. Prévia visual dos sensores e validação final permanecem pendentes.

- Implementada MLP feedforward autoral com camadas configuráveis, ativações tanh/relu/sigmoid/linear, inicialização Xavier e propagação direta.
- Adicionados trace de ativações, inspeção de pesos/biases, clone, parâmetros planos e serialização versionada.
- Criado FileBrainRepository com escrita atômica; ModularIndividual valida dimensões do cérebro ao anexar.
- EpisodeRunner pode executar com cérebro conectado. Estratégia inicial escolhida: evolução populacional, sem backpropagation; atualização genética será implementada na Fase 14.
- Documentado em docs/NEURAL_NETWORK.md e ADR-007. Experimentos e validação numérica não executados.

- Integrado o ciclo individual observar/decidir/agir/consequência e registro de experiências por transição.
- Episódios agora registram estado inicial/final, observações, ações, eventos, score e métricas.
- Criados codec e repositório atômico/versionado para estado do indivíduo, incluindo transform, movimento, física e cérebro.
- Adicionada comparação de resultados antes/depois; validação dos eventos de descoberta permanece pendente da memória coletiva.
- Corrigida contagem de mortes; colisões são métricas independentes e não geram automaticamente penalidade de caminho errado.
- Nenhum teste ou build executado; validação reservada à etapa final.

- Adicionado NeuralEpisodeViewer com execução neural em tempo real, pausa/continuação, passo único, reinício e métricas na tela.
- Adicionada CLI para abrir fase e cérebro salvos: `python -m neural_link_game.rendering.neural_episode_cli --phase-id ID --brain-id ID`.
- Snapshots do episódio agora guardam referência opcional ao brain_id. Persistência individual reutiliza IndividualSnapshot/FileIndividualRepository já existentes; parâmetros neurais ficam no FileBrainRepository.
- Removidos dois arquivos de persistência redundantes após inspeção da implementação existente.
- Visualização ainda não foi executada; validação fica reservada à etapa final.

- EpisodeRunner agora expõe hooks explícitos para reportar descoberta nova/conhecida e caminho semanticamente errado; não infere erro a partir de colisão.
- Documentada a dependência futura da validação/deduplicação contextual na memória coletiva.

- Criada PopulationFactory com dez indivíduos por padrão, IDs estáveis, cérebro independente e seeds de rede determinísticas.
- Adicionados Population/PopulationMember com geração, progenitores, histórico e estado de eliminação.
- Criado PopulationRunner para execução lockstep, lote headless e threads com pool reutilizado e encerramento seguro.
- Criado PopulationViewer em grade com seleção individual, status e métricas; CLI disponível em `python -m neural_link_game.rendering.population_cli`.
- EpisodeRunner e PhaseLoader agora aceitam identidade estável do indivíduo; reset preserva ID, brain_id e geração.
- Testes/build não executados, conforme regra de execução; validação final pendente.

- População distingue status morto de falha genérica e conta membros eliminados separadamente.
- Visualizador destaca o membro selecionado e mostra histórico/generation; encerramento da janela fecha workers.
- Pool de threads reutilizado e limitado a no máximo quatro workers por padrão e nunca acima do tamanho da população.
