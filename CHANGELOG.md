# Changelog

## [Unreleased] - 2026-11-29

### Visão ao vivo da execução (CP-036)
- Problema: “Iniciar” rodava a geração inteira de uma vez e mostrava só contadores; o serviço também não ligava a memória coletiva nem o chat, então “Descobertas” ficava sempre em 0.
- Núcleo: `EvolutionCoordinator.run_generation` foi dividido em `begin_generation` → `create_runner` → `complete_generation` (+ `fail_generation`), com comportamento idêntico para a execução em lote. Novo `service/live_run.py` (`LiveRun`) avança a população **uma rodada por chamada**, devolve posição/estado/pontuação de cada indivíduo, o trecho percorrido e as linhas do chat, e finaliza a geração (avaliação, seleção, reprodução, checkpoint) quando o último indivíduo termina.
- Fachada (aditivo; API v1 mantida): `experiments.live_step` (`steps` 1–500, padrão 1), `experiments.live_frame` (retomar a tela) e `experiments.live_abort` (descartar e voltar ao início da geração). `experiments.run_generation` é recusado enquanto há geração ao vivo. O status ganhou `live`. Falha no meio da geração restaura o último checkpoint.
- A memória coletiva passou a ser ligada em todos os experimentos (classifica e pontua descobertas inéditas de célula, item, porta, ativação e objetivo) com a repetição de ações lembradas **desligada**: cada cérebro continua decidindo sozinho. Cada experimento ganha `runs/<id>/collective.sqlite3` e `runs/<id>/world-knowledge.sqlite3`.
- Chat dos agentes (somente o relevante): descobertas inéditas (células agregadas na 1ª, 5ª e a cada 10ª), item/porta/ativação/objetivo/solução inéditos, alertas de 3ª entrada na mesma célula e de inatividade, chegada, fim de vida (tempo esgotado, fora da corrida), morte e marcos da geração. Sem ruído de evidência de transição, descoberta já conhecida ou colisão.
- App: “Iniciar”/“Continuar” abre a tela ao vivo no lugar da lista: mapa com cada indivíduo numerado e colorido andando, quadrados já pisados, entidades encontradas (alcance de 4 quadrados; chave “mapa completo” mostra tudo), trilhas, lista com estado/pontuação/células, controles ▶/⏸, **Passo** (uma rodada), velocidades (Lento, 1 rodada, ×5, ×25), cartão de fim de geração com “Próxima geração”/“Descartar” e o chat. “Geração rápida (sem animação)” continua disponível. Sair da tela guarda a geração; “Continuar” retoma de onde parou.
- Modo automático (chave na tela, ligado por padrão): ao fim de cada geração mostra o resultado por 1,5 s e inicia a próxima sozinho, sem parar; desligado, pausa no fim de cada geração.
- Limite conhecido: o chat é publicado e exibido, mas ainda não alimenta as entradas dos cérebros (isso exige o modo de decisão espacial por chat, que muda o tamanho da rede). O desempenho no celular não foi medido (≈50 ms por rodada com 10 indivíduos neste ambiente, metade em SQLite).
- Testes: `tests/test_live_run.py` (7) e +2 no contrato da interface. Suíte completa passou neste ambiente; Kotlin não compilado.

### Editor de fases por grade (CP-035)
- Núcleo: `service/grid_phase.py` monta a fase a partir do rascunho (grade até 1000×1000, ponto A, ponto B, até 5000 blocos `wall`/`obstacle`/`damage_zone`), valida limites e cobertura de A/B, gera o identificador a partir do nome sem sobrescrever e informa `reachable` (busca em largura A→B; aviso, não impede salvar). Novo método `phases.create_from_grid` na fachada (aditivo; API v1 mantida). Cada quadrado = 1 unidade; `row` 0 é o topo (mundo com Y para cima).
- App: botão “Nova fase” → menu de tamanho (10, 20, 50, 100, 400 ou personalizado, com miniatura) → editor com zoom/deslocamento, ferramentas Mover, A (partida), B (chegada), Parede, Obstáculo, Perigo e Borracha; toque coloca bloco L×A configurável, arraste desenha retângulo livre (ex.: 230×30), desfazer, confirmação ao sair e fluxo guiado A → B → blocos. Linhas finas só aparecem onde cabem (a cada 1, 5, 10… quadrados), então a grade 400×400 continua utilizável.
- Testes: `tests/test_grid_phase.py` (12) e +3 no contrato da interface (resposta, tipos de bloco e limites iguais em Kotlin e Python). Uma fase 10×10 criada pela grade rodou uma geração no núcleo. Kotlin não compilado.
- Fora desta etapa: editar fases já existentes (só cria fases novas), outros elementos (portas, chaves, teletransportadores), rotação de blocos.
- Falhas anteriores confirmadas no ZIP do CP-033 (não relacionadas): `test_contextual_planning::test_replanning_is_allowed_mid_window_and_does_not_itself_penalize` e 3 em `test_integration_consolidation.py`.

