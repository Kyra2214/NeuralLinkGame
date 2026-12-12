# INVESTIGAÇÃO — Grupo C: cérebro herdado sem interface (Opções A vs C)

**Data:** 2026-12-11
**Repositório:** Kyra2214/NeuralLinkGame
**Branch:** `fix/chat-vivos-2026-12-10`
**HEAD inicial:** `8d878b97` (`fix(cooperative): align codec guard with full brain input` — Etapa 1 B2 já commitada)
**HEAD final:** o commit `docs(c): investigate inherited brain without interface options` que adiciona este ficheiro (consultar `git log -1 --format=%H`).
**Âmbito:** SOMENTE investigação. Nenhuma das duas alternativas foi escolhida, nenhuma foi implementada, nenhum teste ou código funcional foi alterado, `REGRAS_DO_PROJETO.md` intocado, nenhuma das 8 decisões pendentes foi executada. Nenhum push, merge, PR ou CI. Nenhuma outra branch criada.
**Base:** auditoria `docs/experiments/chat-vivos-fase1/AUDITORIA-GRUPOS-B-C-2026-12-11.md` §4 (lida antes de investigar).
**Método:** leitura do código nos ficheiros indicados e verificação das afirmações da auditoria contra o código atual; o teste em falha NÃO foi re-executado nesta etapa (a reprodução já está documentada na auditoria §4.1). Nenhuma sonda com escrita, nenhum monkeypatch, nenhum worktree temporário.

## 1. O facto, confirmado no código

- `expand_brain` (`src/neural_link_game/evolution/brain_upgrade.py:181`) exige, por `assert` nu, `sensor_width + len(extra_mapping) == brain.input_size` — pré-condição **não documentada** de que `brain.input_size` é exatamente a largura da `source_interface`.
- `_make_life` (`src/neural_link_game/examples/run_a_to_b_population.py:346-350`) fabrica a `source_interface` quando o cérebro herdado não tem interface:
  `source_interface=getattr(inherited_brain, "interface", None) or episode.observation_interface()`.
  O comentário nas linhas 341–345 promete "a mesma interface sem os blocos que o pai não tinha", mas o código passa a interface **inteira**.
- No teste em falha (`tests/test_example_run_a_to_b_make_life.py::test_small_inherited_brain_is_expanded_to_the_current_sizes`): cérebro de 5 entradas, `interface=None`, contra interface do episódio de **83 = 42 sensores + 41 extras** → `42 + 41 == 5` → falso → `AssertionError`.
- O teste só afirma forma final (`input_size`/`output_size` iguais aos do cérebro de referência, 83/5); não afirma semântica dos pesos.
- Antes de `31a5e21e` (2026-12-11, "route_planning sempre ligado"), `expand_brain` só anexava zeros ao final e o teste passava. A generalização para subsequência + remapeamento introduziu a pré-condição implícita.

## 2. Verificações novas desta etapa (além da auditoria)

### 2.1 Onde mais `expand_brain` é chamado com interface possivelmente `None`

Verificação por `grep` em `src/` (todos os chamadores de produção):

| Chamador | Como obtém a `source_interface` | Pode receber cérebro sem interface? |
|---|---|---|
| `_make_life` (`run_a_to_b_population.py:346-350`) | `inherited_brain.interface or episode.observation_interface()` — **fabrica** | Sim — é o único sítio que fabrica a partir de `None` |
| `enable_spatial_chat_decision` (`evolution/population.py:161-196`) | `episode.observation_interface()` **antes** de ligar o chat; destino = mesma + bloco de chat | Sim — o comentário (l. 174–177) diz explicitamente: *"A origem é identificada pelo episódio — não pelo cérebro, que pode ser legado."* Crash idêntico se `member.brain.input_size ≠ largura da interface do episódio` |
| `enable_individual_learning` (`evolution/population.py:226-267`) | `episode.observation_interface()` antes de ligar a aprendizagem | Sim — mesmo padrão e mesmo comentário (l. 245–247): *"A origem é identificada pelo episódio."* |

**Não há outros chamadores de produção que fabriquem `source_interface`.** Os restantes usos de `expand_brain` são testes, que passam `allow_legacy_interface=True` explicitamente (caminho legado, sem interfaces) ou interfaces declaradas conformes.

**Precisão importante:** o crash só ocorre quando a **largura** do cérebro difere da largura da interface usada como origem. Um cérebro legado (`interface=None`) cuja `input_size` **coincida** com a largura da interface do episódio passa no `assert` (o remapeamento é a identidade quando origem = destino) — o problema é especificamente `interface=None` **+ largura diferente**. Um cérebro **carimbado** de interface antiga mas conforme expande corretamente pelo remapeamento (sensores-prefixo + extras-subsequência); o bug não o atinge. É por isso que o caminho principal de `_make_life` (pai vivo, nascido no episódio, sempre carimbado) é seguro hoje.

