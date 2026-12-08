# Auditoria independente do NeuralLinkGame — Relatório final

**Projeto:** NeuralLinkGame — https://github.com/Kyra2214/NeuralLinkGame
**Data:** 2026-12-08
**Auditora:** Muse, atuando como auditora técnica independente (segunda opinião)
**Natureza:** somente leitura. Nenhum arquivo do repositório foi alterado, nenhum commit, push, PR, merge ou banco de dados foi modificado. Testes foram apenas coletados/lidos; nenhuma suíte completa foi executada por esta auditoria e nenhum experimento foi rodado.

## Bases verificadas

| Base | Identificação |
|---|---|
| `main` | `962c421b` — "Corrige nascimentos escalonados que nunca viravam membros ativos (#23)", 2026-12-07 |
| Branch de auditoria | `origin/fix/key-door-chat-stall-audit-2026-12-07`, ponta `004c4e9a` — "Restore complete audit master plan", 2026-12-08 |
| Branch key-door v2 | `origin/fix/key-door-chat-stall-audit-2026-12-07-v2`, ponta `57903402`, 5 commits |
| MASTER-PLAN | `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md`, 631 linhas — **só existe na branch de auditoria** |
| Módulos 01–12 | `audit-notes/module-01.md` … `module-12.md` — segunda auditoria independente de 2026-12-06, base `8b27be2d` |
| Módulos 00-01–00-31 | `audit-notes/module-00-*.md` — implementação da Fase 0, **só na branch de auditoria** |
| Documentos normativos | `README.md`, `REGRAS_DO_PROJETO.md`, `docs/STATUS.md`, `docs/OPERATIONS.md` |

**Método.** Cinco frentes paralelas, todas somente-leitura, com clones próprios: (1) plano mestre e módulos; (2) histórico e diff entre branches; (3) vazamento de B e invariantes 1–11 no código; (4) testes, validação e critérios de conclusão; (5) arquitetura, integração e riscos. As contagens de testes da main foram medidas por `pytest --collect-only` (2.247 testes coletados em 168 arquivos). As contagens alegadas nos documentos (2.342 na branch, 662 no README) são relatos dos próprios documentos e não foram revalidadas por execução completa nesta auditoria — e essa distinção é parte central do relatório.

**Como ler as classificações.** Confirmado e corretamente implementado / Parcialmente implementado / Implementado, mas sem validação suficiente / Não implementado / Problema ainda existente / Não foi possível verificar. Defeito comprovado ≠ risco arquitetural ≠ hipótese: o relatório marca a diferença em cada caso.

**Verificação independente da síntese.** Antes de fechar este relatório, conferi diretamente no clone: o MASTER-PLAN não existe na main (`audit-notes/` tem 12 arquivos na main e 90 na branch); o diff main→branch de auditoria é de 133 arquivos, +11.354/−162 linhas, 80 commits à frente; `GoalVectorSensor` existe na main (`domain/sensors.py:197`); o replay de memória pode substituir a ação neural (`engine/episode.py:1133-1179`); a penalidade de inatividade de −50 existe (`engine/episode.py:723`).

---

## 1. Diagnóstico geral do estado atual

### 1.1 O projeto tem dois estados, não um — e isso é o achado nº 1

Toda afirmação sobre "o estado atual do projeto" precisa dizer de qual branch está falando, porque **a main e a branch de auditoria são projetos diferentes em 2026-12-08**:

- A **main** (`962c421b`) é o produto em evolução contínua: 2.737 commits em 10 dias, 2.247 testes coletados, executor A→B funcional, sem o plano mestre e sem nenhuma das 31 unidades da Fase 0.
- A **branch `fix/key-door-chat-stall-audit-2026-12-07`** é a main + 80 commits (+11.354/−162 linhas, 133 arquivos): o plano mestre, 44 relatórios `audit-update-*`, 31 módulos 00-x da Fase 0 e 2.342 testes coletados. **Nada disso está na main.**

Consequência prática: o trabalho de correção mais importante do projeto vive fora da branch principal, sem PR verificável pelo clone, sem referência a partir de nenhum documento canônico (`README.md`, `REGRAS_DO_PROJETO.md` e `docs/STATUS.md` são byte-idênticos nas duas branches e não citam o plano nenhuma vez) e já sofreu uma perda quase total seguida de restauração no mesmo dia (ver §1.3).

### 1.2 O diagnóstico inicial estava, no essencial, correto

O plano mestre (§3) identifica quatro riscos P0 — segredo de B por rota de API/configuração; eventos e experiências filtrados, perdidos ou não incorporados; integridade transacional multi-DB; recuperação e isolamento sem identidade/proveniência — e sete riscos P1. Esta auditoria **confirma o diagnóstico nos pontos centrais, com evidência de código**:

- O segredo de B é, na main, uma convenção de configuração, não uma propriedade arquitetural (§4 e §5).
- A memória é multi-DB sem protocolo transacional entre arquivos (§7.3).
- Não existe ciclo durável de aceitação de conhecimento, nem subsistema de hipóteses (§5, §6).
- A observação é um vetor posicional sem esquema vinculante (§7.2).

Onde o diagnóstico exagera ou se equivoca: ele trata como "defeitos" alguns comportamentos que são decisões de política não tomadas (ex.: `ranking_mode="score"` como padrão, A24), e a sua própria base é frágil — o plano afirma consolidar "as auditorias existentes", mas **nunca cita os módulos 01–12 nem os 44 `audit-update-*`** (grep: 0 ocorrências), justamente os documentos que produziram os achados A14–A39 que a Fase 0 deveria endereçar.

### 1.3 O plano mestre já foi quase perdido — e o processo que o produz não é confiável

- O commit `74f9aeed` ("Audit durable EventBus failure journal", 2026-12-08) truncou o MASTER-PLAN de 620 para 11 linhas (−614). O commit seguinte, `004c4e9a` ("Restore complete audit master plan", 28 segundos depois, ~2 minutos antes do início desta auditoria), o restaurou com 631 linhas. A causa não pode ser determinada pelo histórico; o mecanismo é conhecido: **34 dos 80 commits reescrevem o arquivo inteiro** a cada módulo implementado. Qualquer checkout intermediário em `74f9aeed` perde o plano quase inteiro, e um truncamento não percebido seria fundido junto com o código.
- O cabeçalho do plano (§1) diz "Nenhuma correção de produção ou teste foi iniciada" e "Este documento não autoriza nem executa alterações de código", enquanto o §10 documenta 31 módulos implementados com código de produção alterado. O cabeçalho nunca foi atualizado.
- O bloco de estado do §10 está congelado no estágio do módulo 00-08 (62 passed / suíte 2.281), enquanto o §10 continua até o módulo 00-31 (suíte alegada 2.342). O §10 virou um diário de append-only sem revisão do estado consolidado.

### 1.4 O estado real, em uma frase por camada

- **Segredo de B:** sem vazamento no fluxo padrão A→B; com vazamento comprovado por rota autorizada na API genérica (ver §5.1).
- **Percepção/decisão:** o cérebro decide, mas a memória pode substituir a decisão; a ingestão coletiva incorpora sem ciclo de aceitação.
- **Aprendizagem:** não há aprendizagem em vida — o MLP é feedforward, sem plasticidade; "aprender" é evolução entre gerações + replay tabular.
- **Memória/herança:** ampla e bem instrumentada, mas com seis armazenamentos sobrepostos, sem transação entre eles e sem distinção entre célula-objetivo e célula comum no acervo herdado.
- **Testes:** suíte grande (2.247 coletados na main) e concentrada em contratos, CLI, persistência e executor A→B; fina exatamente no núcleo científico (cérebro: 37 testes; sensores: 71; transferência comportamental: 0).
- **Documentação:** três fotografias incompatíveis — README: 662 testes, commit `ad11534`, 05/12; STATUS: fotografia 06/12; plano: 2.342 testes, 08/12. Nenhum documento diz qual contagem vale para qual commit.

---

## 2. Avaliação da qualidade do plano mestre

**Veredito desta seção: plano bom como diagnóstico e como inventário de contratos; fraco como plano executável.** A qualidade varia muito por seção: §§2–4 (princípios, diagnóstico, contratos) são o melhor material do projeto; §§5–10 (fases, critérios, execução) são onde ele falha.

### 2.1 O que o plano acerta — e deve ser preservado

1. **Os princípios inegociáveis (§2) estão corretos e são o coração do projeto.** B define o sucesso, não o caminho; esperar/observar/investigar não é desperdício; receber ≠ aceitar ≠ compreender ≠ usar; hipótese/evidência/confiança/fato são estados diferentes; nunca declarar um nível de evidência superior com base em evidência de nível inferior (§2.4, 10 níveis). Se o projeto perder esses princípios, perde o objetivo.
2. **Os contratos (§4) são a contribuição mais valiosa.** Envelope universal de evento com identidade e classe de acesso (§4.1); contrato de decisão/ação separando intenção, tentativa, aceitação, execução e efeito (§4.2); sensores e ações versionados semanticamente (§4.3); ciclo durável de aceitação de conhecimento (§4.4); ciclo de hipótese com predição registrada antes do teste (§4.5); integridade e recuperação (§4.7); observabilidade com trilha completa (§4.8). Nenhum desses contratos existe como mecanismo vinculante na main — o plano os inventaria corretamente.
3. **A honestidade sobre limites (§9).** O plano admite: auditoria predominantemente estática; vazamento de B não demonstrado no fluxo padrão; vazamento entre experimentos não demonstrado; hipóteses de perda em carga/concorrência dependem de estresse e injeção de falhas; severidades e ordem são propostas e podem mudar após revalidação. Essa honestidade é rara e deve ser preservada — e é também o que torna inaceitável tratar os números do §10 como prova.
4. **O backlog de validação (§8) ordena os testes corretamente** (invariantes → persistência → integração → executor real → memória multi-geração → causalidade/transferência → cooperação/falhas → escala → UI/aparelho) e adverte que "testes estruturais não podem ser usados como prova de aprendizagem comportamental".

