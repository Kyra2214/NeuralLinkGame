# Auditoria independente — Módulo 1: documentação e contratos

**Repositório:** `Kyra2214/NeuralLinkGame`  
**Versão auditada:** commit efetivo `8b27be2dad716c8d9240c71eeb4e62854f3f193d` (`docs(audit): close independent audit corrections`)  
**Parent:** `ae710fff74eb671dd48c0a64c0ea5173221676d8`  
**Escopo:** somente documentação, defaults, contratos públicos, decisões técnicas, contradições e promessas documentadas; nenhuma alteração de código, teste, configuração, branch, commit ou push foi feita.

## Status

**Status geral: PARCIALMENTE CONFORME — sem violação nova de produção reproduzida no Módulo 1, mas com contradições documentais e rastreabilidade de versão que impedem declarar a documentação plenamente coerente.**

As correções de contratos normativos que motivaram os achados anteriores estão presentes na árvore efetiva: a penalidade de repetição por simples contagem foi fechada; o default de raios ignora `goal`; `goal_vector`/proximidade exigem autorização explícita; o ranking permanece `score` por padrão e o elitismo permanece `elite_count=1`. Os achados anteriores relacionados a esses contratos são classificados abaixo como **integralmente corrigidos** quando a evidência estática é suficiente.

Persistem, contudo, problemas exclusivamente documentais:

1. `README.md` ainda anuncia `main` no commit `ad11534`, embora a versão auditada seja `8b27be2` e o próprio histórico de correções tenha SHA posterior.
2. `CHANGELOG.md` e o fechamento de `CORRECOES_AUDITORIA_INDEPENDENTE_2026-12-06.md` tratam `ae710fff…` como SHA final da branch de correções; no protocolo desta auditoria, o SHA remoto efetivo é `8b27be2…`, filho direto de `ae710fff…`. Isso torna a identificação da versão documentalmente ambígua.
3. `docs/DECISIONS.md:511` ainda diz que a comunicação ativa A–B é ativada para “os cinco indivíduos”, enquanto o executor atual tem default de dez indivíduos (`run_a_to_b_population.py:428,461-462`) e o changelog documenta a mudança para dez.
4. O contrato de `ScorePolicy.repeated_cell` continua aparecendo como `-30` em serialização, embora a API correspondente esteja deliberadamente suspensa. Isso é documentado como risco residual, não como aplicação indevida observada.

## Identificação da versão e escopo documental

O workspace estava na branch `audit/second-independent-2026-12-06`, com `HEAD=2b58255`; esse commit é descendente do alvo e não altera os documentos auditados. O objeto `8b27be2…` existe, é filho de `ae710fff…` e é ancestral de `HEAD`. A árvore do alvo contém `README.md`, `REGRAS_DO_PROJETO.md`, `CHANGELOG.md`, `docs/DECISIONS.md` e `CORRECOES_AUDITORIA_INDEPENDENTE_2026-12-06.md`. Não há `docs/ROADMAP.md` nem outro arquivo cujo nome contenha `ROADMAP` na árvore do alvo. `AUDITORIA_INDEPENDENTE_2026-12-06.md` não existe na árvore do alvo; foi lido integralmente a partir do histórico da auditoria anterior (`7611e24`/branch histórica), conforme solicitado para reavaliação.

## Comandos e verificações executados

Todos os comandos foram somente de leitura ou execução; não houve checkout, edição de produção/testes/configurações, commit ou push.

