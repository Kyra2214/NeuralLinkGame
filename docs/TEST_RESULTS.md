# Registro de testes

Este arquivo registra execuções de testes reportadas pelo usuário e os respectivos resultados. Resultados locais são identificados como tal e não são apresentados como execuções de CI.

## 2026-11-29 - Validação após correção da retenção episódica

**Repositório/branch:** `Kyra2214/NeuralLinkGame`, `main`  
**Commit validado:** `ec244ef671573469b34ae67f14b6dc2aca8b8d00`  
**Ambiente:** Termux, Android aarch64, Python 3.14.10  
**Executor:** execução local reportada pelo usuário

### Teste direcionado

Comando:

```bash
PYTHONPATH=src python -m pytest tests/test_memory_retention.py -q
```

Resultado:

- 3 passed
- 1 warning

A correção da ordenação da retenção episódica foi validada: episódios de gerações mais recentes têm prioridade, usando timestamp e ID como critérios de desempate.

### Suíte completa

Comando:

```bash
PYTHONPATH=src python -m pytest -q
```

Resultado:

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 171 |
| Testes ignorados | 2 |
| Falhas | 0 |
| Subtestes aprovados | 4 |
| Avisos | 2 |
| Duração | 10,93 s |

### Avisos observados

1. Aviso de compatibilidade do plugin `anyio` com a futura remoção do alias `CallSpec2` no pytest 10.
2. Aviso intencional de entrada ZIP duplicada (`knowledge/facts.json`) no teste `test_backup_detects_tampered_archive_payload`, que verifica a detecção de conteúdo adulterado.

Os avisos não causaram falhas. Não foi reportada execução de CI nesta validação.

### Conclusão

A suíte completa passou sem falhas no ambiente Termux informado. A correção de retenção episódica está validada localmente. Esta execução passa a ser a referência registrada para a próxima rodada de desenvolvimento; novas alterações devem receber uma nova entrada neste histórico.
