# Reconciliação dos dossiês + decisão da coorte — relatório consolidado

**Data:** 2026-12-12 · **Branch:** `fix/chat-vivos-2026-12-10` · **Operação:** reconciliar os seis dossiês do commit `38c8b438` (conversa independente) com os relatórios dos oito investigadores da onda anterior e preparar a decisão da coorte completa. Nenhuma alteração funcional, nenhuma alternativa escolhida, `REGRAS_DO_PROJETO.md` intocado, sem push/merge/PR/CI.

## 1. HEAD inicial e final

- **Inicial:** `b1639a0e` (confirmado antes de qualquer atividade).
- **Final:** o commit deste relatório, sobre `ce39b2fd`. Commits da operação (só documentos + sondas de caracterização):
  - `ca5471b1` coorte fase 2 + 15 sondas
  - `df7b9119` decisão 5 + 5 sondas
  - `084356a7` decisão 8 + 4 sondas
  - `d335d50c` decisão 3 + 5 sondas
  - `5afd275b` rede de segurança + 3 sondas
  - `ce39b2fd` decisões 1/2/6/7 + 9 sondas
- Árvore limpa ao fim, exceto os dois relatórios intencionalmente não commitados (`AUDITORIA-COMPLETA-2026-12-11.md`, `AUDITORIA-GRUPOS-B-C-2026-12-11.md`), que não foram tocados.
- **Suíte completa** (sobre `ce39b2fd`, `TMPDIR=~/tmp-nlg`, log `~/workspace/suite-reconciliacao-2026-12-12.log`): ver §5.14. As 41 sondas novas passaram juntas antes dos commits (41 passed em 9,14 s).

## 2. Commits examinados

Onda anterior: `e4d05d31` (decisões 1+2), `d7c8ab93` (decisão 3), `5327c357` (decisão 5), `a187adc5` (decisão 6), `c0ce95a5` (decisão 7), `00b773d5` (decisão 8), `bec2612b` (coorte aprofundada), `aff47511` (rede de segurança), `8f5874b2` (33 sondas), `b88593eb` (auditoria final), `b1639a0e` (relatório final). Dossiês da conversa independente: `38c8b438` (seis dossiês). Base da coorte: `ec1cc416` (investigação do travamento). Referência de paredes herdadas: `e5935107`. Remoto continua `b9498b81`; nada foi enviado.

## 3. Dossiês reconciliados

| Assunto | Dossiê A (38c8b438) | Dossiê B (onda anterior) | Reconciliação (esta operação) |
|---|---|---|---|
| Decisões 1+2 | `DECISOES-1-2-G3-G2-2026-12-12.md` | `PROPOSTA-DECISOES-1-2-G2-G3-2026-12-11.md` | `RECONCILIACAO-DECISOES-1-2-6-7-2026-12-12.md` |
| Decisão 3 | `DECISAO-3-H-G3-D8-2026-12-12.md` | `PROPOSTA-DECISAO-3-HG3-D8-2026-12-11.md` | `RECONCILIACAO-DECISAO-3-2026-12-12.md` |
| Decisão 5 | `DECISAO-5-C-B1-B4-2026-12-12.md` | `PROPOSTA-DECISAO-5-CB1-CB2-2026-12-11.md` | `RECONCILIACAO-DECISAO-5-2026-12-12.md` |
| Decisão 6 | `DECISAO-6-H-G5-G6-G7-2026-12-12.md` | `PROPOSTA-DECISAO-6-HG5-HG6-HG7-2026-12-11.md` | `RECONCILIACAO-DECISOES-1-2-6-7-2026-12-12.md` |
| Decisão 7 | `DECISAO-7-D4-D9-D10-2026-12-12.md` | `DIAGNOSTICO-DECISAO-7-D4-D9-2026-12-11.md` | `RECONCILIACAO-DECISOES-1-2-6-7-2026-12-12.md` |
| Decisão 8 | `DECISAO-8-C-B11-D5-2026-12-12.md` | `PROPOSTA-DECISAO-8-CB11-2026-12-11.md` | `RECONCILIACAO-DECISAO-8-2026-12-12.md` |
| Coorte | — (sem dossiê A) | `INVESTIGACAO-COORTE-TRAVADA` + `DECISAO-COORTE-OPCOES-APROFUNDADAS` | `INVESTIGACAO-COORTE-FASE2-2026-12-12.md` |
| Rede de segurança | — (sem dossiê A) | `PROPOSTA-REDE-SEGURANCA-NASCIMENTO-2026-12-11.md` | `RECONCILIACAO-REDE-SEGURANCA-2026-12-12.md` |

