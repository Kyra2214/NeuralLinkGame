# Observatório do mapa espacial

O observatório gera um HTML local, independente de bibliotecas externas, usando o banco global `heritage.sqlite3` da arquitetura 2+X.

## O que é exibido

- Cada célula com observação espacial registrada no banco global.
- Quantidade de passagens registradas por célula.
- Indivíduos e gerações associados a cada célula.
- Trajetória registrada por indivíduo e episódio.
- Última posição registrada de cada vida.
- Filtro por indivíduo e opções para ligar/desligar trajetórias, posições e grade.

O mapa é uma ferramenta do pesquisador. O arquivo HTML é produzido a partir da memória global e **não é conectado aos sensores nem às decisões dos indivíduos**. O gerador abre o SQLite em modo somente leitura e não altera bancos, heranças, mensagens ou resultados.

A célula de nascimento também pode aparecer como observada: o registro do ponto inicial não concede os +2 pontos de descoberta. A pontuação continua sendo controlada pelo classificador global do experimento, não pelo observatório.

## Gerar o mapa do EXP-005

Na raiz do repositório, depois de atualizar a branch:

```bash
PYTHONPATH=src python -m neural_link_game.examples.render_spatial_map \
  --database artifacts/exp-005-a-to-b-2plusx-lineage-chat/memory/heritage.sqlite3 \
  --output artifacts/exp-005-a-to-b-2plusx-lineage-chat/spatial-map.html \
  --width 400 \
  --height 400
```

Se o banco tiver mais de um `map_id`, o programa informa os IDs e exige que seja escolhido explicitamente com `--map-id`.

Para abrir o arquivo no Android/Termux, use o navegador do aparelho com o caminho absoluto mostrado no terminal. O HTML é autocontido e pode ser copiado para uma pasta acessível ao navegador.

## Atualizar a visualização

O HTML é uma fotografia do banco no momento em que foi gerado. Para atualizar durante ou depois da simulação, execute novamente o mesmo comando. A leitura é somente leitura e não encerra nem reinicia o experimento.

## Limites atuais

- A visualização global mostra células observadas pela população, não revela o mapa global aos indivíduos.
- Trajetórias são reconstruídas a partir das observações persistidas por indivíduo e episódio.
- A visualização não desenha A nem B e não fornece posição, distância ou direção do objetivo aos agentes.
- O mapa hereditário individual e o mapa incorporado voluntariamente via chat continuam sendo estruturas de conhecimento separadas; esta página não os injeta nem os altera.
