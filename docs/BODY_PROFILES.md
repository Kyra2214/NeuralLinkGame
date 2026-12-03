# Perfis corporais e interfaces sensório-motoras

## Objetivo

A Fase 20 demonstra que o corpo de um indivíduo pode mudar sem alterar a responsabilidade do cérebro, da população, da evolução ou da memória. O contrato entre corpo e cérebro é um vetor de observações de dimensão declarada e um vetor de ações com semântica identificada.

## Perfis implementados

| Perfil | Geometria | Ação | Observação padrão |
|---|---|---|---:|
| circle_v1 | CircleVisual + CircleCollider | direction_xy_v1, 2 saídas | 26 valores |
| rectangle_differential_v1 | RectangleVisual + RectangleCollider | differential_drive_v1, 2 saídas | 28 valores |

BodyProfile descreve IDs de corpo, visual, colisor, schema de ação, quantidade de saídas e schema ordenado dos sensores. A assinatura é consultável por ModularIndividual.body_profile e gravada nos metadados da população.

## Corpo retangular experimental

O corpo retangular usa origem local central e dimensões configuráveis. Seu colisor é independente do visual e pode ter largura/altura próprias. DifferentialDriveMovement interpreta as duas saídas como comando da roda esquerda e direita, normalizadas em [-1, 1]. A média determina velocidade linear e a diferença determina velocidade angular.

A ação é aplicada ao transform e ao PhysicsBody; o motor continua responsável por integrar a posição e resolver colisões. O motor suporta contatos retângulo-retângulo, retângulo-círculo e limites do mundo. Zonas circulares usam uma aproximação por raio envolvente para o corpo retangular, portanto a precisão de contato em cantos ainda deve ser avaliada na validação final.

## Sensores

A suite retangular mantém estado próprio, raios, contato, vetor da chegada e proximidade, adicionando BodyDimensionsSensor. Esse sensor fornece largura e altura normalizadas pelo limite configurado. O cérebro não consulta componentes diretamente: recebe apenas o vetor final produzido por SensorSuite.

O usuário pode substituir a suite padrão via metadata agent_sensors. O corpo pode ser escolhido em agent_body, por exemplo:

```json
{
  "agent_body": {
    "type": "rectangle",
    "width": 0.9,
    "height": 0.55,
    "collider_width": 0.9,
    "collider_height": 0.55,
    "max_wheel_speed": 1.0,
    "wheel_base": 0.72
  }
}
```

Sem agent_body, o círculo permanece como padrão. Sem agent_sensors, cada corpo recebe sua suite padrão.

## Compatibilidade neural e populacional

A MLP é criada usando SensorSuite.input_size e ModularIndividual.action_size. O contrato também valida action_schema. Assim, a população pode ser construída com corpos que declaram dimensões diferentes sem hardcode de 26 entradas. O perfil é armazenado nos metadados da população/checkpoint.

O corpo circular padrão permanece com 26 entradas e duas saídas direcionais. O corpo retangular padrão tem 28 entradas e duas saídas diferenciais. As duas MLPs têm topologias de entrada distintas; não se presume que seus pesos sejam diretamente intercambiáveis.

## Persistência

Snapshots de indivíduo passam ao schema 2 e guardam tipo de corpo, dimensões visuais/físicas, base entre rodas, comandos, sensores e estado físico. O leitor continua aceitando schema 1 como corpo circular, preservando compatibilidade retroativa. A validação de round-trip está coberta por testes escritos, ainda não executados.

## Limites e pendências

- A transferência de habilidades entre os dois corpos ainda não está definida nem demonstrada.
- Não há registry público de plugins de corpos; a extensão ainda passa pelas factories do indivíduo e carregador de fase.
- Zonas circulares usam raio envolvente para o corpo retangular.
- A física retangular não inclui CCD, polígonos arbitrários nem solver de empilhamento.
- Robôs articulados, humanoides e animais ficam adiados até os fundamentos serem validados.
- Nenhum teste, build ou experimento foi executado durante esta etapa, conforme a regra do projeto.


## Registro de transferência de habilidades

O SkillLedger registra, junto à evidência, o body_id, action_schema e schema ordenado dos sensores do indivíduo que demonstrou a habilidade. SkillTransferRegistry compara o perfil de origem com o perfil de destino usando regras explícitas. As regras iniciais cobrem navegação até objetivo, prevenção de perigos e aproximação de itens, desde que os dois perfis exponham os sensores e schemas de ação exigidos.

A avaliação registra elegibilidade semântica, não uma transferência automática de pesos. Como o círculo tem 26 entradas e o retângulo 28, os parâmetros da MLP não são copiados diretamente. Um mecanismo de adaptação de política/representação entre topologias permanece pesquisa futura.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.
