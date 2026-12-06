# Editor

> **Estado vigente:** consulte [STATUS.md](STATUS.md), especialmente as Fases 5, 6, 18 e 24. O código Android contém editor básico e avançado, mas o workflow atual não executa JUnit/Kotlin, instrumentação nem validação em aparelho. As seções seguintes preservam guias e registros históricos.

> Documento consolidado. As seções abaixo preservam os documentos que formavam este grupo.


---

## Fonte consolidada: `USER_GUIDE.md`

# Guia do usuário

Este guia cobre os dois caminhos de uso do NeuralLinkGame: o aplicativo Android (interface Kotlin/Compose) e a linha de comando do núcleo Python. O projeto continua experimental; implementação de uma função não significa que ela já tenha sido validada em aparelhos ou que a aprendizagem neural esteja comprovada.

## Escolha seu fluxo

- **Android:** use o app para criar fases visualmente, editar entidades, testar rascunhos, executar experimentos e observar métricas.
- **Termux/CLI:** use a linha de comando para inicializar projetos, validar fases, transportar dados e criar backups.
- **Desenvolvimento:** consulte [ANDROID.md](OPERATIONS.md), [ARCHITECTURE.md](ENGINE.md), [AUTOMATED_TESTS.md](OPERATIONS.md) e [ROADMAP.md](PROJECT.md).

## Editor Android: fluxo inicial

1. Abra a criação de uma nova fase e escolha as dimensões da grade.
2. Defina o ponto A (partida) e o ponto B (chegada).
3. Escolha uma ferramenta na paleta sobre o canvas. Toque para inserir elementos ou arraste para desenhar áreas e segmentos.
4. Selecione um elemento na grade ou na hierarquia para abrir o inspetor e ajustar propriedades.
5. Organize o cenário com grupos e camadas. Camadas ocultas são apenas visuais; continuam participando da simulação. Camadas bloqueadas não podem ser editadas.
6. Use **Modelos** para salvar uma seleção como prefab e inserir modelos em outras fases.
7. Use **Testar fase** para executar um rascunho temporário, pausar, avançar ticks, mover o agente, inspecionar entidades e reiniciar. O playtest não salva automaticamente a fase.
8. Corrija avisos de referências quebradas e valide a fase antes de salvar.

### Ferramentas e edição avançada

- **Objetos:** selecionar, mover e editar blocos ou grupos.
- **Células:** selecionar células individuais ou uma região; a seleção é temporária.
- **Piso e caminho:** overlays visuais não bloqueantes; caminho aceita segmentos contínuos, espessura e cor.
- **Parede e obstáculos:** desenhar geometrias que participam da simulação e das colisões.
- **Armadilhas e zonas:** configurar raio, dano e gatilhos.
- **Inimigos e obstáculos móveis:** configurar patrulha, perseguição/guarda, rotas, velocidade e sensores quando aplicável.
- **Teletransportadores:** vincular pares pelo ID do outro elemento; os vínculos precisam ser recíprocos.
- **Gatilhos e conexões:** definir condições e ações de cenário; eventos correspondentes são indicados por linhas tracejadas.
- **Hierarquia:** expandir grupos, selecionar membros e identificar referências ausentes.
- **Camadas:** reordenar; excluir uma camada move seus blocos para Principal. A camada Principal não pode ser removida.
- **Ajuda:** o botão **Ajuda** apresenta instruções da ferramenta atualmente selecionada e orientações gerais do editor.

A edição visual avançada e o playtest estão implementados no código Android. A compilação do APK debug não substitui testes JUnit/Kotlin, testes instrumentados nem validação em aparelho.

## Requisitos

- Android compatível com a versão mínima configurada no projeto.
- O aplicativo embarca Python 3.13 por meio do Chaquopy.
- Para a CLI no Termux, Python 3.11 ou superior e espaço para fases, experimentos, checkpoints, conhecimento e pacotes exportados.

## Instalação no Termux a partir do repositório

Na pasta raiz do projeto:

```bash
python -m pip install .
```

Para instalação editável durante desenvolvimento:

```bash
python -m pip install -e .
```

O backend de build é setuptools.

## Primeiro projeto pela CLI

Inicialize a estrutura local e instale as fases demonstrativas:

```bash
neural-link-game init --project-dir ./meu-projeto --examples
```

Para criar somente a estrutura, remova `--examples`. O comando `neural-link-game examples --project-dir ./meu-projeto` também pode adicionar exemplos depois.

Liste e valide as fases sem modificá-las:

```bash
neural-link-game gallery --project-dir ./meu-projeto
```

Valide um documento específico:

```bash
neural-link-game validate-phase ./meu-projeto/phases/reference-simple-route.json
```

## Pacotes portáteis

Exporte fases, experimentos, gerações, checkpoints e conhecimento:

```bash
neural-link-game bundle export --project-dir ./meu-projeto --output ./meu-projeto.nlgbundle
```

