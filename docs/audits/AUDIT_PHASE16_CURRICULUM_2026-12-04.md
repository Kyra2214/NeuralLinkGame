# Auditoria da Fase 16: curriculum e generalização

**Data:** 2026-12-04  
**Branch:** `main`  
**Checkpoint:** CP-104  
**Base:** CP-103

## Cobertura confirmada

- Variações determinísticas preservam fase-fonte, seed, índice, dificuldade, IDs de entidades/objetivos e metadados curriculares.
- Geradores de corredor alternativo e mapas inéditos usam seeds reproduzíveis e limites geométricos; a navegabilidade real com colisores continua reservada à validação final.
- `PhaseDatasetSplitter` agrupa variantes pela fase-fonte para evitar vazamento entre treino e avaliação.
- `DifficultyScheduler` usa janelas serializáveis e limiares configuráveis.
- `CurriculumTrainingOrchestrator` troca fases entre gerações preservando pesos, IDs/linhagem e estado curricular; checkpoints de fronteira acompanham a nova fase.
- `SkillLedger` exige objetivos explicitamente declarados e concluídos; score e sobrevivência não substituem evidência de habilidade.
- Retenção e transferência são avaliadas por objetivos explícitos. A transferência aceita evidência-fonte de ancestrais diretos conforme o contrato atual.
- `OverfittingDetector` compara coortes rotuladas de treino, avaliação e mapas inéditos; coortes ausentes resultam em `None`, não zero.

## Defeitos encontrados e corrigidos

### CP-104.1 — metadados curriculares eram apagados nas variações

`PhaseVariationGenerator` substituía todo o objeto `metadata["curriculum"]` ao adicionar proveniência. Isso descartava definições de habilidades, coorte e origem de transferência.

Correção: mesclar proveniência nova com os metadados curriculares existentes; rejeitar um objeto de curriculum malformado em vez de apagá-lo.

### CP-104.2 — retenção misturava indivíduos e não acompanhava gerações

- A chave de avaliações concluídas não incluía o indivíduo demonstrador; uma avaliação podia suprimir a agenda de outro membro.
- O orquestrador combinava cada habilidade vencida com todos os membros, cruzando habilidades entre indivíduos.
- Como a reprodução cria novos IDs por geração, a agenda baseada apenas no ID antigo não alcançava os descendentes que herdaram o cérebro.

Correção:
- A agenda mantém a identidade de origem e o indivíduo avaliado separadamente.
- O orquestrador usa o grafo de genealogia para encontrar descendentes atuais do demonstrador e envia somente a habilidade correspondente a cada descendente.
- Uma avaliação concluída marca a demonstração de origem como avaliada; descendentes diferentes podem ser medidos na mesma reintrodução.
- Estado serializado valida flags booleanas e identidades/gerações.

### CP-104.3 — checkpoint final perdia estado curricular

O coordenador salvava a próxima geração antes de o orquestrador anexar ledger de habilidades, retenção, transferência, coortes e scheduler. Na última geração não havia troca de fase e, portanto, faltava o checkpoint curricular adicional.

Correção: salvar um checkpoint curricular final após o loop, contendo metadados e fase efetivos da população final.

### CP-104.4 — identidade duplicada podia atravessar o split

O splitter agrupava pela fase-fonte, mas não rejeitava o mesmo `phase_id` associado a fontes diferentes nem a mesma identidade fase/revisão repetida.

Correção: validar consistência de origem por ID e rejeitar duplicatas de fase/revisão.

## Limites e decisões preservados

- Retenção mede se descendentes atuais ainda demonstram a habilidade herdada após o intervalo; não é tratada como persistência do mesmo indivíduo biológico.
- Transferência continua exigindo demonstração explícita na origem e objetivos-alvo concluídos; compatibilidade sensório-motora não prova transferência de pesos.
- Mapas inéditos ainda partem de uma fase-fonte; topologias arbitrárias e novas mecânicas não são geradas por este módulo.
- Diferenças entre coortes são indicadores, não prova causal isolada.
- Testes de regressão adicionados, não executados. Nenhum build, benchmark ou experimento foi executado.

## Decisão

A infraestrutura central da Fase 16 está conectada. CP-104 corrigiu perda de metadados, atribuição/linhagem de retenção, persistência do estado curricular final e consistência do split. A fase permanece parcial (`[~]`) até validação de navegabilidade física e experimentos controlados de retenção, transferência e generalização.

**Próximo submódulo:** auditoria da Fase 17, desafios avançados e interações.
