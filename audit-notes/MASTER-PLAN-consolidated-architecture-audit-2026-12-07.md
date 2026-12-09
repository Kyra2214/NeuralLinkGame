# Plano mestre consolidado de arquitetura, riscos e correções do NeuralLinkGame

**Data:** 2026-12-07  
**Repositório:** `Kyra2214/NeuralLinkGame`  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base consolidada:** `a5a8bca1a118d84dc62c6ae38c66299ac6130dae`  
**Escopo:** consolidação documental das auditorias existentes. Nenhuma correção de produção ou teste foi iniciada.

## 1. Objetivo e limites

Este documento reúne os achados, regras permanentes, dependências e propostas de validação produzidos pela auditoria arquitetural. Ele serve como referência única para uma futura fase de implementação.

**Este documento não autoriza nem executa alterações de código.** Nesta etapa:
- não alterar código de produção;
- não alterar nem criar testes;
- não alterar configuração de experimentos;
- não executar migrações ou modificar bancos de dados;
- não iniciar CI, PR ou merge;
- não alterar `main`;
- não apagar, reinicializar ou misturar dados de experimentos.

O inventário da auditoria final registrou 45 documentos antes do relatório final de consistência. Depois foi publicado o aprofundamento de generalização e transferência. O conjunto documental considerado nesta consolidação contém, portanto, **46 documentos de auditoria**, incluindo atualizações e relatórios de aprofundamento. Esse número não representa 46 defeitos independentes: há sobreposição, refinamento e contratos compartilhados.

A auditoria foi predominantemente estática. As propostas de testes descritas nos relatórios não devem ser interpretadas como testes executados ou comportamento validado em runtime.

## 2. Princípios inegociáveis do projeto

### 2.1 Missão e segredo de B
- B define o sucesso externo da missão; não define o caminho, ritmo, prioridades nem currículo de aprendizagem do indivíduo.
- O sistema avaliador pode conhecer B para verificar conclusão.
- O indivíduo não pode receber coordenada, direção, distância, rota, mapa privilegiado, dica de proximidade ou proxy equivalente de B.
- A regra deve valer no caminho padrão e nas APIs genéricas, snapshots, sensores, memória, mensagens, herança, observabilidade e recuperação.
- B não precisa ser uma coordenada: pode ser objeto, porta, chefe, desafio ou condição.
- Objetivos intermediários autônomos não podem ser usados como canal indireto para revelar B.

### 2.2 Autonomia e exploração
- Não confundir imobilidade com ausência de atividade cognitiva.
- Esperar, observar, investigar, testar hipótese, interagir, planejar e revisar são atividades potencialmente válidas.
- Ausência de descoberta global ou de deslocamento não prova improdutividade.
- Nenhum indivíduo deve ser forçado a seguir uma rota herdada ou estratégia única.
- Não introduzir `goal_vector` ou `apply_progress_feedback` como atalhos para orientar o indivíduo.

### 2.3 Aprendizagem e herança
- Experimentos são isolados. Não existe aprendizagem entre experimentos salvo autorização explícita.
- Herança deve transmitir conhecimento, evidências, limites e proveniência, não impor caminhos.
- Receber não significa aceitar; aceitar não significa compreender; compreender não significa usar; usar não significa que a ação foi eficaz.
- Hipótese, evidência, confiança, corroboracão e fato estabelecido são estados diferentes.
- Não descartar silenciosamente tipos ou campos desconhecidos.

### 2.4 Precisão científica
Usar níveis separados:
1. componente implementado;
2. componente conectado ao fluxo;
3. informação percebida;
4. decisão disponível ao indivíduo;
5. informação examinada/aceita;
6. conhecimento incorporado e recuperável;
7. conhecimento efetivamente usado;
8. retenção demonstrada;
9. generalização/transferência demonstrada;
10. causalidade sustentada por controles.

Nunca declarar um nível superior com base apenas na evidência de um nível inferior.

## 3. Diagnóstico executivo consolidado

A arquitetura possui muitos componentes úteis: sensores, eventos, episódios, memórias, semântica, herança, mensagens coletivas, objetivos, física, interação, snapshots, recuperação, observabilidade e infraestrutura cooperativa. O problema recorrente não é apenas ausência de componentes; é a falta de contratos universais ligando-os.

Os principais padrões de risco são:

- fluxos baseados em allowlists de nomes de eventos e tipos;
- informação armazenada sem chegar a uma decisão neural;
- informação herdada representada apenas por sinais agregados, sem recuperação do conteúdo;
- compatibilidade nominal de sensores/ações confundida com compatibilidade semântica;
- regras automáticas do mundo confundidas com decisão consciente do indivíduo;
- evidência de resultado confundida com atribuição causal;
- persistência parcial ou falha silenciosa em fluxos com vários subsistemas;
- snapshots e migrações que preservam dimensões, mas não necessariamente o significado;
- métricas de sucesso confundidas com aprendizagem, transferência ou cooperação;
- divergência entre estado real do serviço e estado apresentado pela interface.

### 3.1 Achados de maior risco

| Prioridade | Área | Risco consolidado |
|---|---|---|
| P0 | Segredo de B | API genérica permite caminho de configuração que pode expor orientação de objetivo, embora não tenha sido encontrado vazamento no fluxo A→B padrão auditado |
| P0 | Eventos e aprendizagem | Experiências relevantes podem ser filtradas, não classificadas, não entregues ou não incorporadas |
| P0 | Integridade transacional | Falhas de flush/commit e operações multi-DB podem perder mensagens ou deixar estado parcial |
| P0 | Recuperação e isolamento | Checkpoints/snapshots não carregam universalmente identidade, revisão e proveniência suficientes |
| P1 | Percepção e ação | O cérebro não tem um contrato geral de investigação/interação; sensores resumem excessivamente o mundo |
| P1 | Aceitação de conhecimento | Não há ciclo durável e simétrico de examinar, aceitar, ignorar, adiar e revogar |
| P1 | Herança semântica | Relações herdadas podem alimentar agregados sem serem recuperáveis por consulta específica |
| P1 | Aprendizagem causal | Não existe ciclo universal de hipótese, previsão, intervenção, consequência e revisão |
| P1 | Planejamento e autonomia | Planejamento curto e agenda de objetivos predominantemente externa |
| P1 | Extensibilidade | Catálogo customizado não garante loader, sensores, affordances e ações genéricos |
| P1 | Diagnóstico | Falta correlação universal entre observação, decisão, ação, evento e consequência |
| P2 | Escalabilidade | Episódios, trajetórias, exportações e expiração podem materializar grandes volumes em memória |
| P2 | Avaliação | Benchmarks não isolam suficientemente aprendizagem individual, herança, mutação, seleção e acaso |
| P2 | Android/UI | Algumas operações locais podem declarar sucesso ou limpar estado após falha do serviço |

P0/P1/P2 são prioridades propostas para organizar a futura implementação, não classificações oficiais já aprovadas no código.

## 4. Contratos arquiteturais que precisam existir

### 4.1 Envelope universal de experiência e evento

Toda experiência relevante deve poder percorrer:

**evento do mundo → percepção → registro episódico → classificação → consolidação → publicação coletiva quando aplicável → entrega com proveniência → oportunidade individual de examinar → aceitar/ignorar/adiar → interpretação → incorporação → recuperação → uso possível.**

O envelope extensível precisa comportar, sem depender de nomes fixos:
- identidade global do experimento, execução, episódio, tick e sequência;
- ator, alvo, objeto, ferramenta e entidades envolvidas;
- decisão e tentativa associadas;
- ação solicitada, ação aceita, ação executada e efeito produzido;
- estado anterior e posterior, quando observável;
- consequência e observabilidade;
- origem, produtor, testemunhas, evidências e referências;
- classe de acesso: pública/coletiva, individual/privada, restrita ou segredo da missão;
- confiança, incerteza, versão do esquema e versão do interpretador.

