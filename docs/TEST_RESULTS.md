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


## 2026-11-29 - Validação da primeira otimização estrutural do RaySensor

**Implementação validada:** `3e880c9126d6a8eda2ee8d3de8a55ed4763f0596` (preparação dos alvos geométricos uma vez por chamada de `trace`).  
**Ambiente:** Termux, Android aarch64, Python 3.14.10, pytest 9.2.0.  
**Executor:** execução local reportada pelo usuário.  
**Carga dos benchmarks:** 20 indivíduos, 300 passos por indivíduo, 3 repetições, rede 26→16→12→2 (662 parâmetros).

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
| Duração | 10,75 s |

Avisos observados:
1. O plugin `anyio` importa o alias `CallSpec2`, depreciado e previsto para remoção no pytest 10.
2. O teste `tests/test_project_integrity.py::ProjectIntegrityTests::test_backup_detects_tampered_archive_payload` gera intencionalmente uma entrada ZIP duplicada (`knowledge/facts.json`) ao testar a detecção de payload adulterado.

Os avisos não causaram falhas.

### Benchmarks após a otimização

| Fase | Mediana (ms/passo) | Passos/s | Sensores (ms/passo) | RaySensor (ms/passo) |
|---|---:|---:|---:|---:|
| simple | 2,692 | 371,52 | 2,2023 | 1,9705 |
| alternative | 1,571 | 636,44 | 1,4459 | 1,1586 |
| exploration | 2,546 | 392,72 | 2,0284 | 1,7865 |
| compound | 2,454 | 407,56 | 1,7068 | 1,4670 |

Estimativa de indivíduos por quadro a 60 fps: 6 (simple), 10 (alternative), 6 (exploration), 6 (compound).

### Artefatos locais

O usuário gerou os relatórios em `~/bench_simple_new.json`, `~/bench_alternative_new.json`, `~/bench_exploration_new.json` e `~/bench_compound_new.json`. Permanecem no dispositivo e não foram anexados ao repositório.

### Conclusão

Os testes direcionados e a suíte completa passaram sem falhas no Termux. Os benchmarks mostram redução do custo por passo nas quatro fases em comparação com a linha de base registrada em 2026-11-29. A medição é local e não representa execução de CI.


## 2026-11-29 - Validação da segunda otimização do RaySensor

**Implementação medida:** `5fbffc774c509e49870798d355fd9032267b9136` (pré-cálculo de invariantes da interseção circular).  
**Teste comparativo:** `ecf84c3847e9a4fb52e4f59f3931639102510699`.  
**Ambiente:** Termux, Android aarch64, Python 3.14.10, pytest 9.2.0.  
**Executor:** execução local reportada pelo usuário; não é CI.

### Testes direcionados

| Arquivo | Resultado | Duração |
|---|---:|---:|
| `tests/test_ray_sensor_geometry.py` | 11 passed, 0 failed | 0,19 s |
| `tests/test_sensor_debug.py` | 7 passed, 0 failed | 0,21 s |

A suíte geométrica inclui comparação da rotina de interseção circular preparada com a rotina direta em cinco situações: acerto, tangência, ausência de colisão, origem dentro do círculo e círculo atrás do raio. O relatório também informou 5 subtests aprovados nessa execução direcionada.

### Suíte completa

Comando reportado:

```bash
python -m pytest -q
```

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 182 |
| Testes ignorados | 2 |
| Falhas | 0 |
| Subtests aprovados | 9 |
| Avisos | 2 |
| Duração | 9,67 s |

Avisos:
1. O plugin AnyIO importa `CallSpec2`, alias depreciado no pytest 9 e previsto para remoção no pytest 10.
2. O teste `tests/test_project_integrity.py::ProjectIntegrityTests::test_backup_detects_tampered_archive_payload` cria intencionalmente uma entrada ZIP duplicada (`knowledge/facts.json`) para testar a detecção de adulteração.

Os avisos não causaram falhas.

### Conclusão funcional

