# Observatório do mapa espacial

O observatório gera um HTML local, independente de bibliotecas externas, usando o banco global `heritage.sqlite3` da arquitetura 2+X. Opcionalmente, também lê o SQLite da memória episódica (`individual_episodes`) para exibir o histórico integral das vidas. Ambos os bancos são abertos em modo somente leitura.

## O que é exibido

- Cada célula com observação espacial registrada no banco global.
- Quantidade de passagens registradas por célula.
- Indivíduos e gerações associados a cada célula.
- Trajetória registrada por indivíduo e episódio.
- Última posição registrada de cada vida.
- Filtro por indivíduo e opções para ligar/desligar trajetórias, posições e grade.
- Histórico integral de cada vida, quando informado o banco episódico: geração, indivíduo, episódio, fase, resultado, pontuação, métricas, observações, ações, eventos, traces neurais e estados inicial/final.
- Filtros independentes do histórico por indivíduo, geração e episódio, com linha do tempo ordenada por tick.

O mapa é uma ferramenta do pesquisador. O arquivo HTML é produzido a partir da memória global e **não é conectado aos sensores nem às decisões dos indivíduos**. O gerador abre o SQLite em modo somente leitura e não altera bancos, heranças, mensagens ou resultados.

A célula de nascimento também pode aparecer como observada: o registro do ponto inicial não concede os +2 pontos de descoberta. A pontuação continua sendo controlada pelo classificador global do experimento, não pelo observatório.

## Gerar o mapa

Na raiz do repositório:

```bash
PYTHONPATH=src python -m neural_link_game.examples.render_spatial_map \
  --database artifacts/<experiment-id>/memory/heritage.sqlite3 \
  --output artifacts/<experiment-id>/spatial-map.html \
  --width 400 \
  --height 400 \
  --episodes-database artifacts/<experiment-id>/memory/episodes.sqlite3
```

O argumento `--episodes-database` é opcional. Aponte para o banco que contém a tabela `individual_episodes` criado pelo `EpisodeMemoryRepository`. O registro serializado já preserva observações, ações, eventos, traces neurais e estado individual completo quando a vida termina; o Observatório lê esse registro sem alterar ou fornecer esses dados aos agentes. Se o banco episódico não for informado, o mapa espacial continua funcionando como antes e a seção de histórico ficará vazia.

Se o banco tiver mais de um `map_id`, o programa informa os IDs e exige que seja escolhido explicitamente com `--map-id`.

Para abrir o arquivo no Android/Termux, use o navegador do aparelho com o caminho absoluto mostrado no terminal. O HTML é autocontido e pode ser copiado para uma pasta acessível ao navegador.

## Atualizar a visualização

O HTML é uma fotografia do banco no momento em que foi gerado. Para atualizar durante ou depois da simulação, execute novamente o mesmo comando. A leitura é somente leitura e não encerra nem reinicia o experimento.

## Limites atuais

- A visualização global mostra células observadas pela população, não revela o mapa global aos indivíduos.
- Trajetórias espaciais são reconstruídas a partir das observações persistidas por indivíduo e episódio.
- O histórico completo depende de fornecer o SQLite episódico correto; o mapa global e o banco episódico são fontes separadas.
- O HTML inclui os registros de pesquisa para inspeção, mas não os injeta no cérebro, no mapa individual nem na memória coletiva dos agentes.
- A visualização não desenha A nem B e não fornece posição, distância ou direção do objetivo aos agentes.
- O mapa hereditário individual e o mapa incorporado voluntariamente via chat continuam sendo estruturas de conhecimento separadas; esta página não os injeta nem os altera.
