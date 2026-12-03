# Auditoria CP-075: execução Android em primeiro plano e recuperação

**Projeto:** NeuralLinkGame  
**Data:** 2026-12-02  
**Branch:** `main`  
**Escopo:** executar experimentos longos sem manter a Activity visível e recuperar a execução após encerramento do processo.

## Objetivo

Permitir que o usuário envie um experimento ativo para segundo plano, acompanhe o progresso por notificação e solicite parada em uma fronteira segura. O serviço Android não deve duplicar a lógica evolutiva: toda a execução continua pela fachada JSON do núcleo Python.

## Implementação publicada

### Serviço Android

- Criado `ExperimentForegroundService` com `CoroutineScope(SupervisorJob() + Dispatchers.IO)`.
- O serviço adquire `PARTIAL_WAKE_LOCK` enquanto executa e o libera em conclusão/destruição, permitindo continuar o trabalho com a tela apagada sem manter a CPU acordada fora da execução.
- Declarado no manifesto como serviço não exportado, `stopWithTask=false` e tipo `specialUse`.
- Criado canal de notificação de baixa importância, notificação persistente e ação **Parar após geração**.
- A execução começa por uma ação explícita do usuário na tela de Experimentos.
- O ID, o PID do processo e o pedido de parada são persistidos em SharedPreferences. Uma recriação sticky registra o novo PID e recupera a execução; se o usuário fizer force-stop e abrir um novo processo, a Activity ignora o ID antigo para não mostrar uma execução fantasma.
- Uma solicitação para iniciar outro ID enquanto um trabalho está ativo não substitui a sessão em andamento.

### Orquestração com o núcleo

1. O serviço consulta `experiments.status`.
2. Se não existir sessão em memória, reconstrói a execução com `experiments.resume`.
3. Se não houver geração ao vivo aberta, avança uma geração por `experiments.run_generation`.
4. Se existir uma geração ao vivo, continua por `experiments.live_step` em lotes de até 500 passos, sem depender de animação ou Activity.
5. Atualiza a notificação ao concluir cada geração.
6. A ação de parada é aplicada depois que a chamada atual retorna, isto é, na fronteira de geração. Se a sessão estava em LiveRun, o serviço continua os lotes de até 500 passos até `generation_finished=true` antes de parar; a notificação distingue geração em andamento de geração concluída e usa `last_cycle.generation` para evitar erro de uma geração.

### Garantia de recuperação

A auditoria do núcleo confirmou que `EvolutionCoordinator.begin_generation` salva o checkpoint da população de entrada e abre o diário de recuperação antes da execução. `complete_generation` persiste a próxima população e fecha o diário depois da avaliação/reprodução. Portanto, se o processo for encerrado durante uma geração, a retomada usa a última fronteira íntegra e recomeça a geração interrompida; não afirma que o trabalho parcial foi concluído.

Para uma geração ao vivo, o mesmo princípio vale: o serviço avança o runner existente até o fim; se o processo cair antes da conclusão, a recuperação descarta o estado parcial em memória e restaura o checkpoint íntegro.

## Arquivos alterados

- `android/app/src/main/kotlin/com/neurallinkgame/app/ExperimentForegroundService.kt`: serviço, loop de execução, notificação, parada e recuperação.
- `android/app/src/main/AndroidManifest.xml`: declaração do serviço e permissões, incluindo `WAKE_LOCK`.
- `android/app/src/main/kotlin/com/neurallinkgame/app/MainActivity.kt`: solicita `POST_NOTIFICATIONS`, registra broadcast interno e restaura estado do serviço ao voltar à Activity.
- `NlgViewModel.kt`, `ui/App.kt`, `ui/ExperimentsScreen.kt`: sincronizam o estado de execução em segundo plano, bloqueiam ações concorrentes/exclusão e oferecem ação de parada na tela.
- Falhas de orçamento/execução são enviadas pelo broadcast interno, exibidas no Snackbar e mantidas em notificação final que pode ser dispensada.
- `android/app/src/main/kotlin/com/neurallinkgame/app/ui/App.kt`: passagem da ação para a tela.
- `android/app/src/main/kotlin/com/neurallinkgame/app/ui/ExperimentsScreen.kt`: ação **Segundo plano** nos cartões de experimento.
- `docs/ROADMAP.md`, `docs/ANDROID.md`, `CHANGELOG.md`, `RESUME_SESSION.md`: documentação da etapa.