### 2.2 O que o plano erra

| Falha | Evidência |
|---|---|
| **Não é rastreável até os achados que deveria corrigir** | Nunca cita os módulos 01–12 nem os `audit-update-*`; os achados A14–A16, A30–A33, A36 e DOC-01–05 não têm tratamento no plano (ver §4.4) |
| **Cabeçalho contradiz o corpo; estado congelado** | §1 "nenhuma correção iniciada" vs. §10 com 31 módulos; bloco de estado parado no módulo 00-08 (ver §1.3) |
| **Sem plano de merge** | 80 commits à frente da main, 0 commits em README/STATUS, "CI: não iniciado. PR/merge: não iniciado" — o plano não diz como nem quando a Fase 0 chega à main |
| **Critérios de conclusão não operacionais** | Os 20 critérios globais (§7) e os portões por fase (§5) são qualitativos: nenhum define quantos cenários, quais seeds, qual executor, qual limiar. O portão da Fase 0 ("nenhuma API genérica pode violar regra normativa") é uma propriedade universal, não um teste |
| **Duas numerações colidem** | `module-01..12` (auditoria 06/12) vs. `module-00-01..31` (implementação da Fase 0); 25 fases do produto (`docs/STATUS.md`) vs. 8 fases do plano — "Fase 0" e "Fase 2" significam coisas diferentes em cada sistema |
| **Base fora da main** | A base declarada `a5a8bca1` não é ancestral da main; só existe na branch. Quem tentar reproduzir a "base consolidada" a partir da main não a encontrará |
| **Sem governança do próprio plano** | Nenhuma fase prevê merge, versionamento do plano, congelamento de escopo ou proteção contra perda (o truncamento de `74f9aeed` prova a falta) |

### 2.3 O plano é completo? Não — e a incompletude tem um padrão

O plano cobre bem os problemas que a auditoria estática consegue ver (contratos, persistência, isolamento, semântica). Ele **não cobre** os problemas que só aparecem quando se pergunta "o que o cérebro realmente aprende e como": plasticidade em vida, saúde numérica do cérebro, deriva/esquecimento da memória, escalabilidade concreta, concorrência no fluxo gerenciado, Android como fronteira de informação (ver §6). Isso não é um detalhe: é a diferença entre "corrigir a integridade do sistema atual" e "construir um motor de inteligência geral".

---

## 3. Avaliação das oito fases

Veredito geral: **a ordem é defensável como dependência lógica, mas errada como ordem de execução.** Três inversões e um erro de granularidade. A tabela abaixo avalia cada fase em cobertura, correção conceitual, dependências, lacunas, riscos e critérios de conclusão.

### Fase 0 — Contratos fundamentais

- **Cobertura:** alta nos contratos; baixa como fase executável. Cinco itens (invariantes de B, envelope universal, namespace, semântica versionada, integridade transacional) que, juntos, são um programa, não uma fase.
- **Correção conceitual:** correta como primeira. Mas o resultado observável é a prova do problema: 31 módulos incrementais (00-01 a 00-31) e o portão **ainda aberto** após duas revalidações (00-17 e 00-23). Uma fase que não fecha após 31 unidades não é uma fase — é um programa paralelo sem critério de saída operacional.
- **Dependências:** é base de todas as demais — correto.
- **Lacunas:** o portão foi revalidado duas vezes e, entre as revisões, o escopo expandiu-se (a revisão 00-23 encontrou lacunas novas, como classificação default PUBLIC e exportação episódica sem validação). Depois do 00-23, mais 8 módulos (00-24 a 00-31) foram implementados **sem nova revalidação de portão registrada**.
- **Critério de conclusão:** não operacional. Precisa ser dividido: **0a** (fechável: barreira de B + envelope mínimo + namespace + `InterfaceContract` sensor/ação, com portão executável em teste) e **0b** (versionamento/migração, depois da Fase 1).

### Fase 1 — Percepção, decisão e interação

- **Cobertura:** correta depois da Fase 0; depende dos contratos de sensor — sem eles, inventariar dimensões é só documentação.
- **Correção conceitual:** manter a posição. **Atenção:** a "Fase 1" do plano não é a fase 1 do produto (colisão de numerações, §2.2).
- **Lacunas:** o plano não enfrenta que `EpisodeRunner.decide()` permite substituição da ação neural por replay (§7.1) nem que a observação é posicional sem esquema (§7.2) — ambos são problemas da Fase 1, não só da Fase 0.
- **Critério de conclusão:** "indivíduo recebe informação suficiente para distinguir situações relevantes e pode escolher ações" — razoável, mas precisa de um teste de discriminação sensorial, não só de existência de sensores.

### Fase 2 — Experiência, memória e comunicação

- **Cobertura:** correta depois da Fase 1, **mas depende de atomicidade que só vem na Fase 6**. A memória coletiva é multi-DB (heritage + chat + individuais + episódica + semântica); construir o ciclo de aceitação sobre persistência sem protocolo transacional é construir o segundo andar antes da fundação. O próprio plano põe "política de falhas observáveis e integridade transacional" como item 5 da Fase 0 e a implementação na Fase 6 — contradição interna.
- **Correção conceitual:** o ciclo de aceitação (disponível → entregue → examinado → aceito/rejeitado/adiado → interpretado → incorporado → recuperado → usado, com revogação) está corretamente especificado. O problema é que hoje a ingestão incorpora por padrão (§7.1) — a Fase 2 terá de ser retrofitada sobre um caminho que os testes atuais validam como incorporação.
- **Lacunas:** A19 (mensagem semântica vira hipótese sem aceite) é deliberadamente adiado para cá pelo módulo 00-16 — coerente, mas é uma das razões pelas quais a Fase 0 não fecha.
- **Ordem proposta:** mover o núcleo transacional mínimo para antes da Fase 2 (ver §9).

### Fase 3 — Aprendizagem, hipóteses e transferência

- **Cobertura:** a fase com menos substrato existente e mais subestimada. Não há nenhum tipo de hipótese, nenhum ciclo predição → intervenção → revisão, nenhuma plasticidade em vida. É, na prática, a construção de um segundo cérebro (o cognitivo) ao lado do MLP — e está orçada como uma fase entre outras.
- **Correção conceitual:** a ordem lógica está correta (hipótese antes de planejamento). Mas sem plasticidade em vida, a "aprendizagem" desta fase continuará sendo evolução + replay — e a transferência continuará sendo variação de mapa da mesma família (`curriculum/novel.py` exige fase-fonte com início, chegada e obstáculo).
- **Critérios de conclusão:** "retenção, generalização, transferência e causalidade como métricas separadas e demonstradas" — correto, mas hoje a transferência tem 8 testes estruturais (3+1+4) e **0 comportamentais** (ver §8). Dividir em **3a** (ciclo de hipótese observável) e **3b** (transferência controlada) é necessário.

### Fase 4 — Autonomia, agenda e planejamento temporal

- **Cobertura:** depende da Fase 3 (revisão de plano por evidência exige hipótese). Correta na sequência.
- **Correção conceitual:** o "planejamento" atual é navegação em grade — `IndividualPlanner` (`engine/individual_planning.py:96-224`) escolhe uma célula-alvo e verifica se a célula seguinte ficou mais perto (distância de Manhattan); não há busca, decomposição hierárquica, pré-condição/efeito nem revisão por evidência. A fase precisa primeiro definir o que é um plano fora de uma célula-alvo.
- **Lacunas:** A14–A16 (pressão punindo exploração válida; −51 por duplicação) pertencem a esta fase, que está 4 fases distante, enquanto o comportamento atual já viola `REGRAS_DO_PROJETO.md` §§2.4/2.5. A tensão regra × implementação não é reconhecida no plano.
- **Critério de conclusão:** "indivíduo escolhe como investigar e organizar seu trabalho sem receber pistas sobre B" — correto, mas inatingível enquanto a pressão e a inatividade punirem investigação sem deslocamento.

### Fase 5 — Ambientes abertos e cooperação

- **Cobertura:** correta depois das Fases 2–4. A cooperação depende do contrato de mensagem (Fase 2) e de papéis negociados (Fase 4).
- **Correção conceitual:** manter. Risco: o catálogo de elementos já existe e o "fallback genérico observável" é o item mais difícil — sem ele, cada entidade nova volta a exigir lista fixa espalhada, que é exatamente o problema atual. O fallback genérico deve ser o portão, não um item.
- **Lacunas:** não há modelo de mensagem no código — o chat é payload de string classificado por nome de tipo e o codec cooperativo (`cooperation/codec.py`) empacota números, não significado. Cooperar, hoje, é trocar vetores.

### Fase 6 — Atomicidade, recuperação e interface

- **Cobertura:** **tardia demais.** Ver Fase 2: o núcleo transacional mínimo precisa vir antes da memória coletiva, não depois de cinco fases construídas sobre ela.
- **Correção conceitual:** dividir em **6a** (transacional mínimo + journal durável + 1 DB canônico por experimento, antes da Fase 2) e **6b** (injeção de falhas + reconciliação UI/serviço, como trilha contínua a partir da Fase 1). A reconciliação UI/serviço já é um problema hoje e deixar a interface para a penúltima fase garante divergência acumulada.
- **Critério de conclusão:** "nenhuma operação declara sucesso após falha" — verificável só com injeção de falhas, que o plano não agenda até a própria Fase 6. Circular.

### Fase 7 — Validação científica, escala e Android

