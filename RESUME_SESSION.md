# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** `main`  
**Último checkpoint publicado:** `f115ea45d367b1ef54f1c53044a92f31ca657e87`

## Estado real e próxima ação

- Repositório: `Kyra2214/NeuralLinkGame`; roadmap oficial: `docs/ROADMAP.md`, fases 0 a 23.
- Fases 0 a 15: implementação-base escrita em diferentes graus; integrações e evidências experimentais pendentes conforme os itens do roadmap.
- Fase 16: geradores de variações, corredores alternativos, mapas inéditos, separação treino/avaliação e scheduler escritos. `CurriculumTrainingOrchestrator` conecta o scheduler ao `EvolutionCoordinator`, seleciona fases entre gerações por um provedor, preserva pesos/biases dos cérebros e salva estado de curriculum em metadados/checkpoints de fronteira.
- Fase 16: `SkillLedger` registra evidências explícitas de habilidades por indivíduo/fase/revisão/geração, vinculadas a IDs de objetivos declarados em `phase.metadata["curriculum"]["skills"]`; o estado é serializado nos metadados/checkpoints.
- Fase 16: `RetentionTracker` agenda retestes por intervalo; `PhaseReintroductionScheduler` reapresenta fases arquivadas deterministically; `TransferTracker` mede habilidades demonstradas na fase-fonte e concluídas na fase-alvo; `OverfittingDetector` compara coortes training/evaluation/novel. O orquestrador coleta e persiste essas evidências.
- Fases 17 a 23 ainda não iniciadas.
- Nenhum teste, build ou validação foi executado. Essa etapa continua reservada até a implementação integral do roadmap.
- Percentual global não calculado.

## Último submódulo publicado

Arquivo novo: `src/neural_link_game/curriculum/orchestrator.py`.

Responsabilidades:
- Executa gerações através de `EvolutionCoordinator`.
- Converte taxa de conclusão da população em uma observação por geração para o `DifficultyScheduler`.
- Solicita a próxima fase ao callback `phase_provider(difficulty, generation, seed)`.
- Recria episódios para a fase seguinte e preserva IDs, linhagem e clones dos cérebros.
- Mantém o estado do scheduler nos metadados da população e restaura-o ao iniciar com checkpoint carregado.
- Grava checkpoint de fronteira após a troca de fase, quando há repositório configurado.
- A compatibilidade dos sensores é exigida ao anexar cada cérebro à nova fase.

Exports e documentação atualizados em `curriculum/__init__.py`, `docs/CURRICULUM.md`, `docs/ROADMAP.md` e `CHANGELOG.md`.

## Próximos submódulos obrigatórios da Fase 16

1. Implementar registro explícito de habilidades demonstradas e condições de demonstração, sem inferir habilidade apenas por score.
2. Implementar protocolo de retenção: reapresentar fases/objetivos já aprendidos após intervalos de novas fases e comparar resultados.
3. Implementar protocolo de transferência entre fase-fonte e fase-alvo, registrando desempenho inicial e evolução sem misturar os conjuntos.
4. Detectar dependência excessiva de mapas decorados comparando treino, variantes e mapas inéditos, com relatórios e limiares configuráveis.
5. Refinar a integração/curadoria de metadados de habilidades, fases arquivadas e coortes; depois seguir para Fase 17.

Depois de fechar os itens implementáveis da Fase 16, seguir Fases 17 a 23 sem interromper o fluxo. Não rodar testes/builds/validações antes disso.

## Regras permanentes

- Trabalhar somente na branch `main`; não fazer force push nem sobrescrever alterações.
- Atualizar roadmap, changelog e retomada a cada submódulo.
- Criar commits separados por submódulo e continuar imediatamente.
- Não gerar ZIP.
- Não declarar funcionamento validado sem execução comprovada.
- Se houver bloqueio técnico, documentar e avançar requisitos independentes.
