## 2026-12-07 — Ciclo de vida temporal de experimentos

- Auditoria adicional confirmou e corrigiu três falhas: limites de geração agora
  contam coortes temporais completas (índice inicial 0), retomadas reidratam
  scheduler e população juntos sem duplicar sobreviventes ou regravar checkpoint
  parcial, e `until_completion` usa alvo coerente com a população em vez de 1
  implícito. Foram adicionados testes de limite 1/2/3, snapshot real via nova
  instância do serviço e preservação de fila/linhagens/tick.
- Segunda revisão corrigiu o fechamento prematuro quando o primeiro de cinco
  indivíduos morre antes dos nascimentos nos ticks 5/10/15/20. A fila de requests
  da geração 0 agora impede a conclusão antecipada; foram adicionados testes para
  limite com nascimento pendente, equivalência contínua versus pausa/retomada e
  morte que não conta como sucesso em `until_completion`.
- Adicionado `BirthScheduler` serializável com relógio global, nascimento no tick 0, intervalo inicial de cinco ticks, fila FIFO, reposição após mortes, coortes temporais e IDs hierárquicos de linhagem.
- Separadas política de vida individual e duração global nos modos `global_steps`, `generations` e `until_completion`, com validação mutuamente exclusiva.
- Integrados `TemporalPopulationRunner`, `PopulationRunner.add_member()` e `PopulationBreeder.breed_replacement()` sem recriar sobreviventes; a execução temporal permanece viva com população ativa vazia enquanto houver eventos pendentes.
- Persistência atômica de estado lifecycle e transporte da duração pelo CoreService, manifesto, retomada e Android Compose/Kotlin; o fluxo legado por barreira permanece compatível quando nenhum modo temporal explícito é enviado.
- Documentação: `docs/EXPERIMENT_LIFECYCLE_ARCHITECTURE.md`; regressões determinísticas em `tests/test_experiment_lifecycle.py`.
- Validação local: suíte completa **2237 testes e 33 subtests aprovados**; testes focados posteriores em execução temporal/serviço/Android aprovados após a correção final. O clone não possui `android/gradlew`, portanto não foi alegado build Android local.

## 2026-12-06 — Fechamento da primeira auditoria independente

- Módulos 1–11 concluídos na branch `fix/audit-independent-2026-12-06`, sem alteração direta da `main`.
- Validação final: **2212 testes e 33 subtests aprovados**; `compileall` e `git diff --check` aprovados.
- `main` local/remota permanece em `6dca6f508348ecd5dc6e530e23a003e7b44c3250`; branch de correção publicada em `ae710fff74eb671dd48c0a64c0ea5173221676d8`.

## 2026-12-06 — Auditoria independente: validação de max-steps nos CLIs (Módulo 11)

- `run_reference` e `run_single_goal` agora rejeitam `--max-steps` não inteiro ou menor que 1 no próprio `argparse`, com mensagem amigável, stderr e código 2, sem traceback ou artefatos.
- Atualizadas as regressões dos dois entry points; 156 testes direcionados, `compileall` e `git diff --check` aprovados.

## 2026-12-06 — Auditoria independente: investigação de ranking e seleção (Módulo 10)

- Confirmado que `EvolutionCoordinator` mantém `ranking_mode="score"` como padrão histórico documentado; `stable` permanece opt-in conforme decisão registrada.
- Confirmado que o modo `stable` usa progresso binário por conclusão e métricas locais reavaliáveis, sem distância até B; distância aparece apenas em diagnóstico/relatório.
- Nenhum defeito de produção confirmado e nenhum código alterado; 113 testes direcionados, `compileall` e `git diff --check` aprovados.

## 2026-12-06 — Auditoria independente: detector de generalização inconclusivo (Módulo 9)

- `OverfittingDetector` deixou de tratar ausência de amostras/coortes comparáveis como `overfitting_detected=False`; agora retorna `None` (inconclusivo).
- `False` permanece reservado para comparações existentes dentro do limiar, e `True` para gap acima do limiar.
- Adicionadas regressões para conjunto vazio, amostra não comparável e gaps abaixo/acima do limite; 111 testes direcionados, `compileall` e `git diff --check` aprovados.

## 2026-12-06 — Auditoria independente: coerência da observação neural (Módulo 8)

- `EpisodeRunner` agora preserva a observação exata usada na decisão neural quando a escolha de publicação coletiva invalida o cache no mesmo tick.
- O trace neural, a observação persistida e o `ExperienceStep` passam a compartilhar a mesma entrada; cérebros sem `forward_with_trace()` também recebem a tupla normalizada.
- Adicionada regressão para publicação pendente com saída neural extra; 111 testes direcionados, `compileall` e `git diff --check` aprovados.

## 2026-12-06 — Auditoria independente: identidade de descendentes (Módulo 7)

- `PopulationBreeder` deixou de truncar `population_id` no prefixo de 28 caracteres ao criar a próxima geração.
- IDs descendentes preservam o namespace completo quando possível e usam digest determinístico do ID completo quando o limite de 40 caracteres exige compactação, evitando colisões entre populações distintas.
- Adicionada regressão de namespaces com prefixo comum; testes direcionados, `compileall` e `git diff --check` aprovados.

## 2026-12-06 — Auditoria independente: manifesto concorrente (Módulo 6)

- `ExperimentRepository.record_generation()` agora serializa a atualização do manifesto por experimento e relê o índice dentro do lock antes de gravá-lo, evitando perda de gerações quando escritores concorrentes publicam arquivos diferentes.
- `finish_experiment()` usa o mesmo lock para não sobrescrever uma geração registrada simultaneamente.
- Adicionada regressão concorrente de duas gerações; testes direcionados, `compileall`, `git diff --check` e reprodução com dois processos independentes aprovados.

## 2026-12-06 — Auditoria independente: contratos de penalidade (Módulo 1)

- Os regimes `legacy` e `contextual` não suprimem mais a inatividade oficial de -50 nem a pressão configurada de exploração de -10; continuam registrados como metadados compatíveis.
- Inatividade mede deslocamento real e interação relevante, não a presença de um comando neural que pode não produzir movimento.
- As APIs `apply_repeated_cell_penalty` e `apply_penalty(kind="cell.repeated")` agora falham fechadas; a contagem de visitas não altera score nem produz evento. O campo de política antigo permanece somente para leitura/serialização compatível.
- Regressões específicas executadas: `test_penalty_regime.py`, `test_domain_experience_scoring_movement.py`, `test_progress_feedback.py` e testes de integração de configuração/planejamento.
- A auditoria independente referenciada na solicitação não consta no checkout nem foi localizada no ambiente; as conclusões deste módulo são sustentadas pelo código, regressões e regras oficiais disponíveis.

## 2026-12-06 — Proteção antiobjetivo em todos os sensores padrão

- Módulo 2 da correção da auditoria: `RaySensor` passou a ignorar `goal` por padrão, inclusive no executor individual `run_single_goal.py`.
- `goal_vector` e proximidade de `goal` em fases configuráveis agora exigem `allow_goal_guidance=True` explícito; os exemplos A→B não usam essa autorização.
- Snapshots de indivíduos preservam `ignored_entity_types` dos raios, mantendo a proteção após restauração.
- Testes direcionados: 69 aprovados.

## 2026-12-06 — Identidade global e recompensa elegível de descobertas

- Módulo 3 da correção da auditoria: células `spatial-cell:x:y` agora têm identidade global por fase/revisão, independentemente do contexto de decisão.
- O bônus de `+2` só pode ser reivindicado pela primeira evidência com confirmação independente; o filtro vale para promoção automática, validação manual e importação.
- Testes direcionados de memória coletiva e consolidação: 25 aprovados.

## 2026-12-06 — Conformidade da exploração A→B e penalidades

- Suspensa definitivamente a penalidade de `-30` por terceira entrada em célula; repetição improdutiva continua dependendo de evidência contextual D9, nunca de contagem de visitas.
- O executor A→B passou a usar `penalty_regime="contextual"` por padrão; o regime `legacy` permanece somente como compatibilidade para as penalidades permitidas de inatividade/pressão.
- O contador de inatividade agora reconhece `item.collected`, `door.opened`, `entity.activated` e `objective.completed` do próprio agente como ações relevantes, mesmo sem deslocamento.
- Removido `goal_vector` dos sensores padrão de agentes e corpos retangulares; o sensor só é aceito quando uma fase o configura explicitamente.
- O ranking `stable` deixou de calcular aproximação espacial a `reach`/B; o campo compatível `progress` agora é binário e representa apenas conclusão da missão.
- Atualizados `docs/STATUS.md`, `docs/F1A3_REEVALUABLE_SELECTION.md` e `docs/ARCHITECTURAL_PENDING_STATUS.md` para refletir os contratos atuais.
- Adicionadas regressões para terceira entrada sem penalidade, interação relevante sem movimento, ausência de `goal_vector` por default e ranking sem distância a B.
- Validação desta revisão: **2198 passed, 33 subtests passed em 60,20 s**; `compileall`, `py_compile`, `git diff --check`, separação código/docs e fronteiras do núcleo aprovados. Build Android/JUnit não verificável localmente por ausência de SDK Android/Gradle Wrapper.

## 2026-12-06 — Publicação atômica sem sobrescrita

- AUD-NEW-03: fallback de publicação agora usa arquivo temporário no mesmo diretório e `renameat2(RENAME_NOREPLACE)`; se o primitivo não estiver disponível, falha de forma fechada sem expor destino parcial.
- Adicionados testes para indisponibilidade do primitivo e preservação de destino existente. Compatibilidade Android/Termux e CI ainda pendentes.

## 2026-12-06 — Serialização do workflow Android

- AUD-NEW-06: workflow Android agora serializa builds/publicações por ref, evitando concorrência entre upload e limpeza de artefatos da mesma branch. Verificação operacional pendente.

## 2026-12-06 — Correções de compilação Kotlin

- AUD-NEW-05: removida extensão JSON duplicada em `Models.kt` e incluído import ausente de `labelledObservation` em `IndividualInspector.kt`. CI posterior ainda pendente.

## 2026-12-06 — Promoção de evidência coletiva

- Corrigido o conflito de evidência duplicada: uma observação inicialmente não elegível pode ser promovida a confirmação independente quando reapresentada como elegível.
- A promoção é monotônica e não dispensa a exigência de duas fontes distintas.
- Adicionado teste de regressão para promoção, confirmação independente e recompensa. Suíte/CI após a alteração ainda pendentes.

## 2026-12-06 — Auditoria da publicação sem sobrescrita

- AUD-NEW-03: identificado que o fallback de `link_or_copy_no_overwrite` remove arquivos parciais em exceções tratadas, mas não em encerramento abrupto do processo. Documentação operacional corrigida para não prometer atomicidade/resistência a interrupção que o fallback não oferece.
- Sem alteração do mecanismo de publicação nesta etapa; estratégia segura no Android ainda será investigada.

## 2026-12-06 — Auditoria do workflow Android

- AUD-NEW-01: limpeza de APK agora filtra também pela branch de origem, evitando excluir artefatos homônimos de outras branches. Validação de execução em CI pendente.
- AUD-NEW-02: corrigida a classificação documental de JUnit/Kotlin; o workflow executa `:app:testDebugUnitTest` como etapa informativa com `continue-on-error: true`, e publica relatórios quando existirem.
- A mudança do filtro ainda aguarda CI; não declarar validação operacional concluída.

# Changelog

## 2026-12-06 — Atualização do status canônico e operações

- `docs/STATUS.md` e `docs/OPERATIONS.md` agora apontam para o commit atual `8cd0273`.
- A evidência CI do commit `ad11534` foi mantida, mas explicitamente marcada como histórica.
- Corrigida a divergência documental do Chaquopy: o catálogo atual usa `17.2.0`.
- Módulo documental; sem execução de pytest/build.

## 2026-12-06 — Correção documental do planejamento contextual

- `docs/AUDITS.md` deixou de afirmar que `contextual_planning_enabled` inicia desativado no executor A→B.
- O estado atual é `contextual_planning=True`, fixado pelo `main` e registrado nos metadados; `penalty_regime="legacy"` continua sendo uma configuração independente.
- Módulo exclusivamente documental; sem execução de pytest.

## 2026-12-06 — Reconciliação documental de opções CLI removidas

- `docs/ENGINE.md` deixou de documentar `--individual-map-sensor` como opção existente/desativada.
- `docs/AUDITS.md` passou a marcar o diagnóstico de flags antigas como histórico e removeu a recomendação legacy já concluída.
- Módulo exclusivamente documental; sem execução de pytest.

## 2026-12-06 — Remoção completa do modo legacy de memória A→B

- `_make_life` passou a exigir `PopulationMemoryManager` e usa exclusivamente os recursos de memória 2+X; foram removidos os condicionais, memórias e metadados do modo legacy.
- `test_example_run_a_to_b_make_life.py` foi migrado para `Env.plus_x`; testes que verificavam a ausência de recursos 2+X foram removidos por não representarem mais um contrato suportado.
- `compileall` e `git diff --check` passaram. `pytest` não foi executado porque não está instalado no ambiente atual.

## 2026-12-06 — Remoção dos ramos legacy inalcançáveis do CLI A→B

- O `main` de `run_a_to_b_population.py` passou a inicializar e relatar explicitamente somente a arquitetura 2+X; foram removidos os ramos CLI de ID legacy, validação de cinco indivíduos, bancos alternativos e resumo legacy.
- O módulo anterior havia removido apenas os ramos CLI; esta etapa conclui a migração coordenada da fábrica e dos testes.
- `compileall` e `git diff --check` passaram. `pytest` não foi executado porque não está instalado no ambiente atual.

## 2026-12-06 — Auditoria do build Android bloqueada por infraestrutura

- Tentado em `android/` o comando do workflow: `gradle --no-daemon --warning-mode all --stacktrace :app:assembleDebug`.
- Resultado: código 127 (`gradle: command not found`). O sandbox também não possui `javac`, Android SDK, `ANDROID_HOME`/`ANDROID_SDK_ROOT`, `android/local.properties` ou wrapper Gradle.
- Nenhum APK foi gerado e nenhum defeito de produção foi inferido. A validação permanece pendente no runner configurado pelo workflow `.github/workflows/android-apk.yml`.
- Próximo módulo: migrar/remover coordenadamente a compatibilidade legacy restante ou corrigir o próximo erro confirmado; cobertura/build ficam para depois das correções.

## 2026-12-05 — Investigação isolada de `phase_payload`

- Inspecionada `src/neural_link_game/persistence/phase_codec.py:30–37`: `phase_payload(content: str) -> dict[str, Any]` valida o envelope de fase com `decode_document` e devolve o payload bruto, sem criar `PhaseDocument`.
- Nenhum consumidor foi encontrado em `src`, `tests`, `scripts`, exports, entry points, callbacks, registros, serialização, CLI, Android ou documentação pública. Os consumidores de `phase_codec` usam `encode_phase`/`decode_phase`.
- Classificação: **função interna sem consumidor identificado**, não uso indireto comprovado e não código obsoleto comprovado. A responsabilidade é conceitualmente válida, mas não há necessidade demonstrada na arquitetura atual nem evidência de API pública intencional.
- Decisão registrada: manter a função intacta, como **pendência de decisão arquitetural**, não como defeito. A vistoria dos erros de `docs/AUDITS.md` seguirá separadamente.
- Nenhuma alteração de produção, teste artificial, suíte geral, build, benchmark ou auditoria final. O `git diff --check` confirmou apenas a consistência básica do diff; ainda não houve validação de execução das alterações documentais. O fluxo seguinte é classificar erros, decidir e corrigir grupos, criar/ajustar testes específicos, executar pytest real, integração, cobertura dinâmica, build Android e só então auditoria final.

## 2026-12-06 — Consolidação da vistoria de erros

- Consolidada em `docs/AUDITS.md` a classificação dos achados: correções já aplicadas nos itens de origem ausente/CLI, `CP-102`, `CP-103`, `CP-104`, `IMP-01`, `IMP-02` e herança/consolidação; funcionalidades ainda em validação; lacunas arquiteturais; e hipóteses não confirmadas.
- Os 16 erros persistentes dos workflows foram mantidos como **falhas reais ainda não classificadas individualmente**. Não serão atribuídos a uma alteração nem corrigidos por inferência: primeiro devem ser reproduzidos com `pytest` real e comparados ao commit-base.
- `phase_payload` permanece fora desta vistoria, intacta e registrada como pendência arquitetural, não defeito. Nenhum código de produção foi alterado nesta etapa.

## 2026-12-06 — Suíte completa com pytest real

- Executado `PYTHONPATH=src python -m pytest -ra` com o pytest real: **2062 passed, 0 failed**, código 0, em 65,63 s.
- As 16 falhas históricas dos workflows anteriores não foram reproduzidas no checkout atual; ficam como histórico a reconciliar, não como defeitos atuais confirmados.
- Próximos passos: integração, cobertura dinâmica e build Android; a auditoria final só deve ocorrer depois dessas etapas.

## 2026-12-06 — Integração explícita

- Executados os testes selecionados de consolidação, sensores de memória, progressão multi-geração, população cooperativa e memória 2+X: **42 passed, 0 failed** em 5,12 s.
- A integração Python selecionada passou; cobertura dinâmica e build Android continuam pendentes.

## 2026-12-06 — Cobertura dinâmica

- `coverage.py 7.18.0` instrumentou a suíte completa: **2062 testes e 33 subtests aprovados** em 168,47 s.
- Resultado: **91% de linhas** (32.639 statements) e aproximadamente **81,84% de branches** (6.778 branches).
- As menores coberturas de produção ficaram em `curriculum/orchestrator.py`/`dataset.py`, `evolution/topology.py`, `persistence/atomic_publish.py`, `domain/phase_validation.py`, `persistence/json_document.py` e `cooperation/codec.py`. São lacunas de exercício, não defeitos confirmados.
- Próximo passo: build Android; a auditoria final continua bloqueada até concluir essa etapa.

## 2026-12-06 — Build Android no sandbox

- A primeira tentativa de `:app:assembleDebug` falhou porque o Java disponível não fornecia `JAVA_COMPILER`/`javac`.
- Após instalar JDK 17 e validar Gradle 8.14.8 pelo SHA-256 do workflow, a segunda tentativa falhou por `SDK location not found`: o sandbox não tinha `ANDROID_HOME` válido nem `android/local.properties` configurado.
- Nenhum APK foi gerado. O build Android permanece não validado por limitação de infraestrutura, não por defeito de produção confirmado; a auditoria final continua bloqueada.