### Melhoria da interface Compose (CP-034)
- Tema da marca (`ui/NlgTheme.kt`) com modo claro e escuro seguindo o sistema, paleta de `docs/BRAND_IDENTITY.md`, cores semânticas (sucesso, aviso, informação) e séries de gráfico; `res/values[-night]/themes.xml` evita o clarão branco antes do Compose; `enableEdgeToEdge()`.
- Componentes compartilhados (`ui/Components.kt`): `ScreenContainer` (largura máxima 720 dp para tablet/paisagem), `StatusPill`, `StatTile`, `EmptyState`, `LegendItem`.
- Gráficos: eixos com valores, grade, geração inicial/final, último valor na legenda, série tracejada (não depende só da cor), valores ausentes/NaN interrompem a linha, eixo em porcentagem para taxas, descrição de acessibilidade.
- Fases: busca por nome/id, contagem de inválidas, cartões com selos, grade e legenda por tipo no mapa, toque seleciona a entidade mais próxima, lista de entidades, validação carregada antes de abrir o detalhe, botão Voltar do sistema.
- Experimentos: barra empilhada da população com legenda por extenso, resumo da última geração em blocos, confirmação ao finalizar, diálogo de criação rolável com erros por campo e aviso de identificador já existente.
- Laboratório: seletor horizontal, abre o primeiro experimento automaticamente, botão Atualizar, resumo da última geração.
- Aba e experimento escolhido sobrevivem à rotação (`rememberSaveable`); selo na aba Experimentos enquanto há geração em execução.
- `tests/test_android_ui_contract.py` +3 testes (tema do manifesto claro/escuro, paleta × `BRAND_IDENTITY.md`, rótulos em português). Fachada do núcleo inalterada.
- Não compilado e não executado no Android (sem SDK/Gradle aqui). Verificação: parênteses/chaves balanceados nos `.kt`, teste de contrato (7 ok), `check_core_boundaries.py` e `check_code_docs_separation.py`.

### Interface Compose do app (CP-033)
- Android: `Models.kt` (parsers), `NlgRepository.kt`, `NlgViewModel.kt` e telas `ui/` (fases com pré-visualização e validação, experimentos com criar/executar geração/retomar/finalizar, laboratório com gráficos por geração). `MainActivity` agora abre `NlgApp`; dependência `compose.foundation` no catálogo.
- `tests/test_android_ui_contract.py` (4 testes) confere as chaves da fachada lidas pela interface.
- Não compilado e não executado (sem Android SDK/Gradle). Visualizador de episódio pendente: a fachada v1 não expõe episódios.

### Documentação da consolidação (CP-032, pacote 9)
- Novo `docs/CONSOLIDACAO-PRE-EXP005.md`: decisões D1 a D11 × código × testes, matriz de integração, riscos e pendências da validação final. Plano, RESUME_SESSION e README atualizados. Nenhum código alterado; testes não executados.

### Testes de integração (CP-031, pacote 8 concluído em código)
- `tests/test_integration_consolidation.py` ganha 5 testes (14 no total): herança de células por avô → pai → filho (4), planos a cada 10 passos e replanejamento livre em vida real de `_make_life` com cérebro roteirizado (7), penalidade `-1` só após 10 passos repetitivos e sem punir exploração, retorno ao caminho conhecido nem região já descoberta por outro indivíduo (8).
- Matriz da seção 4 do plano: todos os itens escritos. Verificação: `ast.parse` e verificadores estáticos; testes NÃO executados (reservados à validação final).

