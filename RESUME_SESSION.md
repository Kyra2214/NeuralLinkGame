# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** main  
**Último commit verificado:** `10ff74aa8f535024fde396915b7c6ec77e403716` (`fix: import replay policy for research variant validation`).
**Sequência recente:** correções de metadados e testes; retenção configurável da memória de replay; análise estatística pareada; SBOM do ambiente de release; suporte à seleção explícita de arquivos externos; verificação de binários; teto operacional amostrado de memória; refinamento do tema ttk e ícone PNG embutido nas janelas Tk. A branch `main` permanece autorizada.

## Estado real do roadmap

- Repositório: `Kyra2214/NeuralLinkGame`; roadmap oficial: `docs/ROADMAP.md`, fases 0 a 23.
- Fase 0: especificação documental concluída.
- Fases 1 a 19: implementação-base escrita em diferentes graus; integração e validação final permanecem pendentes. Fases 16 a 19 possuem subsistemas escritos/conectados, sem validação de execução.
- Fase 20: parcial. BodyProfile, corpo retangular experimental, RectangleCollider, ação diferencial, sensor de dimensões, adaptação da interface neural, snapshots schema 2 e colisões mistas estão escritos. SkillTransferRegistry avalia elegibilidade entre perfis, sem transferência automática de pesos/políticas. Novos corpos permanecem fora do escopo até validação dos fundamentos.
- Fase 21: parcial. Scanner JSON somente leitura, PhaseValidator, verificação estrutural SQLite, auditoria lógica da memória coletiva, backup ZIP com manifesto/SHA-256, snapshot SQLite consistente, limites configuráveis por arquivo/total e rejeição de symlinks, restauração conservadora, diário de execução e recuperação por checkpoint de fronteira foram implementados. Sweep-and-prune AABB, ExecutionBudget e BinaryArtifactVerifier com manifesto SHA-256 para arquivos binários selecionados estão escritos. `ExecutionBudget.max_memory_bytes` amostra RSS/Working Set antes e depois de cada tick e aborta a geração se o teto operacional for excedido; isso não é uma quota rígida do kernel. Benchmarks reais, quota rígida de RAM imposta pelo sistema operacional e migrações adicionais continuam pendentes.
- Fase 22: implementação integrada em código. Comunicação limitada/TTL, quadro de objetivos compartilhados com leases e commit na fronteira do tick, papéis one-hot, codec neural, lockstep de duas fases, mutação topológica, topologias heterogêneas, ObservationMask, replay/memória controlada, SkillTransferMatrixEvaluator, RoleSpecializationEvaluator e ResearchMatrixRunner estão escritos. ResearchMatrixRunner inclui análise pareada por seed com bootstrap 95% e permutação exata/Monte Carlo; sem correção múltipla e sem alegação causal. MemoryRetentionPolicy filtra consultas por idade, confiança e limite por contexto sem apagar histórico. Os parâmetros de distância máxima de estado do replay agora também são validados na configuração da variante. Especialização causal, consolidação/esquecimento físico, validação empírica da retenção e transferência efetiva dependem de experimentos/decisões. Nenhum experimento foi executado.
- Fase 23: implementação principal avançada. CLI `nlg`/`neural-link-game`, inicializador não destrutivo, entry points, quatro mapas demonstrativos, galeria visual/CLI somente leitura, validação semântica de fases, NLGBundle com manifesto/SHA-256, snapshots SQLite de `knowledge/`, `generations/` e `checkpoints/`, importação sem sobrescrita, backup completo, migrações copy-on-write, restauração em nova pasta, licença MIT, brand SVG, guias e scripts SPDX/release foram adicionados.
- Pendências Fase 23: inventário de bibliotecas nativas por plataforma; build wheel/sdist, gerar SBOM/checksums e preparar publicação após validação final. O SBOM possui modo `--include-installed` para inventariar as distribuições Python do venv isolado de build. Arquivos externos individuais podem ser selecionados via `--external-file NOME=CAMINHO` e mapeados para `knowledge/external/`; diretórios externos não são varridos automaticamente. A identidade visual está centralizada no adaptador de janelas Tk, inclui widgets ttk secundários e aplica ícone PNG 32×32 embutido sem dependências externas.
- Percentual global: não calculado. Há módulos parciais e nenhuma validação final.
- Primeira execução de testes (CP-009, 2026-11-28, Python 3.12, a pedido do usuário): 159 passaram após as correções listadas no CHANGELOG. Nenhum teste em Android/Termux foi reportado ainda; benchmarks e builds Gradle seguem pendentes.

## Checkpoints desta sessão (trabalho fora do GitHub: ZIP sequencial)

