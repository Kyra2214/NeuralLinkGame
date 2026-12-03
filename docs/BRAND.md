# Identidade do NeuralLinkGame

## Nome e posicionamento

- **Nome do projeto:** NeuralLinkGame.
- **Nome curto:** NLG, apenas em nomes técnicos e identificadores compactos.
- **Descrição:** laboratório autoral de aprendizado neural e evolução artificial por meio de jogos.
- **Ferramentas:** NeuralLinkGame Studio (editor de fases por toque), NeuralLinkGame Lab e NeuralLinkGame CLI (Termux/validação do núcleo).

O nome do produto permanece estável. A identidade gráfica abaixo é a direção visual inicial, não uma alegação de que todos os componentes da interface já foram redesenhados.

## Direção visual

A identidade deve comunicar experimentação, sistemas conectados, observabilidade e engenharia. Evitar mascotes infantis ou estética de jogo comercial; o produto é um laboratório de pesquisa e criação.

### Paleta proposta

| Token | Cor | Uso |
|---|---|---|
| `nlg-ink` | `#171B21` | Fundo escuro e superfícies principais |
| `nlg-panel` | `#222A33` | Painéis e áreas de trabalho |
| `nlg-grid` | `#394553` | Grades, divisores e contornos |
| `nlg-signal` | `#48A878` | Estados positivos e objetivos |
| `nlg-neural` | `#4389C5` | Agentes, seleção e elementos interativos |
| `nlg-warning` | `#C58A43` | Alertas e estados de atenção |
| `nlg-danger` | `#A94343` | Perigos e falhas |

A paleta é uma referência para a evolução da UI. Cores de estado devem manter contraste suficiente e não ser o único meio de comunicar significado.

## Marca gráfica

A proposta de símbolo é uma malha de nós conectados formando um percurso que converge para um ponto de objetivo. O símbolo deve funcionar em monocromia e em tamanhos pequenos. O wordmark usa o texto **NeuralLinkGame**, sem abreviações no cabeçalho principal.

O símbolo vetorial inicial está em `src/neural_link_game/assets/brand.svg` e é incluído como package data. Os tokens da paleta deverão ser aplicados no tema Compose do app Android (ainda não implementado). Refinamento visual final permanece pendente.

## Tipografia e interface

- Preferir fontes sem serifa de alta legibilidade.
- Reservar fontes monoespaçadas para IDs, seeds, métricas, logs e dados técnicos.
- Priorizar hierarquia, alinhamento e densidade legível em painéis de laboratório.
- Usar animações apenas quando explicarem estado ou movimento do sistema.
- Manter controles operacionais previsíveis, com alvos de toque adequados e compatíveis com os recursos de acessibilidade do Android.

## Tom da documentação

A documentação deve ser técnica, direta e explícita sobre o estado de validação. Distinguir sempre implementação escrita, integração executada e resultado experimental observado.


## Adendo de status — 2026-12-03

A documentação original dizia que os tokens de marca ainda não haviam sido aplicados ao tema Compose. A interface Android foi incluída nos builds debug aprovados pelos CI #267–#270, mas o workflow não executa testes visuais ou JUnit. A consistência visual e a experiência em aparelho continuam sem validação específica; não tratar a compilação como aprovação visual.
