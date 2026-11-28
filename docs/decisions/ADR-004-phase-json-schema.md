# ADR-004: formato JSON versionado para fases

- **Estado:** aceita para schema inicial
- **Data:** 2026-11-28

## Contexto

O editor precisa salvar fases portáteis e independentes do banco de experimentos. As fases serão editadas fora da execução e deverão manter referências estáveis.

## Decisão

Usar JSON UTF-8 com envelope `kind`, `schema_version` e `payload`. O payload inicial contém metadados, dimensões de grade, camadas, entidades, Transform e propriedades. O repositório local grava em `phases/<phase_id>.json` por substituição atômica.

## Consequências

- Arquivos são inspecionáveis e portáteis.
- Versões não suportadas são rejeitadas.
- SQLite permanece reservado para dados relacionais de experimentos e memória.
- Objetivos e regras avançadas serão adicionados por evolução explícita do schema.
