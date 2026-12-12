# VERIFICAÇÃO C + REVALIDAÇÃO B1 — estado em 2026-12-11 (HEAD bb1bf9f6)

**Repositório:** Kyra2214/NeuralLinkGame — branch `fix/chat-vivos-2026-12-10`
**HEAD verificado:** `bb1bf9f6` (`fix(episode): decide() lê extras depois do payload cooperativo`)
**Âmbito:** Etapa 2 (C — verificar a investigação, NÃO escolher) e Etapa 3
(B1 — NÃO finalizar antes de D3; só revalidar o desenho) do PROTOCOLO DE
EXECUÇÃO CONTÍNUA POR ETAPAS. Nenhuma correção aplicada aqui; nenhuma
decisão tomada; `REGRAS_DO_PROJETO.md` intocado.

## 1. Etapa 2 — Grupo C: investigação verificada, completa

Documento verificado:
`docs/experiments/chat-vivos-fase1/INVESTIGACAO-GRUPO-C-2026-12-11.md`
(commit `1a0fb42f`).

### 1.1 Afirmações rechecadas contra o código no HEAD `bb1bf9f6`

| Afirmação da investigação | Verificação |
|---|---|
| `expand_brain` exige por `assert` nu `sensor_width + len(extra_mapping) == brain.input_size` | Confirmado — `evolution/brain_upgrade.py:181` (linha exata, inalterada) |
| `_make_life` fabrica `source_interface` quando o cérebro não tem interface | Confirmado — `examples/run_a_to_b_population.py:349` (`getattr(inherited_brain, "interface", None) or episode.observation_interface()`) |
| `enable_spatial_chat_decision` / `enable_individual_learning` usam a interface do episódio como origem | Confirmado — `evolution/population.py:246` ("A origem é identificada pelo episódio"); mesmo padrão nos dois chamadores |
| `expand_brain` legado devolve cérebro com `interface=None` (codificado em teste) | Confirmado — `tests/test_musa_interface_contracts.py:210` |
| `attach_brain` recusa cérebro sem interface sem `allow_legacy_interface` | Confirmado — `domain/individual.py:176` (mensagem "Cérebro sem interface identificada não pode ser conectado…") |
| Sem rede de segurança no nascimento: `AssertionError`/`ValueError` em `_make_life` mata o processo | Confirmado por leitura anterior (laço principal só trata `KeyboardInterrupt`); não rechecado linha a linha nesta etapa, sem motivo para duvidar |

### 1.2 Impacto da correção `bb1bf9f6` (decide) sobre C

**Nenhum.** A correção toca apenas o ramo de saídas extras de
`EpisodeRunner.decide()`; não toca `expand_brain`, `_make_life`,
`enable_*`, `BehaviorArchive`, nem nenhum teste do grupo C. A investigação
continua válida tal como escrita.

### 1.3 Conclusão da Etapa 2

A investigação está **completa e correta**; nada a acrescentar. A decisão
continua pendente e é exclusiva de Alexandre (ver §3). Não foi escolhida
nenhuma alternativa.

## 2. Etapa 3 — Grupo B1: desenho revalidado, NÃO aplicado

Documento de desenho:
`docs/experiments/chat-vivos-fase1/PREPARACAO-B1-2026-12-11.md`
(commit `4a3f864f`).

### 2.1 Revalidação executada no HEAD `bb1bf9f6` (sonda em `/tmp`, sem modificar ficheiros)

Sonda `/tmp/probe_b1_reval.py` — runner fresco por posição de B, mesmas
flags do teste (`collective_publish_enabled=False`,
`collective_publish_decision_enabled=True`):

| Medida | Valor | Igual ao desenho? |
|---|---|---|
| Sensores | 32 | Sim |
| `ROUTE_FEATURE_COUNT` | 12 | Sim |
| `extra_input_size` | 13 (1 publicação + 12 rota) | Sim |
| `extra_output_size` | 1 | Sim |
| `len(observe())` | 45 | Sim |
| Layout de extras | `collective_publish: 1, route_planning: 12` | Sim |
| `_route_features()` tick 0, 4 posições de B | `(0.0,) × 12` em todas | Sim |
| `_route_features()` tick 30 (após janela de recheck de 25 ticks), 4 posições | `(0.0,) × 12` em todas | Sim |
| Features idênticas entre posições de B (t0 + t30) | Sim (`len(set) == 1`) | Sim |
| Features todas zero | Sim | Sim |

