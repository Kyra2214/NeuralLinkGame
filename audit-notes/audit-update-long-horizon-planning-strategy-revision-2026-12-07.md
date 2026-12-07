# Auditoria de planejamento de longo prazo, estratégia e revisão de planos
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base inspecionada:** `ed4e9de408f615e85ef1998cb0b2859a54ed7f0e`  
**Escopo:** planejamento individual, repetição, objetivos, memória de decisão e currículo. Inspeção estática; nenhum teste executado.

## 1. Resumo executivo

O projeto tem um mecanismo real de planejamento contextual de curto prazo. O cérebro escolhe entre três modos de plano, pode replanejar durante a janela e não recebe punição simplesmente por trocar de plano. A janela, entretanto, é de no máximo dez ações e o destino é derivado da ação motora projetada em uma célula. Isso não equivale a planejamento hierárquico de longo prazo.

O grafo de objetivos é declarado pela fase e avaliado pelo executor. Objetivos elegíveis são ativados automaticamente. Não foi encontrado, no caminho neural padrão, um mecanismo geral para o indivíduo propor, comparar, decompor, priorizar, suspender, abandonar ou criar objetivos intermediários próprios.

## 2. Achados

### P1. Planejamento neural é limitado a três modos e uma projeção curta
**Severidade:** alta.

`EpisodeRunner.decide()` decodifica uma saída neural `plan_mode` em `explore`, `free` ou `follow_known`. `IndividualPlanner.declare()` projeta a ação motora em uma célula-alvo. O `PlanIntent` permite propósito, referência, base de conhecimento e horizonte de até dez ações.

Isso permite uma intenção local, mas não representa uma sequência hierárquica de subplanos, dependências, recursos necessários, condições de sucesso, alternativas ou contingências.

### P2. Plano não tem compromisso semântico verificável
**Severidade:** alta.

O campo `purpose` é texto livre, mas a avaliação operacional usa essencialmente modo, célula-alvo, conhecimento do mapa e sinais definidos pelo executor. Não há contrato para o indivíduo declarar “quero testar esta hipótese”, “obter ferramenta”, “esperar o ciclo”, “comparar duas rotas” ou “ajudar outro indivíduo” e depois avaliar o resultado específico dessa intenção.

### P3. Replanejamento é permitido, mas revisão de estratégia não é um ciclo completo
**Severidade:** média-alta.

O sistema permite declarar um plano novo no meio da janela e evita punir a troca em si. Contudo, não há registro universal da razão subjetiva para a revisão, previsão original, evidência que contradisse a previsão, alternativa considerada e resultado comparativo. O contador de replanejamentos não prova aprendizagem estratégica.

### P4. A penalidade de repetição é espacial e de janela curta
**Severidade:** alta.

`RepetitionTracker` classifica célula inédita, nova informação, coerência com destino conhecido, imobilidade sem comando, reentrada em uma janela recente, obstrução e neutralidade. A janela é de dez células/passos. Uma estratégia repetitiva não espacial (por exemplo, repetir interação inútil com o mesmo mecanismo, testar ferramenta incompatível sem variar hipótese ou conversar sem incorporar evidência) não é coberta por esse detector geral.

### P5. Objetivos intermediários são definidos externamente
**Severidade:** alta para autonomia.

`ObjectiveGraph` contém objetivos, dependências, condições e modos all/any. `ObjectiveSystem` mantém estados e tempos e ativa objetivos elegíveis por regras. O grafo vem da fase; não há no modelo campos para autoria individual, justificativa, confiança, prioridade escolhida pelo agente ou ciclo de revisão voluntária.

O avaliador conhece o objetivo final para determinar sucesso; isso não deve ser confundido com o indivíduo escolher sua própria agenda.

### P6. Currículo adaptativo existe, mas é um controlador externo
**Severidade:** média-alta.

`CurriculumTrainingOrchestrator` solicita novas fases a um `phase_provider`, calcula taxa de sucesso da população e seleciona progressão/reintrodução. `DifficultyScheduler` avança ou regride dificuldade em janelas de resultados. Isso é adaptação do currículo pelo sistema de treinamento, não escolha autônoma de objetivos pelo indivíduo.

### P7. Habilidades do currículo são demonstrações por objetivos predefinidos
**Severidade:** média-alta.