Eventos operacionais internos não precisam virar mensagens coletivas. A classificação deve distinguir evento operacional, experiência potencialmente aprendível e dado privado/restrito. Tipos novos precisam ser preservados e tratados de forma observável, mesmo quando ainda não compreendidos.

### 4.2 Contrato de decisão e ação

A observação deve descrever propriedades relevantes, não apenas comprimir o mundo em distância e categoria. O contrato precisa permitir que o indivíduo escolha, quando aplicável:
- mover-se e orientar-se;
- esperar e observar;
- investigar um alvo ou propriedade;
- interagir, coletar, carregar, soltar, empurrar, ativar ou usar ferramenta;
- consultar memória específica;
- formular e testar hipótese;
- solicitar ajuda ou responder a outro indivíduo;
- selecionar/revisar foco e objetivo intermediário.

A existência de uma API de interação ou regra automática não prova que o cérebro decidiu usá-la. Registrar separadamente intenção, tentativa, aceitação, execução, efeito e percepção da consequência.

### 4.3 Sensores e ações versionados

Cada dimensão sensorial e cada ação precisam de contrato semântico explícito:
- nome estável e identificador;
- versão semântica;
- significado de cada dimensão;
- unidade, normalização, intervalo e convenção;
- parâmetros e condições;
- política de acesso e classificação;
- compatibilidade/migração;
- origem de dados e estado de disponibilidade.

Igualdade de nome e tamanho não é compatibilidade suficiente. Mudança de ordem ou significado não pode reinterpretar pesos herdados silenciosamente. Sensores substitutos que retornam zeros não devem parecer observações reais.

### 4.4 Memória, aceitação e proveniência

Para cada destinatário, registrar de forma durável os estados relevantes:
**disponível → entregue → examinado → aceito/rejeitado/adiado → interpretado → incorporado → recuperado → usado**, com possibilidade explícita de revogação/revisão.

Ausência de aceitação não pode ser interpretada como rejeição. Recebimento não pode incorporar automaticamente conhecimento quando a regra exigir escolha individual. Evidência de transição que hoje percorre caminho automático deve obedecer ao mesmo contrato ou ser explicitamente classificada como dado de atualização não opcional.

Preservar múltiplas origens e transformações. Um único `original_source_id` não representa adequadamente um conhecimento consolidado de várias fontes.

### 4.5 Hipóteses e causalidade

O ciclo geral deve ser:
**observação → pergunta/hipótese → predição registrada antes do teste → intervenção → consequência observada → atribuição com incerteza → confirmação, restrição, refutação ou suspensão da hipótese.**

Não transformar uma mensagem isolada em certeza corroborada. Preservar evidência contrária. Diferenciar causalidade de correlação, coincidência, regra automática, colisão incidental e conclusão do objetivo.

### 4.6 Objetivos e planejamento

O objetivo final externo é critério de sucesso do experimento. A agenda intermediária pertence ao indivíduo e deve poder ser criada, priorizada, revisada e abandonada sem receber informação privilegiada sobre B.

Planejamento precisa distinguir:
- foco imediato;
- plano de curto prazo;
- intenção de médio/longo prazo;
- condição para continuar ou revisar;
- espera deliberada;
- custo e risco;
- evidência nova que justifica mudar de plano.

Não punir revisão coerente de plano como se fosse indecisão improdutiva.

### 4.7 Integridade, recuperação e isolamento

- Cada registro persistente deve carregar namespace de experimento/execução e proveniência apropriados.
- Operações multi-DB precisam de protocolo de commit/rollback ou journal que permita detectar e reparar estado parcial.
- Falha ao persistir uma mensagem não pode limpar a fila sem recuperação ou registro durável da perda.
- Checkpoint precisa vincular identidade do experimento, revisão da fase, versão de esquema, versão de código, configuração efetiva, hash e cadeia de proveniência.
- Recuperação deve verificar compatibilidade semântica, não apenas dimensões ou `phase_id`.
- Manter fallback histórico validado para checkpoints, quando seguro.
- Concorrência de leitura-modificação-escrita precisa de lock, CAS ou mecanismo equivalente.
- Expiração deve arquivar integralmente antes de excluir, sem limites fixos que possam deixar mensagens fora do arquivo.

### 4.8 Observabilidade e reconciliação

Uma trilha deve correlacionar:
**observação → estado de memória disponível → foco/consulta → saída neural → decisão selecionada → ação final → evento → consequência → percepção posterior → aprendizagem.**

Diagnóstico de parada deve distinguir espera, planejamento, falta de affordance, ação inválida, colisão, bloqueio, falha de execução, ausência de percepção e escolha deliberada.

A UI só deve confirmar parada, descarte, atualização ou conclusão depois de confirmar o resultado do serviço. Falha deve preservar o último estado coerente e sinalizar divergência.

## 5. Mapa de dependências e ordem proposta de implementação

A ordem abaixo é uma dependência arquitetural. Não é autorização para começar agora.

### Fase 0 — Regras, barreiras e contratos comuns
1. Formalizar invariantes do segredo de B em todos os caminhos.
2. Definir envelope universal de evento/experiência, identidade e classificação de acesso.
3. Definir namespace e isolamento por experimento.
4. Definir semântica/versionamento de sensores, ações, snapshots e mensagens.
5. Definir política de falhas observáveis e integridade transacional.

**Portão de saída:** nenhuma API genérica pode violar regra normativa; todo dado tem identidade, classificação e versão; tipo desconhecido não desaparece silenciosamente.

### Fase 1 — Percepção, decisão e interação
1. Inventariar dimensões sensoriais efetivas por corpo/configuração.
2. Criar contrato genérico de propriedades, estados e affordances.
3. Criar decisões neurais gerais para investigar/interagir/esperar/consultar.
4. Correlacionar intenção, tentativa, execução e efeito.
5. Incluir saúde, inventário, contato e consequência de forma semanticamente útil.

**Portão de saída:** o indivíduo recebe informação suficiente para distinguir situações relevantes e pode escolher ações; regras automáticas não são contadas como decisão neural.

### Fase 2 — Experiência, memória e comunicação
1. Conectar evento universal ao episódio e memória individual.
2. Remover perdas causadas por allowlists rígidas.
3. Implementar estado durável de entrega/exame/aceitação/recusa/adiamento.
4. Unificar políticas de mensagens sem expor dados privados ou B.
5. Tornar conhecimento herdado consultável por conteúdo e proveniência.

**Portão de saída:** cada experiência relevante pode ser rastreada até o destinatário e cada decisão de conhecimento é auditável.

### Fase 3 — Aprendizagem, hipótese e transferência
1. Distinguir memória externa, recuperação, plasticidade durante a vida e evolução genética.
2. Implementar hipótese/predição/intervenção/revisão.
3. Representar atributos e conceitos sem taxonomia fechada de objetos.
4. Controlar confiança, independência de fontes e evidência contraditória.
5. Validar transferência em entidades e contextos novos, registrando uso efetivo.

**Portão de saída:** retenção, generalização, transferência e causalidade são métricas separadas e demonstradas.

### Fase 4 — Autonomia, agenda e planejamento temporal
1. Separar missão externa de agenda individual.
2. Permitir objetivos intermediários próprios.
3. Dar ao indivíduo percepção temporal suficiente para aprender duração, sequência e espera.
4. Permitir planejamento hierárquico e revisão por evidência.
5. Garantir que exploração legítima não seja confundida com inatividade.

**Portão de saída:** o indivíduo pode escolher como investigar e organizar seu trabalho sem receber pistas sobre B.

### Fase 5 — Ambiente extensível e cooperação
1. Unificar catálogo, loader, propriedades, affordances, sensores e ações.
2. Definir fallback genérico observável para entidades/mecânicas novas.
3. Implementar comunicação com destinatário, confirmação e estado de compreensão sem presumir aceitação.
4. Permitir escolha e negociação de papéis/tarefas quando aplicável.
5. Preservar segredo de B em toda coordenação.

