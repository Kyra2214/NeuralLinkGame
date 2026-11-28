# ADR-005: política inicial de evolução

**Estado:** aceita para a primeira implementação, sujeita a revisão após os experimentos finais.  
**Data:** 2026-11-28

## Contexto

A Fase 14 precisa produzir gerações reproduzíveis sem misturar a pontuação de descobertas com métricas de eficiência, conclusão e sobrevivência. Também é necessário preservar linhagem, diversidade observável e capacidade de retomar execuções.

## Decisões

1. O score acumulado permanece o critério primário de ranking, conforme as regras iniciais do projeto.
2. Conclusão, sobrevivência, mortes, erros, passos e novidade genética são critérios secundários de desempate. Eles não substituem nem reescrevem o score.
3. A política inicial mantém 50% da população como progenitores, com mínimo configurável de dois quando possível.
4. Elitismo é configurável, mas começa desativado (`elite_count=0`). Quando habilitado, copia os indivíduos de maior ranking, independentemente da ordem do conjunto farthest-first usado para reprodução por mutação.
5. A primeira reprodução usa mutação gaussiana determinística nos parâmetros da MLP.
6. Cruzamento de parâmetros fica desativado na primeira versão. Não há ainda uma regra de recombinação demonstrada como segura para pesos e biases desta topologia.
7. A diversidade é medida por distância euclidiana entre vetores de parâmetros. Após a seleção dos sobreviventes, a reprodução forma um conjunto de até quatro progenitores pelo método farthest-first: começa pelo melhor rankeado e escolhe sucessivamente o genoma mais distante do conjunto já selecionado. O tamanho do conjunto é configurável e persistido. Isso preserva diversidade disponível entre os sobreviventes sem ignorar a aptidão primária.
8. A estagnação acompanha o melhor score e a geração exata da última observação.
9. Checkpoints são gravados no início da geração seguinte, junto com avaliação, seleção, diversidade, linhagem, histórico e parâmetros necessários para retomar o ciclo.

## Consequências

- A execução inicial é simples, reproduzível e inspecionável.
- A mutação pode degradar uma linhagem; os relatórios e a genealogia preservam evidências para comparação.
- O cruzamento permanece desligado. A política farthest-first reduz a concentração de progenitores, mas não garante diversidade quando os sobreviventes já possuem genomas iguais ou muito próximos.
- Os valores padrão são parâmetros experimentais, não afirmações de que 50% seja a taxa ótima.

## Revisão

Revisar após a implementação do laboratório e dos experimentos controlados. Comparar variantes de seleção, elitismo, mutação, cruzamento e tamanhos do conjunto de progenitores sem apagar resultados negativos.
