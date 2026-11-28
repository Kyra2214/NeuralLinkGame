# ADR-003: física 2D inicial

- **Estado:** aceita para o primeiro protótipo
- **Data:** 2026-11-28

## Contexto

O primeiro indivíduo é circular e precisa colidir com outros círculos, paredes/obstáculos retangulares e limites do mundo. O editor poderá girar elementos, portanto o colisor retangular precisa respeitar o Transform.

## Decisão

- Usar integração semi-implícita com passo fixo.
- Separar estado físico (`PhysicsBody`) da geometria de colisão.
- Começar com colisões círculo-círculo, círculo-retângulo orientado e círculo-limites do mundo.
- Resolver contatos por correção posicional e impulso; aplicar atrito tangencial em contatos círculo-círculo.
- Representar perigos, zonas seguras e chegada como zonas circulares independentes.
- Emitir eventos de colisão, morte e chegada; o sistema de objetivos será responsável pelo ciclo completo da tentativa.

## Limitações aceitas nesta etapa

Não há detecção contínua, polígonos, colisão retângulo-retângulo ou solver de múltiplas iterações. Essas limitações serão avaliadas após os primeiros cenários e não devem ser escondidas em documentação.
