# Auditoria CP-078: release Android multi-ABI, assinatura e SBOM

**Projeto:** NeuralLinkGame  
**Data:** 2026-12-02  
**Branch:** main  
**Estado:** infraestrutura documental/Gradle/SBOM preparada; nenhum artefato de release produzido.

## 1. Assinatura de release

- O build lê quatro variáveis de ambiente: NLG_RELEASE_STORE_FILE, NLG_RELEASE_STORE_PASSWORD, NLG_RELEASE_KEY_ALIAS e NLG_RELEASE_KEY_PASSWORD.
- Se parte das variáveis estiver configurada sem o conjunto completo, o Gradle falha explicitamente; se nenhuma estiver presente, as tarefas packageRelease/bundleRelease são bloqueadas para impedir artefato unsigned.
- Nenhuma keystore, senha, alias secreto ou credencial foi gerada ou adicionada ao repositório.
- O wrapper está incompleto no repositório (faltam gradlew/gradlew.bat e gradle-wrapper.jar); o primeiro build exige Gradle 8.9 instalado ou conclusão do wrapper.
- A keystore deve ser criada e custodiada pelo publicador; o procedimento está em docs/ANDROID_RELEASE.md.

## 2. ABIs

- O version catalog de build mantém arm64-v8a e x86_64 como ABIs padrão.
- Configurado splits.abi para gerar APKs separados por ABI.
- O Android App Bundle usa os splits nativos do próprio formato AAB.
- A inspeção de saídas e a assinatura real dependem do build final.

## 3. SBOM SPDX

- Adicionada opção --android-gradle em scripts/create_sbom.py.
- O gerador lê android/gradle/libs.versions.toml, android/app/build.gradle.kts e Gradle Wrapper, incluindo a dependência JUnit declarada inline.
- Inclui plugins diretos Android Gradle/Kotlin/Chaquopy, bibliotecas diretas AndroidX/Compose/Coroutines, Kotlin stdlib, JUnit, Chaquopy runtime e Gradle.
- PURL Maven é incluído quando há versão resolvida; Gradle Wrapper usa PURL genérico.
- Versões Compose administradas pelo BOM permanecem sem versão/PURL versionado até que Gradle resolva o grafo.
- Dependências transitivas não são inventadas nem declaradas como verificadas; o build final deverá fornecer o grafo real.
- O inventário nativo por ABI continua em scripts/inventory_native_libraries.py e pode ser combinado repetindo --native-inventory.

## 4. Licenças diretas documentadas

- AndroidX/Jetpack, Kotlin, Android Gradle Plugin, Gradle e Kotlinx Coroutines: Apache-2.0.
- Chaquopy 17.0.0: MIT, conforme metadados do POM publicado.
- JUnit 4.13.2: EPL-1.0, escopo de teste.
- O quadro e as referências upstream estão em docs/DEPENDENCIES.md.
- Componentes nativos realmente empacotados e dependências transitivas precisam ser confirmados no SBOM de release e nos avisos de cada ABI.

## Arquivos alterados

- android/app/build.gradle.kts
- scripts/create_sbom.py
- docs/ANDROID_RELEASE.md
- docs/DEPENDENCIES.md
- docs/NATIVE_LIBRARIES.md
- docs/ANDROID.md
- docs/ROADMAP.md
- CHANGELOG.md
- RESUME_SESSION.md

## Commits principais

- b9d525c7: assinatura opcional por ambiente e APK split por ABI.
- 413841e6: opção inicial de SBOM Android Gradle.
- 09eb27ce: versões BOM-managed sem PURL versionado.
- 2cd35aa3: orientação de relacionamentos SPDX para build/test/runtime.
- 9faf2af2: PURL genérico e URL oficial para Gradle Wrapper.
- 5eea593c: incorpora app Gradle/Wrapper ao namespace e inclui dependências inline.
- de5170fd: corrige regex de dependências inline.
- 9442fc05: bloqueia release sem assinatura.
- 7afb272b: corrige instruções para Gradle instalado sem wrapper.
- 87f2f003: usa Google Maven para AGP/AndroidX e Maven Central para os demais artefatos.
- a0ad75c0: quadro de licenças Android diretas.
- 7603f00f: integração do inventário nativo por ABI ao fluxo SBOM.
- f523b758: procedimento de release.
- f92163e9: documenta o comando SBOM no procedimento de release.
- 1c79fe06: atualiza a auditoria para cobrir dependências Gradle inline.
- 0a095c76: cria a auditoria CP-078.
- e37fe4a1 e c46acf0f: changelog e retomada.

## Limites e validação

- Nenhum build Gradle executado nesta etapa.
- Nenhuma keystore ou senha fornecida; nenhuma assinatura realizada.
- Nenhum APK/AAB release gerado, verificado ou instalado.
- Nenhum SBOM foi gerado nem comparado com o grafo Gradle resolvido.
- Nenhum inventário nativo foi executado em arm64-v8a ou x86_64.
- O inventário SPDX atual cobre declarações diretas e metadados conhecidos; não substitui o grafo transitivo real do build.
- Licenças de bibliotecas nativas e transitivas permanecem pendentes de confirmação.

## Próximo passo

Concluir benchmark físico conforme CP-077, selecionar hotspots somente com evidência e realizar build de release no ambiente Android autorizado com keystore do publicador. Gerar SBOM e inventários a partir dos artefatos exatos, verificar assinatura e instalar por ABI.


## Adendo técnico posterior — 2026-12-03

A proposta original de `splits.abi` não permaneceu na configuração efetiva. O CI #266 falhou porque Chaquopy exigia `ndk.abiFilters` em `defaultConfig` e o bloco de splits produzia configuração conflitante. A correção publicada no commit `12e88fc4cd693a3912af7c960ceda2bfcbf13e8d` preservou `ndk.abiFilters += nlgAbis` e removeu `splits { abi { ... } }`. O CI #267 aprovou a compilação do APK debug.

**Estado atual:** `nlgAbis` seleciona quais ABIs são incluídas no APK; não há APKs separados por ABI configurados neste momento. O AAB pode usar a distribuição otimizada do Android App Bundle, mas isso ainda não foi compilado nem verificado. Assinatura, keystore, SBOM real, inventário nativo e release permanecem pendentes. Consulte [ANDROID_RELEASE.md](../ANDROID_RELEASE.md).
