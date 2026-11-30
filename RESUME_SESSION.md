# NeuralLinkGame: retomada de sessão

> **Regra inviolável (ler primeiro):** código e documentação não se misturam. Experimentos existem só em documentos; nada de experimento (IDs, perfis, configs, diretórios, comentários) entra em `src/`, `tests/`, `scripts/` ou `android/`. Verificar com `python scripts/check_code_docs_separation.py` antes de cada checkpoint.

**Atualizado em:** 2026-11-30 (CP-036)
**Branch autorizada:** main  
**Último commit verificado:** `10ff74aa8f535024fde396915b7c6ec77e403716` (`fix: import replay policy for research variant validation`).
**Sequência recente:** correções de metadados e testes; retenção configurável da memória de replay; análise estatística pareada; SBOM do ambiente de release; suporte à seleção explícita de arquivos externos; verificação de binários; teto operacional amostrado de memória; remoção de tudo que não é Android (CP-026). A branch `main` permanece autorizada.

## Estado real do roadmap

- Repositório: `Kyra2214/NeuralLinkGame`; roadmap oficial: `docs/ROADMAP.md`, fases 0 a 23.
- Fase 0: especificação documental concluída.
- Fases 1 a 19: implementação-base escrita em diferentes graus; integração e validação final permanecem pendentes. Fases 16 a 19 possuem subsistemas escritos/conectados, sem validação de execução.
- Fase 20: parcial. BodyProfile, corpo retangular experimental, RectangleCollider, ação diferencial, sensor de dimensões, adaptação da interface neural, snapshots schema 2 e colisões mistas estão escritos. SkillTransferRegistry avalia elegibilidade entre perfis, sem transferência automática de pesos/políticas. Novos corpos permanecem fora do escopo até validação dos fundamentos.
- Fase 21: parcial. Scanner JSON somente leitura, PhaseValidator, verificação estrutural SQLite, auditoria lógica da memória coletiva, backup ZIP com manifesto/SHA-256, snapshot SQLite consistente, limites configuráveis por arquivo/total e rejeição de symlinks, restauração conservadora, diário de execução e recuperação por checkpoint de fronteira foram implementados. Sweep-and-prune AABB, ExecutionBudget e BinaryArtifactVerifier com manifesto SHA-256 para arquivos binários selecionados estão escritos. `ExecutionBudget.max_memory_bytes` amostra RSS/Working Set antes e depois de cada tick e aborta a geração se o teto operacional for excedido; isso não é uma quota rígida do kernel. Benchmarks reais, quota rígida de RAM imposta pelo sistema operacional e migrações adicionais continuam pendentes.
- Fase 22: implementação integrada em código. Comunicação limitada/TTL, quadro de objetivos compartilhados com leases e commit na fronteira do tick, papéis one-hot, codec neural, lockstep de duas fases, mutação topológica, topologias heterogêneas, ObservationMask, replay/memória controlada, SkillTransferMatrixEvaluator, RoleSpecializationEvaluator e ResearchMatrixRunner estão escritos. ResearchMatrixRunner inclui análise pareada por seed com bootstrap 95% e permutação exata/Monte Carlo; sem correção múltipla e sem alegação causal. MemoryRetentionPolicy filtra consultas por idade, confiança e limite por contexto sem apagar histórico. Os parâmetros de distância máxima de estado do replay agora também são validados na configuração da variante. Especialização causal, consolidação/esquecimento físico, validação empírica da retenção e transferência efetiva dependem de experimentos/decisões. Nenhum experimento foi executado.
- Fase 23: implementação principal avançada. CLI `nlg`/`neural-link-game`, inicializador não destrutivo, entry points, quatro mapas demonstrativos, galeria CLI somente leitura, validação semântica de fases, NLGBundle com manifesto/SHA-256, snapshots SQLite de `knowledge/`, `generations/` e `checkpoints/`, importação sem sobrescrita, backup completo, migrações copy-on-write, restauração em nova pasta, licença MIT, brand SVG, guias e scripts SPDX/release foram adicionados.
- Pendências Fase 23: inventário de bibliotecas nativas por ABI Android; build do APK/AAB, gerar SBOM/checksums e preparar publicação após validação final. O SBOM possui modo `--include-installed` para inventariar as distribuições Python do venv isolado de build. Arquivos externos individuais podem ser selecionados via `--external-file NOME=CAMINHO` e mapeados para `knowledge/external/`; diretórios externos não são varridos automaticamente.
- Percentual global: não calculado. Há módulos parciais e nenhuma validação final.
- Primeira execução de testes (CP-009, 2026-11-28, Python 3.12, a pedido do usuário): 159 passaram após as correções listadas no CHANGELOG. Nenhum teste em Android/Termux foi reportado ainda; benchmarks e builds Gradle seguem pendentes.