### 2.2 A Opção A, como enunciada, é INCOMPLETA — falta o carimbo ou o anexo legado

Achado novo desta investigação. `expand_brain` no caminho legado devolve o cérebro com `interface=None` — isto está **codificado em teste** (`tests/test_musa_interface_contracts.py:209`: `assert expanded.interface is None`).

Mas `_make_life` anexa o cérebro expandido com `episode.attach_brain(brain, brain_id=..., generation=...)` (linha ~388), **sem** `allow_legacy_interface`. E `Individual.attach_brain` (`domain/individual.py:174-180`) recusa cérebro sem interface sem essa permissão explícita:

> `ValueError: Cérebro sem interface identificada não pode ser conectado; carimbe a interface na criação ou passe allow_legacy_interface=True explicitamente no ponto de conexão.`

Conclusão: chamar `expand_brain` no caminho legado **não basta** — a Opção A precisa de um segundo passo, com duas variantes:

- **A1 — carimbar a interface de destino no cérebro expandido.** O recém-nascido fica "identificado" e todo o resto do ciclo funciona sem mais alterações (anexo, `reset()`, arquivo). Custo: o carimbo afirma uma conformidade semântica que não existe na proveniência — os 5 pesos antigos não vieram das entradas `self_state`+raio. Atenuante real: a interface descreve o que o cérebro **vai receber** daqui para a frente, e após a expansão esses 5 pesos passam de facto a pesar `self_state`+1º raio na vida do filho; a falsidade está só na proveniência, não no funcionamento futuro. Mas o rasto de proveniência perde-se — nada distingue depois um cérebro carimbado-legado de um genuinamente conforme — a menos que se registe a proveniência nos metadados (ex.: `lineage_inheritance`, que hoje já regista `"mutated_brain"`; um marcador `legacy_expansion` seria um refinamento, não parte da Opção A).
  - Implementação: ou atribuição direta após a expansão, ou um parâmetro em `expand_brain` que carimbe o destino no caminho legado. A atribuição direta contorna a validação do construtor (`brain.py:73-86`); o parâmetro é mais limpo. (Proposta, não implementação.)
- **A2 — anexar com `allow_legacy_interface=True` em `_make_life`, sem carimbar.** O cérebro fica `interface=None` para sempre. Funciona end-to-end porque os pontos a jusante já tratam `None`: `EpisodeRunner.reset()` (`engine/episode.py:4844`) deriva a permissão de `brain.interface is None`; `IndividualSnapshot` (`domain/individual_snapshot.py:279`) faz o mesmo. Custos: (i) **toda** a linhagem nascida dessa linha continua sem interface — cada nascimento futuro a partir dela reentra no ramo legado e exige a permissão explícita no anexo; (ii) o arquivo passa a guardar entradas sem interface, perpetuando o estado legado; (iii) qualquer endurecimento futuro que exija interface excluiria essa linhagem.
  - Nota de contenção: após a primeira expansão o cérebro já tem largura 83; nos nascimentos seguintes o ramo legado é inofensivo (`extra_inputs = 0`, sem alteração de pesos) e o caminho do pai vivo "auto-cura-se" em largura (interface fabricada = interface atual, remapeamento identidade). A perda de pesos **não** se repete a cada geração — só ocorre na primeira expansão (posições 5–82 a zero). O custo de A2 é administrativo/identificação, não perda repetida de pesos.

Sem A1 ou A2, a Opção A **troca um `AssertionError` em `expand_brain` por um `ValueError` em `attach_brain`** — o teste continuaria a falhar (noutra linha) e o nascimento em produção continuaria a morrer.

### 2.3 Frequência real de nascimentos via arquivo — correção à auditoria

A auditoria §4.5 diz "15–30% dos nascimentos por `score_floor` usam o arquivo quando não vazio". Verificado no código (`run_a_to_b_population.py:824-856`):

```python
use_archive_parent = (
    episode.reason == "score_floor"
    and not force_random_lineage
    and len(behavior_archive) > 0
    and injection_rng.random() < (0.30 if stagnant_rounds >= 500 else 0.15)
)
```

Ou seja, a cadeia completa de condições é:

