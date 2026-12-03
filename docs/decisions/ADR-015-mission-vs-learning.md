# ADR-015: Missão como objetivo, aprendizagem como capacidade central

- **Status:** Aceito
- **Data:** 2026-12-03

## Contexto

O NeuralLinkGame deve ser um cérebro/motor agnóstico, reutilizável em diferentes aplicações. Cada aplicação fornecerá uma missão ou objetivo externo. O sistema não pode ser especializado em um único mapa, jogo, caminho ou tipo de tarefa.

No protótipo A→B, chegar ao ponto final é a ordem do ambiente. Isso não significa que o agente deva ser treinado apenas para maximizar a chegada, nem que uma chegada acidental demonstre inteligência. O aspecto central é o que o agente descobre, aprende e consegue reutilizar para construir uma solução.

## Decisão

Separar explicitamente três conceitos:

1. **Missão:** define o que foi solicitado pelo ambiente/aplicação. É a referência externa para avaliar se a tarefa foi cumprida.
2. **Processo de aprendizagem:** mede como o agente constrói a capacidade de cumprir a missão: curiosidade, exploração orientada por informação, descoberta, formação e atualização de conhecimento, memória, retenção, adaptação e transferência.
3. **Resultado da missão:** registra progresso, sucesso, falha e custo. É um resultado importante, mas não substitui evidências de aprendizagem.

A missão informa o destino, mas não fornece a rota, as ações, a estratégia ou a sequência de decisões. O agente deve descobrir como agir a partir de suas observações, ações e consequências.

## Princípios de avaliação

A avaliação do cérebro deve priorizar evidências de capacidade:

- **Curiosidade:** investiga estados, situações ou hipóteses ainda não conhecidos, sem confundir novidade aleatória com exploração útil.
- **Descoberta:** registra fatos, relações, recursos, regras ou regularidades que não estavam disponíveis anteriormente.
- **Conhecimento:** organiza evidências e consegue usá-las para melhorar previsões ou decisões.
- **Memória e retenção:** preserva conhecimento útil ao longo do tempo e após mudanças de episódio ou geração.
- **Aprendizagem por consequência:** ajusta o comportamento com base nos resultados reais das ações, positivos e negativos.
- **Adaptação e transferência:** reutiliza o que aprendeu em situações ou missões diferentes, sem exigir que o novo ambiente seja idêntico.
- **Autonomia:** escolhe o que explorar e como agir, sem trajetórias ou estratégias injetadas pelo benchmark.

O cumprimento da missão, o progresso e o custo continuam sendo medidos. Um agente que ainda não concluiu a missão pode demonstrar aprendizagem real; um agente que conclui por acaso não demonstrou, por isso só, aprendizagem.

## Salvaguardas contra métricas ruins

- Não premiar novidade isolada como se fosse conhecimento útil. A novidade precisa ser registrada, contextualizada e, quando possível, validada por consequências ou previsões.
- Não converter a missão em uma sequência de ações obrigatórias.
- Não alterar o ranking/fitness para usar progresso espacial como substituto automático de aprendizagem.
- Não confundir score, deslocamento, número de ações, descobertas armazenadas ou movimento com prova isolada de inteligência.
- Relatar separadamente exploração, conhecimento adquirido, retenção, reutilização, adaptação, progresso e conclusão.
- Comparar agentes e controles sob regras equivalentes e documentar diferenças de recompensa.

## Consequências técnicas

1. A auditoria de reward/fitness deve verificar se o ranking atual (score primário) recompensa comportamentos compatíveis com descoberta, conhecimento e aprendizagem, e se cria incentivos para exploração sem utilidade.
2. O CuriosityArchive e os sistemas de memória devem ser avaliados pelo seu uso efetivo no ciclo percepção → decisão → ação → consequência → atualização de conhecimento, não apenas pela existência dos módulos.
3. Os benchmarks devem incluir tarefas em que explorar e aprender seja útil, além de missões com objetivos explícitos.
4. Devem existir avaliações separadas de retenção, generalização e transferência para ambientes/tarefas não vistos.
5. Os relatórios devem permitir distinguir: não descobriu; descobriu mas não reteve; reteve mas não reutilizou; reutilizou sem sucesso; cumpriu a missão com evidência de aprendizagem.

## Critério de sucesso

O NeuralLinkGame estará demonstrando a capacidade desejada quando, sem receber caminhos ou estratégias prontas, conseguir adquirir conhecimento a partir da experiência, preservá-lo, reutilizá-lo e adaptar-se a novas missões, enquanto registra separadamente se e como cumpriu cada objetivo.

**Princípio:** a missão diz onde se quer chegar; a inteligência está no que o agente aprende para descobrir como chegar lá.
