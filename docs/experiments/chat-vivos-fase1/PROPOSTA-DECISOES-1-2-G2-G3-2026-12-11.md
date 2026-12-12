# PROPOSTA — Decisões 1 e 2 + G2/G3 (modo temporal)

**Data:** 2026-12-11
**Branch:** `fix/chat-vivos-2026-12-10` · **HEAD:** `ba314e41`
**Âmbito:** SOMENTE investigação e proposta. Nenhum código, teste ou regra foi
alterado; nenhum commit, push, merge ou PR; nenhuma decisão executada.
`REGRAS_DO_PROJETO.md` intocado.
**Método:** leitura do código no HEAD citado + sondas em `/tmp` (somente
leitura do código; `/tmp/sonda_g2_g3.py`, `/tmp/sonda_g2b.py` — efémeras).
**Entradas lidas antes de investigar:**
`docs/experiments/chat-vivos-fase1/AUDITORIA-COMPLETA-2026-12-11.md` (§1 G2, G3),
`RELATORIO-ONDA2-FINAL-2026-12-11.md`,
`INVESTIGACAO-COORTE-TRAVADA-2026-12-11.md` (§6 agravante G3, §9 opções).

**Regras duras que enquadram as opções** (`REGRAS_DO_PROJETO.md` §8/§9/§10):
arquitetura 2db+x — herança consultada 1× no nascimento, chat para os vivos,
1 DB por indivíduo, sem consulta por tick ao banco geral, sem fila; o conteúdo
do banco individual vai para o banco de herança **quando o indivíduo morre**
(§8.1); cadência de nascimento fixa de 5 ticks (§8.3); `route_planning`
sempre ligado, sem opção; seed 7 fixa (§8.4); nada vaza B antes da descoberta
legítima validada; tudo o que é descoberto é partilhado como **informação,
nunca comando**; pontos só ao primeiro descobridor (§3); testes não podem ser
enfraquecidos.

**Aviso de leitura:** este documento apresenta opções de forma neutra, com
prós e contras honestos. Não contém recomendação — nem disfarçada. A escolha
é de Alexandre.

---

## 1. Causa-raiz validada no código

Todas as referências de linha são do ficheiro
`src/neural_link_game/evolution/experiment_lifecycle.py`, salvo indicação
contrária, no HEAD `ba314e41`.

### 1.1 G2 — dreno de nascimentos pendentes sem teto: CONFIRMADO, com duas nuances

**Cadeia de término (validada):**

- `_duration_reached` (`:437-444`): três modos — `GLOBAL_STEPS` (tick global
  ≥ limite), `GENERATIONS` (`len(completed_generations) ≥ limite`),
  `UNTIL_COMPLETION` (`successful_count ≥ target`, alvo por omissão =
  `population_size`).
- `_should_finish` (`:445-451`): só devolve `True` quando a duração foi
  atingida **e** `not scheduler.pending`. O comentário (`:449-450`) declara a
  intenção: "Atingir o número de coortes concluídas não pode truncar
  nascimentos já enfileirados. Drene a fila FIFO antes de encerrar, em
  qualquer modo."
- `step` (`:552-566`): verifica `_should_finish` no início **e** no fim do
  passo; entre as duas verificações corre `_observe_finished` → `scheduler.
  advance(1)` → `_release_current_tick` → `_prune_terminated`.
- `_observe_finished` (`:452-472`): para cada membro com `status in {"dead",
  "failure", "timeout"}` e ainda não `eliminated`, chama
  `scheduler.record_death(...)` e marca `eliminated = True`. **Não há
  nenhuma verificação de duração nem de "congelado" neste método.**
- `BirthScheduler.record_death` (`:227-262`): cada morte faz sempre
  `pending.append(...)` (um pedido por morte, reposição 1:1) e reserva o
  slot pela cadência (`_reserve_slot`, `:151-160`, `tick + birth_interval`).

**Conclusão:** a afirmação da auditoria está correta — durante o dreno, cada
morte agenda um novo nascimento, porque `_observe_finished` não distingue
"antes do limite" de "durante o dreno" e não existe flag de congelamento,
snapshot da fila, nem teto de ticks de dreno em nenhum dos três métodos.
`TemporalPopulationRunner.run()` (`:568-581`) aceita `max_ticks`, mas sem
`max_ticks` não tem garantia de término; e o caminho de produção
(`TemporalLiveRun.advance`, `service/live_run.py:626-644`) chama
`lifecycle.step()` em ciclo **sem nenhum teto de ticks** — não existe
`max_ticks` nesse caminho.

**Nuance 1 — o dreno não cresce sem limite; o que falta é a garantia de
término, não um teto de tamanho.** O invariante `vivos + pendentes = pop`
mantém-se em todos os ticks (confirmado pela sonda da investigação da
coorte): cada morte move 1 unidade vivo→pendente e cada nascimento move 1
pendente→vivo, por isso a fila nunca excede `pop`. O dreno termina quando
ocorre um limite de passo (`step`) em que a fila fica vazia — isto é, quando
o último pedido pendente é libertado **e** nenhuma morte ocorre nesse mesmo
passo para o reabastecer. É um evento probabilístico, não garantido: cada
morte durante o dreno re-enfileira exatamente um nascimento, e o novo
nascido viverá uma vida inteira antes de morrer e re-enfileirar outro. Não
há nenhum mecanismo que faça a probabilidade de re-enfileiramento decair
com o tempo.

**Nuance 2 — o agravante "substituto vive até 10.000 ticks" da auditoria
está DESATUALIZADO no HEAD atual.** A correção G1 da Onda 2
(`evolution/breeding.py:272-280`, comentário P-G1) já faz `breed_replacement`
copiar a `life_policy` do pai para o substituto. O substituto vive, no
máximo, `max_steps` da política (por omissão 1.000,
`evolution/lifecycle.py:24`) e não `max_steps_per_episode` (10.000). O dreno
continua sem teto, mas o seu pior caso por indivíduo passou de 10.000 para
1.000 ticks (ou o `max_steps` configurado na política em uso).

