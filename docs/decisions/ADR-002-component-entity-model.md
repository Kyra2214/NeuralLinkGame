# ADR-002: composição modular de indivíduos

- **Estado:** aceita
- **Data:** 2026-11-28

## Contexto

O indivíduo precisa permitir troca de corpo sem acoplar sensores, movimento e cérebro à geometria visual ou física. O círculo é o primeiro corpo e sua origem local é o centro (0, 0).

## Decisão

- Entidades do mundo recebem um `ComponentHost` que controla anexação, consulta e remoção de componentes.
- `Transform2D` permanece como transformação intrínseca da entidade.
- `CircleVisual` representa somente a aparência.
- `CircleCollider` representa somente a geometria de colisão e calcula seu centro usando o Transform atual.
- `SensorSuite` agrega sensores por contrato.
- `DirectionalMovement` recebe ações abstratas e altera o Transform sem conhecer o cérebro.
- `ModularIndividual` conecta observação, decisão e ação. O cérebro é uma referência separada e recebe somente a tupla de observações.
- O contrato público `IndividualPort` recebe o mundo na observação (`observe(world)`) e expõe a ação por `apply_action(action, delta_seconds)`, sem expor componentes internos ao cérebro.
- O indivíduo pode existir sem cérebro conectado, permitindo uso como entidade física/controlada manualmente.

## Consequências

- Raio visual e raio do colisor podem ser configurados independentemente.
- O colisor acompanha posição, rotação, escala e offset local do Transform.
- Novos corpos podem implementar componentes sem reescrever a população.
- Snapshots do mundo preservam a composição por cópia profunda; componentes futuros com recursos externos deverão definir política própria de snapshot.
- A integração com física e sensores concretos permanece nas fases seguintes.
- `ModularIndividual` adapta `act(...)` para `apply_action(...)`, mantendo o contrato comum coerente com a implementação.
