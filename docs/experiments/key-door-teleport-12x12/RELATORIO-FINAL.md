# Experimento 12×12 — chave, porta, inimigos e teleporte: relatório final

**Data:** 2026-12-09 · **Branch:** `experiment/key-door-teleport-12x12-2026-12-09` (base `main` 04fd932d) · **Seed:** 7
**Status: PARCIAL — rodaram 21 das 35 gerações (gerações 0 a 20), 630 indivíduos.** As gerações 21 a 34 não rodaram, porque o usuário pediu o material no git mesmo com erros. Nenhum número das gerações que faltam foi inventado ou estimado — todos os números abaixo são das 21 gerações que realmente rodaram.

---

## 1. O que foi o experimento, em palavras simples

Um mapa quadrado de 12 por 12 (144 casinhas). O indivíduo nasce no canto superior esquerdo, o ponto **A**. No canto oposto, embaixo à direita, fica o ponto **B**. Só que B está trancado dentro de um quartinho: para entrar lá, é preciso pegar a **chave** no meio do mapa, levar até a **porta** e abrir.

No meio do caminho tem de tudo: paredes formando corredores, 3 inimigos, um par de teleportes (entra num, sai no outro) e 2 armadilhas que tiram vida.

Cada indivíduo vive no máximo **550 passos** por tentativa ("vida" = 550 ticks; a tentativa pode acabar antes por vitória, morte ou por perder muitos pontos). São 30 indivíduos por geração. Depois de cada geração, os melhores "pais" passam adiante e os filhos tentam de novo, com pequenas mudanças. A ideia é ver se, geração após geração, eles aprendem o caminho.

**Perguntas do experimento:** eles exploram o mapa todo? Descobrem coisas novas? Usam o teleporte? Ficam presos nas paredes? Fogem dos inimigos? Pegam a chave, abrem a porta e chegam em B? E isso melhora com as gerações?

---

## 2. O mapa

```
A . . # . . . . . . . .
. . . # . . . # . . . .
. . . . . . . # . . . .
. . # # . . . . . . . .
. . . . . . E . X T . .
. . . . . . . . . . . .
. . . . . . K . . . E .
. . . . # . . . # # . .
. . . T X . . . . . . .
. . E . . . . . . . . .
. . . . . . . . . . . #
. . . . . . . . . . D B
```

**Legenda:** `A` = partida (0,0) · `B` = chegada (11,11) · `#` = parede · `D` = porta em (10,11), só abre com a chave · `K` = chave em (6,6) · `T` = teleporte, par ligado: (9,4) ↔ (3,8) · `E` = inimigo · `X` = armadilha em (8,4) e (4,8).

O quartinho de B: os únicos vizinhos de B são a porta (10,11) e uma parede (11,10). Ou seja, **a única entrada para B é a porta**. O teleporte não leva para dentro do quartinho — ele foi colocado fora de propósito, para não furar a fechadura.

---

## 3. O que o motor já tinha e o que foi preciso criar

**O motor já tinha tudo isso, não foi preciso inventar nada:**
- Paredes que bloqueiam a passagem (não tiram vida).
- Chave e porta: a chave é pega ao encostar nela (objetivo de coleta) e a porta só abre para quem está com a chave.
- Teleporte em par: entra num, sai no outro.
- Inimigos que patrulham e perseguem — mas atenção: **inimigo não tira vida nem mata** no motor. Ele só persegue e atrapalha o caminho.
- Armadilhas, que são a única coisa que mata (tiram vida).
- Mapa 12×12 configurável e rodagem por gerações.

**O que foi criado para este experimento:**
- O cenário do mapa (`src/neural_link_game/examples/key_door_teleport_12x12.py`): a grade 12×12, a cadeia de objetivos (pegar a chave → abrir a porta → chegar em B) e uma validação de caminho que trata a porta como passável (o validador do motor trata a porta fechada como bloqueio, então o mapa seria rejeitado sem esse ajuste — documentado, sem desligar a validação).
- O script que roda as gerações (`scripts/run_key_door_teleport_12x12.py`): 35 gerações × 30 indivíduos, seed 7, vida 550, coletando as métricas por geração e por indivíduo.
- 14 testes novos (`tests/test_experiment_key_door_teleport_12x12.py`).
- Os resultados brutos e este relatório em `docs/experiments/key-door-teleport-12x12/`.

