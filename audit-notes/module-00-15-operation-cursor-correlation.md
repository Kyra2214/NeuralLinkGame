# Módulo 0.15 — correlação entre journal de operação e cursor do depósito

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** correlacionar explicitamente a operação de `WorldKnowledgeMemory` com o arquivamento em `CollectiveExperienceDeposit`, sem declarar atomicidade global.

## Auditoria

O módulo 0.14 já preservava duas propriedades independentes: o journal de `WorldKnowledgeMemory` identificava a rodada e o depósito mantinha um cursor por mapa. Porém, não havia uma identidade comum persistida no depósito. Após uma falha entre o commit do depósito e o `DELETE` do chat, era possível observar o cursor avançado, mas não consultar qual operação o produziu.

A fronteira correta é o método de expiração TTL: ele conhece o `operation_id` da rodada e chama o arquivador antes da exclusão do chat. O contrato precisava aceitar essa identidade nos caminhos de arquivo separado e de SQLite compartilhado, mantendo callbacks legados de dois argumentos.

## Contrato implementado

- `CollectiveExperienceDeposit` cria a tabela aditiva `archive_operations`, com `operation_id` como chave, `map_id`, cursor anterior, cursor posterior, quantidade retida e instante de registro.
- `archive()` e `archive_in_transaction()` aceitam `operation_id` opcional. Sem ele, o comportamento histórico permanece inalterado.
- Repetir uma operação já registrada no mesmo mapa retorna o mesmo resultado sem reaplicar agregações, eventos ou cursor. Reutilizar a identidade em outro mapa é rejeitado.
- `archive_operation_status()` expõe `committed` ou `not_found` e os cursores associados à operação.
- `WorldKnowledgeMemory._expire_messages()` transmite o `operation_id` da rodada ao arquivador quando a assinatura suporta o parâmetro; callbacks antigos continuam sendo chamados com dois argumentos.
- O novo journal é classificado como histórico para impedir associação retroativa indevida de `experiment_id`.

O contrato registra a confirmação local do depósito e a identidade dos efeitos; não afirma que o commit do depósito e a exclusão no chat sejam uma transação distribuída.

## Testes

Foi adicionada regressão que injeta falha no `DELETE` do chat após a confirmação do depósito separado, consulta o marcador pela mesma identidade da rodada e repete o arquivamento com o mesmo `operation_id`, confirmando resultado idempotente e cursor sem duplicação.

- Testes focados de recuperação e depósito: **14 passed**.
- Suíte completa: **2.294 passed, 33 subtests passed** em 71,75 s.
- `compileall`: aprovado.
- `git diff --check`: aprovado antes da documentação.

## Limites e preservação

O módulo não implementa transação distribuída, outbox global, compensação de exclusão ou retry automático de uma rodada parcial. O journal do depósito permite reconciliação e retry idempotente local; o journal da memória continua sendo a fonte do estado da rodada. Aceitação individual, snapshots e tick cooperativo permanecem fora do escopo.

Nenhuma coordenada, distância, direção, recompensa de proximidade ou estratégia específica de B foi introduzida. Bancos e históricos experimentais não foram apagados nem reescritos.

## Próxima unidade

Auditar a unidade seguinte do plano mestre, preservando a separação entre recebimento, arquivamento coletivo, aceitação individual e utilização de conhecimento.
