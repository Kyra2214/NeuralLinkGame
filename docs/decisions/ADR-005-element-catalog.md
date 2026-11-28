# ADR-005: catálogo declarativo e carregamento de elementos

- **Estado:** aceita
- **Data:** 2026-11-28

## Contexto

O editor precisa ampliar a biblioteca de elementos sem codificar cada tipo diretamente na interface. A engine não deve depender do pacote do editor para carregar uma fase.

## Decisão

- Definições de elementos e validação semântica pertencem ao domínio.
- A UI consulta um catálogo declarativo para rótulos, categorias, previews e propriedades.
- `PhaseLoader` converte documentos validados em entidades e componentes do mundo.
- Referências entre teletransportadores e portas/chaves são verificadas antes de carregar.
- Componentes de estado podem existir antes do comportamento ativo, que será implementado nas fases de entidades e objetivos.

## Consequências

- Novos tipos podem ser adicionados ao catálogo e ao factory sem acoplar a UI à engine.
- A engine depende do domínio, nunca do editor.
- O comportamento completo de entidades móveis e interativas continua pendente.