1. Só nascimentos com `reason == "score_floor"` (os outros nascimentos usam o pai vivo Alfa ou linhagem aleatória — nunca o arquivo).
2. Só se o arquivo **não estiver vazio**.
3. Só se `force_random_lineage` for falso (estagnação ≥500 rondas + sorteio < 0.25 força linhagem aleatória e exclui o arquivo).
4. Sorteio de **15%** (30% se `stagnant_rounds >= 500`).

**E o crash exige ainda uma 5ª condição: o pai sorteado ser legado/não-conforme** (`interface=None` com largura ≠ 83). Num ciclo iniciado do zero **depois do módulo 07** (interface introduzida em `f9b3c97a`, 2026-12-08), todas as entradas do arquivo são carimbadas e conformes — a taxa de crash é **0**. O risco existe quando o ficheiro `behavior-archive.json` (que **persiste entre corridas** no `memory_dir`) contém entradas pré-módulo 07 ou de largura antiga:

- `BehaviorArchive._load` (`evolution/behavior_archive.py`) só verifica `schema_version == 1` e `entries` ser dicionário — **não há validação nem migração de interface**. E `NeuralNetwork.SCHEMA_VERSION` continua `1` depois da introdução da interface, por isso um ficheiro antigo é **indistinguível por versão** — só pela ausência da chave `"interface"` no `to_dict` (`domain/brain.py:244-245` omite-a quando `None`; `from_dict` lê `data.get("interface")` → `None`).
- Entradas legadas só saem do arquivo quando um cérebro melhor ocupa a mesma chave comportamental (32 chaves: 8 setores × 4 bandas de distância; `record()` só substitui se `quality` for maior). Uma entrada legada pode persistir muitas gerações.
- O arquivo só regista episódios com descobertas ou `curiosity_score > 0` (`run_a_to_b_population.py:806-810`).

**Em resumo: a frequência do crash não é uma taxa fixa — é dependente do ficheiro.** Com ficheiro legado presente, até 15% (30% em estagnação) dos nascimentos `score_floor` podem sortear um pai legado; sem ficheiro legado, 0%.

### 2.4 Não há rede de segurança no ciclo de nascimento

O laço principal do experimento (`run_a_to_b_population.py:700-1041`) tem um único `except`: `KeyboardInterrupt`. Um `AssertionError` (hoje) ou `ValueError` (Opção C / Opção B) levantado em `_make_life` durante um nascimento **propaga-se e mata o processo** — o `finally` só fecha o `round_scope`. Não há tentativa de outro pai, nem fallback para linhagem aleatória, nem salto do nascimento. Consequência direta para as opções (ver §3–§5).

No caminho de serviço, o quadro é misto: `_recover_population` (`service/core_service.py:1039-1047`) envolve `enable_spatial_chat_decision` em `try/except` e converte a falha em `ServiceError` (a retoma aborta, mas com erro diagnosticado); no caminho de retoma (`core_service.py:922`, `enable_spatial_chat_decision` após restauro de checkpoint antigo) não há tratamento local no excerto lido — a falha aborta a retoma. `enable_individual_learning` não tem chamadores de produção fora de `population.py` (só referências em docstrings) — hoje só é exercitado por testes e por chamadas manuais.

### 2.5 Sob `python -O` o modo de falha muda, mas o crash persiste

O `assert` da linha 181 desaparece sob `python -O`. Para o caso concreto 5-vs-83, o código seguinte não corrompe silenciosamente: `new_row[:42] = old_row[:5]` encolhe a linha para 46 elementos e a linha seguinte `old_row[42 + 0]` levanta `IndexError` (linha de 5 elementos). Ou seja, sob `-O` o crash persiste como `IndexError`, sem valores diagnósticos e com uma exceção enganadora. (Para larguras intermédias — cérebro maior que `sensor_width` mas menor que o total — o comportamento sob `-O` não foi verificado; é um caso a cobrir com teste, não uma conclusão.)

### 2.6 As 5 primeiras entradas do destino — verificado

Ordem dos sensores em `default_agent_sensors()` (`domain/sensors.py:792-807`): `self_state` (4) → `rays` (16) → `contact` (1) → `teleported` (1) → `proximity` (10). Em `_make_life` os sensores sanitizados mantêm essa ordem e ganham `SemanticMemorySensor` (3) + `LearnedSkillSensor` (3) + `CollectiveSemanticSensor` (4) = 42. **As 5 primeiras entradas do destino são `self_state` (4) + 1º raio** — confirma a ressalva da auditoria. Nada garante que os 5 pesos antigos fossem isso; na origem (cérebro construído à mão no teste) nem sequer há uma semântica definida.

### 2.7 Compatibilidade com os dois contratos (44 e 83)