**Quantificação (sonda em `/tmp/sonda_g2b.py`, nível scheduler, vidas
uniformes, `p_success = 0`, varrimento de limites 500/1000/2000, 30 seeds):**

| cenário | limites com pendente no limite | dreno (ticks) |
|---|---|---|
| pop 3, vida U(130,210) | 9 em 90 | mín 1, mediana 2, máx 3 |
| pop 30, vida U(130,210) | 77 em 90 | mín 1, mediana 20, máx 117 |
| pop 30, vida U(30,50) | 20 em 20 | **nenhum terminou em 49.000 ticks** (cap da sonda) |

Leitura: com vidas realistas do 12×12 (média 131–212 ticks, auditoria §1) o
dreno costuma ser curto, mas a cauda é ilimitada por construção; com vidas
curtas e população grande (mortes densas — uma morte a cada ~1–2 ticks
contra nascimentos espaçados de 5), a fila praticamente nunca fica vazia
num limite de passo e o dreno não termina. A sonda é de nível scheduler
(sem episódios reais, sem sucessos, vidas uniformes); os números são uma
medida da mecânica do dreno, não uma previsão do 12×12. O ponto que a sonda
prova é estrutural: **não existe nenhum parâmetro no código atual que
limite o dreno; a duração do dreno depende só da densidade de mortes.**

**Cobertura de testes atual:** o único teste de dreno é o caso feliz —
`tests/test_experiment_lifecycle.py:206`
(`test_limite_de_geracoes_aguarda_nascimento_pendente_antes_de_encerrar`,
pop 1, o pendente não morre durante o dreno). Não existe teste em que um
nascimento do dreno morra durante o dreno.

### 1.2 G3 — sucesso nunca repõe, nunca completa coorte, vencedor nunca se reproduz: CONFIRMADO

**Cadeia validada:**

- `_observe_finished` (`:452-472`): o ramo de sucesso (`:453-456`) só faz
  `successful_count += 1` (uma vez por membro, via `_counted_successes`).
  O ramo de morte (`:457-472`) é o único que chama `record_death` e marca
  `eliminated = True`. Um membro com `status == "success"` **nunca** é
  eliminado.
- `BirthScheduler.record_death` (`:227-262`) é o único sítio onde
  `live_by_generation` decrementa e onde `completed_generations` cresce.
  Como o sucesso nunca o chama, o vencedor ocupa o seu lugar em
  `live_by_generation` **para sempre**.
