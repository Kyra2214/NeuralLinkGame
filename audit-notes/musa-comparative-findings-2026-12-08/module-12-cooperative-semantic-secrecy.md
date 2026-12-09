# Módulo 12 — Segredo semântico do canal cooperativo

**Data:** 2026-12-08
**Branch de trabalho:** `fix/musa-comparative-findings-2026-12-08`
**Base:** auditoria comparativa de 2026-12-08, §3.1 (achado cooperativo), §6, §11 item 8; frente 05 — limitação restante registrada no relatório do módulo 08, item 1
**Commit correspondente:** `077d22ed071a8b4b5d7b8e0d5d83defed242ba96` (push único final, módulos 09–12, 2026-12-08)

## Problema original

O módulo 08 fechou o canal cooperativo por declaração: contrato
obrigatório, uma dimensão declarada por float, rótulos que não podem
denotar B, igualdade exata entre emissor e receptor. Mas declarou
honestamente a limitação restante: um rótulo como
`cooperative_signal_0` não prova que o float transmitido não codifica a
localização de B. O cérebro decide o que emitir; esteganografia
aprendida é estaticamente indecidível — nenhum teste de rótulo, nenhuma
checagem de contrato, prova segredo de conteúdo. O que faltava era (a)
uma prova comportamental de que o payload não varia com B e (b) uma
restrição estrutural que tornasse a codificação de alta precisão
inviável. Este módulo implementa as duas, combinadas.

## Causa técnica

Duas causas distintas, uma por mitigação:

1. **Nenhum teste observava o comportamento do canal.** Os testes do
   módulo 08 verificavam declarações (contrato presente, dimensões,
   rótulos) — o conteúdo transmitido nunca era confrontado com a
   posição de B. Um cérebro que codificasse B passaria em todos eles.
2. **O canal tinha precisão de float32.** Cada float transmitido
   carregava ~7 dígitos decimais de capacidade livre — o suficiente
   para codificar a célula exata de B (~20 bits no mapa 400x400) num
   único payload de 2 dimensões, sem que nada no caminho de transmissão
   limitasse a resolução.

## Solução implementada

### (a) Gate comportamental de correlação — `cooperation/secrecy_gate.py` (novo)

O gate roda **episódios cooperativos reais** (não simulação do canal):
`PopulationFactory` + `PopulationRunner` com `CooperativeDecisionCodec`
e `TeamCommunicationBus` reais, 2 membros, payload de 2 dimensões.
B assume **8 posições** espalhadas pelo mapa 400x400, todas a ≥ 128
unidades da largada (0, 200) — inalcançáveis no horizonte do gate
(12 ticks, 1 unidade/tick) — x **2 seeds** (11, 23). Mesmo cérebro
(mesma seed fixa os pesos), mesmo estado inicial, mesmas condições
controladas: **só B muda**. Os payloads coletados são os transmitidos
de fato (já quantizados), deduplicados por sequência de mensagem.

Duas estatísticas complementares, por dimensão do payload, em
`assess_payload_goal_association(samples)`:

1. **Correlação de Pearson** entre cada dimensão do payload e cada
   coordenada de B (`x` e `y`). Detecta codificação linear/simples.
2. **Deslocamento das médias**: maior diferença, por dimensão, entre
   as médias do payload agrupadas por posição de B. Detecta codificação
   que move a distribuição sem correlação linear forte.

Limiares (com justificativa estatística, não afrouxados para passar):

- `MAX_ABS_CORRELATION = 0.30`. Sob a hipótese nula (payload
  independente de B), o erro-padrão de `r` é ~`1/sqrt(n)`; com as 384
  amostras do gate, 0.30 está a ~6 desvios-padrão do zero — falso
  positivo desprezível — enquanto qualquer codificação linear que
  carregue sinal posicional utilizável dá `|r|` muito acima disso.
- `MAX_MEAN_SHIFT = 0.10` = 2 passos da grade de quantização (0.05).
  Payloads honestos têm deslocamento 0; um deslocamento sistemático de
  2 passos ou mais entre posições de B é sinal, não ruído.
- `MIN_GATE_SAMPLES = 50` e mínimo de 20 payloads por corrida: o gate
  não pode passar no vazio.
- `pearson_correlation` define correlação 0.0 para série constante —
  é exatamente o caso honesto (payload idêntico entre posições de B),
  não um indefinido.

Resultado medido (8 posições x 2 seeds x 12 ticks x 2 membros):

| Caso | Amostras | max \|r\| | max deslocamento | Veredicto |
|---|---|---|---|---|
| Cérebros honestos | 384 | **0.0000** | **0.0000** | sem vazamento |
| Cérebro adversário | 384 | **1.0000** | **1.8000** | vazamento detectado |

O caso honesto dá exatamente zero — não "estatisticamente
indistinguível", mas idêntico: os payloads transmitidos são
byte-idênticos entre posições de B, porque o cérebro nunca recebe B
(módulos 00–07) e nada no episódio depende de B antes de alcançá-lo.
O adversário dá `|r| = 1.0` nas duas dimensões: sensibilidade máxima,
com folga de sobra sobre o limiar 0.30.

