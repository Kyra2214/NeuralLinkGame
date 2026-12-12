# Reconciliação — Decisões 1, 2, 6 e 7 (2026-12-12)

**Branch:** `fix/chat-vivos-2026-12-10` · **HEAD:** `b1639a0e`
**Natureza: SOMENTE INVESTIGAÇÃO.** Nenhum código funcional, valor, teste
existente ou `REGRAS_DO_PROJETO.md` foi alterado; nenhuma alternativa foi
escolhida; sem commit/push/merge/PR. As recomendações são técnicas
(recomendar ≠ escolher).

**Dossiês reconciliados** (A = outra conversa, commit `38c8b438`;
B = última onda):

| Decisão | Dossiê A | Dossiê B |
|---|---|---|
| 1+2 | `DECISOES-1-2-G3-G2-2026-12-12.md` | `PROPOSTA-DECISOES-1-2-G2-G3-2026-12-11.md` (+ sondas `tests/test_decisoes1_2_dreno_sonda.py`) |
| 6 | `DECISAO-6-H-G5-G6-G7-2026-12-12.md` | `PROPOSTA-DECISAO-6-HG5-HG6-HG7-2026-12-11.md` |
| 7 | `DECISAO-7-D4-D9-D10-2026-12-12.md` | `DIAGNOSTICO-DECISAO-7-D4-D9-2026-12-11.md` |

Também lidos: `REGRAS_DO_PROJETO.md`, trechos de
`AUDITORIA-COMPLETA-2026-12-11.md` (não commitado, não tocado),
`INVESTIGACAO-COORTE-TRAVADA-2026-12-11.md` e
`DECISAO-COORTE-OPCOES-APROFUNDADAS-2026-12-11.md`. Cada afirmação
factual foi verificada no código real do HEAD e, quando numérica, nos
dados do experimento parado (só lidos). Sondas novas de caracterização:
`tests/test_decisoes1267_reconciliacao_sonda.py` — **9 passed**; junto
com as sondas existentes das decisões 1–2: **14 passed em 5,68 s**
(`TMPDIR=~/tmp-nlg PYTHONPATH=src`, venv `nlg-musa-venv`; o comando
pedido usa `python`, inexistente neste ambiente — usou-se o python do
venv do projeto).

**Veredito geral:** os dois dossiês **convergem no diagnóstico** das
quatro decisões — nenhum fato central é contradito pelo outro. As
divergências são de quatro tipos: (i) **rótulos de alternativas
incompatíveis** (a mesma letra significa coisas diferentes — risco
real de Alexandre aprovar uma letra pensando na outra); (ii) **ênfase
quantitativa** (dreno "nunca termina" vs. término probabilístico;
limiar 3→2 "7,9×" vs. "quase nada"); (iii) **omissões de um lado**
(A não trata 1B/1E nem o fallback +2 no score; B não trata o par
(contexto, ação) nem o destino arquivístico com o rigor de A em
alguns pontos — e vice-versa); (iv) **recomendação vs. neutralidade**
(A recomenda; B é deliberadamente neutro). Três afirmações foram
**refutadas ou corrigidas pelo código** (§5).

---

## 1. Decisão 1 — Sucesso temporal / vencedor pai (G3)

### (a) Comparação

| Conclusão anterior (dossiê A) | Conclusão atual (dossiê B) | Divergência | Evidência (arquivo/função/teste) | Situação | Impacto se a decisão for tomada incorretamente |
|---|---|---|---|---|---|
| Sucesso nunca chama `record_death`; vencedor congelado, ocupa `live_by_generation`, nunca pai, conhecimento trancado | Idem, ponto a ponto | Nenhuma | `experiment_lifecycle.py:_observe_finished` (só `dead/failure/timeout` enfileiram), `_prune_terminated` (docstring exclui `success`), `population.py:active_members` (só `running`); sonda `test_success_is_frozen_never_replaced_never_archived` | **Confirmado** | — |
| `_parent_by_lineage` já aponta para o vencedor; `breed_replacement` não verifica `status`; falta só o `BirthRequest` | Idem ("tudo o que falta é a chamada") | Nenhuma | `breeding.py:breed_replacement` (sem guarda de status; muta sempre); sonda B mede `_parent_by_lineage['1'] is vencedor` | **Confirmado** | Subestimar isto leva a desenhar mecanismo novo onde basta enfileirar |
| No clássico o vencedor é pai (elite exata + pool) | Idem (elite = 1 clone exato; demais mutados) | Nenhuma; B quantifica mutação do exemplo (8%) vs. coordenador (5%, σ=0,1 — confirmado em `mutation.py:MutationConfig`) | `evaluation.py:reevaluable_fitness_key`, `breeding.py:breed` | **Confirmado** | — |
| Filho do vencedor é mutado, nunca clone exato; elite temporal é sub-decisão | Idem, registado em 1A/1D e no ponto comum | Nenhuma | `breed_replacement` chama sempre `mutation.mutate`; `elite: False` no histórico | **Confirmado** | Aprovar "vencedor pai" esperando preservação exata do genoma entrega uma variante mutada |
| Alternativas: A1 sucesso=morte c/ reposição; A2 reposição em g+1; B pai sem morrer (filho extra); C professor (consolida sem filho); D manter | Alternativas: 1A sucesso=morte c/ reposição; 1B arquiva sem reposição; 1C pai e continua vivo (C1 ativo/C2 residente); 1D pai e sai (N filhos); 1E conta p/ coorte sem reposição | **Rótulos incompatíveis e conjuntos diferentes.** A1(A)=1A(B). B(A)≈1C(B) mas A define filho extra imediato e B mostra que o mecanismo de "quando nasce" não existe; C(A) professor não existe em B; 1B/1E(B) não existem em A; A2(A) reposição g+1 não é 1D(B) N filhos | Leitura comparada dos dois dossiês | **Conflitante (nomenclatura)** | Alexandre aprovar "opção B/C/D" sem dizer de qual dossiê executa a semântica errada — ex.: D(A)=manter, 1D(B)=pai e sai |
| Consolidação: conhecimento do vencedor nunca chega à herança; C exigiria caminho novo individual→herança | Idem, enquadrado na REGRAS §8.1 ("quando morre"); ponto comum a todas as variantes | Terminologia: **nenhum dos dois regista que, no temporal, nem a morte consolida num banco de herança** — a herança viaja pai→filho direto em `transfer_inheritance` no nascimento; o arquivo é registo leve. "Consolidar" em 1A = o filho receber, não um banco fixo receber | `breeding.py:325` (`transfer_inheritance`), `_prune_terminated` (arquivo leve), ausência de caminho individual→herança no temporal | **Confirmado com precisão** | Desenhar a decisão 1 à espera de uma consolidação em banco que o temporal não tem para ninguém, nem mortos |
| Recomenda A1; A2 só junto com coorte opção 2 | Neutro; 1A é a mais local, 1C sozinha não é correção de G3, 1E só combinada | Postura, não fato | — | **Confirmado (ambos)** | — |
| Sucesso mais provável com `route_planning` sempre ligado (2/510 no experimento parado) | Idem | Hipótese plausível, não medida (sem re-run com flags) | Dados: 2 vitórias/510 | **Inconclusivo** | Dimensionar urgência do G3 por uma taxa que ninguém mediu no regime novo |

