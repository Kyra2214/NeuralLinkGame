# Módulo 0.20 — propagação do contexto canônico aos episódios gerenciados

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** propagar `experiment_id` do experimento/coordenador até populações, episódios, eventos e gerações seguintes, ativando o modo estrito de contexto no fluxo gerenciado.

## Resultado

A cadeia gerenciada agora preserva a identidade canônica:

`CoreService → PopulationFactory → EpisodeRunner → World/EventBus`.

Além disso:

- `PopulationFactory.create()` aceita `experiment_id` opcional e registra a identidade nos metadados da população;
- `EpisodeRunner` aceita `experiment_id` opcional;
- o `World` recebe `experiment_id` e `episode_id` ao configurar o episódio;
- episódios com identidade de experimento ativam `EventBus.require_context=True`;
- eventos runtime gerenciados carregam experimento, episódio e classificação explícitos;
- reprodução propaga a identidade para a geração seguinte;
- restauração de checkpoints novos recria episódios com o `experiment_id` persistido;
- checkpoints legados continuam recuperáveis pelo modo de compatibilidade explícita já definido no módulo 0.18;
- execuções standalone sem `experiment_id` permanecem compatíveis e não são apresentadas como fluxo normativo de experimento.

## Limites

O módulo não altera bootstrap histórico, não transforma snapshots legados em dados normativos, não implementa aceitação individual de conhecimento e não trata a política de acesso de sensores orientados a B. O fato de a barreira estar ativa no fluxo gerenciado não encerra sozinho o portão da Fase 0: ainda há produtores heterogêneos e registros persistentes que precisam de envelope uniforme.

## Testes e verificações

- testes focados: **42 passed**;
- suíte completa: **2.300 passed, 33 subtests passed** em 72,69 s;
- `compileall`: aprovado;
- `git diff --check`: aprovado.

Foi adicionada regressão que verifica a identidade no episódio gerenciado e a ativação efetiva do barramento estrito. A suíte de persistência também confirma a preservação durante reprodução e restauração.

## Estado do portão da Fase 0

A Fase 0 permanece aberta. A identidade agora percorre o fluxo gerenciado principal, mas a universalização para todos os produtores/tabelas e a política normativa contra orientação de B ainda não foram demonstradas.
