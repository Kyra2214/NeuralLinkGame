# Decisions

> Registro de decisões arquiteturais e seus contextos históricos. O estado atual de implementação por fase está em [STATUS.md](STATUS.md); decisões antigas continuam válidas apenas quando não foram substituídas por decisão posterior explícita.

> Documento consolidado. As seções abaixo preservam os documentos que formavam este grupo.

## Decisão posterior — CLI A→B somente 2+X (2026-12-06)

O ponto de entrada `run_a_to_b_population.main` deve operar somente com a arquitetura 2+X. Foram removidos do `main` os ramos legacy inalcançáveis e seus artefatos de resumo. A compatibilidade direta de `_make_life(population_memory=None)` fica preservada temporariamente para migração coordenada de helpers e testes; a remoção total será uma etapa separada e não deve ser inferida a partir desta limpeza do CLI.

## Decisão posterior — fábrica e testes somente 2+X (2026-12-06)

A migração coordenada foi concluída: `_make_life` exige `PopulationMemoryManager`, os testes comuns usam `Env.plus_x` e os testes que verificavam a ausência de recursos 2+X foram removidos. O modo legacy de arquitetura de memória deixa de ser contrato suportado. `penalty_regime="legacy"` permanece independente e suportado.


---

## Fonte consolidada: `ADR-001-package-boundaries.md`

# ADR-001: fronteiras iniciais dos pacotes

- **Estado:** aceita
- **Data:** 2026-11-28

## Contexto

O projeto precisa permitir evolução independente do editor visual, motor 2D, corpo do indivíduo, cérebro neural, evolução e memória. O repositório não possuía código preexistente.

## Decisão

Adotar pacotes separados para `core`, `domain`, `engine`, `neural`, `evolution` e `persistence`, com contratos explícitos em `contracts.py`. (Os pacotes de interface `rendering` e `editor` foram removidos na Fase 24: a interface é Kotlin/Compose.) A camada `core` contém utilitários sem dependência de interface gráfica ou de bibliotecas neurais.

O cérebro comunica-se por observações e ações abstratas. Entidades do cenário usam comportamentos próprios e não são indivíduos da população por padrão.

## Alternativas consideradas

1. Concentrar todo o projeto em um módulo inicial: rejeitada por criar acoplamento e dificultar a expansão.
2. Usar um motor de jogo externo como arquitetura-base: rejeitada porque o projeto exige engine e editor próprios.
3. Separar todos os pacotes desde o início: aceita, mantendo-os vazios até suas fases de implementação.

## Consequências

- A estrutura permite implementar subsistemas em ordem sem importar dependências gráficas no domínio.
- Interfaces podem precisar evoluir conforme casos concretos surgirem; mudanças devem ser registradas.
- A existência de pacotes vazios não significa que as funcionalidades correspondentes estejam concluídas.
- Nenhuma dependência de runtime foi adicionada nesta etapa.

---

## Fonte consolidada: `ADR-002-component-entity-model.md`

# ADR-002: composição modular de indivíduos

- **Estado:** aceita
- **Data:** 2026-11-28

## Contexto

O indivíduo precisa permitir troca de corpo sem acoplar sensores, movimento e cérebro à geometria visual ou física. O círculo é o primeiro corpo e sua origem local é o centro (0, 0).

## Decisão

- Entidades do mundo recebem um `ComponentHost` que controla anexação, consulta e remoção de componentes.
- `Transform2D` permanece como transformação intrínseca da entidade.
- `CircleVisual` representa somente a aparência.
- `CircleCollider` representa somente a geometria de colisão e calcula seu centro usando o Transform atual.
- `SensorSuite` agrega sensores por contrato.
- `DirectionalMovement` recebe ações abstratas e altera o Transform sem conhecer o cérebro.
- `ModularIndividual` conecta observação, decisão e ação. O cérebro é uma referência separada e recebe somente a tupla de observações.
- O contrato público `IndividualPort` recebe o mundo na observação (`observe(world)`) e expõe a ação por `apply_action(action, delta_seconds)`, sem expor componentes internos ao cérebro.
- O indivíduo pode existir sem cérebro conectado, permitindo uso como entidade física/controlada manualmente.

## Consequências

- Raio visual e raio do colisor podem ser configurados independentemente.
- O colisor acompanha posição, rotação, escala e offset local do Transform.
- Novos corpos podem implementar componentes sem reescrever a população.
- Snapshots do mundo preservam a composição por cópia profunda; componentes futuros com recursos externos deverão definir política própria de snapshot.
- A integração com física e sensores concretos permanece nas fases seguintes.
- `ModularIndividual` adapta `act(...)` para `apply_action(...)`, mantendo o contrato comum coerente com a implementação.

---

## Fonte consolidada: `ADR-003-initial-physics-model.md`

# ADR-003: física 2D inicial

- **Estado:** aceita para o primeiro protótipo
- **Data:** 2026-11-28

## Contexto

O primeiro indivíduo é circular e precisa colidir com outros círculos, paredes/obstáculos retangulares e limites do mundo. O editor poderá girar elementos, portanto o colisor retangular precisa respeitar o Transform.

## Decisão

- Usar integração semi-implícita com passo fixo.
- Separar estado físico (`PhysicsBody`) da geometria de colisão.
- Começar com colisões círculo-círculo, círculo-retângulo orientado e círculo-limites do mundo.
- Resolver contatos por correção posicional e impulso; aplicar atrito tangencial em contatos círculo-círculo.
- Representar perigos, zonas seguras e chegada como zonas circulares independentes.
- Emitir eventos de colisão, morte e chegada; o sistema de objetivos será responsável pelo ciclo completo da tentativa.

## Limitações aceitas nesta etapa

Não há detecção contínua, polígonos, colisão retângulo-retângulo ou solver de múltiplas iterações. Essas limitações serão avaliadas após os primeiros cenários e não devem ser escondidas em documentação.

---

## Fonte consolidada: `ADR-004-phase-json-schema.md`

# ADR-004: formato JSON versionado para fases

- **Estado:** aceita para schema inicial
- **Data:** 2026-11-28

## Contexto

O editor precisa salvar fases portáteis e independentes do banco de experimentos. As fases serão editadas fora da execução e deverão manter referências estáveis.

## Decisão

Usar JSON UTF-8 com envelope `kind`, `schema_version` e `payload`. O payload inicial contém metadados, dimensões de grade, camadas, entidades, Transform e propriedades. O repositório local grava em `phases/<phase_id>.json` por substituição atômica.

## Consequências

- Arquivos são inspecionáveis e portáteis.
- Versões não suportadas são rejeitadas.
- SQLite permanece reservado para dados relacionais de experimentos e memória.
- Objetivos e regras avançadas serão adicionados por evolução explícita do schema.

