# ADR-006: grafo declarativo de objetivos

- **Estado:** aceita
- **Data:** 2026-11-28

## Contexto

As fases precisam descrever objetivos simples e compostos sem codificar a solução no cérebro do indivíduo.

## Decisão

Usar um `ObjectiveGraph` serializável, com definições, grupos all/any, dependências, pré-condições e pós-condições. Um `ObjectiveSystem` separado avalia o grafo durante a simulação e emite eventos de progresso/vitória/falha. A lógica pode ser testada com um indivíduo manual sem cérebro e sem população neural.

## Consequências

- Objetivos podem ser sequenciais, simultâneos ou alternativos.
- O grafo é validado antes de carregar a fase.
- O painel inicial edita JSON estruturado; um construtor visual especializado permanece pendente.
- O estado de execução é reiniciável e inspecionável.
