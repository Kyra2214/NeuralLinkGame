# Auditoria da Fase 13: população e execução paralela

**Data:** 2026-12-04  
**Branch:** `main`  
**Checkpoint:** CP-101  
**Base:** CP-100

## Escopo

Auditoria estática da fábrica, modelo de população, runner lockstep/lote, execução cooperativa, limites de recursos, resumo de estados e integração do serviço ao vivo. Nenhum teste, build, benchmark ou experimento foi executado.

## Cobertura confirmada

- `PopulationFactory` cria dez indivíduos por padrão, com IDs de membro/cérebro distintos, seeds determinísticas por cérebro e a mesma fase/configuração de simulação para condições comparáveis.
- Cada membro possui `EpisodeRunner`, mundo, corpo, sensores, cérebro, histórico e estado de eliminação próprios.
- A fábrica verifica tamanho, seed, geração, IDs, dimensões neurais, interfaces cooperativas e atribuição de papéis.
- `PopulationRunner.step_all()` avança apenas membros ativos em ordem estável; `run_batch()` oferece execução headless sequencial ou pool de threads limitado, com encerramento do executor.
- A execução cooperativa usa duas fases: captura/decisão das observações e publicação das mensagens antes de avançar os episódios, evitando vantagem pela ordem de iteração.
- A população distingue ativo, concluído, falhou, morto, timeout e eliminado; o resumo expõe contagens e dados por membro.
- Limites de passos, tempo, memória e limite rígido opcional são aplicados no runner. Uma geração parcial não deve ser tratada como concluída pela coordenação evolutiva.
- `LiveRun` permite avanço em lotes, entrega posições/estados/pontuação e mantém o estado da geração para a interface Android. Visualização simultânea e acompanhamento visual detalhado permanecem na Fase 24.

## Lacuna corrigida

A fábrica tinha tamanho de referência 10, mas o executor A→B ainda iniciava com 5 indivíduos por padrão. Como o executor atual configura a arquitetura 2+X e a população de referência do projeto é 10, isso era uma divergência real de configuração. CP-101 ajusta o padrão e a ajuda de `--population-size` para 10; o usuário ainda pode informar outro tamanho explicitamente.

## Limites mantidos

- Execução em threads é opcional; não há alegação de ganho de desempenho sem benchmark.
- O serviço Android usa perfil de recursos com `max_workers=1` até medição em aparelho.
- Visualização simultânea/seleção visual de um indivíduo pertence à Fase 24.
- A auditoria não altera os limites de segurança nem os contratos de memória/cooperação.

## Decisão

A infraestrutura central da Fase 13 está implementada. A divergência do tamanho padrão A→B foi corrigida. A fase permanece parcial (`[~]`) até validação final e integração visual da Fase 24.

**Próximo submódulo:** auditoria da Fase 14, avaliação, seleção e evolução.
