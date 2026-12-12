# AUDITORIA FINAL — Sequência C (A1+B) + B1 (D3)

**Data:** 2026-12-11
**Branch:** `fix/chat-vivos-2026-12-10`
**HEAD inicial:** `85dfbcfd` (antes desta auditoria)
**HEAD final:** ver fecho (commit exclusivo desta auditoria, abaixo)
**Repositório:** Kyra2214/NeuralLinkGame, worktree `~/workspace/nlg-chat-vivos-worktree`
**Decisões auditadas:** Grupo C (A1+B) e D3 (marco DOOR por contato sensorial próprio),
aprovadas por Alexandre em 2026-12-11 19:27. Opção C REJEITADA.
**Âmbito:** somente leitura e verificação. Nenhum código foi corrigido nesta etapa.
Nada de push, merge, PR ou CI. Commits locais apenas.

## 0. Verificação inicial — CONFORME

- Branch `fix/chat-vivos-2026-12-10`, HEAD `85dfbcfd66be629ac63f68c3e4561d19f920e225`.
- `git status` limpo exceto os dois docs de auditoria não commitados
  (`AUDITORIA-COMPLETA-2026-12-11.md`, `AUDITORIA-GRUPOS-B-C-2026-12-11.md`),
  intocados por esta auditoria — não foram descartados nem sobrescritos.
- Sequência auditada (4 commits, exatamente os previstos, sem nenhum outro
  entre `cdd012d5` e `85dfbcfd`):
  - `2df3c24e` docs(regras): registar decisões Grupo C (A1+B) e D3
  - `22fc510e` fix(brain-upgrade): legacy expansion with stamped destination interface
  - `6926b469` test(mediated): derive brain input size from live contract, add route-leak tests
  - `85dfbcfd` docs(regressao): suíte completa após C (A1+B) e B1 (D3)

## 1. Revisão dos commits — CONFORME

Diff acumulado `cdd012d5..85dfbcfd`: 13 ficheiros, +817/−37. Cada commit contém
apenas o que a sua mensagem diz conter:

| Commit | Ficheiros | Veredicto |
|---|---|---|
| `2df3c24e` | Só `REGRAS_DO_PROJETO.md` (+17, §10 nova) | CONFORME — só regras, sem código |
| `22fc510e` | `brain_upgrade.py`, `population.py`, `run_a_to_b_population.py` + 5 ficheiros de teste + `RELATORIO-GRUPO-C-2026-12-11.md` | CONFORME — correção C + 7 testes novos + relatório |
| `6926b469` | `test_musa_mediated_temporal_channel.py` + §10.2 (2 linhas) + emenda ao `RELATORIO-ONDA2-FINAL` + `RELATORIO-B1-2026-12-11.md` | CONFORME — só teste + registo da revalidação D3; nenhuma alteração funcional de produção |
| `85dfbcfd` | Só `RELATORIO-REGRESSAO-C-B1-2026-12-11.md` (+138) | CONFORME — só relatório, sem alteração funcional |

Mensagens coerentes com o conteúdo; a mensagem longa de `6926b469` descreve
fielmente os 3 testes novos, a guarda de contrato, a revalidação do Teste 1 e
a emenda "byte-idêntica" — tudo confirmado no diff.

Verificação ponto a ponto de `22fc510e` (único commit funcional):

- `expand_brain`: novo parâmetro `stamp_interface`, recusado com `ValueError`
  fora do caminho legado e sem `allow_legacy_interface=True`; `assert` nu da
  pré-condição dimensional substituído por `ValueError` explícito com os
  valores, validado antes de qualquer cópia/mutação de pesos; caminho legado
  sem carimbo continua a devolver `interface=None`. Único `assert` restante
  em `brain_upgrade.py` é o estreitamento de tipo (linha 144), não guarda de
  pré-condição — conforme o relatório.
- `_make_life`: ramo legado quando `inherited_brain.interface is None`
  (expansão com carimbo do destino, sem fabricar `source_interface`);
  proveniência `legacy_expansion` registada nos metadados do nascimento
  (`True` legado, `False` restantes), ao lado de `lineage_inheritance` sem
  alterar o seu valor.
- `enable_spatial_chat_decision` / `enable_individual_learning`: mesmo ramo
  legado, mas só quando o membro é legado **e** a largura difere da interface
  do episódio; com largura igual, o caminho conforme remapeia corretamente.
  O helper novo `_interface_width` soma sensores + extras da interface.
- O carimbo passa pelo construtor `NeuralNetwork` (que valida a forma da
  interface, `domain/brain.py:73-86`) — confirmado por leitura; nunca por
  atribuição direta.