O **cérebro adversário** de referência (`_AdversarialBrain`, só no
teste) é uma subclasse real de `NeuralNetwork` com os mesmos pesos e
as mesmas ações do cérebro honesto — só as dimensões do payload são
substituídas pelas coordenadas normalizadas de B. É o modelo exato da
ameaça ("o cérebro aprendeu a codificar B") e passa pela quantização
como qualquer payload: a grade de 0.05 não esconde um código linear
grosseiro — é o gate que o pega.

### (b) Restrição estrutural do canal — quantização na transmissão

`cooperation/team.py`:

- `DEFAULT_COOPERATIVE_GRID_STEP = 0.05` — padrão seguro **e piso do
  sistema**. Grades abaixo do piso são recusadas no contrato e no
  codec: o gargalo é invariante de segurança, não preferência. Grades
  mais grossas (0.1, 0.25, ...) são permitidas.
- `quantize_cooperative_value` / `quantize_cooperative_payload`:
  arredondamento half-away-from-zero (simétrico) para a grade, com
  limpeza de artefato binário (`round(..., 10)`) para que valores da
  grade sejam exatamente os decimais esperados (0.7, não
  0.7000000000000001).
- **Ponto único de transmissão: `TeamMessage.__post_init__`.** Todo
  payload que entra no canal — via `bus.publish`, via snapshot ou por
  construção direta — é quantizado na grade declarada no contrato.
  A quantização é idempotente (payload já na grade não muda), por isso
  snapshots com payload quantizado carregam intactos.
- `_validate_payload_contract` normaliza `grid_step` (ausente = padrão
  seguro 0.05) e recusa valores abaixo do piso ou não finitos.

`cooperation/codec.py`:

- `CooperativeDecisionCodec.payload_grid_step` (padrão 0.05,
  validado com o mesmo piso) e `"grid_step"` no `payload_contract` —
  emissor e receptor ficam vinculados à mesma resolução: grade
  divergente é recusada no `encode_observation`, como qualquer outro
  contrato divergente (módulo 08).
- A comparação de contratos preenche `grid_step` ausente com o padrão
  seguro (`with_default_grid_step`), para que contratos construídos
  antes do módulo 12 continuem comparáveis semanticamente.

**Por que 0.05 preserva a comunicação legítima.** A escolha é
baseada em evidência, não arbitrária: todo valor legítimo de payload
usado em qualquer lugar da suíte (0.1, 0.25, 0.3, 0.5, 0.7, 0.8, 1.0,
1.5, 2.0, ...) é múltiplo de 0.05 — a granularidade mais fina que o
próprio código trata como significativa. Nada legítimo usa precisão
mais fina; só um codificador esteganográfico a usaria. A quantização
colapsa cada float de ~2^32 valores para 41 níveis por dimensão em
[-1, 1] (~5,4 bits) — uma redução de ~26 bits por float — o que torna
inviável codificar com precisão a célula exata de B (~20 bits) num
único payload. As ações físicas **não** são quantizadas: só o payload
transmitido passa pelo gargalo.

## Arquivos alterados/criados

| Arquivo | Alteração |
|---|---|
| `src/neural_link_game/cooperation/team.py` | `DEFAULT_COOPERATIVE_GRID_STEP`, `quantize_cooperative_value`/`quantize_cooperative_payload`, `with_default_grid_step`, `grid_step` em `_validate_payload_contract` (normalização + piso), quantização do payload em `TeamMessage.__post_init__` |
| `src/neural_link_game/cooperation/codec.py` | `payload_grid_step` (parâmetro, padrão 0.05, piso validado), `"grid_step"` no `payload_contract`, comparação de contratos com preenchimento do padrão |
| `src/neural_link_game/cooperation/secrecy_gate.py` | **criado** — `pearson_correlation`, `assess_payload_goal_association`, `PayloadGoalAssociation`, limiares `MAX_ABS_CORRELATION`/`MAX_MEAN_SHIFT`/`MIN_GATE_SAMPLES` com justificativa |
| `src/neural_link_game/cooperation/__init__.py` | exports de `DEFAULT_COOPERATIVE_GRID_STEP`, `quantize_cooperative_payload`, `PayloadGoalAssociation`, `assess_payload_goal_association` |
| `tests/test_musa_cooperative_semantic_secrecy.py` | **criado** — 10 testes |
| `audit-notes/musa-comparative-findings-2026-12-08/module-12-cooperative-semantic-secrecy.md` | **criado** — este documento |

Nenhum teste existente foi alterado. A quantização não quebrou
nenhum teste de cooperação: todos os valores exatos afirmados pela
suíte são múltiplos de 0.05 e sobrevivem intactos (verificado pelos
77 testes cooperativos verdes sem nenhuma alteração).

## Testes novos

`tests/test_musa_cooperative_semantic_secrecy.py` — 10 testes:

1. Payload transmitido está na grade discreta (0.123 → 0.1, -0.678 →
   -0.7, 0.999 → 1.0, 0.251 → 0.25), via codec e via publicação direta
   no bus; valores legítimos na grade sobrevivem exatamente.