Os testes direcionados e a suíte completa passaram sem falhas no Termux. A equivalência da rotina preparada foi verificada pelos casos adicionados. Isso valida os contratos cobertos pelos testes, mas não prova por si só equivalência para todos os cenários geométricos possíveis.



## 2026-11-29 - Primeiro teste do experimento de um indivíduo A até B

**Repositório/branch:** `Kyra2214/NeuralLinkGame`, `main`  
**Ambiente:** Termux, Android aarch64, Python 3.14.10, pytest 9.2.0  
**Executor:** execução local reportada pelo usuário; não é CI.  
**Seed:** 7.

### Teste direcionado

Comando:

```bash
python -m pytest tests/test_single_goal_experiment.py -v
```

Resultado: **2 passed, 0 failed**, em 0,38 s.

Aviso: plugin AnyIO importa o alias `CallSpec2`, depreciado e previsto para remoção no pytest 10. O aviso não causou falha.

### Execução do cenário

Comando:

```bash
python -m neural_link_game.examples.run_single_goal \
  --seed 7 \
  --max-steps 10000 \
  --output artifacts/single-goal-a-to-b.json
```

| Indicador | Resultado |
|---|---:|
| Status | timeout |
| Motivo | step_limit |
| Passos executados | 10.000 |
| Posição inicial | (0,000; 200,000) |
| Posição final | (399,500; 0,111) |
| Ponto B | (300,000; 200,000) |
| Distância restante | 223,284 |
| Pontuação final | 0 |

### Interpretação

O indivíduo se deslocou pelo mapa e terminou próximo ao canto superior direito. Não alcançou B. A execução não reportou falha técnica: terminou pelo limite de 10.000 passos.

O cérebro foi inicializado com pesos aleatórios e não houve treinamento/evolução dos pesos neste executor. Portanto, este resultado é uma linha de base de comportamento aleatório, não evidência de aprendizagem. O deslocamento observado confirma que o indivíduo não permaneceu parado, mas a distância restante mostra que essa exploração não o levou ao objetivo.

### Conclusão

Os dois testes específicos do cenário passaram. A primeira execução foi concluída até o limite configurado, com timeout e sem atingir o objetivo. A análise seguinte deve examinar a trajetória e os dados sensoriais antes de introduzir aprendizagem ou alterar a regra. Não foi reportada execução da suíte completa nem de CI nesta rodada.


## 2026-11-29 - Testes da política de ciclo de vida individual

**Implementação testada:** `718c089d1b85d65907f69a855fbb871866f59b36` (política de vida individual).  
**Testes:** `f288cba3301875788931fe317347df8db077c99a`.  
**Executor:** execução local reportada pelo usuário no Termux; não é CI.

### Teste direcionado

Comando:

```bash
python -m pytest tests/test_individual_lifecycle.py -v
```

Resultado reportado:

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 13 |
| Falhas | 0 |
| Avisos | 1 |
| Duração | 0,12 s |

### Cobertura exercitada

- Limites padrão de 1.000 passos por vida e pontuação mínima -30.
- Encerramento ao atingir qualquer um dos dois limites.
- Ausência de encerramento antes dos limites.
- Prioridade da vitória quando a chegada ao objetivo coincide com uma condição terminal.
- Rejeição de estados e configurações inválidos.

O usuário não informou o texto do aviso; por isso, sua origem não é atribuída aqui.

### Conclusão e escopo

A política isolada passou nos 13 testes reportados. Isso valida as regras determinísticas de encerramento cobertas pelo módulo, mas **não valida ainda** renascimento automático, manutenção de cinco indivíduos ativos, persistência de experiência de cada vida ou herança efetiva da memória coletiva. A suíte completa também não foi reportada nesta rodada.


## 2026-11-29 - Execução observacional do A-B com cinco indivíduos até a rodada 2.800

