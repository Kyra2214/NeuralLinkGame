## AUD-NEW-06 — concorrência na publicação e limpeza de APK

**Classificação:** risco de corrida confirmado por inspeção do workflow; mitigação aplicada; validação operacional pendente.

**Evidência:** o workflow publicava o artefato e depois removia todos os artefatos anteriores com o mesmo nome na branch. Não havia grupo de concorrência. Duas execuções simultâneas na mesma branch poderiam observar e apagar artefatos umas das outras, produzindo resultado dependente da ordem de publicação/limpeza.

**Correção:** configurado `concurrency.group: android-apk-${{ github.ref }}` com `cancel-in-progress: false`, serializando execuções do workflow por ref e evitando duas rotinas de publicação/limpeza simultâneas na mesma branch. O grupo é separado por ref, portanto branches distintas não bloqueiam umas às outras.

**Validação parcial:** CI `47644806164` no commit `1937476` concluiu com sucesso; publicação do APK e limpeza de um artefato anterior foram executadas. A configuração `concurrency` está presente no workflow atual. **Ainda pendente:** teste de estresse com duas execuções concorrentes e confirmação explícita de que a execução mais recente permanece como artefato final. Execuções iniciadas antes da configuração não são serializadas retroativamente.

## AUD-NEW-05 — compilação Kotlin: extensão duplicada e import ausente

**Classificação:** defeito de compilação confirmado; correção aplicada; CI posterior pendente.

**Evidência de CI:** execução `47643992808`, commit `2ebdd3f`, falhou em `:app:compileDebugKotlin`. O log aponta duas declarações top-level idênticas de `JSONObject.optStringOrNull` em `Models.kt` (linhas 202 e 568), causando overload conflitante e ambiguidades em chamadas subsequentes. O mesmo log aponta `labelledObservation` não resolvida em `IndividualInspector.kt`.

**Correções:** removida a segunda declaração duplicada de `optStringOrNull`; adicionado o import explícito de `com.neurallinkgame.app.labelledObservation` em `IndividualInspector.kt`.

**Atualização:** os testes Kotlin apontaram também dois argumentos nomeados incorretos (`w`/`h`) em `EditorDraftRouteTest.kt`, corrigidos para `width`/`height` no commit `7e86833`. A CI `47646178820` confirmou 2.179 testes Python + 33 subtests, compilação APK debug e publicação do APK, mas `:app:compileDebugUnitTestKotlin` continuou falhando em `EditorDraftEditingTest.kt`: métodos de teste estavam fora da classe por uma chave fechada antecipadamente, e dois literais `90` precisavam ser `90.0`. Correção aplicada no commit `84d2925`: escopo da classe restaurado e literais de rotação tipados como `Double`. Nova CI `47646547874` está pendente. Não considerar AUD-05 fechado até `:app:testDebugUnitTest` passar sem erros.

## AUD-NEW-04 — promoção de evidência duplicada

**Classificação:** defeito confirmado e correção aplicada; validação de suíte pendente.

**Evidência:** `discovery_evidence` usa `evidence_id` como chave única. O antigo `INSERT OR IGNORE` descartava uma segunda submissão da mesma evidência, mesmo quando ela passava de `validated=False` para `validated=True`. Assim, `independent_confirmation` permanecia falso e a observação não podia contribuir para a confirmação independente.

**Correção:** o insert agora usa `ON CONFLICT(evidence_id) DO UPDATE` e promove `independent_confirmation` com `MAX(valor_existente, valor_novo)`. A operação é monotônica: uma evidência elegível não volta a ser inelegível por uma repetição posterior.

**Regressão:** `test_duplicate_evidence_can_be_promoted_to_independent_confirmation` cobre promoção da mesma evidência, preservação da exigência de duas fontes distintas, validação após a segunda fonte e recompensa ao primeiro autor.

**Validação:** CI `47645144894`, no commit `5145cc4` que contém a correção e os testes, concluiu com sucesso; a suíte Python registrou 2.179 testes e 33 subtests aprovados, sem falhas. O job Kotlin informativo ainda apresentou os erros de argumentos nomeados posteriormente corrigidos em `7e86833`.

## AUD-NEW-03 — fallback de publicação sem atomicidade

**Classificação:** defeito confirmado; correção aplicada; validação de CI pendente.

**Evidência original:** o fallback copiava diretamente para o destino com modo exclusivo, permitindo que um encerramento abrupto deixasse um arquivo parcial visível.

**Correção:** o fallback agora copia para um arquivo temporário no mesmo diretório, executa `fsync` dos dados e publica usando `renameat2(RENAME_NOREPLACE)`. A operação de renomeação é atômica e não substitui um destino existente. Se o sistema não oferecer esse primitivo, a função falha de forma fechada e remove o temporário, em vez de publicar conteúdo parcial. Quando possível, o diretório também é sincronizado.

**Testes adicionados:** cobertura de falha fechada quando o primitivo atômico não existe e de preservação de destino existente durante a renomeação. Os testes anteriores de fallback, origem ausente e falha de cópia continuam aplicáveis.

**Validação parcial:** CI `47645144894` executou a suíte Python com 2.179 testes e 33 subtests aprovados; `atomic_publish.py` ficou com 91% de cobertura de linhas. Isso valida os caminhos exercitados em Linux, não a disponibilidade de `renameat2` no Android/Termux. **Pendente:** teste no dispositivo/ambiente Android/Termux e cobertura dos ramos restantes.

## Auditoria do workflow Android — 2026-12-06

### AUD-NEW-01 — limpeza de APK sem isolamento por branch

**Classificação inicial:** defeito confirmado no workflow; correção aplicada.

**Evidência:** `.github/workflows/android-apk.yml` lista os artefatos do repositório e filtrava apenas pelo nome `NeuralLinkGame-debug-apk` e pelo ID diferente do artefato atual. Como a API lista artefatos de diferentes execuções e branches, um push na `main` podia excluir artefatos de PRs ou de outras branches com o mesmo nome.

**Correção:** a seleção agora exige também `artifact.workflow_run.head_branch === currentBranch`, em que `currentBranch` é derivada de `context.ref`. A limpeza permanece limitada a execuções push na `main`, conforme a condição externa existente.

**Validação parcial:** CI `47644806164` executou publicação e limpeza com sucesso no workflow corrigido; o log confirmou a remoção de um APK anterior e preservação do artefato atual. O filtro por `workflow_run.head_branch === currentBranch` está presente. **Pendente:** cenário com artefato homônimo de outra branch para comprovar empiricamente que ele é preservado.

### AUD-NEW-02 — estado JUnit/Kotlin descrito incorretamente

**Classificação:** divergência documental confirmada; correção documental aplicada.

O workflow atual contém `:app:testDebugUnitTest` com `continue-on-error: true` e publica o relatório quando disponível. Portanto, JUnit/Kotlin é executado de forma informativa e não bloqueante; não é correto dizer que o workflow não o executa. Isso também não equivale a validação obrigatória: falhas JUnit não reprovam o job.

# Audits

## Módulo: atualização do status canônico e operações — 2026-12-06

`docs/STATUS.md` e `docs/OPERATIONS.md` foram atualizados para apontar para o commit atual `8cd0273`, sem reclassificar como executada a evidência CI anterior do commit `ad11534`. Também foi corrigida a divergência de versão do Chaquopy: o catálogo atual usa `17.2.0`, não `17.0.0`. Resultados históricos permanecem identificados como históricos.

Validação realizada: conferência do commit, catálogo Gradle, `git diff --check` e revisão das linhas de estado; não houve execução de pytest/build neste módulo documental.

## Módulo: correção documental do planejamento contextual — 2026-12-06

Corrigida a afirmação de que `contextual_planning_enabled` inicia desativado no exemplo A→B. O `main` atual fixa essa configuração como ativa e o resumo registra o valor; o regime de penalidade `legacy` permanece uma dimensão independente. Módulo exclusivamente documental; `git diff --check` será a validação aplicável antes do commit.

## Módulo: reconciliação documental de opções CLI removidas — 2026-12-06

`docs/ENGINE.md` foi corrigido para não afirmar que `--individual-map-sensor` existe ou inicia desativado. O bloco correspondente em `docs/AUDITS.md` foi reclassificado como diagnóstico histórico, e a recomendação de remover `memory_architecture="legacy"` foi retirada porque a remoção já foi concluída. O histórico de decisões permanece preservado como rastreabilidade, com a decisão posterior acima definindo o estado vigente.

Validação realizada: busca de referências, `git diff --check` e compilação dos módulos Python relacionados no módulo anterior; este módulo é exclusivamente documental.

## Módulo: remoção dos ramos legacy inalcançáveis do CLI A→B — 2026-12-06

O `main` de `run_a_to_b_population.py` fixa a arquitetura 2+X e não oferece opção CLI para selecionar `legacy`. Foram removidos a tabela de IDs por arquitetura, a validação de cinco indivíduos, a criação alternativa de bancos legados, o fallback de resumo legacy e a compatibilidade direta de `_make_life(population_memory=None)`. Os testes comuns da fábrica foram migrados para `Env.plus_x`; foram removidos somente os testes que afirmavam explicitamente a ausência de recursos 2+X. O executor e sua fábrica agora têm um único contrato de memória: 2+X.

Validação realizada: `python3 -m compileall -q src/neural_link_game/examples/run_a_to_b_population.py` e `git diff --check`, ambos sem saída de erro. `pytest` não foi executado neste ambiente porque o módulo não está instalado.

## Fechamento da vistoria e validações — 2026-12-06

### `phase_payload`

`src/neural_link_game/persistence/phase_codec.py:30–37` define `phase_payload(content: str) -> dict[str, Any]`. A função valida o envelope `phase` com `decode_document` e retorna o payload bruto sem criar `PhaseDocument`; `decode_phase` (`:18–27`) segue o caminho tipado. A busca não encontrou consumidores em `src`, `tests`, `scripts`, exports, entry points, callbacks, registros, reflexão, serialização ou documentação pública. Os consumidores de `phase_codec` usam `encode_phase`/`decode_phase`. **Decisão:** manter intacta, como pendência de decisão arquitetural, não como defeito. Ela permanece fora da vistoria dos erros.

### Classificação dos erros

As correções dos itens de origem ausente/CLI, `CP-102`, `CP-103`, `CP-104`, `IMP-01`, `IMP-02`, herança sob demanda e consolidação incremental estão registradas como aplicadas. As funcionalidades de publicação coletiva e algumas otimizações permanecem em validação. As 16 falhas históricas dos workflows `#539`, `#560` e `#567` não foram reproduzidas no checkout atual e não podem ser tratadas como defeitos atuais sem reproduzir o commit/ambiente correspondente. Lacunas como `report_wrong_path` sem produtor e a cadeia empírica de influência cognitiva são questões arquiteturais/empíricas, não defeitos confirmados.

### Suíte Python real

Executado `PYTHONPATH=src python -m pytest -ra` com pytest real: **2062 passed, 0 failed**, código 0, em **65,63 s**. As correções documentadas passam pela suíte Python atual; isso não substitui integração Android, cobertura dinâmica ou build.

### Integração explícita

Executados `test_integration_consolidation.py`, `test_memory_sensor_integration.py`, `test_multi_generation_progression.py`, `test_cooperative_population_factory_interface.py`, `test_cooperative_population_runner.py` e `test_population_memory_2_plus_x.py`: **42 passed, 0 failed** em **5,12 s**.

### Cobertura dinâmica

Com `coverage.py 7.18.0`, `python -m coverage run --branch -m pytest -q` produziu **2062 testes e 33 subtests aprovados** em **168,47 s**, com **91% de linhas** em 32.639 statements e aproximadamente **81,84% de branches** em 6.778 branches. As menores coberturas de produção foram `curriculum/orchestrator.py` (62%), `curriculum/dataset.py` (63%), `evolution/topology.py` (63%), `persistence/atomic_publish.py` (68%), `domain/phase_validation.py` (70%), `persistence/json_document.py` (71%) e `cooperation/codec.py` (73%). São lacunas de exercício, não defeitos automáticos.

### Build Android

O Gradle 8.14.8 foi baixado e validado pelo SHA-256 do workflow. A primeira tentativa de `:app:assembleDebug` falhou porque o Java disponível não fornecia `JAVA_COMPILER`/`javac`. Após instalar `openjdk-17-jdk`, a segunda tentativa com `JAVA_HOME=/usr/lib/jvm/java-17-openjdk-arm64` falhou por `SDK location not found`: não havia `ANDROID_HOME` válido nem `android/local.properties` apontando para um SDK. **Nenhum APK foi gerado.** O build Android permanece não validado por limitação de infraestrutura, não por defeito de produção confirmado.

### Estado e sequência

Os resultados acima não autorizam declarar release nem concluir a auditoria final. O build deve ser repetido em ambiente com Android SDK configurado; depois registrar o resultado e somente então realizar a auditoria final. O módulo de remoção dos ramos legacy inalcançáveis do CLI foi aplicado após este registro e está documentado acima.

## Revisão da antiga varredura de funções não triviais — 2026-12-05

**Base:** `main`, commit `4805163` (`feat: update neural link checkpoint and CLI expected errors`). **Escopo:** funções e métodos Python em `src/`, comparados com referências em `src/`, `tests/` e `scripts/`, pontos de entrada declarados, decorators, protocolos especiais, hooks dinâmicos, registros e o histórico documental. Esta etapa foi somente investigativa: não alterou produção, não removeu símbolos, não criou testes artificiais e não executou o teste geral, build, benchmark ou auditoria final.

### Resultado executivo

| Medida | Quantidade | Interpretação |
|---|---:|---|
| Definições Python em `src/` | 1.249 | Inclui funções triviais, métodos gerados por `dataclass` e pontos de entrada. |
| Funções/métodos não triviais analisados | **1.222** | Corpo não reduzido a docstring, `pass` ou `...`; este é o denominador desta revisão. |
| Com referência estática nominal encontrada | 1.214 | Evidência de nome/atributo em `src`, `tests` ou `scripts`; não equivale sozinha a execução. |
| Sem referência AST nominal | 8 | Todos foram revisados individualmente abaixo. |
| Com uso por protocolo/hook identificado entre os 8 | 5 confirmados + 2 APIs públicas potenciais | `__getattr__`, operadores, `__len__` e `__iter__` não aparecem como chamada nominal. |
| Exercitadas em runtime nesta investigação | **não medido** | Por solicitação, não foram executados teste geral, perfil de cobertura ou cenários dinâmicos. |
| Sem consumidor interno identificado após revisão | **1** | `persistence/phase_codec.py:30 phase_payload`. |
| Função comprovadamente inalcançável | **0** | Ausência de referência não prova inalcançabilidade; nenhum corpo de função foi demonstrado impossível. |
| Código legado/potencialmente morto em nível de função | **1 candidato** | `phase_payload`; ainda pode ser API pública externa. |

O número “1.214 com referência” é uma medida de evidência estática, não uma declaração de cobertura de execução. Métodos com o mesmo nome em classes diferentes exigem resolução de tipos para provar o alvo exato; chamadas por `len`, operadores, iteração, importação lazy e reflexão não são reduzidas a uma chamada nominal. Portanto, a quantidade **exercitada em runtime não foi medida nesta etapa**. A conclusão operacional é: **1.222 analisadas; 1.221 com alguma evidência estática ou estrutural de uso; nenhuma comprovadamente inalcançável; 1 sem consumidor interno identificado**.

### Método e correção dos decorators

Foi usado um inventário AST independente, limitado ao código de produção Python em `src/`. A análise preservou a linha do `FunctionDef` e registrou separadamente `@property`, `@staticmethod`, `@classmethod`, setters e `@contextmanager`; não usou `co_firstlineno` como substituto cego da linha do `def`. Em `src/` há 214 funções decoradas: 101 propriedades, 71 estáticos, 26 de classe, 13 context managers e 3 setters. A contagem histórica que comparava `co_firstlineno` com a linha do `def` confundia a linha do decorator com a da função e inflava a lista.

Além da AST, foram consultados imports, `__all__`, `__getattr__`, `getattr`/`setattr`, callbacks, registros, operadores especiais, os entry points de `pyproject.toml`, testes que importam os símbolos, o ramo de memória `legacy` e o histórico Git. A busca não alcança consumidores fora deste repositório, plugins instalados, chamadas por strings construídas externamente ou execução real da suíte.

### Lista detalhada dos oito candidatos atuais

| Local | Classificação | Motivo e evidência |
|---|---|---|
| `src/neural_link_game/cooperation/__init__.py:25` — `__getattr__` | **Hook dinâmico usado** | É o hook PEP 562 que resolve nomes de `_EXPORTS` sob demanda por `import_module`, grava o resultado em `globals()` e produz `AttributeError` para nome desconhecido. Testes usam `from neural_link_game.cooperation import TeamCommunicationBus` e `SharedObjectiveBoard`; a ausência de chamada AST nominal é esperada. Manter. |
| `src/neural_link_game/core/coordinates.py:20` — `Vector2.__add__` | **Operador usado** | É acionado por `self.position + scaled` em `Transform2D.local_to_world` e por operações de física/cenário. O chamador usa `+`, não `Vector2.__add__`. Manter e medir por comportamento, não por busca nominal. |
| `src/neural_link_game/core/coordinates.py:23` — `Vector2.__sub__` | **Operador usado** | É acionado por `(point - self.position)` em `world_to_local` e por diferenças vetoriais no motor/física. O chamador usa `-`. Manter. |
| `src/neural_link_game/domain/components.py:59` — `ComponentHost.__contains__` | **Protocolo/API pública potencial** | Implementa `component_type in host`. Não foi encontrado consumidor interno inequívoco desse operador; a API principal usa `get`, `try_get` e `values`. Não é seguro remover: pode ser contrato público. Manter até decisão explícita de API; se desejado, criar depois um teste de contrato real, não artificial. |
| `src/neural_link_game/engine/individual_map.py:53` — `IndividualSpatialMap.__len__` | **Protocolo/API pública potencial** | Implementa `len(mapa)` corretamente. O episódio usa o mapa e calcula recursos internamente, mas não foi identificado uso interno inequívoco de `len(IndividualSpatialMap)`. É uma conveniência pública plausível, não prova de código morto. Manter até decisão de API. |
| `src/neural_link_game/evolution/behavior_archive.py:33` — `BehaviorArchive.__len__` | **Operador usado e exercitado** | `run_a_to_b_population.py:719` usa `len(behavior_archive) > 0`; as linhas 966 e 979 gravam `behavior_archive_entries: len(behavior_archive)` nos relatórios. O operador não aparece como chamada nominal. Manter. |
| `src/neural_link_game/memory/population_memory.py:74` — `LazyEvidence.__iter__` | **Iterador lazy usado e exercitado** | `PopulationMemoryManager` cria `LazyEvidence` na linha 896 e consumidores percorrem `for evidence_item in evidence`/`for item in evidence` nas linhas 939–1042. O teste `tests/test_population_memory.py` verifica o tipo e materializa as evidências. A iteração é deliberadamente tardia e paginada; não remover. |
| `src/neural_link_game/persistence/phase_codec.py:30` — `phase_payload` | **Sem consumidor interno identificado; API pública possível** | A função valida o envelope via `decode_document` e devolve o payload bruto, mas `src`, `tests` e `scripts` usam `encode_phase`/`decode_phase` e não `phase_payload`. O histórico Git mostra que foi introduzida como helper de codec, não que seja definitivamente morta. Não remover nesta auditoria: decidir entre documentá-la/testá-la como API pública ou deprecá-la/removê-la em mudança própria após verificar consumidores externos. |

### Legado e código potencialmente morto fora dos oito

Há uma distinção necessária entre arquitetura de memória e regime de penalidade. `penalty_regime="legacy"` continua sendo uma opção real e documentada; não é código morto. O antigo `memory_architecture="legacy"` foi removido do `main`, de `_make_life` e dos helpers/testes no módulo documentado acima. O executor A→B possui agora somente a arquitetura 2+X.

O módulo `src/neural_link_game/cli.py` é um alias curto que reexporta `main` e permite execução como módulo; não tem consumidor interno textual, mas pode ser uma interface externa de compatibilidade. Os entry points oficiais de `pyproject.toml` apontam para `neural_link_game.__main__:main`, portanto não deve ser contado como morto sem decisão de compatibilidade.

### Comparação com os números históricos

- **157:** primeira medição desta linha de investigação, baseada em perfil de chamadas e AST com classificação ainda incorreta; incluía funções não triviais e falsos positivos de decorators/protocolos, além de refletir um estado anterior do código.
- **104:** medição F25-G: 104 não triviais de 150 funções consideradas sem chamada durante 912 testes. Era cobertura dinâmica de uma execução específica, não inventário de todos os consumidores possíveis; podia chamar uma função por operador, hook ou caminho indireto sem atribuição correta ao método.
- **33:** F25-S corrigiu a associação da linha de funções decoradas e reduziu a lista. A lista já era mais limpa, mas ainda era “não chamada durante aquela suíte”, não prova de ausência de API pública, operador ou caminho CLI.
- **22/23:** F25-Z/F25-AA foram listas incrementais de itens restantes, não um novo perfil completo. A própria documentação reconheceu que a lista somava 23 itens enquanto o texto dizia 22; também contava `main` de exemplos de forma inconsistente (quatro versus cinco).
- **1 candidato atual:** a revisão atual não reproduz nenhuma dessas contagens porque usa outro denominador e outro contrato: inventaria todas as 1.222 funções não triviais de `src`, cruza referências estáticas e revisa manualmente protocolos/hooks. Sete dos oito “sem chamada nominal” têm uso ou justificativa estrutural; somente `phase_payload` não possui consumidor interno identificado.

### Limitações e recomendações

Esta revisão não afirma cobertura de execução. Para obter “exercitada” em sentido estrito, ainda será necessário executar uma coleta de cobertura/perfil em uma etapa autorizada, incluindo a suíte completa, entry points e cenários dinâmicos; isso está fora desta etapa. Mesmo então, cobertura zero continuará sendo um sinal para investigação, não prova de código morto.

Recomendações, sem ação automática: (1) decidir o contrato externo de `phase_payload`; (2) decidir se `ComponentHost.__contains__` e `IndividualSpatialMap.__len__` são APIs públicas desejadas; (3) manter métodos especiais e hooks fora de listas de “funções sem chamada nominal”; (4) na auditoria dinâmica futura, produzir simultaneamente relatório de linhas/ramos, pontos de entrada e chamada por protocolo, preservando a lista bruta para revisão humana.

**Conclusão:** a antiga lista de 22/23 não representa a situação atual. Não há base para remover funções agora, não há função comprovadamente inalcançável entre os candidatos e há um único símbolo (`phase_payload`) que merece decisão explícita por falta de consumidor interno identificado.

---

## Bug encontrado em auditoria — scanner de integridade vs. SQLite corrompido — 2026-12-05

**Origem:** F25-B (CHECKPOINT_030), ao escrever testes de `persistence/integrity.py`. **Registro separado dos testes adicionados.**

- **Defeito:** `JsonIntegrityScanner.scan` não capturava `sqlite3.Error`. Um `.db/.sqlite/.sqlite3` corrompido abortava toda a varredura com `sqlite3.DatabaseError`, em vez de ser reportado, e os arquivos seguintes não eram verificados. Contrariava o contrato "inspecionar sem descartar arquivos corrompidos".
- **Correção:** `except sqlite3.Error` por arquivo gera `IntegrityIssue(code="sqlite.error")`. Demais exceções inesperadas (ex.: `RuntimeError`) continuam propagando.
- **Evidência:** mutação removendo o `except` faz a suíte falhar; mutação que aborta a varredura após o primeiro SQLite corrompido só falha com `test_corrupt_sqlite_does_not_stop_files_checked_after_it`.
- **Segundo defeito (mesma auditoria, corrigido):** falhas lógicas de SQLite (`integrity_check` ≠ ok, violação de chave estrangeira, auditoria da memória coletiva) levantavam `ValueError` e saíam com o código `json.value`, indistinguível de erro em JSON. Agora usam `SqliteLogicError` e o código `sqlite.logic`; falhas de formato continuam `sqlite.error` e falhas semânticas de fase continuam `json.value`. Nenhum outro consumidor dos códigos foi encontrado em `src`, `tests`, `android` ou docs.
- **Terceiro defeito (corrigido):** `ChatMemory.clear_cycle` não validava `cycle_id`, ao contrário de `publish` e `read_cycle`; `-1`, `True` ou texto apenas devolviam 0 sem erro. Agora levanta `ValueError` (inteiro não negativo, sem bool). Não havia chamadores de `clear_cycle` em `src`.
- **Evidência:** cada correção desfeita por mutação faz ao menos um teste falhar (inclusive o ramo `integrity_check`, reproduzido com banco real cujo índice diverge da tabela).

---

## Auditoria de sincronização documental — 2026-12-05

**Base:** `main` / `ad11534`. **Escopo:** leitura estática da documentação, estrutura de pacotes, testes existentes, configuração Android e workflow CI. Nenhum código de produção foi modificado.

### Divergências corrigidas
- README e retomada apontavam para snapshots e branches de 2026-12-04 que já não representavam a `main`.
- Changelog tinha CP-119 e CI #591 como pendentes, sem distinguir histórico de estado atual.
- Documentação operacional dizia Chaquopy 17.0.0, enquanto `android/gradle/libs.versions.toml` fixa 17.2.0.
- Checklists misturavam implementação, testes escritos, testes executados, build APK e validação física.
- Faltava uma matriz transversal das fases e das respectivas evidências.