Cada reconciliação verificou as afirmações no código real e traz a tabela por assunto (conclusão anterior | conclusão atual | divergência | evidência | situação | impacto). Veredito geral: **os dois conjuntos convergem no diagnóstico de todos os assuntos; nenhum fato central é contradito.** As divergências reais são de três tipos: (i) letras incompatíveis — a mesma letra significa coisas diferentes nos dois dossiês (decisões 1, 2, 7 e 8; risco concreto de aprovar a letra errada — aprovar sempre pela semântica descrita, nunca pela letra); (ii) afirmações pontuais refutadas pelo código (§4); (iii) âmbito/recomendação diferentes onde a evidência não decide sozinha (ex.: âmbito dos marcos não-DOOR na decisão 3).

## 4. Divergências encontradas (o que o código refutou ou corrigiu)

**Coorte.** (1) "29/30 sobreviventes (97%)" na alternativa 1 é leitura errada: a geração 0 fecha no tick 298 com 29 vivos etiquetados gen 0, mas nasceram 59 na janela e só 3/30 originais estão vivos. (2) "Predicado antigo fecha a geração 1 no tick 410 e congela o contador em 22/30" não se reproduz numa só autoridade — era artefacto de duas autoridades de etiqueta; o perigo real, demonstrado roteirizado, é fecho prematuro quando a coorte seguinte ainda tem 1 nascido (fecha com contador 1/3, reposição salta para g+2). A remoção do predicado continua obrigatória, por razões mais precisas. (3) "≈1.050 mortes = 35 gerações" na alternativa 1 está errado: a alternativa 1 fecha a 35.ª com 2.036 mortes; 1.050 é o número exato da alternativa 2.

**Decisão 5.** Quatro listas fixas confirmadas (L1 `interaction-result`, L2 `transition-evidence`, L3 `produced_information`, L4 `learning_effects`) + um quinto conjunto vizinho (`relevant_interaction`). Os 6 eventos que C-B2 quer publicar são 6/6 `MISSION_SECRET` — exclusão por classe elimina 100% do alvo (tensão R3 quantificada). Refutado: "L1 ⊂ L2 ⊂ L4" é falso (`door.unlocked` ∈ L2, ∉ L4); `finalize_pending_death` corre dentro de `step()`, antes do publicador — segundo ponto de projeção é desnecessário para esse caso; 508/510 → **505/510**; vitória projetada vaza facto+sender+tick antes da segunda fonte validadora. Precedente que nenhum dossiê registava: `item.collected` já é emitido `MISSION_SECRET` e já é projetado hoje com payload integral sem allowlist — R3 é regularizar uma derivação existente, não abrir exceção nova. `spatial_map_id` diverge entre episódio cru (`...:grid:10`) e `wire_chat` — canais disjuntos no mesmo banco, confirmado por sonda.

**Decisão 8.** Mesmo núcleo de três mecanismos com completudes diferentes, mais três distintos — e as letras colidem (a letra D é replay limitado em A e baseline em B; apresentar propostas P1–P6, nunca letras). Refutado: o histórico re-ingerido com cursor 0 é vazio de efeito neste banco (68.682 mensagens, 99,2% transition-evidence, 100% com `context_signature=None`, descartadas pelo receptor — cursor 0 lê ≈62 mil e absorve ~nada; baseline carrega 0). O número 62.193 está certo, mas a tabela de B rotula mal. P3 (cursor do pai) não continua o conteúdo: o substituto herda posição+dedup por referência, mas não o conhecimento coletivo do pai — tudo ≤cursor do pai fica permanentemente fora do filho; ambos os dossiês diziam "sem perder". A erra o dreno (≥7 ticks, não 1); B subestima o 0 (sem `wire_chat` depois, o 0 é ativo, não latente). São três valores de cursor em quatro sítios de escrita; o cursor não é persistido em banco nenhum.