## 2026-12-05 — Auditoria da varredura de funções não triviais

- Revisão estática completa sobre o commit `4805163`, sem alterar produção, remover funções, criar testes artificiais, executar o teste geral, build ou auditoria final.
- Inventário AST de `src/`: 1.249 definições, das quais **1.222 não triviais**; 214 decoradas foram tratadas pela linha real do `def` (`property`, `staticmethod`, `classmethod`, setters e `contextmanager`), sem o erro histórico de comparar `co_firstlineno` com a linha do decorator.
- 1.214 funções têm referência estática nominal em `src`, `tests` ou `scripts`; 8 não têm referência nominal. A revisão manual reclassificou 7 como hooks, operadores, iterador lazy ou APIs públicas potenciais. Só `persistence/phase_codec.py:30 phase_payload` ficou sem consumidor interno identificado; não foi removido e continua pendente de decisão sobre API externa.
- Nenhuma função foi comprovadamente inalcançável. O ramo `memory_architecture="legacy"` do `main` A→B é inalcançável pela CLI porque `main` fixa `2+x`, mas a compatibilidade legacy de `_make_life` continua diretamente chamável e coberta por helpers/testes; isso foi registrado como código legado, não como função morta.
- A comparação com 157, 104, 33 e 22/23 está em `docs/AUDITS.md`; as contagens antigas mediam estados diferentes e/ou “não executada naquela suíte”, e misturavam decorators, protocolos e listas incrementais. Esta etapa não declara cobertura de execução nem autoriza remoções.

## 2026-12-06 — F25-AQ: captura central de erros esperados na CLI e exceções de origem ausente (CHECKPOINT_071)

- **Decisões aplicadas (ver `docs/DECISIONS.md`):** itens 6–8 (erros esperados = `Erro: ...` em `stderr` e código 2; inesperados mantêm traceback; sem `except Exception`) e item 12 (origem ausente = `FileNotFoundError`; exceções de domínio permanecem quando justificadas).
- **Código:** `__main__.py` (`main` → `_dispatch`, `_expected_errors`, `_describe_error`); `core/errors.py` (`BackupError`, `ProjectUpdateError`, `BinaryIntegrityError`); `persistence/backup.py` e `persistence/binary_integrity.py` (erros de domínio tipados; `inspect` levanta `FileNotFoundError` para backup ausente); `distribution/update.py` (`apply_migrations`: projeto e arquivos de origem ausentes = `FileNotFoundError`, demais recusas = `ProjectUpdateError`); `distribution/portable.py` (`import_bundle`: pacote ausente = `FileNotFoundError`). Nenhum outro comando ou comportamento da CLI foi alterado.
- **Testes (64 casos novos, escritos e NÃO executados — regra do PROMPT MESTRE):** `tests/test_cli_expected_errors.py` (48 funções, 64 casos com a parametrização). Testes antigos de `tests/test_cli_main.py` e dos testes do CHECKPOINT_070 que esperavam exceção de `cli.main` foram adaptados para código 2 e mensagem. Contagem esperada da suíte: 2061 (1997 + 64), não confirmada. Verificação feita só por leitura e `ast.parse`.
- **Pendências de decisão da varredura de origem ausente:** nenhuma.

## 2026-12-06 — F25-AP: decisões da varredura de origem ausente (CHECKPOINT_070)

- **Decisões aplicadas (ver `docs/DECISIONS.md`):** (1) `backup create` e `gallery` com projeto inexistente passam a ser erro (mensagem em `stderr`, código 2, nenhum backup vazio, nenhuma pasta criada); (2) pastas só são criadas depois das validações em `ProjectBackup.create` e `restore_backup_to_new_project`; (3) `backup restore` mantém a criação implícita da raiz.
- **Código:** `__main__.py` (`_missing_project_message`, usada por `backup create` e `gallery`); `persistence/backup.py` (`create` recusa projeto ausente/não pasta antes de escrever e só cria a pasta-pai depois das validações); `distribution/update.py` (`restore_backup_to_new_project` chama `inspect` antes de criar a pasta-pai). Um projeto existente sem `phases` continua dando galeria vazia com código 0.
- **Testes (26 casos novos, escritos e NÃO executados — regra do PROMPT MESTRE):** `tests/test_missing_project_and_late_directories.py`. Contagem esperada da suíte: 1997 (1971 + 26), não confirmada. Nenhum teste existente deveria mudar de resultado.
- **Fora desta decisão (nada alterado):** captura central de exceções na CLI e uniformização do tipo de exceção de origem ausente.

## 2026-12-06 — F25-AO: varredura de origem ausente e destino existente/ausente (CHECKPOINT_069)

- **Escopo:** leitura estática de `src` e `scripts` antes do teste geral; resultado registrado em `docs/AUDITS.md` (tabela de 13 pontos, classificados como correto, já registrado, defeito ou a decidir).
- **Achados principais:** (1) `backup create` com pasta de projeto inexistente grava um backup vazio válido e informa sucesso; (5) `gallery` com projeto/`phases` ausente termina com código 0 sem nada impresso; (2, 3) `restore-backup` e `backup create` deixam pasta-pai vazia numa execução recusada; (4) `backup restore` cria a raiz do projeto implicitamente; a CLI não captura nenhuma exceção (tracebacks); o tipo de exceção de origem ausente difere entre `migrate_file`, backup e pacote. Os demais caminhos (migrate, bundle import/export, binary-manifest, update-check, verify-binaries, bundle verify) estão corretos.
- **Código de `src` e testes:** nada alterado; as correções aguardam sua decisão (lista em `docs/AUDITS.md`).
- **Validação:** nenhuma execução (varredura estática, regra do PROMPT MESTRE).
## 2026-12-06 — F25-AN: `persistence`: `migrations.main` e `PhaseGallery.find` (CHECKPOINT_068)

- **Escopo:** os dois pontos de `persistence` ainda sem teste direto: `migrations.main` (linha de comando de migração segura) e `phase_gallery.PhaseGallery.find`.
- **Novos testes (31 casos):** `tests/test_persistence_migrations_main.py` (19: migra e imprime o destino resolvido; origem intacta e sem temporário; JSON ordenado, indentado, UTF-8 e com nova linha final; cria diretórios ausentes; caminhos relativos; resumo de integridade em checkpoints; documentos v2 preservados; número errado de argumentos = código 2 com `usage:`; destino existente recusado e preservado; origem ausente sem criar destino; mesma origem e destino; JSON inválido como `DocumentMigrationError`; documentos não suportados/incompletos não são adivinhados; execução como script via `runpy`) e `tests/test_persistence_phase_gallery_find.py` (12: fase encontrada com todos os campos; escolha correta entre várias; `phase_id` vazio/em branco; fase ausente e pasta `phases` ausente; correspondência exata; duplicada; arquivos quebrados ignorados e não achados pelo nome; fase inválida devolvida com os erros de validação; nenhum arquivo modificado).
- **Observação para decisão sua (nada alterado):** erros de `migrations.main` (origem ausente, destino existente) saem como traceback (`FileNotFoundError`, `FileExistsError`), como já registrado para a CLI principal em F25-AC; os testes descrevem o comportamento atual.
- **Código de `src`:** nenhum alterado.
- **Validação:** **NÃO executada** (regra do PROMPT MESTRE). Revisão por leitura contra o código; contagem esperada da suíte 1940 + 31 = 1971, **não confirmada**. Reservado para a etapa final: executar os quatro arquivos novos dos CHECKPOINTs 066–068 e a suíte completa, e mutações em cópia.
## 2026-12-06 — F25-AM: `examples/run_a_to_b_population.py`, submódulo 5: relatórios periódicos e resumo final do `main` (CHECKPOINT_067)

- **Escopo:** `main`, linhas ~880–1003: relatório tabular a cada 100 rodadas (cabeçalho, tabela, linhas por vida ativa, arquivamento do chat, descarga da curiosidade), encerramento (vitória, `KeyboardInterrupt`, limite de rodadas), consolidação do vencedor, resumo JSON e linhas finais.
- **Novos testes (16):** `tests/test_example_run_a_to_b_main_reports.py`, reutilizando o fixture `env` e os auxiliares do arquivo do laço (importados de `test_example_run_a_to_b_main_loop.py`). Cobrem: nenhum relatório antes da rodada 100 e um por centena; cabeçalho `RODADA n | vidas criadas | encerradas | ativos`, títulos das colunas, separador e uma linha por vida; linha de vida inicial (geração, passos, pontos, curiosidade, posição, atividade, "População inicial | aleatório"); segundo relatório só com o que mudou desde o primeiro (descobertas, células novas, deslocamento); nascimento com pai (σ e topologia, inclusive "sem alteração") e sem pai ("Nova linhagem | motivo"); arquivamento do chat com o mapa da fase (`...:grid:10`) a cada relatório; linha de vitória e linhas finais; resumo JSON indentado com a configuração; bloco de memória (bancos, contagem de bancos individuais, arquivo comportamental, curiosidade, comunicação somada, fila de publicações com taxa e espera médias); mapa de bancos só com vidas ativas; descarga da curiosidade antes do resumo.
- **Código de `src`:** nenhum alterado.
- **Validação:** **NÃO executada** (regra do PROMPT MESTRE). Testes revisados por leitura contra o código; contagem esperada da suíte 1887 + 37 + 16 = 1940, **não confirmada**. Reservado para a etapa final: rodar os dois arquivos novos e a suíte completa (sementes 0, 1 e 7, pytest real), `compileall`, fronteiras, separação código/docs e mutações em cópia sobre o laço e o resumo. Dependência a conferir: o import entre arquivos de teste depende do modo de importação padrão do pytest (`prepend`).
## 2026-12-05 — F25-AL: `examples/run_a_to_b_population.py`, submódulo 4: laço de rodadas do `main` (CHECKPOINT_066)

- **Escopo:** `main`, linhas ~566–880: decisão e passo por vida, curiosidade, descobertas, fim de vida, seleção de Alfa e do arquivo comportamental, renascimento, vitória, interrupção e escopo de transação por rodada. Relatórios a cada 100 rodadas e resumo final seguem para o submódulo 5.
- **Novos testes (37):** `tests/test_example_run_a_to_b_main_loop.py`. As vidas são simulações controláveis (`_make_life`), com `random`, `NeuralNetwork`, `CuriosityArchive`, `BehaviorArchive`, `PopulationMemoryManager` e `_apply_pending_discovery_rewards` substituídos no módulo; memória coletiva, chat, depósito e log são reais. Cobrem: ordem observar/decidir/passo por vida e por rodada; limite de rodadas checado antes de iniciar a rodada; vidas iniciais em ordem de série com a semente; curiosidade (fatia da base semântica, observação inteira sem base, ignorada sem transição, descarga no fim); fim de vida (registro, resumo, distância até B, vida encerrada nunca mais passada, substituta no mesmo índice); vitória (código 0, vencedor, consolidação, sem registro de fim de vida, rodada contada); limite de 100 vidas recentes com log completo; descobertas (célula única e válida; outros eventos não contam); arquivo comportamental (registrada com curiosidade ou descobertas, não registrada sem elas ou sem cérebro neural); herança (melhor vida em execução, desempate por curiosidade, exigência de cérebro neural, nova linhagem sem candidato, nenhuma herança fora de `score_floor`, mortas e recém-nascidas nunca são Alfa, consolidação antes do renascimento, cadeia de linhagem); arquivo comportamental como pai (limiares 0,15 e 0,30, valor igual ao limiar não usa, amostra vazia volta ao Alfa, arquivo vazio não é consultado); estagnação (≥500 rodadas: nova linhagem aleatória, limiar do arquivo ampliado, mutação 0,30; descoberta recente zera a contagem); recompensas tardias aplicadas uma vez por rodada; escopo da rodada (um por rodada, exceção propaga, `KeyboardInterrupt` encerra com resumo e fecha o escopo sem erro).
- **Código de `src`:** nenhum alterado.
- **Validação:** **NÃO executada** neste ciclo, conforme a regra do PROMPT MESTRE (sem testes, compilações ou mutações durante a implementação). Os 37 testes foram revisados por leitura contra o código do `main`, mas **não rodados**; a contagem esperada da suíte é 1887 + 37 = 1924, **não confirmada**. Reservado para a fase final: rodar o arquivo novo e a suíte completa nas sementes 0, 1 e 7 com o pytest real, `compileall`, fronteiras e separação código/docs, e mutações em cópia sobre o laço.
## 2026-12-05 — F25-AK: log de execução recusada (correção) e registro do ramo `legacy` (CHECKPOINT_065)

- **Decisões do usuário (ver `docs/DECISIONS.md`):** (1) o ramo `legacy` do executor A→B é tratado como código ignorado: validar consumidores, não criar testes que perpetuem o comportamento, registrar para remoção em etapa própria e **não remover agora**; (2) execução recusada por memória não vazia não deve deixar `individual-logs.jsonl`.
- **Ramo `legacy` — validação:** nenhum consumidor legítimo (busca em `src`, `tests`, `scripts`, `android`, `.github`, `docs`). `main` fixa `memory_architecture = "2+x"` e não há opção de CLI para outra; todas as chamadas de `_make_life` do executor passam `population_memory`; só os testes do CHECKPOINT_063 usam o caminho sem memória de população. Inventário de `src`, dos testes acoplados e da deriva documental registrado em `docs/DECISIONS.md` para a etapa de remoção. Nenhum código legacy removido; nenhum teste novo do ramo.
- **Correção (`src/neural_link_game/examples/run_a_to_b_population.py`, `main`):** a checagem de diretório de memória não vazio passou a vir **antes** de `log_path.parent.mkdir` e `log_path.touch`, junto às demais recusas. Uma execução recusada não cria mais nenhuma pasta ou arquivo. Comportamento das execuções aceitas inalterado.
- **Teste:** `test_refused_memory_directory_leaves_nothing_on_disk` (memória e saída em pastas distintas; nada é criado na pasta de saída) em `tests/test_example_run_a_to_b_main_setup.py` (agora 23 testes). Provado em cópia: com a ordem antiga o teste falha; com a nova passa.
- **Validação:** suíte completa **1887 passed, 0 failed** (1886 + 1) nas sementes 0, 1 e 7; `compileall`, fronteiras e separação código/docs aprovados. Executor: shim de pytest (ver F25-AH).
## 2026-12-05 — F25-AJ: `examples/run_a_to_b_population.py`, submódulo 3: início do `main` (CHECKPOINT_064)

- **Escopo:** `main`, linhas 372–565: argumentos da CLI, padrões, validações, proteções contra sobrescrita, preparação de memória/depósito/ciclo de vida do chat, criação das vidas iniciais e cabeçalho impresso. O laço de rodadas e o resumo final ficam para os próximos submódulos.
- **Novos testes (22):** `tests/test_example_run_a_to_b_main_setup.py`, todos com `--max-population-steps 1` (uma rodada). Padrões (semente 7, 10 indivíduos, regime `legacy`, id `a-to-b-2plusx`, diretórios `artifacts/<id em minúsculas>/{result.json,memory}`, limite de 5000 rodadas verificado pelo cabeçalho); resumo (semente, tamanhos, mundo, `stop_reason`, código de saída 1 sem vitória, caminhos); caminhos explícitos e log ao lado do resultado; diretório de memória vazio já existente aceito; erros de uso (código 2) para população ≤ 0 e rodadas ≤ 0 sem efeitos em disco, regime inválido, inteiros inválidos, argumento desconhecido; resultado, log e memória não vazia existentes nunca são sobrescritos/reutilizados; segunda execução no mesmo lugar é recusada; cabeçalho nos regimes `legacy` e `contextual`; `configure_message_lifecycle` com TTL padrão e arquivador do depósito (repasse de argumentos); `_make_life` chamado com a configuração 2+X completa (serial 0..n−1, semente, regime, id, sinalizadores, config 400 passos/60 Hz, instâncias de memória compartilhadas); depósito dentro de `collective.sqlite3` (sem arquivo extra); contagem de bancos individuais; falha na criação de vidas não deixa resultado.
- Nenhum código de `src` alterado; nenhum defeito encontrado.
- **Mutação (cópia fora do projeto):** 55 mutações (padrões, validações, caminhos, proteções, memória, depósito, TTL, arquivador, serial, argumentos de `_make_life`, cabeçalhos, sinalizadores). A primeira rodada deixou 2 sobreviventes; o do depósito foi eliminado com um teste de reforço. **54 de 55 detectadas.** **Sobrevivente (equivalente):** remover `args.memory_dir.mkdir(...)`; `PopulationMemoryManager` já cria o diretório raiz.
- **Observações para decisão sua (nada alterado):** (1) o ramo `legacy` do `main` (`memory_architecture` é fixado em `"2+x"` logo após a leitura dos argumentos) e a regra "legacy exige 5 indivíduos" são inalcançáveis hoje; entram na lista de candidatos da validação de código ignorado. (2) Se a memória não vazia for recusada, o arquivo de log já foi criado (`touch` antes da checagem da memória), deixando um `individual-logs.jsonl` vazio; não coberto por teste para não fixar esse comportamento.
- **Validação:** arquivo novo → 22 passed, estável em `PYTHONHASHSEED` 0, 1 e 7. Suíte completa: **1886 passed, 0 failed** (1864 + 22) nas sementes 0, 1 e 7. `compileall`, fronteiras e separação código/docs aprovados. Executor: shim de pytest fora do projeto (ver F25-AH).
## 2026-12-05 — F25-AI: `examples/run_a_to_b_population.py`, submódulo 2: `_make_life` (CHECKPOINT_063)