- `git status --short --branch`, `git rev-parse HEAD`, `git log -1`.
- `git cat-file -t 8b27be2…`, `git show -s`, `git merge-base --is-ancestor 8b27be2… HEAD`, `git log --all`.
- `git ls-tree -r --name-only 8b27be2…` para inventário documental e `git diff --name-status 8b27be2… HEAD` nos documentos exigidos.
- Leitura integral, em cópias temporárias fora do repositório, de `README.md`, `REGRAS_DO_PROJETO.md`, `CHANGELOG.md`, `docs/DECISIONS.md`, `CORRECOES_AUDITORIA_INDEPENDENTE_2026-12-06.md` e do relatório anterior recuperado do histórico.
- `git grep` no SHA alvo para defaults, regimes, contratos, IDs, sensores, CLI, `PopulationMemoryManager`, `ranking_mode`, `elite_count` e referências legadas.
- `python3 scripts/check_code_docs_separation.py` — **passou**: `Código sem referências a experimentos.`
- `python3 scripts/check_core_boundaries.py` — **passou**: `Fronteira núcleo/interface respeitada.`
- `PYTHONPATH=src python3 -m compileall -q src tests` — **passou**.
- Reprodução Python direta: `ScoreTracker.apply_repeated_cell_penalty(...)` levantou `RuntimeError`; `ScorePolicy.repeated_cell` permaneceu `-30`; `PopulationEvaluator().ranking_mode == "score"`; `SelectionPolicy().elite_count == 1`; `RaySensor().ignored_entity_types == ("goal",)`.
- Tentativa de suíte focalizada com `python3 -m pytest ...` — **não executada**, pois o ambiente respondeu `/usr/bin/python3: No module named pytest`. Portanto, os números de testes citados em changelog/correções foram tratados apenas como evidência histórica declarada, não como execução desta auditoria.
- Busca estática de linhas exatas com `nl -ba`, `grep` e comparação das afirmações documentais com os arquivos-funções efetivos.

## Arquivos e funções principais examinados

- `README.md`, especialmente a fotografia de estado em `:35-43`.
- `REGRAS_DO_PROJETO.md`, regras de missão sem pistas, penalidades e bônus em `:7-97`.
- `CHANGELOG.md`, entradas de fechamento e Módulo 1 em `:1-72`, além dos registros históricos sobre população, sensores e legacy.
- `docs/DECISIONS.md`, decisões posteriores em `:7-13`, evolução em `:224-246`, comunicação em `:507-511`, ranking em `:630-646` e legacy em `:650-660`.
- `CORRECOES_AUDITORIA_INDEPENDENTE_2026-12-06.md`, Módulo 1 em `:13-55`, Módulo 2 em `:57-88` e fechamento global em `:427-437`.
- Relatório anterior `AUDITORIA_INDEPENDENTE_2026-12-06.md`, Fase 1 e achados MOV/SEN/EXP/MEM/SCO relacionados.
- `src/neural_link_game/domain/scoring.py`: `ScorePolicy`, `ScoreTracker.apply_repeated_cell_penalty`, `ScoreTracker.apply_penalty`, `ScoreTracker.to_dict`.
- `src/neural_link_game/domain/sensors.py`: `RaySensor`, `build_sensors_from_config`.
- `src/neural_link_game/examples/run_a_to_b_population.py`: `main` e defaults de população/regime.
- `src/neural_link_game/evolution/evaluation.py`: default de `PopulationEvaluator`.
- `src/neural_link_game/evolution/selection.py`: default de `SelectionPolicy`.
- `src/neural_link_game/engine/episode.py`: regime e ciclo de penalidades, por busca estática no alvo.

## Achados atuais

### DOC-01 — Fotografia de estado do README aponta para commit incorreto

**Severidade:** Média.  
**Classificação:** **Integralmente reproduzido** como inconsistência documental.

**Evidência:** `README.md:37` declara: `Referência: main no commit ad11534 (2026-12-05)`. O objeto auditado é `8b27be2…`, e o histórico mostra a cadeia `ae710fff… -> 8b27be2…`. A própria documentação de correções/changelog registra commits posteriores ao `ad11534`.

**Esperado:** uma fotografia identificada como “estado atual” deve apontar para o commit efetivamente auditado ou declarar explicitamente que é uma fotografia histórica.

**Observado:** o texto não marca `ad11534` como histórico nessa linha; um leitor que use apenas o README pode auditar uma versão anterior e atribuí-la ao estado atual.

**Impacto:** perda de reprodutibilidade e risco de comparar contratos/defaults contra a árvore errada. Não é defeito de produção nem altera o código.

### DOC-02 — SHA final da correção é apresentado de forma ambígua/incompatível com a versão efetiva

