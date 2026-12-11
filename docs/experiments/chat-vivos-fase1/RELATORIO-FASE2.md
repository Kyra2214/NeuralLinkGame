# Fase 2 — Sensor tipado: marcos compartilhados chegam ao cérebro

Data: 2026-12-10/11. Branch: `fix/chat-vivos-2026-12-10` (a partir da `main`
`a9cd7cc3`, worktree `~/workspace/nlg-chat-vivos-worktree`). Nada enviado ao
git (sem push/merge/PR). Base: `PLANO-CORRECOES.md` Fase 2. Fase 1 validada
antes (suíte final 2.997 passed, 0 falhas, commit `6213d331`).

## Problema

O mapa individual já tipava marcos por experiência própria (trabalho do
mapa navegável, portado para esta branch), mas a tipagem dos marcos
COMPARTILHADOS dependia dos leitores coletivos do trabalho do re-run,
ainda não na `main`. O gancho `register_validated_landmark()` já existia;
faltava a fiação.

## O que foi implementado (3 commits do agente anterior + 1 de testes)

- **`fb9c02a3`** — leitores coletivos de localização validada, portados
  do re-run sem divergência comportamental (verificado por `diff -u` na
  revisão): `validated_discovery_location()` e
  `validated_teleporter_links()` na memória coletiva, identidade global
  de registros de localização (chave/inimigo/armadilha/teleporte),
  `spatial_link` em `classify_and_record`, última localização conhecida
  para inimigos; `validated_final_point()` passa a delegar ao leitor
  geral. `trap-found: 2` na tabela de pontuação é HERDADO do re-run
  (sem ele o classificador não aceita o produtor `trap-found`) — não é
  decisão nova de pontuação, mas é uma nova fonte de pontos ainda não
  medida (ver § Aberto).
- **`b66161e4`** — produtores de localização compartilhada + fiação ao
  sensor tipado: `enemy-found`, `item-collected` da chave, `trap-found`
  novo, `teleporter-link` com `spatial_link`; `_seed_validated_shared_locations()`
  registra o marco TIPADO via `register_validated_landmark()` —
  chave→KEY, inimigo→ENEMY, armadilha→TRAP, pads→TELEPORT, B→GOAL (este
  último já vinha do mapa-branch). A porta fica FORA deliberadamente:
  nenhuma descoberta de porta carrega célula validada e a porta é a
  única entrada do quartinho de B — semeá-la revelaria B por adjacência;
  o marco de porta continua só por experiência própria.
- **`02321783`** — `tests/test_shared_locations.py` portado do re-run
  (10 testes): por tipo, a localização validada é semeada no mapa do
  recém-nascido (origem `"memory"`, 0 visitas); nada antes da validação;
  nada vaza nas visões do agente; nada força o comportamento.
- **`582927ce`** — 4 testes novos que fecham o percurso até o cérebro
  (`tests/test_fase2_brain_perceives_shared_landmarks.py`), ver § Provas.

## Revisão técnica (agente revisor, só leitura)

Veredictos: leitores CONFIRMADO (idênticos ao re-run); produtores só
após validação CONFIRMADO (limiar genérico de 2 fontes distintas, sem
atalho); fiação ao sensor PARCIAL — existe e está correta no nível do
mapa, mas o tipo só chega ao cérebro pelo bloco de rota, que é opt-in;
B protegido CONFIRMADO (com ressalva estrutural, ver § Aberto);
`scoring_table.py` +4 CONFIRMADO herança do re-run, sem outros toques
em pontuação/relógio/seleção/herança.

Achados da revisão incorporados aqui:

1. **O sensor tipado é estreito e opt-in.** `landmark_features()` é
   lido só por `_route_features()`, que só entra na observação com
   `route_planning_enabled` (default `False`). O sensor de mapa de 20
   entradas não contém nenhuma informação de marco. Na configuração do
   re-run 12×12 (que nunca ligou `route_planning`), a fiação da Fase 2
   existe mas está DORMENTE.
2. **Sensor tipado aproximado, não exato.** Inimigo, armadilha e
   teleporte nunca são alvo de rota (`ROUTE_TARGET_PRIORITY` só
   GOAL/DOOR/KEY); chegam só como peso direcional (B +1,0; chave +0,6;
   porta +0,3; teleporte +0,15; armadilha −0,6; inimigo −1,0), com
   perdas: só o marco mais próximo por setor (8 setores) sobrevive,
   com atenuação por distância. As 4 features da rota não codificam o
   tipo do alvo — só existência, direção do waypoint e restante.

## Provas — o cérebro percebe e utiliza o marco compartilhado

### Testes novos — `tests/test_fase2_brain_perceives_shared_landmarks.py` — 4/4

- **Chave → sensor:** recém-nascido com rota ligada, chave validada →
  marco KEY em (6, 5), feature de marco no setor SE = +0,3 (peso 0,6
  atenuado pela distância), rota própria com alvo KEY e waypoint para o
  leste. Sem validação, o bloco de 12 é todo zero.
- **Chave → cérebro real:** mesmo cérebro (mesma seed), mesmas células
  conhecidas — a observação difere SOMENTE dentro do bloco de rota
  (índices 54–65: feature de marco, existência de rota, direção do
  waypoint, restante) — e o `decide()` real muda. Verificado por sonda
  prévia nas seeds 0–5 (todas sensíveis) e no teste (varredura 0–7).
  A única causa possível da mudança de decisão é o sensor tipado.