**Portão de saída:** conteúdo novo não exige alteração espalhada em listas fixas; cooperação é demonstrada no executor real, não apenas em protótipos.

### Fase 6 — Atomicidade, recuperação e interface
1. Tornar tick populacional e persistência recuperáveis.
2. Testar falhas injetadas em cada fronteira transacional.
3. Corrigir reconciliação de estado da UI com resultado do serviço.
4. Vincular snapshots a fase/revisão/configuração/código.
5. Validar continuidade após reinício e falha parcial.

**Portão de saída:** nenhuma operação declara sucesso após falha; recuperação mantém estados coerentes e isolados.

### Fase 7 — Validação científica, escala e Android
1. Consolidar testes unitários por contrato, sem duplicação.
2. Executar integração com `EpisodeRunner` real.
3. Executar testes multi-geração, herança e isolamento.
4. Comparar controles: sem memória, com memória, com herança, mutação, seleção e acaso.
5. Usar múltiplas seeds, intervalos de incerteza, tamanho de efeito e amostras adequadas.
6. Testar carga, memória, persistência, exportação e expiração.
7. Validar Termux/ARM64, CI e aparelho Android.

**Portão de saída:** evidência reproduzível de comportamento, aprendizagem, generalização e estabilidade. CI verde é necessário, mas não suficiente.

## 6. Matriz de rastreabilidade dos grandes domínios

| Domínio auditado | Contrato a satisfazer | Evidência mínima futura |
|---|---|---|
| Eventos e episódios | envelope universal e correlação | evento chega ao episódio com ator, alvo, decisão e consequência |
| Chat e conhecimento coletivo | entrega e decisão individual | trilha por destinatário, sem aceitação implícita |
| Herança e linhagem | conteúdo consultável e proveniência | descendente recupera evidência e origem específica |
| Percepção e sensores | semântica versionada | dimensões interpretadas corretamente após snapshot/transferência |
| Ações e objetos | affordance e decisão geral | ação escolhida pelo indivíduo, não apenas regra automática |
| Física e causalidade | antes/depois e atribuição | previsão anterior ao teste e consequência observada |
| Curiosidade e atenção | investigação não reduzida a novidade | hipótese, foco, pergunta e resultado rastreáveis |
| Memória e retenção | política de consolidação/revisão | conhecimento persiste, é recuperado e pode ser refutado |
| Planejamento e objetivos | agenda autônoma separada de B | objetivo intermediário escolhido e revisado pelo indivíduo |
| Cooperação | destinatário, compreensão e coordenação | contribuição causal demonstrada no executor real |
| Ambiente aberto | extensibilidade ponta a ponta | entidade nova utilizável sem lista fixa espalhada |
| Persistência e recuperação | atomicidade e compatibilidade | falha injetada recupera estado sem perda silenciosa |
| Observabilidade | trilha de decisão completa | timeline individual explica por que a ação final ocorreu |
| Interface Android | reconciliação serviço/UI | falha não é apresentada como sucesso |
| Escala | limites, paginação e arquivamento íntegro | carga acima dos limites históricos não perde dados |
| Avaliação científica | controles e incerteza | resultado atribuído ao mecanismo com evidência adequada |

## 7. Critérios globais de aceite

A arquitetura só deve ser considerada pronta para uma validação integrada quando todos estes pontos forem demonstrados:

1. Nenhuma rota de execução, API, sensor, snapshot, memória ou mensagem fornece B ou proxy equivalente.
2. Toda experiência relevante tem identidade e caminho rastreável até percepção, memória e classificação.
3. Tipos novos e campos desconhecidos não são descartados silenciosamente.
4. Dados privados, coletivos e restritos têm política uniforme em todos os caminhos.
5. Recebimento, exame, aceitação, rejeição, adiamento, incorporação, recuperação e uso são estados distinguíveis.
6. Conhecimento herdado é recuperável por conteúdo, com múltiplas origens e transformações preservadas.
7. Sensores e ações têm semântica versionada e compatibilidade comprovada.
8. O indivíduo pode perceber, decidir e executar interações gerais; regras automáticas são identificadas como tais.
9. Espera e investigação não são confundidas com inatividade improdutiva.
10. Hipóteses podem ser testadas, restringidas e refutadas sem apagar evidências.
11. Generalização e transferência são avaliadas em contextos realmente novos.
12. Objetivos intermediários podem ser escolhidos pelo indivíduo sem revelar B.
13. Tick, memória, comunicação e persistência recuperam-se de falhas parciais sem divergência silenciosa.
14. Snapshots e migrações preservam significado, versão, configuração e identidade.
15. Observabilidade explica a decisão final e a consequência percebida.
16. UI só confirma operações concluídas pelo serviço.
17. Métricas separam desempenho, retenção, generalização, transferência, causalidade, plasticidade e evolução.
18. Resultados são reproduzíveis, multi-seed, com controles e incerteza.
19. Escala e expiração preservam integralmente dados e evidências.
20. Validação real em ARM64/Android confirma os contratos relevantes.

## 8. Backlog de validação a consolidar

Os relatórios individuais propõem centenas de casos. Na futura implementação, esses casos devem ser normalizados em uma suíte única por contrato, mantendo os cenários específicos como fixtures. Não copiar todos os casos para uma lista monolítica nem executar tudo antes de corrigir dependências fundamentais.

A ordem de testes recomendada:
1. invariantes e contratos puros;
2. persistência, migração e isolamento;
3. integração do ciclo de evento/experiência;
4. percepção/decisão/ação no executor real;
5. memória/aceitação/herança multi-geração;
6. causalidade e transferência controladas;
7. cooperação e falhas parciais;
8. escala e exportação;
9. UI, Termux, CI e aparelho.

Cada teste futuro deve declarar: requisito, cenário, evidência observada, resultado esperado, camada, seed/configuração e falha que detecta. Testes estruturais não podem ser usados como prova de aprendizagem comportamental.

## 9. Riscos e incertezas que permanecem abertos

- A auditoria é estática; não confirma a frequência real dos defeitos em execução.
- Alguns relatórios se baseiam em inspeções anteriores de componentes e devem ser revalidados no SHA exato antes de implementar.
- Não foi executada suíte de testes nesta consolidação.
- Não foram medidos novamente desempenho, consumo de memória ou comportamento Android.
- Não foi demonstrado vazamento de B no fluxo A→B padrão; foi identificada uma rota de API/configuração que exige barreira.
- Não foi demonstrado vazamento normal entre experimentos; foi identificada dependência de isolamento por diretório/manager e ausência de identidade obrigatória em cada registro.
- Algumas hipóteses de perda em carga, concorrência ou falha dependem de testes de estresse e injeção de falhas.
- Severidades e ordem são propostas de planejamento e podem mudar após revalidação técnica.

## 10. Estado e autorização

**Consolidação documental concluída; implementação incremental iniciada.**

### Implementação incremental iniciada — Fase 0, módulo 0.1

O módulo **Barreira de segredo de B na memória coletiva** foi implementado na branch de trabalho após revalidação do achado de sanitização semântica. A política existente removia coordenadas, vetores e comandos por nomes conhecidos, mas não cobria aliases equivalentes como `goal_vector`, `goal_position`, `goal_direction`, `goal_distance`, `target_position`, `destination`, `waypoint` e campos de localização de objetivo aninhados. A lista foi ampliada e a regressão parametrizada foi adicionada; as proteções sensoriais e de snapshot já presentes foram preservadas.

Evidência do módulo: `audit-notes/module-00-01-secret-b.md`. Testes focados: **34 passed** em `tests/test_collective_memory_boundaries.py` e `tests/test_phase1_goal_leakage_regressions.py`. O módulo ainda não demonstra uma política positiva baseada em classificação de acesso para campos desconhecidos; essa lacuna permanece pendente para o módulo 0.2.

