# Regras do Projeto NeuralLinkGame

Este documento define as regras fundamentais que orientam o comportamento dos indivíduos, a avaliação de desempenho e a evolução do NeuralLinkGame.

Estas regras são permanentes e devem ser respeitadas em todos os cenários, experimentos, implementações, testes e futuras alterações. Nenhuma otimização ou mecanismo auxiliar pode contradizê-las.

## 1. Missão sem pistas

- O indivíduo recebe uma missão ou objetivo, mas a missão não define nem limita o processo de exploração.
- **A exploração é o eixo central do comportamento do indivíduo.** É explorando, investigando e produzindo conhecimento que ele amplia a compreensão do mundo e pode descobrir como cumprir a missão.
- No cenário A→B, B continua sendo a missão principal e o objetivo final, mas não é o foco usado para orientar, medir ou julgar cada ação exploratória. B só pode aparecer como consequência do processo de exploração, nunca como uma pista que conduza esse processo.
- Nunca fornecer ao indivíduo pistas sobre onde encontrar o objetivo, sua direção, distância, rota, posição, localização provável ou caminho correto.
- Não entregar mapas com a localização do objetivo, trajetórias prontas, coordenadas ocultas ou informações equivalentes.
- O indivíduo precisa descobrir por conta própria como cumprir a missão, usando suas capacidades, experiências e conhecimentos legitimamente disponíveis.
- Uma rota não é considerada errada apenas porque não levou diretamente ao objetivo. Como o indivíduo não conhece a localização do objetivo, explorar caminhos diferentes faz parte da busca.

## 2. Punições

As punições existem para desestimular comportamento improdutivo, não para impedir exploração legítima nem para ensinar uma rota.

### 2.1 Repetição improdutiva de célula: -30

A terceira entrada na mesma célula pode gerar a penalidade de **-30**, desde que o contexto confirme repetição improdutiva ou comportamento sem propósito.

**Proteção obrigatória:** não aplicar essa punição quando a repetição fizer parte de uma missão, plano coerente, tentativa legítima, desvio necessário, interação ou outra ação com finalidade identificável. A contagem de visitas, sozinha, não prova que o indivíduo está andando a esmo.

### 2.2 Inatividade: -20

Aplicar **-20** quando o indivíduo completar **10 passos consecutivos sem se movimentar e sem executar uma ação relevante**.

Movimento válido ou ação relevante interrompe a sequência. Não confundir espera necessária, interação ou execução de uma ação com inatividade improdutiva.

**Definição de "se movimentar" (Fase C, missão pós-forense 12×12):** progresso líquido — deslocamento líquido de pelo menos **0,3 unidades de mundo nos últimos 10 passos**, ou ação relevante no passo. Deslocamento bruto por passo NÃO conta: empurrar a parede em linha reta (0,0), oscilar sem sair do lugar e deslizar raso ao longo de uma parede (líquido ≤ 0,2 em 10 passos) são inatividade; andar, deslizar na diagonal ao longo de uma parede (0,707 em 10 passos) e circular são movimento. O que se corrige é a MEDIÇÃO (o sinal de estagnação chega ao cérebro para que ele aprenda) e a distinção entre progresso e ruído de movimento — não uma exigência de deslocamento: observar, esperar, planejar ou interagir continuam sendo comportamentos legítimos, e a interação relevante (coletar, abrir, ativar, concluir) interrompe a contagem.

### 2.3 Repetição improdutiva contextual (D9): -1

Aplicar **-1 após 10 repetições improdutivas consecutivas comprovadas**, conforme a avaliação contextual do planejamento e do histórico recente.

- A avaliação deve considerar o que o indivíduo estava tentando fazer e o resultado das ações.
- Trocar de plano não transforma automaticamente uma sequência em comportamento produtivo nem apaga evidências de repetição improdutiva.
- Uma ação nova, descoberta, interação útil ou progresso coerente deve ser considerada na avaliação.
- Nunca punir apenas por explorar uma região, escolher uma direção diferente ou não encontrar imediatamente a missão.

### 2.4 Pressão por ausência de descoberta global: -10