- **Escopo:** `_make_life` (linhas 156–371), a montagem de uma vida, nos modos legado e 2+X. Já havia testes de integração (`test_integration_consolidation.py`, `test_memory_sensor_integration.py`) para o fluxo 2+X; faltavam os contratos diretos.
- **Novos testes (33):** `tests/test_example_run_a_to_b_make_life.py`. Identificadores com serial de 6 dígitos; vida legada sem recursos 2+X (sem decisão de chat, publicação, overlay, memória individual, linha de base); memórias fornecidas usadas como estão; ganchos de classificação/validação ligados à memória coletiva; política de vida (400 passos, −30); sinalizadores `individual_map_sensor`, `contextual_planning`, `penalty_regime` e `experiment_id` repassados; metadados de nascimento (padrão e informados). Sensores: destino fora das observações, raios ignoram `goal`, sensores de proximidade perdem o alvo `goal` (e são descartados quando só havia ele), sensores de memória ao final e na ordem, tamanho-base semântico. Cérebro: formato (16, 12) e tamanhos de entrada/saída, determinismo por semente e serial, cérebro herdado mutado sem alterar o pai, piso 0,01 do ruído, limiar de 10 % da mutação de topologia (acima e abaixo), expansão de cérebro pequeno, repasse de configuração/sementes (`ensure_at_least_one`, 0,08, sementes, rede de entrada da topologia). Mapa próprio: célula de nascimento conhecida sem recompensa. 2+X: recursos ligados, chat enriquecido desligável, memórias trocadas pelo banco individual, cursor de mensagens no último id (e imóvel no legado), linha de base e remetentes excluídos com depósito, depósito ignorado sem memória de população, arquivamento do chat em andamento no nascimento, herança de registros do pai (e vazio sem pai).
- Nenhum código de `src` alterado; nenhum defeito encontrado.
- **Mutação (cópia fora do projeto):** 63 mutações. A primeira rodada deixou 8 sobreviventes (sensor só-`goal` esvaziado em vez de descartado, semente da expansão, `ensure_at_least_one`, semente da mutação, limiar de topologia, entrada da topologia, arquivamento no nascimento, registros herdados na memória semântica); todos eliminados com 5 testes de reforço. **63 de 63 detectadas** ao final.
- **Validação:** arquivo novo → 33 passed, estável em `PYTHONHASHSEED` 0, 1 e 7. Suíte completa: **1864 passed, 0 failed** (1831 + 33) nas sementes 0, 1 e 7. `compileall`, fronteiras e separação código/docs aprovados. Executor: shim de pytest fora do projeto (ver ressalva em F25-AH); reconfirmar com o pytest real quando houver acesso.
## 2026-12-05 — F25-AH: `examples/run_a_to_b_population.py`, submódulo 1: auxiliares (CHECKPOINT_062)

- **Escopo:** primeiro submódulo do `main` de `run_a_to_b_population` (script de 1003 linhas, tratado por submódulos). Este cobre os auxiliares das linhas 48–155: `_expand_brain_inputs`, `_aggregate_publication_reports`, `_lineage_sender_ids` (bordas) e `_apply_pending_discovery_rewards`. `_life_configuration_metadata`, `_archive_collective_chat` e `_make_life` já tinham teste (`test_contextual_planning_configuration.py`, `test_integration_consolidation.py`) e ficam para o próximo submódulo/`main`.
- **Novos testes (31):** `tests/test_example_run_a_to_b_helpers.py`. `_expand_brain_inputs`: entradas novas com peso zero e parâmetros preservados, cérebro original intocado, saídas novas determinísticas pela semente, equivalência com `expand_brain`, semente padrão 0, mesma dimensão mantém a decisão, dimensões menores são `ValueError`. `_aggregate_publication_reports`: população vazia, soma dos contadores, `max_queue_length` por máximo, taxa e espera médias sobre `published + withheld`, zeros sem decisões, `pending` pela fila, estatísticas das vidas não alteradas, resultado serializável. `_lineage_sender_ids`: ordem pai→ancestrais, ciclos (inclusive autorreferência), pai desconhecido, retorno em tupla. `_apply_pending_discovery_rewards`: sem pendências não cria log; vida ativa recebe o ponto, evento `late_validation`, linha de log e marca como aplicada; vida encerrada atualiza `score` e `late_rewards` (sem `score` parte de 0, sem crédito duplicado, entradas não-dict ignoradas); vida ativa que já tem o evento não é creditada de novo; episódio desconhecido é registrado no log e marcado sem alterar nenhum placar; várias recompensas em ordem de criação com log em modo append; segunda chamada não aplica nada; vida ativa tem precedência sobre resumo de mesmo `episode_id`; log em UTF-8 sem escape.
- Nenhum código de `src` alterado; nenhum defeito encontrado.
- **Mutação (cópia fora do projeto):** 40 mutações (semente, saída e semente padrão da expansão; soma × máximo, denominadores, guardas e campos da agregação; guarda de ciclo, pai e ordem do lineage; crédito, delta, tick, dedupe, `isinstance`, marcação, retorno, chaves de busca, modo do log, `ensure_ascii`, quebra de linha e campos do log das recompensas). 39 detectadas. **Sobrevivente (equivalente):** trocar `if applied:` por `if True:`; `ScoreTracker.apply_late_discovery_reward` só devolve `True` ou levanta, então o ramo falso é inalcançável hoje. O `if applied` fica como guarda defensiva.
- **Validação:** arquivo novo → 31 passed, estável em `PYTHONHASHSEED` 0, 1 e 7. Suíte completa: **1831 passed, 0 failed** (1800 + 31) nas sementes 0, 1 e 7. `compileall`, fronteiras e separação código/docs aprovados.
- **Ressalva sobre o executor:** o ambiente desta sessão não tinha pytest nem rede; foi usado um shim de pytest fora do projeto (inclui `unittest.TestCase`, `tmp_path`, `monkeypatch`, `capsys`, `caplog`, `parametrize`, `approx`, `raises`). Antes de qualquer mudança o shim reproduziu exatamente os **1800 passed** do CHECKPOINT_061 (pytest real) nas 3 sementes. Reconfirmar com o pytest real quando houver acesso.
- **Teste geral (item 3 do plano), passo (a) parcial:** suíte, `compileall`, fronteiras e separação já reexecutados nesta base (ver acima). Perfil de cobertura, código ignorado e classificação dos achados seguem pendentes e continuam depois de `run_a_to_b_population` e `persistence`.
## 2026-12-05 — Plano: teste geral e validação de código ignorado (só documentação)

- A pedido do usuário, entra no plano, **depois** de `run_a_to_b_population` e `persistence` e **antes** do F1.B: (1) teste geral (suíte completa com pytest real, 3 sementes, `compileall`, fronteiras, separação código/docs); (2) perfil de cobertura de linhas e ramos para achar funções, ramos e módulos nunca executados; (3) detecção de código ignorado (parâmetros e opções nunca usados, campos lidos e não consumidos, símbolos sem referência, eventos/ações nunca disparados, `except` que engole erro). Achados classificados como defeito, código morto legítimo ou falso positivo; nada é removido sem decisão do usuário. Detalhes em `RESUME_SESSION.md`. Nenhum código nem teste alterado.

## 2026-12-05 — F25-AG: `examples/render_spatial_map.py` (`main`) (CHECKPOINT_061)

- **Novos testes (13):** `tests/test_example_render_spatial_map_main.py`. Relatório de 6 linhas e HTML gravado (pastas criadas); `--width`/`--height` e dados embutidos no HTML (`const DATA`); padrões (400 × 400, `artifacts/spatial-map.html`); `--episodes-database` adiciona as vidas; seleção de mapa (vários mapas exigem `--map-id`, mapa inexistente); dimensões não positivas (3 casos) e bancos ausentes (principal e episódico) são erros de uso (código 2) sem criar o HTML; `--database` obrigatório; os bancos não são modificados (hash idêntico, sem arquivos de journal/WAL); bancos sem as tabelas esperadas terminam com mensagem; execução como módulo.
- Nenhum código de `src` alterado; nenhum defeito encontrado. `load_map`, `load_life_history` e `render_html` já tinham testes (`test_spatial_map_observatory.py`).
- **Mutação (cópia fora do projeto):** 21 mutações (obrigatoriedade e padrões dos argumentos, limites de largura/altura, verificações de arquivo, `lives`, troca largura/altura, mkdir, gravação, código de saída, contagens e textos do relatório, `resolve`). Todas detectadas.
- **Validação:** suíte completa com pytest real: **1800 passed, 0 failed** (1787 + 13) nas sementes 0, 1 e 7.
- **Restam:** `main` de `run_a_to_b_population`; `persistence` (`migrations.main`, `phase_gallery.find`); novo perfil; F1.B. Projeto NÃO declarado 100%.

## 2026-12-05 — F25-AF: `examples/run_single_goal.py` (`main`) (CHECKPOINT_060)

- **Novos testes (12):** `tests/test_example_run_single_goal_main.py`. Relatório de 13 linhas com textos fixos; posições inicial/final e distância restante coerentes com o registro (fórmula até B = (300, 200)); metadados do registro (semente, limite, `individual_id`, `brain_id`, delta de 1/60); topologia da rede (camadas de 16, 12 e 2); pontuação, passos e motivo impressos vêm do resultado do episódio (resultado simulado); reprodutibilidade por semente (ignorando só `episode_id`) e trajetória que depende da semente; padrões (semente 7, 10 000 passos, `artifacts/single-goal-a-to-b.json`); argumentos inválidos (código 2); `--max-steps 0` levanta `ValueError` sem criar arquivo nem pasta; execução como módulo.
- Nenhum código de `src` alterado; nenhum defeito encontrado.
- **Mutação (cópia fora do projeto):** 22 mutações; 20 detectadas de início, 2 sobreviventes (camadas ocultas e pontuação impressa; a pontuação é sempre 0 em ensaios curtos) ganharam testes e passaram a ser detectadas, inclusive a troca de ordem das camadas (12, 16). Nenhuma sobrevivente.
- **Validação:** suíte completa com pytest real: **1787 passed, 0 failed** (1775 + 12) nas sementes 0, 1 e 7.
- **Restam:** `main` de `render_spatial_map`, `run_a_to_b_population`; `persistence` (`migrations.main`, `phase_gallery.find`); novo perfil; F1.B. Projeto NÃO declarado 100%.

## 2026-12-05 — F25-AE: `examples/run_reference.py` (`main`) (CHECKPOINT_059)

- **Novos testes (13):** `tests/test_example_run_reference_main.py`. Relatório de 5 linhas; mapa `simple` (padrão) e `alternative`; `--max-steps` limita o episódio; semente gravada na configuração e controlando o controlador aleatório (trajetória e ações diferem entre sementes, iguais para a mesma semente); padrões (semente 0, 10 000 passos); `--output` cria pastas e grava JSON, sem `--output` nada é gravado; argumentos inválidos (código 2); `--max-steps 0` levanta `ValueError`; execução como módulo.
- **Observação (não é defeito):** dois registros da mesma semente diferem **apenas** em `metadata.episode_id`, identificador único por execução (confirmado por comparação campo a campo). O teste ignora só esse campo e verifica à parte que ele é único por execução.
- Nenhum código de `src` alterado.
- **Mutação (cópia fora do projeto):** 16 mutações; 13 detectadas de início e 3 sobreviventes (semente da configuração, semente do controlador, passos padrão) que ganharam testes e passaram a ser detectadas. Nenhuma sobrevivente.
- **Validação:** suíte completa com pytest real: **1775 passed, 0 failed** (1762 + 13) nas sementes 0, 1 e 7.
- **Restam:** `main` de `run_single_goal`, `render_spatial_map`, `run_a_to_b_population`; `persistence` (`migrations.main`, `phase_gallery.find`); novo perfil; F1.B. Projeto NÃO declarado 100%.

## 2026-12-05 — F25-AD: `examples/__main__.py` (`export_examples`, `main`) (CHECKPOINT_058)

- **Novos testes (11):** `tests/test_examples_main.py`. `export_examples` (5): grava 4 fases na ordem das fábricas, devolve tupla, aceita `str`; idempotente sem sobrescrever; grava só as ausentes e preserva a editada pelo usuário; fases lidas de volta pelo repositório. `main` (5): instala e imprime caminhos; segunda execução informa que nada é novo; padrão = diretório atual; opção desconhecida (código 2); `--help`. Execução como módulo (`python -m neural_link_game.examples`) em subprocesso (1).
- Nenhum código de `src` alterado; nenhum defeito encontrado.
- **Mutação (cópia fora do projeto):** 11 mutações (pular existentes, pular todas, fábrica removida, ordem, tipo de retorno, contagem, condição do aviso, código de saída, padrão de diretório, impressão dos caminhos, `--project-dir` ignorado). Todas detectadas.
- **Validação:** arquivo novo → 11 passed; suíte completa com pytest real: **1762 passed, 0 failed** (1751 + 11) nas sementes 0, 1 e 7.
- **Restam:** `main` de `render_spatial_map`, `run_a_to_b_population`, `run_reference`, `run_single_goal`; `persistence` (`migrations.main`, `phase_gallery.find`); novo perfil de funções nunca chamadas; F1.B. Projeto NÃO declarado 100%.

## 2026-12-05 — F25-AC: `__main__.py` (`_build_parser`, `main`) e portabilidade de 7 testes do F25-AB ao pytest real (CHECKPOINT_057)

- **Descoberta ao reexecutar a base:** com o **pytest real** (9.1.1, `PYTHONPATH=src`), 7 testes do F25-AB falhavam, embora passassem no shim usado antes (1684 declarados). Causas, ambas só dos testes (sem código de `src` envolvido):
  - 4 testes de `configure_logging`: o fixture reutilizava o nome fixo `nlg_test_logger`, e `configure_logging` altera nível e `propagate` do logger nomeado; esse estado vazava entre testes e o plugin de log do pytest passava a ver handlers extras. Correção: nome único por teste (`request.node.name`) e restauração completa na saída (handlers, nível, `propagate`, remoção do registro).
  - 3 testes de `world_corners`: `pytest.approx` não compara listas de tuplas aninhadas (devolvia "Max absolute difference: -inf" e reprovava). Correção: helper `_approx_xy`, que compara ponto a ponto. Um quarto teste (visual × colisor) usava a mesma construção e passava sem verificar nada; também passou a usar o helper.
  - Resultado: base reconfirmada com o pytest real em **1684 passed** nas sementes de hash 0, 1 e 7 antes de qualquer teste novo.
- **Novos testes (67):** `tests/test_cli_main.py`.
  - `_build_parser` (22): nome do programa; `--version`; os 11 subcomandos; `--project-dir` padrão = diretório atual (5 comandos; o padrão é lido quando o parser é montado); flags de `init` e `gallery`; obrigatórios e opções repetidas de `migrate`, `restore-backup`, `backup` (3 subcomandos), `validate-phase`, `binary-manifest`, `verify-binaries`, `bundle export/import/verify`; erro de uso (código 2) para comando e opção desconhecidos.
  - `main` geral (5): sem comando imprime o banner e a ajuda (código 0); lê `sys.argv` sem argumentos; `--version`; comando inválido; comando registrado mas sem tratamento cai em `parser.error("Comando não reconhecido: ...")` (testado com parser substituto).
  - `init`/`examples` (7): estrutura criada, relatório impresso, 4 fases de exemplo, idempotência com metadados preservados, diretório atual; `examples` instala e depois não sobrescreve nada.
  - `validate-phase` (6): fase válida; erro estrutural (`objective.target`) com código 2; aviso sozinho mantém código 0; `entity_id` da pendência (`reference.door_key`); documento de outro tipo levanta `PersistenceError`; arquivo ausente levanta `FileNotFoundError`.
  - `gallery` (3), `update-check` (3), `migrate` (3): ordem e formato; inválidas ocultas × `--include-invalid` (código 2, `erro:`); projeto limpo, candidatos sem modificar dados, bloqueio com código 2; migração grava versão 2 e preserva o original e o backup, segunda execução não elegível, caminhos não elegíveis e duplicados rejeitados sem criar nada.
  - `binary-manifest`/`verify-binaries` (3): ciclo completo com adulteração de mesmo tamanho (divergência de SHA-256, código 2), vários arquivos e manifesto personalizado, arquivo removido.
  - `backup`/`restore-backup` (5): ciclo criar → verificar → restaurar; restauração nunca sobrescreve (`FileExistsError`); arquivo ausente; `restore-backup` cria projeto novo e recusa destino existente.
  - `bundle` (13): ciclo exportar → verificar → importar; filtro de fase; arquivo externo (`NOME=CAMINHO`, 4 formatos malformados rejeitados com código 2 sem criar o pacote, divisão só no primeiro `=`); `--no-project-data`; filtro de experimentos (que exclui as fases); seleção inexistente; pacote adulterado → código 2; importação não sobrescreve.
  - Como módulo (2): `python -m neural_link_game --version` e propagação do código de saída 2.
- Nenhum código de `src` alterado.
- **Verificação de sensibilidade (mutação em cópia fora do projeto, rodando só o arquivo novo):** 49 mutações (nome, versão, flags e padrões de cada comando, mensagens e contadores, todos os códigos de saída, argumentos trocados de `restore-backup`/`backup`, `overwrite`, obrigatoriedade de argumentos, validação de `--external-file` em 3 variantes, `--no-project-data`, filtros de fase/experimento, destino do `import`, `entity_id`, `include_invalid`). 48 detectadas. Na primeira rodada sobreviveram `--no-project-data` e `--experiment` (sem teste) e, depois de reescrever um teste, `entity_id` (nenhum teste conferia um `entity_id` não nulo); os três ganharam testes. **Sobrevivente restante, equivalente:** trocar o `return 2` final de `main` — é código inalcançável, porque `parser.error` já encerra com `SystemExit(2)`.
- **Observações (NÃO alteradas; decisão de projeto do usuário):**
  1. `validate-phase` com documento de outro tipo ou ilegível termina com **traceback** (`PersistenceError`/`FileNotFoundError`), não com mensagem e código de saída; só fases decodificáveis chegam ao relatório JSON.
  2. `migrate` com arquivo não elegível ou duplicado termina com traceback (`ValueError`); `backup restore` e `bundle import` sobre dados existentes terminam com `FileExistsError`. A proteção contra sobrescrita funciona (testada), mas a CLI não converte esses erros em mensagem amigável nem em código de saída próprio.
  3. O `return 2` final de `main` é inalcançável (ver acima).
  Os testes fixam o comportamento atual (a exceção) para que uma futura conversão em mensagem + código de saída seja uma mudança consciente.
