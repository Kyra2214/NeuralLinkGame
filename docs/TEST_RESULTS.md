

## 2026-11-30 — Validação CP035 (NeuralLinkGame-CP035-editor-grade)

**Executor:** sandbox Manus ARM64; execução local, não é CI.
**Escopo:** snapshot CP035 aplicado ao repositório, com correções de integração descobertas durante a validação.

### Suíte Python

Comando executado:

```bash
PYTHONPATH=src python3 -m pytest -q
```

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 351 |
| Falhas | 0 |
| Testes ignorados | 2 |
| Subtests aprovados | 9 |
| Avisos | 1 |
| Duração | 9,41 s |

O aviso foi a entrada ZIP duplicada `knowledge/facts.json` no teste que verifica adulteração de backup; não causou falha.

### Correções realizadas durante a validação

- Replanejamento livre é classificado como intencional sem apagar a sequência de repetições comprovadas.
- Descobertas registradas antes do primeiro tick usam `max(1, world.tick)` no tracker de pressão, preservando o tick do mundo nos demais registros.
- `individual-logs.jsonl` é criado no início do experimento, inclusive quando o smoke test termina antes do encerramento de uma vida.
- A tarefa Chaquopy de sincronização Python foi declarada como dependência explícita das tarefas `*PythonSources`, exigida pelo Gradle 8.9.

### APK Android

Comando tentado:

```bash
cd android
/home/ubuntu/tools/gradle-8.9/bin/gradle --no-daemon :app:assembleDebug
```

O build chegou à integração Python e às dependências Android, mas não produziu APK. O sandbox é `aarch64` e o AAPT2 fornecido pelo Android Gradle Plugin é um executável `x86-64`; o processo encerra com `Syntax error: "(" unexpected`. A tentativa de instalar `qemu-user` e bibliotecas amd64 também foi bloqueada pelos repositórios amd64 do ambiente, que retornaram HTTP 404.

**Estado:** suíte Python validada; APK pendente de execução em ambiente x86-64 ou com emulação AAPT2 funcional. O log completo está em `artifacts/gradle-assemble-debug.txt` no workspace local e não foi incluído no commit.