Para transportar apenas fases e experimentos, sem dados globais do projeto, use `--no-project-data`. É possível selecionar itens com `--phase` e `--experiment`.

Verifique antes de importar:

```bash
neural-link-game bundle verify --source ./meu-projeto.nlgbundle
neural-link-game bundle import --project-dir ./outro-projeto --source ./meu-projeto.nlgbundle
```

A importação valida manifesto, caminhos e hashes SHA-256 e não sobrescreve dados existentes. Em caso de conflito, use uma pasta vazia ou resolva-o manualmente.

## Atualização, migração e backup

Planeje migrações sem alterar o projeto:

```bash
neural-link-game update-check --project-dir ./meu-projeto
```

Migre apenas os arquivos selecionados:

```bash
neural-link-game migrate --project-dir ./meu-projeto --file checkpoints/checkpoint.json
```

Os originais permanecem intactos; cópias migradas são gravadas em `.neural_link_game/migrations/` e um backup é criado antes da gravação.

Crie e verifique um backup:

```bash
neural-link-game backup create --project-dir ./meu-projeto --output ./meu-projeto.nlgbak
neural-link-game backup verify --source ./meu-projeto.nlgbak
neural-link-game restore-backup --source ./meu-projeto.nlgbak --destination ./meu-projeto-restaurado
```

A restauração exige uma pasta de destino nova. Guarde backups fora do projeto original.

## Comandos CLI

| Comando | Finalidade |
|---|---|
| `neural-link-game --version` | Exibe a versão instalada |
| `neural-link-game init` | Inicializa um projeto |
| `neural-link-game gallery` | Lista e valida fases (projeto inexistente é erro, código 2) |
| `neural-link-game validate-phase` | Valida uma fase |
| `neural-link-game examples` | Instala fases demonstrativas |
| `neural-link-game bundle export/verify/import` | Transporta dados |
| `neural-link-game update-check` | Planeja migrações |
| `neural-link-game migrate` | Migra documentos selecionados |
| `neural-link-game backup create/verify` | Cria e verifica backups (projeto inexistente é erro, código 2) |
| `neural-link-game restore-backup` | Restaura em nova pasta |

Os comandos que operam sobre um projeto aceitam `--project-dir`; o padrão é o diretório atual. O atalho `nlg` oferece a mesma interface.

## Preservação de dados e limites

- Não remova manualmente `HISTORY.md`, `phases/`, `checkpoints/` ou bancos de memória sem backup.
- Pacotes portáteis são cópias de transporte e não substituem o backup operacional.
- A importação recusa caminhos inseguros, links simbólicos, arquivos duplicados e versões de pacote desconhecidas.
- A estabilidade do aprendizado, especialização cooperativa, retenção e transferência depende de experimentos controlados e métricas.
- O APK debug não equivale a release assinada/publicada, teste instrumentado ou validação física.
- Não há promessa de compatibilidade binária entre versões experimentais.

## Próximas referências

Consulte o [índice de documentação](INDEX.md), o [roadmap](PROJECT.md), os [testes automatizados](OPERATIONS.md) e o [arquivo de retomada](../RESUME_SESSION.md) para acompanhar o estado técnico.

---

## Fonte consolidada: `PHASE_FORMAT.md`

# Formato de fase (schema 1)

O arquivo de fase é JSON UTF-8 e usa o envelope versionado comum do projeto.

## Envelope

```json
{
  "kind": "phase",
  "schema_version": 1,
  "payload": {}
}
```

## Payload

- `phase_id`: identificador estável, adequado para nome de arquivo.
- `name`: nome apresentado no editor.
- `revision`: revisão editável da fase.
- `schema_version`: versão do modelo de fase, que deve corresponder ao envelope.
- `size`: largura/altura em células e dimensões de cada célula em unidades do mundo.
- `layers`: camadas ordenadas com ID, nome, visibilidade e bloqueio.
- `entities`: entidades com ID, tipo, camada, Transform e propriedades específicas.
- `metadata`: metadados livres serializáveis em JSON.

## Transform

A posição representa a origem local (0, 0) da entidade no mundo. A rotação é expressa em radianos. A escala é adimensional e não pode ser zero.

## Regras de integridade

- IDs de entidade e camada são únicos dentro da fase.
- Toda entidade referencia uma camada existente.
- A fase precisa ter ao menos uma camada.
- Dimensões e células precisam ser positivas e finitas.
- Versões desconhecidas são rejeitadas; não há interpretação silenciosa.
- A gravação local usa arquivo temporário e substituição atômica.
- Arquivos são salvos em `<project_root>/phases/<phase_id>.json`.

## Compatibilidade

Mudanças incompatíveis exigirão nova versão de schema e migração explícita. O primeiro schema ainda não contém objetivos compostos, regras de entidades ou componentes avançados; esses campos serão acrescentados nas fases próprias com migração documentada.


`group_id` é opcional e permite agrupar entidades para seleção, duplicação e organização no editor. Arquivos anteriores sem esse campo continuam válidos.


