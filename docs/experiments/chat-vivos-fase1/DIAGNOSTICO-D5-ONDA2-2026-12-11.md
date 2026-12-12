# Diagnóstico D5.1 / D5.2 / D5.3 / D5.6 — Onda 2 (2026-12-11)

**Branch:** `fix/chat-vivos-2026-12-10` · **HEAD:** `6460141d` (onda 2: H-G4, H-G10,
D6, D5.4, D5.5) · **Âmbito:** diagnosticar e medir, NÃO redesenhar — o redesenho
é decisão de desenho de Alexandre.

Medidas executáveis em `tests/test_chat_vivos_onda2_h_g4_h_g10_d5_d6.py`
(`test_d5_1_measurement_*`, `test_d5_2_measurement_*`,
`test_d5_3_measurement_*`, `test_d5_6_measurement_*`).

## D5.1 — Só o marco mais próximo por setor sobrevive

**Onde:** `engine/individual_map.py:207-240` (`landmark_features`): 8 setores,
um escalar por setor, `peso × (1 − dist/max_dist)`, pesos fixos
(`engine/route_planning.py:66-73`: GOAL 1,0; KEY 0,6; DOOR 0,3; TELEPORT 0,15;
TRAP −0,6; ENEMY −1,0) e prioridade fixa
`ROUTE_TARGET_PRIORITY = (GOAL, DOOR, KEY)`.

**Medição (cenário típico 12×12, do spawn (0,0)):**

| Marco | Célula | Setor | Valor se sozinho | Sobrevive? |
|---|---|---|---|---|
| KEY | (6,6) | NE (1) | 0,300 | sim (mais próximo) |
| DOOR | (10,11) | NE (1) | 0,037 | **não** |
| GOAL (B) | (11,11) | NE (1) | 0,083 | **não** |
| TELEPORT | (10,4) | E (0) | 0,055 | sim |
| TELEPORT | (1,8) | N (2) | 0,079 | sim |

De 5 marcos, **3 sobrevivem e 2 perdem-se (40%)** — e os 2 perdidos são
justamente DOOR e GOAL, os dois marcos finais da missão. O vetor de 8
features visto pelo cérebro é `[0,055; 0,300; 0,079; 0; 0; 0; 0; 0]`: nada
nele diz que existem uma porta e um B na mesma direção da chave.

**Ambiguidade do escalar (mesmo setor, tipos diferentes, mesmo valor):**
um GOAL distante em (8,9) dá **0,2904** e uma KEY próxima em (6,6) dá
**0,3000** — diferença **0,0096** (< 0,02), indistinguível na prática para
o cérebro. O escalar não identifica o tipo: "GOAL longe" e "KEY perto"
são o mesmo sinal.

## D5.2 — As 4 features da rota não codificam o tipo do alvo

**Onde:** `engine/episode.py:_route_features` devolve
`(existe, dx, dy, restante)`; `engine/route_planning.py:Route` CARREGA
`target_kind`, mas o bloco descarta-o.

**Medição:** dois episódios idênticos (mesma célula inicial, mesmas
paredes), um com marco GOAL em (5,6) e outro com marco KEY em (5,6):
`_current_route().target_kind` difere (`"goal"` vs `"key"`), mas as 4
features da rota são **idênticas** (`(1.0, dx, dy, restante)` iguais).
O cérebro sabe que "há rota para algures naquela direção", mas não sabe
se o alvo é B, porta ou chave — tem de o inferir do bloco de marcos
(D5.1), que por sua vez já perdeu marcos por setor.

## D5.3 — Marco sob o agente é descartado

**Onde:** `engine/individual_map.py:207-240`, `if dist < 1e-9: continue`.

**Medição:** um mapa com um único marco KEY sob o agente dá
`landmark_features == (0,0,)*8` — idêntico a nenhum marco. O bloco de
rota cobre a chegada, mas SÓ para o alvo escolhido da rota (quando o
waypoint é `None`, o bloco é `(1,0,0,0,0)`): se o agente está sobre a
KEY mas a rota aponta para outro alvo, a KEY sob os pés é invisível em
ambos os blocos.