### (b) Alternativas, riscos e efeitos (rótulos unificados desta reconciliação)

Usar sempre o rótulo com dossiê: **1A** sucesso=morte com reposição
(A1=1A); **1B** arquiva sem reposição (só B); **1C** pai e continua
vivo (B C1/C2; A-B filho extra); **1D** pai e sai, N filhos (só B;
N=1 ≡ 1A); **1E** conta para a coorte sem reposição (só B);
**1F** professor/consolidação sem filho (só A-C); **1G** manter
(A-D); variante **1A+g+1** reposição na geração seguinte (só A-A2).

- **1A:** população ativa constante, cadência de 5 ticks intacta,
  filho mutado herda mapa/habilidades validadas (com filtro de
  segredo — B alerta revalidar: o filho nasce sabendo B por
  re-semeadura coletiva validada, desenho existente, mas o caminho
  novo de herança do vencedor tem de ser exercitado contra o
  vazamento da célula de B/porta, REGRAS §4/§10.2). Não cria pressão
  seletiva pró-vitória entre linhagens (1:1, sem ranking no
  temporal). Risco: ficção "morrer por vencer" tem de ficar
  documentada como semântica.
- **1B:** resolve bloqueio de coorte, destrói o valor evolutivo da
  vitória; população encolhe 1 por sucesso (em `UNTIL_COMPLETION`
  torna os sucessos seguintes mais difíceis). Exige caminho novo
  (`record_completion`), porque `record_death` enfileira sempre.
- **1C:** a menos definida. C1 exige desenhar vida pós-vitória
  (episódio `won` não avança); C2 quebra "uma linhagem = um vivo" e
  **não resolve a coorte** (continua em `live_by_generation`). A
  variante A-B (filho extra) quebra `vivos+pendentes=pop` e exige
  teto de população. Sozinha, não é correção de G3.
- **1D:** N=1 é 1A com outro nome (reconhecer na decisão); N>1 é
  elitismo explícito, população cresce N−1 por vitória, cadência
  alarga para N×5 ticks, predicado de coorte tem de ser reescrito
  para população variável.
- **1E:** remendo de contagem; vencedor continua congelado e sem
  descendência. Só faz sentido combinada com fecho de coorte.
- **1F:** conhecimento viaja sem genoma; exige caminho novo de
  consolidação em vida (maior desvio da 2db+x) e não resolve a
  coorte nem o encolhimento em `GLOBAL_STEPS`.
- **1G:** coerente só se "vencer é sair da corrida" for a semântica
  desejada — e mesmo assim `GENERATIONS` precisa de outro fim.

**"Vencedor pode ser pai" é pergunta separável?** Como valor, sim —
e B formula-a como uma de três perguntas comuns (consolida? pode ser
pai? conta em `live_by_generation`?). Como implementação, não
totalmente: pai+fica (1C) exige mecanismo novo; pai+sai com
reposição (1A/1D) reutiliza o existente; não-pai (1B/1E/1F/1G)
exige decidir arquivo e consolidação na mesma decisão. A pergunta
separável de verdade é o trio de B; responder só "pode ser pai"
deixa coorte e herança por decidir.

### (c) Dependências e ordem

A decisão 1 **não resolve a coorte** em nenhuma variante (predicado
inalcançável com pop ≥ 2 — prova na investigação da coorte, §4.1;
ambos os dossiês concordam). 1A é necessária para um vencedor não
bloquear qualquer fecho futuro; a variante certa (1A vs. 1A+g+1 vs.
1E) depende da semântica de coorte escolhida (mortes acumuladas →
1A natural; congelar coorte → 1A+g+1/1E como complemento). Ordem:
**coorte primeiro ou em conjunto**, depois 1. Interação com a
decisão 2: sucesso durante o dreno é tratado diferente conforme o
par (1,2) — tabela completa em B §4; tem de ser consequência
aceite, não descoberta depois.

### (d) Causas confirmadas vs. hipóteses

Confirmado: mecanismo completo do congelamento; ausência de guarda
em `breed_replacement`; contraste com o clássico; filho mutado.
Hipótese: taxa de sucesso subir com rota/chat (sem medição);
custo de pickle por tick em `GLOBAL_STEPS` sem vivos (A, plausível,
não medido).

### (e) Testes necessários

Os de B §7.1–7.2 (sucesso agenda exatamente uma reposição com o
vencedor como pai; arquivo com `status=="success"`;
`live_by_generation` liberta; não-vazamento de B/porta no novo
caminho de herança; determinismo seed 7; cadência preservada) +
integração `GENERATIONS` pop 2 e 30 após as três decisões
(coorte+1+2). A sonda existente
`test_success_is_frozen_never_replaced_never_archived` consagra o
comportamento atual e terá de ser reescrita explicitamente.

### (f) Recomendação técnica

**1A (sucesso = morte para reposição e coorte, filho mutado como
hoje)**, decidida junto com a semântica de coorte; sub-decisão
explícita: filho mutado ou clone exato (elite temporal). É a
convergência dos dois dossiês (A recomenda; B mostra que é a única
local que reutiliza mecanismos e resolve o bloqueio por sucesso).
1C/1F não recomendadas como primeira escolha (mecanismo novo /
caminho novo de banco, sem resolver a coorte).

---

## 2. Decisão 2 — Teto do dreno (G2)

### (a) Comparação

