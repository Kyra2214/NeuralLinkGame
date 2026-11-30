# ADR-001: fronteiras iniciais dos pacotes

- **Estado:** aceita
- **Data:** 2026-11-28

## Contexto

O projeto precisa permitir evolução independente do editor visual, motor 2D, corpo do indivíduo, cérebro neural, evolução e memória. O repositório não possuía código preexistente.

## Decisão

Adotar pacotes separados para `core`, `domain`, `engine`, `neural`, `evolution` e `persistence`, com contratos explícitos em `contracts.py`. (Os pacotes de interface `rendering` e `editor` foram removidos na Fase 24: a interface é Kotlin/Compose.) A camada `core` contém utilitários sem dependência de interface gráfica ou de bibliotecas neurais.

O cérebro comunica-se por observações e ações abstratas. Entidades do cenário usam comportamentos próprios e não são indivíduos da população por padrão.

## Alternativas consideradas

1. Concentrar todo o projeto em um módulo inicial: rejeitada por criar acoplamento e dificultar a expansão.
2. Usar um motor de jogo externo como arquitetura-base: rejeitada porque o projeto exige engine e editor próprios.
3. Separar todos os pacotes desde o início: aceita, mantendo-os vazios até suas fases de implementação.

## Consequências

- A estrutura permite implementar subsistemas em ordem sem importar dependências gráficas no domínio.
- Interfaces podem precisar evoluir conforme casos concretos surgirem; mudanças devem ser registradas.
- A existência de pacotes vazios não significa que as funcionalidades correspondentes estejam concluídas.
- Nenhuma dependência de runtime foi adicionada nesta etapa.