## Commits principais

- `4ab0ae60` adiciona o serviço foreground.
- `c06f3125` declara o serviço e permissões no manifesto.
- `379c3a28` conecta a Activity ao serviço.
- `04b75fd2` propaga a ação pela raiz Compose.
- `c4db6eef` adiciona o comando Segundo plano aos cartões.
- `46bbdd88` corrige a mensagem de erro da notificação.
- `0d9eb897` preserva a recuperação sticky e a geração restaurada.
- `788df841` persiste a solicitação de parada através da recriação do processo.
- `cb1301fa` impede substituir uma sessão ativa por outro ID.
- `2ec72c3a` solicita a permissão de notificação antes de iniciar a execução.
- `febb4577`, `c6c3ad15`, `644f9336`, `d109fb38`, `563c2719`, `5ca1dd31`, `f93871ea`, `31ecb5e4`, `d0a0d848`, `ff0ec6a0` sincronizam estado e controles do serviço com a UI.
- `ba0825f5` adiciona o ciclo de vida do bloqueio parcial de CPU.
- `38d18e0b` declara a permissão `WAKE_LOCK`.
- `42cb8cbd` evita estado fantasma depois de force-stop, vinculando a execução ao PID do processo.
- `96fbb02c` grava ID/PID e pedido de parada sincronamente.
- `4dccc119` mantém LiveRun até a fronteira segura quando a parada é solicitada; `e47bad3e` corrige a geração exibida.
- `febb4577`, `c6c3ad15`, `644f9336`, `d109fb38`, `563c2719`, `5ca1dd31`, `f93871ea`, `31ecb5e4`, `d0a0d848`, `ff0ec6a0` sincronizam estado e controles com a UI.
- `19329844` preserva notificação de erro; `2354f5e6` exibe a falha no Snackbar; `1ffeb6d6` corrige a mensagem nullable.
- Documentação CP-075: `619762fc`, `ef6adb20`, `04eca280`, `7d388885`, `7af4e43f`, `47efb1af`, `e1e10c67`, `66a67661`, `231ad41c`, `704e29c4`.

## Limites e riscos ainda abertos

- Não foi executado build Gradle, teste automatizado, teste JUnit, benchmark ou teste em aparelho nesta etapa, conforme a regra de validar somente após 100% do roadmap.
- A execução de uma geração é uma unidade indivisível para a ação de parada; a interface não interrompe uma geração no meio.
- O Android pode encerrar o processo em condições extremas; o contrato de recuperação é recomeçar da última fronteira íntegra, não preservar trabalho parcial em memória.
- O subtipo `specialUse` exige avaliação da elegibilidade e das políticas da loja/distribuição. A descrição do caso de uso no manifesto não equivale a aprovação da plataforma.
- O app solicita `POST_NOTIFICATIONS` antes de iniciar; se o usuário negar, o serviço ainda pode executar, mas a notificação pode ficar restrita ao Gerenciador de tarefas. O fluxo de concessão/negação ainda precisa ser verificado em aparelho.
- Ainda falta verificar comportamento sob Doze, economia de bateria, restrições do fabricante, reinicialização do dispositivo e encerramento forçado pelo usuário.
- O serviço foi projetado para uma execução ativa por vez. O cartão sincroniza o estado ao reabrir a Activity e impede iniciar outra operação/excluir o experimento enquanto a execução está em segundo plano.

## Próximo passo

Continuar as demais pendências da Fase 24: perfis de recursos móveis mapeados para `ExecutionBudget`, benchmark em dispositivos reais, identificação de hotspots e portabilidade Kotlin somente após medição. Não executar testes/builds até concluir 100% do roadmap.


## Adendo de validação posterior — 2026-12-03

A regra original de adiar testes até o final do roadmap foi revogada. Os CI #267–#270 compilaram o APK debug; o CI #270 também aprovou a suíte Python (491 aprovados, 2 ignorados, 1 aviso e 9 subtests). Portanto, as afirmações deste relatório de “sem build” descrevem o estado em 2026-12-02 e não o estado atual do repositório.

**Ainda não validado:** comportamento do serviço em aparelho real, tela apagada/Doze, wake lock, permissão de notificações, force-stop, recuperação após encerramento real do processo e restrições de fabricantes. A compilação debug não equivale a esses testes. CP-075 permanece parcialmente validada.
