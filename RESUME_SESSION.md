## Retomada — fallback de publicação atômica (2026-12-06)

- AUD-NEW-03 corrigido no código: fallback copia para temporário no mesmo diretório, sincroniza o conteúdo e publica via `renameat2(RENAME_NOREPLACE)`. Sem suporte ao primitivo, falha fechado sem destino parcial.
- Testes adicionados em `tests/test_atomic_publish_edges.py` para falha fechada e preservação de destino existente.
- Commits: código `d829d50`; testes `5145cc4`. Documentação atualizada em seguida.
- Pendências: executar testes focados e suíte completa, confirmar CI e verificar suporte real de `renameat2` no Android/Termux.

## Retomada — concorrência do workflow Android (2026-12-06)

- AUD-NEW-06: identificada corrida potencial quando duas execuções na mesma branch publicam APKs e limpam artefatos simultaneamente.
- Mitigação publicada em `.github/workflows/android-apk.yml`: grupo de concorrência por `github.ref`, sem cancelamento da execução em andamento. Commit: `1937476ecfeae9c6149e5f3db6e774ead7c48bdf`.
- Aguardar CI e confirmar sequência de publicação/limpeza; execuções iniciadas antes da mudança não recebem serialização retroativa.

## Retomada — falhas Kotlin no CI (2026-12-06)

- AUD-NEW-05: log do workflow `47643992808` mostrou overload duplicado `JSONObject.optStringOrNull` em `Models.kt` e import ausente de `labelledObservation` em `IndividualInspector.kt`.
- Correções publicadas: `Models.kt` commit `2da3dc2`; `IndividualInspector.kt` commit `0ffede4`.
- Auditoria e changelog registram o achado. Aguardar CI no estado corrigido e verificar compilação Kotlin/build debug.
- Também segue pendente validar o filtro de limpeza de artefatos APK e a correção de promoção de evidência coletiva.

## Retomada — promoção de evidência coletiva (2026-12-06)

- AUD-NEW-04 corrigido em `src/neural_link_game/memory/collective_memory.py`: conflito de `evidence_id` agora promove `independent_confirmation` por `MAX`, em vez de ignorar a atualização.
- Teste novo: `test_duplicate_evidence_can_be_promoted_to_independent_confirmation`.
- `docs/AUDITS.md` e `CHANGELOG.md` registram o achado e a correção.
- Commit de código/teste: `2a74d473a79706e52d9c7fc3a9b66a7ce73e5972`; documentação AUDITS atualizada no commit `98cfc7c294c6c1f27582e0eae5f1c5a43d61da21`.
- Suíte completa e CI da alteração ainda precisam ser verificados. Continuar auditoria sem declarar encerramento.

## Retomada — publicação sem sobrescrita (2026-12-06)

- AUD-NEW-03: `link_or_copy_no_overwrite` tem fallback que cria o destino com `O_EXCL` e copia diretamente. Exceções Python removem o parcial, mas encerramento abrupto pode deixar arquivo incompleto visível. `tests/test_atomic_publish_edges.py` só cobre exceção tratada, não encerramento do processo.
- `docs/AUDITS.md` registra a limitação; `docs/OPERATIONS.md` já não promete atomicidade no fallback.
- Próximo passo: investigar mecanismo compatível com Android/Termux que mantenha no-overwrite e publicação atômica; não usar `os.replace` sem resolver corrida de sobrescrita.

## Retomada — auditoria do workflow Android (2026-12-06)

- AUD-NEW-01 encontrado em `.github/workflows/android-apk.yml`: a limpeza de artefatos filtrava somente pelo nome e podia apagar APKs de outras branches. Correção aplicada no commit `2ebdd3f`: também exige `artifact.workflow_run.head_branch` igual à branch atual.
- AUD-NEW-02: o workflow executa JUnit/Kotlin de modo informativo e não bloqueante (`continue-on-error: true`); a documentação que dizia que não executava foi corrigida.
- Aguardando CI para validar o filtro de limpeza e registrar o resultado JUnit. Não há alegação de teste real após a alteração.
- Próxima atividade: continuar a auditoria estática de integração/CI e registrar cada achado antes de encerrar a auditoria.

# Retomada técnica — NeuralLinkGame

