# Auditoria independente — Fatia 01: Plano mestre e notas dos módulos

**Projeto:** NeuralLinkGame — `Kyra2214/NeuralLinkGame`
**Data da auditoria:** 2026-12-08
**Escopo desta fatia:** somente o plano mestre (`MASTER-PLAN`) e as notas de módulos em `audit-notes/` — localização exata, conteúdo, extração do diagnóstico/fases/alegações e contradições internas com `README.md`, `REGRAS_DO_PROJETO.md` e `docs/STATUS.md`.
**Método:** clone somente-leitura em `/tmp/nlg-plan` (`git fetch --all`), leitura integral do `MASTER-PLAN` (631 linhas) na branch onde ele existe, leitura integral dos `module-01.md` a `module-12.md` (1.791 linhas, idênticos em `main`, `fix/...` e `-v2`) e dos títulos/estrutura dos 31 relatórios `module-00-*.md`. Nenhum arquivo do repositório foi alterado; nenhum teste foi executado por esta fatia (os números de testes abaixo são os **alegados** nos próprios documentos, não revalidados aqui).
**Convenção de citação:** `arquivo@branch:linha` ou commit SHA. Linhas do MASTER-PLAN referem-se à versão da ponta da branch `fix/key-door-chat-stall-audit-2026-12-07` (commit `004c4e9a`).

---

## 1. Onde está o MASTER-PLAN — localização exata

| Item | Verificação |
|---|---|
| Arquivo | `audit-notes/MASTER-PLAN-consolidated-architecture-audit-2026-12-07.md` (631 linhas, 65.079 bytes na ponta da branch) |
| **Ausente em `main`** | `git ls-tree -r origin/main -- audit-notes/` lista apenas `module-01.md` … `module-12.md` (12 arquivos). O MASTER-PLAN **não existe na `main`**. |
| **Ausente em `-v2`** | `origin/fix/key-door-chat-stall-audit-2026-12-07-v2` (ponta `57903402`, 2026-12-07 13:02:56 -0300, 5 commits à frente da `main`, só correção key-door/editor) também só tem `module-01.md` … `module-12.md`. A `-v2` **não é** uma branch de auditoria do plano. |
| **Presente somente em** | `origin/fix/key-door-chat-stall-audit-2026-12-07`, ponta `004c4e9a` ("Restore complete audit master plan", 2026-12-08 11:54:56 UTC = 08:54:56 -03, ~2 min antes do início desta auditoria). |
| Criação | `37bfa748` ("docs(audit): consolidate architecture findings and correction plan", 2026-12-07 17:43:53 -0300), 368 linhas. |
| Crescimento | 34 commits tocaram o arquivo; cresceu ~2 linhas por módulo implementado: 368 (37bfa748) → 620 (`10c121dd`, 2026-12-08 11:52:14 UTC). |
| **Truncamento e restauração** | O commit imediatamente anterior à ponta, `74f9aeed` ("Audit durable EventBus failure journal", 2026-12-08 11:54:28 UTC), **reduziu o arquivo de 620 para 11 linhas** — restou apenas a seção do módulo 0.31. O commit seguinte, `004c4e9a`, o restaurou com 631 linhas (620 + 11 da seção 0.31). Não houve `git log --diff-filter=D` para o arquivo: a perda foi por sobrescrita, não por deleção. Quem fizer checkout de `74f9aeed` perde o plano quase inteiro. |
| Base declarada no cabeçalho | `a5a8bca1a118d84dc62c6ae38c66299ac6130dae` — commit `docs(audit): inspect semantic generalization and transfer` (2026-12-07 17:26:17 -0300). **Não é ancestral da `main`** (`git merge-base --is-ancestor` falha); só existe na branch `fix/...` (commit nº 43 dos 80 à frente da `main`). |
| Divergência da branch | `merge-base(origin/main, origin/fix/...) = 962c421b` (ponta da `main`, 2026-12-07 08:41:34 -0300). A branch `fix/...` tem **80 commits à frente da `main`**, com `+3.029/−162` linhas em `src`+`tests` (55 arquivos). **Nenhum** desses 80 commits toca `README.md`, `REGRAS_DO_PROJETO.md` ou `docs/STATUS.md`. |
| `audit-notes/` por branch | `main`: 12 arquivos. `fix/...`: **90 arquivos** — MASTER-PLAN + 31 `module-00-*.md` + 12 `module-01..12.md` + 44 `audit-update-*.md` + `audit-final-cross-document-contract-consistency-2026-12-07.md` + `universal-learning-interaction-regression-contract-2026-12-07.md`. |
| Referências ao plano | `git grep MASTER-PLAN` em `README.md`, `docs/STATUS.md` e `REGRAS_DO_PROJETO.md` na branch `fix/...`: **zero ocorrências**. Nenhum documento canônico do projeto aponta para o plano. |

**Consequência direta:** o plano mestre que deveria ser "referência única para uma futura fase de implementação" (`MASTER-PLAN@fix:11`) existe em **uma única branch não mergeada**, sem nenhuma referência a partir da documentação canônica, e já sofreu uma perda quase total seguida de restauração no mesmo dia.

---

## 2. O que o MASTER-PLAN diz — extração fiel

### 2.1 Identidade e limites declarados

- Data 2026-12-07; branch `fix/key-door-chat-stall-audit-2026-12-07`; base `a5a8bca1…`; escopo: "consolidação documental das auditorias existentes. Nenhuma correção de produção ou teste foi iniciada." (`MASTER-PLAN@fix:1-7`)
- "Este documento não autoriza nem executa alterações de código." Lista de proibições: não alterar código, testes, configuração de experimentos, migrações, bancos, CI, PR, merge, `main`, dados de experimentos. (`MASTER-PLAN@fix:13-21`)
- Inventário: 45 documentos antes do relatório final de consistência + 1 aprofundamento de generalização/transferência = **46 documentos de auditoria**; "não representa 46 defeitos independentes: há sobreposição, refinamento e contratos compartilhados." (`MASTER-PLAN@fix:22-24`)
- "A auditoria foi predominantemente estática. As propostas de testes descritas nos relatórios não devem ser interpretadas como testes executados ou comportamento validado em runtime." (`MASTER-PLAN@fix:24`)
- Verificação aritmética desta fatia: 44 arquivos `audit-update-*.md` + MASTER-PLAN + `universal-learning-interaction-regression-contract-2026-12-07.md` = **46** — a conta fecha, mas o plano **não lista** quais são os 46 documentos e **nunca cita** nominalmente nenhum `audit-update-*` nem os `module-01..12.md` (grep: 0 ocorrências).

### 2.2 Princípios inegociáveis (§2)