### Testes de integração (CP-030, pacote 8, parcial)
- `tests/test_integration_consolidation.py` (9 testes) usa vidas reais de `_make_life` em modo 2+X com bancos temporários: publicação com recebimento em lote (1), experiência de morto visível a recém-nascido após o ciclo apagar o chat (2), ofertas espaciais fora do depósito e do mapa do recém-nascido (3), aceitar × ignorar (5), entradas/saída da rede seguem o mapa individual sem consulta ao mapa global (6), posição de B não altera nenhuma entrada (9), +2 só na primeira descoberta global (10) e smoke de 3 indivíduos × 100 rodadas.
- Pendentes do pacote 8: itens 4 (herança avô→pai→filho), 7 e 8 (planejamento e penalidade contextual dentro de vida criada por `_make_life`). Os componentes já têm testes unitários (`test_individual_planning.py`, `test_penalty_regime.py`).
- Verificação feita: `ast.parse` e os dois verificadores estáticos. Os testes novos NÃO foram executados (reservados à validação final).

### Observabilidade individual (CP-029, pacote 7)
- `IndividualSpatialMap`: origem por célula (`memory`, `chat`, `own`), `origin_counts()` e `visited_cells()`; `add_known(cell, origin)`. Não altera as 20 entradas do sensor.
- `EpisodeRunner.individual_diagnostics()` (somente leitura) registrado em `individual_diagnostics` no metadata do episódio e nos registros do executor. Observatório e mapa global intactos.
- `tests/test_individual_diagnostics.py` (4 testes). Suíte: 312 passam, 2 puladas, 1 falha anterior.

### Planejamento contextual integrado (CP-028, pacote 6 / D8–D9)
- Novo `engine/individual_planning.py` (`IndividualPlanner`, `decode_plan_mode`): saída neural `plan_mode` (explorar / livre / seguir caminho conhecido), alvo na direção da ação, estado do alvo só pelo mapa individual, janela de 10 passos e replanejamento livre.
- `EpisodeRunner`: `contextual_planning_enabled` (padrão desligado) e `planning_penalty` (-1), preservados em `reset()`; `extra_output_size` soma chat e `plan_mode`; avaliação por passo com `RepetitionTracker` + `ContextualPlanning`; `-1` por 10 repetições comprovadas consecutivas via `ScoreTracker.apply_penalty` (`aimless_repetition`); resumo em `planning_summary` e no metadata `contextual_planning` do registro.
- Executor: `--contextual-planning`; `planning` nos registros `life_ended` e `recent_lives`.
- `tests/test_individual_planning.py` (13 testes). Suíte: 308 passam, 2 puladas (RLIMIT_AS fora do Android), 1 falha anterior. Smoke do executor nas arquiteturas legacy e 2+X.

### Foco exclusivo em Android (CP-026)
- O app é Android: interface Kotlin/Compose sobre o núcleo Python. Removidos o editor visual, os visualizadores/renderizadores de janela e o painel do laboratório que não pertencem ao app, com seus testes.
- Medição de RSS, limite rígido de memória e inventário de bibliotecas nativas usam apenas `/proc` e `RLIMIT_AS` (kernel do Android).
- `scripts/check_core_boundaries.py` proíbe a existência de pacotes `rendering`/`editor` no núcleo.
- Removidos os comandos `editor` e `lab` da CLI e os entry points correspondentes; classificação do pacote: `Operating System :: Android`.
- Release: o manifesto exige pacote Android (`.apk`/`.aab`) e SBOM; removido o workflow de release anterior.

### Limpeza de referências a outras plataformas (CP-027)
- Medidores de memória, `RLIMIT_AS` e inventário nativo só aceitam `sys.platform == "android"` (app e Termux); removidos o ramo `linux` e a guarda de toolkit gráfico do verificador de fronteira. Testes de `RLIMIT_AS` reais são pulados fora do Android.
- Removidas de README, RESUME_SESSION, CHANGELOG, ROADMAP, ADR-012, ANDROID, PROJECT_VISION, HARDWARE_REQUIREMENTS, DEPENDENCIES, NATIVE_LIBRARIES e dos comentários/mensagens do código as menções a ambientes que não são o Android; o texto passa a falar apenas de Android (app e Termux como ambiente de validação do núcleo).

### Memória coletiva 2+X, parte 3: overlay somente leitura (CP-025, pacote 5 / D4)
- `SemanticMemory.add_collective_overlay` e `load_collective_baseline`: evidência coletiva soma-se em `query`/`features` apenas em memória; nada é gravado no banco individual, logo não é herdada nem consolidada como experiência própria.
- `EpisodeRunner`: no recebimento em lote (2+X), `transition-evidence` vira overlay e deixa de ser gravada em `individual_memory`; a própria experiência e a de pai/ancestrais (`collective_excluded_senders`) ficam fora para não contar duas vezes. O recém-nascido carrega a linha de base do depósito como overlay. Fora do 2+X o comportamento anterior é mantido.
- Com isso o cérebro passa a usar a evidência coletiva pelo `SemanticMemorySensor` existente (sem novas entradas). Viés documentado: a contagem coletiva só tem eventos relevantes, diferente do `semantic-context`, que conta todos os passos. Pacote 5 concluído em código; testes em `tests/test_collective_overlay.py`, não executados.

