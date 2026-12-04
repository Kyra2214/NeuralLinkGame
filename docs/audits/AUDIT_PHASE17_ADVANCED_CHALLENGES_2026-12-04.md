# Auditoria da Fase 17: desafios avançados e interações

**Data:** 2026-12-04  
**Branch:** `main`  
**Checkpoint:** CP-105  
**Base:** CP-104

## Cobertura confirmada

- `PhaseLoader` monta componentes de armadilhas/zonas, portas, chaves, teletransportadores, caixas e inimigos a partir do documento de fase.
- `ScenarioSystem` executa comportamentos, regras, carregamento, armadilhas e teletransporte em uma ordem estável.
- Armadilhas suportam contato, proximidade e temporização, com dano, estado de saúde e eventos de consequência. O contrato documentado é: contato/proximidade rearmam quando a zona fica vazia; armadilhas temporizadas são de disparo único nesta versão.
- Obstáculos móveis e inimigos em patrulha usam rotas; `loop=True` retorna ao primeiro ponto. Inimigos também têm perseguição por alcance/FOV e guarda com retorno ao raio protegido.
- Teletransportadores validam referências para outro pad, aplicam cooldown, desarmam o par e rearmam quando todos os agentes saem das zonas. Pads perigosos emitem evento de morte.
- Inventário de chaves e portas condicionais são ligados por `key_id`; a validação exige chave correspondente.
- `CarrySystem` implementa pegar, seguir o portador, soltar e empurrar com limites de proximidade/impulso. Regras de cenário podem executar pickup, drop, push e neutralização.
- `ObjectiveGraph` e `ObjectiveSystem` suportam reach, collect, activate, survive, eliminate, avoid e transport, além de pré/pós-condições, pré-requisitos, grupos all/any e detecção de ciclos na validação da fase.
- Snapshots do indivíduo preservam estado de saúde/inventário; mapas de referência incluem exploração/retorno e enigma composto.

## Teste adicionado

`tests/test_timed_trap_lifecycle.py` registra o contrato intencional das armadilhas temporizadas: acumular tempo enquanto ocupadas, disparar ao atingir o atraso e não disparar novamente após saída/reentrada. O teste não foi executado nesta etapa.

## Limites e lacunas

1. A saída neural não possui comando dedicado para pegar/soltar/empurrar. Essas interações ainda dependem de regras da fase ou coleta automática configurada.
2. A perseguição não modela oclusão por paredes; patrulha e guarda usam comportamento cinemático, não planejamento de rota com obstáculos.
3. A neutralização é uma ação de regra, não um sistema de combate.
4. Transporte e enigmas dependem de objetivos/regras declarados explicitamente.
5. A navegabilidade física e a combinação das habilidades antigas nos mapas compostos de referência não foram executadas. A existência dos mapas e do código não prova que o agente os resolve.

## Decisão

A infraestrutura de cenário e interação da Fase 17 está implementada, com cobertura estática dos contratos acima. Nenhum defeito de produção foi confirmado nesta auditoria; não foi alterada a semântica documentada de armadilhas temporizadas de disparo único. A fase permanece parcial (`[~]`) até validar fisicamente a navegação, executar os mapas compostos e demonstrar a combinação de habilidades sem estratégias injetadas.

**Próximo submódulo:** auditoria da Fase 18, editor avançado e experiência de criação.