- **Cobertura:** **tardia demais e conceitualmente errada como "fase final".** O próprio plano §8 já ordena os testes de outra forma (invariantes → persistência → integração → executor real…) — ou seja, a validação é uma trilha, não uma etapa. Se a validação multi-seed com controles só chega no fim, as Fases 1–6 são construídas sem nenhuma medida de que funcionam.
- **Correção conceitual:** dissolver a Fase 7 numa **trilha contínua de validação desde a Fase 0** + um marco final de consolidação. Os controles (sem memória / com memória / com herança / mutação / seleção / acaso) devem existir antes da Fase 3, senão nada do que a Fase 3 medir será atribuível. Android por último repete o padrão que gerou a divergência atual (JUnit tornado bloqueante pelo commit `7f7570bf`, mas `STATUS.md`/`OPERATIONS.md` ainda afirmando `continue-on-error: true`).
- **Critério de conclusão:** "evidência reproduzível de comportamento, aprendizagem, generalização e estabilidade" — correto como marco final, insuficiente como única validação.

### Ordem proposta (mudança mínima, máximo efeito)

```
0a  Barreira de B + envelope mínimo + namespace + contrato sensor/ação (portão executável)
0b  Trilha de validação: invariantes, controles, multi-seed (contínua até o fim)
1   Percepção/decisão/interação (sobre 0a)
6a  Transacional mínimo: journal durável + escrita idempotente + 1 DB canônico por experimento
2   Experiência/memória/comunicação (sobre 6a)
3a  Hipótese/predição/intervenção/revisão (novo subsistema cognitivo)
3b  Transferência controlada (sobre 3a)
4   Autonomia/agenda/planejamento (redefinido: plano = sequência de hipóteses+ações, não célula-alvo)
5   Ambientes abertos/cooperação
6b  Injeção de falhas, recuperação, reconciliação UI/serviço
7   Consolidação científica + escala + Android em aparelho (marco, não fase)
```

O que muda de fato: **atomicidade antes da memória, validação desde o início, Fase 0 dividida em algo fechável**. O resto da sequência está correto e não precisa de reordenação.

---

## 4. Revisão crítica dos módulos já implementados

Regra aplicada: **relatório de conclusão não é prova.** Cada item abaixo foi classificado contra código e testes, não contra o que o módulo alega. Atenção ao escopo: "main" significa o que está em `962c421b`; "branch" significa o que só existe na branch de auditoria.

### 4.1 Módulos 01–12 (segunda auditoria independente, 2026-12-06 — somente leitura, nenhum corrigiu código)

11 dos 12 concluem "parcialmente conforme"; só o módulo 11 conclui "conforme". Produziram 34 identificadores de achado novos (DOC-01–05, M2-01, M3-01–02, A14–A39), todos reproduzidos por sondas independentes segundo os relatórios.

| Módulo | Escopo | Classificação desta auditoria | Evidência |
|---|---|---|---|
| 01 — Documentação e contratos | Docs, defaults, contratos | **Parcial / Sem validação suficiente** | Correções históricas classificadas "conforme registro" sem reexecução por falta de pytest no ambiente do auditor; DOC-01–05 sem tratamento no plano |
| 02 — Mundo, terreno e movimentação | Coordenadas, colisão, obstáculos | **Parcial** | M2-01 (bloco 2×1 a 37,5° deslocado em +0,5; −1,0) sem módulo de correção; A01 não reproduzido (sonda: 0,1 un/tick) |
| 03 — Sensores, observação e planejamento | `RaySensor`, `goal_vector`, planejamento | **Parcial** | M3-01 (zona GOAL de outro tipo detectada por raio) e M3-02 (snapshot restaura `GoalVectorSensor` sem autorização) reproduzidos; M3-02 alegado como fechado pelo módulo 00-24, M3-01 sem citação nominal em nenhum módulo 00 |
| 04 — Exploração, pressão e penalidades | Pressão, D9, −50, −30 | **Parcial** | A14–A16 reproduzidos; **nenhum tem teste de regressão dedicado com o nome do defeito**; o arquivo de regressão da fase 2 tem só 4 testes (`tests/test_phase2_exploration_penalties_semantic.py`) |
| 05 — Descoberta global, memória e conhecimento | Descobertas, herança, mensagens | **Parcial** | A18 continua no código (`memory/semantic_memory.py:88-93,112-146` — agregado sem escopo de fase/experimento); A19 deliberadamente adiado para a Fase 2 |
| 06 — Pontuação, ranking e seleção | Score, ranking, recompensas tardias | **Parcial** | A21–A27 sem testes de regressão que os fechem; A24–A26 são decisões de política, não defeitos testáveis |
| 07 — População/evolução | Reprodução, mutação, genealogia | **Parcial** | Bateria específica do módulo: 4 passed, 44 deselected; A28–A29 sem regressão dedicada |
| 08 — Persistência, checkpoints e isolamento | Snapshots, checkpoints, recovery | **Parcial** | A30–A32 parcialmente endereçados pelos módulos 00-18/00-29 (identidade e semântica), mas não os casos de validação de valores |
| 09 — Executor A→B | `run_a_to_b_population.py` | **Parcial** | A33 (artefatos parciais após exceção) sem tratamento; A26/A27 reafirmados, não resolvidos |
| 10 — Ranking e seleção | `PopulationEvaluator`, modos score/stable | **Parcial** | A34 sem regressão de contrato; o ponto central é política (`score` continua o default) |
| 11 — `max-steps` nos CLIs | `--max-steps` | **Confirmado e corretamente implementado** | 89 passed; rejeição no próprio argparse com `SystemExit(2)`, sem traceback nem artefato |
| 12 — Configurações, CLI e exemplos | Configs, CLIs, canais de B | **Parcial** | A35 corrigido e testado (metadata não-booleana rejeitada); A36 implementado no código sem teste de round-trip; A37 corrigido e testado; A38/A39 não foi possível verificar individualmente |

**Módulo 13 permanece pendente e não iniciado.**

### 4.2 Módulos 00-01–00-31 (Fase 0, só na branch de auditoria)

A tabela resume a alegação do plano (§10) e a verificação desta auditoria. "Alegado" significa: é o que o módulo 00-x afirma; a coluna de verificação é o que código/testes confirmam.

| Módulo | Alegação | Verificação |
|---|---|---|
| 00-01 Barreira do segredo de B na memória coletiva | Amplia allowlist de aliases de B; 34 passed | **Parcialmente implementado.** Ampliação real, mas ainda denylist por nomes — furável por apelidos (§5.2). Falta política positiva por classe de acesso |
| 00-02 Envelope universal de evento | Contrato puro em `WorldEvent`; 22 passed | **Parcialmente implementado.** Contrato puro confirmado; propagação automática a produtores/episódios/memórias não concluída |
| 00-03 Identidade de episódio no fluxo real | `World` + `EpisodeRunner`; 21 passed | **Parcial.** `experiment_id`, ator/alvo, decisão/ação e persistência pendentes |
| 00-04 Persistência do envelope no registro episódico | `EpisodeRecorder` via `WorldEvent.to_dict()`; 53 passed | **Implementado, mas sem validação suficiente** para origem completa (ator/alvo/decisão/ação) |
| 00-05 Namespace e isolamento de memória | `PopulationMemoryManager` persiste `experiment_id`; 171 passed | **Parcial.** Construtores diretos ainda dependem de caminhos distintos |
| 00-06 Namespace na fronteira da memória coletiva | `WorldKnowledgeMemory`; 207 passed | **Parcial.** `CollectiveMemory`/`CollectiveExperienceDeposit` fechados só no 00-07 |
| 00-07 Namespace direto em `CollectiveMemory` | 55 passed; suíte 2.278 | **Confirmado** no escopo alegado |
| 00-08 Propagação de identidade na origem | `World.emit_event`, `EpisodeRunner`; 62 passed; suíte 2.281 | **Confirmado** no escopo alegado |
| 00-09 Semântica e versionamento de sensores/ações | `SensorDescriptor`/`InterfaceContract`; 127 passed | **Confirmado** no escopo alegado; legados sem contratos aceitos como fallback explícito |
| 00-10 Recuperação do despacho de eventos | `EventBus`, `DispatchFailure`, `retry_failed()`; 25 passed | **Parcialmente implementado.** Journal ainda em memória |
| 00-11 Recuperação de flush/close da memória coletiva | 36 passed; suíte 2.290 | **Parcial.** Sem atomicidade distribuída entre bancos principal/chat |
| 00-12 Observabilidade de commit parcial multi-arquivo | `PartialCommitError`; 37 passed | **Parcial.** Sem journal/outbox nem reconciliação automática — torna o parcial explícito, não o resolve |
| 00-13 Journal de operação e recuperação idempotente | Tabela `world_knowledge_operations`; 38 passed | **Parcial.** Sem atomicidade distribuída nem retry automático de operação ambígua |
| 00-14 Recuperação do arquivamento em depósito separado | 53 passed | **Confirmado** no escopo alegado |
| 00-15 Correlação operação↔cursor de arquivamento | 14 passed | **Confirmado** no escopo alegado |
| 00-16 Observabilidade de tipos de mensagem desconhecidos | 58 passed | **Confirmado** no recebimento; **confirma** a lacuna da Fase 2 (`transition-evidence` convertido direto em memória individual sem ciclo de aceitação) |
| 00-17 Revalidação do portão — Fase 0 aberta | Gate review, 4 lacunas | **Confirmado como revisão.** O portão continua aberto — e é por isso que esta linha existe |
| 00-18 Identidade/proveniência de snapshots/checkpoints | 47 passed | **Parcial.** Não fecha política vinculante anti-B nem contexto obrigatório em produtores |
| 00-19 Modo normativo de contexto em produtores genéricos | `EventBus(require_context=True)`; 14 passed | **Implementado, mas sem validação suficiente** como barreira global: não ativado globalmente; o fluxo real não recebe `experiment_id` uniformemente |
| 00-20 Propagação do contexto canônico aos episódios gerenciados | 42 passed | **Confirmado** no fluxo gerenciado principal; produtores/tabelas heterogêneos pendentes |
| 00-21 Identidade por registro na memória episódica | Schema 2; 71 passed | **Parcial.** Uso standalone sem identidade continua possível |
| 00-22 Repositório episódico no fluxo gerenciado | 74 passed; integração de 2 gerações reais | **Confirmado** no escopo alegado |
| 00-23 Reavaliação integrada do portão — Fase 0 aberta | 5 lacunas restantes | **Confirmado como revisão.** Portão aberto; lacunas novas encontradas (classificação default PUBLIC, exportação sem validação, contratos fora de snapshots) |
| 00-24 Barreira vinculante de segredo de B — `GoalVectorSensor` | `allow_goal_guidance=true` rejeitado; 75 passed | **Confirmado nos caminhos testados** (branch). **Não está na main** — é o módulo mais importante da Fase 0 e a main não o contém |
| 00-25 Classificação explícita nos eventos de `World` | Default PUBLIC removido no modo gerenciado; 88 passed | **Confirmado** no produtor `World` gerenciado; eventos de bootstrap pré-contexto sem reescrita retroativa |
| 00-26 Namespace da memória coletiva gerenciada | 39 passed | **Confirmado** no escopo alegado |
| 00-27 Validação de identidade na exportação episódica | 89 passed | **Confirmado** no escopo alegado |
| 00-28 Validação estrutural do `record_json` episódico | 85 passed | **Parcial.** Não valida semanticamente cada evento/ação; não altera `save_episode()` |
| 00-29 Contratos semânticos em snapshots individuais | 12→68 passed | **Confirmado** no escopo alegado; legados só como compatibilidade explícita |
| 00-30 Contrato semântico do payload cooperativo | `TeamMessage.payload_contract`; 84 passed | **Parcial.** Não fecha envelope universal de todas as mensagens |
| 00-31 Journal recuperável de falhas do `EventBus` | 23 passed; suíte alegada 2.342 | **Parcial.** Sem persistência automática, atomicidade distribuída ou retry automático — o chamador deve armazenar o journal |

