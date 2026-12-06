# Auditoria técnica independente — NeuralLinkGame

**Estado:** parcial; auditoria em andamento.  
**Referência auditada:** branch `main`, commit `6dca6f508348ecd5dc6e530e23a003e7b44c3250`.  
**Branch de publicação do relatório:** `audit/neural-link-game-6dca6f5`.  
**Escopo desta branch:** somente este documento; o código da `main` auditada não foi alterado.

A auditoria é feita diretamente sobre o código do commit fixado, sem usar auditorias anteriores como ponto de partida. Os resultados aqui são parciais e não equivalem à aprovação final. Classificações: **Conforme**, **Violação comprovada**, **Parcialmente conforme**, **Risco arquitetural** e **Não verificável**.

## Plano e andamento — 13 fases

Há 12 revisões estáticas especializadas, seguidas por validação e síntese ponta a ponta. O estado é atualizado a cada publicação nesta branch.

| Fase | Escopo | Estado |
|---:|---|---|
| 1 | Leitura integral da documentação e extração dos contratos oficiais | **Concluída; publicada nesta branch** |
| 2 | Movimento, mundo, física, missão e ciclo do episódio | Análise concluída; publicação seguinte |
| 3 | Sensores, observações, planejamento individual e interface cérebro–ação | Em execução |
| 4 | Exploração, pressão exploratória, repetição, curiosidade e inatividade | Aguardando análise |
| 5 | Descobertas, conhecimento espacial/global e memória coletiva/herdada | Aguardando análise |
| 6 | Pontuação, métricas, ranking e seleção evolutiva | Aguardando análise |
| 7 | Evolução populacional, reprodução, herança genética e diversidade | Aguardando análise |
| 8 | Persistência, checkpoints, restauração e isolamento de experimentos | Aguardando análise |
| 9 | Executor A→B e integração real ponta a ponta | Aguardando análise |
| 10 | Serviço, execução ao vivo, recuperação e compatibilidade de regimes | Aguardando análise |
| 11 | Cooperação, mensagens, currículo e generalização | Aguardando análise |
| 12 | Configurações, CLI, exemplos secundários e módulos auxiliares | Aguardando análise |
| 13 | Execução da suíte completa e testes direcionados; consolidação final de evidências, limitações e prioridades | Pendente até o término das revisões estáticas |

## Fase 1 — Documentação e contratos oficiais

**Resultado:** leitura documental apenas; não é auditoria de implementação e não estabelece conformidade do código. Foram lidos integralmente `README.md`, `REGRAS_DO_PROJETO.md`, `CHANGELOG.md`, `RESUME_SESSION.md` e todos os arquivos de `docs/`, inclusive conteúdo histórico e `docs/AUDITS.md`. Relatórios anteriores foram tratados como contexto histórico, não como premissas para procurar falhas.

As regras oficiais exigem missão sem pistas, com exploração como processo central; proíbem fornecer direção, distância, localização, rota ou caminho de B; exigem evidência contextual para penalidades; determinam -50 após dez passos consecutivos sem movimento nem ação relevante; e estabelecem pressão global de -10 por intervalo configurado após tolerância. A primeira descoberta global válida recebe +2 uma única vez; conhecimento existente vale 0; a conclusão deve ser registrada sem bônus numérico não autorizado. Falhar em alcançar B não prova exploração improdutiva e colisão isolada não é erro de caminho.

A documentação descreve núcleo Python separado da interface Android, execução por ticks, redes neurais e população, memória individual/coletiva, persistência versionada e serviço JSON. Também distingue testes unitários, build Android e evidência experimental como tipos distintos de validação.

**Inconsistências documentais — contexto, não defeitos de código comprovados:**

- `docs/ENGINE.md:317-327` e `docs/PROJECT.md:1786` descrevem `GoalVectorSensor` como vetor/direção/distância até a chegada, em tensão com a regra normativa de `REGRAS_DO_PROJETO.md:11-14`. A regra primária prevalece; a implementação será examinada nas fases posteriores.
- `docs/DECISIONS.md:229`, `docs/ENGINE.md:524-528` e `docs/F1A4_STABLE_ELITISM.md:37` divergem sobre o default de elitismo.
- As fotografias de estado em `README.md`, `docs/ENGINE.md` e `docs/STATUS.md` citam commits diferentes do commit auditado. Isso não substitui a verificação do código atual.

**Limite desta fase:** nenhum comportamento em runtime foi afirmado como conforme; a leitura de código, testes e fluxos reais ocorre nas demais fases.

## Registro de publicações

| Publicação | Fases incluídas | Commit da branch | Estado |
|---:|---|---|---|
| 1 | Fase 1 | A registrar após o push | Envio desta fase |
| Próxima | Fase 2 | Pendente | Aguardando envio |
