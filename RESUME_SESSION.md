# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** main  
**Último commit de implementação verificado:** `234022f3948e776841097ec3de629d5511f6e267` (`test: cover randomized causal role intervention design`). Commits posteriores atualizam documentação e retomada.
**Sequência recente:** correções de metadados e testes; retenção configurável da memória de replay; análise estatística pareada; SBOM do ambiente de release; suporte à seleção explícita de arquivos externos; verificação de binários; teto operacional amostrado de memória; refinamento do tema ttk e ícone PNG embutido nas janelas Tk. A branch `main` permanece autorizada.

## Estado real do roadmap

- Repositório: `Kyra2214/NeuralLinkGame`; roadmap oficial: `docs/ROADMAP.md`, fases 0 a 23.
- Fase 0: especificação documental concluída.
- Fases 1 a 19: implementação-base escrita em diferentes graus; integração e validação final permanecem pendentes. Fases 16 a 19 possuem subsistemas escritos/conectados, sem validação de execução.
- Fase 20: parcial. BodyProfile, corpo retangular experimental, RectangleCollider, ação diferencial, sensor de dimensões, adaptação da interface neural, snapshots schema 2 e colisões mistas estão escritos. SkillTransferRegistry avalia elegibilidade entre perfis, sem transferência automática de pesos/políticas. Novos corpos permanecem fora do escopo até validação dos fundamentos.
- Fase 21: parcial. Scanner JSON somente leitura, PhaseValidator, verificação estrutural SQLite, auditoria lógica da memória coletiva, backup ZIP com manifesto/SHA-256, snapshot SQLite consistente, limites configuráveis por arquivo/total e rejeição de symlinks, restauração conservadora, diário de execução e recuperação por checkpoint de fronteira foram implementados. Sweep-and-prune AABB, ExecutionBudget e BinaryArtifactVerifier com manifesto SHA-256 para arquivos binários selecionados estão escritos. `ExecutionBudget.max_memory_bytes` amostra RSS/Working Set antes e depois de cada tick, aborta a geração se o teto operacional for excedido e persiste/restaura a configuração nos checkpoints; isso não é uma quota rígida do kernel. Benchmarks reais, quota rígida de RAM imposta pelo sistema operacional e migrações adicionais continuam pendentes.
- Fase 22: implementação integrada em código. Comunicação limitada/TTL, quadro de objetivos compartilhados com leases e commit na fronteira do tick, papéis one-hot fixos ou randomizados por seed, codec neural, lockstep de duas fases, mutação topológica, topologias heterogêneas, ObservationMask, replay/memória controlada, SkillTransferMatrixEvaluator, RoleSpecializationEvaluator e ResearchMatrixRunner estão escritos. ResearchMatrixRunner inclui análise pareada por seed com bootstrap 95% e permutação exata/Monte Carlo; sem correção múltipla e sem alegação causal. MemoryRetentionPolicy filtra consultas por idade, confiança e limite por contexto e consolida duplicatas exatas de forma virtual, preservando IDs de origem até a decisão de replay sem apagar histórico. Os parâmetros de distância máxima de estado do replay agora também são validados na configuração da variante. O desenho causal de especialização por papéis é validado antes da execução, com atribuição balanceada randomizada por seed e demais configurações equivalentes; a atribuição efetiva é registrada por seed. Resultado causal, validação empírica da retenção/consolidação e transferência efetiva dependem de experimentos. O esquecimento é lógico, sem exclusão física dos dados. Nenhum experimento foi executado.
- Fase 23: implementação principal avançada, incluindo workflow manual de release com publicação opt-in. CLI `nlg`/`neural-link-game`, inicializador não destrutivo, entry points, quatro mapas demonstrativos, galeria visual/CLI somente leitura, validação semântica de fases, NLGBundle com manifesto/SHA-256, snapshots SQLite de `knowledge/`, `generations/` e `checkpoints/`, importação sem sobrescrita, backup completo, migrações copy-on-write, restauração em nova pasta, licença MIT, brand SVG, ícone PNG embutido, guias e scripts SPDX/release foram adicionados.
- Pendências Fase 23: revisão manual de identidade/licenças dos componentes nativos detectados; build wheel/sdist, gerar SBOM/checksums e preparar publicação após validação final. O SBOM possui modos `--include-installed` e `--include-platform` para inventariar as distribuições Python do venv e o SO/arquitetura/versões/bibliotecas nativas detectáveis. O manifesto de release exige wheel, sdist e SBOM SPDX-2.3 contendo inventário de plataforma e ambiente Python instalado. Arquivos externos individuais podem ser selecionados via `--external-file NOME=CAMINHO` e mapeados para `knowledge/external/`; diretórios externos não são varridos automaticamente. A identidade visual está centralizada no adaptador de janelas Tk, inclui widgets ttk secundários e aplica ícone PNG 32×32 embutido sem dependências externas.
- Percentual global: não calculado. Há módulos parciais e nenhuma validação final.
- Testes foram adicionados para novos módulos, mas nenhum teste, build ou benchmark foi executado. Permanecem reservados à validação final.

## Últimos submódulos publicados

- Último commit de implementação: `f6de89861e452f2b015af1acb2e595305a9c4fcb`. A sequência inclui a validação das configurações de replay nas variantes de pesquisa, o teto operacional de memória por tick, o verificador binário, a retenção não destrutiva, a análise estatística pareada e a geração/validação de SBOM com inventário de plataforma.
- Fase 23: distribuição, inicialização, CLI, exemplos, galeria/validação, pacote portátil, backup/migração, identidade visual ampliada, documentação, SBOM SPDX com inventário opcional do ambiente Python e plataforma, e manifesto de release que exige wheel/sdist/SBOM completo.
- Arquivos centrais adicionados/modificados:
  - `.github/workflows/release.yml`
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
- Testes escritos para inicialização, galeria, validação dos exemplos, pacotes portáteis, snapshots SQLite, backup/restauração, migrações, SBOM/plataforma, verificação binária, limite de memória, retenção e estatística pareada. Não executar nesta etapa.

## Próxima ação

Continuar as pendências das Fases 20 a 23 na ordem oficial do roadmap:
1. Continuar as pendências de robustez da Fase 21, especialmente estudar quota rígida de memória por plataforma e migrações adicionais justificadas por fixtures legadas.
2. Confirmar manualmente identidade/licenças das bibliotecas nativas detectadas e cobrir avisos por distribuição; revisar o workflow manual de release sem executá-lo antes da validação final.
3. Validar empiricamente retenção/consolidação e executar protocolos de especialização causal com seeds pareados somente na etapa final; avaliar transferência efetiva apenas com evidências e compatibilidade de interface.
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
