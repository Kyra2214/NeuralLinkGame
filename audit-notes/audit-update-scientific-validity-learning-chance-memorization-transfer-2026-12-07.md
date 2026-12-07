# Auditoria de validade científica: aprendizagem, acaso, memorização e transferência
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base de referência:** `4888bde76dd1d0c611b654740681f6d94dc89590`  
**Escopo:** inspeção estática dos avaliadores, benchmarks, análises de aprendizagem, generalização, retenção, transferência e matriz de pesquisa. Nenhum código de produção foi alterado. Nenhum teste foi executado nesta etapa.

## 1. Resumo executivo

O projeto já tem uma base relevante de avaliação: benchmark multi-seed com controle aleatório, análise por geração e por descendência, avaliação em coortes rotuladas, rastreadores de retenção e transferência, protocolos de pesquisa pareados e métricas de diversidade.

A limitação é epistemológica: alguns resultados medem sucesso, associação ou compatibilidade, mas não isolam o mecanismo que produziu o sucesso. O sistema pode registrar corretamente que uma tarefa foi concluída sem demonstrar que houve aprendizagem, que a memória causou a conclusão, que a habilidade foi transferida ou que o resultado se mantém em condições novas.

Esta auditoria separa quatro afirmações diferentes:

1. **Desempenho:** o indivíduo concluiu uma tarefa ou obteve determinada pontuação.
2. **Aprendizagem:** o comportamento mudou devido à experiência e a mudança foi retida.
3. **Generalização/transferência:** a competência funciona em situações novas, não apenas numa repetição familiar.
4. **Causalidade:** uma intervenção identificável (memória, comunicação, arquitetura, experiência) produziu a diferença observada.

Uma métrica de desempenho não deve ser apresentada como prova automática das três afirmações seguintes.

## 2. O que já existe

### 2.1 Benchmark multi-seed e controle aleatório

`run_learning_benchmark()`:
- executa várias seeds independentes;
- cria uma população evolutiva por seed;
- executa várias gerações;
- executa um controle `RandomController` com o mesmo tamanho de população, limite de passos e política de vida;
- registra resultados por seed e tendências de geração;
- declara expressamente que o relatório é descritivo e não prova causalidade ou generalização.

É um controle útil para estimar o que uma política sem aprendizagem consegue fazer.

**Limites:** o baseline aleatório é executado como um conjunto de episódios independentes, enquanto a população neural passa por seleção/reprodução. O relatório compara o baseline principalmente com a primeira geração neural e analisa a tendência evolutiva separadamente. Não há, nesse benchmark, controle de política fixa/heurística, ablação de seleção, ablação de memória nem comparação de uma população evolutiva sem herança. O controle aleatório não isola qual mecanismo da evolução explica eventual melhoria.

### 2.2 Análise de aprendizagem por geração

`learning_analysis.py` calcula:
- score, conclusão, passos, mortes e penalidades;
- células distintas, repetição e eficiência exploratória;
- progresso espacial, descobertas e canais de conhecimento;
- comparação de descendentes com a média dos pais;
- tendência entre primeiro e último terço das gerações.

A análise tem uma ressalva explícita de que tendência sem grupo de controle não prova causalidade.

**Limite:** melhoria de médias de coorte não prova aprendizagem individual. A composição da população muda com seleção, mortes, reprodução e tamanho da coorte. A média pode melhorar porque indivíduos com baixo desempenho desapareceram, mesmo que nenhum sobrevivente tenha aprendido uma competência nova. A comparação filho-pais mede diferença de resultado, não demonstra qual conhecimento foi herdado nem se ele causou o resultado.

### 2.3 Generalização por coortes

`OverfittingDetector` compara taxas de sucesso em coortes `training`, `evaluation` e `novel`, calcula gaps e marca sobreajuste quando a diferença excede um limiar.

É um detector útil quando os dados foram rotulados corretamente.