- **Contexto base (44):** 32 sensores + 12 rota. **Vida 2+X (83):** 42 sensores + 41 extras. Ambas as opções **preservam o contrato-alvo**: nenhuma muda dimensões, nenhuma remove entradas, nenhuma toca em `route_planning` (sempre ligado, REGRAS §8.4). A Opção A expande **para** o contrato-alvo; a Opção C recusa-se a expandir **para** ele. A arbitrariedade semântica da Opção A é idêntica nos dois contextos (primeiras 5 entradas = `self_state` + 1º raio em ambos).

## 3. Opção A — expansão legada (lado do chamador)

**Definição:** em `_make_life`, quando `inherited_brain.interface is None`, não fabricar `source_interface`; chamar `expand_brain` no caminho legado (`allow_legacy_interface=True`, sem interfaces) — os 5 pesos ficam nas 5 primeiras entradas, as 78 restantes entram com peso 0 — **mais** A1 (carimbar a interface de destino) ou A2 (anexo com `allow_legacy_interface=True`), conforme §2.2.

### 3.1 Consequências arquiteturais

- **Mínima e local:** só `_make_life` muda (um ramo condicional). `expand_brain` não muda — o caminho legado já existe, já é testado (`test_musa_interface_contracts.py:209`, `test_example_run_a_to_b_helpers.py`), e já era o comportamento pré-`31a5e21e`. É uma **correção de regressão**, não um novo desenho.
- **Semântica declarada:** preserva-se a **forma**, não o significado. Os 5 pesos passam a pesar `self_state`+1º raio, seja lá o que pesavam antes. Isto tem de ficar documentado no código e nas REGRAS (quando a opção for implementada), porque é uma decisão de semântica, não um detalhe.
- **A1 vs A2** (§2.2): A1 integra a linhagem no sistema de interfaces (o filho fica identificado; o arquivo passa a guardar entradas identificadas; nascimentos futuros usam o remapeamento conforme). A2 mantém a honestidade da proveniência (o cérebro continua "não identificado") ao preço de perpetuar o estado legado e exigir permissão explícita em cada nascimento dessa linha.
- **Não resolve** o mesmo padrão em `enable_spatial_chat_decision` / `enable_individual_learning` (`population.py:161-267`): esses chamadores continuam a passar a interface do episódio como origem e crasham do mesmo modo perante um membro legado de largura diferente. A Opção A aplicada só a `_make_life` deixa essa latência viva (ver §3.3 e §7).

### 3.2 Compatibilidade

- **Contrato 44 (base) e 83 (vida 2+X):** compatível com ambos — a expansão é sempre **para** o contrato-alvo, qualquer que ele seja. O caminho legado não depende de nenhuma interface, por isso não há nada para dessincronizar quando o contrato mudar (sensores, rota, novos blocos).
- **`route_planning` sempre ligado:** preservado; a rota entra com peso 0 como as restantes 78 entradas novas.
- **Módulo 07 (contratos de interface):** tensão parcial. O módulo 07 diz que "dimensão igual não prova equivalência" e que cérebros sem interface só conectam com permissão explícita. A Opção A **respeita** isso em A2 (permissão explícita, sem carimbo falso) e **contorna-o** em A1 (carimbo sem equivalência de proveniência). Em contrapartida, A não enfraquece nenhuma guarda existente para cérebros conformes: o remapeamento com interfaces continua intacto e continua a ser o caminho para todos os cérebros identificados.

### 3.3 Impacto no nascimento

| Via de nascimento | Efeito da Opção A |
|---|---|
| `_make_life` com pai vivo Alfa | Nenhum — o pai vivo é conforme e carimbado; o ramo legado nem é atingido. |
| `_make_life` com pai do arquivo (`BehaviorArchive.sample_parent()`) | O nascimento **sucede**: o pai legado expande-se para 83/5, sofre mutação (≥1 parâmetro garantido) e o filho nasce. O filho é um descendente mutado de um ponto de partida arbitrário — não uma continuação fiel da política do pai. |
| `enable_spatial_chat_decision` / `enable_individual_learning` com membro legado | **Nenhum efeito** (se a Opção A for aplicada só a `_make_life`). O crash latente permanece: membro de checkpoint antigo com largura ≠ interface do episódio → mesmo `AssertionError` (ou `ValueError`, se a Opção B acompanhar). Para cobrir estas vias seria preciso aplicar o mesmo ramo legado ali — decisão de âmbito a tomar com a Opção A. |

### 3.4 Comportamento esperado em produção