O módulo **Envelope universal de evento e classificação de acesso** também foi concluído como contrato puro. `WorldEvent` agora suporta identidade contextual, ator/alvo, decisão/ação, consequência, proveniência, versão e classificação explícita, com falha observável para metadados desconhecidos e compatibilidade com produtores legados. Evidência: `audit-notes/module-00-02-universal-event-envelope.md`; regressão: **22 passed**. A propagação automática a todos os produtores, episódios e memórias ainda não foi declarada concluída.

O módulo **Integração da identidade de episódio no fluxo real** foi concluído parcialmente como unidade independente: `World` aceita contexto explícito e `EpisodeRunner` propaga seu `episode_id` aos eventos de runtime, sem reescrever eventos de bootstrap. Evidência: `audit-notes/module-00-03-event-context-integration.md`; regressão: **21 passed**. O `experiment_id`, ator/alvo, decisão/ação e persistência do envelope ainda permanecem pendentes.

O módulo **Persistência do envelope no registro episódico** foi concluído: `EpisodeRecorder` grava o envelope completo por meio de `WorldEvent.to_dict()`, mantendo compatibilidade aditiva com registros antigos. Evidência: `audit-notes/module-00-04-episode-envelope-persistence.md`; regressão ampliada: **53 passed**. A origem ainda precisa preencher universalmente ator/alvo/decisão/ação e a memória precisa aplicar `AccessClass` antes de qualquer entrega.

O módulo **Contrato de namespace e isolamento de memória** foi concluído parcialmente: `PopulationMemoryManager` persiste `experiment_id`, exige correspondência ao reabrir um diretório marcado e rejeita anexação retroativa a bancos legados com histórico. Evidência: `audit-notes/module-00-05-memory-experiment-isolation.md`; regressão ampliada de memória: **171 passed, 19 subtests passed**. Construtores de memórias usados diretamente ainda dependem de caminhos distintos e a identidade ainda precisa ser propagada universalmente aos registros.

O módulo **Namespace e classificação na fronteira da memória coletiva** foi concluído parcialmente: `WorldKnowledgeMemory` agora valida `experiment_id` nos bancos principal e de chat, persiste `access_class` nas mensagens, aceita público/individual dirigido e rejeita classes restritas no canal coletivo. O fluxo principal propaga o identificador do experimento. Evidência: `audit-notes/module-00-06-memory-access-namespace.md`; regressão ampliada: **207 passed, 19 subtests passed**. Na conclusão daquele módulo, `CollectiveMemory` e `CollectiveExperienceDeposit` ainda dependiam de isolamento por caminho; essa lacuna foi fechada no submódulo seguinte.

O submódulo seguinte da Fase 0, **namespace direto em `CollectiveMemory` e `CollectiveExperienceDeposit`**, foi concluído. As duas classes agora validam o namespace persistido no SQLite, rejeitam divergência e associação retroativa a histórico legado; o fluxo principal e o `CoreService` propagam `experiment_id`, e a exportação/importação de `CollectiveMemory` exige namespace correspondente. Evidência: `audit-notes/module-00-07-collective-experiment-namespace.md`; regressão focada: **55 passed**; suíte completa: **2.278 passed, 33 subtests passed**. O plano não define numeração formal 0.7; o identificador do relatório é apenas sequencial para rastreamento.

A unidade seguinte da Fase 0, **propagação explícita de identidade na origem**, foi concluída. `World.emit_event` encaminha metadados de identidade fornecidos explicitamente; `EpisodeRunner` cria IDs sequenciais por episódio e associa uma ação à decisão somente quando a mesma tupla retornada por `decide()` é executada por `step()` no mesmo tick. Escolhas neurais coletivas e replay de memória registram proveniências distintas. Eventos automáticos do ambiente não recebem atribuição causal presumida. Evidência: `audit-notes/module-00-08-source-event-identity.md`; regressão focada: **62 passed**; suíte completa: **2.281 passed, 33 subtests passed**. O nome sequencial do relatório não define numeração oficial.

- Base: `a5a8bca1a118d84dc62c6ae38c66299ac6130dae`.
- Branch de trabalho: `fix/key-door-chat-stall-audit-2026-12-07`.
- Código de produção alterado até esta etapa: `memory/world_knowledge.py`, `memory/population_memory.py`, `memory/collective_memory.py`, `memory/experience_deposit.py`, `memory/experiment_namespace.py`, `examples/run_a_to_b_population.py`, `service/core_service.py`, `engine/events.py`, `engine/world.py`, `engine/episode.py` e `engine/recording.py`.
- Testes: regressões das unidades anteriores e desta etapa estão descritas nos relatórios em `audit-notes/`; a última regressão focada registrou **62 passed** e a suíte completa **2.281 passed, 33 subtests passed**.
- Configurações/dados de experimentos: não alterados.
- CI: não iniciado.
- PR/merge: não iniciado.
- `main`: não alterada.

**Etapa concluída:** a propagação de ator/decisão/ação/consequência na origem está documentada em `audit-notes/module-00-08-source-event-identity.md`.

### Implementação incremental concluída — Fase 0, contratos sensório-motores versionados

O módulo de semântica e versionamento de sensores, ações e perfis foi implementado após auditoria do contrato existente. `SensorDescriptor` agora expõe identidade, versão, dimensão, semântica, unidade, normalização, parâmetros e classificação de acesso por meio de `InterfaceContract`, com assinatura determinística. `BodyProfile` exporta os contratos na ordem efetiva, e schemas de ação `*_vN` são validados como contratos versionados. A avaliação de transferência compara assinaturas completas quando disponíveis e não trata prefixo de nome como equivalência semântica.

Evidência: `audit-notes/module-00-09-interface-semantic-versioning.md`. Regressão focada: **127 passed**; compilação dos arquivos alterados aprovada; `git diff --check` aprovado. A compatibilidade legada continua aceitando perfis sem contratos, mas marca a semântica ausente como fallback em vez de inventá-la.

Este módulo não implementa interação neural geral, estados duráveis de entrega/exame/aceitação, migração completa de snapshots ou política universal de falhas transacionais. Nenhuma coordenada, direção, distância, recompensa de proximidade ou estratégia específica de B foi introduzida; bancos e históricos experimentais não foram modificados.

**Etapa concluída:** semântica e versionamento de sensores, ações e perfis estão documentados em `audit-notes/module-00-09-interface-semantic-versioning.md`.

**Próxima etapa prevista pela ordem do plano mestre:** tratar política de falhas observáveis e integridade transacional (item 5 da Fase 0), antes de avançar aos portões das fases subsequentes. A integração completa dos contratos em snapshots e mensagens será retomada nas dependências próprias, sem antecipar estados duráveis de entrega/exame/aceitação.

### Unidade incremental concluída — recuperação observável do despacho de eventos

Como primeira unidade do item 5, o `EventBus` foi auditado e corrigido para isolar falhas de handlers. Um destinatário que lança exceção não impede os demais handlers específicos ou wildcard; a falha é registrada por evento e destinatário em `DispatchFailure`, e `retry_failed()` repete apenas as entregas falhas. Evidência: `audit-notes/module-00-10-event-dispatch-failure-recovery.md`; regressão focada: **25 passed**.

Esta unidade não fecha a integridade transacional da Fase 0: o registro de falhas ainda é em memória, o fechamento de `WorldKnowledgeMemory` e a fila de chat ainda precisam preservar lotes após erro, e commits em múltiplos arquivos ainda exigem protocolo de recuperação. Nenhum banco experimental foi alterado.

**Próxima unidade prevista:** corrigir flush/close de `WorldKnowledgeMemory`, com falha de persistência observável e lote pendente recuperável; depois tratar consistência multi-arquivo separadamente.