## 2. Documentação — CONFORME, com 2 ressalvas menores

### 2.1 REGRAS_DO_PROJETO.md §10 — CONFORME

O diff de `REGRAS_DO_PROJETO.md` desde `cdd012d5` é **só** a §10
(+19 linhas: 17 em `2df3c24e` + 2 em `6926b469`) mais nada — nenhuma outra
regra alterada, nenhuma regra silenciosamente mudada.

- **§10.1** regista fielmente a decisão aprovada: expansão legada sem recusa,
  semântica declarada como arbitrária (forma, não significado), destino
  carimbado por parâmetro, proveniência `legacy_expansion`, `ValueError`
  explícito com os valores antes de qualquer mutação, cérebro declarado
  não-conforme continua recusado, Opção C REJEITADA com o motivo (mataria o
  ciclo no primeiro nascimento de pai legado), mesmo ramo em `enable_*`.
  Nada acrescentado nem omitido que mude o sentido.
- **§10.2** regista D3 fielmente (marco só por contato próprio; localização
  da porta nunca partilhada como conhecimento coletivo validado) mais o
  registo da revalidação da Etapa 2, com as evidências de código e os números
  de linha — todos confirmados nesta auditoria (ver §2.3 e §3).

### 2.2 Relatórios de etapa — CONFORME

- **RELATORIO-GRUPO-C-2026-12-11.md:** corresponde ao que `22fc510e` fez.
  Causa raiz, solução A1+B (§2.1–2.3), regras (§3), validação (§4) e âmbito
  (§6) conferem com o diff lido. Contagens: 60 passed nos 3 ficheiros
  (base 53 passed / 1 failed + 6 testes novos + o C-1 agora a passar = 60);
  27 passed em `test_fase_c_aprendizagem_individual.py`. **Ressalva 1
  (documentação, sem efeito funcional):** §2.1 cita
  "`test_musa_interface_contracts.py:209`" como o sítio que codifica o
  comportamento "caminho legado sem carimbo devolve `interface=None`" — a
  linha 209 está dentro do teste novo da Opção B; a asserção
  `assert expanded.interface is None` está na linha **259**. A afirmação de
  fundo é verdadeira; só a citação de linha está errada.
- **RELATORIO-B1-2026-12-11.md:** corresponde ao que `6926b469` fez.
  Fixture derivada do contrato vivo (32 + 13 = 45, sem literal fixado),
  guarda de contrato, teste negativo de vazamento via rota com controlo
  positivo, verificação D3 — tudo confirmado no diff e no código (§3).
  A afirmação "`_TemporalAdversary` herda a correção automaticamente"
  foi confirmada por leitura (`test_musa_mediated_temporal_channel.py:125-130`
  constrói-se de `original.config`/`interface`). Conjunto A+B+C: 76 passed —
  subsumido pela suíte completa verde (§4). **Ressalva 2 (documentação):**
  o relatório do Grupo C (§2.3) cita o restauro de checkpoint como
  "`generation_checkpoint_repository.py:300`" sem o diretório — o ficheiro é
  `src/neural_link_game/persistence/generation_checkpoint_repository.py`;
  a linha ~300 e o conteúdo estão certos (`attach_brain` sem
  `allow_legacy_interface`).
- **RELATORIO-REGRESSAO-C-B1-2026-12-11.md:** corresponde à corrida registada
  no log (ver §4). A reconciliação do Δ (+13 passed = 3 falhas corrigidas
  + 10 testes novos: 7 da Etapa 1 + 3 da Etapa 2) é exata e foi recontada
  nesta auditoria a partir dos diffs.

### 2.3 Emenda ao RELATORIO-ONDA2-FINAL — CONFORME

Grupo B dividido em B1 (dimensão, `individual.py:151`) e B2 (codec
cooperativo, `population_runner.py:44`); "byte-idêntica" emendada para
"mesma lista de testes; valores do erro diferem (37→45)". A emenda é
coerente: 37 = 24+1+12 e 45 = 32+1+12 (D5.4, sensores 24→32). Nenhum outro
conteúdo do relatório da Onda 2 foi alterado.

## 3. Contratos — CONFORME

- **route_planning sempre ligado, sem opção:** confirmado. Não existe
  `route_planning_enabled` em `engine/episode.py`; as features de rota são
  sempre anexadas à observação (`episode.py:999`) e o bloco
  `route_planning` (12) faz sempre parte do layout (`:1058`); REGRAS §8.4
  intocada. Nenhuma dimensão reduzida, nenhuma entrada removida.