**Nenhum arquivo do motor foi alterado.** Só foram adicionados cenário, script, testes e documentos.

---

## 4. Resultados por geração (21 gerações, 630 indivíduos)

Colunas: cobertura = casinhas diferentes visitadas na geração (de 144) · descobertas = coisas novas descobertas (validadas) · tel. = usos do teleporte (indivíduos que usaram) · presos = ficaram parados ≥50 passos (quantos conseguiram sair) · encontros = encontros com inimigos (quantos fugiram) · chave = quantos pegaram a chave · porta = quantos abriram a porta · B = quantos chegaram em B.

| gen | cobertura | descobertas | tel. | presos | encontros | chave | porta | B | melhor ponto |
|----:|----------:|------------:|-----:|-------:|----------:|------:|------:|--:|-------------:|
| 0 | 88 (61%) | 302 | 4 (3) | 9 (3) | 16 (2 fugiram) | 1 | 1 | **1** | 142 |
| 1 | 65 (45%) | 54 | 3 (2) | 8 (4) | 30 (1) | 0 | 0 | 0 | 44 |
| 2 | 54 (38%) | 233 | 5 (2) | 11 (4) | 31 (3) | 0 | 0 | 0 | 42 |
| 3 | 60 (42%) | 62 | 1 (1) | 26 (11) | 29 (2) | 1 | 1 | 0 | 12 |
| 4 | 33 (23%) | 80 | 0 (0) | 21 (8) | 32 (11) | 0 | 0 | 0 | 18 |
| 5 | 43 (30%) | 18 | 2 (1) | 24 (8) | 28 (13) | 0 | 0 | 0 | -9 |
| 6 | 49 (34%) | 67 | 17 (11) | 16 (5) | 27 (6) | 0 | 0 | 0 | 20 |
| 7 | 52 (36%) | 28 | 9 (8) | 21 (8) | 32 (8) | 0 | 0 | 0 | -14 |
| 8 | 80 (56%) | 26 | 9 (5) | 12 (7) | 34 (17) | 1 | 1 | 0 | -18 |
| 9 | 69 (48%) | 7 | 11 (6) | 16 (5) | 38 (19) | 1 | 1 | 0 | -20 |
| 10 | 70 (49%) | 17 | 12 (9) | 16 (6) | 33 (19) | 0 | 0 | 0 | 1 |
| 11 | 56 (39%) | 25 | 10 (10) | 21 (7) | 35 (16) | 0 | 0 | 0 | 17 |
| 12 | 59 (41%) | 1 | 6 (6) | 10 (3) | 37 (14) | 0 | 0 | 0 | -1 |
| 13 | 58 (40%) | 47 | 11 (10) | 21 (5) | 57 (36) | 0 | 0 | 0 | 0 |
| 14 | 53 (37%) | 16 | 6 (6) | 12 (3) | 57 (33) | 0 | 0 | 0 | 1 |
| 15 | 60 (42%) | 4 | 13 (13) | 14 (6) | 41 (18) | 1 | 1 | 0 | -1 |
| 16 | 42 (29%) | 14 | 7 (7) | 12 (8) | 50 (27) | 0 | 0 | 0 | 13 |
| 17 | 48 (33%) | 1 | 7 (7) | 13 (6) | 63 (40) | 0 | 0 | 0 | -1 |
| 18 | 50 (35%) | 11 | 9 (9) | 16 (8) | 66 (40) | 0 | 0 | 0 | 19 |
| 19 | 74 (51%) | 37 | 10 (10) | 11 (7) | 62 (38) | 0 | 0 | 0 | 7 |
| 20 | 63 (44%) | 21 | 14 (14) | 9 (3) | 35 (15) | 0 | 0 | 0 | -1 |