### Memória coletiva 2+X, parte 2: depósito durável e ciclo (CP-024, pacote 5 / D2 e D3)
- Novo `memory/experience_deposit.py` (`CollectiveExperienceDeposit`, `experience-deposit.sqlite3` na pasta de memória): arquivamento idempotente do chat com cursor persistido por mapa; `transition-evidence` agregada por remetente, contexto e desfecho; eventos discretos guardados um a um; ofertas espaciais (`area-discovery`), avisos de penalidade e mensagens dirigidas nunca entram. Banco próprio, sem alterar o esquema do banco de herança.
- `WorldKnowledgeMemory.read_all_messages` para arquivar antes da limpeza.
- Executor (2+X): o ciclo de 100 rodadas segue arquivar → vivos processam em lote → apagar o chat. No nascimento: arquivar, carregar `EpisodeRunner.collective_baseline` (agregados e eventos sem pai e ancestrais, que já chegam por herança) e só então posicionar o cursor do chat. Recém-nascidos sem pai passam a ter acesso às experiências anteriores. Preservado em `reset()`.
- Ainda pendente: D4 (overlay somente leitura em SemanticMemory/SemanticKnowledge; hoje a linha de base é carregada, mas nenhum sensor a lê). Testes em `tests/test_experience_deposit.py`, não executados.

### Memória coletiva 2+X, parte 1: flags e filtro (CP-023, pacote 5 / D1 e D5)
- `EpisodeRunner.collective_publish_enabled` e `collective_receive_mode` (`off`, `continuous`, `batch`) separam publicação e recebimento; `collective_communication_enabled` continua como atalho (publica e recebe de forma contínua). Preservados em `reset()`.
- Executor: legacy publica e recebe de forma contínua (inalterado); 2+X agora publica durante a vida e recebe em lote no fechamento do ciclo. Corrige a ausência de `transition-evidence` e `interaction-result` no 2+X.
- Filtro D5: no regime `contextual`, `transition-evidence` só carrega consequências relevantes (colisão, descoberta nova, item, porta, ativação); `discovery.known` e consequências de penalidades antigas deixam de gerar mensagem. O regime `legacy` mantém o comportamento anterior.
- Pendente do pacote 5: depósito durável (D2), ciclo arquivar→processar→limpar e linha de base no nascimento (D3), overlays sem duplicação (D4). Testes em `tests/test_collective_flags.py`, não executados.

### Chat espacial enriquecido (CP-022, pacote 4 / D7)
- `EpisodeRunner.spatial_chat_enriched_enabled`: 5 entradas finais de contexto da oferta (distância, célula já conhecida, fração de vizinhos desconhecidos, idade, nº de pendentes), calculadas só com o mapa individual. A escolha aceitar/ignorar vale para a oferta em vista (`_viewed_offer_id`). Flag preservada em `reset()`; `extra_input_size` inclui as novas entradas.
- Executor: `--enriched-chat-decision` (padrão desligado; recusado na arquitetura legacy), metadado e resumo `enriched_chat_decision`.
- Testes adicionados a `tests/test_individual_map.py`; não executados. Documentação em `docs/INDIVIDUAL_MAP_SENSOR.md`. Verificação: `ast.parse` e verificadores estáticos.

### Mapa individual e sensor de mapa (CP-021, pacote 3 / D6)
- Novo `engine/individual_map.py` (`IndividualSpatialMap`): cache incremental do mapa conhecido por esta vida (herança, visitas próprias, chat aceito) e 20 entradas neurais (posição, extensão em 8 direções, densidade em 8 setores, visitas à célula atual, tamanho do mapa). Nenhuma consulta SQL por passo; o mapa global não é usado.
- `EpisodeRunner`: `individual_map_sensor_enabled`, `extra_input_size`/`extra_output_size` (parametrizam `attach_brain`), propriedade `individual_map`, semeadura sob demanda e atualização em `_record_spatial_visit` e `accept_collective_map_message`. Novas entradas ficam ao final da observação.
- `reset()` agora preserva `spatial_chat_decision_enabled` antes de reconectar o cérebro (antes a flag era perdida e o contrato do cérebro divergia) e preserva o mapa individual.
- Executor: `--individual-map-sensor` (padrão desligado, preserva o comportamento anterior), tamanhos de rede derivados de `extra_input_size`/`extra_output_size`, metadado e resumo `individual_map_sensor`.
- Documentação: `docs/INDIVIDUAL_MAP_SENSOR.md`. Testes: `tests/test_individual_map.py`, não executados (reservados à validação final). Verificação: `ast.parse`, `check_core_boundaries.py` e `check_code_docs_separation.py`.