A pressão de exploração aplica **-10 por intervalo configurado sem uma nova descoberta global válida**, respeitando a janela inicial de tolerância definida pelo mecanismo.

O indivíduo nasce com o conhecimento espacial herdado. Portanto, visitar uma área já conhecida pela memória coletiva não é uma descoberta global nova. A pressão serve para estimular novas descobertas para a população, sem revelar ao indivíduo onde elas estão. **Exceção D9-A (2026-12-12):** progresso em direção a um marco conhecido ou seguir uma rota vigente conta como exploração válida — atravessar território conhecido com destino não é punido pela pressão.

### 2.5 Limites das punições

- Não existe punição por “caminho errado” quando o indivíduo não recebeu a localização do objetivo.
- Colisão física, por si só, não significa erro de caminho.
- Não aplicar punição por falta de descoberta global como se fosse prova de que o indivíduo ficou parado ou andou sem propósito. São avaliações diferentes.
- Não duplicar punições pelo mesmo comportamento sem uma justificativa independente e documentada.
- Nenhuma punição pode ser aplicada sem que sua condição e evidência estejam identificadas.

## 3. Bônus

### 3.1 Primeira descoberta global: tabela oficial de pontuação

Conceder ao indivíduo responsável pela primeira descoberta global válida
de uma informação ou célula ainda não registrada pela memória coletiva o
valor da **tabela oficial de pontuação** (``src/neural_link_game/domain/
scoring_table.py``; documentada em ``docs/forense-12x12/fase-B-
pontuacao-selecao.md``): descobrir áreas +1; descobrir mecanismos +2;
descobrir inimigos +2; descobrir como derrotar um inimigo +10; descobrir
itens +2; descobrir como usar um item +3; achar o ponto final B +50;
descobrir como passar/concluir o final +100. Nenhum outro valor pode ser
inventado: um tipo de descoberta sem valor oficial não gera pontos — incluindo qualquer fallback legado (o fallback `new_discovery=2` que pagava +2 a tipos sem valor oficial, ex.: `teleporter-link`, é eliminado/alinhado a esta regra na onda de 2026-12-12; ver §11.3).

A recompensa pertence ao primeiro descobridor reconhecido pela
classificação global, e é paga uma única vez por descoberta global
(verificada por identidade do registro).

### 3.2 Descoberta já conhecida: 0

Uma informação que já existe na memória coletiva concede **0** pontos de descoberta. O indivíduo pode utilizá-la como conhecimento herdado, mas não recebe novamente o bônus global por redescobri-la.

### 3.3 Conclusão da missão

Concluir a missão deve ser reconhecido como sucesso do objetivo e registrado nas métricas e no resultado do episódio. Os valores numéricos da conclusão estão definidos expressamente na tabela oficial de pontuação (ver §3.1): **achar o ponto final B vale +50** (B_FOUND — a descoberta da localização) e **concluir efetivamente o final vale +100** (B_ENTERED — a solução da fase). Encontrar B não é concluir a missão: os dois eventos são separados, e +100 só é devido após a conclusão efetiva do evento final. Concluir é entrar efetivamente em B (satisfazer o objetivo final), não aproximar-se dele. A pontuação de conclusão é contabilidade do avaliador: ela **não** decide a seleção (ver §4) — nenhum bônus de vitória pode esconder os demais problemas da avaliação.

**Esclarecimento (Fase E, missão pós-forense 12×12):** o objetivo REACH tem dois modos (`reach_mode`): `"radius"` (legado — centro do agente dentro de raio_do_alvo + raio_do_agente) e `"cell"` (o centro do agente dentro da célula semântica 1×1 do alvo). A conclusão da missão usa o modo `"cell"` — a vitória por raio, sem pisar na célula de B, colidia com a métrica de cobertura e com esta regra. O modo `"radius"` continua disponível para objetivos de aproximação que o cenário declare explicitamente como tal.

## 4. Prioridade: exploração como processo central; missão como objetivo final