**Balanço da Fase 0:** o trabalho é real, incremental e bem documentado — 31 unidades, cada uma com regressão focada, suíte alegada monotonicamente crescente (2.278 → 2.342). Mas **a Fase 0 não fecha**: duas revalidações de portão mantiveram o portão aberto, 8 módulos foram implementados após a última revalidação sem nova revalidação, e nenhum dos 31 módulos está na main. O plano executa bem; o plano não termina.

### 4.3 O que já estava na main antes da Fase 0 — e estava correto

Para não pintar um quadro injusto: a main já continha barreiras reais, que devem ser preservadas: o gate `allow_goal_guidance` explícito (`domain/sensors.py:602,656-665`); a rejeição de metadata não-booleana (`engine/phase_loader.py:50-52`, teste parametrizado em `tests/test_phase1_goal_leakage_regressions.py`); o progresso binário (`evolution/evaluation.py:46-56`); a suspensão explícita da penalidade de repetição por `RuntimeError` (`domain/scoring.py:129-149`); o append-only da observação e da memória coletiva; a validação independente de descoberta por 2 fontes; o mapa espacial do pesquisador em modo somente-leitura (`examples/render_spatial_map.py`). O diagnóstico do plano está correto **apesar** dessas barreiras, não por ignorá-las: elas são pontuais, não arquiteturais.

---

## 5. Problemas que continuam sem solução

### 5.1 Invariantes 1–11 — tabela de classificação (main `962c421b`)

| # | Invariante | Classificação | Resumo |
|---|---|---|---|
| 1 | B permanece exclusivamente no avaliador | **Problema existente** (rota autorizada); confirmado ausente no fluxo padrão | `GoalVectorSensor` + `allow_goal_guidance` entregam B ao cérebro por configuração |
| 2 | Nenhum vazamento de B por APIs genéricas ou indiretos | **Problema existente** | Sanitização por nomes furável por apelidos; mapa herdado e `phase-solution` sem barreira positiva |
| 3 | Experimentos permanecem isolados | **Parcial** | Isolamento por diretório/gerenciador; `experiment_id` não existe em `memory/`, `persistence/` nem `engine/episode.py` na main |
| 4 | Conhecimento herdado não vira ordem ou rota obrigatória | **Parcial** | Sem imposição explícita; replay coletivo inerte e `policy=None`; mas mapa herdado e `LearnedSkillSensor` orientam sem decisão de uso |
| 5 | Receber conhecimento ≠ aceitá-lo ou compreendê-lo | **Parcial** | Chat espacial tem decisão neural aceitar/ignorar; sensores semânticos e herança alimentam o cérebro automaticamente, sem exame |
| 6 | Aceitar conhecimento ≠ utilizá-lo | **Parcial** | Aceite de mapa vira features automaticamente; replay exige match exato (distância 0); não há estágio "aceito mas não usado" para o semântico |
| 7 | Exploração, espera, observação e investigação não são desperdício | **Problema existente** | −50 por parado com comando; pressão −10 com catch-up; critério estreito de exploração válida |
| 8 | Memórias preservam proveniência e evidências | **Parcial** | Proveniência boa, mas `phase-solution` guarda `next_observation` que sobrevive à sanitização e o aceite não é durável |
| 9 | Compatibilidade semântica não é inferida só por nomes ou dimensões iguais | **Parcial** | Envelopes versionados e checagem de dimensão são fortes; falta o contrato semântico |
| 10 | Falhas de persistência não apagam silenciosamente informações | **Parcial** | Falhas levantam exceção, mas commit parcial entre 2 arquivos é possível; backup padrão exclui `runs/` e prefabs sem fsync somem da listagem quando corrompidos |
| 11 | Sem recompensas/penalidades que revelem indiretamente B | **Parcial** | Caminho vivo limpo, mas `apply_progress_feedback` e `report_wrong_path` existem como código latente; ranking padrão `score` põe `completed` só como desempate |

### 5.2 Os três problemas de B que a branch não resolve

A branch de auditoria corrige o centro do problema — proíbe o `GoalVectorSensor`, amplia a lista de aliases, cria `AccessClass`/`MISSION_SECRET`, passa `experiment_id` às memórias, cria `InterfaceContract` e explicita o commit parcial. **Ela não corrige:**

1. **A célula-objetivo no acervo espacial herdado (inv. 4, risco real).** Ao vencer, o agente registra a célula de B como visita espacial (`engine/episode.py:1322-1346`, sem exclusão) e ela vira conhecimento herdado (`spatial_map_knowledge`, `engine/episode.py:1291-1320`). O mapa individual alimenta o cérebro com extents/densidades direcionais (`engine/individual_map.py:105-150`) — um gradiente em direção ao território conhecido, que inclui B. Confirmado por teste: o neto conhece as células dos ancestrais (`tests/test_integration_consolidation.py:167-184`). Não é uma rota explícita, mas é orientação indireta embutida no desenho, sem nenhum teste que a delimite. Recomendação: excluir a célula-objetivo do acervo herdável, ou marcá-la com proveniência de vitória e excluí-la das features, com teste que meça o ganho de um cérebro com mapa herdado vs. sem ele num mapa novo.
2. **O `next_observation` da `phase-solution` (inv. 2 e 8).** A descoberta de vitória guarda `consequence: {"phase_state": "won", "next_observation": [...]}` (`engine/episode.py:779-800`) — a observação completa no instante da vitória. A sanitização remove `state`/`action`, mas `next_observation` não está nas listas privadas e sobrevive no payload entregue. É a impressão digital sensorial do momento de B. Soma-se a isso `pending_rewards()`, que devolve o payload bruto sem sanitização (`memory/collective_memory.py:710-727`).
3. **A vitória virando recompensa herdada (inv. 11).** Ao vencer, `report_discovery("phase-solution:…")` emite `discovery.new`, pago com +2 (`domain/scoring.py:82-100`); `reward = score − previous_score` inclui esse +2 (`engine/episode.py:838`) e `learning_memory.record_outcome(observation, action, reward)` (`engine/episode.py:845-860`) grava o contexto vencedor com o `reward` que contém o +2 — e os descendentes herdam essa memória. Não é coordenada de B, mas é informação de sucesso de B saindo do avaliador via memória/herança.

### 5.3 Vazamento comprovado por rota autorizada (inv. 1 e 2) — o defeito central

- `GoalVectorSensor.read()` devolve direção e distância normalizadas de B (`domain/sensors.py:221-237`).
- `build_sensors_from_config()` o constrói quando `allow_goal_guidance=true` (`domain/sensors.py:656-665`).
- `PhaseLoader` lê o booleano do metadata da fase (`engine/phase_loader.py:50-52,89`).
- Qualquer fase ou snapshot com `"allow_goal_guidance": true` + sensor `goal_vector` entrega B ao cérebro. Não está ligado no fluxo padrão A→B (que o remove ativamente, `examples/run_a_to_b_population.py:276-295`), e nenhuma fase de referência o habilita — por isso é **problema existente na rota genérica, confirmado ausente no fluxo padrão**, e não vazamento ativo em produção. Mas contradiz diretamente o plano mestre §2.2 ("não introduzir `goal_vector` como atalho") e `REGRAS_DO_PROJETO.md` §1.
- **Sanitização por lista de nomes é furável por apelidos — comprovado por sonda executada.** Publicar `{"goal_distance": 5, "bearing": 1.2, "destination": {"x": 3, "y": 4}}` e ler de volta devolve `{'bearing': 1.2, 'destination': {}, 'goal_distance': 5}` — só o `x`/`y` aninhado foi removido. Na main não existe `AccessClass` em `src/`; o default é permitir o desconhecido. A branch amplia a lista, mas a lista sempre ficará atrás de um apelido novo: a correção certa é a política positiva por classe de acesso, não uma denylist maior.

### 5.4 Penalidades que punem exploração válida (inv. 7) — problema existente, em tensão com as regras

