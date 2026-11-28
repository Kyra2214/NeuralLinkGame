# Dependências e licenças

## Runtime

Nenhuma dependência externa de runtime foi adicionada nesta etapa. O código utiliza apenas a biblioteca padrão do Python.

## Build e empacotamento

| Dependência | Uso | Escopo | Licença |
|---|---|---|---|
| setuptools | Backend de build definido em `pyproject.toml` | Desenvolvimento/build, não runtime | MIT |

O projeto não copia nem incorpora código-fonte do setuptools. A ferramenta é declarada apenas como backend de empacotamento e será instalada pelo ambiente de build quando necessário.

## Interfaces gráficas e ciência de dados

Pygame, NumPy, Matplotlib e outras bibliotecas ainda não foram adicionadas. A escolha será feita antes da implementação dos respectivos subsistemas, após avaliar manutenção, compatibilidade, licença e obrigações de distribuição.

## Política

- Não adicionar dependência sem necessidade demonstrável.
- Não usar biblioteca pronta para substituir o cérebro, o aprendizado ou a evolução autorais.
- Registrar versão, finalidade, escopo e licença de cada dependência adicionada.
- Reavaliar licenças antes de empacotar ou distribuir o aplicativo.
- O NeuralLinkGame ainda não declara licença própria.


## Interface gráfica

Tkinter é utilizado como módulo opcional da biblioteca padrão para a janela inicial do editor. Não é uma dependência pip/runtime declarada; algumas distribuições Linux exigem instalar o pacote Tcl/Tk do sistema. A interface é carregada sob demanda.