| Conclusão anterior (dossiê A) | Conclusão atual (dossiê B) | Divergência | Evidência | Situação | Impacto se a decisão for tomada incorretamente |
|---|---|---|---|---|---|
| Dreno sem teto nem congelamento; cada morte no dreno enfileira; `run()` sem `max_ticks` sem garantia; produção sem teto | Idem | Nenhuma | `experiment_lifecycle.py:_should_finish/_observe_finished/step/run`; `live_run.py:TemporalLiveRun.advance` sem teto | **Confirmado** | — |
| "O dreno real não termina por construção; a fila nunca esvazia enquanto houver mortes" (+1.550 ticks, 10 mortes, pop 1) | Nuance: fila ≤ `pop` sempre; termina quando um limite de passo encontra fila vazia — evento probabilístico; vidas realistas pop 30: mediana 20, máx. 117 ticks; vidas curtas pop 30: nenhum terminou em 49.000 ticks | **Ênfase/precisão:** A descreve o pior caso (morte simultânea/estado estacionário) como o caso geral; B mede a distribuição. Sem garantia ≠ nunca termina | Sonda nova `test_dreno_reabastece_mas_fila_nunca_excede_pop_e_pode_esvaziar`; sondas dos dois dossiês | **Superado (formulação de A)** | Dimensionar o teto como se todo o dreno fosse infinito — ou, inverso, confiar no término típico e deixar o pior caso sem garantia em produção |
| Dreno congelado ≤ `pop×5` ticks (pop 30 → 150) | Idem (`n_pendentes×5`, n ≤ pop) | Nenhuma | `_reserve_slot` cadência fixa 5; sonda A | **Confirmado** | — |
| Teto de ticks D: abaixo de `pop×5` descarta por ordem de linhagem (pop 30, D=10 → 28/30 descartados); ≥ `pop×5` ≡ congelar | Teto K arbitrário, trunca a promessa de não truncar; teste feliz passa se K > 5 | Nenhuma substantiva; A quantifica o viés FIFO | Sonda A (pior caso morte simultânea) | **Confirmado** | Escolher K pequeno sem saber que o corte é por linhagem, não por mérito |
| Alternativas: A congelar; B teto de ticks; C dreno por vidas (esperar vidas drenadas); D manter | Alternativas: 2A congelar; 2B teto de ticks K; 2C teto de nascimentos N; 2D encerrar imediato | **Rótulos incompatíveis:** C(A)=esperar vidas ≠ 2C(B)=teto de nascimentos; D(A)=manter ≠ 2D(B)=encerrar imediato. B não tem "manter" nem "dreno por vidas"; A não tem teto de nascimentos nem encerrar imediato | Leitura comparada | **Conflitante (nomenclatura)** | Aprovar "2C" ou "2D" sem dossiê executa o oposto do pretendido |
| Semântica atual: dreno é só nascimentos; run termina com recém-nascido vivo, vidas drenadas abandonadas a meio | 2A/2C afirmam "nascidos do dreno vivem vidas completas; nenhuma vida é cortada a meio" | **B está errado neste ponto:** `_should_finish` só exige fila vazia; ao nascer o último pendente o run termina e os vivos são abandonados. Só a variante C(A) muda isso | `_should_finish`; teste `test_limite_de_geracoes_aguarda_nascimento_pendente_antes_de_encerrar` (termina no tick 5 com o nascido vivo) | **Refutado (afirmação de B)** | Escolher congelar esperando medir a geração drenada com vidas completas — os dados virão truncados sem aviso |
| Mortos do dreno "já estão arquivados e o conhecimento já viajou" (recomendação A) | Mortos sem sucessor ficam retidos em `population.members`, nunca podados/arquivados; destino a definir em qualquer variante | **A está errado:** `_prune_terminated` só poda quando `_parent_by_lineage` já aponta para outro; sem sucessor, o morto fica retido para sempre e fora de `archived_members` | `_prune_terminated` (condição de poda) | **Refutado (afirmação de A)** | Congelar sem definir arquivo forçado/consolidação no encerramento deixa população parcial sem critério no manifesto/checkpoint |
| Agravante "substituto vive até 10.000 ticks" (auditoria) | Desatualizado: G1 copia `life_policy` do pai; teto é `max_steps` da política (padrão 1.000; experimento 550) | B corrige a auditoria; A usa 550 sem distinguir padrão vs. configuração | `breeding.py:breed_replacement` (P-G1), `lifecycle.py:IndividualLifePolicy` (`max_steps=1_000`), `key_door_teleport_12x12.py:MAX_STEPS_PER_EPISODE=550` | **Confirmado (correção de B)** | Sobrestimar o pior caso do dreno por 10× |
| 2D encerrar imediato — (ausente em A) | Contradiz a intenção documentada e o teste existente | Qual teste: `test_limite_de_geracoes_aguarda_nascimento_pendente_antes_de_encerrar` (`tests/test_experiment_lifecycle.py:206`) e, ao nível do scheduler, `test_limite_de_geracoes_preserva_nascimento_pendente` (`:139`); comentário em `_should_finish` ("não pode truncar nascimentos já enfileirados") | Código + testes citados | **Confirmado** | Encerrar imediato sem revogar explicitamente teste e intenção enviesa métricas "por geração" no limite |

### (b) Alternativas, riscos e efeitos (rótulos unificados)