**Limite:** o detector recebe `PhaseOutcome` com o rótulo da coorte já atribuído pelo chamador. Ele não verifica se fases de avaliação/novas são realmente inéditas, se foram usadas em treinamento, se compartilham layout/mecânica/seed, nem se houve contaminação por memória ou herança. Também calcula proporções simples, sem intervalos de incerteza ou ajuste para múltiplas fases/seeds. Portanto, valida o contraste fornecido, não a independência do conjunto.

### 2.4 Retenção e transferência

O módulo de avaliação mantém:
- demonstrações de habilidades por indivíduo, skill, fase e geração;
- agendamento de reintrodução de fases;
- observações de retenção;
- observações de transferência entre fases.

`TransferTracker.record_from_ledger()` verifica se o indivíduo ou membros de origem autorizados demonstraram a habilidade na fase-fonte e se todos os objetivos associados à definição da habilidade foram concluídos na fase-alvo.

Isso produz uma evidência operacional de sucesso em tarefa-alvo após demonstração prévia.

**Limite:** a conclusão dos objetivos-alvo não prova que a habilidade específica foi usada. O indivíduo pode ter resolvido a fase por exploração, outra estratégia, acaso ou outra memória. Quando `source_member_ids` são fornecidos, a demonstração de origem pode pertencer a outro membro da linhagem/equipe, enquanto a conclusão-alvo é atribuída ao destinatário; isso é compatível com estudo de transferência social/hereditária, mas precisa ser explicitado no relatório. Não há, nesse tracker, intervenção contrafactual que compare o mesmo destinatário com e sem acesso à habilidade.

### 2.5 Matriz de pesquisa

`ResearchProtocol` exige seeds pareadas e variantes únicas. O runner:
- executa variantes com as mesmas seeds, fase, população e número de gerações;
- rejeita execução paralela para preservar equivalência;
- permite variar máscaras de observação, memória, cooperação, mutação topológica e papéis;
- valida que contrastes específicos de papéis alterem apenas a intervenção pretendida;
- registra que os resultados estatísticos são exploratórios e não estabelecem causalidade.

Essa é uma boa fundação para experimentos controlados.

**Limite:** a matriz garante igualdade de campos do protocolo em contrastes específicos, mas não valida automaticamente que todas as fontes externas de memória/fábrica sejam equivalentes, que as fases não vazem entre coortes ou que o tratamento tenha sido efetivamente recebido/usado pelo indivíduo. O resultado de pesquisa ainda é marcado como `not_validated`. O protocolo não substitui a auditoria da execução real e das evidências.

## 3. Achados principais

### S1. Sobrevivência seletiva pode parecer aprendizagem
**Severidade:** alta.

A tendência compara médias agregadas de gerações diferentes. A seleção remove indivíduos e altera a composição genética e comportamental da população. Melhor score médio pode resultar de seleção de indivíduos já bons, não de mudança individual causada pela experiência.

**Exigência:** separar:
- progresso dentro do mesmo indivíduo ao longo de episódios comparáveis;
- efeito da seleção entre coortes;
- efeito de mutação/reprodução;
- efeito de memória/herança;
- mudança de composição da população.

Relatar cada canal separadamente, sem chamar todos de aprendizagem.

### S2. Conclusão de tarefa não demonstra uso de habilidade transferida
**Severidade:** alta.

O tracker verifica demonstração anterior e conclusão dos objetivos da fase-alvo. Não registra evidência causal de que a habilidade foi recuperada, aceita, aplicada e contribuiu para a consequência relevante.

**Exigência:** uma transferência forte precisa ligar habilidade e contexto: evidência de disponibilidade → recuperação pelo indivíduo → decisão de usar → ação → consequência prevista → sucesso. A aceitação não pode ser inferida apenas da presença de memória.

### S3. Rótulos de coorte não garantem conjunto realmente novo
**Severidade:** alta.

`OverfittingDetector` confia em `cohort` fornecido externamente. Não há verificação de procedência/contaminação entre treino, avaliação e novidade.