## Checkpoints desta sessão (trabalho fora do GitHub: ZIP sequencial)

- CP-001 (2026-11-28): Fase 10, geometria dos raios (`RaySensor.trace`, `nearest_target`). ZIP: `NeuralLinkGame-CP001-fase10-sensor-debug.zip`. Testes reservados à validação final.

- CP-002 (2026-11-28): reconciliação das Fases 7 e 11 e `tests/test_neural_reference_calculations.py`. ZIP: `NeuralLinkGame-CP002-fase7-11-reconciliacao.zip`.
- CP-003 (2026-11-28): Fase 21, limite rígido de memória pelo SO (`core/hard_memory_limit.py`, `ExecutionBudget.hard_memory_limit_bytes`, `tests/test_hard_memory_limit.py`). ZIP: `NeuralLinkGame-CP003-fase21-limite-rigido-memoria.zip`.
- CP-004 (2026-11-28): Fase 23, inventário de bibliotecas nativas (`scripts/inventory_native_libraries.py`, `--native-inventory` no SBOM, `docs/NATIVE_LIBRARIES.md`, `tests/test_native_inventory.py`). ZIP: `NeuralLinkGame-CP004-fase23-inventario-nativo.zip`.
- CP-005 (2026-11-28): Fase 24 (Android) adicionada ao roadmap; ADR-012; `docs/ANDROID.md`; plataforma `android` nos medidores de memória. ZIP: `NeuralLinkGame-CP005-fase24-android-plano.zip`.
- CP-006 (2026-11-28): Fase 24, fronteira núcleo/UI (`scripts/check_core_boundaries.py`, `phase_codec` em `persistence`), fachada `service.CoreService` e testes. ZIP: `NeuralLinkGame-CP006-fase24-fachada-servico.zip`.
- CP-007 (2026-11-28): Fase 24, fronteira sem exceções e fachada com fases e bundles. ZIP: `NeuralLinkGame-CP007-fase24-fronteira-fachada.zip`. Única verificação feita: sintaxe (`ast.parse`) e `check_core_boundaries.py` (estático); nenhum teste executado.
- CP-009 (2026-11-28): correções da primeira execução da suíte, entregues como `nlg-cp009-correcoes.patch`.
- CP-014 (2026-11-28): benchmark de episódio completo (`lab/episode_benchmarks.py`). ZIP: `NeuralLinkGame-CP014-benchmark-episodio.zip`.
- CP-013 (2026-11-28): documentação atualizada com os resultados do Termux. ZIP: `NeuralLinkGame-CP013-docs.zip`.
- CP-012 (2026-11-28): física só visita candidatos do broadphase (ver CHANGELOG). ZIP: `NeuralLinkGame-CP012-fisica-broadphase.zip`.
- CP-011 (2026-11-28): inventário de bibliotecas nativas reconhece `sys.platform == "android"`. ZIP: `NeuralLinkGame-CP011-inventario-android.zip`.
- CP-010 (2026-11-28): compatibilidade Termux/Android (`os.link` ausente no Python 3.14.10 do Termux) via `persistence/atomic_publish.py`. ZIP: `NeuralLinkGame-CP010-termux-os-link.zip`.
- CP-015 (2026-11-29): decisão D9 aprovada e aplicada (branch `feature/consolidacao-pre-exp005`): `evolution/repetition.py`, ajustes em `evolution/planning.py` (neutra zera a sequência; laço invalida exploração do desconhecido), `tests/test_repetition.py`, `tests/test_contextual_planning.py`, `docs/CONTEXTUAL_PLANNING.md`, plano e CHANGELOG. ZIP: `NeuralLinkGame-CP015-d9-repeticao.zip` (projeto completo). Verificação feita: `ast.parse` e `check_core_boundaries.py`; testes reservados à validação final.
- CP-016 (2026-11-29): pacote 1 (perfil EXP-005); **removido no CP-019** por decisão do usuário.
- CP-018 (2026-11-29): pacote 2 (D10): `penalty_regime` em `engine/episode.py`, `--penalty-regime` e mensagens por regime em `examples/run_a_to_b_population.py`, `tests/test_penalty_regime.py`. ZIP: `NeuralLinkGame-CP018-pacote2-penalty-regime.zip`. Verificação: `ast.parse`; testes reservados. (CP-017: documentação de isolamento do EXP-005.)
- CP-019 (2026-11-29): EXP-003/004/005 são só documentais: removidos do código o perfil EXP-005, `configs/`, `--profile`/`--dry-run-config`, ID/diretórios fixos de EXP-003 e comentários que os citam. ZIP: `NeuralLinkGame-CP019-sem-experimentos-no-codigo.zip`. Verificação: `ast.parse`.
- CP-020 (2026-11-29): regra inviolável código × documentação: `scripts/check_code_docs_separation.py`, `tests/test_code_docs_separation.py`, regra em `docs/ARCHITECTURE.md`, README e RESUME; EXP-002 removido do executor; fixtures `exp-1` renomeadas. ZIP: `NeuralLinkGame-CP020-regra-codigo-documentos.zip`. Verificação: `ast.parse`, os dois verificadores estáticos; testes reservados.
- CP-026 (2026-11-30): foco exclusivo em Android: removidos editor, visualizadores e painel de janela do núcleo; release passa a exigir APK/AAB + SBOM; docs e registros limpos. Verificação (Python 3.12, sem pytest; adaptador próprio): `check_core_boundaries.py` e `check_code_docs_separation.py` passam; suíte 283 ok, 6 falhas: 5 por fixtures pytest não suportadas pelo adaptador (`monkeypatch`, `parametrize`) e 1 anterior a este CP (`test_contextual_planning::test_replanning_is_allowed_mid_window_and_does_not_itself_penalize`, falha também no commit original).
- CP-036 (2026-11-30): visão ao vivo (rodada a rodada): `EvolutionCoordinator` dividido em `begin_generation`/`create_runner`/`complete_generation`; `service/live_run.py`; `experiments.live_step`/`live_frame`/`live_abort`; memória coletiva ligada no serviço (descobertas passam a pontuar; sem replay de ações); chat filtrado; tela `ui/LiveScreen.kt` (mapa, trilhas, encontrados, ▶/⏸/Passo/velocidades, chat). `tests/test_live_run.py` e contrato. Suíte completa passou (Python 3.13); Kotlin não compilado. ZIP: `NeuralLinkGame-CP036-visao-ao-vivo.zip`.
- CP-035 (2026-11-30): editor de fases por grade (menu de tamanho 10/20/50/100/400/personalizado, A, B, parede/obstáculo/perigo, retângulo livre, zoom, desfazer); núcleo `service/grid_phase.py` + `phases.create_from_grid`; `tests/test_grid_phase.py` e contrato. Kotlin não compilado. ZIP: `NeuralLinkGame-CP035-editor-grade.zip`.
- CP-034 (2026-11-30): melhoria da interface Compose (tema da marca claro/escuro, gráficos com eixos, fases/experimentos/laboratório refeitos, acessibilidade, estado na rotação); fachada inalterada; `tests/test_android_ui_contract.py` +3. Não compilada. Verificação: contrato (7 ok) e verificadores estáticos. ZIP: `NeuralLinkGame-CP034-interface-melhorias.zip`.
- CP-033 (2026-11-30): interface Compose (fases, experimentos, laboratório) sobre a `CoreBridge`; `tests/test_android_ui_contract.py`. Não compilada nem executada. Pendente: visualizador de episódio (exige método novo na fachada), editor por toque, seletor de arquivos, serviço em primeiro plano.
- CP-032 (2026-11-30): pacote 9: `docs/CONSOLIDACAO-PRE-EXP005.md` (decisões × código × testes, riscos, pendências). Só documentação.
- CP-031 (2026-11-30): pacote 8 concluído em código: itens 4, 7 e 8 adicionados a `tests/test_integration_consolidation.py`. Verificação: `ast.parse` e verificadores estáticos; testes NÃO executados.
- CP-030 (2026-11-30): pacote 8 parcial: `tests/test_integration_consolidation.py` (itens 1, 2, 3, 5, 6, 9, 10 da matriz e smoke). Verificação: `ast.parse` e verificadores estáticos; testes NÃO executados. Pendentes: itens 4, 7, 8.
- CP-029 (2026-11-30): pacote 7 (observabilidade individual): origem das células conhecidas, `individual_diagnostics()`, `tests/test_individual_diagnostics.py`. Verificação: suíte 312 ok, 2 puladas, 1 falha anterior; smoke do executor.
- CP-028 (2026-11-30): pacote 6 (D8–D9): `engine/individual_planning.py`, saída `plan_mode`, ligação ao `EpisodeRunner`, `--contextual-planning`, `tests/test_individual_planning.py`. Verificação: suíte 308 ok, 2 puladas, 1 falha anterior; smoke do executor (legacy e 2+X) com 3–5 indivíduos.
- CP-027 (2026-11-30): remoção das menções a outras plataformas em docs, comentários e mensagens; restam só Android (app) e Termux (validação do núcleo). Verificação: verificadores estáticos e suíte (ver abaixo).
- CP-025 (2026-11-30): pacote 5 parte 3 (D4 overlay somente leitura), `tests/test_collective_overlay.py`. ZIP: `NeuralLinkGame-CP025-pacote5c-overlay.zip`. Verificação: `ast.parse`, verificadores estáticos; testes reservados.
- CP-024 (2026-11-30): pacote 5 parte 2 (D2 depósito durável, D3 ciclo arquivar→processar→limpar e linha de base no nascimento), `tests/test_experience_deposit.py`. ZIP: `NeuralLinkGame-CP024-pacote5b-deposito-duravel.zip`. Verificação: `ast.parse`, verificadores estáticos; testes reservados.
- CP-023 (2026-11-30): pacote 5 parte 1 (D1 flags de publicação/recebimento; D5 filtro contextual), `tests/test_collective_flags.py`. ZIP: `NeuralLinkGame-CP023-pacote5a-flags-coletivas.zip`. Verificação: `ast.parse`, verificadores estáticos; testes reservados.
- CP-022 (2026-11-29): pacote 4 (D7): decisão enriquecida sobre ofertas espaciais (5 entradas, escolha sobre a oferta em vista), `--enriched-chat-decision`, testes em `tests/test_individual_map.py`. ZIP: `NeuralLinkGame-CP022-pacote4-chat-enriquecido.zip`. Verificação: `ast.parse`, verificadores estáticos; testes reservados.
- CP-021 (2026-11-29): pacote 3 (D6): `engine/individual_map.py`, sensor de mapa individual (20 entradas) no `EpisodeRunner`, `--individual-map-sensor`, correção da perda de `spatial_chat_decision_enabled` em `reset()`, `docs/INDIVIDUAL_MAP_SENSOR.md`, `tests/test_individual_map.py`. ZIP: `NeuralLinkGame-CP021-pacote3-mapa-individual.zip`. Verificação: `ast.parse`, os dois verificadores estáticos; testes reservados.
- CP-008 (2026-11-28): Fase 24, projeto Gradle em `android/` (Chaquopy 17.0.0, Python 3.13, `CoreBridge`, `service/android_entry.py`). ZIP: `NeuralLinkGame-CP008-fase24-gradle.zip`. Não compilado: sem Android SDK/Gradle neste ambiente.

