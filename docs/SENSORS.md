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

## Sensor opcional de limites do mundo

WorldBoundarySensor pode ser habilitado na metadata agent_sensors com a configuração {type: world_bounds, max_distance: 8.0}. O carregador injeta automaticamente os limites reais da fase. O sensor retorna quatro distâncias normalizadas e limitadas a [0, 1], na ordem esquerda, superior, direita e inferior. Ele é opcional para preservar a dimensão de 26 entradas dos agentes existentes.

## Extensão

Novos sensores implementam o protocolo `Sensor`, definem um descriptor de dimensão fixa e retornam uma tupla numérica. A suite pode combinar sensores diferentes sem acoplar o cérebro ao tipo de corpo.

## Limites

- O vetor de chegada inicial não considera oclusão por paredes.
- Os raios usam colisores/zona circular; não há visão por pixels nem semântica rica de imagem.
- O sensor de proximidade retorna apenas o alvo mais próximo da lista de tipos.
- A validação empírica dos valores e a conferência visual do overlay estão reservadas para as etapas de laboratório/testes finais.
- A depuração de sensores mostra os valores brutos dos sensores da suite; máscaras experimentais de observação (`ObservationMask`) e codificação cooperativa são aplicadas depois e não aparecem no overlay.

## Configuração e registro

Sensores podem ser ativados ou desativados omitindo-os ou incluindo-os na lista agent_sensors do metadata da fase. A ordem da lista define a ordem das entradas. ObservationMask e o codec cooperativo são aplicados depois da leitura dos sensores; o registro do episódio armazena o vetor efetivamente usado na decisão.

## Depuração visual

A geometria dos raios vem de `RaySensor.trace` (fonte única de `RaySensor.read`), e `GoalVectorSensor`/`ProximitySensor` expõem `nearest_target`. A visualização de depuração será implementada na interface Android (Fase 24) sobre essa geometria, para que raios, alvos e alcances nunca divirjam do que foi entregue ao cérebro.
