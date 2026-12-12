# Relatório final — ataque a todas as pendências (decisões 1,2,3,5,6,7,8)

**Data:** 2026-12-12
**Branch:** `fix/chat-vivos-2026-12-10` (main intocada, sem merge, sem PR,
sem push — nada subiu sem aprovação expressa de Alexandre).
**HEAD inicial:** `ec1cc416`. **HEAD final:** `8f5874b2` + este relatório.
**REGRAS_DO_PROJETO.md:** intocado. **Nenhum teste enfraquecido.**
**Nenhuma decisão tomada por conta própria** — tudo o que depende de
Alexandre ficou investigado, com opções e consequências, e segurado.

## 0. Reconciliação local vs remoto (passo zero)

Local `ec1cc416` equivale em **conteúdo** ao remoto `b9498b81` (snapshot
em 2 lotes do mesmo HEAD local). A única divergência é o bit executável
de `scripts/snapshot_test_round.sh` (local 100755, remoto 100644).
Base de trabalho: o local, com histórico completo; sem merge, sem
reset, sem force push, sem push. Detalhes em
`RECONCILIACAO-LOCAL-REMOTO-2026-12-12.md` (commit `ba314e41`).

**Nota de coordenação:** durante este ataque, a outra conversa trabalhou
em paralelo no mesmo worktree e commitou os seus próprios dossiês de
proposta para as mesmas decisões (`e4d05d31`…`aff47511`), mais 4
ficheiros de testes-sonda de caracterização (`8f5874b2`). Este ataque
produziu um segundo conjunto independente de dossiês
(`38c8b438`). Os dois conjuntos **convergem** nas conclusões e nas
recomendações técnicas — ver §2. O valor líquido é a confirmação
cruzada com medições refeitas, não duplicação contraditória.

## 1. Commits do ataque (desde `ec1cc416`)

| Commit | O quê | Origem |
|---|---|---|
| `ba314e41` | Reconciliação local/remoto | este ataque |
| `e4d05d31` | Proposta decisões 1–2 (G2/G3) | conversa paralela |
| `d7c8ab93` | Proposta decisão 3 (H-G3/D8) | conversa paralela |
| `5327c357` | Desenho do projetor (decisão 5) | conversa paralela |
| `a187adc5` | Proposta decisão 6 (H-G5/G6/G7) | conversa paralela |
| `c0ce95a5` | Diagnóstico decisão 7 (D4/D9) | conversa paralela |
| `00b773d5` | Proposta decisão 8 (C-B11) | conversa paralela |
| `bec2612b` | Opções da coorte aprofundadas | conversa paralela |
| `aff47511` | Desenho da rede de segurança (sem implementar) | conversa paralela |
| `38c8b438` | Seis dossiês independentes (1–2, 3, 5, 6, 7, 8+D5) | este ataque |
| `8f5874b2` | Testes-sonda de caracterização (33 testes) | conversa paralela |

Diff acumulado: só documentação + 4 ficheiros de teste novos.
`git diff 1d3596c9..HEAD -- src/` é **vazio** — nenhum código de
produção mudou desde a suíte verde.

## 2. Por pendência — o que foi verificado e as opções

### Coorte travada (decisão NOVA — a mais bloqueante)

Reconfirmado: impossível por construção (`record_death`,
`experiment_lifecycle.py:240-251`; invariante vivos+pendentes=pop−1).
As decisões 1 e 2, sozinhas ou juntas, **não** resolvem. Opções 1–5 já
apresentadas e aprofundadas (`DECISAO-COORTE-OPCOES-APROFUNDADAS`).
**Recomendação técnica (ambos os conjuntos convergem):** Opção 1
(fechar por mortes acumuladas) + 5b/A1 (sucesso conta e repõe,
vencedor como pai) + decisão 2 (congelar a fila no limite). Sem esta
decisão, o re-run 12×12 de 35 gerações continua bloqueado.

