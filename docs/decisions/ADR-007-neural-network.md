# ADR-007: primeira arquitetura neural e estratégia de aprendizado

- **Estado:** aceita para o primeiro cérebro
- **Data:** 2026-11-28

## Contexto

O projeto precisa de um cérebro próprio, inspecionável e evolutivo, sem delegar o mecanismo neural a bibliotecas prontas.

## Decisão

- Começar com MLP feedforward em Python padrão, sem NumPy/PyTorch.
- Usar 26 entradas na suite padrão do círculo, duas saídas direcionais e camadas ocultas 16/12.
- Usar tanh e inicialização Xavier uniforme com seed.
- Não incluir estado recorrente nesta primeira rede.
- Usar evolução populacional dos pesos como estratégia inicial de aprendizado; gradiente/backpropagation não será a primeira estratégia.
- Separar inferência neural de seleção, mutação e cruzamento, que pertencem às fases de evolução.

## Consequências

- O cérebro pode ser clonado, inspecionado e persistido antes da evolução.
- Alterações no tamanho da SensorSuite exigem configuração de rede compatível.
- O desempenho matemático ainda precisa de validação final.