- **Validação:** arquivo novo → 67 passed, estável em `PYTHONHASHSEED` 0, 1 e 7. Suíte completa com o pytest real: **1751 passed, 0 failed** (1684 + 67), nas 3 sementes. `compileall` aprovado.
- **Restam, da lista do F25-X:** `examples` e `persistence` (`migrations.main`, `phase_gallery.find`). **Contagem corrigida:** há **5** funções `main` em `examples/` (`__main__`, `render_spatial_map`, `run_a_to_b_population`, `run_reference`, `run_single_goal`), não 4 como na lista anterior; não verifiquei se algum teste existente chama algum deles (só se há testes que importam os módulos). Depois, novo perfil de funções nunca chamadas e F1.B. Projeto NÃO declarado 100%.

## 2026-12-05 — F25-AB: `core` (`ProjectConfig`, `configure_logging`, `RandomStreamFactory`, `_current_virtual_bytes`) e `domain` (`on_detach`, `detach_all`, `world_corners`) (CHECKPOINT_056)

- **Novos testes (124):** `tests/test_core_config_logging_random_memory.py` (56) e `tests/test_domain_detach_and_corners.py` (68).
  - `ProjectConfig.__post_init__` (21): padrões válidos; 5 níveis de log aceitos; 6 inválidos rejeitados (`"info"`, `"TRACE"`, vazio, `"WARN"`, `"Info"`, `None`); 6 versões de esquema inválidas (0, 2, -1, 1.5, `"1"`, `None`); erro de versão antes do de nível; `ConfigurationError` também é `ValueError`; imutável e mantém a `SimulationConfig` recebida. (Interpretei "`Config.__post_init__`" da lista como `ProjectConfig`; `SimulationConfig.__post_init__` já era chamada pelos testes existentes.)
  - `configure_logging` (7): logger nomeado com nível e sem propagação; nome e nível padrão; um único `StreamHandler` com o formato esperado; segunda chamada não duplica handlers e atualiza o nível; handler já existente é respeitado; mensagens filtradas por nível e formatadas; loggers de nomes diferentes independentes.
  - `RandomStreamFactory` (`__init__`, `create_stream`) (18): semente não inteira (bool, float, texto, `None`) rejeitada com `TypeError`; sementes inteiras (inclusive negativa e `2**70`) mantidas; nomes vazios ou só com espaço rejeitados; fluxo igual ao derivado de BLAKE2b de `"semente:nome"` (16 bytes, big-endian); reprodutível entre fábricas e chamadas; muda com nome e com semente; nome usado sem `strip`; fluxos independentes; separador `:` evita colisão entre semente e nome.
  - `_current_virtual_bytes` (10): valor real positivo e múltiplo do tamanho da página (ignorado sem `/proc`); usa o 1º campo de `statm` vezes `SC_PAGE_SIZE`; lê `/proc/self/statm` em ASCII; `OSError`, `ValueError` e `IndexError` viram `None`; conteúdo malformado (vazio, espaços, texto, decimal) vira `None`.
  - `on_detach` (50): os 23 componentes de `domain/` que definem `on_detach` (inclusive os 8 da lista e os demais), zerando `entity_id` após `on_attach` e idempotentes com novo `on_attach` depois; `DirectionalMovement` zera a direção e `DifferentialDriveMovement` zera os dois comandos; configuração dos retângulos preservada; um teste confere que o conjunto coberto é exatamente o conjunto de classes de `domain/` com `on_detach` (falha se surgir componente novo sem teste).
  - `ComponentHost.detach_all` (6): ordem inversa de inserção, limpa o host, host vazio sem efeito, segunda chamada não repete, componentes saem da consulta e podem ser adicionados de novo, `entity_id` de componentes reais zerado, 10 componentes.
  - `world_corners` de `RectangleVisual` e `RectangleCollider` (12): ordem e quantidade dos 4 cantos; translação; rotação de 90°; escala; composição escala → rotação → posição; `local_offset` do colisor aplicado antes da transformação; visual independe da cor; visual e colisor sem deslocamento coincidem.
- Nenhum código de `src` alterado neste checkpoint (diferença para o CHECKPOINT_053: só a correção de `attach_shared_board`, do F25-AA); nenhum defeito novo encontrado. Os testes passaram na primeira execução, e por isso foram verificados por mutação (abaixo).
- **Verificação de sensibilidade (mutação em cópia fora do projeto, rodando só os 2 arquivos novos):** 37 mutações (versão e níveis de log em 4 variantes; propagação, handlers duplicados, nível, formato, nível e nome padrão do logger; separador, tamanho do digest, ordem dos bytes, `strip` e `bool` na semente; campo de `statm`, cada uma das 3 exceções, multiplicação pela página; ordem e limpeza em `detach_all`; ordem dos cantos, altura, offset e transformação; `on_detach` neutralizado em 7 componentes, direção e comandos). Todas detectadas. Uma primeira rodada com um filtro de arquivos amplo demais (incluía testes antigos) foi descartada e refeita só com os arquivos novos. Um `assert ... or True` sem efeito, que eu havia deixado num teste, foi removido antes disso.
- **Validação:** arquivos novos → 124 passed, estáveis em `PYTHONHASHSEED` 0, 1 e 7. Suíte completa (shim de pytest fora do projeto): **1684 passed, 0 failed** (1560 + 124), nas 3 sementes. Fronteiras, separação código/docs e `compileall` aprovados.
- **Restam, da lista do F25-X:** `__main__.py` (`_build_parser`, `main`); `examples` (4 `main`); `persistence` (`migrations.main`, `phase_gallery.find`). **Aviso sobre a contagem:** o número "22" do F25-AA não fecha com a lista (a lista somava 23 itens); sem o perfil de funções nunca chamadas, que fica fora do projeto, o número exato é incerto. Recontar com um novo perfil na próxima entrada.
- Não coberto: JUnit/Kotlin, build Android, aparelho, experimentos de aprendizagem. Projeto NÃO declarado 100%.

## 2026-12-05 — F25-AA: correção do estado parcial em `attach_shared_board` (CHECKPOINT_055)

- **Defeito corrigido (encontrado em F25-Z):** `ObjectiveSystem.attach_shared_board` gravava `shared_objective_board` antes de validar `member_id`. Com `member_id` vazio ou só com espaços levantava `ValueError`, mas o quadro já ficava anexado (estado parcial); numa segunda chamada inválida, o quadro anterior era perdido.
- **Correção (única, em `src/neural_link_game/engine/objectives.py`):** a validação de `member_id` passa a vir antes de qualquer gravação. Ordem preservada: quadro sem todos os objetivos continua sendo o primeiro erro (tem precedência sobre `member_id` vazio). Chamadas válidas se comportam como antes. Diferença em relação ao CHECKPOINT_053: só essas linhas de `attach_shared_board`.
- **Novos testes de regressão (7):** `tests/test_attach_shared_board_atomicity.py` — `member_id` vazio (3 valores) não anexa o quadro; `member_id` vazio mantém o quadro e o `member_id` anteriores; quadro incompleto mantém o quadro e o `member_id` anteriores; erro de objetivos tem precedência sobre o de `member_id`; chamada válida continua anexando quadro e `member_id`. Antes da correção, 4 dos 7 falhavam.
- **Verificação de sensibilidade:** reintroduzir a gravação do quadro antes da validação (em cópia) faz os mesmos 4 testes falharem.
- **Procedência:** ao aplicar esta correção, o diretório de trabalho já continha o ajuste em `objectives.py` e um arquivo de teste equivalente, não escritos por esta sessão. O conteúdo foi conferido por diff contra o CHECKPOINT_053 e pelos testes antes/depois acima; um segundo arquivo de teste duplicado, criado por esta sessão, foi descartado para não contar testes em dobro.
- **Validação:** arquivo novo → 7 passed, estável em `PYTHONHASHSEED` 0, 1 e 7. Suíte completa (shim de pytest fora do projeto): **1560 passed, 0 failed** (1553 + 7). Fronteiras, separação código/docs e `compileall` aprovados.
- Restam **22** funções não triviais nunca chamadas (lista em F25-Z). Não coberto: JUnit/Kotlin, build Android, aparelho, experimentos de aprendizagem. Projeto NÃO declarado 100%.

## 2026-12-05 — F25-Z: `run_headless`, `attach_shared_board`, `reset_entity`, `PopulationRunner.reset` e `SemanticMemory.stats` (CHECKPOINT_054)

- **Novos testes (39):** `tests/test_engine_headless_board_reset_and_semantic_stats.py`.
  - `run_headless` (7): devolve o mesmo mundo e avança um tick por passo; zero passos não chama `update`; passos negativos rejeitados antes de qualquer passo; `update` chamado uma vez por passo com o mundo e o delta fixo (o tick avança em `begin_step`, antes do `update`); sem `update` avança igual; delta inválido rejeitado pelo runner; exceção do `update` propaga e interrompe.
  - `attach_shared_board` (10): grava o quadro; aceita quadro com objetivos extras; rejeita quadro sem todos os objetivos da fase (e não anexa); grava `member_id`; sem `member_id` mantém o anterior; `member_id` vazio ou só com espaços rejeitado (3 valores) sem alterar o `member_id`; novo quadro substitui o anterior.
  - `reset_entity` (9): define a transformação e zera velocidade, aceleração, direção e comandos das rodas; sem componentes opcionais só reposiciona; cada componente zerado de forma independente (3 combinações); remove só os contatos de zona da entidade; comparação por id exato (não por substring); não altera o resumo de contatos do sistema.
  - `PopulationRunner.reset` (6): reinicia todos os episódios e limpa `episode_recorded`; reinicia o quadro compartilhado uma vez e antes dos episódios; limpa os claims do quadro real; quadros diferentes rejeitados antes de reiniciar qualquer coisa; membros sem quadro misturados com um quadro; falha de episódio propaga.
  - `SemanticMemory.stats` (7): memória vazia zerada; um contexto e uma evidência; mesmo contexto soma evidência sem criar contexto; contextos distintos contados separadamente; recompensa zero ignorada; valores são `int`; persiste após reabrir o banco; leitura não altera o banco.
- Nenhum código de `src` alterado.
- **Observação (NÃO corrigida; fica para passo isolado, com decisão de projeto):** `ObjectiveSystem.attach_shared_board` grava `shared_objective_board` antes de validar `member_id`. Com `member_id` vazio levanta `ValueError`, mas o quadro já ficou anexado (estado parcial). Reprodução: `ObjectiveSystem(grafo, "agent").attach_shared_board(SharedObjectiveBoard(["a"]), member_id=" ")` → `ValueError`, e depois `shared_objective_board` é o quadro. Os testes novos não fixam esse comportamento (só verificam que o `member_id` não muda).
- **Verificação de sensibilidade (mutação em cópia fora do projeto):** 23 mutações (limite de passos, contagem de passos, `update` descartado, retorno do mundo, direção do `issubset`, condição e validação do `member_id`, quadro não gravado, transformação, velocidade, aceleração, direção, comandos esquerdo e direito, filtro e limpeza total de contatos de zona, limite de quadros distintos, quadro não reiniciado, `episode_recorded`, episódio não reiniciado, tabelas e chaves invertidas em `stats`). Todas detectadas, nenhuma sobrevivente.
- **Validação:** arquivo novo → 39 passed, estável em `PYTHONHASHSEED` 0, 1 e 7. Suíte completa (shim de pytest fora do projeto, recriado nesta sessão): **1553 passed, 0 failed** (1514 + 39). Baseline do CHECKPOINT_053 reconfirmado antes (1514 passed). Fronteiras, separação código/docs e `compileall` aprovados.
- **Restam 22 das 27 funções não triviais nunca chamadas** (lista do F25-X menos as 5 desta entrada; sem novo perfil completo): `__main__.py` (`_build_parser`, `main`); `core` (`Config.__post_init__`, `_current_virtual_bytes`, `configure_logging`, `randomness.__init__`/`create_stream`); `domain` (`on_detach` de 8 componentes, `detach_all`, `world_corners`); `examples` (4 `main`); `persistence` (`migrations.main`, `phase_gallery.find`).
- Não coberto: JUnit/Kotlin, build Android, aparelho, experimentos de aprendizagem. Projeto NÃO declarado 100%.

## 2026-12-05 — F25-Y: correção da fábrica de populações cooperativas (CHECKPOINT_053)

- **Defeito corrigido (encontrado em F25-X):** `PopulationFactory.create` com `cooperative_message_payload_size > 0` ou `cooperative_role_vocabulary` falhava sempre em `EpisodeRunner.attach_brain` ("Cérebro espera N entradas, mas o contrato fornece 26"): o cérebro era criado com as entradas de mensagens e papéis, mas o episódio só conhecia as dos sensores e extras. Qualquer variante cooperativa de `ResearchMatrixRunner.run` e qualquer geração seguinte (reprodução, `reset`, troca de fase do currículo) herdavam o problema.
- **Decisão de projeto:** o episódio passa a declarar a interface cooperativa em dois atributos próprios, `cooperative_input_size` e `cooperative_output_size` (padrão 0). Ficam separados de `extra_input_size`/`extra_output_size` para não contar duas vezes nas fórmulas da fábrica e nos exemplos que já somam as extras.
- **Correção (3 arquivos de `src`):**
  - `engine/episode.py`: os dois atributos; `attach_brain` soma-os ao contrato esperado; `reset` os preserva no episódio novo.
  - `evolution/population.py`: a fábrica calcula as dimensões esperadas e as declara no episódio antes de anexar o cérebro (a validação de `brain_config` explícito continua igual).
  - `curriculum/orchestrator.py`: `_rebind_population_phase` copia as dimensões para o episódio novo antes de anexar o clone do cérebro.
- **Novos testes (21):** `tests/test_cooperative_population_factory_interface.py` (19) — 7 combinações de payload, mensagens e papéis (entradas e saídas do cérebro e do episódio), sem cooperação, atributos iniciais do episódio, extras sem as cooperativas, `brain_config` explícito compatível e incompatível, reanexar cérebro com e sem as dimensões, saída errada, metadados, `reset`, reprodução (`PopulationBreeder.breed`) e troca de fase; e 2 em `tests/test_research_matrix_runner_run.py` (fábrica real com coordenador sem simulação, camadas padrão e personalizadas).
- **Testes existentes ajustados (2):** em `tests/test_curriculum_serialization_and_generators.py`, os dublês de episódio de `_rebind_population_phase` ganharam os dois atributos novos.
- **Verificação:** contra o código do CHECKPOINT_051 os testes novos falham (18 falhas); 9 reversões parciais da correção em cópia (soma de entrada e de saída em `attach_brain`, `reset`, declaração na fábrica, cópia no orquestrador, ambos os sentidos, e inclusão indevida em `extra_input_size`) são todas detectadas. Execução real conferida fora da suíte: variante com payload e papéis, 2 gerações, camadas `(16, 12)` e `(6,)`, completa sem erro.
- **Validação:** suíte completa (shim de pytest fora do projeto): **1514 passed, 0 failed** (1493 + 21), estável em `PYTHONHASHSEED` 0 e 3. Fronteiras, separação código/docs e sintaxe aprovadas.
- **Restam 27 funções não triviais nunca chamadas** (lista do F25-X). Não coberto: JUnit/Kotlin, build Android, aparelho, experimentos de aprendizagem (nenhum experimento cooperativo de aprendizagem foi executado ainda). Projeto NÃO declarado 100%.

## 2026-12-05 — F25-X: `ResearchMatrixRunner.run` (CHECKPOINT_052); defeito encontrado na fábrica de populações cooperativas

- **Novos testes (56):** `tests/test_research_matrix_runner_run.py`. A maior parte usa dublês do próprio módulo (fábrica de populações, coordenador, barramento e avaliador de papéis) para conferir cada repasse sem custo de simulação; 2 execuções reais (população de 2, uma geração, uma seed) provam a integração e a reprodutibilidade.
  - Validação (6): `parallel=True` rejeitado antes de criar qualquer coisa e `parallel=False` aceito; contraste causal inválido rejeitado antes de qualquer execução; contrastes só para variantes randomizadas (e vazios sem elas); variante com memória sem nenhuma fábrica rejeitada.
  - Estrutura (6): metadados de protocolo e fase; ordem variante → seed; um coordenador e uma população por execução; argumentos da fábrica (seed, tamanho, `SimulationConfig(seed)`, interface cooperativa) e padrões sem cooperação.
  - Barramento (6): ausente sem payload; capacidade `max(256, tamanho × 64)` em 4 tamanhos; TTL 1; um barramento próprio por execução, repassado ao coordenador.
  - Coordenador e memória (8): configuração da variante repassada; memória desligada ignora fábricas e política; fábricas chamadas por `(variante, seed)`; só a de episódios, só a coletiva; distância de replay e política de retenção.
  - Gerações (10): número de gerações; semente `seed + geração` e `parallel=False`; encadeamento por `next_population`; conteúdo do registro (geração, médias, melhor, sucessos, tamanho, diversidade, execução copiada, papéis avaliados na população avaliada, assinaturas ordenadas e únicas, máscara e campos de memória).
  - Resultado final (7): métricas vindas da última população avaliada (não da próxima); assinaturas finais; `negative_result`; limitações; pontuação independente por execução.
  - Papéis (3): atribuição fixa repassada e gravada; sem vocabulário não grava; randomização por seed igual a `_randomize_role_assignments` e repassada à fábrica.
  - Máscara e camadas (8): máscara aplicada à população inicial e às seguintes; sem máscara nada é alterado; máscara com sensores errados rejeitada; camadas padrão preservam os cérebros; camadas personalizadas substituem o cérebro de cada membro inicial (seed + índice, ativações anteriores, `brain_id`, geração) e não tocam as populações seguintes.
  - Comparações e serialização (3) e caminho real (3): `_compare` recebe protocolo e todos os registros; comparações reais pareadas; resultado serializável; execução real completa, gravável em JSON e reprodutível (mesmos pontos por indivíduo em duas execuções).