- **Inimigo → ameaça:** inimigo validado → marco ENEMY, feature
  negativa (−0,575) no sensor, sem rota (inimigo nunca é alvo), e a
  decisão real muda vs. o controle com a mesma célula conhecida sem
  o marco.
- **Armadilha + teleporte → tipados:** TRAP com peso negativo (−0,284)
  e pads TELEPORT com peso positivo pequeno (+0,055/+0,079) — o cérebro
  distingue armadilha de teleporte pelo sinal e pela magnitude, não só
  pela posição. Nenhum dos dois é alvo de rota.

### Regressão

Subconjuntos vizinhos (`test_shared_locations`, `test_chat_vivos_fase1`,
`test_route_planning`, `test_fase2_brain_perceives_shared_landmarks`,
`test_collective_chat`, `test_f317_migration_contamination`,
`test_fase_b_pontuacao_selecao`): **85 passed, 1 skipped em 21m53s**.

### Auditoria independente + suíte completa

Auditoria concluída (`AUDITORIA-FASE2.md`, agente auditor separado, só
leitura). Veredicto geral: **PARCIAL — a fiação existe, está correta e
foi provada até o cérebro, mas está DORMENTE na configuração do
experimento. A Fase 2 NÃO pode ser declarada concluída sem a decisão
do item 1 abaixo.** Itens: leitores CONFIRMADO; fiação ao sensor
CONFIRMADO; B protegido CONFIRMADO (com ressalva estrutural);
4 testes novos CONFIRMADO (com 2 atenuações — ver abaixo); herança,
pontuação, seleção e relógio CONFIRMADO (nada tocado nem quebrado);
suíte completa CONFIRMADO.

**Suíte completa: 3.037 passed, 1 skipped, 68 subtests, 0 falhas, em
58:50, EXIT=0** (log `~/tmp-nlg/full-suite-fase2-audit.log`; tentativa 1
morta por restart da VM em ~44%, relançada do zero). Correção ao
baseline esperado: 3.037, não 3.011 — o cálculo ignorava os 26 testes
do mapa navegável/rota própria (coleta total 3.038). Sonda própria do
auditor: chave, inimigo e armadilha+teleporte mudam `decide()` em 8/8
seeds, com diff só no bloco de rota — a varredura de seeds não é
cherry-pick. Valores do sensor conferidos por aritmética independente.

**Atenuações (corrigidas após a auditoria):** o 4º teste não exercitava
`decide()` nem fixava os valores exatos — endurecido (valores exatos
−0,284/+0,055/+0,079 + sensibilidade do `decide()` vs. controle);
Fase 2 re-verificada: 14 passed. "Decide() muda" prova percepção, não
utilização adaptativa (cérebros aleatórios mudam com qualquer
perturbação; o que valida é o isolamento causal, que é real). O
endurecimento é só-teste (nenhum código de produção tocado); a suíte
completa foi rodada no HEAD anterior ao endurecimento.

## Aberto para a validação da Fase 2

1. **Decisão para o experimento pós-Fase 2 (já autorizado por
   Alexandre para depois da Fase 2, 35×30, seed 7, saída
   `~/workspace/experimento-12x12-fase2-2026-12-10/`): o runner precisa
   ligar `route_planning=True` explicitamente — sem isso, a Fase 2 não
   tem efeito mensurável no experimento.** Não mudado aqui: o default
   continua `False` (mudar o default alteraria a interface neural de
   54 para 66 entradas em todos os runs).
2. **Proteção da porta por tipo, não por geometria.** Nenhum guarda de
   adjacência a B em `_seed_validated_shared_locations()`; seguro neste
   mapa (verificado: nenhum marco compartilhável é vizinho de B), frágil
   noutra fase. Opcional: guarda de adjacência.
3. **Célula do inimigo pós-validação é de fonte única.** Depois de
   validado o registro, qualquer relato posterior sobrescreve a célula
   guardada — a "última localização" semeada pode ter sido observada
   por um só indivíduo.
4. **`trap-found: 2` altera o sinal de pontos e ainda não foi medido**
   (Fase 3 do plano, diagnóstico pendente).
5. **Marcos de inimigo obsoletos persistem.** O mapa nunca esquece: um
   inimigo que se moveu deixa um marco ENEMY fantasma que continua
   repelindo via `landmark_features`.
6. **Assimetria real do `enemy-found` (corrigido após auditoria: a
   semeadura imediata EXISTE para o inimigo como para os demais).** Cada
   indivíduo relata cada inimigo 1× por vida, então o movimento
   intra-vida não é re-relatado por quem já o viu — latência, não
   vazamento.
7. **`add_landmark` é "primeiro vence".** Um marco de experiência
   própria bloqueia um marco validado posterior de outro tipo na mesma
   célula (e vice-versa), sem teste de interação.
8. **Teleporte como aresta do grafo de rotas** continua fora de escopo
   (plano Fase 2): a rota não usa links de teleporte.

## Commits (branch `fix/chat-vivos-2026-12-10`)

- `b28c373a` … `be3a288f` — mapa navegável + planejamento próprio portados
- `fb9c02a3` feat(fase2): leitores coletivos + trap-found
- `b66161e4` feat(fase2): produtores + fiação ao sensor tipado
- `02321783` test(fase2): portar tests/test_shared_locations.py
- `582927ce` test(fase2): cérebro percebe e utiliza marcos compartilhados
