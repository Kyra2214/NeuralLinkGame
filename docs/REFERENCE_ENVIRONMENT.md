# Primeiro ambiente de treinamento

## Mapas de referência

`examples/reference_maps.py` fornece dois mapas:
- `reference-simple-route`: percurso introdutório com início, chegada e obstáculos.
- `reference-alternative-route`: percurso com barreira girada e zona de perigo.
- `reference-exploration-return`: coleta um item distante e exige retornar ao ponto inicial.
- `reference-compound-interaction`: combina chave/porta, neutralização de guarda, transporte de caixa e chegada.

A fase conhece a posição da chegada para avaliar o objetivo. A observação entregue ao controlador contém somente estado próprio normalizado (posição e velocidade), sem coordenadas da chegada ou rota.

## Ações e observações iniciais

A ação contínua contém dois valores direcionais em [-1, 1]. (0, 0) funciona como freio. A observação inicial contém posição normalizada e velocidade do indivíduo. Sensores ambientais serão ampliados na Fase 10.

## Limites do episódio

`SimulationConfig` define passo fixo, semente, limite máximo de passos e, opcionalmente, limite máximo de duração simulada. O episódio termina por conclusão dos objetivos, falha do agente/objetivo, limite temporal ou limite de passos. Os dois limites de timeout são registrados separadamente no motivo e no evento `episode.timeout`. O resultado inclui trajetória em memória e no registro JSON, além de eventos, observações, ações, traces e estados inicial/final. A trajetória registra a posição inicial no tick 0 e uma posição por tick simulado.

## Execução

```bash
python -m pip install -e .
python -m neural_link_game.examples.run_reference --map simple --seed 42 --max-steps 10000 --output data/episodes/reference.json
```

O controlador aleatório usa uma semente própria e reproduzível. Ele é uma referência de exploração, não uma solução esperada para os mapas.

## Testes

Os mapas e comandos foram escritos, mas não executados nesta etapa. A validação de execução e comparação de resultados permanece reservada para a etapa final do roadmap.


## Desafios compostos da Fase 17

`examples/reference_maps.py` também fornece `create_exploration_return_phase()` e `create_compound_interaction_phase()`. Esses mapas são referências declarativas para explorar retorno e combinação de interações. Eles foram adicionados ao código, mas não executados; a validade operacional e o equilíbrio permanecem reservados para a etapa final de validação.


## Adendo de validação — 2026-12-03

A suíte Python completa foi executada no CI #270 (491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados; [execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)). Isso atualiza o estado de execução dos testes automatizados do repositório, mas não significa que todos os mapas de referência tenham sido executados como episódios completos nem que agentes tenham aprendido a resolvê-los. A regressão multi-geração específica está documentada em [AUDIT_MULTI_GENERATION_REGRESSION_2026-12-03.md](audits/AUDIT_MULTI_GENERATION_REGRESSION_2026-12-03.md).