- **−50 por inatividade** (`engine/episode.py:705-726`): 10 passos parado, mesmo com comando de movimento bloqueado, porque `relevant_interaction` cobre só 4 eventos e o comando não é considerado. O teste `tests/test_penalty_regime.py:95-113` **consagra** esse comportamento. Não existe "espera necessária". Agravante: `evolution/lifecycle.py:24,52-56` — `minimum_score = -30` encerra a vida; um único −50 mata o indivíduo salvo se já acumulou ≥ +20.
- **Pressão −10 com catch-up** (`evolution/exploration.py:101-109`): com exploração válida, a cobrança é adiada mas `steps_since_green` continua crescendo; no primeiro tick sem exploração válida, todas as parcelas vencidas são cobradas de uma vez. E "exploração válida" (`engine/episode.py:740-753`) é só célula nova para o indivíduo ou item/porta — investigar, observar ou atravessar células conhecidas não contam.
- **Sobreposição D9/−50 (A16):** 10 passos imóveis com D9 geram `aimless_repetition=−1` **e** `inactivity.penalty=−50` no mesmo tick (−51 pelo mesmo período). Em tensão direta com `REGRAS_DO_PROJETO.md` §§2.4/2.5.
- A proteção D9 contextual existe, mas é opt-in (`contextual_planning_enabled=False` por padrão, `engine/episode.py:271`).

### 5.5 Achados A14–A39 sem tratamento no plano

| Achado | Situação |
|---|---|
| A14–A16 (pressão, −51) | Sem tratamento; tema da Fase 4, não iniciada |
| A18 (agregado semântico sem escopo) | Continua no código (`memory/semantic_memory.py:88-93,112-146`) |
| A19 (mensagem vira hipótese sem aceite) | Rastreado e deliberadamente adiado para a Fase 2 |
| A21–A23 (penalidades fora dos eventos, deltas incompatíveis, −30 por etiqueta) | Sem regressão que os feche |
| A24–A27 (ranking `score` default, empate por ordem de entrada, A→B com chave própria, recompensa tardia) | Decisões de política não tomadas |
| A30–A32 (validação de snapshots/checkpoints) | Parcialmente endereçados (identidade/semântica), não os casos de validação de valores |
| A33 (artefatos parciais após exceção) | Sem tratamento |
| A35 (metadata `"false"`) | Corrigido na main e testado; não citado nominalmente em nenhum módulo 00 — a mitigação é inferida, a causa-raiz (`bool("false")==True`) não é nomeada |
| A36 (`ranking_mode=stable` perdido no resume) | Implementado no código (`evolution/coordinator.py:319,636-637`), **sem teste de round-trip por checkpoint** |
| M2-01 (obstáculo rotacionado deslocado) | Fora do escopo da Fase 0; nenhuma fase posterior o lista nominalmente |
| DOC-01–05 (contradições documentais) | Sem tratamento — e o próprio plano reproduz o padrão |

### 5.6 Critérios globais sem teste na main (0 de 20 confirmados)

Dos 20 critérios globais de aceite do plano mestre (§7), **0 estão confirmados por teste na main** — 11 parciais, 6 sem validação suficiente, 1 não implementado (validação ARM64/Android: 0 testes instrumentados), 2 dependem de testes que só existem na branch. Os piores: generalização/transferência tem só 8 testes estruturais e 0 comportamentais; o ciclo de aceitação de conhecimento tem 1 teste; hipóteses refutáveis não têm teste de ciclo de vida. Sete critérios dependem de testes que só existem na branch (envelope de evento, contratos de interface/snapshot, journal de falhas).

---

## 6. Problemas importantes que não foram contemplados no plano

Estes problemas não aparecem como itens do plano mestre, ou aparecem apenas como nomes de domínio sem mecanismo correspondente. São, em conjunto, a razão pela qual o plano, mesmo executado perfeitamente, não produz um motor de inteligência geral.

### 6.1 O cérebro não aprende em vida — e nenhuma fase muda isso

`NeuralNetwork` (`domain/brain.py`) é um MLP feedforward de dimensionalidade fixa (`SCHEMA_VERSION = 1`), sem recorrência, sem estado, sem plasticidade em vida. Toda "aprendizagem" acontece *fora* dele: evolução entre gerações (mutação gaussiana + seleção) e replay tabular de ações (`memory/decision.py`). Dentro de uma vida, os pesos são imutáveis. Um motor geral precisa de aprendizagem *dentro* da vida do indivíduo; aqui, a evolução evolui os pesos, não a capacidade de aprender. **Nenhuma das 8 fases introduz recorrência, plasticidade, atenção ou memória de trabalho.**

### 6.2 Robustez do cérebro (segurança numérica e deriva de pesos)

`NeuralNetwork.mutate()` aplica ruído gaussiano sem limite de magnitude; `_validate_parameters` só exige finitude. Pesos podem crescer sem bound, saturar `tanh` e matar a variação evolutiva — sem nenhum monitor de norma de pesos, saturação ou diversidade efetiva. Não há clipping, normalização de observação na fronteira do cérebro (só validação de finitude em `forward_with_trace`), nem "cérebro inválido" como estado diagnosticável. O plano fala de compatibilidade semântica, não de saúde numérica do cérebro.

### 6.3 Deriva e esquecimento da memória

Existe `MemoryRetentionPolicy` (`memory/decision.py:161-408`: `max_age_generations`, `max_records_per_context=100`, `minimum_confidence`), mas não há política de **revisão**: conhecimento refutado continua consultável? Com que marca? A expiração do chat (`_expire_collective_publications`, `engine/episode.py:1848`) e a reutilização de arquivos individuais "só depois da consolidação confirmada" não têm teste de perda zero no fluxo gerenciado. Memória que só acumula, sem revisão, deriva para o viés da primeira experiência validada. Soma-se a isso: o aceite não é durável — `_accepted_collective_semantic_message_ids` / `_interpreted_collective_message_ids` (`engine/episode.py:251-258`) são `set`s em memória, perdidos no reinício; a recusa semântica não deixa registro (só a recusa de mapa deixa, `kind="collective-map-choice"`).

### 6.4 Escalabilidade concreta e concorrência

- `read_collective_messages(..., limit=10_000)` (`engine/episode.py:1637-1641`) materializa até 10 mil mensagens por ingestão; `_episodic_replay_cache` carrega episódios inteiros; trajetórias e exportações materializam volumes em memória. Nenhuma fase define limites, paginação ou orçamento por subsistema.
- `CoreService` serializa tudo num lock global (`service/core_service.py:176`); `PopulationMemoryManager` abre SQLite com `timeout=30.0, isolation_level=None` (autocommit) — o lock do serviço é o único mecanismo de exclusão, e qualquer outro acesso (exemplo, CLI, replay) corre sem ele. Não há CAS/lock por experimento nem teste de corrida no fluxo gerenciado.
- **Backup padrão não cobre o estado vivo por experimento (defeito comprovado de cobertura):** `persistence/backup.py:18-21` — `_DEFAULT_DIRECTORIES` não inclui `runs/`, `individuals/` nem `brains/`; `runs/<id>/` (`collective.sqlite3`, `world-knowledge.sqlite3`, `experience-deposit.sqlite3`, `lifecycle-state.json`) nunca entra no backup.
- **Prefabs sem fsync e listagem que oculta corrupção:** `persistence/prefab_repository.py:129-140` — `write_text` + `replace` sem fsync; `list:99-103` faz `except (OSError, ValueError, KeyError, TypeError): continue` — prefabs corrompidos somem sem registro. Mesmo padrão em `lab/repository.py:list_experiments:249-256`.
- **Episódios não persistidos no serviço:** `CoreService._build_coordinator` (`service/core_service.py:931-951`) não passa `episode_memory_repository`; `coordinator.episode_memory` é `None` e o `completion_handler` que chama `save_episode` nunca é ligado (`evolution/coordinator.py:377-386`). Só `lab/research.py:324-341` o injeta. Os episódios do serviço principal simplesmente não são persistidos — sem erro, sem registro. A branch corrige criando `EpisodeMemoryRepository(run_root / "episode-memory.sqlite3", experiment_id=...)`.

### 6.5 Android como superfície de vazamento de informação do pesquisador

`render_spatial_map.py` é corretamente restrito ao pesquisador (SQLite em `mode=ro`, "somente leitura"). Mas os endpoints `_experiments_trajectory` / `_experiments_observations` / `_experiments_neural_activity` expõem trajetória, observações e ativações a qualquer cliente JSON — sem distinção entre "o que o indivíduo sabe" e "o que o pesquisador vê". Hoje o único cliente é o app local; se a fachada for reutilizada (Termux, outro cliente), a distinção não existe no código. O plano trata Android como validação (Fase 7), não como fronteira de informação. Soma-se: a fachada `CoreService` (~50 handlers, `service/core_service.py:167-180`) despacha por string de método, com lock global, sem validação de esquema além de `params` ser dict, e expõe leitura e destruição (`_experiments_delete`, `_prefabs_delete`, `_bundles_import`) sem separação de capacidades; `_api_info` devolve até `project_root`.

### 6.6 Ausência de "mundo interno" do agente

Os `audit-update-*` da branch nomeiam atenção, memória de trabalho e compreensão de mensagem como domínios — mas no código não há nenhum: o chat é payload de string classificado por nome de tipo, e o codec cooperativo empacota números, não significado. A Fase 5 (cooperação) pressupõe comunicação; sem um modelo de mensagem, cooperar é trocar vetores. Da mesma forma, `hypothesize_tool_material()` (`memory/semantic_knowledge.py:248`) é o único vestígio de hipótese no código — não existe módulo, tipo ou ciclo de hipótese.

### 6.7 Governança do próprio plano — o maior risco de cronograma