- Nenhum código de `src` alterado.
- **Defeito encontrado (NÃO corrigido; é o próximo passo, isolado):** `PopulationFactory.create` com interface cooperativa (`cooperative_message_payload_size > 0` ou `cooperative_role_vocabulary` não vazio) sempre falha em `EpisodeRunner.attach_brain` com `ValueError("Cérebro espera N entradas, mas o contrato fornece 26.")`, porque o cérebro é criado com as entradas de mensagens e papéis, mas `EpisodeRunner.extra_input_size` não as inclui (o codec cooperativo só é anexado depois, por `PopulationRunner`). Reprodução mínima: `PopulationFactory().create(create_single_goal_400_phase(), population_size=2, seed=1, cooperative_message_payload_size=1)` → "espera 34 entradas, mas o contrato fornece 26"; com `cooperative_role_vocabulary=("a","b"), cooperative_role_ids=("a","b")` → "espera 28 entradas". Consequência: qualquer variante cooperativa de `ResearchMatrixRunner.run` (payload ou papéis) não executa de ponta a ponta; nenhum teste do repositório chama `PopulationFactory.create` com interface cooperativa (nenhum arquivo de `tests/` cita `cooperative_message_payload_size`). Os testes novos dessa entrada usam dublês para a fábrica e não dependem do defeito. A correção exige decisão de projeto (onde o tamanho extra deve ser declarado: no episódio, no `attach_brain` ou na fábrica) e deve ser feita sozinha, com teste de regressão.
- **Verificação de sensibilidade (mutação em cópia fora do projeto):** 60 mutações em `run` (parallel, contraste causal, capacidade/piso/TTL do barramento, barramento sempre criado, seeds de papéis, de população, de configuração e de geração, ids de papéis, camadas padrão e personalizadas, seed e ativações do cérebro, entradas e saídas do cérebro, `and`/`or` de memória e flags de memória, distância e política de retenção, população avaliada, contagens e médias, negativo, papel sem vocabulário, flag de randomização, máscara inicial e seguinte, assinaturas, denominador da taxa, limitações, comparações, ordem dos loops, geração registrada, cópia da execução, avaliador de papéis, argumentos do coordenador, seed da memória, fase, protocolo e contrastes). Todas detectadas; uma mutação inicial que era equivalente (sem efeito) foi descartada e substituída por variantes reais.
- **Validação:** arquivo novo → 56 passed, estável em `PYTHONHASHSEED` 0, 1 e 7 (≈ 10 s, quase todos nas duas execuções reais). Suíte completa (shim de pytest fora do projeto, recriado nesta sessão): **1493 passed, 0 failed** (1437 + 56). Fronteiras, separação código/docs e `compileall` aprovados.
- **Restam 27 das 28 funções não triviais nunca chamadas** (lista do F25-W menos `research.run`; sem novo perfil completo): `__main__.py` (`_build_parser`, `main`); `core` (`Config.__post_init__`, `_current_virtual_bytes`, `configure_logging`, `randomness.__init__`/`create_stream`); `domain` (`on_detach` de 8 componentes, `detach_all`, `world_corners`); `engine` (`run_headless`, `attach_shared_board`, `reset_entity`, `PopulationRunner.reset`); `examples` (4 `main`); `memory` (`semantic_memory.stats`); `persistence` (`migrations.main`, `phase_gallery.find`).
- Não coberto: JUnit/Kotlin, build Android, aparelho, experimentos de aprendizagem. Projeto NÃO declarado 100%.

## 2026-12-05 — F25-W: `EpisodeReplay.replay` e `ReplayResult` (CHECKPOINT_051)

- **Novos testes (43):** `tests/test_episode_replay.py`, sobre um episódio real de 6 passos (fim por limite de passos) gravado uma vez e reproduzido; os casos de erro adulteram cópias do registro JSON.
  - Caminho feliz (6): status, tick final, pontuação, `action_count`, fase, revisão, seed e `original_episode_id` iguais aos do original; trajetória idêntica; `to_dict` com as 9 chaves e serializável; `ReplayResult` imutável; ações fora de ordem de tick são ordenadas; o indivíduo usado é o da primeira ação.
  - Comparação de trajetória (6): `True` para a trajetória real (lista e tupla); tolerância de 1e-9 (diferença de 5e-10 passa); diferença de 1e-3 em `x` ou em `y` falha; tamanhos diferentes (a menos e a mais) falham; lista vazia compara (e difere), `None` ignora.
  - Documento e fase (9): JSON inválido, tipo errado e versão de esquema não suportada; fase, revisão e fingerprint divergentes; fingerprint ausente, `None` ou vazio dispensa a conferência de conteúdo.
  - Ações inválidas (11): sem ações (lista vazia ou chave ausente); tick ausente, duplicado ou sem começar em 1; indivíduos misturados; ações não 2D (1, 3 e 0 valores); valores em texto convertidos para `float`.
  - Término do episódio (2): episódio termina antes do último comando; ações terminam antes de um estado terminal.
  - Metadados (6): `episode_id` ausente vira `""`; `phase_id`, `phase_version` e `seed` ausentes levantam `KeyError`; padrões de passo de tempo (1/60) e de limite de passos (10.000).
  - Configuração do runner via espião (3): seed, passo de tempo, limite de passos e indivíduo vêm dos metadados; valores gravados sobrepõem os padrões; padrões quando ausentes. Necessário porque seed e passo de tempo não alteram a trajetória deste episódio curto.
- Nenhum código de `src` alterado (`lab/replay.py` idêntico ao CHECKPOINT_050); nenhum defeito novo encontrado.
- **Verificação de sensibilidade (mutação em cópia fora do projeto):** 20 mutações (tolerância em duas variantes e em um só eixo, tamanho não comparado, sem ordenação, sem conferir fase, revisão e fingerprint, fingerprint exigido sempre, sem checar vazio, ticks, indivíduos, dimensão da ação, término antecipado e estado terminal, padrões de passo de tempo e de limite, seed ignorada, passo de tempo ignorado, `episode_id` padrão, conversão para `float`). A primeira rodada deixou 2 sobreviventes (padrão do passo de tempo e seed ignorada); os 3 testes do espião os eliminaram. Todas detectadas.
- **Validação:** arquivo novo → 43 passed, estável em `PYTHONHASHSEED` 0 e 5. Suíte completa (shim de pytest fora do projeto): **1437 passed, 0 failed** (1394 + 43). Fronteiras, separação código/docs e `compileall` aprovados.
- **Restam 28 das 33 funções não triviais nunca chamadas** (lista do F25-S menos as 5 cobertas em F25-T, U e W; sem novo perfil completo; `fail_generation` e `run_generations` contam em F25-U): `__main__.py` (`_build_parser`, `main`); `core` (`Config.__post_init__`, `_current_virtual_bytes`, `configure_logging`, `randomness.__init__`/`create_stream`); `domain` (`on_detach` de 8 componentes, `detach_all`, `world_corners`); `engine` (`run_headless`, `attach_shared_board`, `reset_entity`, `PopulationRunner.reset`); `examples` (4 `main`); `lab` (`research.run`); `memory` (`semantic_memory.stats`); `persistence` (`migrations.main`, `phase_gallery.find`).
- Não coberto: JUnit/Kotlin, build Android, aparelho, experimentos de aprendizagem. Projeto NÃO declarado 100%.

## 2026-12-05 — F25-V: correção do diário de recuperação em `record_failure` (CHECKPOINT_050)

- **Defeito corrigido (encontrado em F25-U):** `RunRecoveryJournal.record_failure`, chamado num diário ainda sem `begin_generation`, gravava o estado sem `kind` e `schema_version`. `read()`, `interrupted_checkpoint()` e o `begin_generation` seguinte passavam a levantar `ValueError("Formato do diário de execução incompatível.")`, deixando o diário inutilizável. Ocorria com coordenador que tem `recovery_journal` mas não tem `checkpoint_repository`.
- **Correção (única, em `src/neural_link_game/persistence/run_recovery.py`):** `record_failure` passa a gravar `kind` e `schema_version` junto com o restante do estado. Em diários já iniciados os valores gravados são os mesmos que `read()` já validou, então o comportamento anterior é preservado.
- **Novos testes de regressão (6):** `tests/test_run_recovery_failure_on_fresh_journal.py` — diário novo legível após falha; sem ponto de retomada (`interrupted_checkpoint()` é `None`); `begin_generation` funciona depois da falha; falhas repetidas se acumulam; diário já iniciado mantém `kind`, `schema_version`, `started_at` e checkpoints; coordenador com diário e sem checkpoints mantém o diário utilizável e `restore_interrupted_run` responde "não contém uma geração interrompida". Antes da correção, 5 dos 6 falhavam.
- **Verificação de sensibilidade:** remover `kind` ou `schema_version` da correção faz 5 testes falharem em cada caso.
- **Validação:** suíte completa (shim de pytest fora do projeto): **1394 passed, 0 failed** (1388 + 6); `test_run_recovery.py` existente continua passando. Fronteiras, separação código/docs e `compileall` aprovados.
- Restam **29** funções não triviais nunca chamadas (lista em F25-U). Não coberto: JUnit/Kotlin, build Android, aparelho, experimentos de aprendizagem. Projeto NÃO declarado 100%.

## 2026-12-05 — F25-U: `run_generations` e `fail_generation` do coordenador; defeito encontrado no diário de recuperação (CHECKPOINT_049)

- **Novos testes (29):** `tests/test_coordinator_run_generations_and_failure.py`.
  - `fail_generation` (5): sem diário não faz nada; com diário já iniciado registra `generation_failed` (tipo, mensagem, geração da população), mantém `status` `interrupted` e o ponto de retomada; acrescenta eventos sem perder os anteriores.
  - Falha dentro de `run_generation`/`run_generations` (4): exceção do runner é registrada no diário e relançada; `all_finished=False` e `budget_exceeded=True` geram `TimeoutError` registrado; `run_generations` propaga a falha sem devolver resultado parcial.
  - `run_generations` (20): validação de `generation_count` (9 valores inválidos, sem executar nada); uma geração; encadeamento de populações e semente `seed + índice`; repasse de `parallel`; estagnação ignorada por padrão; parada no primeiro ciclo estagnado (incluído como último); parada logo no primeiro ciclo; sem parada quando nunca estagna ou só na última geração pedida.
  - Caminho real pequeno (3): 3 gerações reais avançam `generation` 1→3 com relatórios 0→2; determinismo para as mesmas sementes; estagnação com paciência alta não interrompe.
- Nenhum código de `src` alterado neste checkpoint.
- **Defeito encontrado (NÃO corrigido; é o próximo passo, isolado):** `RunRecoveryJournal.record_failure` grava o estado sem `kind` e `schema_version` quando o diário ainda não teve `begin_generation`. Isso ocorre quando o coordenador tem `recovery_journal` mas não tem `checkpoint_repository` (a gravação em `begin_generation` só acontece com os dois). Reproduzido: após `fail_generation`, `journal.read()` e `interrupted_checkpoint()` levantam `ValueError("Formato do diário de execução incompatível.")`, e o `begin_generation` seguinte também falha por ler o estado primeiro; o diário fica inutilizável até o arquivo ser apagado. Nenhum teste novo depende do defeito.
- **Verificação de sensibilidade (mutação em cópia fora do projeto):** 11 mutações (semente constante, `< 0` em vez de `< 1`, `bool` aceito, `parallel` não repassado, flag de estagnação ignorada, parada sem a flag, população não encadeada, ciclo estagnado excluído, falha não gravada, geração fixa em 0, diário `None` não verificado). Todas detectadas.
- **Validação:** arquivo novo → 29 passed, estável em `PYTHONHASHSEED` 0, 3 e 9. Suíte completa (shim de pytest fora do projeto): **1388 passed, 0 failed** (1359 + 29). Fronteiras, separação código/docs e `compileall` aprovados.
- **Restam 29 das 33 funções não triviais nunca chamadas** (lista do F25-S menos as 4 cobertas em F25-T e F25-U; sem novo perfil completo): `__main__.py` (`_build_parser`, `main`); `core` (`Config.__post_init__`, `_current_virtual_bytes`, `configure_logging`, `randomness.__init__`/`create_stream`); `domain` (`on_detach` de 8 componentes, `detach_all`, `world_corners`); `engine` (`run_headless`, `attach_shared_board`, `reset_entity`, `PopulationRunner.reset`); `examples` (4 `main`); `lab` (`replay`, `research.run`); `memory` (`semantic_memory.stats`); `persistence` (`migrations.main`, `phase_gallery.find`).
- Não coberto: JUnit/Kotlin, build Android, aparelho, experimentos de aprendizagem. Projeto NÃO declarado 100%.

## 2026-12-05 — F25-T: `orphaned_slots` e `_merge_inherited_payload` da memória populacional (CHECKPOINT_048)

- **Novos testes (42):** `tests/test_population_memory_orphans_and_merge.py`.
  - `orphaned_slots` (10): gerenciador novo sem órfãos; slot ativo não é órfão; slot liberado após consolidação não é órfão; slot deixado por queda (sem consolidação) vira órfão num novo gerenciador, nunca é reutilizado e o próximo slot o ignora; vários órfãos em ordem, excluindo os ativos; slot com lote `cleared` mas com dados residuais (reutilizado e interrompido antes de consolidar) vira órfão; slot `cleared` vazio é reutilizável após reinício; arquivos fora do padrão `individual-*.sqlite3` são ignorados; órfãos entram em `database_count`.
  - `_merge_inherited_payload` (32): tipo desconhecido preserva o atual e ignora o recebido; não altera as entradas (5 tipos); `semantic-context` (soma, `last_seen` pelo maior, padrões 0, campo só no recebido); `semantic-relation` (soma dos 5 contadores e nenhum outro campo); `transition-evidence` (soma, `consequences` somadas por chave, ausentes viram `{}`); `learned-skill` (soma, união ordenada de `contributors_json` inclusive com 10 ids, padrão `[]`, JSON inválido levanta `JSONDecodeError`, `status` recalculado sobre os contadores somados, 12 combinações de limiar: `validated` com ≥ 3 sucessos e sucessos > falhas; `refuted` com ≥ 3 falhas e falhas ≥ sucessos; empate 3×3 refuta; 2×2 e 2×1 permanecem `candidate`).
- Nenhum código de `src` alterado; nenhum defeito novo encontrado. Os testes passaram na primeira execução.
- **Verificação de sensibilidade (mutação em cópia fora do projeto):** 11 mutações aplicadas à função e ao cálculo de órfãos (limiar de validação em duas variantes, desempate de refutação, mínimo de falhas, status não recalculado, órfãos sem ativos, órfãos sem livres, `last_seen` somado, `consequences` sobrescrito, ordenação dos contribuidores, contador `partial_count` omitido). Todas detectadas (a de ordenação, após o reforço abaixo). A remoção de `sorted` em `contributors_json` só era detectada em 5 de 6 sementes de hash com 3 contribuidores (a ordem de um `set` pode coincidir por acaso); foi adicionado o teste com 10 ids, que a detecta em todas as sementes.
- **Validação:** arquivo novo → 42 passed, estável em `PYTHONHASHSEED` 0 a 7. Suíte completa (shim de pytest fora do projeto, recriado nesta sessão): **1359 passed, 0 failed** (1317 + 42). Fronteiras, separação código/docs e `compileall` aprovados. Perfil confirmou que as duas funções agora são chamadas.
- **Restam 31 das 33 funções não triviais nunca chamadas** (lista do F25-S menos as duas desta entrada; sem novo perfil completo): `__main__.py` (`_build_parser`, `main`); `core` (`Config.__post_init__`, `_current_virtual_bytes`, `configure_logging`, `randomness.__init__`/`create_stream`); `domain` (`on_detach` de 8 componentes, `detach_all`, `world_corners`); `engine` (`run_headless`, `attach_shared_board`, `reset_entity`, `PopulationRunner.reset`); `evolution/coordinator.py` (`fail_generation`, `run_generations`); `examples` (4 `main`); `lab` (`replay`, `research.run`); `memory` (`semantic_memory.stats`); `persistence` (`migrations.main`, `phase_gallery.find`).
- Não coberto: JUnit/Kotlin, build Android, aparelho, experimentos de aprendizagem. Projeto NÃO declarado 100%.

## 2026-12-05 — F25-S: curriculum (serialização, geradores, orquestrador) e correção do levantamento de cobertura (CHECKPOINT_047)

- **Novos testes (68):** `tests/test_curriculum_serialization_and_generators.py` — `RetentionTracker` (`retention_rate`, ida e volta por `from_dict`, `source_member_id` padrão, valores inválidos, avaliação antes do prazo), `TransferTracker` (`transfer_rate` só com elegíveis, ida e volta, booleanos, duplicata, transferência sem fonte), `SkillDefinition.from_dict`, `SkillLedger.from_dict` (esquema de corpo/sensores, padrões, deduplicação, estados inválidos), `SkillTransferRegistry.defaults`, `DifficultyScheduler.from_dict` (janela restaurada, padrões, estados inválidos), `PhaseDatasetSplitter.source_id`, `NovelPhaseGenerator` (`_distance_to_segment`, determinismo, fonte intocada, identidade/metadados, obstáculos fora do corredor, seed e configuração inválidas, sem obstáculos, falha ao posicionar, folga zero), `AlternativeRouteGenerator` (deslocamento, estratégia gravada, determinismo, lado, limites do mundo, `side`/`clearance` inválidos, sem obstáculos) e auxiliares do orquestrador (`_is_descendant`, `_retention_due_metadata`, `_rebind_population_phase` com troca atômica se um episódio falhar).
- Nenhum código de `src` alterado; nenhum defeito novo encontrado. As 3 falhas iniciais eram erro do teste (`ReintroductionSelection` exige `generation`).
- **Correção do método de levantamento:** o perfil de "funções nunca chamadas" (`sys.setprofile` + `ast`, fora do projeto) comparava `co_firstlineno` com a linha do `def`; em funções decoradas (`@classmethod`, `@staticmethod`, `@property`) o código aponta o decorador, gerando falsos positivos. Após corrigir, restam **33** funções não triviais nunca chamadas (antes: 157 na primeira medição desta sessão e 104 em F25-G). `distribution/update.py` não tem função não chamada; `curriculum/*` está completo.
- **Restantes (33):** `__main__.py` (`_build_parser`, `main`); `core` (`Config.__post_init__`, `_current_virtual_bytes`, `configure_logging`, `randomness.__init__`/`create_stream`); `domain` (`on_detach` de 8 componentes, `detach_all`, `world_corners`); `engine` (`run_headless`, `attach_shared_board`, `reset_entity`, `PopulationRunner.reset`); `evolution/coordinator.py` (`fail_generation`, `run_generations`); `examples` (4 `main`); `lab` (`replay`, `research.run`); `memory` (`orphaned_slots`, `_merge_inherited_payload`, `semantic_memory.stats`); `persistence` (`migrations.main`, `phase_gallery.find`).
- **Validação:** arquivo novo → 68 passed. Suíte completa (shim de pytest fora do projeto): **1317 passed, 0 failed**. Fronteiras, separação código/docs e `compileall` aprovados.
- Não coberto: JUnit/Kotlin, build Android, aparelho, experimentos de aprendizagem. Projeto NÃO declarado 100%.

