# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** main  
**Último checkpoint publicado:** d84eb91f554d513582dff8ce3bdb9e2be90a27f1

## Estado real

- Repositório: Kyra2214/NeuralLinkGame; roadmap oficial: docs/ROADMAP.md, fases 0 a 23.
- Fase 0: especificação documental concluída.
- Fases 1 a 19: implementação-base escrita em diferentes graus; integração e validação final permanecem pendentes. Fases 16 a 19 possuem subsistemas escritos/conectados, mas nenhum foi validado por execução.
- Fase 20: em implementação. Foi criado o segundo corpo experimental retangular com RectangleVisual, RectangleCollider, ação diferencial, BodyProfile, sensor de dimensões, seleção do corpo por metadata da fase, adaptação da dimensão neural da população, persistência de snapshots schema 2 e colisões mistas no motor.
- Fase 20: SkillTransferRegistry avalia elegibilidade de navegação, prevenção de perigos e aproximação de itens com base nos perfis de origem/destino. Transferência automática de pesos/políticas ainda não existe. Avaliação de novas formas (robô/humanoide/animal) foi explicitamente adiada até a validação final dos fundamentos; testes ainda não executados.
- Fase 21: iniciada. JsonIntegrityScanner verifica sintaxe e valores JSON sem alterar arquivos. ProjectBackup cria ZIP com manifesto/checksums e restaura via staging sem sobrescrever por padrão. Cobertura atual não inclui SQLite/binários nem validação semântica completa. Testes escritos, não executados.
- Fases 22 e 23: não iniciadas.
- Nenhum teste, build ou validação foi executado. Todos permanecem reservados para a etapa final.
- Percentual global: não calculado, pois o roadmap usa status parciais e ainda não houve validação.

## Último submódulo publicado

- Commit: 5be5acc4905e8d89da042c2d0ddde8316ad3a897 (scanner de integridade e backup verificado).
- Commits anteriores da mesma etapa: 76104db07e19603c8d10462f263274cc24fb213a (integração do corpo retangular), ceebb279c4c52cfe124ade05c75429bc29070efb (colisões mistas).
- Arquivos principais: domain/body_profile.py, domain/rectangle_movement.py, domain/individual.py, domain/sensors.py, domain/individual_snapshot.py, engine/phase_loader.py, engine/physics.py, evolution/population.py.
- Os arquivos acima estão na branch main; não executar testes/builds durante a implementação.

## Próxima ação

Fase 20 permanece parcial, com transferência automática de pesos/políticas e validação final pendentes. Fase 21: seguir com recuperação de execução interrompida, checkpoints automáticos, logs de falhas e validação semântica de dados. Não executar testes/builds.

## Regras permanentes

- Trabalhar somente na branch main; não fazer force push nem sobrescrever trabalho.
- Atualizar roadmap, changelog e retomada a cada submódulo.
- Criar commits separados por submódulo e continuar imediatamente.
- Não gerar ZIP.
- Não declarar funcionamento validado sem execução comprovada.
- Preservar fases, experimentos, snapshots, descobertas e dados existentes.