- **A exploração é a atividade central do sistema e o foco da avaliação do comportamento dos indivíduos.** O indivíduo deve explorar, investigar, testar possibilidades e produzir conhecimento.
- No cenário A→B, encontrar B continua sendo a missão principal e o resultado final desejado. Porém, B não é o centro da lógica de exploração nem uma referência para classificar trajetórias, escolhas ou ações como certas ou erradas.
- A descoberta de B deve emergir do conhecimento produzido pela exploração. Não orientar o indivíduo em direção a B, não fornecer pistas e não transformar a ausência de sucesso na missão em evidência de exploração improdutiva.
- A exploração pode ser válida mesmo quando não gera imediatamente uma descoberta global ou não aproxima o indivíduo de uma conclusão observável da missão.
- Como os indivíduos nascem com o mapa e o conhecimento espacial herdados, a avaliação deve considerar o que fazem com esse conhecimento e se suas ações constituem investigação, descoberta, teste ou contribuição exploratória. Não presumir que toda área visitada é nova, nem que a falta de descoberta imediata significa andar a esmo.
- O conhecimento produzido pela exploração deve ampliar a memória coletiva e estar disponível conforme as regras de herança e memória do projeto.
- **Herança (Fase D, missão pós-forense 12×12):** o descendente herda o conhecimento *validado* do ancestral — mapa espacial conhecido e habilidades validadas (como contexto da decisão, nunca como sequência de movimentos nem como decisão substituída) e habilidades refutadas (como evidência negativa) — com a proveniência preservada (o herdado distingue-se do observado diretamente e não vira experiência pessoal nem competência própria do herdeiro). **Não** se herdam pontuação acumulada, rota pronta até B, sequência fixa de movimentos, solução automática nem recompensas já recebidas pelo ancestral. A célula de B e de qualquer alvo de objetivo nunca viajam na herança.
- **Compartilhamento de B (Fase E, missão pós-forense 12×12):** quando a descoberta de B é validada por duas fontes individuais distintas, a célula de B passa a ser conhecimento espacial da POPULAÇÃO — o episódio a semeia no mapa individual (origem `"memory"`), e os nascimentos seguintes já a conhecem. A partilha é só a célula: sem rota, sequência de movimentos, direção, vetor ou teleporte automático; e nunca chega ao indivíduo por sensor ou memória individual antes da descoberta legítima.
- Uma tentativa legítima de exploração nunca pode ser penalizada apenas porque não encontrou B. Comportamento improdutivo exige evidência própria e contextual, independente do sucesso da missão.

### Critério oficial de seleção (missão-primeiro, estável)

A seleção evolutiva usa o ranking **estável missão-primeiro** (``ranking_mode="stable"``, o padrão oficial): conclusão da missão > marcos da missão concluídos (chave > porta > exploração) > competências validadas (sucessos comprovados e repetidos, nunca tentativas) > descobertas individuais por identidade > células distintas visitadas > sobrevivência, mortes, caminhos errados, passos e novidade genética como desempates. O score bruto — incluindo as recompensas de descoberta e o +100 da conclusão — é registrado para auditoria, mas **não** decide a seleção: recompensas não-estacionárias e esgotáveis não podem ordenar a população, e um clone não herda a recompensa de novidade da geração anterior. A exploração continua sendo pontuada e reconhecida; o que o critério impede é que acumular novidades (sobretudo numa região pequena) domine a seleção acima da missão.

## 5. Regra de obediência permanente

As quatro regras anteriores são obrigatórias em todo o projeto:

1. Missão sem pistas.
2. Punições somente para comportamentos improdutivos comprovados e com as proteções contextuais descritas.
3. Bônus de descoberta global concedidos uma única vez ao primeiro descobridor.
4. Exploração como processo central, mantendo a missão principal como objetivo final sem usá-la para julgar a exploração.

Toda implementação, refatoração, experimento, teste, documentação e decisão técnica deve respeitar essas regras. Se o código atual, um teste ou uma proposta entrar em conflito com elas, o conflito deve ser registrado e corrigido. Não alterar silenciosamente as regras para acomodar uma implementação.

## 6. Persistência durável dos artefatos (Fase F, missão pós-forense 12×12)

