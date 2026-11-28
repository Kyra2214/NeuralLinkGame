# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** main  
**Último checkpoint publicado:** 9efd17ba5cea1b7e8188127488740f79ba5a91fe

## Estado real

- Repositório: Kyra2214/NeuralLinkGame; roadmap oficial: docs/ROADMAP.md, fases 0 a 23.
- Fase 0: especificação documental concluída.
- Fases 1 a 19: implementação-base escrita em diferentes graus; integração e validação final permanecem pendentes. Fases 16 a 19 possuem subsistemas escritos/conectados, mas não foram validados por execução.
- Fase 20: permanece parcial. BodyProfile, corpo retangular experimental, RectangleCollider, ação diferencial, sensor de dimensões, adaptação da interface neural, snapshots schema 2 e colisões mistas estão escritos. SkillTransferRegistry avalia elegibilidade entre perfis, sem transferência automática de pesos/políticas. Novos corpos permanecem fora do escopo até validação dos fundamentos.
- Fase 21: parcial. Scanner JSON somente leitura, PhaseValidator, verificação estrutural SQLite, auditoria lógica da memória coletiva, backup ZIP com manifesto/SHA-256, snapshot SQLite consistente, limites configuráveis por arquivo/total e rejeição de symlinks, restauração conservadora, diário de execução, recuperação por checkpoint de fronteira e reconciliação de crash entre checkpoint e diário foram implementados.
- Fase 21: PhysicsSystem usa sweep-and-prune AABB com contadores. ExecutionBudget limita passos, tempo de parede, workers, tamanho da população e entidades por mundo. Harness de benchmark de física e emissão de comandos do renderer foi criado, mas não executado.
- Fase 21: migradores explícitos não destrutivos para checkpoint v1→v2 e snapshot individual v1→v2 foram adicionados. A memória coletiva já migra SQLite schema 1→2. Restam limite rígido de RAM, benchmark real, migrações para outros formatos e auditoria de artefatos binários.
- Fases 22 e 23: não iniciadas.
- Percentual global: não calculado. Há módulos parciais e nenhuma validação final.
- Nenhum teste, build ou benchmark foi executado. Todos permanecem reservados à etapa final.

## Último submódulo publicado

- Commit: 8a463c01f83e9a59b5d77afc5bec45ee84d1d296.
- Alterações: persistence/migrations.py, domain/phase.py e testes de migração/validação de PhaseLayer.
- Commits anteriores desta retomada incluem limites de execução, broad phase física, auditoria de memória coletiva, backup SQLite consistente e recuperação de geração.
- Branch main foi atualizada por fast-forward; sem force push.

## Próxima ação

Continuar Fase 21 na ordem do roadmap. Priorizar o limite operacional de memória e robustez de arquivos/artefatos sem apagar ou reescrever dados existentes. Depois avançar para a Fase 22. Não executar testes, builds ou benchmarks antes da validação final.

## Regras permanentes

- Trabalhar somente na branch main; não fazer force push nem sobrescrever trabalho.
- Atualizar roadmap, changelog e retomada a cada submódulo.
- Criar commits separados por submódulo e continuar imediatamente.
- Não gerar ZIP.
- Não declarar funcionamento validado sem execução comprovada.
- Preservar fases, experimentos, snapshots, descobertas e dados.