**Executor:** execução local reportada pelo usuário; não é CI.  
**Data/hora da mensagem:** 2026-11-29 02:49:35Z.  
**Resultado:** cinco indivíduos ativos nos marcos reportados; 25 vidas criadas até a rodada 2.800; nenhuma vitória em B reportada.

O usuário forneceu 28 marcos (rodadas 100 a 2.800), com passos individuais e pontuações separados. Na rodada 1.000, dois indivíduos aparecem recém-renascidos com 0 passos e 0 pontos. O contador de vidas aumenta ao longo da execução: 8 na rodada 100, 11 na rodada 1.000, 19 na rodada 2.000 e 25 na rodada 2.800.

Foram observados valores próximos do limite de eliminação, incluindo -28 na rodada 1.200. Esse indivíduo permaneceu ativo nos marcos seguintes e recuperou pontuação, mostrando que o limite é -30 ou menos, não -28. Um indivíduo que estava com -20 na rodada 1.100 aparece substituído por uma vida com 90 passos e 234 pontos na rodada 1.200, sequência compatível com eliminação por pontuação e renascimento no intervalo, embora o instante exato não possa ser determinado pelos registros espaçados.

A execução confirma observacionalmente o funcionamento de renascimentos e a manutenção de cinco vagas nos marcos apresentados. Não comprova ainda vitória, evolução de pesos neurais, seleção Alfa ou reprodução por linhagem. Não foram informados testes automatizados nesta execução.

## 2026-11-29 - Continuação observacional do A-B até a rodada 5.100

**Executor:** execução local reportada pelo usuário no Termux; não é CI.  
**Data/hora da mensagem:** 2026-11-29 03:13:37Z.  
**Escopo:** continuação dos marcos anteriores, da rodada 2.900 à 5.100. Nenhum comando de teste automatizado foi informado.

O contador de vidas criadas passou de 25 para **49** até a rodada 5.100, mantendo cinco indivíduos ativos nos checkpoints apresentados. Foram observados renascimentos em vários intervalos; por exemplo, duas posições estavam com 0 passos e 0 pontos na rodada 3.000, e houve novas vidas com 0 passos nas rodadas 3.300, 4.000 e 4.300.

As pontuações negativas observadas (-22 na rodada 4.100 e -14 na rodada 4.400) ainda estavam acima do piso -30, compatível com a regra de eliminação em -30 ou menos. A vida com 992 passos e 1004 pontos na rodada 5.100 também ilustra que pontuação positiva não prolonga a vida além do limite independente de 1.000 passos.

**Inconsistência identificada:** foram reportadas pontuações de até 1430, acima do máximo possível em uma vida de 1.000 passos se o score viesse exclusivamente do feedback +1/-1 por passo. Isso indica que a recompensa adicional de descoberta espacial (+2) continua sendo aplicada no executor, embora a primeira fase tenha sido definida com feedback de movimento +1/-1. A memória pode continuar registrando descobertas, mas a recompensa por descoberta precisa ser desativada nesta fase para que o score represente somente o feedback definido. Essa correção ainda não foi aplicada neste registro.

Nenhuma chegada ao ponto B foi informada até a rodada 5.100. Esta é uma observação de execução local, não uma validação automatizada; não há resultado de pytest ou CI a acrescentar nesta entrada. O detalhamento integral dos 23 marcos foi registrado em docs/experiments/EXP-001-lifecycle-implementation.md.

## 2026-11-29 - Validação local da comunicação coletiva e memória

**Repositório/branch:** `Kyra2214/NeuralLinkGame`, `main`  
**Ambiente:** Termux no Android; versão do Python e do pytest não informadas nesta execução.  
**Executor:** execução local reportada pelo usuário; não é CI.  
**Data/hora do resultado recebido:** 2026-11-29 03:51:52Z.

### Resultado reportado

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 25 |
| Falhas | 0 |
| Avisos | 1 |
| Duração | 2,24 s |

O usuário compartilhou o trecho do aviso de depreciação informando que uma dependência/plugin ainda importa `CallSpec2` e deve atualizar o import para `CallSpec`, conforme a documentação de depreciações do pytest. O aviso não impediu a execução nem causou falhas.

