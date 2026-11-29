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

## Limites

- Não existe aprendizado online ou backpropagation nesta primeira arquitetura.
- Não existe memória recorrente.
- Os experimentos numéricos e a comparação com referência independente estão escritos em `tests/test_neural_reference_calculations.py`, mas ainda não foram executados; a execução fica reservada à validação final.
