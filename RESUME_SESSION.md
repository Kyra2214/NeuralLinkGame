# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** main  
**Último checkpoint anterior:** 4719ef0e632129f7b49ed9caa2e689590d9a49db
**Estado retomado em:** 2026-11-28, após commits de tema, SBOM e documentação.

## Estado real do roadmap

- Repositório: `Kyra2214/NeuralLinkGame`; roadmap oficial: `docs/ROADMAP.md`, fases 0 a 23.
- Fase 0: especificação documental concluída.
- Fases 1 a 19: implementação-base escrita em diferentes graus; integração e validação final permanecem pendentes. Fases 16 a 19 possuem subsistemas escritos/conectados, sem validação de execução.
- Fase 20: parcial. BodyProfile, corpo retangular experimental, RectangleCollider, ação diferencial, sensor de dimensões, adaptação da interface neural, snapshots schema 2 e colisões mistas estão escritos. SkillTransferRegistry avalia elegibilidade entre perfis, sem transferência automática de pesos/políticas. Novos corpos permanecem fora do escopo até validação dos fundamentos.
- Fase 21: parcial. Scanner JSON somente leitura, PhaseValidator, verificação estrutural SQLite, auditoria lógica da memória coletiva, backup ZIP com manifesto/SHA-256, snapshot SQLite consistente, limites configuráveis por arquivo/total e rejeição de symlinks, restauração conservadora, diário de execução e recuperação por checkpoint de fronteira foram implementados. Sweep-and-prune AABB e ExecutionBudget estão escritos. Benchmarks reais, limite rígido de RAM, migrações adicionais e verificação de binários continuam pendentes.
- Fase 22: implementação integrada em código. Comunicação limitada/TTL, quadro de objetivos compartilhados com leases e commit na fronteira do tick, papéis one-hot, codec neural, lockstep de duas fases, mutação topológica, topologias heterogêneas, ObservationMask, replay/memória controlada, SkillTransferMatrixEvaluator, RoleSpecializationEvaluator e ResearchMatrixRunner estão escritos. Especialização causal, retenção, significância estatística e transferência efetiva dependem de experimentos. Nenhum experimento foi executado.
- Fase 23: implementação principal avançada. CLI `nlg`/`neural-link-game`, inicializador não destrutivo, entry points, quatro mapas demonstrativos, galeria visual/CLI somente leitura, validação semântica de fases, NLGBundle com manifesto/SHA-256, snapshots SQLite de `knowledge/`, `generations/` e `checkpoints/`, importação sem sobrescrita, backup completo, migrações copy-on-write, restauração em nova pasta, licença MIT, brand SVG, guias e scripts SPDX/release foram adicionados.
- Pendências Fase 23: inventário transitivo de dependências por ambiente/plataforma; build wheel/sdist, gerar SBOM/checksums e preparar publicação após validação final. Bases configuradas fora das áreas de dados suportadas precisam de seleção/exportação explícita. A identidade visual base está centralizada no adaptador de janelas Tk e aplicada ao editor/laboratório/galeria; refinamento de widgets secundários continua aberto.
- Percentual global: não calculado. Há módulos parciais e nenhuma validação final.
- Testes foram adicionados para novos módulos, mas nenhum teste, build ou benchmark foi executado. Permanecem reservados à validação final.

## Últimos submódulos publicados

- Último commit do checkpoint inicial: `4719ef0e632129f7b49ed9caa2e689590d9a49db`; commits subsequentes avançaram tema, SBOM e documentação.
- Fase 23: distribuição, inicialização, CLI, exemplos, galeria/validação, pacote portátil, backup/migração, identidade visual, documentação e inventário SPDX.
- Arquivos centrais adicionados/modificados:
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
2. Fechar documentação e política de compatibilidade do bundle, incluindo limites de áreas externas configuradas.
3. Refinar widgets secundários e ícones sem substituir funcionalidades existentes.
4. Concluir a implementação restante da Fase 23 e registrar o estado final no roadmap/changelog/retomada.
5. Após a construção integral, executar a validação final e então as duas auditorias em partes separadas.
6. Aplicar refinamentos e correções encontrados nas auditorias; só então preparar/publicar os artefatos de release.

## Regras permanentes de desenvolvimento

- Trabalhar somente na branch `main`; não fazer force push nem sobrescrever trabalho.
- Seguir a ordem do roadmap e continuar após cada submódulo/commit.
- Atualizar roadmap, changelog e retomada a cada submódulo.
- Não executar testes, builds ou benchmarks antes da validação final.
- Não declarar funcionamento validado sem execução comprovada.
- Preservar fases, experimentos, snapshots, descobertas e dados.
- Migrações devem ser explícitas, conservadoras e não destrutivas.
- Não remover dados de usuário durante instalação, importação ou atualização.