O comando exato e os arquivos de teste executados não foram incluídos na mensagem, portanto não são inferidos neste registro.

### Conclusão

Foram reportados 25 testes aprovados, sem falhas, em 2,24 segundos. Esta é uma validação local informada pelo usuário. O aviso é de compatibilidade/depreciação de dependência e deve ser tratado na dependência ou plugin responsável, não confundido com falha da implementação do NeuralLinkGame.


## 2026-11-29 - Teste local da penalidade por terceira entrada em célula

**Executor:** execução local reportada pelo usuário no Termux; não é CI.  
**Data/hora do resultado recebido:** 2026-11-29 04:03:32Z.

### Resultado reportado antes da correção

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 8 |
| Falhas | 1 |
| Avisos | 1 |
| Duração | 1,76 s |

A falha ocorreu em `test_third_entry_into_same_cell_costs_fifteen_points`: o teste tentou atribuir diretamente a `episode.agent.transform.position`. Como `Transform2D` é um dataclass congelado, Python lançou `FrozenInstanceError`. O erro estava na preparação do teste, não demonstra falha na regra de pontuação.

O aviso reportado é a depreciação do alias `_pytest.python.CallSpec2`, que deve ser substituído por `CallSpec` pela dependência/plugin responsável.

### Correção aplicada

O teste foi reescrito para alternar entre duas células usando ações reais de movimento do indivíduo. A célula de coordenada (1, 200) é visitada três vezes; a terceira entrada deve gerar exatamente um evento `cell.repeated` com delta -30. Nenhuma alteração na imutabilidade de `Transform2D` ou no motor de movimento foi necessária.

**Commit da correção:** `0360ad1f36a8d01b13705b36a13c9b3448502974`.

### Estado da validação

A correção foi enviada para `main`, mas ainda aguarda nova execução local do teste pelo usuário. Não registrar a suíte como aprovada até receber o novo resultado.


## 2026-11-29 - Validação local da penalidade severa e do alerta coletivo

**Implementação testada:** commits `98c36b0ad9cbd78c5ae43966ff6f18d28e488c68` (penalidade -30), `2278ecb455da0eb8d62667f91e62378543ddf785` (alerta coletivo) e `d230e5b99db5897ffed770f032a824b5147e88ad` (testes).  
**Executor:** execução local reportada pelo usuário no Termux; não é CI.  
**Data/hora do resultado recebido:** 2026-11-29 04:07:23Z.

### Resultado reportado

Comando executado:

```bash
PYTHONPATH=src python -m pytest tests/test_progress_feedback.py -q
```

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 10 |
| Falhas | 0 |
| Avisos | 1 |
| Duração | 1,28 s |

O aviso exibido é a depreciação do alias `_pytest.python.CallSpec2`, importado pelo plugin/dependência AnyIO. O aviso não causou falha.

### Escopo validado

- A terceira entrada na mesma célula aplica exatamente **-30 pontos**.
- O alerta `repeated-cell-warning` é publicado no armazenamento coletivo.
- Outro indivíduo consegue ingerir o alerta e recuperar a célula, a penalidade e a contagem de entradas.
- O conhecimento compartilhado é informativo; não impõe automaticamente uma rota.

### Conclusão

Os 10 testes direcionados passaram no Termux, sem falhas, em 1,28 segundo. O resultado confirma os contratos cobertos pelos testes de penalidade e compartilhamento de alerta. Não representa execução de CI nem valida ainda o comportamento emergente de uma população em uma execução longa.


## 2026-11-29 - Suíte completa antes da integração de mapas e pressão adaptativa

**Executor:** execução local reportada pelo usuário no Termux; não é CI.  
**Data/hora do resultado recebido:** 2026-11-29 04:08:34Z.

O usuário informou que a suíte completa passou após sincronizar a implementação da penalidade -30 e do alerta coletivo. A mensagem não incluiu a saída numérica do pytest; por isso, quantidade de testes, avisos e duração não são inferidos.