- **Nenhum dado de experimento vive em armazenamento temporário.** Memória coletiva, genealogia, trajetórias, eventos, genomas, claims e estado temporal (diário de recuperação) são persistidos num diretório durável único por experimento (ver `persistence/experiment_artifacts.py`): `memory/collective.sqlite3`, `generations/` (checkpoints com genomas + `parent_ids` + genealogia), `episodes/episode-memory.sqlite3` (trajetórias e eventos) e `run_logs/` (diário). Um diretório em tmpfs/ramfs (`/tmp`) é recusado por padrão — foi assim que o SQLite da memória coletiva e o run.log do experimento 12×12 se perderam, e os dados perdidos não têm fonte de recuperação.
- **A recusa de tmpfs só é contornada por declaração explícita do operador** (`allow_ephemeral=True` / `--allow-ephemeral-memory-dir`), que aceita a perda. Testes usam-na porque o `tmp_path` do pytest vive em tmpfs; produção nunca a usa por omissão.
- **A rodada termina com checkpoint do WAL e manifesto** (`manifest.json`: SHA-256 e tamanhos dos ficheiros, contagens por tabela, `knowledge_version`): sem checkpoint, copiar o `.sqlite3` copia um banco incompleto, porque o conteúdo confirmado vive no ficheiro `-wal`.
- **Desempenho sem perda de consistência:** as gravações da memória coletiva são loteadas por rodada (1 transação por tick) sobre uma conexão persistente, e a versão do conhecimento é incremental (O(1)); o `synchronous` continua FULL e cada operação fora de uma rodada continua confirmada na hora. Nenhuma informação é removida para poupar memória ou tempo.

## 7. Isolamento entre experimentos (namespace)

O isolamento entre experimentos é uma **invariante arquitetural**: o conhecimento, o histórico e as mensagens de um experimento nunca podem ser servidos como conhecimento de outro experimento, nem por abertura direta nem pelo fluxo gerenciado (`CoreService`).

- **Banco legado com histórico não pode receber experiment_id retroativamente; use um banco isolado.**
- Um banco já carimbado com um `experiment_id` só pode ser aberto por esse mesmo experimento; abrir com outro `experiment_id` é recusado.
- Um banco legado **sem histórico** (tabelas vazias) pode receber o carimbo do experimento na abertura — a política aditiva: usar bancos legados sem identidade continua permitido, só é proibido anexar-lhes uma identidade retroativamente quando já têm histórico.
- **Não existe exceção automática de adoção legada.** Nenhum parâmetro, flag, configuração ou variável de ambiente no fluxo gerenciado dispensa esta regra. Se um banco legado com histórico precisar de ser reutilizado, isso só pode acontecer por uma migração explícita futura — ferramenta de operador separada, fora do fluxo gerenciado, com proveniência declarada e registo — nunca por adoção silenciosa na abertura.
- A rejeição não destrói dados: o arquivo original fica intacto; o operador pode movê-lo para fora do diretório do experimento ou apagá-lo para começar limpo.

## 8. Arquitetura de bancos "2db+x", cadência de nascimento e padrões fixos (decisões de Alexandre, 2026-12-11)

### 8.1 Dois bancos fixos + um por indivíduo ("2db+x")

- Existem **2 bancos de dados fixos + 1 banco por indivíduo**.
- **Banco de herança (fixo):** consultado **uma única vez, no nascimento** do indivíduo. Depois disso, não é consultado novamente durante a vida.
- **Banco de chat (fixo):** é onde os indivíduos **vivos** recebem as atualizações.
- **Banco individual (+1 por indivíduo):** as atualizações recebidas pelo chat são salvas no banco individual; **quando o indivíduo morre, o conteúdo do seu banco vai para o banco de herança**.
- A fonte de verdade são os bancos fixos; o banco individual é a cópia de trabalho do indivíduo.

### 8.2 Sem consulta por tick ao banco geral, sem fila

- Nenhum caminho do sistema pode consultar o banco geral **a cada tick**.
- Não há fila de mensagens: a atualização do chat chega ao indivíduo vivo sem polling por tick e sem enfileiramento.
- É por isso que os experimentos ficam mais rápidos: o custo por tick não inclui consulta ao banco geral nem gestão de fila.

### 8.3 Nascimento a cada 5 ticks, cadência fixa