### Unidade incremental concluída — recuperação de flush e close da memória coletiva

O módulo 0.11 revalidou `WorldKnowledgeMemory.close()`, `_leave_round()` e `_flush_pending_chat()`. O flush agora só remove o lote pendente depois da confirmação bem-sucedida da escrita; falhas deixam `_pending_chat` disponível para retry, inclusive quando ocorrem na saída normal de uma rodada. `close()` não engole falhas de flush ou `COMMIT`: registra a primeira exceção recuperável, tenta rollback do handle que não confirmou, fecha os recursos e relança a falha ao chamador.

Evidência: `audit-notes/module-00-11-world-knowledge-flush-close-recovery.md`; testes novos em `tests/test_world_knowledge_failure_recovery.py`; regressão focada: **36 passed**; suíte completa: **2.290 passed, 33 subtests passed** em 71,10 s.

Esta unidade não implementa atomicidade distribuída entre os bancos principal e de chat, journal de recuperação, aceitação individual de mensagens, snapshots ou interação neural geral. Nenhuma coordenada, direção, distância, recompensa de proximidade ou estratégia específica de B foi introduzida; bancos e históricos experimentais não foram alterados.

**Etapa concluída:** falhas de flush/close são observáveis e lotes pendentes são recuperáveis, documentados em `audit-notes/module-00-11-world-knowledge-flush-close-recovery.md`.

**Próxima unidade prevista:** tratar separadamente consistência multi-arquivo de `WorldKnowledgeMemory`, incluindo diagnóstico e recuperação de estado parcial sem declarar atomicidade global inexistente.

### Unidade incremental — observabilidade de commit parcial entre arquivos SQLite

O módulo 0.12 revalidou a rodada de `WorldKnowledgeMemory` quando o conhecimento e o chat estão em arquivos distintos. A implementação agora expõe `PartialCommitError` com os arquivos confirmados, revertidos, o arquivo que falhou e a causa SQLite original. `stats()["last_round"]` também registra `commit_status`, `committed_files`, `rolled_back_files` e `failed_file`, distinguindo confirmação integral, rollback, falha e estado parcial.

Evidência: `audit-notes/module-00-12-multi-file-commit-observability.md`; regressão em `tests/test_world_knowledge_failure_recovery.py`; testes focados: **37 passed**; suíte completa: **2.291 passed, 33 subtests passed** em 73,52 s; compilação e `git diff --check` aprovados. A unidade não chama commits separados de transação global e não implementa ainda journal/outbox ou reconciliação automática.

**Próxima unidade prevista:** definir protocolo de recuperação e idempotência para estado parcial multi-arquivo, com identidade de operação e registro recuperável, sem misturar tick cooperativo, snapshots ou aceitação individual de mensagens.

### Unidade incremental — journal de operação e recuperação idempotente multi-arquivo

O módulo 0.13 adicionou a tabela aditiva `world_knowledge_operations` aos bancos principal e de chat. `WorldKnowledgeMemory.round()` agora aceita `operation_id` explícito ou gera uma identidade única para a rodada externa, registrando o marcador dentro da transação de cada arquivo. `operation_status()` reconcilia os marcadores após reabertura e distingue `committed`, `partial` e `not_found`; reutilizar uma operação já registrada é recusado para evitar replay silencioso.

Evidência: `audit-notes/module-00-13-operation-journal-recovery-idempotency.md`; regressão em `tests/test_world_knowledge_failure_recovery.py`; testes focados: **38 passed**; suíte completa: **2.292 passed, 33 subtests passed** em 75,07 s; compilação, serialização JSON do diagnóstico e `git diff --check` aprovados. A unidade não implementa atomicidade distribuída nem retry automático de uma operação ambígua.

**Próxima unidade prevista:** auditar os efeitos de arquivamento entre chat e `CollectiveExperienceDeposit` em arquivos separados, incluindo cursor, lote, reinício e prevenção de duplicação/perda.

### Unidade incremental — recuperação do arquivamento em depósito separado

O módulo 0.14 corrigiu a integração do ciclo TTL quando `CollectiveExperienceDeposit` usa arquivo distinto do chat. `WorldKnowledgeMemory` agora escolhe `archive_in_transaction()` apenas quando os caminhos coincidem; em arquivos separados, usa o cursor persistente e a transação própria do depósito. Após reinício, `configure_message_lifecycle()` reconstrói os mapas existentes no chat, permitindo retomar a expiração.

Evidência: `audit-notes/module-00-14-separate-deposit-recovery.md`; regressão em `tests/test_world_knowledge_failure_recovery.py`; testes focados: **53 passed**; suíte completa: **2.293 passed, 33 subtests passed** em 72,52 s; compilação e `git diff --check` aprovados. A unidade preserva a transação conjunta quando os arquivos são o mesmo e não declara atomicidade distribuída.

**Próxima unidade prevista:** auditar a correlação explícita entre o journal de `WorldKnowledgeMemory` e o cursor do depósito, sem misturar aceitação individual, snapshots ou tick cooperativo.

### Unidade incremental — correlação explícita entre operação e cursor de arquivamento

O módulo 0.15 adicionou ao `CollectiveExperienceDeposit` o journal aditivo `archive_operations`, correlacionando `operation_id`, mapa, cursor anterior, cursor posterior e retenção. `WorldKnowledgeMemory` agora transmite a identidade da rodada ao arquivador nos caminhos de arquivo separado e compartilhado, mantendo compatibilidade com callbacks legados. Repetições da mesma operação no mesmo mapa retornam o resultado registrado sem duplicar eventos ou agregações; uso cruzado da identidade é rejeitado.

Evidência: `audit-notes/module-00-15-operation-cursor-correlation.md`; regressão em `tests/test_world_knowledge_failure_recovery.py`; testes focados: **14 passed**; suíte completa: **2.294 passed, 33 subtests passed** em 71,75 s; compilação e `git diff --check` aprovados. A unidade não declara atomicidade distribuída nem mistura aceitação individual, snapshots ou tick cooperativo.

**Etapa concluída:** a identidade comum entre journal de rodada e cursor/lote do depósito está persistida e consultável, com retry local idempotente.

**Próxima unidade prevista:** auditar a unidade seguinte do plano mestre, preservando a separação entre recebimento, arquivamento coletivo, aceitação individual e utilização de conhecimento.

### Unidade incremental — observabilidade de tipos de mensagem desconhecidos

O módulo 0.16 revalidou a separação entre recebimento e uso no executor real. O arquivamento coletivo já preservava tipos não agregados, mas `_ingest_collective_messages()` descartava silenciosamente qualquer tipo que não tivesse consumidor conhecido. Isso contrariava o portão da Fase 0 para tipos desconhecidos e impedia diagnóstico da fronteira de recebimento.

`EpisodeRunner` agora preserva mensagens desconhecidas em `unhandled_collective_messages`, contabiliza `unknown_messages` e `messages_received`, e não as interpreta nem grava automaticamente na memória individual. Mensagens próprias não são contadas como recebidas. Evidência: `audit-notes/module-00-16-unknown-message-observability.md`; regressão focada: **58 passed**, além de compilação e `git diff --check` aprovados.

Durante a auditoria, foi confirmada uma dependência separada da Fase 2: em certos modos, `transition-evidence` recebido ainda é convertido diretamente em memória individual sem um ciclo durável universal de exame, aceitação, rejeição, adiamento, incorporação, recuperação e uso. Essa lacuna foi documentada, mas não implementada neste módulo para não antecipar escopo da Fase 2.

**Etapa concluída:** tipos de mensagem desconhecidos não desaparecem silenciosamente no recebimento do executor e permanecem distinguíveis de conhecimento aceito.

