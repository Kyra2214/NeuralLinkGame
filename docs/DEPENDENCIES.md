# Dependências e licenças

## Runtime

Nenhuma dependência externa de runtime Python foi adicionada. O código utiliza a biblioteca padrão do Python 3.11+. A licença do runtime Python é PSF-2.0; componentes da biblioteca padrão podem carregar avisos próprios que acompanham a distribuição Python.

| Componente | Uso | Origem/licença |
|---|---|---|
| Python 3.11+ e biblioteca padrão | Runtime, JSON, ZIP, SQLite, concorrência, arquivos e utilitários | Python Software Foundation License 2.0; verificar avisos da distribuição utilizada |
| SQLite | Persistência local | Biblioteca SQLite em domínio público; a distribuição Python pode incluir avisos de terceiros adicionais |

## Build e empacotamento

| Dependência | Uso | Escopo | Licença |
|---|---|---|---|
| setuptools | Backend de build definido em `pyproject.toml` | Desenvolvimento/build, não runtime | MIT |

O projeto não copia nem incorpora código-fonte do setuptools. A ferramenta é declarada apenas como backend de empacotamento e será instalada pelo ambiente de build quando necessário.

## Interfaces gráficas e ciência de dados

NumPy, Matplotlib e outras bibliotecas ainda não foram adicionadas. A escolha será feita antes da implementação dos respectivos subsistemas, após avaliar manutenção, compatibilidade, licença e obrigações de distribuição.

## Dependências Android declaradas

| Componente | Versão declarada | Escopo | Licença declarada |
|---|---:|---|---|
| Android Gradle Plugin | 8.7.3 | build | Apache-2.0 |
| Kotlin / plugins Android e Compose | 2.0.21 | build/runtime | Apache-2.0 (com exceções de terceiros no ecossistema Kotlin, verificar inventário final) |
| AndroidX Core KTX | 1.15.0 | runtime | Apache-2.0 |
| AndroidX Activity Compose | 1.9.3 | runtime | Apache-2.0 |
| AndroidX Lifecycle | 2.8.7 | runtime | Apache-2.0 |
| Compose BOM | 2024.12.01 | gestão de versões | Apache-2.0 |
| Compose UI/Foundation/Material3 | geridos pelo BOM | runtime | Apache-2.0; versões exatas precisam ser extraídas do grafo Gradle resolvido |
| Kotlinx Coroutines Android | 1.9.0 | runtime | Apache-2.0 |
| Chaquopy Gradle plugin/runtime | 17.0.0 | build/runtime | MIT |
| Gradle Wrapper | 8.9 | build | Apache-2.0 |
| JUnit | 4.13.2 | testes | EPL-1.0 |

As licenças acima foram identificadas a partir dos projetos upstream e metadados publicados. Referências: [licença Chaquopy](https://chaquo.com/chaquopy/license/), [POM Chaquopy 17.0.0](https://central.sonatype.com/artifact/com.chaquo.python.runtime/chaquopy/17.0.0), [licença Kotlin](https://github.com/JetBrains/kotlin/blob/master/license/LICENSE.txt), [FAQ Kotlin/Apache 2.0](https://kotlinlang.org/docs/faq.html), [licença JUnit 4](https://github.com/junit-team/junit4/blob/main/LICENSE-junit.txt), [licenças Android Open Source](https://source.android.com/docs/setup/about/licenses).

**Limite:** este quadro cobre componentes diretos declarados no version catalog, não o grafo transitivo resolvido. O CI já executou builds debug com Gradle 8.9, mas o grafo resolvido ainda não foi exportado nem incorporado ao SBOM; as versões BOM-managed e bibliotecas transitivas continuam sem inventário confirmado. Chaquopy é open-source e sem restrições de licença desde a versão 12.0.1; a versão fixada no projeto é 17.0.0.

## Política

- Não adicionar dependência sem necessidade demonstrável.
- Não usar biblioteca pronta para substituir o cérebro, o aprendizado ou a evolução autorais.
- Registrar versão, finalidade, escopo e licença de cada dependência adicionada.
- Reavaliar licenças antes de empacotar ou distribuir o aplicativo.
- O código original do NeuralLinkGame é distribuído sob MIT, conforme `LICENSE`; avisos das dependências permanecem separados.


## Interface

A interface é Kotlin/Compose (módulo `android/`), fora do pacote Python. O núcleo Python não contém código de interface (`scripts/check_core_boundaries.py`). Dependências Gradle/AndroidX e o runtime Chaquopy devem ser inventariados na release.


## Inventário para a distribuição atual

- Runtime Python: sem dependências pip externas declaradas.
- Interface: Kotlin/Compose (Android), fora do pacote Python.
- Build: setuptools, licença MIT.
- NumPy, Matplotlib e frameworks neurais: não declarados nem necessários ao runtime atual.
- O intérprete Python é embarcado no app pelo Chaquopy; não é copiado para o pacote NeuralLinkGame.

Antes de gerar o APK/AAB, registrar versões exatas do Python embarcado, do Chaquopy e do setuptools usados na construção, preservar seus avisos de licença e gerar uma lista de componentes de software (SBOM). O inventário desta etapa cobre o que o repositório declara diretamente; não substitui a verificação dos pacotes da distribuição operacional. As ferramentas de build e suas dependências transitivas devem ser registradas no SBOM do ambiente de release.


## SBOM declarado

O script `scripts/create_sbom.py` gera um inventário SPDX 2.3 das dependências declaradas e dos componentes externos conhecidos. Use `--android-gradle` para incluir plugins/bibliotecas diretos do version catalog e Gradle Wrapper; itens geridos pelo BOM e dependências transitivas ainda não são extraídos do grafo resolvido pelo gerador atual; o build debug já ocorreu, mas a exportação do grafo para o SBOM continua pendente. Com `--include-installed`, também registra as distribuições Python instaladas no ambiente atual, com versão, referência PURL e licença declarada quando disponível:

```bash
python scripts/create_sbom.py
# somente em ambiente Python isolado de release:
python scripts/create_sbom.py --include-installed
```

A saída padrão é `dist/SBOM.spdx.json`. O documento inclui o próprio projeto (MIT), Python (PSF-2.0), SQLite (blessing) e o backend setuptools (MIT). O modo `--include-installed` deve ser usado somente dentro de um ambiente virtual limpo e dedicado à release. Ele inventaria todas as distribuições Python presentes nesse ambiente, sem afirmar que cada uma é dependência direta do aplicativo. O gerador continua sem descobrir componentes do sistema ou bibliotecas nativas instaladas fora do Python; esses itens precisam ser registrados por ABI Android.

## Bibliotecas nativas

O inventário por ABI é gerado por `scripts/inventory_native_libraries.py` e pode ser incorporado ao SBOM com `--native-inventory`. Para incluir dependências diretas Android do version catalog e Gradle Wrapper, acrescente `--android-gradle`; versões BOM-managed e transitivas ainda não estão representadas no SBOM, embora o build debug já tenha resolvido o grafo Gradle; falta exportar e integrar esse grafo. Ver `docs/ANDROID_RELEASE.md`. Detalhes, componentes esperados e pendências em `docs/NATIVE_LIBRARIES.md`.