### Regra inviolável: experimentos só em documentos (CP-020)
- Adicionado `scripts/check_code_docs_separation.py` (estático) e `tests/test_code_docs_separation.py`: falham se `src/`, `tests/`, `scripts/` ou `android/` citarem experimentos numerados. Regra registrada em `docs/ARCHITECTURE.md`, `README.md` e `RESUME_SESSION.md`.
- Executor: removidos o ID e o diretório do EXP-002; padrões neutros `a-to-b-legacy` e `a-to-b-2plusx`, com diretório `artifacts/<id em minúsculas>`.
- `tests/test_core_service.py`: identificadores de fixture renomeados para `execucao-a`.

### Regime de penalidades contextual (CP-018, pacote 2 / D10)
- `EpisodeRunner.penalty_regime` (`legacy` padrão, `contextual`), validado e preservado em `reset()`. No regime `contextual` ficam desligados: -30 por terceira entrada na mesma célula (e o `repeated-cell-warning`), -50 de inatividade (e o `inactivity-warning`) e a pressão de exploração (-10). `legacy` mantém o comportamento exato de EXP-002/003/004. +2 na primeira descoberta global permanece.
- Executor: `--penalty-regime` (padrão `legacy`; fixo `contextual` no perfil exp-005), repassado a todas as vidas, gravado no resumo; as mensagens impressas descrevem o regime ativo.
- Adicionado `tests/test_penalty_regime.py`; não executado (reservado à validação final). Verificação: `ast.parse`.
- Atenção: até o pacote 6 (ligação do D9), o regime contextual só remove as penalidades antigas; o -1 de repetição comprovada ainda não é aplicado em execução.


### Experimentos como documentação, não código (CP-019)
- Por decisão do usuário, EXP-003, EXP-004 e EXP-005 são apenas documentais. Removidos do código o perfil `experiments/exp005.py`, `configs/exp-005.json`, `tests/test_exp005_profile.py`, `--profile`/`--dry-run-config` e o documento do perfil EXP-005; o ID fixo "EXP-003" e os diretórios `artifacts/exp-003-...` também saíram.
- `examples/run_a_to_b_population.py` mantém `main(argv)` e `--experiment-id`. Padrões: legacy = `EXP-002-a-to-b-5000-rounds` em `artifacts/exp-002-a-to-b-5000`; 2+X = `a-to-b-2plusx` em `artifacts/a-to-b-2plusx`; com ID próprio, `artifacts/<id em minúsculas>`. Cada execução usa diretórios novos e nada é herdado de outro experimento.
- Comentários e docstrings do código não citam mais EXP-003/004/005. Exemplo do README usa `artifacts/<experimento>/`.

### Regime de penalidades contextual (CP-018, pacote 2 / D10)
- `EpisodeRunner.penalty_regime` (`legacy` padrão, `contextual`), validado e preservado em `reset()`. No regime `contextual` ficam desligados: -30 por terceira entrada na mesma célula (e o `repeated-cell-warning`), -50 de inatividade (e o `inactivity-warning`) e a pressão de exploração (-10). `legacy` mantém o comportamento exato de EXP-002/003/004. +2 na primeira descoberta global permanece.
- Executor: `--penalty-regime` (padrão `legacy`; fixo `contextual` no perfil exp-005), repassado a todas as vidas, gravado no resumo; as mensagens impressas descrevem o regime ativo.
- Adicionado `tests/test_penalty_regime.py`; não executado (reservado à validação final). Verificação: `ast.parse`.
- Atenção: até o pacote 6 (ligação do D9), o regime contextual só remove as penalidades antigas; o -1 de repetição comprovada ainda não é aplicado em execução.