80 commits não mergeados na branch fix, plano mestre ausente da main, portão da Fase 0 reavaliado duas vezes sem fechar, histórico irrevisável na prática (2.737 commits na main em 10 dias, 1.126 só em 28/11, 91,6% de um único arquivo; merges diretos sem PR; squash sem referência à branch de origem; commits gigantes irrevísiveis — `48051631`: +20.188 linhas num único commit; `2b6cfda8`: 125 arquivos). Nenhuma fase prevê *merge, versionamento do plano e congelamento de escopo* — o risco de o plano virar um programa permanente sem fim é o maior risco de cronograma, e não está no plano.

### 6.8 Outros problemas não contemplados

- **Reinterpretação silenciosa de checkpoint:** `persistence/generation_checkpoint_repository.py:181-183` — checkpoints anteriores à decisão por chat valem como "desligada" sem aviso; `load:180-196` reconstrói a população a partir de `first_brain.config` sem comparar o layout de observação com a fase atual.
- **`action_schema` é string livre** (`domain/individual.py:94-96` — `"direction_xy_v1"` ou `"custom"` sem versão): dois schemas iguais com semântica diferente são indistinguíveis.
- **`SemanticKnowledgeMemory.features()` agrega a tabela inteira sem filtro de fase/contexto/experimento** (`memory/semantic_knowledge.py:264`) — compatibilidade puramente nominal nesse caminho.
- **`WorldBoundarySensor`** (`domain/sensors.py:522-565`): 4 distâncias às bordas em eixos globais — não carrega B, mas entrega posição absoluta; com fase fixa, permite memorizar onde B fica. Não está no default e nenhuma fase do repo o usa (só testes). Risco, não defeito provado.
- **Duplicação real:** memória semântica ×2 (`memory/semantic_memory.py` vs. `memory/semantic_knowledge.py`); memória coletiva ×3 (`collective_memory.py` vs. `world_knowledge.py` vs. `population_memory.py`, mais `experience_deposit.py`); planejamento ×2 (`evolution/planning.py` vs. `engine/individual_planning.py`); objetivos ×2 (`domain/objectives.py` vs. `engine/objectives.py`).

---

## 7. Riscos de integração entre módulos

### 7.1 [ALTO] Replay de memória substitui a decisão neural — herança vira ordem

`EpisodeRunner.decide()` (`engine/episode.py:1155-1192`): depois de computar a ação neural, se houver memória coletiva/episódica "validada" para o contexto, `select_action()` pode devolver a ação da memória e `decide()` **retorna a ação da memória em vez da ação neural**, emitindo só `memory.action_replayed`. `MemoryReplayPolicy` (`memory/decision.py:29-88`) e `EpisodicReplayPolicy` (`decision.py:90-160`) são conservadoras — `maximum_state_distance=0.0` por padrão (só estado exatamente igual) e exigem unanimidade — mas a **arquitetura** é de substituição, não de aconselhamento. Não há registro de "o cérebro discordou e foi sobreposto" como decisão auditável distinta, nem um modo em que a memória seja apenas mais uma entrada sensorial. Isso viola o invariante 4 e o princípio §2.3 do plano **no mecanismo**, ainda que os parâmetros atuais limitem o alcance. A branch adiciona proveniência ao replay, mas não muda a substituição.

Agravante: o replay coletivo é inerte por contradição interna — `query_for_agent()` sanitiza `state`/`action` (`memory/collective_memory.py:601`), mas `MemoryReplayPolicy.select_action()` exige exatamente esses campos (`memory/decision.py:51-63`); além disso `memory_decision_policy = None` no fluxo A→B e no coordenador. A herança não vira ordem — por dois mecanismos que se anulam, não por decisão arquitetural única. **Correção necessária:** memória entra como *entrada* (features/conselho com confiança) ou como veto explícito registrado; nunca como substituição silenciosa da saída neural. Se o replay coletivo não existe de fato, removê-lo do caminho de decisão é melhor do que deixá-lo inerte.

### 7.2 [ALTO] Ingestão coletiva automática: receber = incorporar

`_ingest_collective_messages()` (`engine/episode.py:1633-1762`) é chamada automaticamente antes de cada decisão no modo contínuo. Tipos conhecidos vão para `_collective_chat_knowledge` e interpretação semântica; `transition-evidence` é **gravado direto** em `individual_memory.record_knowledge(...)` no modo contínuo. Tipos desconhecidos caem no `continue` final (`episode.py:1743-1744`) — **descarte silencioso**, contra o invariante do plano; a branch preserva em `_unhandled_collective_messages` + contador. Não existe, na main, nenhum estado durável "disponível → examinado → aceito/rejeitado/adiado" por destinatário. Consequência: o "ciclo de aceitação" da Fase 2 terá de ser retrofitado sobre um caminho de ingestão que hoje incorpora por padrão — e os testes atuais validam o comportamento de incorporação, não o de escolha.

### 7.3 [ALTO] Memória multi-DB sem transação entre arquivos

Um experimento grava em: `heritage.sqlite3` + `chat.sqlite3` + um SQLite por indivíduo, mais memória coletiva, episódica, semântica e de aprendizagem — cada uma com seu `sqlite3.connect` próprio. Não há protocolo de commit/rollback ou journal **entre** arquivos na main: `atomic_publish.py` cobre publicação de arquivo único e `run_recovery.py` cobre journal de geração, mas a escrita de uma experiência que toca chat + depósito + herança pode falhar no meio e deixar estado parcial sem detecção. O plano classifica isso como P0 e a branch trabalha nisso (módulos 00-11–00-15, 00-31) — **nada disso está na main**. Este é o principal argumento para antecipar a Fase 6a (§3).

Outros pontos de integração frágeis: `EventBus.dispatch_pending` (`engine/events.py:52-63`) executa handlers em sequência, sem `try/except`, sem journal (na main) — um handler com defeito aborta o despacho restante e propaga a exceção para `World.finish_step()` → `EpisodeRunner.step()`; e qualquer subsistema pode inscrever-se em qualquer evento por nome de string, sem classe de acesso.

### 7.4 [MÉDIO-ALTO] O sinal de aprendizagem é o score do avaliador

`reward = score_tracker.score - previous_score` (`engine/episode.py:838`) alimenta `learning_memory.record_outcome(observation, action, reward, ...)` com um conjunto fixo de efeitos definidos pelo motor (descoberta +2, inatividade −50, pressão −10, objetivo concluído). Três problemas: (a) a penalidade de inatividade pune espera/observação/investigação sem movimento; (b) quem define o que é "descoberta" é o próprio `EpisodeRunner` — o avaliador define e recompensa a descoberta; (c) `LearningMemoryRepository` (`memory/learning_memory.py:18-193`) é uma biblioteca tabular contexto→ação, não plasticidade na rede. **O agente aprende a maximizar a moldagem do avaliador.** Isso não é um defeito de implementação — é a arquitetura de recompensa — e nenhuma fase a questiona.

### 7.5 [MÉDIO-ALTO] Observação posicional sem esquema

`_compute_observation` (`engine/episode.py:375-406`) concatena blocos por posição; o cérebro interpreta por índice. A disciplina append-only mitiga **acréscimo** no fim, mas não remoção, reordenação ou mudança de significado de um bloco — e `sensor_layout()` (`episode.py:421-440`) "só descreve; não altera a observação". `NeuralNetwork.from_dict` rejeita `schema_version != 1` e valida dimensões, mas dimensão igual ≠ semântica igual. Consequência prática: herdar um cérebro entre configurações de sensor diferentes é silenciosamente inválido; o único mecanismo de proteção é a convenção. A branch ataca isso (`InterfaceContract`, `test_interface_contracts.py`, `test_snapshot_interface_contracts.py`), mas na main o problema está aberto — e é pré-requisito da Fase 3 (transferência), não detalhe.

### 7.6 [MÉDIO] As duas branches "key-door" não se conhecem — risco de merge

`key-door` (plano + Fase 0, 80 commits) e `key-door-v2` (a correção key-door de fato: 5 arquivos, +144/−47, reescrita de `phase_validation.py`) divergiram do mesmo tip da main sem compartilhar um único commit. Fundir só uma perde a outra — e nenhuma está fundida, nem há referência a PR em nenhuma das 85 mensagens. Inversão de nomes: a branch chamada `key-door-chat-stall-audit` **não contém a correção key-door**; a correção está na `-v2`. Quem fundir sem resolver a precedência perde trabalho.

### 7.7 [MÉDIO] God classes e fachada sem contrato

`EpisodeRunner` (2.389 linhas, ~60 métodos) e `CoreService` (1.167 linhas, ~50 handlers) concentram, cada uma, ~5 responsabilidades do plano. O plano propõe contratos universais, mas os dois maiores acoplamentos são duas classes que ninguém propõe dividir. Dividir `EpisodeRunner` (observação / decisão / memória / chat / planejamento / publicação) é pré-requisito prático das Fases 1–2, não refatoração cosmética.

---

## 8. Avaliação dos critérios de conclusão

### 8.1 Os 20 critérios globais (§7 do plano) — o que têm de teste na main

