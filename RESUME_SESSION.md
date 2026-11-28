# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** main  
**Último checkpoint publicado:** fbcb574b6daf58bfdade07a8aacb883df6b2628a

## Estado real

- Repositório: Kyra2214/NeuralLinkGame; roadmap oficial: docs/ROADMAP.md, fases 0 a 23.
- Fase 0: especificação documental concluída.
- Fases 1 a 19: implementação-base escrita em diferentes graus; integração e validação final permanecem pendentes. Fases 16 a 19 possuem subsistemas escritos/conectados, mas não foram validados por execução.
- Fase 20: permanece parcial. BodyProfile, corpo retangular experimental, RectangleCollider, ação diferencial, sensor de dimensões, adaptação da interface neural, snapshots schema 2 e colisões mistas estão escritos. SkillTransferRegistry avalia elegibilidade entre perfis, sem transferência automática de pesos/políticas. Novos corpos permanecem fora do escopo até validação dos fundamentos.
- Fase 21: parcial. Scanner JSON somente leitura, PhaseValidator, verificação estrutural SQLite, auditoria lógica da memória coletiva, backup ZIP com manifesto/SHA-256, snapshot SQLite consistente, limites configuráveis por arquivo/total e rejeição de symlinks, restauração conservadora, diário de execução, recuperação por checkpoint de fronteira e reconciliação de crash entre checkpoint e diário foram implementados.
- Fase 21: PhysicsSystem usa sweep-and-prune AABB com contadores. ExecutionBudget limita passos, tempo de parede, workers, tamanho da população e entidades por mundo. Harness de benchmark de física e emissão de comandos do renderer foi criado, mas não executado.
- Fase 21: migradores explícitos não destrutivos para checkpoint v1→v2 e snapshot individual v1→v2 foram adicionados. A memória coletiva já migra SQLite schema 1→2. Restam limite rígido de RAM, benchmark real, migrações para outros formatos e auditoria de artefatos binários.
- Fase 22: iniciada. `cooperation/team.py`, `codec.py` e `roles.py` fornecem bus limitado, quadro compartilhado com leases/commit na fronteira do tick, codec neural e métricas por papel. PopulationFactory/Breeder/Coordinator/Runner preservam comunicação e papéis one-hot; ObjectiveSystem sincroniza objetivos concluídos e libera claims após falha. Topologia evolutiva heterogênea, ObservationMask, protocolos de replay episódico/coletivo e SkillTransferMatrixEvaluator foram adicionados. ResearchMatrixRunner registra comparações e resultados negativos. Especialização causal, retenção, significância estatística e transferência efetiva seguem sem avaliação. Sem evidência experimental.
- Fase 23: não iniciada.
- Percentual global: não calculado. Há módulos parciais e nenhuma validação final.
- Nenhum teste, build ou benchmark foi executado. Todos permanecem reservados à etapa final.

## Último submódulo publicado

- Commit: 8a463c01f83e9a59b5d77afc5bec45ee84d1d296.
- Alterações: persistence/migrations.py, domain/phase.py e testes de migração/validação de PhaseLayer.
- Commits anteriores desta retomada incluem limites de execução, broad phase física, auditoria de memória coletiva, backup SQLite consistente e recuperação de geração.
- Branch main foi atualizada por fast-forward; sem force push.

## Próxima ação

Continuar Fase 21 na ordem do roadmap. Fase 21: manter benchmarks reais, limite rígido de RAM, migrações restantes e artefatos binários para a validação final. Fase 22: pesquisar especialização auto-organizada, retenção/esquecimento, métricas estatísticas e transferência efetiva entre famílias. Ferramentas escritas, sem execução. Não executar testes, builds ou benchmarks antes da validação final.

## Regras permanentes

- Trabalhar somente na branch main; não fazer force push nem sobrescrever trabalho.
- Atualizar roadmap, changelog e retomada a cada submódulo.
- Criar commits separados por submódulo e continuar imediatamente.
- Não gerar ZIP.
- Não declarar funcionamento validado sem execução comprovada.
- Preservar fases, experimentos, snapshots, descobertas e dados.