**Próxima unidade prevista:** revalidar o portão integrado da Fase 0 e encerrá-la formalmente se os cinco contratos fundamentais estiverem demonstrados nos fluxos reais; caso contrário, implementar somente a próxima lacuna da Fase 0.

### Revalidação do portão integrado — Fase 0 permanece aberta

O módulo 0.17 revalidou os cinco contratos fundamentais nos caminhos reais e não encerrou a Fase 0. A evidência atual ainda não basta para afirmar que snapshots individuais preservam namespace/proveniência vinculantes, que todos os produtores genéricos exigem contexto universal antes de persistência/entrega, que a autorização de orientação de B é uma política vinculante do experimento ou que registros persistentes heterogêneos compartilham identidade, classificação e versão por registro.

Evidência e limites: `audit-notes/module-00-17-phase0-gate-review.md`. Nenhum código, teste, configuração ou banco foi alterado nesta revalidação; a suíte publicada após o módulo 0.16 permanece em **2.295 passed, 33 subtests passed**.

**Próxima unidade de implementação:** definir e implementar identidade/proveniência para snapshots e checkpoints, incluindo contexto obrigatório de produtores genéricos e compatibilidade explícita de legados. Depois, reforçar a política de acesso para sensores orientados a B. O ciclo individual de aceitação e uso continua reservado à Fase 2.

### Implementação incremental — identidade e proveniência de snapshots/checkpoints

O módulo 0.18 implementou o contrato mínimo de identidade e proveniência para snapshots individuais e checkpoints populacionais. `IndividualSnapshot` agora pode carregar `experiment_id`, `namespace` e `provenance`; `FileIndividualRepository` valida esses campos quando vinculado a um experimento. `FileGenerationCheckpointRepository` recebe o `experiment_id` canônico, persiste a identidade e uma proveniência mínima nos novos documentos e rejeita checkpoints de outro experimento antes da restauração. Documentos legados sem identidade só são aceitos com `allow_legacy=True`, evitando promover ausência de contexto a pertencimento válido.

O `CoreService` propaga o `experiment_id` da sessão ao repositório de checkpoints. A alteração é aditiva e não migra, mistura ou modifica bancos/históricos existentes. Evidência: `audit-notes/module-00-18-snapshot-checkpoint-provenance.md`; regressão focada: **47 passed**; suíte completa: **2.297 passed, 33 subtests passed**; compilação e `git diff --check` aprovados.

Este módulo não implementa o ciclo individual da Fase 2, não fecha a política vinculante contra orientação de B em APIs genéricas e não torna obrigatório o contexto em todos os produtores genéricos. A Fase 0 permanece aberta.

**Etapa concluída:** snapshots e checkpoints vinculados a um experimento preservam e validam identidade/proveniência, com compatibilidade legada explícita.

**Próxima unidade prevista:** tornar contexto e classificação obrigatórios nos produtores genéricos antes da persistência/entrega, separadamente da política de acesso para sensores orientados a B.

### Implementação incremental — modo normativo de contexto em produtores genéricos

O módulo 0.19 adicionou `EventBus(require_context=True)`. Nesse modo, a publicação exige `experiment_id`, `episode_id` e `access_class` explícitos e válidos; uma publicação rejeitada não avança a sequência. Metadados desconhecidos continuam falhando de forma observável. `EventBus()` sem a opção permanece compatível com produtores legados, sem transformar compatibilidade histórica em evidência de conformidade normativa.

Evidência: `audit-notes/module-00-19-strict-event-context.md`; regressões focadas: **14 passed**; suíte completa: **2.299 passed, 33 subtests passed**; compilação e `git diff --check` aprovados.

O modo estrito ainda não foi ativado globalmente: o fluxo real de `EpisodeRunner` não recebe uniformemente o `experiment_id` da sessão/coordenador. Não se declarou o portão fechado nem se misturou esta dependência com a política de sensores orientados a B.

**Etapa concluída:** existe uma barreira genérica verificável para contexto e classificação obrigatórios, com compatibilidade legada explícita.

**Próxima unidade prevista:** propagar o `experiment_id` canônico do experimento/coordenador aos episódios e ativar o modo normativo nos fluxos reais, mantendo bootstrap e legados distinguíveis.

### Implementação incremental — propagação do contexto canônico aos episódios gerenciados

O módulo 0.20 propagou o `experiment_id` do `CoreService` através de `PopulationFactory` até `EpisodeRunner`, `World` e `EventBus`. Episódios gerenciados agora configuram identidade de experimento e episódio e ativam `require_context=True`; eventos runtime carregam classificação explícita. A reprodução preserva o identificador na geração seguinte e a restauração de checkpoints novos o injeta novamente na população reconstruída. Execuções standalone sem identidade continuam compatíveis, mas não são classificadas como fluxo normativo de experimento.

Evidência: `audit-notes/module-00-20-experiment-context-propagation.md`; testes focados: **42 passed**; suíte completa: **2.300 passed, 33 subtests passed**; compilação e `git diff --check` aprovados.

O módulo não encerra a Fase 0: produtores/tabelas heterogêneos ainda podem depender de envelopes próprios, e a política de acesso contra orientação de B permanece pendente. O ciclo de aceitação individual continua reservado à Fase 2.

**Etapa concluída:** o fluxo gerenciado principal preserva e valida `experiment_id` até episódios, eventos, reprodução e restauração.

**Próxima unidade prevista:** auditar registros persistentes heterogêneos restantes e aplicar envelope de identidade/classificação/versão onde o contrato ainda não é universal, sem misturar a política de sensores orientados a B.

### Implementação incremental — identidade por registro na memória episódica

O módulo 0.21 atualizou `EpisodeMemoryRepository` para schema 2, adicionando `experiment_id` à tabela `individual_episodes`. A migração de bancos schema 1 é aditiva e detectável. Repositórios vinculados validam a identidade em gravação, busca, ajuste tardio e importação; registros sem identidade só passam com `allow_legacy=True`. Exportações schema 2 preservam a identidade por episódio e importações schema 1/2 mantêm compatibilidade explícita.

Evidência: `audit-notes/module-00-21-episodic-record-provenance.md`; regressões focadas: **71 passed**; suíte completa: **2.301 passed, 33 subtests passed**; compilação e `git diff --check` aprovados.

O repositório ainda pode ser usado standalone sem identidade e nem toda integração externa o constrói com o `experiment_id` do `CoreService`; essa dependência não foi mascarada como resolvida. A Fase 0 permanece aberta e o ciclo da Fase 2 não foi antecipado.

**Etapa concluída:** registros episódicos suportam identidade de experimento por linha, mismatch observável e legado explicitamente autorizado.

**Próxima unidade prevista:** ligar o repositório episódico ao contexto do coordenador/serviço nos pontos de criação existentes e auditar o próximo registro persistente heterogêneo, sem misturar a política de sensores orientados a B.

### Implementação incremental — repositório episódico no fluxo gerenciado

O módulo 0.22 confirmou que `CoreService._build_coordinator()` não injetava `EpisodeMemoryRepository`; por isso, apesar da identidade por registro adicionada no módulo 0.21, a execução real gerenciada não persistia episódios nesse repositório. O serviço agora cria `runs/<experiment_id>/episode-memory.sqlite3` vinculado ao identificador canônico e o entrega ao coordenador junto do repositório de experimentos e do mesmo `experiment_id`. Construção e início de execução gerenciada rejeitam repositório ausente ou vinculado a outro namespace. Retomada recria a ligação com a identidade canônica; gravação tardia, consulta e importação mantêm as validações existentes.

Ao percorrer a rota de execução ao vivo, a suíte completa revelou que um callback local (`lambda`) tornava a população não serializável para recuperação temporal. O callback foi substituído por objeto chamável serializável, e as regressões de sessão ao vivo passaram. Evidência: `audit-notes/module-00-22-managed-episodic-repository-integration.md`; testes focados: **74 passed**; suíte completa: **2.304 passed, 33 subtests passed**; `compileall` e `git diff --check` aprovados.