- O nascimento ocorre a **cada 5 ticks**, com cadência fixa e constante, independentemente do estado da fila de nascimentos (vazia ou cheia).
- O intervalo é **configurável** (`birth_interval`, padrão 5), mas, uma vez configurado, o espaçamento é respeitado em todos os casos — inclusive reposições após mortes simultâneas.
- A cadência fixa existe para **não gerar fila na herança**: nascimentos aglomerados geram mortes aglomeradas e escritas aglomeradas na herança.
- *(Estado em 2026-12-11: o código respeita esta regra desde a onda de correção G5 (2026-12-11): o relógio de cadência `next_birth_tick` reserva um slot por nascimento — `scheduled = max(earliest, next_birth_tick)`, `next_birth_tick = scheduled + birth_interval` — e `birth_interval` é configurável em `experiments.create` (padrão 5, mínimo 1). Antes, a reposição usava o tick da morte quando a fila estava vazia e o último agendado + 5 quando estava cheia.)*

### 8.4 Padrões fixos sem opção

- **`route_planning` sempre ligado, sem opção de desligar.** Não existe parâmetro, flag ou função para desativá-lo; o bloco de rota faz sempre parte da observação.
- **Seed do experimento fixa em 7, sem opção de trocar.** Não existe opção `--seed` nem parâmetro de seed no runner do experimento 12×12; tudo usa a constante única `SEED = 7`. As seeds variadas dentro dos testes não são opção de experimento e permanecem intocadas.

## 9. Contrato chave/porta no editor e na validação (D1/D2, decisões de 2026-12-11)

- No editor por toque, uma chave só existe como chave de porta: fase salva pelo editor com chave sem porta é rejeitada.
- Para cada par chave/porta validado, o editor gera a cadeia de objetivos COLLECT (chave) → ACTIVATE (porta) → REACH (B) e as duas regras da porta (destrancar automático por posse da chave; abrir automático por proximidade de 1,5). Regras parciais do autor são completadas, nunca duplicadas.
- A chave recebe `Carryable(auto_pickup=False)` no carregamento: a ação `pickup` de cenário a pega, mas o `CarrySystem` não a agarra sozinho (com `auto_pickup=True` ela ficaria fora do toque do COLLECT e nunca entraria no inventário).
- A validação de fases salvas exige: chave com COLLECT; porta fechada com `key_id` não vazio, com ao menos uma regra `unlock_door`/`open_door` mirando a si mesma, e com ACTIVATE; regra da própria porta citando a chave da porta e mirando a própria porta. Porta já aberta sem chave é passagem, não cadeado. Chave avulsa COM COLLECT continua válida em documento montado à mão (coletável genérico).
- A checagem porta→chave existe uma única vez (sem duplicata).
- Regras autoradas não podem furar a cadeia: `neutralize` ou `activate_entity(enabled=False)` mirando uma porta é erro de validação (D10.2).

## 10. Decisões aprovadas por Alexandre em 2026-12-11 — Grupo C (A1+B) e D3 (marco DOOR)

### 10.1 Grupo C — cérebro herdado sem interface: expansão legada com interface de destino carimbada (Opção A1 + Opção B)

- Um cérebro herdado **sem interface identificada** (`interface=None`) NÃO é recusado no nascimento: ele é expandido pelo **caminho legado** — os pesos antigos ficam nas primeiras entradas, as entradas novas entram com peso zero, a forma é preservada.
- A **semântica é declarada como arbitrária**: preserva-se a forma, não o significado. Os pesos antigos passam a pesar as primeiras entradas do destino (`self_state` (4) + 1º raio), seja lá o que pesavam antes. Isto fica documentado no código, não implícito.
- A interface de **destino é CARIMBADA** no cérebro expandido (variante A1): o recém-nascido fica identificado e todo o resto do ciclo (anexo, `reset()`, arquivo) funciona sem mais alterações. O carimbo é feito por parâmetro em `expand_brain`, nunca por atribuição direta que contorne a validação do construtor.
- A proveniência é registada nos metadados do nascimento com o marcador **`legacy_expansion`**, para um cérebro carimbado-legado nunca ser indistinguível de um genuinamente conforme.
- Em `expand_brain`, o `assert` nu da pré-condição dimensional é substituído por **`ValueError` explícito com os valores** (`brain.input_size`, largura dos sensores de origem, número de extras, larguras das interfaces de origem e destino), validado **antes** de qualquer mutação de pesos (Opção B). Um cérebro **declarado** mas não-conforme (interface presente, largura errada, sensores não-prefixo, extras fora de subsequência) continua a ser recusado com diagnóstico — o ramo legado só se aplica a cérebros **sem interface**.
- A Opção C (recusa explícita de cérebros sem interface) foi **REJEITADA**: sem fallback no chamador, ela mataria o ciclo no primeiro nascimento que sorteasse um pai legado do arquivo.
- O mesmo ramo legado aplica-se a `enable_spatial_chat_decision` / `enable_individual_learning` quando o membro tem cérebro sem interface **e** largura diferente da interface do episódio (o defeito é o mesmo).