## 2026-12-05 — F25-R: confirmação das decisões de critério e F1.B (CHECKPOINT_046)

- **Somente documentação; nenhum código nem teste alterado.** Em `docs/DECISIONS.md`: as propostas viraram decisões do usuário.
- **Critério de aprendizagem A→B:** "maioria" = mais da metade das seeds (estrito); progresso acima do aleatório = `mean_progress` da última geração neural (média entre seeds) > `mean_random_progress`; as duas condições são necessárias.
- **F1.B:** escopo = só medir (benchmark parametrizado para `stable` e `score` nas mesmas seeds; sem mudar reward, fitness, seleção nem o modo padrão `score`). Implementação **pendente**, na fila depois dos testes Python restantes.
- Validação: suíte completa não reexecutada neste checkpoint (sem mudança de código); último resultado: 1249 passed, 0 failed (CHECKPOINT_045). Projeto NÃO declarado 100%.
- Sem cobertura de função: `curriculum/*` (`to_dict`, `novel`, `routes`, `orchestrator`), `memory/population_memory.py`, `distribution/update.py`.

## 2026-12-05 — F25-Q: bordas de `learning_analysis` e registro de decisões (CHECKPOINT_045)

- **Novos testes (62):** `tests/test_learning_analysis_edges.py` — `_cells_from_trajectory` (mesma célula consecutiva, `floor` em negativos, vazio, revisita), `_progress` (sem alvo/trajetória, partida no alvo, nunca mais perto, melhor aproximação, limite 1), `_ended_by` (8 ramos), `life_indicators` (documento mínimo, diagnóstico não-dict ≠ zero perda, dict vazio = 0, perdas/origens/comunicação, `steps` nulo, `to_dict` com cópias), `_mean`, `generation_indicators` (geração vazia, taxas, pior/melhor score, sem alvo, perda ignora vidas sem diagnóstico, canais), `offspring_vs_parents` (sem pais, pais desconhecidos ignorados, só filhos estritamente melhores, progresso ausente), `_window_change`, `learning_trend` (tolerância 5% exata, métricas que pioram ao subir, métricas ausentes, veredito por saldo ±2 em 8 combinações), `analyze_generations` (ordenação, canais, gerações sem vínculo), `analyze_experiment` (repositório simulado) e `goal_position` (enum, tipos, objetivos sem alvo).
- Nenhum código de `src` alterado; nenhum defeito novo encontrado. As 3 falhas iniciais eram erro do próprio teste (chave `collective_communication`).
- **Decisões registradas em `docs/DECISIONS.md`:** critério de aprendizagem (tendência `improving` na maioria das seeds e progresso acima do aleatório; limiares ainda por definir), prioridade (testes Python restantes) e F1.B como **proposta** (só medir; padrão `score` inalterado), aguardando confirmação.
- **Validação:** arquivo novo + `test_learning_analysis.py` → 69 passed. Suíte completa (shim de pytest fora do projeto): **1249 passed, 0 failed em 12,9 s**. Fronteiras, separação código/docs e `compileall` aprovados.
- Não coberto: JUnit/Kotlin, build Android, aparelho, experimentos de aprendizagem. Projeto NÃO declarado 100%.
- Sem cobertura de função: `curriculum/*` (`to_dict`, `novel`, `routes`, `orchestrator`), `memory/population_memory.py`, `distribution/update.py`.

## 2026-12-05 — F25-P: validação, agregados, falhas de serviço e CLI do benchmark de evolução (CHECKPOINT_044)

- **Novos testes (33):** `tests/test_evolution_benchmark_validation_and_cli.py` — `_mean` (vazio e geradores); rejeição de `seeds` inválidas (vazias, float, texto, bool, `None`) e de `generations < 3`, `population_size < 2`, `max_steps < 1`, com os limites aceitos; bloco `configuration` e `interpretation`; agregados conferidos contra os dados por seed; serialização JSON estável; determinismo para as mesmas seeds; remoção da pasta temporária; controle aleatório (reprodutível, dependente da seed, estatísticas consistentes, respeita o limite de passos); erros de `CoreService` simulado (criar, gerar, analisar, histórico) viram `RuntimeError` com a seed; análise vazia gera agregados 0 e veredito `unavailable`; `mean_progress` `None` tratado como 0; CLI `main` (JSON ordenado com `\n` final, diretórios criados, seeds com espaços e vírgula final, padrões repassados, argumentos inválidos e `RuntimeError` via `parser.error` com código 2, `--output` obrigatório).
- **Observação (não é defeito):** `evolution.lives` no relatório tem chaves inteiras (0, 1, 2…); o JSON as grava como texto, então ler o arquivo e comparar com o dicionário em memória não dá igualdade direta. O teste documenta isso.
- Nenhum código de `src` alterado; nenhum defeito novo encontrado.
- **Validação:** arquivo novo + `test_evolution_benchmark.py` → 36 passed em 2,0 s. Suíte completa (shim de pytest fora do projeto): **1187 passed, 0 failed em 13,7 s**. Fronteiras, separação código/docs e `compileall` aprovados.
- Não coberto: JUnit/Kotlin, build Android, aparelho, experimentos de aprendizagem. Projeto NÃO declarado 100%.
- Sem cobertura de função: `lab/learning_analysis.py`, `curriculum/*` (`to_dict`, `novel`, `routes`, `orchestrator`), `memory/population_memory.py`, `distribution/update.py`.

## 2026-12-05 — F25-O: validação da suíte completa e correção de ID em teste (CHECKPOINT_043)

- **Defeito encontrado e corrigido:** `tests/test_experiment_repository.py` (F25-L, CHECKPOINT_040) usava o ID `"exp-1"`, identificador de experimento numerado que viola a regra "experimentos só em documentos". `tests/test_code_docs_separation.py` falhava por isso. A constante `EXP` passou a `"alpha"` (linha 11); os 21 testes do arquivo continuam passando.
- Nenhum código de `src` alterado.
- **Validação da suíte completa (primeira desde F25-G):** o ambiente não tem pytest nem rede; a suíte foi executada com um shim mínimo de pytest mantido **fora do projeto** (`raises`, `approx`, `parametrize`, fixtures, `monkeypatch`, `capsys`, `tmp_path`). Antes da correção: 1151 passed, 3 failed (2 por lacuna do shim em `monkeypatch.delattr`, 1 pelo defeito acima). Depois: **1154 passed, 0 failed, 0 erros de importação em 12,4 s** (Python 3.12.3). A contagem vem do shim, não do pytest real, e pode diferir levemente.
- `scripts/check_core_boundaries.py` e `scripts/check_code_docs_separation.py` aprovados; `compileall` de `src`, `tests` e `scripts` sem erros.
- Não coberto: JUnit/Kotlin, `:app:assembleDebug`, aparelho físico, experimentos de aprendizagem. Projeto NÃO declarado 100%.
- Sem cobertura de função: `lab/evolution_benchmark.py`, `learning_analysis.py`, `curriculum/*` (`to_dict`, `novel`, `routes`, `orchestrator`), `memory/population_memory.py`, `distribution/update.py`.

## 2026-12-05 — F25-N: relatório, instrumentação e CLI do benchmark de episódio (CHECKPOINT_042)

- **Novos testes (18):** `tests/test_episode_benchmark_report_and_cli.py` — `_StageTimer`, `_instrumented` (conta chamadas, restaura métodos mesmo com erro), `_parse_hidden`, rejeição de cargas não positivas, registro `PHASES`, estrutura do relatório (carga, ambiente, memória, etapas ordenadas com resíduo por último), `format_report` (com e sem detalhe de sensores), `write_report` (sem saída e UTF-8) e `main` (saída, caminho do JSON, erros via `parser.error`).
- Nenhum código de produção alterado; nenhum defeito novo encontrado.
- Validação: apenas o arquivo novo foi executado → **18 passed em 0,28 s**. Suíte completa não reexecutada desde F25-G (934); F25-H a N somam 220 testes fora dela.
- Sem cobertura de função: `lab/evolution_benchmark.py`, `learning_analysis.py`, `curriculum/*` (`to_dict`, `novel`, `routes`, `orchestrator`), `memory/population_memory.py`, `distribution/update.py`.

## 2026-12-05 — F25-M: estatística pareada, comparação e serialização da pesquisa (CHECKPOINT_041)

- **Novos testes (11):** `tests/test_research_statistics_and_serialization.py` — `_paired_statistics` (n=0 e n=1, p-valores exatos conhecidos 0,5 / 2/64 / 1,0, intervalo bootstrap determinístico por semente, ramo Monte Carlo acima de 16 pares e limite exato em 16), `_compare` (médias, deltas, pareamento por semente ignorando sementes sem linha de base, `all_runs_negative`, determinismo), `ResearchRunRecord.to_dict`, `ResearchMatrixResult.to_dict`/`write_json` (nunca sobrescreve, remove temporário em falha, sem resíduos), `_randomize_role_assignments` e `_apply_observation_mask`.
- **Observação:** com poucos pares (n=5) o intervalo bootstrap satura nos extremos e não varia com a semente; o teste de dependência da semente usa 12 pares.
- Nenhum código de produção alterado; nenhum defeito novo encontrado.
- Validação: apenas o arquivo novo foi executado → **11 passed em 0,47 s**. Suíte completa não reexecutada desde F25-G (934); F25-H a M somam 202 testes fora dela.
- Sem cobertura de função: `lab/episode_benchmarks.py`, `evolution_benchmark.py`, `learning_analysis.py`, `curriculum/*` (`to_dict`, `novel`, `routes`, `orchestrator`), `memory/population_memory.py`, `distribution/update.py`.

## 2026-12-05 — F25-L: `ExperimentRepository` (CHECKPOINT_040)

- **Novos testes (21):** `tests/test_experiment_repository.py` — criação (layout, manifesto, validação de IDs/nome/metadata, duplicado, limpeza em falha), versão de esquema, `list_experiments` (ordem, manifesto corrompido ignorado, padrões de manifesto antigo), `finish_experiment`, `delete_experiment` (inexistente, ID inválido, manifesto divergente não apaga), `record_generation` com colaboradores simulados (documento completo, agregados, deltas de descendentes ignorando pai desconhecido, manifesto, snapshot de conhecimento, geração duplicada, sem `.tmp` residual), `history`/`compare`, `export_raw_csv`, `export_json`, `export_episode_json`, `_mean` e escrita atômica.
- Nenhum código de produção alterado; nenhum defeito novo encontrado.
- Validação: apenas o arquivo novo foi executado → **21 passed em 0,27 s**. Suíte completa não reexecutada desde F25-G (934); F25-H a L somam 191 testes fora dela.
- Sem cobertura de função: `lab/research.py`, `episode_benchmarks.py`, `evolution_benchmark.py`, `learning_analysis.py`, `curriculum/*` (`to_dict`, `novel`, `routes`, `orchestrator`), `memory/population_memory.py`, `distribution/update.py`.

## 2026-12-05 — F25-K: benchmarks de física, metadados e benchmark de armazenamento do laboratório (CHECKPOINT_039)

- **Novos testes (42):** `tests/test_lab_benchmarks_and_metadata.py` (12: grade de agentes, relatório de física e razão de pares sem divisão por zero, `write_report`, `main` e rejeição de argumentos não positivos, `ExperimentMetadataBuilder` completo, seções opcionais ausentes, população vazia, hash de fase estável) e `tests/test_lab_storage_benchmark.py` (30: modos, estrutura do relatório, linhas/mensagens persistidas, limpeza de temporários, validação de inteiros positivos, speedup nulo, mediana, `format_report`, CLI).
- **Observações (sem alteração):** (1) `lab/observation.py` é cópia idêntica de `domain/observation.py` (já coberto por `test_observation_mask*.py`); duplicação registrada, não removida (mudança de estrutura exige decisão). (2) Em `cell_observations` cada observação grava uma linha por atributo.
- Nenhum código de produção alterado; nenhum defeito novo encontrado.
- Validação: apenas os dois arquivos novos foram executados → **42 passed em 0,27 s**. Suíte completa não reexecutada desde F25-G (934); F25-H/I/J/K somam 170 testes fora dela.
- Sem cobertura de função: `lab/repository.py`, `research.py`, `episode_benchmarks.py`, `evolution_benchmark.py`, `learning_analysis.py`, `replay.py` (trechos), `curriculum/*` (`to_dict`, `novel`, `routes`, `orchestrator`), `memory/population_memory.py`, `distribution/update.py`.

## 2026-12-05 — F25-J: objetivos, catálogo de elementos e indivíduo modular (CHECKPOINT_038)

- **Novos testes (31):** `tests/test_domain_objectives_elements.py` (21: `ObjectiveCondition`/`ObjectiveGraph` ida e volta, padrões, 13 rejeições de `validate_structure`, `from_dict` inválido; `ElementCatalog` conteúdo, ordem, `register`/`get`, `default_properties` com cópia profunda, `create_entity`) e `tests/test_modular_individual_behavior.py` (10: `body_id`/`action_schema`/`body_profile` por corpo, componentes ligados, `attach_brain` com tamanhos extras, `decide`/`think_and_act` sem cérebro, `act` com e sem `PhysicsBody`, corpo retangular).
- **Observação (sem alteração):** `ElementCatalog(())` carrega o catálogo padrão, pois `definitions or builtin_elements()` trata tupla vazia como ausente; o teste registra o comportamento atual. Se um catálogo vazio for desejado, trocar por `is None` exige decisão (alteração de contrato).
- Nenhum código de produção alterado.
- Validação: apenas os dois arquivos novos foram executados → **31 passed em 0,09 s**. Suíte completa não reexecutada desde F25-G (934); F25-H/I/J somam 128 testes ainda fora dela.
- Sem cobertura de função: `lab/*`, `curriculum/*` (`to_dict`, `novel`, `routes`, `orchestrator`), `memory/population_memory.py`, `distribution/update.py`.

## 2026-12-05 — F25-I: experiência, pontuação, movimento direcional e máscara de observação (CHECKPOINT_037)

- **Novos testes (47):** `tests/test_domain_experience_scoring_movement.py` — `ExperienceBuffer`/`ExperienceStep` (soma e serialização, 11 rejeições de passos inválidos, ticks crescentes e dimensões estáveis), `EpisodeComparison.from_results`, `ScoreTracker` (eventos próprios × alheios, métricas de morte/colisão/caminho errado, sequências repetidas, política customizada, recompensa tardia idempotente, penalidade de célula repetida só na 3ª visita, `apply_penalty`, `apply_progress_feedback`, `update_motion`, `to_dict`), `DirectionalMovement` (validação, normalização, `advance`, `on_attach`/`on_detach`) e `ObservationMask` (`to_dict`, determinismo por tick/membro/semente, validações).
- Nenhum código de produção alterado; nenhum defeito novo encontrado.
- Validação: apenas o arquivo novo foi executado (`pytest -q tests/test_domain_experience_scoring_movement.py` → **47 passed em 0,09 s**). Suíte completa não reexecutada; último resultado completo segue sendo F25-G (934 passed), sem incluir F25-H (50) e F25-I (47).
- Sem cobertura de função: `domain/` (objectives, elements, individual), `lab/*`, `curriculum/*` (`to_dict`, `novel`, `routes`, `orchestrator`), `memory/population_memory.py`, `distribution/update.py`.

## 2026-12-05 — F25-H: repositório de memória episódica individual (CHECKPOINT_036)

- **Novos testes (50):** `tests/test_episode_memory_repository.py` — `EpisodeMemoryRepository` (criação de diretório e esquema, versão de esquema não suportada, IDs obrigatórios, `generation` inválida, episódio em execução e ID duplicado, ida e volta com colunas JSON decodificadas, valores não finitos, filtros/ordem/limite de `search`, `apply_discovery_reward` idempotente, preservação do registro, episódio inexistente, validação de argumentos e reversão com registro malformado, `export_json`/`import_json` com filtro, determinismo, sem sobrescrever existente, documentos incompatíveis e atomicidade).
- Nenhum código de produção alterado; nenhum defeito novo encontrado.
- Validação: apenas o arquivo novo foi executado (`pytest -q tests/test_episode_memory_repository.py` → **50 passed em 0,27 s**, Python 3.12.3). A suíte completa **não** foi reexecutada nesta etapa; o último resultado completo continua sendo F25-G (934 passed), sem incluir estes 50.
- Sem cobertura de função: `domain/` (experience, objectives, scoring, elements, movement, observation, individual), `lab/*`, `curriculum/*` (`to_dict`, `novel`, `routes`, `orchestrator`), `memory/population_memory.py`, `distribution/update.py`.

## 2026-12-05 — F25-G: persistência de indivíduos/checkpoints, arquivo de comportamento, genealogia e mutação (CHECKPOINT_035)

- **Método:** perfil de chamadas repetido com 912 testes: 137 funções de `src` nunca chamadas, 104 não triviais (eram 184 e 150).
- **Novos testes (22):** `tests/test_persistence_evolution_gaps.py` — `FileIndividualRepository` (ida e volta, IDs inseguros, arquivo quebrado/vazio, ID interno divergente, fuga de diretório, valor não finito), `FileGenerationCheckpointRepository.exists`/`latest_checkpoint_id`/`load_latest` (ignora corrompido pelo SHA-256, filtros de fase/revisão, sem checkpoint íntegro), `BehaviorArchive` (validação, melhor por célula, persistência, fórmula de qualidade e bônus de curiosidade, `sample_parent` determinístico e independente, arquivos inválidos), `GenealogyGraph.ancestors`, `Population.dead_members` e `NeuralNetwork.mutate`.
- Nenhum código de produção alterado; nenhum defeito novo encontrado. Mutação: 22 alterações, todas detectadas exceto 1 equivalente (`isfinite` em `mutate`, pois `load_flat_parameters` já rejeita valores não finitos). A validação de ID no `load` só era exercida por um teste de fuga de diretório, adicionado após a primeira rodada.
- Validação: `pytest -q` → **934 passed, 33 subtests passed em 23,95 s**. Local, sem CI.
- Sem cobertura de função (104): `lab/*`, `persistence/experience_repository.py`, `domain/` (experience, objectives, scoring, elements, movement, observation, individual), `curriculum/*` (`to_dict`, `novel`, `routes`, `orchestrator`), `memory/population_memory.py`, `distribution/update.py`, `__main__` e exemplos.