### EXP-005: identidade e configuração (CP-016, pacote 1 / D11)
- Adicionado `experiments/exp005.py` (`Exp005Config`, dataclass imutável que rejeita qualquer valor diferente dos fixos, campo desconhecido/ausente ou tipo errado), `configs/exp-005.json` e `docs/EXP-005-A-TO-B-2PLUSX-10-INDIVIDUOS-CONTEXTUAL.md`. `released = false`: a execução real continua recusada.
- `examples/run_a_to_b_population.py`: `main(argv)`, `--experiment-id`, `--profile exp-005` (valores fixos, sem sobrescrita), `--dry-run-config` (sem criar arquivos). O ID "EXP-003" deixou de ser fixo em metadados, resumo e diretórios padrão; sem as novas opções o comportamento de EXP-002/003 é idêntico (padrões de semente, população, arquitetura e limite agora resolvidos após o parse).
- Adicionado `tests/test_exp005_profile.py`; não executado (reservado à validação final). Verificação feita: `ast.parse` e `check_core_boundaries.py`.


### Decisão D9: repetição improdutiva comprovada (CP-015)
- Adicionado `evolution/repetition.py` (puro, sem dependência do ambiente): `RepetitionTracker`, `RepetitionVerdict`, `RepetitionKind` e `build_action_assessment`. Repetitiva = sem célula inédita para o indivíduo, sem informação nova, sem coerência com plano de destino conhecido e (a) parado sem comando de movimento ou (b) reentrada em célula ocupada nos últimos 10 passos. Passos parados ocupam espaço na janela.
- `ContextualPlanning.assess`: ação neutra/obstruída agora **zera** a sequência (exige 10 repetições comprovadas consecutivas); explorar destino desconhecido só conta como propósito se a ação não for laço. Penalidade permanece -1.
- Testes: `tests/test_repetition.py` (novo); em `tests/test_contextual_planning.py`, o teste de travessia de células conhecidas deixou de marcar repetição (atravessar células conhecidas não é repetição pela D9) e foram adicionados laço rumo ao desconhecido e reset por ação neutra. Não executados (reservados à validação final); apenas `ast.parse` e `check_core_boundaries.py`.
- Ainda não ligado ao loop do `EpisodeRunner` (pacote 6 do plano, D8) nem ao `penalty_regime` (D10).


### Benchmark de episódio completo (CP-014)
- Adicionado `lab/episode_benchmarks.py` (`python -m neural_link_game.lab.episode_benchmarks`): roda `EpisodeRunner` + `NeuralNetwork` sobre as fases de referência e divide o custo por passo em etapas (sensores, rede, física, cenário, objetivos, registro, pontuação, experiência etc.), com detalhe por tipo de sensor. Adicionado `tests/test_episode_benchmark.py`. Documentado em `docs/DATA_INTEGRITY_BACKUP.md`.
- Primeira leitura (ambiente de desenvolvimento fora do aparelho, Python 3.12, fase `simple`, rede 26→16→12→2; não é medição de aparelho): sensores ≈ 70–76% do custo por passo nas quatro fases, dos quais `RaySensor` ≈ 84–90%; `observe` é chamado 3× por passo (laço de decisão, início e fim de `EpisodeRunner.step`); rede neural ≈ 6%; física ≈ 10%. A confirmar no aparelho.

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
- Tarefa `syncNlgPython` empacota o núcleo Python (sem interface).
- `CoreBridge.kt` (JSON, fora da thread principal) e `service/android_entry.py` (uma `CoreService` por pasta de projeto); `MainActivity` mostra `api.info` como verificação de integração.
- `docs/ANDROID.md`: seção do projeto Gradle com a avaliação do Chaquopy (licença MIT nos POMs do Central, versões e ABIs) e limitações. `.gitignore` ignora artefatos do Gradle.
- Nada foi compilado nem executado; `gradle-wrapper.jar` e `gradlew` não foram gerados.

### Fase 24: fronteira sem exceções e fachada completa (CP-007)
- `scripts/check_core_boundaries.py`: `ALLOWED_CORE_TO_UI` vazio. Conferência estática (AST) executada ao final do submódulo: sem violações; nenhum teste foi executado.
- `CoreService`: novos métodos `phases.gallery|get|validate|save` e `bundles.export|verify|import`; bundles trafegam por `exports/` e `inbox/` com nomes simples (sem caminhos), sem sobrescrita.
- Testes adicionados em `tests/test_core_service.py` e `tests/test_core_boundaries.py`; não executados (reservados à validação final).