**Severidade:** Média.  
**Classificação:** **Integralmente reproduzido** como inconsistência de rastreabilidade documental.

**Evidência:** `CHANGELOG.md:1-5` diz que a branch de correção foi publicada em `ae710fff…`; `CORRECOES_AUDITORIA_INDEPENDENTE_2026-12-06.md:434-436` chama esse mesmo SHA de “SHA final da branch local e remota”. No entanto, o alvo efetivo solicitado é `8b27be2…`, commit `docs(audit): close independent audit corrections`, cujo parent é `ae710fff…`. O protocolo explicitamente informa que `ae710fff…` era o SHA declarado e `8b27be2…` é o remoto efetivo.

**Esperado:** documentos de fechamento distinguirem SHA declarado, parent/base, SHA efetivamente publicado e SHA auditado, sem chamar o parent de final quando há um filho documental posterior.

**Observado:** o changelog/fechamento termina no parent `ae710fff…`; o commit alvo posterior não é refletido como versão final nos textos.

**Impacto:** um relatório reproduzido pelo SHA declarado pode não conter exatamente os documentos do SHA efetivo. É uma falha de rastreabilidade, não uma divergência de lógica executável.

### DOC-03 — Número de indivíduos na decisão de comunicação ativa diverge do default público atual

**Severidade:** Média.  
**Classificação:** **Integralmente reproduzido** como contradição documental com efeito sobre interpretação do contrato.

**Evidência:** `docs/DECISIONS.md:509-511` afirma que o experimento A–B ativa comunicação para “os cinco indivíduos”. O executor atual em `src/neural_link_game/examples/run_a_to_b_population.py:428` declara help “padrão: 10” e em `:461-462` fixa `args.population_size = 10` quando omitido. `CHANGELOG.md:131-134` também registra a remoção da regra antiga de cinco indivíduos e `:239` documenta padrões de dez indivíduos.

**Esperado:** a decisão consolidada deve refletir dez indivíduos como default atual, ou marcar “cinco” como histórico.

**Observado:** a seção de decisão não tem ressalva histórica; mistura a integração opcional atual com uma quantidade antiga.

**Impacto:** dificulta reprodução de carga, interpretação da comunicação sequencial e comparação de benchmarks. O código observado continua com default dez.

### DOC-04 — Campo legado `repeated_cell` mantém aparência de contrato aplicável

**Severidade:** Baixa/Média.  
**Classificação:** **Parcial** — a aplicação indevida não foi reproduzida; a ambiguidade de contrato foi reproduzida.

**Evidência:** `REGRAS_DO_PROJETO.md:21-25` exige contexto para a terceira entrada; `CHANGELOG.md:42-48` e `CORRECOES…:27-30,55` dizem que a API foi fechada e que o campo fica somente para compatibilidade. No código alvo, `ScorePolicy.repeated_cell` ainda é `-30` (`scoring.py:34-40`) e `ScoreTracker.to_dict` ainda o serializa (`:200-205`), mas `apply_repeated_cell_penalty` levanta `RuntimeError` (`:129-134`) e `apply_penalty(kind="cell.repeated")` também falha (`:136-143`).

**Esperado:** consumidores e documentação devem distinguir visualmente “campo legado serializável” de “penalidade aplicável”, evitando que o valor `-30` seja interpretado como contrato ativo.

**Observado:** o valor continua exposto em snapshots/JSON, embora nenhuma das duas APIs auditadas possa aplicá-lo. O próprio documento de correções registra esse risco residual.

**Impacto:** consumidores externos que interpretem o dicionário de política sem conhecer a decisão podem reintroduzir a semântica antiga. Não há evidência de aplicação indevida no fluxo atual.

## Reavaliação dos achados anteriores pertinentes

O relatório anterior não usa IDs `A01–A13` literalmente; usa identificadores por área (`MOV`, `SEN`, `OBS`, `EXP`, `MEM`, `SCO`). Para evitar renomear artificialmente os achados, a classificação abaixo preserva esses IDs e cobre os itens relacionados ao Módulo 1.

