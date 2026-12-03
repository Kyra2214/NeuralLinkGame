# Resultados de testes

> **Estado atual em 2026-12-03:** o resultado de código mais recente confirmado é o CI #270. Consulte [AUTOMATED_TESTS.md](AUTOMATED_TESTS.md) para entender a cobertura e os limites do workflow.

## 2026-12-03 — CI #270: regressão multi-geração

**Branch:** `main`  
**Commit de código testado:** `3433888aa971676ec4ae04b4bfe79d21a340edce`  
**Workflow:** [Android APK](../.github/workflows/android-apk.yml)  
**Execução:** [GitHub Actions #270](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940)

| Indicador | Resultado |
|---|---:|
| Testes Python aprovados | **491** |
| Testes ignorados | 2 |
| Falhas | 0 |
| Avisos | 1 |
| Subtests aprovados | 9 |
| Compilação Android debug | **BUILD SUCCESSFUL** |
| Publicação do APK debug | Aprovada |

O job executou a suíte completa `PYTHONPATH=src python -m pytest -q`, configurou Java 17, Android SDK 35 e Gradle 8.9, compilou `:app:assembleDebug` e publicou `NeuralLinkGame-debug-apk`.

A regressão multi-geração executa gerações 0, 1 e 2, verifica a produção das gerações 1, 2 e 3 e exige ação neural e deslocamento físico não nulos nos descendentes executados. Isso valida o ciclo de execução amostrado, não aprendizagem do objetivo A→B.

**Limites:** o workflow não executa JUnit/Kotlin, testes instrumentados, instalação em aparelho, benchmark físico nem build de release. O aviso do pytest vem de `tests/test_project_integrity.py::ProjectIntegrityTests::test_backup_detects_tampered_archive_payload`: o teste cria uma entrada ZIP duplicada (`knowledge/facts.json`) para verificar a detecção de adulteração. A biblioteca `zipfile` emite o `UserWarning` esperado durante a preparação do arquivo; o teste passou. O log também contém avisos de manutenção do workflow para `actions/setup-java@v4` e Node.js 20.

## 2026-12-03 — Histórico de CI recente

- [CI #267](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47002938176): suíte Python, build Android debug e publicação do artefato aprovados após correção da configuração Chaquopy/ABI.
- [CI #268](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47004877833): primeira regressão multi-geração aprovada.
- [CI #269](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005123583): regressão fortalecida para exigir saída neural e deslocamento físico nos descendentes da geração 1.
- [CI #270](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47005266940): regressão estendida para execução dos descendentes da geração 2 e produção da geração 3.

Os resultados detalhados e as limitações estão em [AUDIT_MULTI_GENERATION_REGRESSION_2026-12-03.md](audits/AUDIT_MULTI_GENERATION_REGRESSION_2026-12-03.md).

---

## 2026-11-30 — Validação CP046 (ciclo de vida das mensagens)

**Executor:** sandbox; execução local com `pytest` real, Python 3.12. O build Android e a
execução em aparelho continuam sendo responsabilidades do CI Android; esta validação não
substitui o CI.

Comando executado:

```bash
PYTHONPATH=src pytest -q
```

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 439 |
| Falhas | 0 |
| Testes ignorados | 2 |
| Subtests aprovados | 9 |
| Avisos | 1 |
| Duração | 10,99 s |

As três falhas iniciais da CP046 foram corrigidas: a leitura contínua do chat foi
distinguida da consulta ao mapa espacial global; as transações concorrentes da memória
coletiva foram separadas do banco de herança e serializadas por instância; e a
reconfiguração do TTL passou a preservar mapas acompanhados, garantindo arquivamento antes
da expiração e rollback quando o arquivador falha. O aviso permanece sendo a entrada ZIP
duplicada `knowledge/facts.json` no teste de integridade.

Também foi executado o smoke populacional de 3 indivíduos e 100 rodadas: **1 aprovado**.
O mapa do observatório desta validação está em
`artifacts/cp046-experiment/spatial-map.html`, gerado em modo somente leitura a partir de
165 células globais e 3 indivíduos registrados.

## 2026-11-30 — Validação CP042 (tela do app: pontos 1 e 2)

**Executor:** sandbox Claude; execução local, não é CI; `pytest` real instalado (`pytest` 9.x, Python 3.12). Não é o Python 3.13 do Chaquopy nem o Termux.
**Escopo:** contrato entre o serviço e o app para `chat_decision` e `experiments.learning`; **não** é a suíte completa.

| Conjunto | Resultado |
|---|---:|
| `tests/test_android_ui_contract.py` | 18 aprovados |
| Esse arquivo mais `test_core_service`, `test_live_run`, `test_chat_decision_compat`, `test_service_life_policy`, `test_learning_analysis`, `test_project_integrity`, `test_code_docs_separation`, `test_core_boundaries` | 52 aprovados, 0 falhas |
| `scripts/check_code_docs_separation.py`, `scripts/check_core_boundaries.py` | aprovados |

O Kotlin não foi compilado nem executado; nada neste registro vale para o app em aparelho.

## 2026-11-30 — Validação CP041 (SQLite por rodada)

**Executor:** sandbox Claude; execução local, não é CI. O ambiente não tinha `pytest` nem rede, então a suíte rodou por um executor substituto mínimo (descobre `unittest.TestCase` e funções `test_*` com `tmp_path`, `monkeypatch`, `parametrize`, `raises`, `approx`), que não faz parte do projeto. Os números coincidem com os do CP040 (380 antes dos testes novos), mas **a execução com o `pytest` real ainda precisa ser repetida no Termux**.
**Escopo:** ponto 4 (conexão persistente, `synchronous=NORMAL`, uma transação por rodada, contadores).

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 394 |
| Falhas | 0 |
| Testes ignorados | 2 |
| Testes novos | 14 (`tests/test_world_knowledge_round.py`) |
| Duração | cerca de 10 s |

Verificação dos testes novos: ao forçar a gravação a confirmar na hora (desligando a transação por rodada), 7 dos 14 falham; o código foi restaurado em seguida.

### Medição no sandbox (não é aparelho Android)

Execução ao vivo pelo serviço, 30 indivíduos, 80 rodadas, disco do sandbox:

| Configuração | ms/rodada (mediana) | conexões abertas | transações/rodada |
|---|---:|---:|---:|
| anterior, sem `chat_decision` | 17,16 | 188 | 0,91 |
| novo, sem `chat_decision` | 17,14 | 1 | 0,22 |
| anterior, com `chat_decision` | 48,58 | 8096 | 1,16 |
| novo, com `chat_decision` | 18,06 | 1 | 0,30 |

Sem `chat_decision` o tempo da rodada não muda (o armazenamento era cerca de 1 ms dela). Com `chat_decision`, o ganho vem de abrir uma conexão só. O `synchronous=NORMAL` quase não pesa neste disco; o efeito dele depende do `fsync` do aparelho e precisa ser medido lá.

## 2026-11-30 — Validação CP040 (NeuralLinkGame-CP040-chat-decisao)

**Executor:** sandbox Claude; execução local, não é CI.
**Escopo:** primeira execução dos testes dos CP-038 e CP-039 (escritos sem execução), mais os testes do CP-040.

Comando executado:

```bash
PYTHONPATH=src python3 -m pytest tests -q -p no:cacheprovider
```

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 380 |
| Falhas | 0 |
| Testes ignorados | 2 |
| Subtests aprovados | 9 |
| Avisos | 1 |
| Duração | 11,92 s |

O aviso é o mesmo da validação anterior (entrada ZIP duplicada `knowledge/facts.json`).

### Achados durante a validação

- `tests/test_live_run.py::test_one_round_per_call_and_batch_of_rounds` já falhava no zip do CP-039: assumia que nenhum indivíduo termina em 7 rodadas, mas a política de vida do CP-038 encerra vidas pelo piso de pontuação. A asserção foi ajustada, não o código.
- O piso de pontuação (-30) encerra vidas pelo caminho `live_step` do serviço (`reason='score_floor'`, pontuação -36). Teste: `test_score_floor_ends_a_life_in_the_live_service_path`. Vale para o serviço em Python; não foi medido em aparelho Android.
- Testes novos: `tests/test_chat_decision_compat.py` (6).