- **O ciclo continua.** Um pai legado sorteado do arquivo produz um filho válido; o experimento não morre. A degradação é **semântica e limitada**: um filho (e só um, por nascimento) nasce de 5 pesos arbitrariamente colocados + zeros + mutação. Como a mutação garante ≥1 parâmetro alterado e a seleção posterior julga o filho pelo desempenho, o custo é um indivíduo potencialmente fraco numa população — não uma corrupção sistémica. A linhagem dessa linha, após a primeira expansão, volta a ser totalmente funcional (largura 83; nascimentos seguintes preservam todos os pesos por remapeamento identidade — ver §2.2).
- **Degradação máxima:** se o arquivo estiver cheio de entradas legadas, até 15% (30% em estagnação) dos nascimentos `score_floor` nascem deste modo até essas entradas serem deslocadas por cérebros melhores. É uma degradação transitória e autolimitada, não permanente.
- **Com A1**, o filho arquivado fica identificado e a linhagem "lava" o estado legado numa geração. **Com A2**, o estado legado perpetua-se no arquivo (entradas sem interface), mas sem perda repetida de pesos (a largura já é 83).

### 3.5 Efeito no teste atual

- **Passa como está** — com A1 ou A2 (e só com um deles; sem eles, falha no anexo — §2.2). O teste afirma apenas forma final 83/5, que a expansão legada produz. Nenhuma reescrita necessária, mas o teste **não prova** a semântica: seria preciso afirmar a colocação exata dos pesos (primeiras 5 posições, resto zero, antes da mutação) para a opção ficar guardada (ver §8).

## 4. Opção C — recusa explícita (lado do chamador)

**Definição:** em `_make_life`, exigir a interface de origem verdadeira; se `inherited_brain.interface is None`, recusar com `ValueError("cérebro herdado sem interface identificada")` em vez de expandir. Os cérebros sem interface ficam fora do âmbito da linhagem.

### 4.1 Consequências arquiteturais

- **Clara e honesta:** nenhuma semântica é inventada; nenhum peso é colocado numa posição que não lhe pertence; nenhum carimbo falso é emitido. O sistema de interfaces do módulo 07 fica íntegro: "sem interface identificada" significa "fora da linhagem", sem exceções silenciosas.
- **Muda o contrato da linhagem:** hoje o teste codifica que "cérebro pequeno expande-se". Sob C, a linhagem passa a exigir proveniência identificada — uma **nova regra de âmbito**, não uma correção de bug. É a opção que mais depende da decisão 3 (H-G3/D8, herança de linhagem — adjacente): se a linhagem for definida como "só cérebros identificados", C é coerente; se tiver de aceitar "qualquer cérebro antigo", C é incoerente.
- **Âmbito da recusa:** como especificada, a recusa vive em `_make_life`. `expand_brain` manteria o seu caminho legado (usado por testes e por outros chamadores), o que deixa uma assimetria: o mesmo cérebro legado é recusado no nascimento mas expansível noutros pontos. Se a intenção for "fora do âmbito da linhagem" em geral, a recusa (ou o tratamento legado) teria de ser decidida também para `enable_spatial_chat_decision` / `enable_individual_learning` — que hoje crasham do mesmo modo e ficariam igualmente por decidir.
- **Exige um pré-requisito que não existe: higiene/migração do arquivo.** Enquanto `behavior-archive.json` contiver entradas legadas, C garante que o experimento **vai** tropeçar nelas (ver §4.3). Sem uma migração do arquivo (descartar ou identificar entradas legadas) ou sem uma política de fallback no chamador, C é uma armadilha determinística, não uma guarda.

### 4.2 Compatibilidade

- **Contrato 44 e 83:** compatível por vacuidade — C não expande nada, por isso não toca em nenhum contrato. Mas também não herda nada: um pai legado deixa de contribuir fosse o que fosse.
- **`route_planning` sempre ligado:** sem relação.
- **Módulo 07:** totalmente coerente — é a opção que mais respeita o desenho dos contratos.

### 4.3 Impacto no nascimento

| Via de nascimento | Efeito da Opção C |
|---|---|
| `_make_life` com pai vivo Alfa | Nenhum — pai conforme, nunca recusado. |
| `_make_life` com pai do arquivo | **Recusa com `ValueError`** no momento do nascimento. Sem fallback definido, ver §4.4. |
| `enable_spatial_chat_decision` / `enable_individual_learning` com membro legado | **Nenhum efeito** (se C for aplicada só a `_make_life`). A latência permanece — e aqui a recusa nem sequer está especificada: continuaria a ser o `AssertionError` (ou `ValueError` com a Opção B). |

### 4.4 Comportamento esperado em produção

