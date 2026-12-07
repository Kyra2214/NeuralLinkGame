# Auditoria: contrato Python–Android, respostas e consistência da interface

**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** inspeção estática da ponte Chaquopy, repositório Kotlin e ViewModel Compose.  
**Limite:** nenhum teste, build Android ou execução em aparelho foi realizado nesta etapa.

## Resumo executivo

A arquitetura tem uma separação saudável: `CoreBridge` transporta JSON, `NlgRepository` converte `ok=false` em `CoreException` e resultados tipados, e `NlgViewModel` mantém um `UiState` central. Também há testes Python que verificam contratos de chaves entre respostas do núcleo e parsers Android.

A inspeção encontrou, porém, operações de UI que atualizam/descartam estado mesmo quando a chamada ao núcleo falha, e caminhos de leitura que ignoram erros. O problema não é a ausência geral de tratamento de erro: há muitos `.onFailure(::fail)`. O problema é que algumas rotinas continuam a sequência após falha, ou executam uma limpeza local como se a operação remota tivesse sido concluída.

## Achados

### A1 — Parada de playtest apaga o estado local mesmo quando o núcleo não confirmou a parada

**Severidade: alta — divergência entre estado apresentado e estado do motor.**

Em `NlgViewModel.stopPhaseTest()`, o ViewModel chama `repository.stopPhaseTest(...)` e reporta falha via `fail`, mas em seguida limpa `phaseTest`, `phaseTestPlaying` e `phaseTestLoading` incondicionalmente.

Se o núcleo rejeitar a parada ou ocorrer erro de transporte, a interface remove a sessão local mesmo sem confirmação de que o núcleo a encerrou. A sessão pode continuar viva no serviço Python até expirar ou ser encerrada por outro caminho.

**Direção:** limpar a sessão visual somente após sucesso confirmado, ou representar explicitamente estado `stop_pending/stop_failed` com ação de retry e reconciliação por consulta ao núcleo.

### A2 — Falha ao descartar geração ao vivo ainda reseta o mapa e anuncia sucesso

**Severidade: alta — mensagem de sucesso sem confirmação.**

Em `discardLiveGeneration()`, `repository.liveAbort()` tem `.onFailure(::fail)`, mas o fluxo continua: chama `world.reset()`, zera membros/tick/contadores e publica a mensagem “Geração descartada; toque em ▶ para recomeçar.”

Se `live_abort` falhar, o motor pode continuar na geração original enquanto a tela foi zerada e informa que o descarte ocorreu. Isso é exatamente uma divergência motor/interface.

**Direção:** só resetar mundo, quadro e contadores e mostrar confirmação depois de `liveAbort` bem-sucedido. Em falha, preservar o último quadro e mostrar estado de erro/reconciliação; consultar `live_frame` para recuperar o estado real.

### A3 — Atualização da lista de experimentos ignora falhas individuais ao consultar status

**Severidade: média — estado incompleto sem indicação.**

`refreshExperiments()` trata falha ao listar experimentos, mas `loadStatus(id)` não trata `Result.failure`. A lista pode ser atualizada e alguns estados não, sem mensagem nem marcador por experimento. O cartão pode ficar sem status ou exibir status antigo, sem distinguir erro de carregamento.

**Direção:** armazenar estado de carregamento/erro por ID, preservar último status conhecido com indicação de desatualizado, e permitir retry. A falha de um status não deve ser confundida com experimento inativo ou inexistente.

### A4 — Fluxos compostos continuam depois de falha de uma etapa anterior

**Severidade: média — ações posteriores podem mascarar a falha primária.**

Exemplos observados:

- `finish(id)`: reporta erro de `repository.finish`, mas sempre chama `refreshExperiments()`. A atualização pode falhar ou atualizar parcialmente a lista, sem preservar de forma clara a distinção entre “finalização falhou” e “refresh falhou”.
- `runGeneration(id)`: após falha da geração, chama `loadHistory(id)` como se fosse uma etapa normal subsequente. O histórico pode ser antigo e ser apresentado sem indicar que a geração não foi concluída.
- `loadObservability(id)`: executa membros, proveniência e mudanças de peso em sequência; cada falha é reportada, mas o estado final pode combinar dados novos e antigos sem carimbo de atualização ou estado parcial.
- `inspectMember(...)`: coleta quatro respostas e guarda resultados parciais, mas só um campo `error` textual agregado informa que algo falhou; a tela não consegue distinguir quais seções estão ausentes por falta de dados e quais falharam no transporte.

**Direção:** modelar operações compostas como estados explícitos por etapa. Só executar dependentes quando pré-condições forem satisfeitas; leituras independentes podem continuar, mas cada seção deve carregar timestamp/estado de atualização e erro individual.