| # | Critério (resumido) | Situação na main |
|---|---|---|
| 1 | Nenhuma rota fornece B ou proxy | **Parcial** — caminho autorizado existe na main; fechado só na branch |
| 2 | Toda experiência tem identidade rastreável | **Parcial** — `test_event_envelope.py` só existe na branch |
| 3 | Tipos/campos desconhecidos não descartados silenciosamente | **Sem validação** — teste de observabilidade de tipo desconhecido só na branch |
| 4 | Política uniforme privado/coletivo/restrito | **Parcial** — classificação explícita ampliada na branch |
| 5 | Recebimento→uso distinguíveis | **Sem validação suficiente** — 1 teste de aceite; sem ciclo completo com estados duráveis |
| 6 | Herança recuperável por conteúdo, múltiplas origens | **Parcial** — linhagem coberta; agregado semântico sem escopo (A18) |
| 7 | Sensores/ações com semântica versionada e compatibilidade comprovada | **Parcial** — `test_interface_contracts.py` só existe na branch |
| 8 | Interações gerais decididas pelo indivíduo | **Parcial** — "interações universais" vivem em branch separada, não na main |
| 9 | Espera/investigação não confundidas com inatividade | **Parcial** — regra dos 10 passos testada; defeitos do Módulo 4 sem regressão |
| 10 | Hipóteses testáveis/refutáveis sem apagar evidências | **Sem validação comportamental** — só consulta (`hypothesize_tool_material`), não ciclo de vida |
| 11 | Generalização/transferência em contextos realmente novos | **Sem validação suficiente** — 8 testes estruturais, 0 comportamentais |
| 12 | Objetivos intermediários escolhidos pelo indivíduo sem revelar B | **Parcial** — planos declarados cobertos; escolha autônoma não provada |
| 13 | Recuperação de falhas parciais sem divergência silenciosa | **Parcial** — journal de falhas e recovery só na branch |
| 14 | Snapshots/migrações preservam significado, versão, configuração e identidade | **Parcial** — contrato semântico de snapshot só na branch |
| 15 | Observabilidade explica decisão e consequência | **Parcial** — sem teste ponta a ponta "dada esta decisão, o trace explica por quê" |
| 16 | UI só confirma operações concluídas | **Sem validação em aparelho** — 0 testes instrumentados |
| 17 | Métricas separadas (desempenho, retenção, generalização, transferência, causalidade, plasticidade, evolução) | **Parcial** — agregados e formato testados, não a separação causal |
| 18 | Reprodutibilidade multi-seed com controles e incerteza | **Sem validação suficiente** — benchmark manual, escala mínima (2 seeds, 3 gerações, pop 2) |
| 19 | Escala/expiração preservam dados e evidências | **Parcial** — cargas mínimas; nenhum teste de escala real |
| 20 | Validação real em ARM64/Android | **Não implementado** — 0 testes instrumentados, 0 evidências de aparelho |

**Resumo: 0 de 20 confirmados; 11 parciais; 6 sem validação (suficiente); 1 não implementado; 2 dependem de testes que só existem na branch.** A branch fecha parte dos critérios 1, 2, 3, 4, 7, 13 e 14 — e não está mergeada.

### 8.2 Por que os critérios, como escritos, não são avaliáveis

- **Critérios 1, 3, 4 e 7** (B, tipos desconhecidos, privacidade, semântica versionada) não são testáveis como escritos sem o envelope universal e o `InterfaceContract` — hoje dependem de inspeção. Na main, nenhum deles passa; na branch, passam parcialmente.
- **Critérios 5, 6 e 10** (aceitação, herança consultável, hipóteses refutáveis) pressupõem subsistemas inexistentes — não há como "demonstrar" o que não foi construído. Deveriam ser marcados "não aplicável até a Fase 2/3", não "pendente".
- **Critério 18** (multi-seed, controles, incerteza) é o único que mede se algo foi aprendido — e é o último. Ele precisa virar pré-condição das Fases 3–5, não conclusão da Fase 7.
- **Os portões por fase** são, em geral, bem formulados — exceto o da Fase 0 (propriedade universal, não teste) e o da Fase 6 (verificável só com injeção de falhas, que o plano não agenda até a própria Fase 6).

### 8.3 A suíte de testes, em números honestos

- **Main:** 2.247 testes coletados em 168 arquivos (`pytest --collect-only`, 10,99 s, 0 erros de coleta); 607 parametrizados; 0 `conftest.py`; nenhuma configuração pytest; sem marcadores (`slow`, `integration`); cobertura medida só em 7 arquivos, sem `--fail-under` e sem portão.
- **README/STATUS:** 662 testes, commit `ad11534` (05/12) — correto para aquele commit (663 coletados), **errado como fotografia da main atual** (+1.584 testes em 147 commits). Não existe, no repositório, evidência de execução verde completa sobre o HEAD `962c421b`; o último verde documentado com APK é a CI #608 (648 testes, commit não localizável neste clone).
- **Branch de auditoria:** 2.342 coletados (+98/−3 vs. main); os 3 removidos são exatamente as permissões de orientação a B.
- **CI:** o workflow executa pytest + cobertura só de 7 arquivos; o JUnit/Kotlin foi tornado bloqueante pelo commit `7f7570bf`, mas `STATUS.md`/`OPERATIONS.md` ainda afirmam `continue-on-error: true`. O workflow de benchmark multi-seed é manual (`workflow_dispatch`) e nunca roda automaticamente.
- **Padrão repetido:** testes que provam a regra, não a correção da regra. Ex.: os 23 testes de planejamento provam que a penalidade de 10 repetições funciona como implementada; o Módulo 4 mostra que a política em si pune exploração válida. Um teste que passa não distingue "regra correta" de "regra implementada conforme especificado errado".
- **Integração ponta a ponta:** não há teste que execute percepção → decisão neural real → ação → consequência observada → memória → nova decisão influenciada pela memória em loop fechado com cérebro não-scriptado. O melhor arquivo, `tests/test_integration_consolidation.py` (13 testes), usa cérebros scriptados (`_ScriptedBrain`).

---

## 9. Recomendações de prioridades

Ordem proposta — cada item nomeia o que fazer, por quê e o que o trava hoje.

1. **Congelar a contagem e o portão (imediato, documentação).** Atualizar `README.md`/`docs/STATUS.md` para 2.247 coletados na main `962c421b`, corrigir a descrição do JUnit (bloqueante desde `7f7570bf`), registrar que não há execução verde completa sobre o HEAD atual e executar a suíte completa sobre o HEAD, registrando o resultado. Sem isso, qualquer "N passed" futuro continuará incomparável.
2. **Decidir o destino das duas branches key-door antes de qualquer nova fase (imediato, governança).** Mergear ou rejeitar explicitamente a branch de auditoria (80 commits) **e** a `-v2` (5 commits), resolvendo a precedência entre elas — fundir só uma perde a outra. O fechamento total de B (remoção do caminho autorizado) é decisão de produto e precisa ser tomada antes do merge, não durante. Enquanto isso não acontecer, a main continua afirmando como resolvido o que só está provado fora dela.
3. **Fechar a rota autorizada de B (P0, código).** Portar da branch a proibição de `GoalVectorSensor`/`allow_goal_guidance` (módulo 00-24) e remover `apply_progress_feedback` (`domain/scoring.py:151-180`, sem chamador em produção) ou marcá-lo explicitamente como proibido com teste de ausência de chamadores. Sem isso, o invariante 1 depende de disciplina de configuração.
4. **Trocar denylist por política positiva (P0, arquitetura).** Classificar todo campo/evento/mensagem por classe de acesso (`MISSION_SECRET` por padrão para qualquer coisa derivada de B) e rejeitar o desconhecido. A lista de nomes sempre ficará atrás de um apelido novo — a sonda executada prova isso.
5. **Excluir ou marcar a célula-objetivo no acervo herdado (P0, código + teste).** Não semear o mapa individual com a célula de B, ou marcá-la com proveniência de vitória e excluí-la das features; medir o ganho do mapa herdado como controle.
6. **Sanitizar o `next_observation` da `phase-solution` e o `pending_rewards()` (P1).** Remover a observação do instante da vitória do payload coletivo; aplicar `_agent_safe_payload` a `pending_rewards()`.
7. **Criar o teste de portão da Fase 0 (P1, testes).** Um arquivo, poucos testes, cada um nomeando um contrato fundamental: snapshot preserva namespace/proveniência; produtor genérico sem contexto é recusado; B não é entregável por nenhuma API; registro heterogêneo tem identidade. Hoje o portão é um relatório — e é por isso que ele não fecha.
8. **Alinhar inatividade com a D9 e perdoar a pressão em vez de adiá-la (P1, código + testes).** Comando sem deslocamento (obstruído) não conta como parado; criar a noção de espera justificada antes de cobrar −50; reavaliar o piso de score (−30) diante de uma única penalidade de −50. Exploração válida deve zerar o intervalo de pressão, não acumular dívida; ampliar `valid_exploration` para investigação/observação sem nova célula.
9. **Resolver a contradição do replay (P1, arquitetura).** Decidir se o replay coletivo existe — se sim, definir um formato de evidência sanitizado que ele possa usar; se não, remover `MemoryReplayPolicy` do caminho de decisão em vez de deixá-lo inerte. E, em qualquer caso, memória como entrada/conselho, nunca como substituição da ação neural.
10. **Escrever as regressões que faltam para os defeitos já reproduzidos (P1, testes — ~10 testes pequenos).** D9/−50, microdeslocamento anti-inatividade, pressão sobre exploração válida (Módulo 4); A18 (agregado semântico sem escopo); A21–A23; A36 (round-trip de `ranking_mode` por checkpoint). São exatamente os casos em que "o módulo reproduziu, mas a suíte não trava".
11. **Transacional mínimo antes da Fase 2 (P1, arquitetura — a "Fase 6a").** Journal durável + escrita idempotente + 1 DB canônico por experimento, antes de ampliar a memória coletiva. Incluir `runs/` no backup padrão e fsync nos prefabs.
12. **Um teste de transferência comportamental mínimo (P2, testes).** Treinar/avaliar o mesmo indivíduo em duas fases distintas e afirmar diferença de desempenho vs. controle — mesmo em escala mínima, ele transformaria "generalização" de agregado em comportamento observado. Hoje são 8 testes estruturais e 0 comportamentais.
13. **Dar à CI um portão e uma seleção por área (P2, processo).** `conftest.py` + marcadores (`regressao_b`, `integracao`, `lento`) + `fail-under` num conjunto definido de arquivos; rodar o benchmark multi-seed automaticamente (nem que seja em escala reduzida, numa schedule semanal). Sem isso, a ordem de testes do plano (§8) não é executável.
14. **Dividir a Fase 0, dissolver a Fase 7 em trilha contínua e renomear as fases do plano (P2, governança).** C0–C7, por exemplo, para não colidir com as 25 fases do produto. E proteger o plano mestre contra perda: ele precisa existir na main (ou ser descartado explicitamente), versionado, e não reescrito inteiro a cada commit.