- **O ciclo MORRE.** O `ValueError` propaga-se sem tratamento no laço principal (§2.4) e o processo do experimento termina a meio — sem vencedor, sem resumo final, com o `round_scope` fechado pelo `finally`. A degradação não é parcial: é **total e imediata** no primeiro nascimento que sortear um pai legado. E como o arquivo persiste entre corridas, **reiniciar não resolve**: o mesmo ficheiro legado volta a ser sorteado (15%/30% dos nascimentos `score_floor`) até as entradas legadas serem deslocadas — o que nunca acontece, porque o experimento morre antes de registar cérebros melhores. É um **bloqueio determinístico**, não um risco probabilístico.
- **Para C ser viável em produção seria preciso, além da recusa, uma política de fallback no chamador** — ex.: descartar o pai legado e usar o Alfa vivo, ou linhagem aleatória — o que **não faz parte da Opção C como especificada** e é, na prática, uma terceira decisão (C+fallback). Sem ela, C converte um crash latente e raro (só com ficheiro legado) num crash explícito e bloqueante nas mesmas condições.
- No caminho de serviço a morte é menos bruta (`ServiceError` na retoma), mas a retoma aborta na mesma.

### 4.5 Efeito no teste atual

- **Não passa como está — precisa de reescrita.** O teste afirma a expansão (83/5); sob C a chamada levanta `ValueError` e o teste falha (com uma exceção diferente, mas falha). Duas reescritas possíveis, mutuamente exclusivas:
  1. **Teste de recusa:** afirmar que `_make_life` com cérebro sem interface levanta `ValueError` com a mensagem definida; o teste muda de nome e de propósito (deixa de codificar a expansão).
  2. **Teste de expansão com interface real:** dar ao cérebro pequeno uma `source_interface` verdadeira de 5 entradas (contratos de sensores de 5 + extras vazios) e afirmar o remapeamento para 83/5 — o que testa o caminho conforme, não o legado.
- Qualquer das duas apaga do conjunto de testes a codificação atual ("cérebro pequeno expande-se"), que era o comportamento verde antes de `31a5e21e`.

## 5. Opção B — diagnóstico (acompanhamento, não solução)

**Definição:** em `expand_brain` (`brain_upgrade.py:181`), substituir o `assert` nu por `ValueError` explícito com os valores (`brain.input_size`, `sensor_width`, `len(extra_mapping)`, larguras das interfaces de origem e destino) e validar a pré-condição `brain.input_size == largura(source_interface)` antes do remapeamento.

- **O que muda:** o erro passa a ser acionável (valores visíveis, exceção que sobrevive a `python -O`, mensagem pesquisável nos logs) em vez de um `AssertionError` vazio que desaparece sob `-O` e vira `IndexError` (§2.5).
- **O que NÃO resolve:** nada sobre o nascimento. Sozinha, B **não faz o teste passar** (continua a falhar, com `ValueError` em vez de `AssertionError`) e **não muda o comportamento em produção**: o `ValueError` também não é tratado no laço principal (§2.4) — o processo morre na mesma, só com uma mensagem melhor. B é, por isso, **acompanhamento obrigatório de A ou de C**, nunca alternativa a elas.
- **Com A:** B protege o caminho conforme — um cérebro declarado não-conforme (interface presente mas largura errada, sensores não-prefixo, extras fora de subsequência) continua a ser recusado com diagnóstico, enquanto o legado sem interface segue o ramo legado. É o par correto: A trata o legado, B diagnostica o declarado.
- **Com C:** B é o mecanismo que torna a recusa explícita dentro de `expand_brain`, mas C precisa da recusa **em `_make_life`** (antes sequer de chamar `expand_brain` com interface fabricada) para a mensagem ser a definida ("cérebro herdado sem interface identificada") e não um erro genérico de dimensões.
- **Detalhe de implementação a notar (para a futura correção):** a validação deve acontecer **antes** de qualquer mutação de `weights` (hoje o `assert` está dentro do ramo `if extra_inputs`, depois de `weights`/`biases` já terem sido copiados — cópias, não mutação do original — mas antes do remapeamento; uma validação antecipada é mais limpa).

## 6. Comparação lado a lado