---

## Fonte consolidada: `ADR-005-element-catalog.md`

# ADR-005: catálogo declarativo e carregamento de elementos

- **Estado:** aceita
- **Data:** 2026-11-28

## Contexto

O editor precisa ampliar a biblioteca de elementos sem codificar cada tipo diretamente na interface. A engine não deve depender do pacote do editor para carregar uma fase.

## Decisão

- Definições de elementos e validação semântica pertencem ao domínio.
- A UI consulta um catálogo declarativo para rótulos, categorias, previews e propriedades.
- `PhaseLoader` converte documentos validados em entidades e componentes do mundo.
- Referências entre teletransportadores e portas/chaves são verificadas antes de carregar.
- Componentes de estado podem existir antes do comportamento ativo, que será implementado nas fases de entidades e objetivos.

## Consequências

- Novos tipos podem ser adicionados ao catálogo e ao factory sem acoplar a UI à engine.
- A engine depende do domínio, nunca do editor.
- O comportamento completo de entidades móveis e interativas continua pendente.

---

## Fonte consolidada: `ADR-006-objective-graph.md`

# ADR-006: grafo declarativo de objetivos

- **Estado:** aceita
- **Data:** 2026-11-28

## Contexto

As fases precisam descrever objetivos simples e compostos sem codificar a solução no cérebro do indivíduo.

## Decisão

Usar um `ObjectiveGraph` serializável, com definições, grupos all/any, dependências, pré-condições e pós-condições. Um `ObjectiveSystem` separado avalia o grafo durante a simulação e emite eventos de progresso/vitória/falha. A lógica pode ser testada com um indivíduo manual sem cérebro e sem população neural.

## Consequências

- Objetivos podem ser sequenciais, simultâneos ou alternativos.
- O grafo é validado antes de carregar a fase.
- O painel inicial edita JSON estruturado; um construtor visual especializado permanece pendente.
- O estado de execução é reiniciável e inspecionável.

---

## Fonte consolidada: `ADR-007-neural-network.md`

# ADR-007: primeira arquitetura neural e estratégia de aprendizado

- **Estado:** aceita para o primeiro cérebro
- **Data:** 2026-11-28

## Contexto

O projeto precisa de um cérebro próprio, inspecionável e evolutivo, sem delegar o mecanismo neural a bibliotecas prontas.

## Decisão

- Começar com MLP feedforward em Python padrão, sem NumPy/PyTorch.
- Usar 26 entradas na suite padrão do círculo, duas saídas direcionais e camadas ocultas 16/12.
- Usar tanh e inicialização Xavier uniforme com seed.
- Não incluir estado recorrente nesta primeira rede.
- Usar evolução populacional dos pesos como estratégia inicial de aprendizado; gradiente/backpropagation não será a primeira estratégia.
- Separar inferência neural de seleção, mutação e cruzamento, que pertencem às fases de evolução.

## Consequências

- O cérebro pode ser clonado, inspecionado e persistido antes da evolução.
- Alterações no tamanho da SensorSuite exigem configuração de rede compatível.
- O desempenho matemático ainda precisa de validação final.

---

## Fonte consolidada: `ADR-008-evolution-v1.md`

# ADR-005: política inicial de evolução

**Estado:** aceita para a primeira implementação, sujeita a revisão após os experimentos finais.
**Data:** 2026-11-28

## Contexto

A Fase 14 precisa produzir gerações reproduzíveis sem misturar a pontuação de descobertas com métricas de eficiência, conclusão e sobrevivência. Também é necessário preservar linhagem, diversidade observável e capacidade de retomar execuções.

## Decisões

1. O score acumulado permanece o critério primário de ranking, conforme as regras iniciais do projeto.
2. Conclusão, sobrevivência, mortes, erros, passos e novidade genética são critérios secundários de desempate. Eles não substituem nem reescrevem o score.
3. A política inicial mantém 50% da população como progenitores, com mínimo configurável de dois quando possível.
4. Elitismo é configurável e o padrão agora preserva um indivíduo (`elite_count=1`): copia intacto o melhor genoma do ranking para a geração seguinte. A cópia não sofre mutação. O valor pode ser alterado explicitamente para experimentos comparativos.
5. A primeira reprodução usa mutação gaussiana determinística nos parâmetros da MLP.
6. Cruzamento de parâmetros fica desativado na primeira versão. Não há ainda uma regra de recombinação demonstrada como segura para pesos e biases desta topologia.
7. A diversidade é medida por distância euclidiana entre vetores de parâmetros. Após a seleção dos sobreviventes, a reprodução forma um conjunto de até quatro progenitores pelo método farthest-first: começa pelo melhor rankeado e escolhe sucessivamente o genoma mais distante do conjunto já selecionado. O tamanho do conjunto é configurável e persistido. Isso preserva diversidade disponível entre os sobreviventes sem ignorar a aptidão primária.
8. A estagnação acompanha o melhor score e a geração exata da última observação.
9. Checkpoints são gravados no início da geração seguinte, junto com avaliação, seleção, diversidade, linhagem, histórico e parâmetros necessários para retomar o ciclo.

## Consequências

- A execução inicial é simples, reproduzível e inspecionável.
- A mutação pode degradar descendentes não elitistas; o elitismo padrão mantém ao menos uma cópia do melhor genoma rankeado. Isso protege o genoma, não garante repetir o mesmo desempenho em episódios futuros.
- Como o score é o critério primário, elitismo preserva o melhor score, não necessariamente o melhor progresso espacial ou a conclusão do objetivo. O alinhamento entre recompensa e objetivo continua sendo uma auditoria separada.
- O cruzamento permanece desligado. A política farthest-first reduz a concentração de progenitores, mas não garante diversidade quando os sobreviventes já possuem genomas iguais ou muito próximos.
- Os valores padrão são parâmetros experimentais, não afirmações de que 50% seja a taxa ótima.

## Revisão

Revisar após a implementação do laboratório e dos experimentos controlados. Comparar variantes de seleção, elitismo, mutação, cruzamento e tamanhos do conjunto de progenitores sem apagar resultados negativos.

---

## Fonte consolidada: `ADR-009-contextual-memory.md`

# ADR-009: memória episódica e memória coletiva contextual

**Estado:** aceita para a primeira implementação, com integração do agente ainda em evolução.
**Data:** 2026-11-28

## Contexto

Uma descoberta útil precisa sobreviver ao fim do episódio e à eliminação de seu autor. Ao mesmo tempo, uma informação válida em uma fase ou região não pode ser aplicada cegamente em outra. O sistema também precisa distinguir a trajetória de um indivíduo do conhecimento que pode ser compartilhado.

## Decisões