| Achado anterior | Classificação nesta versão | Evidência/resumo |
|---|---|---|
| MOV-01 — inatividade contextual suprimida | **Integralmente corrigido** | Correções `:27-30` afirmam remoção da supressão; busca no `EpisodeRunner.step` não encontra condicionamento documentalmente contraditório; changelog `:42-46` registra o contrato universal. Teste não foi reexecutado por ausência de pytest. |
| MOV-02 — pressão contextual suprimida | **Integralmente corrigido** | Mesmo conjunto de evidências: a correção declara avanço da pressão independente do regime; não foi declarada prova de teste nova nesta execução. |
| MOV-03 — fase podia expor `goal_vector` | **Integralmente corrigido** | `build_sensors_from_config(... allow_goal_guidance=False)` rejeita `goal_vector` sem autorização (`sensors.py:595-662`); proximidade para `goal` também é rejeitada (`:663-670`). |
| SEN-01 — raios do executor individual detectavam B | **Integralmente corrigido** | `RaySensor` tem default `ignored_entity_types=("goal",)` (`sensors.py:310-316`), cobrindo construção direta e `run_single_goal`. |
| OBS-01 — observação persistida podia divergir da decisão | **Integralmente corrigido documentalmente e por implementação declarada** | Correções `:279-287` e changelog `:24-28` registram congelamento da observação usada; não foi possível executar a regressão por falta de pytest. |
| SEN-02 — snapshot não preservava exclusão de B | **Integralmente corrigido conforme registro de correção** | Changelog `:50-55` e correções `:68-71` registram preservação de `ignored_entity_types`; a verificação desta auditoria confirma o default seguro, mas não executa o teste de round-trip. |
| EXP-01 — validação tardia não reiniciava pressão | **Integralmente corrigido conforme registro de correção** | Correções `:129-136` descrevem `globally_validated` e `record_green()`; não houve execução do teste integrado nesta auditoria. |
| EXP-02 — estagnação não reconhecia validação tardia | **Integralmente corrigido conforme registro de correção** | Correções `:134-136` dizem que o loop reconhece o evento e atualiza o marco; não reexecutado por falta de pytest. |
| EXP-03 — regimes tornavam regras não universais | **Integralmente corrigido** | A antiga violação foi removida; a documentação atual de `CHANGELOG.md:42-46` explicita que ambos os regimes não suprimem -50/pressão. O help do executor em `run_a_to_b_population.py:436-438` ainda diz “contextual ... desliga -50/pressão”, o que é uma **contradição documental adicional**, coberta por DOC-05 abaixo. |
| EXP-04 — D9 dependia de configuração externa | **Parcial** | A decisão atual fixa planejamento contextual no executor A–B, mas `EpisodeRunner` genérico continua tendo defaults próprios; não foi encontrada no escopo do Módulo 1 uma decisão que torne todos os consumidores genéricos automaticamente equivalentes. |
| EXP-06 / SCO-01 — API pública aplicava -30 por contagem | **Integralmente corrigido** | Reprodução direta nesta auditoria levantou `RuntimeError`; score permaneceu inalterado. O campo legado serializado permanece como DOC-04. |
| MEM-01 — identidade espacial dependia do contexto | **Integralmente corrigido conforme registro de correção** | Correções `:96-104` declaram identidade canônica por fase/revisão/célula. Não reexecutado por falta de pytest. |
| MEM-02 — +2 podia ir para evidência não elegível | **Integralmente corrigido conforme registro de correção** | Correções `:96-104` declaram filtro de confirmação independente em todos os caminhos. Não reexecutado por falta de pytest. |
| SCO-03 — score-first como padrão | **Não reproduzido como defeito; decisão confirmada** | `PopulationEvaluator().ranking_mode` reproduz `score`; `docs/DECISIONS.md:630-646` documenta `stable` como opt-in e o changelog `:12-16` confirma. É risco de política já conhecido, não inconsistência nova. |
| SCO-04 — recompensa tardia e seleção ponta a ponta | **Inconclusivo** | A ordem e a decisão estão documentadas, mas a suíte não pôde ser executada nesta máquina. Não há base para elevar a classificação apenas por leitura documental. |