- **§2.1 Missão e segredo de B:** B define o sucesso externo, não o caminho/ritmo/prioridades/currículo; o avaliador pode conhecer B; o indivíduo não pode receber coordenada, direção, distância, rota, mapa privilegiado, dica de proximidade ou proxy; a regra vale no caminho padrão **e** nas APIs genéricas, snapshots, sensores, memória, mensagens, herança, observabilidade e recuperação; objetivos intermediários autônomos não podem ser canal indireto para B. (`MASTER-PLAN@fix:28-35`)
- **§2.2 Autonomia e exploração:** esperar/observar/investigar/testar hipótese/interagir/planejar/revisar são atividades potencialmente válidas; ausência de deslocamento não prova improdutividade; ninguém deve ser forçado a seguir rota herdada; não introduzir `goal_vector` ou `apply_progress_feedback` como atalhos. (`MASTER-PLAN@fix:36-42`)
- **§2.3 Aprendizagem e herança:** experimentos isolados; herança transmite conhecimento/evidências/limites/proveniência, não impõe caminhos; receber ≠ aceitar ≠ compreender ≠ usar ≠ eficaz; hipótese/evidência/confiança/fato são estados diferentes; não descartar silenciosamente tipos/campos desconhecidos. (`MASTER-PLAN@fix:43-49`)
- **§2.4 Precisão científica:** 10 níveis separados (componente implementado → … → causalidade sustentada por controles). "Nunca declarar um nível superior com base apenas na evidência de um nível inferior." (`MASTER-PLAN@fix:50-64`)

### 2.3 Diagnóstico executivo (§3) — problemas alegados

Padrões de risco recorrentes (§3, `MASTER-PLAN@fix:65-81`): fluxos baseados em allowlists de nomes de eventos/tipos; informação armazenada sem chegar a decisão neural; herança só por sinais agregados sem recuperação do conteúdo; compatibilidade nominal de sensores/ações confundida com semântica; regras automáticas confundidas com decisão consciente; evidência de resultado confundida com atribuição causal; persistência parcial/falha silenciosa multi-subsistema; snapshots/migrações que preservam dimensões, não significado; métricas de sucesso confundidas com aprendizagem/transferência/cooperação; divergência entre estado real do serviço e estado da UI.

Achados de maior risco (§3.1, `MASTER-PLAN@fix:82-102`):

| Prioridade | Área | Risco consolidado |
|---|---|---|
| P0 | Segredo de B | API genérica permite caminho de configuração que pode expor orientação de objetivo, embora **não tenha sido encontrado vazamento no fluxo A→B padrão auditado** |
| P0 | Eventos e aprendizagem | Experiências relevantes podem ser filtradas, não classificadas, não entregues ou não incorporadas |
| P0 | Integridade transacional | Falhas de flush/commit e operações multi-DB podem perder mensagens ou deixar estado parcial |
| P0 | Recuperação e isolamento | Checkpoints/snapshots não carregam universalmente identidade, revisão e proveniência suficientes |
| P1 | Percepção e ação | Sem contrato geral de investigação/interação; sensores resumem excessivamente o mundo |
| P1 | Aceitação de conhecimento | Sem ciclo durável e simétrico de examinar/aceitar/ignorar/adiar/revogar |
| P1 | Herança semântica | Relações herdadas podem alimentar agregados sem serem recuperáveis por consulta específica |
| P1 | Aprendizagem causal | Sem ciclo universal de hipótese/previsão/intervenção/consequência/revisão |
| P1 | Planejamento e autonomia | Planejamento curto e agenda de objetivos predominantemente externa |
| P1 | Extensibilidade | Catálogo customizado não garante loader, sensores, affordances e ações genéricos |
| P1 | Diagnóstico | Falta correlação universal observação→decisão→ação→evento→consequência |
| P2 | Escalabilidade | Episódios/trajetórias/exportações/expiração podem materializar grandes volumes em memória |
| P2 | Avaliação | Benchmarks não isolam aprendizagem individual, herança, mutação, seleção e acaso |
| P2 | Android/UI | Operações locais podem declarar sucesso ou limpar estado após falha do serviço |

Nota do próprio plano: "P0/P1/P2 são prioridades propostas …, não classificações oficiais já aprovadas no código." (`MASTER-PLAN@fix:103`)

### 2.4 Contratos que precisam existir (§4)

- **4.1** Envelope universal de experiência/evento: identidade global (experimento, execução, episódio, tick, sequência), ator/alvo/objeto/ferramenta, decisão/tentativa, ação solicitada/aceita/executada/efeito, antes/depois, consequência, origem/produtor/testemunhas/evidências, **classe de acesso** (pública/coletiva, individual/privada, restrita, segredo da missão), confiança/incerteza/versões. Tipos novos preservados e tratados de forma observável. (`MASTER-PLAN@fix:105-123`)
- **4.2** Contrato de decisão/ação: mover/orientar, esperar/observar, investigar, interagir/coletar/carregar/soltar/empurrar/ativar/usar ferramenta, consultar memória, formular/testar hipótese, pedir/responder ajuda, selecionar/revisar foco e objetivo intermediário. Registrar separadamente intenção, tentativa, aceitação, execução, efeito e percepção da consequência. (`MASTER-PLAN@fix:124-137`)
- **4.3** Sensores e ações versionados: nome estável, versão semântica, significado por dimensão, unidade/normalização/intervalo, parâmetros, política de acesso, compatibilidade/migração, origem. Igualdade de nome+tamanho **não** é compatibilidade. (`MASTER-PLAN@fix:138-151`)
- **4.4** Memória/aceitação/proveniência: estados duráveis disponível → entregue → examinado → aceito/rejeitado/adiado → interpretado → incorporado → recuperado → usado, com revogação/revisão. Um único `original_source_id` não representa conhecimento consolidado de várias fontes. (`MASTER-PLAN@fix:152-160`)
- **4.5** Hipóteses/causalidade: observação → pergunta/hipótese → predição registrada **antes** do teste → intervenção → consequência → atribuição com incerteza → confirmação/restrição/refutação/suspensão. (`MASTER-PLAN@fix:161-167`)
- **4.6** Objetivos/planejamento: agenda intermediária pertence ao indivíduo; distinguir foco imediato, curto prazo, médio/longo prazo, condição de revisão, espera deliberada, custo/risco; não punir revisão coerente de plano como indecisão. (`MASTER-PLAN@fix:168-182`)
- **4.7** Integridade/recuperação/isolamento: namespace por registro; protocolo de commit/rollback ou journal multi-DB; falha de persistência não limpa fila sem registro durável; checkpoint com identidade/revisão/esquema/código/configuração/hash/proveniência; compatibilidade semântica na recuperação; lock/CAS; expiração arquiva integralmente antes de excluir. (`MASTER-PLAN@fix:183-193`)
- **4.8** Observabilidade/reconciliação: trilha observação → memória → foco/consulta → saída neural → decisão → ação → evento → consequência → percepção posterior → aprendizagem; diagnóstico de parada distingue espera/planejamento/falta de affordance/ação inválida/colisão/bloqueio/falha/ausência de percepção/escolha deliberada; UI só confirma após confirmação do serviço. (`MASTER-PLAN@fix:194-202`)

### 2.5 As 8 fases (§5) — objetivo, dependências e portão de saída

A ordem é declarada "uma dependência arquitetural. Não é autorização para começar agora." (`MASTER-PLAN@fix:203-206`)