1. A memória episódica individual e a memória coletiva são armazenamentos separados.
2. Ambas usam SQLite da biblioteca padrão, sem dependência de serviço externo.
3. A memória episódica preserva experiências, eventos, métricas, snapshots e identidade de episódio/indivíduo/geração.
4. A memória coletiva armazena descobertas e evidências; não compartilha pesos ou parâmetros neurais.
5. A identidade contextual de uma descoberta combina fase, revisão, contexto explícito e ID semântico.
6. Contexto é obrigatório para registrar/consultar conhecimento coletivo.
7. Descobertas validadas exigem estado, ação e consequência não vazios. O produtor/revisor declara a validade; o banco não infere segurança a partir de colisões.
8. Estados candidate, validated, refuted e disputed são preservados com histórico. Refutações não apagam evidências anteriores.
9. Somente descobertas validated são retornadas à consulta destinada ao agente.
10. A memória coletiva é compartilhada imediatamente dentro da geração. Conclusões de objetivos e da fase são os primeiros produtores automáticos de descoberta; outros produtores precisam declarar semântica e contexto.
11. Uma política de replay exato pode reutilizar uma ação coletiva validada quando o vetor sensorial coincide no contexto consultado. Se houver ações conflitantes dentro do limite de distância configurado, o cérebro neural permanece como fallback. O replay não modifica pesos nem topologia.
12. O resolvedor padrão combina fase, revisão e assinatura dos estados dos objetivos antes da ação; o mesmo contexto pré-ação é usado ao registrar a consequência. Contextos mais específicos podem ser fornecidos por callback.
13. A memória episódica pode reproduzir transições do próprio indivíduo somente quando vierem de episódio bem-sucedido, com recompensa não negativa e contexto pré-ação idêntico. Episódios malsucedidos são preservados, mas não alimentam replay.
14. A memória coletiva validada tem prioridade; a memória episódica é consultada quando não há registros coletivos naquele contexto.
15. A pontuação +2 é aplicada quando o episódio reporta uma descoberta já validada e ela é a primeira ocorrência contextual. Duplicatas recebem 0. A promoção tardia de candidato cria uma reivindicação idempotente atribuída à primeira evidência; o coordenador a aplica antes da avaliação/seleção quando ainda está na geração. Após a seleção, o histórico pode ser ajustado, mas a seleção passada não é refeita.

## Consequências

- Descobertas persistem independentemente do score, morte ou seleção do autor.
- Evidências permitem rastrear origem e contexto, além de comparar confirmações e refutações.
- A separação evita confundir memória de trajetória com conhecimento generalizável.
- O replay coletivo exato e o replay episódico de transições bem-sucedidas estão integrados na fronteira de decisão do episódio. Generalização para estados próximos permanece pendente.
- SQLite facilita execução local e exportação portátil, mas backup, migração e recuperação robusta pertencem às fases posteriores.

## Revisão

Revisar após ligar produtores de descoberta adicionais, definir recompensa tardia e integrar consultas ao comportamento do agente. Resultados negativos e refutações devem permanecer no histórico.

---

## Fonte consolidada: `ADR-010-rectangular-body-profile.md`

# ADR-010: segundo perfil corporal e direção diferencial

- **Estado:** Aceita para a prova experimental da Fase 20.
- **Data:** 2026-11-28

## Contexto

O primeiro indivíduo é circular e usa duas saídas direcionais. A Fase 20 precisa demonstrar que um segundo corpo pode usar geometria, colisão, sensores e semântica de ação diferentes sem reescrever população, cérebro ou memória.

## Decisão

Adicionar um corpo retangular experimental com colisor retangular independente e controle diferencial de duas rodas. O perfil declara IDs de corpo/visual/colisor, schema de ação, quantidade de saídas e lista ordenada de sensores/dimensões. A população deriva dimensões da MLP do indivíduo criado pela fase.

A suite retangular adiciona observação explícita das dimensões do corpo. Snapshots passam ao schema 2, mantendo leitura do schema 1 circular. A física passa a resolver colisões mistas necessárias ao segundo corpo.

## Consequências

- O círculo continua padrão e mantém a interface anterior.
- O retângulo usa duas saídas neurais com significado diferente, apesar de manter a mesma dimensão de saída.
- A MLP do retângulo possui dimensão de entrada distinta, portanto pesos não são intercambiáveis automaticamente.
- A transferência de habilidades entre corpos exige mecanismo próprio e permanece pendente.
- A validação de física, sensores e persistência fica reservada à bateria final.

---

## Fonte consolidada: `ADR-011-backup-integrity.md`

# ADR-011: backup portátil com manifesto e restauração conservadora

- **Estado:** Aceita.
- **Data:** 2026-11-28

## Decisão

A Fase 21 introduz um backup ZIP portátil das áreas de dados mutáveis do projeto. Cada arquivo é registrado em manifesto com tamanho e SHA-256. A inspeção integral acontece antes da restauração. A restauração usa staging e não sobrescreve arquivos por padrão. Links simbólicos e caminhos inseguros são recusados.

A varredura de integridade é somente leitura e nunca apaga nem modifica evidências.

## Consequências

- Backups podem ser verificados antes de restaurar.
- Arquivos já existentes ficam protegidos por padrão.
- Banco SQLite e artefatos binários exigem suporte específico futuro.
- Agendamento e retenção automática ficam para submódulos posteriores.

---

## Fonte consolidada: `ADR-012-android-hybrid.md`

# ADR-012: Android como alvo, núcleo Python e interface Kotlin

**Status:** aceita em 2026-11-28 (direção; validação técnica pendente)

## Contexto
A rede neural e o laboratório devem funcionar no Android. O núcleo (domínio, motor, evolução, memória, persistência) é Python de biblioteca padrão e já está separado por interfaces (`WorldPort`, `BrainPort`, `Sensor`). O GIL limita o paralelismo de populações em Python no celular.

## Decisão
1. Manter o núcleo em Python e executá-lo no Android (Chaquopy a avaliar, incluindo licença atual).
2. Construir a interface móvel em Kotlin/Jetpack Compose, falando com o núcleo por uma fachada de serviço estável com dados serializáveis.
3. Medir em dispositivos reais antes de portar qualquer trecho. Só os hotspots comprovados (propagação da MLP, raios, broad phase) serão reimplementados em Kotlin, de forma autoral, com paridade numérica contra a implementação Python de referência.
4. O app é exclusivamente Android; o núcleo não contém código de interface.

## Consequências
- Nova Fase 24 no roadmap.
- Medidores de memória reconhecem `sys.platform == "android"`.
- Execução longa exige serviço em primeiro plano e retomada por checkpoint.
- Duas implementações de um mesmo hotspot exigem testes de paridade e determinismo por seed.