O campo opcional `objectives` contém o grafo de objetivos. Arquivos anteriores sem esse campo são carregados com grafo vazio.

---

## Fonte consolidada: `ELEMENT_CATALOG.md`

# Biblioteca inicial de elementos

A paleta do editor é alimentada por `domain.elements.ElementCatalog`. Cada definição descreve tipo, rótulo, categoria, geometria visual, cor de prévia, propriedades padrão e propriedades tipadas.

## Tipos iniciais

| Categoria | Elementos |
|---|---|
| Terreno | Piso, caminho, plataforma |
| Colisão | Parede, obstáculo estático, obstáculo móvel |
| Perigo | Armadilha, zona de dano |
| Zonas | Zona segura |
| Marcadores | Início, chegada |
| Interação | Porta, chave, teletransportador |

## Dados e runtime

`PhaseValidator` verifica propriedades, valores mínimos, rotas e referências. `PhaseLoader` converte uma fase validada em entidades do mundo:
- paredes, obstáculos e plataformas recebem visual retangular e colisor retangular;
- obstáculos móveis recebem corpo físico e dados de rota;
- armadilhas e zonas recebem componentes de perigo/segurança;
- portas guardam estado aberto/fechado e colisor quando fechadas;
- chaves recebem estado coletável;
- teletransportadores mantêm referência ao destino;
- início e chegada recebem marcadores e zonas correspondentes.

## Limite de implementação

A conversão dos elementos em dados e componentes está implementada. Comportamentos ativos de patrulha, coleta, abertura de portas, teletransporte e objetivos condicionais pertencem às fases seguintes de entidades, eventos e lógica de fase. A existência do componente de estado não significa que o comportamento já esteja executando.

---

## Fonte consolidada: `OBJECTIVES.md`

# Objetivos, eventos e lógica de fases

## Modelo

Uma fase possui um `ObjectiveGraph` versionado, com objetivos, grupos, dependências e modo de conclusão. Cada objetivo tem tipo, alvo(s), duração, pré-condições, pós-condições e modo all/any para suas condições.

Tipos iniciais:
- reach: alcançar zona/local;
- collect: coletar item;
- activate: ativar mecanismo/porta;
- survive: sobreviver por duração;
- eliminate: derrotar entidade;
- avoid: evitar entidade durante duração;
- transport: levar item a um destino.

## Composição

- Dependências entre objetivos criam sequência.
- Objetivos sem dependência podem progredir simultaneamente.
- Grupos usam modo all ou any para objetivos simultâneos ou alternativos.
- O grafo define conclusão geral all/any.
- Condições implementadas incluem proximidade, evento (com filtro opcional por entidade), estado de entidade, item coletado, porta aberta, tempo decorrido, colisão e entidade derrotada. Os modos all/any são configuráveis separadamente para pré e pós-condições.

O validador verifica referências, dependências inexistentes, ciclos, condições e valores temporais.

## Eventos de runtime

O sistema emite `objective.started`, `objective.completed`, `objective.failed`, `phase.won`, `phase.failed` e `phase.restarted`. Morte do indivíduo e impossibilidade de satisfazer o grafo podem encerrar a fase como falha.

## Validação e execução

- O grafo valida IDs únicos, referências de pré-requisitos, grupos all/any e IDs de grupo.
- O validador da fase verifica alvos por tipo, durações finitas, condições suportadas, referências e ciclos nas dependências.
- O runtime avalia reach, collect, activate, survive, eliminate, avoid e transport; grupos e dependências controlam o estado final all/any.
- A sessão manual executa cenário, física opcional e objetivos em ticks fixos, com snapshot e reinício.

## Teste sem população neural

`PhaseLoader.load(..., spawn_individual=True)` cria um indivíduo circular sem cérebro no primeiro ponto inicial. `ManualPhaseSession` conduz a fase por código, sem população neural; o teste manual por toque será parte da interface Android (Fase 24).

## Limites

- Transporte é verificado por posição do item e destino; inventário/arrastar objetos será aprofundado nas fases de interação.
- Objetivos de eliminação dependem do estado de entidade derrotada emitido pelo sistema de cenário.
- Não há editor visual de nós para objetivos ainda; o grafo é um documento JSON na fase.

---

## Fonte consolidada: `SCENARIO_ENTITIES.md`

# Entidades e comportamentos do cenário

## Separação de responsabilidades

Entidades do cenário são instâncias de `ScenarioEntity` com estado, objetivo, comportamento e regras. Indivíduos da população são `ModularIndividual`, com sensores, ações e cérebro opcional. Uma entidade de cenário não recebe cérebro neural por padrão.

## Comportamentos iniciais

- `PatrolBehavior`: percorre uma rota e alterna o sentido nas extremidades.
- `ProximityPursuitBehavior`: detecta uma entidade-alvo por distância e campo de visão e a persegue; pode retornar à patrulha.
- `GuardBehavior`: protege uma entidade/posição, persegue um alvo próximo e retorna à área protegida.
- `ScenarioSystem`: atualiza comportamentos e regras na ordem estável das entidades do mundo.

