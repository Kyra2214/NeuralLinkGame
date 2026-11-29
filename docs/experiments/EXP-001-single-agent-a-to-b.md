# EXP-001: Indivíduos, uma regra, A até B

- **Status:** configuração inicial executada; ciclo de vida com cinco indivíduos simultâneos especificado, implementação pendente.
- **Data:** 2026-11-29
- **Objetivo explícito:** "Saia do ponto A e chegue ao ponto B."

## Ambiente e regras confirmadas

| Parâmetro | Configuração |
|---|---:|
| Indivíduos simultâneos por geração | **5** |
| Mundo | 400 × 400 unidades |
| Ponto A | (0, 200) |
| Ponto B | (300, 200) |
| Distância geométrica A-B | 300 unidades |
| Passo fixo | 1/60 s |
| Velocidade máxima do corpo | 60 unidades/s |
| Deslocamento máximo nominal | 1 unidade por tick |
| Obstáculos | Nenhum |
| Objetivos | Um único objetivo REACH |
| Limite de passos por vida | **1.000** |
| Limite de pontuação de vida | **-30 pontos** |
| Condição de morte | Atingir -30 pontos ou completar 1.000 passos, o que ocorrer primeiro |
| Renascimento | Novo indivíduo no ponto A |
| Herança | Acesso à memória coletiva acumulada pelas gerações anteriores |
| Encerramento do experimento | Primeiro indivíduo que alcançar B |

A população opera com cinco indivíduos ativos simultaneamente. Quando um indivíduo morre por qualquer uma das duas condições, sua experiência deve ser preservada e um substituto deve nascer em A, mantendo a população-alvo de cinco indivíduos ativos. O experimento não tem limite de gerações definido nesta especificação: continua até alguém alcançar B ou até uma condição externa de interrupção.

O espaço de movimento é o mapa, sem corredor, trilha, waypoints ou rota prescrita. Todos recebem a mesma regra única. A memória coletiva é compartilhada como conhecimento e evidência, não como uma ordem para repetir cegamente o comportamento de outra geração.

## Referência de eficiência

O menor percurso geométrico entre A e B mede 300 unidades. Como o deslocamento máximo nominal é de uma unidade por tick, **300 passos retos** é a referência teórica de melhor caso. Desvios, mudanças de direção, aceleração insuficiente ou ações que não produzam deslocamento podem aumentar a quantidade de passos.

A referência de 300 passos é uma meta de comparação, não uma instrução entregue aos indivíduos. Eles não recebem uma rota nem a ordem de andar reto.

## Ciclo de vida esperado

1. Iniciar cinco indivíduos em A.
2. Cada indivíduo observa o ambiente e escolhe livremente suas ações.
3. Registrar ações, observações, consequências, pontuação e progresso.
4. Encerrar a vida individual quando a pontuação atingir -30 ou quando completar 1.000 passos.
5. Preservar as experiências do indivíduo eliminado na memória coletiva.
6. Criar um novo indivíduo em A, com acesso à memória coletiva, para recompor cinco indivíduos ativos.
7. Se qualquer indivíduo alcançar B, interromper novas ações e registrar o vencedor, sua geração, seus passos e o histórico de gerações.

A implementação deverá definir deterministicamente a ordem dos eventos quando morte e chegada ocorrerem no mesmo tick. A chegada ao objetivo deve ser verificada antes de qualquer substituição do indivíduo vencedor.

## O que o agente recebe

A única regra explícita do experimento é chegar ao ponto B. O indivíduo utiliza a suíte sensorial configurada pelo projeto e uma rede neural. O destino é uma entidade de objetivo do ambiente, não uma coordenada entregue diretamente como ação.

Não se deve confundir memória coletiva com aprendizado já implementado. A execução inicial abaixo usou pesos aleatórios e não demonstrou evolução entre gerações. O novo ciclo precisa implementar persistência, consulta e herança real das experiências antes de ser considerado funcional.

## Primeira execução local reportada: baseline preliminar

Esta execução anterior usou **um indivíduo e 10.000 passos**, portanto não corresponde às regras atuais. Ela permanece documentada como baseline histórica e não valida o ciclo de vida agora especificado.

**Ambiente:** Termux, Android aarch64, Python 3.14.10, pytest 9.2.0.  
**Seed:** 7.  
**Limite usado:** 10.000 passos.

### Testes de configuração

Comando:

```bash
python -m pytest tests/test_single_goal_experiment.py -v
```

Resultado reportado: **2 passed, 0 failed**, em 0,38 s. Foi reportado um aviso de depreciação do alias `CallSpec2` importado pelo plugin AnyIO.

### Execução do indivíduo

| Medida | Resultado |
|---|---:|
| Status | timeout |
| Motivo | step_limit |
| Passos executados | 10.000 |
| Posição inicial | (0,000; 200,000) |
| Posição final | (399,500; 0,111) |
| Ponto B | (300,000; 200,000) |
| Distância restante | 223,284 |
| Pontuação final | 0 |

O indivíduo não alcançou B. Os pesos da rede eram aleatórios e não foram atualizados. Esse resultado não mede aprendizado autônomo ou evolução.

## Critérios de validação da implementação do ciclo

- Exatamente cinco indivíduos ativos no início.
- Os cinco nascem em A e recebem somente a regra de alcançar B.
- Cada vida termina por -30 pontos ou 1.000 passos, sem confundir ticks globais com passos individuais.
- Cada morte preserva o histórico e gera um substituto em A.
- A população retorna a cinco indivíduos ativos após cada substituição.
- O novo indivíduo consegue consultar experiências positivas e negativas de gerações anteriores.
- Nenhum registro de memória é apagado na morte.
- A chegada de qualquer indivíduo encerra o experimento e registra o vencedor.
- A comparação registra passos efetivos; 300 passos retos é a referência teórica, não um caminho prescrito.
- O experimento pode ser interrompido externamente para segurança operacional, sem declarar isso como vitória.

## Próxima etapa

Implementar e testar o gerenciador de ciclo de vida e renascimento sobre a infraestrutura de população existente. A implementação deve separar pontuação de vida, contador individual de passos e tick global da simulação. Em seguida, integrar a memória coletiva persistente e o critério de vitória global.

## Arquivos relacionados

- Cenário: `src/neural_link_game/examples/reference_maps.py`, função `create_single_goal_400_phase`.
- Executor preliminar: `src/neural_link_game/examples/run_single_goal.py`.
- Testes de configuração: `tests/test_single_goal_experiment.py`.
- Visão de memória e sobrevivência: `docs/Comportamento do Indivíduo e Regras de Sobrevivência.md`.
