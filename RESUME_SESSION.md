# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** main  
**Último checkpoint publicado:** 0037e780176459b5c6fbd51034cc67fb8ef677e1

## Estado real do roadmap

- Repositório: `Kyra2214/NeuralLinkGame`; roadmap oficial: `docs/ROADMAP.md`, fases 0 a 23.
- Fase 0: especificação documental concluída.
- Fases 1 a 19: implementação-base escrita em diferentes graus; integração e validação final permanecem pendentes. Fases 16 a 19 possuem subsistemas escritos/conectados, sem validação de execução.
- Fase 20: parcial. BodyProfile, corpo retangular experimental, RectangleCollider, ação diferencial, sensor de dimensões, adaptação da interface neural, snapshots schema 2 e colisões mistas estão escritos. SkillTransferRegistry avalia elegibilidade entre perfis, sem transferência automática de pesos/políticas. Novos corpos permanecem fora do escopo até validação dos fundamentos.
- Fase 21: parcial. Scanner JSON somente leitura, PhaseValidator, verificação estrutural SQLite, auditoria lógica da memória coletiva, backup ZIP com manifesto/SHA-256, snapshot SQLite consistente, limites configuráveis por arquivo/total e rejeição de symlinks, restauração conservadora, diário de execução e recuperação por checkpoint de fronteira foram implementados. Sweep-and-prune AABB e ExecutionBudget estão escritos. Benchmarks reais, limite rígido de RAM, migrações adicionais e auditoria de artefatos binários permanecem pendentes.
- Fase 22: implementação integrada em código. Comunicação limitada/TTL, quadro de objetivos compartilhados com leases e commit na fronteira do tick, papéis one-hot, codec neural, lockstep de duas fases, mutação topológica, topologias heterogêneas, ObservationMask, replay/memória controlada, SkillTransferMatrixEvaluator e ResearchMatrixRunner estão escritos. Especialização causal, retenção, significância estatística e transferência efetiva dependem de experimentos. Nenhum experimento foi executado.
- Fase 23: em implementação. CLI unificado `nlg`/`neural-link-game`, inicializador não destrutivo, entry points instaláveis, instalador idempotente de quatro mapas demonstrativos, galeria visual e galeria CLI somente leitura, validação de fases, pacote portátil NLGBundle com manifesto/SHA-256/limites/verificação/importação sem sobrescrita, licença MIT, identidade visual inicial e documentação de usuário/extensões/distribuição foram adicionados. Permanecem pendentes símbolo/ícones finais, SBOM por plataforma, wheel/sdist e artefatos de release, exportação de bancos SQLite/artefatos externos, atualizador e rollback.
- Percentual global: não calculado. Há módulos parciais e nenhuma validação final.
- Testes foram adicionados para novos módulos, mas nenhum teste, build ou benchmark foi executado. Permanecem reservados à validação final.

## Últimos submódulos publicados

- Último commit: `0037e780176459b5c6fbd51034cc67fb8ef677e1`.
- Fase 23: inicialização do projeto, CLI, exemplos, galeria/validação, distribuição portátil, documentação, licença e registro no roadmap/changelog.
- Arquivos centrais adicionados/modificados:
  - `src/neural_link_game/distribution/project.py`
  - `src/neural_link_game/distribution/portable.py`
  - `src/neural_link_game/__main__.py`
  - `src/neural_link_game/examples/__main__.py`
  - `src/neural_link_game/persistence/phase_gallery.py`
  - `pyproject.toml`, `README.md`, `CHANGELOG.md`
  - `docs/BRAND.md`, `docs/USER_GUIDE.md`, `docs/EXTENDING.md`, `docs/DISTRIBUTION.md`
  - `LICENSE`
- Testes escritos para inicialização, galeria e pacotes portáteis. Não executar nesta etapa.

## Próxima ação

Continuar a Fase 23 na ordem do roadmap:
1. Consolidar identidade gráfica aplicável ao editor e ferramentas.
2. Completar inventário de licenças/SBOM e política de avisos por plataforma.
3. Definir artefatos de release e checksums, sem gerar build antes da validação final.
4. Completar exportação/importação de bancos SQLite e demais dados externos com snapshots consistentes e preservação de dados.
5. Implementar fluxo de atualização/migração e rollback não destrutivo.
6. Atualizar roadmap, changelog e retomada após cada submódulo.
7. Só depois concluir a Fase 23, iniciar as duas auditorias e o refinamento.

## Regras permanentes de desenvolvimento

- Trabalhar somente na branch `main`; não fazer force push nem sobrescrever trabalho.
- Seguir a ordem do roadmap e continuar após cada submódulo/commit.
- Atualizar roadmap, changelog e retomada a cada submódulo.
- Não executar testes, builds ou benchmarks antes da validação final.
- Não declarar funcionamento validado sem execução comprovada.
- Preservar fases, experimentos, snapshots, descobertas e dados.
- Migrações devem ser explícitas, conservadoras e não destrutivas.
- Não remover dados de usuário durante instalação, importação ou atualização.