- `_prune_terminated` (`:474-550`): só poda membros com `eliminated=True`,
  e o seu docstring declara explicitamente: "Membros com `status ==
  "success"` nunca são podados aqui: o sucesso no temporal não agenda
  reposição (G3, segurado aguardando a decisão 1), então não há sucessor
  que assuma a linhagem." O vencedor fica em `population.members` para
  sempre (agravando G6: a lista só cresce).
- O vencedor **não avança mais**: `Population.active_members`
  (`evolution/population.py:110-111`) só inclui membros com `status ==
  "running"`; `PopulationRunner.step_all` (`engine/population_runner.py:
  :131-132`) só avança os ativos. O vencedor fica congelado — vivo no
  registo, parado no mundo.
- O vencedor **nunca é pai**: no modo temporal não existe
  `complete_generation`/`breed`; o único nascimento é `breed_replacement`
  (`evolution/breeding.py:224-340`), chamado só a partir de um pedido
  libertado, e os pedidos só nascem de `record_death`. `_parent_by_lineage`
  continua a apontar para o vencedor, mas nenhum evento o consome, porque
  nenhuma morte ocorre nessa linhagem (o vencedor não morre). O genoma
  vencedor nunca entra em `mutation.mutate` (`breeding.py:304`) nem em
  `transfer_inheritance` (`breeding.py:325`).

**Consequências por modo de duração (validadas em `_duration_reached`,
`:437-444`):**

| modo | efeito do sucesso |
|---|---|
| (a) `GLOBAL_STEPS` | a população ativa encolhe 1 por sucesso; o vencedor fica congelado até ao fim da corrida |
| (b) `GENERATIONS` | a coorte nunca completa se houver um vencedor (ver §5); a corrida trava |
| (c) `UNTIL_COMPLETION` | funciona como contador (`successful_count`), mas o vencedor não deixa descendência |

**O que NÃO muda com a decisão 1:** a pontuação. Achar B (+50, `B_FOUND`)
e concluir o final (+100, `phase-solution`) já são atribuídos no momento do
sucesso (`REGRAS_DO_PROJETO.md` §3.3) e a seleção é missão-primeiro pelo
ranking estável, não pelo score bruto (§4). A decisão 1 é sobre **ciclo de
vida** (o que acontece ao vencedor depois de vencer), não sobre pontos. A
decisão também não confunde descoberta com conclusão: `status == "success"`
só existe quando o objetivo final foi efetivamente concluído
(`engine/episode.py:2194-2198`, `phase_state == "won"`), como a auditoria já
registou como não-confirmado para a confusão.

**Interação com 2db+x que qualquer variante tem de resolver:** pela §8.1 das
regras, o conteúdo do banco individual de um indivíduo vai para o banco de
herança **quando o indivíduo morre**. Hoje o vencedor nunca "morre", por
isso o que ele aprendeu em vida (chat aceite, habilidades validadas no seu
banco individual) **nunca é consolidado na herança** — a não ser que a
variante escolhida defina explicitamente um passo de consolidação/
arquivamento para o vencedor. Isto não é um detalhe de implementação: é
parte da decisão 1. Ver §3, ponto comum a todas as variantes.

---

## 2. Decisão 1 — o que acontece ao vencedor no modo temporal

Quatro variantes principais (a tarefa pedia pelo menos estas quatro). A
variante 1E é a forma direta da decisão 1 sobre a coorte, já descrita como
Opção 5 no §9 da investigação da coorte.

### Variante 1A — Sucesso = morte, com reposição

**Definição:** `status == "success"` passa a ser tratado em
`_observe_finished` exatamente como morte para efeitos de ciclo de vida:
chama `record_death` (com a geração de nascimento do vencedor), marca
`eliminated = True`, o substituto nasce por `breed_replacement` a partir do
vencedor (cérebro mutado, `breeding.py:304`, + `transfer_inheritance`,
`breeding.py:325`), e o vencedor é podado/arquivado como um morto
(`_prune_terminated`, com o registo leve em `archived_members`).

| aspeto | consequência |
|---|---|
| Vencedor | "morre" para o ciclo de vida (eliminado, arquivado); deixa de ocupar `live_by_generation` |
| Reproduz? | Sim — é o pai do seu substituto imediato; o seu genoma (mutado) continua na linhagem |
| Fila | uma reposição por sucesso, espaçada pela cadência de 5 ticks, como uma morte normal |
| Coorte | o sucesso conta para o fecho da coorte (ver §5: necessário, mas não suficiente sozinho) |
| Herança 2db+x | o passo de consolidação do banco individual → herança tem de ser definido: se o vencedor for tratado como morto, a consolidação acontece naturalmente nesse passo; se o arquivamento for só administrativo, é preciso decidir se consolida ou não |
| Pontos | inalterados (+50/+100 já atribuídos); o substituto nasce com placar zerado, como qualquer filho |
| Seleção | o genoma vencedor volta a estar sujeito à pressão seletiva via descendência mutada; não há clone exato (a mutação aplica-se sempre em `breed_replacement`) |

**Prós:** mudança mais local (um ramo em `_observe_finished` + ajuste do
guarda em `_prune_terminated`); reusa toda a mecânica de morte/reposição já
testada; a população ativa mantém-se constante; o vencedor deixa de
bloquear a coorte por sucesso.
**Contras / riscos honestos:** "morrer por vencer" é uma ficção de ciclo de
vida — o indivíduo que concluiu a missão é removido do mundo, o que pode
parecer contraintuitivo e precisa de ficar documentado como semântica
explícita, não como acidente; se a consolidação da herança for acoplada à
morte, é preciso garantir que o conhecimento do vencedor (que inclui B
validado) é consolidado **sem** vazar B para a herança como rota — a regra
§4 já proíbe herdar a célula de B, e o filtro de segredo tem de ser
revalidado para este novo caminho de consolidação; o substituto nasce
sabendo B por re-semeadura coletiva (validado por 2 fontes), como qualquer
filho — isto é desenho existente, não novidade desta variante.
**Evidência no código:** tudo o que falta é a chamada — `record_death` já
aceita qualquer linhagem conhecida e `breed_replacement` já aceita qualquer
pai vivo/morto retido em `_parent_by_lineage` (`_observe_finished :461`
já faz `_parent_by_lineage[lineage] = member` para os mortos; o mesmo
padrão serviria para o vencedor).

### Variante 1B — Sucesso arquiva sem reposição (a linhagem termina)

**Definição:** o sucesso decrementa `live_by_generation` (ou equivalente) e
arquiva o vencedor (`eliminated = True`, poda, registo em
`archived_members`), **sem** chamar `record_death` para agendar reposição e
sem descendente. A linhagem termina com o vencedor.

| aspeto | consequência |
|---|---|
| Vencedor | arquivado; deixa de ocupar `live_by_generation`; não fica congelado |
| Reproduz? | Não — o genoma vencedor morre com ele; nenhuma descendência |
| Fila | nenhuma reposição por sucesso; a população ativa encolhe 1 por sucesso |
| Coorte | o sucesso deixa de bloquear o fecho da coorte (a linhagem liberta o seu lugar) |
| Herança 2db+x | a consolidação do banco individual → herança tem de ser definida como em 1A (arquivar sem consolidar perderia o conhecimento do vencedor; consolidar sem herdar B exige o filtro de segredo) |
| Pontos | inalterados |
| Seleção | o melhor genoma é removido sem descendência — a seleção perde o vencedor; em modo (a) a população pode encolher até zero vivos se todos vencerem |

**Prós:** semântica simples ("venceu, saiu"); nenhuma ficção de morte com
renascimento; resolve o bloqueio da coorte por sucesso.
**Contras / riscos honestos:** destrói o valor evolutivo da vitória — o
genoma que provou conseguir chegar a B nunca é pai, o que contradiz o
propósito de uma rede que aprende por seleção e herança; em modo (a) com
muitos sucessos a população ativa pode esvaziar-se (o `step` continua com
zero ativos — `_observe_finished` + `scheduler.advance` continuam a correr,
ver `step :559` — mas sem vivos nada acontece); em modo (c) o alvo por
omissão é `population_size` sucessos, e cada sucesso encolhe a população,
tornando os sucessos seguintes mais difíceis de obter.
**Evidência no código:** exige um novo caminho em `_observe_finished`
(decremento sem enfileiramento) — `record_death` não serve tal como está,
porque enfileira sempre; seria preciso um `record_completion` separado ou
um parâmetro.

### Variante 1C — Vencedor vira pai e continua vivo

**Definição:** o vencedor permanece vivo e passa a poder ser pai de
substitutos futuros, sem ser eliminado nem arquivado.

Isto tem duas sub-variantes, que são decisões diferentes e não devem ser
confundidas:

- **C1 — vencedor continua a viver e a agir no mundo.** O episódio já
  venceu (`phase_state == "won"`); seria preciso definir o que o vencedor
  faz depois: continua a explorar? fica parado? O `step_all` atual só avança
  membros `running` (`population.py:110-111`), por isso C1 exige mudar o
  estado do episódio pós-vitória ou criar um estado "vencedor ativo". Não
  há nenhum precedente disto no código.
- **C2 — vencedor fica congelado como "pai residente".** O vencedor não
  avança (como hoje), mas passa a poder ser pai: quando outra linhagem
  precisa de um pai, ou quando a sua própria linhagem precisa de reposição
  por outra via, usa-se o seu genoma. Isto quebra o invariante
  "uma linhagem = um vivo" e a reposição 1:1 por linhagem
  (`live_by_lineage`, `record_death :240`), porque o pai deixaria de ser o
  membro que morreu naquela linhagem. Seria preciso definir: o filho de um
  vencedor pertence a que linhagem? Conta para que coorte? Quem é o pai
  quando o vencedor e o morto da linhagem competem?

| aspeto (C1/C2) | consequência |
|---|---|
| Vencedor | continua vivo (C1: ativo; C2: congelado como hoje, mas elegível como pai) |
| Reproduz? | Sim, em princípio — mas o mecanismo de "quando nasce o filho do vencedor" não existe hoje em nenhuma das sub-variantes |
| Fila | nenhuma reposição automática por sucesso; a fila só mexe por mortes |
| Coorte | **não resolve o bloqueio por sucesso**: o vencedor continua a ocupar `live_by_generation` para sempre (a menos que se combine com um decremento separado, o que já seria a variante 1B/1E para efeitos de contagem) |
| Herança 2db+x | o vencedor vivo nunca consolida o seu banco individual na herança (§8.1: consolidação é na morte); o seu conhecimento só chega aos filhos por `transfer_inheritance` direta no nascimento, nunca pelo banco de herança — e os filhos de outras linhagens nunca o recebem |
| Pontos | inalterados |

**Prós:** preserva o vencedor no mundo (intuitivo: quem venceu continua);
C2 preserva o genoma sem o remover.
**Contras / riscos honestos:** é a variante menos definida — "vira pai"
não tem mecanismo hoje; C1 exige desenhar uma vida pós-vitória inteira
(o que faz, quando morre, se pode vencer duas vezes); C2 exige redesenhar
linhagem/paternidade e não resolve a coorte; ambas deixam o vencedor a
ocupar `live_by_generation` e, em modo (b), a corrida continua travada por
ele. Esta variante, sozinha, **não é uma correção de G3** — é uma
semântica nova de paternidade que ainda precisaria de 1A, 1B ou 1E para o
fecho da coorte.
**Evidência no código:** não existe nenhum chamador de `breed_replacement`
fora de `_release_current_tick` (`:371-435`), e nenhum conceito de "pai
residente" em `BirthScheduler` ou `TemporalPopulationRunner`.

### Variante 1D — Vencedor vira pai e sai

**Definição:** o vencedor gera **um** descendente (ou um número definido de
descendentes) e depois sai — é eliminado/arquivado, como em 1A, mas a
paternidade é explícita e limitada, em vez de ser a reposição automática
1:1 por morte.

| aspeto | consequência |
|---|---|
| Vencedor | gera o(s) filho(s) e depois é arquivado; deixa de ocupar `live_by_generation` |
| Reproduz? | Sim, uma vez (ou N vezes, a definir) — depois sai |
| Fila | um nascimento por sucesso (se N=1, indistinguível de 1A na fila; se N>1, a fila cresce e a população ativa aumenta) |
| Coorte | como 1A: o sucesso deixa de bloquear o fecho |
| Herança 2db+x | consolidação a definir como em 1A; se N>1, `transfer_inheritance` corre N vezes a partir do mesmo pai retido — o pai tem de ser retido até ao último filho nascer (`_prune_terminated` já retém o morto até o sucessor nascer; aqui a retenção seria até N filhos) |
| Pontos | inalterados |
| Seleção | o genoma vencedor propaga-se, mas com um número fixo de descendentes — é uma forma de elitismo explícito |

**Prós:** separa "ser pai" de "ser substituído": a paternidade do vencedor
é uma decisão explícita, não um efeito colateral da reposição por morte;
permite N>1 (o vencedor vale mais do que um morto comum).
**Contras / riscos honestos:** se N=1, é a variante 1A com outro nome —
a distinção é só narrativa, e deve ser reconhecida como tal na decisão;
se N>1, a população ativa cresce (cada sucesso adiciona N−1 vivos),
`live_by_generation` e o invariante `vivos + pendentes = pop` deixam de
valer (o `population_size` do scheduler passa a ser um piso, não um total),
e o predicado da coorte (§5) tem de ser reescrito para uma população
variável; a cadência de 5 ticks aplica-se a N nascimentos seguidos, o que
alarga o intervalo entre o sucesso e o último filho para N×5 ticks.
**Evidência no código:** `breed_replacement` já é chamado uma vez por
pedido libertado; N>1 exigiria N pedidos por sucesso em `record_death`
(que hoje cria exatamente um) ou um novo tipo de pedido.

### Variante 1E — Contar o sucesso como morte só para a coorte (Opção 5 da investigação da coorte)

**Definição:** `status == "success"` decrementa `live_by_generation` (ou
um contador equivalente) para efeitos do predicado de coorte, **sem**
agendar reposição imediata e sem eliminar o vencedor. É a decisão 1 na sua
forma mais direta e mínima.

| aspeto | consequência |
|---|---|
| Vencedor | fica como hoje (congelado, nunca podado, nunca pai) |
| Reproduz? | Não |
| Fila | nenhuma mudança |
| Coorte | o sucesso deixa de bloquear o fecho **se e só se** o predicado da coorte for corrigido em separado (§5) — sozinha, não fecha nenhuma coorte com pop ≥ 2 |
| Herança 2db+x | nenhuma mudança; o vencedor continua sem consolidar |
| Pontos | inalterados |

**Prós:** mudança mínima e local; separa a contagem da coorte do destino
do vencedor.
**Contras:** não resolve G3 — o vencedor continua congelado, sem
descendência, a ocupar `population.members`; é um remendo de contagem, não
uma semântica de vencedor. Só faz sentido combinada com uma opção de fecho
de coorte (§5) e, idealmente, com 1A/1B/1D para o destino do vencedor.

### Ponto comum a todas as variantes da decisão 1 (a decidir em qualquer caso)

Independentemente da variante, a decisão 1 tem de responder a estas três
perguntas, que nenhuma variante deixa implícitas:

1. **O banco individual do vencedor é consolidado na herança?** (§8.1 diz
   "quando o indivíduo morre". Se o vencedor não "morre" na variante
   escolhida, a consolidação não acontece por omissão — e o conhecimento
   validado do vencedor perde-se para as gerações futuras, exceto pelo
   caminho direto `transfer_inheritance` para o seu filho imediato.)
2. **O vencedor pode ser pai?** (Sim em 1A/1C/1D, não em 1B/1E.) Se sim,
   o filho é clone mutado (o único mecanismo existente,
   `breeding.py:304`) — não há clone exato de vencedor no modo temporal.
3. **O vencedor conta para `live_by_generation` depois de vencer?**
   (Não em 1A/1B/1D/1E, sim em 1C.) Esta é a pergunta que decide se a
   coorte pode fechar com vencedores.

---

## 3. Decisão 2 — teto do dreno

Três variantes principais, mais uma quarta (encerrar imediato) registada
para completude.

### Variante 2A — Congelar a fila no limite (snapshot)

**Definição:** quando `_duration_reached` passa a `True` pela primeira vez,
fotografam-se os `BirthRequest` pendentes nesse instante; a partir daí,
`record_death` **não enfileira** novos pedidos (as mortes continuam a ser
registadas em `deaths` e a decrementar os contadores, mas sem
`pending.append`); o dreno liberta só os pedidos fotografados, com a
cadência de 5 ticks respeitada entre eles; `_should_finish` passa a ser
"fotografia drenada" em vez de "fila vazia".

| aspeto | consequência |
|---|---|
| Fila no dreno | fixa no instante do limite; só diminui (libertações); nunca reabastece |
| Cadência | preservada para os nascimentos fotografados (`_reserve_slot` continua a espaçar); as mortes do dreno não reservam slots novos |
| Término | garantido: o dreno dura no máximo `n_pendentes × 5` ticks após o último slot reservado (n ≤ pop), mais o tempo até à última libertação |
| Indivíduos | os nascidos do dreno vivem vidas completas (até `max_steps` da política); as suas mortes não geram reposição — a população ativa encolhe durante o dreno |
| Herança 2db+x | os mortos do dreno sem sucessor ficam retidos em `population.members` (`_prune_terminated` só poda quando a linhagem tem sucessor) — sem sucessor, nunca são podados nem arquivados; é preciso definir o destino final desses mortos (arquivo forçado no encerramento? consolidação da herança sem sucessor?) |
| Testes | o teste existente (`test_limite_de_geracoes_aguarda_nascimento_pendente_antes_de_encerrar`) continua a passar — é o caso feliz que esta variante preserva |

**Prós:** preserva a intenção declarada do comentário em `_should_finish`
(`:449-450`: não truncar nascimentos já enfileirados); término garantido
com um limite calculável; nenhuma vida é cortada a meio.
**Contras / riscos honestos:** exige estado novo no scheduler (flag
`frozen` + snapshot ou equivalente) e uma bifurcação em `record_death` —
o scheduler, hoje puro e sem noção de duração, passa a conhecer o limite;
os mortos do dreno ficam sem sucessor e sem arquivo definido (ver acima);
em modo (b) `GENERATIONS`, o congelamento só dispara quando a duração é
atingida — e a duração nunca é atingida enquanto a coorte não fecha (§5) —
por isso esta variante, sozinha, **não termina o modo (b)**.

### Variante 2B — Teto de ticks de dreno

**Definição:** define-se `drain_tick_limit` (K ticks): o dreno termina K
ticks após a duração ser atingida, haja ou não pendentes. Ao atingir o
teto, a corrida encerra (`completed = True`) mesmo com `scheduler.pending`
não vazio; os pedidos por nascer são descartados.

| aspeto | consequência |
|---|---|
| Fila no dreno | pode reabastecer-se durante K ticks; ao fim de K, o que resta é descartado |
| Cadência | respeitada durante o dreno; o corte pode cair a meio da cadência (um pedido agendado para depois do teto nunca nasce) |
| Término | garantido por construção: duração + K ticks, no máximo |
| Indivíduos | vidas a meio são abandonadas no corte (membros vivos no instante do teto ficam por arquivar); pedidos descartados nunca nascem — as linhagens correspondentes terminam sem descendente |
| Herança 2db+x | como em 2A, os mortos sem sucessor e os vivos abandonados precisam de um destino final definido (arquivo? consolidação?) — caso contrário o `manifest.json`/checkpoint final regista uma população parcial sem critério |
| Testes | o teste existente continua a passar se K for maior do que o dreno do caso feliz (5 ticks); K tem de ser escolhido e documentado como parâmetro do experimento |

**Prós:** garantia de término simples e independente da densidade de
mortes; um único parâmetro (K); funciona em qualquer modo em que a duração
seja atingida.
**Contras / riscos honestos:** trunca vidas e nascimentos — a promessa de
"não truncar nascimentos já enfileirados" (`_should_finish :449-450`) é
abandonada e o teste que a consagra teria de ser redecidido, não ajustado
em silêncio; K é arbitrário (em ticks, não em vidas: K=100 é meia vida
média no 12×12 e 3 vidas curtas noutro mapa); em modo (b) sofre a mesma
limitação de 2A — se a duração nunca é atingida, o teto de dreno nunca
dispara.

### Variante 2C — Teto de nascimentos no dreno

**Definição:** durante o dreno, permite-se no máximo N nascimentos (ou, na
variante mais restritiva, no máximo uma reposição por linhagem). Cada morte
no dreno enfileira normalmente até o contador atingir N; a partir daí,
`record_death` regista a morte sem enfileirar. O dreno termina quando a
fila esvazia.

| aspeto | consequência |
|---|---|
| Fila no dreno | reabastece-se no máximo N vezes; depois só diminui |
| Cadência | preservada (cada nascimento continua espaçado de 5 ticks) |
| Término | garantido: no máximo N nascimentos após o limite, cada um com vida limitada por `max_steps` — o dreno dura no máximo N vidas + espaçamento |
| Indivíduos | os N nascidos do dreno vivem vidas completas; as mortes após o teto não geram reposição (mesmo problema de arquivo sem sucessor de 2A) |
| Herança 2db+x | idêntico a 2A no destino dos mortos sem sucessor |
| Testes | o teste existente passa se N ≥ 1 (o caso feliz usa 1 nascimento) |

**Prós:** compromisso entre 2A e 2B — não trunca nenhuma vida, não descarta
nenhum pedido já enfileirado no limite, e ainda assim garante término; N=0
é exatamente 2A (congelar) e N=∞ é o comportamento atual — a variante
generaliza as outras duas.
**Contras / riscos honestos:** o limite de término é N vidas, não N ticks —
com `max_steps` 1.000 e N=10, o dreno pode durar 10.000 ticks; N é tão
arbitrário como K em 2B, mas menos legível (conta nascimentos, não tempo);
a semântica de "uma reposição por linhagem" vs. "N global" são duas
decisões diferentes (a primeira preserva a equidade entre linhagens; a
segunda pode gastar N numa só linhagem).

### Variante 2D — Encerrar imediato no limite (descartar pendentes) — registada para completude

**Definição:** ao atingir a duração, a corrida encerra imediatamente;
`_should_finish` deixa de exigir fila vazia; os pedidos pendentes são
descartados sem nascer.

**Prós:** término imediato e trivial; nenhuma fila, nenhum dreno.
**Contras:** contradiz diretamente a intenção documentada em
`_should_finish :449-450` e o teste
`test_limite_de_geracoes_aguarda_nascimento_pendente_antes_de_encerrar`,
que teriam de ser revogados por decisão explícita; nascimentos já
prometidos (pedidos enfileirados por mortes reais) nunca acontecem, o que
enviesa qualquer métrica "por geração" no limite; os mortos cujos
substitutos foram descartados ficam sem sucessor nem arquivo definido
(como em 2A/2B/2C).

### Ponto comum a todas as variantes da decisão 2 (a decidir em qualquer caso)

1. **Destino dos mortos sem sucessor:** em 2A/2B/2C/2D, mortes durante o
   dreno (e vidas abandonadas no corte, em 2B) deixam membros retidos em
   `population.members` que `_prune_terminated` nunca poda. A decisão tem
   de definir se há arquivo forçado no encerramento e se a consolidação
   para a herança acontece nesse arquivo.
2. **O parâmetro do teto (K ou N) é um parâmetro de experimento?** Se sim,
   onde vive (`ExperimentDuration`? `experiments.create`?) e qual o valor
   por omissão. Hoje `ExperimentDuration` só tem `mode/limit/
   completion_target` (`:35-105`) e não conhece dreno.
3. **O scheduler continua puro?** 2A e 2C exigem que o scheduler (ou o
   runner) saiba que está em dreno — uma bifurcação em `record_death`.
   2B pode viver só no runner (`_should_finish` com relógio), sem tocar no
   scheduler.

---

## 4. Interação entre a decisão 1 e a decisão 2

| | 2A congelar | 2B teto de ticks | 2C teto de nascimentos |
|---|---|---|---|
| **1A sucesso=morte c/ reposição** | O sucesso durante o dreno **não** enfileira (fila congelada) — o vencedor é arquivado sem filho se vencer no dreno; fora do dreno, repõe normalmente. Coerente, mas a regra "sucesso repõe" ganha uma exceção temporal que tem de ficar documentada. | O sucesso durante o dreno repõe normalmente até ao teto K; o filho pode nascer e morrer dentro do dreno. Simples; o teto corta o resto. | O sucesso durante o dreno consome uma das N reposições permitidas — sucessos e mortes competem pelo mesmo orçamento de nascimentos do dreno. |
| **1B arquiva sem reposição** | Sem interação na fila (o sucesso nunca enfileira); o dreno só é alimentado por mortes, que 2A bloqueia. Combinação mais simples. | Idem; o teto K só limita as reposições por morte. | Idem; o orçamento N só é gasto por mortes. |
| **1C vencedor vivo como pai** | O vencedor continua a ocupar `live_by_generation`; se for pai residente, os seus filhos nascem de pedidos de outras linhagens — a fila congelada não os impede, mas a paternidade cruzada continua por definir (§2, 1C). | Idem, com o teto a cortar a paternidade a meio. | Idem, com o orçamento N a limitar os filhos do vencedor. |
| **1D pai e sai (N filhos)** | Os N filhos do vencedor contam contra a fotografia? Se o sucesso ocorre antes do limite, os N pedidos entram na fotografia; se ocorre no dreno, 2A bloqueia-os — o vencedor sairia sem filhos. A ordem temporal decide tudo. | Os N filhos nascem se couberem em K ticks (N×5 de cadência). | Os N filhos consomem N do orçamento do dreno. |
| **1E conta p/ coorte, sem reposição** | Sem interação na fila; só na contagem da coorte (ver §5). | Idem. | Idem. |

**Leitura da tabela:** as decisões 1 e 2 interagem sobretudo **no dreno** —
o que acontece a um sucesso que ocorre depois do limite depende das duas
escolhas em conjunto, e nenhuma combinação das tabelas acima resolve o
problema do §5. Em particular: com 1A + qualquer variante de 2, um vencedor
no dreno é tratado de forma diferente de um vencedor fora do dreno; isto
tem de ser uma consequência aceite explicitamente, não descoberta depois.

---

## 5. Interação com a decisão da coorte — as decisões 1 e 2 sozinhas NÃO resolvem a coorte

Isto é o ponto central a não perder, e está provado na investigação da
coorte (`INVESTIGACAO-COORTE-TRAVADA-2026-12-11.md`, §4.1), aqui resumido
com as referências validadas neste documento:

- O predicado de fecho da coorte vive em `record_death` (`:246-252`): a
  coorte `g` só completa quando, **no instante de uma morte**,
  `live_by_generation[g] == 0` **e** não há pendentes de `g`.
- Invariante: em cada instante, `vivos(g) + pendentes(g) = pop`. No
  instante da verificação, a morte corrente já decrementou `vivos` mas a
  reposição ainda não foi enfileirada, por isso `vivos + pendentes =
  pop − 1`. A condição exige `vivos + pendentes = 0`, logo só é
  satisfazível se `pop = 1`. Reprodução: pop 2/3/5/30 → 0 gerações em
  3.000 ticks (scheduler puro) e 0 gerações em 1.500 ticks (runner real);
  pop 1 → 21 gerações em 3.000 ticks.
- **A decisão 1 muda o que conta como morte** (o sucesso passa a decrementar
  `live_by_generation` em 1A/1B/1D/1E). O invariante sobrevive: com o
  sucesso a contar como morte, a verificação continua a ver
  `pop − 1` no instante da morte/sucesso, e continua inalcançável para
  pop ≥ 2 com só mortes — agora também com sucessos.
- **A decisão 2 muda o comportamento após a duração ser atingida.** No
  modo (b) `GENERATIONS`, a duração só é atingida quando
  `len(completed_generations) ≥ limit` (`:439-440`) — isto é, quando as
  coortes fecham. Como as coortes nunca fecham com pop ≥ 2, a duração
  nunca é atingida, o dreno nunca começa, e **nenhuma variante da decisão
  2 alguma vez dispara** no modo (b). A decisão 2 só morde nos modos (a)
  e (c), onde a duração é um relógio ou um contador de sucessos.
- Por isso: **a correção da coorte exige uma decisão nova e separada sobre
  o que significa "coorte completa"** — as Opções 1–4 da investigação da
  coorte (§9): (1) fechar por mortes acumuladas; (2) congelar a coorte no
  início, reposições para a geração seguinte; (3) fechar por janela
  temporal; (4) abandonar o modo GENERATIONS temporal. A Opção 5 (contar o
  sucesso como morte) é a decisão 1 na forma direta e só faz sentido
  combinada com 1 ou 2.

**Ordem lógica das decisões:** a decisão da coorte tem de vir primeiro (ou
em conjunto), porque sem ela o modo (b) nunca chega ao dreno e a decisão 1
nunca é testada nesse modo; as decisões 1 e 2, por si sós, deixam o
experimento 12×12 com flags ligadas (35 gerações, seed 7) bloqueado
exatamente como hoje.

---

## 6. O que é implementável sem decisão

**Resposta curta: praticamente nada funcional.**

- **Implementável sem decisão:** observabilidade sem mudança de semântica —
  registar no `summary()`/logs, por corrida, o comprimento do dreno em
  ticks, o número de pendentes no instante do limite, o número de mortes
  durante o dreno e o número de sucessos congelados (vencedores que nunca
  foram podados). Isto mede o problema sem o alterar e não precisa de
  nenhuma das decisões. Também é implementável sem decisão escrever os
  testes que **consagram o comportamento atual** (dreno feliz, sucesso
  congelado) como regressão documentada — para que a futura correção os
  reescreva explicitamente em vez de os quebrar em silêncio.
- **Não implementável sem decisão:** qualquer mudança em `_observe_finished`
  (o que conta como morte), em `record_death` (enfileirar ou não), em
  `_should_finish` (quando encerrar), em `_prune_terminated` (podar ou não
  o vencedor) ou no destino do vencedor — cada uma destas linhas é a
  própria decisão 1 ou 2. Um "teto de segurança" (`max_ticks` em
  `TemporalLiveRun.advance`, hoje inexistente) também não é neutro: é a
  variante 2B com um K implícito, e teria de ser aprovado como tal.
- **Consequência prática:** não há um "primeiro passo sem decisão" que
  desbloqueie o re-run de 35 gerações. O desbloqueio exige as três
  decisões (coorte + 1 + 2), nesta ordem lógica: coorte primeiro.

---

## 7. Testes necessários para validar a futura correção

Os testes abaixo são por opção, para que a decisão escolhida chegue com a
sua validação definida. Nenhum foi escrito; nenhum teste existente foi
alterado.

### 7.1 Testes comuns (qualquer variante)

- **Dreno com morte durante o dreno** (a lacuna atual): modo
  `GLOBAL_STEPS`, pop 2–3, vidas curtas forçadas (política com
  `max_steps` pequeno), limite atingido com pendentes; afirmar que a
  corrida termina e medir o dreno. Hoje falharia por não-terminação (ou
  por dreno ilimitado) — é o teste que prova G2.
- **Dreno com sucesso durante o dreno**: um membro vence depois do limite;
  afirmar o comportamento escolhido (repõe / arquiva / conta) — hoje o
  vencedor fica congelado e a corrida só termina se a fila esvaziar por
  outra via.
- **Determinismo**: seed 7, mesmos limites, duas corridas → mesmos
  `completed`, `global_tick` final, `pending` final e `successful_count`.
- **Cadência preservada**: nascimentos do dreno continuam espaçados de
  `birth_interval` (5) ticks; nenhum nascimento aglomerado.
- **Não-regressão 2db+x**: nenhum caminho novo consulta o banco geral por
  tick e nenhuma fila de mensagens nova é criada (a correção vive no
  scheduler/runner, que já não tocam em bancos).
- **Não-regressão de segredo**: o vencedor consolidado/arquivado não faz
  a célula de B (nem a da porta, D3) viajar na herança; o filtro de
  segredo é exercitado no novo caminho de consolidação, se existir.

### 7.2 Testes por variante da decisão 1

| variante | teste-chave |
|---|---|
| 1A | sucesso agenda exatamente uma reposição do vencedor; o substituto tem o vencedor como pai (`parent_ids`, `transfer_inheritance`); `live_by_generation` liberta o lugar; o vencedor aparece em `archived_members` com `status == "success"` |
| 1B | sucesso não agenda reposição; `live_by_generation` liberta o lugar; população ativa = pop − nº de sucessos; linhagem sem descendente |
| 1C (C1) | vencedor continua em `active_members` após vencer e continua a avançar; definir e testar o seu comportamento pós-vitória (não existe hoje — o teste tem de ser escrito a partir da definição) |
| 1C (C2) | vencedor congelado mas elegível como pai: uma reposição de outra linhagem usa o seu genoma; afirmar linhagem e coorte do filho |
| 1D | sucesso gera exatamente N filhos e depois o vencedor é arquivado; com N>1, afirmar que `vivos + pendentes` pode exceder `pop` (invariante antigo quebrado por desenho) |
| 1E | sucesso decrementa o contador da coorte sem reposição nem eliminação; o vencedor continua em `population.members` com `status == "success"` |

### 7.3 Testes por variante da decisão 2

| variante | teste-chave |
|---|---|
| 2A | limite atingido com k pendentes + mortes durante o dreno → exatamente os k nascimentos fotografados nascem; nenhuma morte do dreno gera pedido novo; `global_tick` final ≤ tick do limite + k×5 + folga da cadência |
| 2B | dreno com mortes densas (vidas curtas) → a corrida termina em ≤ limite + K ticks mesmo com pendentes; afirmar que os pedidos restantes são descartados (e quantos) |
| 2C | dreno com mortes densas → no máximo N nascimentos após o limite; afirmar o contador e o término |
| 2D | limite atingido com pendentes → a corrida termina no limite; afirmar os pedidos descartados |

### 7.4 Testes de regressão a redecidir (não a ajustar em silêncio)

Estes testes consagram o comportamento atual e **mudarão de sentido** com
a correção — a decisão tem de os reescrever explicitamente:

- `tests/test_experiment_lifecycle.py:139`
  (`test_limite_de_geracoes_preserva_nascimento_pendente`) e `:206`
  (`test_limite_de_geracoes_aguarda_nascimento_pendente_antes_de_encerrar`):
  consagram o dreno sem teto. 2B/2D os contradizem; 2A/2C os preservam.
- `tests/test_experiment_lifecycle.py` (morte simultânea FIFO,
  `test_mortes_simultaneas_sao_fifo_e_nao_somem_quando_populacao_fica_vazia`;
  `test_morte_do_primeiro_nao_fecha_coorte_com_nascimentos_iniciais_pendentes`):
  consagram o predicado de coorte atual; qualquer opção de fecho de coorte
  (§5) os reescreve.
- `tests/test_onda2_g4_g5_g6_g7.py:231`
  (`test_g4_replacement_carries_genetic_generation_and_cohort`): afirma
  geração genética = pai + 1 e coorte do evento — qualquer variante que
  mude a paternidade (1C/1D com N>1) tem de o revisitar.

### 7.5 Teste de integração (após as três decisões)

Re-run do modo `GENERATIONS` com pop ≥ 2 (o caso que hoje nunca termina):
pop 2 e pop 30, `limit=2`, seed 7, fiação de produção
(`tests/test_onda2_g4_g5_g6_g7.py::_wired_temporal`): afirmar
`completed == True`, `completed_generations == [0, 1]` e término num número
finito de ticks. Sem a decisão da coorte (§5), este teste falha
independentemente das decisões 1 e 2 — é o teste que prova que as três
decisões são necessárias em conjunto.

---

## 8. Resumo das decisões pedidas

| # | pergunta | opções neste documento |
|---|---|---|
| 1 | O sucesso no modo temporal encerra a vida como a morte? O vencedor pode ser pai? | 1A sucesso=morte c/ reposição; 1B arquiva sem reposição; 1C pai e continua vivo (C1 ativo / C2 residente); 1D pai e sai (N filhos); 1E conta p/ coorte, sem reposição. Perguntas comuns: consolidação da herança do vencedor; vencedor conta para `live_by_generation`? |
| 2 | Teto do dreno — congelar a fila no limite ou teto de ticks de dreno? | 2A congelar (snapshot); 2B teto de ticks K; 2C teto de nascimentos N; 2D encerrar imediato. Perguntas comuns: destino dos mortos sem sucessor; K/N é parâmetro de experimento? |
| — | O que é "coorte completa"? (decisão nova, separada) | Opções 1–4 da investigação da coorte. **Sem ela, as decisões 1 e 2 sozinhas não resolvem a coorte nem desbloqueiam o re-run de 35 gerações.** |

**Estado do repositório ao entregar:** HEAD `ba314e41`, sem alterações de
código, testes ou regras; só este documento é novo (por commitar pelo
coordenador). Sondas em `/tmp` (efémeras).