| Fase | Objetivo (itens) | Dependências / ordem | Portão de saída declarado |
|---|---|---|---|
| **0 — Regras, barreiras e contratos comuns** (`@fix:207-215`) | 1. Formalizar invariantes do segredo de B em todos os caminhos. 2. Envelope universal, identidade e classificação de acesso. 3. Namespace e isolamento por experimento. 4. Semântica/versionamento de sensores, ações, snapshots e mensagens. 5. Política de falhas observáveis e integridade transacional. | Base de todas as demais; nada das fases 1–7 deveria começar antes do portão. | Nenhuma API genérica viola regra normativa; todo dado tem identidade, classificação e versão; tipo desconhecido não desaparece silenciosamente. |
| **1 — Percepção, decisão e interação** (`@fix:216-224`) | 1. Inventariar dimensões sensoriais efetivas por corpo/configuração. 2. Contrato genérico de propriedades/estados/affordances. 3. Decisões neurais gerais (investigar/interagir/esperar/consultar). 4. Correlacionar intenção/tentativa/execução/efeito. 5. Saúde, inventário, contato e consequência. | Depende dos contratos da Fase 0 (envelope, semântica versionada). | Indivíduo recebe informação suficiente para distinguir situações relevantes e pode escolher ações; regras automáticas não são contadas como decisão neural. |
| **2 — Experiência, memória e comunicação** (`@fix:225-233`) | 1. Conectar evento universal ao episódio e memória individual. 2. Remover perdas por allowlists rígidas. 3. Estado durável de entrega/exame/aceitação/recusa/adiamento. 4. Unificar políticas de mensagens sem expor dados privados ou B. 5. Conhecimento herdado consultável por conteúdo e proveniência. | Depende do envelope (Fase 0) e do contrato de decisão (Fase 1). | Cada experiência relevante rastreável até o destinatário; cada decisão de conhecimento auditável. |
| **3 — Aprendizagem, hipótese e transferência** (`@fix:234-242`) | 1. Distinguir memória externa, recuperação, plasticidade e evolução genética. 2. Hipótese/predição/intervenção/revisão. 3. Atributos/conceitos sem taxonomia fechada. 4. Confiança, independência de fontes, evidência contraditória. 5. Validar transferência em entidades/contextos novos, registrando uso efetivo. | Depende das Fases 0–2 (envelope, aceitação, proveniência). | Retenção, generalização, transferência e causalidade como métricas separadas e demonstradas. |
| **4 — Autonomia, agenda e planejamento temporal** (`@fix:243-251`) | 1. Separar missão externa de agenda individual. 2. Objetivos intermediários próprios. 3. Percepção temporal (duração, sequência, espera). 4. Planejamento hierárquico e revisão por evidência. 5. Exploração legítima não confundida com inatividade. | Depende das Fases 0–3. | Indivíduo escolhe como investigar e organizar seu trabalho sem receber pistas sobre B. |
| **5 — Ambiente extensível e cooperação** (`@fix:252-260`) | 1. Unificar catálogo/loader/propriedades/affordances/sensores/ações. 2. Fallback genérico observável para entidades/mecânicas novas. 3. Comunicação com destinatário, confirmação e estado de compreensão sem presumir aceitação. 4. Escolha/negociação de papéis/tarefas. 5. Segredo de B em toda coordenação. | Depende das Fases 0–4. | Conteúdo novo não exige alteração espalhada em listas fixas; cooperação demonstrada no executor real, não só em protótipos. |
| **6 — Atomicidade, recuperação e interface** (`@fix:261-269`) | 1. Tick populacional e persistência recuperáveis. 2. Falhas injetadas em cada fronteira transacional. 3. Reconciliação UI/serviço. 4. Snapshots vinculados a fase/revisão/configuração/código. 5. Continuidade após reinício e falha parcial. | Depende das Fases 0–5; na prática, parte do item 5 da Fase 0 já foi antecipada nos módulos 0.10–0.15 (ver §4). | Nenhuma operação declara sucesso após falha; recuperação mantém estados coerentes e isolados. |
| **7 — Validação científica, escala e Android** (`@fix:270-280`) | 1. Consolidar testes unitários por contrato, sem duplicação. 2. Integração com `EpisodeRunner` real. 3. Testes multi-geração/herança/isolamento. 4. Controles: sem memória, com memória, com herança, mutação, seleção, acaso. 5. Multi-seed, intervalos de incerteza, tamanho de efeito, amostras adequadas. 6. Carga/memória/persistência/exportação/expiração. 7. Termux/ARM64, CI e aparelho Android. | Depende de todas as anteriores. | Evidência reproduzível de comportamento, aprendizagem, generalização e estabilidade. "CI verde é necessário, mas não suficiente." |

**Matriz de rastreabilidade (§6, `@fix:281-301`):** 16 domínios (eventos/episódios, chat/conhecimento coletivo, herança/linhagem, percepção/sensores, ações/objetos, física/causalidade, curiosidade/atenção, memória/retenção, planejamento/objetivos, cooperação, ambiente aberto, persistência/recuperação, observabilidade, interface Android, escala, avaliação científica), cada um com contrato a satisfazer e evidência mínima futura.

**Critérios globais de aceite (§7, `@fix:302-326`):** 20 itens — nenhum vazamento de B ou proxy por nenhuma rota; toda experiência rastreável; tipos/campos desconhecidos não descartados; política uniforme de dados privados/coletivos/restritos; estados de recebimento→uso distinguíveis; herança recuperável por conteúdo com múltiplas origens; semântica versionada comprovada; interações gerais decididas pelo indivíduo; espera/investigação não confundidas com inatividade; hipóteses testáveis/refutáveis sem apagar evidências; transferência em contextos realmente novos; objetivos intermediários sem revelar B; recuperação de falhas parciais sem divergência silenciosa; snapshots/migrações preservam significado/versão/configuração/identidade; observabilidade explica decisão e consequência; UI só confirma operações concluídas; métricas separadas (desempenho, retenção, generalização, transferência, causalidade, plasticidade, evolução); resultados reproduzíveis multi-seed com controles e incerteza; escala/expiração preservam dados; validação real em ARM64/Android.

**Backlog de validação (§8, `@fix:327-343`):** centenas de casos propostos nos relatórios individuais, a normalizar em suíte única por contrato; ordem de testes: (1) invariantes/contratos puros, (2) persistência/migração/isolamento, (3) ciclo evento/experiência, (4) percepção/decisão/ação no executor real, (5) memória/aceitação/herança multi-geração, (6) causalidade/transferência controladas, (7) cooperação/falhas parciais, (8) escala/exportação, (9) UI/Termux/CI/aparelho. Cada teste futuro deve declarar requisito, cenário, evidência, resultado esperado, camada, seed/configuração e falha que detecta. "Testes estruturais não podem ser usados como prova de aprendizagem comportamental."

**Riscos abertos (§9, `@fix:344-354`):** auditoria estática, frequência real dos defeitos não confirmada em execução; relatórios baseados em inspeções anteriores, a revalidar no SHA exato; suíte não executada na consolidação; desempenho/memória/Android não medidos novamente; **vazamento de B não demonstrado no fluxo A→B padrão** (só rota de API/configuração); **vazamento entre experimentos não demonstrado** (só dependência de isolamento por diretório/manager); hipóteses de perda em carga/concorrência/falha dependem de estresse e injeção de falhas; severidades e ordem são propostas e podem mudar após revalidação.

### 2.6 §10 — Estado e autorização: o que foi implementado (Fase 0, módulos 00-01 a 00-31)