**2A** congelar a fila (snapshot no limite); **2B** teto de ticks K;
**2C** teto de nascimentos N (só B; N=0 ≡ 2A, N=∞ ≡ atual; "um por
linhagem" vs. "N global" são decisões diferentes); **2D** encerrar
imediato (só B); **2E** dreno por vidas (só A-C; muda o significado
de terminar; custo ~`pop×5` + uma vida, ~300–700 ticks pop 30);
**2F** manter (só A-D; término depende de `max_ticks` externo/kill).

Destino dos mortos sem sucessor, por alternativa: em **todas**
(2A–2D) há mortos do dreno sem sucessor retidos e não arquivados —
a decisão tem de definir arquivo forçado no encerramento e se há
consolidação nesse arquivo; em 2B somam-se vivos abandonados no
corte e pedidos descartados; em 2D, todos os pendentes são
descartados e os seus pais ficam sem sucessor nem arquivo; em 2E o
problema encolhe (vidas terminam) mas não desaparece para quem
morre depois do último nascimento fotografado. Parâmetro K/N: onde
vive (`ExperimentDuration` hoje só tem `mode/limit/completion_target`)
e valor padrão são parte da decisão. 2A/2C exigem que scheduler ou
runner conheçam o estado de dreno (bifurcação em `record_death`);
2B pode viver só no runner.

### (c) Dependências e ordem

A decisão 2 **não resolve a coorte** e, em `GENERATIONS`, nem sequer
dispara enquanto a coorte não fechar (duração nunca atingida) —
ambos concordam. Só morde em `GLOBAL_STEPS`/`UNTIL_COMPLETION`
hoje. Ordem: coorte → 1 → 2 (ou as três em conjunto); 2E, se
desejado, decidir em separado depois de 2A, porque muda a semântica
de fim também para o fecho de coorte.

### (d) Causas confirmadas vs. hipóteses

Confirmado: ausência de congelamento/teto; reabastecimento por
morte; fila ≤ pop; custo do congelado; semântica "só nascimentos";
retenção de mortos sem sucessor. Hipótese: distribuição real do
dreno no 12×12 com flags (sondas são de scheduler, vidas uniformes,
sem sucessos — mecânica, não previsão).

### (e) Testes necessários

B §7.1/7.3: dreno com morte durante o dreno (a lacuna atual — hoje
só há o caso feliz pop 1); sucesso durante o dreno; cadência
preservada; determinismo; por variante (2A: exatamente os k
fotografados nascem; 2B: termina ≤ limite+K com descartados
contados; 2C: ≤ N nascimentos; 2D: termina no limite). Testes a
redecidir explicitamente: os dois de dreno citados acima (2B com
K<5 e 2D contradizem-nos; 2A/2C preservam-nos).

### (f) Recomendação técnica

**2A congelar a fila** — convergência dos dois dossiês: custo
medido ≤ `pop×5`, sem parâmetro novo, sem viés por linhagem,
término garantido, preserva a intenção documentada e o teste
existente. Condições que nenhum dos dois pode deixar implícitas:
definir o destino dos mortos sem sucessor (arquivo/consolidação no
encerramento) e declarar que as vidas drenadas continuam truncadas
(salvo decisão separada 2E).

---

## 3. Decisão 6 — Habilidades (H-G5/H-G6/H-G7)

### (a) Comparação

| Conclusão anterior (dossiê A) | Conclusão atual (dossiê B) | Divergência | Evidência | Situação | Impacto se a decisão for tomada incorretamente |
|---|---|---|---|---|---|
| 15 validadas em 15.339 linhas (0,098%); 0,03/vida; 15/15 com 1 contribuidor | Idem, recomputado independentemente | Nenhuma — recontado nesta reconciliação: 15.339, 15 validadas, `success_count` 15.221/103/15, 11 contribuidores | Bancos do experimento parado (540 `*.sqlite3`, só lidos) | **Confirmado** | — |
| Base de contexto é 32 entradas (D5.4), não 24; sondas a 32: 0/300 validadas (σ=0,05 e 0,15) | Idem; precisa que 24 era correto para o HEAD do experimento e a sonda da Onda 2 documenta o mundo antigo | Nenhuma substantiva; A diz que D5.4 já estava no HEAD da Onda 2 (sonda desatualizada), B enquadra 24=experimento/32=atual. Ambos: calibrar opções com números de 24 é inválido | `sensors.py:default_agent_sensors` (4+16+1+1+10); sonda nova `test_base_de_contexto_atual_tem_32_entradas` | **Confirmado** | Fixar limiar/bins com a geometria de 24 entradas subdimensiona a irrepetibilidade real |
| Gargalo é o **par** (contexto, ação): ação com jitter σ=0,05 zera tudo mesmo com contexto inteiro; ignorar a ação daria 284 contextos ≥3 em 147 vidas vs. 15 reais; 8.127 `action_json` distintos | Regista que a ação tem de ser idêntica (2 casas), mas as opções A/B afrouxam só o contexto | **Omissão de B / achado de A:** afrouxar só o contexto deixa metade da identidade intacta | `learning_memory.py:record_outcome` (chave `(context_hash, action_json)`); sonda nova `test_acao_e_metade_da_identidade`; recontagem: 8.633 contextos, 8.127 ações distintas | **Confirmado (A); B incompleto** | Implementar similaridade/bins de contexto e o canal continuar morto — concluir erradamente que "habilidade não funciona" |
| Não existe sinal de "uso" de herdada; C bloqueada por instrumento inexistente | Idem (grep zero) + **`query()` usa a mesma identidade exata**: herdada só é sugerida no contexto byte-idêntico; C depende de afrouxar a identidade primeiro (ou C2 sem sensor) | Complementares: A foca o sinal de uso, B o estrangulamento da sugestão. Ambos necessários | `learning_memory.py:query` (`WHERE context_hash=?`; herdadas filtradas por `context_hash` exato); sonda nova `test_query_usa_identidade_exata_e_herdada_nao_conta` | **Confirmado (ambos)** | Decidir C sem A/B (e sem ação) cria um contador que fica em zero |
| `validated_skill_count` não conta herdadas; herdada vale 0 na 4.ª posição da chave | Idem, cadeia completa | Nenhuma | `learning_memory.py:validated_skill_count/inherit_validated_skills`, `evaluation.py:validated_skills_count/reevaluable_fitness_key` | **Confirmado** | — |
| C sem uso contradiz REGRAS §4 em letra | C3 (crédito fixo) viola a regra da Fase B; C1/C2 com mitigações | Mesma conclusão; a regra exata: **REGRAS §4 (herança)** — "o herdado distingue-se do observado diretamente e não vira experiência pessoal nem competência própria do herdeiro" — reforçada pela **regra 4 da tabela** (`scoring_table.py`: "Tentativa ≠ competência comprovada") e pelos docstrings de `validated_skill_count`/`inherit_validated_skills` | REGRAS §4; `scoring_table.py` regras 1–10 | **Confirmado** | C3 premia herança parada, inverte a hierarquia próprio>herdado e exige mudança de regra, não só de código |
| D (3→2) "destrava quase nada; o par não se repete" | D: 103 linhas com 2 sucessos validariam, 15→118 (0,098%→0,77%, ~7,9×), mas continua <1% | **Ênfase:** mesmos números, leituras opostas. Retroativamente é 7,9×; prospectivamente, com identidade exata, chegar a 2 já é raro (0,67% das linhas) | Recontagem `success_count` | **Confirmado (números); divergência de enquadramento** | Vender D como destrave (não é) ou descartá-la como zero (é o maior ganho barato, com risco médio-alto de falso-positivo, que multiplica se combinada com A/B) |
| Similaridade: vizinho mais próximo mediana 0,664 (σ=0,15) / 0,221 (σ=0,05); limiar ~0,7 fundiria contextos distintos | Distância mesmo-contexto mediana 1,04/0,35 (24 entradas); nenhum limiar separa a σ=0,15; τ só calibrável em trajetórias reais | **Métricas incomparáveis** (vizinho entre 300 amostras a 32 entradas vs. par mesmo-contexto a 24). Conclusão comum: viabilidade depende do ruído real, não medido | Sondas dos dossiês | **Inconclusivo (limiar)** | Fixar τ a partir de sonda sintética escolhe o falso-positivo às cegas |
| Bins inteiros a 32 entradas: 15 validadas/300 a σ=0,05, 0 a σ=0,15; reduzido 8→11, 4→32 (σ=0,05) | Bins a 24: 39 validadas (inteiro), 20 (bin 0,5), 0 a σ=0,15; reduzido σ=0,15: 4 entradas→4–5, 8→0 | Consistentes em direção (32 rende menos que 24; σ=0,15 mata quase tudo); σ diferentes impedem comparação direta de "reduzido" | Sondas dos dossiês | **Confirmado (direção)** | — |
| H-G6: sem aresta, sem encadeamento, 182 usos 0 aproveitados, link nasce conhecido em 450/510, BFS via pads 22 vs. 12 direto | Idem, BFS via pads **21** vs. 12; 0 pontos | **21 vs. 22 é convenção:** 14 (A→pad A) + 7 (pad B→chave) = 21 células; 22 só contando o salto como 1 passo (o custo da aresta, que é decisão de valor). Ganho na cadeia ótima: zero nos dois | `route_planning.py` (sem parâmetro de teleporte; prioridade goal/door/key); sonda nova `test_teleporte_sem_aresta_e_distancias_do_mapa`; dados: 182 usos, 450/510 | **Confirmado (com convenção declarada)** | Prometer que a aresta sobe a taxa de B neste mapa — não sobe; o ganho é nos desvios |
| H-G6: teleporte dá 0 pontos | Idem em B6; **mas B7 prova +2 no score via fallback** | **A6 e B6 omitem o fallback:** sem valor oficial nem claim, mas o score paga +2 ao primeiro descobridor do link (ver decisão 7) | `scoring.py:_discovery_delta`; sonda nova D10.1 | **Refutado em parte ("0 pontos")** | Decidir pontos de teleporte (H-G6.C) sem saber que já há +2 efetivo fora da tabela |
| H-G7: 99,94% do contado é `known` (67.248/67.290 eventos); top-10 por descobertas têm 0 novas; sob "só new" 492/510 empatam a 0, maior grupo empatado 74, ranking inverte | Corrige a base: fitness deduplica por identidade — média 14,1, total 7.175 vs. 42 novas = **99,4%** do termo; 492/510 com 0 novas e termo >0 | **Base de eventos exagera:** re-entrar 10× na mesma célula são 10 eventos, 1 identidade. A usa eventos no título e identidades na análise de colapso; B separa as bases | `evaluation.py:individual_discovery_count` (conjunto de identidades); sonda nova `test_fitness_deduplica_por_identidade`; recontagem: 42/67.248, `visited_cells` total 7.175 | **Superado (base de A)** | Dimensionar H-G7.A pelo número de eventos sobrestima o termo e esconde que a posição 6 (células distintas) continua a premiar re-caminhar |
| Opções A–E (similaridade/bins, reduzido, herdada em uso, 3→2, manter) + H-G6 A–D + H-G7 A–D; recomenda B+ação discretizada, H-G6.A, H-G7.B (preferir D a A) | Opções A–G (inclui F combinação sequenciada e G classe de situação) + C1/C2/C3 + H-G6/H-G7; neutro | Conjuntos sobrepostos mas não idênticos: G (classe explicável) e F (sequenciar) só em B; ação discretizada só em A | — | **Conflitante (cobertura)** | Decidir sem ver a opção G nem a exigência do par (contexto+ação) |

### (b) Alternativas, riscos e efeitos quantificados

Identidade: **A** similaridade (τ; busca por vizinho sobre o banco
individual — compatível com 2db+x se não consultar o coletivo por
tick; exige armazenar vetor/projeção/LSH = nova superfície de
segredo, revisão obrigatória; hash opaco atual não permite
migração — vetores não são guardados, mudar identidade órfã as
15.339 linhas); **A1** bins grosseiros (hash exato, sem vetor;
15/300 a σ=0,05 e 32 entradas, 0 a σ=0,15); **B** contexto
reduzido/subconjunto (tem de ser muito pequeno, 2–5 features;
colisão por desenho, risco alto); **G** classe de situação
projetada (explicável; mesmo risco de colisão; classe não pode
codificar direção/distância a B). **Todas exigem o par com a ação**
(tolerância/discretização da ação) — dois limiares, não um — e a
mesma identidade em `record_outcome` e `query`, senão o que valida
não é sugerido. **D** limiar 3→2: 15→118 retroativo, risco
médio-alto, multiplica com A/B. **E** manter: canal morto,
retenção só por pesos com mutação 5%/σ=0,1 sem pressão protetora.

Herdada em uso: **C1** seguir sugestão exibida (exige A/B+ação;
falso-positivo por coincidência em espaço de ação 2D — mitigar com
tolerância apertada + consequência positiva); **C2** reproduzir o
par com sucesso sem sensor (mais robusto; exige maquinaria de
similaridade e estado novo por vida); **C3** crédito fixo —
**viola REGRAS §4 + regra 4 da tabela**, risco máximo, só por
completude. Crédito parcial vs. total é sub-decisão (total apaga
"aprendeu" vs. "recebeu e usou" na 4.ª posição). Nota de A: o uso
demonstrado já converge para habilidade própria pelo mecanismo
existente (3 sucessos do filho no mesmo par validam como própria);
o que C credita são os primeiros 1–2 usos.

H-G6: **A** aresta no grafo (custo do salto = decisão de valor,
ex. 1 tick; bidirecional; encadeamento natural no BFS ponderado;
guarda a declarar para pad adjacente à sala de B em mapas futuros —
conflito tipo D3; sem fuga nova neste mapa, pads já são marcos
validados e rota para B só existe pós-validação); **B** contexto
que sobrevive ao salto (dependência total da identidade H-G5);
**C** pontos por uso (bloqueada pela REGRAS §3.1/regra 10 sem valor
oficial — e já há +2 de fallback a resolver na decisão 7; premiar
uso sem aresta premia acidente: 182 usos são deslocamento
acidental, as 2 chegadas a B teleportaram para longe);
**D** manter (450/510 nascem sabendo o link e o planejador não pode
propor o pad).

H-G7: **A** só globalmente novas (alinha com REGRAS §3.2; colapsa
o gradiente: 492/510 a 0, desempate cai para células
distintas/sobrevivência, ranking inverte — mudança de regime);
**B** só novas para o indivíduo (preserva gradiente, fiel à REGRAS
§4; exige canalizar `individual_cell_was_unknown`, que já existe
por tick mas só alimenta aprendizagem, ou snapshot de nascimento —
instrumento novo); **C** descontar herdadas ao nascer (equivalente
prático, mesma marcação de origem em falta); **D** manter (coerente
com §4 e com o docstring deliberado da Fase B, incoerente com §3.2
e com D9). Posição 6 da chave (células distintas) fica fora do
H-G7 auditado — pergunta separada se Alexandre quiser "só o que não
conhecia" em toda a chave.

### (c) Dependências e ordem

Dentro da 6: **identidade (contexto+ação) antes de C** e antes de
H-G6.B; H-G6.A independente para planejamento, dependente para
aprendizagem do uso; H-G6.C bloqueada pela decisão 7 (tabela/
fallback). Entre decisões: **7 antes/junto da 6** (ambos reforçam):
vida média 157 vs. cadeia 220–335 torna o efeito da 6 invisível na
métrica de missão até a 7 abrir a vida; e **H-G7 deve ser decidida
junto com D9** (mesmo re-caminhar premiado no fitness e punido na
pressão — decidir um lado só pode duplicar castigo ou prémio).
Validação empírica de qualquer opção depende ainda de coorte+1+2
(re-run temporal pop ≥ 2 não termina hoje).

### (d) Causas confirmadas vs. hipóteses

Confirmado: identidade exata nos dois lados (formação e sugestão);
par (contexto, ação); 32 entradas; herdada invisível à seleção;
sem sinal de uso; teleporte sem aresta/alvo/encadeamento; fitness
conta `known` deduplicado. Hipóteses/não medido: nível real de
ruído sensorial em episódio (σ é bracketing sintético — a variação
real é movimento sistemático, não jitter iid); taxa de disparo da
sugestão herdada em vida real; efeito causal de qualquer opção na
taxa de B (sem re-run possível).

### (e) Testes necessários

B §6 (T-0/T-1 base a 32 entradas; T-A1 formação com jitter, T-A2
controle de sorte na fronteira δ=0,3×4, T-A3 calibragem τ em
trajetórias reais, T-A4 custo O(N), T-A5 segredo do vetor
armazenado; T-B1–B3 colisão/sensibilidade; T-C1 uso observável,
T-C2 uso por acaso não conta, T-C3 herança parada não conta —
manter como guarda contra C3, T-C4 ordenação na chave; T-D1;
T-6A1 rota propõe pad em mapa onde encurta, T-6A2 sem vazamento,
T-6A3 custo, T-6A4 usos que encurtaram > 0; T-7A1–A4 contagem,
re-caminhar soma 0, não-colapso, coerência H-G7/D9) **mais** o que
A acrescenta: testes do par (ação discretizada forma e sugere;
ação distinta não valida — sonda nova já caracteriza o atual) e
medição prévia do ruído real antes de fixar τ/bins. Testes de
medição da Onda 2 (`test_medicao_fase3_onda2.py`) terão de ser
atualizados para o comportamento novo, como o próprio ficheiro
exige; a base de 24 entradas deles documenta o mundo antigo.

### (f) Recomendação técnica

Não decidir identidade sem a ação nem sem medir o ruído real;
sequenciar (identidade → medir formação em re-run curto → C com
sinal de uso construído), como B-F propõe e A reforça. **H-G6.A
(aresta, custo 1) é o melhor custo/benefício da decisão 6** — dado
já validado, sem fuga nova, sem tocar bancos/interface — sem
prometer subida de B neste mapa. **H-G7.B** é a mais coerente com
a REGRAS §4; se o instrumento for inaceitável, **preferir manter
(D) a H-G7.A**, que troca um sinal diluído por um sinal quase
sempre zero. C3 fora, salvo mudança explícita de regra.

---

## 4. Decisão 7 — Pontos e pressão (D4/D9/D10.1)

Somente diagnóstico e opções; nenhum valor foi mudado por nenhum
dos dossiês nem por esta reconciliação.

### (a) Comparação

| Conclusão anterior (dossiê A) | Conclusão atual (dossiê B) | Divergência | Evidência | Situação | Impacto se a decisão for tomada incorretamente |
|---|---|---|---|---|---|
| 505/510 por piso, 0 por `max_steps`, vida média 157,4, cadeia 220 ótimo / 325–335 realista, gens 13–16: 120/120 sabem chave e B, 1 chave em 120 vidas | Idem (corrige "508" da auditoria; 75,1% antes do tick 220; receita +377 = +0,74/vida, zero nas gens tardias) | Nenhuma — recontado nesta reconciliação (505/3/2; média 157,4; 383 < 220; 120/120; 1 chave) | `results-individuals.jsonl` (510 linhas) | **Confirmado** | — |
| "Achado novo: a inatividade −50, não a pressão, é o golpe que mais mata" (247/505 antes do tick 150; 234 com score exatamente −50) | Já era a conclusão central de B: ≥80,4% das mortes por piso exigem a inatividade (406/505 antes do tick 250; pressão sozinha não mata antes de 250) | **Novidade de A é enquadramento, não fato:** B já quantificava por bounds; A acrescenta a assinatura −50 exata. Os números são os mesmos | Recontagem: 247 < 150, 406 < 250; `exploration.py` (graça 100 + limiar 50); sonda nova de pressão | **Confirmado; "novo" superado** | Tratar como descoberta nova pode fazer ignorar os bounds e limites que B já tinha registado (atribuição exata exige M1) |
| Melhor score por geração: correção — gen 16 −1 e gen 8 −12 são falhas, não piso; vencedores −20/−21 | "Nunca acima de −20" com nota confusa sobre gen 16 −1 | A corrige B; recontagem confirma A | Dados (top scores: −1 falha, −12 falha, −20/−21 vitórias) | **Confirmado (correção de A)** | Usar −1 como evidência de vida longa saudável seria artefacto de falha |
| D9: `valid_exploration` False em células conhecidas; dívida adiada nunca perdoada; −40 em 140 ticks de rota conhecida; relógio isolado −90 | Idem, mecanismo completo + `record_green` só por célula espacial nova/validada globalmente | Nenhuma; sonda nova mede a dívida de forma ainda mais crua: válido até 200 → tick 201 cobra −20 de uma vez, total −30 até 250 | `episode.py:valid_exploration`, `individual_planning.py:produced_information` (só 3 eventos), `exploration.py:advance/record_green`; sonda nova | **Confirmado** | — |
| D10.1: `spatial-cell` +1 oficial e efetivo; fallback +2 "só para o que não tem tipo", sem claim; fallback pode ficar como está | +1 oficial/efetivo **e fallback paga +2 no score a tipos sem valor oficial** (`teleporter-link`, qualquer tipo desconhecido), divergindo da REGRAS §3.1/regra 10; impacto neste experimento ≤ +2 (1 link) | **Omissão material de A:** dizer "só sem tipo" sem nomear que `teleporter-link` é exatamente esse caso esconde a divergência. Confirmado no código nesta reconciliação | `scoring_table.py:OFFICIAL_DISCOVERY_REWARDS/reward_for_discovery` (`teleporter-link` → `None`), `scoring.py:ScorePolicy.new_discovery=2/_discovery_delta`; sonda nova `test_d10_1_...` (+1/+2/+2) | **Confirmado (B); A incompleto** | Confirmar "+1" e fechar D10.1 deixando o fallback a inventar +2 para cada tipo futuro — a regra 10 continua violada em desenho |
| Opções D4: A piso −60, A2 piso −100, B abrandar pressão, B2 reformar inatividade, C renda, D teto, E gradiente; D9: A–F; D10.1: (a)/(b) | Opções **A–I** numa tabela única (A piso −60, B piso −100, C pressão, D `valid_exploration`, E renda +2, F teto, G inatividade, H gradiente, I manter) | **Rótulos incompatíveis:** B(B)=piso −100 ≠ B(A)=pressão; G(B)=inatividade = B2(A); D(B)=valid_exploration ≠ D(A)=teto; I(B)=manter ≈ F(A) só na D9 | Leitura comparada | **Conflitante (nomenclatura)** | Aprovar "opção B/D/G" sem dossiê muda o botão errado (piso vs. pressão vs. teto) |
| Piso −100 "salva o abridor gen 16" (teria os ~20–30 ticks até B) | B: 2, talvez 3 — caso único e fraco: ele vagou 30 ticks após abrir a porta sem chegar a B; chegada condicional | **A afirma o que B regista como condicional.** Sobreviver ao tick 278 é certo; chegar a B não | Dados do coletor gen 16 (chave 165, porta 248, morte 278, −61) | **Inconclusivo (efeito em B)** | Justificar piso −100 por um B que o dataset não prova |
| Aritmética piso/pressão: verde no tick 100, piso −100 → máx. −80 em 550 | Pressão pura sem verde: −90 em 550 (9 cobranças); piso −100 não morre por pressão | Número de A está 10 abaixo: com referência 100 as cobranças caem em 150…550 = 9 × −10 = −90 (conclusão "não morre" mantém-se) | `exploration.py:advance`; sonda nova (150/200/250) | **Corrigido (número de A)** | Margem de orçamento sobrestimada em 10 pontos nas contas da perna pós-chave |
| Recomenda combinação piso −60 + inatividade −20 (+ D9-A), conta fecha (S > −20) | Neutro; G é maior efeito potencial e maior incerteza; exige M1/M6 antes de escolher; nenhuma opção isolada garante B | Postura e limiar de evidência: A recomenda com aritmética de bounds; B pede medição de atribuição primeiro | — | **Confirmado (ambos, nos seus termos)** | Afrouxar os dois botões que matam ao mesmo tempo sem saber a 2.ª parada pode deixar "parados" viverem até ao teto e apagar o sinal de sobrevivência |

### (b) Opções A–I (rótulos de B) com efeitos previstos

Base: bounds sobre 510 vidas + simulação do relógio com classes
reais. Certo = ticks de vida; condicional = conversão em
chaves/B (nenhuma opção isolada a garante).

| Opção (B) | Equivalente em A | Efeito previsto | Risco |
|---|---|---|---|
| A. Piso −30→−60 | D4-A | Pressão pura: morte 250→400; 341/505 mortes tinham score em (−60,−30], vida extra ≤ ~50 ticks (mediana ~25); B continua 2; não salva gen 16 (−61) | Afrouxa critério de morte; ganho pequeno |
| B. Piso −30→−100 | D4-A2 | Pressão pura não mata em 550 (−90); 505/505 sobreviveriam ao tick registado; 2.ª inatividade mata; B 2, talvez 3 (fraco) | Piso deixa de filtrar; vagueantes até ao teto; mais computação/geração |
| C. Abrandar pressão (−5, intervalo 100, ou graça 200) | D4-B | Morte por pressão pura 350–400 conforme variante; só afeta as 99 mortes (19,6%) compatíveis com pressão pura; B continua 2 | Tira estímulo a novidade que, em mapa coberto, já é ineficaz |
| D. Redefinir `valid_exploration` (progresso p/ marco/rota; variantes `known`/1.ª entrada pessoal) | D9-A (+B/C/D/E) | Travessia conhecida deixa de custar −20 na perna pós-chave; pressão nas gens tardias → ~0; mesmo assim coletores mortos só por pressão não chegam à porta; B continua 2 | Definir "progresso" sem distância a B; variante `known` esvazia o relógio; isenção por rota ativa isenta errância |
| E. Renda célula +1→+2 (tabela + REGRAS §3.1) | D10.1(b)/D4-C | Dobra renda inicial; efeito zero nas gens 13–16 (0 novas); atrasa piso ≤ 1 cobrança para poucos; B continua 2 | Farm de novidade atenuado por seleção missão-primeiro; não toca no custo que mata |
| F. Teto `max_steps` 550→maior | D4-D | Zero sozinho (0 mortes por teto, máx. 335); só combinado | Falsa solução isolada |
| G. Inatividade −50→menor (ex. −20) ou janela 10→20 | D4-B2 | Único botão que toca os ≥80,4%: uma parada deixa de matar sozinha; efeito em B **não mensurável** neste dataset (sem timing da 2.ª parada) | Enfraquece o principal sinal de morte; parados persistem; empurrar porta sem chave é indistinguível de parado e não há sensor para isentar |
| H. Gradiente de missão na seleção (perto da porta com chave) | D4-E | Zero em vida/ticks; cria pressão seletiva onde há degrau (9 chaves, 3 portas); só mensurável por re-run | Desenho de avaliação, não valor; "perto da porta" não pode ser distância a B (REGRAS §4) |
| I. Manter | D9-F (parcial) | B ~0,4% (2/510), chaves ~1,8% (9/510); seleção sem material | Aceita cadeia quase impossível nas condições atuais |

Combinações: A/B + D fecha o gap pelos dois lados (vida +
não punir trajeto) com ganho em B condicional; B + G é a maior
vida extra e o maior afrouxamento simultâneo; E não muda
combinação nenhuma nas gens tardias; F só dentro de combinação.
E mesmo com vida resolvida, o portador da chave não tem rota até
a porta (D3/decisão 4): 6/9 coletores nunca visitaram célula de
aproximação da porta.

Os três "−30" não confundir ao decidir: `ScorePolicy.repeated_cell`
(legado inalcançável, `scoring.py`), `minimum_score=-30` (o piso
que mata, `lifecycle.py` — é este o botão), REGRAS §2.1 (suspensa,
nunca aplicada). A decisão deve nomear `minimum_score`.

### (c) Dependências e ordem

D10.1 primeiro (confirmação barata — mas incluindo a decisão
sobre o fallback: manter/zerar/restringir, que A omite e B exige);
depois D9-D junto com H-G7 (decisão 6); depois D4 (A/B/C/G) — os
valores determinam se a cadeia é possível, e sem vida a decisão 6
não se traduz em B. A decisão 7 não destrava formação de
habilidades (gargalo é identidade) nem a coorte (vidas longas só
mudam o ritmo; `GENERATIONS` continua sem fechar). Compatível com
2db+x (computação local por tick; D9-A/B usa `_current_route()`
já calculado) e depende de `route_planning` sempre ligado para o
sinal de rota existir.

### (d) Causas confirmadas vs. hipóteses

Confirmado: decomposição por bounds (pressão impossível antes de
150, insuficiente antes de 250 mesmo com sangria −1 e receita
máxima sem B); dívida adiada; fallback +2; receita ~0 nas gens
tardias; teto irrelevante. Hipóteses/limites: atribuição exata
inatividade×pressão por indivíduo (sem log por tick); conversão
de vida extra em chegada (comportamento não medido — gen 16
vagou); efeito de G (2.ª parada desconhecida) e de H (seleção);
números valem para este mapa/seed/população.

### (e) Testes e medições necessários

O que falta medir para o efeito em B ser mensurável (B §7.2,
endossado): **M1 log de eventos de score por tick e por indivíduo**
(qual cobrança matou quem, tick e score pré/pós) — transforma o
bound ≥80,4% em contagem exata e diz quantas mortes cada botão
move; **M2** re-run de variável única por opção (nunca várias
juntas no primeiro); **M3** adesão à rota após a chave (vida extra
vira chegada?); **M4** teste unitário do fallback +2 (a sonda nova
desta reconciliação já o caracteriza — falta a decisão sobre ele);
**M5** sonda de `valid_exploration` por variante antes de
implementar D; **M6** medição da 2.ª parada antes de escolher G;
**M7** suíte completa pós-decisão, atualizando testes de medição
Fase 3 para os novos valores. Sem M1+M3, qualquer previsão de B
continua condicional.

### (f) Recomendação técnica

Ordem: D10.1 com fallback decidido explicitamente (confirmar +1
não fecha a divergência do +2); D9-D (progresso para marco
conhecido, não `known` nem isenção por rota ativa) decidida junto
com H-G7; D4 só com M1/M6 na mão — a aritmética de A (piso −60 +
inatividade −20 fecha a conta da perna) é correta como bound, mas
B tem razão no limiar de evidência: G é simultaneamente o maior
efeito e a maior incerteza, e afrouxar piso+inatividade juntos
sem medir a 2.ª parada arrisca apagar o sinal de morte. Se
Alexandre preferir não tocar na −50, piso −100 é a alternativa —
declarando que o B extra é condicional, não prometido. Teto
sozinho e renda +2 como "fecho da cadeia": não recomendados.

---

## 5. Afirmações refutadas/corrigidas pelo código (resumo)

1. **B (decisão 2):** "nascidos do dreno vivem vidas completas"
   em 2A/2C — falso; o run termina com a fila vazia e abandona os
   vivos. Só dreno por vidas (A-C) muda isso.
2. **A (decisão 2):** mortos do dreno "já arquivados, conhecimento
   já viajou" — falso; sem sucessor ficam retidos, fora de
   `archived_members`, e nada viaja sem nascimento.
3. **A (decisão 2):** dreno "não termina por construção / fila
   nunca esvazia" — exagerado; sem garantia, com término
   probabilístico medido por B e caracterizado na sonda nova.
4. **A6/B6 (decisão 6):** teleporte "0 pontos" — sem valor oficial
   nem claim, mas **+2 no score** via fallback (B7 prova; sonda
   nova confirma). Idem A7 ao omitir o caso `teleporter-link`.
5. **A (decisão 6):** 99,94% como parcela do fitness — é parcela
   de eventos; no fitness deduplicado é 99,4% (B).
6. **A (decisão 7):** "achado novo" da inatividade — já era a
   conclusão quantificada de B; e máx. de pressão −80 com verde
   em 100 — é −90. Piso −100 "salva" gen 16 só no sentido de
   sobreviver ao tick, não de chegar a B.
7. **B (decisão 7):** melhor score "nunca acima de −20" — −1/−12
   existem, mas são falhas (correção de A, confirmada).

Nenhuma refutação toca o diagnóstico central das quatro decisões.

## 6. Ordem global sugerida (técnica, não decidida)

1. **Coorte** (o que é "coorte completa") — desbloqueia
   `GENERATIONS` e determina a variante da decisão 1.
2. **Decisão 1** (1A, junto com a coorte) e **decisão 2** (2A +
   destino dos mortos sem sucessor).
3. **Decisão 7**: D10.1+fallback → D9-D com H-G7 → D4 com M1/M6.
4. **Decisão 6**: identidade do par (contexto+ação) após medir
   ruído real → formação medida → C com sinal de uso; H-G6.A pode
   avançar em paralelo (independente), sem prometer B neste mapa.

Sem a decisão da coorte, 1+2 melhoram `GLOBAL_STEPS`/
`UNTIL_COMPLETION` mas o re-run 12×12 de 35 gerações continua
bloqueado; sem a decisão 7, o efeito da 6 continua invisível na
métrica de missão. Em todas as decisões, aprovar por **semântica
descrita**, nunca pela letra isolada — os rótulos dos dois dossiês
colidem nas decisões 1, 2 e 7.

## 7. Método e ficheiros

- Lidos integralmente os seis dossiês, REGRAS, investigação e
  opções da coorte; trechos relevantes da auditoria completa.
- Código verificado: `experiment_lifecycle.py`, `breeding.py`,
  `evaluation.py`, `learning_memory.py`, `sensors.py`,
  `route_planning.py`, `scoring.py`, `scoring_table.py`,
  `exploration.py`, `lifecycle.py`, `individual_planning.py`,
  `episode.py` (trechos), `key_door_teleport_12x12.py`.
- Dados recontados (só leitura): `results-individuals.jsonl`
  (510) e 540 bancos de aprendizagem do experimento parado.
- Sondas novas: `tests/test_decisoes1267_reconciliacao_sonda.py`
  (9 testes de caracterização, propósito documentado no cabeçalho)
  — **9 passed**; com `tests/test_decisoes1_2_dreno_sonda.py`,
  **14 passed em 5,68 s**. Nenhum teste existente alterado.
- Ficheiros escritos: este documento + a sonda acima. Nada
  commitado; os dois docs de auditoria não commitados não foram
  tocados; `REGRAS_DO_PROJETO.md` intocado.
