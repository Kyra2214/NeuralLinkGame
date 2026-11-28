# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** `main`

## Estado real

- Repositório: `Kyra2214/NeuralLinkGame`.
- Último checkpoint publicado desta sequência: `46c2e519578a47e09625f184c40e2b27d36a9e1d`.
- Roadmap oficial: 24 fases, `docs/ROADMAP.md`.
- Fase atual: **13, população e execução paralela**; próxima fase: 14, avaliação, seleção e evolução.
- Fases 10 a 13 têm implementação-base em andamento; fases anteriores ainda aguardam integração/validação final.
- Percentual global confiável não calculado. [~] significa implementação escrita com integração/validação pendente.
- Testes/builds/validações reservados ao final. Nenhum foi executado.

## Fase 10/11
- SensorSuite padrão do círculo: 26 valores.
- MLP feedforward autoral, camadas 16/12, duas saídas, inicialização Xavier, serialização, inspeção e repositório de cérebros.
- Integração inicial cérebro-indivíduo-episódio.

## Fase 12
- ScoreTracker +2 descoberta nova, 0 conhecida, -1 erro semântico explícito, -1 morte.
- Colisões não geram penalidade automaticamente.
- ExperienceBuffer registra observação, ação, recompensa, próxima observação e terminal.
- EpisodeRunner executa cérebro, registra eventos e snapshots inicial/final.
- Hooks explícitos de descoberta/erro; validação/deduplicação contextual depende da Fase 15.
- IndividualSnapshot/FileIndividualRepository e FileBrainRepository compõem persistência; EpisodeComparison compara resultados.
- NeuralEpisodeViewer e CLI para execução individual.
- Pendências: descoberta contextual, comparação integrada ao laboratório e validação final.

## Fase 13
- PopulationFactory cria dez indivíduos por padrão, com mundos e cérebros independentes.
- IDs estáveis, brain_id, geração, progenitores, histórico e flag de eliminação.
- Mesma fase/revisão/configuração de simulação; seeds neurais distintas e determinísticas.
- PopulationRunner oferece lockstep, batch headless e execução em threads.
- Pool reutilizado, padrão máximo quatro workers e nunca acima do tamanho da população; limite por episódio e limite opcional de passos globais.
- PopulationViewer apresenta todos os indivíduos em grade, permite selecionar um painel e exibe status/métricas.
- Estados separados: ativo, concluído, falha, morto, timeout e eliminado.
- CLI: `python -m neural_link_game.rendering.population_cli --project-dir . --phase-id ID_DA_FASE --population-size 10 --seed 0`.
- Pendências: persistência/checkpoint da população; eliminação efetiva será controlada pelo sistema de seleção da Fase 14; validação final de UI/threads.

## Arquivos principais
- `src/neural_link_game/evolution/population.py`
- `src/neural_link_game/engine/population_runner.py`
- `src/neural_link_game/rendering/population_viewer.py`
- `src/neural_link_game/rendering/population_cli.py`
- `src/neural_link_game/engine/episode.py`
- `src/neural_link_game/engine/phase_loader.py`
- `docs/POPULATION.md`

## Próximo submódulo
Fase 14: construir avaliação objetiva com métricas separadas, ranking por pontuação e seleção sem apagar descobertas independentes do destino dos indivíduos.

## Restrições
- Não executar testes, builds ou baterias de validação até 100% da implementação do roadmap.
- Não declarar validação sem evidência.
- Preservar branch `main`; sem force push ou sobrescrita de alterações existentes.