### A5 — O teste de contrato atual valida formato, mas não a semântica de falha e reconciliação do ViewModel

**Severidade: média — lacuna de cobertura.**

`tests/test_android_ui_contract.py` valida chaves JSON, respostas de erro do núcleo e formatos do quadro ao vivo. É uma boa proteção estrutural. Não há, nos testes inspecionados, testes Kotlin/Compose que simulem falhas nas operações `stopPhaseTest`, `liveAbort`, status individual, finalização ou geração e verifiquem que o estado local não declara sucesso nem apaga o último quadro.

A documentação operacional também declara que `testDebugUnitTest` é informativo (`continue-on-error: true`) no workflow descrito, e que testes instrumentados e validação em dispositivo não estão incluídos. Isso limita o que um APK compilado demonstra.

**Direção:** introduzir testes unitários do ViewModel com repositório falso e resultados controlados; testar sucesso, erro do núcleo, exceção de transporte, cancelamento e resposta atrasada. Build APK não substitui esses testes.

## Contratos positivos confirmados

- `CoreBridge.call()` faz a chamada Chaquopy fora da thread principal e devolve o objeto JSON.
- `NlgRepository.request()` verifica `ok`; quando falso, converte `error.type/message` em `CoreException`, encapsulada em `Result.failure`.
- Parsers são executados com `mapCatching`, então erro de esquema vira falha em vez de valor parcialmente parseado.
- O ViewModel usa `StateFlow<UiState>` como estado central e possui proteção `launchBusy` para operações de experimento por ID.
- `doStep()` pausa a execução ao vivo e preserva o quadro atual quando `liveStep` falha.
- `applyFrame()` atualiza o estado a partir do quadro recebido do núcleo, em vez de simular localmente os movimentos.
- Os testes Python verificam vários contratos de resposta e incluem teste de erro estruturado.

## Testes de regressão propostos

1. Fazer `stopPhaseTest` falhar; verificar que a sessão não é apagada e que a UI mostra parada não confirmada.
2. Fazer `stopPhaseTest` ter sucesso; verificar limpeza local somente após confirmação.
3. Fazer `liveAbort` falhar; verificar que mapa, membros, tick e chat permanecem no último estado confirmado e que nenhuma mensagem de sucesso aparece.
4. Fazer `liveAbort` ter sucesso; verificar reset visual e mensagem de confirmação.
5. Fazer `experiments.list` ter sucesso e uma consulta `status(id)` falhar; verificar estado de erro por ID, sem inferir inatividade.
6. Fazer `runGeneration` falhar e histórico retornar dados antigos; verificar que a UI não apresenta o histórico como resultado da geração que falhou.
7. Fazer `finish` falhar e refresh funcionar; verificar que o experimento continua marcado conforme status real do núcleo e que a falha de finalização não some.
8. Fazer uma das três consultas de observabilidade falhar; verificar que apenas a seção correspondente fica marcada como falha/desatualizada.
9. Fazer uma consulta de inspeção falhar; verificar erro individual por seção e distinção entre “sem dados” e “não foi possível carregar”.
10. Simular exceção de transporte antes de resposta JSON; verificar que nenhuma ação é considerada concluída.
11. Entregar respostas atrasadas fora de ordem; verificar que uma resposta antiga não sobrescreve estado mais novo.
12. Cancelar coroutine durante chamada ao vivo; verificar reconciliação com `live_frame` antes de atualizar ou reiniciar a animação.
13. Validar que cada chamada com `ok=false` resulta em `Result.failure` e que nenhum parser tenta ler `result`.
14. Executar testes de ViewModel em CI como gate obrigatório, separado do build APK e dos testes Python.

## Ordem recomendada para correção futura

1. A2 e A1: impedir sucesso visual falso e perda de sessão/quadro.
2. A3: tornar status por experimento observável e recuperável.
3. A4: explicitar estados parciais nas operações compostas.
4. A5: criar testes Kotlin de falha/reconciliação e tornar os gates relevantes obrigatórios.

Essas correções devem ser implementadas depois do contrato universal de eventos/memória já priorizado; não devem ser tratadas como remendos isolados sem testes do estado resultante.

## Limites

- Inspeção estática dos arquivos da branch de auditoria.
- Não foram executados pytest, Gradle, JUnit, instrumentação nem APK em aparelho.
- A1–A4 são comportamentos diretamente visíveis no fluxo de controle, mas não foram reproduzidos em execução.
- Não foi demonstrado que o serviço Python efetivamente permaneça com uma sessão órfã após falha; isso é a consequência possível a validar.
- Nenhum código de produção ou teste foi alterado.
