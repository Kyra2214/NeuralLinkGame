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
- A validação empírica dos valores e a conferência visual do overlay estão reservadas para as etapas de laboratório/testes finais.
- A depuração de sensores mostra os valores brutos dos sensores da suite; máscaras experimentais de observação (`ObservationMask`) e codificação cooperativa são aplicadas depois e não aparecem no overlay.

## Depuração visual

`rendering/sensor_debug.py` constrói um `SensorDebugFrame` por indivíduo a partir dos próprios sensores da `SensorSuite` (somente leitura) e `SensorDebugPainter` o projeta no Canvas:

- raios: segmento até o primeiro colisor/zona, cor pela categoria (sólido, inimigo, chegada, chave, perigo, outro); tracejado quando nada foi atingido dentro do alcance;
- `goal_vector` e `proximity_*`: seta até o alvo escolhido pelo sensor; tracejada e cinza quando o alvo está fora do alcance, ou seja, o cérebro não recebeu essa informação;
- círculos pontilhados com o alcance dos sensores de chegada e proximidade;
- anel vermelho quando o sensor de contato está ativo;
- leitura numérica por sensor com o intervalo `[início:fim]` no vetor de observação (visualizador neural).

Tecla **S** nos visualizadores `NeuralEpisodeViewer` e `PopulationViewer` (neste, apenas o indivíduo selecionado). Programaticamente: `TkWorldRenderer.show_sensors`.