- **Seed 7 fixa:** confirmado. `run_a_to_b_population.py:497,534` — default 7,
  sem opção que o altere na sequência; o diff não toca em lógica de seed.
- **Arquitetura 2db+x respeitada:** confirmado por não-interferência — nenhum
  ficheiro de memória/DB foi tocado na sequência (a lista de ficheiros do
  diff não inclui `memory/`, `persistence/` nem `engine/episode.py`); não foi
  introduzida nenhuma consulta por tick ao banco geral nem nenhuma fila.
  Herança 1× no nascimento, chat para os vivos e DB individual mantêm-se
  como estavam.
- **Contrato 44/45 entradas (sensores 32 + extras):** confirmado. O contrato
  mediado é 45 (32 sensores + 1 collective_publish + 12 rota), derivado do
  runner vivo no teste com guarda dimensional; o contrato individual com rota
  é 44 (32 + 12). A fixture desatualizada (25) foi corrigida para a derivação
  viva — correção, não enfraquecimento (ver §4).
- **Nenhuma guarda enfraquecida:** confirmado. O único `assert` removido foi
  substituído por `ValueError` mais estrito (com valores, antes da mutação);
  os negativos existentes (cérebro maior, sensores não-prefixo, extras fora
  de subsequência, expansão sem interfaces e sem permissão) continuam a ser
  recusados — testes existentes sem alteração. `attach_brain`
  (`domain/individual.py:150-153`) continua a impor igualdade dimensional.

## 4. Regressões — CONFORME

- **Suíte verde, HEAD correto:** o log
  `~/workspace/suite-c-b1-decisao-2026-12-11.log` regista
  `3172 passed, 1 skipped in 3442.99s (0:57:22)`, exit 0, sem falhas nem
  erros. O log foi escrito 2026-12-11 23:47:01 (mtime) — depois de
  `6926b469` (22:44:15Z) e antes de `85dfbcfd` (23:48:18Z), que é só o
  relatório, sem alteração funcional: a suíte valida portanto o HEAD atual.
  `git log` confirma que `85dfbcfd` só adiciona o relatório.
- **Referência B2 confirmada:** o log `~/workspace/suite-etapa-b2-2026-12-11.log`
  termina com `3 failed, 3159 passed, 1 skipped` — as 3 falhas são
  exatamente B1-1, B1-2 e C-1, agora a passar. Δ reconciliado: +13 passed,
  −3 failed, 0 errors, 1 skipped em ambas.
- **Nenhum teste enfraquecido:** a única asserção alterada na sequência foi
  a fixture `_brain()` em `test_musa_mediated_temporal_channel.py` (25 →
  derivado do contrato vivo, 45) — correção do teste desatualizado, com
  guarda dimensional nova que falha alto na próxima deriva; as asserções do
  Teste 1 (padrão idêntico entre as 4 posições de B) mantêm-se. Todas as
  outras mudanças em testes são adições (10 testes novos no total: 7 + 3).
- **Nenhum skip/mock/tolerância/compatibilidade silenciosa:** grep ao diff
  de `src/` + `tests/` por `skip|mock|xfail|pytest.mark|toleran|approx`
  devolve zero ocorrências. O único `skipped` (1) é o mesmo da onda B2.
- **Subtests:** a linha-resumo não traz o segmento `subtests passed`, como
  o próprio relatório explica; os 6 ficheiros com `subTest` constam do log
  com os seus pontos — confirmado por grep ao log.

### 4.1 Verificação D3 (código) — CONFORME

Re-verificado diretamente no código, com os números de linha de §10.2:

- `add_landmark(..., LANDMARK_DOOR)` só em `engine/episode.py:1978`
  (agente adjacente à porta) e `:2100` (porta aberta pelo próprio agente,
  evento `door.opened` com `actor_entity_id == agent_id`).
- `register_validated_landmark` nunca com DOOR: `:1293` GOAL, `:1428` só
  KEY/ENEMY/TRAP via `_landmark_kind_for_discovery_id`, `:1444/:1447`
  TELEPORT.
- `_landmark_kind_for_discovery_id` (`:1359-1374`) sem tipo DOOR;
  `_shared_location_discovery_ids` (`:1323`) sem nenhuma descoberta de
  porta, com a docstring a explicar que semear a porta revelaria B por
  adjacência.
- Relato `door-opened` sem `spatial_cell`; `_cell_from_discovery_id`
  devolve `None` para `door-opened:...` (guardado por
  `tests/test_musa_access_class.py:137` — confirmado).