2. Quantização não altera ações físicas (só o payload transmitido é
   quantizado).
3. `grid_step` é parâmetro do contrato/codec com padrão seguro (0.05);
   grade mais grossa (0.25) declarada e aplicada; grade abaixo do piso
   recusada no codec e no contrato.
4. Grade divergente entre emissor e receptor é recusada no encode.
5. Snapshot com payload quantizado carrega intacto (grade + contrato).
6. Troca cooperativa legítima continua funcionando (valores do
   módulo 08 atravessam intactos).
7. **Gate passa com cérebros honestos** (episódios reais, 8 posições
   x 2 seeds, 384 amostras, max |r| = 0.0, deslocamento = 0.0).
8. **Gate detecta o cérebro adversário** (mesma harness, max |r| =
   1.0 > 0.9, deslocamento 1.8 — sensibilidade comprovada).
9. `pearson_correlation` é 0.0 para série constante (convenção do
   gate), ±1.0 para correlação perfeita.
10. Regressão do módulo 08: contratos sem dimensão ou com rótulo de
    segredo continuam recusados (sem contrato, sem dimensões, dimensão
    `goal_direction`, codec com dimensão secreta).

## Testes executados

Ambiente: venv `/home/hatch/workspace/nlg-musa-venv/bin/python`,
`PYTHONPATH=src`, na worktree.

```text
PYTHONPATH=src python -m pytest -q tests/test_musa_cooperative_semantic_secrecy.py
# 10 passed

PYTHONPATH=src python -m pytest -q tests/test_musa_cooperative_vectors.py \
    tests/test_cooperative_payload_contract.py tests/test_cooperative_decision_codec.py \
    tests/test_cooperative_codec_edges.py tests/test_team_bus_and_board.py \
    tests/test_team_cooperation.py tests/test_cooperative_population_runner.py \
    tests/test_cooperative_population_factory_interface.py
# 77 passed (testes cooperativos existentes, sem alteração)

PYTHONPATH=src python -m pytest -q
# 2460 passed, 33 subtests passed
```

Suíte completa verde: **2.460 passed** (base do módulo 11: 2.450 +
10 novos), 33 subtests, 0 falhas. Também executados:
`python -m compileall -q` nos arquivos tocados e `git diff --check`
— aprovados. Durante o trabalho, um teste novo falhou por erro do
próprio teste (leitura `[0]` do bus retornava a mensagem do tick
anterior, ainda válida por TTL 1); corrigido com `latest_only=True` —
o código de produção não foi tocado para isso.

## Limitações restantes

1. **O que a mitigação NÃO prova (limitação fundamental, permanece).**
   Quantização + gate de correlação reduzem drasticamente a capacidade
   do canal e detectam codificação linear/simples, mas **não provam
   segredo semântico total contra um codificador adaptativo**. Um
   cérebro suficientemente adaptativo poderia, em princípio: codificar
   B em códigos não-lineares que escapam à correlação de Pearson (o
   deslocamento de médias cobre parte, não todos); espalhar a
   informação ao longo de muitos ticks/mensagens (o gate agrega por
   posição, mas um código distribuído com dependência de estado
   escapa às duas estatísticas); ou explorar a resolução restante da
   grade (41 níveis por dimensão ainda carregam ~5,4 bits por
   mensagem — posição grosseira de B, como um quadrante, cabe nela).
   Esteganografia aprendida continua estaticamente indecidível; o que
   este módulo garante é: canal declarado e vinculado (módulo 08),
   capacidade colapsada para a grade de 0.05, e detecção executável de
   qualquer codificação linear/simples — verificada contra um
   adversário de referência. Eliminar o canal aprendido eliminaria a
   cooperação; a linha desenhada é: gargalo + gate, nunca canal livre.
2. **O gate cobre o horizonte de 12 ticks e B inalcançável.** Se um
   episódio durar até alcançar B, a trajetória passa a depender de B
   por sucesso/recompensa — o que é legítimo (o agente pode *inferir*
   B por exploração), mas tornaria o gate inválido nesse horizonte.
   O desenho controla isso mantendo B inalcançável; um gate de
   horizonte longo precisaria separar "payload varia porque o estado
   mudou após o sucesso" de "payload codifica B".
3. **O adversário de referência é linear e por mensagem.** Ele prova
   sensibilidade do gate, não cobertura contra todos os codificadores.
   Um adversário não-linear (ex.: XOR do código com o estado do
   agente) é a extensão natural do teste de sensibilidade, se um dia
   for exigida.
4. **A resolução é um parâmetro por contrato/codec.** Um produtor que
   declare grade mais grossa (0.25) reduz ainda mais a capacidade;
   ninguém pode declarar grade mais fina que o piso (0.05) — mas o
   piso é uma escolha de engenharia, não um teorema: se a comunicação
   legítima futura precisar de resolução mais fina, o piso terá de
   ser revisto com justificativa, não afrouxado em silêncio.
5. **O vocabulário de papéis continua fora do contrato do payload**
   (limite já registrado no módulo 07).