**Decisão 3.** Paredes inferidas já viajam desde `e5935107` (confirmado; auditoria H-G3 superada neste ponto); aceites de chat e todos os marcos morrem na linhagem; a herança do exemplo (`load_inheritance`) está morta em produção e não tem filtro de segredo próprio; sem fusão morte→herança (§8.1 por cumprir). Portão atual é de célula, não serve para marcos. Conflito maior: âmbito de "marcos não-DOOR" — A só ENEMY/TRAP/TELEPORT; B inclui KEY (+GOAL variante). Refutado: ofertas de 1 fonte com célula da porta (único produtor é `_pull_validated_map_offers`, só validadas); filho re-adquirir aceites pela semeadura (semeadura só entrega validadas; células genéricas são re-ofertadas em vida); marco DOOR por simples adjacência (exige porta destrancada ou abertura própria); cursor governar re-aceite de ofertas (não governa).

**Decisões 1/2/6/7.** Refutado: nascidos do dreno viverem "vidas completas" em 2A/2C (o run termina e abandona os vivos); mortos do dreno "já arquivados" (sem sucessor ficam retidos fora de `archived_members`); dreno "nunca termina por construção" (sem garantia, mas término probabilístico); teleporte "0 pontos" (sem valor oficial nem claim, mas **+2 no score via fallback** `new_discovery=2` — `spatial-cell` +1 oficial/efetivo, `teleporter-link` e tipo inventado pagam +2, divergindo da REGRAS §3.1/regra 10, impacto ≤ +2 neste experimento); 99,94% é parcela de eventos, no fitness deduplicado é 99,4%; máx. de pressão com verde em 100 é −90, não −80; piso −100 salva a gen 16 só de sobreviver ao tick, não de chegar a B; melhor score "nunca acima de −20" é falso (−1/−12 existem, mas são falhas).

**Rede de segurança.** Refutado: "V0 é o estado atual do app" (o `try` de recuperação cobre só `advance`, não a construção do `TemporalLiveRun`; o temporal não regista falha nenhuma); "nascimento falhado não contamina herança/chat" vale no temporal, mas é falso no exemplo com pai (`load_inheritance` grava refs na herança e nos DBs individuais antes de falha tardia; `_archive_collective_chat` escreve no depósito do chat — contaminação de referências/genealogia, não de payloads); "DB individual órfão" no exemplo é slot ativo-abandonado que bloqueia retry/`close()`, invisível a `orphaned_slots`. `FIXED_STEPS` não existe; é `DurationMode.GLOBAL_STEPS`.

## 5. Evidências por decisão

### 5.1 Coorte completa (prioridade — destrava o re-run 12×12)
Simulação com a receita da Onda 2 identificada exatamente (`randint(100,200)`, seed 7 — reproduz 552 nascidos/527 mortes/0 gerações, pop 30, 3.000 ticks) + sondas roteirizadas + runner real. **Alt 1 (mortes acumuladas):** fechos 298/614/938, ~320 ticks/geração, 35 gerações em ~11.252 ticks com 2.036 mortes; população viva ~pop, cadência de 5 ticks e herança/chat sem atraso preservados; menor diff (um bloco em `record_death` + campos serializados, testes pop 1 intactos). **Alt 2 (coorte congelada):** fechos 315/641/959, 35 gerações em 11.335 ticks, mas metade do integral indivíduo-ticks (155k vs 303k), população desce a 0 em cada fecho, lote de 30 nascimentos em 150 ticks, herança/chat atrasados até ~300 ticks; única com coortes comparáveis — mas hoje não há avaliação por coorte no temporal que aproveite essa comparabilidade. **Alt 3 (janela W):** fecha em W por construção; W=200 fecha com 14 mortes, W=500 com 66, W=1000 com 158 — sem W neutro, exige segunda decisão. **Alt 4 (abandonar GENERATIONS):** maior âmbito; "35 gerações" traduz-se para ~11.252 ticks ou 2.036 mortes — a decisão muda de sítio, não desaparece. **Sucesso combinado é ortogonal** às quatro (muda o que conta como terminal, não a definição de coorte): sem contar sucesso, alt 1 e 2 completam 0 gerações com taxa de sucesso 0,5; contando e repondo, fecham. Cenários B (mortes simultâneas, toda a população, reposição atrasada/simultânea, fila, nascimento ok/falhado) testados por alternativa; contador de mortes ≠ nascidos sempre. População variável C: produção é fixa; semântica hipotética especificada por alternativa (alvo congelado recomendado). Modos D explicitados, incl. o predicado correr em todos os modos temporais e a alt 2 mudar comportamento fora de GENERATIONS. Decisões 1+2 sozinhas não resolvem (provado).