## Estado e objetivos

`ScenarioStateComponent` registra estados inactive, active, alert, defeated e completed. `ObjectiveComponent` armazena objetivos próprios, com tipo, alvo e dados. Estados de portas, itens, armadilhas e teletransportadores ficam em componentes separados.

## Regras configuráveis

As propriedades JSON `rules` podem conter condições e ações:
- condição `proximity`: alvo e raio;
- condição `event`: nome do evento e origem opcional;
- ação `set_state`: altera estado da entidade;
- ação `emit_event`: publica evento com payload;
- ação `open_door`: abre/fecha uma porta;
- ação `activate_entity`: ativa/desativa outra entidade.

Condições disponíveis: proximidade (incluindo o alias `$agent`), posse de item e evento com origem opcional.

Ações disponíveis: alterar estado, emitir evento com payload, abrir/fechar porta (respeitando chave exigida), ativar/desativar entidade, pegar objeto, soltar objeto carregado, empurrar alvo com impulso limitado pelo componente e neutralizar entidade. Regras podem executar uma vez ou repetir. O validador verifica estrutura, referências, tipos e valores antes de carregar a fase.

## Execução

`WorldApplication` aceita um `ScenarioSystem` opcional e executa comportamentos antes da física em cada passo fixo. Eventos do passo anterior ficam disponíveis em `World.recent_events` para condições baseadas em eventos.

## Reprodutibilidade e limites

- O `ScenarioSystem` percorre as entidades na ordem estável do mundo; comportamentos e regras usam estado local e eventos do próprio mundo.
- Patrulha percorre pontos em loop ou alterna direção nas extremidades; perseguição usa alcance e FOV angular; guarda protege uma entidade e retorna ao raio de guarda.
- Perseguição não faz raycast/oclusão por paredes. Patrulha e guarda atualizam velocidade cinemática, resolvida pelo sistema de física.
- As regras são declaradas como JSON no documento da fase; a interface visual de edição de regras e overlays de rota/percepção permanece no escopo de editor Android/Fase 24.

## Limites

- A perseguição inicial usa distância e campo de visão, sem raycast/oclusão por paredes.
- Guardas e patrulhas usam movimento cinemático por velocidade, resolvido pela física.
- Objetivos são armazenados, mas sua conclusão composta e dependências pertencem à Fase 8.
- Regras configuráveis ainda são inseridas como JSON no painel de propriedades; um construtor visual de regras é trabalho futuro.

---

## Fonte consolidada: `EXTENDING.md`

# Guia técnico de extensões

Este documento descreve os pontos de extensão existentes no NeuralLinkGame. A API ainda é experimental; extensões devem declarar as versões de Python e do schema de fase que suportam.

## Fronteiras arquiteturais

- `domain/`: modelos e regras puras do domínio, sem dependência de UI.
- `engine/`: ciclo de simulação, sistemas, episódios e coordenação.
- `neural/`: inferência e estruturas da rede neural autoral.
- `evolution/`: população, seleção, reprodução e mutação.
- `memory/`: memória episódica e conhecimento coletivo.
- `persistence/`: repositórios, migrações, checkpoints e recuperação.
- `lab/`: métricas, experimentos, replay, comparação e pesquisa.
- `cooperation/`: mensagens, papéis e objetivos compartilhados.
- `distribution/`: pacotes portáteis e fluxo de transporte.

Mantenha dependências apontando para dentro das camadas. O núcleo Python não deve importar componentes de interface; a interface é Kotlin/Compose e usa `service.CoreService`.

## Adicionar uma entidade de cenário

1. Defina o tipo e suas propriedades no catálogo de elementos do domínio.
2. Descreva os dados persistidos no documento de fase.
3. Implemente o componente ou comportamento no motor.
4. Conecte o carregador de fases ao novo tipo.
5. Documente eventos, condições, ações e estados persistidos.
6. Inclua uma fase demonstrativa que exercite o caso.
7. Registre mudanças incompatíveis em uma nova versão de schema e em uma migração explícita.

Entidades do cenário não devem assumir o controle do cérebro do indivíduo. O agente recebe observações por sua interface sensorial e emite ações pelo contrato de movimento.

## Adicionar sensores ou corpos

Um perfil corporal declara dimensões e capacidades sensório-motoras. Sensores devem expor descritores estáveis e vetores com dimensão declarada. A rede neural recebe o vetor, não referências aos componentes concretos.

Ao alterar a dimensão de entrada ou saída, preserve a informação de topologia no checkpoint e defina como snapshots antigos serão carregados. Não presuma que pesos de topologias diferentes sejam diretamente intercambiáveis.

## Adicionar controladores e protocolos de pesquisa

Controladores devem consumir observações e devolver ações compatíveis com o corpo. Protocolos experimentais devem fixar, no mínimo, seeds, fase/revisão, tamanho de população, gerações e variante. Registre resultados negativos e limitações junto aos resultados positivos.