### Decisões 1+2 (G3/G2) — sucesso temporal e dreno

Verificado no código e medido: o vencedor não chama `record_death`,
nunca é podado nem age, e o seu conhecimento fica trancado — mas
**pode ser pai mecanicamente** (`_parent_by_lineage` já aponta para
ele; falta só o `BirthRequest`). Dreno atual sem congelamento nem
teto: `run()` sem `max_ticks` não tem garantia de término; dreno
congelado custaria `pop × 5` ticks. **Recomendação técnica:** A1
(sucesso ≡ morte para reposição/coorte, filho mutado) e A (congelar a
fila no limite, sem parâmetro novo). Ordem: decidir a coorte primeiro,
porque ela determina A1 vs A2.

### Decisão 3 (H-G3/D8) — herança de linhagem

A premissa da auditoria está parcialmente desatualizada: **as paredes
já viajam** (H-G10), com portão de segredo/adjacência. Marcos e
aceites de chat continuam a morrer com o indivíduo. Achado decisivo:
fazer aceites de chat viajarem teria efeito ~nulo hoje (o recém-nascido
re-adquire o validado pela semeadura coletiva); a perda real é o marco,
sobretudo DOOR — e herdar DOOR é vazar B por adjacência pela linhagem
(porta vizinha de B), o mesmo vazamento que D3 proibiu no coletivo.
**Recomendação técnica:** manter o desenho como base; se avançar,
marcos ENEMY/TRAP/TELEPORT com portão (opção C); DOOR só como exceção
declarada ao segredo, com emenda a REGRAS §10.2. GOAL/KEY herdados:
excluir em qualquer versão. A formulação executável são três perguntas
separadas (chat / marcos não-DOOR / DOOR).

### Decisão 5 (C-B1–B4) — projetor genérico de desfechos

As três listas fixas divergem entre si e duplicam nomes à mão.
Medido: teleporte/armadilha chegam só como nome nu; `entity.died`
perde o tipo da falha; `objective.failed/completed` e
`entity.defeated` não publicam nada. Achado principal: a regra
proposta "tudo menos MISSION_SECRET flui" **não resolve a C-B2**,
porque falha/vitória são emitidas como `MISSION_SECRET` — exige
desvio explícito e estreito para factos de desfecho. O lado receptor
já é genérico; falta só o publicador. **Recomendação técnica:**
variante C (projetor restrito, sem coordenadas/células/`objective_id`)
em duas fases — teleporte/armadilha/morte primeiro; falha/vitória só
depois da decisão 8, com contenção temporal da vitória.

### Decisão 6 (H-G5/H-G6/H-G7) — habilidade validada

Medições refeitas, números idênticos à Onda 2: 15 validadas em 15.339
(0,098%), 182 usos de teleporte e 0 aproveitados, 99,94% do fitness é
re-caminhar. Achado novo: o gargalo é o **par (contexto, ação)**, não
só o contexto — afrouxar só o contexto deixa o canal quase tão morto.
Não existe sinal de "uso" de habilidade no código. **Recomendação
técnica:** H-G6 aresta de teleporte primeiro (custo do salto = 1, dado
já validado, sem fuga de B); H-G7 decidir junto com D9 (mesma
contradição: re-caminhar premiado no fitness, punido na pressão);
H-G5 só com contexto+ação afrouxados juntos, depois de medir o ruído
sensorial real. Ordem 7-antes-da-6 mantém-se, reforçada.

### Decisão 7 (D4/D9/D10.1) — valores de pontos e pressão

Medições refeitas e confirmadas: ótimo BFS 220 ticks, vida média 157
vs ~330 necessários na prática; pressão −90/550 ticks, dívida só
adiada; D10.1 tabela oficial +1, fallback legado +2 que nenhuma célula
usa. **Achado novo:** o assassino principal é a inatividade −50, não a
pressão — 247 das 505 mortes por piso (48,9%) ocorreram antes de
qualquer cobrança de pressão poder existir. **Recomendação técnica,
por ordem:** (1) D10.1 confirmar +1 (custo zero); (2) piso −30→−60;
(3) inatividade −50→−20 (maior alavancagem medida); (4) D9-A (progresso
em direção a marco conhecido conta como exploração válida).