## 2026-12-05 — F25-F: componentes de interação, comportamentos de cenário, sensores auxiliares e cenários físicos (CHECKPOINT_034)

- **Novos testes (43):** `tests/test_interactions_scenario_sensors_physics.py` — ciclo `on_attach`/`on_detach` de 14 componentes (`domain/interactions.py`, `domain/scenario_components.py`), validações de `TeleporterLink`, `PatrolPath`, `TrapState`, `Health`, `Inventory`, `Carryable`, `Pushable`; `ProximityPursuitBehavior` (fallback, alcance, campo de visão, alvo desativado), `GuardBehavior`, `EventCondition`, `ProximityCondition`, `InventoryCondition`, ações `SetScenarioState`, `EmitScenarioEvent`, `OpenDoor` (chave, evento único) e `ActivateEntity`; `default_agent_sensor_config`, `BodyDimensionsSensor`, `RayHit.hit` e `RaySensor._cast`; os 4 cenários de `engine/physics_scenarios.py` (colisão círculo-círculo, círculo-parede, limites do mundo, zona de perigo), que antes nunca eram executados.
- Nenhum código de produção alterado; nenhum defeito novo encontrado. Mutação: 17 alterações em `scenario.py`, `interactions.py`, `sensors.py` e `physics_scenarios.py`, todas detectadas.
- Validação: `pytest -q` → **912 passed, 33 subtests passed em 22,07 s**. Local, sem CI.
- Sem cobertura de função: `lab/*` (benchmarks, repository, research, storage_benchmark), `cooperation/roles.py` (`to_dict`), `persistence/*repository`, `distribution/update.py`, `evolution/behavior_archive.py`, `__main__.py`.

## 2026-12-05 — F25-E: consolidação da retenção, serialização do curriculum e papéis de equipe (CHECKPOINT_033)

- **Método:** novo perfil de chamadas durante a suíte (834 testes): 184 funções de `src` nunca chamadas, 150 não triviais; os maiores grupos sem cobertura eram `memory/decision.py` (consolidação), `curriculum/skills.py`, `curriculum/progression.py` e `cooperation/team.py`.
- **Novos testes (35):** `tests/test_retention_consolidation_and_serialization.py` — ramos de `filter_collective`/`filter_episodes` (confiança inválida, idade por evidência/`latest_generation`, futuro, limite por contexto, desempate, geração inválida), `_consolidate_collective` e `_consolidate_episodes` (ID estável, agregação, separação por status/contexto/fase/resultado, payload inválido, entrada não mutada), `DifficultyScheduler`/`DifficultyChange` (ida e volta, validação, janela), `SkillDefinition`/`SkillDemonstration`/`SkillLedger`/`SkillTransferRegistry` (serialização, deduplicação, validação) e `CooperativeTeam.role_vocabulary`/`role_ids_for`.
- Nenhum código de produção alterado; nenhum defeito novo encontrado. Mutação: 20 alterações nos quatro módulos, todas detectadas (a primeira rodada deixou sobreviver a chave de fase na consolidação de episódios e a ordenação do vocabulário de papéis; testes reforçados).
- Validação: `pytest -q` → **869 passed, 33 subtests passed em 20,73 s**. Local, sem CI.
- Sem cobertura de função: `domain/interactions.py` (`on_detach`/`restore`), `engine/scenario.py`, `domain/sensors.py`, `engine/physics_scenarios.py`, `lab/*` (benchmarks, repository, research), `cooperation/roles.py` (`to_dict`).

## 2026-12-05 — F25-D: testes das consultas coletivas e do laço do cérebro em `engine/episode.py` (CHECKPOINT_032)

- **Novos testes (24):** `tests/test_episode_collective_queries.py` — `recent_collective_messages` e `collective_chat_history` (sem memória, filtro de tipos e de si mesmo, limite/ordem, mensagem direta oculta a terceiros), `query_collective_memory` (sem memória, escopo por contexto, validações, política de retenção recebe registros e geração), `report_wrong_path` (pontuação, contagem, validação, após o fim), `run_brain` (sem cérebro, até o fim, determinismo), `attach_brain` (geração inválida) e `attach_cooperative_codec` (compatível, dimensões, outro membro).
- Nenhum código de produção alterado; nenhum defeito novo encontrado. Mutação: 8 alterações em `episode.py` (validações do codec, filtro de si mesmo e de tipos, laço de `run_brain`, retenção e geração, guarda de fim de episódio) são todas detectadas.
- Validação: `pytest -q` → **834 passed, 33 subtests passed em 22,36 s**. Local, sem CI.
- Cobertura de função restante: reavaliar com novo perfil de chamadas (lista de F25-A já tratada quase por completo).

## 2026-12-05 — Correções de auditoria: código `sqlite.logic` e validação de `clear_cycle`

- **Bug 1 (`persistence/integrity.py`):** falhas lógicas de SQLite saíam como `json.value`. Novo `SqliteLogicError(ValueError)` e código `sqlite.logic` para `integrity_check` ≠ ok, chave estrangeira e auditoria da memória coletiva.
- **Bug 2 (`memory/population_memory.py`):** `ChatMemory.clear_cycle` aceitava `cycle_id` inválido; agora valida como `publish`/`read_cycle`.
- **Testes (registrados à parte dos bugs):** scanner (+4: falhas lógicas e varredura contínua, índice divergente, fase mantém `json.value`, sqlite corrompido não interrompe os seguintes) e `clear_cycle` (+1). Mutação: todas as correções desfeitas são detectadas.
- Validação local: módulos F25 e scanner, 51 testes passando via `unittest`; `pytest` indisponível no ambiente.

## 2026-12-05 — F25-C: testes de memória de chat/herança, políticas de replay e dashboard (CHECKPOINT_031)

- **Novos testes (23):** `tests/test_chat_and_inherited_memory.py` (7: `ChatMemory` com mensagens diretas/ciclos/limpeza/validação/reabertura e referências e snapshots herdados em `IndividualMemory`), `tests/test_replay_policies.py` (10: `MemoryReplayPolicy` e `EpisodicReplayPolicy`, incluindo ambiguidade → sem ação, filtros de registros inválidos e raio zero) e `tests/test_experiment_dashboard.py` (6: visão geral, detalhe de geração e de indivíduo, histórico, comparação e delegações; reutiliza o fixture de `test_lab_observability.py`).
- Nenhum código de produção alterado; nenhum defeito novo encontrado.
- Validação: `pytest -q` → **791 passed, 14 subtests passed**; checagens de fronteira e separação aprovadas. Local, sem CI.
- Ainda sem cobertura de função: consultas coletivas de `engine/episode.py` (`collective_chat_history`, `recent_collective_messages`, `query_collective_memory`, `report_wrong_path`, `run_brain`, `attach_cooperative_codec`) e o restante da lista de F25-A que não foi tratado.

## 2026-12-05 — F25-B: scanner de integridade tolera SQLite corrompido + testes de equipe e integridade (CHECKPOINT_030)

- **Bug (`persistence/integrity.py`):** `JsonIntegrityScanner.scan` não capturava `sqlite3.Error`; um `.db/.sqlite` corrompido derrubava a varredura com `sqlite3.DatabaseError` em vez de ser reportado, contrariando o contrato de inspecionar sem descartar arquivos corrompidos. Agora vira `IntegrityIssue(code="sqlite.error")` e os demais arquivos continuam sendo verificados.
- **Novos testes (20):** `tests/test_team_bus_and_board.py` (11: leitura por remetente/destinatário/canal/TTL, `prune`, `clear`, capacidade, snapshot, claims, transação de tick, validações) e `tests/test_json_integrity_scanner.py` (9: JSON válido/sintaxe/não finito/UTF-8, fase semanticamente inválida, SQLite ok/corrompido, `sha256`, caminhos fora do projeto).
- Validação: `pytest -q` → **768 passed, 14 subtests passed em 12,99 s**; checagens de fronteira e separação aprovadas. Local, sem CI.
- Ainda sem cobertura de função: `memory/population_memory.py`, `memory/decision.py`, `lab/dashboard.py`, consultas coletivas de `engine/episode.py`.

## 2026-12-05 — F25-A: testes para código sem cobertura (CHECKPOINT_029)

- **Método:** varredura AST de nomes indefinidos em `src`, `scripts` e `tests` (zero ocorrências após a correção de F17-A; o scanner detecta o `CarrySystem` original) e perfil de chamadas durante a suíte: 243 de 1.245 funções de `src` nunca eram chamadas (inclui stubs de protocolo e métodos gerados, que não exigem teste).
- **Novos testes (43):** `tests/test_objective_conditions.py` (16: pré/pós-condições `all`/`any`, os 8 tipos de condição, falha da fase por morte/ausência/desativação do agente, `inspect`); `tests/test_clock_runner_world.py` (13: relógio de passo fixo, runner pausa/retoma/para/reinicia, `World` remove/transform/snapshot/restore); `tests/test_curriculum_assessment_trackers.py` (14: retenção, transferência e reintrodução de fases, incluindo serialização e validações).
- Nenhum código de produção alterado nesta etapa; todos os testes passaram sem revelar novo defeito. Observação: acumuladores em ponto flutuante com passo 0,1 s perdem um tick em `advance_frame(0,3)` (deriva normal do acumulador; os testes usam passo binário exato).
- Validação: `pytest -q` → **748 passed, 14 subtests passed em 14,57 s**; checagens de fronteira e separação aprovadas. Local, sem CI.
- **Ainda sem cobertura de função:** `persistence/integrity.py` (`sha256`, `_safe_file`, `_validate_phase`, `_validate_finite`), `memory/population_memory.py`, `cooperation/team.py` (`prune`, `expire`, `snapshot`), `lab/dashboard.py`, `engine/episode.py` (consultas coletivas), `memory/decision.py`.

## 2026-12-05 — F24-B: vetores de paridade de raios (CHECKPOINT_028)

- `scripts/generate_parity_vectors.py` agora também gera `tests/fixtures/parity/ray_vectors.json`: 40 casos de `RaySensor._ray_circle` (22 acertos) e 40 de `_ray_rectangle` (20 acertos), com raios apontados aos alvos e ruído angular; `distance: null` indica ausência de interseção. `tests/test_parity_vectors.py` reproduz os vetores, exige mistura de acertos e erros e continua detectando divergência do gerador.
- Nenhum Kotlin escrito (port bloqueado pelo protocolo de medição). Física/colisões não têm vetores ainda.
- Validação: `pytest -q` → 705 passed, 14 subtests em 13,82 s; checagens de fronteira e separação aprovadas. Local, sem CI.

## 2026-12-05 — F24-A: vetores de referência para paridade Kotlin/Python (CHECKPOINT_027)

- Novos `scripts/generate_parity_vectors.py` (com `--check`), `tests/fixtures/parity/mlp_vectors.json` e `tests/test_parity_vectors.py` (2 testes). Vetores com pesos explícitos e entradas de um LCG simples, independentes do PRNG do Python.
- Nenhum código Kotlin foi escrito: o port de hotspots segue bloqueado pelo protocolo (medição em aparelho antes de portar). O arquivo JSON é o contrato que o futuro teste Kotlin deve consumir.
- Validação: `pytest -q` → 704 passed (ver RESUME_SESSION). Checagens de fronteira e de separação código/docs aprovadas.

## 2026-12-05 — F17-A: habilidades antigas em fase combinada + 2 correções no transporte (CHECKPOINT_026)

- Novo `tests/test_combined_skills_regression.py` (4 testes): agente roteirizado completa a fase composta (chave/porta, guarda, caixa, saída); as 4 habilidades ficam demonstradas; a caixa termina solta; execução determinística.
- **Bug 1 (`engine/objectives.py`):** `ObjectiveSystem` chamava `CarrySystem()` sem importar, causando `NameError` ao concluir qualquer objetivo TRANSPORT. Import adicionado.
- **Bug 2 (`engine/objectives.py`):** após a entrega a caixa era solta no tick N e pega de volta no N+1 pela coleta automática (`auto_pickup`), anulando a "soltura automática ao atingir destino". Agora `auto_pickup` do item entregue é desligado; coleta explícita continua possível. Sem mudança em reward, fitness, seleção ou schema.
- Validação: `pytest -q` → **702 passed, 14 subtests passed em 12,61 s** (Python 3.13.18). Local, sem CI.
- Item do roadmap "habilidades antigas em fases combinadas" passou de `[ ]` a `[~]`; comprova o runtime, não aprendizagem.

## 2026-12-05 — F19-O: validação final Python (CHECKPOINT_025; sem código alterado)

- Ambiente: Python 3.13.18, pytest 9.1.1 (agora disponível). `PYTHONPATH=src python -m pytest -q -x -rs`: **698 passed, 14 subtests passed em 13,40 s**, sem falhas, erros nem skips. Cobre os 28 módulos que não carregavam sem pytest (inclui MEM-04/05/06, `test_lab_observability` e `test_sensor_layout`).
- `scripts/check_core_boundaries.py` e `scripts/check_code_docs_separation.py`: aprovados. `compileall` de `src`, `tests` e `scripts`: sem erros.
- **Não validado (bloqueios registrados):** JUnit/Kotlin (`ObservabilityModelsTest` e demais) e `:app:assembleDebug` — há `java` e `gradle`, mas sem `ANDROID_HOME`/SDK e sem rede para dependências; instalação e comportamento em aparelho; port Kotlin de hotspots e paridade numérica (exigem medição física); experimentos de aprendizagem (habilidades antigas em fases combinadas).
- Execução local, sem CI associado a este estado. Nenhum item `[~]` foi promovido a `[x]`: a evidência cobre a camada Python, não a integração Android nem o comportamento.

## 2026-12-05 — F19-N: janela de simulação reconciliada (somente documentação)

- O item "Janela de simulação" passou de `[ ]` a `[~]`: o próprio roadmap o atribui à interface Android, e `LiveScreen.kt` e `PhaseTestScreen.kt` já a cobrem. Nenhum código alterado; nada executado ou compilado.

## 2026-12-05 — F19-L: validação parcial dos itens F19-G a F19-K (Python 3.12.3, unittest)

- `python -m unittest tests.test_lab_observability`: 25 testes aprovados. Um teste meu (`test_trajectory_window_and_service`) usava `self.service` numa classe sem esse atributo; falha de teste, não de código; o trecho foi movido para `test_service_trajectory_returns_points_and_rejects_bad_limit` e o módulo reexecutado.
- Novo `tests/test_sensor_layout.py` (episódio real em `create_simple_route_phase`): a soma do layout confere com o vetor de observação e o layout é gravado em `metadata.sensor_layout`. Aprovado.
- `python -m unittest discover -s tests`: 200 testes executados, 28 erros, todos `ModuleNotFoundError: No module named 'pytest'` (módulos que não carregam sem pytest, sem rede para instalar); nenhuma falha de asserção entre os carregados.
- **Não validado:** a suíte completa via pytest, os JUnit (`ObservabilityModelsTest`, com 7 testes novos de F19-G, F19-J e F19-K), a compilação Android e qualquer comportamento em aparelho.

## 2026-12-05 — F19-K: trajetória gravada de um indivíduo (escrito, não executado)

- Python: `lab/observability.trajectory` e `experiments.trajectory` (somente leitura sobre `trajectory` do registro do episódio). Janela de ticks opcional, ordenação por tick, `bounds` da janela inteira, `outcome` e redução por passo fixo acima de `limit` (primeiro e último pontos sempre mantidos). Três testes novos em `tests/test_lab_observability.py`; o fixture ganhou `trajectory` e `outcome` no registro do episódio (o replay usa a `trajectory` do indivíduo, que segue vazia no fixture).
- Kotlin: `Trajectory`, `parseTrajectory`, `projectTrajectory` (escala única nos dois eixos, centrada), `NlgRepository.trajectory`, carga em `inspectMember` e `TrajectoryView` em `IndividualInspector.kt`; dois testes JUnit novos.
- Sem mudança em reward, fitness, seleção ou schema. Só `py_compile` foi executado; nenhum Kotlin compilado.

## 2026-12-05 — F19-J: rótulos de sensores nas observações gravadas (escrito, não executado)

- Autorizado pelo usuário ("Siga" após a proposta da opção a). Mudança **aditiva**: nova chave `sensor_layout` em `metadata` do registro do episódio (`engine/episode.py`: `sensor_layout()` e gravação em `_finish`). Sem mudança em observação, reward, fitness, seleção ou versão de schema; registros antigos continuam legíveis.
- `lab/observability.py`: `experiments.observations` inclui `sensor_layout` (`name`, `start`, `output_size`) ou `null` quando ausente ou quando a soma não fecha com o vetor (máscara/codec cooperativo), para não rotular errado.
- Kotlin: `SensorBlock`, `labelledObservation`, parser e `IndividualInspector` com uma linha por sensor; dois testes JUnit novos.
- Python: dois testes novos em `tests/test_lab_observability.py`; só `py_compile` foi feito. Falta um teste de `EpisodeRunner.sensor_layout()` com um episódio real (reservado para a validação final).

## 2026-12-05 — F19-I: análise da visualização de sensores (somente documentação)

- Registrado em `docs/PROJECT.md` e `RESUME_SESSION.md` por que a visualização de sensores em depuração não foi implementada: os registros não guardam os descritores dos sensores e o playtest não tem `SensorSuite`. Nenhum código alterado; nenhum teste executado.

## 2026-12-05 — F19-H: reconciliação do roadmap com o código (somente documentação)

- Dois itens `[ ]` já estavam implementados e passaram a `[~]`: ajuda contextual do editor (CP-117, `docs/EDITOR.md`, teste de contrato existente) e execução simultânea de indivíduos na visualização (`ui/LiveScreen.kt`). Nenhum código alterado; nenhum teste executado.
- Restam `[ ]` sem trabalho executável aqui: janela de simulação, visualização de sensores em depuração e de execução individual (exigem decisão de interface e aparelho para validar), port Kotlin de hotspots e paridade (exigem medição física), validação em aparelho e habilidades antigas em fases combinadas (validação final).