- CP-001 (2026-11-28): Fase 10, visualização de sensores em depuração (`rendering/sensor_debug.py`, `RaySensor.trace`, `nearest_target`, tecla S nos visualizadores, `tests/test_sensor_debug.py`). ZIP: `NeuralLinkGame-CP001-fase10-sensor-debug.zip`. Testes reservados à validação final.

- CP-002 (2026-11-28): reconciliação das Fases 7 e 11 e `tests/test_neural_reference_calculations.py`. ZIP: `NeuralLinkGame-CP002-fase7-11-reconciliacao.zip`.
- CP-003 (2026-11-28): Fase 21, limite rígido de memória pelo SO (`core/hard_memory_limit.py`, `ExecutionBudget.hard_memory_limit_bytes`, `tests/test_hard_memory_limit.py`). ZIP: `NeuralLinkGame-CP003-fase21-limite-rigido-memoria.zip`.
- CP-004 (2026-11-28): Fase 23, inventário de bibliotecas nativas (`scripts/inventory_native_libraries.py`, `--native-inventory` no SBOM, `docs/NATIVE_LIBRARIES.md`, `tests/test_native_inventory.py`). ZIP: `NeuralLinkGame-CP004-fase23-inventario-nativo.zip`.
- CP-005 (2026-11-28): Fase 24 (Android) adicionada ao roadmap; ADR-012; `docs/ANDROID.md`; plataforma `android` nos medidores de memória. ZIP: `NeuralLinkGame-CP005-fase24-android-plano.zip`.
- CP-006 (2026-11-28): Fase 24, fronteira núcleo/UI (`scripts/check_core_boundaries.py`, `phase_codec` em `persistence`), fachada `service.CoreService` e testes. ZIP: `NeuralLinkGame-CP006-fase24-fachada-servico.zip`.
- CP-007 (2026-11-28): Fase 24, fronteira sem exceções (`WorldApplication` → `rendering/application.py`; benchmark do renderer → `rendering/benchmarks.py`; `lab` sem reexport do painel Tk) e fachada com fases e bundles. ZIP: `NeuralLinkGame-CP007-fase24-fronteira-fachada.zip`. Única verificação feita: sintaxe (`ast.parse`) e `check_core_boundaries.py` (estático); nenhum teste executado.
- CP-009 (2026-11-28): correções da primeira execução da suíte, entregues como `nlg-cp009-correcoes.patch`.
- CP-014 (2026-11-28): benchmark de episódio completo (`lab/episode_benchmarks.py`). ZIP: `NeuralLinkGame-CP014-benchmark-episodio.zip`.
- CP-013 (2026-11-28): documentação atualizada com os resultados do Termux. ZIP: `NeuralLinkGame-CP013-docs.zip`.
- CP-012 (2026-11-28): física só visita candidatos do broadphase (ver CHANGELOG). ZIP: `NeuralLinkGame-CP012-fisica-broadphase.zip`.
- CP-011 (2026-11-28): inventário de bibliotecas nativas reconhece `sys.platform == "android"`. ZIP: `NeuralLinkGame-CP011-inventario-android.zip`.
- CP-010 (2026-11-28): compatibilidade Termux/Android (`os.link` ausente no Python 3.14.10 do Termux) via `persistence/atomic_publish.py`. ZIP: `NeuralLinkGame-CP010-termux-os-link.zip`.
- CP-008 (2026-11-28): Fase 24, projeto Gradle em `android/` (Chaquopy 17.0.0, Python 3.13, `CoreBridge`, `service/android_entry.py`). ZIP: `NeuralLinkGame-CP008-fase24-gradle.zip`. Não compilado: sem Android SDK/Gradle neste ambiente.

## Últimos submódulos publicados

- Último commit verificado nesta atualização: `10ff74aa8f535024fde396915b7c6ec77e403716`. A sequência inclui a validação das configurações de replay nas variantes de pesquisa, o teto operacional de memória por tick, o verificador binário, a retenção não destrutiva e a análise estatística pareada.
- Fase 23: distribuição, inicialização, CLI, exemplos, galeria/validação, pacote portátil, backup/migração, identidade visual ampliada, documentação, SBOM SPDX com inventário opcional do ambiente Python e manifesto de release que exige wheel/sdist/SBOM.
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
1. Fase 21: quota rígida implementada (CP-003); pendem validação em Linux/Windows e migrações adicionais justificadas por fixtures legadas.
2. Inventário nativo: ferramenta pronta (CP-004); executar por plataforma, listar bibliotecas em macOS e confirmar licenças na release.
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
