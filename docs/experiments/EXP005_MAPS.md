# EXP-005: mapas comportamentais

Branch: `experiment/exp-005-five-scenarios`

## Geometria comum

- Cada fase mede 100 x 100 mini células.
- A interpretação visual é 10 x 10 quadrados grandes, cada um subdividido em 10 x 10 mini células.
- A começa em (3, 50) e B fica em (97, 50), em lados opostos.
- O objetivo ambiental é alcançar B. Nenhuma rota ou sequência de movimentos é fornecida.
- Os limites externos fecham o tabuleiro, sem bloquear o corredor interno.

## Cinco cenários oficiais

1. `open`: campo aberto, apenas A, B e limites externos.
2. `walls`: três barreiras internas alternadas, com desvios possíveis.
3. `door_switch`: barreira transversal, porta fechada e dispositivo de proximidade. Ao entrar na zona do dispositivo, a regra do cenário abre a porta.
4. `guard`: vigia com patrulha entre dois pontos.
5. `combined`: paredes, porta/dispositivo, vigia e perseguidor juntos.

O módulo também oferece `create_exp005_pursuer_map()` como mapa auxiliar isolado para depuração do perseguidor. Ele não é um sexto cenário oficial.

## Integração do perseguidor

O comportamento de perseguição aceita `target_entity_id="$agent"`, resolvido dinamicamente para o indivíduo ativo. Isso permite que o mesmo mapa seja reutilizado por vidas/indivíduos diferentes, em vez de perseguir um ID fixo da primeira vida.

## Limite desta entrega

Esta entrega cria e valida estruturalmente os mapas e a resolução do alvo dinâmico. Ela ainda não implementa o executor de cinco cenários, limite de gerações, 10.000 passos por vida, piso de -30 ou encerramento imediato ao encontrar B. Esses itens pertencem à etapa de execução EXP-005 e não devem ser considerados testados por esta entrega de mapas.


## Executor autônomo EXP-005

Implementado em `src/neural_link_game/examples/exp005_runner.py`, usando o executor populacional existente com parâmetros de cenário:

- Cinco execuções independentes: `open`, `walls`, `door_switch`, `guard` e `combined`.
- População inicial de 10 indivíduos por cenário.
- Até 30 gerações de profundidade de linhagem. Ao criar um descendente nessa profundidade, não são feitos novos nascimentos; as vidas que já estão ativas podem terminar.
- Até 10.000 passos por vida, com piso de pontuação -30.
- Teto adicional de 10.000 rodadas globais por cenário para proteção contra execução sem fim.
- Regime de penalidade contextual. Curiosidade, memória populacional 2+X, mapa individual, decisão espacial enriquecida e planejamento contextual permanecem ativos.
- Nenhuma rota é fornecida ao agente. A posição de B é usada pelo objetivo do ambiente para verificar a vitória, não como direção ou recompensa de distância.
- A primeira vitória encerra imediatamente o cenário correspondente. Os demais cenários continuam, independentemente do resultado.
- Cada cenário grava relatório, logs e memória em subdiretório próprio. O resumo agregado é `exp005-summary.json`.

### Auditoria de pontuação por indivíduo

O executor também registra uma trilha de auditoria da pontuação de cada vida:

- Cada evento contém rodada, tipo, variação de pontos, detalhes de origem e saldo reconstruído após o evento.
- O resumo agrupa quantidade e total de pontos positivos/negativos por tipo de evento.
- Vidas encerradas levam o relatório para `recent_lives` e para o log JSONL `life_ended`.
- A vida vencedora inclui `score_audit`; indivíduos ainda ativos no encerramento aparecem em `active_score_audits`.
- `unattributed_delta` compara a pontuação final com a soma dos eventos registrados. Qualquer valor diferente de zero denuncia uma alteração de pontuação sem evento correspondente.

Isso permite verificar, por exemplo, se os pontos vieram de `discovery.new`, `progress.feedback`, penalidades ou recompensas tardias, e em qual rodada cada alteração ocorreu. O relatório observa a pontuação atual sem alterar as regras de recompensa.


Comando:

```bash
python -m neural_link_game.examples.exp005_runner \
  --output-root artifacts/exp005-five-scenarios \
  --seed 7 --population-size 10 --max-generations 30 \
  --life-max-steps 10000 --max-population-steps 10000
```

Os testes de mapas e orquestração estão em `tests/test_exp005_maps.py` e `tests/test_exp005_runner.py`. O workflow `.github/workflows/exp005-autonomous.yml` executa esses testes antes das simulações e publica os relatórios/bancos de memória como artefato. Resultados comportamentais só devem ser considerados confirmados após a conclusão do workflow e a inspeção dos relatórios de cada cenário.

## Isolamento dos bancos durante EXP-005

A primeira execução real (#5) revelou `sqlite3.OperationalError: database is locked` ao consolidar uma vida em `heritage.sqlite3`.

A causa estrutural foi identificada na inicialização do executor: `WorldKnowledgeMemory` usava o próprio `heritage.sqlite3` como banco principal e mantinha transações de escrita abertas durante cada rodada populacional. Ao mesmo tempo, `PopulationMemoryManager` precisava iniciar uma transação de consolidação no mesmo arquivo. Os dois gerenciadores possuem ciclos de transação independentes, portanto o timeout de 30 segundos não resolve a disputa.

Correção aplicada no commit `f69fd6006f6d232c66588975c8ee0896ab6b0b0b`: o banco espacial foi separado em `world-knowledge.sqlite3`. O banco de herança permanece exclusivo do `PopulationMemoryManager`; o banco de chat continua em `chat.sqlite3`. Isso preserva a arquitetura de memória populacional 2+X e isola o armazenamento espacial, sem desativar memória, curiosidade ou comunicação.

A correção foi aplicada no código, mas ainda precisa passar pelo workflow e por uma nova execução real. Não considerar o erro resolvido até validar a consolidação e o encerramento normal dos cinco cenários.
