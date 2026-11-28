# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** main  
**Último commit documentado:** `1ed973595ab34a30df9d4be9b92ce0733d398909` (`docs: record embedded application icon`).
**Sequência recente:** correções de metadados e testes; retenção configurável da memória de replay; análise estatística pareada; SBOM do ambiente de release; suporte à seleção explícita de arquivos externos; refinamento do tema ttk; aplicação do ícone PNG embutido às janelas Tk; atualização da documentação. A branch `main` permanece autorizada.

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
- Testes foram adicionados para novos módulos, mas nenhum teste, build ou benchmark foi executado. Permanecem reservados à validação final.

## Últimos submódulos publicados

- Último commit verificado nesta atualização: `1ed973595ab34a30df9d4be9b92ce0733d398909` (`docs: record embedded application icon`). Os commits imediatamente anteriores registram a aplicação do ícone nas janelas, atualização da documentação visual, correção de bloco de teste duplicado e persistência dos parâmetros de retenção.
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

Continuar a Fase 23 na ordem do roadmap:
1. Revisar o inventário de dependências e a cobertura do SBOM para ambientes de release.
2. Continuar as pendências de robustez da Fase 21, em especial avaliar a necessidade de migrações adicionais com fixtures reais e documentar a limitação da quota rígida de RAM.
3. Concluir o inventário de bibliotecas nativas por plataforma e revisar a cobertura do SBOM.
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