O teste de integração executa duas gerações reais, reabre o repositório, confirma os registros sob o experimento A, rejeita consulta como experimento B e verifica a identidade depois de restauração/reprodução. Importação vinculada ao mesmo experimento preserva a identidade; outro experimento é rejeitado. Caminhos standalone e legados continuam explicitamente separados. Nenhum histórico experimental existente foi alterado.

**Etapa concluída:** integração episódica do `CoreService` com namespace canônico, inclusive em execução ao vivo e retomada.

**Próxima etapa:** reavaliar os cinco contratos fundamentais no portão integrado da Fase 0, verificando os caminhos reais de produção, persistência, importação/exportação, recuperação, reprodução e restauração. A Fase 0 só será encerrada se os critérios do prompt e do plano mestre estiverem evidenciados; dependências futuras não serão implementadas como módulos 0.x.

### Reavaliação integrada do portão — Fase 0 permanece aberta

No módulo 0.23, os cinco contratos fundamentais foram reavaliados no HEAD `03acdd63309e9844bdf4e6a9e01b68edda75d39d`. A decisão é manter o portão aberto: (1) autorização genérica explícita ainda pode conduzir sensores de direção/distância/proximidade de B à rede; (2) classificação do `World` tem valor padrão PUBLIC e envelopes importados não têm validação interna universal; (3) `WorldKnowledgeMemory` do `CoreService` não recebe `experiment_id`, e exportação episódica vinculada não valida registros; (4) contratos semânticos de interface não são serializados em snapshots individuais, e mensagens cooperativas não têm versão semântica do payload; (5) persistem limites concretos de classificação multi-arquivo, recuperação durável de falhas do `EventBus` e retomada após lifecycle ilegível.

Evidência detalhada e escopo: `audit-notes/module-00-23-integrated-phase0-gate-review.md`. Baterias focadas executadas pelos auditores: **72**, **115**, **109**, **51** e **26 passed** para os cinco contratos, respectivamente. Os testes aprovados não substituem os cenários ausentes indicados no relatório. Nenhum banco ou histórico foi alterado.

**Próxima correção fundamental:** proibir exposição neural de B também nas rotas de autorização genérica e de restauração de snapshot, com regressões para goal vector e proximidade. Fazer uma unidade por vez e voltar a reavaliar o portão quando as lacunas fundamentais estiverem fechadas, sem antecipar dependências da Fase 2.

### Implementação incremental — barreira vinculante de segredo de B

O módulo 0.24 fechou a rota confirmada de `GoalVectorSensor`: `allow_goal_guidance=true` agora é rejeitado no `PhaseLoader`, na fábrica de sensores e na restauração de snapshots. `goal_vector` e `proximity(goal)` não podem ser configurados; leitura e consulta direta de `GoalVectorSensor` também falham explicitamente. As proteções runtime já existentes de `RaySensor` e `ProximitySensor` para entidades GOAL foram preservadas.

Evidência: `audit-notes/module-00-24-binding-secret-b-sensor-barrier.md`; regressões focadas: **75 passed**; suíte completa: **2.307 passed, 33 subtests passed**; compilação e `git diff --check` aprovados. Configurações/snapshots legados que solicitam orientação de goal agora falham de forma visível em vez de ativarem dados proibidos. Nenhum banco ou histórico foi alterado.

**Etapa concluída:** a rota genérica de vetor/proximidade de B constatada na reavaliação está fechada nos caminhos testados. A Fase 0 permanece aberta; próxima lacuna a tratar: classificação explícita de acesso no envelope produzido por `World` em modo gerenciado, sem presumir PUBLIC quando o chamador não classificou o evento.


### Implementação incremental — classificação explícita nos eventos produzidos por `World`

O módulo 0.25 removeu o default `PUBLIC` silencioso de `World.emit_event()`. Em modo gerenciado (`EventBus.require_context=True`), a omissão de `access_class` agora falha antes da publicação e sem avançar a sequência; em `World()` standalone/legado, `None` mantém o fallback compatível para `PUBLIC`. As 36 chamadas internas auditadas em `carry`, `episode`, `objectives`, `physics`, `scenario` e `world` passam classificações explícitas. Objetivos/fases e zonas GOAL são protegidos como `MISSION_SECRET`; eventos ligados ao indivíduo são `INDIVIDUAL`; eventos operacionais do ambiente são `RESTRICTED` ou `DEBUG` conforme a finalidade.

Evidência: `audit-notes/module-00-25-explicit-world-event-access-classification.md`; testes focados: **88 passed**; suíte completa: **2.309 passed, 33 subtests passed**; `compileall` e `git diff --check` aprovados. Testes exercitam falha sem incremento da sequência, caminho standalone legado, evento de falha de fase e classificação runtime da zona GOAL. Auditoria AST encontrou classificação explícita em **36/36** chamadas internas a `emit_event()`.

Eventos de bootstrap anteriores à configuração de contexto continuam sem reescrita retroativa e podem não ter identidade de episódio/experimento; o módulo não declara envelope universal nem aplicação uniforme de classes pelos consumidores downstream. Nenhum banco/histórico experimental foi modificado. **A Fase 0 permanece aberta.**

**Etapa concluída:** omissão de classificação não pode mais herdar silenciosamente `PUBLIC` pelo produtor `World` em contexto gerenciado.

**Próxima unidade:** auditar e vincular `WorldKnowledgeMemory` criado por `CoreService._new_session()` ao `experiment_id` canônico, cobrindo abertura/reabertura e rejeição de namespace divergente. Separar essa dependência do restante do relatório 0.23 e não antecipar aceitação individual ou outras responsabilidades de fases posteriores.


### Implementação incremental — namespace experimental da memória coletiva gerenciada

O módulo 0.26 conectou `CoreService._new_session()` à identidade canônica: `WorldKnowledgeMemory` recebe `experiment_id` na criação e na retomada. Para não bloquear bancos gerenciados anteriormente sem marcador nem descartar seus dados, o serviço usa um opt-in restrito de adoção do legado no arquivo único `runs/<experiment_id>/world-knowledge.sqlite3`. O opt-in exige identidade explícita, não permite banco de chat separado e apenas acrescenta o marcador; o modo padrão continua rejeitando associação retroativa de banco com histórico, e namespaces existentes incompatíveis continuam falhando. A gravação do marcador não substitui namespace concorrente.

Evidência: `audit-notes/module-00-26-managed-world-knowledge-experiment-namespace.md`; testes focados: **39 passed**; suíte completa: **2.312 passed, 33 subtests passed**; `compileall` e `git diff --check` aprovados. A integração cria sessão sobre banco legado temporário com mensagem, executa geração, retoma com nova instância do serviço e confirma identidade e mensagem preservadas. Nenhum histórico preexistente do projeto foi alterado.

**Etapa concluída:** `WorldKnowledgeMemory` do fluxo gerenciado agora valida o namespace canônico sem sacrificar os dados de serviço legados isolados por pasta. A Fase 0 permanece aberta.

> **Adendo — correção definitiva da F3.17 (2026-12-09, Fase G):** o "opt-in restrito de adoção do legado" descrito acima foi **rejeitado e removido**. A investigação da Fase B (`docs/forense-12x12/f3-17-correcao/fase-B-investigacao.md` §6.2) provou que a restrição alegada não era verificada pelo código — qualquer banco legado sem marcador colocado em `runs/<experiment_id>/world-knowledge.sqlite3` era adotado, e o seu histórico passava a ser servido como conhecimento do novo experimento. O bypass foi removido na Fase C (commit `3e32b162`): o parâmetro `allow_legacy_namespace_adoption` deixou de existir no `WorldKnowledgeMemory` e no `CoreService`, e a rejeição de banco legado com histórico é agora incondicional. Prevalece a regra sem exceção (módulos 00-05, 00-06 e 36), registada em `REGRAS_DO_PROJETO.md` §7. A divergência D5 e a decisão D-1 ficam resolvidas pelo fecho. O teste de regressão do módulo 0.26 foi invertido na Fase E como teste permanente do fecho. Regressão documentada em `docs/forense-12x12/f3-17-correcao/fase-G-regressao.md`. O texto original deste parágrafo é preservado como registo histórico.