## Alternativas descartadas
- Reescrita completa em Kotlin agora: custo alto, sem validação do núcleo atual.
- Somente Python/Kivy: interface limitada e sem solução para o GIL.

---

## Fonte consolidada: `ADR-013-simulation-speed-and-headless-execution.md`

# ADR-013: Priorizar controle de velocidade e execução da simulação

- **Status:** Aceita
- **Data:** 2026-11-29
- **Contexto:** NeuralLinkGame
- **Decisores:** projeto NeuralLinkGame

## Contexto

As otimizações recentes do `RaySensor` reduziram o custo em várias fases sem alterar a geometria ou a quantidade de raios. A repetição do benchmark `alternative` na segunda otimização mediu 1,403 ms por passo (mediana de três rodadas), contra 1,587 ms no baseline. A medição anterior de 2,003 ms não foi reproduzida e foi tratada como provável variabilidade do ambiente, não como regressão confirmada.

O custo atual por decisão é considerado suficiente para avançar no desenvolvimento funcional. Reduzir microssegundos adicionais não é prioridade enquanto não houver um limite real de desempenho que bloqueie experimentos.

O projeto já prevê relógio de passo fixo, runner, pausa/avanço de passo, separação lógica entre simulação e renderização e execução headless. A existência desses módulos não significa que todos os fluxos estejam integrados ou validados.

## Decisão

1. **Congelar temporariamente novas otimizações de baixo nível do RaySensor.** Manter a implementação atual e seus contratos geométricos.
2. **Priorizar a capacidade de controlar a velocidade da simulação**, sem confundir velocidade lógica do mundo com velocidade de renderização.
3. **Separar a taxa de atualização visual da taxa de passos da simulação.** A renderização pode pular quadros ou atualizar em frequência menor, sem pular ticks lógicos nem alterar a ordem das decisões.
4. **Preservar o passo fixo e o determinismo.** Acelerar significa executar mais ticks lógicos por segundo de parede, não aumentar arbitrariamente o delta temporal de cada tick.
5. **Fortalecer a execução headless.** A simulação deve poder rodar sem janela, câmera, UI ou custo de desenho.
6. **Medir capacidade e escalabilidade**, incluindo passos lógicos por segundo, indivíduos simultâneos, custo por indivíduo, uso de memória e impacto de renderização.
7. **Retomar otimizações de sensores/física/rede somente quando medições representativas identificarem um gargalo que limite a carga desejada.**

## Distinções obrigatórias

- **Passo lógico:** unidade fixa de evolução do mundo, física, sensores, cérebro, ações e consequências.
- **Velocidade de execução:** quantidade de passos lógicos processados por segundo de tempo real.
- **Taxa de renderização:** frequência com que o estado visual é apresentado.
- **Aceleração da simulação:** executar mais passos lógicos por segundo, mantendo o mesmo delta fixo por passo e a mesma semântica.
- **Alterar o delta temporal:** muda a escala temporal da física e pode alterar resultados; não é o mecanismo padrão de aceleração.

## Plano de trabalho

1. Auditar o relógio, runner, pausa, passo único e limites de execução já existentes.
2. Auditar a separação entre engine e interface e os pontos que ainda importam UI no caminho de execução.
3. Confirmar que o modo headless não inicializa recursos gráficos.
4. Definir controle explícito de velocidade como orçamento de ticks por ciclo de coordenação, preservando o passo fixo.
5. Definir política de renderização desacoplada, incluindo descarte de quadros visuais atrasados sem descartar ticks.
6. Medir execução headless e visual sob a mesma seed/carga e comparar resultados.
7. Medir escalabilidade populacional e workers, respeitando determinismo e limites de memória.
8. Adicionar testes de pausa, retomada, passo único, velocidade acelerada, cancelamento e equivalência de estado lógico entre ritmos de apresentação.

## Implementação parcial — CP-079 (2026-12-04)

- `SimulationRunner.advance_ticks(tick_budget)` executa um orçamento explícito de ticks lógicos em um ciclo de coordenação do runner de mundo.
- Cada tick continua usando exatamente `clock.fixed_delta_seconds`; a aceleração não altera o delta temporal nem depende do tempo de parede.
- `advance_frame(elapsed_seconds)` permanece como caminho de tempo real com acumulador. O caminho populacional já possuía orçamento equivalente: `LiveRun.advance(steps)` e `experiments.live_step` limitam a quantidade de rodadas por chamada (máximo 500).
- No Android, `LiveSpeed` oferece lotes de 1, 5 e 25 ticks por chamada, com intervalos distintos; `LiveScreen` interpola a posição visual entre quadros. Portanto, o controle de velocidade e parte do desacoplamento visual já estavam integrados antes do CP-079.
- O modo headless usa somente engine/world e não importa componentes gráficos. A fronteira de imports também é protegida por `scripts/check_core_boundaries.py`.
- Foram adicionados testes de contrato para orçamento exato, pausa/retomada, orçamento zero e entradas inválidas. **Os testes não foram executados nesta missão** e ficam reservados à validação final.
- Ainda pendentes nesta ADR: benchmark comparável headless/visual em aparelho e comprovação de comportamento sob atraso de renderização; não há medição física nesta etapa.

## Critérios de aceitação

- Mesmo seed, mesma fase e mesma sequência de ticks produzem o mesmo estado lógico, independentemente da taxa de renderização.
- Velocidade acelerada aumenta passos lógicos por segundo de parede sem alterar o delta fixo por tick.
- Execução headless não importa nem instancia componentes gráficos.
- Pausa impede novos ticks; passo único executa exatamente um tick; retomada continua do estado correto.
- Limites de tempo, passos, workers e memória continuam aplicados em todas as velocidades.
- Resultados de benchmark registram carga, seed, número de indivíduos, ticks, workers, modo visual/headless, velocidade configurada, throughput e memória.
- Nenhum ganho é declarado sem medições repetíveis e comparáveis.

## Fora do escopo desta decisão

- Não reduzir raios, alcance, campo de visão, frequência de observação ou precisão geométrica.
- Não alterar a semântica do passo fixo para simular aceleração.
- Não introduzir paralelismo não determinístico apenas para aumentar throughput.
- Não declarar que o suporte atual a headless/velocidade está totalmente integrado ou validado antes da auditoria e dos testes.

## Consequências

O foco imediato sai da micro-otimização isolada do RaySensor e passa para a capacidade de executar mais experiência útil por unidade de tempo real. O desempenho continua sendo medido, mas a otimização passa a ser orientada por gargalos observados em cargas completas.

---

## Fonte consolidada: `ADR-014-world-knowledge-memory.md`

# ADR-014: Memória coletiva espacial do mundo

- **Status:** Aceito
- **Data:** 2026-11-29

## Contexto