O §10 (`MASTER-PLAN@fix:355-631`) é a única parte do plano que cresceu após a consolidação: 31 unidades incrementais, **todas da Fase 0**, com a **Fase 0 permanecendo aberta** do início ao fim (12 ocorrências da frase "Fase 0 permanece aberta", última na linha 631). Nenhuma fase 1–7 foi iniciada segundo o próprio plano.

| Módulo | Título / alegação central | Regressão alegada (focada; suíte completa quando citada) | Estado alegado |
|---|---|---|---|
| 00-01 | Barreira do segredo de B na memória coletiva — amplia allowlist de aliases (`goal_vector`, `goal_position`, `goal_direction`, `goal_distance`, `target_position`, `destination`, `waypoint`, aninhados) | 34 passed | Concluído; falta política positiva por classificação de acesso para campos desconhecidos (pendente p/ 0.2) |
| 00-02 | Envelope universal de evento e classificação de acesso (contrato puro em `WorldEvent`) | 22 passed | Concluído como contrato puro; propagação automática a produtores/episódios/memórias **não** concluída |
| 00-03 | Identidade de episódio no fluxo real (`World` + `EpisodeRunner`) | 21 passed | **Parcial**; `experiment_id`, ator/alvo, decisão/ação e persistência pendentes |
| 00-04 | Persistência do envelope no registro episódico (`EpisodeRecorder` via `WorldEvent.to_dict()`) | 53 passed | Concluído; origem ainda precisa preencher ator/alvo/decisão/ação universalmente |
| 00-05 | Namespace e isolamento de memória (`PopulationMemoryManager` persiste `experiment_id`, rejeita anexação retroativa a legados) | 171 passed, 19 subtests | **Parcial**; construtores diretos ainda dependem de caminhos distintos |
| 00-06 | Namespace e classificação na fronteira da memória coletiva (`WorldKnowledgeMemory`) | 207 passed, 19 subtests | **Parcial**; `CollectiveMemory`/`CollectiveExperienceDeposit` ainda por caminho — fechado no 00-07 |
| 00-07 | Namespace direto em `CollectiveMemory` e `CollectiveExperienceDeposit` | 55 passed; suíte 2.278 passed, 33 subtests | Concluído. Nota: "o plano não define numeração formal 0.7" — numeração apenas sequencial |
| 00-08 | Propagação explícita de identidade na origem (`World.emit_event`, `EpisodeRunner`) | 62 passed; suíte 2.281 passed, 33 subtests | Concluído |
| 00-09 | Semântica e versionamento de sensores, ações e perfis (`SensorDescriptor`/`InterfaceContract`, `BodyProfile`, `*_vN`) | 127 passed | Concluído; legados sem contratos aceitos como fallback explícito, não como conformidade |
| 00-10 | Recuperação observável do despacho de eventos (`EventBus`, `DispatchFailure`, `retry_failed()`) | 25 passed | Concluído como 1ª unidade do item 5 da Fase 0; journal ainda **em memória** |
| 00-11 | Recuperação de flush/close da memória coletiva | 36 passed; suíte 2.290 passed, 33 subtests | Concluído; sem atomicidade distribuída entre bancos principal/chat |
| 00-12 | Observabilidade de commit parcial multi-arquivo (`PartialCommitError`) | 37 passed; suíte 2.291 passed | Concluído; sem journal/outbox nem reconciliação automática |
| 00-13 | Journal de operação e recuperação idempotente multi-arquivo (tabela `world_knowledge_operations`) | 38 passed; suíte 2.292 passed | Concluído; sem atomicidade distribuída nem retry automático de operação ambígua |
| 00-14 | Recuperação do arquivamento em depósito separado (TTL/`CollectiveExperienceDeposit`) | 53 passed; suíte 2.293 passed | Concluído |
| 00-15 | Correlação operação↔cursor de arquivamento (journal `archive_operations`) | 14 passed; suíte 2.294 passed | Concluído |
| 00-16 | Observabilidade de tipos de mensagem desconhecidos (`unhandled_collective_messages`) | 58 passed | Concluído no recebimento; **confirmada** lacuna da Fase 2: `transition-evidence` ainda convertido diretamente em memória individual sem ciclo durável de exame/aceitação — documentada, não implementada |
| 00-17 | **Revalidação do portão integrado — Fase 0 permanece aberta** | — (nenhum código/teste alterado); suíte 2.295 passed, 33 subtests | Gate review: 4 lacunas listadas (snapshots sem namespace/proveniência vinculante; produtores genéricos sem contexto obrigatório; autorização de orientação de B não vinculante; registros heterogêneos sem identidade/classificação/versão por registro) |
| 00-18 | Identidade/proveniência de snapshots/checkpoints (`IndividualSnapshot`, `FileIndividualRepository`, `FileGenerationCheckpointRepository`, `allow_legacy=True`) | 47 passed; suíte 2.297 passed | Concluído; não fecha política vinculante anti-B nem contexto obrigatório em produtores |
| 00-19 | Modo normativo de contexto em produtores genéricos (`EventBus(require_context=True)`) | 14 passed; suíte 2.299 passed | Concluído como barreira verificável; **não ativado globalmente** (fluxo real não recebe `experiment_id` uniformemente) |
| 00-20 | Propagação do contexto canônico aos episódios gerenciados (`CoreService`→`PopulationFactory`→`EpisodeRunner`/`World`/`EventBus`) | 42 passed; suíte 2.300 passed | Concluído no fluxo gerenciado principal; produtores/tabelas heterogêneos pendentes |
| 00-21 | Identidade por registro na memória episódica (`EpisodeMemoryRepository` schema 2) | 71 passed; suíte 2.301 passed | Concluído por linha; uso standalone sem identidade continua possível; nem toda integração usa o `experiment_id` do `CoreService` |
| 00-22 | Repositório episódico no fluxo gerenciado (`CoreService._build_coordinator()` passava a não injetar o repositório; corrigido) + callback `lambda` não serializável substituído | 74 passed; suíte 2.304 passed | Concluído, com teste de integração de 2 gerações reais |
| 00-23 | **Reavaliação integrada do portão — Fase 0 permanece aberta** (HEAD `03acdd63`) | Baterias focadas 72/115/109/51/26 passed p/ os 5 contratos | Gate review: 5 lacunas restantes — (1) autorização genérica ainda pode conduzir sensores de direção/distância/proximidade de B à rede; (2) classificação `World` default PUBLIC, envelopes importados sem validação universal; (3) `WorldKnowledgeMemory` do `CoreService` sem `experiment_id`, exportação episódica sem validação; (4) contratos semânticos não serializados em snapshots, mensagens cooperativas sem versão semântica; (5) classificação multi-arquivo, recuperação durável de falhas do `EventBus`, retomada após lifecycle ilegível |
| 00-24 | Barreira vinculante de segredo de B — `GoalVectorSensor`: `allow_goal_guidance=true` rejeitado em `PhaseLoader`, fábrica de sensores e restauração de snapshots; `goal_vector`/`proximity(goal)` não configuráveis; leitura direta falha | 75 passed; suíte 2.307 passed | Concluído "nos caminhos testados"; legados que pedem orientação de goal agora falham visivelmente |
| 00-25 | Classificação explícita nos eventos de `World` — removido default `PUBLIC` silencioso em modo gerenciado; 36/36 chamadas internas a `emit_event()` com classificação explícita (auditoria AST); zonas GOAL = `MISSION_SECRET` | 88 passed; suíte 2.309 passed | Concluído no produtor `World` gerenciado; eventos de bootstrap pré-contexto sem reescrita retroativa |
| 00-26 | Namespace experimental da memória coletiva gerenciada (`CoreService._new_session()` → `WorldKnowledgeMemory` com `experiment_id`; opt-in restrito de adoção de legado em arquivo único) | 39 passed; suíte 2.312 passed | Concluído |
| 00-27 | Validação de identidade na exportação episódica (`export_json()` valida cada linha via `_validate_loaded_experiment()`) | 89 passed; suíte 2.314 passed | Concluído |
| 00-28 | Validação estrutural do `record_json` episódico (JSON estrito, envelope `episode_record` schema v1, conflito de identidades = erro observável) | 85 passed; suíte 2.331 passed | Concluído; não valida semanticamente cada evento/ação; não altera `save_episode()` |
| 00-29 | Contratos semânticos em snapshots individuais (`IndividualSnapshot` persiste `InterfaceContract`s; restauração compara assinatura canônica) | 12 passed; ampliada 68 passed; suíte 2.335 passed | Concluído; legados sem contratos aceitos só como compatibilidade explícita |
| 00-30 | Contrato semântico do payload cooperativo (`TeamMessage.payload_contract`, `CooperativeDecisionCodec` rejeita contrato incompatível) | 84 passed; suíte 2.340 passed | Concluído; não fecha envelope universal de todas as mensagens |
| 00-31 | Journal recuperável de falhas do `EventBus` (`failures_snapshot()`/`restore_failures_snapshot()`, `DispatchFailure` serializável) | 23 passed; suíte 2.342 passed | Concluído; **sem persistência automática, atomicidade distribuída ou retry automático** — o chamador deve armazenar o journal |

