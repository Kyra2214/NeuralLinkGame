# ADR-011: backup portátil com manifesto e restauração conservadora

- **Estado:** Aceita.
- **Data:** 2026-11-28

## Decisão

A Fase 21 introduz um backup ZIP portátil das áreas de dados mutáveis do projeto. Cada arquivo é registrado em manifesto com tamanho e SHA-256. A inspeção integral acontece antes da restauração. A restauração usa staging e não sobrescreve arquivos por padrão. Links simbólicos e caminhos inseguros são recusados.

A varredura de integridade é somente leitura e nunca apaga nem modifica evidências.

## Consequências

- Backups podem ser verificados antes de restaurar.
- Arquivos já existentes ficam protegidos por padrão.
- Banco SQLite e artefatos binários exigem suporte específico futuro.
- Agendamento e retenção automática ficam para submódulos posteriores.
