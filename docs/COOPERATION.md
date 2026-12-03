# Cooperação multi-indivíduo (Fase 22)

## Estado do protótipo

O pacote `neural_link_game.cooperation` contém primitivas opcionais, mantendo o modo independente como padrão:

- `TeamCommunicationBus`: mensagens numéricas com remetente, destinatário opcional (broadcast), canal, tick, TTL, sequência determinística, capacidade limitada, métricas e snapshot/restauração.
- `SharedObjectiveBoard`: objetivos comuns com reivindicação temporária (lease), conclusão partilhada e liberação explícita. ObjectiveSystem pode receber o mesmo quadro em vários episódios: só um membro mantém o claim ativo, e a conclusão de um episódio sincroniza o estado nos demais.
- `CooperativeTeam` / `TeamRole`: composição de equipe e capacidades declarativas por membro. PopulationFactory também aceita um vocabulário de papéis e uma atribuição fixa por membro; o codec adiciona o vetor one-hot do papel à observação.
- `CooperativeDecisionCodec`: converte observações locais + mensagens recebidas em vetor de dimensão fixa, acrescenta one-hot de papel e separa saídas neurais entre ação física e payload de mensagem.

## Integração ao treinamento evolutivo

A população pode ser criada com dimensões cooperativas:

```python
from neural_link_game.cooperation import TeamCommunicationBus
from neural_link_game.evolution.population import PopulationFactory
from neural_link_game.evolution.coordinator import EvolutionCoordinator

payload_size = 2
message_slots = 4
bus = TeamCommunicationBus(capacity=4096, default_ttl_ticks=1)
population = PopulationFactory().create(
    phase,
    population_size=10,
    seed=7,
    cooperative_message_payload_size=payload_size,
    cooperative_max_messages=message_slots,
)
coordinator = EvolutionCoordinator(
    cooperative_bus=bus,
    cooperative_message_payload_size=payload_size,
    cooperative_max_messages=message_slots,
)
cycle = coordinator.run_generation(population, seed=7)
```

PopulationFactory aumenta as entradas da MLP por `message_slots * (1 + payload_size) + role_count` e as saídas por `payload_size`. Para papéis sem mensagens, use payload_size=0 e role_vocabulary/role_ids. PopulationBreeder preserva essas dimensões nas gerações seguintes. EvolutionCoordinator cria codecs para cada membro e PopulationRunner executa o tick cooperativo em duas fases: captura/decisão de todas as observações, publicação das mensagens e avanço dos episódios. A observação codificada é usada também no ExperienceBuffer e nos estados de replay. Assim nenhum indivíduo recebe mensagem recém-publicada no mesmo tick; o resultado não depende da ordem de iteração nem da opção de paralelismo.

O bus é limpo no início de cada geração para impedir que TTLs de ticks anteriores atravessem o reset dos episódios. Um reinício recupera o checkpoint da fronteira e recomeça com mailbox vazia, preservando reprodutibilidade. Mensagens ainda não são persistidas dentro do checkpoint.

## Limites atuais

- SharedObjectiveBoard altera o ciclo de objetivos por claims e conclusão compartilhada. TeamRole é representado como one-hot para a MLP; a especialização ainda não foi demonstrada e precisa de métricas/experimentos.
- A MLP pode emitir mensagens numéricas, mas não há vocabulário simbólico, seleção aprendida de destinatário/canal ou protocolo semântico. Os papéis são entradas fixas atribuídas por slot da população, não papéis auto-organizados.
- A configuração cooperativa precisa ser fornecida ao PopulationFactory e ao EvolutionCoordinator de forma correspondente.
- A execução cooperativa é síncrona mesmo quando `parallel=True`, por desenho, para preservar causalidade determinística.
- Não foram executados testes nem produzidos resultados experimentais. Os testes escritos permanecem reservados à validação final.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.