### Fase 24: fronteira núcleo/interface e fachada de serviço
- Adicionado `scripts/check_core_boundaries.py` (AST): núcleo sem pacotes de interface.
- `phase_codec` movido para `persistence/phase_codec.py`; `persistence` e `distribution` passam a importar do novo local.
- Adicionado `neural_link_game.service.CoreService` (API v1, JSON, uma geração por chamada, retomada por checkpoint, erros estruturados).
- Adicionados `tests/test_core_service.py` e `tests/test_core_boundaries.py`; não executados.

### Fase 24: Android (planejamento e compatibilidade de plataforma)
- Roadmap ganhou a Fase 24 (Android) e o item 13 da ordem macro; criados `docs/ANDROID.md` e `docs/decisions/ADR-012-android-hybrid.md` (núcleo Python, interface Kotlin/Compose, hotspots em Kotlin somente após medição).
- `memory_usage` e `hard_memory_limit` reconhecem `sys.platform == "android"`; testes adicionados, não executados.

### Fase 23: inventário de bibliotecas nativas
- Adicionado `scripts/inventory_native_libraries.py` (versões reportadas, módulos de extensão, bibliotecas mapeadas em `/proc/self/maps` com SHA-256) e `docs/NATIVE_LIBRARIES.md`.
- `scripts/create_sbom.py` aceita `--native-inventory` (repetível) e registra bibliotecas como pacotes com checksum e licença NOASSERTION.
- Adicionado `tests/test_native_inventory.py`; não executado. Nenhum inventário foi gerado ainda.

### Fase 21: limite rígido de memória
- Adicionado `core/hard_memory_limit.py` (RLIMIT_AS reversível no Android; recusa explícita quando o mecanismo não existe) e `ExecutionBudget.hard_memory_limit_bytes`.
- `PopulationRunner.run_batch` aplica/restaura o limite, converte `MemoryError` em `stop_reason="hard_memory_limit"` e registra o mecanismo no resumo; metadata do laboratório registra o limite.
- Adicionado `tests/test_hard_memory_limit.py`; não executado.

### Fases 7 e 11: reconciliação e experimentos numéricos
- Itens da Fase 11 sobre mecanismo de aprendizado/atualização de parâmetros reconciliados com `ParameterMutation` (evolução de pesos).
- Adicionado `tests/test_neural_reference_calculations.py` com cálculos manuais, referência independente para quatro ativações, limites Xavier, ida e volta de parâmetros e determinismo da mutação; não executado.

### Fase 22: validação de configuração de pesquisa
- `ResearchVariantSettings` agora valida `memory_replay_maximum_state_distance` construindo a política correspondente, impedindo que uma configuração inválida passe silenciosamente para o runner.

### Fase 23: distribuição e ecossistema
- Adicionado CLI unificado `nlg` / `neural-link-game` com inicialização de projetos, exemplos, galeria somente leitura, validação de fases e operações de pacote portátil.
- Registrados entry points instaláveis no `pyproject.toml`.
- Adicionado inicializador não destrutivo de projetos e instalador idempotente de quatro mapas de referência.
- Adicionado `PortableBundleManager` com manifesto versionado, hashes SHA-256, snapshots consistentes de SQLite, validação semântica de fases, verificação sem extração e importação sem sobrescrita.
- NLGBundle agora inclui opcionalmente `generations/`, `knowledge/` e `checkpoints/`, com opção CLI para excluir os dados globais.
- Adicionada cobertura automatizada para round-trip, conflitos, traversal e integridade de checksum; testes ainda não executados.
- Adicionados guia do usuário, catálogo de fases demonstrativas, guia técnico de extensões, direção visual inicial com asset SVG `brand.svg` e política de distribuição/compatibilidade.
- Adicionados `update-check`, migração explícita para cópias versionadas, backup completo com snapshot SQLite, verificação e restauração em nova pasta sem sobrescrita.
- Adicionados `scripts/create_sbom.py` (SPDX 2.3 de dependências declaradas e modo opcional de inventário das distribuições instaladas no ambiente de build, com versões/PURL) e `scripts/create_release_manifest.py` (manifesto/checksums SHA-256 que exige o pacote Android e o SBOM antes de aceitar o release).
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
- Manifesto de release exige pelo menos um pacote Android (`.apk`/`.aab`) e `SBOM.spdx.json`; diretórios de distribuição e destinos de SBOM com links simbólicos são recusados.
- Corrigido o resumo final do roadmap, que estava desatualizado e contradizia o estado detalhado das Fases 20 a 23.
- Atualizados README, changelog, roadmap e retomada para refletir o estado real do projeto em 2026-11-28 e as pendências restantes de distribuição.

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
- Fase 21: criado harness reproduzível para benchmark de física; não executado durante a implementação.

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

