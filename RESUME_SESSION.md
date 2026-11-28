# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** `main`

## Estado real

- Repositório: `Kyra2214/NeuralLinkGame`.
- Último checkpoint publicado desta sequência: `e2b51c65d45528f540dbb1aeb6d4596b008d30ff`.
- Roadmap oficial: `docs/ROADMAP.md`, 24 fases numeradas de 0 a 23.
- Fases 0 a 11 possuem documentação e/ou implementação-base; várias continuam com integração/validação pendentes.
- Fase atual: **12, indivíduo neural e aprendizado individual**.
- Próxima fase: 13, população e execução paralela.
- Percentual global confiável: não calculado. [~] significa implementação escrita com integração/validação pendente.
- Testes, builds e validações automatizadas reservados para a etapa final. Nenhum foi executado.

## Implementado

### Percepção e cérebro
- SensorSuite padrão do círculo com 26 valores.
- MLP feedforward autoral, camadas 16/12, duas saídas, inicialização Xavier, serialização, inspeção e repositório de cérebros.
- Integração inicial do cérebro ao indivíduo e ao EpisodeRunner.

### Aprendizado individual
- ScoreTracker com política +2 descoberta nova, 0 descoberta conhecida, -1 caminho explicitamente errado, -1 morte.
- Métricas separadas: passos, tempo, distância, colisões, erros explícitos, mortes e conclusão.
- Colisões não são automaticamente penalizadas como erro de caminho; somente `path.wrong` explícito aplica -1.
- ExperienceBuffer registra observação, ação, recompensa incremental, próxima observação e terminal.
- EpisodeRunner executa cérebro conectado, registra observações/ações/eventos e snapshots inicial/final.
- Snapshots utilizam o sistema canônico `IndividualSnapshot` / `FileIndividualRepository`; parâmetros neurais são armazenados separadamente por `FileBrainRepository`.
- EpisodeComparison compara score, conclusão, passos e distância.
- NeuralEpisodeViewer exibe execução em tempo real, pausa, passo único, reinício e métricas.
- CLI: `python -m neural_link_game.rendering.neural_episode_cli --phase-id ID --brain-id ID`.

## Pendências da Fase 12

- Produtores e validação semântica de `discovery.new`, `discovery.known` e `path.wrong`; dependem das regras de descoberta/contexto da memória coletiva.
- Integrar comparação antes/depois ao laboratório.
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
- `docs/DESIGN_NOTES.md`
- `CHANGELOG.md`

## Próximo submódulo

Continuar Fase 12 com eventos explícitos de descoberta/erro e integração de comparação no laboratório. Depois avançar para a Fase 13: população configurável, dez indivíduos de referência, cérebros independentes, condições comparáveis, execução em lote e isolamento de estado.

## Restrições

- Não executar testes, builds ou baterias de validação até 100% da implementação do roadmap.
- Não marcar módulos como validados sem evidência.
- Não usar placeholders como conclusão.
- Preservar `main`, commits e alterações existentes; sem force push.