### 10.2 D3 — marco DOOR só por contato sensorial próprio

- Uma porta só se torna marco (landmark) quando o agente **a encontra com os seus próprios sensores**.
- A localização da porta **NUNCA** é partilhada como conhecimento coletivo validado: a porta é adjacente ao quartinho de B, e partilhá-la poderia vazar B.

**Revalidação (Etapa 2 — B1, 2026-12-11, branch `fix/chat-vivos-2026-12-10`):** o código já estava conforme D3 — nenhuma alteração funcional de DOOR foi necessária. Verificação com evidência: `add_landmark(..., LANDMARK_DOOR)` existe só em dois sítios, ambos de experiência própria (`engine/episode.py:1978` — agente adjacente à porta; `:2100` — porta aberta pelo próprio agente, evento `door.opened` com `actor_entity_id == agent_id`); `register_validated_landmark` nunca é chamado com DOOR (`:1293` GOAL, `:1428` só KEY/ENEMY/TRAP via `_landmark_kind_for_discovery_id`, `:1444/:1447` TELEPORT); `_shared_location_discovery_ids` não inclui nenhuma descoberta de porta e `_landmark_kind_for_discovery_id` não tem tipo DOOR; o relato `door-opened` (`:2104`) é feito sem `spatial_cell`, por isso nenhuma localização validada de porta existe no coletivo; o aceite de oferta de mapa só semeia a célula como conhecida, nunca regista marco. Teste 1 revalidado com o cérebro de 45 entradas: o padrão do produtor honesto continua idêntico entre as 4 posições de B, e as 12 features de rota de um agente fresco são `(0.0,)×12` em todas as posições (teste negativo com controlo positivo em `tests/test_musa_mediated_temporal_channel.py`).

## 11. Decisões aprovadas por Alexandre em 2026-12-12 — as nove decisões

Decididas por Alexandre em 2026-12-12 (07:02–07:06), com implementação autorizada às 07:07, push das decisões autorizado às 07:11 e fecho da reconciliação interrompida autorizado às 09:59. Esta secção é a referência normativa; os dossiês em `docs/experiments/chat-vivos-fase1/` guardam as evidências.

### 11.1 Coorte completa — mortes acumuladas (Opção 1)

- A coorte `g` completa quando as mortes de membros **nascidos em `g`** chegam a `pop`; as reposições a partir daí pertencem a `g+1`.
- O predicado antigo de fecho em `record_death` é **removido**, não mantido em coexistência — coexistir fecharia a geração 1 após uma única morte e congelaria o contador (segundo travamento silencioso).
- O contador de mortes por geração é serializado em `to_dict`/`from_dict`.

### 11.2 Sucesso e dreno (decisões 1+2)

- **Sucesso ≡ morte** para reposição e para a coorte: o vencedor torna-se pai via `breed_replacement`, o filho é **mutado como hoje** (não clone exato) e o conhecimento viaja por `transfer_inheritance`.
- **Dreno:** a fila de nascimentos **congela** no limite de duração — drenam-se só os nascimentos já enfileirados; mortes durante o dreno não geram reposição. Custo máximo `pop × 5` ticks.

### 11.3 Valores de pontos e pressão (decisão 7)