A memória episódica registra o que um indivíduo fez e o que aconteceu com ele. Isso não basta para representar fatos que a população descobriu sobre o ambiente. Um indivíduo pode observar que a célula (200, 0) é verde e morrer; os herdeiros precisam continuar tendo acesso a essa informação sem confundir a experiência do predecessor com uma ordem de ação.

## Decisão

Criar uma memória espacial coletiva, persistente e separada da memória episódica:

1. Identificar observações por mapa/revisão, camada e coordenadas de célula.
2. Permitir atributos extensíveis, sem limitar o sistema a cores ou a uma topologia linear.
3. Preservar cada evidência com autor, linhagem/geração, episódio, tick, confiança e horário.
4. Nunca apagar evidências antigas quando uma nova observação contradiz a anterior.
5. Expor a visão mais recente por atributo e o histórico de evidências.
6. Permitir que qualquer indivíduo consulte fatos coletivos, mas não impor a estratégia observada por outro indivíduo.
7. Manter memória de mundo, memória episódica e memória genética/neural como conceitos separados.

## Consequências

- A morte de um indivíduo não apaga o conhecimento ambiental que ele registrou.
- Duas observações incompatíveis podem coexistir; a consulta identifica a mais recente e preserva as fontes anteriores.
- Cada adaptador de ambiente será responsável por registrar o que seus sensores realmente observaram.
- A memória simbólica ainda precisa ser convertida em percepção/entradas adequadas ao cérebro para influenciar decisões neurais. A existência do banco, sozinha, não prova aprendizado comportamental.
- Mapas diferentes e camadas diferentes não compartilham fatos por engano.

## Princípio

**O indivíduo herda o conhecimento do mundo, não uma obrigação de repetir o caminho de quem veio antes.**


## Histórico de resultado por célula

Cada registro também pode guardar o resultado daquela exploração: delta de experiência/pontuação (por exemplo, +2 por descoberta ou -2 quando não houve descoberta), direção de entrada e uma nota contextual. Esses valores descrevem o que aconteceu com o indivíduo que explorou a célula. Eles não são creditados automaticamente ao herdeiro.

O herdeiro consulta as experiências e suas origens, compara resultados e decide por conta própria se vale a pena seguir, evitar ou testar novamente aquele caminho. Resultados positivos e negativos permanecem no histórico, inclusive quando observações posteriores divergem. A API mantém esses campos separados dos atributos ambientais e faz migração do banco v1 para v2 sem descartar registros anteriores.


## Unificação com a conversa entre indivíduos

A comunicação entre indivíduos vivos e a herança entre gerações não são dois mecanismos. Ambos são acesso ao mesmo **histórico coletivo compartilhado**:

- Um indivíduo vivo publica uma mensagem ou relato de experiência.
- Outros indivíduos vivos podem consultar as mensagens novas durante a exploração.
- Uma nova geração consulta o mesmo histórico, inclusive mensagens antigas, sem cópia especial de herança.
- Mensagens podem ser transmitidas a toda a população ou endereçadas a um indivíduo.
- Cada registro preserva autor, geração, episódio, tick e conteúdo.
- A leitura não concede pontos nem obriga a repetir a decisão do emissor.

WorldKnowledgeMemory agora mantém observações espaciais e mensagens coletivas no mesmo repositório SQLite. EpisodeRunner.publish_collective_message e EpisodeRunner.read_collective_messages expõem o canal. O cursor after_message_id permite acompanhar somente as mensagens novas, enquanto o valor padrão permite consultar o histórico disponível.

**Definição:** conversar é compartilhar conhecimento enquanto as vidas coexistem; herdar é continuar consultando esse mesmo conhecimento depois que uma vida termina. Não há uma memória de conversa e outra memória de herança.


## Comunicação ativa integrada à decisão

Além de armazenar e expor mensagens, o EpisodeRunner agora possui integração opcional de comunicação ativa (`collective_communication_enabled`). Quando ativada, cada passo publica uma mensagem `action-experience` com célula de origem, ação, recompensa efetivamente obtida, célula seguinte e pontuação. Antes de decidir, o indivíduo ingere mensagens novas pelo cursor e agrega evidências por célula e ação. Se uma ação compartilhada tiver recompensa média positiva na mesma célula, ela pode ser reutilizada; caso contrário, o cérebro neural segue como alternativa. Resultados negativos são armazenados e reduzem a média, mas não são convertidos em uma ordem de evitar a célula. Nenhum ponto é transferido entre indivíduos.

O experimento A-B ativa essa integração para os cinco indivíduos. A comunicação é sequencial no loop atual: um indivíduo pode receber a mensagem de outro que já agiu na mesma rodada; os demais a recebem em sua próxima consulta. Isso não é execução paralela nem prova de aprendizado neural/genético. É reutilização comportamental explícita de experiências compartilhadas, limitada à mesma célula discretizada.

---

## Fonte consolidada: `ADR-015-mission-vs-learning.md`

# ADR-015: Missão como objetivo, aprendizagem como capacidade central

- **Status:** Aceito
- **Data:** 2026-12-03

## Contexto

O NeuralLinkGame deve ser um cérebro/motor agnóstico, reutilizável em diferentes aplicações. Cada aplicação fornecerá uma missão ou objetivo externo. O sistema não pode ser especializado em um único mapa, jogo, caminho ou tipo de tarefa.

No protótipo A→B, chegar ao ponto final é a ordem do ambiente. Isso não significa que o agente deva ser treinado apenas para maximizar a chegada, nem que uma chegada acidental demonstre inteligência. O aspecto central é o que o agente descobre, aprende e consegue reutilizar para construir uma solução.

## Decisão

Separar explicitamente três conceitos:

1. **Missão:** define o que foi solicitado pelo ambiente/aplicação. É a referência externa para avaliar se a tarefa foi cumprida.
2. **Processo de aprendizagem:** mede como o agente constrói a capacidade de cumprir a missão: curiosidade, exploração orientada por informação, descoberta, formação e atualização de conhecimento, memória, retenção, adaptação e transferência.
3. **Resultado da missão:** registra progresso, sucesso, falha e custo. É um resultado importante, mas não substitui evidências de aprendizagem.

A missão informa o destino, mas não fornece a rota, as ações, a estratégia ou a sequência de decisões. O agente deve descobrir como agir a partir de suas observações, ações e consequências.

## Princípios de avaliação

A avaliação do cérebro deve priorizar evidências de capacidade:

