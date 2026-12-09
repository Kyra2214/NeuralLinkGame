# Módulo 0.21 — identidade por registro na memória episódica

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** aplicar identidade de experimento por registro no `EpisodeMemoryRepository`, com migração aditiva, validação de mismatch e import/export compatíveis.

## Resultado

O banco episódico agora usa schema 2 e adiciona a coluna `experiment_id` em `individual_episodes`.

- bancos novos criam o campo de identidade por registro;
- bancos schema 1 são migrados aditivamente com `ALTER TABLE`, sem apagar ou reescrever históricos;
- `EpisodeMemoryRepository(experiment_id=...)` grava e valida a identidade dos registros;
- leitura e ajuste tardio rejeitam registros de outro experimento;
- registros sem identidade só são lidos em um repositório vinculado quando `allow_legacy=True`;
- exportações schema 2 carregam `experiment_id` por episódio;
- importações aceitam schema 1 ou 2, mas não promovem exportações legadas sem identidade em um repositório vinculado sem autorização explícita;
- o ajuste tardio idempotente valida a identidade antes de alterar score/registro.

## Compatibilidade e limites

A migração é aditiva. Nenhuma base existente foi alterada durante os testes; a conversão ocorre somente quando uma base real schema 1 for aberta pelo repositório. A identidade do repositório é opcional para preservar usos standalone, mas o modo vinculado impede acesso cruzado.

Este módulo ainda não conecta automaticamente cada instância externa de `EpisodeMemoryRepository` ao `CoreService`; essa ligação depende do ponto de criação do repositório em cada integração. Também não implementa o ciclo de aceitação da Fase 2, não altera sensores/B e não declara atomicidade distribuída entre bancos.

## Testes e verificações

- testes focados: **71 passed**;
- suíte completa: **2.301 passed, 33 subtests passed** em 73,28 s;
- `compileall`: aprovado;
- `git diff --check`: aprovado.

## Estado do portão da Fase 0

A Fase 0 permanece aberta. A memória episódica agora possui identidade por registro quando usada em modo vinculado, mas a integração uniforme de todos os repositórios persistentes e a política vinculante contra orientação de B ainda precisam ser auditadas.
