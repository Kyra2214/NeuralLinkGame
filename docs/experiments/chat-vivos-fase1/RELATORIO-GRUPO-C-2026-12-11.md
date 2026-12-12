# RELATÓRIO — Grupo C: expansão legada com interface de destino carimbada (Opção A1+B)

**Data:** 2026-12-11
**Repositório:** Kyra2214/NeuralLinkGame
**Branch:** `fix/chat-vivos-2026-12-10`
**HEAD inicial:** `cdd012d5`
**Decisão:** Alexandre, 2026-12-11 19:27 ("Ok" às recomendações) — Grupo C, Opção A1+B; Opção C REJEITADA. D3 registada em conjunto (REGRAS §10.2).
**Âmbito:** SOMENTE Grupo C (+ D3 nas regras). Nenhuma outra decisão pendente (1, 2, 3, 5, 6, 7, 8) executada; nenhuma pendência segurada tocada. Nada de push, merge, PR ou CI. Commits locais apenas.

## 1. Causa raiz (resumo da investigação)

- `expand_brain` (`evolution/brain_upgrade.py:181`) exigia, por `assert` nu, `sensor_width + len(extra_mapping) == brain.input_size` — pré-condição não documentada de que `brain.input_size` é exatamente a largura da `source_interface`.
- `_make_life` (`examples/run_a_to_b_population.py:346-350`) fabricava a `source_interface` quando o cérebro herdado não tinha interface (`or episode.observation_interface()`), fingindo que um cérebro de 5 entradas conformava a interface completa de 83 entradas → `AssertionError`.
- A investigação (§2.2) encontrou ainda um segundo fosso: `expand_brain` no caminho legado devolve `interface=None`, e `Individual.attach_brain` (`domain/individual.py:174-180`) recusa cérebro sem interface sem `allow_legacy_interface` — sem carimbo (A1) ou anexo legado (A2), a Opção A trocava um `AssertionError` em `expand_brain` por um `ValueError` em `attach_brain`.
- Detalhe completo: `docs/experiments/chat-vivos-fase1/INVESTIGACAO-GRUPO-C-2026-12-11.md`; auditoria §4: `docs/experiments/chat-vivos-fase1/AUDITORIA-GRUPOS-B-C-2026-12-11.md`.

## 2. Solução implementada (Opção A1+B)

### 2.1 `expand_brain` — parâmetro `stamp_interface` + `ValueError` explícito

- Novo parâmetro `stamp_interface: dict | None = None`: só válido no caminho legado (sem `source_interface`/`target_interface`) e só com `allow_legacy_interface=True` explícito — ambos os abusos são recusados com `ValueError`. O carimbo passa pelo construtor `NeuralNetwork` (que valida a forma da interface), nunca por atribuição direta que contorne `brain.py:73-86`.
- O `assert` nu da linha 181 foi substituído por `ValueError` explícito com os valores (`brain.input_size`, largura dos sensores de origem, número de extras, larguras das interfaces de origem e destino), validado **antes** de qualquer cópia/mutação de pesos. Um cérebro **declarado** mas não-conforme continua a ser recusado com diagnóstico.
- Sem carimbo, o caminho legado continua a devolver `interface=None` (comportamento codificado em `test_musa_interface_contracts.py:209`, preservado como regressão).

### 2.2 `_make_life` — ramo legado + proveniência

- Quando `inherited_brain.interface is None`, NÃO se fabrica `source_interface`: chama-se `expand_brain` no caminho legado (`allow_legacy_interface=True`) com `stamp_interface=episode.observation_interface()` (variante A1).
- Semântica declarada no código como arbitrária: os 5 pesos antigos passam a pesar `self_state` (4) + 1º raio, seja lá o que pesavam antes; preserva-se a forma, não o significado.
- Proveniência: `episode.recorder.set_metadata("legacy_expansion", True)` no nascimento legado (`False` nos restantes) — o marcador vive ao lado do `lineage_inheritance` (`"mutated_brain"`), sem alterar o seu valor.

### 2.3 `enable_spatial_chat_decision` / `enable_individual_learning` — mesmo ramo legado

- Ambas seguem o mesmo ramo legado quando o membro tem cérebro sem interface **e** largura diferente da interface do episódio (o defeito é o mesmo: crash na pré-condição do remapeamento).
- Um legado cuja largura **coincide** com a interface de origem usa o caminho conforme (remapeamento correto dos pesos da rota — no caminho legado os pesos da rota ficariam desalinhados pela inserção do bloco novo no meio). O defeito só existe quando a largura difere.
- **Nota de alcance (verificado no código):** o defeito não é alcançável hoje pelos caminhos de produção normais — `Individual.attach_brain` impõe igualdade de dimensões no anexo, por isso um membro anexado tem sempre `brain.input_size == largura da interface do episódio` no momento em que `enable_*` calcula a origem; e o restauro de checkpoint (`generation_checkpoint_repository.py:300`) anexa sem `allow_legacy_interface`, pelo que um cérebro legado nem chega a `enable_*` por essa via. O ramo legado é uma guarda de robustez para membros construídos por atribuição direta (o caso do teste) ou futuros caminhos de restauro — não uma correção de um crash de produção observado. Nada ficou por tratar nestas duas funções.