**Próxima unidade:** auditar `EpisodeMemoryRepository.export_json()` contra registros carregados com identidade ausente ou divergente; corrigir somente a validação/exportação vinculada, preservando caminhos legacy/standalone explicitamente autorizados.


### Implementação incremental — validação de identidade na exportação episódica

O módulo 0.27 corrigiu a lacuna em `EpisodeMemoryRepository.export_json()`: cada linha selecionada agora passa por `_validate_loaded_experiment()` antes de ser serializada. Exportação vinculada rejeita identidade de outro experimento em qualquer caso e rejeita identidade ausente, salvo quando `allow_legacy=True`; neste último caso, o campo legado permanece ausente. Repositórios standalone mantêm compatibilidade. A exportação continua somente leitura.

Evidência: `audit-notes/module-00-27-episode-export-identity-validation.md`; testes focados: **89 passed**; suíte completa: **2.314 passed, 33 subtests passed**; `compileall` e `git diff --check` aprovados. As regressões exercitam registros corrompidos/mismatched e sem identidade em bancos temporários, além de permissões explícitas de legado e compatibilidade standalone. Nenhum histórico do projeto foi alterado.

**Etapa concluída:** a identidade de cada registro selecionado é validada antes de sair pela API de exportação episódica. A Fase 0 permanece aberta; inspeção do `record_json` interno e validação universal de envelopes permanecem pendentes e não foram misturados nesta unidade.

**Próxima unidade:** auditar estruturalmente os envelopes internos de `record_json` nos caminhos de importação/exportação, preservando legados de forma explicitamente distinguida e sem antecipar os ciclos de aceitação/aprendizagem da Fase 2.


### Implementação incremental — validação estrutural do `record_json` episódico

O módulo 0.28 confirmou que `import_json()` copiava `record_json` sem validação e que `export_json()` o mantinha opaco. O repositório agora exige JSON estrito com raiz objeto nas duas fronteiras. Registros legados sem `kind` permanecem opacos e preservados; envelopes marcados como `episode_record` precisam usar schema version 1 suportado, payload objeto e tipos estruturais válidos nos contêineres conhecidos. Quando presentes, `episode_id`, `individual_id`, `phase_id` e `phase_version` em `payload.metadata` devem coincidir com a linha externa. Campos ausentes em metadata legada continuam aceitos; conflito é erro observável. Importação permanece atômica e campos adicionais continuam preservados.

Evidência: `audit-notes/module-00-28-episode-record-json-envelope-validation.md`; testes focados: **85 passed**; suíte completa: **2.331 passed, 33 subtests passed**; `py_compile` dos arquivos alterados e `git diff --check` aprovados. Regressões incluem JSON inválido/não estrito, versão/tipo/payload incompatíveis, estrutura inválida, conflito de identidades, rollback de importação, validação na exportação e compatibilidade com objetos/envelopes legados. Nenhum banco/histórico experimental foi alterado.

A unidade não valida semanticamente cada evento/ação, não altera `save_episode()` ou ajustes tardios e não transforma a compatibilidade opaca de legados em conformidade universal. A Fase 0 permanece aberta; não foram implementadas responsabilidades de aceitação ou aprendizagem da Fase 2.

**Etapa concluída:** as APIs episódicas de importação e exportação detectam `record_json` inválido e envelopes marcados incompatíveis, verificam conflitos de identidade disponíveis e mantêm os registros legados preservados.

**Próxima unidade:** após commit, push e verificação do SHA remoto/árvore limpa, retomar a próxima lacuna comprovada do portão integrado 0.23, sem ampliar artificialmente o escopo da Fase 0.


### Implementação incremental — contratos semânticos em snapshots individuais (módulo 0.29)

O módulo 0.29 fechou a lacuna confirmada no portão integrado: `IndividualSnapshot` agora persiste os `InterfaceContract`s completos dos sensores e da ação do corpo. Na restauração, os contratos são reconstruídos e comparados por assinatura canônica, incluindo identidade, versão, largura, semântica, unidade, normalização, parâmetros e classificação de acesso. Uma alteração de significado com a mesma dimensão é rejeitada antes da restauração; a ação também é vinculada ao contrato esperado do corpo circular ou retangular.

Snapshots sem `interface_contracts` continuam aceitos apenas como compatibilidade legada explícita e não são promovidos a prova de conformidade semântica. A alteração não modifica bancos ou históricos de experimentos e não introduz qualquer orientação de B.

Evidência: `audit-notes/module-00-29-snapshot-interface-contracts.md`; testes focados: **12 passed**; regressão ampliada: **68 passed**; suíte completa: **2.335 passed, 33 subtests passed** em 76,29 s; `py_compile` e `git diff --check` aprovados.

A Fase 0 permanece aberta. Esta unidade não implementa envelope semântico universal de mensagens cooperativas, recuperação durável de falhas do `EventBus`, validação universal de registros heterogêneos ou estados de aceitação da Fase 2. **Próxima unidade:** revalidar o portão integrado e selecionar somente a próxima lacuna comprovada entre registros heterogêneos e recuperação durável, sem ampliar o escopo.


### Implementação incremental — contrato semântico do payload cooperativo (módulo 0.30)

A auditoria do codec cooperativo confirmou que `TeamMessage` carregava somente uma tupla numérica de largura fixa e que o `CooperativeDecisionCodec` a interpretava por posição, sem versão ou semântica persistida. O módulo 0.30 adicionou `payload_contract` aditivo com versão, largura e semântica; o bus preserva esse campo em `TeamMessage.to_dict()` e snapshots sem alterar a versão pública do documento. Mensagens legadas sem contrato continuam distinguíveis e compatíveis.

O codec agora publica seu contrato e rejeita mensagens que declaram contrato incompatível antes de decodificá-las. Nenhuma orientação de B foi introduzida e não foram implementados estados de aceitação individual.

Evidência: `audit-notes/module-00-30-cooperative-payload-contract.md`; regressão cooperativa: **84 passed**; suíte completa: **2.340 passed, 33 subtests passed** em 71,19 s; compilação e `git diff --check` aprovados.

A Fase 0 permanece aberta. O módulo não fecha o envelope universal de todas as mensagens, a recuperação durável do `EventBus` ou o ciclo cognitivo da Fase 2. **Próxima unidade:** revalidar o portão integrado e selecionar a próxima lacuna comprovada sem ampliar o escopo.


### Implementação incremental — journal recuperável de falhas do EventBus (módulo 0.31)

O módulo 0.31 tratou a lacuna de volatilidade identificada no portão integrado. `WorldEvent` pode ser reconstruído de seu envelope, `DispatchFailure` pode ser serializada, e `EventBus` expõe journal versionado por `failures_snapshot()` e restaura falhas por `restore_failures_snapshot()`. Falhas permanecem observáveis quando o retry ainda falha; handlers ausentes não são tratados como sucesso.

A unidade não declara persistência automática, atomicidade distribuída ou retry automático: o chamador ainda deve armazenar o journal e registrar handlers compatíveis após reinício.

Evidência: `audit-notes/module-00-31-event-failure-journal.md`; regressão focada: **23 passed**; suíte completa: **2.342 passed, 33 subtests passed** em 71,52 s; `py_compile` e `git diff --check` aprovados.

A Fase 0 permanece aberta. **Próxima unidade:** revalidar o portão integrado e selecionar a próxima lacuna comprovada sem implementar aceitação cognitiva da Fase 2.
