# Sensor de mapa individual e decisão enriquecida sobre ofertas espaciais

Módulo: `neural_link_game/engine/individual_map.py`. Integração: `EpisodeRunner` (`individual_map_sensor_enabled`) e `examples/run_a_to_b_population.py` (`--individual-map-sensor`, desligado por padrão).

## Fonte dos dados
O mapa contém só o que esta vida conhece: células herdadas da linhagem, células que o próprio indivíduo alcançou e descobertas do chat que ele aceitou. O mapa global da população nunca é consultado. O cache é incremental (sem SQL por passo): é semeado uma vez, na primeira observação, a partir de `spatial_map_knowledge`, e depois atualizado em `_record_spatial_visit` (visita própria) e `accept_collective_map_message` (chat aceito). Células herdadas ou aceitas não contam como visita.

## Entradas (20, todas em [0, 1])
1. Posição própria normalizada (x, y): 2 valores.
2. Extensão conhecida e contígua em 8 direções (E, NE, N, NO, O, SO, S, SE), limitada a 16 células: 8 valores.
3. Densidade de células conhecidas em 8 setores angulares num raio de 5 células: 8 valores.
4. Visitas próprias à célula atual (saturam em 10): 1 valor.
5. Tamanho do mapa conhecido sobre o total de células do mundo: 1 valor.

## Compatibilidade
Ordem da observação: sensores, decisão do chat (3), mapa individual (20). Novas entradas ficam ao final, de modo que `_expand_brain_inputs` (pesos novos zerados) preserva o significado das entradas antigas. Com o sensor ligado a rede ganha 20 entradas; sem ele nada muda. `EpisodeRunner.extra_input_size` e `extra_output_size` parametrizam o contrato do cérebro. O mapa e a flag são preservados por `reset()`.

## Limites
Não executado; testes em `tests/test_individual_map.py` reservados à validação final. O custo por passo (até ~128 consultas de extensão e ~100 de densidade em conjunto) deve ser medido em smoke curto antes de qualquer experimento.

## Decisão enriquecida sobre ofertas espaciais (D7)
Ativada por `EpisodeRunner.spatial_chat_enriched_enabled` (exige `spatial_chat_decision_enabled`) ou `--enriched-chat-decision` no executor (somente memória 2+X; padrão desligado). Acrescenta 5 entradas no fim da observação, na ordem: sensores, decisão do chat (3: presença, dx, dy), mapa individual (20), contexto da oferta (5).

Contexto da oferta (todas em [0, 1]): distância até a célula oferecida (normalizada pela diagonal do mundo); se a célula já é conhecida; fração dos 8 vizinhos desconhecidos; idade da oferta (ticks desde o envio, saturando em 400); quantidade de ofertas pendentes (satura em 5). Tudo vem do mapa individual; o mapa global não é consultado.

A saída de aceitar/ignorar passa a valer para a oferta que estava em vista quando a rede decidiu (`_viewed_offer_id`). Se ela já não estiver pendente, nada é resolvido. Sem o modo enriquecido o comportamento anterior (primeira oferta pendente na hora da decisão) é preservado. Testes em `tests/test_individual_map.py`, não executados.


## Adendo de validação — 2026-12-03

As frases anteriores que diziam que os testes automatizados estavam “reservados para a validação final” descrevem o estado da documentação na data original e estão superadas quanto à execução da suíte Python. O CI #270 executou o conjunto completo de testes do repositório: 491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados ([execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)).

O log não apresenta uma contagem individual por subsistema, portanto este resultado não deve ser interpretado como prova de que cada requisito descrito neste documento está coberto por um teste específico. O workflow não executa JUnit/Kotlin, testes instrumentados ou validação em aparelho. Experimentos empíricos, benchmarks e cenários físicos mais amplos continuam pendentes quando não houver evidência específica registrada.
