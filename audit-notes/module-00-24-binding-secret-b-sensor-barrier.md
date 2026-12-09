# Módulo 0.24 — barreira vinculante contra sensores que revelam B

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** fechar a rota de vazamento neural por autorização explícita de `goal_vector` e impedir reativação por snapshots.

## Achado confirmado

A auditoria integrada do módulo 0.23 encontrou que a configuração da fase podia autorizar `GoalVectorSensor`, cujas entradas são deslocamento X/Y e distância normalizados até o objetivo. `IndividualSnapshot.from_dict()` e `instantiate()` também permitiam restaurar o sensor quando recebiam `allow_goal_guidance=True`. Isso contrariava a regra normativa de que B só define sucesso externo e não pode orientar o indivíduo.

A revisão também confirmou que `RaySensor` e `ProximitySensor` já excluem entidades GOAL em leitura, inclusive por semântica de `CircularZone`; essa proteção existente foi preservada.

## Correção

- O `PhaseLoader` agora rejeita `allow_goal_guidance=true`; somente booleano falso ou ausência são aceitos.
- `build_sensors_from_config()` rejeita qualquer chamada com autorização verdadeira e recusa `goal_vector` ou `proximity` direcionado a `goal`, mesmo em configuração explícita.
- `IndividualSnapshot.from_dict()`, `instantiate()` e `_sensor_from_dict()` recusam a autorização e snapshots que contenham esses sensores.
- `GoalVectorSensor.read()` e `nearest_target()` falham de forma explícita, incluindo uso direto fora da fábrica e da restauração.
- Configurações legadas contendo `goal_vector` não podem voltar a habilitar o sensor por autorização booleana. O erro é observável; não há conversão silenciosa para outro sensor.

A classe de sensor permanece importável por compatibilidade de nomes e diagnósticos, mas não produz dados nem permite consulta de alvo. A alteração não afeta raios, proximidade de entidades não-goal, sensores de mundo ou as regras de conclusão avaliadas externamente.

## Testes e verificações

- Regressões focadas em sensores, fases, snapshots, exemplos A→B, consolidação e máscaras de observação: **75 passed**.
- Suíte completa: **2.307 passed, 33 subtests passed** em 70,25 s.
- `python3 -m compileall -q src tests`: aprovado.
- `git diff --check`: aprovado.
- Cobertura explícita: autorização `true` na fase, fábrica e restauração; leitura/consulta direta do vetor; configuração `proximity(goal)`; snapshot malicioso; segurança padrão e filtragem de goals já existente.

## Estado do portão

A rota de sensores identificada no módulo 0.23 está bloqueada em configuração, API direta e restauração. Isso fecha somente este achado de B; não prova toda a política universal de segredo em todas as APIs genéricas e não encerra a Fase 0. As demais lacunas estão registradas em `audit-notes/module-00-23-integrated-phase0-gate-review.md`. Nenhum banco ou histórico experimental foi alterado.