## 2026-12-05 — F19-G: comparação de experimentos no laboratório (Kotlin escrito, sem build)

- `Models.kt`: `ExperimentComparison`, `ComparedExperiment`, `SettingDifference`, `parseExperimentComparison`, `flattenSettings` e `settingDifferences` (lista só configurações que diferem entre os experimentos; `name`, `notes`, `population.population_id` e `population.generation` são identificação e ficam de fora; configuração ausente num dos lados conta como diferença).
- `NlgRepository.compare`, `NlgViewModel.compareExperiments` (exige 2 ou mais; a comparação anterior é preservada se o núcleo falhar; excluir um experimento descarta a comparação que o contém) e `ui/ComparisonSection.kt` (escolha de 2 a 6 experimentos, melhor pontuação e taxa de conclusão sobrepostas, diferenças de configuração), ligada em `LabScreen` e `App.kt`.
- `ObservabilityModelsTest.kt`: três testes JUnit novos (parser, `flattenSettings`, `settingDifferences`), escritos e não executados.
- Limite conhecido: as séries são alinhadas pelo índice da geração registrada, não pelo número da geração.
- Os gráficos históricos por experimento já existiam em `LabScreen` (`LineChart`); a anotação do roadmap estava desatualizada e foi corrigida.
- Núcleo Python inalterado (`experiments.compare` é de F19-B). Sem mudança em reward, fitness, seleção ou schema. Nenhum Kotlin compilado neste ambiente.

## 2026-12-05 — F19-F: inspeção por indivíduo (Python executado; Kotlin sem build)

- `lab/observability.generation_members` e `experiments.members` (geração opcional, padrão a última; geração inexistente devolve erro). Teste novo em `tests/test_lab_observability.py`: `python -m unittest tests.test_lab_observability` → 19 testes aprovados (Python 3.12.3).
- Kotlin: `GenerationMembers`/`MemberSummary`/`MemberInspection` em `Models.kt`, `members` no repositório, `inspectMember`/`replayMember` no `NlgViewModel` e `ui/IndividualInspector.kt` ligado à `LabScreen` e ao `App.kt`. Nada disso foi compilado; um teste JUnit a mais em `ObservabilityModelsTest.kt`, não executado.
- Sem mudança em reward, fitness, seleção ou schema.

## 2026-12-05 — F19-E: seção de observabilidade no painel do laboratório (escrito, sem build)

- Novo `ui/ObservabilitySection.kt` (proveniência e mudanças de pesos), `NlgViewModel` com estado e `loadObservability`, `LabScreen` com dois parâmetros opcionais e `App.kt` carregando e repassando os dados.
- Nenhum Kotlin foi compilado neste ambiente: o primeiro `:app:assembleDebug` pode apontar erros de compilação nesta e nas etapas F19-C/D. Sem teste de UI. Sem mudança no núcleo Python.

## 2026-12-05 — validação parcial em Python (sem pytest)

- Ambiente: Python 3.12.3, `pytest` ausente e sem rede para instalar. Executado `PYTHONPATH=src python -m unittest discover -s tests`.
- Resultado: **164 testes executados e aprovados**, incluindo os 18 de `tests/test_lab_observability.py` (todos passaram); 28 módulos de teste **não carregaram** por `import pytest`, e nenhum teste deles rodou: test_atomic_publish, test_binary_integrity, test_chat_decision_compat, test_chat_round_cache, test_collective_discovery_two_source_validation, test_collective_flags, test_collective_memory_boundaries, test_collective_memory_import_validation, test_contextual_planning_configuration, test_curriculum_phase16_regressions, test_generalization_evaluation, test_grid_phase, test_individual_diagnostics, test_individual_lifecycle, test_individual_map, test_individual_planning, test_integration_consolidation, test_message_lifecycle, test_penalty_regime, test_portable_bundle, test_prefab_repository, test_project_restore_flow, test_repetition, test_scenario_advanced_behaviors, test_simulation_tick_budget, test_stable_ranking, test_world_knowledge_memory, test_world_knowledge_round.
- Não é a suíte completa: o estado anterior registrava 672 testes com pytest. Os testes de MEM-04/05/06 (`test_collective_flags`, `test_integration_consolidation`) estão entre os não executados. Falta rodar com pytest, JUnit/Kotlin (inclusive `ObservabilityModelsTest`), aparelho e experimentos de aprendizagem.
- Nenhum código foi alterado nesta etapa.

## 2026-12-05 — F19-D: testes JUnit dos parsers de observabilidade (escrito, não executado)

- `android/app/build.gradle.kts`: `testImplementation("org.json:json:20240303")`, só no escopo de teste, para os parsers funcionarem em teste local. Exige resolução de dependência no build (rede); não verificado aqui.
- `ObservabilityModelsTest.kt`: cinco testes (atividade neural, observações, pesos, proveniência com campos nulos, replay). Não compilados nem executados.

## 2026-12-05 — F19-C: modelos Kotlin para a observabilidade (escrito, sem build)

- `Models.kt`: classes e parsers para atividade neural, observações, mudanças de pesos, proveniência, especificação de replay e resultado de replay. `NlgRepository.kt`: seis métodos `suspend` chamando os métodos `experiments.*` novos.
- Sem tela, sem build Kotlin e sem teste JUnit dos parsers (falta `org.json` no classpath de teste; decisão pendente). Nenhum Kotlin foi compilado neste ambiente, então erros de compilação são possíveis.

## 2026-12-05 — F19-B: comparação e replay pelo serviço (escrito, não executado)

- `experiments.compare` (lista de `experiment_ids`, ids validados) e `experiments.replay` (reexecuta o episódio gravado via `EpisodeReplay`, com a fase atual do repositório; recusa se seed, revisão ou sha256 divergirem). Novo `observability.run_replay`, que também confere o caminho do episódio contra o diretório do experimento.
- Três testes novos em `tests/test_lab_observability.py`. Não executados; só checagem de sintaxe. Sem mudança em reward, fitness, seleção ou schema.

## 2026-12-05 — F19-A: observabilidade do laboratório (escrito, não executado)

- Novo `lab/observability.py` com consultas somente leitura sobre experimentos gravados: observações por tick, entradas/saídas/ativações neurais (com resumo por camada), mudanças de pesos entre progenitores e descendentes, diferença camada a camada entre dois cérebros, proveniência (parâmetros, versão do código e do conhecimento), especificação de replay (seed, fase, revisão, sha256, reprodutibilidade) e relatório consolidado exportável.
- `ExperimentDashboard` ganhou métodos que delegam a esse módulo. `CoreService` ganhou oito métodos `experiments.*` (observations, neural_activity, weight_changes, brain_diff, provenance, replay_spec, report, export_report). Janelas de ticks aceitam `start_tick`, `end_tick` e `limit` (máximo 5.000); o export grava apenas em `exports/` do projeto.
- Caminhos de snapshot lidos do JSON são conferidos contra o diretório do experimento.
- `lab/metadata.py`: removida chave duplicada `hard_memory_limit_bytes` (mesmo valor).
- Testes novos em `tests/test_lab_observability.py` (fixture gravada à mão). **Não executados**; reservados à validação final. Única verificação feita: `py_compile` dos módulos alterados e `ast.parse` do teste (checagem de sintaxe, não de comportamento).
- Sem mudança em reward, fitness, penalidades, seleção ou schema.

## 2026-12-05 — benchmark multi-seed local (medição, sem alteração de código)

- Executado `python -m neural_link_game.lab.evolution_benchmark` com os padrões (seeds 11, 23, 37; 6 gerações; população 8; 160 passos; fase `reference-simple-route`; harness no `ranking_mode` padrão, pois não o parametriza). Duração ≈ 53 s, uma máquina.
- Progresso inicial médio dos neurais ≈ 0,264 contra ≈ 0,017 do controle aleatório; **taxa de sucesso 0 nos dois**; `completion_rate` 0 em todas as gerações das 3 seeds. Vereditos por seed: improving, improving, worsening.
- Melhor score por geração: seed 11 `104, -4, 18, -4, 46, 4`; seed 23 `124, -6, 24, 62, 32, 34`; seed 37 `32, 10, 18, 2, -10, 0`. Em todas as seeds o melhor score da geração 0 foi o mais alto e as gerações seguintes não o superaram: **não há melhora sustentada observada**. Amostra pequena e descritiva; não prova nem refuta aprendizagem, e não explica a causa (a hipótese de que o score da geração 0 inclui descobertas globais não foi testada).
- Comparação `ranking_mode="stable"` contra `"score"` **não foi feita**: exigiria parametrizar o harness, o que é escopo do F1.B e depende de decisão do usuário.

## 2026-12-05 — alcance real do MEM-06 (verificação estática)

- `memory_decision_policy` é forçado a `None` em `evolution/coordinator.py` (linhas ~123, ~374, ~676) e em `examples/run_a_to_b_population.py` (~326). O caminho de consulta escalonado (`_scheduled_collective_memory`) só é alcançado quando um chamador define uma política de memória explicitamente (uso direto de `EpisodeRunner`, legado e testes). Nas execuções populacionais e evolutivas atuais, a janela de 5 ticks **não tem efeito comportamental** e não há o que medir contra `interval=1` nelas. Nenhum código alterado.

## 2026-12-05 — MEM-06: escalonamento da consulta à memória coletiva (ligado por padrão)

- Nova opção `EpisodeRunner.collective_query_interval_ticks` (padrão **5**, por decisão do usuário; `1` restaura a consulta a cada tick). Dentro da janela, o resultado do mesmo contexto é reaproveitado; contexto novo ou janela vencida consultam de fato. Cache e contadores (`collective_query_stats`) por vida; configuração preservada por `reset()`; valor < 1 levanta `ValueError`. Contadores expostos em `lab/repository.py` (`collective_query`).
- **Muda o comportamento padrão:** a política de memória pode agir com um resultado de até 4 ticks. O efeito sobre o comportamento **não foi medido** (a auditoria pedia medir antes de adotar a janela); comparar com `interval=1` em benchmark multi-seed.
- Três testes novos em `tests/test_collective_flags.py`. Suíte completa local: 672 passed, 14 subtests passed em 12,64 s. Sem CI, JUnit/Kotlin ou aparelho.

## 2026-12-05 — medição sintética do custo por tick da fila de partilha (MEM-04)

- Micro-benchmark local (uma máquina, melhor de 3 rodadas, mapa `single_goal_400`, `EpisodeRunner` sem população): cálculo da observação ≈ 28,7 µs/tick com a decisão de publicação desligada, ≈ 29,2 µs ligada com fila vazia e ≈ 32,6 µs com fila cheia (32); enfileirar e decidir uma oportunidade ≈ 2,8 µs. Não inclui cérebro, chat nem SQLite, e não substitui medição em execução populacional real.

## 2026-12-05 — JUnit informativo no CI e medição sintética do MEM-05

- `.github/workflows/android-apk.yml`: novo passo `:app:testDebugUnitTest` com `continue-on-error`, mais upload dos relatórios, antes da publicação do APK. **Não validado**: sem SDK Android neste ambiente, o passo nunca foi executado; remover `continue-on-error` só após a primeira execução verde.
- Medição **sintética** (20.000 contextos, 40.000 mensagens, 200 contextos consultados pela vida; `tracemalloc`, uma máquina, uma rodada): carga antecipada ≈ 14.811 KiB e 20.000 contextos na sobreposição; sob demanda ≈ 132 KiB e 200 contextos. Latência total de 200 consultas sob demanda ≈ 0,52 s (≈ 2,6 ms por contexto novo, contra 0,31 s de uma carga única). Não representa dados reais de experimento.

## 2026-12-05 — validação local de MEM-04 e MEM-05

- Suíte Python completa executada localmente após as duas alterações: 669 testes e 14 subtests aprovados em 13,08 s (Python 3.12.3). Sem execução de CI, JUnit/Kotlin, aparelho ou benchmark. Medição de memória por vida e de custo por tick da fila de partilha continuam pendentes.

## 2026-12-05 — MEM-05: linha de base coletiva sob demanda, congelada no nascimento

- `CollectiveExperienceDeposit` passa a registrar lotes por arquivamento (`context_aggregate_batches`, criada com `IF NOT EXISTS`; bancos antigos continuam válidos, pois seus agregados contam como anteriores a qualquer cursor).
- Novo `baseline_context(map_id, context_signature, as_of=..., exclude_senders=...)`: agregado de um único contexto no cursor do nascimento (total atual menos lotes posteriores). `baseline(..., include_contexts=False)` devolve só eventos, `as_of` e `lazy_contexts`.
- `SemanticMemory.set_collective_baseline_provider()` busca cada contexto na primeira consulta e o soma uma única vez à sobreposição somente leitura.
- O executor populacional deixa de copiar o catálogo global para cada vida; o resultado é equivalente ao carregamento antecipado, sem dupla contagem com o chat vivo.
- Sem mudança em reward, fitness, penalidades ou seleção. Testes novos em `tests/test_experience_deposit.py`; `tests/test_integration_consolidation.py` ajustado ao baseline sob demanda. **Nada executado**, reservado à validação final.

## 2026-12-05 — MEM-04: expiração por idade e métricas da fila de partilha coletiva

- `EpisodeRunner.collective_publication_max_age_ticks` (padrão 256; `None` desativa): oportunidades pendentes mais antigas que o limite são descartadas antes da observação e da decisão neural, com o evento `collective_publication.expired`. O limite é preservado por `reset()`.
- Novas métricas por vida em `collective_publication_stats` e `collective_publication_report()`: enfileiradas, publicadas, retidas, expiradas, descartadas por estouro de fila (32), maior fila, espera acumulada, taxa de publicação e espera média.
- As métricas aparecem em `lab/repository.py` (`collective_publication`) e nos totais da população (`publication_queue_active_lives`).
- Sem mudança em reward, fitness, penalidades, seleção, schema ou `collective_communication_stats`.
- Três testes de regressão adicionados em `tests/test_collective_flags.py`. **Testes/builds não executados**, reservados à validação final.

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


## 2026-12-06 — Auditoria das sete menores coberturas dinâmicas

- Adicionados testes de borda para `curriculum/orchestrator.py`, `curriculum/dataset.py`, `evolution/topology.py`, `persistence/atomic_publish.py`, `domain/phase_validation.py`, `persistence/json_document.py` e `cooperation/codec.py`.
- Corrigida validação de `kind` e `schema_version` em `encode_document`: booleanos e floats deixam de ser aceitos como versões de schema; erros de tipo na decodificação passam a ser reportados como `PersistenceError`.
- Trabalho isolado na branch `audit/coverage-seven-2026-12-06`. Testes/CI ainda pendentes; percentuais não serão atualizados sem nova medição dinâmica.


## 2026-12-06 — Auditoria das sete coberturas integrada

- PR #18 integrado à `main` em `db8f9c9`.
- CI #621: 2.173 testes + 33 subtests aprovados em 58,95 s; CI #622 também passou na etapa Python com os testes de validação de objetivos.
- CI #623 passou na suíte instrumentada e na etapa de relatório de cobertura dos sete módulos.
- Workflow passou a medir cobertura de branches e linhas para os sete módulos, sem alterar a política de build Android.
- O defeito do envelope JSON foi corrigido; nenhuma mudança em reward, fitness, penalidades ou bancos de experimento.


## 2026-12-06 — Métrica de cobertura dos sete módulos

- CI #623: 2.175 testes e 33 subtests aprovados em 106,34 s.
- Cobertura combinada de linhas/branches: orchestrator 78%, dataset 100%, topology 95%, atomic_publish 100%, phase_validation 98%, json_document 100%, codec 98%; total dos sete arquivos 92%.
- PR #19 adiciona um teste de integração para o caminho multi-geração ainda pouco exercitado em `curriculum/orchestrator.py`; aguardando CI.
- Falha de compilação Kotlin do APK ficou fora do escopo e não foi investigada.


## 2026-12-06 — Complemento de cobertura do orquestrador

- PR #19 integrado à `main` em `c17f000`.
- Teste de integração cobre troca de fase entre gerações, scheduler, provider, rebind, preservação dos cérebros, metadados e checkpoints.
- CI #625 passou na etapa Python com cobertura instrumentada; percentual atualizado do orquestrador pendente de transcrição do log final.

## 2026-12-06 — Correção da auditoria independente: Módulo 4

- Promoções tardias de descobertas globais agora são identificadas quando a validação independente muda de falso para verdadeiro; o segundo observador não recebe classificação de descoberta nova nem bônus duplicado.
- A confirmação tardia reinicia a pressão exploratória e o executor populacional reconhece tanto eventos de promoção quanto recompensas aplicadas após o encerramento do autor.
- Recompensas pendentes expõem a identidade e o payload canônicos da descoberta; o log tardio registra a célula somente como diagnóstico, sem orientar indivíduos para B.
- Regressão integrada cobre duas fontes, pressão verde única, recompensa única ao primeiro observador e célula canônica preservada.
- Testes direcionados do módulo: 54 passaram; `compileall` e `git diff --check` passaram. O smoke populacional de 100 rodadas continua falhando com `sqlite3.OperationalError: database is locked` durante consolidação de memória, achado separado para o Módulo 5 (concorrência/persistência), não mascarado nesta correção.

## 2026-12-06 — Correção da auditoria independente: Módulo 5

- O executor A→B deixou de abrir `WorldKnowledgeMemory` sobre `heritage.sqlite3`, que permanecia em transação por rodada enquanto a consolidação populacional tentava `BEGIN IMMEDIATE` no mesmo arquivo. O banco mundial agora usa `world-knowledge.sqlite3`, mantendo `heritage.sqlite3` exclusivo para herança/consolidação.
- A mesclagem de `transition-evidence` durante herança agora normaliza tanto listas de consequências de evidência local quanto agregados em dicionário, evitando falha de batch ao consolidar vidas reais.
- O resumo registra explicitamente o banco mundial; os testes de setup e smoke foram atualizados para o contrato separado.
- Validação: 31 testes direcionados passaram, incluindo smoke de 3 indivíduos/100 rodadas; `compileall` e `git diff --check` passaram.