---

## 10. Opinião final: o plano está no caminho correto?

### 10.1 Resposta curta

**Sim, na direção. Não, no formato atual.** O plano está no caminho correto como diagnóstico e como inventário de contratos — e está no caminho errado como programa de execução para um motor de inteligência geral.

### 10.2 O que manteria

- **O diagnóstico.** O segredo de B como propriedade arquitetural (não de configuração), os contratos universais, a separação de níveis de evidência, a honestidade sobre limites. O plano identifica os problemas certos; esta auditoria confirma os centrais com evidência de código.
- **A direção da Fase 0.** Barreira de B, envelope, namespace e contratos semânticos são o trabalho certo — e o trabalho já feito (31 módulos) é real e bem documentado.
- **As boas decisões arquiteturais que já existem na main:** protocolos em `contracts.py`; gate explícito `allow_goal_guidance`; progresso binário; suspensão explícita da penalidade de repetição; append-only da observação e da memória coletiva; validação independente de descoberta; mapa espacial do pesquisador somente-leitura. E o `ranking_mode="stable"`, que deveria virar o padrão — hoje o padrão continua sendo `score`.

### 10.3 O que mudaria

1. **Primeiro fechar o canal funcional, depois investir em envelopes.** A ordem dentro da Fase 0 está invertida em prioridade: fechar `goal_vector`, política positiva de acesso e célula-objetivo herdada antes de investir em namespaces e contratos. A branch já faz a primeira metade; a segunda metade (mapa herdado, `phase-solution`, penalidades) não está em nenhuma das duas branches e é onde mora o risco residual real.
2. **Dividir a Fase 0 em algo fechável, antecipar a atomicidade e dissolver a Fase 7 em trilha contínua** — a ordem proposta no §3.
3. **Trocar o sinal de aprendizagem.** Recompensa externa só por conclusão de missão (binária, como `individual_progress` já faz); todo o resto vira sinal intrínseco gerado pelo próprio agente (erro de predição das suas hipóteses). As penalidades de inatividade/pressão passam a ser *custos do ambiente*, não *recompensa de aprendizagem*. Sem isso, o agente otimiza a moldagem do avaliador, não a missão.
4. **Estabilizar a interface cérebro–mundo com um latente fixo.** Cada tipo de sensor ganha um codificador próprio para um vetor latente de tamanho fixo; o cérebro vê sempre o mesmo tamanho. Sensores novos ganham codificadores novos; cérebros antigos continuam válidos. Sem isso, transferência é sorte.
5. **Plasticidade em vida como componente de primeira classe, antes da Fase 3.** O cérebro muda *durante* o episódio por erro de predição próprio, não só entre gerações. A evolução passa a evoluir a *capacidade de aprender*, não só os pesos.
6. **Memória como entrada, nunca como substituição; um único substrato de memória** (um envelope, um DB canônico por experimento, um ciclo de aceitação) em vez de seis armazenamentos.
7. **Congelar e mergear o trabalho da branch fix — ou descartá-lo explicitamente.** O estado atual (main sem plano, fix com 80 commits) é o maior risco de governança do projeto. E governança do plano precisa virar item do plano: merge, versionamento, congelamento de escopo e proteção contra perda.

### 10.4 Pergunta central — manteria esse plano para transformar o NeuralLinkGame num motor de inteligência realmente geral?

**Não, como está. Manteria a direção e reescreveria o plano em três pontos:**

- **O plano, como está, produz um resolvedor A→B melhor e mais íntegro — não um motor de inteligência geral.** As razões são arquiteturais, não de esforço: (1) o cérebro é um MLP feedforward de dimensionalidade fixa, sem plasticidade em vida; (2) a interface cérebro–mundo é um vetor posicional cuja semântica vive na configuração de sensores; (3) o sinal de aprendizagem é o score do avaliador; (4) hipótese, planejamento e comunicação são nomes sem mecanismo; (5) a ordem das fases protege a integridade, mas não cria a capacidade. Mesmo com as 8 fases perfeitas, o resultado é o mesmo MLP + evolução + memória, com contratos melhores. Nenhuma fase introduz recorrência, plasticidade, atenção, memória de trabalho ou representação semântica do mundo — os ingredientes que separariam "resolvedor" de "motor".
- **O que falta não é mais uma fase — é um segundo cérebro.** O plano distribui "hipótese, planejamento e comunicação" como itens de fase sobre um executor que hoje só sabe mover-se numa grade e receber replay de ação. Um motor geral precisa desses três como subsistemas de primeira classe, com plasticidade em vida e interface latente fixa, antes de falar em ambientes abertos e cooperação.
- **A recomendação final é, portanto, dupla:** (a) executar o plano corrigido (ordem do §3, prioridades do §9) para tornar o sistema atual íntegro — isso vale a pena e o trabalho da Fase 0 prova que a equipe consegue executá-lo; (b) não confundir essa integridade com generalidade — e abrir, em paralelo, o trabalho arquitetural que o plano não contempla (latente fixo, plasticidade em vida, sinal de aprendizagem externo-binário, memória como entrada), com seus próprios critérios de conclusão, antes de declarar que o projeto está no caminho de um motor geral.

**Em uma frase:** o diagnóstico está certo, a Fase 0 é trabalho real, mas o plano precisa ser dividido, reordenado, mergeado — e ampliado com o cérebro que aprende em vida — antes de poder levar o NeuralLinkGame além de um resolvedor A→B.

---

## Apêndice A — Evidências por arquivo (índice)

- **Segredo de B:** `src/neural_link_game/domain/sensors.py:197-237` (`GoalVectorSensor.read`), `:656-665` (`build_sensors_from_config`), `:522-565` (`WorldBoundarySensor`); `src/neural_link_game/engine/phase_loader.py:50-52,89`; `src/neural_link_game/domain/individual_snapshot.py:132-142,171-179,257-260`; `examples/run_a_to_b_population.py:276-295` (sanitização A→B); `tests/test_phase1_goal_leakage_regressions.py` (14 testes).
- **Memória/herança:** `src/neural_link_game/engine/episode.py:1291-1346` (mapa herdado e célula-objetivo), `:779-800` (`phase-solution` + `next_observation`), `:838,845-860` (reward com +2 da vitória), `:1133-1192` (replay substitui ação neural), `:1633-1762` (ingestão coletiva), `:705-753` (inatividade e pressão); `src/neural_link_game/memory/collective_memory.py:601,710-727`; `src/neural_link_game/memory/decision.py:29-176`; `src/neural_link_game/memory/semantic_memory.py:88-146`; `src/neural_link_game/engine/individual_map.py:105-150`.
- **Recompensas/penalidades:** `src/neural_link_game/domain/scoring.py:36-40,82-100,129-180`; `src/neural_link_game/evolution/exploration.py:101-109`; `src/neural_link_game/evolution/evaluation.py:46-56,77,189-196,231`; `tests/test_penalty_regime.py:95-113`; `tests/test_phase2_exploration_penalties_semantic.py` (4 testes).
- **Persistência:** `src/neural_link_game/persistence/backup.py:18-21`; `src/neural_link_game/persistence/prefab_repository.py:99-140`; `src/neural_link_game/memory/world_knowledge.py:264-312`; `src/neural_link_game/service/core_service.py:931-951`; `src/neural_link_game/evolution/coordinator.py:377-386`.
- **Contratos/arquitetura:** `src/neural_link_game/contracts.py`; `src/neural_link_game/domain/brain.py`; `src/neural_link_game/engine/events.py:12-17,52-63`; `src/neural_link_game/engine/world.py:103-105`; `src/neural_link_game/service/core_service.py:167-180,191-197`.
- **Branches:** main `962c421b`; `origin/fix/key-door-chat-stall-audit-2026-12-07` ponta `004c4e9a` (80 commits, 133 arquivos, +11.354/−162); `-v2` ponta `57903402` (5 commits, +144/−47); truncamento `74f9aeed` (620 → 11 linhas) e restauração `004c4e9a` (631 linhas); merges `dc8a538e` e `d116b731` (dez/06, sem PR); squash PR #22 (`4b8c4296`, árvore idêntica ao tip da branch de lifecycle) + PR #23 (`962c421b`).

## Apêndice B — Documentos de trabalho desta auditoria

As cinco frentes, com relatórios completos, estão em `~/workspace/auditoria-neurallinkgame-2026-12-08/`:

- `01-plano-e-modulos.md` — plano mestre e módulos 01–12 (264 linhas)
- `02-branches-e-diff.md` — histórico e diff entre branches (712 linhas, com SHAs e listas integrais)
- `03-vazamento-B-e-invariantes.md` — vazamento de B e invariantes 1–11 (277 linhas)
- `04-testes-e-validacao.md` — testes, validação e critérios de conclusão
- `05-arquitetura-e-riscos.md` — arquitetura, integração e riscos

## Apêndice C — Limites desta auditoria

- A suíte completa **não** foi executada por esta auditoria (apenas `pytest --collect-only` na main e na branch); as classificações baseiam-se na leitura do código dos testes e nos registros de execução dos próprios módulos. Contagens "N passed" citadas são alegações dos documentos, salvo onde indicado como medido por coleta.
- Nenhum teste em aparelho Android, benchmark físico ou experimento de aprendizagem foi executado.
- A causa do truncamento do MASTER-PLAN em `74f9aeed` não pode ser determinada pelo histórico — registra-se apenas o fato.
- A existência de PRs abertos para as branches key-door não pode ser verificada pelo clone local — só pela interface/API do GitHub.
- Os sublevantamentos de sensores, memória e persistência usaram numeração própria dos invariantes em um caso; este relatório segue a ordem da missão §5 e registra a divergência no relatório da fatia 03 (§17).