- **Curiosidade:** investiga estados, situações ou hipóteses ainda não conhecidos, sem confundir novidade aleatória com exploração útil.
- **Descoberta:** registra fatos, relações, recursos, regras ou regularidades que não estavam disponíveis anteriormente.
- **Conhecimento:** organiza evidências e consegue usá-las para melhorar previsões ou decisões.
- **Memória e retenção:** preserva conhecimento útil ao longo do tempo e após mudanças de episódio ou geração.
- **Aprendizagem por consequência:** ajusta o comportamento com base nos resultados reais das ações, positivos e negativos.
- **Adaptação e transferência:** reutiliza o que aprendeu em situações ou missões diferentes, sem exigir que o novo ambiente seja idêntico.
- **Autonomia:** escolhe o que explorar e como agir, sem trajetórias ou estratégias injetadas pelo benchmark.

O cumprimento da missão, o progresso e o custo continuam sendo medidos. Um agente que ainda não concluiu a missão pode demonstrar aprendizagem real; um agente que conclui por acaso não demonstrou, por isso só, aprendizagem.

## Salvaguardas contra métricas ruins

- Não premiar novidade isolada como se fosse conhecimento útil. A novidade precisa ser registrada, contextualizada e, quando possível, validada por consequências ou previsões.
- Não converter a missão em uma sequência de ações obrigatórias.
- Não alterar o ranking/fitness para usar progresso espacial como substituto automático de aprendizagem.
- Não confundir score, deslocamento, número de ações, descobertas armazenadas ou movimento com prova isolada de inteligência.
- Relatar separadamente exploração, conhecimento adquirido, retenção, reutilização, adaptação, progresso e conclusão.
- Comparar agentes e controles sob regras equivalentes e documentar diferenças de recompensa.

## Consequências técnicas

1. A auditoria de reward/fitness deve verificar se o ranking atual (score primário) recompensa comportamentos compatíveis com descoberta, conhecimento e aprendizagem, e se cria incentivos para exploração sem utilidade.
2. O CuriosityArchive e os sistemas de memória devem ser avaliados pelo seu uso efetivo no ciclo percepção → decisão → ação → consequência → atualização de conhecimento, não apenas pela existência dos módulos.
3. Os benchmarks devem incluir tarefas em que explorar e aprender seja útil, além de missões com objetivos explícitos.
4. Devem existir avaliações separadas de retenção, generalização e transferência para ambientes/tarefas não vistos.
5. Os relatórios devem permitir distinguir: não descobriu; descobriu mas não reteve; reteve mas não reutilizou; reutilizou sem sucesso; cumpriu a missão com evidência de aprendizagem.

## Critério de sucesso

O NeuralLinkGame estará demonstrando a capacidade desejada quando, sem receber caminhos ou estratégias prontas, conseguir adquirir conhecimento a partir da experiência, preservá-lo, reutilizá-lo e adaptar-se a novas missões, enquanto registra separadamente se e como cumpriu cada objetivo.

**Princípio:** a missão diz onde se quer chegar; a inteligência está no que o agente aprende para descobrir como chegar lá.

---

## Fonte consolidada: `ADR-016-autonomia-dentro-da-missao.md`

# ADR-016: autonomia cognitiva dentro de uma missão autorizada

- **Status:** Aceito
- **Data:** 2026-12-03

## Contexto

O NeuralLinkGame deve receber um ambiente preparado pelo usuário e um objetivo explícito. No laboratório atual, o exemplo é um mapa com origem A e destino B. O usuário não pretende ensinar o caminho, fornecer uma sequência de ações ou ajustar manualmente as capacidades do agente para cada tentativa.

Desligar curiosidade, memória, exploração ou outras capacidades para facilitar um experimento mudaria artificialmente o próprio cérebro que se deseja avaliar. O teste pretendido é observar o sistema completo diante de um objetivo que ele ainda não sabe resolver.

## Decisão

O fluxo de operação é:

1. O usuário prepara ou seleciona o ambiente/mapa.
2. O usuário define o objetivo e as permissões daquele ambiente.
3. O usuário pressiona **GO**.
4. O Neural assume as decisões necessárias para tentar cumprir a missão.
5. O sistema registra o processo, as evidências de aprendizagem e o resultado.

Dentro do escopo autorizado, o Neural escolhe por conta própria o que observar, explorar, investigar, lembrar, testar, reutilizar e como agir. Não recebe rota, estratégia, sequência de movimentos ou instrução passo a passo.

O usuário não precisa controlar as decisões cognitivas durante a execução. Todas as capacidades cognitivas disponíveis permanecem ativas: curiosidade, exploração, memória, descoberta, aprendizagem e adaptação. Não criar interruptores, flags, modos ou configurações para desligar essas capacidades.

## Limite de autonomia

A autonomia de decisão é ampla **dentro da missão autorizada**, mas não concede autoridade operacional fora dela. O Neural não inicia missões por conta própria, não troca o mapa ou o objetivo, não altera a configuração do ambiente e não ultrapassa permissões concedidas pelo usuário.

Portanto, a regra não é “o agente não tem autonomia”. A regra é: o usuário autoriza o contexto e o objetivo; o Neural tem autonomia para descobrir como agir dentro desse contexto.

## Avaliação

- Não ensinar caminhos nem injetar estratégias.
- Não desligar capacidades cognitivas para criar grupos artificiais de comparação.
- Avaliar o comportamento com ambientes, objetivos, sementes e métricas, mantendo as capacidades ativas.
- Registrar separadamente exploração, descobertas, conhecimento, retenção, reutilização, adaptação, progresso e conclusão.
- Uma falha em chegar ao destino é dado para investigar o cérebro, não motivo para entregar a solução ao agente.
- Uma chegada ao destino, isoladamente, não prova aprendizagem.

## Consequências

A interface futura deve tornar simples preparar o mapa, definir o objetivo e iniciar a execução com GO. Durante a missão, deve priorizar observabilidade e resultados, não controles manuais de capacidades ou de decisões passo a passo.

Esta decisão complementa ADR-015: a missão fornece o objetivo; o agente descobre a solução com todas as suas capacidades disponíveis.


---

## F1.A.1/F1.A.3: ranking estável e métrica reavaliável

**Estado:** integrado na `main` com testes automatizados locais aprovados. O modo permanece opt-in; `ranking_mode="score"` continua sendo o padrão histórico.

A seleção no modo `ranking_mode="stable"` não usa o score bruto nem a recompensa global de descoberta como critério. `PopulationEvaluator` calcula `reevaluable_fitness` a partir da conclusão, do progresso relativo ao alvo `reach`, das descobertas individuais identificadas por `discovery_id`/`record_id`, das células distintas e dos custos locais do episódio. O score bruto permanece preservado nos relatórios e em `IndividualEvaluation.score`; `stable_score` permanece como diagnóstico.