Comparações entre papéis são inicialmente descritivas. Não interprete diferença de score como evidência causal de especialização sem desenho experimental, controle de confundidores e análise estatística.

## Formato de fase

O documento usa JSON UTF-8 com envelope `kind`, `schema_version` e `payload`. Consulte [Formato de fase](EDITOR.md). Não altere silenciosamente o significado de campos existentes.

- Campos opcionais novos devem ter defaults retrocompatíveis.
- Mudanças semânticas incompatíveis exigem incremento de schema.
- Migrações devem ser determinísticas, explícitas e não destrutivas.
- Arquivos desconhecidos ou versões futuras devem ser recusados, não reinterpretados.

## Persistência e extensões de dados

Use os repositórios de `persistence/` e `lab/` em vez de escrever diretamente em caminhos internos. Prefira gravação atômica, identificadores seguros e validação antes de substituir documentos. Nunca apague experimentos, evidências ou checkpoints como parte de uma migração automática.

## Distribuição de extensões

Uma extensão externa deve documentar:
- Nome, versão, mantenedor e licença.
- Versões de Python e NeuralLinkGame suportadas.
- Schemas de fase e formatos de dados que consome.
- Dependências e licenças transitivas.
- Dados que cria, modifica ou remove.
- Procedimento de instalação, atualização e reversão.

O projeto ainda não define um sistema de plugins carregados dinamicamente. Extensões devem ser integradas explicitamente até que um contrato de plugins seja aprovado.

---

## Fonte consolidada: `EDITOR_PREFABS.md`

# Biblioteca de prefabs do editor

A biblioteca de prefabs permite salvar uma seleção de blocos como modelo reutilizável entre fases do mesmo projeto.

## Uso no Android

1. Defina e selecione um ou mais blocos no editor.
2. Use **Salvar como modelo** e informe um nome.
3. Abra **Modelos** para listar a biblioteca.
4. Toque em **Inserir** e depois toque na grade para escolher a âncora de inserção.
5. O modelo é colocado na camada ativa. A geometria, as propriedades e a composição interna são preservadas; colisões, limites da grade e A/B continuam sendo validados.
6. A exclusão de um modelo pede confirmação e não altera fases que já o utilizaram.

## Persistência e contrato

- Arquivos: `<project_root>/prefabs/<prefab_id>.json`.
- Schema independente: `schema_version = 1`.
- Identificador: slug seguro derivado do nome, limitado a 64 caracteres.
- O documento preserva dimensões-base, camadas e blocos, incluindo rotação, offsets, propriedades e `group_id`.
- Grupos internos recebem IDs novos ao inserir; IDs de pares de teletransportadores também são remapeados para que duas inserções não se misturem.
- Vínculos diretos de teletransportadores são convertidos em `pair_id` ao salvar. O par completo precisa estar selecionado; referências externas são recusadas.
- Cada `pair_id` deve aparecer exatamente duas vezes. Blocos sobrepostos ou metadados inválidos são recusados.
- A inserção usa a camada ativa do documento de destino, não importa camadas de origem.

## API do núcleo

- `prefabs.list`: lista IDs, nomes, dimensões e contagem de blocos.
- `prefabs.get`: retorna o documento completo de um modelo.
- `prefabs.save`: valida e salva um modelo; duplicatas exigem `overwrite=true`.
- `prefabs.delete`: remove um modelo por ID validado.

A pasta `prefabs/` já faz parte do escopo de backup e de NLGBundle. Modelos removidos não são apagados de fases previamente criadas.

---

## Fonte consolidada: `EXAMPLE_PHASES.md`

# Fases demonstrativas

O conjunto inicial é instalado por `neural-link-game init --examples` ou `neural-link-game examples`. A instalação é idempotente: fases com os mesmos IDs não são sobrescritas.

| Fase | Elementos e componentes demonstrados | Objetivo didático |
|---|---|---|
| `reference-simple-route` | Início, chegada, paredes e obstáculos retangulares | Navegação básica com obstáculos e objetivo de alcançar a saída |
| `reference-alternative-route` | Parede rotacionada, zona de dano e objetivo de chegada | Escolha de rota alternativa e percepção de perigo |
| `reference-exploration-return` | Chave/coletável, paredes, obstáculo e grafo com pré-requisito | Explorar área distante, coletar item e retornar |
| `reference-compound-interaction` | Chave, porta condicional, regra de inventário, inimigo patrulheiro, caixa transportável e saída | Resolver objetivos dependentes, neutralizar ameaça e transportar objeto |

## Instalação

```bash
neural-link-game init --project-dir ./meu-projeto --examples
```

## Inspeção

Liste as fases encontradas:

```bash
neural-link-game gallery --project-dir ./meu-projeto
```

Valide uma fase específica:

```bash
neural-link-game validate-phase ./meu-projeto/phases/reference-compound-interaction.json
```

A presença de um exemplo demonstra a estrutura de autoria e os contratos de dados. Ela não comprova que um agente neural já aprendeu a resolver o desafio. Execução, treinamento e avaliação empírica pertencem à validação final e aos protocolos de pesquisa.