**Importante:** esse resultado antecede a integração posterior de pressão por exploração, inatividade, seleção Alfa e mapas. Esses novos componentes ainda precisam ser testados localmente.


## 2026-11-29 - Suíte completa após integração de inatividade, mapas e pressão

**Executor:** execução local reportada pelo usuário no Termux; não é CI.  
**Data/hora do resultado recebido:** 2026-11-29 04:53:23Z.  
**Escopo:** suíte completa após sincronização das correções de teste anteriores.

### Resultado reportado

| Indicador | Resultado |
|---|---:|
| Testes aprovados | 226 |
| Falhas | 1 |
| Testes ignorados | 2 |
| Subtests aprovados | 9 |
| Avisos | 2 |
| Duração | 13,81 s |

A única falha foi `test_ten_consecutive_idle_steps_apply_fifty_point_inactivity_penalty`: após zerar `PhysicsBody.velocity`, a décima chamada de `step((0.0, 0.0))` ainda retornou `True`. O outro teste que havia falhado na execução anterior não aparece mais entre as falhas.

Os dois avisos reportados foram: (1) depreciação de `_pytest.python.CallSpec2` no plugin AnyIO; (2) entrada ZIP duplicada `knowledge/facts.json` no teste que simula adulteração de backup. Ambos são avisos, não falhas adicionais.

### Análise e ajuste do teste

A preparação zerava a velocidade, mas não zerava a aceleração do corpo. Como o sistema físico integra `velocity + acceleration * delta_seconds` a cada passo, a condição de imobilidade não estava completamente isolada pelo teste. O teste foi ajustado para zerar também `PhysicsBody.acceleration`, sem alterar a regra de produção de dez passos consecutivos sem movimento e sem ação.

**Commit do ajuste:** 21991aa22b50ebdc528cf7bbb9a7fb4c3bfd7fa2.

### Estado

Aguardando nova execução local do teste direcionado e da suíte completa. Os 226 testes aprovados são resultado reportado antes deste último ajuste; não devem ser apresentados como validação posterior ao commit.


## 2026-11-29 - Diagnóstico definitivo da falha no teste de inatividade

**Executor:** execução local reportada pelo usuário no Termux; não é CI.  
**Resultado recebido:** teste direcionado com 10 aprovados, 1 falha, 1 aviso, em 1,89 s. A saída da suíte completa foi enviada apenas parcialmente (linhas de progresso), sem resumo final, portanto não há resultado completo a registrar para ela.

### Falha reproduzida

O teste `test_ten_consecutive_idle_steps_apply_fifty_point_inactivity_penalty` continuou retornando `True` no décimo `step((0.0, 0.0))`, mesmo após zerar velocidade e aceleração.

### Causa raiz

A origem A do cenário está em `x=0`, exatamente na borda esquerda do mundo. O indivíduo é um círculo com raio de colisão 0,5. No primeiro passo, a resolução de limites desloca o círculo para dentro do mapa (aproximadamente `x=0.5`). Esse deslocamento real faz o contador de inatividade voltar a zero. Assim, ao final da décima chamada total, o indivíduo acumulou somente nove passos consecutivos efetivamente imóveis.

A hipótese anterior de que faltava zerar a aceleração estava incompleta e não era a causa determinante. A regra de produção de inatividade não foi alterada.

### Correção do teste

O teste agora posiciona o indivíduo em `(1.0, 200.0)`, dentro do mapa e fora da correção de borda, antes de zerar velocidade e aceleração e iniciar a contagem dos dez passos. Isso isola o contrato que o teste pretende verificar.

**Commit:** `e608d95eb23e62a329c29e7b9771579692987d66`.

### Estado

Aguardando nova execução local de `tests/test_progress_feedback.py`. A suíte completa também precisa ser executada novamente e seu resumo final compartilhado. Nenhum resultado posterior à correção é presumido.