O contrato exige que o mesmo genoma, fase, seed e trajetória mantenham a mesma chave reavaliável quando o estado global muda e converte `discovery.new`/`discovery.known` da mesma identidade em uma única evidência individual. O `EvolutionCoordinator` grava e restaura o `ranking_mode` em checkpoints. Em F1.A.4, a regressão confirmou que a seleção de sobreviventes usa a ordem reavaliável recebida e que o `PopulationBreeder` copia a elite sem mutação. Não foi necessária alteração de lógica de produção.

Registros detalhados: [F1A1_STABLE_FITNESS.md](F1A1_STABLE_FITNESS.md), [F1A3_REEVALUABLE_SELECTION.md](F1A3_REEVALUABLE_SELECTION.md) e [F1A4_STABLE_ELITISM.md](F1A4_STABLE_ELITISM.md).

---

## Decisões de 2026-12-05 (CHECKPOINT_045/046): critério de aprendizagem, prioridade e F1.B

**Critério de aprendizagem em experimento A→B — decidido pelo usuário.** Considera-se que houve aprendizagem observada quando, no benchmark multi-seed, (1) o veredito de tendência é `improving` na **maioria** das seeds e (2) o progresso das gerações neurais fica **acima** do controle aleatório. O benchmark continua descritivo: o critério orienta a leitura dos números e não prova causalidade nem generalização. Chegar ao destino, isoladamente, continua não provando aprendizagem (ver "Avaliação" acima). **Definições confirmadas pelo usuário (2026-12-05):** "maioria" = **mais da metade** das seeds (estritamente; com 3 seeds, ao menos 2; com 2 seeds, as 2); "progresso acima do aleatório" = `mean_progress` da **última geração** neural, média entre as seeds, **maior** que `mean_random_progress` do controle aleatório. Ambas as condições são necessárias. O critério é leitura dos números, não prova de causalidade; o relatório do benchmark não foi alterado por esta decisão.

**Prioridade de trabalho — decidida pelo usuário.** Primeiro os testes Python restantes (`lab/learning_analysis.py`, `curriculum/*`, `memory/population_memory.py`, `distribution/update.py`); experimentos de aprendizagem e preparação para CI/aparelho ficam depois.

**F1.B (`ranking_mode="stable"` × `"score"`) — DECIDIDO pelo usuário em 2026-12-05: apenas medir.** Parametrizar `lab/evolution_benchmark.py` para executar os dois modos nas mesmas seeds e comparar com o critério acima, **sem alterar o padrão** (`score` segue padrão histórico). Motivo: as medições locais existentes (3 seeds × 6 gerações) não tiveram sucesso e o melhor score caiu após a geração 0; trocar o padrão agora mudaria seleção sem evidência, contra o princípio de decisões documentadas e experimentos reproduzíveis. Tornar `stable` o padrão só seria reavaliado depois do resultado, com decisão explícita. Escopo autorizado: parametrizar `lab/evolution_benchmark.py` para os dois modos nas mesmas seeds e comparar pelo critério acima. Fora do escopo: alterar reward, fitness, seleção ou o modo padrão. Implementação ainda não feita (fica na fila após os testes Python restantes, conforme a prioridade); nenhum código de F1.B foi alterado.

---

## Decisões de 2026-12-05 (CHECKPOINT_065): ramo `legacy` do executor A→B e log de execução recusada

**Ramo `legacy` de `examples/run_a_to_b_population.py` — decidido pelo usuário: validar como código ignorado, registrar para remoção em etapa própria, sem remover agora e sem testes que perpetuem o comportamento.** O contrato atual é a arquitetura 2+X: `main` fixa `args.memory_architecture = "2+x"` logo após ler os argumentos e não há opção de linha de comando para escolher outra. Consequentemente o ramo `legacy` (exigência de exatamente 5 indivíduos, bancos `semantic-memory`/`learned-skills`/`semantic-knowledge`/`world-knowledge` próprios, resumo com `"architecture": "legacy"`) é inalcançável a partir do `main`.

Verificação de consumidores (CHECKPOINT_065, busca em `src`, `tests`, `scripts`, `android`, `.github` e `docs`): nenhum fluxo atual depende do ramo. Todas as chamadas de `_make_life` feitas pelo executor (criação inicial e renascimento) passam `population_memory` não nulo; os testes de integração anteriores (`test_integration_consolidation.py`, `test_memory_sensor_integration.py`) também; o único uso com `population_memory=None` são os testes do CHECKPOINT_063 (`test_example_run_a_to_b_make_life.py`). As demais ocorrências estão em documentos históricos (`HISTORY.md`, `PROJECT.md`, `SESSION_ARCHIVE_2026-12-04.md`).

Inventário para a etapa de remoção (nada removido ainda):

- `src`: `DEFAULT_ID_BY_ARCHITECTURE["legacy"]`; em `_make_life`, os ramos `population_memory is None` (sinalizadores de chat/publicação/overlay, id de experimento padrão `a-to-b-legacy`, memórias recebidas por parâmetro); em `main`, a variável `memory_architecture`, a regra "legacy exige cinco indivíduos", o `else` da criação de memórias e o `else` do resumo final (`"architecture": "legacy"`); decidir na remoção se o campo `memory_architecture` do resumo e o texto "MEMÓRIA 2+x" do cabeçalho permanecem.
- Testes acoplados (de `test_example_run_a_to_b_make_life.py`): `test_legacy_life_has_no_2plusx_features`, `test_legacy_life_uses_the_given_memories`, `test_deposit_without_population_memory_is_ignored`, `test_legacy_life_does_not_move_the_message_cursor` e a asserção `a-to-b-legacy` em `test_experiment_id_overrides_the_default`/`test_legacy_life_has_no_2plusx_features`; o auxiliar `Env.legacy` serve de base para os demais testes de sensores e cérebro, que devem migrar para `Env.plus_x` antes ou junto da remoção.
- Deriva documental a corrigir junto: `ENGINE.md` e `HISTORY.md` ainda citam opções (`--individual-map-sensor`, `--memory-architecture`) que não existem mais na linha de comando.

**Log de execução recusada — decidido pelo usuário: não criar `individual-logs.jsonl` quando a execução é recusada.** Corrigido no CHECKPOINT_065: `main` faz todas as recusas (resultado existente, log existente, memória não vazia) antes de criar qualquer pasta ou arquivo.

---

## Decisões de 2026-12-05 (CHECKPOINT_070): projeto ausente, pastas após validações e raiz da restauração

