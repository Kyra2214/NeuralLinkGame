# Release Android: assinatura, ABIs e evidências

**Estado:** configuração preparada; nenhum APK/AAB de release foi compilado ou assinado.

## Assinatura

O build de release lê somente estas variáveis de ambiente:

- NLG_RELEASE_STORE_FILE
- NLG_RELEASE_STORE_PASSWORD
- NLG_RELEASE_KEY_ALIAS
- NLG_RELEASE_KEY_PASSWORD

Configure as quatro variáveis no ambiente local protegido ou como secrets do pipeline. Se somente parte delas estiver presente, a configuração Gradle falha. Não salve keystore, senha ou alias secreto em git, gradle.properties, local.properties ou documentação.

A keystore deve ser criada e custodiada pelo responsável pela publicação. O projeto não gera nem inventa uma chave de assinatura. Faça backup offline e mantenha a chave de upload separada de credenciais de serviço.

## Artefatos

ABIs padrão em android/gradle.properties: arm64-v8a e x86_64.

- APKs separados por ABI: executar gradle :app:assembleRelease a partir da pasta android, usando Gradle 8.9.
- Android App Bundle: executar gradle :app:bundleRelease a partir da pasta android, usando Gradle 8.9.
- O repositório contém gradle-wrapper.properties, mas ainda não inclui gradlew/gradlew.bat e gradle-wrapper.jar; usar instalação Gradle 8.9 ou concluir o wrapper antes de depender de ./gradlew.
- Para alterar ABIs, usar -PnlgAbis=arm64-v8a,x86_64 ou a lista autorizada para a distribuição.

O bloco splits.abi separa APKs; o AAB usa os splits nativos entregues pelo Play/App Bundle. A saída real deve ser inspecionada após o primeiro build.

## Verificação obrigatória de release

1. Confirmar que a assinatura está presente e válida com apksigner verify --verbose --print-certs.
2. Validar o AAB com bundletool validate.
3. Registrar SHA-256 de cada artefato e associar ao commit.
4. Gerar SBOM SPDX com python scripts/create_sbom.py --android-gradle e inventário nativo por ABI usando scripts/inventory_native_libraries.py; combinar os JSON com --native-inventory repetido.
5. Confirmar manualmente licenças e avisos de componentes observados em cada ABI; não converter NOASSERTION em licença presumida.
6. Instalar APKs em aparelhos correspondentes e validar inicialização, armazenamento, serviço foreground e recuperação de checkpoint.

## Segurança

- Não versionar keystore nem credenciais.
- Não distribuir APK unsigned como release.
- A assinatura de upload deve permanecer estável entre atualizações da mesma aplicação.
- O pacote de release deve incluir avisos de licenças e SBOM correspondente aos binários exatos.
- A build de debug anterior não é evidência de release assinada.

**Pendências:** fornecer/configurar keystore no ambiente do publicador, executar Gradle, validar assinatura, produzir APK/AAB por ABI, inventariar bibliotecas realmente empacotadas e validar em aparelhos.