- Fase 19: laboratório integrado ao coordenador, com metadata de experimento, snapshots da memória coletiva, métricas por geração/indivíduo, trajetórias, traces neurais por tick, snapshots/deltas de pesos, comparação, exportação JSON/CSV e replay por seed/fingerprint de fase. Documentação em `docs/OBSERVABILITY.md`; ainda sem execução/validação.
- Fase 18: biblioteca de fases com metadata, pastas/categorias, prefabs, templates e importação/exportação versionada com registry de migrações. Ainda não executado nem validado.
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
- Implementados câmera 2D e grade lógica. Integração visual completa e validação final ainda pendentes.


- Implementado ComponentHost e ModularIndividual com CircleVisual, CircleCollider, SensorSuite e DirectionalMovement.
- WorldEntity agora aceita composição por componentes; snapshots preservam subclasses e componentes por cópia profunda.
- Registrada a decisão em ADR-002. Integração física e sensores concretos permanecem nas fases seguintes.

- Implementado PhysicsBody com massa, velocidade, aceleração, restituição, atrito e estado estático.
- Implementados RectangleCollider orientado, WorldBounds e PhysicsSystem com colisões círculo-círculo, círculo-retângulo e limites.
- Implementadas zonas circulares de perigo/segurança/objetivo e eventos de contato, morte e chegada.
- Adicionadas fábricas de cenários para validação final.
- Registrados modelo e limitações em docs/PHYSICS.md e ADR-003. Nenhuma validação foi executada.

- Criado PhaseDocument com camadas, entidades, Transform, propriedades, dimensões e validação de referências.
- Criados codec JSON versionado e FilePhaseRepository com gravação atômica e proteção de phase_id.
- Criado modelo de edição de fases com seleção múltipla, mover, girar, duplicar, excluir, copiar/colar, propriedades, camadas e undo/redo.
- Documentado o schema em docs/PHASE_FORMAT.md e registrada a decisão ADR-004.


- Criado catálogo declarativo de elementos no domínio com propriedades tipadas, valores padrão, categorias e previews.
- Criado PhaseValidator com validação de tipos, limites, rotas e referências de teletransportadores/portas/chaves.
- Criado PhaseLoader para converter fases validadas em entidades e componentes de runtime.
- Adicionados componentes de estado para coletáveis, portas, teletransportadores, patrulhas e armadilhas, além de corpo visual retangular.
- Adicionados corpos visuais e colisores retangulares. Engine não depende do domínio de edição.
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
- Criado comando ManualPhaseTester.
- Reinício agora restaura mundo, física e objetivos. Documentado em docs/OBJECTIVES.md e ADR-006; validação final pendente.

- Criados dois mapas de referência com início, chegada, obstáculos e objetivo de alcançar a saída.
- Implementado EpisodeRunner headless com limite de passos, objetivo padrão de chegada, sucesso/falha/timeout, reinício e registro de trajetória, observações, ações e eventos.
- Criado RandomController reproduzível e comando para executar episódios de referência.
- Sessão manual permite controle de indivíduo sem cérebro. Observações básicas não incluem posição da chegada.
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

- Snapshots do episódio agora guardam referência opcional ao brain_id. Persistência individual reutiliza IndividualSnapshot/FileIndividualRepository já existentes; parâmetros neurais ficam no FileBrainRepository.
- Removidos dois arquivos de persistência redundantes após inspeção da implementação existente.

- EpisodeRunner agora expõe hooks explícitos para reportar descoberta nova/conhecida e caminho semanticamente errado; não infere erro a partir de colisão.
- Documentada a dependência futura da validação/deduplicação contextual na memória coletiva.

- Criada PopulationFactory com dez indivíduos por padrão, IDs estáveis, cérebro independente e seeds de rede determinísticas.
- Adicionados Population/PopulationMember com geração, progenitores, histórico e estado de eliminação.
- Criado PopulationRunner para execução lockstep, lote headless e threads com pool reutilizado e encerramento seguro.
- EpisodeRunner e PhaseLoader agora aceitam identidade estável do indivíduo; reset preserva ID, brain_id e geração.
- Testes/build não executados, conforme regra de execução; validação final pendente.

- População distingue status morto de falha genérica e conta membros eliminados separadamente.
- Pool de threads reutilizado e limitado a no máximo quatro workers por padrão e nunca acima do tamanho da população.