**Atualizado:** 2026-12-05  
**Base oficial:** `main`  
**Commit de referência:** [`5aeeb41`](https://github.com/Kyra2214/NeuralLinkGame/commit/5aeeb41209e991a659bf12a21e122d2967bad050)

## Retomada — atualização do status canônico e operações (2026-12-06)

- `docs/STATUS.md` e `docs/OPERATIONS.md` foram atualizados para o commit atual `8cd0273`; a evidência CI de `ad11534` permanece, mas está marcada como histórica.
- A versão documental do Chaquopy foi reconciliada com `android/gradle/libs.versions.toml`: `17.2.0`.
- Módulo documental sem execução de pytest/build. Próximo módulo: continuar a reconciliação dos documentos vigentes, preservando os registros históricos.

## Retomada — correção documental do planejamento contextual (2026-12-06)

- `docs/AUDITS.md` foi corrigido: o executor A→B fixa `contextual_planning=True`; somente `penalty_regime="legacy"` continua sendo o regime de penalidade padrão independente.
- O módulo é exclusivamente documental. Não houve execução de pytest; a alteração será commitada e enviada antes da próxima busca.

## Retomada — reconciliação documental de opções CLI removidas (2026-12-06)

- `docs/ENGINE.md` foi corrigido para descrever `individual_map_sensor` como configuração interna ativa do executor A→B, sem a antiga opção `--individual-map-sensor`.
- `docs/AUDITS.md` reclassificou o diagnóstico de flags antigas como histórico e removeu a recomendação de remoção legacy já concluída.
- Módulo exclusivamente documental; não houve execução de pytest. Próximo passo: corrigir o próximo erro confirmado, mantendo a regra de documentar, commitar e enviar cada módulo antes do seguinte.

## Retomada — remoção completa do modo legacy de memória A→B (2026-12-06)

- O `main` e `_make_life` de `run_a_to_b_population.py` agora têm somente o contrato de memória 2+X; foram removidos todos os caminhos de criação, configuração e resumo legacy.
- Os testes comuns de `test_example_run_a_to_b_make_life.py` foram migrados de `Env.legacy` para `Env.plus_x`; foram removidos apenas os testes exclusivos do contrato antigo.
- Validações executadas: `compileall` da fonte e dos testes alterados e `git diff --check`, sem erros. `pytest` não foi executado porque não está instalado no ambiente atual.
- Próximo passo: documentar, commitar e enviar este módulo; depois corrigir o próximo erro confirmado, sem retomar cobertura/build antes dessas correções.

## Retomada — investigação isolada de `phase_payload` (2026-12-05)

- Investigação estática concluída para `src/neural_link_game/persistence/phase_codec.py:30–37`. `phase_payload(content: str) -> dict[str, Any]` valida o envelope `phase` com `decode_document` e retorna o dicionário bruto; `decode_phase` (`:18–27`) segue o caminho tipado e cria `PhaseDocument`.
- Não foram encontrados consumidores em `src`, `tests`, `scripts` ou documentação; os consumidores de `phase_codec` usam `encode_phase`/`decode_phase`. Não há importação nominal, export em `persistence/__init__.py`, `__all__`, entry point em `pyproject.toml`, registro, callback, reflexão ou serialização que alcance especificamente `phase_payload`.
- **Classificação final:** **função interna sem consumidor conhecido / API pública potencial não formalizada**. A responsabilidade é tecnicamente válida para obter payload validado sem materializar o modelo, mas não há consumidor interno, necessidade arquitetural demonstrada ou evidência de API pública intencional. A ausência de consumidor externo não pôde ser provada.
- Nada foi alterado em produção, a função não foi excluída/renomeada e não foram criados testes artificiais. A conclusão detalhada está em `docs/AUDITS.md`; o registro conciso está no topo de `CHANGELOG.md`.
- **Decisão registrada pelo usuário:** manter `phase_payload` intacta, como pendência de decisão arquitetural, não como defeito. A vistoria dos erros registrados em `docs/AUDITS.md` deve seguir separadamente, sem misturar essa questão.
- **Próxima ordem de trabalho:** (1) consolidar a classificação dos erros; (2) decidir as correções necessárias; (3) corrigir um grupo por vez; (4) criar ou ajustar testes específicos para cada correção; (5) executar a suíte completa com `pytest` real; (6) fazer integração, cobertura dinâmica e build Android; (7) somente então realizar a auditoria final.
- **Estado de validação:** ainda não houve validação de execução das últimas alterações documentais. O `git diff --check` confirmou apenas a consistência básica do diff; não executar nesta retomada a suíte geral, build, benchmark ou auditoria final.

## Retomada — consolidação da vistoria de erros (2026-12-06)

- A classificação dos achados de `docs/AUDITS.md` foi consolidada sem alterar produção. Os itens de origem ausente/CLI, `CP-102`, `CP-103`, `CP-104`, `IMP-01`, `IMP-02` e herança/consolidação têm correções registradas; as funcionalidades de publicação coletiva e otimizações recentes ainda aguardam validação.
- Os 16 erros persistentes do CI são **falhas reais ainda não classificadas individualmente**. Não devem ser tratados como regressão nem corrigidos por inferência; é necessário executar a suíte completa com `pytest` real e comparar com o commit-base.
- Lacunas como `report_wrong_path` sem produtor e a cadeia empírica de influência cognitiva foram separadas como questões arquiteturais/empíricas, não defeitos confirmados. Hipóteses sobre crescimento de evidências continuam sem causa confirmada.
- **Próximo passo:** executar a suíte real, preservar a lista exata de falhas, comparar com a base, classificar cada falha e só então decidir/corrigir grupos com testes específicos. Depois: integração, cobertura dinâmica, build Android e auditoria final. `phase_payload` permanece fora desta frente.

## Retomada — validação da suíte Python real (2026-12-06)

- Executado `PYTHONPATH=src python -m pytest -ra` com o pytest real: **2062 passed, 0 failed**, código de saída 0, em 65,63 s.
- As 16 falhas históricas dos workflows anteriores não se reproduziram no checkout atual. Permanecem como histórico de CI a reconciliar, mas não há defeito atual confirmado por essa lista.
- As correções documentadas passam pela suíte Python atual. Ainda faltam integração, cobertura dinâmica e build Android antes da auditoria final; não há validação de aparelho físico neste resultado. `phase_payload` continua intacta e separada.

## Retomada — integração Python explícita (2026-12-06)

- Executados os testes selecionados de consolidação, sensores de memória, progressão multi-geração, população cooperativa e memória 2+X: **42 passed, 0 failed** em 5,12 s.
- A integração Python selecionada está verde. Próximas etapas: cobertura dinâmica e build Android; a auditoria final permanece bloqueada até ambas.

## Retomada — cobertura dinâmica (2026-12-06)

- `coverage.py 7.18.0` instrumentou a suíte completa: **2062 testes e 33 subtests aprovados** em 168,47 s; **91% de linhas** em 32.639 statements e aproximadamente **81,84% de branches** em 6.778 branches.
- Menores módulos de produção: `curriculum/orchestrator.py`/`dataset.py`, `evolution/topology.py`, `persistence/atomic_publish.py`, `domain/phase_validation.py`, `persistence/json_document.py` e `cooperation/codec.py`. São lacunas de cobertura, não defeitos confirmados.
- Próximo passo: build Android. A auditoria final continua bloqueada até concluir o build; não há validação de aparelho físico.

## Retomada — build Android no sandbox (2026-12-06)

- A primeira tentativa de `:app:assembleDebug` falhou por ausência de `JAVA_COMPILER`/`javac`. Depois foi instalado `openjdk-17-jdk` e o Gradle 8.14.8 foi baixado com SHA-256 conferido.
- A segunda tentativa com JDK 17 falhou por `SDK location not found`: não havia `ANDROID_HOME` válido nem `android/local.properties` apontando para o SDK. Nenhum APK foi gerado.
- O build Android permanece não validado por limitação de infraestrutura. A auditoria final continua bloqueada até uma execução em ambiente com Android SDK configurado; `phase_payload` permanece intacta e separada.

## Retomada — revisão da varredura de funções não triviais (2026-12-05)

- Investigação somente documental concluída sobre o estado atual: inventário AST de `src/` com 1.249 definições e **1.222 funções/métodos não triviais**.
- 1.214 têm referência estática nominal; 8 não aparecem como chamada nominal. A revisão de decorators e protocolos reclassificou 7 como hooks/operadores/iterador lazy/APIs potenciais. O único candidato sem consumidor interno identificado é `src/neural_link_game/persistence/phase_codec.py:30 phase_payload`; nada foi removido.
- Nenhuma função foi comprovadamente inalcançável na varredura original. O ramo de `memory_architecture="legacy"` foi posteriormente removido do CLI, da fábrica e dos helpers/testes; `penalty_regime="legacy"` é independente e continua uma opção real.
- As diferenças históricas entre 157, 104, 33 e 22/23, a lista detalhada dos oito candidatos, limitações e recomendações estão em `docs/AUDITS.md`; o resumo também está no topo de `CHANGELOG.md`.
- **Não executados nesta etapa:** teste geral, cobertura dinâmica, build, benchmark e auditoria final. **Próximo passo pendente de decisão:** definir o destino de `phase_payload`, das duas APIs públicas potenciais (`ComponentHost.__contains__` e `IndividualSpatialMap.__len__`) e do caminho de memória legacy antes da etapa dinâmica final.

## Retomada — CHECKPOINT_071 (F25-AQ)

- Itens 6–8 e 12 da varredura aplicados: captura central e estreita em `main` (erros esperados = mensagem em stderr e código 2; inesperados com traceback), novos `BackupError`/`ProjectUpdateError`/`BinaryIntegrityError`, origem ausente = `FileNotFoundError` (backup, pacote, migração). 64 casos novos em `tests/test_cli_expected_errors.py`, **escritos mas NÃO executados** (regra do PROMPT MESTRE); testes antigos de `test_cli_main.py` e do CHECKPOINT_070 adaptados. Contagem esperada da suíte 2061, não confirmada. **Sem decisões pendentes** da varredura. **Próximo executável, nesta ordem:** (1) etapa final: teste geral + validação de código ignorado (ramo `legacy` como achado classificado), perfil de cobertura, execução de **todos** os testes reservados (CHECKPOINTs 066–068, 070 e 071; conferir o import entre `test_example_run_a_to_b_main_reports.py` e `..._main_loop.py`; conferir se algum outro teste espera `ValueError` simples ou `PortableBundleError` para origem ausente), correção de falhas e mutações em cópia; (2) F1.B. **Regra:** após cada submódulo, documentar e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_071 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_070 (F25-AP)

- Decisões do usuário sobre a varredura de origem ausente aplicadas: (1) `backup create`/`gallery` com projeto inexistente = erro (stderr, código 2, sem backup vazio, sem pastas); (2) pastas só depois das validações (`ProjectBackup.create`, `restore_backup_to_new_project`); (3) raiz implícita em `backup restore` mantida. 26 testes novos em `tests/test_missing_project_and_late_directories.py`, **escritos mas NÃO executados** (regra do PROMPT MESTRE); contagem esperada da suíte 1997, não confirmada. **Ainda sem decisão:** captura central de exceções na CLI (tracebacks dos itens 6–8) e uniformização da exceção de origem ausente (item 12). **Próximo executável, nesta ordem:** (1) etapa final: teste geral + validação de código ignorado (ramo `legacy` como achado classificado), perfil de cobertura, execução de **todos** os testes reservados (CHECKPOINTs 066–068 e 070; conferir o import entre `test_example_run_a_to_b_main_reports.py` e `..._main_loop.py`), correção de falhas e mutações em cópia; (2) F1.B. **Regra:** após cada submódulo, documentar e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_070 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_069 (F25-AO)

- Varredura de origem ausente e destino existente/ausente concluída (estática; ver `docs/AUDITS.md`). Nada alterado em `src` ou testes. **Aguardando decisão do usuário** sobre: backup vazio com projeto inexistente (defeito), `gallery` com código 0 sem projeto (defeito), pastas-pai criadas antes das validações, criação implícita da raiz na restauração, captura central de exceções na CLI e uniformização das exceções de origem ausente. **Próximo executável:** (1) aplicar as correções decididas (com testes reservados); (2) etapa final: teste geral + validação de código ignorado, execução de todos os testes reservados (CHECKPOINTs 066–068 e os novos), mutações em cópia; (3) F1.B. **Regra:** após cada submódulo, documentar e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_069 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_068 (F25-AN)

- 31 casos de teste novos para `persistence` (`migrations.main` e `PhaseGallery.find`; `tests/test_persistence_migrations_main.py`, `tests/test_persistence_phase_gallery_find.py`). Sem código de `src` alterado. **Testes escritos mas NÃO executados** (regra do PROMPT MESTRE); contagem esperada da suíte 1971, não confirmada. **Próximo executável, nesta ordem:** (1) etapa final: teste geral + validação de código ignorado (escopo do CHECKPOINT_061; ramo `legacy` como achado classificado), perfil de cobertura, execução de **todos** os testes reservados (CHECKPOINTs 066–068; conferir o import entre `test_example_run_a_to_b_main_reports.py` e `..._main_loop.py`), correção de falhas e mutações em cópia; (2) F1.B. **Regra:** após cada submódulo, documentar e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_068 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_067 (F25-AM)

- 16 testes novos para os relatórios a cada 100 rodadas e o resumo final do `main` de `run_a_to_b_population` (submódulo 5; `tests/test_example_run_a_to_b_main_reports.py`). Sem código de `src` alterado. O `main` fica com todos os submódulos (3, 4 e 5) escritos. **Testes escritos mas NÃO executados** (regra do PROMPT MESTRE); contagem esperada da suíte 1940, não confirmada. **Próximo executável, nesta ordem:** (1) `persistence` (`migrations.main`, `phase_gallery.find`); (2) etapa final: teste geral + validação de código ignorado (ramo `legacy` como achado classificado), execução de **todos** os testes reservados (CHECKPOINTs 066 e 067 incluídos; conferir o import entre `test_example_run_a_to_b_main_reports.py` e `..._main_loop.py`) e mutações em cópia; (3) F1.B. **Regra:** após cada submódulo, documentar e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_067 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_066 (F25-AL)

- 37 testes novos para o laço de rodadas do `main` de `run_a_to_b_population` (submódulo 4; `tests/test_example_run_a_to_b_main_loop.py`). Sem código de `src` alterado. **Testes escritos mas NÃO executados** (regra do PROMPT MESTRE: nenhum teste/compilação/mutação durante a implementação); contagem esperada da suíte 1924, não confirmada. **Próximo executável, nesta ordem:** (1) submódulo 5: relatórios a cada 100 rodadas e resumo final (linhas ~880–1003, incl. vitória e `KeyboardInterrupt`; as simulações do arquivo do laço já expõem os campos usados pelo relatório); (2) `persistence` (`migrations.main`, `phase_gallery.find`); (3) etapa final: teste geral + validação de código ignorado (ramo `legacy` entra como achado classificado) e execução de **todos** os testes reservados (inclui os dos CHECKPOINTs 066 em diante); (4) F1.B. **Testes reservados para a etapa final:** `test_example_run_a_to_b_main_loop.py` (37) rodar com o pytest real e fazer mutações em cópia no laço. **Regra:** após cada submódulo, documentar e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_066 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_065 (F25-AK)

- Decisões do usuário aplicadas: (1) ramo `legacy` do executor A→B validado como código ignorado (sem consumidores), **registrado para remoção em etapa própria em `docs/DECISIONS.md`**, nada removido e sem testes novos dele; (2) **corrigido** o log vazio deixado quando a memória não vazia é recusada (recusas antes de qualquer criação em disco) com 1 teste de regressão. Suíte completa **1887 passed, 0 failed** nas sementes 0, 1 e 7 (shim de pytest; reconfirmar com o pytest real). **Pendência registrada:** etapa de remoção do ramo `legacy` (inclui migrar os testes de `_make_life` de `Env.legacy` para `Env.plus_x` e corrigir `ENGINE.md`/`HISTORY.md`). **Próximo executável, nesta ordem:** (1) `main`, submódulo 4: laço de rodadas (linhas ~566–880); (2) submódulo 5: relatórios a cada 100 rodadas e resumo final; (3) `persistence` (`migrations.main`, `phase_gallery.find`); (4) **teste geral + validação de código ignorado** (o ramo `legacy` já entra como achado classificado); (5) F1.B. **Regra:** após cada ação, documentar e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_065 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_064 (F25-AJ)

- 22 testes novos para o início do `main` de `run_a_to_b_population` (CLI, validações, preparação, cabeçalho; submódulo 3); suíte completa **1886 passed, 0 failed** nas sementes 0, 1 e 7 (executor: shim de pytest; reconfirmar com o pytest real). Sem código de `src` alterado; 55 mutações, 54 detectadas (a restante é equivalente). **Observações para decisão sua:** ramo `legacy` do `main` inalcançável; log vazio fica criado quando a memória não vazia é recusada (detalhes no CHANGELOG, F25-AJ). **Próximo executável, nesta ordem:** (1) `main`, submódulo 4: laço de rodadas (linhas ~566–880: decisão/passo, curiosidade, descobertas, fim de vida, seleção de Alfa/arquivo, renascimento); (2) submódulo 5: relatórios a cada 100 rodadas e resumo final (linhas ~880–1003, incl. vitória e `KeyboardInterrupt`); (3) `persistence` (`migrations.main`, `phase_gallery.find`); (4) **teste geral + validação de código ignorado**; (5) F1.B. **Regra:** após cada ação, documentar e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_064 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_063 (F25-AI)

- 33 testes novos para `_make_life` (`examples/run_a_to_b_population.py`, submódulo 2); suíte completa **1864 passed, 0 failed** nas sementes 0, 1 e 7 (executor: shim de pytest fora do projeto; reconfirmar com o pytest real). Sem código de `src` alterado; 63 mutações, todas detectadas ao final. **Próximo executável, nesta ordem:** (1) `main` de `run_a_to_b_population` (linhas 372–1003), submódulo 3: argumentos da CLI, validações e preparação (antes do laço); (2) submódulos seguintes do `main` (laço de vidas, renascimento, relatórios), um por vez; (3) `persistence` (`migrations.main`, `phase_gallery.find`); (4) **teste geral + validação de código ignorado** (escopo do CHECKPOINT_061 mantido); (5) F1.B. **Regra:** após cada ação, documentar e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_063 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_062 (F25-AH)

- 31 testes novos para os auxiliares de `examples/run_a_to_b_population.py` (`_expand_brain_inputs`, `_aggregate_publication_reports`, `_lineage_sender_ids`, `_apply_pending_discovery_rewards`); suíte completa **1831 passed, 0 failed** nas sementes 0, 1 e 7 (executor: shim de pytest fora do projeto, que reproduziu os 1800 do CHECKPOINT_061 antes da mudança; reconfirmar com o pytest real quando houver acesso). Sem código de `src` alterado; 40 mutações, 39 detectadas (a restante é equivalente: `if applied` sempre verdadeiro). **Próximo executável, nesta ordem:** (1) `run_a_to_b_population`, submódulo 2: `_make_life` (linhas 156–371; já há testes de integração em `test_integration_consolidation.py`, medir o que falta); (2) submódulos seguintes do `main` (linhas 372–1003), um por vez; (3) `persistence` (`migrations.main`, `phase_gallery.find`); (4) **teste geral + validação de código ignorado** (escopo do CHECKPOINT_061 mantido; passo (a) já reexecutado); (5) F1.B. **Regra:** após cada ação, documentar e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_062 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_061 (F25-AG)

- 13 testes novos para `examples/render_spatial_map.py` (`main`); suíte completa (pytest real) **1800 passed, 0 failed**; sem código de `src` alterado; 21 mutações, todas detectadas. **Próximo executável, nesta ordem:** (1) `main` de `run_a_to_b_population` (maior dos scripts; por submódulos); (2) `persistence` (`migrations.main`, `phase_gallery.find`); (3) **teste geral + validação de código ignorado** (pedido do usuário em 2026-12-05, ver abaixo); (4) F1.B. **Item 3, escopo:** (a) suíte completa com o pytest real nas 3 sementes, `compileall`, fronteiras e separação código/docs; (b) **perfil de cobertura** (linhas e ramos executados pela suíte) para listar funções, ramos e módulos nunca chamados, substituindo a contagem antiga de "funções nunca chamadas" (que não fechava); (c) **detecção de código ignorado**: parâmetros aceitos e nunca usados, campos de configuração/CLI lidos e nunca consumidos, funções e classes sem nenhuma referência em `src`, componentes/eventos/ações registrados e nunca disparados, `except` que engolem erro sem registro; (d) cada achado classificado como defeito, código morto legítimo (API pública, ponto de extensão) ou falso positivo, com decisão do usuário antes de remover qualquer coisa; (e) se for estável, transformar parte disso em teste automático que falhe quando surgir código novo sem chamada. **Regra:** após cada ação, documentar e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_061 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_060 (F25-AF)

- 12 testes novos para `examples/run_single_goal.py` (`main`); suíte completa (pytest real) **1787 passed, 0 failed**; sem código de `src` alterado; 22 mutações, todas detectadas ao final. **Próximo executável:** `main` de `render_spatial_map`, depois `run_a_to_b_population` (um por vez), `persistence` (`migrations.main`, `phase_gallery.find`); novo perfil; F1.B. **Regra:** após cada ação, documentar e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_060 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_059 (F25-AE)

- 13 testes novos para `examples/run_reference.py` (`main`); suíte completa (pytest real) **1775 passed, 0 failed**; sem código de `src` alterado; 16 mutações, todas detectadas ao final. Dois registros de mesma semente diferem só em `episode_id` (único por execução). **Próximo executável:** `main` de `run_single_goal`, depois `render_spatial_map`, `run_a_to_b_population` (um por vez), `persistence` (`migrations.main`, `phase_gallery.find`); novo perfil; F1.B. **Regra:** após cada ação, documentar e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_059 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_058 (F25-AD)

- 11 testes novos para `examples/__main__.py` (`export_examples`, `main`); suíte completa (pytest real) **1762 passed, 0 failed**; sem código de `src` alterado; 11 mutações, todas detectadas. **Próximo executável, nesta ordem:** (1) `main` de `run_reference`, `run_single_goal`, `render_spatial_map`, `run_a_to_b_population` (um por vez) e `persistence` (`migrations.main`, `phase_gallery.find`); (2) novo perfil de funções nunca chamadas; (3) F1.B. Pendência de decisão sua: erros da CLI hoje saem como traceback (ver F25-AC). **Regra:** após cada ação, documentar e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_058 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_057 (F25-AC)

- 67 testes novos para `__main__.py` (`_build_parser`, `main`: 11 subcomandos, códigos de saída, efeitos em disco, execução como módulo). **Base reconfirmada com o pytest real** (`PYTHONPATH=src python -m pytest`): 7 testes do F25-AB falhavam fora do shim (estado de logger vazando entre testes; `approx` aninhado) e foram corrigidos só nos testes. Suíte completa **1751 passed, 0 failed** nas sementes 0, 1 e 7; sem código de `src` alterado; 49 mutações em cópia, 48 detectadas (a restante é código inalcançável). **Observações para decisão sua (não alteradas):** `validate-phase` e `migrate` terminam com traceback em entrada inválida/não elegível, e `backup restore`/`bundle import` sobre dados existentes terminam com `FileExistsError` (a proteção contra sobrescrita funciona; falta só mensagem amigável e código de saída). **Próximo executável, nesta ordem:** (1) testes dos 5 `main` de `examples` (`__main__`, `render_spatial_map`, `run_a_to_b_population`, `run_reference`, `run_single_goal`; um por vez) e `persistence` (`migrations.main`, `phase_gallery.find`); (2) novo perfil de funções nunca chamadas; (3) F1.B (benchmark `stable` × `score`, padrão `score` inalterado). **Regra de trabalho:** após cada ação, documentar (CHANGELOG + RESUME_SESSION) e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_057 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_056 (F25-AB)

- 124 testes novos para `core` (`ProjectConfig`, `configure_logging`, `RandomStreamFactory`, `_current_virtual_bytes`) e `domain` (`on_detach` dos 23 componentes, `ComponentHost.detach_all`, `world_corners` dos retângulos); suíte completa **1684 passed, 0 failed** (shim de pytest fora do projeto). Sem código de `src` alterado; 37 mutações em cópia, todas detectadas. **Restam, da lista:** `__main__.py` (`_build_parser`, `main`), `examples` (4 `main`) e `persistence` (`migrations.main`, `phase_gallery.find`); a contagem numérica anterior ("22") não fecha com a lista, então **recontar com um novo perfil** de funções nunca chamadas. **Próximo executável, nesta ordem:** (1) testes de `__main__.py`, `examples` e `persistence` restantes; (2) novo perfil de funções nunca chamadas; (3) F1.B (benchmark `stable` × `score`, padrão `score` inalterado). **Regra de trabalho:** após cada ação, documentar (CHANGELOG + RESUME_SESSION) e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_056 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_055 (F25-AA)

- **Defeito de `attach_shared_board` corrigido** (`member_id` é validado antes de gravar o quadro; detalhes no CHANGELOG, F25-AA) com 7 testes de regressão; suíte completa **1560 passed, 0 failed** (shim de pytest fora do projeto). Restam **22** funções não triviais nunca chamadas. **Próximo executável, nesta ordem:** (1) testes de `__main__.py` (`_build_parser`, `main`), `core` (`Config.__post_init__`, `_current_virtual_bytes`, `configure_logging`, `randomness`), `domain` (`on_detach`, `detach_all`, `world_corners`), `examples` (4 `main`) e `persistence` (`migrations.main`, `phase_gallery.find`); (2) F1.B (benchmark `stable` × `score`, padrão `score` inalterado). **Regra de trabalho:** após cada ação, documentar (CHANGELOG + RESUME_SESSION) e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_055 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_054 (F25-Z)

- 39 testes novos para `run_headless`, `ObjectiveSystem.attach_shared_board`, `PhysicsSystem.reset_entity`, `PopulationRunner.reset` e `SemanticMemory.stats`; suíte completa **1553 passed, 0 failed** (shim de pytest fora do projeto). Sem código de `src` alterado; 23 mutações em cópia, todas detectadas. **Observação ainda não corrigida:** `attach_shared_board` anexa o quadro antes de validar `member_id`; com `member_id` vazio levanta `ValueError` mas deixa o quadro anexado (reprodução no CHANGELOG, F25-Z). Restam **22** funções não triviais nunca chamadas. **Próximo executável, nesta ordem:** (1) decidir e corrigir, sozinho, o estado parcial de `attach_shared_board` (validar antes de gravar), com teste de regressão; (2) testes de `__main__.py` (`_build_parser`, `main`), `core` (`Config.__post_init__`, `_current_virtual_bytes`, `configure_logging`, `randomness`), `domain` (`on_detach`, `detach_all`, `world_corners`), `examples` (4 `main`) e `persistence` (`migrations.main`, `phase_gallery.find`); (3) F1.B (benchmark `stable` × `score`, padrão `score` inalterado). **Regra de trabalho:** após cada ação, documentar (CHANGELOG + RESUME_SESSION) e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_054 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_053 (F25-Y)

- **Defeito da fábrica cooperativa corrigido** (o episódio declara `cooperative_input_size`/`cooperative_output_size`; `PopulationFactory`, `EpisodeRunner.attach_brain`/`reset` e `_rebind_population_phase` ajustados; detalhes no CHANGELOG, F25-Y) com 21 testes de regressão; suíte completa **1514 passed, 0 failed** (shim de pytest fora do projeto). Variantes cooperativas de `ResearchMatrixRunner.run` agora criam populações e executam. Restam **27** funções não triviais nunca chamadas. **Próximo executável, nesta ordem:** (1) testes de `engine/*` (`run_headless`, `attach_shared_board`, `reset_entity`, `PopulationRunner.reset`), `memory/semantic_memory.py` (`stats`) e o restante da lista do CHANGELOG (F25-X); (2) F1.B (benchmark `stable` × `score`, padrão `score` inalterado). **Regra de trabalho:** após cada ação, documentar (CHANGELOG + RESUME_SESSION) e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_053 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_052 (F25-X)

- 56 testes novos para `lab/research.py` (`ResearchMatrixRunner.run`); suíte completa **1493 passed, 0 failed** (shim de pytest fora do projeto). Sem código de `src` alterado; 60 mutações em cópia, todas detectadas. **Defeito encontrado e ainda não corrigido:** `PopulationFactory.create` com interface cooperativa (payload de mensagens ou vocabulário de papéis) falha sempre em `EpisodeRunner.attach_brain` (cérebro com entradas cooperativas, contrato sem elas), o que impede qualquer variante cooperativa de `ResearchMatrixRunner.run` (reprodução e análise no CHANGELOG, F25-X). Restam **27** funções não triviais nunca chamadas. **Próximo executável, nesta ordem:** (1) corrigir o defeito da fábrica cooperativa, sozinho, com decisão de projeto sobre onde declarar o tamanho extra de entrada, teste de regressão, CHANGELOG, RESUME_SESSION e ZIP completo; (2) testes de `engine/*` (`run_headless`, `attach_shared_board`, `reset_entity`, `PopulationRunner.reset`), `memory/semantic_memory.py` (`stats`) e o restante da lista do CHANGELOG (F25-X); (3) F1.B (benchmark `stable` × `score`, padrão `score` inalterado). **Regra de trabalho:** após cada ação, documentar (CHANGELOG + RESUME_SESSION) e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_052 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_051 (F25-W)

- 43 testes novos para `lab/replay.py` (`EpisodeReplay.replay`, `ReplayResult`); suíte completa **1437 passed, 0 failed** (shim de pytest fora do projeto). Sem código de `src` alterado; 20 mutações em cópia, todas detectadas (2 sobreviventes da primeira rodada eliminados com testes por espião de configuração). Restam **28** funções não triviais nunca chamadas. **Próximo executável, nesta ordem:** (1) `lab/research.py` (`run`), depois `engine/*` (`run_headless`, `attach_shared_board`, `reset_entity`, `PopulationRunner.reset`), `memory/semantic_memory.py` (`stats`) e o restante da lista do CHANGELOG (F25-W); (2) F1.B (benchmark `stable` × `score`, padrão `score` inalterado). **Regra de trabalho:** após cada ação, documentar (CHANGELOG + RESUME_SESSION) e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_051 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_050 (F25-V)

- **Defeito do diário de recuperação corrigido** (`record_failure` agora grava `kind` e `schema_version`; detalhes no CHANGELOG, F25-V) com 6 testes de regressão; suíte completa **1394 passed, 0 failed** (shim de pytest fora do projeto). Restam **29** funções não triviais nunca chamadas. **Próximo executável, nesta ordem:** (1) testes de `lab/replay.py`, `lab/research.py` (`run`), `engine/*` (`run_headless`, `attach_shared_board`, `reset_entity`, `PopulationRunner.reset`), `memory/semantic_memory.py` (`stats`) e o restante da lista do CHANGELOG (F25-U); (2) F1.B (benchmark `stable` × `score`, padrão `score` inalterado). **Regra de trabalho:** após cada ação, documentar (CHANGELOG + RESUME_SESSION) e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_050 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_049 (F25-U)

- 29 testes novos para `evolution/coordinator.py` (`run_generations`, `fail_generation`); suíte completa **1388 passed, 0 failed** (shim de pytest fora do projeto). Sem código de `src` alterado; 11 mutações em cópia, todas detectadas. **Defeito encontrado e ainda não corrigido:** `RunRecoveryJournal.record_failure` em diário sem `begin_generation` grava arquivo sem `kind`/`schema_version`, deixando o diário ilegível (detalhes e reprodução no CHANGELOG, F25-U). Restam **29** funções não triviais nunca chamadas. **Próximo executável, nesta ordem:** (1) corrigir o defeito do diário, sozinho, com teste de regressão, CHANGELOG, RESUME_SESSION e ZIP completo; (2) testes de `lab/replay.py`, `lab/research.py` (`run`), `engine/*`, `memory/semantic_memory.py` (`stats`) e o restante da lista; (3) F1.B (benchmark `stable` × `score`, padrão `score` inalterado). **Regra de trabalho:** após cada ação, documentar (CHANGELOG + RESUME_SESSION) e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_049 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_048 (F25-T)

- 42 testes novos para `memory/population_memory.py` (`orphaned_slots`, `_merge_inherited_payload`); suíte completa **1359 passed, 0 failed** (shim de pytest fora do projeto, recriado nesta sessão). Sem código de `src` alterado; 11 mutações em cópia, todas detectadas (uma exigiu reforço do teste de ordenação de contribuidores). Restam **31** funções não triviais nunca chamadas (lista no CHANGELOG, F25-T). **Próximo executável, nesta ordem:** (1) `evolution/coordinator.py` (`run_generations`, `fail_generation`), depois `lab/replay.py`, `lab/research.py` (`run`), `engine/*`, `memory/semantic_memory.py` (`stats`) e o restante da lista; (2) implementar F1.B (benchmark `stable` × `score`, padrão `score` inalterado). **Regra de trabalho:** após cada ação, documentar (CHANGELOG + RESUME_SESSION) e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_048 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_047 (F25-S)

- 68 testes novos para `curriculum/*`; suíte completa **1317 passed, 0 failed** (shim de pytest fora do projeto). Sem código de `src` alterado. **Levantamento corrigido:** restam 33 funções não triviais nunca chamadas (lista no CHANGELOG, F25-S); `distribution/update.py` e `curriculum/*` não têm mais lacuna, e as listas anteriores de "sem cobertura" estavam infladas por falsos positivos em funções decoradas. **Próximo executável, nesta ordem:** (1) testes das 33 restantes, começando por `memory/population_memory.py` (`orphaned_slots`, `_merge_inherited_payload`), `evolution/coordinator.py` (`run_generations`, `fail_generation`), `lab/replay.py`, `lab/research.py` (`run`) e `engine/*`; (2) implementar F1.B (benchmark `stable` × `score`, padrão `score` inalterado). **Regra de trabalho:** após cada ação, documentar (CHANGELOG + RESUME_SESSION) e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_047 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_046 (F25-R)

- Só documentação. Decididos pelo usuário: critério de aprendizagem (mais da metade das seeds com `improving` **e** `mean_progress` da última geração > `mean_random_progress`) e F1.B = só medir (`stable` × `score`, padrão `score` inalterado). Código inalterado; última suíte: 1249 passed, 0 failed (CHECKPOINT_045). **Próximo executável, nesta ordem:** (1) testes de `curriculum/*`, `memory/population_memory.py`, `distribution/update.py`; (2) implementar F1.B (benchmark nos dois modos). **Regra de trabalho:** após cada ação, documentar (CHANGELOG + RESUME_SESSION) e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_046 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_045 (F25-Q)

- 62 testes novos para `lab/learning_analysis.py` (bordas); suíte completa **1249 passed, 0 failed em 12,9 s** (shim de pytest fora do projeto). Sem código de `src` alterado. **Decisões (ver `docs/DECISIONS.md`):** critério de aprendizagem = tendência `improving` na maioria das seeds e progresso acima do aleatório (limiares por definir); prioridade = testes Python restantes; **F1.B = proposta "só medir", aguardando confirmação do usuário** (padrão `score` inalterado). **Próximo executável:** `curriculum/*` (`to_dict`, `novel`, `routes`, `orchestrator`), `memory/population_memory.py`, `distribution/update.py`. **Regra de trabalho:** após cada ação, documentar (CHANGELOG + RESUME_SESSION) e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_045 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_044 (F25-P)

- 33 testes novos para `lab/evolution_benchmark.py` (validação, agregados, falhas de serviço, CLI); suíte completa **1187 passed, 0 failed em 13,7 s** (shim de pytest fora do projeto). Sem código de `src` alterado. **Próximo executável:** `lab/learning_analysis.py`, `curriculum/*`, `memory/population_memory.py`, `distribution/update.py`. **Regra de trabalho:** após cada ação, documentar (CHANGELOG + RESUME_SESSION) e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_044 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_043 (F25-O)

- Suíte completa reexecutada: **1154 passed, 0 failed em 12,4 s** (via shim de pytest fora do projeto; sem pytest/rede no ambiente). Corrigido ID `"exp-1"` → `"alpha"` em `tests/test_experiment_repository.py` (violava a separação código/docs); sem código de `src` alterado. Fronteiras, separação código/docs e `compileall` aprovados. **Próximo executável:** `lab/evolution_benchmark.py`, `learning_analysis.py`, `curriculum/*`, `memory/population_memory.py`, `distribution/update.py`. **Regra de trabalho:** após cada ação, documentar (CHANGELOG + RESUME_SESSION) e devolver o ZIP completo. **Último checkpoint:** CHECKPOINT_043 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_042 (F25-N)

- 18 testes novos para `lab/episode_benchmarks.py` (relatório, instrumentação, CLI); executado isoladamente: 18 passed; suíte completa não reexecutada desde F25-G (934). Sem código de produção alterado. **Próximo executável:** `lab/evolution_benchmark.py`, `learning_analysis.py`, `curriculum/*`, `memory/population_memory.py`, `distribution/update.py`. **Último checkpoint:** CHECKPOINT_042 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_041 (F25-M)

- 11 testes novos para `lab/research.py` (estatística, comparação, serialização); arquivo executado isoladamente: 11 passed; suíte completa não reexecutada desde F25-G (934). Sem código de produção alterado. **Próximo executável:** `lab/episode_benchmarks.py`, `evolution_benchmark.py`, `learning_analysis.py`, `curriculum/*`, `memory/population_memory.py`, `distribution/update.py`. **Último checkpoint:** CHECKPOINT_041 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_040 (F25-L)

- 21 testes novos para `lab/repository.py`; arquivo executado isoladamente: 21 passed; suíte completa não reexecutada desde F25-G (934). Sem código de produção alterado. **Próximo executável:** `lab/research.py`, `episode_benchmarks.py`, `evolution_benchmark.py`, `learning_analysis.py`, `curriculum/*`, `memory/population_memory.py`, `distribution/update.py`. **Último checkpoint:** CHECKPOINT_040 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_039 (F25-K)

- 42 testes novos (`lab/benchmarks`, `lab/metadata`, `lab/storage_benchmark`); arquivos executados isoladamente: 42 passed; suíte completa não reexecutada desde F25-G (934). Sem código de produção alterado. **Próximo executável:** `lab/repository.py`, `research.py`, `episode_benchmarks.py`, `evolution_benchmark.py`, `learning_analysis.py`, `curriculum/*`, `memory/population_memory.py`, `distribution/update.py`. **Último checkpoint:** CHECKPOINT_039 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_038 (F25-J)

- 31 testes novos (`domain/objectives`, `elements`, `individual`); arquivos executados isoladamente: 31 passed; suíte completa não reexecutada desde F25-G (934). Sem código de produção alterado. **Próximo executável:** `lab/*`, `curriculum/*` (`to_dict`, `novel`, `routes`, `orchestrator`), `memory/population_memory.py`, `distribution/update.py`. **Último checkpoint:** CHECKPOINT_038 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_037 (F25-I)

- 47 testes novos (`domain/experience`, `scoring`, `movement`, `observation`); arquivo executado isoladamente: 47 passed; suíte completa não reexecutada desde F25-G (934). Sem código de produção alterado. **Próximo executável:** `domain/` (objectives, elements, individual), `lab/*`, `curriculum/*`. **Último checkpoint:** CHECKPOINT_037 (ZIP). Projeto NÃO declarado 100%.

## Retomada — CHECKPOINT_036 (F25-H)

- 50 testes novos para `persistence/experience_repository.py` (arquivo novo executado isoladamente: 50 passed; suíte completa não reexecutada). Sem código de produção alterado. **Próximo executável:** `domain/` (experience, objectives, scoring, elements, movement, observation), `lab/*`, `curriculum/*`. **Último checkpoint:** CHECKPOINT_036 (ZIP). Projeto NÃO declarado 100%: pendências de aparelho/SDK/experimentos permanecem.

## Retomada — CHECKPOINT_035 (F25-G)

- 22 testes novos (persistência, arquivo de comportamento, genealogia, mutação); suíte local 934, sem defeito novo. Funções de `src` nunca chamadas: 104 não triviais (de 150). **Próximo executável:** `persistence/experience_repository.py`, `domain/` (experience, objectives, scoring, elements, movement, observation), `lab/*`, `curriculum/*`. **Último checkpoint:** CHECKPOINT_035.

## Retomada — CHECKPOINT_034 (F25-F)

- 43 testes novos (componentes de interação, comportamentos de cenário, sensores auxiliares, cenários físicos); suíte local 912, sem defeito novo. **Próximo executável:** `lab/*`, `cooperation/roles.py`, repositórios de persistência, `distribution/update.py`, `evolution/behavior_archive.py`. **Último checkpoint:** CHECKPOINT_034.

## Retomada — CHECKPOINT_033 (F25-E)

- 35 testes novos (consolidação da retenção, serialização do curriculum, papéis de equipe); suíte local 869, sem defeito novo. **Próximo executável:** `domain/interactions.py`, `engine/scenario.py`, `domain/sensors.py`, `lab/*`, `cooperation/roles.py`. **Último checkpoint:** CHECKPOINT_033.

## Retomada — CHECKPOINT_032 (F25-D)

- 24 testes novos (consultas coletivas, `report_wrong_path`, `run_brain`, codec cooperativo de `EpisodeRunner`); suíte local 834, sem defeito novo. **Próximo executável:** novo perfil de funções nunca chamadas para achar o que resta. **Último checkpoint:** CHECKPOINT_032.

## Retomada — CHECKPOINT_031 (F25-C)

- 23 testes novos (memória de chat/herança, políticas de replay, dashboard); suíte local 791. **Próximo executável:** consultas coletivas de `engine/episode.py`. **Último checkpoint:** CHECKPOINT_031.

## Retomada — CHECKPOINT_030 (F25-B)

- Corrigido crash do scanner de integridade com SQLite corrompido; 20 testes novos (equipe e integridade). Suíte local: 768. **Próximo executável:** `memory/population_memory.py`, `memory/decision.py`, `lab/dashboard.py`, consultas coletivas de `engine/episode.py`. **Último checkpoint:** CHECKPOINT_030.

## Retomada — CHECKPOINT_029 (F25-A)

- Varredura de nomes indefinidos limpa; 43 testes novos para código sem cobertura (objetivos, relógio/runner/mundo, trackers de currículo). Suíte local: 748 testes. **Próximo executável:** testes para `persistence/integrity.py`, `cooperation/team.py`, `memory/population_memory.py`, `memory/decision.py`, `lab/dashboard.py` (lista no CHANGELOG, F25-A). **Último checkpoint:** CHECKPOINT_029.

## Retomada — CHECKPOINT_028 (F24-B)

- Vetores de paridade de raios adicionados; suíte local 705 testes. Restam 2 `[ ]` (port de hotspots e aparelho). Último trabalho executável sem aparelho/SDK: vetores de física/colisões (opcional; só vale se a física for candidata a hotspot após medição). **Último checkpoint:** CHECKPOINT_028.

## Retomada — CHECKPOINT_027 (F24-A)

- Vetores de paridade MLP (lado Python) criados; suíte local 704 testes. Restam 2 `[ ]`: port Kotlin de hotspots (exige medição em aparelho, protocolo em `docs/OPERATIONS.md`) e validação em aparelho. **Próximo executável:** vetores de paridade para sensores/raios e física; depois, nada sem aparelho ou SDK.
- **Checkpoint anterior:** CHECKPOINT_027.

## Retomada — CHECKPOINT_026 (F17-A)

- Corrigidos 2 bugs no transporte de objetos (NameError e re-coleta imediata) e adicionado `tests/test_combined_skills_regression.py`. Suíte: 702 passed. Restam 3 `[ ]` (hotspots Kotlin, paridade Kotlin/Python, aparelho). **Próximo:** F18-A, vetores de referência Python para paridade numérica (sem port Kotlin) e profiling de hotspots em Python.
- **Último checkpoint:** CHECKPOINT_026.

## Retomada — CHECKPOINT_025 (2026-12-05, F19-O)

- **Implementação executável do roadmap esgotada.** Restavam 4 `[ ]` (3 após F17-A), todos bloqueados: port Kotlin de hotspots e paridade Kotlin/Python (medição física), validação em aparelho (autorização e aparelho) e habilidades antigas em fases combinadas (experimento de aprendizagem). F1.B/F1.C aguardam escopo do usuário (reward, fitness e seleção não podem mudar sem ele).
- **Validação Python concluída localmente:** 698 testes e 14 subtests aprovados em 13,40 s (Python 3.13.18, pytest 9.1.1); checagens de fronteira e de separação código/docs aprovadas; `compileall` sem erros. Detalhes no CHANGELOG (F19-O).
- **Pendente:** JUnit/Kotlin e `:app:assembleDebug` (sem Android SDK nem rede neste ambiente), aparelho físico, medições de hotspots, experimentos de aprendizagem.
- **Próximo passo para retomar:** (1) executar JUnit e o build no CI/ambiente com SDK; (2) o usuário definir o escopo de F1.B; (3) validação em aparelho com autorização.
- **Projeto NÃO declarado 100% concluído:** há requisitos pendentes e módulos `[~]` sem validação final.
- **Checkpoint anterior:** CHECKPOINT_025.

## Estado confirmado

- A `main` está no commit `ad11534`.
- F1.A.1 (fitness estável), F1.A.3 (métrica reavaliável) e F1.A.4 (elitismo alinhado ao ranking) estão integrados.
- A suíte Python no CI do commit de referência passou: 662 testes e 14 subtests em 17,18 s.
- O workflow compilou `:app:assembleDebug` e publicou o APK debug.
- O workflow não executa JUnit/Kotlin, testes instrumentados, instalação em aparelho, benchmark físico ou release.
- Configuração Android: AGP 8.7.3, Kotlin 2.0.21, Chaquopy 17.2.0, Python 3.13, Gradle 8.14.8, Java 17 e SDK 35.
- A branch experimental `investigation/claude-cp-f4a1` foi apagada após integração seletiva.

## Ordem de leitura

1. [Estado real por fase](docs/STATUS.md): fonte canônica de implementação, cobertura e lacunas.
2. [Projeto e roadmap](docs/PROJECT.md).
3. [Motor e arquitetura](docs/ENGINE.md).
4. [Editor e fases](docs/EDITOR.md).
5. [Operações, testes e Android](docs/OPERATIONS.md).
6. [Decisões](docs/DECISIONS.md) e [auditorias](docs/AUDITS.md).

## Validação parcial (2026-12-05, após o CHECKPOINT_013)

- `python -m unittest discover -s tests` com Python 3.12.3: 164 testes aprovados (incluindo os 18 novos de `test_lab_observability.py`); 28 módulos não carregaram porque `pytest` não está instalado e não há rede. Lista no CHANGELOG. **Suíte completa ainda não validada**: rodar `PYTHONPATH=src python -m pytest -q` num ambiente com pytest. JUnit/Kotlin, aparelho e experimentos seguem pendentes. Último checkpoint anterior: CHECKPOINT_016 (F19-F: `experiments.members` e `IndividualInspector` com sensores, atividade neural e replay por indivíduo; Kotlin sem build, 19 testes Python do arquivo novo aprovados via unittest).

## Retomada — F19-G (2026-12-05, após o CHECKPOINT_016)

- **Concluído (escrito, não compilado):** F19-G, comparação de experimentos no Android. Arquivos: `Models.kt`, `NlgRepository.kt`, `NlgViewModel.kt`, `ui/ComparisonSection.kt` (novo), `ui/LabScreen.kt`, `ui/App.kt`, `ObservabilityModelsTest.kt`, `CHANGELOG.md`, `docs/PROJECT.md`.
- **Testes reservados para a etapa final:** `ObservabilityModelsTest` (3 novos), `:app:assembleDebug` e a suíte Python completa.
- **Itens `[ ]` restantes do PROJECT.md:** janela de simulação, visualização de sensores e de execução individual e execução simultânea (UI Fase 24); ajuda contextual do editor; port de hotspots e paridade Kotlin (exigem medição física); validação em aparelho; habilidades antigas em fases combinadas (validação final).
- **F19-H (CHECKPOINT_018):** ajuda do editor e execução simultânea já existiam; roadmap corrigido para `[~]`, sem código novo.
- **F19-I/J (CHECKPOINT_020):** decisão resolvida pela opção (a), aditiva: `metadata.sensor_layout` gravado e exposto em `experiments.observations`; inspetor Android rotula os sensores. Arquivos: `engine/episode.py`, `lab/observability.py`, `Models.kt`, `ui/IndividualInspector.kt`, `ObservabilityModelsTest.kt`, `tests/test_lab_observability.py`, `CHANGELOG.md`, `docs/PROJECT.md`.
- **Testes reservados:** suíte Python completa (incluindo 2 novos), `ObservabilityModelsTest` (2 novos), build Android e um teste de `EpisodeRunner.sensor_layout()` com episódio real.
- **F19-K (CHECKPOINT_021):** trajetória gravada (`experiments.trajectory`) e desenho no inspetor; arquivos: `lab/observability.py`, `service/core_service.py`, `Models.kt`, `NlgRepository.kt`, `NlgViewModel.kt`, `ui/IndividualInspector.kt`, testes Python e JUnit, `CHANGELOG.md`, `docs/PROJECT.md`. Testes reservados: 3 Python e 2 JUnit novos, mais a suíte completa.
- **Próximo:** os `[ ]` restantes são janela de simulação (Fase 24), port Kotlin de hotspots e paridade, validação em aparelho e habilidades antigas em fases combinadas; todos exigem decisão de interface, medição física ou a validação final.
- **Validação parcial F19-L:** `test_lab_observability` 25/25 e `test_sensor_layout` 1/1 aprovados via unittest; discover geral 200 testes, 28 erros só por falta de pytest. Pendente: pytest completo, JUnit, build Android, aparelho.
- **Contagem do roadmap (`docs/PROJECT.md`, 2026-12-05):** 368 itens: 41 `[x]` (com evidência), 323 `[~]` (escritos, validação final pendente) e 4 `[ ]` (a janela de simulação passou a `[~]` em F19-N após conferir `LiveScreen` e `PhaseTestScreen`). É contagem de caixas, não esforço nem qualidade; "implementado" não equivale a "validado".
- **Os 4 `[ ]` restantes:** port Kotlin de hotspots e paridade Kotlin/Python (medição física); validação em aparelho; habilidades antigas em fases combinadas (exige experimento de aprendizagem, que teste unitário não comprova). Nenhum tem trabalho executável sem decisão do usuário, aparelho ou ambiente com pytest/SDK.
- **Checkpoint anterior:** CHECKPOINT_024 (F19-N, janela de simulação).

## Sessão atual — F19-A (2026-12-05, retomada pelo CHECKPOINT_009)

- **Concluído (escrito, não executado):** F19-A, observabilidade do laboratório. Arquivos: `src/neural_link_game/lab/observability.py` (novo), `lab/dashboard.py`, `lab/metadata.py`, `service/core_service.py`, `tests/test_lab_observability.py` (novo), `docs/PROJECT.md`, `docs/STATUS.md`, `CHANGELOG.md`.
- **Como o item foi escolhido:** as frentes MEM-01 a MEM-06 listadas no roadmap já estão escritas; os 18 itens `[ ]` restantes do `PROJECT.md` eram de interface Android, medição física ou validação física, exceto os 9 da Fase 19. `ExperimentDashboard` não tinha testes nem exposição no serviço.
- **Testes reservados para a etapa final:** `tests/test_lab_observability.py` e a suíte completa. Feitas apenas checagens de sintaxe (`py_compile`, `ast.parse`).
- **F19-B concluído (escrito, não executado):** `experiments.compare` e `experiments.replay` em `service/core_service.py` e `lab/observability.py`; três testes novos no mesmo arquivo de testes. Último checkpoint: CHECKPOINT_011.
- **F19-C concluído (escrito, sem build Kotlin):** modelos/parsers em `Models.kt` e métodos em `NlgRepository.kt`. - **F19-D concluído (escrito, não executado):** `ObservabilityModelsTest.kt` e `org.json` em `testImplementation`. Último checkpoint: CHECKPOINT_013.
- **Pendente na Fase 19:** telas Android (Fase 24) e validação final (rodar `ObservabilityModelsTest` e `test_lab_observability.py`).
- **Próximo:** não restam itens executáveis em Python na Fase 19; os `[ ]` restantes são Kotlin/UI, port de hotspots (exige medição física) ou validação em aparelho. F1.B aguarda escopo do usuário.
- **Bloqueios:** sem SDK Android e sem aparelho; itens de Kotlin/UI e medição física ficam preservados como pendência.

## Sessão anterior — MEM-04 (2026-12-05)

- **Concluído (escrito, não executado):** expiração por idade e métricas da fila de partilha coletiva. Arquivos: `src/neural_link_game/engine/episode.py`, `lab/repository.py`, `examples/run_a_to_b_population.py`, `tests/test_collective_flags.py`, `CHANGELOG.md`, `docs/PROJECT.md`.
- **Testes reservados para a etapa final:** os três novos em `tests/test_collective_flags.py` mais a suíte completa.
- **Pendente em MEM-04:** validação 2+X, conexão com a memória individual e medição de custo por tick.
- **Próximo:** as demais frentes de memória citadas em MEM-01 (consultas sob demanda, comunicação voluntária, escalonamento do ciclo de vida), conferindo o código antes de cada uma.
- **MEM-05 concluído (escrito, não executado):** linha de base coletiva sob demanda, congelada no cursor do nascimento (opção A: lotes por arquivamento, sem migração). Arquivos: `memory/experience_deposit.py`, `memory/semantic_memory.py`, `examples/run_a_to_b_population.py`, `tests/test_experience_deposit.py`, `tests/test_integration_consolidation.py`, `CHANGELOG.md`. Testes reservados para a etapa final; medir ainda o ganho de memória por vida.
- **MEM-06 concluído e validado localmente:** escalonamento da consulta à memória coletiva, janela de 5 ticks **ligada por padrão** (decisão do usuário); `collective_query_interval_ticks=1` restaura o comportamento anterior. Arquivos: `engine/episode.py`, `lab/repository.py`, `tests/test_collective_flags.py`, `CHANGELOG.md`. Alcance: `memory_decision_policy` é `None` nos caminhos populacional e evolutivo (coordinator e `run_a_to_b_population.py`), então a janela só atua em uso direto do `EpisodeRunner` com política definida; nas execuções atuais não há efeito a medir.
- **Validação local (2026-12-05, Python 3.12.3):** `PYTHONPATH=src python -m pytest -q` → **672 passed, 14 subtests passed em 12,64 s**, com MEM-04, MEM-05 e MEM-06 aplicados. Execução local, sem CI associado a este estado; não cobre JUnit/Kotlin, aparelho nem experimentos de aprendizagem.
- **Medição sintética MEM-05:** ≈ 14.811 KiB (antecipada) contra ≈ 132 KiB (sob demanda) para 200 de 20.000 contextos; custo de ≈ 2,6 ms por contexto novo consultado. Detalhes e limites no CHANGELOG. Falta medir com dados reais de experimento e o custo por tick da fila de partilha (MEM-04).
- **Medição sintética MEM-04:** observação ≈ 28,7 µs/tick (desligado), ≈ 29,2 µs (ligado, fila vazia), ≈ 32,6 µs (fila de 32); enfileirar+decidir ≈ 2,8 µs. Falta medir em execução populacional real.
- **Benchmark multi-seed local (descritivo):** 3 seeds × 6 gerações, sem sucesso nem conclusão; melhor score cai após a geração 0 nas três seeds (detalhes no CHANGELOG). Comparar `stable` e `score` exige parametrizar `lab/evolution_benchmark.py` (F1.B, aguardando escopo).
- **CI:** passo JUnit informativo adicionado, ainda não executado em runner Android.
- Percentual real do roadmap: não calculado; STATUS.md segue como fonte do estado por fase.

## Próxima etapa recomendada

F1.A.4 está encerrado. O próximo submódulo de F1 ainda não foi definido. Antes de iniciar F1.B/F1.C, escolher problema, contrato, critérios de aceite, testes específicos e limites de alteração.

Lacunas prioritárias:
- executar JUnit/Kotlin em CI;
- validar fluxos críticos do editor e do serviço em aparelho Android;
- executar benchmarks físicos com protocolo reproduzível;
- executar experimentos controlados para medir aprendizagem, retenção, generalização, transferência e cooperação;
- atualizar STATUS.md somente com novas evidências.

## Regras de trabalho

- Prioridade: instruções explícitas, contratos e decisões aprovadas, estado do código e, depois, roadmap histórico.
- Não alterar reward, fitness, penalidades, política de vida ou regras de aprendizagem sem escopo explícito.
- Não declarar aprendizagem a partir de testes unitários ou mera movimentação.
- Manter dados de experimentos fora do código de produção e preservar o isolamento entre experimentos.
- Preservar o histórico de CPs; atualizar o estado atual em STATUS.md.
- Toda integração deve ter testes específicos, regressão completa e evidência de CI compatível com o escopo.

## Evidências

- [CI 47541420431](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47541420431)
- [Commit ad11534](https://github.com/Kyra2214/NeuralLinkGame/commit/ad11534d883245fc02cfbc304526091faccbb3a3)
- [F1.A.1](docs/F1A1_STABLE_FITNESS.md) · [F1.A.3](docs/F1A3_REEVALUABLE_SELECTION.md) · [F1.A.4](docs/F1A4_STABLE_ELITISM.md)


## Retomada — módulo de build Android (2026-12-06)

- A suíte Python completa, a integração selecionada e a cobertura dinâmica já foram executadas e documentadas.
- O build `gradle --no-daemon --warning-mode all --stacktrace :app:assembleDebug` foi tentado em `android/` e terminou com código 127: não há Gradle, `javac`, Android SDK nem `android/local.properties` neste sandbox. Nenhum APK foi gerado.
- Não foi atribuído defeito ao código Android. A validação deve ocorrer no workflow `.github/workflows/android-apk.yml` ou em ambiente com JDK/Gradle/SDK compatíveis.
- **Próximo módulo:** classificar as lacunas de cobertura dinâmica e os caminhos de código não exercitados, preservando o código e registrando decisões antes de qualquer alteração.
- Este módulo foi documentado em `docs/AUDITS.md` seção 19 e deve ser commitado antes da próxima frente.


## Retomada — auditoria das sete menores coberturas (2026-12-06)

- Branch: `audit/coverage-seven-2026-12-06`, baseada na `main` consultada em 2026-12-06.
- Sete módulos tratados em sequência: curriculum orchestrator, curriculum dataset, evolution topology, atomic publish, phase validation, JSON document e cooperative codec.
- Testes de borda adicionados aos sete módulos. Defeito concreto encontrado e corrigido em `json_document.encode_document`: versões booleanas/flutuantes eram serializadas, apesar do contrato de versão inteira; entradas de tipo inválido no decoder agora são encapsuladas como `PersistenceError`.
- Nenhuma alteração em reward, fitness, penalidades, memória de experimento ou schema SQLite.
- **Validação pendente:** o sandbox não conseguiu clonar o GitHub por falha de DNS. Não declarar testes aprovados nem percentuais novos até a execução CI. APK continua fora do escopo desta frente.


## Resultado — auditoria das sete menores coberturas (2026-12-06)

- PR #18 integrado à `main` por squash: `db8f9c9`.
- CI #621: 2.173 testes Python e 33 subtests passaram em 58,95 s. CI #622 passou novamente com os testes adicionais da validação de objetivos.
- CI #623 passou pela suíte Python instrumentada e pelo comando de relatório de cobertura dos sete módulos; os percentuais atualizados devem ser consultados no log final desse job, sem estimativas.
- Testes adicionados aos sete módulos; correção de validação em `persistence/json_document.py` para exigir `kind` texto e `schema_version` inteiro positivo não booleano.
- Reward, fitness, penalidades, aprendizagem e dados de experimentos permaneceram intactos. APK fora do escopo.


## Métricas da auditoria — 2026-12-06

- CI #623 aprovou 2.175 testes e 33 subtests em 106,34 s.
- Cobertura combinada linhas/branches: orchestrator 78%, dataset 100%, topology 95%, atomic_publish 100%, phase_validation 98%, json_document 100%, codec 98%; total 92% nos sete módulos.
- O relatório localizou o principal restante no caminho multi-geração do orchestrator. PR #19 acrescenta um teste de integração para transição de fase, preservação de cérebro, metadados e checkpoints; CI em andamento.
- Build Kotlin do APK não foi investigado, pois está fora do escopo solicitado.


## Complemento — transição de fase do orquestrador

- PR #19 integrado à `main` por squash: `c17f000`.
- Teste de integração com população real cobre duas gerações, provider de fase, rebind dos episódios, preservação de parâmetros neurais/IDs, metadados e checkpoints.
- CI #625 passou na etapa Python instrumentada; aguardando o log final para registrar a nova cobertura do orquestrador.


## Retomada — regra de penalidade A→B (2026-12-06)

- Regra confirmada: B é oculto; direção escolhida, exploração sem descoberta global e retorno por célula não são erros. Penalizar somente andar a esmo/repetição improdutiva comprovada ou estagnação real.
- Auditoria registrada em docs/AUDITS.md na branch audit/penalty-domain-rule-2026-12-06.
- Retificação: exploration.pressure é um sinal válido porque o indivíduo recebe o mapa herdado; ausência de descoberta global indica falta de contribuição nova para o conhecimento coletivo, não simples falta de exploração pessoal. A incompatibilidade confirmada é cell.repeated (-30 na terceira entrada sem provar improdutividade).
- D9/planejamento contextual é alinhado em princípio, mas a reentrada em célula recente ainda precisa ser validada contra retornos exploratórios legítimos. inactivity.penalty exige dez passos sem deslocamento e sem comando.
- Nenhuma regra de reward/fitness foi alterada. Próxima ação: corrigir a configuração padrão A→B e adicionar regressões que provem que exploração e retorno legítimos não são punidos, mantendo punição somente para repetição sem propósito e estagnação real.


## Retomada — correção do regime padrão A→B (2026-12-06)

- Branch: audit/penalty-domain-rule-2026-12-06.
- Corrigido run_a_to_b_population.py: sem --penalty-regime, o executor agora usa contextual em vez de legacy.
- Atualizado tests/test_example_run_a_to_b_main_setup.py para exigir contextual no resumo da execução padrão.
- Documentados os achados e a correção em docs/AUDITS.md e CHANGELOG.md.
- O regime legacy continua selecionável explicitamente para compatibilidade histórica; não é mais o padrão A→B.
- Ainda não foram executados pytest, análise dinâmica ou CI nesta etapa. Próximo: validar os testes específicos, revisar a lógica D9 para garantir que o limiar só puna sequência realmente improdutiva, e continuar as outras frentes da auditoria.


## Retomada — rastreamento de gravação de evidências semânticas (2026-12-06)

- EpisodeRunner.step() é o único chamador de produção localizado para SemanticMemory.record_outcome(); a chamada ocorre uma vez ao final de cada passo e inclui individual_id, generation, episode_id e world.tick.
- A tabela aceita chamadas repetidas, mas o fluxo normal avança tick por step e não foi localizado retry que repita o mesmo tick. A ausência de UNIQUE, sozinha, não comprova duplicação.
- Classificação: risco de idempotência para chamada repetida externa/recuperação; defeito não confirmado. Não implementar deduplicação sem demonstrar o caminho de repetição e preservar múltiplas evidências legítimas.
- Registrado em docs/AUDITS.md. Nenhum teste ou alteração de produção nesta frente.


## Retificação — mapa herdado e pressão global (2026-12-06)

- O indivíduo nasce com o mapa herdado. Logo, uma região não percorrida pessoalmente pode já ser conhecida pela população/linhagem; a falta de descoberta verde global é um sinal válido de falta de contribuição nova.
- Retirada a classificação de exploration.pressure como defeito. Não remover essa pressão por presumir que toda exploração pessoal é novidade global.
- O ajuste necessário é retirar a penalidade simplista por terceira entrada na mesma célula, mantendo a pressão por contribuição global. O regime contextual atual desliga ambas, então precisa ser refinado antes de ser considerado a configuração final.


## Correção — pressão global preservada no regime contextual (2026-12-06)

- EpisodeRunner.step() agora avança ExplorationPressureTracker nos dois regimes; exploration.pressure também é considerada evidência coletiva nos dois.
- O executor A→B mantém contextual como padrão, remove a penalidade automática por terceira entrada na mesma célula e preserva pressão por contribuição de descoberta global.
- O cabeçalho e os testes de regime foram atualizados. Arquivos alterados: src/neural_link_game/engine/episode.py, src/neural_link_game/examples/run_a_to_b_population.py, tests/test_penalty_regime.py e tests/test_example_run_a_to_b_main_setup.py.
- Testes não executados; validação pendente.


## Retomada — revisão normativa da branch de penalidades (2026-12-06)

- Branch revisada: `audit/penalty-domain-rule-2026-12-06`; divergente da `main` (19 à frente, 6 atrás no momento da revisão).
- Conflitos confirmados: D9 trata reentrada recente como repetição improdutiva sem prova contextual suficiente; regime contextual desliga -50 por inatividade e não implementa -30 condicional; D9 depende de flag independente e pode ficar desligado; docstring do regime está desatualizada sobre pressão.
- Conformidades: pressão global permanece ativa nos dois regimes e reinicia em descoberta global nova; D8/D9 examinado não consulta B oculto nem fornece rota; não foi encontrado produtor ativo de `path.wrong` no fluxo revisado.
- Não integrar ainda. Não houve alteração de código nem execução de pytest/CI nesta revisão estática. Próxima etapa: corrigir os critérios e acrescentar regressões descritas em `docs/AUDITS.md`, sem alterar regras de reward/fitness ou seleção.


## Retomada — correção das penalidades conforme regras fundamentais (2026-12-06)

- Branch: `audit/penalty-domain-rule-2026-12-06`; alterações isoladas, não integradas.
- D9: só recebe `confirmed_unproductive_repetition=True` quando o chamador dispõe de evidência contextual independente. Reentrada, imobilidade e bloqueio não são prova.
- -30: terceira entrada exige confirmação contextual D9 no mesmo passo; sem isso, não pune.
- -50: dez passos sem deslocamento e sem ação relevante observada, nos dois regimes. Imobilidade não entra também na D9.
- Pressão global: permanece nos dois regimes; evidência de inatividade é reconhecida coletivamente em ambos.
- Regressões atualizadas em `tests/test_repetition.py`, `tests/test_individual_planning.py` e `tests/test_penalty_regime.py`.
- Documentação alinhada em `docs/ENGINE.md` e `docs/PROJECT.md`.
- Ainda falta executar pytest/CI e revisar os resultados antes de considerar a correção validada. Não integrar/rebasear até nova comparação com main.


- Complemento: progresso coerente em direção ao destino declarado, mesmo desconhecido, prevalece sobre sinal D9 externo. `EpisodeRunner.step()` aceita `action_relevant=True` para espera/ação necessária sem movimento.


## Estado final desta rodada de correções (2026-12-06)

- Último commit de código revisado: `868ee74d37210b22430a1550571398f67eb8cea1`; commits seguintes apenas registram estado/documentação.
- Compare atual: 52 commits à frente e 6 atrás de `main`; merge-base `5e95fc8b1d0244b58fb98d4d0fae36daa0475e9c`.
- GitHub não reporta checks para o head e não há workflow de push para esta branch; o workflow está configurado para push em `main` e pull requests.
- Não foi aberto PR, não houve merge/rebase e pytest/CI não foram executados. Correções e regressões estão publicadas, mas validação dinâmica continua pendente.


## Retomada — auditoria centrada no motor de exploração (2026-12-06)

- A regra normativa atualizada de `main` foi copiada integralmente para `REGRAS_DO_PROJETO.md` nesta branch, sem merge/rebase.
- E-001 confirmado e corrigido: a pressão global agora reinicia para qualquer descoberta global nova e válida, inclusive descoberta semântica (item, porta, entidade ou objetivo). Somente descoberta espacial atualiza célula/distância; descoberta sem posição não inventa geometria.
- Adicionado `ExplorationPressureTracker.record_discovery(tick)`; `record_green()` continua mantendo os dados geométricos e reinicia o mesmo relógio global.
- Testes adicionados em `tests/test_exploration_pressure.py` e `tests/test_progress_feedback.py` para descoberta semântica nova e conhecida. Ainda não executados.
- E-002 registrado como risco de desenho a investigar: o intervalo da pressão usa metade da distância média/última célula verde desde a origem como quantidade de passos. A fórmula tem testes históricos explícitos; não foi alterada.
- E-003 confirmado: o fluxo populacional não produz automaticamente `confirmed_unproductive_repetition=True`. Assim, D9 e -30 condicional ficam inativos na execução normal. Não criar heurística baseada em ausência de descoberta, reentrada ou falha de missão; definir evidências de ciclo improdutivo e regressões de exploração legítima primeiro.
- Documentação atualizada em `docs/AUDITS.md`, `docs/ENGINE.md` e `CHANGELOG.md`.
- Branch `audit/penalty-domain-rule-2026-12-06`: 63 commits à frente e 7 atrás de `main`; merge-base `5e95fc8b1d0244b58fb98d4d0fae36daa0475e9c`. Não integrar/rebasear antes de reconciliar a divergência.
- Nenhum pytest/CI executado nesta rodada. As alterações estão publicadas na branch, mas aguardam validação dinâmica.


## Correção — exploração de conhecimento herdado (2026-12-06)

- Corrigido `ContextualPlanning.assess()`: o modo `explore` não exige que o destino seja desconhecido para ser considerado uma ação com propósito.
- Movimento coerente com a intenção de explorar uma célula já presente no mapa herdado continua válido como investigação; não exige descoberta global imediata.
- Confirmação contextual explícita de repetição improdutiva continua prevalecendo e não é mascarada pela intenção `explore`.
- Testes de regressão escritos em `tests/test_individual_planning.py`; ainda não executados nesta sessão.
- E-003 permanece aberto: não foi criada heurística automática frágil para D9/-30.
- Nenhuma alteração em reward, pressão global, fitness, seleção, herança ou missão.

## Correção — replanejamento e sequência D9 (2026-12-06)

- Identificado E-005: `replanned_action` entrava diretamente em `purposeful`, permitindo que a mera declaração de novo plano apagasse a sequência de repetição.
- Corrigido `ContextualPlanning.assess()`: replanejar isoladamente não é ação com propósito e preserva a sequência sem gerar punição automática.
- Evidência real da ação (exploração coerente, informação nova, necessidade ou ameaça observada) continua podendo zerar a sequência.
- Repetição explicitamente comprovada continua contando no passo de replanejamento.
- Testes adicionados em `tests/test_repetition.py`; não executados nesta sessão.
- D9 ainda aguarda produtor contextual automático seguro no fluxo populacional (E-003).

## Correção — mudança de direção durante exploração (2026-12-06)

- Identificado E-006: o alvo provisório derivado da ação anterior podia ficar obsoleto quando o indivíduo mudava de direção mantendo o modo `explore`.
- Corrigido `IndividualPlanner.assess()`: qualquer deslocamento efetivo enquanto a intenção atual é `explore` permanece coerente com a exploração, sem exigir aproximação do alvo provisório antigo.
- Passos sem deslocamento não são protegidos por essa regra; confirmação contextual D9 continua prevalecendo.
- Teste adicionado em `tests/test_individual_planning.py`; não executado nesta sessão.
- E-003 continua pendente: produtor contextual automático para D9/-30 ainda precisa de evidência segura.

## Verificação da herança do mapa espacial (2026-12-06)

- Inspecionado o fluxo `PopulationMemoryManager.load_inheritance()` → `EpisodeRunner.inherited_knowledge` → `spatial_map_knowledge` → `_ensure_individual_map_seeded()`.
- Não foi identificada falha funcional nesse caminho para a mesma fase/revisão/mapa.
- Lacuna encontrada na cobertura: o teste verificava consulta ancestral no `WorldKnowledgeMemory`, mas não a presença da célula no `IndividualSpatialMap` de decisão.
- Adicionada asserção de integração em `tests/test_world_knowledge_memory.py` para `heir.individual_map.knows((200, 0))`.
- Teste ainda não executado nesta sessão.

## Aprofundamento E-003 — produtor contextual D9/-30 (2026-12-06)

- Reinspecionado o ciclo `EpisodeRunner.decide()` → `EpisodeRunner.step()` → `_assess_planning()` → `IndividualPlanner.assess()` → `RepetitionTracker.observe()`. O executor populacional chama `episode.step(action)` sem confirmação, portanto D9 e -30 seguem sem produtor automático.
- `CuriosityArchive` usa assinatura quantizada de observação + ação + próxima observação e agrega transições de toda a população. Serve como diagnóstico de novidade estatística, não como prova de improdutividade de um indivíduo; não conectar diretamente ao booleano D9.
- Risco genérico de integração: `decide()` declara o plano com a ação neural antes de possíveis substituições por replay de memória. Um futuro avaliador deve usar a ação realmente executada e a consequência correspondente. O executor A→B atual não configura esses caminhos de replay.
- Direção segura: classificador local por vida, baseado em repetição persistente de sequência estado/ação executada/consequência, sem investigação/interação/progresso válido. Reentrada, mapa conhecido, falta de descoberta global, falta de movimento ou novidade estatística coletiva isolados nunca confirmam improdutividade.
- E-003 permanece aberto. Nenhuma heurística ou penalidade foi ativada. Inspeção estática; testes/CI não executados.


## Correção E-009 — eventos de interação e inatividade -50 (2026-12-06)

- Identificada lacuna: o reconhecimento de ação relevante não cobria eventos de sucesso já emitidos por `CarrySystem` (`item.picked_up`, `item.dropped`, `item.pushed`) nem `entity.defeated`.
- Atualizado `produced_information()` para reconhecer esses eventos somente quando o payload atribui a ação ao próprio indivíduo.
- Isso impede falso -50 quando a interação ocorre sem deslocamento. Colisões, comandos bloqueados e eventos de outros indivíduos continuam sem proteção automática.
- Testes de regressão adicionados em `tests/test_individual_planning.py`. Pytest/CI ainda não executados.


## Auditoria E-002 — histórico da pressão global (2026-12-06)

- Histórico consultado: `f839a58` criou pressão baseada no tick da última descoberta verde; `f065c15` trocou a referência para distância geométrica desde A; `e31e473` passou a amostrar a última distância em cada checkpoint de 100 passos; `96ee7f0` corrigiu o caso de uma única rota.
- A fórmula atual é uma decisão deliberada historicamente, mas a justificativa de produto não foi encontrada nos commits. Repetir a mesma distância em checkpoints sem nova descoberta pode ponderar várias vezes a mesma referência.
- E-002 continua como risco/decisão de desenho pendente. Fórmula mantida; não alterar sem confirmação da intenção. Nenhuma relação com B foi introduzida.