`SkillDefinition` associa um `skill_id` a uma lista de `objective_ids`; `SkillLedger` registra se esses objetivos foram completados. A evidência é útil para avaliação, mas não descreve necessariamente a estratégia, sequência de decisões, mecanismo causal ou conhecimento usado para concluir.

### P8. Replay de memória pode selecionar ações, mas não fornece planejamento autônomo geral
**Severidade:** média.

`MemoryReplayPolicy` e `EpisodicReplayPolicy` podem recuperar ações associadas a contextos/episódios. A auditoria anterior já identificou que a configuração A→B padrão não conecta essas políticas. Mesmo quando ativadas, recuperação de uma ação semelhante não substitui seleção explícita de objetivo, planejamento de contingências ou revisão de estratégia.

## 3. Contrato necessário para planejamento autônomo

- Separar objetivo de missão (avaliador) de objetivos intermediários escolhidos pelo indivíduo.
- Permitir propor, decompor, priorizar, pausar, retomar, substituir e abandonar objetivos próprios.
- Representar planos como estruturas versionadas: intenção, motivo, condições, passos/subplanos, recursos, riscos, previsões e critérios de revisão.
- Permitir horizontes variáveis, sem impor um limite semântico de dez ações para todo problema.
- Distinguir plano espacial, plano de interação, investigação, cooperação, espera e obtenção de recursos.
- Não exigir movimento ou descoberta global para considerar uma ação coerente.
- Registrar previsão antes da ação e resultado depois dela.
- Revisar estratégia quando evidência contradiz hipótese, quando ambiente muda ou quando custo/risco se altera.
- Preservar autonomia: o executor avalia consequências e segurança, mas não escolhe silenciosamente a estratégia pelo indivíduo.
- Manter o segredo de B em sensores, planos, memória, herança, currículo e mensagens.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado.

1. Declarar plano de investigação sem alvo espacial e confirmar que é representável.
2. Criar plano com subobjetivos dependentes e validar ordem/precondições.
3. Permitir dois planos alternativos e registrar critério de escolha.
4. Revisar plano após previsão contradita sem penalizar a revisão em si.
5. Distinguir revisão baseada em evidência de troca arbitrária sem evidência.
6. Suspender e retomar plano preservando estado e proveniência.
7. Abandonar objetivo intermediário sem marcar missão global como fracassada.
8. Criar objetivo intermediário próprio sem alterar o critério externo de sucesso.
9. Testar plano de espera temporal, investigação de objeto, coleta de recurso e cooperação.
10. Detectar repetição de interação não espacial com evidência suficiente.
11. Não punir repetição quando cada tentativa varia uma hipótese de modo informativo.
12. Testar horizontes diferentes de dez ações e persistência entre janelas.
13. Persistir/reconstruir plano após checkpoint e nascimento conforme política explícita.
14. Garantir que plano e memória não recebam B ou pistas equivalentes.
15. Separar sucesso de objetivo declarado externamente e sucesso de objetivo criado pelo indivíduo.
16. Verificar que currículo adaptativo externo não se apresenta como decisão autônoma do indivíduo.
17. Confirmar que conclusão automática por regra não prova estratégia deliberada.
18. Medir se a estratégia escolhida causou resultado melhor contra controles e alternativas.
19. Testar mudanças de ambiente que invalidam um plano e exigir revisão baseada em observação.
20. Verificar que o histórico de estratégia distingue plano declarado, plano executado, desvio, revisão e resultado.

## 5. Prioridade sugerida

1. Definir a fronteira entre objetivo de missão e objetivos intermediários individuais.
2. Ampliar o contrato de plano para intenções não espaciais e estruturas hierárquicas.
3. Conectar previsões, evidências e consequências ao ciclo de revisão.
4. Estender detecção de repetição para interações e estratégias não espaciais.
5. Instrumentar o uso de memória e a execução de subplanos.
6. Validar planejamento de longo prazo com experimentos controlados.

## 6. Limites desta rodada

- Inspecionados diretamente: `evolution/planning.py`, `engine/individual_planning.py`, `evolution/repetition.py`, `domain/objectives.py`, `engine/objectives.py`, `curriculum/orchestrator.py`, `curriculum/progression.py`, `curriculum/skills.py`, `curriculum/assessment.py`, `memory/decision.py` e testes de planejamento contextual.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` permanece intocada.