## Adendo de validação — 2026-12-03

A suíte Python passou no CI #270 (491 aprovados, 2 ignorados, 1 aviso e 9 subtests aprovados). A ressalva principal deste documento continua válida: a existência e validação estrutural de uma fase não demonstram que um agente neural aprendeu a resolvê-la.

---

## Fonte consolidada: `EDITOR_PLAYTEST.md`

# Playtest manual de fases dentro do editor

O botão **Testar fase** abre uma sessão temporária baseada no rascunho atual, sem exigir salvar a fase e sem alterar o arquivo do projeto.

## Controles

- **Executar/Pausar:** avança a simulação em ticks; pausar interrompe novos passos.
- **+ 1 tick:** avança exatamente um tick manual.
- **Reiniciar:** restaura o snapshot inicial da sessão e zera o tick.
- **Controle manual:** move o agente em incrementos de 0,25 unidade; cada movimento executa a atualização de física, cenário e objetivos.
- **Inspecionar entidades:** seleciona uma entidade e mostra ID, tipo, posição, estado de cenário e componentes.
- **Objetivos:** exibe o estado atual de cada objetivo.
- **Editor:** encerra a sessão temporária e retorna ao mesmo rascunho.

## Serviço

A API interna expõe:

- `phases.test.start`: cria sessão a partir do documento `draft` ou de uma fase salva.
- `phases.test.move`: deslocamento manual do agente, com limites do mundo.
- `phases.test.step`: avanço de 1 a 500 ticks.
- `phases.test.restart`: restaura a sessão.
- `phases.test.inspect`: retorna snapshot e entidade selecionada.
- `phases.test.stop`: encerra e remove a sessão.

As sessões vivem apenas na instância do serviço; não são persistidas. O teste usa o mundo, física, sistema de cenário e objetivos do núcleo. Não é um modo de jogo final nem substitui validação automatizada.

## Limites

- O controle manual aplica deslocamento por passo; não há animação contínua de joystick.
- O modo Executar avança sistemas e eventos, mas não injeta movimento autônomo no agente.
- O inspetor expõe geometria de colisores e componentes, mas não oferece edição de componentes durante a execução.
- A sessão temporária não grava alterações de volta no rascunho.

---

## Fonte consolidada: `Comportamento do Indivíduo e Regras de Sobrevivência.md`

# Comportamento do Indivíduo e Regras de Sobrevivência

## Propósito

Este documento registra a visão de comportamento autônomo do indivíduo no NeuralLinkGame e uma proposta de experimento futuro usando Pokémon FireRed como ambiente de avaliação.

A regra dada ao agente deve ser mínima: **alcance o objetivo final**. O agente não recebe um roteiro, uma lista de estratégias ou instruções específicas sobre como progredir. Ele precisa descobrir relações entre observações, ações e consequências por experiência própria.

Este documento é uma especificação conceitual. Os exemplos e regras abaixo **não significam que o experimento Pokémon ou todos esses mecanismos já estejam implementados**.

## 1. Princípio fundamental: uma única regra

No experimento Pokémon FireRed, a única instrução de objetivo será:

> Derrote a Elite dos 4 e conclua o jogo no menor tempo possível.

O agente não será instruído a:
- capturar Pokémon;
- treinar ou evoluir em locais específicos;
- escolher integrantes ou tipos para a equipe;
- comprar poções ou outros itens;
- seguir rotas determinadas;
- enfrentar ou evitar espécies específicas;
- usar uma sequência de golpes ou uma estratégia de batalha predefinida.

Essas possibilidades fazem parte do ambiente a ser descoberto. O agente deverá observar o estado do jogo, experimentar ações, registrar consequências e construir conhecimento útil para atingir o objetivo.

## 2. Pontuação e sobrevivência

A proposta estabelece um limite de sobrevivência:

- O indivíduo acompanha uma pontuação durante sua tentativa.
- Ao atingir **-30 pontos ou menos**, o indivíduo é eliminado.
- A eliminação encerra a vida daquele indivíduo, mas não apaga as experiências registradas.
- Um novo indivíduo nasce e continua o experimento com acesso ao conhecimento acumulado pelas gerações anteriores.

O valor -30 é o limite de eliminação definido para este experimento. A pontuação inicial e os valores exatos de cada evento deverão ser calibrados e documentados antes da implementação, sem inventar penalidades que distorçam o aprendizado.

## 3. Progresso real versus desperdício

A avaliação deve considerar as consequências observáveis das ações, e não classificar ações pelo nome ou por regras específicas de Pokémon.

Exemplos conceituais:

- Derrotar um Pokémon fraco pode ser útil no começo, se isso produzir experiência suficiente para o custo e o risco.
- Repetir muitas batalhas contra adversários que concedem pouca experiência, quando existem alternativas melhores já descobertas, pode indicar baixa eficiência.
- Andar repetidamente em círculos sem descobrir algo, aproximar-se do objetivo ou produzir outro progresso mensurável pode ser identificado como comportamento improdutivo.
- Repetir uma ação não é automaticamente ruim. Se ela continuar produzindo progresso relevante, como experiência necessária para evoluir, não deve receber penalidade apenas por ser repetida.
- Uma batalha mais difícil pode oferecer mais experiência, mas também pode consumir mais recursos ou aumentar o risco de derrota. O agente precisa aprender a avaliar o resultado completo.

A avaliação de eficiência pode considerar, quando o ambiente disponibilizar esses dados:
- progresso obtido;
- tempo ou quantidade de passos gastos;
- recursos consumidos;
- dano recebido e risco assumido;
- repetição de estados sem mudança relevante;
- proximidade do objetivo final.

Não se deve presumir que o agente conhece conceitos como nível, experiência, espécie, tipo ou eficiência. Esses são conceitos humanos para descrever os dados do ambiente. O agente deve poder descobrir regularidades a partir das observações e consequências disponíveis.

## 4. Aprendizado entre gerações

A morte do indivíduo não pode significar perda do aprendizado.

O novo indivíduo deve herdar acesso à memória acumulada, incluindo:

- experiências bem-sucedidas;
- tentativas malsucedidas;
- erros e suas consequências;
- ações improdutivas já identificadas;
- estratégias que produziram progresso;
- contextos em que uma descoberta foi observada;
- evidências que confirmem, contradigam ou limitem uma descoberta.

Exemplos:
- Se uma geração andou em círculos e isso reduziu sua pontuação, a geração seguinte deve poder consultar essa experiência.
- Se uma geração repetiu batalhas de baixo retorno e gastou tempo sem progresso eficiente, esse histórico deve permanecer disponível.
- Se uma geração descobriu uma forma eficiente de obter experiência, a descoberta também deve ser preservada.
- Se uma estratégia funcionou em determinado contexto, mas falhou em outro, ambas as evidências devem permanecer registradas. Uma experiência não deve ser transformada automaticamente em regra universal.

A memória coletiva deve preservar a origem e o contexto das evidências. O conhecimento não deve ser apagado porque seu autor morreu, foi eliminado ou teve uma pontuação ruim.

## 5. O que é herdado

A herança entre gerações deve priorizar o **conhecimento adquirido**, e não apenas copiar cegamente o comportamento do indivíduo anterior.

O indivíduo recém-nascido deve ter acesso às memórias e evidências das gerações anteriores, inclusive as negativas. Assim, poderá reconhecer padrões de erro, reavaliar descobertas e testar alternativas.

A memória deve distinguir:
- observação: o que foi percebido;
- ação: o que o indivíduo fez;
- consequência: o que mudou depois da ação;
- contexto: em que situação ocorreu;
- avaliação: qual progresso, custo ou penalidade foi observado;
- confiança: quanta evidência sustenta aquela descoberta.

A herança não deve obrigar o novo indivíduo a repetir uma ação só porque ela foi registrada. O conhecimento serve para orientar novas experiências, não para retirar sua capacidade de experimentar.

## 6. Ciclo de vida das gerações

1. Um indivíduo nasce e recebe o objetivo único.
2. Observa o ambiente e escolhe ações usando suas capacidades disponíveis.
3. Recebe consequências e atualiza sua experiência e pontuação.
4. Registra sucessos, erros e descobertas com seus contextos.
5. Se alcançar o objetivo, o experimento registra a conclusão e o tempo/eficiência da tentativa.
6. Se atingir -30 pontos ou menos, o indivíduo é eliminado.
7. Um novo indivíduo nasce com acesso à memória coletiva preservada.
8. O ciclo continua até que o objetivo final seja alcançado ou o experimento seja encerrado por uma condição externa definida.

## 7. Critérios de avaliação do experimento Pokémon

O resultado principal será a conclusão do jogo, derrotando a Elite dos 4. Entre execuções bem-sucedidas, o tempo para concluir será usado para comparar eficiência.

Também devem ser registrados:
- número de gerações e indivíduos;
- pontuação e motivo de eliminação de cada indivíduo;
- progresso alcançado por geração;
- duração e quantidade de ações por tentativa;
- evolução do desempenho ao longo das gerações;
- descobertas herdadas e evidências que as sustentam;
- comportamentos improdutivos identificados;
- estratégias que foram revistas após evidências contrárias.

A avaliação não deve premiar simplesmente a repetição de ações, nem penalizar automaticamente atividades repetitivas que ainda gerem progresso útil.

## 8. Limites e decisões ainda pendentes

Antes da implementação, será necessário definir:
- como o ambiente de jogo será conectado e quais observações e ações estarão disponíveis;
- como medir progresso sem inserir conhecimento específico de Pokémon na inteligência;
- como detectar ciclos e repetição sem confundir exploração legítima com desperdício;
- como calcular recompensas e penalidades de forma proporcional às consequências;
- como persistir e consultar a memória coletiva entre indivíduos e execuções;
- como garantir que a comparação de tempo seja reproduzível e justa;
- como tratar situações em que o agente não consegue avançar ou o ambiente encerra a execução.

