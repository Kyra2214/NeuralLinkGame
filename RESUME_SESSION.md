# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** `main`

## Estado real

- Repositório: `Kyra2214/NeuralLinkGame`.
- Último checkpoint publicado desta sequência: `a7ed78e389ec3b7006bf5c9434e321f110602f2f`.
- Roadmap oficial: 24 fases, `docs/ROADMAP.md`.
- Fases em implementação-base: 10, 11, 12 e 13; fases anteriores também têm itens [~] aguardando integração/validação final.
- Fase atual: **13, população e execução paralela**.
- Próxima fase: 14, avaliação, seleção e evolução.
- Percentual global confiável: não calculado. [~] significa código escrito, integração/validação pendente.
- Testes, builds e validações automatizadas reservados para o final. Nenhum foi executado.

## Fase 10/11

- SensorSuite padrão do círculo: 26 valores.
- MLP feedforward autoral, camadas 16/12, duas saídas, inicialização Xavier, serialização, inspeção e repositório de cérebros.
- Integração inicial cérebro-indivíduo-episódio.

## Fase 12

- ScoreTracker: +2 descoberta nova, 0 conhecida, -1 erro semântico explícito, -1 morte.
- Colisões são métricas separadas e não geram automaticamente erro de caminho.
- ExperienceBuffer guarda observação, ação, recompensa incremental, próxima observação e terminal.
- EpisodeRunner conecta cérebro e ações, registra estados inicial/final e oferece hooks para descoberta/erro.
- Snapshots usam IndividualSnapshot/FileIndividualRepository; cérebro fica em FileBrainRepository.
- EpisodeComparison compara duas execuções.
- NeuralEpisodeViewer e CLI para visualizar um cérebro.
- Pendências: sistema real de descoberta/deduplicação contextual (Fase 15), comparação integrada ao laboratório e validação final.

## Fase 13

- PopulationFactory cria dez indivíduos por padrão, cada um com cérebro e EpisodeRunner/World isolados.
- Seeds da simulação são compartilhadas; seeds de cérebro são determinísticas e independentes.
- PopulationRunner executa lockstep, lote headless ou threads opcionais com pool reutilizado.
- PopulationMember registra identidade, brain_id, geração, progenitores, histórico e estado de eliminação.
- PopulationViewer mostra painéis simultâneos, seleção por clique, status e métricas.
- CLI: `python -m neural_link_game.rendering.population_cli --project-dir . --phase-id ID_DA_FASE --population-size 10 --seed 0`.
- Pendências: persistência/checkpoints da população; mecanismo real de eliminação será definido na Fase 14; UI e threads aguardam validação final.

## Arquivos principais desta sequência

- `src/neural_link_game/evolution/population.py`
- `src/neural_link_game/engine/population_runner.py`
- `src/neural_link_game/rendering/population_viewer.py`
- `src/neural_link_game/rendering/population_cli.py`
- `src/neural_link_game/engine/episode.py`
- `src/neural_link_game/engine/phase_loader.py`
- `docs/POPULATION.md`
- `docs/ROADMAP.md`
- `CHANGELOG.md`

## Próximo submódulo

Fase 13: persistência/checkpoint da população e controles de recursos; depois avançar para Fase 14, começando por métricas de avaliação separadas e critérios de aptidão que não apaguem descobertas.

## Restrições

- Não executar testes, builds ou baterias de validação até 100% da implementação do roadmap.
- Não marcar módulos como validados sem evidência.
- Não usar placeholders como conclusão.
- Preservar `main`, commits e alterações existentes; sem force push.