### 5.2 Sucesso temporal e vencedor pai (decisão 1/G3)
Sucesso nunca chama `record_death`; vencedor congelado em `live_by_generation`; DB individual do vencedor nunca viaja (nem a morte consolida em banco no temporal — herança é pai→filho em `transfer_inheritance`). `_parent_by_lineage` já aponta para o vencedor e `breed_replacement` não verifica status — falta só o `BirthRequest`; filho é mutado, nunca clone. "Vencedor pode ser pai" é separável como valor (consolida? pai? conta na coorte?), não como implementação.

### 5.3 Teto do dreno (decisão 2/G2)
Dreno sem teto/congelamento, reabastece por morte, fila congelada ≤ pop×5. Encerrar imediato (2D) contradiz `test_limite_de_geracoes_aguarda_nascimento_pendente_antes_de_encerrar`. Mortos sem sucessor ficam retidos e não arquivados em todas as variantes — destino a definir. A decisão 2 nem dispara em GENERATIONS enquanto a coorte não fechar.

### 5.4 Herança de linhagem (decisão 3/H-G3/D8)
Matriz das 5 categorias no documento: paredes inferidas viajam (cadeia + próprias, portão Chebyshev ≤1 a segredo, aplicadas direto no mapa do filho, não viram célula conhecida); chat aceite e marcos morrem; conhecimento validado vem do coletivo; DOOR herdado com célula vaza B por adjacência, sem variante segura — só com emenda declarada a §10.2+§4 aceitando o vazamento; alternativa sem vazamento é sensorial (marco por contato próprio sem exigir destrancar), decisão separada.

### 5.5 Rota da chave até a porta
Sem DOOR/GOAL, o portador fica com 0 candidatos de rota (KEY sai após coleta; só proximidade sem direção, sem sensor de inventário) — circularidade D3. Com DOOR próprio, rota para a porta só na mesma vida. Com GOAL validado (gens 13–16, 30/30), a rota é para B, DOOR sombreado, e o BFS otimista atravessa a parede do quartinho (11,1) em vez da porta. Quantificado: 9 chaves/510, 3 portas (70/90/83 ticks após a chave), 1 chave em 120 vidas nas gens 13–16 — o estrangulamento realizado é D4/D9; D8 é custo latente de 100% de redescoberta.

### 5.6 Projetor genérico de desfechos (decisão 5/C-B1/C-B2)
§4 acima. Solução genérica investigada (sem escolher): projetor por conteúdo — allowlist fail-closed + exclusão por conteúdo secreto + re-derivação explícita de artefato PUBLIC — separando classificação de acesso, autorização de publicação, conteúdo público derivado, conhecimento secreto, evento de origem e artefato projetado; o documento especifica o que pode/nunca pode ir no artefato e como provar por teste que B não vaza. F1: sonda mostra F1-a a rotular teleporte seguro como falha; ids reais do 12×12 revelam a cadeia chave→porta→B. Sem `semantic_memory` no emissor, transition-evidence nasce inválida e é descartada — no 12×12 o teleporte não chega ao chat nem como nome simples utilizável.

### 5.7 Validação de habilidades (decisão 6/H-G5/H-G6/H-G7)
Base de contexto 32 entradas (não 24); 0/300 validadas a σ=0,05/0,15; 15/15.339 (0,098%, recontado); `query()` usa a mesma identidade exata que `record_outcome()` — herdada só sugere no contexto byte-idêntico; `validated_skill_count` não conta herdadas; teleporte sem aresta/encadeamento (182 usos, 450/510 nascem sabendo o link; via pads 21 células, 22 só se o salto custar 1); fitness premia re-caminhar território herdado. Achado que B omite: **a ação é metade da identidade** — afrouxar só o contexto não destrava. C3 viola REGRAS §4 + regra 4 da tabela.