- Célula espacial **+1** é o valor oficial confirmado (D10.1); o fallback legado que pagava +2 a tipos sem valor oficial é alinhado à §3.1 (sem valor oficial, sem pontos).
- Piso de morte por score: **−60** (era −30).
- Penalidade de inatividade: **−20** (era −50; ver §2.2).
- **D9-A:** progresso em direção a marco conhecido / rota vigente é exploração válida (ver §2.4).

### 11.4 Teleporte, fitness e habilidades (decisão 6)

- **H-G6:** o teleporte é **aresta do grafo de rotas** — custo do salto 1 tick, bidirecional, só pares validados, com guarda declarada para pad adjacente à sala de B em mapas futuros (a aresta nunca pode revelar a vizinhança de B).
- **H-G7-B:** o fitness conta só descobertas **novas para o indivíduo**, não re-caminhar território herdado nem só as globalmente novas.
- **H-G5:** a identidade de habilidade validada **não é afrouxada ainda** — primeiro mede-se o ruído sensorial real; a decisão contexto+ação vem depois, com esse número. Contar habilidade herdada em uso exige um sinal de uso que hoje não existe.

### 11.5 Herança de linhagem (decisão 3, Opção C)

- Marcos **ENEMY, TRAP e TELEPORT viajam na linhagem**, com o portão de segredo+adjacência das paredes (célula secreta e adjacentes, Chebyshev ≤ 1, excluídas); marco validado pelo coletivo tem **precedência** sobre o herdado.
- **DOOR não viaja** (vazaria B por adjacência; D3 mantém-se), **KEY e GOAL não viajam**, e aceites de chat não são acrescentados à linhagem.

### 11.6 Projetor genérico de desfechos do chat (decisão 5, variante C)

- Um **projetor único restrito** substitui todas as listas fixas de nomes (quatro listas + conjunto vizinho); `produced_information` deriva do mesmo projetor.
- **Fase 1:** teleporte, armadilha, destrancar e morte-com-causa como desfechos tipados, com `result` derivado do evento/tick. **Nunca** coordenadas, células ou identidade de objetivo; conteúdo espacial continua exclusivo da via validada por 2 fontes.
- **Fase 2** (só depois da decisão 8): falha/vitória como facto tipado, sem identidade de objetivo.

### 11.7 Cursor do recém-nascido e sensores de marco/rota (decisão 8 + D5)

- **8-C:** o substituto herda o cursor de chat do pai; nascimento sem pai começa em `latest_message_id`. Um helper único serve os três caminhos de nascimento. Chat é para os vivos; herança é para os nascidos depois.
- **D5 A+B:** bloco por tipo de marco + one-hot do tipo do alvo da rota, **+12 entradas, contrato 45→57**, expansão com peso zero e interface carimbada; marco sob o agente é visível via distância 0 no bloco por tipo.

### 11.8 Rede de segurança no nascimento (V2+V0)

- **Registo durável sanitizado de toda a falha, sempre** — mesmo quando a política é fatal. Sem registo, continuar é silêncio.
- **Redes estreitas por fase** (morte, nascimento e poda separados; consolidação e nascimento separados no exemplo), com **reconciliação de contadores** no scheduler — nenhum fantasma em `live_by_generation`.
- **Disjuntor** de três contadores com assinatura da falha (por linhagem, global consecutivo, taxa): abertura global **para alto com registo**, nunca esvazia a população em silêncio. Parâmetros explícitos relativos a `pop`, documentados e assinalados para revisão de Alexandre.
- Retry 1× respeitando a cadência de 5 ticks só para falha transitória identificada; quarentena por linhagem repetida; fatal-com-registo para corrupção, segredo, bug, inicialização e persistência; **sem retry durante o dreno**; cancelamento nunca é apanhado; limpeza de DB individual órfão/slot ativo no mesmo `except`, por evento, continuando o lote.

## Como usar este documento

Este arquivo é a referência normativa das regras fundamentais do NeuralLinkGame. Consulte-o antes de alterar pontuação, punições, bônus, planejamento, exploração, percepção, memória herdada, seleção ou avaliação dos indivíduos.

Quando uma regra precisar mudar, a mudança deve ser solicitada e aprovada explicitamente pelo responsável pelo projeto, registrada neste documento e acompanhada de testes e atualização do histórico.
