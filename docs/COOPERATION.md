# Cooperação multi-indivíduo (Fase 22)

## Estado do protótipo

O pacote `neural_link_game.cooperation` contém primitivas de pesquisa independentes do modo padrão:

- `TeamCommunicationBus`: mensagens numéricas com sender, recipient opcional (broadcast), canal, tick de publicação, TTL, sequência determinística e capacidade limitada. Thread-safe. Mensagens expiradas são removidas durante leitura/prune; excesso de capacidade descarta as mais antigas e incrementa métrica.
- `SharedObjectiveBoard`: objetivos comuns com reivindicação temporária (lease), conclusão partilhada e liberação explícita. Uma reivindicação ativa impede outro membro de tomar o mesmo objetivo.
- `CooperativeTeam` / `TeamRole`: composição imutável da equipe e capacidades declarativas por membro. Cada membro deve possuir exatamente um papel.

## Uso conceitual

```python
from neural_link_game.cooperation import (
    CooperativeTeam, SharedObjectiveBoard, TeamCommunicationBus, TeamRole,
)

bus = TeamCommunicationBus(capacity=256, default_ttl_ticks=2)
board = SharedObjectiveBoard(["find-key", "open-exit"])
team = CooperativeTeam(
    "team-alpha",
    ("scout-1", "carrier-1"),
    {
        "scout-1": TeamRole("scout", ("explore", "report")),
        "carrier-1": TeamRole("carrier", ("collect", "deliver")),
    },
    board,
    bus,
)
bus.publish(
    sender_id="scout-1", recipient_id="carrier-1", channel="discovery",
    tick=10, ttl_ticks=2, payload=(0.25, -0.5),
)
messages = bus.read(recipient_id="carrier-1", tick=10)
```

## Limites atuais

Essas primitivas ainda não alteram as entradas ou saídas da MLP. A publicação é explícita e não existe protocolo evolutivo de mensagens, encoder sensorial, sincronização de equipes dentro do PopulationRunner ou política treinada para escolher quando/para quem falar. Os papéis são metadados declarativos, não especializações aprendidas. Nenhum resultado experimental foi produzido; testes escritos permanecem reservados à validação final.