### Decisão 8 (C-B11) + desenho D5 — cursor e rota

Há **três** semânticas de cursor hoje (0, latest, e do pai), não duas;
e no experimento 12×12 o cursor é latente (o runner nunca passa
`world_knowledge_memory`). O cursor não é o portão de B — B validado
chega pela semeadura no nascimento com qualquer cursor; o que o
cursor 0 entrega a mais é histórico semântico não validado, em tensão
com o 2db+x. D5.1–D5.3/D5.6 confirmados com números idênticos.
**Recomendação técnica:** 8-C (cursor do pai + latest na geração 0);
D5 A+B juntas (+12 entradas, contrato 45→57) com D5.3 resolvido dentro
de A; D5.6 (aresta de teleporte) à parte, independente.

### Rede de segurança no nascimento

Desenho proposto pela conversa paralela (`aff47511`), **não
implementado** — fallback no nascimento continua a ser decisão futura
própria de Alexandre. Confirmado outra vez: nenhum `try/except` no
`_make_life` nem no ciclo principal; uma exceção no nascimento mata o
processo.

## 3. Suíte completa — números reais

- **Primeira corrida (este ataque):** morta por SIGTERM aos 57,5 min
  (reinício da VM, uptime 1 min ao verificar) a 53% da suíte, **0
  falhas** até esse ponto. Não é um resultado; é uma corrida
  interrompida, registada como tal.
- **Verificação própria dos testes novos:** os 4 ficheiros-sonda
  (`8f5874b2`) rodados isoladamente: **33 passed em 69,21 s, exit 0**.
- **Suíte completa no HEAD final `8f5874b2`** (corrida da conversa
  paralela, vigiada e verificada por este ataque — HEAD estável do
  início ao fim, log `~/workspace/suite-pendencias-2026-12-12.log`):
  **3.205 passed, 1 skipped, 68 subtests passed em 3.014,66 s
  (0:50:14), EXIT=0 — verde.** Aritmética exata: 3.172 (suíte verde em
  `1d3596c9`) + 33 (testes-sonda novos) = 3.205. Como `src/` não
  mudou desde `1d3596c9`, o verde é consistente por construção e por
  medição.

## 4. O que ficou segurado (decisão de Alexandre)

Tudo o que se segue está investigado e preparado, **nada implementado**:

1. **Semântica de "coorte completa"** (opções 1–5) — a decisão mais
   bloqueante; sem ela não há re-run de 35 gerações.
2. **Decisão 1** (sucesso ≡ morte? vencedor como pai? filho mutado ou
   clone?) e **decisão 2** (congelar a fila ou teto de dreno?) —
   acopladas à coorte.
3. **Decisão 7** (valores: D10.1 +1/+2, piso, inatividade, D9) — antes
   da 6.
4. **Decisão 6** (H-G5 contexto+ação, H-G6 aresta, H-G7 fitness).
5. **Decisão 3** em três perguntas (chat / marcos não-DOOR / DOOR).
6. **Decisão 5** (projetor: variante e fases; fase 2 depois da 8).
7. **Decisão 8** (cursor) e **desenho D5** (A+B 45→57, D5.6 à parte).
8. **Rede de segurança no nascimento** (desenho pronto, sem implementar).

Os dois ficheiros de auditoria não commitados
(`AUDITORIA-COMPLETA-2026-12-11.md`, `AUDITORIA-GRUPOS-B-C-2026-12-11.md`)
continuam como estavam, por ordem anterior. Nada foi enviado ao remoto:
o local está 20 ficheiros / ~10.165 linhas à frente do snapshot remoto
`b9498b81` (só documentação e testes-sonda), à espera de aprovação
expressa para subir.
