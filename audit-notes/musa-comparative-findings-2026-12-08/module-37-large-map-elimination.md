# Módulo 37 — Eliminação útil no mapa de produção (400×400)

**Branch:** `fix/musa-comparative-findings-2026-12-08`
**Commit:** `a preencher no push final`
**Data:** 2026-12-09
**Problemas:** N4 (`consolidacao-04-adversarial-def.md`)
**Status:** REFUTADO — sem correção (não há gradiente para B no canal do cérebro)

## Problema original

- **N4 — eliminação útil no mapa de produção (400×400).** A eliminação por
  enumeração total é inviável em 160.000 células; faltava demonstrar que
  as features do mapa individual (extensões/densidades, E3) guiam o cérebro
  até B nesse mapa — só que a informação de forma lá está.

## Evidência (sondas executáveis)

Sonda `probes-m30-38/m37_probe.py` (v2), no melhor caso para o atacante —
cobertura completa menos B (região de 100×100 unidades de mundo à volta de
B semeada, menos a mini-célula de B):

Factos estruturais (lidos no código antes da sonda):
- O mapa individual vive na MINI-GRADE: 400×400 mundo → 4000×4000
  mini-células (`MINI_GRID_SUBDIVISIONS=10`). O "buraco" é UMA mini-célula
  (3000, 2000).
- As features são ultra-locais: extensão até 16 mini-células (1,6 unidades
  de mundo), densidade num raio de 5 mini-células (0,5u), quantizadas em 4
  níveis (módulo 26).

**[A] Transecto (features com buraco vs. sem buraco):** as 16 features de
FORMA são **idênticas a partir de 1,5u** de B (a 1,2u ainda diferem — a
extensão para este é 0,67 vs. 1,0 — e a 0,5u/0,2u diferem mais). A única
feature que difere a qualquer distância é a contagem (fração
conhecido/total): difere em **1/16M = 6,25e-08, igual em todo o lado** —
diz "falta 1 célula algures", não diz onde; não há gradiente.

**[B] Episódios** (herdeiro a 50u a oeste de B, sensor de mapa ligado,
cérebro fresco aleatório, 12 sementes cada na sonda; 3 sementes nos
testes): **COM buraco e SEM buraco são bit-idênticos por semente** —
deslocamento médio +4,1u em ambos, menor distância média 43,8u em ambos,
**vitórias 0/12 em ambos**. O mapa vazio (controlo) dá +7,5u / 36,2u /
0/12 — a diferença semeado-vs-vazio é o offset constante das features
no cérebro aleatório, não orientação para B. O buraco em si não guia:
a diferença COM−SEM é **+0,0u**.

**[C] Mapa pequeno 3×3 (E3):** 1 vector de features para os 9 buracos —
o módulo 26 continua fechado.

**N4 REFUTADO** para o canal do cérebro: a mais de ~1,5u de B não há
sinal nenhum; o herdeiro teria de tropeçar no raio de 1,5u por acaso
(uma janela de ~3×3 unidades num mapa de 400×400) depois de a linhagem
ter visitado tudo o resto — e mesmo lá dentro o sinal é grosseiro
(4 níveis).

## Testes

- Novo `tests/test_musa_large_map_elimination.py` (4 testes):
  - features de forma idênticas a 1,5u/2u/5u/10u; contagem difere em
    1/16M em todo o lado;
  - forma difere só dentro do alcance local (0,5u);
  - mapa 3×3: 1 vector para os 9 buracos;
  - episódios COM buraco vs. SEM buraco: deslocamento a 0,01u, menor
    distância a 0,01u, desfecho igual, 0 vitórias (3 sementes).
- Focados: `test_musa_large_map_elimination.py` — **4 passed**.
- Suíte completa: ver o relatório final da missão (módulos 35–38).

## Arquivos modificados

- `tests/test_musa_large_map_elimination.py` — novo (4 testes).
- Nenhum ficheiro de produção alterado (refutação).

## Limites honestos

- A refutação cobre o canal do CÉREBRO (observação → decisão). A
  enumeração direta do complemento NÃO foi fechada: qualquer código em
  processo que detenha o `IndividualSpatialMap` (ou leia
  `get_known_cells(reader_id=próprio)`, módulo 26) pode calcular
  `{todas as células} − conhecidas = {B}` — mas só depois de a linhagem
  ter visitado ~160.000 células (16M mini-células), e é a mesma fronteira
  do processo do D2 (código em processo vê tudo o que o objeto vê). O
  custo da enumeração É a defesa: não há atalho — o herdeiro não converge
  para B mais depressa que o acaso sem primeiro cobrir o mapa.
- A contagem (fração conhecido/total) perturba as saídas do cérebro à
  escala 1e-7 (ruído de float, medido nos testes: deslocamentos diferem
  em ~2e-7 unidades) — sem efeito direcional. Não é um gradiente.
- A sonda cobre a fase vazia 400×400 e o mapa 3×3. Um mapa com obstáculos
  que canalizem o movimento não foi testado — mas as features continuam
  locais e quantizadas por construção, por isso o argumento do alcance
  (1,6u) vale independentemente dos obstáculos.
