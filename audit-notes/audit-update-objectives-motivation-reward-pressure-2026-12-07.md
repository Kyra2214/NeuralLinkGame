# Auditoria de objetivos, motivação, recompensas e pressões comportamentais
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base inspecionada:** `347ae8f48d0d729097a32e3d4b37854a18673ec7`  
**Escopo:** inspeção estática de objetivos, score, pressão de exploração, avaliação e seleção evolutiva. Nenhum teste foi executado.

## 1. Resumo executivo

A arquitetura mantém uma separação parcial correta: o grafo de objetivos e o sistema de objetivos verificam o sucesso da missão, enquanto a configuração padrão do executor A→B não expõe o vetor de direção/distância de B ao cérebro. A avaliação estável também não usa distância a B; seu progresso é binário (missão concluída ou não).

Entretanto, o comportamento ainda é influenciado por recompensas e penalidades externas que podem criar prioridades indiretas. Descobertas globais pagam +2, ausência prolongada de descoberta global pode gerar -10, inatividade pode gerar -50 e caminhos explicitamente reportados como errados podem gerar -1. No modo de ranking padrão, o score bruto é o primeiro critério de seleção. Portanto, embora B não seja entregue como direção neural, a pressão evolutiva não é neutra: ela pode privilegiar descoberta global e evitar eventos penalizados.

## 2. Achados

### M1. B é avaliado pelo sistema de objetivos, mas não é um vetor de orientação neural no fluxo padrão
**Severidade:** média; distinção arquitetural importante.

`ObjectiveSystem` recebe o `ObjectiveGraph`, conhece alvos, pré-condições, pós-condições e dependências, e verifica conclusão. A fase pode ser declarada vencida sem fornecer ao cérebro coordenadas, distância ou direção do objetivo. Auditorias anteriores confirmaram que a fábrica A→B exclui os sensores de objetivo e filtros de proximidade/raios correspondentes no fluxo padrão.

Isso preserva a distinção entre o árbitro que sabe se a missão terminou e o indivíduo que precisa descobrir como agir. Porém, o executor ainda usa o estado do objetivo para terminar o episódio e registrar sucesso, o que é necessário para avaliação externa.

### M2. O grafo de objetivos descreve uma missão fixa, não um currículo escolhido pelo indivíduo
**Severidade:** alta para autonomia motivacional.

Os objetivos têm tipo, alvo, pré-requisitos, condições e grupos `all/any`. O `ObjectiveSystem.update()` percorre o grafo, ativa objetivos elegíveis e avalia automaticamente condições. Não há uma decisão neural geral para criar objetivos próprios, escolher entre objetivos alternativos, abandonar um objetivo ou formular uma meta instrumental.

No modo cooperativo, o quadro compartilhado permite claims/leases, mas o sistema de objetivos tenta reivindicar automaticamente objetivos elegíveis. Isso não equivale a negociação neural de prioridades ou escolha deliberada de tarefa.

### M3. O score contém incentivos comportamentais externos e a seleção padrão os usa diretamente
**Severidade:** alta para pressão evolutiva.

A política de score registra:
- descoberta global nova: **+2**;
- descoberta já conhecida: **0**;
- caminho explicitamente reportado como errado: **-1**;
- morte: **-1**.

Além disso, o executor pode aplicar pressão de exploração (**-10 por limiar sem descoberta global**) e inatividade (**-50 após dez passos sem deslocamento nem interação relevante**). A penalidade contextual D9 também pode atuar sobre repetição improdutiva comprovada.

O usuário já definiu que exploração válida não deve ser penalizada só por não chegar a B nem por não produzir imediatamente uma descoberta global. O código atual protege células individualmente novas e algumas interações relevantes da pressão no tick correspondente, mas o relógio de pressão é baseado no último marco de descoberta global validada. Isso deixa uma tensão: investigação legítima que não cruza célula nova nem gera um dos eventos reconhecidos pode continuar sujeita à pressão.

### M4. O ranking padrão é score-first; conclusão da missão não é prioridade primária nesse modo
**Severidade:** alta para alinhamento entre sucesso e seleção.

`EvolutionCoordinator` usa `ranking_mode="score"` por padrão. Nesse modo, `PopulationEvaluator` ordena primeiro pelo score bruto; conclusão, sobrevivência, mortes, caminhos errados, passos e novidade genética entram como desempates.

O modo `stable` é diferente: a chave reavaliável começa por conclusão/progresso binário, depois descobertas individuais, células distintas e métricas locais. Nesse modo, completar a missão tem prioridade sobre score bruto. Mas é opt-in; não é o padrão.

Consequência: no padrão atual, um indivíduo com score maior pode superar outro que concluiu a missão, dependendo dos valores. Isso não é equivalente a dizer que o sistema seleciona prioritariamente quem resolve a missão.

### M5. O ranking estável reduz a dependência do estado global, mas ainda contém preferências normativas
**Severidade:** média-alta.

O modo `stable` exclui `discovery.new` e `exploration.pressure` do score estável, evitando que a mesma trajetória receba ranking diferente só porque o estado global mudou. Ainda assim, ele prioriza:
1. conclusão da missão;
2. descobertas individuais;
3. quantidade de células distintas;
4. sobrevivência, mortes, caminhos errados, passos e novidade genética.

Isso é reavaliável, mas não neutro. Premia exploração espacial e conclusão conforme critérios definidos externamente. Não mede diretamente qualidade de hipótese, explicação causal, utilidade de ferramenta, aprendizagem retida ou generalização.