## Últimos submódulos publicados

- Último commit verificado nesta atualização: `10ff74aa8f535024fde396915b7c6ec77e403716`. A sequência inclui a validação das configurações de replay nas variantes de pesquisa, o teto operacional de memória por tick, o verificador binário, a retenção não destrutiva e a análise estatística pareada.
- Fase 23: distribuição, inicialização, CLI, exemplos, galeria/validação, pacote portátil, backup/migração, identidade visual ampliada, documentação, SBOM SPDX com inventário opcional do ambiente Python e manifesto de release que exige pacote Android/SBOM.
- Arquivos centrais adicionados/modificados:
  - `src/neural_link_game/persistence/binary_integrity.py`
  - `src/neural_link_game/distribution/portable.py`
  - `src/neural_link_game/distribution/project.py`
  - `src/neural_link_game/distribution/update.py`
  - `src/neural_link_game/persistence/backup.py`
  - `src/neural_link_game/persistence/phase_gallery.py`
  - `src/neural_link_game/__main__.py`, `src/neural_link_game/examples/__main__.py`
  - `src/neural_link_game/assets/brand.svg`, `pyproject.toml`
  - `scripts/create_sbom.py`, `scripts/create_release_manifest.py`
  - `docs/BRAND.md`, `docs/EXAMPLE_PHASES.md`, `docs/USER_GUIDE.md`, `docs/EXTENDING.md`, `docs/DISTRIBUTION.md`, `docs/DEPENDENCIES.md`
  - `LICENSE`, `README.md`, `CHANGELOG.md`, `docs/ROADMAP.md`
