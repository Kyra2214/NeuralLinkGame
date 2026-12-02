# Bibliotecas nativas no Android

O NeuralLinkGame não distribui bibliotecas nativas próprias: o núcleo usa a biblioteca padrão do Python. As bibliotecas abaixo vêm do **Python embarcado no app (Chaquopy, Python 3.13)** e entram no inventário de release por ABI Android (`arm64-v8a`, `x86_64`).

## Como inventariar

Para cada ABI de release, com o mesmo Python embarcado no app (ou no Termux, como ambiente de validação do núcleo):

```bash
python scripts/inventory_native_libraries.py --output dist/native-libraries-<abi>.json
python scripts/create_sbom.py --include-installed --android-gradle \
  --native-inventory dist/native-libraries-arm64-v8a.json \
  --native-inventory dist/native-libraries-x86_64.json
```

O inventário registra versões reportadas por `sqlite3`, `ssl`, `zlib` e `pyexpat`; os módulos de extensão sondados; e, via `/proc/self/maps`, cada biblioteca realmente carregada com tamanho e SHA-256.

O SBOM recebe cada biblioteca como pacote com SHA-256 e `licenseDeclared: NOASSERTION`. Licenças não são inferidas. Com `--android-gradle`, também inclui os plugins e dependências diretas do version catalog; dependências transitivas e versões geridas pelo BOM permanecem pendentes até a resolução Gradle.

## Componentes esperados (a confirmar na release)

A tabela lista o que o CPython costuma trazer. Ela é uma expectativa de trabalho, não um inventário verificado; cada linha deve ser confirmada contra o inventário JSON e os avisos do runtime Chaquopy.

| Componente | Usado por | Licença esperada | Observação |
|---|---|---|---|
| SQLite | `sqlite3` (memória, backups) | domínio público | Versão reportada em `reported_versions.sqlite` |
| OpenSSL | `ssl`/`hashlib` | Apache-2.0 (3.x) | Pode não ser carregado no uso offline típico |
| zlib | `zipfile` (bundles, backups) | Zlib | Versão em `reported_versions.zlib` |
| libexpat | `pyexpat` | MIT | Não usado diretamente pelo projeto |
| libc / runtime C | todo o processo | depende do Android/ABI | Registrar `platform.libc` |

## Pendências

- Executar o inventário em cada ABI do app e anexar os JSON à release.
- Confirmar licenças e avisos de cada biblioteca observada e dos componentes redistribuídos pelo Chaquopy.
- Nenhum inventário do APK foi executado até agora; o script e a integração com o SBOM foram apenas escritos.
