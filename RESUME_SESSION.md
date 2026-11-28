# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** `main`

## Estado real

- Repositório: `Kyra2214/NeuralLinkGame`.
- Último checkpoint publicado desta sequência: `05a4b43efe9cd5ae7987bb553bfa2943573f4eab`.
- Roadmap oficial: `docs/ROADMAP.md`, 24 fases numeradas de 0 a 23.
- Fase atual: **12, indivíduo neural e aprendizado individual**; próxima fase planejada: 13, população e execução paralela.
- Percentual global confiável: não calculado. [~] significa implementação escrita com integração/validação pendente.
- Testes, builds e validações automatizadas reservados para a etapa final. Nenhum foi executado nesta sequência.

## Implementado

- SensorSuite padrão do círculo com 26 valores.
- MLP feedforward autoral, camadas 16/12, duas saídas, inicialização Xavier, serialização, inspeção e repositório de cérebros.
- ScoreTracker com política +2 descoberta nova, 0 conhecida, -1 erro semântico explícito, -1 morte.
- Métricas separadas: passos, tempo, distância, colisões, erros explícitos, mortes e conclusão.
- Colisões não geram penalidade de erro de caminho automaticamente.
- ExperienceBuffer registra observação, ação, recompensa incremental, próxima observação e terminal.
- EpisodeRunner executa cérebro conectado, registra observações/ações/eventos e snapshots inicial/final.
- Hooks `report_discovery` e `report_wrong_path` para produtores semânticos. A validação/deduplicação de descobertas ainda depende da memória coletiva.
- Snapshots usam `IndividualSnapshot` / `FileIndividualRepository`; parâmetros neurais são armazenados separadamente por `FileBrainRepository`.
- EpisodeComparison compara score, conclusão, passos e distância.
- NeuralEpisodeViewer mostra execução em tempo real, pausa, passo único, reinício e métricas.
- CLI: `python -m neural_link_game.rendering.neural_episode_cli --phase-id ID --brain-id ID`.

## Pendências da Fase 12

- Implementar detecção, deduplicação e validação contextual de descobertas (integração com Fase 15).
- Integrar comparação de resultados à interface do laboratório.
- Validar reprodução determinística, persistência, UI e ciclo completo na bateria final.
- Não executar testes/build durante implementação.

## Arquivos principais desta sequência

- `src/neural_link_game/domain/scoring.py`
- `src/neural_link_game/domain/experience.py`
- `src/neural_link_game/engine/episode.py`
- `src/neural_link_game/engine/recording.py`
- `src/neural_link_game/rendering/neural_episode_viewer.py`
- `src/neural_link_game/rendering/neural_episode_cli.py`
- `docs/INDIVIDUAL_LEARNING.md`
- `docs/ROADMAP.md`
- `CHANGELOG.md`

## Próximo submódulo

Avançar para a Fase 13: população configurável, população inicial de referência com dez indivíduos, cérebros independentes, condições comparáveis, execução em lote e isolamento de estado. Manter as pendências da Fase 12 registradas para integração com memória/laboratório e validação final.

## Restrições

- Não executar testes, builds ou baterias de validação até 100% da implementação do roadmap.
- Não marcar módulos como validados sem evidência.
- Não usar placeholders como conclusão.
- Preservar `main`, commits e alterações existentes; sem force push.