**Por que não foi corrigido nesta onda:** qualquer correção muda o
desenho — ou uma 9.ª feature ("estou sobre um marco", + tipo), ou
sobrecarregar um setor com o marco local (muda a semântica dos 8
setores). É a mesma decisão de desenho de D5.1/D5.2 (abaixo).

## D5.6 — Teleporte sem aresta no grafo de rotas

**Onde:** `engine/route_planning.py:plan_route` / `find_route` (BFS de
4 vizinhos sobre paredes/desconhecido otimista); nenhum parâmetro de
teleporte existe.

**Medição:** barreira vertical em x=6 (y=0..10), pads em (5,5)<->(7,5),
alvo (11,11): a rota planeada tem **22 passos** (contorno pela brecha
em y=11); a rota via teleporte teria **21 passos** (10 até o pad + 1
salto + 10 do outro pad). O planeador nunca considera o salto — neste
cenário construído a poupança é de 1 passo, mas o ponto é estrutural:
o teleporte foi usado 182 vezes no experimento parado sem nenhum
aproveitamento pelo planeador (auditoria §3, D5.6), e a rota ignora-o
por desenho, não por falta de dados (os pads JÁ são marcos TELEPORT
validados no mapa).

**Por que não foi corrigido nesta onda:** teleporte como aresta exige
decidir o custo do salto (1 passo? 0? custo de risco?), que pares de
pads ligam (só os validados? os dois sentidos?), e se a rota pode
encadear vários saltos — decisão de desenho, item já aberto no plano.

## Desenho proposto (para decisão de Alexandre — NÃO implementado)

Duas opções, ambas compatíveis com as regras (§8: sem `goal_vector`,
sem comando; o tipo do marco é informação, não ordem):

**Opção A — 1 feature por tipo de marco (preferida).** O bloco de
marcos passa de 8 valores (1 por setor, tipo misturado) para 8 setores
× 6 tipos? Não — o custo é demasiado. Variante enxuta: por tipo, o
marco mais próximo em qualquer direção, como 6 valores
`(GOAL, KEY, DOOR, TELEPORT, TRAP, ENEMY)` com distância normalizada
+ sinal do peso, a somar aos 8 setores atuais (12 → 18 features de
rota, +6). Perda por setor desaparece para o tipo: B distante e chave
próxima deixam de colidir. Custo: +6 entradas no cérebro (expansão com
peso zero, como nas vagas anteriores), e o setor continua a perder
marcos do MESMO tipo na mesma direção (raro: 2 chaves no mesmo setor).

**Opção B — campo de tipo na rota.** O bloco de rota passa de 4 para
4 + 6 valores: `(existe, dx, dy, restante, one-hot do target_kind)`.
Resolve D5.2 (o cérebro passa a saber PARA O QUÊ é a rota) sem tocar
em D5.1 — os marcos continuam a perder-se por setor, mas a rota deixa
de ser ambígua. Custo: +6 entradas. Não resolve D5.3 (marco sob o
agente continua invisível, salvo se o alvo da rota for ele).

**Recomendação técnica:** A + B juntas (+12 entradas) resolvem D5.1,
D5.2 e, se a 9.ª feature de A incluir "marco sob o agente", D5.3 —
mas é uma mudança de interface maior e deve ser decidida de uma vez,
não em duas vagas. D5.6 (aresta de teleporte) é independente e pode ser
decidida à parte.

## O que ficou pendente e porquê

- **D5.1/D5.2/D5.3 (redesenho):** aguardam decisão de desenho de
  Alexandre (opções A/B acima). Nada implementado nesta onda.
- **D5.6 (aresta de teleporte):** aguardam decisão de desenho (custo do
  salto, pares ligados, encadeamento). Item já aberto no plano.
- **H-G3 / D8 (decisão 3):** SEGURADOS — chat/paredes/marcos viajam na
  linhagem? H-G10 implementou SÓ paredes inferidas (explicitamente
  pedido nesta onda); marcos (D8) e aceites de chat (H-G3) continuam
  fora da herança.
- **D3 (decisão 4):** SEGURADO — quem coleta a chave não tem rota para
  a porta; nenhuma alternativa implementada nesta onda.