Os valores detalhados de recompensa e penalidade, além do limite de eliminação já definido de -30, permanecem decisões de projeto a validar. Não devem ser tratados como implementação existente.

## Princípio de encerramento

**O indivíduo pode morrer. A experiência não.**

O agente recebe um objetivo, interage com um mundo desconhecido e aprende com as consequências. Cada geração continua a exploração com acesso ao histórico completo, incluindo os erros que custaram pontos e as descobertas que aproximaram o grupo do objetivo.

## 9. Conhecimento coletivo com múltiplas soluções

A memória coletiva não deve guardar apenas uma resposta ou uma estratégia obrigatória para cada desafio. **O mesmo objetivo pode ter várias soluções descobertas por indivíduos diferentes**, e todas devem poder coexistir no conhecimento da população.

### Exemplo conceitual: derrotar Brock em Pokémon FireRed

1. Um indivíduo chega ao ginásio de Brock e observa os Pokémon utilizados, seus níveis, tipos, golpes e o resultado dos combates.
2. Ele compartilha essas observações com a memória coletiva. Outros indivíduos podem consultar esse conhecimento antes de chegarem ao ginásio.
3. Um segundo indivíduo interpreta as informações, experimenta possibilidades por conta própria, captura um Mankey e descobre que consegue utilizá-lo para vencer Brock. Registra as ações, os golpes utilizados, o resultado, os custos e o contexto.
4. Um terceiro indivíduo descobre outra solução usando Squirtle e golpes de Água. Também registra e compartilha sua experiência.
5. A população passa a conhecer pelo menos dois caminhos possíveis para o mesmo objetivo: uma estratégia baseada em Mankey e outra baseada em Squirtle.

O objetivo continua sendo derrotar Brock. Nenhum indivíduo recebe a ordem de capturar Mankey ou escolher Squirtle. Essas estratégias são descobertas, não instruções pré-programadas.

### Regras para representar as descobertas

- **Várias soluções coexistem:** uma descoberta nova não substitui automaticamente uma estratégia anterior.
- **Origem preservada:** cada experiência mantém a identificação do indivíduo que a descobriu e sua linhagem.
- **Evidência, não slogan:** registrar somente "Mankey vence Brock" é insuficiente. A memória deve preservar o contexto, a equipe, os níveis observados, os golpes e as consequências relevantes.
- **Resultados podem divergir:** uma estratégia pode funcionar em uma situação e falhar em outra. As duas experiências permanecem disponíveis, com seus contextos.
- **Comparação sem imposição:** a população pode comparar tempo, risco, recursos consumidos, preparação e taxa de sucesso, mas a memória não deve transformar automaticamente a estratégia mais bem avaliada em uma ordem obrigatória.
- **Descoberta independente:** um indivíduo pode encontrar uma solução diferente mesmo quando já existem soluções conhecidas.
- **Revisão contínua:** novas evidências podem aumentar, reduzir ou limitar a confiança atribuída a uma estratégia, sem apagar seu histórico.
- **Compartilhamento não é recompensa repetida:** consultar ou reutilizar uma descoberta coletiva não deve conceder novamente a recompensa de descoberta ao indivíduo. O resultado da tentativa individual continua sendo avaliado separadamente.

### Estrutura conceitual de uma estratégia descoberta

Uma estratégia deve ser armazenada como uma experiência contextualizada, contendo, quando disponível:

- objetivo ou desafio ao qual se aplica;
- sequência de ações observadas, sem tratá-la como roteiro obrigatório;
- estado e contexto do ambiente;
- recursos, personagens, Pokémon, níveis e habilidades envolvidos;
- indivíduo e linhagem de origem;
- resultado: sucesso, falha ou resultado inconclusivo;
- tempo, passos, riscos e recursos consumidos;
- evidências que confirmam ou contradizem a estratégia;
- quantidade de tentativas e grau de confiança.

### Princípio de autonomia

A memória coletiva oferece possibilidades e evidências. Cada indivíduo interpreta essas informações e escolhe o que fazer. Ele pode seguir uma estratégia conhecida, combinar partes de estratégias diferentes, testar uma alternativa ou ignorar temporariamente uma recomendação.

**A população compartilha o que aprendeu; não compartilha uma obrigação de agir.**

Esse princípio deve valer não apenas para Pokémon ou para batalhas contra líderes de ginásio, mas também para mapas com bifurcações, obstáculos, recursos, inimigos, ferramentas, enigmas e objetivos dependentes de várias etapas. A arquitetura de memória deve ser independente do formato do ambiente e permitir múltiplas soluções para o mesmo objetivo.

Este mecanismo é uma especificação conceitual para evolução futura. Não significa que o compartilhamento completo de estratégias, sua avaliação comparativa ou a integração com Pokémon FireRed já estejam implementados.