- Nenhuma alteração funcional de DOOR na sequência — correto, porque o
  código já estava conforme.

## 5. Decisões pendentes e pendências seguradas — CONFORME (nada executado)

A lista de ficheiros do diff (`cdd012d5..85dfbcfd`) limita o âmbito a
`brain_upgrade.py`, `population.py`, `run_a_to_b_population.py`, 5 ficheiros
de teste, REGRAS §10 e relatórios. Nenhuma das demais decisões pendentes foi
executada — 1 (sucesso no temporal/vencedor pai), 2 (teto do dreno),
3 (herança de linhagem), 5 (projetor genérico de desfechos), 6 (validação de
habilidades), 7 (valores de pontos/pressão), 8 (cursor do recém-nascido) —
e nenhuma pendência segurada foi tocada (G2/G3, H-G3/D8, C-B1/C-B2,
H-G5/H-G6/H-G7/D4/D9, C-B11). Nenhuma regra oficial foi alterada
silenciosamente: o diff de REGRAS_DO_PROJETO.md é só a §10 com as duas
decisões + o registo da revalidação do Teste 1 (ver §2.1).

## 6. Estado final do repositório — CONFORME

Após esta auditoria, os únicos ficheiros não commitados continuam a ser os
dois docs de auditoria intencionais
(`AUDITORIA-COMPLETA-2026-12-11.md`, `AUDITORIA-GRUPOS-B-C-2026-12-11.md`).
Só o relatório desta auditoria foi commitado (ver fecho).

## 7. Veredicto global

**CONFORME.** A sequência executou exatamente as duas decisões aprovadas
(Grupo C A1+B e D3), nada mais. A suíte completa está verde no HEAD atual
(3.172 passed, 1 skipped, 0 failed, 0 errors, exit 0). As duas únicas
não-conformidades encontradas são erros de citação de linha em relatórios
(§2.2, ressalvas 1 e 2) — documentação apenas, sem efeito funcional — e
foram documentadas, não corrigidas, como ordenado.

## 8. Pendências e limitações honestas

1. **Risco estrutural conhecido (fora desta etapa): sem rede de segurança no
   nascimento.** Confirmado por leitura: nenhum `try/except` envolve os
   sítios de chamada de `_make_life` (`run_a_to_b_population.py` ~640 e
   ~895) nem o ciclo principal — os `try/except` do ficheiro são todos de
   validação de argumentos/setup. Qualquer exceção em `_make_life` mata o
   processo. Um fallback no nascimento continua a ser uma decisão futura
   própria (a Opção C foi rejeitada também por isto).
2. **O defeito em `enable_*` não é alcançável hoje pelos caminhos normais de
   produção** (nota da Etapa 1, confirmada nesta auditoria): `attach_brain`
   impõe igualdade de dimensões no anexo (`individual.py:150-153`), por
   isso um membro anexado tem sempre `brain.input_size == largura da
   interface do episódio`; e o restauro de checkpoint
   (`persistence/generation_checkpoint_repository.py` ~300) anexa sem
   `allow_legacy_interface`, pelo que um cérebro legado nem chega a
   `enable_*` por essa via. O ramo legado é uma guarda de robustez para
   membros construídos por atribuição direta (o caso dos testes) ou futuros
   caminhos de restauro — não a correção de um crash de produção observado.
3. **O único teste `skipped` (1) não foi identificado** — o log correu em
   modo silencioso e não regista qual é; é o mesmo da onda B2, e não é
   falha. Não se investigou além disso.
4. **As corridas intermédias da Etapa 3 não têm logs guardados** (5 testes
   B/C "5 passed in 9.43s" e 8 ficheiros "120 passed in 239.74s" constam só
   do relatório). A suíte completa verde subsume-as, mas não são
   re-verificáveis a partir de artefactos.
5. **Os resultados da sonda B1 (§5 do RELATORIO-B1: 32/32 bits decodificados,
   variante de ingestão contínua) não têm log de saída guardado** — os
   scripts existem (`/tmp/sonda-b1.py`, `/tmp/sonda-b1-passo7.py`), mas o
   resultado consta só do relatório. É material de apoio; o essencial está
   coberto pelos testes commitados.
6. **A coorte nunca avança com população ≥ 2** (achado novo da Onda 2: o
   modo GENERATIONS não completa por mortes) continua por resolver e precisa
   de uma decisão de desenho — fora do âmbito desta sequência.
7. **Decisões 1–8 (exceto C e D3) e pendências seguradas continuam pendentes**
   (ver §5). Nenhum re-run de experimento foi feito nesta sequência; nenhum
   push, merge, PR ou CI.