1. **Projeto inexistente em `backup create` e `gallery` é erro — decidido pelo usuário.** Mensagem clara em `stderr` ("o projeto não existe: <caminho>"; "o caminho do projeto não é uma pasta: <caminho>" se for um arquivo), código de saída 2, nenhum backup vazio e nenhuma pasta criada antes da validação. Uma pasta de projeto existente sem `phases` continua sendo "galeria vazia, código 0" (a decisão cobre o projeto inexistente, não o projeto vazio). `ProjectBackup.create` também recusa (`FileNotFoundError`/`NotADirectoryError`) antes de qualquer escrita, de modo que a proteção vale para quem usa a biblioteca, não só a CLI.
2. **Criação de pastas só depois das validações — decidido pelo usuário.** `ProjectBackup.create` cria a pasta-pai do destino somente depois de validar projeto, destino, links simbólicos e limites de tamanho; `restore_backup_to_new_project` verifica o backup (`inspect`) antes de criar a pasta-pai do destino.
3. **Criação implícita da raiz em `backup restore` — mantida, decidido pelo usuário.** Restaurar um backup cria a raiz de destino se ela não existir; um backup inválido ou ausente continua sem criar a raiz (a verificação vem antes do staging).

**Ainda sem decisão (nada alterado):** captura central de exceções esperadas em `main` (tracebacks dos itens 6–8 da varredura) e uniformização do tipo de exceção de origem ausente (item 12).

---

## Decisões de 2026-12-05 (CHECKPOINT_071): captura central na CLI e exceções de origem ausente

**Itens 6–8 — captura centralizada em `__main__.main`, decidida pelo usuário.** Erros esperados geram `Erro: <mensagem>` em `stderr` e código 2; exceções inesperadas continuam com traceback; não há `except Exception`. A lista (`_expected_errors`) é fechada: `FileNotFoundError`, `FileExistsError`, `NotADirectoryError`, `PersistenceError`, `ConfigurationError`, `BackupError`, `ProjectUpdateError`, `BinaryIntegrityError`, `PortableBundleError`, `DocumentMigrationError`. Ficam fora de propósito: `ValueError`/`OSError`/`PermissionError` simples, `TypeError`, `KeyError`, `RuntimeError`, `ContractError` e a base `NeuralLinkGameError`, por indicarem defeito ou ambiente anormal. Para não capturar `ValueError` genérico, os erros de domínio que eram `ValueError` simples passaram a subclasses de `ValueError` e `NeuralLinkGameError` (compatíveis com quem já capturava `ValueError`): `BackupError` (`persistence/backup.py`), `ProjectUpdateError` (`apply_migrations` e `restore_backup_to_new_project`) e `BinaryIntegrityError` (`build_manifest`/`write_manifest` e caminhos). Erros de argumento de construtor (limites inválidos) continuam `ValueError` simples. Erros de uso do `argparse` continuam saindo por `SystemExit(2)`. Texto: para `OSError` com nome de arquivo (ou `Path` como único argumento) a CLI escreve "arquivo ou pasta não encontrado: X", "já existe: X" ou "não é uma pasta: X"; mensagens próprias são impressas como estão. Os três comandos que já tinham saída tratada (`update-check`, `verify-binaries`, `bundle verify`) não mudam. `migrations.main` (módulo executável à parte) não faz parte desta decisão.

**Item 12 — origem ausente é sempre `FileNotFoundError`, decidido pelo usuário.** Aplicado a: `ProjectBackup.inspect`/`restore` e `restore_backup_to_new_project` ("Backup não encontrado"), `PortableBundleManager.import_bundle` ("Pacote não encontrado"), `ProjectUpdateManager.apply_migrations` (projeto ausente e arquivos de origem selecionados ausentes) e `ProjectBackup.create` (projeto ausente, CHECKPOINT_070); `migrate_file`, `validate-phase`, `binary-manifest` e `bundle export` já se comportavam assim. **Permanecem como estão, por justificativa de domínio:** backup corrompido/adulterado = `BackupError`; pacote que existe mas não abre = `PortableBundleError`; arquivo que existe mas não é elegível/duplicado = `ProjectUpdateError`; `bundle verify` continua devolvendo relatório `{"valid": false}` em vez de lançar. Nada foi convertido só para padronizar.

---

## Decisões de 2026-12-10: mapa navegável + planejamento próprio de rota

**Mapa navegável e planejamento próprio do agente — decidido pelo usuário ("vamos corrigir isso tbm").** Implementação na branch `fix/mapa-navegavel-planejamento-2026-12-10` (itens 4 e 5 do §7 da investigação do B compartilhado):

1. **O mapa individual ganha paredes inferidas e marcos com identidade.** Paredes são células semânticas marcadas por colisão própria com comando (provisórias: entrar na célula desmarca); marcos são B/chave/porta/inimigo/armadilha/teleporte, por célula semântica, com a primeira identidade vencendo.
2. **O cérebro vê 12 entradas novas ao final da observação** (opt-in `route_planning`, exige `individual_learning`): 8 direcionais de marcos (B +1,0; chave +0,6; porta +0,3; teleporte +0,15; armadilha −0,6; inimigo −1,0, atenuadas pela distância) + 4 da rota proposta (existe? direção do próximo waypoint? quanto falta?). Nenhuma saída nova — a rota é PROPOSTA, o cérebro decide se segue.
3. **A rota é calculada PELO AGENTE, sobre o SEU mapa** (BFS de 4 vizinhos, o mesmo algoritmo das validações offline — reutilizado, nunca a resposta): desconhecido é otimista (passável), só parede inferida bloqueia; o alvo é aproximável mesmo sendo parede (porta fechada — a rota termina no vizinho alcançável). Prioridade de alvos: B, porta, chave (chave some da lista depois de coletada).
4. **Segredo de B mantido:** sem marco de B validado, não há rota para B nem direção privilegiada (teste negativo). O marco de B só existe após validação por duas fontes (`validated_final_point`) ou por experiência própria (o indivíduo está em B). Marcos nunca viajam na herança (só células conhecidas viajam — e as secretas continuam filtradas).
5. **Correções pequenas verificadas no escopo do re-run:** (a) a feature de fração do mapa NÃO tinha bug em produção — a prova da investigação usou `IndividualSpatialMap(12, 12)`, construção que nunca acontece (o episódio constrói 120×120 minicélulas; semear B dá ~0,007, não 0,694); registrado com teste de regressão, sem mudança de código. (b) A segunda `world_to_grid_cell` (exemplo, com inversão de linha) não tinha nenhum chamador e foi REMOVIDA; a canônica é a de `engine/spatial_grid.py`.
6. **Aberto (não feito aqui):** a tipagem dos marcos COMPARTILHADOS de chave/inimigo/armadilha/teleporte depende dos leitores coletivos (`validated_discovery_location`, `validated_teleporter_links`) que estão no trabalho do re-run, ainda não no `main` — existe o gancho `register_validated_landmark` e os marcos por experiência própria; a fiação coletiva fica para a integração. O relógio de pressão/inatividade NÃO foi alterado. Nenhum experimento completo novo foi rodado (precisa de ok separado).
