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


## 2026-11-29 - Suíte completa e benchmark de quatro fases

**Branch:** `main`  
**Ambiente:** Termux, Android aarch64, Python 3.14.10  
**Executor:** execução local reportada pelo usuário  
**Commit executado:** documentação e protocolo já sincronizados a partir de `549f48a`; o SHA exato do HEAD local durante a execução não foi informado.

### Suíte completa

Comando:

```bash
PYTHONPATH=src python -m pytest -q
```

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 171 |
| Testes ignorados | 2 |
| Falhas | 0 |
| Subtestes aprovados | 4 |
| Avisos | 2 |
| Duração | 10,04 s |

Avisos: alias `CallSpec2` do plugin `anyio` com aviso de depreciação no pytest; entrada ZIP duplicada `knowledge/facts.json` no teste de integridade que verifica adulteração de arquivo. Nenhum aviso causou falha.

### Benchmarks

Carga comum: 20 indivíduos, 300 passos por indivíduo, 3 repetições, rede 26→16→12→2 (662 parâmetros).

| Fase | Mediana (ms/passo) | Passos/s | Sensores (ms/passo) | RaySensor (ms/passo) | RaySensor dentro dos sensores |
|---|---:|---:|---:|---:|---:|
| simple | 2,765 | 361,68 | 2,3746 | 2,1436 | 90,27% |
| alternative | 1,587 | 630,30 | 1,2985 | 1,1111 | 85,56% |
| exploration | 2,737 | 365,38 | 2,3696 | 2,1163 | 89,31% |
| compound | 2,707 | 369,38 | 2,1047 | 1,8791 | 89,28% |

Estimativa de indivíduos por quadro a 60 fps: 6 (simple), 10 (alternative), 6 (exploration), 6 (compound).

Os JSONs foram gerados localmente em `~/bench_simple.json`, `~/bench_alternative.json`, `~/bench_exploration.json` e `~/bench_compound.json`. Os arquivos permanecem no dispositivo do usuário; não foram enviados ao repositório.

### Conclusão

A suíte permanece sem falhas. RaySensor é consistentemente o maior custo entre os sensores nas quatro fases, representando aproximadamente 85,56% a 90,27% do custo medido dentro da etapa de sensores. Próxima investigação: otimizar preparação e varredura geométrica sem alterar número de raios, alcance, campo de visão, precisão ou resultados.


## 2026-11-29 - Primeira execução dos contratos geométricos do RaySensor

**Commit testado:** `e28920891228e7da94cbd80d2acf865983cb70cc`  
**Ambiente:** Termux, Android aarch64, Python 3.14.10  
**Executor:** execução local reportada pelo usuário

### Testes direcionados

| Arquivo | Resultado |
|---|---:|
| `tests/test_ray_sensor_geometry.py` | 9 passed, 1 failed |
| `tests/test_sensor_debug.py` | 7 passed |

O único caso falho foi `test_circle_origin_inside_returns_exit_intersection`. A expectativa do teste estava incorreta: com origem em x=0, centro do círculo em x=0,5 e raio 1, a interseção positiva de saída é x=1,5, não x=0,5. O resultado observado de 1,5 é geometricamente correto e não indica defeito no algoritmo.

### Suíte completa

Comando:

```bash
python -m pytest -q
```

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 180 |
| Testes ignorados | 2 |
| Falhas | 1 |
| Subtestes aprovados | 4 |
| Avisos | 2 |
| Duração | 10,32 s |

A única falha da suíte completa foi o mesmo teste com expectativa geométrica incorreta. Os dois avisos já conhecidos permaneceram: depreciação do alias `CallSpec2` no plugin `anyio` e nome ZIP duplicado no teste de adulteração de backup.

### Correção aplicada

Ajustada a expectativa do teste para 1,5 e incluído comentário explicando a interseção de saída. Nenhuma implementação de produção foi modificada nesta correção.

- Commit de correção do teste: `596932fdfa64d512627e0fb13bf227fabfdee2b5`
- Aguardando nova execução local para confirmar os 10 contratos geométricos e a suíte completa sem falhas.

Não houve execução de CI reportada nesta rodada.


## 2026-11-29 - Reexecução aprovada dos contratos geométricos do RaySensor

**Commit validado:** `199da9e1326c046b46dccda305cd96642e8e1ea8` (após sincronização de `main`, incluindo a correção da expectativa em `596932fdfa64d512627e0fb13bf227fabfdee2b5`)  
**Ambiente:** Termux, Android aarch64, Python 3.14.10, pytest 9.2.0  
**Executor:** execução local reportada pelo usuário

### Testes direcionados

Comandos:

```bash
python -m pytest tests/test_ray_sensor_geometry.py -v
python -m pytest tests/test_sensor_debug.py -v
```

| Arquivo | Resultado | Duração |
|---|---:|---:|
| `tests/test_ray_sensor_geometry.py` | 10 passed, 0 failed | 0,15 s |
| `tests/test_sensor_debug.py` | 7 passed, 0 failed | 0,17 s |

O contrato `test_circle_origin_inside_returns_exit_intersection` passou após corrigir a expectativa para 1,5, correspondente à interseção positiva de saída do círculo.

### Suíte completa

Comando:

```bash
python -m pytest -q
```

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 181 |
| Testes ignorados | 2 |
| Falhas | 0 |
| Subtestes aprovados | 4 |
| Avisos | 2 |
| Duração | 10,41 s |

### Avisos observados

1. Depreciação do alias `CallSpec2` importado pelo plugin `anyio`, com remoção prevista no pytest 10.
2. Entrada ZIP duplicada `knowledge/facts.json` no teste `test_backup_detects_tampered_archive_payload`; aviso esperado no teste de integridade que simula um arquivo adulterado.

### Conclusão

A correção da expectativa geométrica foi confirmada no Termux. Os 10 testes de geometria, os 7 testes de depuração e a suíte completa passaram sem falhas. Os avisos não impediram a execução. Esta é uma execução local reportada pelo usuário, não uma execução de CI.
