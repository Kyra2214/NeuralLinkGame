# Identidade do NeuralLinkGame

## Nome e posicionamento

- **Nome do projeto:** NeuralLinkGame.
- **Nome curto:** NLG, apenas em nomes técnicos e identificadores compactos.
- **Descrição:** laboratório autoral de aprendizado neural e evolução artificial por meio de jogos.
- **Ferramentas:** NeuralLinkGame Editor, NeuralLinkGame Lab e NeuralLinkGame CLI.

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

O símbolo vetorial inicial está em `src/neural_link_game/assets/brand.svg` e é incluído como package data. Um ícone PNG 32×32 embutido no tema compartilhado é aplicado às janelas Tk sem adicionar dependências externas. Os tokens da paleta estão centralizados em `rendering/tk_theme.py` e aplicados ao editor, laboratório, galeria, janelas de simulação, visualizador populacional e principais diálogos. O tema compartilhado também cobre abas, grupos, seletores, barras de progresso, escalas, rolagem e separadores ttk. Refinamento visual final permanece pendente.

## Tipografia e interface

- Preferir fontes sem serifa de alta legibilidade.
- Reservar fontes monoespaçadas para IDs, seeds, métricas, logs e dados técnicos.
- Priorizar hierarquia, alinhamento e densidade legível em painéis de laboratório.
- Usar animações apenas quando explicarem estado ou movimento do sistema.
- Manter controles operacionais previsíveis e acessíveis por teclado quando possível.

## Tom da documentação

A documentação deve ser técnica, direta e explícita sobre o estado de validação. Distinguir sempre implementação escrita, integração executada e resultado experimental observado.
