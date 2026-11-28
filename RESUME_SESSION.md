# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** `main`

## Estado real

- Repositório: `Kyra2214/NeuralLinkGame`.
- Último checkpoint publicado desta sequência: `affbd732e9dfc6e5dbd938e17e31cdcbe691f32d`.
- Roadmap oficial: `docs/ROADMAP.md`, 24 fases numeradas de 0 a 23.
- Fases 0 a 11 possuem documentação e/ou implementação-base; várias continuam com integração/validação pendentes.
- Fase atual: **12, indivíduo neural e aprendizado individual**.
- Próxima fase: 13, população e execução paralela.
- Percentual global confiável: ainda não calculado. Os checkboxes [~] indicam implementação escrita com integração/validação pendente; não equivalem a fase concluída.
- Testes, builds e validações automatizadas estão reservados para a etapa final. Nenhum foi executado nesta sequência.

## Implementado recentemente

### Percepção e cérebro
- SensorSuite padrão do círculo com 26 valores.
- MLP feedforward autoral, camadas 16/12, duas saídas, inicialização Xavier, serialização, inspeção e repositório de cérebros.
- Integração inicial do cérebro ao indivíduo e ao EpisodeRunner.

### Aprendizado individual
- ScoreTracker com pontuação padrão +2/0/-1/-1.
- Métricas separadas: passos, tempo, distância, colisões, erros explícitos, mortes e conclusão.
- Colisões não são automaticamente penalizadas como caminho errado; apenas evento explícito `path.wrong` gera -1.
- ExperienceBuffer registra observação, ação, recompensa incremental, próxima observação e terminal.
- EpisodeRunner executa cérebro conectado, registra observações/ações/eventos e estados inicial/final.
- IndividualStateCodec e FileIndividualStateRepository persistem/restauram transform, movimento, física e cérebro.
- EpisodeComparison compara resultados de duas execuções.

## Pendências da Fase 12

- Produtores e validação semântica de `discovery.new`, `discovery.known` e `path.wrong`; os eventos de descoberta dependem da memória coletiva e validação contextual.
- Integrar comparação antes/depois ao laboratório.
- Criar visualização de execução individual.
- Validar reprodução determinística e persistência na bateria final.
- Snapshot individual exige entidade-base existente com mesmo ID e componentes; não recria sensores, corpo visual ou colisor.

## Arquivos principais alterados nesta sequência

- `src/neural_link_game/domain/scoring.py`
- `src/neural_link_game/domain/experience.py`
- `src/neural_link_game/domain/individual_state.py`
- `src/neural_link_game/persistence/individual_state_repository.py`
- `src/neural_link_game/engine/episode.py`
- `src/neural_link_game/engine/recording.py`
- `docs/INDIVIDUAL_LEARNING.md`
- `docs/ROADMAP.md`
- `docs/DESIGN_NOTES.md`
- `CHANGELOG.md`

## Próximo submódulo executável

Continuar a Fase 12, ligando eventos explícitos de descoberta/erro a regras de fase e garantindo que a recompensa não confunda colisão com erro semântico. Depois concluir comparação e visualização individual, então avançar imediatamente para a Fase 13.

## Restrições de execução

- Não executar testes, builds ou baterias de validação até 100% da implementação do roadmap.
- Não marcar fases concluídas sem evidência.
- Não usar placeholders como conclusão.
- Preservar a branch `main`, commits e alterações existentes; sem force push.
- Registrar bloqueios e seguir requisitos independentes.
