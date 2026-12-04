# Auditoria da Fase 14: avaliação, seleção e evolução

**Data:** 2026-12-04  
**Branch:** `main`  
**Checkpoint:** CP-102  
**Base:** CP-101

## Cobertura confirmada

- `PopulationEvaluator` calcula score, conclusão, sobrevivência, passos, tempo, distância, colisões, erros, mortes e novidade genética separadamente. O score permanece o critério primário; as demais métricas são desempates.
- A seleção preserva a fração configurada de sobreviventes e registra explicitamente eliminados, sem apagar memória coletiva.
- O elitismo copia o melhor genoma sem mutação. Os demais descendentes recebem mutação determinística de parâmetros; mutação topológica é opcional e registrada. Cruzamento permanece deliberadamente desativado.
- A preservação de diversidade escolhe um conjunto de progenitores pelo critério farthest-first entre sobreviventes.
- O coordenador integra avaliação, diversidade, estagnação, seleção, relatório, genealogia, reprodução, persistência da geração e checkpoint da próxima fronteira.
- O checkpoint é append-only, escrito atomicamente, protegido por SHA-256 e vinculado à fase/revisão. A retomada reconstrói população, cérebros, linhagem, histórico, estagnação e políticas registradas.
- O ranking não declara aprendizagem apenas por movimento. Métricas de aprendizagem e generalização permanecem separadas do score de conclusão.

## Defeitos encontrados e corrigidos

### CP-102.1 — repetições de generalização eram sobrescritas

`evaluate_generalization()` armazenava um único score por `phase_id`. Quando o mesmo membro tinha múltiplas execuções da mesma fase (por exemplo, seeds diferentes), cada resultado sobrescrevia o anterior, subcontava execuções e podia alterar o sucesso reportado.

Correção:
- Todas as execuções agora são agregadas por fase.
- `run_count`, `runs_by_phase` e `successes_by_phase` tornam a amostra explícita.
- `scores_by_phase` contém a média dos scores de cada fase.
- `success_rate` é calculada por execução; `completed_phases` conta fases em que todas as repetições foram concluídas com sucesso.
- Testes de regressão foram adicionados, mas não executados.

### CP-102.2 — limite temporal era perdido no checkpoint

`SimulationConfig` passou a suportar `max_duration_seconds` no CP-093, mas `FileGenerationCheckpointRepository` salvava somente seed, delta fixo e limite de passos. A retomada poderia, portanto, transformar um episódio com limite temporal em episódio sem esse limite.

Correção:
- O checkpoint agora persiste `max_duration_seconds`.
- Checkpoints antigos sem o campo continuam compatíveis: o default permanece `None`.
- Testes de round-trip e compatibilidade foram adicionados, mas não executados.

### CP-102.3 — metadado duplicado

Removida a chave duplicada `hard_memory_limit_bytes` do dicionário de configuração salvo pelo coordenador; o valor efetivo não muda.

## Limites e decisões preservados

- Score continua sendo o primeiro critério de ranking, conforme a regra atual do projeto.
- Curiosidade não foi transformada em recompensa bruta nem em interruptor de capacidade.
- Cruzamento não foi inventado; permanece explicitamente desativado.
- Estagnação continua observando o melhor score. Uma futura métrica composta exigirá decisão documentada e evidência controlada.
- Nenhum teste, build, benchmark ou experimento foi executado nesta etapa.

## Decisão

A infraestrutura central da Fase 14 está implementada. CP-102 corrigiu perda de amostras de generalização e perda de limite temporal na retomada. A fase permanece parcial (`[~]`) até validação final e evidência comportamental em experimentos controlados.

**Próximo submódulo:** auditoria da Fase 15, memória individual e memória coletiva.
