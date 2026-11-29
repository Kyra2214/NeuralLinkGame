# EXP-004: A → B com arquitetura 2+X e 10 indivíduos

## Finalidade

Registro documental do quarto experimento A→B. O objetivo foi observar a execução da arquitetura de memória 2+X com uma população ativa de dez indivíduos, alterando somente o tamanho da população em relação ao EXP-003.

Este documento preserva observações e conclusões humanas para orientar o desenho de experimentos futuros. **Não é memória dos agentes e não deve ser importado por eles.**

## Configuração

- Objetivo: encontrar B partindo de A.
- Arquitetura de memória: 2+X.
- População ativa: 10 indivíduos.
- Limite global: 5.000 rodadas da população.
- Limite de vida: 400 passos por indivíduo.
- Limite de pontuação para eliminação: -30.
- Ambiente: mapa A→B de 400 × 400.
- Ponto de nascimento A: (0, 200).
- Objetivo B definido pelo ambiente: (300, 200).
- Semente: 7 (padrão do executor).
- Resultado: B não foi encontrado nesta execução.

A posição de B é usada pelo ambiente para verificar a vitória, mas não deve ser usada para julgar a direção, a qualidade ou a intenção das decisões individuais. Os indivíduos não recebem localização, direção, distância ou rota até B.

## Resultado final

- 5.000 rodadas globais concluídas.
- 162 vidas criadas.
- 152 vidas encerradas antes da vitória.
- 10 indivíduos ativos no encerramento.
- Encerramento por limite global de rodadas (`max_population_steps`).
- Nenhum indivíduo encontrou B.

O encerramento de uma vida ao atingir 400 passos é o limite normal de duração configurado, não significa necessariamente eliminação por pontuação. A eliminação por pontuação ocorre ao atingir o limite de -30.

## Comparação com EXP-003

| Indicador | EXP-003 | EXP-004 |
|---|---:|---:|
| Arquitetura | 2+X | 2+X |
| População ativa | 5 | 10 |
| Rodadas globais | 5.000 | 5.000 |
| Vidas criadas | 81 | 162 |
| Vidas encerradas | 76 | 152 |
| Ativos no encerramento | 5 | 10 |
| B encontrado | Não | Não |

A quantidade de vidas criadas e encerradas dobrou junto com a população ativa. Esse resultado é compatível com o dobro de indivíduos participando dos mesmos 5.000 ciclos globais. Por si só, não demonstra aumento de eficiência de aprendizagem, melhoria da memória ou maior probabilidade de encontrar B.

## Observações de comportamento e linhagens

A execução apresentou grande heterogeneidade. Alguns indivíduos e linhagens acumularam pontuação e descobertas com consistência, enquanto outros tiveram pouca atividade pontuável ou encerraram a vida com pontuação negativa.

Entre os indivíduos ativos no encerramento, destacaram-se:

- **000152**, geração 1, descendente de 000095: +288 pontos.
- **000151**, geração 2, descendente de 000138: +152 pontos.
- **000150**, geração 2, descendente de 000138: +134 pontos.
- **000155**, geração 3, descendente de 000144: +108 pontos.
- **000156**, geração 3, descendente de 000144: +74 pontos.

As linhagens 000095 → 000152, 000138 → 000150/000151 e 000144 → 000155/000156 permaneceram representadas entre os indivíduos ativos no fim da execução. Isso é uma observação genealógica, não prova de superioridade hereditária nem de causalidade da memória.

Os relatórios intermediários mostraram descendentes de várias gerações e indivíduos de novas linhagens com resultados variados. Também houve indivíduos que atravessaram células sem receber pontuação de descoberta por elas.

## Como interpretar as métricas

Os campos exibidos no terminal não são equivalentes:

- **Pontos:** pontuação atual acumulada pelo indivíduo durante sua vida.
- **Descobertas:** incremento de descobertas pontuáveis no intervalo do relatório, não necessariamente o total da vida.
- **Células novas:** células que o indivíduo atravessou desde o relatório anterior; uma célula pode ser nova para ele e já ser conhecida pela população.
- **Deslocamento:** distância percorrida no intervalo do relatório.
- **Curiosidade:** métrica interna do arquivo de curiosidade, não é sinônimo de descoberta ou recompensa.

A regra de recompensa observada no código do experimento é +2 pela primeira descoberta global de cada célula e 0 quando a célula já foi descoberta pela população. O indivíduo recebe seu próprio resultado de recompensa, sem receber uma explicação sobre o conhecimento global da população.

Os totais de “células novas” dos indivíduos não podem ser somados para obter o número de células globalmente descobertas. Da mesma forma, os incrementos de descobertas exibidos nos relatórios não devem ser somados sem consultar a fonte global deduplicada.

## Limitações e conclusões

1. **O objetivo não foi concluído:** B não foi encontrado em 5.000 rodadas.
2. **População maior não significou vitória:** dobrar a população dobrou o número de vidas criadas e encerradas, mas não levou à descoberta de B.
3. **Não há comparação causal isolada de aprendizagem:** população foi a única variável planejada para mudar, mas dois experimentos não bastam para concluir que 5 ou 10 indivíduos seja melhor em eficiência, exploração ou aprendizagem.
4. **Não há métrica global consolidada neste registro:** os relatórios fornecidos não permitem afirmar o total exato de células únicas descobertas pela população. Isso exigiria consultar o registro global do experimento, que não é preservado como memória para execuções futuras.
5. **Não avaliar decisões com informação oculta:** posições e deslocamentos não podem ser classificados como bons ou ruins pela proximidade com B, pois essa informação não pertence ao conhecimento dos indivíduos.
6. **Arquitetura espacial posterior não foi testada:** esta execução ocorreu antes da integração de herança espacial completa e escolha neural voluntária de mensagens do chat. Portanto, não serve como validação dessas funcionalidades.

## Uso como referência

Este documento pode orientar perguntas, métricas e planejamento de novos experimentos. Não deve ser carregado como memória, evidência, habilidade ou conhecimento dos indivíduos.

**Regra de isolamento:** cada experimento novo começa com bancos e memória vazios. Não importar bancos SQLite, heranças, habilidades, descobertas, evidências, mensagens, logs de execução ou estados individuais de EXP-004. Somente esta documentação humana de observações pode ser consultada como referência de planejamento.

## Encerramento

EXP-004 ampliou a população ativa de cinco para dez indivíduos e permitiu observar mais vidas e linhagens durante o mesmo limite de rodadas globais. A execução terminou sem encontrar B. O principal resultado comparativo foi o aumento proporcional de vidas criadas/encerradas, sem evidência suficiente de melhora na eficiência de descoberta ou na aprendizagem.