**Progressão da suíte completa alegada no §10:** 2.278 (0.07) → 2.281 (0.08) → 2.290 (0.11) → 2.291 → 2.292 → 2.293 → 2.294 → 2.295 (0.17, gate review) → 2.297 → 2.299 → 2.300 → 2.301 → 2.304 → 2.307 → 2.309 → 2.312 → 2.314 → 2.331 → 2.335 → 2.340 → **2.342 passed, 33 subtests** (0.31). Monotônica crescente — internamente coerente como série. O salto 2.314→2.331 entre 0.27 e 0.28 (+17) não é explicado no texto do plano (a regressão focada do 0.28 foi de 85 testes); esta fatia não verificou a causa — registra apenas como ponto a confirmar por quem validar código/testes.

**Fases 1–7:** nenhuma unidade de implementação registrada no §10; o plano não declara nenhuma delas iniciada.

---

## 3. Os módulos 01–12 — o que são e o que alegam

### 3.1 Natureza: uma auditoria anterior e distinta do plano de correção

- Os `module-01.md` … `module-12.md` **não são módulos do plano de correção**. São relatórios da **segunda auditoria independente de 2026-12-06**, branch `audit/second-independent-2026-12-06`, base de código auditada `8b27be2dad716c8d9240c71eeb4e62854f3f193d` ("docs(audit): close independent audit corrections").
- São **idênticos** em `origin/main`, `origin/fix/key-door-chat-stall-audit-2026-12-07` e `origin/fix/key-door-chat-stall-audit-2026-12-07-v2` (`git diff` vazio nos três pares). Não há "branch mais completa" para eles: qualquer uma serve, e todas refletem o estado de **2026-12-06, anterior** à implementação da Fase 0 (07–08/12).
- **Nenhum dos 12 módulos corrigiu código**: todos são auditorias de achados somente-leitura. As "correções" que alguns citam como confirmadas já estavam presentes na árvore `8b27be2…` e foram apenas revalidadas.
- **Módulo 13 permanece pendente e não iniciado** (`audit-notes/module-12.md@origin/main:18,134`; também `module-10.md:141`, `module-11.md:99`).
- Veredito geral: **11 dos 12 módulos concluem "parcialmente conforme"**; só o módulo 11 conclui "conforme nos cenários auditados, sem achado novo".

### 3.2 Extração por módulo

