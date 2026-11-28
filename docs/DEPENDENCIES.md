# Dependências e licenças

## Runtime

Nenhuma dependência externa de runtime Python foi adicionada. O código utiliza a biblioteca padrão do Python 3.11+. A licença do runtime Python é PSF-2.0; componentes da biblioteca padrão podem carregar avisos próprios que acompanham a distribuição Python.

| Componente | Uso | Origem/licença |
|---|---|---|
| Python 3.11+ e biblioteca padrão | Runtime, JSON, ZIP, SQLite, concorrência, arquivos e utilitários | Python Software Foundation License 2.0; verificar avisos da distribuição utilizada |
| Tkinter | Editor visual e painéis | Wrapper incluído em distribuições Python; requer Tcl/Tk, cuja licença e avisos acompanham a distribuição do sistema |
| SQLite | Persistência local | Biblioteca SQLite em domínio público; a distribuição Python pode incluir avisos de terceiros adicionais |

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
- O código original do NeuralLinkGame é distribuído sob MIT, conforme `LICENSE`; avisos das dependências permanecem separados.


## Interface gráfica

Tkinter é utilizado como módulo opcional da biblioteca padrão para o editor e painéis gráficos. Não é uma dependência pip/runtime declarada; algumas distribuições Linux exigem instalar o pacote Tcl/Tk do sistema. A interface é carregada sob demanda.


## Inventário para a distribuição atual

- Runtime Python: sem dependências pip externas declaradas.
- Interface: Tkinter/Tcl-Tk opcional, conforme disponibilidade do sistema.
- Build: setuptools, licença MIT.
- NumPy, Pygame, Matplotlib e frameworks neurais: não declarados nem necessários ao runtime atual.
- Dependências de sistema, intérprete Python e Tcl/Tk são fornecidas pelo ambiente de instalação, não copiadas para o pacote NeuralLinkGame.

Antes de gerar instaladores por plataforma, registrar versões exatas do Python, Tcl/Tk e setuptools usados na construção, preservar seus avisos de licença e gerar uma lista de componentes de software (SBOM). O inventário desta etapa cobre o que o repositório declara diretamente; não substitui a verificação dos pacotes da distribuição operacional. A ferramenta opcional `build`, usada apenas para gerar wheel/sdist no release final, e suas dependências transitivas devem ser registradas no SBOM do ambiente de release.


## SBOM declarado

O script `scripts/create_sbom.py` gera um inventário SPDX 2.3 das dependências declaradas e dos componentes externos conhecidos. Com `--include-installed`, também registra as distribuições Python instaladas no ambiente atual, com versão, referência PURL e licença declarada quando disponível. Com `--include-platform`, registra o sistema operacional, arquitetura, versões detectáveis de Python/SQLite/Tcl/Tk e bibliotecas nativas localizadas pelo runtime; componentes cuja identidade/licença não pode ser confirmada permanecem como `NOASSERTION`:

```bash
python scripts/create_sbom.py
# somente dentro do venv isolado de release:
python scripts/create_sbom.py --include-installed --include-platform
```

A saída padrão é `dist/SBOM.spdx.json`. O documento inclui o próprio projeto (MIT), Python (PSF-2.0), Tcl/Tk opcional (TCL), SQLite (blessing) e o backend setuptools (MIT). O modo `--include-installed` deve ser usado somente dentro de um ambiente virtual limpo e dedicado à release, construindo com `python -m build --no-isolation` nesse mesmo ambiente. Ele inventaria todas as distribuições Python presentes nesse ambiente, sem afirmar que cada uma é dependência direta do aplicativo. O inventário de plataforma é uma fotografia detectável do ambiente de build, não uma lista completa de pacotes do SO nem uma prova de que cada biblioteca localizada é efetivamente carregada pelo aplicativo. Licenças e versões nativas não reconhecidas devem ser confirmadas manualmente na distribuição usada.