**Totais das 21 gerações:** cobertura acumulada 127 de 144 casinhas (**88%**) · 1.071 descobertas (todas validadas) · 166 usos do teleporte por 140 indivíduos · 5 chaves pegas · 5 portas abertas · 1 chegada em B · 0 mortes por inimigo.

---

## 5. Respostas às 8 perguntas

**1. O mapa todo foi explorado?**
Quase. Somando todas as gerações, 127 das 144 casinhas foram visitadas (**88%**). Mas em nenhuma geração sozinha o mapa foi todo coberto — o melhor foi 88 casinhas (61%) na geração 0. Em média, cada indivíduo visitou só 11,8 casinhas. E a cobertura **não melhorou** com as gerações: a maior cobertura foi logo na primeira.

**2. Quantas descobertas houve?**
**1.071 descobertas**, todas validadas (100%). A geração 0 teve 302 e a geração 2 teve 233 — depois disso, caiu para menos de 80 por geração. Descoberta aqui significa "entrar numa casinha nova" (e mais umas poucas por pegar item ou vencer). Detalhe: a descoberta só vale quando **dois indivíduos diferentes** passam pelo mesmo lugar — por isso o prêmio chega atrasado, depois que a geração termina.

**3. E o teleporte, ajudou ou atrapalhou?**
Foi usado **166 vezes, por 140 indivíduos (22%)**. O destino (9,4) recebeu 122 usos e o (3,8) recebeu 44. O pico foi na geração 6 (17 usos). Nenhum teleporte levou para dentro do quartinho de B. Não dá para dizer que ele "ajudou" a chegar em B: o único indivíduo que chegou em B **não usou o teleporte nenhuma vez**. Ele parece mais um atalho que espalha os indivíduos pelo mapa do que um caminho para a vitória.

**4. Eles ficaram presos nas paredes?**
Sim, muito. **319 indivíduos (51%) ficaram presos** — parados no mesmo lugar por 50 passos ou mais. Desses, **125 conseguiram sair** (39%). Em média, quem ficou preso perdeu 119 passos parado. As paredes não matam, mas comem a "vida" (os 550 passos acabam antes de chegarem longe).

**5. E os inimigos — fugiram, ficaram presos ou morreram?**
Houve **833 encontros** com inimigos; 570 indivíduos (90%) encontraram pelo menos um. **378 encontros (45%) terminaram em fuga** — o indivíduo se afastou. Em 479 casos (76%) o indivíduo ficou sendo perseguido até o fim da tentativa. **Ninguém morreu por inimigo: 0 mortes** — porque no motor o inimigo não tira vida, só persegue e bloqueia. As mortes que houve (65, ou 10%) foram por armadilha.

**6. Pegaram a chave? Chegaram na porta? Abriram?**
**5 indivíduos pegaram a chave (0,8%)**, nas gerações 0, 3, 8, 9 e 15. **Só 1 chegou até a porta com a chave** — e foi o mesmo que chegou em B. **A porta foi aberta 5 vezes**, mas atenção: a porta abre automaticamente no momento em que a chave é pega, mesmo longe dela. Então "porta aberta" não quer dizer "chegou na porta" — só 1 dos 5 chegou lá de fato.

**7. Quantos chegaram em B? Em qual geração?**
**Só 1 em 630 (0,16%), na geração 0** — a primeira. Nas gerações 1 a 20, ninguém chegou em B.

**8. Melhorou com as gerações?**
**Não.** O melhor ponto foi 142 na geração 0 e depois ficou entre -20 e 44, sem subir. A média de pontos por geração ficou sempre negativa (entre -23 e -42). A maioria das tentativas (89,5%) terminou porque o indivíduo perdeu muitos pontos, não porque venceu. **Em 21 gerações, não há sinal de que eles estejam aprendendo o caminho.**

---

## 6. O caso curioso: a vitória da geração 0 foi sorte, não aprendizado

