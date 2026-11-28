# Sensores e observações

## Contrato

Cada sensor declara um `SensorDescriptor` com nome, dimensão de saída e descrição. `SensorSuite` concatena os vetores em ordem estável, verifica dimensão e rejeita valores não finitos. O tamanho total é consultável por `input_size`.

## Suite inicial do círculo

| Sensor | Saídas | Conteúdo |
|---|---:|---|
| SelfStateSensor | 4 | Velocidade normalizada e seno/cosseno da orientação |
| RaySensor (8 raios) | 16 | Distância normalizada e categoria do primeiro colisor/zona |
| ContactSensor | 1 | Contato ou morte no passo anterior |
| GoalVectorSensor | 3 | Direção relativa e distância até a chegada dentro do alcance |
| ProximitySensor | 2 | Distância e categoria do inimigo/chave/porta/armadilha mais próximo |

Dimensão total inicial: **26 valores**.

## Percepção sem rota pronta

A fase e o editor conhecem o destino. O indivíduo não recebe uma sequência de posições nem o caminho pronto. O GoalVectorSensor só fornece um vetor relativo quando a chegada está dentro do alcance configurado. Os raios detectam colisores e zonas circulares, não o mapa completo.

## Extensão

Novos sensores implementam o protocolo `Sensor`, definem um descriptor de dimensão fixa e retornam uma tupla numérica. A suite pode combinar sensores diferentes sem acoplar o cérebro ao tipo de corpo.

## Limites

- O vetor de chegada inicial não considera oclusão por paredes.
- Os raios usam colisores/zona circular; não há visão por pixels nem semântica rica de imagem.
- O sensor de proximidade retorna apenas o alvo mais próximo da lista de tipos.
- A visualização dos raios no editor e a validação empírica dos valores estão reservadas para as etapas de laboratório/testes finais.