| Critério | Opção A (+ A1 ou A2) | Opção C | Opção B (sozinha) |
|---|---|---|---|
| Teste atual | Passa como está | Precisa de reescrita | Continua a falhar |
| Ciclo em produção com pai legado | Continua; 1 filho fraco por nascimento | **Morre** (processo termina) | Morre (com melhor mensagem) |
| Semântica dos 5 pesos | Arbitrária (forma, não significado) | Não existe (recusa) | — |
| Código a mudar | Só `_make_life` (+ A1/A2) | Só `_make_life` (+ fallback, se quiser continuar) | Só `expand_brain:181` |
| `enable_*` com membro legado | Continua latente | Continua latente | Diagnóstico melhor, crash igual |
| Arquivo legado persistente | Tolerado; autolimita-se | **Bloqueio determinístico** até migração | Não resolve |
| Coerência com módulo 07 | Parcial (A2 respeita; A1 contorna) | Total | Total |
| Reversibilidade | Alta (trocar de ramo depois) | Baixa (regra de âmbito; teste reescrito) | Total |
| Pré-requisito | Nenhum | Migração do arquivo e/ou fallback | Nenhum |

## 7. Recomendação TÉCNICA (não é uma decisão — a escolha é do Alexandre)

**Recomendo a Opção A, na variante A1 (carimbar a interface de destino no cérebro expandido), acompanhada da Opção B (ValueError explícito em `expand_brain`).**

Porquê, por ordem de peso:

1. **Restaura um comportamento que era verde e codificado em teste.** O teste existe desde antes de `31a5e21e` e codifica a intenção "cérebro pequeno expande-se". A Opção A é uma correção de regressão mínima e local; a Opção C é uma mudança de regra de âmbito (o que pertence à linhagem) disfarçada de correção.
2. **É a única opção sob a qual o experimento continua.** A degradação de A é limitada e transitória (um filho fraco por nascimento sorteado; a linhagem volta a ser funcional após uma geração). A degradação de C é total e determinística com ficheiro legado — e o ficheiro legado persiste entre corridas, por isso C sem migração do arquivo ou fallback é um bloqueio, não uma guarda.
3. **A1 é preferível a A2** porque fecha o estado legado numa geração: o filho fica identificado, o arquivo passa a guardar entradas identificadas e os nascimentos seguintes preservam todos os pesos. A2 perpetua o estado não-identificado e exige permissão explícita em cada nascimento futuro dessa linha, sem nenhum ganho funcional (a largura já é 83 após a primeira expansão; a "honestidade" de A2 compra-se com burocracia permanente). A falsidade do carimbo em A1 é só de proveniência — a partir do nascimento, os pesos operam de facto sobre as entradas da interface carimbada — e deve ser compensada registando a proveniência nos metadados do nascimento (`legacy_expansion`), para o rasto não se perder.
4. **A Opção B deve acompanhar** porque o `assert` nu é objetivamente inadequado (sem valores, removível com `-O`) e porque, com A, B continua a guardar o caminho conforme contra cérebros declarados mas não-conformes.
5. **Âmbito a decidir junto:** aplicar o mesmo ramo legado (A) a `enable_spatial_chat_decision` / `enable_individual_learning`, ou deixá-los latentes. Recomendo aplicar — são o mesmo padrão ("origem identificada pelo episódio") e o mesmo crash — mas é uma decisão de âmbito separada, a confirmar com a Opção A.

O que me faria mudar de recomendação: se o Alexandre decidir que a linhagem é, por definição, só cérebros identificados (decisão 3 a tender para aí) **e** aceitar o custo de migrar/descartar o arquivo legado antes de qualquer corrida — aí a Opção C passa a ser a coerente. Sem essas duas condições, C é a opção mais arriscada.

## 8. Testes adicionais necessários para validar a futura correção

Para a **Opção A** (os de C estão marcados):