## Achamento adicional associado à reavaliação

### DOC-05 — Help do executor A–B preserva promessa obsoleta sobre `contextual`

**Severidade:** Média.  
**Classificação:** **Integralmente reproduzido** como contradição de contrato público.

`run_a_to_b_population.py:436-438` apresenta `contextual` como regime que “desliga -50/pressão”. Isso contradiz `CHANGELOG.md:42-46`, `CORRECOES…:27-30` e a regra normativa, segundo os quais a correção removeu essa supressão em ambos os regimes. O código executável já contém a correção; o texto de `argparse` continua prometendo o comportamento antigo a usuários da CLI. O achado é documental/CLI, não uma prova de que o runtime atual suprima as penalidades.

## Promessas e contratos observados como conformes

- As regras normativas estão explícitas e suficientemente precisas sobre missão sem pistas, contexto para punições, +2 único e ausência de bônus automático de conclusão (`REGRAS_DO_PROJETO.md:7-80`).
- A decisão posterior de memória 2+X está explicitamente separada do `penalty_regime="legacy"` (`docs/DECISIONS.md:7-13`), evitando confundir legacy de memória com legacy de penalidade.
- O ranking `score` e o elitismo `1` estão coerentes entre decisão e defaults executáveis (`docs/DECISIONS.md:224-242`; reprodução direta).
- O default anti-goal e a autorização explícita de sensores são coerentes entre regra, correção e implementação (`REGRAS_DO_PROJETO.md:7-16`; `sensors.py:310-316,595-670`).
- Os scripts de separação código/documentação e fronteiras de núcleo passaram.
- A documentação declara limites de validação Android, aparelho e aprendizagem, em vez de apresentar o build como prova de aprendizagem (`README.md:37,68`; `docs/DECISIONS.md:415-440`).

## Limitações

1. O arquivo `AUDITORIA_INDEPENDENTE_2026-12-06.md` não está na árvore do commit alvo; foi lido do histórico/branch anterior. Isso impede afirmar que o documento anterior era parte do pacote publicado no SHA efetivo.
2. Não existe `docs/ROADMAP.md` na árvore alvo; não foi possível auditar um roadmap presente. Há referências históricas a roadmap em `docs/DECISIONS.md`, changelog e outros documentos, mas não um arquivo com esse nome no commit.
3. `pytest` não está instalado no ambiente. Nenhum teste pytest foi contado como executado nesta auditoria, inclusive os 2212 testes alegados em documentos históricos.
4. `compileall` e scripts estáticos foram executados contra o checkout compartilhado, cujo `HEAD` é um descendente documental do alvo; a comparação de nomes/diffs confirmou que os arquivos de produção relevantes e os documentos exigidos não diferem do alvo.
5. Não foi feito build Android, JUnit, teste em aparelho, benchmark físico ou experimento de aprendizagem; tais evidências estão fora do escopo de documentação/contratos e também fora das capacidades verificadas neste ambiente.
6. A classificação “integralmente corrigido conforme registro de correção” para alguns achados anteriores baseia-se na implementação estática e no changelog/relatório de correções; sem pytest, não é uma certificação comportamental ponta a ponta.

## Conclusão

A versão efetiva `8b27be2…` contém as correções de contrato mais importantes do Módulo 1 e não reproduziu, por execução direta, a antiga aplicação de `-30` por terceira visita. Os achados de implementação anteriores relacionados a penalidades, anti-goal, observação, identidade de descobertas e recompensa elegível foram fechados ou registrados como fechados, com as ressalvas de validação acima.

A documentação, porém, não está integralmente alinhada ao commit auditado: a fotografia do README está atrasada, o fechamento da primeira auditoria identifica o parent como SHA final em vez do SHA remoto efetivo, a decisão de comunicação ainda cita cinco indivíduos e o help da CLI promete uma semântica antiga para `contextual`. O status final do Módulo 1 é, portanto, **parcialmente conforme**, com achados documentais DOC-01 a DOC-05 e sem alteração de nenhum arquivo fora deste relatório.