| Módulo | Escopo | HEAD auditado (branch `audit/second-independent-2026-12-06`) | Veredito | Achados novos | Testes executados (alegados) |
|---|---|---|---|---|---|
| 01 — Documentação e contratos | Docs, defaults, contratos públicos, decisões, contradições | `8b27be2…`; checkout `2b58255` | Parcialmente conforme | **DOC-01** (README:37 aponta `main` em `ad11534` 2026-12-05, versão auditada é `8b27be2`); **DOC-02** (`CHANGELOG` trata o parent `ae710fff…` como SHA final, o efetivo é `8b27be2…`); **DOC-03** (`DECISIONS.md:511`: comunicação ativa para "cinco indivíduos", default atual é dez); **DOC-04** (`ScorePolicy.repeated_cell` segue −30 e serializado, API suspensa com `RuntimeError` — ambiguidade de contrato); **DOC-05** (help do executor A→B promete que `contextual` "desliga −50/pressão", correção removeu a supressão) | **0 pytest** (pytest não instalado; 2.212 testes alegados em docs tratados só como evidência histórica); scripts `check_code_docs_separation.py`/`check_core_boundaries.py` e `compileall` passaram |
| 02 — Mundo, terreno e movimentação | Coordenadas, movimento, colisão, obstáculos, sincronização trajetória/célula | `8b27be2…`; checkout `0dc1ef0` | Parcialmente conforme | **M2-01** (média/alta p/ fases do editor com rotação): `build_grid_phase` calcula `Transform2D` pelo centro da footprint rasterizada, colisor mantém dimensões originais — bloco 2×1 a 37,5° deslocado em (+0,5; −1,0). A01 (escala de movimento) **não reproduzido** (sonda: 0,1 un/tick) | 8 testes `unittest`, todos OK; sondas independentes |
| 03 — Sensores, observação e planejamento | `RaySensor`, `goal_vector`, configurações, planejamento, observação herdada | `8b27be2…`; checkout `94c8fed` | Parcialmente conforme | **M3-01** (alta em caminhos alternativos): `RaySensor` ignora só `entity_type`; `CircularZone` com `ZoneKind.GOAL` de outro tipo é detectada, revelando direção/distância de B. **M3-02** (alta): `_sensor_from_dict` na restauração de snapshot reconstitui `GoalVectorSensor` sem autorização da fase — vetor real até B reproduzido. A02 **parcial**; A09 não reproduzido | 19 testes `unittest`, todos OK |
| 04 — Exploração, pressão e penalidades | Pressão, D9, repetição, inatividade −50, −30 suspenso, herança espacial | `8b27be2…`; checkout `a5a680e` (primeira inspeção na `main` em `6dca6f5`) | Parcialmente conforme; "não é aprovação integral" | **A14** (média): pressão global −10 mesmo com exploração válida p/ o indivíduo (células novas p/ si, não p/ o global). **A15** (alta): descoberta global perto da origem reduz intervalo (distância/2) a 1 passo e −10 passa a ser aplicado a cada tick. **A16** (média): 10 passos imóveis com D9 → `aimless_repetition=−1` **e** `inactivity.penalty=−50` no mesmo tick (−51 pelo mesmo período). **A17** (baixa/média, condicional): microdeslocamento de 2e-6/passo zera contador de inatividade (guarda `distance <= 1e-6`) | 65 passed em 6,39 s (6 arquivos); sondas com `EpisodeRunner` real |
| 05 — Descoberta global, memória e conhecimento | Descobertas globais, mapa/herança, mensagens coletivas, conhecimento semântico/espacial | `8b27be2…`; checkout `65d533e` | Parcialmente conforme | **A18** (baixa, condicional): `SemanticMemory` agrega por assinatura arredondada (1 casa) sem fase/revisão/experimento — estados distintos no mesmo bucket compartilham agregado. **A19** (média): mensagem semântica recebida é promovida a hipótese/ evidência sem validação coletiva nem aceite do destinatário (sonda adversarial `untrusted-sender` → hipótese `supported=True`, confiança 1.0, `evidence_count=1`). **A20** (baixa, condicional): leitor genérico pode reapresentar chat antigo com cursor zero e TTL desligado | 240 passed, 19 subtests em 9,12 s (21 arquivos); reavaliação de contenção 31 passed |
| 06 — Pontuação, ranking e seleção | Score, `PopulationEvaluator`, `SelectionOperator`, `EvolutionCoordinator`, recompensas tardias | `8b27be2…`; checkout `ecedada` | Parcialmente conforme | **A21** (média): penalidades no `ScoreTracker` nem sempre constam em `EpisodeResult.events`. **A22** (baixa): `apply_progress_feedback` aceita deltas com sinal incompatível com a variação de distância. **A23** (baixa/média): proteção anti-−30 depende da etiqueta exata (`kind='x', delta=-30` aceito). **A24** (média, política): `ranking_mode='score'` é o default; `stable` opt-in. **A25** (baixa): empate completo preserva ordem de entrada (sem desempate por `member_id`). **A26** (média): A→B não usa evaluator genérico — Alfa por chave própria score-first. **A27** (alta no fluxo genérico): recompensa tardia antes de `evaluate`/`select` pode mudar ranking/sobreviventes da geração atual | 104 + 41 + 128 passed em 3 baterias com sobreposição (não somáveis) |
| 07 — Evolução, reprodução e herança | População, seleção de progenitores, elitismo, reprodução, mutações, genealogia, clonagem, serialização, expansão de cérebros | `3942437…` | Parcialmente conforme | **A28** (baixo/médio): `expand_brain(target_output_size=0)` trata 0 como ausente; `target_input_size=3.5` gera `TypeError` incidental. **A29** (baixo/médio): `GenealogyGraph.from_dict()` aceita `generation=-1`, dois nós com mesmo `brain_id`, progenitor repetido em `parent_ids` | 146 passed em 3,04 s + 4 passed (44 deselected) |
| 08 — Persistência, checkpoints e isolamento | Snapshots, repositórios JSON, checkpoints, hash, migrações, atomicidade, recovery, manifestos, backup/restore | `200a02fe…` | Parcialmente conforme | **A30** (médio): `IndividualSnapshot.from_dict()` aceita `NaN`/`Infinity`/`generation=-1` na leitura. **A31** (médio): `list_checkpoints()` marca como válido checkpoint com cérebro estruturalmente inválido; `load_latest()` falha sem fallback ao válido anterior. **A32** (baixo): `RunRecoveryJournal.reconcile_completed_checkpoint(-1, …)` aceito, gravando `last_completed_generation=-2` | 16 + 184 + 77 passed em 3 baterias com sobreposição |
| 09 — Executor A→B | `examples/run_a_to_b_population.py`: vidas, sanitização, laço, vitória, score, Alfa, renascimento, herança, recompensas tardias, logs | `77e97144…` | Parcialmente conforme | **A33** (médio): exceção durante criação de vida deixa artefatos parciais (`individual-logs.jsonl`, SQLite chat/coletivo/heritage/world-knowledge, WAL/SHM, `.run.lock`) sem resumo nem cleanup; reutilização do diretório é recusada | 152 passed em 4,03 s (5 arquivos); smoke real 1 vida/2 rodadas, sem vencedor, `stop_reason="max_population_steps"` |
| 10 — Ranking e seleção | `PopulationEvaluator`, modos `score`/`stable`, chaves reavaliáveis, `SelectionPolicy`/`SelectionOperator` | `86d6e490…` | Parcialmente conforme | **A34** (baixo/médio, único novo): `SelectionPolicy.validate()` não rejeita `survival_ratio` de tipos não comparáveis com erro de contrato (`TypeError` incidental). Reexaminados sem novo ID: A24, A25, A26, A27 | 46 passed em 0,68 s + 77 passed em 0,67 s (sobreposição) |
| 11 — Validação de `max-steps` nos CLIs | `--max-steps` em `run_reference.py` e `run_single_goal.py` | `16b1ab86…` | **Conforme nos cenários auditados, sem achado novo** | Nenhum. Comportamento correto veio do commit histórico `a0e788f` (`fix(cli): reject non-positive max steps`, validador `_positive_max_steps`) | 89 passed em 13,03 s; sondas de subprocesso (6 inválidos → saída 2, sem traceback/artefato) |
| 12 — Configurações, CLI e exemplos | 6 frentes: configurações/defaults, validação de CLIs, exploração/penalidades, canais de informação sobre B, exemplos, população/limites/checkpoint/resume | Base `8b27be2…`; HEAD de entrada `0fc6f79` | Parcialmente conforme | **A35** (alta): metadata textual `"false"` em `allow_goal_guidance` habilita `GoalVectorSensor` (`bool("false")` é `True`); observações reais (0.375, 0.0, 0.375) e (0.6, 0.0, 0.6) reproduzidas. **A36** (média): `ranking_mode=stable` perdido ao salvar próxima geração (`complete_generation()` não inclui o campo em `evolution_settings`) — resume volta a `score`. **A37** (média): colisão de `--output` sobrescreve banco SQLite coletivo ou `individual-logs.jsonl` sem aviso. **A38** (baixa/média): `SimulationConfig(fixed_delta_seconds=True)` aceito → passo de 1,0 s em vez de 1/60. **A39** (baixa): `--individuals 0` em `storage_benchmark` → código 1 com traceback em vez de erro argparse (código 2) | 549 passed, 9 subtests em 25,29 s (31 arquivos); baterias adicionais 76+59+128+21 com sobreposição |

**Total de achados novos nos módulos 01–12:** DOC-01–05, M2-01, M3-01–02, A14–A39 (26 identificadores A + 5 DOC + 3 M) — todos reproduzidos por sondas independentes segundo os relatórios, nenhum corrigido por eles. Limitações comuns declaradas: suíte completa não executada (módulo 01 sequer tinha pytest no ambiente); sem build Android, teste em aparelho, benchmark físico ou experimento de aprendizagem; sondas em `/tmp`, não formalizadas como testes.

---

## 4. Contradições internas — achados desta fatia

