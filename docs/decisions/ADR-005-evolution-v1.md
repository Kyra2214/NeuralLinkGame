# ADR-005: política inicial de evolução

**Estado:** aceita para a primeira implementação, sujeita a revisão após os experimentos finais.  
**Data:** 2026-11-28

## Contexto

A Fase 14 precisa produzir gerações reproduzíveis sem misturar a pontuação de descobertas com métricas de eficiência, conclusão e sobrevivência. Também é necessário preservar linhagem, diversidade observável e capacidade de retomar execuções.

## Decisões

1. O score acumulado permanece o critério primário de ranking, conforme as regras iniciais do projeto.
2. Conclusão, sobrevivência, mortes, erros, passos e novidade genética são critérios secundários de desempate. Eles não substituem nem reescrevem o score.
3. A política inicial mantém 50% da população como progenitores, com mínimo configurável de dois quando possível.
4. Elitismo é configurável, mas começa desativado (`elite_count=0`).
5. A primeira reprodução usa mutação gaussiana determinística nos parâmetros da MLP.
6. Cruzamento de parâmetros fica desativado na primeira versão. Não há ainda uma regra de recombinação demonstrada como segura para pesos e biases desta topologia.
7. A diversidade é medida por distância euclidiana entre vetores de parâmetros e entra como desempate. Uma política ativa de nichos, distância mínima ou quota de diversidade fica pendente até existirem dados de experimento.
8. A estagnação acompanha o melhor score e a geração exata da última observação.
9. Checkpoints são gravados no início da geração seguinte, junto com avaliação, seleção, diversidade, linhagem, histórico e parâmetros necessários para retomar o ciclo.

## Consequências

- A execução inicial é simples, reproduzível e inspecionável.
- A mutação pode degradar uma linhagem; os relatórios e a genealogia preservam evidências para comparação.
- Sem cruzamento e sem política ativa de diversidade, pode ocorrer convergência prematura. Essa limitação está explicitamente pendente, não escondida como recurso concluído.
- Os valores padrão são parâmetros experimentais, não afirmações de que 50% seja a taxa ótima.

## Revisão

Revisar após a implementação do laboratório e dos experimentos controlados. Comparar variantes de seleção, elitismo, mutação, cruzamento e preservação de diversidade sem apagar resultados negativos.