**Exigência:** registrar manifesto de split com IDs, famílias de fase, revisões, seeds, propriedades/mecânicas compartilhadas e política de memória. A avaliação nova deve impedir que conhecimento privilegiado sobre a fase-alvo seja introduzido por chat, snapshots, memória coletiva ou herança, sem impedir aprendizagem geral legítima.

### S4. Controle aleatório não isola o mecanismo da evolução
**Severidade:** média-alta.

O baseline aleatório responde “quanto uma política aleatória consegue fazer?”, mas não “qual parte do sistema causou a melhoria?”. Para isso são necessárias ablações e controles adicionais com condições equivalentes.

**Exigência:** comparar, quando pertinente:
- política aleatória;
- política fixa/heurística simples;
- rede sem evolução;
- evolução sem memória/herança;
- evolução com memória/herança;
- variante experimental completa.

Não é necessário executar todos os controles em toda experiência. O protocolo deve declarar qual hipótese cada contraste testa.

### S5. Métrica de diversidade genética não prova diversidade comportamental
**Severidade:** média.

O avaliador calcula distância genética entre cérebros. Genomas diferentes podem produzir comportamento equivalente; redes próximas podem produzir comportamento distinto em regiões específicas. A métrica não demonstra diversidade de estratégias, exploração ou causalidade.

**Exigência:** manter diversidade genética como uma dimensão e adicionar, quando necessário, diversidade comportamental medida por trajetórias, estados visitados, decisões, estratégias e respostas a situações equivalentes.

### S6. Média filho-pais não identifica herança causal
**Severidade:** média-alta.

A comparação agrega score, células e progresso de filhos em relação à média dos pais disponíveis. Não demonstra que uma memória específica foi herdada nem que ela explica a diferença. Também pode ser afetada por condições de avaliação não equivalentes entre gerações.

**Exigência:** rastrear origem de cada conteúdo herdado, disponibilidade, aceite, uso e resultado; testar descendentes com e sem esse conteúdo sob condições pareadas.

### S7. Tendência temporal não incorpora incerteza estatística
**Severidade:** média.

`learning_trend()` compara médias do primeiro e último terço e classifica direção por tolerância relativa. A análise não calcula incerteza da diferença, tamanho de efeito, intervalo de confiança ou estabilidade entre seeds. Valores ausentes são removidos antes da divisão em janelas, podendo aproximar observações de períodos diferentes.

**Exigência:** preservar alinhamento por geração e seed, reportar amostras e incerteza, e não converter uma tendência descritiva em veredito de aprendizagem comprovada.

### S8. Retenção não é o mesmo que aprendizagem contínua
**Severidade:** média.

A avaliação de retenção registra demonstração posterior em fase de avaliação. Sem um teste controlado, pode refletir familiaridade com a fase, memórias externas ainda disponíveis ou repetição do mesmo caminho. O agendador de reintrodução seleciona fases, mas não prova que a habilidade foi retida de forma independente do contexto original.

**Exigência:** separar retenção com contexto original, retenção após intervalo, retenção em contexto alterado e transferência para situação nova.

### S9. O relatório de pesquisa não certifica a integridade do tratamento
**Severidade:** média-alta.

A matriz registra configurações planejadas e resultados agregados. Falta um contrato único que confirme, por indivíduo e episódio, que o tratamento foi entregue, percebido, aceito, usado ou deliberadamente ignorado. A configuração ativada não equivale à exposição efetiva.

**Exigência:** anexar trilha de intervenção por indivíduo com estados distintos: configurada, disponibilizada, percebida, examinada, aceita, incorporada, usada e resultado observado.

## 4. Modelo de evidência recomendado

Toda conclusão experimental deve indicar explicitamente seu nível:

| Nível | O que a evidência permite afirmar |
|---|---|
| E0: observação | Um evento ou resultado foi registrado |
| E1: desempenho | A tarefa foi concluída ou uma métrica mudou |
| E2: retenção | O desempenho reapareceu após intervalo/retirada de ajuda |
| E3: generalização | O desempenho ocorreu em condição nova e validada |
| E4: transferência | Competência demonstrada numa origem foi aplicada numa tarefa-alvo diferente, com evidência de uso |
| E5: causalidade | Contraste controlado/contrafactual sustenta que a intervenção causou a diferença |

Um experimento pode produzir evidência E1 sem E2, E3, E4 ou E5. Isso não invalida o resultado: apenas impede uma conclusão mais forte do que os dados autorizam.

## 5. Testes de regressão propostos

Nenhum teste abaixo foi executado nesta auditoria.

1. Criar população em que a média melhora apenas porque indivíduos fracos são removidos; garantir que o relatório não classifique isso como aprendizagem individual.
2. Manter os mesmos indivíduos em episódios pareados e medir mudança dentro do indivíduo separadamente da mudança da coorte.
3. Produzir filho com score maior que os pais sem usar conhecimento herdado; garantir que a métrica não atribua a diferença à herança.
4. Marcar fase de treino como `novel`; exigir que manifesto de split detecte contaminação/ID duplicado.
5. Marcar duas revisões da mesma fase como treino e avaliação; exigir política explícita para dependência por família/revisão.
6. Fornecer resultado-alvo concluído sem recuperação/uso da habilidade; classificar como sucesso de tarefa, não transferência causal.
7. Registrar habilidade herdada de membro de origem diferente; preservar a distinção entre transferência individual, hereditária e social.
8. Disponibilizar habilidade, mas o indivíduo ignorá-la; garantir que recebimento não seja contado como aceite ou uso.
9. Comparar transferência com memória habilitada e desabilitada sob seeds/fases pareadas; preservar resultados por par.
10. Criar controle aleatório, controle heurístico, rede fixa e evolução com ablações; garantir que cada contraste declare a hipótese testada.
11. Criar redes geneticamente diferentes com trajetórias idênticas; garantir que diversidade genética não seja rotulada como diversidade comportamental.
12. Criar redes geneticamente semelhantes com trajetórias diferentes; garantir que métrica comportamental detecte a diferença.
13. Inserir gerações ausentes/intermediárias na série; garantir que janelas temporais não sejam compactadas silenciosamente.
14. Usar poucos seeds com médias divergentes; exigir que relatório exponha contagem e incerteza e evite conclusão forte.
15. Demonstrar habilidade numa fase, retirar a memória externa e testar retenção após intervalo.
16. Reintroduzir a mesma habilidade em fase com layout alterado, preservando a mecânica; testar generalização sem reutilizar o mesmo caminho.
17. Fazer a intervenção estar configurada mas não entregue ao indivíduo; garantir que relatório não registre exposição.
18. Fazer a intervenção ser entregue, percebida, rejeitada e nunca usada; preservar cada estado e não atribuir sucesso à intervenção.

## 6. Prioridade arquitetural recomendada

1. Separar desempenho, aprendizagem individual, seleção, retenção, generalização, transferência e causalidade nos relatórios.
2. Criar manifesto validável de conjuntos de treino/avaliação/novidade e suas relações.
3. Ligar transferência à trilha de recuperação, aceite, uso e consequência, sem inferir uso por conclusão.
4. Adicionar análises pareadas por indivíduo/seed e controles/ablação conforme a hipótese.
5. Medir diversidade comportamental separadamente da diversidade genética.
6. Exigir proveniência de exposição real a intervenções.
7. Só emitir conclusões científicas fortes quando o nível de evidência correspondente estiver satisfeito.

## 7. Limites desta auditoria

- Inspeção estática da branch indicada.
- Nenhum experimento novo foi executado.
- Nenhuma contaminação de coorte foi reproduzida.
- Nenhum teste foi executado.
- Nenhum código de produção ou teste foi modificado.
- Nenhum CI, PR ou merge foi iniciado.
- `main` permanece intocada.