**Conclusão:** o contrato vigente continua a ser **45 = 32 + 1 + 12**; o
desenho da fixture (§2 de PREPARACAO-B1 — derivar `input_size` do runner,
nunca fixar 45 como literal) continua válido; a evidência preliminar de
que a rota não vaza B no cenário do teste mediado (agente fresco,
coletivo vazio) reproduz-se no HEAD final. A correção `bb1bf9f6` não toca
observação, extras ou rota — nada no desenho depende dela.

### 2.2 O que NÃO foi feito (por ordem do protocolo)

- A fixture `_brain()` em `tests/test_musa_mediated_temporal_channel.py`
  **não** foi atualizada (continua `input_size=25`); os testes B1-1 e
  B1-2 continuam a falhar em `domain/individual.py:151`, como antes.
- O teste negativo de vazamento via rota **não** foi implementado
  (desenho pronto em PREPARACAO-B1 §3, incluindo o controlo positivo).
- A variante com ingestão contínua ligada **não** foi executada — o seu
  veredicto depende de D3.
- Nenhum vazamento novo foi encontrado nesta revalidação; se D3 escolher
  a partilha validada de marcos DOOR, a guarda de adjacência a B é o
  ponto a confrontar com o teste 1 (PREPARACAO-B1 §4.3).

### 2.3 Checklist pós-D3 (inalterado, pronto a executar)

O da PREPARACAO-B1 §5, na ordem: ler D3 → aplicar a fixture derivada →
guarda de contrato dimensional → teste negativo com controlo positivo →
rodar os 2 testes B1 e registar as asserções sem presumir → se o teste 1
falhar, investigar antes de tocar na asserção → variante com ingestão →
re-rodar A+B+C → suíte completa → atualizar REGRAS com D3 → corrigir o
relatório da Onda 2 (dividir o grupo B; "byte-idêntica" → "mesma lista,
valores 37→45").

## 3. Decisões pendentes (para Alexandre — nada disto foi decidido aqui)

### Decisão C — cérebro herdado sem interface (Opção A vs Opção C)

- **Opção A (recomendação técnica da investigação): expansão legada**,
  variante **A1** (carimbar a interface de destino no cérebro expandido,
  com marcador de proveniência `legacy_expansion` nos metadados) ou
  **A2** (anexo com `allow_legacy_interface=True`, sem carimbo).
  Acompanhada da **Opção B** (substituir o `assert` nu de
  `brain_upgrade.py:181` por `ValueError` explícito com os valores).
  Efeito: o teste atual passa como está; o ciclo continua com um filho
  fraco por nascimento sorteado de pai legado; degradação transitória e
  autolimitada.
- **Opção C: recusa explícita** (`ValueError("cérebro herdado sem
  interface identificada")` em `_make_life`). Efeito: o teste atual
  precisa de reescrita; com ficheiro `behavior-archive.json` legado o
  ciclo **morre** no primeiro nascimento que sortear um pai legado e
  reiniciar não resolve — exige migração do arquivo e/ou fallback no
  chamador (terceira decisão, C+fallback).
- **Âmbito a confirmar junto:** aplicar o mesmo ramo a
  `enable_spatial_chat_decision` / `enable_individual_learning` ou
  deixá-los latentes (mesmo crash, na retoma de checkpoints antigos).
- **Marcador de proveniência** (só para A1): registar `legacy_expansion`
  nos metadados do nascimento, para um cérebro carimbado-legado não ser
  indistinguível de um conforme.

### Decisão 4 / D3 — rota da chave até à porta (bloqueia B1)

- **Variante 1 (código atual):** marco DOOR só por contacto sensorial
  próprio.
- **Variante 2:** partilha validada de marcos DOOR com guarda de
  adjacência a B (a guarda impede que a direção da porta denuncie B
  antes da descoberta legítima).
- Sem D3, B1 não se finaliza: a interpretação do teste 1 em cenários com
  conhecimento partilhado depende dela. O cenário do teste mediado
  (agente fresco, coletivo vazio) não muda em nenhuma das variantes
  (sonda §2.1: zeros em todas as posições de B).

## 4. Estado do repositório após estas verificações

- Nenhum ficheiro de código ou teste alterado por esta etapa de
  verificação; só os dois documentos desta onda (este ficheiro e
  `VALIDACAO-B2-2026-12-11.md`) são novos.
- Ficheiros de auditoria não commitados
  (`AUDITORIA-COMPLETA-2026-12-11.md`,
  `AUDITORIA-GRUPOS-B-C-2026-12-11.md`) mantidos como estavam, por ordem
  anterior — não incluídos nos commits desta onda.