O único vencedor foi o indivíduo `population-7-individual-001`, na geração 0 — ou seja, com um cérebro ainda aleatório, sem nenhuma geração de aprendizado. Ele andou em linha quase reta até a chave (pegou no passo 105), a porta abriu no passo 106, e ele chegou em B no passo 185, sem usar o teleporte.

Detalhe honesto: ele nem pisou na casinha (11,11) de B. A vitória contou porque ele chegou na porta (10,11), a um passo de B — o motor considera que chegou quando entra no raio da zona de chegada. Nenhum dos 630 indivíduos pisou em (11,11).

Conclusão: foi **sorte de um cérebro aleatório**, não aprendizado. E nenhum descendente dele repetiu o feito nas 20 gerações seguintes.

---

## 7. Erros e limitações — o que não funcionou direito

1. **Pegar a chave às vezes falha por uma fração de milímetro:** quando o indivíduo encosta na chave de frente (não na diagonal), a física o empurra para 0,7000000000000002 de distância — um tiquinho acima do limite de 0,7 — e a coleta falha para sempre. Na diagonal funciona. Isso derruba a taxa de chaves: o número real de "quase pegou" é maior que 5.
2. **O teleporte nem sempre rearma:** para usar de novo, é preciso sair do círculo dele; parado na borda, ele não rearma.
3. **"Porta aberta" não é "chegou na porta":** a porta abre sozinha ao pegar a chave, mesmo longe. O número certo de quem chegou na porta com a chave é 1, não 5.
4. **A descoberta só vale depois:** o prêmio de descobrir algo novo só chega quando a geração termina, e pode se perder se o indivíduo sair da população. Não existe "descoberta ao vivo".
5. **Morte por armadilha travava a geração:** quando um indivíduo morria na armadilha, a geração parava com erro. O script de rodagem contorna isso com um passo extra do próprio motor (65 mortes, todas resolvidas assim). **O motor não foi alterado** — isso é um defeito conhecido do caminho de gerações, anotado para uma próxima missão.
6. **O experimento é lento:** a memória coletiva cresceu muito (centenas de MB em disco numa geração) e o ritmo caiu de ~50 segundos para ~190 segundos por geração. Por isso só 21 das 35 gerações rodaram no tempo disponível.
7. **Suíte completa pendente:** por ordem de encerramento, a suíte inteira (~2.807 testes na main) não foi rodada nesta missão. Os 14 testes novos do experimento passaram. A suíte precisa rodar antes de qualquer integração.

## 8. O que o experimento NÃO prova

- Não prova que os indivíduos **não conseguem** aprender o caminho — só que **não aprenderam em 21 gerações** nestas condições (o experimento completo, de 35 gerações, ficou pendente).
- Não prova que o teleporte atrapalha — só que ele não ajudou ninguém a chegar em B nestas 21 gerações.
- Não prova que inimigos matam — eles **não matam** por desenho do motor.
- Os números de chave (5) e porta (1 chegada de fato) estão enviesados para baixo pelo erro de coleta do item 1 acima.

## 9. Arquivos (branch `experiment/key-door-teleport-12x12-2026-12-09`)

- `docs/experiments/key-door-teleport-12x12/RELATORIO-FINAL.md` — este relatório
- `docs/experiments/key-door-teleport-12x12/README.md` — resumo do experimento com tabela e respostas
- `docs/experiments/key-door-teleport-12x12/investigacao-motor-2026-12-09.md` — investigação do motor (o que existe e o que falta)
- `docs/experiments/key-door-teleport-12x12/map.json` — o mapa (grade + ASCII + validação)
- `docs/experiments/key-door-teleport-12x12/results.json` — resultados por geração
- `docs/experiments/key-door-teleport-12x12/results-individuals.jsonl` — resultados por indivíduo (630 linhas)
- `src/neural_link_game/examples/key_door_teleport_12x12.py` — o cenário
- `scripts/run_key_door_teleport_12x12.py` — o script de rodagem
- `tests/test_experiment_key_door_teleport_12x12.py` — 14 testes novos

Cópias dos resultados também em `~/workspace/experimento-chave-teleporte-12x12/`.
