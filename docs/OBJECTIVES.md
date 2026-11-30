# Objetivos, eventos e lógica de fases

## Modelo

Uma fase possui um `ObjectiveGraph` versionado, com objetivos, grupos, dependências e modo de conclusão. Cada objetivo tem tipo, alvo(s), duração, pré-condições, pós-condições e modo all/any para suas condições.

Tipos iniciais:
- reach: alcançar zona/local;
- collect: coletar item;
- activate: ativar mecanismo/porta;
- survive: sobreviver por duração;
- eliminate: derrotar entidade;
- avoid: evitar entidade durante duração;
- transport: levar item a um destino.

## Composição

- Dependências entre objetivos criam sequência.
- Objetivos sem dependência podem progredir simultaneamente.
- Grupos usam modo all ou any para objetivos simultâneos ou alternativos.
- O grafo define conclusão geral all/any.
- Condições incluem proximidade, evento, estado de entidade, item coletado, porta aberta, tempo decorrido, colisão e entidade derrotada.

O validador verifica referências, dependências inexistentes, ciclos, condições e valores temporais.

## Eventos de runtime

O sistema emite `objective.started`, `objective.completed`, `objective.failed`, `phase.won`, `phase.failed` e `phase.restarted`. Morte do indivíduo e impossibilidade de satisfazer o grafo podem encerrar a fase como falha.

## Teste sem população neural

`PhaseLoader.load(..., spawn_individual=True)` cria um indivíduo circular sem cérebro no primeiro ponto inicial. `ManualPhaseSession` conduz a fase por código, sem população neural; o teste manual por toque será parte da interface Android (Fase 24).

## Limites

- Transporte é verificado por posição do item e destino; inventário/arrastar objetos será aprofundado nas fases de interação.
- Objetivos de eliminação dependem do estado de entidade derrotada emitido pelo sistema de cenário.
- Não há editor visual de nós para objetivos ainda; o grafo é um documento JSON na fase.