- Testes escritos para inicialização, galeria, validação dos exemplos, pacotes portáteis, snapshots SQLite, backup/restauração, migrações e SBOM. Não executar nesta etapa.

## Próxima ação

**Novo requisito do usuário:** a rede neural será usada no Android. Decisão: núcleo Python + interface Kotlin/Compose (ADR-012). Fachada v1 e projeto Gradle escritos (CP-006 a CP-008), sem build. Próximo submódulo: interface Compose (biblioteca de fases, visualizador de episódio e de população, painel do laboratório) sobre a `CoreBridge`; o primeiro build (wrapper, versões do catálogo, Chaquopy 17.2) depende de ambiente com Android SDK e Gradle e fica registrado como bloqueio.

0. Itens `[ ]` restantes no roadmap: apenas a verificação de habilidades antigas em fases combinadas (Fase 17), que depende da validação final. Seguir com pendências parciais executáveis (itens 1 a 4 abaixo).

Continuar a Fase 23 na ordem do roadmap:
1. Fase 21: quota rígida implementada (CP-003); pendem validação em aparelho Android e migrações adicionais justificadas por fixtures legadas.
2. Inventário nativo: ferramenta pronta (CP-004); executar por ABI Android e confirmar licenças na release.
3. Avançar as pendências de consolidação/esquecimento auditável da Fase 22, especialização causal e transferência efetiva somente com protocolo/fixtures apropriados.
4. Concluir as pendências de implementação das Fases 20 a 23, sem antecipar testes/builds/benchmarks.
5. Atualizar roadmap, changelog e retomada após cada submódulo.
6. Após a construção integral, executar a validação final e então as duas auditorias em partes separadas.
7. Aplicar refinamentos e correções encontrados nas auditorias; só então preparar/publicar os artefatos de release.