### C1. O plano existe numa só branch, e já foi quase perdido nela
MASTER-PLAN ausente em `main` e em `-v2` (§1); na branch `fix/...`, o commit `74f9aeed` truncou o arquivo de 620 para 11 linhas e só o commit seguinte (`004c4e9a`, 28 s depois) o restaurou. Um plano que é "referência única" não pode depender de uma restauração de última hora sem nenhum mecanismo de proteção (nenhum teste, CI ou referência cruzada o protege — ver C4).

### C2. O cabeçalho do plano contradiz o próprio corpo
- Cabeçalho (§1): "Nenhuma correção de produção ou teste foi iniciada." (`MASTER-PLAN@fix:7`) e "Este documento não autoriza nem executa alterações de código." (`@fix:13`).
- Corpo (§10): "Consolidação documental concluída; **implementação incremental iniciada**." (`@fix:357`), seguida de 31 módulos implementados com código de produção alterado e suíte de 2.342 testes alegada.
- O cabeçalho **nunca foi atualizado** após o início da implementação. Quem lê só as 25 primeiras linhas entende que nada foi implementado; quem lê o §10 entende o oposto.

### C3. Bloco de estado congelado no §10
As linhas 379–388 do §10 (base, branch, "Código de produção alterado até esta etapa", "Testes: … 62 passed … suíte completa 2.281 passed") estão congeladas no estágio do módulo 00-08, enquanto o §10 continua até o módulo 00-31 (suíte 2.342). O bloco também ainda afirma "CI: não iniciado. PR/merge: não iniciado. `main`: não alterada." — afirmações que podem estar desatualizadas, mas nenhum acréscimo posterior as revisita. O §10 virou um diário de append-only sem revisão do estado consolidado.

### C4. Duas numerações de "módulo" colidem, e o plano ignora a auditoria de 06/12
- `module-01..12.md` = auditoria de achados de 06/12 (base `8b27be2…`).
- `module-00-01..00-31.md` = implementação da Fase 0 de 07–08/12.
- O MASTER-PLAN **não menciona nenhuma vez** os módulos 01–12 nem os 44 `audit-update-*` (grep: 0 ocorrências), embora afirme consolidar "as auditorias existentes" e contar 46 documentos. Ou seja: a consolidação não cita a segunda auditoria independente que produziu os achados A14–A39 — justamente os achados que a Fase 0 deveria endereçar em parte.
- O próprio plano admite numeração improvisada: "O plano não define numeração formal 0.7; o identificador do relatório é apenas sequencial para rastreamento." (`MASTER-PLAN@fix:375`, repetido para 0.8 em `@fix:377`).

### C5. Dois sistemas de "fases" colidem e nenhum documento canônico conhece o plano
- `docs/STATUS.md` (idêntico em `main` e `fix/...`) usa **25 fases (0–24)** do projeto, fotografia 2026-12-06, commit `04db00dc`.
- O MASTER-PLAN usa **8 fases de correção (0–7)**.
- "Fase 0" significa coisas diferentes nos dois sistemas (visão/requisitos no STATUS; regras/barreiras/contratos no plano). "Fase 2" no STATUS é "Engine 2D mínimo"; no plano é "Experiência, memória e comunicação". Qualquer comunicação entre equipes usando só "Fase N" é ambígua.
- `README.md`, `REGRAS_DO_PROJETO.md` e `docs/STATUS.md` são **byte-idênticos** em `main` e na branch `fix/...` (0 commits os tocando nos 80 da branch). A documentação canônica ignora por completo os 80 commits e os 2.342 testes alegados da Fase 0.

### C6. Três fotografias de estado incompatíveis (testes e datas)
- `README.md:37` (main e fix): "`main` no commit `ad11534` (2026-12-05). … O CI aprovou 662 testes Python e 14 subtests".
- `docs/STATUS.md` (main e fix): fotografia 2026-12-06, commit `04db00dc`, e "a última evidência CI citada … pertence ao commit `ad11534` e permanece histórica".
- MASTER-PLAN §10 (fix): suíte completa **2.342 passed, 33 subtests** em 2026-12-08.
- O módulo 01 já havia registrado DOC-01: o README aponta para `ad11534` quando a versão auditada era `8b27be2…` (`audit-notes/module-01.md@origin/main:58`). Ou seja: o README estava desatualizado em 06/12 e **continua** desatualizado em 08/12, agora com duas fotografias mais novas (STATUS 06/12 e plano 08/12) sem nenhuma reconciliação. Nenhum documento diz qual contagem de testes vale para qual commit — e o salto de 662 para 2.342 testes em 3 dias não é explicado em lugar nenhum.

### C7. Base do plano não está na `main`
O cabeçalho do MASTER-PLAN declara base `a5a8bca1…`, que **não é ancestral da `main`** e só existe na branch `fix/...`. Um leitor que tentar reproduzir a "base consolidada" a partir da `main` não a encontrará. A base é um commit de auditoria (`docs(audit): inspect semantic generalization and transfer`, 2026-12-07 17:26 -0300), não um estado do produto.

### C8. Mapeamento achado → correção: parcialmente rastreável, parcialmente ausente
Cruzamento (esta fatia, documental — a verificação em código é de outra fatia):

| Achado (módulos 01–12) | Tratamento no MASTER-PLAN §10 | Situação documental |
|---|---|---|
| M3-02 — `_sensor_from_dict` restaura `GoalVectorSensor` sem autorização (`module-03.md@main:116`) | Módulo 00-24: `allow_goal_guidance=true` rejeitado em `PhaseLoader`, fábrica de sensores **e restauração de snapshots** (`MASTER-PLAN@fix:544-551`) | **Rastreado e alegado como fechado "nos caminhos testados"** |
| A02/M3-01 — zona `GOAL` alternativa detectada por raio (`module-03.md@main:85`) | Módulo 00-24 preserva proteções runtime de `RaySensor`/`ProximitySensor` p/ entidades GOAL; módulo 00-25 classifica zonas GOAL como `MISSION_SECRET` | **Parcialmente rastreado** — M3-01 envolve `CircularZone` com `ZoneKind.GOAL` de outro tipo; nenhum módulo 00-*.md cita M3-01 nominalmente |
| A35 — metadata textual `"false"` habilita `GoalVectorSensor` (`module-12.md@main:68`) | Nenhum módulo 00-*.md cita A35; o 00-24 rejeita `allow_goal_guidance=true` — o que, se aplicado ao valor `"false"` (truthy), faria a configuração **falhar visivelmente** em vez de ativar o sensor | **Não rastreado nominalmente**; a mitigação é inferida, não declarada; a causa-raiz (`bool("false")==True`) não é nomeada em nenhum módulo 00 |
| A19 — mensagem semântica vira hipótese sem aceite do destinatário (`module-05.md@main:74`) | Módulo 00-16 documenta explicitamente que `transition-evidence` ainda é convertido diretamente em memória individual e **reserva a correção para a Fase 2** (`MASTER-PLAN@fix:456-467`) | **Rastreado e deliberadamente adiado** — coerente com o plano, mas é uma das razões pelas quais a Fase 0 não fecha |
| A14/A15/A16 — pressão −10 pune exploração válida; −51 por duplicação (`module-04.md@main:76-90`) | Nenhum módulo 00 trata penalidades/pressão; o tema pertence à Fase 4 (item 5: "exploração legítima não confundida com inatividade"), **não iniciada** | **Não endereçado** — e em tensão direta com `REGRAS_DO_PROJETO.md` §2.4/§2.5 ("não duplicar punições", "não aplicar punição por falta de descoberta global como se fosse prova de parado") |
| A36 — `ranking_mode=stable` perdido no resume (`module-12.md@main:76`) | Nenhum módulo 00 trata `ranking_mode`; `docs/STATUS.md` (Fase 14) registra apenas que `stable` é opt-in e `score` o default | **Não endereçado** em nenhum documento do plano |
| A30/A31/A32 — validação de snapshots/checkpoints (`module-08.md@main:121-139`) | Módulos 00-18 (identidade/proveniência) e 00-29 (contratos semânticos em snapshots) tratam identidade e semântica, **não** os casos A30 (NaN/Infinity/generation negativa na leitura), A31 (checkpoint inválido listado como válido, sem fallback) e A32 (reconciliação negativa) | **Parcialmente endereçado** — as lacunas de validação de valores persistem como tema sem módulo dedicado |
| A33 — artefatos parciais após exceção na criação de vida (`module-09.md@main:130`) | Módulos 00-10–00-15 tratam falhas de despacho/flush/commit multi-arquivo, não cleanup de artefatos de execução interrompida | **Não endereçado** |
| M2-01 — obstáculo rotacionado deslocado (`module-02.md@main:93`) | Nenhum módulo 00 trata geometria do editor | **Fora do escopo da Fase 0**; nenhuma fase posterior o lista nominalmente |
| DOC-01–DOC-05 — contradições documentais (`module-01.md@main:58-110`) | Nenhum módulo 00 trata documentação; o próprio MASTER-PLAN reproduz o padrão (C2, C3, C6) | **Não endereçado** — o plano comete o mesmo tipo de defeito que a auditoria apontou |