### Evidência usada
- [Commit ad11534](https://github.com/Kyra2214/NeuralLinkGame/commit/ad11534d883245fc02cfbc304526091faccbb3a3).
- [CI 47541420431](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47541420431), conclusão `success`.
- `.github/workflows/android-apk.yml`: pytest Python e `:app:assembleDebug`, com publicação do APK debug.
- `android/gradle/libs.versions.toml`: AGP 8.7.3, Kotlin 2.0.21 e Chaquopy 17.2.0.
- Código e testes em `src/`, `android/` e `tests/`.

### Limites
Esta auditoria não executou novamente testes, build, JUnit, instrumentação, aparelho físico ou experimentos comportamentais. A matriz [STATUS.md](STATUS.md) registra implementação e evidências sem inferir aprendizagem ou validação física. Infraestrutura experimental sem resultados permanece parcial.

---

# Audits

> Documento consolidado. As seções abaixo preservam os documentos que formavam este grupo.


---

## Fonte consolidada: `AUDIT_CI_REPAIR_2026-12-04.md`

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

---

## Fonte consolidada: `AUDIT_CI_REPAIR_202_203_2026-12-02.md`

# Auditoria de reparo das falhas do CI #202 e #203

**Projeto:** NeuralLinkGame
**Data:** 2026-12-02
**Branch:** `main`
**Estado:** correções publicadas; validação pós-correção pendente.

## 1. Evidência inicial

| Execução | Commit testado | Resultado |
|---|---|---|
| CI #202 | `492d929ce688d82b4d7d2e4e01ea8bde33fabcd3` | 38 falhas, 449 aprovados, 2 ignorados |
| CI #203 | `7befc44e56d72a29689a3553366a3b0c1abcb0f3` | 39 falhas, 451 aprovados, 2 ignorados |

A suíte Python falhou antes das etapas Java/Android. Portanto, o CI #203 não produziu APK nem comprovou build Android. A falha adicional no #203 foi `test_grid_editor_source_draft_is_persisted_for_lossless_reopening`, causada pela inclusão de `properties: {}` em blocos sem propriedades. A serialização foi corrigida em `4b7485f8076a30fab6a201dae320f7419fcab771`, omitindo o campo quando vazio. Essa correção ainda não foi reexecutada.

## 2. Agrupamento das falhas e correções

### 2.1 Sanitização e ciclo de vida do chat

**Sintoma:** testes de cache, fila, TTL e destinatário falhavam porque os fixtures usavam chaves como `x`, `cell` ou `area`, removidas pelo sanitizador de mensagens coletivas.

**Correção:** fixtures agora usam conteúdo semântico permitido (`summary`, `notice_id` e notas de experiência). Os testes continuam cobrindo cache, fila, TTL, leitura por destinatário e expiração. A sanitização de coordenadas, vetores de ação e comandos permanece intacta.

### 2.2 Mensagens de descoberta espacial

**Sintoma:** testes ainda esperavam a publicação de `area-discovery` com coordenadas, embora esse tipo tenha sido descontinuado.

**Correção:** testes agora verificam que descobertas espaciais não são distribuídas como coordenadas e que a mensagem de experiência compartilhada contém apenas classificação/evidência sem localização. O teste de integração também confirma que a oferta espacial não entra no depósito nem no mapa individual de um recém-nascido.

### 2.3 Privacidade da memória episódica

**Sintoma:** um teste esperava que `shared_episodic_memory=True` permitisse consultar episódios de outra vida.

**Correção:** expectativa alinhada à regra atual: episódios são consultados somente pelo próprio `individual_id`. A flag antiga é tratada apenas para compatibilidade com checkpoints, não como autorização para cruzar vidas.

### 2.4 Movimento mini-grid e falhas derivadas

**Sintoma:** o código multiplicava um fator `max_speed=60` da fase A-B por uma segunda escala, resultando em velocidade 360. Isso quebrava a expectativa de uma mini-célula por tick, fazia o indivíduo saltar células intermediárias e afetava testes de mapa individual, repetição e piso de pontuação.

**Correção:** o experimento A-B agora declara `max_speed=1.0` como fator relativo. `EpisodeRunner` converte esse fator em velocidade física com `1 / (MINI_GRID_SUBDIVISIONS * fixed_delta_seconds)`. Para 10 subdivisões, o deslocamento esperado é 0,1 unidade por tick em 1/30, 1/60 e 1/120 s. A regra de pontuação e o tamanho da mini-grade não foram alterados.

### 2.5 Alerta coletivo de repetição sem coordenadas

**Sintoma:** o payload de `repeated-cell-warning` continha `cell: {x, y}`, que o sanitizador remove corretamente. O receptor deixava de registrar o alerta.

**Correção:** o emissor calcula `cell_ref` como SHA-256 de mapa/revisão e coordenadas; o chat transporta apenas esse identificador opaco e os dados do alerta. O receptor indexa o aviso por `cell_ref`. A memória privada local continua registrando apenas a referência, sem reintroduzir coordenadas no chat. O cálculo de penalidade de -30 não foi alterado.

### 2.6 Editor Android e fases

- Regex de contrato Kotlin ampliada para reconhecer o parâmetro booleano adicional dos tipos circulares da paleta.
- Fixture de reabertura de fase atualizada de `hazard` para o tipo vigente `damage_zone`; o tipo obsoleto não foi reintroduzido.
- O teste de round-trip da CP-072 mantém a correção de omitir propriedades vazias em `4b7485f`.

### 2.7 Observatório espacial

**Sintoma:** a página HTML possuía filtros e renderizador de histórico, mas `DATA.lives` não era incluído no JSON embutido; eventos como `door.opened` não chegavam ao cliente.

**Correção:** o payload JSON agora inclui a lista `lives`, permitindo alimentar filtros, eventos, observações, ações e traces neurais sem alterar o mapa.

## 3. Commits de reparo

- `e93d07477fa032c98bf186a4cff0b3c20f15fc88`: contratos/fixtures coletivos, alerta por referência opaca, payload do Observatório e ajustes de testes.
- `2a38b0b8316708bca2ae3c1046c2c60a28b40eaa`: correção da escala mini-grid e do fator de velocidade do experimento A-B.
- `4b7485f8076a30fab6a201dae320f7419fcab771`: correção anterior do round-trip de propriedades vazias da CP-072.


## 5. Execuções de validação após as correções

| CI | Commit | Suíte Python | Android |
|---|---|---|---|
| #204 | `4d4840a` | 488 aprovados, 2 ignorados, 2 falhas | Ignorado |
| #205 | `6bdf35a` | 489 aprovados, 2 ignorados, 1 falha | Ignorado |
| #206 | `cfc1595` | 489 aprovados, 2 ignorados, 1 falha | Ignorado |
| #207 | `41ed5f0` | 490 aprovados, 2 ignorados | Falha de compilação Kotlin |
| **#208** | **`f263eee`** | **490 aprovados, 2 ignorados, 1 aviso, 9 subtestes** | **APK debug compilado e artefato publicado** |

### Falhas intermediárias eliminadas

- #204: o serviço adiciona `layer_id="default"` ao normalizar o bloco; a expectativa do teste passou a comparar o rascunho com a forma canônica persistida.
- #204 a #206: o teste do piso de pontuação dependia de ordem de inicialização e de exploração aleatória. Foi tornado determinístico: primeiro inicia a LiveRun, depois prepara a pontuação; considera a recompensa legítima de +2 pela primeira célula descoberta e verifica o encerramento no piso.
- #207: compilação Kotlin encontrou uma leitura insegura de `SelectedPoint?` e dois argumentos `Float` enviados a parâmetros `Double` em `PhaseEditorScreen.kt`. O commit `f263eee41502273644445216ab840c4937bae739` captura a seleção em variável local não anulável e converte explicitamente os deslocamentos para `Double`.

### Resultado final do CI #208

- Execução: [GitHub Actions #208](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/46986553146).
- Suíte Python: **490 passed, 2 skipped, 1 warning, 9 subtests passed**.
- Android: Java 17, SDK Android 35 e Gradle 8.9 configurados; `BUILD SUCCESSFUL` na tarefa `:app:assembleDebug`.
- Artefato publicado: `NeuralLinkGame-debug-apk`, tamanho de 26.915.640 bytes.
- O workflow não executa testes JUnit nem instalação/teste manual em dispositivo. A validação aprovada cobre a suíte Python e a compilação do APK debug; não equivale a uma simulação interativa das gerações no aparelho.

## 6. Estado final

As falhas que impediam a suíte Python e a compilação principal Android foram corrigidas. O CI #208 está verde. A implementação pode retomar o roadmap, mantendo a investigação empírica do comportamento das gerações como tarefa separada e sem afirmar que a simulação em dispositivo foi validada.

## 7. Validação e próximos passos

- Nenhum teste local foi executado; a validação ocorreu no GitHub Actions.
- O CI #208 validou a suíte Python e compilou/publicou o APK debug com sucesso.
- Não foram executados testes JUnit, instalação em dispositivo, simulação manual, benchmark ou verificação visual do APK.
- A estabilidade de CI está concluída; a investigação empírica das gerações 1→3 permanece separada e deve ser retomada sem confundir CI verde com validação em dispositivo.

**Conclusão:** foram corrigidos defeitos concretos e alinhadas expectativas de testes com regras de privacidade já vigentes. O resultado ainda é implementação não validada. A confirmação depende do CI executado sobre o novo HEAD.

---

## Fonte consolidada: `AUDIT_CP060_CP071_2026-12-02.md`

# Auditoria técnica consolidada: CP-060 a CP-071

**Projeto:** NeuralLinkGame
**Data de consolidação:** 2026-12-02
**Branch de trabalho:** `main`
**Escopo:** edição de fases Android e investigação do comportamento imóvel de indivíduos descendentes nas gerações posteriores à geração 0.

> **Estado de validação:** este documento registra inspeção estática, implementação e regressões escritas. Nenhum teste, build Android, benchmark ou simulação foi executado durante esta etapa. Não tratar as hipóteses como confirmação empírica.

## 1. Resumo executivo

Duas frentes foram trabalhadas em paralelo:

1. **Editor Android:** evolução do posicionamento livre/subcelular e ampliação dos elementos de fase disponíveis no catálogo.
2. **Evolução neural:** investigação do relato de que indivíduos das gerações posteriores à 0 nascem, permanecem parados e morrem.

Na frente neural, foi encontrado um defeito concreto de conversão de velocidade para a grade subdividida: a velocidade era reduzida por um fator 10 adicional, produzindo apenas cerca de 0,001667 unidade por tick quando a mini-célula mede 0,1 e o passo temporal é 1/60 s. A correção ajusta a conversão para uma mini-célula por tick na configuração padrão. Isso é uma causa plausível para aparência de imobilidade, mas **não está confirmado como causa única do sintoma geracional**.

A trilha de reprodução e execução foi inspecionada: a reprodução clona cérebros de elites e muta cópias, conecta os cérebros aos novos runners e a população executa observação, decisão e passo físico para cada membro ativo. O corpo circular normaliza qualquer vetor de ação com magnitude acima de 1e-12, portanto uma saída pequena não significa movimento lento. A trilha também confirma que o serviço do aplicativo desliga o replay episódico de ações. Não foi encontrado nessa trilha um defeito evidente de conexão neural ou um fluxo de execução diferente para descendentes. Isso não demonstra que as saídas neurais sejam úteis nem substitui a validação.

Foram adicionadas telemetrias para separar ação nula, ação sem deslocamento, contato físico, velocidade e penalidade de inatividade. A investigação da regra de vida mostrou que o gatilho legado de penalidade por inatividade não explica, sozinho, o encerramento das vidas: exige ação praticamente nula e dez passos sem deslocamento; além disso, a política explícita de piso/limite de vida é opcional no coordenador.

## 2. Regras de trabalho e limites preservados

- Implementação diretamente na branch `main`, sem depender de ZIP.
- Não executar testes, builds, benchmarks ou simulações antes de completar 100% da implementação prevista no roadmap.
- Manter regressões escritas e documentadas, mas marcadas como **não executadas**.
- Não declarar correção validada sem evidência de execução.
- Não forçar movimento, direção ou exploração para mascarar uma falha do cérebro ou da física.
- Não alterar pontuação, sobrevivência ou regras de aprendizado sem causa demonstrada e decisão explícita.
- Preservar dados de usuário, experimentos, snapshots, descobertas e histórico.
- Manter experimentos e documentação separados do código executável, conforme a regra registrada em `RESUME_SESSION.md`.
- Atualizar roadmap, changelog e checkpoint de retomada quando houver avanço relevante.

## 3. Histórico técnico por checkpoint

### CP-060: posicionamento subcelular e edição de fase

**Objetivo:** permitir posicionamento livre dentro de uma célula sem criar um recurso apenas visual ou quebrar a geometria do mundo.

Implementações registradas:
- `GridBlock` recebeu `offsetX`/`offsetY`, normalizados no intervalo canônico `[-0.5, 0.5)`; dados antigos sem offset continuam equivalentes a zero.
- Propriedades numéricas permitem editar os offsets; a serialização JSON transmite `offset_x`/`offset_y`.
- O núcleo Python valida offsets finitos e dentro do intervalo e considera o centro deslocado na entidade física.
- A geometria considera os limites reais, footprint e células vizinhas alcançadas pelos offsets.
- O pathfinding foi ampliado para considerar células vizinhas pertinentes ao posicionamento deslocado.
- A validação de colisão geométrica foi compartilhada por operações como criação, movimento individual/em grupo, duplicação, rotação, atualização de propriedades e clipboard.
- O canvas Android converte arraste em deslocamento fracionário de célula, normalizando parte inteira em `col`/`row` e fração em `offset_x`/`offset_y`, sem encaixe forçado.
- Regressões Kotlin/JUnit e Python foram adicionadas para colisão subcelular, limites, deslocamento fracionário, normalização e grupos.

**Estado:** implementação escrita e integrada conforme o checkpoint de retomada. Regressões NÃO executadas; build Android NÃO executado. A validação final de edição de fases existentes e de todos os fluxos combinados permanece pendente.

### CP-061: auditoria de movimento e comportamento dos descendentes

**Sintoma relatado:** indivíduos das gerações posteriores à geração 0 nascem, ficam parados e morrem.

**Trilha inspecionada:**
- `PopulationBreeder.breed()` gera a população seguinte, clona cérebros de elites e muta os demais.
- Os cérebros são conectados aos novos `EpisodeRunner` por `attach_brain(...)`.
- `EpisodeRunner.attach_brain()` valida o contrato de entradas/saídas antes da conexão.
- `PopulationRunner._step_member()` executa `observe()` → `decide()` → `step()` para cada indivíduo ativo.
- A execução das gerações seguintes utiliza o mesmo caminho de população, sem um caminho especial que simplesmente deixe os descendentes sem atualização.
- A inspeção de `NeuralNetwork.clone()`/mutação não revelou, nessa trilha, mudança evidente de dimensão ou desconexão dos cérebros.

**Defeito concreto de escala encontrado:**
- A configuração de movimento mini-grid dividia a velocidade máxima por 10.
- Com subdivisão padrão em 10 partes, mini-célula de 0,1 unidade e `fixed_delta_seconds = 1/60`, a velocidade antiga gerava aproximadamente 0,001667 unidade por tick.
- Isso é 60 vezes menor que a distância de 0,1 unidade esperada por tick, podendo parecer que o indivíduo não sai do lugar.
- A conversão foi corrigida para usar `1 / (MINI_GRID_SUBDIVISIONS * fixed_delta_seconds)`, multiplicada pelo fator configurado, para movimento direcional e diferencial.

**Instrumentação/regressões:**
- `EpisodeRunner` mantém a última ação física e o último deslocamento.
- O quadro ao vivo apresenta modo/velocidade efetiva, norma da observação, saída neural bruta, origem/registro de eventual ação de memória, ação selecionada, magnitude, deslocamento e contador de imobilidade.
- Foi adicionada regressão para concluir geração 0 e acompanhar gerações 1, 2 e 3, verificando observações, saídas finitas e deslocamento.
- Teste de uma mini-célula por tick e regressões para intervalos temporais 1/30, 1/60 e 1/120 foram escritos.

**Conclusão parcial:** a escala incorreta era um defeito real e foi corrigida no código, mas não há evidência executada de que a correção resolva o sintoma específico das gerações posteriores. A conexão neural e o ciclo de atualização parecem coerentes na inspeção estática, mas ainda não estão empiricamente validados.

### CP-065: elementos circulares no editor

O editor recebeu suporte a:
- `trap` e `safe_zone` como elementos circulares;
- raio padrão conforme o catálogo (trap 0,5; safe zone 0,75);
- validação dos limites geométricos;
- renderização e hit-test circulares;
- persistência no payload e reconhecimento pelo `PhaseLoader`;
- zonas circulares sem rotação semântica e sem bloqueio indevido do pathfinding;
- `damage_zone` também utiliza hit-test circular.

Testes Python/JUnit foram escritos, mas NÃO executados.

### CP-066: telemetria de velocidade e colisões

No quadro ao vivo, cada indivíduo passou a expor:
- velocidade física atual;
- contatos de colisão filtrados para o corpo do indivíduo;
- entidade envolvida, causa e penetração de cada contato;
- indicador `movement_blocked_by_contact`, derivado de ação não nula, deslocamento praticamente nulo e existência de contato.

**Intenção:** distinguir saída de ação, movimento físico e bloqueio por colisão. A alteração é diagnóstica: não injeta movimento e não altera decisão neural, pontuação ou sobrevivência.

### CP-067: causa observável da imobilidade e penalidade

O quadro ao vivo passou a classificar o último passo com:
- `moving`: deslocamento acima do limiar;
- `zero_action`: sem deslocamento e magnitude da ação praticamente nula;
- `collision_blocked`: sem deslocamento, ação não nula e contato associado;
- `no_displacement`: sem deslocamento e sem contato identificado;
- `not_observed`: não há deslocamento disponível para classificar.

Também expõe `inactivity_penalty_applied`, indicando se a penalidade de inatividade foi aplicada naquela vida.

**Achado estático sobre a penalidade:**
- No regime `legacy`, a penalidade de -50 depende de dez passos consecutivos sem deslocamento e ação praticamente nula.
- Uma ação não nula bloqueada por contato não satisfaz essa condição.
- `EpisodeRunner` inicia com regime `legacy`.
- `EvolutionCoordinator` recebe `life_policy=None` por padrão; o piso de pontuação/limite de passos por vida só é aplicado quando uma política é fornecida.
- Portanto, a penalidade de inatividade, isoladamente, não prova que a vida será encerrada. É necessário seguir a configuração real usada pelo experimento e o restante das condições de término.

**Nota de interpretação:** a classificação é telemetria baseada nos dados do último passo, não uma prova causal perfeita. Um contato pode coexistir com outras causas de ausência de deslocamento; a confirmação depende da execução controlada posterior.

### CP-068: diagnóstico da política de vida e motivo de término

O quadro ao vivo também expõe:
- `penalty_regime`: regime de penalidade ativo no episódio;
- `life_policy`: `max_steps` e `minimum_score` efetivamente conectados ao episódio, ou `null` quando não há política;
- `episode_reason`: motivo registrado para o estado terminal, quando já encerrado.

**Descoberta decisiva na trilha do serviço:**
- O padrão isolado de `EvolutionCoordinator` é `life_policy=None`, mas esse NÃO é o caminho padrão do aplicativo.
- `CoreService._experiments_create()` chama `_life_policy_from_dict()`; quando o parâmetro não é informado, essa função retorna `IndividualLifePolicy()`.
- `CoreService._build_coordinator()` também aplica `IndividualLifePolicy()` quando recebe `None`.
- `IndividualLifePolicy()` tem padrões `max_steps=1000` e `minimum_score=-30`; `begin_generation()` conecta a política a todos os indivíduos e grava os valores nos metadados do episódio.
- O caminho de retomada lê `metadata.life_policy` do manifesto e também usa os padrões do núcleo se o campo estiver ausente.
- `CoreService` não define nem recebe `penalty_regime`; por isso o serviço mantém o padrão `legacy` inicializado por `EpisodeRunner` também nas execuções do aplicativo.
- No regime `legacy`, após dez passos consecutivos sem deslocamento e ação praticamente nula, o episódio aplica -50. Em seguida, na mesma execução do tick, a política verifica a pontuação e encerra a vida com `score_floor` quando a pontuação fica em -30 ou menos.
- Portanto, **se o indivíduo estiver realmente emitindo ação praticamente nula e permanecer imóvel por dez ticks**, o fluxo padrão do serviço pode explicar diretamente o encerramento da vida. Ainda falta confirmar por telemetria se os descendentes do relato entram nessa condição.
- Ação não nula bloqueada por colisão zera o contador de inatividade; nesse caso, o gatilho específico de -50 não ocorre. Outros mecanismos, como pressão exploratória e pontuação por eventos, continuam sendo investigados.

**Status:** telemetria CP-068 implementada; conclusão causal do sintoma ainda depende da observação de uma execução controlada, reservada para a validação final.


### CP-069: auditoria estática da saída neural até a ação física

A inspeção seguiu `EpisodeRunner.decide()`, `NeuralNetwork.forward_with_trace()`, `PopulationBreeder.breed()`, `ParameterMutation`, `PopulationRunner._step_member()` e `ModularIndividual.act()`.

**Constatações:**
- `NeuralNetwork.forward_with_trace()` valida a dimensão e a finitude da observação, calcula cada camada usando os pesos/biases da rede e aplica a ativação de saída configurada (padrão `tanh`). Não há ramo especial por geração na propagação.
- `NeuralNetwork.clone()` copia arquitetura, pesos e biases. A mutação cria cópia independente e altera parâmetros selecionados; padrão `parameter_probability=0.05`, `gaussian_sigma=0.1` e `ensure_at_least_one=True`. Se a seleção aleatória não alterar nenhum parâmetro, a política padrão força ao menos uma mutação. Elites só são clonadas sem mutação quando `elite_count` permite; padrão zero.
- `PopulationBreeder` cria os episódios da geração seguinte, substitui o cérebro recém-criado pelo clone/mutação do progenitor e chama `attach_brain()`. O contrato de dimensões é validado antes da execução.
- `PopulationRunner` chama `observe()` → `decide()` → `step()` para cada membro ativo. Não foi encontrado um desvio de fluxo para geração 1+.
- O movimento circular (`DirectionalMovement.apply_action()`) normaliza a direção: qualquer magnitude acima de `1e-12` resulta em vetor unitário; abaixo disso vira vetor zero. Assim, saída neural pequena não reduz a velocidade nesse corpo. O corpo diferencial, por outro lado, usa as duas saídas como comandos proporcionais das rodas, limitados a [-1, 1].
- O contador de inatividade usa a ação física selecionada: só avança quando deslocamento ≤ `1e-6` e norma da ação ≤ `1e-4` por dez passos. No corpo circular, uma ação entre esses limiares ainda pode ser normalizada para movimento se não houver bloqueio físico; portanto, a regra não classifica simplesmente toda saída neural pequena como inatividade.
- Os sensores padrão incluem `SelfStateSensor`, oito raios, contato, vetor do objetivo e proximidade. `SelfStateSensor` fornece velocidade e seno/cosseno da orientação; com orientação zero, o cosseno é 1. Isso significa que a observação inicial padrão não é um vetor totalmente nulo, embora ainda seja possível a rede produzir uma saída nula por seus parâmetros.
- O `CoreService._build_coordinator()` configura `memory_replay_enabled=False`. Portanto, o replay episódico não substitui as ações neurais no fluxo padrão do aplicativo. A memória coletiva também não injeta ações: `memory_decision_policy` permanece `None` no coordenador do serviço. O campo de origem de replay continua útil para execuções construídas diretamente com outras configurações, mas não é o suspeito principal no aplicativo.
- `PhysicsSystem.update()` integra `velocity * delta_seconds` em subpassos de no máximo 0,2 unidade e acumula os contatos resolvidos. Contatos com limites e obstáculos corrigem posição e removem a componente da velocidade que entra na superfície; na rodada seguinte, `DirectionalMovement` volta a fornecer a velocidade a partir da nova ação neural. Não foi encontrado um bloqueio permanente independente da ação, embora uma direção escolhida contra uma parede possa continuar sendo bloqueada tick após tick.
- `EpisodeRunner.reset()` constrói um episódio novo, preserva e reconecta o mesmo cérebro, geração, política de vida, regime de penalidade e integrações de memória; o novo `PhysicsBody` e o componente de movimento começam com velocidade/direção/comandos zerados. Não foi encontrado vazamento de velocidade ou estado de movimento da vida anterior.
- A telemetria CP-061/067/068 já disponibiliza observação (norma), saída neural, origem de replay, ação física aplicada, magnitude, deslocamento, contador de imobilidade, contatos, velocidade, política de vida e motivo de término. Não foi necessária nova alteração executável para esta constatação estática.

**Conclusão limitada:** a auditoria estática não encontrou erro óbvio de clonagem, mutação, conexão ou execução da rede nas gerações posteriores. Também descartou duas explicações simplistas: ação neural de pequena magnitude não implica baixa velocidade no corpo circular, e replay de memória não está habilitado no serviço Android. A causa ainda depende de observar os valores reais por tick e de verificar o deslocamento físico nas gerações 1→3. Nenhuma regra foi alterada.

**Regressão reforçada (escrita, NÃO executada):** `tests/test_live_run.py::test_descendants_receive_neural_actions_and_move_after_generation_zero` agora exige deslocamento de **cada indivíduo** nas gerações 1, 2 e 3, e confirma que o serviço padrão não aplicou ação de replay de memória. A versão anterior exigia apenas que pelo menos um membro se deslocasse, o que era insuficiente para o sintoma relatado.

**Status:** auditoria documental concluída nesta etapa; nenhuma execução, teste, build ou simulação realizada.


### CP-070: auditoria de outras causas de morte e piso de pontuação

A inspeção de `ScoreTracker`, `EpisodeRunner.step()`, `ScenarioSystem` e `ExplorationPressureTracker` identificou caminhos independentes da inatividade:

- **Repetição de célula:** no regime `legacy`, a terceira entrada do mesmo indivíduo na mesma célula aplica -30. Com a política padrão de piso -30, uma vida que ainda esteja com score 0 ou negativo pode alcançar o piso no mesmo tick. Se houver pontos positivos acumulados, o efeito depende do saldo atual.
- **Pressão de exploração:** sem descoberta própria, a janela inicial é de 100 passos e a primeira cobrança ocorre no passo 150; depois, o intervalo padrão é 50 passos, com -10 por limiar. Uma descoberta própria reinicia o contador. Essas cobranças podem somar-se a outras perdas e atingir o piso -30.
- **Caminho errado:** o `ScorePolicy` padrão aplica -1 por evento `path.wrong`. Isoladamente não encerra uma vida, mas contribui para o saldo que é comparado ao piso.
- **Morte física por armadilha:** `ScenarioSystem` aplica dano à saúde (padrão do corpo: 3 pontos) quando uma armadilha de contato/proximidade/temporizada dispara. Ao zerar a saúde, emite `entity.died`; a transição de cenário marca o indivíduo como derrotado e o episódio termina como `objective_or_agent_failure`.
- **Teletransportador perigoso:** um `TeleporterLink` de destino marcado `dangerous` emite `entity.died` diretamente após o teletransporte.
- **Falha do objetivo:** `EpisodeRunner.step()` prioriza vitória, depois falha do sistema de objetivos/agente, depois piso de pontuação e limite de passos. Logo, `episode_reason` distingue `objectives_completed`, `objective_or_agent_failure`, `score_floor` e `step_limit`.
- **Penalidade por morte:** o `ScoreTracker` também registra -1 no evento de morte, mas a causa terminal física é a transição de cenário/objetivo, não esse -1 isoladamente.

**Implicação para o sintoma relatado:** a penalidade de inatividade -50 é apenas uma das rotas possíveis para `score_floor`. Repetição -30 e pressão -10 também podem contribuir para o piso; armadilhas, teletransportadores perigosos e falha de objetivo podem encerrar uma vida sem passar pelo piso. Na execução final, a causa deve ser classificada pelo `episode_reason` e pelos eventos do episódio, não inferida apenas da pontuação final.

**Status:** inspeção estática/documental; nenhuma regra foi alterada e nenhuma execução foi realizada.

### CP-071: integração dos elementos interativos no editor por grade

O editor Android agora oferece key, door, teleporter e crate como ferramentas reais da paleta, além dos tipos anteriores.

- O rascunho Android persiste propriedades específicas sem descartar os formatos antigos: key_id, is_open, dangerous, cooldown_steps, auto_pickup e maximum_impulse.
- A interface permite editar o identificador da chave, alternar porta aberta/fechada, configurar perigo/recarga do teletransportador e coleta automática/impulso máximo da caixa.
- O serviço de grade valida tipos e propriedades, converte chave em coletável, porta em barreira com estado, caixa em corpo empurrável/carregável e teletransportadores em pares recíprocos. Um número ímpar de teletransportadores é rejeitado; a ligação é feita pela ordem de criação dos pares.
- O caminho de navegação considera porta e caixa como bloqueadores; chave e teletransportador são circulares e não bloqueiam passagem. Os raios de chave/teletransportador seguem o catálogo (0,2/0,4). O editor também permite posicionar A/B sobre elementos não bloqueantes, mantendo a regra geométrica coerente com o serviço.
- O PhaseLoader já possuía componentes de runtime para esses quatro tipos; o incremento conecta o editor por grade ao contrato existente, sem reimplementar suas regras de runtime.
- Regressões Python cobrem referências de chave/porta, pares e destino de teletransporte, propriedades da caixa, rejeição de propriedades inválidas e geometria circular. Regressões Android cobrem round-trip de propriedades e conversão de tipo para chave. Todas escritas, NÃO executadas.
- Limitações: teletransportadores são emparelhados sequencialmente (primeiro com segundo, terceiro com quarto etc.); ainda não há escolha visual de par por ID. A interface de propriedades avançadas para armadilha/zona de dano e a edição de outras entidades do catálogo permanecem pendentes.
- Status: implementação escrita no núcleo e Android; integração e validação final pendentes. NÃO executados testes, build, benchmark ou simulação.

## 4. Hipóteses e estado das evidências

| Questão | Evidência disponível | Estado |
|---|---|---|
| Cérebros dos descendentes deixam de ser conectados? | Reprodução chama conexão do cérebro no novo runner; contrato é validado estaticamente. | Não observado na trilha inspecionada; falta execução. |
| Descendentes usam ciclo diferente? | PopulationRunner executa observação, decisão e passo para membros ativos. | Não observado na trilha inspecionada. |
| Velocidade mini-grid era insuficiente? | Conversão antiga produzia ~0,001667 unidade/tick em vez de 0,1. | Defeito concreto corrigido; impacto no sintoma geracional ainda não validado. |
| Colisão pode bloquear o deslocamento? | Física registra contatos; CP-066 expõe contatos e velocidade. | Instrumentado; falta observar uma execução. |
| Cérebro emite ação nula? | CP-061/067/068 expõem saída neural, ação selecionada, norma da observação e deslocamento. | Falta observar uma execução. |
| Mutação/clonagem corrompe os cérebros descendentes? | Clone copia arquitetura/pesos; mutação altera parâmetros em cópia; contrato é validado na conexão. | Nenhum defeito estático encontrado; falta execução. |
| Saída neural pequena causa movimento lento? | Corpo circular normaliza vetores acima de 1e-12; corpo diferencial limita comandos das rodas. | Não para o corpo circular; magnitude pequena não equivale a baixa velocidade. |
| Replay de memória substitui ação no app? | CoreService cria coordenador com `memory_replay_enabled=False`; política coletiva de ação não é ligada. | Não no caminho padrão do aplicativo. |
| Penalidade -50 encerra automaticamente a vida? | Gatilho exige dez passos sem deslocamento e ação praticamente nula; política de vida é opcional. | Não é causa suficiente demonstrada; falta rastrear a configuração concreta do run. |
| Política de vida/fim de episódio está configurada como esperado? | Coordenador aceita política opcional; configuração ativa ainda precisa ser rastreada ponta a ponta. | Pendente. |

## 5. Próximas etapas da auditoria neural

1. A configuração efetiva do `EvolutionCoordinator`, `life_policy` e `penalty_regime` já foi rastreada até `CoreService` (CP-068).
2. As condições de encerramento, ordem da penalidade de inatividade e piso de pontuação foram inspecionadas (CP-068).
3. A clonagem/mutação, conexão do cérebro, propagação neural, sensores padrão, normalização da ação e chamada do movimento foram inspecionadas estaticamente (CP-069). A inspeção de reset/estado físico e resolução de colisões também foi concluída estaticamente; falta a confirmação empírica.
4. A configuração do serviço confirma replay episódico desligado e ausência de replay de ação coletiva no app (CP-069).
5. Falta observar os valores reais por tick nas gerações 1→3 e confirmar a relação entre saída neural, ação aplicada, deslocamento, contatos, pontuação e motivo de término.
6. Depois de completar a implementação total do roadmap, executar as regressões existentes e uma simulação controlada entre gerações 0→3. Registrar configuração, seed, ações, deslocamentos, contatos, pontuação e motivo de término.
7. Só então concluir a causa raiz e decidir se é necessária uma correção adicional.

## 6. Próximas etapas do editor

- Concluir propriedades avançadas de `trap` e `damage_zone` (raio, dano, gatilho, alcance e temporização) e edição abrangente de fases existentes.
- Preservar round-trip de fases antigas, clipboard, undo/redo, camadas, offsets, geometria, colisões e pathfinding.
- Preservar round-trip de fases antigas, clipboard, undo/redo, camadas, offsets, geometria, colisões e pathfinding.
- Manter testes escritos e não executados até o marco final combinado.

## 7. Estado de validação e critérios para fechar a auditoria

**Não executado nesta etapa:**
- suíte de testes Python;
- testes JUnit/Kotlin;
- build Android;
- benchmarks;
- simulações de população ou evolução.

**Critérios para encerrar CP-061:**
- regressão de movimento por mini-célula passa nos intervalos temporais suportados;
- indivíduos das gerações 1, 2 e 3 recebem observações válidas, emitem ações finitas e produzem deslocamento quando a ação e o cenário permitem;
- telemetria identifica corretamente ação nula, bloqueio por contato e ausência de deslocamento;
- motivo de encerramento de cada vida é coerente com a política configurada;
- uma simulação controlada não reproduz o comportamento de descendentes imóveis sem explicação;
- evidências e configuração da execução são anexadas ao relatório.

**Critérios para encerrar CP-060/CP-065 e a frente do editor:**
- testes Kotlin/Python e build Android passam;
- criação, arraste, edição, duplicação, rotação, clipboard, undo/redo, camadas e salvamento/reabertura mantêm geometria e propriedades;
- elementos circulares e os próximos elementos do catálogo carregam corretamente no motor;
- fases antigas permanecem compatíveis.

## 8. Referências de código e documentação

- `src/neural_link_game/engine/episode.py`: ciclo de vida, decisão, passo, movimento e penalidade do episódio.
- `src/neural_link_game/engine/population_runner.py`: execução dos indivíduos ativos.
- `src/neural_link_game/evolution/coordinator.py`: coordenação de gerações e política de vida.
- `src/neural_link_game/memory/decision.py`: políticas de replay episódico e de memória.
- `src/neural_link_game/service/live_run.py`: telemetria do quadro ao vivo.
- `docs/PROJECT.md`: plano mestre e estados das fases.
- `CHANGELOG.md`: histórico de alterações.
- `RESUME_SESSION.md`: checkpoint operacional de retomada.

### Commits relevantes conhecidos

- CP-061: correção da conversão de velocidade mini-grid e instrumentação/regressões, documentadas no histórico do projeto; consultar o histórico da branch `main` para os SHAs individuais.
- CP-066 código: `6856995` (telemetria de velocidade/contatos).
- CP-066 documentação: `8998b1d`, `c939b56`, `6693e36`, `a77db86`.
- CP-067 código inicial: `1b354dc`; refatoração explícita da classificação: `eb98a30`.
- CP-068 código: `1e4e43b` (exposição de política de vida, regime de penalidade e motivo de término).
- CP-067 documentação: `bbd243e`, `c93b494`, `153b783`, `0e35932`, `34e2445`.
- Esclarecimento sobre política de vida e penalidade: `3878c2d`, `f678eb9`.

> Os SHAs abreviados acima são referências para navegação. O histórico do GitHub é a fonte canônica para datas, mensagens e relações entre commits.


## 9. Atualização CP-072/CP-073 e inspeção da execução automática

### CP-072 — pareamento explícito de teletransportadores
- `EditorDraft` e `PhaseEditorScreen` passaram a persistir e editar o ID `pair_id` por teletransportador.
- `grid_phase.py` valida que, ao usar IDs, todos os teletransportadores tenham ID e cada ID apareça exatamente duas vezes; os destinos são recíprocos e independem da ordem de criação. Sem IDs, o pareamento sequencial antigo permanece.
- Commit: `7befc44`. A execução automática #203 revelou uma regressão: a serialização passou a emitir `properties: {}` para blocos sem propriedades, quebrando o round-trip antigo. A correção em `4b7485f` passou a omitir o campo quando vazio. Correção ainda não reexecutada.

### CP-073 — suavização visual dos indivíduos
- `LiveScreen` interpola as coordenadas X/Y dos marcadores entre quadros recebidos, com duração adaptada à velocidade selecionada.
- A interpolação existe somente na apresentação Android; o núcleo continua sendo a autoridade de posição, trilhas, ticks, decisões, física, colisões e pontuação.
- Commit: `1440614`. Não houve build nem teste de dispositivo.

### CI automático observado
- Run #202, commit anterior `492d929`: 38 falhas, 449 aprovados, 2 ignorados.
- Run #203, commit CP-072 `7befc44`: 39 falhas, 451 aprovados, 2 ignorados. A falha adicional identificada foi `test_grid_editor_source_draft_is_persisted_for_lossless_reopening`, causada pela serialização incondicional de `properties`; corrigida em `4b7485f`.
- As outras 38 falhas já apareciam no run #202, incluindo problemas em chat/mensagens coletivas, mini-grid/escala de movimento, mapas de progresso, política de vida, compatibilidade de fases e observatório espacial. A suíte Python falhou antes das etapas Java/Android, então o APK não foi compilado.
- Não executar novos testes/builds/simulações até o marco final acordado. Commits subsequentes foram marcados com `[skip ci]` para evitar disparar a suíte automaticamente.


## Adendo de validação posterior — 2026-12-03

A regra registrada na auditoria original de adiar testes até 100% do roadmap foi revogada pelo usuário em 2026-12-03. Testes durante o desenvolvimento estão autorizados e são desejados.

Desde a auditoria original:
- A correção da configuração Android/Chaquopy foi compilada no CI #267.
- A regressão atual `tests/test_multi_generation_progression.py` foi executada nos CI #268, #269 e #270.
- O CI #270 aprovou 491 testes Python, 2 ignorados, 1 aviso e 9 subtests; o APK debug também foi compilado e publicado.
- A regressão multi-geração comprova que os descendentes verificados das gerações 1 e 2 produzem saída neural e deslocamento físico, e que o ciclo gera as populações 2 e 3.

Isso atualiza o estado de execução do código em relação à auditoria original, mas não confirma a causa única do sintoma histórico nem prova aprendizagem de A→B, melhoria de score ou generalização. Os resultados e limites estão em [AUDIT_MULTI_GENERATION_REGRESSION_2026-12-03.md](AUDITS.md).

---

## Fonte consolidada: `AUDIT_CP074_ANDROID_BUNDLE_STORAGE_2026-12-02.md`

# Auditoria CP-074: armazenamento Android e pacotes NLGBundle

**Projeto:** NeuralLinkGame
**Data:** 2026-12-02
**Branch:** `main`
**Escopo:** concluir a integração inicial de armazenamento privado e transferência de pacotes portáteis pela interface Android.

## Objetivo

Permitir que o usuário preserve e transporte fases, experimentos, gerações, conhecimento e checkpoints sem conceder acesso amplo ao armazenamento do dispositivo e sem permitir que o núcleo escreva fora do diretório privado do aplicativo.

## Implementação

### Armazenamento privado

- A raiz continua sendo `filesDir/nlg-project`, criada pela `CoreBridge`.
- O núcleo mantém as áreas gerenciadas `inbox/` e `exports/`.
- Nenhuma permissão ampla de armazenamento foi adicionada ao manifesto.

### Importação

1. A aba **Dados** abre o seletor `OpenDocument`.
2. A ponte copia o conteúdo da URI concedida para um nome aleatório em `inbox/`.
3. A ponte chama `bundles.verify`.
4. Somente após resposta positiva, chama `bundles.import`.
5. A cópia temporária é removida em bloco `finally`, inclusive quando verificação ou importação falha.
6. O núcleo continua responsável por validação do formato, integridade, caminhos seguros e recusa de colisões/sobrescritas.

### Exportação

1. A aba **Dados** abre o seletor `CreateDocument`.
2. A ponte chama `bundles.export` para gerar o pacote em `exports/`.
3. O caminho relativo retornado é resolvido e canonicalizado.
4. A ponte exige que o caminho final permaneça dentro da raiz privada.
5. O arquivo é copiado para a URI escolhida pelo usuário.

### Camadas alteradas

- `CoreBridge.kt`: cópia SAF, verificação antes da importação, exportação e confinamento de caminhos.
- `NlgRepository.kt`: delegação das operações de bundle.
- `NlgViewModel.kt`: ações assíncronas e atualização da galeria/lista após importação.
- `ui/App.kt`: nova aba Dados e contratos de seleção de arquivos.
- `ui/DataScreen.kt`: tela de importação/exportação.
- `docs/PROJECT.md`, `docs/OPERATIONS.md`, `CHANGELOG.md`, `RESUME_SESSION.md`: registro da etapa.

## Commits

- `b8e93004` expõe operações de bundle no repositório.
- `eaff047b` adiciona transferência SAF na ponte Android.
- `14247598` corrige retenção do contexto da aplicação para os streams.
- `d0eb0057` conecta as operações à camada de repositório.
- `f361aa82` adiciona ações ao ViewModel.
- `10981163` cria a tela Dados.
- `45fb2966` integra a aba à navegação Compose.
- `78e55000` normaliza os resultados da ponte SAF como `Result<JSONObject>` na camada de repositório.
- `0b4f4b67`, `b0eb151b`, `848b2680`, `90d03471` atualizam documentação e retomada.

## Limites e validação

- Implementação estática publicada diretamente em `main`.
- Nenhum teste foi executado nesta etapa.
- Nenhum build Gradle/APK foi executado nesta etapa.
- Nenhum teste de importação/exportação em aparelho foi executado.
- Não declarar CP-074 validada até o marco final, depois de 100% do roadmap.
- O CI #208 anterior continua sendo a evidência de estabilidade da base anterior, não valida os commits CP-074.

## Próximo passo

Continuar a próxima pendência da Fase 24 no roadmap, preservando a regra de não executar testes/builds durante a implementação. A validação integrada será feita somente ao final do roadmap.

---

## Fonte consolidada: `AUDIT_CP075_ANDROID_FOREGROUND_RECOVERY_2026-12-02.md`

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
- `docs/PROJECT.md`, `docs/OPERATIONS.md`, `CHANGELOG.md`, `RESUME_SESSION.md`: documentação da etapa.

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

---

## Fonte consolidada: `AUDIT_CP076_MOBILE_RESOURCE_PROFILES_2026-12-02.md`

# Auditoria CP-076: perfis adaptativos de recursos móveis

**Projeto:** NeuralLinkGame
**Data:** 2026-12-02
**Branch:** `main`
**Escopo:** definir presets de execução Android e mapeá-los para o contrato existente `ExecutionBudget`.

## Presets

| Perfil | População máxima | Passos por geração | Tempo por geração |
|---|---:|---:|---:|
| Econômico | 8 | 50.000 | 600 s |
| Equilibrado | 16 | 100.000 | 1.200 s |
| Desempenho | 32 | 200.000 | 1.800 s |

Os valores são limites iniciais heurísticos, não recomendações calibradas por benchmark.

## Mapeamento para ExecutionBudget

- `max_workers=1` em todos os perfis: o caminho Android permanece serial até que benchmark e testes de paridade demonstrem vantagem e segurança térmica do paralelismo.
- `max_population_size`: teto por perfil, exibido e validado no diálogo de criação e validado novamente no repositório antes da chamada ao núcleo.
- `max_population_steps` e `max_wall_seconds`: limites por geração; exceder o orçamento impede avaliação/reprodução de uma geração parcial, conforme o contrato existente.
- `max_memory_bytes`: linha de base do PSS atual do processo mais uma folga proporcional à memória disponível, com piso desejado de 384 MiB, limitado a no máximo 35% da memória física (em aparelhos menores, o teto físico prevalece). Não é usado `hard_memory_limit_bytes`/RLIMIT_AS.
- Sem limite fixo `max_entities_per_world`: a complexidade das fases varia e um teto arbitrário poderia rejeitar fases válidas sem medição.

## Energia e temperatura

- Battery Saver ou temperatura moderada reduzem o perfil um nível (Desempenho → Equilibrado; Equilibrado → Econômico).
- Temperatura severa força Econômico.
- A UI mostra o perfil efetivo e aplica seu teto de população.
- O repositório recalcula o perfil imediatamente antes de criar o experimento e recusa a criação se a população exceder o novo teto, cobrindo mudanças de temperatura/energia entre a escolha e a confirmação.
- Os sinais usados são Battery Saver e estado térmico Android (API 29+). Não há monitoramento contínuo de bateria/temperatura durante uma geração; os limites de tempo/passos/memória funcionam como contenção por geração.

## Arquivos alterados

- `MobileResourceProfiles.kt`: presets, ajuste por energia/temperatura e conversão para JSON `ExecutionBudget`.
- `CoreBridge.kt`: acesso ao orçamento calculado com contexto Android.
- `NlgRepository.kt`: envio do orçamento e validação final do tamanho da população.
- `NlgViewModel.kt`: passagem do perfil escolhido.
- `ui/ExperimentsScreen.kt`: seletor de perfil, teto de população e aviso de perfil efetivo.
- Documentação: `docs/PROJECT.md`, `docs/OPERATIONS.md`, `CHANGELOG.md`, `RESUME_SESSION.md`.

## Commits principais

- `d4c6f471` cria os perfis móveis.
- `7bf229d6` conecta a geração de orçamento à ponte Android.
- `226f1382` envia o orçamento na criação.
- `b917ce7a` propaga o perfil pelo ViewModel.
- `3ebeac69` adiciona o seletor e validação visual.
- `39e240a3` expõe o perfil efetivo após limites térmicos/energia.
- `df82da98` valida a população pelo perfil efetivo.
- `1603aa1b` mostra o perfil efetivamente aplicado.
- `26c22f57` usa PSS atual como base da estimativa de memória.
- `8ba4565a` valida a população no repositório.
- `abc7bd44` converte falha de validação em `Result.failure`.
- `93ca6bb5`, `74cb6d7b`, `db79d268`, `d1f15021` aplicam ExecutionBudget também à geração ao vivo.
- `1151d3b5`, `4cc22b00`, `8f373d0e` atualizam a documentação do estimador para refletir a base PSS atual.
- `d2fed89a` faz o teto de 35% da RAM física prevalecer sobre o piso desejado de 384 MiB em aparelhos de pouca memória.

## Limites e validação

- Nenhum build Gradle, teste automatizado, teste JUnit, benchmark ou teste em aparelho foi executado.
- PSS e RSS são métricas diferentes; a folga de 384 MiB é uma heurística conservadora, não uma garantia de limite exato de RSS.
- Battery Saver e estado térmico são amostrados no momento da criação. Não existe adaptação contínua dentro de uma geração.
- Os presets precisam ser calibrados em aparelhos reais de diferentes classes de RAM/CPU, e o comportamento de memória Android/Chaquopy precisa ser confirmado.
- O caminho serial é intencional. Não afirmar que os workers paralelos foram habilitados.

## Próximo passo

Continuar as medições de desempenho em dispositivos reais quando a implementação restante do roadmap estiver concluída. Identificar hotspots com dados antes de portar qualquer algoritmo para Kotlin. A validação geral continua reservada ao marco final.


## Adendo de validação posterior — 2026-12-03

A regra original de adiar testes até o final do roadmap foi revogada. Os CI #267–#270 compilaram o APK debug; o CI #270 aprovou a suíte Python (491 aprovados, 2 ignorados, 1 aviso e 9 subtests). As afirmações deste relatório de “sem build/testes” descrevem o estado em 2026-12-02 e foram superadas quanto à compilação geral e à suíte Python.

**Ainda não validado:** calibração dos perfis em aparelhos reais, PSS/RSS em condições reais, comportamento térmico/energia durante a geração, estabilidade e eficácia dos limites em fabricantes/versões Android diferentes. Os valores continuam heurísticos. CP-076 permanece parcialmente validada.

---

## Fonte consolidada: `AUDIT_CP077_ANDROID_BENCHMARK_PROTOCOL_2026-12-02.md`

# Auditoria CP-077: protocolo de benchmark Android

**Projeto:** NeuralLinkGame
**Data:** 2026-12-02
**Branch:** main
**Estado:** protocolo documental preparado; medições físicas pendentes.

## Entrega

Foi criado o documento docs/OPERATIONS.md, com:

- matriz mínima de três classes de aparelhos (entrada, intermediário e alto desempenho);
- cenários controlados para forward da MLP, sensores/raios, física/colisões e geração completa;
- execução com tela apagada pelo serviço foreground e cenário de recuperação após encerramento do processo;
- 3 aquecimentos e pelo menos 10 medições por cenário;
- métricas P50/P95, throughput, duração da geração, PSS/RSS, consumo de bateria e estado térmico;
- critérios para selecionar hotspots e só então avaliar portabilidade Kotlin;
- critérios de segurança para ANR, checkpoint, orçamento e temperatura.

## Restrição de evidência

Nenhum aparelho físico foi medido nesta etapa. Não há resultados P50/P95, throughput, consumo ou ranking de hotspots. CP-077 permanece [~]: protocolo pronto, execução pendente. A implementação não deve afirmar que a MLP, raios ou física são gargalos antes da medição.

## Próximo passo

Quando houver aparelhos físicos disponíveis, executar a matriz e preencher evidências no protocolo. Somente hotspots comprovados e com contribuição material devem seguir para implementação Kotlin; manter Python como referência e exigir paridade numérica/determinismo por seed.

---

## Fonte consolidada: `AUDIT_CP078_ANDROID_RELEASE_SBOM_2026-12-02.md`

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
- A keystore deve ser criada e custodiada pelo publicador; o procedimento está em docs/OPERATIONS.md.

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
- O quadro e as referências upstream estão em docs/OPERATIONS.md.
- Componentes nativos realmente empacotados e dependências transitivas precisam ser confirmados no SBOM de release e nos avisos de cada ABI.

## Arquivos alterados

- android/app/build.gradle.kts
- scripts/create_sbom.py
- docs/OPERATIONS.md
- docs/OPERATIONS.md
- docs/OPERATIONS.md
- docs/OPERATIONS.md
- docs/PROJECT.md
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

**Estado atual:** `nlgAbis` seleciona quais ABIs são incluídas no APK; não há APKs separados por ABI configurados neste momento. O AAB pode usar a distribuição otimizada do Android App Bundle, mas isso ainda não foi compilado nem verificado. Assinatura, keystore, SBOM real, inventário nativo e release permanecem pendentes. Consulte [ANDROID_RELEASE.md](OPERATIONS.md).

---

## Fonte consolidada: `AUDIT_DOCUMENTATION_SYNC_2026-12-03.md`

# Auditoria de sincronização da documentação

**Data:** 2026-12-03
**Branch:** `main`
**Objetivo:** comparar as afirmações documentais com o código, os testes e as execuções CI disponíveis, corrigindo divergências sem apagar o histórico.

## 1. Evidência usada

- Inventário atual de `README.md`, `RESUME_SESSION.md`, `CHANGELOG.md`, `docs/**`, `tests/**` e `.github/workflows/android-apk.yml`.
- Workflow atual: suíte Python via pytest e compilação/publicação do APK debug.
- Execução de código mais recente: CI #271, commit `235456ba58757dcbb72c457060084d988ac23e90`, conclusão `success`. O commit alterou somente um comentário em `android/gradle.properties`; não mudou comportamento.
- Resultado do CI #271: 491 testes aprovados, 2 ignorados, 1 aviso, 9 subtests aprovados; Gradle concluiu o build debug e publicou o artefato. O CI #270 é a validação comportamental multi-geração mais recente.
- Commits posteriores de documentação não acionam o workflow, pois os filtros do workflow não incluem alterações somente em documentação.

## 2. Divergências encontradas

| Documento/área | Divergência | Tratamento nesta sincronização |
|---|---|---|
| `docs/OPERATIONS.md` | Último registro visível era 30/11, sem os CI #267 a #270 | Adicionado o estado atual e links para as execuções; histórico anterior preservado |
| `RESUME_SESSION.md` | Cabeçalho dizia que a regressão aguardava CI, embora #270 já estivesse aprovado; repetia estados antigos e pendências já superadas | Substituído por um snapshot atual conciso, com histórico apontado para auditorias |
| `README.md` | Link “Benchmark e robustez operacional” apontava para o documento de backup; apresentação não explicava com clareza o protótipo/motor | Corrigido o link e atualizado o resumo do estado atual |
| `docs/PROJECT.md` | CP-060 a CP-078 continham frases “não executado/sem build” que eram verdadeiras na data da auditoria, mas ficaram desatualizadas após CI posteriores; alguns estados antigos ainda descreviam a regra revogada de adiar testes | Adicionado snapshot de evidência atual que prevalece sobre notas históricas; histórico não foi apagado |
| Auditorias CP-060–071, CP-075 e CP-076 | Declaravam que testes/build não haviam sido executados, sem registrar os CI posteriores | Adendos datados distinguem o estado original da validação posterior |
| `CHANGELOG.md` | Entradas históricas descreviam corretamente o estado na data, mas faltava o resultado posterior de correção Android e regressão multi-geração | Adicionada entrada Unreleased de validação e documentação |
| `docs/OPERATIONS.md` | Estado dizia que Gradle não havia compilado e mantinha números antigos; fluxo SAF e release não distinguiam build debug de validação | Atualizado para CI #271 e separados build debug, teste físico, SAF e SBOM |

## 3. Estado confirmado após sincronização

### Código e testes

- CI #267 corrigiu a configuração ABI/Chaquopy e compilou o APK debug.
- CI #268 executou a primeira regressão multi-geração.
- CI #269 fortaleceu a regressão para exigir ação neural e deslocamento nos descendentes da geração 1.
- CI #270 ampliou a execução à geração 2, exigindo ação e deslocamento e produzindo a geração 3.
- O último resultado confirmado é o #271. Nenhum teste foi executado apenas por atualizar documentos; #271 foi acionado pelo ajuste de comentário em `android/gradle.properties`.

### Limites de evidência

A regressão multi-geração comprova execução, ação neural não nula e deslocamento físico não nulo nas amostras verificadas. Não comprova que os agentes aprenderam a alcançar A→B, que a pontuação melhora ou que há generalização.

O workflow atual não executa JUnit, testes instrumentados, testes físicos, benchmark em dispositivo ou build de release. O APK produzido é debug e artefato temporário, não release.

## 4. Regras de interpretação documental

- Auditorias antigas preservam o que era conhecido e executado na data em que foram escritas.
- Adendos posteriores atualizam o estado sem reescrever o passado.
- O estado atual do roadmap e do documento de testes prevalece quando uma nota histórica ficou desatualizada.
- “Implementado”, “testado”, “aprovado no CI”, “compilado” e “validado em aparelho” são estados diferentes.
- Nenhuma documentação deve afirmar aprendizagem, desempenho ou generalização sem experimento que meça essas propriedades.
- A regra de adiar todos os testes até o fim do roadmap está revogada desde 2026-12-03; testes durante desenvolvimento são permitidos e desejados.
- O projeto permanece protótipo em desenvolvimento. Não há release publicada nem trabalho de release autorizado como prioridade.

## 5. Pendências documentais e técnicas

- Continuar sincronizando o roadmap por checkpoint, removendo apenas afirmações efetivamente superadas e preservando o histórico.
- Corrigir, em etapas futuras, docstrings de testes que ainda dizem “reservados para validação final”, pois os arquivos já são coletados pela suíte pytest atual.
- Implementar avaliação quantitativa de aprendizagem e baseline sem injetar estratégias.
- Adicionar execução JUnit/Kotlin e testes Android apropriados ao workflow quando houver ambiente e valor de cobertura.
- Fazer validação física separada quando houver aparelho disponível.

## 6. Arquivos sincronizados nesta auditoria

- `docs/OPERATIONS.md` (novo)
- `docs/OPERATIONS.md`
- `docs/PROJECT.md`
- `docs/OPERATIONS.md`
- `docs/OPERATIONS.md`, `docs/OPERATIONS.md` and `android/gradle.properties` (ABI packaging wording/comment and SBOM graph status corrected)
- `docs/AUDITS.md` (adendo correcting removal of ABI splits)
- `docs/ENGINE.md`
- `docs/PROJECT.md`
- `docs/AUDITS.md` (adendo)
- `docs/AUDITS.md` (adendo)
- `docs/AUDITS.md` (adendo)
- `docs/ENGINE.md`, `docs/ENGINE.md`, `docs/OPERATIONS.md`, `docs/ENGINE.md`, `docs/ENGINE.md`, `docs/OPERATIONS.md`, `docs/ENGINE.md` e `docs/ENGINE.md` (adendos de validação)
- `docs/PROJECT.md`, `docs/HISTORY.md`, `docs/ENGINE.md`, `docs/ENGINE.md`, `docs/EDITOR.md`, `docs/PROJECT.md`, `docs/ENGINE.md` e `docs/ENGINE.md` (adendos de status)
- `README.md`
- `CHANGELOG.md`
- `RESUME_SESSION.md`

Também foi corrigida uma divergência de empacotamento Android: a documentação ainda afirmava que havia APK split por ABI, mas o bloco `splits.abi` foi removido para resolver o conflito com Chaquopy. A configuração atual seleciona ABIs por `ndk.abiFilters` e não produz APKs separados por ABI. Outra divergência corrigida: o build debug já resolveu o grafo Gradle, mas o gerador SBOM ainda não exporta as dependências transitivas/BOM-managed para o inventário.

A visão e a arquitetura também foram atualizadas para retirar afirmações de fundação que já não descreviam o código atual e alinhar a prioridade ao motor agnóstico de jogos.

Esta auditoria não afirma que cada uma das dezenas de páginas técnicas do repositório foi reescrita. Ela identifica o conjunto de documentos centrais com afirmações de estado que precisavam de sincronização e registra explicitamente o que permanece histórico ou pendente.

---

## Fonte consolidada: `AUDIT_EVALUATION_PENALTIES_CURIOSITY_2026-12-03.md`

# Auditoria de avaliação, penalidades e curiosidade

**Data:** 2026-12-03
**Escopo:** leitura estática da branch `main`; nenhuma alteração no comportamento do produto foi feita.
**Objetivo:** entender o que influencia a seleção evolutiva e se curiosidade, missão e ações intencionais são avaliadas de forma coerente.

## 1. Resultado da avaliação evolutiva

Arquivo: `src/neural_link_game/evolution/evaluation.py`

O `PopulationEvaluator` monta o `fitness_key` nesta ordem:

1. `score`;
2. conclusão da missão (`completed`);
3. sobrevivência;
4. menos mortes;
5. menos caminhos errados;
6. menos passos;
7. novidade genética.

O ranking é ordenado por essa tupla em ordem decrescente. Portanto, **score é o critério primário**. Conclusão e sobrevivência não superam uma diferença de score; funcionam como desempate.

O `SelectionOperator` conserva a fração superior do ranking. O padrão atual preserva também um genoma de elite sem mutação, mas isso protege o melhor colocado pelo ranking existente, não necessariamente o melhor aprendiz.

## 2. Como o score é formado

Arquivo: `src/neural_link_game/domain/scoring.py`

Política padrão do `ScoreTracker`:

| Evento | Variação |
|---|---:|
| Descoberta inédita | +2 |
| Descoberta já conhecida | 0 |
| Caminho explicitamente errado | -1 |
| Morte | -1 |
| Terceira entrada na mesma célula (regime legacy) | -30 |
| Penalidade de progresso, quando chamada explicitamente | +1 ou -1 |

O score é um acumulador de eventos. As métricas de passos, tempo, distância, colisões, caminhos errados, mortes e conclusão são armazenadas separadamente.

## 3. Penalidades e intenção

Arquivos: `src/neural_link_game/engine/episode.py`, `src/neural_link_game/evolution/exploration.py`, `src/neural_link_game/evolution/planning.py`.

Há dois regimes distintos:

### Regime legacy

É o padrão do `EpisodeRunner` e também o padrão definido pelo CLI do experimento A→B quando `--penalty-regime` não é informado.

- Terceira entrada na mesma célula: -30.
- Dez passos consecutivos sem comando de ação e sem deslocamento: -50.
- Pressão por ausência de descoberta espacial própria: começa após 150 passos e depois se repete pelo intervalo calculado a partir da distância da última descoberta (ou 50 passos na janela inicial).

Essas condições são verificadas no fluxo de passos. Na implementação examinada, não encontrei uma condição explícita que suspenda essas penalidades apenas porque o agente está cumprindo uma missão ou declarou uma intenção. A penalidade de inatividade exige ausência de comando e movimento; já a pressão de exploração considera descoberta espacial própria, não toda forma possível de investigação.

### Regime contextual

Desliga as três penalidades legacy acima: -30 por terceira entrada, -50 por inatividade e pressão de exploração.

A penalidade contextual de repetição improdutiva é um mecanismo separado: depende de `contextual_planning_enabled`, que é uma configuração independente e fica ativa no executor A→B atual. O agente declara um plano e o resultado é avaliado após a ação. O planejador usa novidade individual, informação produzida, coerência do plano e padrões de repetição; um obstáculo com comando de movimento é neutro, e a penalidade só é aplicada quando a repetição improdutiva é comprovada.

**Ponto que exige confirmação da configuração usada nas execuções do usuário:** o exemplo A→B define `legacy` como regime de penalidade padrão, mas fixa o planejamento contextual como ativo e grava ambos nos metadados do resumo. Para afirmar que uma execução específica não pune investigação intencional, deve-se conferir o regime de penalidade efetivo no artefato; não se deve inferir o regime apenas pelo fato de existir uma missão.

## 4. CuriosityArchive: integração encontrada

Arquivos: `src/neural_link_game/evolution/curiosity.py` e `src/neural_link_game/examples/run_a_to_b_population.py`.

O `CuriosityArchive` é usado pelo executor específico do experimento A→B:

- observa observação atual, ação e próxima observação;
- calcula novidade de estado e de transição com base na frequência de assinaturas;
- reduz o sinal conforme estados/transições são revisitados;
- mantém arquivo coletivo persistente e limitado por quantidade de assinaturas.

O sinal de recompensa intrínseca é acumulado por agente no executor A→B. Contudo:

- não é adicionado ao `ScoreTracker.score`;
- não é uma dimensão do `fitness_key` do `PopulationEvaluator`;
- na ordenação de candidatos Alfa do executor A→B, curiosidade só desempata depois do score;
- no `BehaviorArchive`, entra na qualidade como fração limitada a menos de 1 ponto, depois de descobertas e score;
- o arquivo comportamental pode fornecer pais em uma fração dos renascimentos por piso de score.

Assim, existe uma influência real, mas secundária e específica do executor A→B. Não é uma competência de curiosidade integrada de forma geral ao `EvolutionCoordinator`.

A novidade observada é novidade estatística de estados/transições, não validação de que a informação descoberta seja útil, verdadeira, retida ou reutilizada. Uma transição nova não prova aprendizagem.

## 5. O que já está instrumentado

- `individual_diagnostics()` agrega penalidades por tipo.
- `lab/learning_analysis.py` mede score, progresso espacial, células distintas, repetição, eficiência exploratória, descobertas, perdas e sinais de memória/chat.
- O relatório de aprendizagem é somente leitura e não prova causalidade.
- Os testes existentes cobrem partes do regime de penalidades, pressão de exploração, repetição contextual, análise de aprendizagem e progressão multi-geração.

## 6. Testes adicionados e resultados

Foram adicionados dois arquivos de teste, sem alterar o código de produção:

- `tests/test_evaluation_ranking.py`: dois testes confirmam que score domina métricas de missão quando há diferença de score e que conclusão/sobrevivência funcionam como desempate.
- `tests/test_curiosity_archive.py`: três testes cobrem novidade inicial, redução do sinal em revisitas, persistência dos contadores e limite de assinaturas.

**CI [47016910963](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47016910963): sucesso.** A suíte executou `502 passed, 9 subtests passed`; o APK debug foi compilado/publicado e um APK antigo foi removido. Isso valida os testes automatizados adicionados, mas não comprova aprendizagem comportamental nem validação em aparelho físico.

## 7. Lacunas e próximos testes recomendados

As seguintes lacunas permanecem abertas:

1. **Matriz de penalidades:** testar legacy e contextual com os mesmos episódios e ações; confirmar precisamente quais penalidades entram em cada regime.
2. **Intenção versus improdutividade:** com planejamento contextual ativado, testar exploração declarada que produz informação, investigação sem deslocamento, obstáculo, repetição sem informação e laço real. Confirmar que apenas repetição improdutiva comprovada é penalizada pelo mecanismo contextual.
3. **Configuração real do A→B:** preservar no artefato do experimento os argumentos efetivos `penalty_regime` e `contextual_planning`; não depender apenas de defaults.
4. **Influência evolutiva da curiosidade:** comparar, com seeds e condições iguais, execução com curiosidade habilitada/desabilitada e medir se o desempate/arquivo muda escolhas de pais e resultados comportamentais.
5. **Aprendizagem útil:** medir se novidades recompensadas são retidas, recuperadas e reutilizadas em situações novas. Não usar número bruto de estados novos como prova de inteligência.

## 7. Conclusão

O projeto já separa parcialmente score, métricas de missão e sinal de curiosidade. Entretanto, a seleção continua score-first; curiosidade é um sinal auxiliar no executor A→B; e os regimes de penalidade dependem de configuração explícita.

A principal questão em aberto não é adicionar mais pontos: é verificar se a avaliação atual distingue progresso, investigação intencional, repetição improdutiva e aprendizagem demonstrada.

**Decisão desta auditoria: não alterar fitness, penalidades ou comportamento. Primeiro confirmar a configuração das execuções e adicionar testes controlados para as lacunas acima.**


## 8. Verificação adicional: os dois controles são independentes

A leitura de `run_a_to_b_population.py` e `EpisodeRunner.step()` confirmou uma distinção importante:

- `--penalty-regime` controla as penalidades legacy de -30 por terceira entrada, -50 por inatividade e pressão de exploração. O padrão é `legacy`.
- `--contextual-planning` ativa a saída neural `plan_mode` e o planejador individual D8/D9. O padrão é desligado.
- Esses parâmetros são independentes. Ativar `--contextual-planning` sem selecionar `--penalty-regime contextual` pode deixar as penalidades legacy ativas ao mesmo tempo que o planejador contextual.
- A avaliação D8/D9 é executada quando `contextual_planning_enabled` está ativo; ela não desliga por si só as penalidades legacy.
- Os dois valores são gravados nos metadados e no resumo do experimento, permitindo auditar a configuração real de cada execução.

### Consequência para os próximos testes

Não basta testar isoladamente que o D8/D9 reconhece exploração intencional. A matriz precisa cobrir as combinações dos dois controles:

| Regime de penalidade | Planejamento contextual | O que precisa ser verificado |
|---|---|---|
| legacy | desligado | comportamento histórico e penalidades brutas |
| legacy | ligado | coexistência das penalidades legacy com D8/D9 |
| contextual | desligado | ausência das penalidades legacy, sem proteção D8/D9 ativa |
| contextual | ligado | exploração contextual e repetição improdutiva comprovada |

A matriz e a persistência dos parâmetros efetivos foram implementadas e aprovadas nos CIs [47018454242](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018454242) e [47018466991](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018466991). O executor A→B grava `penalty_regime` e `contextual_planning_enabled` nos metadados do episódio e nos registros individuais de vida encerrada (`completed_lives` e `life_ended`). A segunda execução também validou diretamente o contrato desses metadados.

A matriz automatizada passou nas quatro combinações. Resultado: 509 testes + 9 subtests no primeiro CI; 510 testes + 9 subtests no segundo. Ambos compilaram o APK debug e removeram um APK antigo.

**Limite:** a matriz valida a aplicação das regras em episódios controlados. Ela não demonstra que toda investigação intencional será sempre produtiva nem que o agente aprendeu a investigar. Nenhuma alteração foi feita no fitness ou nas regras de penalidade.


## 9. Fechamento da matriz e rastreabilidade por vida

- `tests/test_contextual_planning_configuration.py` cobre as quatro combinações entre regime de penalidade e planejamento contextual.
- `test_contextual_planning_episode.py` já verifica um caso de exploração declarada de célula desconhecida sem penalidade contextual.
- O executor registra `penalty_regime` e `contextual_planning_enabled` no episódio e em cada vida encerrada, incluindo o histórico JSON `life_ended`.
- CI [47018454242](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018454242): 509 testes + 9 subtests aprovados.
- CI [47018466991](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47018466991): 510 testes + 9 subtests aprovados.

### Estado desta frente

**Concluído:** independência dos controles, matriz de configuração, registro por vida e exploração declarada básica.

**Não ampliar em dezenas de testes unitários:** a próxima etapa será um experimento comportamental integrado e pequeno, comparando investigação declarada, repetição sem informação e obstáculo. O objetivo é observar o comportamento completo e recolher evidências, não multiplicar testes artificiais.


## 10. Diretriz: capacidades cognitivas sempre ativas

Decisão do usuário: não criar controles para ligar/desligar curiosidade ou outras capacidades cognitivas. O agente deve operar com todas as capacidades previstas ativas. A investigação deve avaliar o comportamento natural do motor, não comparar uma versão artificialmente privada de curiosidade.

A opção temporária `--curiosity/--no-curiosity` foi removida. O acúmulo de novidade via `CuriosityArchive` permanece incondicional no ciclo de experiência; o metadado redundante `curiosity_enabled` também foi removido. Os registros continuam guardando métricas de curiosidade para análise, sem oferecer controle de desligamento.

Próxima avaliação: acompanhar a curiosidade naturalmente durante o experimento integrado, medindo seleção, retenção e reutilização de conhecimento. Não alterar a capacidade para construir grupo de controle; usar cenários e observações comparáveis.

---

## Fonte consolidada: `AUDIT_EVOLUTION_ELITISM_BENCHMARK_2026-12-03.md`

# Auditoria: regressão de preservação genética e benchmark de aprendizagem

**Data:** 2026-12-03
**Branch:** `main`
**Benchmark analisado:** [Actions #2](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47012094119)
**Commit de entrada do benchmark:** `13ec8d1ef93b6a65fbbe04b51d28ed7ffbed75b7`

## Escopo

Analisar o artefato JSON da segunda execução corrigida do benchmark multi-seed, rastrear a reprodução de indivíduos e identificar por que descendentes podem perder comportamentos úteis. A auditoria não altera o objetivo do motor nem injeta trajetórias ou ações.

## Evidências do experimento

Configuração: seeds 11, 23 e 37; seis gerações; oito indivíduos por população; 160 passos por episódio.

- Progresso espacial médio da geração inicial neural: 0,1886629 (18,87%).
- Progresso espacial médio do controle aleatório: 0,0172561 (1,73%).
- Taxa de sucesso/conclusão: 0% na população neural e 0% no controle.
- Vereditos descritivos: seed 11 `worsening`; seed 23 `inconclusive`; seed 37 `improving`.
- Score médio entre geração 0 e 5: seed 11, 57,5 → 8,0; seed 23, 13,0 → -34,5; seed 37, -2,25 → -34,0.
- Média de score diminui entre o início e o fim nas três seeds; progresso médio não melhora de forma consistente.
- Os campos `inherited_cells`, `actions_reused`, `chat_cells` e `messages_received` permanecem zerados nesta configuração. `knowledge_channels.active=false`.

O progresso inicial neural supera o controle aleatório neste mapa, mas isso só mede aproximação espacial máxima. Nenhum indivíduo conclui o objetivo e as tendências entre seeds são mistas. Portanto, não há evidência suficiente para declarar aprendizagem.

## Causa estrutural confirmada

A leitura de `SelectionPolicy`, `PopulationBreeder` e `PopulationEvaluator` identificou:

1. `SelectionPolicy.elite_count` tinha padrão zero.
2. `PopulationBreeder.breed` só copia o genoma intacto quando o índice do filho está dentro de `elite_count`.
3. Com o padrão anterior, todos os indivíduos da geração seguinte eram produzidos por mutação. Não havia cópia genética intacta do melhor indivíduo.
4. A seleção e o elitismo usam o ranking atual, cujo primeiro critério é score acumulado. Progresso espacial e conclusão não são o critério primário de ranking.

Isso explica por que uma mutação pode substituir todo o conjunto de genomas por variantes, mas não prova que a ausência de elitismo seja a única causa da regressão observada.

## Alteração aplicada

- Padrão de `SelectionPolicy.elite_count` alterado de 0 para 1.
- O melhor genoma rankeado é copiado sem mutação para a primeira posição da população seguinte.
- A linhagem continua registrada em `parent_ids` e no evento `born`, com `elite=true` e `mutated_parameters=0`.
- A política continua configurável, permitindo experimentos controlados com elitismo desativado ou com mais elites.
- Teste novo em `tests/test_multi_generation_progression.py` executa uma geração e exige que o filho elitista tenha os parâmetros exatamente iguais aos do melhor progenitor.

## Limitações que permanecem

- Elitismo preserva o genoma melhor rankeado por score, não necessariamente o melhor em progresso espacial ou conclusão do objetivo.
- O score da população neural inclui recompensas de descoberta coletiva que o controle aleatório não recebe. Não comparar score bruto entre os grupos como se a recompensa fosse idêntica.
- A configuração do benchmark não ativa os canais de memória coletiva/reutilização/comunicação; os zeros não significam, isoladamente, falha desses módulos.
- Uma cópia genética não garante desempenho idêntico se ambiente, seed, memória coletiva ou estado episódico mudarem.
- O benchmark usa um único mapa de referência; generalização, retenção e transferência ainda não foram demonstradas.

## Próximas validações

1. Aguardar CI da alteração de elitismo e do teste de regressão.
2. Executar novamente o benchmark com as mesmas seeds e parâmetros para isolar o efeito da mudança.
3. Comparar genoma elite preservado, score, progresso espacial, conclusão e diversidade por seed.
4. Auditar o alinhamento entre reward/score e o objetivo explícito, sem introduzir a métrica de progresso como critério de seleção sem experimento separado.
5. Só depois avançar para generalização em mapas não vistos e retenção após troca de tarefa.

## Veredito

**Causa estrutural identificada e correção preventiva aplicada; eficácia ainda não comprovada.** A próxima execução deve mostrar se a preservação de um genoma reduz a regressão. Aprendizagem consistente continua não demonstrada.

---

## Fonte consolidada: `AUDIT_MEMORY_CURIOSITY_DECISION_INTEGRATION_2026-12-03.md`

# Auditoria de integração entre curiosidade, memória e decisão

**Data:** 2026-12-03
**Branch:** `main`
**Escopo:** leitura estática do executor A→B, do ciclo de decisão e dos módulos de memória. Nenhum código de produção foi alterado.

## Resumo

O projeto já possui arquivos persistentes de novidade, conhecimento espacial, evidência coletiva, habilidades e herança. Porém, armazenamento não equivale a aprendizagem operacional. A auditoria encontrou pontos em que os dados são registrados, mas não há evidência suficiente de que influenciem a percepção e a decisão neural em condições normais do executor A→B.

## Evidências

### 1. Curiosidade mede novidade, não utilidade

`evolution/curiosity.py` calcula novidade estatística de observações e transições, com redução do sinal em revisitas. O arquivo não preserva uma descrição semântica do que foi descoberto nem valida se a informação ajudou a resolver uma situação.

No executor A→B, o sinal é acumulado por indivíduo. Ele não entra diretamente no `ScoreTracker` nem no `PopulationEvaluator`. O `BehaviorArchive` usa curiosidade como fração inferior a um ponto na qualidade, depois de descobertas e score. Na amostragem de um pai arquivado, `sample_parent()` escolhe aleatoriamente entre as entradas, sem ponderar pela qualidade.

**Conclusão:** curiosidade está ativa e influencia de forma auxiliar a preservação/seleção no executor A→B, mas ainda não representa conhecimento útil demonstrado.

### 2. A memória é armazenada e consultável, mas o caminho até a decisão é parcial

O executor A→B atribui às vidas referências para memórias semântica, de aprendizagem, coletiva e espacial. O `EpisodeRunner` consegue ingerir mensagens coletivas antes de calcular a observação e agrega evidências recebidas.

Entretanto, no construtor de vida do executor A→B:
- `memory_decision_policy = None`;
- `episodic_replay_policy = None`.

O ciclo `EpisodeRunner.decide()` só substitui a ação neural por uma ação validada quando uma política de replay está presente. Como as duas políticas são nulas no executor examinado, esse caminho de reutilização de ações não é usado ali.

Isso não é necessariamente um defeito: evita que a memória dite comandos e preserva a decisão do próprio cérebro. Mas significa que precisamos provar outra forma de influência cognitiva, por exemplo por contexto semântico/espacial disponibilizado à observação ou usado pelo próprio processo de decisão.

### 3. Entradas adicionais de contexto — registro histórico

O diagnóstico abaixo descrevia uma versão anterior do executor A→B. As flags CLI `--individual-map-sensor`, `--enriched-chat-decision` e `--contextual-planning` não são opções públicas atuais; o `main` configura esses recursos internamente como ativos.

Essas opções alteram dimensões da rede ou saídas neurais. A observação só concatena mapa individual e contexto espacial/chat quando os respectivos recursos estão habilitados.

**Estado atual:** a remoção dos interruptores CLI e a ativação coerente foram aplicadas no executor; as dimensões de rede e a herança são cobertas pelos testes da fábrica 2+X. O texto original é preservado somente como diagnóstico histórico.

### 4. Conhecimento espacial não é uma rota imposta

`query_world_cell_knowledge()` restringe a consulta ao conhecimento conhecido pela vida, herdado ou explicitamente aceito. O sistema coletivo remove coordenadas, vetores, comandos e rotas dos payloads compartilhados. Isso é coerente com a regra de compartilhar evidências, não instruções de movimento.

A arquitetura deve preservar essa separação: conhecimento pode informar a decisão, mas não fornecer uma sequência de ações pronta.

## Lacunas que precisam ser comprovadas por comportamento

1. Uma descoberta de uma vida chega a outra vida/geração com evidência e confiança preservadas.
2. O agente consegue consultar esse conhecimento quando encontra contexto relevante.
3. A informação altera a percepção/contexto neural ou a decisão de forma observável, sem executar uma ação prescrita por outro agente.
4. A reutilização melhora desempenho em uma situação nova, não apenas repete o estado exato de origem.
5. O sistema distingue informação recebida, assimilada, aplicada e validada.
6. O resultado é replicável em mais de uma seed, sem desligar nenhuma capacidade cognitiva.

## Próxima sequência recomendada

1. Rastrear, recurso por recurso, quais dados de memória entram efetivamente em `_compute_observation()`, nos recursos de contexto e na decisão neural.
2. Definir testes de integração que provem o caminho percepção → decisão → ação → consequência → atualização, mantendo todas as capacidades ativas.
3. Corrigir a integração mínima necessária sem introduzir novos motores, perfis ou controles de liga/desliga.
4. Executar um cenário A→B pequeno e registrar se conhecimento previamente adquirido é recuperado e usado em situação relevante.
5. Só depois ampliar para várias seeds e ambientes.

## Limites

Esta é uma auditoria estática do código. Não demonstra que a memória nunca influencia o comportamento por outros caminhos, nem prova falha geral de aprendizagem. Também não executa um benchmark novo. A conclusão segura é que os testes atuais não comprovam, de ponta a ponta, a influência causal do conhecimento armazenado nas decisões futuras.

**Decisão:** não adicionar arquitetura nova nem desligar capacidades para comparação. Primeiro fechar a rastreabilidade e a prova de integração do cérebro existente.


## Complemento: sensores de memória conectados à entrada neural

A inspeção complementar de `run_a_to_b_population.py` e `domain/sensors.py` refinou a conclusão anterior:

- `_make_life()` sempre acrescenta `SemanticMemorySensor`, `LearnedSkillSensor` e `CollectiveSemanticSensor` ao `SensorSuite`, tanto no fluxo legacy quanto no 2+X.
- Portanto, os sinais semânticos, habilidades validadas e conhecimento semântico coletivo **já possuem um caminho direto para a observação neural**. Não é correto dizer que toda a memória está fora da decisão.
- `SemanticMemorySensor` consulta resultados associados ao contexto sensorial atual e entrega três sinais normalizados.
- `LearnedSkillSensor` entrega confiança e dois componentes da ação associada como sinais de contexto. Ele não substitui a ação neural.
- `memory_decision_policy = None` desativa apenas o replay externo de ação no executor A→B. Isso é coerente com a regra de não impor comandos memorizados; não impede os sensores de memória de informar a rede.
- A lacuna real é comprovar a cadeia completa no executor populacional e entre gerações: consolidação → herança → recuperação por contexto → presença na observação usada pela rede → mudança comportamental útil.

Foi adicionado `tests/test_memory_sensor_integration.py` para provar que evidência semântica e habilidade validada aparecem na observação e que a ação continua sendo produzida pela rede neural. O teste entrou no CI #301; o resultado ainda está pendente nesta atualização.

As entradas opcionais de mapa individual, contexto enriquecido de ofertas e planejamento contextual permanecem uma questão separada. Seus defaults/flags ainda precisam ser avaliados à luz da decisão ADR-016, sem alterar dimensões de rede ou compatibilidade de herança de forma apressada.


## Resultado CI #301 e prova de herança em andamento

- CI #301 ([47020837006](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47020837006)) terminou com sucesso: suíte Python, compilação/publicação do APK debug e limpeza de APKs antigos.
- O teste inicial cobre a presença dos sinais semânticos e de habilidades validadas na observação neural, sem substituir a ação produzida pela rede.
- Foi acrescentado um teste mais forte no commit `7e9eb7b812f730d3f80069dadb8eeeef2822c82f`: geração 0 registra evidência real nos repositórios de memória; `PopulationMemoryManager` consolida e entrega a herança à geração 1; sensores consultam o contexto do filho; os sinais herdados chegam à observação neural; a rede continua produzindo a ação.
- CI #302 ([47021332133](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021332133)) foi disparado, mas ainda estava enfileirado no momento do registro.
- Limite: o teste prova transferência e recuperação contextual em integração automatizada. Não prova que a informação herdada melhora a trajetória, o progresso ou a conclusão da missão. Essa será a próxima prova comportamental, mantendo todas as capacidades ativas.

### Correção do teste de herança após CI #302

CI #302 ([47021332133](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021332133)) identificou duas falhas no próprio teste: a média semântica do sensor é normalizada (recompensa 4,0 resulta em 0,4), e o teste precisava consolidar/liberar a memória do filho antes de encerrar o gerenciador. Asserção e cleanup corrigidos no commit `c32efbb38f6db63afd81b3361fc97bd252ecec7e`. Nenhum comportamento de produção foi alterado.

CI #303 ([47021441765](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021441765)) está enfileirado para validar a correção. Até sua aprovação, a integração herança → recuperação contextual → observação neural permanece em validação, não concluída.


## CI #303 — integração de herança aprovada

[GitHub Actions #303](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021441765), commit `c32efbb38f6db63afd81b3361fc97bd252ecec7e`, terminou com sucesso: 513 testes Python, 9 subtests, zero falhas; APK debug compilado e publicado; limpeza de APKs antigos aprovada.

A prova integrada cobre registro e consolidação de evidência semântica e habilidade validada pelo pai, herança pela `PopulationMemoryManager`, recuperação contextual na memória do filho, sinais presentes na observação neural e decisão de ação pela rede. A correção de CI #302 limitou-se ao teste (escala normalizada e liberação da memória ativa); não alterou produção.

**Conclusão limitada:** o canal de transferência de informação está coberto por teste automatizado. Ainda não há evidência de que a informação herdada melhore decisões, trajetória, progresso ou taxa de sucesso. O próximo trabalho deve auditar o caminho de produção do executor A→B e definir uma medição comportamental sem desligar capacidades ou fornecer ações/rotas.


## Auditoria complementar: caminho real do executor A→B

Depois da aprovação do CI #303, foi adicionado um teste adicional que usa `_make_life()` diretamente para criar a vida do pai e a do filho, em vez de montar manualmente os sensores do filho. O pai grava evidência semântica e habilidade validada, consolida a memória populacional; o filho é criado pelo fluxo de produção, recebe os registros herdados e os sensores anexados pelo próprio executor fornecem os sinais na observação. O teste verifica que a rede continua decidindo sem replay de ação.

- Teste: `tests/test_memory_sensor_integration.py::test_population_executor_wires_inherited_memory_into_real_child_life`.
- Commit: `c06104902efeff7e7c125947699b56319c6ef97d`.
- [CI #305](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021923304): em andamento no momento deste registro.

Esta é uma cobertura mais próxima do caminho de produção que a prova anterior, mas ainda é uma integração automatizada em mapa/contexto determinístico. Não mede se a habilidade herdada melhora a trajetória nem se a missão é concluída.


## CI #305 aprovado e auditoria do registro por experiência

[CI #305](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47021923304), commit `c06104902efeff7e7c125947699b56319c6ef97d`, terminou com sucesso. O teste do nascimento real via `_make_life()` passou junto com a suíte Python, build Android debug, publicação do APK e limpeza de artefatos antigos.

A inspeção de `EpisodeRunner.step()` confirmou que cada passo real chama `learning_memory.record_outcome()` com observação, ação, recompensa e consequências, e `semantic_memory.record_outcome()` com observação, recompensa, indivíduo, geração, episódio e tick. Para proteger esse elo, foi acrescentado `test_real_episode_step_records_semantic_and_action_memory`, que executa um `step()` real e verifica as duas gravações por meio de repositórios espiões. O teste não injeta rota nem ação na rede; a ação é apenas a entrada normal do passo do episódio.

- Commit do novo teste: `22fff5a5acad8eeb635a9bcca9a677b208398a2f`.
- CI #306: execução automática disparada para validar o novo teste; resultado ainda pendente neste registro.

**Estado da cadeia de memória:** o código de produção registra experiência por passo; o teste dedicado verifica essa chamada; testes anteriores verificam consolidação, herança no nascimento real do filho e sinais chegando à observação neural. Continua sem comprovação o elo mais importante: se o conhecimento herdado muda decisões e melhora comportamento ou sucesso. Não confundir integração técnica com aprendizagem demonstrada.


## Capacidades cognitivas sempre ativas no executor A→B — implementação em validação

A auditoria confirmou que as três opções experimentais anteriores acrescentam dimensões neurais, mas são compatíveis com herança para a frente: `_make_life()` calcula a dimensão total antes de anexar o cérebro; `expand_brain()` acrescenta entradas com peso zero e novas saídas de forma determinística, preservando as entradas/saídas antigas. A expansão não consegue reduzir dimensões, mas o fluxo agora mantém uma configuração única durante toda a execução e só expande cérebros herdados antigos.

O executor A→B foi alterado para manter sempre ativas as capacidades, sem argumentos CLI de liga/desliga:

- mapa individual: 20 entradas;
- decisão de chat espacial: 3 entradas e 1 saída, com memória populacional 2+X;
- contexto enriquecido de ofertas: 5 entradas;
- planejamento contextual D8/D9: 1 saída neural adicional.

Assim, no executor A→B completo, as dimensões extras são 28 entradas e 2 saídas. A arquitetura 2+X passa a ser fixa no fluxo principal A→B, pois o chat e a herança populacional são parte da configuração completa. A opção de regime de penalidade continua separada; esta alteração não implementa a regra futura de isentar toda ação durante missão nem muda a pontuação legado.

Foram adicionados testes para verificar que `_make_life()` mantém as quatro capacidades ativas e que um cérebro antigo menor pode ser expandido para as novas dimensões preservando exatamente as saídas físicas originais quando as novas entradas são zero. CI #307 e #308 falharam porque um teste de integração ainda invocava a CLI antiga com opções que foram intencionalmente removidas. O teste foi atualizado para usar os padrões completos. CI #310 (commit `21d53127f47a6890ecad58e6ea093d74edb11e69`) está validando o ajuste; aguardar resultado final antes de marcar a alteração como aprovada.

---

## Fonte consolidada: `AUDIT_MULTI_GENERATION_REGRESSION_2026-12-03.md`

# Auditoria de regressão multi-geração

**Data:** 2026-12-03
**Branch:** `main`
**Escopo:** execução real do ciclo evolutivo entre gerações 0, 1 e 2.

## Estado de base

- CI #267 aprovou a suíte Python e compilou/publicou o APK debug.
- A correção Android desse CI removeu os ABI splits redundantes, preservando `ndk.abiFilters` exigido pelo Chaquopy.
- A aprovação do CI confirma compilação e testes existentes, mas não prova por si só que descendentes executem corretamente em ciclos sucessivos.

## Regressão adicionada

Arquivo: `tests/test_multi_generation_progression.py`

O teste usa o mapa de referência A→B, uma população pequena e política de vida curta para executar o ciclo completo:

1. Executa a geração 0 pelo `EvolutionCoordinator.run_generation`.
2. Confirma que a população descendente é geração 1, preserva o tamanho e registra ascendência.
3. Executa a geração 1 pelo mesmo caminho de produção.
4. Confirma que os indivíduos da geração 1 avançaram até o limite de vida configurado, que o lote terminou e que a população seguinte é geração 2.

O teste não injeta ações de movimento, não força direção e não prescreve estratégia aos cérebros. Ele verifica que o ciclo de execução, encerramento, avaliação, reprodução e nova execução continua funcional após a geração inicial.

## Resultado

- Commit do teste: `5a49bba8998eeb12e7b0cf06d2ca954e93678068`.
- **CI #268 aprovado:** 491 testes passaram, 2 foram ignorados, 1 aviso e 9 subtestes passaram; Gradle compilou o APK debug e o artefato foi publicado. [Execução #268](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47004877833).
- O teste foi fortalecido no commit `96d42ab5a95536f87e32a1ad62fe74063531a574`: além dos ticks, exige saída neural não nula e deslocamento físico não nulo em cada descendente da amostra determinística da geração 1. **CI #269 aprovado:** 491 testes passaram, 2 foram ignorados, 1 aviso e 9 subtestes passaram; APK debug compilado e publicado. [Execução #269](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005123583).
- A terceira rodada ampliou a cobertura para executar também a geração 2 e exigir ação neural/deslocamento em todos os seus indivíduos, produzindo a geração 3. Commit `3433888aa971676ec4ae04b4bfe79d21a340edce`. **CI #270 aprovado:** 491 testes passaram, 2 foram ignorados, 1 aviso e 9 subtestes passaram; APK debug compilado e artefato publicado. [Execução #270](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940).

## Limites desta auditoria

Este teste de integração verifica avanço do ciclo de vida e execução por ticks nas gerações descendentes. Não demonstra que a rede neural aprendeu a alcançar o objetivo A→B, que a pontuação melhorou, nem que a inteligência generaliza para jogos externos. Essas são métricas e experiências separadas.

Teste físico Android, observação visual prolongada e benchmark em aparelho continuam pendentes. Nenhuma release foi preparada ou publicada.

---

## Fonte consolidada: `AUDIT_PHASE12_INDIVIDUAL_LEARNING_2026-12-04.md`

# Auditoria da Fase 12: indivíduo neural e aprendizado individual

**Data:** 2026-12-04
**Branch:** `main`
**Checkpoint:** CP-100
**Base auditada:** CP-099 / `45913671372ccfe0bfe2707bdc81acc368b9133e`

## Escopo

Confronto da Fase 12 do Roadmap com o indivíduo modular, o ciclo de episódio, a gravação de experiência, o score, os snapshots e a análise de aprendizado. Auditoria estática; nenhum teste, build, benchmark ou experimento foi executado.

## Requisitos confirmados no núcleo

- `ModularIndividual` conecta `SensorSuite`, corpo, movimento e `BrainPort`; valida as dimensões de entrada/saída e mantém observação, decisão e ação separadas.
- `EpisodeRunner.run_brain()` executa observação → decisão neural → ação → cenário/física/objetivos → consequências, sem controlador externo.
- Cada tick grava a observação usada, a ação aplicada, a posição e os eventos. `ExperienceBuffer` mantém observação, ação, recompensa incremental, próxima observação, terminalidade e contexto, validando finitude, dimensões e ordem dos ticks.
- `ScoreTracker` separa score de descoberta de métricas de conclusão, passos, distância, colisões, erros e mortes. Colisão física não é automaticamente classificada como caminho errado.
- Há produtores automáticos no episódio para entrada em nova célula, coleta de item, abertura de porta, ativação de entidade, conclusão de objetivo e solução da fase. A classificação de novidade continua delegada ao sistema de memória conectado; sem classificador, o chamador precisa informar explicitamente `is_new`.
- `report_wrong_path()` publica `path.wrong` e aplica o contrato de pontuação, mas a busca estática não encontrou chamadores no código atual. Portanto, o evento continua dependente de um produtor semântico explícito; não inferir erro a partir de colisão ou repetição.
- O episódio preserva estados inicial/final, trajetória, eventos, observações, ações e traces neurais. `IndividualSnapshot` e `FileIndividualRepository` persistem estado individual versionado; `FileBrainRepository` persiste os parâmetros do cérebro separadamente.
- `EpisodeRunner.reset()` recria o ambiente com a mesma fase/configuração e reconecta o mesmo cérebro e as políticas/memórias anexadas. A reprodutibilidade efetiva ainda depende da validação final.
- `EpisodeComparison.from_results()` compara score, conclusão, passos e distância entre dois resultados.

## Lacunas e limites reais

1. **Comparação antes/depois:** existe a estrutura de domínio `EpisodeComparison`, mas não foi encontrado fluxo integrado no laboratório para selecionar duas execuções e apresentar a comparação. A interface visual de execução individual também está explicitamente adiada para a Fase 24.
2. **Erros semânticos:** `report_wrong_path()` está disponível, porém sem chamadores identificados. Regras/entidades que realmente conheçam uma consequência semântica deverão produzir o evento; colisões isoladas não bastam.
3. **Aprendizado:** o episódio acumula experiência e consequência, mas não atualiza pesos por gradiente durante a vida. A adaptação dos parâmetros ocorre no ciclo evolutivo da Fase 14. Não chamar mera execução/movimento de aprendizagem comprovada.
4. **Descobertas:** os produtores automáticos cobrem os eventos listados acima; não representam uma classificação universal de qualquer evento do cenário. A validação e a recompensa coletiva seguem as regras da memória, inclusive confirmação independente quando aplicável.

## Decisão

O núcleo da Fase 12 está implementado. Não foi identificado defeito de produção que justifique alteração nesta auditoria. A fase permanece parcial (`[~]`) por causa do fluxo de comparação no laboratório, dos produtores semânticos de erro ainda não ligados e da visualização individual, que pertence à Fase 24. As lacunas devem ser tratadas nas frentes correspondentes sem inventar heurísticas de erro.

**Próximo submódulo:** auditoria da Fase 13, população e execução paralela.

---

## Fonte consolidada: `AUDIT_PHASE13_POPULATION_2026-12-04.md`

# Auditoria da Fase 13: população e execução paralela

**Data:** 2026-12-04
**Branch:** `main`
**Checkpoint:** CP-101
**Base:** CP-100

## Escopo

Auditoria estática da fábrica, modelo de população, runner lockstep/lote, execução cooperativa, limites de recursos, resumo de estados e integração do serviço ao vivo. Nenhum teste, build, benchmark ou experimento foi executado.

## Cobertura confirmada

- `PopulationFactory` cria dez indivíduos por padrão, com IDs de membro/cérebro distintos, seeds determinísticas por cérebro e a mesma fase/configuração de simulação para condições comparáveis.
- Cada membro possui `EpisodeRunner`, mundo, corpo, sensores, cérebro, histórico e estado de eliminação próprios.
- A fábrica verifica tamanho, seed, geração, IDs, dimensões neurais, interfaces cooperativas e atribuição de papéis.
- `PopulationRunner.step_all()` avança apenas membros ativos em ordem estável; `run_batch()` oferece execução headless sequencial ou pool de threads limitado, com encerramento do executor.
- A execução cooperativa usa duas fases: captura/decisão das observações e publicação das mensagens antes de avançar os episódios, evitando vantagem pela ordem de iteração.
- A população distingue ativo, concluído, falhou, morto, timeout e eliminado; o resumo expõe contagens e dados por membro.
- Limites de passos, tempo, memória e limite rígido opcional são aplicados no runner. Uma geração parcial não deve ser tratada como concluída pela coordenação evolutiva.
- `LiveRun` permite avanço em lotes, entrega posições/estados/pontuação e mantém o estado da geração para a interface Android. Visualização simultânea e acompanhamento visual detalhado permanecem na Fase 24.

## Lacuna corrigida

A fábrica tinha tamanho de referência 10, mas o executor A→B ainda iniciava com 5 indivíduos por padrão. Como o executor atual configura a arquitetura 2+X e a população de referência do projeto é 10, isso era uma divergência real de configuração. CP-101 ajusta o padrão e a ajuda de `--population-size` para 10; o usuário ainda pode informar outro tamanho explicitamente.

## Limites mantidos

- Execução em threads é opcional; não há alegação de ganho de desempenho sem benchmark.
- O serviço Android usa perfil de recursos com `max_workers=1` até medição em aparelho.
- Visualização simultânea/seleção visual de um indivíduo pertence à Fase 24.
- A auditoria não altera os limites de segurança nem os contratos de memória/cooperação.

## Decisão

A infraestrutura central da Fase 13 está implementada. A divergência do tamanho padrão A→B foi corrigida. A fase permanece parcial (`[~]`) até validação final e integração visual da Fase 24.

**Próximo submódulo:** auditoria da Fase 14, avaliação, seleção e evolução.

---

## Fonte consolidada: `AUDIT_PHASE14_EVOLUTION_2026-12-04.md`

# Auditoria da Fase 14: avaliação, seleção e evolução

**Data:** 2026-12-04
**Branch:** `main`
**Checkpoint:** CP-102
**Base:** CP-101

## Cobertura confirmada

- `PopulationEvaluator` calcula score, conclusão, sobrevivência, passos, tempo, distância, colisões, erros, mortes e novidade genética separadamente. O score permanece o critério primário; as demais métricas são desempates.
- A seleção preserva a fração configurada de sobreviventes e registra explicitamente eliminados, sem apagar memória coletiva.
- O elitismo copia o melhor genoma sem mutação. Os demais descendentes recebem mutação determinística de parâmetros; mutação topológica é opcional e registrada. Cruzamento permanece deliberadamente desativado.
- A preservação de diversidade escolhe um conjunto de progenitores pelo critério farthest-first entre sobreviventes.
- O coordenador integra avaliação, diversidade, estagnação, seleção, relatório, genealogia, reprodução, persistência da geração e checkpoint da próxima fronteira.
- O checkpoint é append-only, escrito atomicamente, protegido por SHA-256 e vinculado à fase/revisão. A retomada reconstrói população, cérebros, linhagem, histórico, estagnação e políticas registradas.
- O ranking não declara aprendizagem apenas por movimento. Métricas de aprendizagem e generalização permanecem separadas do score de conclusão.

## Defeitos encontrados e corrigidos

### CP-102.1 — repetições de generalização eram sobrescritas

`evaluate_generalization()` armazenava um único score por `phase_id`. Quando o mesmo membro tinha múltiplas execuções da mesma fase (por exemplo, seeds diferentes), cada resultado sobrescrevia o anterior, subcontava execuções e podia alterar o sucesso reportado.

Correção:
- Todas as execuções agora são agregadas por fase.
- `run_count`, `runs_by_phase` e `successes_by_phase` tornam a amostra explícita.
- `scores_by_phase` contém a média dos scores de cada fase.
- `success_rate` é calculada por execução; `completed_phases` conta fases em que todas as repetições foram concluídas com sucesso.
- Testes de regressão foram adicionados, mas não executados.

### CP-102.2 — limite temporal era perdido no checkpoint

`SimulationConfig` passou a suportar `max_duration_seconds` no CP-093, mas `FileGenerationCheckpointRepository` salvava somente seed, delta fixo e limite de passos. A retomada poderia, portanto, transformar um episódio com limite temporal em episódio sem esse limite.

Correção:
- O checkpoint agora persiste `max_duration_seconds`.
- Checkpoints antigos sem o campo continuam compatíveis: o default permanece `None`.
- Testes de round-trip e compatibilidade foram adicionados, mas não executados.

### CP-102.3 — metadado duplicado

Removida a chave duplicada `hard_memory_limit_bytes` do dicionário de configuração salvo pelo coordenador; o valor efetivo não muda.

## Limites e decisões preservados

- Score continua sendo o primeiro critério de ranking, conforme a regra atual do projeto.
- Curiosidade não foi transformada em recompensa bruta nem em interruptor de capacidade.
- Cruzamento não foi inventado; permanece explicitamente desativado.
- Estagnação continua observando o melhor score. Uma futura métrica composta exigirá decisão documentada e evidência controlada.
- Nenhum teste, build, benchmark ou experimento foi executado nesta etapa.

## Decisão

A infraestrutura central da Fase 14 está implementada. CP-102 corrigiu perda de amostras de generalização e perda de limite temporal na retomada. A fase permanece parcial (`[~]`) até validação final e evidência comportamental em experimentos controlados.

**Próximo submódulo:** auditoria da Fase 15, memória individual e memória coletiva.

---

## Fonte consolidada: `AUDIT_PHASE15_MEMORY_2026-12-04.md`

# Auditoria da Fase 15: memória individual e memória coletiva

**Data:** 2026-12-04
**Branch:** `main`
**Checkpoint:** CP-103
**Base:** CP-102

## Cobertura confirmada

- A memória episódica preserva resultado, score, métricas, transições, snapshots e registro do episódio. O repositório não compartilha episódios entre indivíduos: consultas são filtradas pelo próprio `individual_id`.
- A memória individual por slot separa referências herdadas, snapshots de fatos recentes do pai vivo, conhecimento local e evidências locais append-only.
- No nascimento, `load_inheritance()` carrega uma vez referências consolidadas e snapshot dos fatos ainda não consolidados do pai. Os payloads ancestrais não são copiados em massa para o banco do filho.
- Na morte/encerramento, `consolidate_and_release()` consolida fatos e evidências no banco de herança, registra um lote determinístico, limpa o slot somente depois do commit e permite recuperação de lotes confirmados após interrupção.
- A memória coletiva deduplica por fase, revisão, contexto e ID da descoberta. Candidatos não são consultáveis pelo agente; validação exige duas identidades individuais distintas com state/action/consequence próprios. Repetições do mesmo indivíduo não contam como segunda fonte.
- A primeira descoberta global validada cria uma reivindicação idempotente de +2 para a primeira evidência. O autor pode já ter morrido; a aplicação tardia é feita antes da avaliação/seleção quando ainda na geração e permanece registrada em log.
- A consulta ao agente entrega somente fatos validados no contexto exato e remove recursivamente estados sensoriais, ações, vetores, coordenadas, posições, direções e rotas.
- O chat usa TTL de duas rodadas, leitura contínua no executor A→B e arquivamento antes da expiração. O depósito e o catálogo de descobertas ficam em um arquivo auxiliar por experimento para não disputar a transação de rodada da herança/chat.
- O modo de memória do executor A→B usa dez indivíduos ativos por padrão. O gerenciador 2+X controla dois bancos centrais e X slots individuais; o executor mantém adicionalmente o banco local do experimento `collective.sqlite3`.

## Defeitos encontrados e corrigidos

### CP-103.1 — importação podia fabricar status validado

`CollectiveMemory.import_json()` confiava no status `validated` recebido no JSON. Um arquivo poderia declarar uma descoberta validada sem duas fontes individuais distintas ou com evidências sem state/action/consequence.

Correção:
- Exigir fase, descoberta e contexto não vazios.
- Validar JSON e campos de cada evidência marcada como confirmação independente.
- Exigir pelo menos dois indivíduos distintos e state/action/consequence próprios para aceitar um registro exportado como validado.
- Testes de regressão adicionados; não executados.

### CP-103.2 — importar dois candidatos não promovia a descoberta

A importação era idempotente, mas não recalculava o estado depois de juntar evidências. Dois bancos com um candidato cada podiam continuar candidatos mesmo após reunirem duas fontes independentes.

Correção:
- Após inserir evidências, recalcular as fontes independentes e promover candidato quando o limiar for alcançado.
- Criar histórico de validação e reivindicação única de +2 atribuída à primeira evidência.
- Repetir a importação não duplica recompensa nem evidência.

### CP-103.3 — promoção podia preservar payload incompleto

Um candidato inicial não elegível podia deixar um payload sem state/action/consequence. Quando evidências independentes posteriores promoviam o registro, o payload incompleto permanecia como versão consultável.

Correção:
- Na promoção, reconstruir o payload a partir da primeira evidência independente completa quando o payload original estiver incompleto.
- Teste de regressão adicionado; não executado.

## Limites e decisões preservados

- O banco auxiliar `collective.sqlite3` permanece isolado do banco de herança porque a validação coletiva escreve durante as vidas e não deve bloquear a transação por rodada da memória espacial.
- O depósito de chat é idempotente por cursor; o arquivamento periódico é mantido como recuperação adicional.
- Conhecimento espacial genérico herdado ainda não tem um sensor neural específico por tipo/contexto; os sensores contextuais existentes não recebem comandos ou coordenadas de destino.
- A validação semântica de regras não é inferida por colisões ou repetição; produtores explícitos continuam necessários para eventos não cobertos.
- Nenhum teste, build, benchmark ou experimento foi executado nesta etapa.

## Decisão

A infraestrutura principal de memória individual/coletiva está implementada. CP-103 reforçou a integridade de importação, merge e promoção de descobertas. A Fase 15 permanece parcial (`[~]`) até validação final e demonstração empírica de utilidade das heranças nas decisões e resultados dos descendentes.

**Próximo submódulo:** auditoria da Fase 16, curriculum e generalização.

---

## Fonte consolidada: `AUDIT_PHASE16_CURRICULUM_2026-12-04.md`

# Auditoria da Fase 16: curriculum e generalização

**Data:** 2026-12-04
**Branch:** `main`
**Checkpoint:** CP-104
**Base:** CP-103

## Cobertura confirmada

- Variações determinísticas preservam fase-fonte, seed, índice, dificuldade, IDs de entidades/objetivos e metadados curriculares.
- Geradores de corredor alternativo e mapas inéditos usam seeds reproduzíveis e limites geométricos; a navegabilidade real com colisores continua reservada à validação final.
- `PhaseDatasetSplitter` agrupa variantes pela fase-fonte para evitar vazamento entre treino e avaliação.
- `DifficultyScheduler` usa janelas serializáveis e limiares configuráveis.
- `CurriculumTrainingOrchestrator` troca fases entre gerações preservando pesos, IDs/linhagem e estado curricular; checkpoints de fronteira acompanham a nova fase.
- `SkillLedger` exige objetivos explicitamente declarados e concluídos; score e sobrevivência não substituem evidência de habilidade.
- Retenção e transferência são avaliadas por objetivos explícitos. A transferência aceita evidência-fonte de ancestrais diretos conforme o contrato atual.
- `OverfittingDetector` compara coortes rotuladas de treino, avaliação e mapas inéditos; coortes ausentes resultam em `None`, não zero.

## Defeitos encontrados e corrigidos

### CP-104.1 — metadados curriculares eram apagados nas variações

`PhaseVariationGenerator` substituía todo o objeto `metadata["curriculum"]` ao adicionar proveniência. Isso descartava definições de habilidades, coorte e origem de transferência.

Correção: mesclar proveniência nova com os metadados curriculares existentes; rejeitar um objeto de curriculum malformado em vez de apagá-lo.

### CP-104.2 — retenção misturava indivíduos e não acompanhava gerações

- A chave de avaliações concluídas não incluía o indivíduo demonstrador; uma avaliação podia suprimir a agenda de outro membro.
- O orquestrador combinava cada habilidade vencida com todos os membros, cruzando habilidades entre indivíduos.
- Como a reprodução cria novos IDs por geração, a agenda baseada apenas no ID antigo não alcançava os descendentes que herdaram o cérebro.

Correção:
- A agenda mantém a identidade de origem e o indivíduo avaliado separadamente.
- O orquestrador usa o grafo de genealogia para encontrar descendentes atuais do demonstrador e envia somente a habilidade correspondente a cada descendente.
- Uma avaliação concluída marca a demonstração de origem como avaliada; descendentes diferentes podem ser medidos na mesma reintrodução.
- Estado serializado valida flags booleanas e identidades/gerações.

### CP-104.3 — checkpoint final perdia estado curricular

O coordenador salvava a próxima geração antes de o orquestrador anexar ledger de habilidades, retenção, transferência, coortes e scheduler. Na última geração não havia troca de fase e, portanto, faltava o checkpoint curricular adicional.

Correção: salvar um checkpoint curricular final após o loop, contendo metadados e fase efetivos da população final.

### CP-104.4 — identidade duplicada podia atravessar o split

O splitter agrupava pela fase-fonte, mas não rejeitava o mesmo `phase_id` associado a fontes diferentes nem a mesma identidade fase/revisão repetida.

Correção: validar consistência de origem por ID e rejeitar duplicatas de fase/revisão.

## Limites e decisões preservados

- Retenção mede se descendentes atuais ainda demonstram a habilidade herdada após o intervalo; não é tratada como persistência do mesmo indivíduo biológico.
- Transferência continua exigindo demonstração explícita na origem e objetivos-alvo concluídos; compatibilidade sensório-motora não prova transferência de pesos.
- Mapas inéditos ainda partem de uma fase-fonte; topologias arbitrárias e novas mecânicas não são geradas por este módulo.
- Diferenças entre coortes são indicadores, não prova causal isolada.
- Testes de regressão adicionados, não executados. Nenhum build, benchmark ou experimento foi executado.

## Decisão

A infraestrutura central da Fase 16 está conectada. CP-104 corrigiu perda de metadados, atribuição/linhagem de retenção, persistência do estado curricular final e consistência do split. A fase permanece parcial (`[~]`) até validação de navegabilidade física e experimentos controlados de retenção, transferência e generalização.

**Próximo submódulo:** auditoria da Fase 17, desafios avançados e interações.

---

## Fonte consolidada: `AUDIT_PHASE17_ADVANCED_CHALLENGES_2026-12-04.md`

# Auditoria da Fase 17: desafios avançados e interações

**Data:** 2026-12-04
**Branch:** `main`
**Checkpoint:** CP-105
**Base:** CP-104

## Cobertura confirmada

- `PhaseLoader` monta componentes de armadilhas/zonas, portas, chaves, teletransportadores, caixas e inimigos a partir do documento de fase.
- `ScenarioSystem` executa comportamentos, regras, carregamento, armadilhas e teletransporte em uma ordem estável.
- Armadilhas suportam contato, proximidade e temporização, com dano, estado de saúde e eventos de consequência. O contrato documentado é: contato/proximidade rearmam quando a zona fica vazia; armadilhas temporizadas são de disparo único nesta versão.
- Obstáculos móveis e inimigos em patrulha usam rotas; `loop=True` retorna ao primeiro ponto. Inimigos também têm perseguição por alcance/FOV e guarda com retorno ao raio protegido.
- Teletransportadores validam referências para outro pad, aplicam cooldown, desarmam o par e rearmam quando todos os agentes saem das zonas. Pads perigosos emitem evento de morte.
- Inventário de chaves e portas condicionais são ligados por `key_id`; a validação exige chave correspondente.
- `CarrySystem` implementa pegar, seguir o portador, soltar e empurrar com limites de proximidade/impulso. Regras de cenário podem executar pickup, drop, push e neutralização.
- `ObjectiveGraph` e `ObjectiveSystem` suportam reach, collect, activate, survive, eliminate, avoid e transport, além de pré/pós-condições, pré-requisitos, grupos all/any e detecção de ciclos na validação da fase.
- Snapshots do indivíduo preservam estado de saúde/inventário; mapas de referência incluem exploração/retorno e enigma composto.

## Teste adicionado

`tests/test_timed_trap_lifecycle.py` registra o contrato intencional das armadilhas temporizadas: acumular tempo enquanto ocupadas, disparar ao atingir o atraso e não disparar novamente após saída/reentrada. O teste não foi executado nesta etapa.

## Limites e lacunas

1. A saída neural não possui comando dedicado para pegar/soltar/empurrar. Essas interações ainda dependem de regras da fase ou coleta automática configurada.
2. A perseguição não modela oclusão por paredes; patrulha e guarda usam comportamento cinemático, não planejamento de rota com obstáculos.
3. A neutralização é uma ação de regra, não um sistema de combate.
4. Transporte e enigmas dependem de objetivos/regras declarados explicitamente.
5. A navegabilidade física e a combinação das habilidades antigas nos mapas compostos de referência não foram executadas. A existência dos mapas e do código não prova que o agente os resolve.

## Decisão

A infraestrutura de cenário e interação da Fase 17 está implementada, com cobertura estática dos contratos acima. Nenhum defeito de produção foi confirmado nesta auditoria; não foi alterada a semântica documentada de armadilhas temporizadas de disparo único. A fase permanece parcial (`[~]`) até validar fisicamente a navegação, executar os mapas compostos e demonstrar a combinação de habilidades sem estratégias injetadas.

**Próximo submódulo:** auditoria da Fase 18, editor avançado e experiência de criação.

---

## Fonte consolidada: `AUDIT_PHASE18_ALIGNMENT_DISTRIBUTION_2026-12-04.md`

# CP-107: alinhamento e distribuição no editor

**Data:** 2026-12-04
**Branch:** `main`
**Base:** CP-106

## Implementação

- `EditorDraft.alignBlocks()` alinha dois ou mais blocos por esquerda, centro X, direita, topo, centro Y ou base, usando as caixas físicas e rotações reais.
- `EditorDraft.distributeBlocks()` distribui três ou mais blocos horizontal ou verticalmente, preservando os limites externos e espaçando uniformemente os intervalos.
- Ambas as operações respeitam visibilidade/bloqueio de camadas, limites da grade, pontos A/B e colisões entre blocos/elementos não selecionados. Em caso de conflito, o rascunho original é preservado.
- O inspetor exibe os comandos apenas em seleção múltipla; distribuição exige pelo menos três blocos.
- Removido argumento nomeado duplicado `targetEntityId` no `GridBlock.copy()` do inspetor, evitando chamada duplicada na construção do bloco.

## Cobertura adicionada

- Testes JUnit para alinhamento, rejeição de sobreposição, distribuição uniforme e mínimo de itens.
- Contrato Python para presença dos controles e ligação aos métodos.
- Nenhum teste ou build foi executado nesta etapa.

## Limites

- As operações de grupo ainda são baseadas na seleção transitória. Grupos persistentes e prefabs reutilizáveis ainda precisam ser modelados.
- Alinhamento/distribuição ainda não têm ferramenta visual de guias/snap; as operações são comandos explícitos do inspetor.

**Próximo submódulo:** grupos persistentes e prefabs/modelos reutilizáveis.

---

## Fonte consolidada: `AUDIT_PHASE18_EDITOR_2026-12-04.md`

# Auditoria inicial da Fase 18: editor avançado e experiência de criação

**Data:** 2026-12-04
**Branch:** `main`
**Checkpoint:** CP-106
**Base:** CP-105

## Escopo

Inspeção do editor Android `PhaseEditorScreen` e do modelo imutável `EditorDraft`, com foco no primeiro requisito da Fase 18: hierarquia/lista de entidades.

## Implementação CP-106

- Adicionada a faixa horizontal **Hierarquia de entidades**, com uma entrada para cada bloco da fase e índice/tipo visíveis.
- Selecionar uma entrada ativa a ferramenta Selecionar, destaca o bloco no canvas e carrega seus valores no inspetor de propriedades.
- Itens de camadas ocultas ou bloqueadas aparecem indisponíveis para seleção, respeitando as regras já existentes do rascunho.
- Adicionado contrato automatizado em `tests/test_android_ui_contract.py`; não executado nesta etapa.

## Capacidades existentes confirmadas

O editor já contém canvas com zoom/pan, seleção de blocos/células, movimentação, rotação, duplicação, clipboard, undo/redo, camadas com visibilidade/bloqueio, paleta sobre o canvas, catálogo declarativo e painel de propriedades para os elementos atualmente suportados.

## Lacunas da Fase 18

- Hierarquia ainda é uma lista plana de blocos; não há árvore de parentesco/grupos.
- Painel de camadas existe, mas ainda não é um painel de composição/reordenação avançada.
- Alinhamento/distribuição, grupos/prefabs e duplicação/rotação de grupos ainda não foram encontrados.
- Desenho dedicado de caminhos/paredes, edição visual de sensores/áreas de percepção e editor visual de gatilhos/conexões ainda não foram encontrados.
- Ferramenta de teste da fase dentro do editor, com pausa/reinício/inspeção de entidades, permanece pendente.
- Ajuda contextual e integração visual de algumas operações permanecem pendentes.

## Decisão

CP-106 entrega o primeiro incremento da Fase 18: lista de entidades selecionável e conectada ao inspetor. Não altera o formato persistido da fase nem o runtime. A Fase 18 permanece parcial (`[~]`) e continuará pelos requisitos seguintes, sem declarar concluído o editor.

**Próximo submódulo:** auditoria/implementação de alinhamento, distribuição e operações de grupo no editor.

---

## Fonte consolidada: `AUDIT_PHASE18_EVENT_RULE_EDITOR_2026-12-04.md`

# CP-114: editor visual de gatilhos e conexões entre eventos

**Data:** 2026-12-04
**Branch:** `main`
**Base:** CP-113

## Implementação

- Adicionados modelos Kotlin para condições, ações e regras de cenário, com serialização/deserialização no rascunho do editor.
- O inspetor oferece **Gatilhos e conexões** para cada entidade.
- O construtor visual cria/edita/remove regras com condições de proximidade, posse de item e recebimento de evento.
- Ações disponíveis: mudar estado, emitir evento, abrir/fechar porta, ativar/desativar entidade, coletar, soltar, empurrar e neutralizar.
- Regras preservam ações adicionais e payload JSON existentes ao editar a primeira ação.
- `grid_phase.py` agora propaga `properties.rules` para todos os tipos de entidade, inclusive parede/obstáculo/plataforma.
- O canvas desenha conexões tracejadas quando o nome de evento emitido por uma entidade corresponde a uma condição de evento de outra entidade; origem explícita é respeitada.
- A validação final continua usando `PhaseValidator`, que verifica condições, ações e referências de entidade.

## Cobertura adicionada

- Teste JUnit para round-trip de regras, múltiplas ações e payload JSON.
- Teste Python para preservação de regras em entidade genérica de grade.
- Contrato Python para construtor visual e conexões no canvas.
- Nenhum teste/build executado.

## Limites

- O construtor edita uma ação principal por vez; ações adicionais existentes são preservadas, mas não editadas individualmente.
- O grafo de eventos é representado por conexões tracejadas no canvas, sem layout automático, nós arrastáveis ou análise de ciclos.
- Referências inválidas são reportadas pela validação da fase ao salvar; não há resolução automática de IDs após exclusão/reordenação de entidades.

**Próximo submódulo:** ferramenta de teste da fase dentro do editor, com pausa, reinício e inspeção.

---

## Fonte consolidada: `AUDIT_PHASE18_GROUPS_2026-12-04.md`

# CP-108/109: grupos persistentes e rotação de grupos

**Data:** 2026-12-04
**Branch:** `main`
**Base:** CP-107

## Implementação

- `GridBlock.groupId` mantém a identidade do grupo no rascunho Android.
- A lista de entidades e o toque no canvas selecionam todos os membros visíveis/editáveis do mesmo grupo.
- `groupBlocks()` cria um identificador persistente; `ungroupBlocks()` remove a associação dos selecionados.
- A duplicação de um conjunto gera IDs novos para os grupos copiados, preservando a associação interna sem fundir cópia e original.
- `EditorDraft.toParams()/fromParams()` preservam `group_id`.
- `grid_phase.py` valida o identificador, mantém-no no rascunho canônico `metadata.grid_editor` e associa `PhaseEntity.group_id`; o codec de fase já serializa/restaura esse campo.
- `rotateBlocks()` gira uma seleção de dois ou mais blocos em 90 graus ao redor do centro do conjunto, recalculando âncoras/offsets e validando colisões, grade e A/B.
- A interface expõe Agrupar, Desagrupar e Girar grupo 90°.

## Cobertura adicionada

- Testes JUnit para criação/remoção de grupos, duplicação com identidade independente, round-trip e rotação.
- Testes Python para persistência em entidades e metadados, além de rejeição de IDs inválidos.
- Contratos Python para os controles Android.
- Nenhum teste/build foi executado nesta etapa.

## Limites

- Grupos são identidades planas; não há hierarquia de grupos aninhados.
- Prefabs/modelos reutilizáveis ainda não estão implementados. O próximo incremento será salvar e inserir modelos reutilizáveis a partir de grupos.
- O modelo de grupo é visual/editorial; não altera física, regras ou comportamento do runtime.

**Próximo submódulo:** biblioteca de prefabs/modelos reutilizáveis.

---

## Fonte consolidada: `AUDIT_PHASE18_HIERARCHY_LAYERS_2026-12-04.md`

# CP-116: hierarquia de entidades, camadas e referências

**Data:** 2026-12-04
**Branch:** `main`
**Base:** CP-115

## Implementação

- A lista plana foi substituída por árvore expansível: blocos sem grupo no nível raiz; grupos como nós com filhos; seleção de grupo em unidade.
- Camadas podem ser reordenadas sem mover blocos no espaço; a camada Principal permanece no topo.
- Exclusão de camada exige confirmação e move os blocos para Principal; a Principal não pode ser removida.
- Exclusão de blocos remapeia IDs de referências ainda válidas para os novos índices.
- Referências a entidades removidas são substituídas por sentinelas `__missing__:` em vez de apontarem silenciosamente para outro bloco.
- O inspetor da hierarquia mostra alerta e contagem de referências quebradas, incluindo pares de teletransportadores incompletos.
- O validador final da fase continua sendo a autoridade para rejeitar referências inválidas.

## Cobertura adicionada

- Testes JUnit para remapeamento de referências, marcação de alvos removidos, pares de teletransportadores incompletos e operações de camada.
- Contrato Python para árvore, reordenação, exclusão e avisos.
- Nenhum teste/build executado.

## Limites

- A hierarquia agrupa por `group_id`; ainda não há subgrupos arbitrários/aninhados.
- A exclusão de camada move os blocos para Principal; não há diálogo de escolha de destino.
- IDs de entidades continuam sendo derivados da ordem atual do bloco; exclusões são remapeadas, mas importações externas com referências inválidas continuam exigindo correção explícita.
- A camada Principal não pode ser reordenada nem excluída.

**Próximo submódulo:** ajuda contextual, documentação navegável e revisão final da Fase 18.

---

## Fonte consolidada: `AUDIT_PHASE18_PATH_DRAWING_2026-12-04.md`

# CP-111: desenho contínuo de caminhos

**Data:** 2026-12-04
**Branch:** `main`
**Base:** CP-110

## Implementação

- `EditorDraft.addPathSegment(from, to, thickness)` cria um segmento contínuo entre os centros de duas células.
- Comprimento, ângulo e offsets são calculados a partir dos pontos; o caminho pode ser horizontal, vertical ou diagonal.
- A operação valida espessura, limites físicos, A/B, colisões, camada ativa e limite de blocos.
- A ferramenta Caminho usa toque para criar um segmento curto e arraste para criar o segmento reto entre células.
- A espessura fica configurável antes do desenho. A ferramenta Parede já desenha retângulos por arraste.

## Cobertura adicionada

- Testes JUnit para segmentos horizontais, diagonais, limites e sobreposição.
- Contrato Python para ligação entre gesto de desenho e método do rascunho.
- Nenhum teste/build executado.

## Limites

- O desenho cria segmentos retos independentes; não há ferramenta de curva livre, polilinha contínua com múltiplos vértices em um único gesto ou união automática de segmentos.
- A edição visual de rotas de patrulha e sensores/áreas de percepção permanece pendente.

**Próximo submódulo:** edição visual de rotas de patrulha.

---

## Fonte consolidada: `AUDIT_PHASE18_PLAYTEST_2026-12-04.md`

# CP-115: playtest manual dentro do editor

**Data:** 2026-12-04
**Branch:** `main`
**Base:** CP-114

## Implementação

- O botão **Testar fase** inicia uma sessão temporária a partir do rascunho atual, sem salvar nem alterar o documento do projeto.
- O núcleo usa `PhaseLoader`, `ManualPhaseSession`, `PhysicsSystem`, `ScenarioSystem` e `ObjectiveSystem`.
- API: `phases.test.start/move/step/restart/inspect/stop`.
- A tela Android mostra grade e entidades com geometria de colisores, tick, estado da fase e objetivos.
- Controles: executar/pausar, um tick, reiniciar, deslocamento manual em passos de 0,25 unidade, inspeção de entidades e retorno ao editor.
- A inspeção inclui ID/tipo, posição, rotação, estado de cenário, componentes e dimensões/radius do colisor.

## Cobertura adicionada

- Testes Python para ciclo completo da sessão, movimento, step, inspeção, restart, stop e limites.
- Contrato Android para entrada, pausa, reinício e inspeção.
- Nenhum teste/build executado.

## Limites

- O modo Executar avança física/cenário/objetivos, mas não injeta movimento autônomo no agente.
- Controle manual é por deslocamento discreto, não joystick contínuo.
- A sessão é volátil e não persiste; alterações de teste não retornam ao rascunho.
- Inspeção é somente leitura; não há edição de componentes em runtime.

**Próximo submódulo:** hierarquia em árvore, reorganização de camadas e referências após exclusão.

---

## Fonte consolidada: `AUDIT_PHASE18_PREFABS_2026-12-04.md`

# CP-110: biblioteca de prefabs reutilizáveis

**Data:** 2026-12-04
**Branch:** `main`
**Base:** CP-108/109

## Implementação

- Criado `FilePrefabRepository`, persistindo modelos versionados em `<project_root>/prefabs/<slug>.json`.
- Adicionadas operações de núcleo `prefabs.list/get/save/delete`, incluídas automaticamente em `api.info`.
- A validação geométrica acontece na camada de serviço com os validadores de bloco/colisão do editor; a persistência não depende do módulo de serviço.
- O Android oferece salvar seleção como modelo, abrir a biblioteca, inserir por toque na âncora da grade e excluir com confirmação.
- A inserção usa a camada ativa do destino, preserva propriedades/rotação/offsets, remapeia IDs de grupos e pares de teletransportadores e aplica validação de colisões/limites/A-B.
- Ao salvar, vínculos diretos de teletransportadores são convertidos em `pair_id`; o par precisa estar completo na seleção. Referências externas são recusadas.
- `prefabs/` já é incluída no backup e no NLGBundle.

## Cobertura adicionada

- Testes Python para ciclo de vida do repositório, duplicatas, IDs inseguros, sobreposição, pares de teletransportadores e preservação de grupos.
- Testes JUnit para inserção por âncora, IDs de grupo/par independentes e rejeição de par incompleto.
- Contrato Python para os controles e fluxo de inserção Android.
- Nenhum teste, build ou execução em aparelho foi realizada nesta etapa.

## Limites

- Prefabs preservam dimensões e offsets originais; não há escala automática ao inserir.
- Inserção é feita na camada ativa do destino; não recria a estrutura de camadas da origem.
- Referências externas e vínculos de teletransporte fora da seleção não são aceitos.
- O formato do prefab está na versão 1; migração de schema será adicionada quando houver alteração incompatível.

**Próximo submódulo:** desenho dedicado de caminhos/paredes e edição visual de sensores/áreas de percepção.

---

## Fonte consolidada: `AUDIT_PHASE18_ROUTE_EDITOR_2026-12-04.md`

# CP-112: edição visual de rotas de patrulha

**Data:** 2026-12-04
**Branch:** `main`
**Base:** CP-111

## Implementação

- Adicionado modo de edição visual de rota para obstáculos móveis e inimigos.
- O editor inicia a edição a partir do bloco selecionado e carrega os pontos existentes.
- Toques na grade acrescentam pontos em ordem; o canvas desenha a prévia em tempo real, com linhas e marcadores.
- Controles permitem desfazer o último ponto, limpar a lista, cancelar ou aplicar.
- A aplicação usa `EditorDraft.updateBlock()`, preservando o contrato de no mínimo dois pontos distintos para obstáculos móveis e inimigos em patrulha.
- A ferramenta de rota é contextual e não aparece como ferramenta autônoma na paleta; ela é iniciada no inspetor do bloco.

## Cobertura adicionada

- Testes JUnit para rota de obstáculo móvel, rota de patrulha com pontos distintos e recusa de pontos fora da grade.
- Contrato Python para modo, prévia e aplicação no canvas.
- Nenhum teste/build executado.

## Limites

- A edição é por sequência de toques; ainda não é possível arrastar/reordenar marcadores existentes diretamente.
- A rota é validada por limites e regras do bloco, mas não faz roteamento automático ao redor de paredes/obstáculos.
- O comportamento físico da patrulha ainda precisa ser validado em execução.

**Próximo submódulo:** edição visual de sensores e áreas de percepção.

---

## Fonte consolidada: `AUDIT_PHASE18_SENSOR_EDITOR_2026-12-04.md`

# CP-113: edição visual de sensores e áreas de percepção

**Data:** 2026-12-04
**Branch:** `main`
**Base:** CP-112

## Implementação

- Inimigos selecionados oferecem **Editar sensor visualmente**.
- O canvas mostra raio de detecção e cone de campo de visão orientado pela rotação do inimigo.
- O modo **Raio** permite arrastar no mapa para ajustar a distância de detecção; **Campo de visão** ajusta o ângulo do cone.
- A prévia atualiza em tempo real. Aplicar persiste `detection_range` e `fov_degrees` via `EditorDraft.updateBlock()`; cancelar descarta os valores provisórios.
- A ferramenta Sensor é contextual e não aparece na paleta geral.

## Cobertura adicionada

- Testes JUnit para atualização e limites de raio/FOV.
- Contrato Python para controles, prévia de canvas e persistência.
- Nenhum teste/build executado.

## Limites

- Edição visual está implementada para sensores de inimigos; sensores de outros tipos de entidade e gatilhos de zona serão tratados no submódulo de eventos.
- O raio/FOV não faz teste de oclusão ou previsão de visibilidade através de paredes.
- A rotação do inimigo define a direção central do cone; o usuário ajusta o ângulo, não a orientação do corpo, neste modo.

**Próximo submódulo:** editor visual de gatilhos e conexões entre eventos.

---

## Fonte consolidada: `AUDIT_TEST_SKIPS_WARNING_2026-12-03.md`

# Auditoria: remoção dos skips e do warning de pytest

**Data:** 2026-12-03
**Branch:** `main`
**Commit validado:** `a1794c774acf3fb4f5ecac74b7a77f52aa87b7d2`
**CI final:** [#279](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47010056189)

## Objetivo

Investigar os dois testes ignorados e o warning recorrente da suíte Python, corrigindo as causas sem apagar cobertura, mascarar avisos ou confundir simulação multiplataforma com validação física Android.

## Achado 1: dois testes ignorados

O workflow executa em `ubuntu-24.04`. A opção `-rs` no pytest (introduzida no commit `296e9c50f4df345198a536b22d1149bc9c688bb9`, CI #277) revelou as duas razões:

- `tests/test_hard_memory_limit.py:53`: `RLIMIT_AS é aplicado somente no Android`.
- `tests/test_hard_memory_limit.py:62`: `RLIMIT_AS é aplicado somente no Android`.

Ambos estavam sob `@unittest.skipUnless(sys.platform == "android", ...)`. A cobertura era útil, mas não executava no runner Linux.

### Correção

Os dois casos foram convertidos em testes multiplataforma. O arquivo agora injeta um módulo `resource` simulado em `sys.modules`, força `sys.platform` para `android` apenas no escopo do teste e substitui a leitura de memória virtual por um valor controlado.

A cobertura exercita:

1. aplicação do limite `RLIMIT_AS` e alteração do limite soft;
2. preservação do limite hard;
3. restauração dos valores anteriores ao sair do context manager;
4. rejeição de um limite inferior à memória virtual atual.

O fixture simulado foi corrigido após a primeira execução revelar argumentos obrigatórios sem valores padrão. A falha ficou registrada no CI #278; o commit seguinte corrigiu o fixture e o CI #279 aprovou.

**Limite:** esses testes exercitam o contrato Python e o fluxo de chamadas da API simulada. Não provam que um kernel Android real aceitará o limite, nem que o processo terá o comportamento esperado sob pressão de memória. Teste em aparelho/Termux continua pendente.

## Achado 2: warning de ZIP duplicado

O teste `tests/test_project_integrity.py::ProjectIntegrityTests::test_backup_detects_tampered_archive_payload` cria intencionalmente uma segunda entrada `knowledge/facts.json` no ZIP para simular adulteração. A biblioteca `zipfile` emite `UserWarning` ao escrever o nome duplicado.

### Correção

A escrita foi envolvida por `self.assertWarnsRegex(UserWarning, "Duplicate name")`. O teste continua exigindo que a biblioteca emita o aviso esperado, mas o warning é capturado e validado no próprio teste. Não foi usado filtro global, supressão genérica ou remoção da condição de adulteração.

O CI #276 confirmou que o warning não aparece mais como warning não tratado do pytest.

## Evidência de CI

| Execução | Resultado | Significado |
|---|---|---|
| [#276](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47009667561) | Sucesso, 493 pass, 2 skipped | Warning ZIP capturado; ainda não exibia razões dos skips |
| [#277](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47009678345) | Sucesso, 493 pass, 2 skipped | `-rs` identificou os dois skips Android-only |
| [#278](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47009969386) | Falha, 1 failed, 494 passed | Erro no fixture novo: faltavam valores padrão de `soft` e `hard` |
| [#279](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47010056189) | **Sucesso, 495 passed, 0 skipped, 0 pytest warnings, 9 subtests** | Correção final validada; APK debug compilado e publicado |

## Conclusão

Os dois skips foram removidos por substituição de testes condicionados à plataforma por testes simulados que executam no CI. O warning de ZIP permanece como comportamento intencional testado, mas deixa de poluir o resumo de warnings do pytest. A suíte final passou integralmente no CI #279.

Os logs ainda podem conter avisos de depreciação de versões de GitHub Actions/Node.js. Eles são avisos da infraestrutura do workflow, não warnings do pytest, e não impediram a execução de passar.

## Próximos passos

- Manter a simulação no CI para regressão multiplataforma.
- Acrescentar validação Android real quando houver testes instrumentados ou aparelho/Termux disponível.
- Separar warnings da suíte Python de avisos de manutenção do runner/actions ao auditar futuras execuções.

---

## Fonte consolidada: `MEMORY_ARCHITECTURE_AUDIT.md`

# Auditoria da arquitetura de memória e da multiplicação de evidências

**Data de abertura:** 2026-12-04
**Branch auditada:** `main`
**Status:** investigação em andamento
**Escopo desta etapa:** leitura estática do código e da documentação; nenhuma alteração no motor de memória, nos bancos de dados ou nos experimentos.
**Objetivo:** rastrear a origem, a identidade, a interpretação, a consolidação e a eventual multiplicação de evidências semânticas.

> Este documento registra o que foi observado até agora. Fatos confirmados, hipóteses e perguntas em aberto são separados deliberadamente. A existência de um teste não significa que ele tenha sido executado, e a presença de muitos registros não prova, por si só, duplicação.

## 1. Pergunta central

Durante a inspeção de um banco de experimento foram observadas quantidades muito altas de evidências semânticas, incluindo aproximadamente **1.033.678 registros do tipo `semantic-relation`** no levantamento relatado durante a investigação. Também foram observados aproximadamente **11.521 registros** em algumas categorias de conhecimento, como `spatial-cell`, `semantic-relation` e `discovery`.

A pergunta é: **em que etapa essas evidências são criadas e por que o volume pode crescer tanto?**

A investigação precisa distinguir pelo menos quatro fenômenos:

1. várias interpretações locais da mesma mensagem por receptores diferentes;
2. evidências realmente independentes, produzidas por observações diferentes;
3. múltiplas representações do mesmo fato em tabelas ou camadas diferentes;
4. duplicação introduzida por exportação, consolidação, herança, recuperação ou reprocessamento.

Esses fenômenos podem produzir contagens altas, mas não têm o mesmo significado nem exigem a mesma correção.

## 2. Princípios que orientam a auditoria

A análise respeita os princípios já descritos na documentação do projeto:

- **Memória individual e memória coletiva têm responsabilidades distintas.** A memória individual registra experiência e interpretação próprias; a memória coletiva conserva conhecimento e evidências com procedência.
- **Receber não é descobrir.** Receber, retransmitir ou herdar uma mensagem não deve ser contado como uma nova observação independente do fato original.
- **A identidade da origem deve sobreviver à propagação.** A consolidação precisa reconhecer que interpretações de receptores diferentes podem apontar para a mesma mensagem de origem.
- **Evidências independentes devem continuar distintas.** Mensagens ou observações realmente diferentes não podem ser fundidas apenas por tratarem do mesmo assunto.
- **Histórico útil não deve ser apagado para reduzir números.** A auditoria deve corrigir identidade, elegibilidade e agregação, não eliminar evidências válidas sem critério.
- **Diagnóstico antes de implementação.** Nenhuma mudança no código ou nos bancos é autorizada por este documento.

Referências de arquitetura:
- [Memória individual e coletiva](ENGINE.md)
- [Arquitetura de memória populacional 2+X](ENGINE.md)

## 3. Modelo de dados relevante

A documentação atual da arquitetura 2+X descreve os seguintes componentes:

### 3.1 Bancos individuais

Cada indivíduo possui um banco SQLite próprio, que reúne, entre outras, as tabelas:

- `local_knowledge` e `local_evidence`;
- `semantic_contexts` e `semantic_evidence`;
- `learned_skills`;
- `interpreted_semantic_evidence`.

As interpretações de mensagens recebidas podem, portanto, existir localmente em bancos de receptores diferentes.

### 3.2 Banco central de herança

O banco `heritage.sqlite3` contém, entre outras:

- `knowledge_records`: identidade canônica e payload consolidado;
- `knowledge_evidence`: evidências com procedência;
- `individual_knowledge_refs`: referências dos indivíduos a registros canônicos;
- `consolidation_batches`: protocolo de consolidação e recuperação.

Essa separação é importante: uma linha em uma tabela individual de interpretação não é automaticamente equivalente a uma linha canônica em `knowledge_evidence`.

### 3.3 Banco de chat e banco auxiliar do experimento

A arquitetura documentada também separa o chat compartilhado (`chat.sqlite3`) e o banco auxiliar isolado do experimento (`collective.sqlite3`). Eles têm finalidades próprias e não devem ser confundidos com o banco central de herança.

**Observação:** a descrição acima vem da documentação da branch `main`. Ainda é necessário verificar se o banco analisado no experimento foi produzido exatamente por essa versão e por esses caminhos de execução.

## 4. Descobertas confirmadas até 2026-12-04

### AUD-01 — O teste de identidade MEM-01 existe na branch main

Arquivo: [`tests/test_semantic_message_evidence_identity.py`](../tests/test_semantic_message_evidence_identity.py)

O teste simula dois receptores interpretando a mesma mensagem e verifica a consolidação como uma única evidência de origem na herança.

**O que isso sustenta:** existe uma proteção testada em código-fonte para evitar que receptores diferentes sejam tratados como autores de evidências independentes quando interpretam a mesma mensagem original.

**Limite:** a auditoria confirmou a existência do arquivo no GitHub. Não confirmou, nesta etapa, a execução do teste nem seu resultado. A cópia local do usuário não continha o arquivo no momento da comparação relatada, o que exige verificar divergência de checkout/commit.

### AUD-02 — A identidade da evidência recebida não inclui o receptor

Em `population_memory.py`, o caminho de consolidação constrói a identidade da mensagem de origem com os campos do remetente, episódio de origem e identificador da mensagem:

```python
source_message_id = (
    f"collective-message:{source['sender_id']}:"
    f"{source['episode_id']}:{source['message_id']}"
)
```

O identificador do receptor não compõe essa identidade.

**Interpretação:** dois receptores que interpretam a mesma mensagem podem gravar interpretações locais distintas, mas essas interpretações devem convergir para a mesma identidade de origem quando forem consolidadas.

Também foi localizado tratamento de hash e inserção idempotente com `INSERT OR IGNORE` no caminho examinado.

**Limite:** isso demonstra a intenção e a implementação desse caminho específico. Ainda é necessário rastrear todos os produtores e consumidores das tabelas relacionadas para concluir que não existe outro caminho de duplicação.

### AUD-03 — Há um caminho semântico de ingestão com lista explícita de tipos aceitos

Em `episode.py`, aproximadamente na região das linhas 1460–1610 da versão examinada, o filtro do caminho específico de ingestão semântica inclui:

- `green-discovery`;
- `interaction-result`;
- `object-property`;
- `npc-dialogue`;
- `experience-note`.

O tipo `world-fact` não aparece nessa lista específica.

**Conclusão limitada:** não se deve atribuir automaticamente o volume elevado de evidências semânticas à retransmissão de mensagens `world-fact) por esse caminho de ingestão.

### AUD-04 — world-fact existe em outros caminhos do sistema

A ausência de `world-fact` no filtro específico acima não significa que esse tipo inexista no projeto. Foram encontrados usos de `world-fact` em outros trechos de `episode.py`, inclusive no fluxo de publicação/tratamento de mensagens coletivas.

Na versão examinada, `semantic_knowledge.py` também não apresenta tratamento específico para `world-fact` no método `interpret()`.

**Conclusão limitada:** há uma diferença entre publicação/armazenamento coletivo e ingestão semântica por `interpret()`. A auditoria deve manter esses caminhos separados.

### AUD-05 — A documentação descreve a consolidação por identidade de origem

`docs/ENGINE.md` documenta que:

- a mensagem publicada possui uma identidade única de origem;
- receptores podem manter interpretações locais;
- a consolidação preserva a identidade da mensagem original;
- o receptor não deve ser contado como novo autor;
- consolidações posteriores da mesma mensagem não devem aumentar a contagem de evidências.

Essa descrição é coerente com o teste MEM-01 e com o trecho de construção de `source_message_id` examinado.

**Limite:** documentação e código de um caminho não substituem a auditoria de todos os caminhos de gravação, migração, consolidação e recuperação.

## 5. Hipóteses ainda não confirmadas

As hipóteses abaixo orientam os próximos passos. Nenhuma deve ser tratada como causa raiz antes da coleta de evidências.

### HIP-01 — Multiplicação antes da consolidação

O volume pode estar sendo criado durante a interpretação local, antes de chegar ao banco central de herança. Para verificar, será necessário comparar a contagem e a identidade de registros em `interpreted_semantic_evidence` com as tabelas de evidência local e central.

### HIP-02 — Múltiplas representações do mesmo evento

Um mesmo evento pode ser representado em mais de uma camada (interpretação, evidência semântica, relação semântica e evidência canônica). Isso pode ser intencional, mas precisa haver uma relação de identidade/procedência que impeça contagem indevida como observações independentes.

### HIP-03 — Reprocessamento ou recuperação

Exportação, consolidação em lotes, recuperação de lotes pendentes, importação ou herança podem reprocessar dados. Os mecanismos idempotentes precisam ser examinados em conjunto, incluindo chaves, hashes, cursores e limites transacionais.

### HIP-04 — Diferença de versão entre experimento e main atual

O banco do experimento pode ter sido criado por um commit anterior ou por um caminho legado. O fato de o teste MEM-01 existir na `main` atual, mas não ter sido encontrado na cópia local relatada, torna indispensável identificar o commit que produziu o banco e comparar com a versão atual.

### HIP-05 — Volume legítimo de observações independentes

Uma contagem alta não é, isoladamente, prova de duplicação. Parte do volume pode corresponder a eventos independentes, episódios diferentes ou indivíduos diferentes. A auditoria deve preservar essas diferenças.

## 6. Plano de investigação

A ordem abaixo evita saltar diretamente para uma correção sem identificar a origem do crescimento.

### Etapa 1 — Rastrear a criação das evidências locais

Inspecionar todos os pontos de escrita em:

- `interpreted_semantic_evidence`;
- `semantic_evidence`;
- `knowledge_evidence`;
- tabelas relacionadas a `semantic-relation`, `discovery` e `world_facts`.

Para cada ponto de escrita, registrar:
- função e arquivo;
- evento que dispara a gravação;
- identidade/chave usada;
- se a operação é idempotente;
- se o receptor participa da identidade;
- procedência preservada (indivíduo, geração, episódio, mensagem e tick).

### Etapa 2 — Rastrear a transformação entre camadas

Desenhar o fluxo efetivo, baseado no código:

`mensagem recebida → interpretação local → evidência semântica local → exportação/consolidação → evidência canônica`

A sequência é uma pergunta de investigação, não uma afirmação de que todos os caminhos necessariamente passam por todas essas etapas.

### Etapa 3 — Auditar consolidação e recuperação

Examinar `_export_for_consolidation()`, `_merge_inherited_payload()`, `load_inheritance()` e o protocolo de `consolidation_batches`, verificando:
- identidade da evidência;
- hash e restrições únicas;
- comportamento em repetição;
- fusão de agregados e snapshots;
- recuperação após interrupção;
- possibilidade de dupla contagem sem duplicação física de linhas.

### Etapa 4 — Comparar versão do experimento com o repositório

Identificar o commit, a branch, o schema e a configuração usados para gerar o banco analisado. Comparar esses dados com a `main` atual e localizar quando cada mecanismo foi introduzido.

### Etapa 5 — Validar com testes e dados controlados

Somente depois do rastreamento estático:
- confirmar quais testes cobrem cada caminho;
- executar ou solicitar execução dos testes em ambiente compatível;
- construir casos pequenos com uma mensagem e múltiplos receptores;
- comparar uma mensagem retransmitida com duas mensagens realmente distintas;
- testar repetição de consolidação e recuperação;
- medir contagens antes e depois sem apagar dados originais.

## 7. Critérios para considerar uma causa confirmada

Uma causa de multiplicação só será marcada como confirmada quando houver:

1. um caminho de código identificado que cria ou duplica o registro;
2. uma identidade/chave ou condição de inserção que explique o comportamento;
3. um teste reproduzível ou evidência consistente no banco;
4. distinção explícita entre duplicação física, múltiplas representações e observações independentes;
5. avaliação do efeito sobre conhecimento, validação, herança e contagens.

## 8. Registro de execução da auditoria

| Data | Atividade | Resultado | Estado |
|---|---|---|---|
| 2026-12-04 | Inspeção da documentação de memória e arquitetura 2+X na `main` | Confirmada a separação entre tabelas individuais de interpretação e evidências centrais de herança | Concluído |
| 2026-12-04 | Verificação do teste MEM-01 | Arquivo encontrado na `main`; não foi confirmada execução | Concluído, execução pendente |
| 2026-12-04 | Inspeção da identidade da mensagem na consolidação | Identidade usa remetente, episódio de origem e message_id, sem receptor | Concluído para o trecho examinado |
| 2026-12-04 | Inspeção do filtro de ingestão semântica | `world-fact` ausente do filtro específico; tipo existe em outros caminhos | Concluído para os trechos examinados |
| Pendente | Rastrear todos os produtores de `interpreted_semantic_evidence` e `semantic_evidence` | Ainda não concluído | Aberto |
| Pendente | Rastrear transformação até `knowledge_evidence` | Ainda não concluído | Aberto |
| Pendente | Comparar commit do experimento com a `main` | Ainda não concluído | Aberto |
| Pendente | Validar hipóteses com testes e banco preservado | Ainda não concluído | Aberto |

## 9. Estado atual e decisão

**Estado:** auditoria estática parcial.
**Causa raiz do volume elevado:** ainda não determinada.
**Correção de código:** nenhuma proposta foi implementada.
**Alterações nos bancos/experimentos:** nenhuma.
**Próximo foco:** rastrear a criação de `interpreted_semantic_evidence`, a passagem para `semantic_evidence` e a consolidação em `knowledge_evidence`, verificando se o crescimento acontece antes ou durante a consolidação.

A documentação será atualizada em novos checkpoints. Adendos devem preservar o que era conhecido em cada data, distinguindo descoberta nova de correção de interpretação anterior.


## 10. Histórico recuperado da investigação do experimento exp005-open-audit (2026-12-03)

Esta seção incorpora informações da conversa de investigação de 2026-12-03. Os números abaixo são os resultados relatados naquela sessão e devem ser tratados como **snapshot da auditoria daquele experimento**, não como contagens atuais da branch `main` ou de qualquer banco em execução.

### 10.1 Snapshot dos bancos e dos indivíduos

Na inspeção do experimento `exp005-open-audit`, foram registrados:

| Origem | Contagem registrada | Observação |
|---|---:|---|
| Chat | 19 mensagens | Mensagens presentes no snapshot inspecionado |
| Memória coletiva | 8.603 discoveries | Contagem reportada na auditoria |
| Memória coletiva | 10.704 evidence | Evidências associadas à memória coletiva |
| Memória de mundo | 21.428 observations | Observações no banco de conhecimento do mundo |
| Herança | 0 consolidation batches | Nenhum lote de consolidação registrado naquele snapshot |
| Indivíduo `000000` | 3.411 local evidence | Evidências locais |
| Indivíduo `000000` | 43 local knowledge | Registros locais de conhecimento |
| Indivíduo `000000` | 20 skills | Habilidades aprendidas |

Esses números descrevem tabelas e categorias diferentes. Não devem ser somados como se fossem eventos únicos, nem interpretados automaticamente como duplicatas. A próxima etapa é cruzar IDs, hashes, origem, episódio, indivíduo e timestamps para descobrir as relações entre elas.

### 10.2 Integridade e preservação dos dados

Naquela sessão foram produzidas **15 cópias consistentes de bancos SQLite**, e todas retornaram `PRAGMA integrity_check = ok`.

O procedimento discutido usou a API de backup do SQLite (`src.backup(dst)`) para gerar cópias consistentes, em vez de simplesmente copiar arquivos enquanto havia possíveis transações em WAL. Os arquivos WAL/SHM foram tratados como parte relevante do estado em uso, pois podem conter transações ainda não incorporadas ao arquivo principal.

A orientação acordada foi preservar os artefatos originais da auditoria antes de qualquer limpeza ou reconstrução do clone. Entre os caminhos e artefatos identificados estavam:

- `artifacts/exp005-open-audit-git/`;
- `artifacts/exp005-open-audit/`;
- `artifacts/individual-logs.jsonl`;
- `exp005-open-audit.log`;
- bancos SQLite e seus arquivos auxiliares WAL/SHM, quando existentes.

Também foi observada uma estrutura duplicada de diretórios/clones (`~/NeuralLinkGame/` e `~/NeuralLinkGame/NeuralLinkGame/`), que ajudava a explicar divergências de arquivos e testes. A conversa registrou a intenção de reconstruir um clone limpo, mas somente depois de preservar os dados da auditoria.

### 10.3 Branches e divergência de versões

Na investigação foi identificada a branch de auditoria `audit/exp005-open-2100` e uma branch remota de implementação `feature/collective-world-knowledge-final`, cujo commit observado naquele momento começava por `6132942`.

A existência de diretórios duplicados e a diferença entre arquivos locais e a branch `main` atual significam que não se pode assumir que o experimento foi produzido pelo código atualmente publicado em `main`. A identificação exata do commit produtor do banco continua pendente.

### 10.4 Hipótese sobre o indivíduo 000000

Foi levantada a hipótese de que o indivíduo `000000` pudesse estar influenciando ou comandando os demais por meio da memória coletiva ou das mensagens.

**Essa hipótese não foi demonstrada.** A contagem alta de evidências locais de `000000` não prova que os outros indivíduos copiaram suas decisões, nem que o indivíduo transmitiu uma estratégia. Para responder, será necessário correlacionar:

- mensagens do chat, remetente, destinatário e horário;
- registros de interpretação de cada receptor;
- evidências locais e sua identidade de origem;
- eventos e decisões nos logs individuais;
- timestamps, episódios e gerações;
- registros de conhecimento coletivo e de mundo.

O objetivo é distinguir uma descoberta independente, uma mensagem recebida, uma interpretação local e uma evidência retransmitida. Não se deve inferir controle de comportamento apenas pela proximidade temporal ou pelo volume de registros.

### 10.5 Perguntas que vieram da auditoria experimental

A investigação de 2026-12-03 também definiu perguntas que devem permanecer no escopo:

1. As evidências locais são descobertas produzidas pelo próprio indivíduo, interpretações repetidas ou registros originados por outros indivíduos?
2. Como os 19 registros de chat se relacionam com as evidências dos bancos individuais?
3. Por que alguns indivíduos terminaram presos nas bordas do mapa?
4. Como decisões, movimentos e pontuação dos dez indivíduos se relacionam ao conhecimento coletivo disponível em cada momento?
5. Por que o banco de herança tinha zero lotes de consolidação naquele snapshot, apesar da existência de outros registros de memória?
6. O comportamento observado é consequência de aprendizagem individual, informação coletiva, limitações do ambiente ou uma combinação desses fatores?

### 10.6 Limites do que foi recuperado

Esta seção recupera os resultados e decisões registrados na conversa de 2026-12-03. Ela **não substitui a inspeção dos arquivos originais**, não reconstitui todas as consultas SQL executadas e não comprova que os artefatos continuam presentes no dispositivo ou no Dropbox.

Antes de conclusões quantitativas finais, é necessário reabrir as cópias preservadas, confirmar seus hashes/identificadores, consultar novamente as tabelas e reproduzir as contagens. Nenhum dado original deve ser apagado ou sobrescrito durante essa etapa.



## 11. Histórico ampliado da investigação de 2026-12-03 a 2026-12-04

Esta seção consolida decisões, medições e propostas discutidas nas conversas desde 2026-12-03. Ela complementa o snapshot do exp005 e a análise estática da seção anterior. Os números são registros históricos da investigação, não uma nova leitura dos bancos.

### 11.1 Inventário geral do projeto enviado para auditoria

Em 2026-12-03, o projeto completo foi enviado ao Dropbox para análise, sem empacotar tudo em um ZIP. O tamanho reportado foi aproximadamente **1,9 GB** (em outra medição, 1,877 GiB / 2.015.236.268 bytes para o conteúdo remoto).

O inventário preliminar reportado para a cópia analisada foi:

| Componente | Tamanho aproximado |
|---|---:|
| `heritage.sqlite3` | 1,7 GB |
| `collective.sqlite3` | 76 MB |
| `world-knowledge.sqlite3` | 25 MB |
| 10 bancos individuais | 69 MB |
| Logs | 20 MB |

Esses valores são aproximados e podem refletir momentos ou critérios de medição diferentes. Não devem ser somados sem conferir se os arquivos e diretórios pertencem ao mesmo snapshot. O dado mais importante para a investigação é a concentração de armazenamento no banco de herança, que motivou rastrear a geração e a consolidação de evidências antes de propor qualquer limpeza.

### 11.2 Execução exp005 e preservação da auditoria

A execução `exp005-open-audit` foi interrompida na rodada 2100. **Não foi uma conclusão natural do experimento.** O snapshot reportado na conversa continha:

| Área | Contagem reportada |
|---|---:|
| Chat | 19 mensagens |
| Memória coletiva | 8.603 descobertas |
| Memória coletiva | 10.704 evidências |
| Reivindicações de recompensa | 0 |
| Conhecimento de mundo | 21.428 observações |
| Experiência | 8.601 eventos |
| Agregados de experiência | 1.932 |
| Herança | 0 lotes de consolidação |
| Herança | 0 registros |

A auditoria também registrou dez agentes com milhares de registros e sem herança inicial naquele experimento. Esses números complementam a tabela da seção 10. Eles descrevem categorias e tabelas diferentes e não são contagens de eventos únicos.

Foi criada/considerada uma branch isolada `audit/exp005-open-2100` para preservar bancos SQLite, chat, conhecimento coletivo e mundial, dados de curiosidade e logs. A intenção era analisar decisões, movimentos, pontuação e comunicação, documentar as conclusões e só então remover a branch temporária, conforme a decisão operacional daquele momento.

**Evolução da decisão de preservação:** em conversa posterior, o usuário pediu limpeza dos dados, históricos, bancos e resultados, preservando somente código-fonte e pastas Git, e determinou que cada experimento começasse sem herança automática de dados anteriores. Essa instrução posterior altera o destino dos dados operacionais para novos experimentos. Ela não autoriza apagar evidências da auditoria antes de garantir que o histórico necessário foi preservado/documentado. O procedimento exato de limpeza deve ser tratado como tarefa separada, com escopo e confirmação próprios.

### 11.3 Divergência de clones e branches

A investigação local relatou duas cópias/repositórios aninhados (`~/NeuralLinkGame` e `~/NeuralLinkGame/NeuralLinkGame`). Isso foi associado à divergência entre arquivos presentes no dispositivo e arquivos disponíveis na branch `main`.

Também foram identificadas, naquele momento:
- branch de auditoria `audit/exp005-open-2100`;
- branch de implementação `feature/collective-world-knowledge-final`;
- commit observado na branch de implementação começando por `6132942`.

A proposta operacional foi preservar os artefatos não rastreados, reconstruir um clone limpo a partir do Git e depois restaurar apenas o que fosse necessário para a auditoria. O estado final dessa reconstrução não está confirmado neste documento. A ausência local do teste `tests/test_semantic_message_evidence_identity.py`, apesar de sua presença na `main` consultada no GitHub, reforça a necessidade de registrar o commit exato de cada clone e experimento.

### 11.4 Direção arquitetural discutida para conter o crescimento

As conversas de 2026-12-04 convergiram para uma direção de arquitetura. Esta seção separa o que foi aceito como princípio do que ainda precisa de especificação técnica.

**Direção aceita pelo usuário:**

1. **Herança básica, não cópia indiscriminada:** descendentes recebem referências e conhecimento herdável necessário, sem clonar o banco inteiro, o cérebro ou todas as memórias do ancestral.
2. **Consulta sob demanda:** o indivíduo consulta o conhecimento coletivo quando seu contexto ou necessidade justificar; não precisa carregar ou varrer todo o acervo em cada passo.
3. **Sem retransmissão automática em cadeia:** receber uma mensagem ou conhecimento não deve gerar automaticamente uma nova publicação que multiplique cópias e referências.
4. **Evitar cópias crescentes:** a arquitetura deve manter uma fonte canônica e referências estáveis, em vez de replicar o mesmo conteúdo em cada indivíduo e geração.
5. **Experimentos isolados:** cada experimento inicia sem importar automaticamente dados, herança ou aprendizagem de experimentos anteriores. Qualquer compartilhamento entre experimentos exige política explícita, não herança implícita.
6. **Separação entre cérebro individual e conhecimento coletivo:** conhecimento compartilhado não transfere pesos neurais, política de ação, trajetória ou estratégia pronta de outro indivíduo.

**Propostas técnicas discutidas, ainda sujeitas à especificação e validação:**

- manter um catálogo global canônico dentro do escopo de cada experimento, organizado por categorias/tipos de conhecimento;
- registrar a descoberta uma vez e associar confirmações independentes à mesma identidade canônica;
- não contar retransmissão, herança, repetição do mesmo indivíduo ou múltiplos receptores da mesma mensagem como novas confirmações independentes;
- consolidar o conhecimento herdável no evento de morte/encerramento da vida, com operação idempotente;
- no nascimento, carregar referências mínimas e disponibilizar consultas ao conteúdo canônico, sem copiar payloads ancestrais em massa;
- manter a memória episódica individual separada do catálogo coletivo;
- investigar uma política de escalonamento/consulta em janelas de cinco ticks, sem adotar esse intervalo como regra antes de medir seu efeito.

A proposta de validação por descoberta e confirmações independentes precisa ser reconciliada com o contrato já documentado em `docs/ENGINE.md`, que exige evidências elegíveis de pelo menos dois indivíduos distintos para promover uma descoberta coletiva. A auditoria deve decidir, com base no requisito do usuário e nos testes, se a descoberta inicial mais uma confirmação independente já satisfaz a regra ou se são necessárias duas confirmações adicionais. Não alterar essa regra por inferência.

### 11.5 Limites de aprendizagem e conhecimento entre experimentos

Foi reafirmado que a aprendizagem de um experimento não deve vazar para o seguinte. Isso inclui bancos de memória, conhecimento coletivo, evidências, estratégias e referências herdadas. O código pode manter mecanismos reutilizáveis, mas os dados de execução devem ser isolados por experimento.

A arquitetura pode oferecer compartilhamento entre indivíduos de uma mesma população/experimento, desde que:
- a informação compartilhada seja conhecimento factual elegível, não uma cópia de cérebro ou plano de ação;
- a procedência seja preservada;
- a identidade da evidência permaneça estável;
- a consulta seja contextual e sob demanda;
- a transferência não crie novas confirmações por mera retransmissão.

### 11.6 Relação entre volume, desempenho e motor neural

O usuário destacou que a prioridade do projeto é o motor/cérebro e não tornar a camada de banco de dados cada vez mais pesada. A auditoria deve, portanto, avaliar as soluções também pelo custo de leitura, escrita, consolidação e consulta por passo/indivíduo.

A redução de duplicação não pode ser obtida sacrificando:
- a aprendizagem individual autêntica;
- a independência das decisões dos agentes;
- a procedência e auditabilidade das evidências;
- a possibilidade de reproduzir experimentos;
- o isolamento entre experimentos.

A arquitetura deve evitar consultas completas ao banco coletivo em cada tick e evitar que o custo de herança cresça proporcionalmente ao número de ancestrais ou receptores.

## 12. Registro de decisões e estado de implementação

| Item | Estado registrado | Próxima validação necessária |
|---|---|---|
| Herança básica por referência | Direção aceita | Confirmar todos os caminhos de nascimento e leitura |
| Consulta sob demanda | Direção aceita | Medir consultas, latência e custo por tick |
| Evitar retransmissão automática | Direção aceita | Rastrear todos os produtores/consumidores de mensagens |
| Fonte canônica e referências estáveis | Proposta técnica | Definir identidade por categoria e migração sem perda |
| Consolidação na morte/encerramento | Proposta alinhada à arquitetura documentada | Testar idempotência, interrupção e recuperação |
| Descoberta + confirmações independentes | Regra conceitual em discussão | Resolver a contagem exata de confirmações e alinhar com `docs/ENGINE.md` |
| Isolamento total entre experimentos | Restrição explícita do usuário | Auditar caminhos de inicialização, configuração e importação |
| Consulta/janela de cinco ticks | Ideia a investigar | Benchmark antes de decidir |
| Limpeza dos dados operacionais antigos | Pedido registrado, execução não comprovada aqui | Definir escopo e preservar evidências necessárias antes de apagar |
| Alterações no código de memória decorrentes desta auditoria | Não implementadas por esta auditoria | Só implementar após causa raiz, especificação e testes |

## 13. Próxima sequência da investigação integrada

1. Fixar o commit produtor do `exp005-open-audit` e identificar o schema dos bancos daquele snapshot.
2. Reabrir os bancos preservados e reproduzir as contagens de cada tabela, incluindo o banco de 1,7 GB.
3. Rastrear produtores e consumidores de `interpreted_semantic_evidence`, `semantic_evidence`, `knowledge_evidence`, `semantic-relation`, `discovery` e `world_facts`.
4. Verificar se o crescimento vem de eventos independentes, múltiplas representações, retransmissão, herança, consolidação ou reprocessamento.
5. Comparar a arquitetura efetiva do experimento com a direção aceita em 11.4 e com a documentação 2+X.
6. Definir um contrato canônico de evidência e confirmação sem alterar dados existentes.
7. Medir o custo no motor neural e testar a arquitetura em experimento novo, isolado e reproduzível.
8. Só então propor migração ou limpeza dos dados antigos, mantendo a decisão de não importar automaticamente conhecimento entre experimentos.

**Nota de escopo:** o trabalho de implementação do roadmap que não altera nem explica a arquitetura de memória deve permanecer em seus próprios registros de checkpoint. Esta auditoria integra apenas implementações, decisões e propostas que afetam memória, evidências, herança, chat, conhecimento coletivo, isolamento de experimentos ou o custo dessas operações no motor.

## 12. Implementação iniciada: colisão de identidade de mensagem (2026-12-04)

### IMP-01 — Rejeitar reutilização conflitante de `message_id`

**Arquivos alterados:**
- `src/neural_link_game/memory/semantic_knowledge.py`
- `tests/test_semantic_knowledge.py`

**Problema confirmado no código anterior:** `SemanticKnowledgeMemory.interpret()` usava `INSERT OR IGNORE` com `message_id` como chave única local. Uma repetição idêntica era corretamente ignorada, mas uma mensagem diferente reutilizando o mesmo ID também era ignorada silenciosamente. Nesse segundo caso, o método ainda devolvia a interpretação recém-calculada, embora o banco mantivesse a primeira linha. Isso criava divergência entre o retorno da API e a evidência persistida.

**Correção aplicada:** após a inserção idempotente, o método lê a linha associada ao ID e compara remetente, geração, episódio, tick, tipo, relação normalizada, resultado, contexto, consequências e confiança. Se qualquer campo divergir, levanta `ValueError` indicando colisão de identidade. Repetições integralmente idênticas continuam aceitas sem criar nova evidência.

**Teste acrescentado:** `test_reused_message_id_with_different_origin_or_content_is_rejected`, que grava uma mensagem e tenta reutilizar o ID com outro remetente e conteúdo. O teste exige erro explícito e confirma que a evidência original permanece intacta.

**Commits:**
- Código: `a48e9df098c3c88f63989d81806327945400bf2e`
- Teste: `615a7d0355273a66e9ee626133ed9d99ebe28ddc`

**Estado da validação:** alteração e teste foram gravados na branch padrão do GitHub. A suíte não foi executada neste ambiente; portanto, o teste está adicionado, mas seu resultado permanece pendente.

**Escopo e limite:** esta correção protege a integridade da identidade dentro de cada banco individual. Ela não é apresentada como causa raiz dos milhões de registros observados e não implementa ainda o catálogo canônico global, as regras de confirmação independente ou a consolidação por referências. Esses pontos continuam sendo etapas seguintes, guiadas pelas evidências já registradas nesta auditoria.

### 12.1 Resultado do CI após IMP-01

O push do commit de código acionou o workflow Android APK, execução #539 (47326894045).

Resultado observado:
- primeira execução (#539): 622 passaram, 16 falharam, 14 subtests passaram;
- após a inclusão do teste de regressão, a execução #541 registrou 623 passaram, 16 falharam e 14 subtests passaram;
- o teste de colisão de identidade foi incluído na execução #541 e não aparece entre as 16 falhas;
- o job falhou na etapa de testes;
- as etapas de configuração Android, compilação e publicação do APK foram ignoradas por consequência;
- o teste novo de colisão de identidade não aparece entre as falhas listadas no log; a execução global, entretanto, não ficou verde.

As falhas reportadas no log incluem áreas de editor de fases, regras de cenário, integração 2+X, importação/validação de memória e comportamento de patrulha. Elas não foram alteradas por IMP-01 e precisam ser tratadas como problemas independentes até comparação com a execução-base do commit anterior. Não atribuir essas falhas à alteração sem reproduzir a suíte no commit-base.

**Decisão de validação:** não avançar para uma migração ampla do esquema ou compactação enquanto o CI geral estiver vermelho. A próxima implementação de memória deve permanecer isolada, com teste direcionado e comparação do CI contra a base para distinguir regressões novas de falhas já existentes.

## 13. Implementação IMP-02: identidade estruturada da evidência coletiva (2026-12-04)

**Arquivo alterado:** `src/neural_link_game/memory/population_memory.py`

**Problema confirmado:** a identidade canônica da mensagem coletiva era formada por concatenação textual com dois-pontos: remetente, episódio e ID da mensagem. Identificadores contendo dois-pontos podiam tornar duas origens diferentes indistinguíveis. Exemplo: remetente `origin:agent` + episódio `origin-episode` e remetente `origin` + episódio `agent:origin-episode`, com o mesmo ID, produziam a mesma string concatenada.

**Correção aplicada:** a identidade agora é serializada como objeto JSON canônico, com namespace explícito e campos separados (`sender_id`, `episode_id`, `message_id`), e então recebe SHA-256. Isso remove a ambiguidade dos delimitadores sem mudar a regra de que a mesma mensagem recebida por vários indivíduos representa uma única evidência.

**Teste acrescentado:** `test_structured_identity_keeps_colon_delimited_origins_independent`. Ele cria as duas origens que colidiam na concatenação antiga, consolida cada uma e exige duas evidências independentes para a mesma relação semântica. O teste anterior `test_same_collective_message_received_by_two_individuals_is_one_evidence` continua protegendo a deduplicação da mesma mensagem entre receptores.

**Commits:**
- Código: `76664bb88ad49d26d1fb9fb72b6f3265e0a593a1`
- Teste: `e697ce0cfdc77b83cddddfa71fd833514bd9c52c`

**Validação:** workflow Android APK #560 concluiu a suíte com **626 aprovados, 16 falhas e 14 subtests aprovados**. Os dois testes de identidade semântica (deduplicação entre receptores e separação de origens com delimitadores) não aparecem entre as falhas. O job continua vermelho por 16 falhas em outras áreas; por isso a compilação Android foi ignorada. A execução #559 também terminou com 625 aprovados e as mesmas 16 falhas.

**Limite:** IMP-02 corrige uma ambiguidade real da chave de evidência. Não altera registros históricos nem prova que essa ambiguidade tenha causado o crescimento observado dos bancos.


## 14. Herança de evidências: materialização desnecessária e consulta sob demanda (2026-12-04)

### 14.1 Comportamento confirmado no código

Arquivo principal: `src/neural_link_game/memory/population_memory.py`, método `PopulationMemoryManager.load_inheritance()`.

Ao carregar a herança já consolidada de um indivíduo, o método:

1. consulta as referências do pai em `individual_knowledge_refs` e os respectivos registros em `knowledge_records`;
2. replica somente as referências canônicas para o filho;
3. em seguida, consulta **todas** as linhas de `knowledge_evidence` dos registros herdados, em blocos de até 900 IDs;
4. converte cada linha e seu JSON em dicionários Python, acumula tudo em `evidence_by_record` e materializa uma tupla completa em cada `InheritedKnowledge.evidence`.

O passo 3 e a materialização do passo 4 fazem o custo de nascimento crescer com o histórico acumulado, mesmo quando o indivíduo precisa apenas dos agregados do conhecimento.

### 14.2 Consumidor verificado

Foram verificados os três consumidores de `inherited_records` ligados pelo executor populacional:

- `SemanticKnowledgeMemory` em `memory/semantic_knowledge.py`: seleciona `semantic-relation` e copia apenas o payload agregado; `features()` usa contagem, sucessos, falhas e confiança.
- `SemanticMemory` em `memory/semantic_memory.py`: seleciona `semantic-context` e copia apenas os agregados de contexto (contagem, soma de recompensa e contadores positivo/negativo).
- `LearningMemoryRepository` em `memory/learning_memory.py`: seleciona `learned-skill` e usa apenas os campos agregados da habilidade (ação, status, contagens, recompensa e contribuidores).

Nenhum desses três construtores lê `InheritedKnowledge.evidence`; os métodos de consulta usam os payloads agregados. O executor populacional entrega o mesmo conjunto de registros herdados aos três consumidores. A inspeção estática, portanto, não encontrou dependência funcional da tupla histórica no caminho cognitivo atualmente conectado. Ainda assim, a remoção da materialização deve ser coberta por testes de integração, inclusive para impedir regressões em consumidores futuros.

### 14.3 Caminho diferente: pai ainda vivo

O snapshot de conhecimento local de um pai ainda ativo é outro fluxo. `load_inheritance()` obtém `inherited_snapshot_records()`, compara hashes publicados e não publicados, exporta o aprendizado ainda não consolidado e persiste o snapshot no banco individual do filho.

As evidências desse snapshot participam do protocolo de consolidação e da prevenção de dupla contagem. Portanto, **não** se deve remover ou esvaziar indiscriminadamente `source_evidence`, `evidence_json` ou a comparação de hashes desse caminho. A otimização inicial deve separar a herança canônica já consolidada do snapshot transitório do pai vivo.

### 14.4 Proposta de otimização, ainda não implementada

- Manter `knowledge_records`, `knowledge_evidence` e `individual_knowledge_refs` como fonte canônica; não apagar nem compactar o histórico.
- Na herança consolidada, carregar o payload agregado e a referência/ID do registro, sem selecionar todas as evidências.
- Disponibilizar uma consulta explícita e paginada/limitada por `record_id` para auditoria ou inspeção de procedência, executada somente quando solicitada.
- Preservar inicialmente a forma pública de `InheritedKnowledge` ou introduzir uma API compatível, após verificar todos os consumidores. Não substituir silenciosamente uma tupla de evidências por um proxy ou por uma tupla vazia sem testes.
- Manter o fluxo do pai vivo e a lógica de exclusão de hashes publicados até que testes específicos demonstrem uma alternativa equivalente.
- Não alterar pontuação, decisões, cérebro, política de aprendizagem, identidade de evidência ou isolamento dos experimentos.

### 14.5 Validação obrigatória antes da implementação

1. Teste com um registro canônico e muitas evidências: carregar herança deve preservar payload, referência e acesso posterior às evidências, sem materializar o histórico no nascimento.
2. Teste de consulta sob demanda: recuperar todas as páginas/limites deve produzir as mesmas evidências, hashes e ordenação da consulta atual.
3. Teste com dois descendentes: ambos recebem a mesma referência canônica; nenhuma linha de evidência é copiada ou alterada.
4. Teste de pai vivo: evidências ainda não publicadas continuam disponíveis no snapshot e são consolidadas uma única vez.
5. Teste de regressão do sensor semântico: as quatro features herdadas devem permanecer idênticas antes e depois da otimização.
6. Testes de consolidação, recuperação após interrupção e identidade MEM-01/IMP-02 devem continuar válidos.
7. Medir tempo e memória de `load_inheritance()` com volume crescente de evidências, separando custo por número de registros de conhecimento e por número de evidências históricas.

**Estado:** gargalo de leitura confirmado; otimização documentada como proposta; nenhuma alteração de código, schema ou banco de experimento nesta etapa.


## 15. Implementação: evidências herdadas sob demanda (2026-12-04)

**Implementado na branch `audit/lazy-inherited-evidence-2026-12-04`:**

- `PopulationMemoryManager.load_inheritance()` não consulta mais `knowledge_evidence` para materializar o histórico dos registros canônicos no nascimento.
- Cada descendente continua recebendo as mesmas referências em `individual_knowledge_refs` e os mesmos payloads agregados de `knowledge_records`.
- Foi adicionada `PopulationMemoryManager.query_inherited_evidence(record_id, limit, offset)`, com ordenação determinística por geração, episódio, tick e hash, limite máximo de 1000 linhas e validação dos parâmetros.
- `InheritedKnowledge.evidence` usa `LazyEvidence`: a consulta ao banco só ocorre quando um consumidor itera sobre a proveniência. A leitura espacial foi ajustada para manter essa avaliação tardia até a consulta explícita da célula.
- Evidências do snapshot transitório de um pai ainda vivo continuam sendo mantidas no objeto e em `inherited_snapshots`; a comparação com hashes já publicados não foi alterada.
- Nenhum dado histórico foi apagado ou reescrito. Nenhuma tabela, schema de banco, pontuação, política de aprendizagem ou isolamento de experimento foi alterado.

**Testes de regressão adicionados:** criam sete evidências para um registro, verificam o proxy lazy no nascimento, recuperam as sete em três páginas e confirmam hashes distintos, ordem e validação de limites. Os testes de integração espacial também verificam que a proveniência ancestral continua acessível quando a célula é consultada.

**Validação:** teste adicionado ao CI da branch. Resultado de execução ainda pendente no momento deste registro.

**Limite da mudança:** a API de consulta sob demanda é explícita no gerenciador populacional. Os consumidores cognitivos continuam recebendo payloads agregados, sem acesso automático ao histórico.


## 16. Ajuste após CI: compatibilidade da proveniência espacial (2026-12-04)

A primeira execução do workflow Android APK (#563) apresentou 18 falhas: 16 já conhecidas em outras áreas e duas regressões novas nos testes de consulta espacial ancestral. A causa foi a remoção da materialização no nascimento sem adaptar o consumidor que solicita a proveniência de uma célula.

Correção aplicada:
- Introduzida a sequência `LazyEvidence`, que consulta `query_inherited_evidence()` somente durante iteração.
- `EpisodeRunner.spatial_map_knowledge` deixa de converter a sequência lazy em tupla durante a montagem do mapa.
- A consulta explícita `query_world_cell_knowledge()` continua materializando a proveniência solicitada, preservando o contrato observado nos testes.
- O teste de memória verifica que a herança recebe o proxy lazy e que a API paginada preserva as sete evidências.

**Validação CI #567:** 627 testes passaram, 16 falharam e 14 subtests passaram. As duas falhas espaciais introduzidas na execução #563 desapareceram; permaneceram as 16 falhas preexistentes em outras áreas. O teste novo de herança paginada e os testes de proveniência espacial passaram. A etapa de compilação do APK foi pulada porque a suíte ainda terminou com falhas.


## 17. Consolidação incremental de evidências (2026-12-04)

**Implementado na mesma branch de trabalho:**

- A reconstrução dos agregados em `consolidate_and_release()` não usa mais `fetchall()` para carregar todas as evidências canônicas de um registro.
- As linhas são percorridas diretamente pelo cursor SQLite; cada JSON é decodificado individualmente e descartado após atualizar os acumuladores.
- Foram preservadas as regras para `semantic-context`, `learned-skill`, `semantic-relation` e `transition-evidence`, incluindo contagens, somas, classificação de sucesso/falha/parcial, contribuidores, consequências e `last_seen`.
- O histórico continua append-only. Nenhuma evidência foi apagada, compactada ou reescrita; nenhuma mudança de schema, identidade, pontuação ou política de aprendizagem foi introduzida.
- Adicionado teste de regressão com múltiplas evidências para os quatro tipos agregados, verificando os valores consolidados.

**Motivação:** reduzir o pico de memória da consolidação, que antes crescia com a quantidade total de evidências históricas de cada registro. A nova passagem mantém em memória apenas os acumuladores e os dados do item atual. O custo de CPU e o tempo de leitura continuam proporcionais ao número de evidências, pois todas ainda precisam participar da reconstrução idempotente.

**Validação:** alteração enviada à branch após o CI #568. O CI anterior terminou com 627 testes aprovados e 16 falhas conhecidas; a nova alteração ainda aguarda sua própria execução automatizada. Não declarar esta otimização validada até o novo CI terminar.
## 18. Publicação coletiva voluntária por decisão neural (2026-12-04)

**Implementação inicial na branch de auditoria:**

- Adicionada a opção collective_publish_decision_enabled, desligada por padrão e ativada no executor populacional 2+X.
- Quando ativada, o cérebro recebe um sinal de contexto indicando se existe uma experiência pendente e ganha uma saída neural dedicada à decisão de compartilhar.
- Valor positivo publica a primeira experiência pendente; valor zero ou negativo retém a mensagem. A fila é limitada a 32 oportunidades e processada em ordem FIFO.
- Evidências locais do autor são registradas antes da decisão de publicação. Recusar o compartilhamento não deve apagar o aprendizado individual.
- Transições, resultados de interação e descobertas espaciais podem gerar oportunidades de publicação; mensagens continuam contendo resultados/experiências, nunca coordenadas, comandos ou trajetórias.
- Controladores externos sem saída neural preservam o comportamento de publicação anterior. A opção permanece desligada por padrão fora do executor populacional.
- Adicionados testes para opt-in/reset, publicação/recusa e retenção privada quando o agente recusa.

**Correção de compatibilidade:** a primeira CI da funcionalidade encontrou três falhas novas por cérebros/controladores de teste que não tinham a saída adicional. O fluxo foi ajustado para distinguir uma decisão neural real de um controlador externo, e os scripts de teste foram alinhados ao novo contrato. Essa correção ainda aguarda CI própria.

**Limitações em aberto:** a fila atual é limitada por quantidade, mas ainda não possui política de expiração por idade nem métricas de descarte por saturação. A decisão é binária e cobre uma oportunidade por tick; não há seleção entre múltiplas mensagens. A persistência privada depende de individual_memory estar conectado pelo executor, o que deve ser confirmado por teste de integração populacional.

**Validação:** pendente. Não considerar a comunicação voluntária concluída até CI verde, teste de integração 2+X com memória individual, e medição de impacto na taxa de publicação e no custo por tick.


---

## Varredura de origem ausente e destino existente/ausente (2026-12-06, antes do teste geral)

Leitura estática de `src` e `scripts` (nada executado). Busca por `FileNotFoundError`, `FileExistsError` e por quem chama cada ponto a partir de `__main__.py`.

**Padrão geral:** `__main__.main` não tem nenhum `try/except`; toda exceção sai como traceback. Já têm saída tratada (relatório e código 2, sem traceback): `update-check` (pasta do projeto ausente vira `project.missing`), `verify-binaries` (manifesto ausente vira `manifest.invalid`) e `bundle verify` (`OSError`/`BadZipFile` viram `{"valid": false}`). Esses três são o modelo para os demais.

| # | Ponto | Origem/destino | Comportamento atual | Classe |
|---|---|---|---|---|
| 1 | `backup create` (`ProjectBackup.create`) | pasta do projeto inexistente (erro de digitação) | pastas padrão ausentes são puladas e é gravado um backup **vazio** válido; imprime "Backup criado", código 0 | **defeito (risco de dados)** |
| 2 | `restore-backup` (`restore_backup_to_new_project`) | origem ausente | `ValueError` ("Não foi possível verificar o backup"), mas a pasta-pai do destino já foi criada e fica vazia | defeito menor (efeito em disco numa execução recusada, mesma classe do log vazio de F25-AK) |
| 3 | `backup create` | destino em pasta nova + falha posterior (link simbólico, tamanho) | `output.parent.mkdir` ocorre antes das validações; pasta-pai vazia pode ficar | defeito menor |
| 4 | `backup restore` | pasta do projeto inexistente | `.restore-staging` é criado com `parents=True`, o que cria a raiz do projeto; numa falha parcial a raiz vazia permanece | a decidir (pode ser intencional) |
| 5 | `gallery` | pasta do projeto/`phases` ausente | lista vazia, nada impresso, **código 0** (`all([])`) | defeito (ausência tratada como sucesso silencioso) |
| 6 | `validate-phase` | arquivo ausente | `FileNotFoundError` com traceback | já registrado (F25-AC) |
| 7 | `migrations.main` / `migrate_file` | origem ausente; destino existente | `FileNotFoundError` / `FileExistsError` com traceback; nada é criado nem alterado; temporário removido | já registrado (F25-AN); lógica correta |
| 8 | `migrate` (`apply_migrations`) | arquivo ausente/não elegível; destino já migrado; backup já existente | `ValueError` / `FileExistsError` antes de qualquer escrita (staging em memória) | correto; só falta mensagem sem traceback |
| 9 | `bundle import` | origem ausente; destino com conflito | `PortableBundleError` ("Não foi possível abrir o pacote") / `FileExistsError` antes de escrever; nada é sobrescrito | correto |
| 10 | `bundle export` | fases/experimentos ausentes; destino existente | `FileNotFoundError` / `FileExistsError` antes de criar o destino | correto |
| 11 | `binary-manifest` | arquivo listado ausente; manifesto já existente | `FileNotFoundError` / `FileExistsError`, sem sobrescrever | correto |
| 12 | `backup verify`/`restore` | origem ausente ou corrompida | `ValueError` (o `OSError` é embrulhado); sem efeito em disco | correto, mas o tipo de exceção difere de `migrate_file` (`FileNotFoundError`) e do pacote (`PortableBundleError`) |
| 13 | `examples` | fase já existente | ignorada, mensagem informativa, código 0 | correto |

**Decisões que dependem do usuário (nada foi alterado):** (a) itens 1 e 5 — tratar projeto ausente como erro (código 2 e mensagem) em vez de backup vazio / galeria vazia; (b) itens 2 e 3 — mover as criações de pasta para depois das validações; (c) item 4 — manter ou recusar a criação implícita da raiz na restauração; (d) captura central de exceções esperadas em `main` (mensagem e código 2, como em `update-check`), substituindo os tracebacks dos itens 6–8; (e) uniformizar o tipo de exceção de origem ausente (item 12). Todos os testes que existirem para esses itens devem descrever o comportamento só depois da decisão.

### Resolução das decisões do usuário (CHECKPOINT_070, F25-AP)

| # | Decisão | Correção | Testes (`tests/test_missing_project_and_late_directories.py`) |
|---|---|---|---|
| 1 | Erro, código 2, sem backup vazio | `backup create`: `__main__` verifica a pasta do projeto antes de chamar a biblioteca; `ProjectBackup.create` levanta `FileNotFoundError`/`NotADirectoryError` antes de qualquer escrita | projeto ausente / é arquivo, CLI e biblioteca, sem efeito em disco; projeto vazio existente continua permitido |
| 5 | Erro, código 2 | `gallery`: mesma verificação em `__main__`; projeto existente sem `phases` continua em silêncio com código 0 | ausente, ausente com `--include-invalid`, é arquivo, existente sem `phases` |
| 3 | Pastas depois das validações | `ProjectBackup.create`: `output.parent.mkdir` movido para depois das validações de links e tamanhos | link simbólico, `max_file_bytes`, `max_total_bytes`, destino dentro do projeto, destino existente: nenhuma pasta criada; caminho feliz ainda cria a pasta-pai sem temporários |
| 2 | Pastas depois das validações | `restore_backup_to_new_project`: `inspect` do backup antes de `target.parent.mkdir` | origem ausente, corrompida, hash adulterado, destino existente: nenhuma pasta criada; caminho feliz ainda cria a pasta-pai sem staging |
| 4 | Manter a raiz implícita | nenhuma mudança de código | `backup restore` cria a raiz (CLI e biblioteca); backup inválido não cria a raiz |

Falhas **durante** a escrita (depois de todas as validações, p. ex. erro de E/S) ainda podem deixar a pasta-pai criada; isso não foi coberto pela decisão e não foi alterado. Itens (d) e (e) seguem aguardando decisão.

### Resolução dos itens 6–8 e 12 (CHECKPOINT_071, F25-AQ)

| # | Decisão | Correção | Testes |
|---|---|---|---|
| 6–8 | Captura central, só erros esperados, código 2 | `main` envolve `_dispatch` em `except _expected_errors()` (lista fechada; sem `Exception`); `_describe_error` formata erros de SO; novos `BackupError`, `ProjectUpdateError`, `BinaryIntegrityError` em `core/errors.py` substituem `ValueError` simples nos erros de domínio | `tests/test_cli_expected_errors.py`: cada comando afetado com código 2/mensagem/sem traceback; 10 tipos esperados; 8 tipos inesperados mantêm o traceback; `KeyboardInterrupt` não é engolido; lista não contém tipos genéricos; processo real sai com 2 |
| 12 | `FileNotFoundError` para origem ausente; domínio específico permanece | `inspect` (backup), `import_bundle`, `apply_migrations` (projeto e arquivos de origem) | origem ausente = `FileNotFoundError`; corrompido = `BackupError`; pacote quebrado/pasta = `PortableBundleError`; inelegível/duplicado/vazio = `ProjectUpdateError`; `bundle verify` continua relatório; erros de construtor continuam `ValueError` simples |

Testes antigos de `tests/test_cli_main.py` que esperavam traceback (`pytest.raises`) de `cli.main` passaram a verificar código 2 e mensagem (validate-phase, migrate, backup restore/verify, restore-backup, bundle export/import); a regra tornou o comportamento antigo obsoleto. Os itens 6–8 e 12 estão resolvidos; a varredura de origem ausente não tem mais pendências de decisão.


## 19. Validação do build Android — bloqueada por infraestrutura (2026-12-06)

**Escopo:** executar o mesmo build Android previsto pelo workflow (`gradle --no-daemon --warning-mode all --stacktrace :app:assembleDebug`) após a suíte Python, a integração selecionada e a cobertura dinâmica.

**Verificações realizadas no sandbox:**

- `java -version`: OpenJDK 21.0.12.1 disponível.
- `javac -version`: indisponível (`javac: command not found`).
- `gradle --version`: indisponível; o repositório também não possui `android/gradlew` nem `./gradlew` na raiz.
- `ANDROID_HOME`/`ANDROID_SDK_ROOT`: não definidos; nenhum Android SDK foi encontrado nos caminhos padrão verificados.
- `android/local.properties`: ausente.
- Execução explícita em `android/`: `gradle --no-daemon --warning-mode all --stacktrace :app:assembleDebug` terminou com código 127 (`gradle: command not found`).

**Conclusão:** nenhum APK foi gerado e nenhum defeito de produção foi inferido. O módulo de build Android permanece **não validado por falta de JDK com compilador, Gradle e Android SDK neste ambiente**. O workflow `.github/workflows/android-apk.yml` continua sendo a referência executável, pois instala/configura essas dependências no runner de CI.

**Próximo módulo:** auditoria estática das lacunas de cobertura dinâmica e dos caminhos de código ainda não exercitados, sem remover ou alterar código por inferência. A validação Android deverá ser retomada em runner com SDK ou em ambiente Android configurado.


## Auditoria das sete menores coberturas dinâmicas — 2026-12-06

**Escopo:** os sete módulos com menor cobertura registrada na execução de referência de 2026-12-06. Base de código: `a8d833f`; trabalho isolado na branch `audit/coverage-seven-2026-12-06`. Cobertura baixa é uma lacuna de exercício, não evidência automática de defeito.

1. **`curriculum/orchestrator.py` (62%)** — adicionados testes para validação do construtor, registro de evidências de habilidade/retenção, populações vazias, metadados inválidos, encerramento por estagnação e checkpoint final. Sem alteração de produção nesta frente.
2. **`curriculum/dataset.py` (63%)** — adicionados testes para separação determinística por fase-fonte, agrupamento de variantes, ausência de vazamento, seed/proporção inválidos, conjunto vazio, fonte única, tipos incorretos e identidade duplicada. Sem alteração de produção nesta frente.
3. **`evolution/topology.py` (63%)** — adicionados testes para validação da configuração, seed inválida, mutação desativada, primeira camada oculta, limite de neurônios, remoção sem esvaziar camada, poda com conectividade e reativação de peso zerado. Sem alteração de produção nesta frente.
4. **`persistence/atomic_publish.py` (68%)** — adicionados testes para fallback após falha de hard link, preservação do destino existente, origem ausente, falha de cópia parcial e operação de link não suportada. Sem alteração de produção nesta frente.
5. **`domain/phase_validation.py` (70%)** — adicionados testes para estrutura, avisos sem início/chegada, tipo desconhecido, propriedades, rotas, limites, FOV, referências e regras/ações semânticas. Nenhuma alteração de produção foi feita; os testes exercitam contratos existentes.
6. **`persistence/json_document.py` (71%)** — além dos testes de envelope, foi corrigido um defeito de validação: `encode_document` aceitava `bool` e `float` como versão de schema (por exemplo, `True` e `1.5`), embora o decoder exija inteiro não booleano. Agora o encoder exige `str` não vazio para `kind` e inteiro positivo não booleano para `schema_version`; erros de tipo/decodificação JSON são convertidos em `PersistenceError`.
7. **`cooperation/codec.py` (73%)** — adicionados testes para configurações inválidas, slots/payload, emissor fora do roster, valores não finitos, vetor de papel, saída sem comunicação e emissor único. Sem alteração de produção nesta frente.

**Validação:** os testes foram adicionados à branch; ainda não foram executados neste ambiente. O sandbox não conseguiu clonar o repositório por indisponibilidade de resolução de `github.com`; portanto, não se declara suíte aprovada nem novos percentuais de cobertura. A execução CI será usada para validar a branch antes da integração. Não houve alteração de reward, fitness, penalidades, schema de banco ou dados de experimentos.


## Resultado de validação — auditoria das sete coberturas (2026-12-06)

- PR #18 integrado à `main` por squash: `db8f9c9` (`test(audit): expand coverage across seven modules`).
- CI #621 executou a suíte Python: **2.173 testes passaram e 33 subtests passaram em 58,95 s**. O CI #622, já incluindo os testes adicionais de objetivos/regras semânticas, também concluiu com sucesso a etapa da suíte Python.
- CI #623 executou a suíte sob `coverage --branch` e concluiu com sucesso a etapa que inclui o relatório dos sete módulos. Os percentuais atualizados devem ser transcritos do log do job após sua conclusão; não se devem estimar valores.
- O workflow agora mede e imprime cobertura de linhas e branches dos sete módulos auditados.
- O build Android não faz parte desta frente e não foi investigado, conforme escopo definido. A validação Python e o relatório de cobertura são os critérios usados aqui.


## Cobertura medida após a primeira integração — 2026-12-06

Execução CI #623: **2.175 testes aprovados, 33 subtests aprovados, 106,34 s**. O relatório combinado de linhas e branches para os sete arquivos ficou assim:

| Módulo | Cobertura | Linhas não cobertas | Branches parciais |
|---|---:|---:|---:|
| `curriculum/orchestrator.py` | 78% | 41 | 17 |
| `curriculum/dataset.py` | 100% | 0 | 0 |
| `evolution/topology.py` | 95% | 4 | 5 |
| `persistence/atomic_publish.py` | 100% | 0 | 0 |
| `domain/phase_validation.py` | 98% | 4 | 7 |
| `persistence/json_document.py` | 100% | 0 | 0 |
| `cooperation/codec.py` | 98% | 1 | 1 |
| **Total dos sete arquivos** | **92%** | **50** | **30** |

A leitura do relatório mostrou que o restante mais relevante estava concentrado no fluxo multi-geração do orquestrador: provider da próxima fase, rebind dos episódios, metadados e checkpoint de fronteira. PR #19 (`test(curriculum): cover orchestrator generation transitions`) foi aberto para exercitar esse caminho com população real; validação CI ainda em andamento. Nenhum código de produção foi alterado nessa segunda frente.

O build Android da CI #623 falhou em ` :app:compileDebugKotlin `; permanece fora do escopo desta auditoria, conforme pedido, e não foi investigado.


## Complemento do orquestrador — transição entre gerações (2026-12-06)

- PR #19 integrado à `main` por squash: `c17f000`.
- Adicionado teste de integração com `PopulationFactory` e episódios reais, exercitando duas gerações, avanço do scheduler, chamada do provider, rebind de episódios, preservação de cérebro/IDs, atualização de metadados e checkpoints de fronteira/final.
- CI #625 concluiu com sucesso a etapa Python instrumentada e o relatório de cobertura. A cobertura atualizada do orquestrador será registrada assim que o log final estiver disponível.
- Nenhuma alteração de produção nessa complementação.


## AUD-05 — Falhas JUnit Kotlin após correção de compilação (2026-12-06)

A execução 47646547874 compilou os testes Kotlin e executou 119 testes, dos quais 8 falharam. O relatório JUnit foi inspecionado. As falhas foram classificadas e corrigidas nesta revisão:

- EditorDraftEditingTest: a expectativa de colagem ignorava o bloco já existente no rascunho; os índices foram corrigidos para refletir a inserção ao final da lista.
- EditorDraftEditingTest: ao mudar para um elemento circular, o raio calculado era materializado como override explícito. Agora o raio padrão permanece derivado do tipo e das dimensões; somente raios personalizados são overrides.
- PersistedGridDraftRoundTripTest e SavedPhaseEditorMetadataParsingTest: a serialização gravava o raio calculado como personalizado. toParams() agora inclui radius somente quando existe radiusOverride; raios personalizados continuam preservados.
- EditorDraftHierarchyTest: a expectativa foi corrigida. Ao excluir uma das duas camadas adicionais, permanecem a Principal e a outra camada (2 no total).
- EditorDraftPathDrawingTest: colisões de caminhos com bloqueadores eram ignoradas porque Path.blocksPath=false. A validação agora verifica interseção geométrica entre caminhos e elementos bloqueadores, usando a espessura física real do caminho.
- EditorDraftSensorTest: o cenário de perseguição não fornecia o alvo obrigatório; o fixture agora declara um ID de alvo.
- HazardPropertiesDraftTest: o teste usava single() em um rascunho com três elementos; passou a inspecionar o bloco editado.

A correção não relaxa a validação de alvos de inimigos nem transforma caminhos em bloqueadores de navegação. A etapa JUnit deverá ser tornada bloqueante após confirmar os testes verdes em CI; o status geral do workflow, sozinho, não basta para declarar sucesso.

## AUD-05 — Validação das correções Kotlin e CI bloqueante (2026-12-06)

- CI #637 (run `47648249433`), no commit `35d29ae`, concluiu com sucesso.
- A suíte Python com cobertura de branches passou; o APK debug foi compilado e publicado; a tarefa Gradle `:app:testDebugUnitTest` terminou com sucesso.
- O artefato de relatórios JUnit foi publicado. A etapa Kotlin executou sem falhas nesta CI; por isso, a tolerância temporária a falhas foi removida do workflow.
- A etapa agora é bloqueante: qualquer falha em `:app:testDebugUnitTest` reprova o job antes da publicação do APK.
- A alteração do workflow precisa de uma nova execução de CI para validar também o novo comportamento bloqueante. Até essa execução, AUD-05 fica corrigido e com primeira validação verde, mas a mudança de política do CI ainda aguarda confirmação operacional.

## MEM-04 — Integração real da publicação voluntária com memória privada (2026-12-06)

A revisão da cobertura encontrou uma lacuna entre dois testes existentes: um teste unitário simulava o método de gravação privada, e outro verificava que _make_life conectava individual_memory; nenhum dos dois provava em conjunto que uma vida 2+X real persistia no SQLite privado uma evidência quando recusava publicá-la.

Foi acrescentado o teste test_2plusx_declining_publication_keeps_real_private_evidence em tests/test_example_run_a_to_b_make_life.py. O cenário usa a vida criada por _make_life, o banco individual real e a memória de chat real. A decisão negativa precisa deixar uma linha em local_knowledge e uma evidência em local_evidence, preservar a proveniência do indivíduo/episódio e não publicar mensagem no chat.

**Classificação:** lacuna de validação de integração, não defeito de produção confirmado. A correção de código não foi alterada porque a leitura do fluxo mostrou que _queue_collective_publication registra a evidência privada antes de enfileirar a oportunidade. A nova prova automatizada aguarda CI #639; somente após sua execução o requisito de persistência privada 2+X poderá ser marcado como validado. A medição de custo por tick e taxa de publicação em execução real continua pendente.

## AUD-05 — Ajuste da expectativa de alcance do sensor inimigo (2026-12-06)

A primeira execução com JUnit bloqueante (CI #638, commit 7f7570b) revelou 1 falha entre 119 testes: EditorDraftSensorTest.enemySensorRejectsNonPositiveRangeAndOutOfRangeFov, na asserção de que alcance zero seria inválido.

A comparação com o contrato já existente em grid_phase.py (validação do enemy: detection_range finito e não negativo) e com EditorDraft.kt mostrou que zero é permitido intencionalmente. Um alcance zero representa detecção apenas no ponto de contato; o limite inválido é um valor negativo. A falha era uma expectativa desatualizada do teste, não um defeito de produção.

O teste foi ajustado para rejeitar -0.1 e renomeado para refletir o contrato. A validação de FOV acima de 360 graus permanece como caso inválido. A correção aguarda CI; não se alterou o contrato do motor nem o comportamento do editor.

## Auditoria de memória — rastreamento estático dos produtores e identidades (2026-12-06)

**Base examinada:** código da main após o commit 840e2d0. Esta etapa é estática; não abre nem altera bancos de experimentos.

| Camada/tabela | Produtor observado | Identidade e deduplicação observadas |
|---|---|---|
| `interpreted_semantic_evidence` (banco individual) | `SemanticKnowledgeMemory.interpret`, chamado pelo recebimento de mensagens no `EpisodeRunner` | `message_id` é único no banco individual. Repetição idêntica é ignorada; reutilização do mesmo ID com origem/conteúdo diferente gera `ValueError`. O `EpisodeRunner` também guarda IDs já interpretados durante a vida. |
| `semantic_evidence` e `semantic_contexts` (banco individual) | `SemanticMemory.record_outcome`, chamado uma vez pelo fluxo normal de `EpisodeRunner.step` quando a recompensa é diferente de zero | `semantic_evidence` é append-only com `evidence_id` autoincremental; `semantic_contexts` mantém agregados por hash de contexto. Não há chave única sobre indivíduo/geração/episódio/tick. O fluxo normal observado chama uma vez por passo, mas repetição externa da mesma chamada ainda pode acrescentar outra linha; não foi demonstrada como causa no executor. |
| `knowledge_records` e `knowledge_evidence` (herança central) | `PopulationMemoryManager.consolidate_and_release` a partir de `_export_for_consolidation` | `record_id` deriva da chave canônica; `evidence_hash` é chave primária. `consolidation_batches` usa identidade determinística de indivíduo+episódio. Agregados são reconstruídos a partir das evidências únicas. Para `semantic-relation`, a identidade da evidência coletiva deriva de remetente+episódio de origem+message_id, não do receptor; há teste para duas vidas receberem a mesma mensagem e consolidarem uma evidência. |
| `discoveries` e `discovery_evidence` (memória coletiva de descoberta) | `CollectiveMemory.classify_and_record` | A descoberta é escopada por fase/revisão/contexto/ID. `evidence_id` é hash da origem, geração, episódio, tick e conteúdo observado. A confirmação independente conta `individual_id` distintos, não quantidade de visitas do mesmo indivíduo. |
| `cell_observations` e `collective_messages` (conhecimento espacial/chat) | `WorldKnowledgeMemory` | `collective_messages.message_id` é autoincremental no banco compartilhado. O TTL arquiva e apaga mensagens na mesma transação quando o depósito compartilha o SQLite. |
| `context_aggregates`, `context_aggregate_batches`, `discrete_events` e `archive_cursor` (depósito de experiências) | `CollectiveExperienceDeposit.archive_in_transaction` | Eventos discretos têm chave primária `(map_id, message_id)`. Agregados usam cursor por mapa; o cursor e o arquivamento participam da transação de expiração do chat, impedindo reaplicação após commit. |

**Correção de nomenclatura do plano:** não foi encontrada tabela `world_facts` em `src/` na main examinada. A camada espacial atual usa `cell_observations` e `collective_messages`; descobertas globais usam `discoveries`/`discovery_evidence`. `semantic-relation` também não é tabela independente: é um valor de `kind` em `knowledge_records` e `knowledge_evidence`.

**Conclusão parcial:** o caminho de interpretação de mensagens recebidas e a consolidação canônica de `semantic-relation` possuem proteções explícitas contra a duplicação da mesma mensagem entre receptores. O depósito de chat também tem cursor e transação para não reaplicar mensagens arquivadas. Ainda não há evidência suficiente para explicar o banco histórico de 1,7 GB nem para atribuir a causa a uma dessas camadas.

**Pendências que exigem evidência adicional:** (1) obter o banco preservado e o commit/schema exatos que o produziram; (2) comparar contagens por tabela, chaves e intervalos de origem; (3) decidir, com teste de contrato, se `SemanticMemory.record_outcome` precisa ser idempotente para repetição da mesma origem/episódio/tick. Não criar índice ou migrar dados antes dessa decisão, pois o histórico é append-only e observações distintas precisam continuar separadas.

### Retificação de AUD-02/AUD-04 — nomenclatura e código vigente (2026-12-06)

O trecho de AUD-02 que mostrava a identidade textual delimitada por dois-pontos é histórico e não representa mais a implementação atual. Na main examinada, `_export_for_consolidation()` monta um objeto JSON estruturado com namespace `collective-message`, `sender_id`, `episode_id` e `message_id`, e calcula seu digest. Isso evita colisões por concatenação ambígua, como IDs que contenham dois-pontos.

A afirmação de AUD-04 também foi reavaliada contra a main atual: a busca no código de `src/` por `world-fact`, `world_fact`, `world-facts` e usos de `message_type` com esse tipo não encontrou produtor nem consumidor. As únicas ocorrências localizadas estão no texto histórico de AUDITS.md. Portanto, **não há base atual para atribuir a multiplicação a um caminho de `world-fact`**; a referência antiga fica preservada como histórico, mas está supersedida por esta verificação.

Isso é diferente do nome de tabela `world_facts`: também não existe tabela com esse nome no schema atual. A camada espacial usa `cell_observations`/`collective_messages`, e a memória global de descobertas usa `discoveries`/`discovery_evidence`.

## Validação final das correções Kotlin e do fluxo MEM-04 — CI #640 (2026-12-06)

- Commit validado: `840e2d026372d41786a18d3e5ea2083db8c7b2bd` (`test(android): align enemy detection range boundary`).
- CI #640: [execução](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47649310666) terminou com sucesso. Suíte Python: **2.180 testes e 33 subtests aprovados**. Build Android debug: `BUILD SUCCESSFUL`. JUnit/Kotlin: tarefa `:app:testDebugUnitTest` concluída com sucesso, cobrindo os **119 testes** sem falhas.
- O teste `EditorDraftSensorTest` foi corrigido para rejeitar alcance negativo (`-0.1`), não zero. O contrato Python em `grid_phase.py` e o próprio `EditorDraft` aceitam `detection_range = 0`; zero significa alcance nulo, não configuração inválida. O teste de FOV acima de 360° continua rejeitando o valor.
- A CI #638 e a CI #639 foram reprovadas corretamente pela etapa JUnit bloqueante, cada uma por essa expectativa desatualizada. A CI #640 demonstra que a correção removeu a falha e que `continue-on-error` não é mais necessário.
- **AUD-NEW-02/AUD-NEW-05:** etapa JUnit/Kotlin agora é bloqueante e validada; as oito falhas originais e a falha residual do limite do sensor foram resolvidas. Não reabrir o estado informativo anterior.
- **MEM-04:** o teste de integração 2+X que usa memória individual SQLite real passou na CI #639 e novamente na #640. A persistência privada quando a publicação é recusada está validada. Permanecem pendentes apenas custo por tick e taxa de publicação em execução real.
- **AUD-NEW-03:** a CI #640 voltou a exercitar `atomic_publish.py` em Linux (91% de cobertura de linhas no relatório selecionado). O teste real em Android/Termux continua pendente; não inferir disponibilidade de `renameat2` no dispositivo a partir do runner Linux.

## Auditoria de continuidade do ciclo populacional — seis frentes (2026-12-06)

**Origem:** branch `audit/continuation-six-fronts`, commit `772daabb`. O plano foi trazido para a `main` e reavaliado contra o código atual, sem importar conclusões antigas como fatos confirmados.

| Frente | Área | Estado atual | Próxima verificação |
|---|---|---|---|
| 1. Herança de conhecimento | `population_memory.py`, `_make_life` | Revisão estática confirmou que as referências herdadas do pai são copiadas para o filho e que snapshots do pai vivo são tratados separadamente. O caminho de três gerações ainda não tinha teste direto; foi acrescentado `test_2plusx_inheritance_is_transitive_across_three_generations`. | Aguardar CI; depois verificar que os dois contextos semânticos (avô e pai) chegam ao neto. |
| 2. Consolidação e liberação | `consolidate_and_release`, executor A→B | Não revalidada nesta continuação. A observação antiga de que o encerramento normal consolida somente o vencedor precisa ser conferida contra todos os caminhos atuais de saída. | Rastrear morte, vitória, limite de rodadas, interrupção e encerramento solicitado. |
| 3. Recuperação após interrupção | `run_recovery.py`, diário e executor | Não concluída. A existência de diário/checkpoint não prova retomada integral de vidas e bancos individuais. | Mapear estados restaurados, estados reconstruídos e dados ainda existentes somente nos bancos individuais. |
| 4. Isolamento entre experimentos | diretórios, bancos e identificadores | Não concluída. Diretório derivado do experiment_id e recusa de banco não vazio são proteções parciais, não prova de isolamento total. | Verificar caminhos customizados, normalização de IDs, instâncias simultâneas e ausência de importação entre experimentos. |
| 5. Seleção e reprodução | Alfa, arquivo comportamental e linhagem | Não concluída. Nenhuma mudança em fitness, reward, penalidades ou regras de seleção foi autorizada por esta frente. | Rastrear congelamento de candidatos, nascimento durante rodada, escolha de pai e injeção aleatória. |
| 6. Persistência de checkpoints | checkpoint de geração e diário | Não concluída. Há mecanismos distintos, mas a consistência entre eles em falhas intermediárias ainda não foi demonstrada. | Verificar atomicidade, ordem de escrita, idempotência, recuperação e estados parciais. |

**Regra de execução:** seguir as frentes na ordem 1→6. Cada achado deve ser classificado como comportamento correto, defeito confirmado, risco potencial ou evidência insuficiente. Corrigir somente defeitos confirmados e acrescentar teste de regressão antes de encerrar cada frente. Não alterar fitness, reward, penalidades ou política de vida como atalho.

**Limite de dados:** o snapshot histórico `exp005-open-audit` reportou `heritage.sqlite3` com aproximadamente 1,7 GB, mas o arquivo não foi localizado na Library nem no Dropbox acessível nesta sessão; a branch `audit/exp005-open-2100` também não existe entre as branches remotas atuais. A causa do volume histórico não pode ser confirmada sem o banco e o commit/schema que o produziu.

### Frente 1 — hipótese de perda de referência após consolidação tardia do ancestral

A leitura de `load_inheritance()` revelou um cenário ainda não coberto: um filho pode receber um snapshot `live-*` enquanto o pai está vivo; se o ancestral consolidar depois, os hashes do snapshot passam a constar em `knowledge_evidence`. Na próxima geração, o filtro pode descartar o snapshot por já estar publicado, embora o pai ainda não possua uma referência canônica em `individual_knowledge_refs` para aquele registro. Nesse cenário, o descendente seguinte pode deixar de receber o conhecimento.

Foi acrescentado `test_2plusx_live_snapshot_remains_inheritable_after_ancestor_consolidates`, reproduzindo avô vivo → nascimento do pai → consolidação do avô → nascimento do neto enquanto o pai ainda está vivo. O teste aguarda CI antes de classificar a hipótese como defeito confirmado e implementar a reconciliação da referência canônica.

### Frente 1 — defeito confirmado e correção da referência canônica após consolidação tardia (2026-12-06)

A CI #642 reproduziu a hipótese: `test_2plusx_live_snapshot_remains_inheritable_after_ancestor_consolidates` falhou porque o neto recebeu zero contextos semânticos. O avô consolidou a evidência depois do nascimento do pai; o snapshot `live-*` foi filtrado como já publicado, mas a referência canônica não havia sido ligada ao pai.

Correção em `PopulationMemoryManager.load_inheritance()`: antes de consultar as referências do pai, o método verifica quais evidências dos snapshots ativos já existem em `knowledge_evidence`. Para cada snapshot publicado, liga o pai ao `knowledge_records` canônico correspondente e, na mesma transação, copia essa referência para o filho. O protocolo é idempotente (`INSERT OR IGNORE`) e não copia payload nem evidência. Hashes imutáveis são considerados publicados pela existência; `learned-skill`, cujo hash estável admite atualização, continua comparando `recorded_at`.

Regressão original preservada. A correção aguarda CI #643; não marcar a frente 1 como concluída até o cenário tardio e a cadeia de três gerações passarem juntos.

### Frente 1 — reconciliação de aprendizado local já publicado por um descendente

A revisão do primeiro ajuste revelou um segundo caminho da mesma classe: o pai pode produzir evidência local; um primeiro filho a herda e consolida; o pai continua ativo e tem um segundo filho. Como a evidência local do pai já aparece em `knowledge_evidence`, o filtro de evidência publicada pode omiti-la da herança do segundo filho, mesmo sem uma referência canônica registrada para o pai.

Foi acrescentado `test_2plusx_parent_local_evidence_published_by_sibling_is_still_inherited`. O fluxo de `load_inheritance()` agora também reconcilia, durante a criação do descendente, registros vivos cujo conjunto de evidências já está totalmente publicado: cria as referências canônicas para o pai e para o filho, sem duplicar evidências nem payload. A nova regressão aguarda CI #644.

### Frente 1 — evitar dupla contagem em snapshots parcialmente publicados

Foi acrescentado um cenário de fronteira para snapshots que contêm uma evidência já consolidada por um ramo irmão e outra ainda inédita. Nesse caso, o snapshot inteiro não pode ser descartado, mas somar seu payload completo ao registro canônico duplica a parcela publicada.

O teste `test_partial_published_semantic_relation_snapshot_merges_only_unpublished_evidence` constrói duas evidências de uma mesma relação, publica apenas a primeira por um irmão e exige que o descendente receba contagem 2 (não 3) e retenha somente a segunda evidência no snapshot local. `load_inheritance()` agora reconstrói o delta dos agregados conhecidos (`semantic-context`, `semantic-relation`, `learned-skill` e `transition-evidence`) a partir das evidências ainda não publicadas. A validação aguarda CI #645.

### Frente 2 — destino dos bancos de vidas ainda ativas ao encerrar o executor

Rastreamento atual confirmou que vidas encerradas por morte são consolidadas/liberadas, e a vida vencedora também é consolidada. As demais vidas que ainda estão ativas no momento em que a execução global termina **não** são consolidadas; seus bancos individuais permanecem no disco. Isso não é perda silenciosa: o resumo final contém `active_individual_databases` (ID → caminho) e `individual_database_count`. O executor também recusa reutilizar um diretório de memória não vazio.

Foi reforçado o smoke test real 2+X para verificar que os caminhos de todas as vidas ainda ativas aparecem no resumo e que os arquivos SQLite existem. **Classificação provisória:** retenção explícita de bancos ativos, não defeito de persistência. A decisão de consolidar também vidas ainda vivas no encerramento global é de política do experimento; não foi alterada sem contrato explícito.

### Frente 3 — recuperação após interrupção no executor A→B

O executor `run_a_to_b_population` não instancia `RunRecoveryJournal` nem `GenerationCheckpointRepository`. Ele grava um resumo com `stop_reason=interrupted` quando recebe `KeyboardInterrupt`, preserva os bancos individuais ativos e recusa reabrir diretório de memória não vazio. Portanto, **não oferece retomada da população após reinício**; o `RunRecoveryJournal` é usado por outros caminhos (`EvolutionCoordinator`/serviço), não por este executor.

**Classificação:** limitação funcional confirmada, não corrupção de dados. Os bancos ativos e seus caminhos são preservados, mas o estado da população não é reconstruído. Não implementar retomada parcial fingindo continuidade; uma retomada real exigiria checkpoint consistente de população, estado de cada vida, cursor de mensagens e vínculos de memória.

### Frente 4 — identificador de experimento seguro e diretório de memória não reutilizável

A leitura do CLI encontrou que `experiment_id` era interpolado diretamente em `artifacts/{experiment_id}` após apenas `lower()`. Valores como `../escape` ou `nested/name` podiam escapar da raiz padrão de artefatos. A correção adiciona `_normalize_experiment_id()`, aceita apenas ASCII alfanumérico, `_` e `-`, e normaliza para minúsculas antes de usar o ID em caminhos e metadados.

Também foram adicionadas regressões que garantem que IDs inválidos são recusados antes de criar arquivos, que a normalização é consistente e que um diretório de memória não vazio é recusado sem tocar no conteúdo existente. A concorrência simultânea sobre o mesmo diretório vazio continua como risco separado; a verificação atual de diretório não é um lock interprocesso.

### Frente 1 — cobertura dos quatro agregadores com evidência parcialmente publicada

Além do caso de `semantic-relation`, foi acrescentado um teste parametrizado por cenário para `semantic-context`, `learned-skill` e `transition-evidence`. Cada cenário publica a primeira evidência por um ramo irmão, mantém a segunda inédita no snapshot do pai e exige que o filho receba a soma correta sem duplicar a primeira evidência.

Com isso, os quatro ramos de `unpublished_delta()` passam a ter cobertura de integração. A nova validação aguarda CI #648.

### Frente 4 — exclusão mútua entre execuções no mesmo diretório

A verificação de diretório não vazio impedia reutilização sequencial, mas duas instâncias poderiam passar pela verificação simultaneamente antes de qualquer uma criar o primeiro SQLite. Isso deixava uma janela de corrida para colisão de slots e bancos.

Foi acrescentado o lock interprocesso `.run.lock` (POSIX `flock`; Windows `msvcrt`). O arquivo de lock é ignorado na verificação de dados do experimento, permanece como marcador inofensivo e o lock do sistema operacional é liberado quando o processo fecha o handle ou termina. A aquisição ocorre antes de criar log, bancos ou população; uma segunda execução sobre o mesmo diretório falha sem iniciar.

Teste `test_memory_directory_lock_blocks_concurrent_runs_and_releases` verifica exclusão mútua e liberação. A correção aguarda CI #649.


## Auditoria — compatibilidade das penalidades com a regra de exploração A→B (2026-12-06)

**Regra de domínio confirmada pelo usuário:** B é oculto ao indivíduo. Escolher uma direção, explorar uma área que não contém B, retornar por uma célula ou não produzir uma descoberta global não constitui erro. As únicas situações que justificam penalidade são comportamento comprovadamente sem propósito (andar a esmo/repetição improdutiva) e estagnação real (ficar sem agir).

### Achados confirmados no código

1. **Pressão por ausência de descoberta global (exploration.pressure): mecanismo válido no contexto de herança espacial.** O usuário esclareceu que o indivíduo nasce com o mapa herdado. Portanto, a novidade relevante não é simplesmente visitar uma célula que ele nunca percorreu pessoalmente, mas contribuir com descobertas que ainda não constam do conhecimento coletivo/linhagem. A ausência de novas descobertas globais pode ser usada como pressão por contribuição nova; isso não equivale a punir uma direção de exploração. Retirada a classificação anterior de incompatibilidade. Como o regime contextual atual desliga essa pressão, é necessário preservar/reavaliar esse sinal ao ajustar o regime padrão.
2. **Terceira entrada na mesma célula (cell.repeated, -30): critério insuficiente.** No regime legacy, a terceira entrada na célula dispara a perda independentemente de evidência de que a repetição seja improdutiva. Retornar a uma célula pode fazer parte de exploração e não prova andar a esmo. Não usar a contagem isolada como punição.
3. **Inatividade (inactivity.penalty, -50): critério mais estreito.** O código só conta passo parado quando a distância é praticamente zero e o vetor de ação é praticamente zero, por dez passos. Isso corresponde a ausência de comando e deslocamento; um comando bloqueado não é classificado como inatividade por esse contador.
4. **Planejamento contextual / D9 (aimless_repetition): mecanismo alinhado em princípio.** A penalidade só é aplicada após dez ocorrências consecutivas classificadas como repetição conhecida improdutiva. Ações neutras/obstruídas interrompem a sequência. Porém, RepetitionTracker considera reentrada em célula visitada nos últimos dez passos como repetição; é necessário validar se esse sinal, sozinho, distingue laço sem propósito de retorno exploratório legítimo antes de considerar D9 definitivamente correto.
5. **path.wrong: sem produtor identificado.** Não deve ser usado para classificar direção ou rota no cenário B oculto.

### Configuração efetiva do A→B

run_a_to_b_population.py fixa contextual_planning=True, mas resolve a ausência de --penalty-regime para legacy. Portanto, o executor A→B padrão mantém ativos justamente os mecanismos 1 e 2, apesar do planejamento contextual estar ligado. **Correção aplicada nesta branch:** o executor A→B agora escolhe contextual quando --penalty-regime não é informado. O regime legacy continua disponível apenas quando solicitado explicitamente. O teste de configuração padrão foi atualizado para exigir contextual. A execução dos testes ainda está pendente.

**Classificação revisada:** item 1 é mecanismo válido dada a herança do mapa; item 2 é incompatibilidade confirmada porque penaliza reentrada sem evidência de improdutividade; item 3 é comportamento limitado, não falha confirmada; item 4 requer validação semântica; item 5 permanece capacidade sem produtor, não erro ativo.


### Frente — crescimento de evidências em SemanticMemory (verificação de fluxo)

A busca por chamadas identificou um único ponto de gravação de produção: EpisodeRunner.step() chama semantic_memory.record_outcome() uma vez ao final de cada passo, usando a observação-base, recompensa, individual_id, generation, episode_id e world.tick. O método grava uma evidência por chamada e a tabela não impõe unicidade nessa combinação. Entretanto, o fluxo normal avança o tick em cada step e não foi encontrado retry que reapresente o mesmo evento/tick. Portanto, a ausência de UNIQUE não comprova duplicação no fluxo normal. **Classificação atual: risco de idempotência em chamada repetida externa/recuperação, não defeito confirmado.** Não adicionar deduplicação até identificar um caminho real de repetição e definir a identidade correta de um evento legítimo.


### Retificação após esclarecimento sobre herança espacial (2026-12-06)

O indivíduo recebe o mapa herdado ao nascer. Assim, a ausência de descoberta global tem significado: a exploração pessoal de uma região já conhecida pela população/linhagem não representa contribuição de conhecimento novo. A pressão global não deve ser removida sob a justificativa de que o indivíduo pode estar explorando algo desconhecido para si. O ajuste do regime padrão deve remover a punição simplista por reentrada em célula, mas preservar a pressão de contribuição global, salvo decisão explícita diferente do usuário.


### Ajuste após a retificação da herança (2026-12-06)

- Mantida a pressão global também no regime contextual: EpisodeRunner.step() agora avança ExplorationPressureTracker nos dois regimes e registra exploration.pressure como consequência coletiva nos dois.
- A penalidade automática cell.repeated (-30 na terceira entrada) continua exclusiva do regime legacy. O regime contextual continua usando D9 para repetição improdutiva e não aplica o -50 legado de inatividade.
- O cabeçalho do executor e os testes foram atualizados para declarar/esperar pressão global ativa. Testes ainda não executados nesta sessão.


## Revisão completa da branch contra REGRAS_DO_PROJETO.md (2026-12-06)

**Escopo:** comparação de `audit/penalty-domain-rule-2026-12-06` com a `main` atual e inspeção dos sete arquivos alterados, além dos contratos de pontuação, planejamento D8/D9, rastreador de repetição e pressão global. A branch estava divergente: 19 commits à frente e 6 atrás; merge-base `5e95fc8b1d0244b58fb98d4d0fae36daa0475e9c`, base `main` `3fa26ecdf8f48c2b97a353a3cce0e5173f4004fa`.

### Conflitos confirmados com as regras

1. **D9 classifica reentrada recente como prova suficiente de laço.** `RepetitionTracker.observe()` retorna `REENTRY` sempre que a célula de chegada está na janela recente, exceto quando há célula inédita, informação nova ou coerência com destino conhecido. `build_action_assessment()` transforma esse estado diretamente em `repeated_known_unproductive_behavior`. A própria documentação do módulo diz que reentrada na janela é condição de repetição. Isso contradiz a regra 2.1 e os limites da regra 2.5: retorno por uma célula pode integrar exploração, missão, desvio ou tentativa legítima e, isoladamente, não prova falta de propósito. O planejamento também impede que um laço seja coerente com o plano. **Classificação: conflito confirmado de critério; requer evidência contextual adicional e regressões de retorno legítimo.**

2. **Regime contextual omite a punição de inatividade obrigatória.** Em `EpisodeRunner.step()`, o contador de dez passos sem movimento e sem comando só aplica `inactivity.penalty = -50` quando o regime é `legacy`. O teste `test_contextual_regime_has_no_inactivity_penalty_or_warning` afirma explicitamente que o regime contextual não deve aplicar a penalidade. Isso contradiz a regra 2.2, que não limita o -50 a um regime. **Classificação: conflito confirmado entre implementação/teste e regra normativa.**

3. **Regime contextual omite o -30 condicional da terceira entrada.** A chamada a `apply_repeated_cell_penalty()` só ocorre em `legacy`; em `contextual`, a terceira entrada não é avaliada para a penalidade contextual. A regra 2.1 não manda eliminar o -30: exige aplicá-lo somente quando o contexto confirmar improdutividade, protegendo missão, plano coerente, tentativa legítima, desvio e interação. O regime legacy, por sua vez, continua aplicando -30 apenas pela contagem, sem essa proteção. **Classificação: conflito confirmado nos dois lados: ausência no contextual e critério simplista no legacy.**

4. **D9 é opcional e pode ficar totalmente desligado.** `EpisodeRunner.step()` só chama `_assess_planning()` quando `contextual_planning_enabled` é verdadeiro. O regime de penalidades e o planejamento são flags independentes; o teste de regime contextual não ativa planejamento. Portanto, escolher `contextual` não garante que D9 esteja em operação. No executor A→B atual, o planejamento é ativado separadamente, mas o contrato geral do runner não garante isso. **Classificação: lacuna de configuração/contrato; exigir configuração explícita ou validar incompatibilidade.**

5. **Documentação interna contraditória.** A docstring de `penalty_regime` ainda descreve contextual como “sem -30, -50 e pressão”, embora a branch tenha mantido a pressão nos dois regimes e o teste espere isso. A descrição deve refletir o comportamento real e, após a correção normativa, não deve declarar -30/-50 simplesmente desligados. **Classificação: defeito documental confirmado.**

### Conformidades verificadas

- A pressão global é avançada nos dois regimes. `report_discovery()` reinicia o rastreador somente quando a classificação global aceita uma nova descoberta espacial (`is_new`), consistente com o mapa herdado e com o requisito de contribuição nova para a população.
- A pressão não revela coordenadas de B nem uma rota ao indivíduo. O D8/D9 examinado usa ação, célula local e mapa individual; não consulta o objetivo oculto.
- Não foi localizado produtor ativo de `path.wrong` no fluxo examinado; a rota escolhida não é penalizada por não alcançar B.
- O executor A→B passa a escolher `contextual` quando `--penalty-regime` não é informado, e o teste de configuração padrão foi atualizado. Isso corrige o default do executor, mas não resolve os conflitos de critérios descritos acima.
- A sequência D9 não é apagada automaticamente só por trocar o plano; ações neutras/obstruídas zeram a sequência. Esse aspecto está alinhado com a regra de não permitir que replanejamento cosmético apague evidência.

### Validação e decisão

- A branch altera sete arquivos: `CHANGELOG.md`, `RESUME_SESSION.md`, `docs/AUDITS.md`, `episode.py`, `run_a_to_b_population.py` e dois testes.
- Os próprios registros da branch declaram que os testes ainda não foram executados nesta etapa. Esta revisão foi estática via conteúdo remoto do GitHub; não foi executado pytest nem CI nesta revisão.
- **Não aprovada para integração.** Não fazer merge/rebase nem tratar a branch como compatível com as regras até resolver os conflitos confirmados e adicionar testes de regressão para: retorno legítimo dentro da janela D9; terceira entrada com contexto produtivo e improdutivo; inatividade após dez passos nos dois regimes; D9 ligado/desligado por configuração explícita; pressão global preservada.
- Nenhuma alteração de código, pontuação, reward/fitness ou política de seleção foi feita nesta revisão. A branch permanece isolada.


## Correção dos conflitos normativos de penalidades (2026-12-06)

**Implementado nesta branch, sem integrar à main:**

1. **D9 agora exige confirmação contextual explícita.** `RepetitionTracker` não promove reentrada em janela, imobilidade ou comando obstruído a repetição improdutiva. O sinal `confirmed_unproductive_repetition` é validado e encaminhado por `EpisodeRunner.step()` e `IndividualPlanner`. Ações novas, informativas, coerentes com plano, paradas e bloqueadas não são promovidas a D9.
2. **-30 condicional restaurado nos dois regimes.** A terceira entrada só chama `apply_repeated_cell_penalty` quando o mesmo passo tem confirmação D9 explícita. A contagem isolada não aplica penalidade nem alerta coletivo.
3. **-50 de inatividade ativo nos dois regimes.** O contador considera dez passos consecutivos sem deslocamento e sem ação relevante observada (item coletado, porta aberta, entidade ativada ou objetivo concluído). Um comando bloqueado não zera a contagem. A inatividade não é enviada também à D9, evitando duplicação do mesmo comportamento.
4. **Pressão global preservada nos dois regimes.** O tracker continua avançando e a evidência `inactivity.penalty` passou a ser reconhecida como evidência coletiva em ambos os regimes.
5. **Regimes e documentação alinhados.** A docstring de `penalty_regime`, `docs/ENGINE.md` e a tabela normativa de D9/D10 em `docs/PROJECT.md` foram atualizadas. Os registros antigos em PROJECT permanecem como histórico, subordinados às regras atuais.

### Testes de regressão adicionados/atualizados

- Reentrada recente sem prova permanece neutra.
- Reentrada com confirmação explícita pode alimentar D9.
- Imobilidade e comando bloqueado não podem ser promovidos a D9.
- D9 aplica -1 após dez confirmações consecutivas.
- Terceira entrada sem prova não aplica -30 em nenhum regime.
- Terceira entrada com confirmação contextual aplica -30.
- Inatividade aplica -50 após dez passos em ambos os regimes.
- Pressão global continua ativa em ambos.

**Limite importante:** o motor não inventa a confirmação de improdutividade a partir de movimento ou ausência de descoberta. O chamador só deve passar `confirmed_unproductive_repetition=True` quando tiver evidência contextual independente. No fluxo A→B padrão, nenhum classificador privilegiado consulta B oculto para produzir esse sinal. Sem prova, não há D9 nem -30; isso é intencional para obedecer às regras e evitar falsos positivos.

**Validação:** alterações publicadas na branch; pytest/CI ainda pendentes nesta atualização. Não houve mudança na recompensa +2/0, herança, fitness, seleção ou localização da missão.


### Complemento — proteção de plano coerente e ação relevante

- `IndividualPlanner` agora trata progresso em direção ao destino declarado pelo próprio indivíduo como coerência de plano mesmo quando o destino ainda é desconhecido. Uma confirmação D9 externa não sobrepõe uma tentativa coerente de cumprir a missão.
- `EpisodeRunner.step()` expõe `action_relevant=True` para que o chamador proteja espera ou ação contextual necessária sem deslocamento. Eventos observados de coleta, abertura, ativação e conclusão também reiniciam o contador.
- Teste de regressão cobre a proteção de tentativa coerente rumo a destino desconhecido e o reset da inatividade por ação relevante.


### Estado de validação após as correções

A revisão final da referência remota confirmou a branch em `868ee74d37210b22430a1550571398f67eb8cea1`. O compare com `main` reporta 50 commits à frente e 6 atrás. O status combinado do commit não contém checks e não há workflow de push associado: o workflow atual só executa push na `main` e pull request. Nenhum PR foi aberto e nenhum teste foi executado nesta sessão. Portanto, as regressões estão escritas, mas permanecem **não validadas por execução**. Não fazer merge ou rebase sem primeiro reconciliar os seis commits de diferença.


## Auditoria do motor de exploração e pressão de descoberta (2026-12-06)

**Referência normativa:** `REGRAS_DO_PROJETO.md` da `main`, copiada integralmente para esta branch antes desta revisão. O eixo da análise é a exploração e a produção de conhecimento; a missão final não é critério para julgar ações exploratórias.

### Achado E-001 — pressão global ignora descobertas semânticas válidas

**Classificação: conflito confirmado com a regra 2.4 e com a regra 4; correção necessária.**

- `EpisodeRunner.step()` produz descobertas semânticas globais para `item.collected`, `door.opened`, `entity.activated` e `objective.completed`, além das descobertas espaciais `spatial-cell:x:y`.
- `EpisodeRunner.report_discovery()` reinicia `ExplorationPressureTracker` somente dentro da condição `discovery_id.startswith("spatial-cell:")` e somente quando `is_new` é verdadeiro.
- Consequentemente, uma descoberta global nova e válida de item, porta, entidade ou objetivo pode conceder o reconhecimento de descoberta, mas não reinicia a pressão de exploração. O indivíduo pode ser penalizado por -10 apesar de ter produzido conhecimento global novo.
- Isso reduz exploração a descoberta de célula espacial e contradiz o contrato de pressão por ausência de **nova descoberta global válida**, assim como a definição mais ampla de exploração como investigação e produção de conhecimento.

**Comportamento esperado:** qualquer descoberta global válida, classificada como nova e pertencente ao indivíduo, deve ser considerada pela política de pressão de exploração. Descobertas conhecidas não devem reiniciar o contador. A implementação deve preservar a atribuição ao primeiro descobridor e não conceder bônus duplicado.

**Cuidados de implementação:** a pressão atual também registra célula, distância desde a origem e usa essa distância para calcular o intervalo. Descobertas sem posição espacial não podem ser forçadas artificialmente a fornecer coordenadas ou distância. Será necessário separar o evento de contribuição global (que reinicia o relógio) da amostra espacial (que pode atualizar métricas geométricas), sem introduzir pistas sobre o objetivo nem dependência dele.

**Validação pendente:** adicionar testes para descoberta espacial nova, descoberta semântica nova, descoberta conhecida e múltiplas descobertas no mesmo passo; executar a suíte antes de considerar a correção concluída. Nenhum código foi alterado por este achado nesta etapa.

### Observação E-002 — intervalo da pressão mistura relógio de descoberta com distância geométrica

**Classificação: risco de desenho confirmado; sem mudança normativa automática.**

- `ExplorationPressureTracker.threshold` calcula o intervalo como metade da distância da última célula verde à origem (ou da média das amostras), e `advance()` usa esse valor como quantidade de passos sem descoberta.
- A distância geométrica desde A é, portanto, convertida diretamente em tempo de tolerância. Uma descoberta mais distante aumenta o intervalo até a próxima penalidade; uma descoberta próxima pode reduzi-lo. Isso não mede o tempo ou a cadência de produção de conhecimento e pode fazer a pressão variar por geometria, não pela qualidade ou pelo ritmo da exploração.
- A amostragem acrescenta repetidamente a mesma `last_green_distance` em ticks múltiplos de `sample_interval`, mesmo sem uma nova descoberta, o que pode dar peso repetido à mesma amostra.

**Decisão pendente:** auditar o histórico de intenção e os testes deste mecanismo antes de alterar a fórmula. Não substituir por uma constante nem por uma nova heurística sem confirmar o comportamento esperado com o responsável pelo projeto.

### Alinhamento de branch

- A branch estava divergente de `main`: 53 commits à frente e 7 atrás; merge-base `5e95fc8b1d0244b58fb98d4d0fae36daa0475e9c`.
- A regra normativa atualizada foi copiada integralmente de `main` para esta branch. Não houve merge, rebase ou alteração forçada de histórico.


### Correção do achado E-001 — descobertas semânticas reiniciam a pressão (2026-12-06)

**Implementado nesta branch:**

- Adicionado `ExplorationPressureTracker.record_discovery(tick=...)`, que reinicia o relógio e o ciclo de penalidades sem exigir coordenadas.
- `record_green()` continua registrando a geometria de uma descoberta espacial e também reinicia o relógio geral.
- `EpisodeRunner.report_discovery()` agora reinicia a pressão para qualquer descoberta global classificada como nova e válida. Para descoberta espacial, mantém também a amostra de célula/distância; para descoberta semântica, não inventa posição nem altera a referência geométrica.
- Descobertas classificadas como conhecidas não reiniciam a pressão.
- Adicionados testes unitários do tracker e testes de integração do `report_discovery()` para descoberta semântica nova e conhecida.

**Validação:** testes adicionados, mas ainda não executados nesta sessão. O achado E-001 fica corrigido estaticamente e aguarda execução de pytest. A regra de pressão continua sem usar a missão ou qualquer dado de localização do objetivo.


### Achado E-003 — D9 e -30 não têm produtor automático de evidência no fluxo de população

**Classificação: lacuna funcional confirmada; não corrigida por heurística nesta etapa.**

- `EpisodeRunner.step()` aceita `confirmed_unproductive_repetition`, mas o valor padrão é `False`.
- `IndividualPlanner.assess()` e `RepetitionTracker.observe()` apenas encaminham/consomem esse sinal; não produzem a confirmação a partir de uma avaliação autônoma do comportamento.
- O executor populacional configura o planejamento contextual, mas o fluxo normal de decisão chama o passo com a ação, sem fornecer uma confirmação contextual de improdutividade. Os testes que acionam D9 passam `True` diretamente.
- Como consequência, no fluxo normal, D9 (-1 após dez confirmações) não é acionada e a penalidade -30 condicional na terceira entrada também permanece inativa.

**Por que não foi criada uma heurística automática agora:** reentrada, ausência de descoberta global, mudança de direção, exploração de região conhecida ou não alcançar um resultado imediato não provam andar a esmo. Um classificador precisa distinguir ciclo repetitivo sem finalidade de investigação legítima, uso do mapa herdado, teste de hipótese, desvio e interação. Usar apenas ausência de descoberta global duplicaria a pressão -10 e violaria a regra de não confundir avaliações.

**Próxima investigação necessária:** definir evidências observáveis e auditáveis de repetição improdutiva (por exemplo, repetição de sequência estado/ação/resultado sem mudança relevante, sem plano válido e sem interação), verificar como os indivíduos declaram/alteram planos e construir casos positivos e negativos antes de ligar o sinal no executor populacional. Nenhum dado do objetivo final pode entrar nessa classificação.

**Validação:** confirmado por inspeção estática dos contratos e do fluxo; testes ainda não executados. Não declarar D9 ou -30 plenamente operacionais até existir produtor contextual e regressões de exploração legítima.


### Achado E-004 — exploração em área conhecida era classificada automaticamente como sem propósito

**Classificação: conflito confirmado com o princípio de exploração como eixo central; correção implementada.**

- O planejador reconhecia como exploração contextualizada apenas um destino classificado como desconhecido. Quando o mapa herdado já continha a célula, o modo neural `explore` podia ser tratado como ação sem propósito, mesmo com deslocamento coerente com a intenção declarada.
- Isso confundia novidade espacial individual com investigação. Conhecimento herdado não significa que a área esteja esgotada: o indivíduo pode revisitar, testar hipóteses, procurar detalhes ou produzir informação sem entrar em uma célula inédita.
- Corrigido em `ContextualPlanning.assess()`: uma ação coerente com um plano explicitamente declarado como `explore` permanece purposeful mesmo se o destino já for conhecido. A proteção não se aplica quando existe confirmação contextual explícita de repetição improdutiva.
- Testes de regressão cobrem exploração de célula conhecida/herdada sem descoberta imediata e garantem que a confirmação explícita de ciclo improdutivo não seja mascarada pela intenção `explore`.
- Nenhuma regra de recompensa, pressão global, fitness, seleção, herança ou missão foi alterada.

**Limite preservado:** E-003 continua aberto. A correção impede um falso negativo na avaliação da exploração, mas não inventa um classificador automático para D9/-30. Reentrada, ausência de descoberta e intenção declarada isoladamente continuam insuficientes para provar andar a esmo.

### Achado E-005 — trocar o plano podia mascarar repetição sem evidência da ação

**Classificação: defeito confirmado no contrato D9; correção implementada.**

- `ContextualPlanning.assess()` incluía `replanned_action` diretamente na expressão de ação com propósito. Assim, declarar uma nova intenção podia zerar uma sequência D9 mesmo quando a ação executada não apresentava evidência exploratória, informativa, de necessidade ou de resposta a ameaça.
- Isso permitia que a simples troca de rótulo/intenção mascarasse comportamento repetitivo, contrariando o contrato de que replanejar é livre, mas não apaga evidência anterior por si só.
- Corrigido: replanejamento isolado não é classificado como purposeful e não reinicia a sequência. Se a ação executada produzir evidência contextual real, ela continua podendo ser purposeful e zerar a sequência. Se houver confirmação de repetição improdutiva, a sequência continua contando inclusive no passo de replanejamento.
- Adicionados testes para: (1) cinco repetições comprovadas, replanejamento sem evidência e mais cinco repetições gerarem D9; (2) replanejamento acompanhado de exploração coerente e evidenciada interromper a sequência.
- Nenhuma heurística automática nova foi criada para produzir confirmação D9; nenhuma ausência de descoberta ou objetivo foi usada como prova.

**Validação:** alterações e testes publicados na branch; pytest/CI ainda não executados nesta rodada.

### Achado E-006 — o plano exploratório podia ficar preso à direção provisória anterior

**Classificação: conflito confirmado com exploração adaptativa; correção implementada.**

- `IndividualPlanner.declare()` mantém o plano enquanto o modo não muda e o alvo provisório ainda não foi alcançado. Como o alvo é calculado a partir da direção da ação no momento da declaração, uma mudança posterior de direção pode deixar esse alvo obsoleto.
- `IndividualPlanner.assess()` considerava coerente apenas o movimento que aproximava o indivíduo daquele alvo antigo. Assim, uma mudança legítima de direção durante exploração podia ser classificada como ação sem propósito, apesar de o modo exploratório continuar ativo.
- Corrigido: movimento efetivo sob o modo `explore` é reconhecido como coerente com a intenção exploratória, mesmo que a direção mude antes de alcançar o alvo provisório. Passos sem deslocamento não recebem essa proteção. Confirmação contextual explícita D9 continua prevalecendo.
- Adicionado teste de regressão com mudança de direção antes de alcançar o alvo antigo.
- Não foi introduzida rota fixa, orientação pelo objetivo final ou recompensa por movimento. A classificação de repetição improdutiva continua separada e depende de evidência contextual.

### Achado E-007 — cobertura insuficiente do mapa espacial herdado no mapa de decisão

**Classificação: lacuna de teste; inspeção não encontrou falha funcional no fluxo atual.**

- O fluxo de herança consolida referências do pai, `load_inheritance()` entrega registros `spatial-cell`, `EpisodeRunner.spatial_map_knowledge` agrega esses registros e `_ensure_individual_map_seeded()` semeia o mapa privado antes do uso sensorial/planejamento.
- O teste existente verificava que o herdeiro conseguia consultar o histórico ancestral no `WorldKnowledgeMemory`, mas não verificava que a célula também estava presente no `IndividualSpatialMap` efetivamente consultado pelo agente.
- Adicionada uma asserção de integração: após receber `inherited_knowledge`, o herdeiro precisa reconhecer a célula ancestral via `heir.individual_map.knows()`.
- Não foi alterado o mecanismo de herança, nem compartilhado o mapa global. O indivíduo recebe somente os registros espaciais herdados destinados à sua vida.
- A validação dinâmica ainda depende de pytest/CI.

### E-003 — aprofundamento do produtor contextual (2026-12-06)

A inspeção do ciclo completo confirmou que o sinal continua sem produtor no executor normal e identificou duas restrições adicionais para a futura integração:

1. **CuriosityArchive não pode ser usado diretamente como prova de improdutividade.** Ele calcula novidade estatística de transições por assinatura quantizada de observação + ação + próxima observação, em um arquivo coletivo compartilhado pela população. A repetição de uma assinatura pode indicar familiaridade estatística, mas não demonstra ausência de finalidade; uma transição repetida pode fazer parte de uma investigação, teste controlado, interação ou uso legítimo de conhecimento herdado. A novidade do arquivo também é coletiva, enquanto D9 exige evidência contextual da vida/ação avaliada. Portanto, o arquivo pode ser fonte diagnóstica, nunca confirmação automática isolada.
2. **O sinal de confirmação é injetável, mas não é produzido pelo ciclo decisório.** `EpisodeRunner.step()` encaminha o booleano a `_assess_planning()` e `IndividualPlanner.assess()`; `run_a_to_b_population.py` chama `episode.step(action)` sem fornecer confirmação. A saída neural `plan_mode` declara uma intenção antes da execução, mas isso também não prova que a ação executada foi útil ou inútil.

**Restrição adicional encontrada para a futura integração:** `EpisodeRunner.decide()` declara o plano usando a ação neural antes de consultar os caminhos opcionais de replay de memória; se um replay substituir a ação retornada, o plano pode descrever a ação neural original enquanto `step()` avalia a ação efetivamente executada. Isso não gera punição hoje sem confirmação externa, mas um futuro classificador deve avaliar a ação final executada e sua consequência, não apenas a intenção/ação neural anterior. No executor A→B atual, os caminhos de replay foram previamente identificados como não configurados; registrar como risco de integração genérico, não como defeito operacional reproduzido nessa execução.

**Direção segura para E-003:** construir um avaliador local por indivíduo que compare sequências observáveis de estado, ação efetivamente executada e consequência, incluindo interação/eventos e estado do plano. A confirmação só poderá ocorrer após repetição persistente de um ciclo equivalente sem mudança relevante, sem investigação ou interação observável e sem progresso de uma intenção válida. A semelhança de transição, a célula conhecida, a falta de descoberta global ou a falta de deslocamento não bastam isoladamente. Devem existir regressões que garantam tanto a detecção de ciclos improdutivos comprovados quanto a preservação de exploração em células herdadas, mudanças de direção, revisitas investigativas, tentativas bloqueadas e interações.

**Estado:** E-003 continua aberto; nenhuma heurística foi conectada ao executor e nenhuma penalidade foi ativada por esta investigação. Inspeção estática apenas; pytest/CI não executados.


### E-009 — eventos de interação relevantes não protegiam a inatividade -50 (2026-12-06)

**Classificação: lacuna funcional confirmada; correção aplicada nesta branch.**

- `EpisodeRunner.step()` usa `produced_information()` para reconhecer ações relevantes mesmo quando não há deslocamento, evitando a penalidade -50 de inatividade.
- A lista anterior cobria coleta de item, abertura de porta e ativação de entidade, mas o próprio motor também emite `item.picked_up`, `item.dropped` e `item.pushed` em `CarrySystem`, além de `entity.defeated` em `NeutralizeEntityAction`.
- Esses eventos identificam o agente por `agent_id` ou `actor_entity_id`. Se ocorrerem sem deslocamento, a lista anterior não os reconhecia; o contador de inatividade podia avançar e aplicar -50 apesar da interação bem-sucedida.
- Corrigido `produced_information()` para incluir os quatro eventos e validar o ator responsável. Não foram incluídos eventos genéricos, colisões, comandos bloqueados ou eventos de outros agentes.
- Testes adicionados para as quatro interações e para rejeição de evento atribuído a outro indivíduo.

**Limite:** a correção protege eventos de sucesso já emitidos pelo motor. Não declara que qualquer evento ambiental seja ação relevante nem muda a regra de dez passos sem deslocamento e sem ação relevante.

**Validação:** teste escrito e código atualizado; pytest/CI ainda não executados.


### E-002 — rastreamento histórico da fórmula da pressão (2026-12-06)

A leitura do histórico Git confirmou que o uso da distância desde A não surgiu por acidente na refatoração atual:

- `f839a58` introduziu a pressão com amostras do tick da última descoberta verde e intervalo baseado na média desses ticks dividida por dois.
- `f065c15` substituiu explicitamente o tick pela distância geométrica entre A e a última célula verde; a mensagem do commit descreve essa mudança, mas não registra a justificativa de produto.
- `e31e473` mudou a amostragem de uma distância pendente por ciclo para a última distância verde conhecida em cada checkpoint de 100 passos, mesmo quando a mesma distância é repetida.
- `96ee7f0` corrigiu o caso de uma única rota para usar diretamente essa distância dividida por dois.

**Conclusão refinada:** a fórmula geométrica é uma decisão histórica deliberada, não um erro introduzido pela correção E-001. Ainda assim, o histórico consultado não explica por que distância desde A deve determinar a tolerância temporal entre contribuições globais. A repetição de amostras em checkpoints sem nova descoberta também pode dar peso múltiplo à mesma posição. Como a regra normativa atual exige medir contribuição exploratória global, mas não define essa adaptação geométrica, manter como decisão de desenho pendente. Não alterar a fórmula sem confirmar sua intenção; nenhum dado de B é usado.