### 5.8 Pontos e pressão (decisão 7/D4/D9/D10.1)
≥80,4% das mortes por piso exigem a inatividade −50 (406/505 antes do tick 250; pressão sozinha não mata antes de 250); vida média 157,4 ticks vs cadeia realista 325–335; 75,1% morrem antes de 220; 505/510 por piso, 0 por `max_steps`; gens 13–16: 120/120 sabem chave e B, 1 chave em 120 vidas; `valid_exploration` False em conhecido com dívida adiada (válido até 200 → −20 de uma vez no 201). D10.1 confirmado no código (§4). Falta M1 (log de score por tick) + M3/M6 para o efeito em B ser mensurável. Nenhum valor foi mudado.

### 5.9 Cursor do recém-nascido (decisão 8/C-B11)
§4 acima. Matriz P1–P6 × perdidos/repetidos/anteriores ao nascimento/baseline/custo/2+X/vaza B/banco individual no documento. Nenhuma variante vaza localização — B só chega por semeadura validada (2 fontes), independente do cursor; resíduo máximo teórico é nome `door.opened`/reward sem coordenadas. Unificação possível sem violar 2+X para P1/P2/P3/P6 (uma função de cursor de nascimento nos 6 sítios, com guarda para vivos no `wire_chat`); P4/P5 têm estado próprio e não cabem num valor de cursor.

### 5.10 Rede de segurança (V0–V4)
Mapa de sítios T1–T9/E1–E5/clássico com o que cada exceção deixa para trás; matriz V0–V4 × 14 critérios; políticas separadas para as 6 classes (nascimento inicial, reposição, morte, inicialização, persistência, cancelamento). Fantasma demonstrado por sonda no runner real pop=1: exceção propaga por `step()`, fica `live_by_generation={0:0,1:1}` com membro inexistente; 50 steps de skip ingénuo depois, a coorte 1 nunca fecha — travamento silencioso criado pelo fallback sem reconciliação. Todas as variantes de continuação exigem reconciliação de contadores + disjuntor, senão falha sistemática esvazia a população em silêncio. Nenhuma resolve GENERATIONS pop≥2.

### 5.11 Sondas
33 sondas anteriores preservadas; 41 novas nesta operação (15 coorte + 5 decisão 5 + 4 decisão 8 + 5 decisão 3 + 3 rede de segurança + 9 decisões 1/2/6/7), todas de caracterização com propósito documentado, sem enfraquecer nada.

### 5.12 Suíte completa
Suíte completa da reconciliação **interrompida a 61% às 07:08 de 2026-12-12** (America/Sao_Paulo), sem linha `EXIT=` no log `~/workspace/suite-reconciliacao-2026-12-12.log`; a operação foi declarada interrompida por Alexandre às 09:59 do mesmo dia. **Não é uma suíte verde nem um resultado completo** — nenhum número final de passed/failed pode ser declarado a partir desta corrida. A suíte completa volta a correr no HEAD final da onda de implementação das nove decisões.

## 6. Causas confirmadas

1. Coorte nunca avança com pop ≥ 2 por construção (invariante live+pending=pop vs predicado que exige live=0 e pending=0 no instante da morte).
2. Sucesso nunca repõe nem completa coorte; vencedor ocupa `live_by_generation` para sempre.
3. Dreno de nascimentos sem teto nem congelamento.
4. Quatro listas fixas de eventos; vitória/falha emitidas `MISSION_SECRET`; exclusão por classe elimina 100% do alvo de C-B2; morte por piso sem `entity.died`.
5. Sem `semantic_memory` no emissor, transition-evidence nasce inválida e é descartada — canal do chat quase vazio no 12×12 (99,2% do banco é TE inútil).
6. Três valores de cursor em quatro sítios; cursor não persistido; P3 perde o conteúdo do pai.
7. Paredes inferidas viajam; chat aceite e marcos morrem na linhagem; DOOR com célula vaza B por adjacência.
8. Identidade exata de contexto (32 entradas) + ação como metade da identidade ⇒ habilidade validada quase nunca se forma (0,098%) e herdada não conta.
9. ≥80,4% das mortes por piso exigem a inatividade −50; vida média 157,4 vs cadeia 325–335.
10. Nenhum `try/except` no nascimento temporal; `release()` consome e incrementa antes de `breed_replacement` — fantasma trava até pop=1 se o fallback pular sem reconciliação.
11. Fallback `new_discovery=2` paga +2 a tipos sem valor oficial, divergindo da REGRAS §3.1/regra 10.

