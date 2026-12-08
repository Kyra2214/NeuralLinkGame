# Módulo 0.19 — modo normativo de contexto em produtores genéricos

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** adicionar uma barreira explícita para produtores genéricos de eventos exigirem identidade contextual e classificação antes da publicação, sem remover compatibilidade legada.

## Resultado

`EventBus` agora aceita `require_context=True`. Nesse modo, uma publicação só é aceita quando fornece explicitamente:

- `experiment_id` não vazio;
- `episode_id` não vazio;
- `access_class` como `AccessClass` explícito.

Publicações rejeitadas não avançam a sequência do barramento. Metadados desconhecidos continuam sendo rejeitados de forma observável. O modo padrão permanece compatível com produtores históricos que ainda não conseguem fornecer o envelope completo.

## Limite deliberado

Esta unidade cria a barreira normativa, mas não afirma que todos os produtores reais já estão migrados para ela. O `EpisodeRunner` atual gera `episode_id`, enquanto alguns caminhos ainda não propagam `experiment_id` até a criação do episódio. Forçar a ativação global neste módulo quebraria fluxos legítimos antes de definir essa propagação canônica.

Assim, o próximo módulo deve propagar o `experiment_id` do experimento/coordenador para os episódios e ativar o modo estrito nos fluxos normativos, mantendo bootstrap e documentos legados explicitamente classificados. A política de acesso para sensores orientados a B permanece uma unidade separada.

## O que não foi implementado

- não foi criado ciclo de aceitação individual da Fase 2;
- não foram alteradas regras de objetivo, sensores, coordenadas ou recompensas;
- não foi removida a compatibilidade de `EventBus()` legado;
- não foi declarada atomicidade distribuída;
- não foi aplicada uma migração silenciosa a eventos históricos.

## Testes e verificações

- regressões focadas: **14 passed**;
- suíte completa: **2.299 passed, 33 subtests passed** em 71,90 s;
- `compileall`: aprovado;
- `git diff --check`: aprovado.

## Estado do portão da Fase 0

A Fase 0 permanece aberta. O módulo resolve a existência de uma barreira genérica verificável, mas a integração no fluxo real ainda depende da propagação de `experiment_id` aos episódios e da ativação normativa nos produtores correspondentes.
