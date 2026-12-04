# Cérebro neural inicial

## Arquitetura

A primeira rede é uma MLP feedforward totalmente autoral, escrita com Python padrão:
- entradas: dimensão declarada pela SensorSuite (26 na configuração padrão do círculo);
- camadas ocultas: 16 e 12 neurônios;
- saídas: 2 valores direcionais;
- ativação inicial: tanh nas camadas ocultas e na saída;
- inicialização: Xavier/Glorot uniforme com semente controlada.

A rede valida dimensões e valores finitos, oferece propagação direta e traço de pré-ativações/ativações, cópia, vetor plano de parâmetros e serialização versionada.

## Aprendizado inicial escolhido

A primeira estratégia de aprendizado será evolução populacional dos pesos. Não haverá backpropagation ou gradiente descendente no primeiro ciclo. A rede individual apenas observa e decide; seleção, cruzamento e mutação serão implementados nas fases de população/evolução.

A rede inicial não tem estado recorrente. Memória temporal será avaliada depois, quando os desafios exigirem histórico.

## Conexão ao indivíduo

`ModularIndividual.attach_brain` exige que o tamanho de entrada corresponda ao SensorSuite e que a rede tenha duas saídas. `EpisodeRunner.run_brain` executa um episódio usando o cérebro conectado.

## Persistência e inspeção

`FileBrainRepository` salva JSON versionado em `brains/<brain_id>.json` por escrita atômica. `NetworkInspector` expõe tamanhos de camadas, pesos, biases, pré-ativações e ativações.

## Cobertura de ciclo de vida

Os contratos de inicialização determinística, clone independente, serialização/restauração, persistência atômica e inspeção de ativações possuem testes dedicados em tests/test_neural_network_lifecycle.py. Os cálculos numéricos e a referência independente permanecem em tests/test_neural_reference_calculations.py. Ambos ficam reservados à validação final desta execução.

## Limites

- Não existe aprendizado online ou backpropagation nesta primeira arquitetura.
- Não existe memória recorrente.
- Os experimentos numéricos e a comparação com referência independente estão escritos em `tests/test_neural_reference_calculations.py`, mas ainda não foram executados; a execução fica reservada à validação final.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.