## 7. Hipóteses ainda não comprovadas

- Efeito em B de qualquer mudança de valores (decisão 7) — falta M1/M3/M6; o dataset atual não mede.
- Que afrouxar a identidade de contexto (decisão 6) forme habilidades úteis sem ruído — depende de medir o ruído real do contexto antes de escolher similaridade/bins/subconjunto.
- Que o projetor por conteúdo (decisão 5) não vaze por correlação (facto+sender+tick da vitória) — exige a confirmação consciente de R3 e testes de não-vazamento ainda não escritos.
- Comparabilidade de coortes da alternativa 2 ser aproveitável — hoje não há avaliação por coorte no temporal.
- Baseline de P4 (decisão 8) ter valor — com a assinatura da TE corrigida, o conteúdo histórico muda; hoje carrega 0.
- Valores do disjuntor (rede de segurança) — tetos relativos a pop propostos, sem calibração empírica.

## 8. Dependências entre decisões

- **Coorte** é a raiz: sem ela, GENERATIONS pop≥2 nunca termina, a decisão 2 nem dispara, e skip/quarentena da rede de segurança não devem precedê-la. Sucesso combinado (decisão 1) é ortogonal mas necessário para alt 1/2 fecharem com sucesso frequente e para o vencedor deixar descendência.
- **Rede de segurança** depende da coorte para skip/quarentena; retry é quase ortogonal; no dreno (decisão 2) retry é proibido; a decisão 1 pode vir depois se a rede declarar que não toca no sucesso.
- **Decisão 5** (conteúdo) e **decisão 8** (entrega/cursor) são separáveis, mas vitória/falha projetada só após decisão 8 + confirmação de R3; corrigir a assinatura da TE antes de decidir o cursor, porque hoje a decisão é sobre um canal quase vazio.
- **Decisão 3** Q1 (chat na linhagem) não deve ser implementada isolada — junto com fiação do banco individual e pós-decisão 5. Q3 (DOOR) exige emenda a §10.2+§4.
- **Decisão 7** antes/junto da 6 (pressão e vida afetam a formação de habilidades); H-G7 junto com D9; identidade do par (contexto+ação) antes de contar herdada em uso (C).
- **Rota chave→porta** depende da proteção contra vazamento (D3) e é estrangulada na prática por D4/D9.

## 9. Alternativas disponíveis (resumo; detalhe nos documentos)

- **Coorte:** 1 mortes acumuladas (predicado antigo removido) · 2 coorte congelada · 3 janela W · 4 abandonar GENERATIONS · sucesso combinado ortogonal.
- **Decisão 1:** sucesso=morte com reposição · arquiva sem reposição · pai e continua vivo · pai e sai · conta na coorte sem reposição (+ professor/1F de A).
- **Decisão 2:** congelar a fila · teto de ticks K · teto de nascimentos N · encerramento imediato (contradiz teste) + destino dos mortos sem sucessor.
- **Decisão 3:** Q1 chat (não isolado; forma limitada = só aceites validados) · Q2 marcos ENEMY/TRAP/TELEPORT com portão de identidade (KEY/GOAL fora) · Q3 DOOR só com emenda declarada, ou alternativa sensorial sem vazamento.
- **Decisão 5:** projetor por conteúdo (allowlist fail-closed + exclusão por conteúdo + re-derivação explícita), duas fases, F1-b/F3-b por omissão.
- **Decisão 6:** identidade por similaridade/bins/subconjunto/limiar 3→2/classe de situação (par contexto+ação) e depois C1/C2 (C3 viola regras).
- **Decisão 7:** opções A–I mapeadas entre os dossiês; botão principal é a inatividade −50; D10.1+fallback primeiro.
- **Decisão 8:** P1 zero · P2 latest · P3 pai compósito · P4 latest+baseline · P5 última validação (não implementável hoje) · P6 replay limitado.
- **Rede de segurança:** V0 morrer com registo · V1 só nascimento · V2 por fase · V3 step inteiro · V4 exemplo+advance; disjuntor obrigatório em V1–V4.

