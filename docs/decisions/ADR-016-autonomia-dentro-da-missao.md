# ADR-016: autonomia cognitiva dentro de uma missão autorizada

- **Status:** Aceito
- **Data:** 2026-12-03

## Contexto

O NeuralLinkGame deve receber um ambiente preparado pelo usuário e um objetivo explícito. No laboratório atual, o exemplo é um mapa com origem A e destino B. O usuário não pretende ensinar o caminho, fornecer uma sequência de ações ou ajustar manualmente as capacidades do agente para cada tentativa.

Desligar curiosidade, memória, exploração ou outras capacidades para facilitar um experimento mudaria artificialmente o próprio cérebro que se deseja avaliar. O teste pretendido é observar o sistema completo diante de um objetivo que ele ainda não sabe resolver.

## Decisão

O fluxo de operação é:

1. O usuário prepara ou seleciona o ambiente/mapa.
2. O usuário define o objetivo e as permissões daquele ambiente.
3. O usuário pressiona **GO**.
4. O Neural assume as decisões necessárias para tentar cumprir a missão.
5. O sistema registra o processo, as evidências de aprendizagem e o resultado.

Dentro do escopo autorizado, o Neural escolhe por conta própria o que observar, explorar, investigar, lembrar, testar, reutilizar e como agir. Não recebe rota, estratégia, sequência de movimentos ou instrução passo a passo.

O usuário não precisa controlar as decisões cognitivas durante a execução. Todas as capacidades cognitivas disponíveis permanecem ativas: curiosidade, exploração, memória, descoberta, aprendizagem e adaptação. Não criar interruptores, flags, modos ou configurações para desligar essas capacidades.

## Limite de autonomia

A autonomia de decisão é ampla **dentro da missão autorizada**, mas não concede autoridade operacional fora dela. O Neural não inicia missões por conta própria, não troca o mapa ou o objetivo, não altera a configuração do ambiente e não ultrapassa permissões concedidas pelo usuário.

Portanto, a regra não é “o agente não tem autonomia”. A regra é: o usuário autoriza o contexto e o objetivo; o Neural tem autonomia para descobrir como agir dentro desse contexto.

## Avaliação

- Não ensinar caminhos nem injetar estratégias.
- Não desligar capacidades cognitivas para criar grupos artificiais de comparação.
- Avaliar o comportamento com ambientes, objetivos, sementes e métricas, mantendo as capacidades ativas.
- Registrar separadamente exploração, descobertas, conhecimento, retenção, reutilização, adaptação, progresso e conclusão.
- Uma falha em chegar ao destino é dado para investigar o cérebro, não motivo para entregar a solução ao agente.
- Uma chegada ao destino, isoladamente, não prova aprendizagem.

## Consequências

A interface futura deve tornar simples preparar o mapa, definir o objetivo e iniciar a execução com GO. Durante a missão, deve priorizar observabilidade e resultados, não controles manuais de capacidades ou de decisões passo a passo.

Esta decisão complementa ADR-015: a missão fornece o objetivo; o agente descobre a solução com todas as suas capacidades disponíveis.