## Regras permanentes de desenvolvimento

- Trabalhar somente na branch `main`; não fazer force push nem sobrescrever trabalho.
- Seguir a ordem do roadmap e continuar após cada submódulo/commit.
- Atualizar roadmap, changelog e retomada a cada submódulo.
- Não executar testes, builds ou benchmarks antes da validação final.
- Não declarar funcionamento validado sem execução comprovada.
- Preservar fases, experimentos, snapshots, descobertas e dados.
- Migrações devem ser explícitas, conservadoras e não destrutivas.
- Não remover dados de usuário durante instalação, importação ou atualização.

## Pré-EXP-005 (plano de consolidação): estado

- Pacote 2 (D10) concluído (CP-018); pacote 1 (D11) descartado (CP-019); D9 concluída como módulo isolado (CP-015). Pacotes 3 (D6, CP-021) e 4 (D7, CP-022) concluídos. Pacote 5: D1/D5 (CP-023), D2/D3 (CP-024), D4 (CP-025). Pacote 5 concluído em código (CP-025). Pacotes 6 (CP-028), 7 (CP-029), 8 (CP-030/031) e 9 (CP-032) concluídos em código/documentação. Pacote 8 concluído em código (CP-030/031). Pacote 9 concluído (CP-032). Consolidação pré-EXP-005 toda escrita; falta apenas a validação final com execução real da suíte (ver `docs/CONSOLIDACAO-PRE-EXP005.md`, seção 4). Testes novos (`test_repetition.py`, 3 casos em `test_contextual_planning.py`, `test_penalty_regime.py`) reservados à validação final.