## 10. Recomendação técnica fundamentada (recomendar ≠ escolher)

**Coorte primeiro:** alternativa 1 — fechar por pop fins de vida acumulados, predicado antigo removido — combinada com sucesso a contar e repor (decisão 1, vencedor como pai), dreno congelado no limite (decisão 2) e reconciliação transacional do nascimento falhado; registar nas regras que "geração temporal" passa a significar janela de pop fins de vida, não coorte. Porquê: preserva população viva ~pop, cadência de 5 ticks, nascimento ~5 ticks após a morte e herança/chat sem atraso — o coração da rede de autoaprendizado; menor diff; termina 35 gerações em ~11.252 ticks sem redefinir a unidade do re-run 12×12. Se comparabilidade de coortes for a prioridade, é a alternativa 2, com custos medidos (metade do trabalho vivo, população a 0 em cada fecho, herança/chat atrasados até ~300 ticks).

Demais recomendações registradas nos documentos: decisão 1 junto com a coorte (sucesso=morte com reposição); decisão 2 congelar + destino dos mortos definido; decisão 3 na forma de A para marcos (ENEMY/TRAP/TELEPORT, portão de identidade + adjacência, precedência validado > herdado; KEY/GOAL fora; DOOR não com célula); decisão 5 projetor por conteúdo em duas fases, vitória/falha só após decisão 8 e confirmação de R3; decisão 8 unificar o sítio já sem escolher valor, corrigir a assinatura da TE antes de decidir o valor, P3 compósito só com a perda de conteúdo do pai explicitamente decidida, senão P2 é mais honesto; rede de segurança V2 estreita + V0 sempre (registo durável sanitizado antes de tudo; passo mínimo defensável V1+registo+reconciliação+disjuntor, declarado). **A decisão de cada uma é de Alexandre** — aprovar sempre pela semântica descrita, nunca pela letra isolada.

## 11. Riscos de cada alternativa (síntese)

- **Coorte alt 1:** "geração" deixa de ser coorte comparável (59 nascidos por janela de 30 mortes; só 3/30 originais vivos no fecho) — comparações geração-a-geração medem janelas sobrepostas. **Alt 2:** metade do trabalho vivo, lote de nascimentos, herança/chat atrasados. **Alt 3:** W arbitrário vira regra disfarçada. **Alt 4:** maior remoção; a decisão muda de sítio. **Sem sucesso combinado:** alt 1/2 travam com sucesso frequente e o vencedor não deixa descendência.
- **Decisão 1 errada:** vencedor congelado contamina contadores e seleção; pai sem consolidação perde o conhecimento do vencedor.
- **Decisão 2 errada:** dreno infinito ou vivos abandonados sem arquivo; mortos sem sucessor fora de qualquer registo.
- **Decisão 3 errada:** DOOR/KEY/GOAL herdados vazam ou baixam o limiar de 2 fontes; chat na linhagem sem banco individual duplica canais.
- **Decisão 5 errada:** exclusão por classe apaga o alvo; projeção sem allowlist vaza facto+sender+tick da vitória antes da validação; listas novas repetem o problema.
- **Decisão 6 errada:** afrouxar só o contexto não destrava (ação é metade da identidade); C3 transforma herdado em competência própria, violando §4.
- **Decisão 7 errada:** mexer no botão errado (pressão em vez de inatividade) não muda a mortalidade; valores sem M1 são chute.
- **Decisão 8 errada:** cursor 0 re-ingere ~62 mil mensagens vazias; P3 perde silenciosamente o conteúdo do pai; baseline sem assinatura carrega 0.
- **Rede de segurança errada:** skip sem reconciliação cria o fantasma e trava até pop=1; V3 mascara bug real; sem disjuntor, falha sistemática esvazia a população em silêncio.

## 12. Ordem recomendada de implementação (após as decisões)