## 3. Regras registadas (commit separado)

REGRAS_DO_PROJETO.md §10 (nova seção, depois da §9):

- **§10.1 — Grupo C (A1+B):** expansão legada com interface de destino carimbada, semântica arbitrária declarada, marcador `legacy_expansion`, `ValueError` explícito em `expand_brain`, Opção C rejeitada.
- **§10.2 — D3:** marco DOOR só por contato sensorial próprio; a localização da porta NUNCA é partilhada como conhecimento coletivo validado (porta adjacente ao quartinho de B).

## 4. Validação

Ambiente: `TMPDIR=~/workspace/tmp-nlg`, venv `~/workspace/nlg-musa-venv`.

| Verificação | Resultado |
|---|---|
| Teste C (`test_small_inherited_brain_is_expanded_to_the_current_sizes`) | PASSA (forma 83/5) |
| Colocação exata dos pesos ANTES da mutação (5 primeiros, resto zero) + determinismo + carimbo | PASSA (teste novo, nível `expand_brain`) |
| Anexo após expansão legada (`_make_life`, `child.agent.brain.interface` = interface de destino) + marcador `legacy_expansion` | PASSA (teste novo) |
| Ida-e-volta pelo arquivo (registo → `sample_parent` → renascimento; pesos do filho preservados no neto, remapeamento identidade) | PASSA (teste novo; mutação fixada no teste para isolar a expansão) |
| `expand_brain` com cérebro não-conforme + interfaces declaradas → `ValueError` com os valores, nunca `AssertionError` | PASSA (teste novo) |
| `stamp_interface` fora do caminho legado / sem `allow_legacy_interface` → `ValueError` | PASSA (teste novo) |
| `enable_spatial_chat_decision` com membro legado de largura diferente | PASSA (teste novo; membro conforme vizinho sem alteração de decisão) |
| `enable_individual_learning` com membro legado de largura diferente | PASSA (teste novo) |
| Negativos preservados (cérebro maior → `ValueError`; sensores não-prefixo → `ValueError`; extras fora de subsequência → `ValueError`; expansão sem interfaces e sem `allow_legacy_interface` → `ValueError`) | PASSAM (testes existentes, sem alteração) |
| `python -O` (manual) | `ValueError` com valores sobrevive; único `assert` restante em `brain_upgrade.py` (linha 144) é estreitamento de tipo após o `ValueError` explícito — não guarda pré-condição de dimensões |
| `tests/test_example_run_a_to_b_make_life.py` + `tests/test_musa_interface_contracts.py` + `tests/test_chat_decision_compat.py` | **60 passed** (base da auditoria: 53 passed / 1 failed; +6 testes novos, 0 falhas) |
| `tests/test_fase_c_aprendizagem_individual.py` | **27 passed** |

Nenhum teste enfraquecido, nenhum skip/mock/tolerância/compatibilidade silenciosa. `route_planning` intocado (sempre ligado, REGRAS §8.4); nenhuma dimensão reduzida, nenhuma entrada removida.

## 5. Commits desta etapa

1. `docs(regras): registar decisões Grupo C (A1+B) e D3 (marco DOOR por contato próprio)` — só REGRAS_DO_PROJETO.md §10.
2. `fix(brain-upgrade): legacy expansion with stamped destination interface` — correção funcional + testes (ver `git show`).

## 6. O que ficou por tratar

- **Nada do âmbito desta etapa ficou por tratar.** `enable_*` incluídos (ver §2.3).
- **Fora do âmbito (não executado):** decisões 1, 2, 3, 5, 6, 7, 8; pendências seguradas (G2/G3, H-G3/D8, C-B1/C-B2, H-G5/H-G6/H-G7/D4/D9, C-B11); B1 (depende de D3 — agora registada, mas a finalização de B1 é outra etapa); suíte completa (os grupos A e B continuam abertos e partilham a mesma família de causas — a suíte completa só deve ser declarada verde depois das correções deles).
- **Risco estrutural conhecido, fora desta etapa:** sem rede de segurança no nascimento — qualquer exceção em `_make_life` mata o processo (investigação §2.4). A Opção C foi rejeitada também por isto; um fallback no nascimento continua a ser uma decisão futura própria.