### M6. A conclusão de objetivos pode ocorrer por efeitos automáticos, sem intenção equivalente do indivíduo
**Severidade:** alta para validade da aprendizagem.

Para objetivos `COLLECT`, o sistema coleta o item quando há contato físico e o adiciona ao inventário. Para `REACH`, basta entrar na zona-alvo. Para `ACTIVATE`, o sistema verifica estado aberto/concluído, que pode ter sido produzido por regra declarativa do cenário. Essas condições são avaliadores válidos de missão, mas não provam que o indivíduo compreendeu o objeto, decidiu interagir, escolheu ferramenta ou aprendeu a mecânica.

A conclusão deve ser mantida como sucesso externo da missão, sem convertê-la automaticamente em habilidade cognitiva específica.

### M7. Inatividade e ausência de descoberta são conceitos diferentes, mas podem produzir pressão cumulativa
**Severidade:** alta para autonomia.

A inatividade de -50 depende de ausência de deslocamento e de eventos relevantes reconhecidos, enquanto a pressão de exploração de -10 depende do tempo desde o último marco verde global, com proteção por célula individualmente desconhecida ou informação produzida reconhecida no passo. São mecanismos diferentes, mas ambos podem afetar score e, no ranking padrão, seleção.

Uma investigação estacionária pode ser produtiva sem gerar deslocamento nem um evento já reconhecido. A regra de inatividade não possui um contrato universal para reconhecer exame, tentativa de interação, observação comparativa, hipótese, teste ou espera deliberada. Isso pode transformar uma investigação legítima em penalidade.

## 3. Contrato motivacional necessário

- B define somente a condição externa de sucesso da missão; não fornece vetor, rota, distância, preferência temporal nem currículo.
- O indivíduo pode desenvolver objetivos instrumentais próprios, revisar prioridades e abandonar hipóteses sem punição automática.
- Exploração espacial, investigação de objeto, teste de ferramenta, observação causal, consulta de memória e cooperação são formas distintas de atividade válida.
- Ausência de descoberta global não é prova de improdutividade.
- Imobilidade não é prova de inatividade cognitiva.
- Recompensas de descoberta devem registrar o que foi descoberto e sua evidência, sem ensinar que apenas células inéditas têm valor.
- Conclusão de missão é um resultado externo; não prova sozinha a habilidade causal que produziu o resultado.
- Cada recompensa/penalidade deve ser rastreável à regra, evidência, destinatário, tick e impacto no ranking.
- Critérios de seleção precisam ser explicitamente separados de métricas de avaliação; não trocar o padrão sem decisão do usuário e evidência experimental.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado.

1. Confirmar que o cérebro não recebe posição, distância, vetor, rota ou sinal equivalente de B no fluxo padrão.
2. Alterar coordenadas de B mantendo observações locais iguais e verificar que a ação neural não recebe diferença direta.
3. Verificar que o árbitro pode reconhecer sucesso sem expor o objetivo ao indivíduo.
4. Criar objetivos alternativos e provar que a escolha/ordem não é atribuída ao indivíduo enquanto o grafo continuar sendo executado automaticamente.
5. Distinguir conclusão por contato automático de interação intencional aprendida.
6. Garantir que `COLLECT` não prove uso deliberado de ferramenta nem compreensão do item.
7. Garantir que `ACTIVATE` por regra de cenário não seja registrada como habilidade neural de ativação.
8. Testar investigação estacionária com observações, hipóteses e tentativas relevantes, sem penalidade de inatividade.
9. Testar exploração válida que não cruza célula nova e não produz evento conhecido, evitando pressão indevida.
10. Testar longos períodos sem descoberta global, mas com experimentos controlados produtivos.
11. Separar pressão por descoberta global de avaliação de aprendizagem individual.
12. Verificar que a mesma evidência local recebe o mesmo tratamento quando a memória global muda.
13. Demonstrar em teste que `score` padrão é score-first e `stable` prioriza conclusão; manter explícita a escolha de modo.
14. Criar cenário em que indivíduo A conclui a missão e B acumula score de exploração maior; verificar ranking nos dois modos.
15. Garantir que métricas de missão não sejam promovidas automaticamente a evidência de habilidade causal.
16. Auditar todo produtor de recompensa/penalidade para garantir proveniência, motivo e consequência.
17. Testar morte, limite de vida e score floor separadamente para que uma penalidade de score não seja confundida com falha cognitiva.
18. Testar atividade cooperativa e investigação compartilhada sem converter automaticamente claim de objetivo em prioridade neural.

## 5. Prioridade sugerida

1. Tornar visível e auditável o contrato efetivo de recompensas, penalidades e ranking de cada experimento.
2. Distinguir exploração, investigação, descoberta e inatividade com eventos extensíveis, não allowlists frágeis.
3. Garantir que atividade investigativa válida possa continuar sem movimento ou descoberta global imediata.
4. Manter B estritamente no árbitro de sucesso, sem orientação neural ou incentivo de proximidade.
5. Separar sucesso de missão de evidência de habilidade aprendida.
6. Deixar explícito que o indivíduo pode formular e revisar objetivos instrumentais sem receber uma agenda fixa do executor.

## 6. Limites desta rodada

- Inspeção estática dos arquivos `objectives.py`, `domain/objectives.py`, `domain/scoring.py`, `evolution/evaluation.py`, `evolution/exploration.py`, `engine/individual_planning.py` e `evolution/coordinator.py`.
- A branch de auditoria foi consultada pelo SHA exato; a referência nominal apresentou falha transitória no endpoint de conteúdo, sem alteração de branch.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` permanece intocada.