1. **Coorte** (alternativa escolhida + remoção do predicado antigo se alt 1) junto com **decisão 1** (sucesso conta e repõe) e a **reconciliação transacional** mínima dos contadores.
2. **Decisão 2** (dreno congelado + destino dos mortos sem sucessor).
3. **Rede de segurança** na variante escolhida (registo sanitizado primeiro; disjuntor junto).
4. Correção da assinatura da transition-evidence (emissor com `semantic_memory` ou assinatura derivada) — pré-condição para decidir 5/8 com canal real.
5. **Decisão 8** (unificar sítio + valor escolhido) e **decisão 5** (projetor por conteúdo, duas fases; vitória/falha por último, após R3 confirmado).
6. **Decisão 3** Q2 (marcos não-DOOR) e Q1 junto com banco individual; Q3 só com emenda declarada.
7. **Decisão 7** (D10.1+fallback → D9 com H-G7 → D4 com M1/M6) e **decisão 6** (identidade do par após medir ruído real → herdada em uso; H-G6 em paralelo).

## 13. Testes necessários para validar futuras implementações

- **Coorte:** fecho com pop 1/2/30; mortes simultâneas e de toda a população; reposição atrasada/simultânea; sucesso contando e repondo; predicado antigo ausente (sem fecho prematuro g+2); GENERATIONS limit=35 termina; modos GLOBAL_STEPS/temporal/objetivo inalterados onde prometido.
- **Decisões 1/2:** vencedor repõe e é pai (filho mutado, não clone); consolidação do vencedor; dreno congelado termina e arquiva mortos sem sucessor; teste existente do nascimento pendente continua verde.
- **Decisão 3:** portão de identidade + adjacência por tipo de marco; precedência validado > herdado; DOOR nunca viaja com célula; não-vazamento de B por adjacência (teste negativo com controle positivo).
- **Decisão 5:** caminho completo emissor→chat→receptor→efeito no cérebro por família; allowlist fail-closed (evento novo sem regra não publica); não-vazamento de B/coordenadas/ids da cadeia; morte por piso gera desfecho; teleporte chega utilizável no 12×12.
- **Decisão 6:** formação de habilidade com a nova identidade em dados reais; herdada em uso sem virar competência própria; teleporte com aresta/encadeamento se H-G6 aprovado.
- **Decisão 7:** M1 (log de score por tick) antes de medir efeito; mortalidade por causa antes/depois; fallback de pontos alinhado à tabela oficial.
- **Decisão 8:** um único sítio de cursor; newborn não perde nem repete além do decidido; conteúdo do pai presente ou perda explicitamente testada; custo de re-ingestão medido.
- **Rede de segurança:** injeção de falha por classe e por sítio (nascimento, reposição, morte, inicialização, persistência, cancelamento); contadores reconciliados após cada falha; disjuntor abre em falha sistemática e não abre por azar isolado; registo sanitizado sem coordenadas/payloads/pesos; lote continua após falha no meio.

## Tabela de decisões

| Decisão | Situação | Dependências | Precisa do usuário? |
|---|---|---|---|
| Coorte | Preparada para decisão | Rede de segurança | Sim |
| Sucesso temporal | Investigada | Coorte | Sim |
| Teto do dreno | Investigada | Coorte | Sim |
| Herança | Investigada | Arquitetura 2+X | Sim |
| Chave e porta | Investigada | Proteção contra vazamento | Sim |
| Projetor | Investigado | Segurança de publicação | Sim |
| Habilidades | Investigada | Identidade de contexto | Sim |
| Pontuação | Investigada | Dados de mortalidade | Sim |
| Cursor | Investigado | Chat e herança | Sim |
| Rede de segurança | Preparada | Coorte | Sim |

## Conformidade

Branch única `fix/chat-vivos-2026-12-10`; sem push, PR, merge ou CI; nenhuma regra funcional modificada; nenhuma alternativa escolhida; `REGRAS_DO_PROJETO.md` intocado; nenhum teste enfraquecido, asserção removida ou skip adicionado; relatórios anteriores conferidos contra código e execução; commits e documentos existentes preservados; novos relatórios e sondas commitados na mesma branch sem alterações funcionais.