1. **O próprio teste em falha** — deve passar (forma 83/5) e afirmar também determinismo (duas expansões iguais) e a colocação exata dos pesos antigos (primeiras 5 posições, resto zero, **antes** da mutação — hoje a mutação corre antes do anexo e obscurece a colocação; o teste precisa de isolar a expansão ou de fixar a mutação).
2. **Anexo após expansão legada** (o fosso encontrado em §2.2): `_make_life` com cérebro sem interface deve devolver uma vida anexada e válida — com A1, `child.agent.brain.interface` é a interface de destino; com A2, o anexo usa `allow_legacy_interface=True` e `interface is None`. Sem este teste, A "passa" em `expand_brain` e falha no anexo.
3. **Ida-e-volta pelo arquivo:** registar no `BehaviorArchive` um cérebro nascido por expansão legada, fazer `sample_parent`, renascer por `_make_life` — o ciclo não pode morrer e, com A1, os pesos do filho devem ser preservados no neto (remapeamento identidade).
4. **`expand_brain` com cérebro não-conforme + interfaces declaradas** — cérebro menor que a largura da `source_interface`: comportamento definido pela opção escolhida (expansão legada ou `ValueError` claro, nunca `AssertionError` nu). Com B, a mensagem deve conter os valores (5 vs 83, larguras das interfaces).
5. **`enable_spatial_chat_decision` / `enable_individual_learning` com membro de cérebro legado de largura diferente** — mesmo critério do item 3 (não pode derrubar a retoma; comportamento igual ao da opção escolhida), **se** o âmbito da correção as incluir (§7.5).
6. **Negativos a preservar:** cérebro maior que o alvo → `ValueError`; contratos de sensores não-prefixo → `ValueError`; extras de origem fora de subsequência → `ValueError`; expansão sem interfaces e sem `allow_legacy_interface=True` → `ValueError` (já coberto por `test_musa_interface_contracts.py:194-209` — manter como regressão).
7. **Comportamento sob `python -O`** (verificação manual, não pytest): confirmar que o `assert` substituído por `ValueError` sobrevive e que nenhum outro `assert` nu guarda uma pré-condição de dimensões em `brain_upgrade.py`.
8. **Rerun dos ficheiros afetados:** `tests/test_example_run_a_to_b_make_life.py`, `tests/test_musa_interface_contracts.py`, `tests/test_chat_decision_compat.py` (base da auditoria: 53 passed / 1 failed) — e, antes de qualquer declaração de verde, a suíte completa, dado que os grupos A e B continuam abertos e partilham a mesma família de causas.
9. **Para a Opção C (se escolhida):** teste de recusa (`ValueError` com a mensagem definida) em `_make_life`; teste da reescrita do teste atual (uma das duas formas de §4.5); teste do **fallback** no chamador, se C+fallback for adotado (pai legado descartado → Alfa vivo ou linhagem aleatória; o ciclo continua e o nascimento é registado como tal nos metadados); e teste de **migração do arquivo** (ficheiro pré-módulo 07 carregado sem entradas legadas ativas, ou descartado com registo).

## 9. Riscos e dependências

| Risco / dependência | Nota |
|---|---|
| **Decisão 3 (H-G3/D8, herança de linhagem)** | **Adjacente apenas** (como na auditoria §4.7): define o âmbito do que viaja na linhagem. Se cérebros legados sem interface ficarem fora da linhagem, favorece C; se a linhagem tiver de aceitar qualquer cérebro antigo, favorece A. Não decide a semântica dos 5 pesos. |
| Decisões 1, 2, 4, 5, 6, 7, 8 | Nenhuma dependência para C (a 4/D3 é direta para B1-1, não para aqui). |
| **Arquivo legado persistente** | Risco principal de C (§2.3, §4.4). Não há migração nem validação na carga; `schema_version` não distingue ficheiros pré-módulo 07. |
| **Sem rede de segurança no nascimento** | Qualquer das opções que levante exceção em `_make_life` mata o processo (§2.4). Isto é um risco estrutural do ciclo, independente da opção — vale uma decisão futura própria (fallback no nascimento), mas não faz parte desta etapa. |
| **Carimbo A1 apaga proveniência** | Mitigável com marcador `legacy_expansion` nos metadados do nascimento (§7.3). Sem ele, um cérebro carimbado-legado é indistinguível de um conforme. |
| **`enable_*` fora do âmbito** | Se a correção cobrir só `_make_life`, o mesmo crash fica latente na retoma de checkpoints antigos (§2.1, §3.3). |
| **Semântica arbitrária de A** | Os 5 pesos não têm significado garantido; o filho é julgado pela seleção, mas a primeira geração dessa linha parte de um ponto arbitrário. Aceitável como regressão (era o comportamento pré-`31a5e21e`), mas deve ficar documentado, não implícito. |

## 10. Estado do repositório e encerramento

- HEAD inicial: `8d878b97`. HEAD final: o commit que adiciona este documento (ver cabeçalho).
- Este documento é a **única** alteração: `docs/experiments/chat-vivos-fase1/INVESTIGACAO-GRUPO-C-2026-12-11.md`.
- Nenhuma alteração funcional, nenhum teste alterado, `REGRAS_DO_PROJETO.md` intocado.
- Os ficheiros de auditoria não commitados (`AUDITORIA-COMPLETA-2026-12-11.md`, `AUDITORIA-GRUPOS-B-C-2026-12-11.md`) ficam como estavam — não foram commitados.
- Nenhuma das 8 decisões pendentes foi executada; nenhuma correção foi implementada.
- **Próxima ação: aguardar a decisão de Alexandre** — Opção A (com A1 ou A2) vs Opção C, com a Opção B como acompanhamento — antes de implementar qualquer correção. Se a escolha for A, confirmar também o âmbito (`enable_*` incluídos ou não) e o marcador de proveniência.