### C9. O portão da Fase 0 foi revalidado duas vezes e continua aberto — com lacunas que crescem
- Gate review 00-17 (`MASTER-PLAN@fix:468-475`): 4 lacunas; gate aberto.
- Gate review 00-23 (`@fix:536-543`, HEAD `03acdd63`): 5 lacunas; gate aberto.
- Entre as duas revisões foram implementados os módulos 00-18 a 00-22, mas a revisão 00-23 encontrou **novas** lacunas (ex.: classificação default PUBLIC, exportação episódica sem validação, contratos semânticos fora de snapshots) — o escopo do portão expandiu-se enquanto era executado. Depois do 00-23, mais 8 módulos (00-24 a 00-31) foram implementados **sem nova revalidação de portão registrada**: a próxima unidade prevista no 00-31 é "revalidar o portão integrado" (`@fix:623-631`), ainda pendente.
- Observação de método: cada módulo 00-x registra sua própria regressão focada e a suíte completa, mas **nenhum módulo 00-x cita os módulos 01–12 como fonte de requisitos** — o plano de correção não é rastreável até os achados da segunda auditoria independente, exceto por coincidência temática.

### C10. A branch de trabalho contradiz seu próprio nome e o plano contradiz sua data
- A branch chama-se `fix/key-door-chat-stall-audit-2026-12-07`, mas seu conteúdo atual (80 commits) é majoritariamente a implementação da Fase 0 do plano de arquitetura — key-door/chat-stall é só a origem histórica. A `-v2` (5 commits, só key-door) preserva o nome original; a branch sem `-v2` não.
- O MASTER-PLAN está datado de 2026-12-07, mas sua versão atual é produto de commits de 2026-12-08 (o último, de restauração, às 11:54:56 UTC). A data do cabeçalho refere-se à consolidação original (368 linhas), não ao documento atual (631 linhas).

### C11. O que o plano **não** cobre — lacunas visíveis já nesta fatia documental
(a) Nenhum critério de conclusão **por fase** além dos portões de saída qualitativos do §5 — não há definição operacional de "demonstrado" (quantos cenários, quais seeds, qual executor) para as Fases 1–7; só a Fase 0 tem decomposição em módulos.
(b) Nenhum plano de migração/merge: 80 commits à frente da `main`, 0 commits em README/STATUS, "CI: não iniciado. PR/merge: não iniciado." — o plano não diz como (nem quando) a Fase 0 chega à `main`.
(c) Nenhuma referência à auditoria de 06/12 (C4) — os achados A14–A39 não entram como requisitos rastreados do plano.
(d) A tensão REGRAS × implementação de penalidades (A14–A16 vs. REGRAS §2.4/2.5) não é reconhecida no plano: a Fase 4 é a dona do tema, mas está 4 fases distante, enquanto o comportamento atual (segundo o módulo 04) já viola a regra normativa.

---

## 5. Resumo da extração

- **Diagnóstico do plano (§3):** arquitetura com componentes úteis, mas sem contratos universais; 4 riscos P0 (segredo de B por API genérica — sem vazamento demonstrado no fluxo padrão; eventos filtrados/perdidos; integridade transacional multi-DB; recuperação/isolamento sem identidade/proveniência), 7 riscos P1, 3 P2.
- **Plano (§5–§8):** 8 fases (0–7) em ordem de dependência declarada, 16 domínios rastreados, 20 critérios globais de aceite, backlog de validação em 9 etapas; Fase 0 é pré-requisito de todas.
- **Execução (§10):** só a Fase 0 avançou — 31 unidades (00-01 a 00-31), suíte alegada de 2.278 → 2.342 passed; **portão da Fase 0 continua aberto** após duas revalidações (00-17, 00-23); Fases 1–7 sem nenhuma unidade registrada.
- **Módulos 01–12:** segunda auditoria independente (06/12, base `8b27be2…`): 11/12 parcialmente conformes, 34 identificadores de achado novos (DOC-01–05, M2-01, M3-01–02, A14–A39), nenhum corrigido por eles; módulo 13 pendente.
- **Contradições principais:** plano ausente da `main` e quase perdido por truncamento (C1); cabeçalho contradiz o corpo (C2); estado congelado no §10 (C3); duas numerações de módulo e dois sistemas de fases colidem (C4, C5); três fotografias de estado incompatíveis (C6); base fora da `main` (C7); rastreabilidade achado→correção parcial, com A14–A16, A30–A33, A36 e DOC-01–05 sem tratamento (C8); portão revalidado 2× e ainda aberto, com 8 módulos pós-00-23 sem nova revalidação (C9).

---

## 6. Limites desta fatia

- Não foi verificado código-fonte nem executado nenhum teste: as alegações de implementação (módulos 00-01 a 00-31, contagens de testes, suíte 2.342) são **relatos dos documentos**, não evidências revalidadas aqui. A verificação em código é tarefa de outra fatia.
- As linhas citadas dos módulos 01–12 referem-se aos arquivos em `audit-notes/module-XX.md@origin/main` (idênticos nas três branches verificadas).
- O truncamento em `74f9aeed` foi verificado por `git show <commit>:audit-notes/MASTER-PLAN-...` (11 linhas) e pelo diff do commit seguinte; a causa (sobrescrita acidental vs. intencional) **não** pode ser determinada a partir do histórico — registra-se apenas o fato.
