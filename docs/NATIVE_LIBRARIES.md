# Bibliotecas nativas por plataforma

O NeuralLinkGame não distribui bibliotecas nativas próprias: o runtime usa a biblioteca padrão do Python 3.11+. As bibliotecas abaixo vêm do **Python/sistema do usuário** e entram no inventário de release por plataforma.

## Como inventariar

Em cada plataforma de release (Linux, Windows, macOS), com o mesmo Python usado na construção:

```bash
python scripts/inventory_native_libraries.py --output dist/native-libraries-<plataforma>.json
python scripts/create_sbom.py --include-installed \
  --native-inventory dist/native-libraries-linux-x86_64.json \
  --native-inventory dist/native-libraries-windows-amd64.json
```

O inventário registra versões reportadas por `sqlite3`, `ssl`, `zlib`, `pyexpat` e Tcl/Tk; os módulos de extensão sondados; e, em Linux (`/proc/self/maps`) e Windows (`EnumProcessModules`), cada biblioteca realmente carregada com tamanho e SHA-256. Em macOS a listagem de bibliotecas mapeadas **não está implementada**: o JSON declara essa limitação e o responsável pela release deve registrar as dependências manualmente (por exemplo, com `otool -L` nos módulos `_tkinter` e `_sqlite3`).

O SBOM recebe cada biblioteca como pacote com SHA-256 e `licenseDeclared: NOASSERTION`. Licenças não são inferidas.

## Componentes esperados (a confirmar na release)

A tabela lista o que distribuições comuns do CPython costumam trazer. Ela é uma expectativa de trabalho, não um inventário verificado; cada linha deve ser confirmada contra o inventário JSON e os avisos da distribuição Python usada.

| Componente | Usado por | Licença esperada | Observação |
|---|---|---|---|
| Tcl/Tk | `tkinter` (editor, laboratório, visualizadores) | TCL (BSD-like) | Opcional; ausente em alguns Linux sem pacote `python3-tk` |
| SQLite | `sqlite3` (memória, backups) | domínio público | Versão reportada em `reported_versions.sqlite` |
| OpenSSL | `ssl`/`hashlib` | Apache-2.0 (3.x) | Pode não ser carregado no uso offline típico |
| zlib | `zipfile` (bundles, backups) | Zlib | Versão em `reported_versions.zlib` |
| libexpat | `pyexpat` | MIT | Não usado diretamente pelo projeto |
| libffi | `ctypes` (medição de memória e limite rígido no Windows) | MIT | |
| libc / runtime C | todo o processo | depende da plataforma | Registrar `platform.libc` |

## Avisos por plataforma

- **Linux:** bibliotecas vêm do pacote do sistema; os avisos de licença ficam em `/usr/share/doc/<pacote>/copyright`. Registrar a distribuição e a versão do pacote junto ao inventário.
- **Windows:** o instalador oficial do Python inclui Tcl/Tk, SQLite e OpenSSL; preservar os avisos que acompanham a instalação.
- **macOS:** Python do python.org inclui Tcl/Tk próprio; Python do sistema/Homebrew depende do pacote correspondente.

## Pendências

- Executar o inventário em cada plataforma e anexar os JSON à release.
- Confirmar licenças e avisos de cada biblioteca observada.
- Implementar a listagem de bibliotecas mapeadas em macOS, se macOS fizer parte dos alvos de release.
- Nenhum inventário foi executado até agora; o script e a integração com o SBOM foram apenas escritos.

## Execução no Termux

Em 2026-11-28 o inventário foi executado no Termux (Python 3.14.10, `sys.platform == "android"`) com `python scripts/inventory_native_libraries.py --output ~/native_inventory_termux.json`. A primeira execução gerou 0 arquivos porque a plataforma `android` não era reconhecida; após a CP-011 a limitação deixou de ser reportada (`None`). Versões de licença das bibliotecas listadas não foram verificadas. O inventário do APK com Chaquopy (Python 3.13) ainda não foi feito.
