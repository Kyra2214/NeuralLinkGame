# Auditoria de CI — correção de memória coletiva (2026-12-04)

## Objetivo

Deixar o workflow Android APK verde: suíte Python sem falhas, sem testes ignorados indevidos, sem warnings de pytest e sem alertas de depreciação das GitHub Actions.

## Branch e PR

- Branch de trabalho: `fix/ci-560-collective-memory`.
- PR de validação: [#15](https://github.com/Kyra2214/NeuralLinkGame/pull/15).
- Não integrar à `main` até todos os critérios de CI e revisão estarem aprovados.

## Evidência inicial

- CI #584, antes da sincronização da branch: 630 testes aprovados, 17 falhas e 14 subtests aprovados.
- CI do PR #15 no commit `78e70175bb2bbc229d48d811ff539f172face86d`: 633 testes aprovados, 14 falhas e 14 subtests aprovados.
- O job falhou na suíte Python; as etapas de build e publicação do APK foram corretamente ignoradas.
- Falhas observadas abrangem contratos antigos do editor, metadados de vida, validação de fase, integração/publicação de evidências coletivas e orientação de patrulha. Cada falha precisa ser classificada como defeito de produção ou expectativa desatualizada; não mascarar falhas apenas alterando asserts.
- O log também apontou depreciação do runtime Node.js 20 em `actions/checkout@v4` e `actions/setup-python@v5`.

## Alteração de infraestrutura

- Atualizado `actions/checkout@v4` para `actions/checkout@v7`.
- Atualizado `actions/setup-python@v5` para `actions/setup-python@v7`.
- Commit: `d844bfe11b6f8c4db4588a07b73b92636c973b62`.
- CI #591 foi iniciado no PR #15 para verificar a alteração. Resultado ainda pendente neste registro inicial.

## Critérios de encerramento

1. Suíte Python completa: zero falhas.
2. Testes ignorados: zero, exceto quando houver justificativa explícita e aprovada.
3. Warnings de pytest: zero.
4. GitHub Actions: zero avisos de runtime/depreciação no log.
5. Build `:app:assembleDebug` aprovado e artefato APK publicado.
6. Documentação de testes, changelog e retomada atualizados com commit e execução reais.
7. PR revisado e integrado à `main` somente após a evidência acima.

## Limites

- Um CI verde comprova os testes e o build executados pelo workflow; não comprova teste JUnit/Kotlin, instrumentação, instalação em aparelho ou validação física Android.
- Nenhuma alteração de reward, fitness, penalidades ou critérios de aprendizagem está autorizada como atalho para corrigir CI.
- Não remover, desativar ou marcar testes como xfail/skip para obter aprovação.

## Atualização após CI #591

- Commit testado: `d844bfe11b6f8c4db4588a07b73b92636c973b62`.
- Resultado: 637 testes aprovados, 11 falhas e 14 subtests aprovados.
- O aviso de depreciação Node.js 20 desapareceu após checkout v7/setup-python v7.
- O log ainda continha apenas a dica do Git sobre nome inicial de branch `master`, não um aviso de pytest ou depreciação de Actions.
- Commit `8761c17e9e58240207f37b7918b5f48bba1e0864` adiciona configuração de ambiente `GIT_CONFIG_COUNT` para definir `init.defaultBranch=main` durante o checkout. A validação desse ajuste ainda está pendente.

### Falhas remanescentes observadas no CI #591

1. Contrato de metadados da vida não contempla o campo `collective_publish_decision_enabled`.
2. Registro do episódio não contém `events` esperado pelo teste de timeout.
3. Registro do episódio não contém `trajectory` esperado pelo teste de trajetória.
4. Persistência de `grid_editor.blocks` normaliza campos e propriedades, divergindo do rascunho original que o teste espera reabrir sem perda.
5. Atualização de fase existente também devolve blocos normalizados, não a forma de entrada esperada.
6. Mensagem de validação de teletransportadores não cobre claramente o caso de teletransportador sem `pair_id`.
7. Validador de entidade genérica rejeita a propriedade `rules`, embora exista teste para preservação das regras.
8. Evidência `transition-evidence` não está visível no histórico de mensagens após o cenário de teste.
9. A linha de base do recém-nascido fica vazia após arquivamento do chat.
10. Teste de descoberta ainda espera recompensa imediata +2, enquanto a implementação atual registra confirmação independente e recompensa pendente.
11. Patrulha não atualiza a orientação esperada no primeiro passo quando o primeiro waypoint coincide com a posição inicial.

As falhas 1–7 e 11 exigem conferir o contrato e a semântica atual do editor/runtime antes de escolher entre correção de produção e atualização legítima do teste. As falhas 8–10 exigem rastrear o ciclo de fila, arquivamento, confirmação independente e recompensa tardia. Não alterar fitness/reward/penalidades para satisfazer expectativas antigas.

## Correção CP-119 — eventos tardios e contratos (commit `f3953c6071946b6824e6491c324dbb1bd7f7ac8e`)

- `World.dispatch_reported_events()` passa a anexar ao conjunto recente do tick os eventos publicados após `finish_step`; `EpisodeRunner` usa esse caminho para relatórios e timeout.
- `report_discovery` consulta o validador também quando a descoberta já existia como candidata, permitindo reconhecer a confirmação independente da segunda fonte.
- O editor de grade aceita regras de cenário em propriedades de entidades genéricas, valida que `rules` seja uma lista e rejeita teletransportadores sem `pair_id` nem `target_entity_id`.
- Patrulha orienta a entidade para o próximo waypoint ao alcançar o waypoint atual.
- Testes agora leem o envelope `payload` do registro JSON, reconhecem propriedades padrão do rascunho canônico, incluem o flag de publicação neural nos metadados e verificam recompensa pendente para o primeiro observador após confirmação independente.
- Validação remota do commit f395 ainda pendente; não declarar a suíte verde.

## Alerta do runner

- CI #592 foi executado no commit `fca53b05d7c6bec1c4958449fcb94b5b1ba7d7ae`, antes da correção final da dica do Git.
- O log #592 manteve a dica `Using 'master' as the name for the initial branch`; a configuração anterior usou a chave incorreta.
- Commit `b6b67b8bc9d6fcfe1162127940c1909bd3296d5a` altera a configuração para `advice.defaultBranchName=false`. Ainda precisa ser validado em uma execução de CI.

## CI #596 — diagnóstico confirmado e correção CP-120

- Execução: [CI #596](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47368036480), branch `fix/ci-560-collective-memory`, commit testado `42a70d8af1f778c3f7644e2d6e212fb3546d1a0c`.
- Resultado: 639 testes aprovados, 8 falhas e 14 subtests aprovados. A etapa Python falhou; o build Android não foi iniciado.
- Três falhas de contrato Android eram expectativas literais antigas: a hierarquia passou a renderizar `hierarchyRows`; a inserção de prefab ocorre por `pendingPrefabBlocks`/toque na grade; a ação de porta usa `open_door` com os rótulos “Abrir” e “Fechar”. Os testes foram alinhados ao fluxo real, sem alterar a UI.
- Quatro falhas de teletransportador tinham causa comum: `_block()` rejeitava teletransportadores sem vínculo explícito antes que `build_grid_phase()` pudesse executar o pareamento automático. Removida a validação prematura; a validação final continua exigindo pares completos e referências diretas recíprocas.
- Uma falha de recompensa: `report_discovery()` substituía o resultado “registro novo” pelo estado “memória já validada”. Assim, o segundo observador que concluía a confirmação emitia `discovery.new` e recebia +2 imediatamente. Agora a emissão de descoberta nova exige simultaneamente registro novo e confirmação independente; a confirmação do segundo observador não o transforma no autor. O claim continua pendente para o primeiro observador.
- CP-120 alterou somente a lógica de classificação/fluxo do evento, a validação de teletransportadores e contratos de teste. Nenhum valor de reward, fitness ou penalidade foi modificado; nenhum teste foi removido, ignorado ou desativado.
- Validação após CP-120: pendente de novo CI. Build APK ainda não executado. Não declarar correção concluída nem integrar à `main` antes de CI verde.

## CI #597 — duas falhas residuais e correção CP-121

- Execução: [CI #597](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47375490440), branch `fix/ci-560-collective-memory`, commit testado `ce9db6dd9aaa9942ce4b934e01545e71b33ed807`.
- Resultado: **645 testes aprovados, 2 falhas e 14 subtests aprovados**. A suíte Python falhou; configuração Android, compilação e publicação do APK foram ignoradas.
- Falha de hierarquia: o teste exigia a expressão literal antiga `selectedBlockIndices = listOf(index)`; a implementação atual seleciona todos os membros visíveis/desbloqueados quando o bloco pertence a um grupo e usa `listOf(index)` como fallback. O contrato foi atualizado para verificar essa regra real, sem mudar a UI.
- Falha de teletransportadores: combinação de um grupo com `pair_id` e entradas sem ID produzia mensagem genérica de grupo incompleto. A validação agora identifica explicitamente a mistura de teletransportadores com e sem IDs de par; grupos identificados ainda exigem exatamente dois membros.
- CP-121 não altera reward/fitness/penalidades e não desativa testes. Aguardar nova execução CI no HEAD atualizado antes de declarar validação.


## CI #598 — falha residual de capitalização e correção CP-122

- Execução: [CI #598](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47376011478), branch `fix/ci-560-collective-memory`, commit testado `34aa14c0aa337cc0c20a6130f8f6a4e28257153e`.
- Resultado: **646 testes aprovados, 1 falha e 14 subtests aprovados**. A falha única foi `test_teleporter_pair_ids_reject_incomplete_or_mixed_groups`: a regra rejeitou corretamente a mistura de IDs e entradas sem par, mas a mensagem iniciava com “Todos” maiúsculo enquanto o teste procura “todos” minúsculo.
- CP-122 padroniza a inicial da mensagem para minúscula, preservando integralmente a regra de validação. Nenhuma alteração de reward/fitness/penalidades ou desativação de testes.
- A suíte Python interrompeu o workflow antes da configuração/compilação Android. Nova CI obrigatória; validação ainda pendente.


## CI #599 — suíte Python verde, compilação Kotlin falhou (CP-123)

- Execução: [CI #599](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47376403854), branch `fix/ci-560-collective-memory`, commit `7458244267ad6dbb548e22b9f17cab4ff97f05f2`.
- A suíte Python passou. A configuração Java/Android/Gradle também passou; a falha ocorreu em `Compilar APK debug`.
- Erros Kotlin em `PhaseEditorScreen.kt` nas linhas 2266–2267: referências não resolvidas a `abs`, `cos` e `sin`. O código usa funções matemáticas sem importar os símbolos.
- CP-123 adiciona os imports explícitos `kotlin.math.abs`, `cos` e `sin`. Nenhuma alteração de lógica de jogo ou reward.
- O log também contém alertas de depreciação Node.js 20 para `setup-java@v4` e `setup-gradle@v4`, além de `punycode`. Devem ser tratados antes do critério final de CI sem alertas. APK não foi produzido.


## CI #600 — suíte e APK aprovados; limpeza de alertas CP-124

- Execução: [CI #600](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47377016177), branch `fix/ci-560-collective-memory`, commit testado `5955b76f276dc68c3ff987d7e15d0849960e2a44`.
- Resultado: **647 testes aprovados e 14 subtests aprovados**; compilação Gradle concluída com `BUILD SUCCESSFUL`; artefato `NeuralLinkGame-debug-apk` publicado (ID 15860829265).
- A execução passou, mas não cumpriu o critério de zero alertas: log registrou depreciação de `setup-java@v4`, runtime Node.js 20 em `setup-java@v4`, `setup-gradle@v4`, `upload-artifact@v4`, além de avisos `punycode` e `url.parse()`.
- CP-124 atualiza essas três ações para versões atuais com Node.js 24: `actions/setup-java@v6`, `gradle/actions/setup-gradle@v6` e `actions/upload-artifact@v6`. O upload-artifact v6 também atualiza a dependência de artefatos que emitia o aviso de `punycode`.
- A alteração é somente de infraestrutura CI; mantinha Java 17 e Gradle 8.9 naquela execução; CP-126 atualiza para Gradle 8.14.8. Preserva a suíte Python, compilação APK e retenção de artefato. Não altera lógica do jogo, reward, fitness, penalidades ou testes.
- **Validação CP-124 pendente:** disparar nova CI na branch de correção e conferir logs completos. Não fazer merge até a execução terminar sem falhas e sem avisos.


## CP-125 — sincronização da branch com main (2026-12-04)

- A branch `fix/ci-560-collective-memory` foi sincronizada com `main` por merge commit `118447d6f828ff0afb2e11075ffe7fccfda247ed`.
- Preservadas as alterações da correção e incorporadas as atualizações da `main` em README, documentação Android, índice, guia do usuário, ajuda contextual do editor e contratos correspondentes.
- Os conflitos semânticos nos arquivos compartilhados (`RESUME_SESSION.md`, `PhaseEditorScreen.kt` e `tests/test_android_ui_contract.py`) foram reconciliados mantendo os dois conjuntos de alterações.
- Comparação após sincronização: branch 51 commits à frente e 0 atrás; GitHub informa `mergeable=true`. A `main` não foi alterada.
- **Validação pendente:** não há execução de CI associada ao novo HEAD nesta verificação. A CI #602 validou o ancestral anterior, não este merge commit. Não considerar a sincronização validada por testes nem fazer merge à `main` até nova CI verde e sem alertas.


## CP-126 — atualização do Gradle para remover aviso de versão obsoleta (2026-12-04)

- Atualizada a versão usada pelo workflow `gradle/actions/setup-gradle@v6` de Gradle 8.9 para 8.14.8.
- Atualizado `android/gradle/wrapper/gradle-wrapper.properties` para `gradle-8.14.8-bin.zip` e fixado o SHA-256 oficial da distribuição binária (`94da89692fc3ca6d2d0ce6bb48548762ea0f1897ba444286f5c7f3759c7af651`).
- Mantidos AGP 8.7.3, Kotlin 2.0.21 e Java 17. A documentação Android confirma Gradle 8.9 como mínimo para AGP 8.7; a atualização permanece na linha Gradle 8 para evitar migração de major.
- **Validação pendente:** a atualização ainda precisa passar pela CI completa. Não afirmar que o aviso foi eliminado nem que o APK foi validado até a execução no novo HEAD terminar com sucesso.


## CP-127 — remoção da anotação do setup-gradle e uso do Wrapper (2026-12-04)

- A execução CI #606 confirmou que `gradle/actions/setup-gradle@v6` ainda emite uma anotação de versão fora de data para Gradle 8.14.8: a action compara a linha 8.x com a linha principal 9.x e não oferece opção para suprimir a anotação. A opção `add-job-summary` não controla essas anotações.
- Para evitar mascarar o aviso ou fazer migração major de AGP/Kotlin/Chaquopy sem testes, removido `gradle/actions/setup-gradle@v6` do workflow.
- A compilação passa a usar diretamente `./gradlew`, com distribuição 8.14.8 e SHA-256 fixado no Wrapper; `actions/setup-java@v6` passa a gerenciar cache Gradle (`cache: gradle`).
- A CI #606 executou 648 testes Python com sucesso, mas a compilação falhou ao resolver o marcador `org.jetbrains.kotlin.android:2.0.21` nos repositórios de plugins. O erro não identificou incompatibilidade Gradle/AGP; a resolução será reavaliada na próxima execução.
- A atualização para Gradle 9 e AGP/Kotlin compatíveis permanece fora do escopo desta correção porque exige migração de plugins e validação específica do Chaquopy.
- **Validação pendente:** a nova execução deve confirmar resolução de dependências, build APK e ausência de anotações. Não considerar o aviso eliminado antes da CI terminar.


## CP-128 — instalação verificada do Gradle sem anotação de versão (2026-12-04)

- A CI #607 falhou porque o repositório não contém o script `android/gradlew`; não se deve presumir que o Wrapper executável exista apenas porque `gradle-wrapper.properties` existe.
- Substituída a tentativa de chamar `./gradlew` por download explícito da distribuição oficial Gradle 8.14.8, validação do SHA-256 oficial e execução do binário `gradle` instalado no runner.
- `actions/setup-java@v6` mantém o cache de dependências Gradle. `gradle/actions/setup-gradle@v6` permanece removido porque sua anotação de versão fora de data é sempre emitida para versões da linha 8 quando a linha principal 9 está disponível.
- Não houve alteração de AGP, Kotlin, Chaquopy, lógica do jogo ou testes.
- **Validação pendente:** executar a CI completa no novo HEAD; confirmar 648+ testes, APK debug publicado e ausência da anotação. A falha #607 foi somente `./gradlew: No such file or directory`, após os 648 testes Python passarem.


## CP-129 — diagnóstico detalhado de depreciações Gradle

- CI #608 (`47403291266`), SHA `7962ff5f0535d3c5f5d41ffd348e17a1e0b95de2`, passou: 648 testes + 14 subtests, `BUILD SUCCESSFUL`, APK publicado (artefato `15879375831`). Check GitHub: `success`, zero annotations.
- Apesar do sucesso, Gradle 8.14.8 imprimiu o aviso agregado de que recursos obsoletos serão incompatíveis com Gradle 9.0. O log não nomeia a API nem o plugin responsável nesse modo resumido.
- O workflow foi alterado para `--warning-mode all`, preservando o mesmo build e a mesma suíte. A próxima execução deve revelar mensagens individuais e stacktrace suficiente para atribuir cada aviso.
- Nenhuma atualização especulativa de AGP/Kotlin/Chaquopy; nenhuma alteração em código do jogo, reward, fitness, penalidades ou testes.
- **Estado:** diagnóstico detalhado pendente de CI nova. Não fazer merge enquanto houver avisos de depreciação não tratados.
