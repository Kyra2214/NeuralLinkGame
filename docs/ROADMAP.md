# NeuralLinkGame: roadmap completo

Este documento é o plano mestre do NeuralLinkGame. Ele descreve a evolução do projeto desde a especificação até um laboratório completo de criação de fases, aprendizado neural, evolução populacional e memória coletiva.

**Importante:** roadmap é planejamento, não prova de implementação. Uma tarefa só será marcada como concluída quando existir implementação verificável e evidência de funcionamento. Fases podem ser reordenadas quando uma dependência técnica justificar a mudança, mas decisões confirmadas não devem ser descartadas silenciosamente.

**Legenda:** `[x]` concluído com evidência; `[~]` implementação escrita, integração/validação final pendente; `[ ]` pendente.


## Estado documental vigente — 2026-12-04

Este bloco é a referência mais recente e prevalece sobre notas históricas abaixo quando estas ainda dizem que testes/build não foram executados. Os registros de cada checkpoint preservam o que era conhecido na data original.

- **CI #273 aprovado:** 493 testes Python passaram, 2 foram ignorados, 1 aviso e 9 subtests passaram; APK debug compilado e artefato publicado. [Execução #273](https://github.com/Kyra2214/NeuralLinkGame/actions/runs/47008699729). O novo harness multi-seed e seus testes de integração foram incluídos.
- A regressão `tests/test_multi_generation_progression.py` executa gerações 0, 1 e 2, verifica descendentes das gerações 1 e 2 com saída neural e deslocamento físico não nulos, e produz gerações 2 e 3. Isso prova execução/movimento na amostra determinística, **não aprendizagem do objetivo**.
- CI #267–#271 também compilaram o APK debug. Isso não equivale a JUnit, teste instrumentado ou validação em aparelho.
- Nesta execução, a instrução atual do usuário determina que testes, builds e baterias de validação sejam reservados para a etapa final. Nenhum deles deve ser executado durante a implementação.
- CP-074/075/076 estão compiladas no build debug mais recente, mas integração Android e comportamento em aparelho continuam pendentes de validação física. CP-076 continua heurística até benchmark real.
- CP-077: protocolo de benchmark pronto, sem medições físicas.
- CP-078: infraestrutura de release/SBOM não significa release autorizada ou publicada. O foco atual permanece no protótipo; nenhuma release deve ser preparada como prioridade.
- Índice da cobertura e escopo real do workflow: [AUTOMATED_TESTS.md](AUTOMATED_TESTS.md). Histórico de números: [TEST_RESULTS.md](TEST_RESULTS.md).


## MEM-02: confirmação independente de descobertas coletivas (parcial)

- A descoberta começa como candidata; um único relato não a promove automaticamente a validated.
- A validação automática exige evidências elegíveis de pelo menos dois individual_id distintos no mesmo contexto, com estado, ação e consequência próprios.
- Repetições do mesmo indivíduo, mensagens herdadas e evidências explicitamente não elegíveis não contam como segunda confirmação.
- A promoção cria uma única reivindicação de +2, atribuída à primeira evidência; a confirmação posterior não recebe recompensa duplicada.
- O executor A→B processa reivindicações ao fim de cada rodada e registra ajustes tardios mesmo quando a vida autora já terminou.
- set_validation(status="validated") também exige duas fontes independentes. A consulta ao cérebro continua limitada a registros validados.
- A migração do schema v2 para v3 preserva o histórico e rebaixa registros legados validados com apenas uma fonte para candidatos; recompensas históricas já registradas não são apagadas.
- Adicionado teste de regressão para duas fontes, repetição pelo mesmo indivíduo e bloqueio de validação manual prematura. Testes/builds não executados; reservados à validação final.

## MEM-01: identidade canônica da evidência semântica coletiva (parcial)

- A consolidação de `interpreted_semantic_evidence` agora usa a identidade da mensagem de origem (`sender_id + episode_id + message_id`) como identidade estável da evidência.
- O receptor não é incluído no hash nem na proveniência canônica. Vários indivíduos podem manter interpretações locais da mesma mensagem, mas a herança global registra uma única evidência.
- As agregações semânticas continuam sendo reconstruídas a partir das evidências únicas persistidas, evitando somar snapshots repetidos.
- Adicionado teste de regressão cobrindo a mesma mensagem interpretada por dois indivíduos e consolidada em sequência.
- Testes/builds não foram executados nesta etapa, conforme a instrução atual; permanecem reservados à validação final.
- Próximos submódulos da frente de memória: confirmação independente de descobertas, consultas sob demanda sem copiar catálogo global para a vida, comunicação voluntária e escalonamento do ciclo de vida.

## MEM-03: consolidação incremental de evidências (parcial)

- A reconstrução dos agregados em `consolidate_and_release()` percorre o cursor SQLite sem materializar todas as evidências canônicas de um registro com `fetchall()`.
- A decodificação JSON ocorre item a item; contadores, somas, conjuntos de contribuidores e consequências são mantidos como acumuladores.
- Preservadas as regras de agregação de `semantic-context`, `learned-skill`, `semantic-relation` e `transition-evidence`.
- O histórico continua append-only; sem remoção de evidências, mudança de schema, identidade, recompensa ou política de aprendizagem.
- Teste de regressão cobre os quatro tipos e verifica os agregados após consolidação/herança.
- CI #571: 628 testes passaram, 16 falharam e 14 subtests passaram. O novo teste passou; as 16 falhas existentes em outras áreas continuam impedindo a etapa de APK.
- Estado parcial até a validação final e medição comparativa de pico de memória com volumes crescentes de evidências.

## MEM-04: decisão neural de publicação coletiva (parcial)

- Adicionada a opção opt-in collective_publish_decision_enabled, desligada por padrão e ligada no executor populacional 2+X.
- Uma entrada de contexto sinaliza se há uma experiência pendente e uma saída neural dedicada decide compartilhar (valor positivo) ou reter (zero/negativo).
- A fila é FIFO, limitada a 32 oportunidades; cada decisão processa no máximo uma mensagem por tick.
- Evidências de autoria são registradas na memória individual antes da decisão, de modo que recusar o compartilhamento não apague o aprendizado privado.
- Transições, interações e descobertas espaciais usam o mesmo fluxo; controladores externos sem saída neural preservam o comportamento anterior.
- Testes adicionados para opt-in/reset, publicação/recusa e retenção privada. A primeira CI identificou três regressões de compatibilidade em cérebros/controladores de teste; correções foram aplicadas e aguardam CI própria.
- Pendentes: validar integração 2+X e conexão da memória individual, adicionar expiração por idade e métricas de saturação da fila, e medir custo por tick/taxa de publicação.
- Estado parcial: não marcar como concluído até CI verde e integração populacional comprovada.
## CP-079: orçamento explícito de ticks lógicos (parcial)

- `SimulationRunner.advance_ticks(tick_budget)` acrescenta ao runner de mundo um orçamento explícito de ticks lógicos por ciclo, mantendo `fixed_delta_seconds` invariável.
- O caminho populacional já possui orçamento por chamada em `LiveRun.advance(steps)`/`experiments.live_step` (limite de 500); no Android, `LiveSpeed` solicita lotes de 1, 5 ou 25 ticks e `LiveScreen` interpola os marcadores entre quadros.
- O caminho de tempo real `advance_frame` e o acumulador do relógio foram preservados; a aceleração não é simulada aumentando o delta temporal.
- Testes de contrato do novo método foram adicionados, mas **não executados** conforme a instrução desta missão. CI anterior cobre o serviço ao vivo, não o novo método.
- CP-079 permanece parcial até validação final e benchmark comparável visual/headless em aparelho; não há medição física nesta etapa.


## CP-080: sincronização da documentação física (2026-12-04)

- Auditoria do `PhysicsSystem` confirmou colisões círculo-círculo, círculo-retângulo, retângulo-retângulo e limites do mundo para ambos os corpos.
- A broad phase usa sweep-and-prune por AABB antes da narrow phase e expõe contadores de pares possíveis/candidatos.
- O integrador usa subpassos com deslocamento estimado máximo de 0,2 unidade; isso reduz tunneling, mas não é CCD analítica. A documentação foi corrigida para não declarar ausência de colisão retângulo-retângulo nem prometer CCD.
- Nenhum código de produção foi alterado neste checkpoint; a implementação já existia. Testes e benchmarks não foram executados nesta missão.


## CP-081: auditoria do editor de fases e reabertura (2026-12-04)

- Inspecionados `PhaseEditorScreen`, `EditorDraft`, `DraftHistory`, `NlgViewModel`, `NlgRepository`, `grid_phase.py`, `PhaseValidator`, `PhaseGallery` e o codec de fase.
- Confirmada a edição de fases existentes criadas pelo editor: `phaseDraft` lê `metadata.grid_editor`, `EditorDraft` reconstrói o rascunho canônico e `phases.create_from_grid` atualiza a mesma identidade com revisão incrementada.
- Fases legadas/externas sem `metadata.grid_editor` não são reconstruídas por aproximação; continuam disponíveis para visualização. `docs/ANDROID.md` foi corrigido para refletir essa limitação.
- O editor já possui zoom/pan, grade, A/B, seleção, operações individuais/em grupo, rotação, offsets contínuos, clipboard, undo/redo, camadas e salvamento/validação no núcleo. Propriedades avançadas de entidades pertencem à Fase 6.
- Não houve alteração de código de produção. Testes JUnit/Python e build Android não foram executados nesta missão.


## CP-082: obstáculos móveis no editor de grade (parcial)

- O catálogo do editor agora mapeia `moving_obstacle` para uma ferramenta utilizável; o rascunho guarda rota em células, velocidade e ciclo.
- A interface permite informar pontos como `coluna,linha; coluna,linha`, desenha a rota no canvas e edita velocidade/loop.
- `EditorDraft` converte os centros de células para coordenadas de mundo, restaura o metadado canônico e impede salvar rotas curtas, repetidas ou fora da folga segura do corpo.
- `grid_phase.py` aceita `moving_obstacle`, valida propriedades/rota/limites e grava entidade retangular com rota; `PhaseValidator` também rejeita pontos fora dos limites seguros.
- O `PhaseLoader` já cria `PatrolPath` e `PatrolBehavior`; testes adicionados para criação, persistência, carregamento, movimento, configurações inválidas e limites. **Não executados**, conforme a instrução desta missão.
- Inimigos (`enemy`) continuam sem ferramenta editável e permanecem como próximo item de integração do catálogo; propriedades específicas de armadilhas/zonas também seguem pendentes.


## CP-083: propriedades de armadilhas e zonas no editor (parcial)

- `GridBlock` agora persiste raio personalizado, dano, modo de acionamento (`contact`, `proximity`, `timed`), alcance e atraso; zonas seguras persistem raio.
- `PhaseEditorScreen` expõe os campos e escolhas no painel de propriedades; raio personalizado alimenta hit-test e renderização.
- `EditorDraft` valida e serializa os valores; `grid_phase.py` valida propriedades e transfere os valores para entidades; `PhaseLoader` já mapeia para `TrapState`/`CircularZone` e `ScenarioSystem` processa os gatilhos.
- Testes Python e JUnit adicionados para round-trip, mapeamento runtime e rejeição de valores inválidos. **Não executados** conforme a regra da missão.
- Inimigos (`enemy`) e catálogo/paleta totalmente integrada continuam pendentes.


## CP-084: inimigos editáveis no editor de fases (parcial)

- Adicionado `enemy` como ferramenta circular no catálogo/editor; a UI permite selecionar `patrol`, `pursue` ou `guard`.
- Propriedades editáveis: raio, rota, velocidade, ciclo, alvo, objeto protegido, alcance de detecção, FOV, raio de guarda e objetivo. As rotas são desenhadas no canvas.
- `EditorDraft` valida requisitos por comportamento e serializa/restaura os dados; `grid_phase.py` valida propriedades, rota e limites; `PhaseValidator` verifica rota, FOV e referências.
- `PhaseLoader` usa os comportamentos já existentes e agora resolve o alias `$agent` para o indivíduo efetivamente criado quando `spawn_individual=True`.
- Testes Python/JUnit adicionados para os três comportamentos, persistência, referências, alias `$agent` e configurações inválidas. **Não executados** conforme a regra da missão.
- A Fase 6 continua parcial: seleção explícita de pares de teletransportador, paleta totalmente integrada ao canvas e refinamentos restantes do catálogo ainda pendentes.


## CP-085: seleção explícita de pares de teletransportadores (parcial)

- `GridBlock`/`EditorDraft` reutilizam `targetEntityId` para persistir destinos diretos e oferecem `linkTeleporters`/`unlinkTeleporter` com vínculos recíprocos por ID.
- O painel Android lista os outros teletransportadores disponíveis (`block-XXXX`) e permite selecionar ou remover o vínculo; o campo legado `pair_id` continua compatível.
- `grid_phase.py` valida referências diretas, exige reciprocidade, preserva grupos `pair_id` e mantém pareamento automático por ordem para os teletransportadores restantes sem vínculo explícito.
- `PhaseValidator` já valida existência e tipo do destino. Testes Python/JUnit adicionados para vínculo direto, fallback, referências inválidas e unlink. **Não executados** conforme a regra da missão.


## CP-086: espessura contínua para overlays de caminho (parcial)

- `GridBlock` passou a distinguir a caixa de posicionamento em células das dimensões físicas do `path`; a espessura é contínua e independente do comprimento/orientação.
- Android expõe espessura em unidades do mundo, mostra pré-visualização durante o posicionamento, desenha a faixa com dimensões físicas e preserva o valor no metadado `grid_editor`.
- `grid_phase.py` valida espessura positiva, calcula largura/altura físicas, aplica limites rotacionados e gera `PhaseEntity` com dimensões físicas; hit-test/culling usam centro físico mesmo após rotação; `path` permanece overlay não bloqueante.
- Testes Python/JUnit adicionados para round-trip, dimensões físicas, limites, hit-test rotacionado e não bloqueio. **Não executados** conforme a regra da missão.
- Propriedades avançadas de `floor` e paleta totalmente integrada ao canvas ainda pendentes.


## CP-087: cores customizadas para overlays de piso e caminho (parcial)

- O catálogo declarativo agora descreve `color` para `floor` e `path`; o editor aceita hexadecimal `#RRGGBB` e persiste a escolha no rascunho canônico.
- `PhaseEditorScreen` expõe o campo e renderiza a cor selecionada; `grid_phase.py` valida formato e aplica a cor à entidade visual; `PhaseValidator` também verifica a propriedade.
- Testes Python/JUnit adicionados para persistência, round-trip e rejeição de cores inválidas. **Não executados** conforme a regra da missão.
- A paleta integrada ao canvas e previews mais ricos continuam pendentes.


## CP-088: previews visuais na paleta do editor (parcial)

- A faixa de ferramentas agora exibe glifo e amostra de cor por ferramenta, incluindo formas circulares, retangulares e a linha fina de `path`.
- A Biblioteca usa `shape` e `preview_color` do catálogo declarativo para mostrar uma amostra visual junto aos dados de cada elemento.
- Todos os tipos suportados pelo editor têm correspondência visual na faixa; tipos sem ferramenta executável continuam identificados como integração pendente.
- Nenhum teste/build foi executado; validação visual em aparelho fica reservada à etapa final.


## CP-089: paleta de ferramentas integrada ao canvas (parcial)
## CP-090: auditoria do contrato de propriedades de piso e fechamento de escopo da Fase 6 (parcial)

- O catálogo declarativo de floor define width, height e color. O painel geral edita dimensões; o painel específico de floor edita a cor hexadecimal.
- EditorDraft persiste o contrato no metadata.grid_editor; grid_phase.py valida dimensões/limites e cor; PhaseValidator rejeita cor inválida; PhaseLoader cria RectangleVisual com largura, altura e cor.
- Floor continua sendo overlay não bloqueante, conforme a decisão da Fase 6. Não há propriedade material/surface especificada no Roadmap, no catálogo ou no modelo de runtime; não foi inventado um novo efeito físico.
- A área especial atualmente modelada é safe_zone; platform é a superfície retangular sólida. Nenhum tipo adicional de área especial está definido como requisito.
- A implementação da Fase 6 está coberta pelos CP-064/071/082–090. O estado permanece [~] até a validação final de testes Python/JUnit, build e inspeção visual em aparelho.
- Próximo submódulo: auditoria da Fase 7, entidades de cenário, estados, regras, objetivos e comportamentos, comparando cada requisito com o código real.


- A seleção de ferramentas foi movida para uma faixa flutuante sobre o próprio canvas, ancorada na parte inferior e com rolagem horizontal.
- Cada chip mantém seleção direta e acessível, sem abrir a Biblioteca; a Biblioteca continua disponível para consultar detalhes e propriedades do catálogo.
- Glifos e cores de preview das ferramentas de elementos passam a usar shape e preview_color do catálogo declarativo, com fallback visual para ferramentas de edição sem entidade.
- Adicionado contrato estático da UI para garantir a presença da paleta sobre o canvas e o uso dos previews do catálogo. Testes/builds não executados, reservados à validação final.
- Próximo submódulo da Fase 6: propriedades avançadas de floor.


## Auditoria de evolução entre gerações (CP-061, parcial)
> Relatório consolidado: [Auditoria técnica CP-060 a CP-071](audits/AUDIT_CP060_CP071_2026-12-02.md).

## CP-076: perfis adaptativos de recursos móveis

- O diálogo de novo experimento oferece Económico, Equilibrado e Desempenho, com limites máximos de população 8/16/32.
- Os perfis são convertidos em `ExecutionBudget`: `max_workers=1` (execução serial deliberada até benchmark), `max_population_size`, `max_population_steps`, `max_wall_seconds` e `max_memory_bytes`.
- O teto de memória é calculado no aparelho no momento da criação a partir de PSS do processo como linha de base e uma folga relativa à memória disponível, com piso desejado limitado ao teto de 35% da RAM física; não usa `hard_memory_limit_bytes`/RLIMIT_AS.
- Battery Saver ou temperatura moderada reduzem um nível; temperatura severa força Económico. A UI aplica o teto efetivo também à validação do tamanho da população.
- Os limites são persistidos no manifesto pelo contrato existente de `ExecutionBudget`; o núcleo aplica os limites por geração em execução rápida e ao vivo e recusa reproduzir uma geração parcial se tempo/passos/memória excederem o orçamento.
- **Status atualizado (2026-12-03):** o código está incluído nos builds debug aprovados pelos CI #267–#271 e a suíte Python passou no #271. Não há teste JUnit, teste físico ou benchmark em aparelho. Os valores continuam heurísticos e permanecem `[~]` até calibração real.

## CP-075: execução Android em primeiro plano e retomada por checkpoint

- Serviço Android `ExperimentForegroundService` declarado como foreground service `specialUse`, com notificação persistente, `PARTIAL_WAKE_LOCK` durante a execução, ação para parar após a geração atual e restauração do identificador em caso de recriação do processo.
- A tela de Experimentos oferece **Segundo plano** para iniciar a execução sem manter a Activity visível; estado é sincronizado por broadcast/SharedPreferences com PID para ignorar estado fantasma após force-stop, e o cartão permite solicitar parada sem abrir a notificação; erros são exibidos na UI e mantidos em notificação não persistente.
- O serviço consulta o estado no núcleo; reativa sessões inativas com `experiments.resume`; avança gerações rápidas com `experiments.run_generation` ou continua uma geração ao vivo por `experiments.live_step` em lotes, sem exigir renderização.
- O núcleo grava checkpoint de entrada e diário de recuperação antes da geração e persiste a próxima população ao concluir. Se o processo for encerrado durante a geração, a retomada recomeça da última fronteira íntegra; a geração parcial não é declarada concluída.
- A ação de parar solicita encerramento após a geração em curso; o pedido é persistido para sobreviver a recriação do processo.
- **Status atualizado (2026-12-03):** APK debug compilado nos CI #267–#271 e suíte Python aprovada no #271. Isso não valida o serviço em aparelho, Doze, force-stop, notificações, wake lock ou política de distribuição. CP-075 permanece `[~]` até validação física.

## CP-074: armazenamento Android e pacotes portáteis

- A pasta privada do projeto continua em `filesDir/nlg-project`; a ponte Kotlin transfere arquivos somente por URIs concedidas pelo Storage Access Framework.
- A tela Dados permite exportar um NLGBundle para destino escolhido pelo usuário e importar um pacote selecionado.
- A importação copia o arquivo para `inbox/`, executa `bundles.verify` antes de `bundles.import` e remove a cópia temporária; o núcleo mantém validação de nome/caminho e recusa sobrescritas.
- A exportação usa `bundles.export` em `exports/`, valida que o caminho resolvido permanece dentro da pasta privada e transmite o pacote ao URI escolhido.
- **Status atualizado (2026-12-03):** APK debug compilado nos CI #267–#270 e suíte Python aprovada no #270. O fluxo SAF ainda não foi validado em aparelho. CP-074 permanece `[~]` até teste físico.

## CP-073: movimento visual contínuo no mapa ao vivo

- O mapa Android interpola X/Y dos indivíduos entre estados recebidos do núcleo, com animação linear e duração ajustada ao modo de velocidade (lento/normal/rápido/turbo).
- A interpolação é somente de apresentação: não altera ticks, decisões neurais, física, colisões, pontuação, trilhas persistidas nem estado da simulação. Pausar e avançar um passo continuam obedecendo ao controle lógico existente.
- A trilha e as métricas continuam derivadas dos pontos reais do núcleo; apenas o marcador visível é animado.
- **Status atualizado:** o código foi incluído na compilação APK debug dos CI #267–#270. O workflow não executa testes JUnit/Kotlin nem simulação visual; validação de animação e fluidez em aparelho permanece pendente.

## CP-072: pareamento explícito de teletransportadores

- O editor Android permite informar um ID de par em cada teletransportador; IDs são persistidos no rascunho reeditável.
- O núcleo exige que todos os teletransportadores usem IDs quando o recurso é ativado e que cada ID identifique exatamente dois elementos; destinos são recíprocos e independentes da ordem de criação.
- Compatibilidade: rascunhos antigos sem IDs mantêm o pareamento sequencial anterior; propriedades vazias continuam omitidas na serialização.
- **Status atualizado:** a suíte Python foi executada e aprovada no CI #270, e o APK debug foi compilado. O workflow não executa JUnit/Kotlin; a validação específica do editor em aparelho permanece pendente.

## CP-071: elementos interativos no editor por grade

- Android expõe ferramentas de chave, porta, teletransportador e caixa na paleta e persiste suas propriedades específicas em metadata.grid_editor.
- Serviço phases.create_from_grid converte chave para coletável, porta para barreira com estado, caixa para objeto empurrável/carregável e teletransportadores para pares com referências recíprocas. Pares incompletos são rejeitados.
- Navegação considera porta/caixa sólidos e chave/teletransportador circulares não bloqueantes; raios de chave e teletransportador seguem o catálogo (0,2 e 0,4). A/B podem compartilhar célula com elementos não bloqueantes.
- **Status atualizado:** a suíte Python foi executada e aprovada no CI #270, e o APK debug foi compilado. O workflow não executa JUnit/Kotlin nem teste em aparelho; a validação da integração do editor permanece parcial.
- Compatibilidade: teletransportadores sem `pair_id` mantêm o pareamento sequencial legado; com IDs explícitos, cada ID precisa ocorrer exatamente duas vezes e os destinos são recíprocos. Propriedades avançadas de armadilhas/zonas continuam pendentes.

## CP-069: auditoria estática da saída neural até a ação física

- `NeuralNetwork.forward_with_trace()` valida entradas finitas/dimensionais e propaga a rede sem ramo específico por geração; `NeuralNetwork.clone()` copia pesos/arquitetura e `ParameterMutation` altera uma cópia independente (padrão: probabilidade 0,05, sigma 0,1, ao menos uma alteração quando aplicável).
- `PopulationBreeder` conecta cada clone/mutação ao novo episódio; `PopulationRunner` executa `observe()` → `decide()` → `step()` para cada membro ativo. Nenhum defeito estático de herança/conexão ou caminho diferente entre gerações foi encontrado.
- O corpo circular normaliza qualquer vetor de ação acima de 1e-12 para direção unitária. Logo, saída pequena não significa movimento lento. O contador legacy só considera inatividade quando a ação física tem norma ≤1e-4 e o deslocamento ≤1e-6 por dez passos.
- O serviço do aplicativo configura `memory_replay_enabled=False`; memória coletiva também não substitui a ação neural. Replay não é suspeito principal no fluxo Android padrão.
- Sensores padrão incluem estado próprio, raios, contato, objetivo e proximidade. Com orientação zero, o seno/cosseno do estado próprio inclui cos=1; a observação inicial padrão não é toda zero, embora uma saída nula ainda seja possível conforme os parâmetros da rede.
- `PhysicsSystem` integra velocidade por `delta_seconds` em subpassos de até 0,2 unidade; colisões corrigem posição e removem a componente de velocidade contra a superfície. `EpisodeRunner.reset()` cria estado físico novo, reconecta o mesmo cérebro e preserva políticas/configurações necessárias. Nenhum defeito estático de reset ou integração foi encontrado.
- A telemetria existente já expõe norma da observação, saída neural, origem de replay, ação aplicada, magnitude, deslocamento, contador de inatividade, contatos, velocidade e motivo terminal. Nenhuma alteração executável foi necessária nesta etapa.
- A regressão atual é `tests/test_multi_generation_progression.py`: executada nos CI #268–#270; verifica ação neural e deslocamento físico de todos os descendentes amostrados nas gerações 1 e 2 e produz a geração 3.
- **Status atualizado:** ciclo multi-geração e movimento dos descendentes verificados na amostra determinística pelo CI #270. A causa única do sintoma original não está demonstrada, e aprendizagem do objetivo A→B ainda não foi medida.


## CP-070: auditoria de causas de morte e penalidades

- A terceira entrada na mesma célula aplica -30 no regime `legacy`; com o piso padrão -30, pode encerrar uma vida no mesmo tick conforme o saldo anterior.
- Sem descoberta própria, a pressão de exploração começa a cobrar no tick 150 e aplica -10 por intervalo padrão de 50 passos; pode somar-se a outras penalidades até o piso.
- Armadilhas podem reduzir a saúde até zero e teletransportadores perigosos podem emitir `entity.died` diretamente. A falha do objetivo encerra a vida independentemente do piso de pontuação.
- O motivo terminal distingue `objective_or_agent_failure`, `score_floor` e `step_limit`. A auditoria final deverá cruzar esse motivo com os eventos do episódio; não inferir causa apenas pelo saldo final.
- **Status:** inspeção estática/documental; sem alteração de regras e sem execução.

## CP-067: diagnóstico explícito de imobilidade e penalidade

- O quadro ao vivo classifica cada indivíduo como `moving`, `zero_action`, `collision_blocked`, `no_displacement` ou `not_observed`, usando ação física, deslocamento e contatos do último passo.
- Expõe também `inactivity_penalty_applied`, permitindo identificar quando a penalidade de inatividade já foi aplicada àquela vida.
- A auditoria estática identificou que a penalidade legada de -50 só é aplicada após 10 passos consecutivos sem deslocamento **e** com ação praticamente nula. Um indivíduo com ação não nula bloqueada por colisão não entra nessa condição.
- O regime de penalidade da instância `EpisodeRunner` começa como `legacy`. Embora `EvolutionCoordinator` aceite `life_policy=None`, `CoreService` fornece `IndividualLifePolicy()` na criação e retomada do experimento (padrões: 1000 passos e piso -30).
- Isso é uma pista concreta para separar cérebro que emite ação nula de bloqueio físico; não prova que esse seja o caso observado nas gerações posteriores.
- **Status:** telemetria implementada. O CI #270 executou a suíte Python e compilou o APK debug; isso não valida a telemetria em aparelho nem confirma empiricamente a hipótese de causa.
- CP-068 expõe no quadro ao vivo o regime de penalidade, a política de vida efetiva (`max_steps`/`minimum_score`) e o motivo de término do episódio. A auditoria do serviço corrigiu uma interpretação anterior: embora `EvolutionCoordinator` aceite `life_policy=None`, `CoreService` converte política ausente em `IndividualLifePolicy()` (padrões: 1000 passos e piso -30), tanto na criação quanto na retomada. `CoreService` não define nem recebe `penalty_regime`, portanto os episódios permanecem no padrão `legacy`. Assim, no fluxo padrão, a penalidade legacy -50 após dez ticks sem ação/deslocamento pode provocar `score_floor` no mesmo tick. Isso é uma explicação plausível para indivíduos que emitem ação nula, ainda sem confirmação empírica para os descendentes observados.


- A reprodução atual clona cérebros de elites e muta os demais; todos são conectados aos novos `EpisodeRunner` antes da execução.
- `PopulationRunner` chama observação, decisão neural e passo físico para cada membro ativo, sem um caminho de execução separado por geração.
- A cobertura anterior confirmava nascimento da geração 1, mas não verificava ação neural nem deslocamento dos descendentes.
- Instrumentação aditiva no quadro ao vivo expõe modo/velocidade efetiva de movimento, norma da observação, saída neural bruta, origem/registro de eventual ação recuperada da memória, ação física selecionada, magnitude, deslocamento e contador de imobilidade por indivíduo. Foi acrescentada regressão que percorre as gerações 1, 2 e 3 após concluir a geração 0.
- CP-066 ampliou o quadro ao vivo com velocidade física atual, contatos de colisão filtrados pelo indivíduo (entidade envolvida, causa e penetração) e indicador derivado de ação não nula sem deslocamento na presença de contato. Isso permite distinguir decisão silenciosa, ação convertida em velocidade, bloqueio por colisão e deslocamento ausente sem impor direção ou movimento artificial. Implementado em `service/live_run.py`; NÃO validado por execução.
- **Causa concreta encontrada:** `_configure_mini_grid_movement()` dividia `max_speed` por 10. Com fator padrão 1 e `fixed_delta_seconds=1/60`, o deslocamento era 0,001667 unidade por tick, 60 vezes menor que a mini-célula de 0,1 unidade. Esse defeito pode explicar a aparência de imobilidade, mas ainda não foi confirmado como causa única do sintoma específico das gerações posteriores. A conversão agora usa `1 / (MINI_GRID_SUBDIVISIONS * fixed_delta_seconds)` como velocidade-base, aplicada ao fator configurado, tanto para movimento direcional quanto diferencial.
- **Correção escrita:** deslocamento nominal de uma mini-célula por tick na configuração padrão, independente do intervalo temporal. A telemetria de observação, saída neural, ação e deslocamento permanece disponível para inspecionar descendentes.
- **Status:** correção implementada e regressões escritas, mas NÃO executadas. A causa única do sintoma geracional ainda não está empiricamente confirmada. Não afirmar validação das gerações 1+ até a execução final da suíte e uma simulação controlada.

---

## Visão do produto

O NeuralLinkGame é um motor agnóstico de jogos com inteligência própria. A prioridade é construir o ciclo perceber → decidir → agir → receber consequências → aprender, com evolução populacional e memória persistente. O usuário fornece o objetivo; o agente descobre o caminho sem receber uma estratégia pronta.

Os sistemas integrados são:

1. **Game Engine e adaptadores:** interpretam o ambiente hospedeiro, executam regras/ações e expõem observações e feedback por contratos estáveis.
2. **Sistema neural e evolutivo:** cada indivíduo possui seu próprio cérebro; indivíduos aprendem, são avaliados e participam de gerações.
3. **Memória individual/coletiva e laboratório:** experiências e descobertas são preservadas e analisadas sem confundir herança, aprendizado e conhecimento coletivo.
4. **Ferramentas de criação e observação:** editor, visualização e interface Android apoiam a configuração e inspeção do laboratório, sem ditar estratégias ao cérebro.

O protótipo 10×10/A→B é um ambiente de ensaio, não o produto final. Pokémon FireRed é o primeiro benchmark externo considerado para uma etapa futura, depois que os contratos do motor e a aprendizagem forem demonstrados em ambientes controlados.

---

## Fase 0: visão, requisitos e decisões fundamentais

### Objetivo
Transformar a ideia em especificações que orientem a implementação sem fechar prematuramente decisões ainda em discussão.

- [x] Registrar a visão geral do projeto.
- [x] Definir desenvolvimento autoral do núcleo.
- [x] Definir Python como linguagem inicial.
- [x] Definir a bola/círculo como primeiro indivíduo.
- [x] Definir a memória coletiva independente da sobrevivência e pontuação do indivíduo.
- [x] Definir a pontuação inicial proposta:
  - descoberta nova e válida: +2;
  - utilização de descoberta conhecida: 0;
  - erro de caminho: -1;
  - morte: -1.
- [x] Definir o editor visual de fases como parte central do produto.
- [x] Definir a separação entre indivíduo neural e entidades do cenário.
- [x] Definir o princípio de corpo modular e cérebro independente.
- [x] Especificar os tipos de usuário e os principais fluxos de uso.
- [x] Definir o que é uma fase, um episódio, uma tentativa, uma geração e um experimento.
- [x] Definir critérios de aceite para cada sistema principal.
- [x] Definir quais dados precisam ser persistidos.
- [x] Definir estratégia de versionamento de fases e formatos de dados.
- [x] Definir o processo de documentação de decisões técnicas.

**Entrega:** especificação funcional e técnica inicial aprovada.

## Fase 1: arquitetura do projeto e fundações

### Objetivo
Criar uma base modular em que editor, motor, cérebro e persistência possam evoluir sem dependência circular.

- [x] Definir a estrutura de pacotes Python.
- [x] Separar domínio, lógica do motor, renderização, editor, rede neural, evolução e persistência.
- [x] Definir interfaces entre editor e motor.
- [x] Definir interfaces entre motor e indivíduo.
- [x] Definir interfaces entre indivíduo e cérebro.
- [x] Definir interfaces entre motor e entidades do cenário.
- [x] Definir configuração central do projeto.
- [x] Definir sistema de logs e níveis de diagnóstico.
- [x] Definir tratamento de erros e validação de dados.
- [x] Definir convenções de coordenadas, unidades, escala e tempo.
- [x] Definir execução determinística por semente aleatória.
- [x] Definir formato inicial de configuração e salvamento.
- [x] Documentar dependências e suas licenças.

**Entrega:** esqueleto executável e contratos entre os módulos documentados.

**Estado:** estrutura de pacotes, contratos, configuração, logging, erros, coordenadas, aleatoriedade e envelope de persistência escritos. A execução/integração ainda não foi validada; essa validação permanece reservada para a etapa final. O desenvolvimento pode avançar sobre a fundação, sem declarar a validação concluída.

## Fase 2: Game Engine 2D mínimo

### Objetivo
Criar o mundo independente da inteligência que irá controlá-lo.

- [ ] Janela de simulação: será da interface Android (Fase 24).
- [~] Implementar mundo 2D e sistema de coordenadas X/Y.
- [~] Implementar tempo de simulação e atualização por passos.
- [~] Separar simulação lógica da renderização.
- [~] Implementar câmera e conversão entre coordenadas do mundo e da tela.
- [~] Implementar grade e unidades de medida.
- [~] Implementar entidades com identificadores estáveis.
- [~] Implementar ciclo de vida: criação, atualização, remoção e reinicialização.
- [~] Implementar sistema de eventos do mundo.
- [~] Implementar pausa, avanço de um passo e reinício.
- [~] Implementar modo de simulação sem renderização.
- [~] Implementar registro reproduzível de episódios.

**Entrega:** mundo 2D funcional que pode ser executado visualmente ou em simulação acelerada.

**Estado:** implementação-base escrita em `engine/`: entidades, mundo, eventos, relógio de passo fixo, runner, modo headless, gravação de episódios, câmera e grade lógica. A execução populacional ao vivo já aceita lotes de ticks e a interface Android possui velocidades e interpolação visual. CP-079 acrescenta a API de orçamento ao runner de mundo. A validação final e o benchmark visual/headless em aparelho permanecem pendentes.

## Fase 3: sistema de componentes e indivíduo modular

### Objetivo
Garantir que o corpo possa mudar sem reconstruir o cérebro ou os sistemas de população.

- [~] Implementar composição de entidades por componentes.
- [~] Implementar Transform com posição, rotação e escala.
- [~] Definir origem local (0, 0) de cada indivíduo.
- [~] Implementar componente visual separado da geometria física.
- [~] Implementar componente Body.
- [~] Implementar componente Collider independente da aparência.
- [~] Implementar componente Sensors.
- [~] Implementar componente Movement/Actions.
- [~] Definir interface comum de observação e ação.
- [~] Implementar o círculo como primeiro corpo.
- [~] Implementar colisor circular centrado na origem local.
- [~] Permitir configurar raio e propriedades físicas.
- [~] Garantir que o colisor acompanhe o Transform.
- [~] Garantir que o cérebro não acesse diretamente detalhes internos do corpo.
- [~] Criar uma entidade de teste sem cérebro para validar o motor físico.
- [~] Documentar como novos corpos e capacidades poderão ser adicionados.

**Regra:** o primeiro corpo é um círculo. Outros formatos são expansão futura; não devem ser necessários para validar a primeira versão.

**Entrega:** indivíduo circular modular, com origem central e colisor separado do visual.

**Estado:** componentes, indivíduo modular e visualização independente de corpo/colisor escritos. CP-093 alinha `IndividualPort` e `ActionReceiver` à API efetiva (`observe(world)`/`apply_action(...)`) e acrescenta regressões de separação visual/física e indivíduo sem cérebro. Integração completa com física, sensores concretos e validação final permanecem pendentes.

## Fase 4: física, colisões e navegação básica

### Objetivo
Dar consistência física ao ambiente e às interações.

- [~] Definir modelo de movimento e integração física inicial.
- [~] Implementar velocidade e aceleração.
- [~] Implementar limites do mundo.
- [~] Implementar colisão círculo-círculo.
- [~] Implementar colisão círculo-parede.
- [~] Implementar colisão com obstáculos retangulares.
- [~] Implementar detecção de contato e resolução de colisão.
- [~] Implementar materiais ou propriedades de superfície, se necessários.
- [~] Implementar zonas de perigo e zonas de objetivo.
- [~] Implementar reinício de posição e estado.
- [~] Registrar colisões e causas de morte.
- [~] Criar cenários de validação física.

**Entrega:** o círculo se movimenta e colide de maneira previsível.

**Estado:** integração, colisões e zonas iniciais implementadas em código; cenários de validação preparados, mas não executados. CP-093 corrige a distância e a normal do contato círculo-retângulo usando segmentos em coordenadas do mundo, inclusive com rotação e escala não uniforme, e adiciona regressão geométrica. CP-094 resolve contatos simultâneos nos dois eixos ao alcançar cantos dos limites, tanto para círculos quanto para retângulos, com regressões dedicadas. Validação final permanece pendente.

## Fase 5: editor visual de fases, núcleo

### Objetivo
Permitir criar uma fase simples visualmente, sem escrever código.

- [~] Criar tela principal do editor (Compose `PhaseEditorScreen`, integração escrita; build/validação pendentes).
- [~] Criar área de edição com grade (editor por toque, A/B, paredes, obstáculos e perigos).
- [~] Implementar zoom e movimentação da câmera (pinça, pan, zoom +/− e ajustar).
- [~] Implementar seleção de células e objetos (CP-056: seleção independente de células por toque/alternância e arraste retangular; seleção de blocos/objetos permanece disponível. Limite de 10.000 células por seleção para conter uso de memória; testes escritos, sem execução/build).
- [~] Implementar posicionamento de elementos (pontos A/B e blocos por toque/arraste).
- [~] Implementar mover, duplicar e excluir elementos (CP-057: seleção, movimentação por arraste e exclusão de A/B; pontos únicos não são duplicáveis. Blocos mantêm operações individuais e em grupo; elementos adicionais ainda dependem do catálogo da Fase 6).
- [~] Implementar rotação de elementos em ângulos definidos (CP-058: campo numérico aceita qualquer ângulo válido de 0° a <360°; modelo, interseção célula/forma, colisão, pathfinding e transform físico suportam ângulos arbitrários; editor acrescenta passos de ±15° e zeragem. Testes JUnit/Python existentes, não executados/build pendente).
- [~] Implementar encaixe na grade e posicionamento livre quando aplicável (CP-060 implementou offsets contínuos no modelo/payload/renderização, arraste subcelular, validação geométrica de limites/colisões em movimentação individual/em grupo, criação, duplicação, rotação, propriedades e clipboard; fases do editor podem ser reabertas com camadas, rotação e offsets preservados, e salvas novamente no mesmo ID com revisão incrementada. Regressões adicionadas, NÃO executadas; build/validação final pendentes).
- [~] Implementar seleção múltipla (toque alterna seleção de blocos; mover, duplicar e excluir em grupo).
- [~] Implementar copiar e colar elementos (clipboard local do editor, cópia de conjuntos com rotação/arranjo preservados e colagem com deslocamento incremental validado).
- [~] Implementar desfazer e refazer (CP-055: pilhas simétricas undo/redo, histórico limitado a 100 snapshots, novo ramo de edição limpa o redo; controles no editor. Testes escritos, não executados/build pendente).
- [~] Implementar painel de propriedades do elemento selecionado (tipo e dimensões dos blocos; propriedades específicas avançadas ainda pendentes).
- [~] Implementar camadas visuais e bloqueio/ocultação de camadas (CP-054: criar/selecionar camadas; ocultar/mostrar; bloquear/desbloquear; atribuir blocos por `layer_id`; persistir `visible`/`locked` em `PhaseLayer`; camada Principal controla A/B. Testes escritos, sem execução/build).
- [~] Implementar salvar fase.
- [~] Implementar abrir fase.
- [~] Implementar validação de fase antes de executar.
- [~] Criar formato de arquivo de fase versionado e documentado.
- [~] Criar fase vazia, salvar, fechar e reabrir preservando os dados.

**Entrega:** editor utilizável para montar, editar e salvar uma fase básica.

**Estado:** modelo de fase, schema JSON versionado, repositório atômico, validação e carregamento escritos no núcleo Python. O app Android já contém a tela Compose do editor por toque com grade, zoom/pan, criação de A/B e blocos, desfazer, e agora seleção, movimentação, duplicação e exclusão de blocos. CP-050 acrescentou rotação em passos de 90° para blocos, com dimensões ocupadas, caminho livre e `Transform2D.rotation_radians` coerentes no núcleo. CP-051 acrescentou seleção múltipla de blocos e movimentação, duplicação e exclusão em grupo. CP-052 acrescentou copiar/colar de conjuntos de blocos com clipboard local, preservação de arranjo e rotação e validação de limites/sobreposição. CP-053 acrescentou painel contextual para editar tipo e dimensões de blocos, com validação de limites, A/B e sobreposição. CP-054 acrescentou camadas visuais criáveis/selecionáveis, visibilidade e bloqueio, com atribuição dos blocos e persistência no schema de fase existente (`PhaseLayer`); ocultação não remove a colisão física, e bloqueio protege somente a edição. CP-055 acrescentou histórico simétrico de desfazer/refazer, limitado a 100 snapshots, com descarte do ramo de refazer após nova edição. CP-056 acrescentou seleção independente de células por toque e arraste retangular, com teto de 10.000 células por seleção; a seleção não altera o documento. CP-057 ampliou a seleção de objetos para os pontos únicos A/B, com destaque visual, movimentação por arraste e exclusão; duplicação de pontos não é permitida por sua semântica de unicidade. CP-058 consolidou o uso de ângulos arbitrários no editor, com campo numérico, passos de ±15° e retorno a 0°. CP-059 auditou o contrato grid-native. CP-060 implementou o posicionamento contínuo: offsets X/Y em `GridBlock`, payload, renderização e arraste subcelular; o núcleo valida offsets no intervalo `[-0.5, 0.5)`, limites geométricos e células vizinhas no pathfinding. A validação geométrica compartilhada cobre movimentação individual/em grupo, criação, duplicação, rotação, edição de propriedades e clipboard. O rascunho canônico é persistido em `metadata.grid_editor`; fases do editor podem ser reabertas com camadas, camada ativa, dimensões, rotação e offsets preservados e salvas novamente no mesmo ID com revisão incrementada. O codec de fase preserva `metadata` integralmente. Fases antigas ou criadas fora do editor, sem `grid_editor`, continuam sem conversão destrutiva e não exibem a ação de reabertura no editor de grade. CP-060 está implementado em código; a suíte Python foi executada no CI #270 e o APK debug compilado. O workflow não executa JUnit/Kotlin; validação física e os fluxos visuais combinados do editor permanecem pendentes. As propriedades específicas e operações dos elementos adicionais foram ampliadas na Fase 6 (CP-071/083/085/086/087/090); o editor já persiste e reabre esses dados. A validação integrada, física e visual continua pendente.

## Fase 6: biblioteca de elementos e entidades do cenário

### Objetivo
Transformar o editor em uma caixa de ferramentas de construção de jogos.

- [~] Criar catálogo/paleta de elementos (catálogo declarativo, API `elements.catalog`, biblioteca e faixa visual de ferramentas conectadas; CP-088 adiciona glifos/cores na faixa e previews de forma/cor na Biblioteca. A paleta ainda pode receber refinamentos de organização e interação).
- [~] Implementar pisos e caminhos (CP-064/086/087/090: `floor` e `path` são overlays não bloqueantes; `path` permite espessura contínua; ambos expõem dimensões e cor hexadecimal editável, com hit-test, desenho, persistência e validação física. CP-090 auditou o contrato completo de `floor`: largura, altura e cor são as propriedades definidas pelo catálogo e todas são editáveis/validadas. Não existe requisito de material/surface no catálogo ou no modelo atual, portanto nenhum efeito físico não especificado foi inventado).
- [~] Implementar paredes.
- [~] Implementar obstáculos estáticos (paredes e obstáculos retangulares já suportados pelo editor; catálogo completo ainda em integração).
- [~] Implementar obstáculos móveis (CP-082: ferramenta no editor, rota por centros de células, velocidade/ciclo, desenho da rota, conversão world-space, validação de limites e runtime `PatrolBehavior`/`PhysicsSystem`; testes adicionados, ainda não executados).
- [~] Implementar caixas interativas (CP-071: crate configurável com coleta automática e impulso máximo, renderização/colisor/runtime já disponíveis no loader).
- [~] Implementar armadilhas (CP-065/083: `trap` circular pode ser inserida, selecionada, renderizada e persistida; CP-083 acrescenta edição de raio, dano, gatilho contact/proximity/timed, alcance e atraso, com mapeamento para `TrapState`; testes adicionados, não executados).
- [~] Implementar zonas de dano e zonas seguras (CP-065/083: `damage_zone` e `safe_zone` têm hit-test circular, raio editável, persistência e conversão para `CircularZone`; `damage_zone` também expõe dano/acionamento/alcance/atraso; testes adicionados, não executados).
- [~] Implementar ponto inicial do indivíduo.
- [~] Implementar linha/área de chegada.
- [~] Implementar portas abertas e fechadas (CP-071: ferramenta de porta na paleta, estado aberto/fechado editável e key_id opcional; porta fechada bloqueia o caminho e exige referência de chave válida quando configurada).
- [~] Implementar chaves e itens coletáveis (CP-071: ferramenta de chave com key_id editável, coletável no loader e validação de referência da porta).
- [~] Implementar teletransportadores com entrada e destino configuráveis (CP-071/085: pares automáticos por ordem e por `pair_id` mantidos; CP-085 adiciona seleção direta do teletransportador de destino por `block-XXXX`, vínculo recíproco e desvinculação; testes adicionados, não executados).
- [~] Implementar plataformas e áreas especiais, se exigidas pelo modelo de jogo (CP-064 adicionou `platform` retangular sólido; `safe_zone` cobre a zona especial atualmente definida. Não há outro tipo de área especial especificado no catálogo/roadmap).
- [~] Implementar propriedades específicas por tipo de elemento (CP-071 cobre chave, porta, teletransportador e caixa; CP-083 cobre armadilha e zonas; CP-084 cobre inimigo patrol/pursue/guard; CP-085 cobre destino explícito de teletransportador; CP-086 cobre espessura de caminho; CP-087/090 cobrem cor, dimensões e contrato de piso/caminho).
- [~] Implementar identificadores e referências entre elementos.
- [~] Implementar duplicação de grupos de elementos.
- [~] Implementar pré-visualização de cada elemento na paleta (CP-088 previews na Biblioteca/faixa; CP-089 paleta flutuante sobre o canvas, seleção direta e previews derivados do catálogo).
- [~] Validar configurações incompletas ou referências quebradas.

**Entrega:** biblioteca inicial de peças para construir mapas variados.

**Estado:** catálogo declarativo de 16 tipos, schemas de propriedades, previews por definição, validação semântica e conversão de fase para entidades/componentes do mundo implementados no domínio. CP-095 auditou a correspondência dos 16 tipos com as ferramentas do editor e adicionou verificação de consistência dos defaults declarados. CP-062 acrescentou API JSON `elements.catalog` e consumo tipado pelo cliente Android; CP-063 conectou o catálogo à biblioteca visual. CP-071 cobre chave, porta, teletransportador e caixa; CP-082 adiciona obstáculo móvel; CP-083 adiciona propriedades de armadilhas/zonas; CP-084 adiciona inimigos com patrulha, perseguição e guarda; CP-085 adiciona destino explícito recíproco; CP-086 adiciona espessura contínua para `path`; CP-087/090 fecham as propriedades catalogadas de piso/caminho; CP-088/089 integram previews e seleção direta na paleta sobre o canvas. A auditoria CP-090 não encontrou propriedade de material/surface definida; o contrato de piso existente (width, height, color) está integralmente exposto e validado. Testes Python/JUnit adicionados, NÃO executados conforme a instrução atual; integração e validação visual/física permanecem reservadas à etapa final. Comportamentos autônomos completos permanecem na Fase 7.

## CP-091: auditoria de implementação das entidades de cenário (2026-12-04)

- A auditoria confirmou o modelo separado `ScenarioEntity`/`ScenarioSystem` em relação a `ModularIndividual`; estados e objetivos próprios são componentes da entidade.
- Confirmados os comportamentos de patrulha por pontos, perseguição por alcance/FOV com fallback para patrulha e guarda de entidade/posição com retorno ao raio protegido.
- Confirmadas condições configuráveis de proximidade, inventário e evento; ações de estado, evento, porta, ativação, pickup, drop, push e neutralização.
- O carregador injeta componentes, comportamentos e regras a partir das propriedades da fase. A validação semântica verifica estruturas, referências, estados e parâmetros.
- A ordem de atualização é estável pela ordem das entidades do mundo. Limitações mantidas: perseguição sem oclusão por paredes; movimento de patrulha/guarda cinemático; construtor visual de regras e overlays continuam na Fase 24.
- Nenhum código de produção precisou ser criado neste submódulo: as capacidades do núcleo já estavam implementadas. Documentação foi alinhada aos contratos efetivamente encontrados.
- Testes/build não executados, conforme a instrução atual; ficam reservados à validação final.
- Próximo submódulo: auditoria da Fase 8, com foco em cobertura do grafo de objetivos, eventos, transições, validação e sessão manual sem cérebro/população.

## CP-092: câmera 2D com escala uniforme no mapa e playtest (parcial)

- Criada a câmera ortográfica `WorldCamera2D` no adaptador Android, mantendo a conversão mundo/tela fora do núcleo de simulação.
- A câmera ajusta o mundo ao viewport com escala uniforme e centralização, preservando proporções e aplicando letterbox quando necessário.
- O mapa ao vivo e a tela de teste de fase usam a mesma transformação para entidades, trajetórias, grade e dimensões físicas; a simulação e os dados de posição não são alterados.
- Adicionados testes unitários para ajuste/centralização, conversão inversa e rejeição de dimensões inválidas. **Não executados**, conforme a instrução atual de reservar testes e builds para a validação final.
- Estado parcial até revisão integrada, execução da suíte Android e inspeção visual em diferentes proporções de tela.

## CP-093: contratos do indivíduo e contato círculo-retângulo em espaço de mundo

- A interface `IndividualPort` agora corresponde ao indivíduo implementado: observação recebe `WorldPort` e ações entram por `apply_action`. `ModularIndividual` expõe esse adaptador sem entregar componentes ao cérebro.
- Adicionadas regressões para corpo circular sem cérebro, observação/ação pelos contratos e independência entre raio visual e raio físico.
- A colisão círculo-retângulo agora encontra o ponto mais próximo nos segmentos das arestas transformadas e calcula distância, normal e penetração em coordenadas do mundo. Isso evita falsos negativos/penetrações incorretas com rotação e escala não uniforme.
- Adicionada regressão com retângulo rotacionado e escala X diferente da escala Y; a correção posicional deve encerrar exatamente no contato.
- Atualizado `docs/PHYSICS.md` e o ADR-002 para refletir os contratos reais.
- Testes adicionados, **não executados**. Nenhum build foi realizado; a validação continua reservada para o fechamento das fases.

## CP-094: resolução simultânea dos limites do mundo

- A física agora resolve cada face violada do limite no mesmo subpasso, em vez de corrigir somente a maior penetração.
- Círculos e retângulos podem tocar um canto e são corrigidos nos dois eixos, com um evento de contato por face.
- Adicionadas regressões para círculo e retângulo dinâmico no canto superior direito do mundo.
- Testes adicionados, **não executados**. Sem build; a validação final permanece reservada.

## CP-095: consistência do contrato declarativo de elementos

- Revisada a ligação entre o catálogo Python, a API `elements.catalog`, os modelos Kotlin e as ferramentas do editor: os 16 tipos declarados têm correspondência no editor (início/chegada continuam como marcadores dedicados).
- As propriedades específicas dos tipos estão presentes no painel contextual: rota/velocidade, comportamento e detecção de inimigos, dano/gatilho/atraso, chave/porta, teletransportador, caixa, espessura e cor de piso/caminho.
- Acrescentado teste de contrato que verifica unicidade das propriedades e coerência de cada valor padrão com tipo, mínimo e opções declaradas.
- Não foi necessário alterar a lógica de produção neste submódulo; a cobertura automatizada é adicionada, mas **não executada** conforme a regra de validação final.

## Fase 7: entidades com objetivos, regras e comportamentos

### Objetivo
Permitir que cada entidade do cenário tenha função própria sem confundir sua lógica com a rede neural do indivíduo.

- [~] Definir modelo de entidade do cenário.
- [~] Separar entidade do cenário de indivíduo da população.
- [~] Definir propriedades, estados e eventos das entidades.
- [~] Criar sistema de condições e ações configuráveis.
- [~] Implementar objetivos individuais de entidades.
- [~] Implementar patrulha por pontos.
- [~] Implementar detecção por alcance ou campo de visão.
- [~] Implementar perseguição de alvo.
- [~] Implementar retorno à posição ou rota de patrulha.
- [~] Implementar guarda de região ou objeto.
- [~] Implementar ativação por proximidade, contato ou evento.
- [~] Implementar estados de entidades, como inativa, ativa, alerta, derrotada e concluída.
- [~] Permitir configurar parâmetros no editor. (painel de propriedades, editor de regras/sensores e rotas)
- [~] Permitir visualizar rotas e áreas de percepção no editor. (overlays de rota e de alcance/campo de visão de inimigos)
- [~] Garantir que entidades não controladas pela população usem regras próprias e reproduzíveis.

**Exemplo de uso:** inimigo protege uma chave, outro patrulha um corredor, uma porta só abre após uma condição e a bola é o indivíduo neural que precisa resolver a fase.

**Entrega:** entidades do cenário configuráveis com objetivos e comportamentos próprios.

**Estado:** modelo, estados, objetivos, patrulha, perseguição, guarda e regras configuráveis implementados no núcleo. A edição visual de rotas, propriedades e regras será feita no editor por toque (Fase 24). Validação final pendente.

## CP-092: auditoria do grafo de objetivos e runtime (2026-12-04)

- Confirmado `ObjectiveGraph` serializável com objetivos reach/collect/activate/survive/eliminate/avoid/transport, grupos all/any, dependências, pré/pós-condições e conclusão global all/any.
- Confirmado `ObjectiveSystem` com estados pending/active/completed/failed, progresso temporal, eventos de início/conclusão/falha, vitória/falha da fase e reinício.
- Condições cobertas: proximidade, evento, estado de entidade, item coletado, porta aberta, tempo decorrido, colisão e entidade derrotada.
- `PhaseValidator` verifica alvos, referências, valores temporais, condições e ciclos de dependência. `ManualPhaseSession` executa cenário e objetivos sem cérebro/população, com snapshot/restart.
- Não foi identificado gap no núcleo/runtime nesta auditoria. O editor visual de nós e o painel Android de inspeção/edição do grafo continuam explicitamente pendentes; o formato canônico permanece JSON no documento de fase.
- Documentação atualizada. Nenhum teste/build executado, conforme a instrução atual.
- Próximo: auditoria da Fase 9 (ambiente de referência, controlador manual/aleatório, limites de episódio, eventos e registros).

## Fase 8: sistema de objetivos, eventos e lógica de fases

### Objetivo
Permitir desafios compostos, definidos no editor.

- [~] Criar painel de objetivos da fase.
- [~] Implementar objetivo de alcançar um local.
- [~] Implementar objetivo de coletar item.
- [~] Implementar objetivo de ativar mecanismo.
- [~] Implementar objetivo de sobreviver por determinado período.
- [~] Implementar objetivo de eliminar ou evitar entidade.
- [~] Implementar objetivo de transportar objeto.
- [~] Implementar pré-condições e pós-condições.
- [~] Implementar sequência de objetivos.
- [~] Implementar objetivos simultâneos.
- [~] Implementar condições alternativas (A ou B).
- [~] Implementar dependências entre objetivos.
- [~] Implementar gatilhos por colisão, proximidade, tempo e estado.
- [~] Implementar eventos de vitória, falha, morte e reinício.
- [~] Implementar validação de objetivos impossíveis ou incompletos.
- [~] Criar painel de inspeção da lógica da fase.
- [~] Permitir testar a lógica sem executar uma população neural.

**Entrega:** editor capaz de descrever fases com múltiplas condições e etapas.

**Estado:** grafo de objetivos, runtime, validação e teste manual sem população neural implementados. O painel atual edita JSON estruturado; editor visual de nós e validação final permanecem pendentes.

## CP-093: limite temporal explícito por episódio (2026-12-04)

- SimulationConfig.max_duration_seconds adiciona limite opcional, positivo e finito de duração simulada, independente do limite de passos.
- EpisodeRunner encerra com timeout/time_limit quando os ticks acumulados atingem a duração configurada; o limite de passos permanece ativo e distinto.
- O evento episode.timeout registra motivo, tempo simulado, limite temporal e limite de passos. O recorder também guarda a configuração temporal.
- Compatibilidade: None mantém o comportamento legado limitado por passos; a duração continua determinística por world.tick * fixed_delta_seconds.
- Foram escritos testes para timeout temporal, continuidade do limite de passos e rejeição de valores inválidos. Não executados conforme instrução atual.
- Próximo: continuar a auditoria da Fase 9 para controle manual, reinício e integridade dos registros de episódio.
## CP-094: persistência da trajetória no registro do episódio (2026-12-04)

- EpisodeRecorder passa a persistir a posição inicial (tick 0) e uma amostra por tick, associadas ao individual_id.
- O JSON do episódio agora contém trajectory, além de eventos, observações, ações, traces e estados inicial/final.
- Coordenadas e identificadores são validados na entrada; o campo é aditivo e mantém compatibilidade de leitura dos registros existentes.
- Teste de regressão escrito para posição inicial e amostra por tick; não executado conforme instrução atual.
- Próximo: concluir a auditoria da Fase 9 e avançar para sensores (Fase 10).
## CP-095: auditoria do ambiente de referência (2026-12-04)

- Confirmados mapas introdutórios simples/alternativos, mapa de exploração e retorno e mapa composto de interações.
- Confirmado carregamento com indivíduo sem cérebro, sessão manual por movimento explícito, controlador aleatório com seed própria e execução headless pelo EpisodeRunner.
- Confirmados limites por passos e duração simulada, resultados de sucesso/falha/timeout, reinício por recriação limpa do runner e registro de eventos, observações, ações, traces, estados e trajetória persistida.
- A interface manual por toque continua na Fase 24; os mapas compostos são referências declarativas, não evidência de aprendizagem do agente.
- Fase 9 implementada no núcleo. Testes/build não executados nesta missão; pendentes para validação final.
- Próximo submódulo: auditoria da Fase 10, sensores e contrato de observação.
## Fase 9: primeiro jogo de referência e ambiente de treinamento

### Objetivo
Construir o primeiro desafio simples e verificável.

- [~] Criar fase de percurso e chegada.
- [~] Configurar o círculo no ponto inicial.
- [~] Configurar chegada em local conhecido pelo editor, mas não entregue como rota ao indivíduo.
- [~] Implementar observações básicas do ambiente.
- [~] Definir ações iniciais possíveis: movimentar, frear ou outras ações mínimas justificadas.
- [~] Definir limites de tempo e passos por episódio.
- [~] Implementar sucesso, falha e morte.
- [~] Implementar reinício de episódio.
- [~] Criar mapas simples alternativos.
- [~] Permitir executar a fase manualmente com controle de teste.
- [~] Permitir executar a fase com um controlador aleatório de referência.
- [~] Registrar trajetórias e eventos.

**Entrega:** primeiro ambiente que pode ser testado antes de conectar o cérebro neural.

**Estado:** mapas de referência, carregamento com indivíduo sem cérebro, controle manual, controlador aleatório, execução headless, limite de passos, reinício e gravação de trajetória/eventos implementados. Execução e validação final permanecem pendentes.

## CP-096: percepção configurável das bordas do mundo (2026-12-04)

- Auditoria confirmou que os raios já percebiam colisores/zonas próximos, mas não as bordas externas do mundo: WorldBounds pertence ao PhysicsSystem e não faz parte do WorldPort.
- Adicionado WorldBoundarySensor opcional com quatro distâncias normalizadas (esquerda, superior, direita, inferior), calculadas com os limites reais da fase injetados pelo PhaseLoader.
- A ativação ocorre pela metadata agent_sensors; a suite padrão permanece com 26 entradas para preservar compatibilidade dos cérebros já existentes.
- Testes de integração e validação do sensor foram escritos, não executados. Visualização Android dos sensores continua no escopo da Fase 24.
- Próximo: auditar normalização, máscara de observação e registro exato das entradas entregues ao cérebro.
## CP-098: auditoria do contrato sensorial e observações (2026-12-04)

- Confirmado contrato Sensor/SensorDescriptor, suite de dimensão estável e rejeição de valores não finitos.
- Suite padrão do círculo: 26 entradas (estado próprio, 8 raios com distância/categoria, contato, vetor de chegada limitado por alcance e proximidade de entidades configuradas).
- Configuração declarativa permite incluir/excluir sensores; WorldBoundarySensor adiciona percepção opcional das quatro bordas sem alterar o vetor legado.
- RaySensor.trace é fonte única da geometria usada pela leitura; GoalVectorSensor e ProximitySensor expõem nearest_target para depuração futura.
- ObservationMask aplica índices visíveis/dropout determinístico por seed/tick/indivíduo; EpisodeRunner registra exatamente o vetor entregue na decisão, após máscara/codec e expansões habilitadas.
- Único item ainda não implementado nesta fase é o overlay visual Android, explicitamente atribuído à Fase 24. Testes/build não executados nesta missão.
- Próximo submódulo: auditoria da Fase 11, cérebro neural autoral e contrato de propagação.
## Fase 10: sensores e interface de percepção

### Objetivo
Definir como o indivíduo percebe o mundo, sem entregar a solução pronta.

- [~] Definir contrato de observação independente do corpo.
- [~] Implementar percepção de limites e colisões próximas.
- [~] Implementar sensores direcionais ou raios de percepção.
- [~] Implementar percepção de obstáculos.
- [~] Implementar percepção de objetivo conforme regras do experimento.
- [~] Implementar percepção de entidades e objetos.
- [~] Definir alcance, ângulo, resolução e ruído dos sensores.
- [~] Normalizar valores de entrada.
- [~] Distinguir informação observável de informação interna do motor.
- [~] Permitir ativar/desativar sensores por configuração do indivíduo.
- [ ] Criar visualização dos sensores no modo de depuração (interface Android, Fase 24).
- [~] Registrar exatamente quais observações foram entregues ao cérebro.

**Entrega:** conjunto de sensores configurável e documentado para o círculo inicial.

**Estado:** suite padrão de 26 valores implementada com estado próprio, raios, contato, chegada e proximidade; dimensões e descriptors estáveis. `RaySensor.trace` é a única fonte da geometria dos raios, usada também por `read`, e `nearest_target` expõe o alvo escolhido, para a futura visualização de depuração. Escrita, sem execução; validação final pendente.

## CP-099: cobertura de ciclo de vida do cérebro neural (2026-12-04)

- Auditoria confirmou MLP feedforward autoral, ativações tanh/relu/sigmoid/linear, inicialização Xavier com seed, traços de propagação, clone, vetor plano de parâmetros, atualização de parâmetros, serialização e inspector.
- FileBrainRepository salva por escrita atômica e restaura rede versionada.
- Criada suíte dedicada para seed determinística, independência de clone, round-trip serializado, persistência em arquivo e inspeção de pesos/biases/ativações.
- Os testes foram escritos, não executados. A estratégia de aprendizagem permanece evolução de parâmetros, implementada na Fase 14; não há backpropagation nem recorrência nesta arquitetura.
- Próximo: auditoria da Fase 12, conexão cérebro-indivíduo e aprendizado individual.
## Fase 11: cérebro neural autoral

### Objetivo
Implementar o mecanismo neural do projeto sem delegar o cérebro a uma biblioteca pronta.

- [~] Definir estrutura inicial da rede.
- [~] Definir entradas e saídas.
- [~] Implementar neurônios.
- [~] Implementar conexões e pesos.
- [~] Implementar funções de ativação.
- [~] Implementar propagação de sinais.
- [x] Implementar estado interno, se necessário. (Decisão inicial: MLP feedforward sem recorrência.)
- [~] Definir como o cérebro converte saídas em ações.
- [~] Escolher e documentar o primeiro mecanismo de aprendizado.
- [~] Implementar o mecanismo matemático escolhido. (evolução de pesos: `ParameterMutation`, Fase 14)
- [~] Implementar atualização dos parâmetros. (`load_flat_parameters` + mutação/reprodução, sem gradiente por decisão registrada)
- [~] Implementar inicialização aleatória controlada.
- [~] Implementar cópia, serialização e restauração da rede.
- [~] Criar inspeção de neurônios, conexões, pesos e ativações.
- [~] Criar experimentos pequenos para validar cálculos. (`tests/test_neural_reference_calculations.py`, cálculos manuais; não executado)
- [~] Comparar resultados com cálculos de referência independentes. (referência matricial independente nos mesmos testes; não executado)
- [~] Documentar limitações da primeira arquitetura.

**Entrega:** cérebro próprio que recebe observações e produz ações, com parâmetros persistíveis.

**Estado:** MLP autoral, propagação, ativações, Xavier, cópia, persistência e inspeção implementados. A atualização evolutiva dos parâmetros é feita por `ParameterMutation`/reprodução (Fase 14). Foram escritos experimentos numéricos com resultados calculados à mão e comparação com referência independente (`tests/test_neural_reference_calculations.py`), ainda não executados; validação final pendente.

## CP-100: auditoria da Fase 12 (2026-12-04)

- Auditoria confirmou o ciclo observar/decidir/agir/consequência, gravação de experiência, score e métricas separados, snapshots individuais e persistência do cérebro.
- Identificados produtores automáticos de descoberta para célula nova, item, porta, entidade, objetivo e solução da fase.
- `report_wrong_path()` não possui chamadores identificados; colisões não são promovidas a erro semântico.
- `EpisodeComparison` existe, mas o fluxo do laboratório para selecionar e apresentar comparação antes/depois ainda não está integrado. Visualização individual pertence à Fase 24.
- Nenhum teste, build, benchmark ou experimento executado. Auditoria: [AUDIT_PHASE12_INDIVIDUAL_LEARNING_2026-12-04.md](audits/AUDIT_PHASE12_INDIVIDUAL_LEARNING_2026-12-04.md).
- Próximo: auditoria da Fase 13, população e execução paralela.

## Fase 12: indivíduo neural e aprendizado individual

### Objetivo
Conectar um cérebro a um corpo e permitir que um indivíduo aprenda por experiência.

- [~] Implementar ciclo observar, decidir, agir e receber consequência.
- [~] Conectar observações dos sensores às entradas neurais.
- [~] Conectar saídas neurais às ações do indivíduo.
- [~] Implementar episódio individual.
- [~] Registrar estado inicial e final.
- [~] Registrar ações, observações, colisões e resultados.
- [~] Implementar recompensa e pontuação inicial definidas.
- [~] Distinguir descoberta nova, reutilização, erro e morte.
- [~] Separar pontuação de descoberta das métricas de conclusão e eficiência.
- [~] Medir sucesso, tempo, passos, erros e mortes.
- [~] Permitir repetir episódios com a mesma fase e semente.
- [~] Comparar o indivíduo antes e depois do aprendizado.
- [~] Salvar e carregar o estado do indivíduo.
- [ ] Criar visualização de uma execução individual (interface Android, Fase 24).

**Entrega:** um círculo com cérebro próprio aprende e seus resultados podem ser analisados.

**Estado:** núcleo implementado: ciclo neural, episódios, observações/ações, recompensas incrementais, métricas independentes, experiência por transição, traces e snapshots/restauração. O episódio produz descobertas para novas células, coleta de itens, abertura de portas, ativação de entidades, conclusão de objetivos e solução da fase; a classificação contextual é delegada à memória. `report_wrong_path()` existe, mas a auditoria CP-100 não encontrou chamadores; erros continuam exigindo produtor semântico explícito, sem inferência por colisão. `EpisodeComparison` compara score, conclusão, passos e distância, porém falta o fluxo de seleção/apresentação no laboratório. A visualização individual permanece na Fase 24. Fase parcial até integração do laboratório e validação final.

## CP-101: auditoria da Fase 13 e população padrão A→B (2026-12-04)

- Auditoria confirmou fábrica, IDs/seeds distintos, mundos e cérebros isolados, runner lockstep, lote headless, threads opcionais, execução cooperativa em duas fases, estados e limites de recursos.
- Corrigida divergência: o executor A→B usava 5 indivíduos por padrão embora a referência da fábrica e do Roadmap seja 10. Agora o padrão e a ajuda da CLI indicam 10; tamanho explícito continua permitido.
- Visualização simultânea e acompanhamento visual pertencem à Fase 24. Threads não são declaradas mais rápidas sem benchmark.
- Nenhum teste, build, benchmark ou experimento executado. Auditoria: [AUDIT_PHASE13_POPULATION_2026-12-04.md](audits/AUDIT_PHASE13_POPULATION_2026-12-04.md).
- Próximo: auditoria da Fase 14, avaliação, seleção e evolução.

## Fase 13: população e execução paralela

### Objetivo
Fazer vários indivíduos enfrentarem o mesmo desafio sob condições comparáveis.

- [~] Implementar população configurável.
- [~] Começar com população de referência de 10 indivíduos.
- [~] Criar cérebro independente para cada indivíduo.
- [~] Definir sementes e condições comparáveis entre indivíduos.
- [ ] Executar indivíduos simultaneamente na visualização (interface Android, Fase 24).
- [~] Permitir executar simulações em lote sem renderização.
- [~] Implementar isolamento de estado entre indivíduos.
- [~] Registrar identidade, linhagem e histórico individual.
- [~] Exibir indivíduos ativos, concluídos, mortos e eliminados.
- [~] Permitir acompanhar um indivíduo selecionado.
- [~] Implementar limites de recursos e encerramento seguro de episódios.

**Entrega:** população observável, configurável e executável em lote.

**Estado:** fábrica de população com dez indivíduos por padrão, cérebros independentes e seeds determinísticas; mundos/episódios isolados; runner lockstep, lote headless e opção de threads; identidade, geração, pais e histórico. CP-101 alinhou também o executor A→B para iniciar com dez indivíduos ativos por padrão. A eliminação já possui estado de domínio, mas o mecanismo de seleção pertence à Fase 14. Checkpoints de gerações pertencem à Fase 14; visualização simultânea/seleção visual ficam na Fase 24. Validação final permanece pendente.

## CP-102: auditoria da Fase 14 e correções de avaliação/checkpoint (2026-12-04)

- Confirmados ranking, seleção, elitismo, mutação de parâmetros/topologia, diversidade, estagnação, genealogia, relatórios e checkpoints atômicos com SHA-256.
- Corrigida a sobrescrita de execuções repetidas da mesma fase em `evaluate_generalization`; agora todas as repetições entram na taxa de sucesso e na média, com contagens explícitas por fase.
- Corrigido o checkpoint para persistir `SimulationConfig.max_duration_seconds`; arquivos antigos sem o campo permanecem compatíveis.
- Removida chave duplicada `hard_memory_limit_bytes` dos metadados do coordenador.
- Testes de regressão adicionados, não executados. Nenhum build, benchmark ou experimento executado.
- Auditoria: [AUDIT_PHASE14_EVOLUTION_2026-12-04.md](audits/AUDIT_PHASE14_EVOLUTION_2026-12-04.md).
- Próximo: auditoria da Fase 15, memória individual e memória coletiva.

## Fase 14: avaliação, seleção e evolução

### Objetivo
Criar o ciclo de gerações e permitir que a população evolua.

- [~] Definir métricas de avaliação.
- [~] Preservar pontuação de descobertas conforme regra definida.
- [~] Medir conclusão, eficiência, sobrevivência e generalização separadamente.
- [~] Definir critério de aptidão sem apagar descobertas de indivíduos mal pontuados.
- [~] Implementar seleção de progenitores.
- [~] Implementar preservação de elites, se aprovada.
- [~] Implementar mutação de parâmetros.
- [~] Definir se haverá cruzamento de parâmetros e em que condições.
- [~] Implementar geração seguinte.
- [~] Preservar diversidade populacional.
- [~] Detectar estagnação.
- [~] Registrar árvore genealógica.
- [~] Salvar checkpoints de gerações.
- [~] Permitir retomar uma simulação.
- [~] Comparar desempenho entre gerações.
- [~] Criar relatórios de evolução.

**Entrega:** ciclo completo de gerações com seleção, reprodução, mutação e histórico.

**Estado:** avaliação/ranking, métricas separadas, seleção, elitismo configurável, mutação determinística, reprodução, diversidade, detecção de estagnação, genealogia, relatórios e checkpoints estão escritos e conectados pelo `EvolutionCoordinator`. A reprodução usa seleção farthest-first para formar um conjunto de até quatro progenitores geneticamente diversos entre os sobreviventes. O cruzamento foi deliberadamente desativado na primeira versão e essa configuração é registrada. CP-102 corrigiu a agregação de múltiplas execuções por fase na análise de generalização e a persistência de `max_duration_seconds` nos checkpoints; checkpoints antigos continuam usando `None`. Checkpoints são gravados antes da execução e na fronteira da próxima geração; restauram população, linhagem, histórico, estagnação e parâmetros de seleção, mutação e diversidade. Validação final e evidência comportamental permanecem pendentes.

## CP-103: auditoria da Fase 15 e integridade da memória (2026-12-04)

- Confirmados bancos episódicos privados, herança por referência, snapshot do pai vivo, consolidação idempotente, recuperação após interrupção, validação contextual por duas fontes, +2 à primeira evidência e filtragem de conteúdo privado nas consultas.
- Corrigida importação que aceitava status `validated` sem duas fontes independentes ou sem state/action/consequence próprios.
- Corrigido merge de candidatos de bancos distintos: após importar evidências, o estado é recalculado, com validação e reivindicação única de +2 para a primeira evidência.
- Corrigida promoção de candidato com payload inicial incompleto: payload passa a usar a primeira evidência independente completa.
- Documentada a arquitetura 2+X e o banco auxiliar isolado por experimento; chat mantém TTL de duas rodadas, leitura contínua e arquivamento antes da expiração.
- Testes de regressão adicionados, não executados. Nenhum build, benchmark ou experimento executado.
- Auditoria: [AUDIT_PHASE15_MEMORY_2026-12-04.md](audits/AUDIT_PHASE15_MEMORY_2026-12-04.md).
- Próximo: auditoria da Fase 16, curriculum e generalização.

## Fase 15: memória individual e memória coletiva

### Objetivo
Garantir que conhecimento útil não desapareça com o indivíduo que o descobriu.

- [~] Definir diferença entre memória episódica individual e conhecimento coletivo.
- [~] Definir estrutura de uma descoberta: contexto, estado, ação, consequência e validade.
- [~] Definir como identificar novidade e duplicatas.
- [~] Definir critérios de utilidade e validação.
- [~] Registrar descoberta mesmo se o autor tiver pontuação negativa.
- [~] Registrar descoberta mesmo se o autor morrer ou for eliminado.
- [~] Preservar origem, geração e episódio da descoberta.
- [~] Implementar banco persistente.
- [~] Implementar busca por contexto.
- [~] Implementar mecanismo de consulta da memória coletiva.
- [~] Definir quando o conhecimento fica disponível: durante a geração ou entre gerações.
- [~] Definir se o compartilhamento será de fatos, experiências, rotas ou parâmetros neurais.
- [~] Registrar confiança, validações e refutações sem apagar o histórico.
- [~] Evitar que uma descoberta válida em um mapa seja aplicada cegamente em outro.
- [~] Permitir inspeção manual do acervo coletivo.
- [~] Criar exportação e importação do conhecimento.

**Entrega:** biblioteca de descobertas persistente, contextual e independente da vida dos indivíduos.

**Estado:** memória episódica individual em SQLite, memória coletiva contextual em SQLite, evidências com origem/geração/episódio/tick, deduplicação por fase/revisão/contexto, estados de validação/refutação/disputa, busca contextual e importação/exportação JSON estão implementados. CP-103 endureceu a importação: status `validated` exige duas fontes distintas e evidência própria completa; a importação de dois candidatos agora combina evidências, recalcula a validação e cria uma única recompensa para a primeira evidência. A promoção também reconstrói payload incompleto a partir da primeira evidência independente. `EpisodeRunner` pode consultar o histórico episódico do próprio indivíduo, delegar a classificação à memória coletiva, despachar eventos explícitos sem perder pontuação e consultar apenas fatos validados no mesmo contexto; `EvolutionCoordinator` integra a classificação e persiste cada episódio imediatamente ao seu término, sem aguardar o restante da população. Conclusões de objetivos e da fase, coletas bem-sucedidas (`item.collected`), abertura de portas (`door.opened`) e ativação de entidades (`entity.activated`) pelo agente já são produtores automáticos de descobertas; cada interação registra estado, ação e consequência e passa pela classificação contextual da memória coletiva. Outros produtores semânticos ainda precisam ser ligados às entidades/regras do mundo. A consulta coletiva é somente de fatos e evidências contextualizados: `query_for_agent()` filtra estados/observações brutas, ações, vetores, coordenadas, posições, direções e rotas antes de entregar o conteúdo ao agente. O replay de ações coletivas foi desativado; a memória coletiva não escolhe nem executa comandos em nome do cérebro. O replay episódico, quando habilitado, consulta exclusivamente episódios do próprio indivíduo, mesmo ao restaurar configurações antigas que marcavam memória episódica como compartilhada. Transições próprias só podem ser reutilizadas quando vierem de episódios bem-sucedidos, com recompensa não negativa e contexto idêntico; tentativas malsucedidas continuam preservadas, mas não são reproduzidas. Quando a validação ocorre depois da seleção, o histórico é corrigido, mas a seleção passada não é refeita. A validação semântica continua explícita no produtor/revisor, não inferida pelo banco. Descobertas novas já validadas recebem +2; candidatos promovidos tardiamente geram reivindicação idempotente atribuída à primeira evidência, aplicada antes da avaliação/seleção quando ainda na geração. Após a seleção, o histórico é ajustado sem refazer a seleção passada. O Observatório espacial também pode ler o banco episódico `individual_episodes` em modo somente leitura e exibir cada vida com filtros por indivíduo/geração/episódio e linha do tempo completa de observações, ações, eventos, traces neurais, métricas, resultado e estados inicial/final. O registro original é persistido no término de cada episódio pelo `EpisodeMemoryRepository`; o HTML não injeta esse histórico nos agentes. A implementação e a cobertura de regressão foram escritas, mas os testes permanecem reservados à validação final. Validação final permanece pendente.

## CP-104: auditoria da Fase 16 e correções de curriculum (2026-12-04)

- Corrigida a perda de `skills`, `cohort` e metadados de transferência ao gerar variantes: a proveniência agora é mesclada.
- Corrigida a retenção: a agenda distingue demonstrador e descendente avaliado, usa o grafo completo de genealogia, associa apenas habilidades vencidas ao descendente correto e evita repetir uma demonstração já avaliada.
- Corrigido o checkpoint curricular final para persistir scheduler, ledger, retenção, transferência, coortes e fase efetiva após a última geração.
- Corrigido o split para rejeitar um mesmo `phase_id` ligado a fontes diferentes e duplicatas de fase/revisão.
- Flags serializadas de retenção/transferência agora exigem booleanos reais; identidade e geração são validadas.
- Testes de regressão adicionados, não executados. Nenhum build, benchmark ou experimento executado.
- Auditoria: [AUDIT_PHASE16_CURRICULUM_2026-12-04.md](audits/AUDIT_PHASE16_CURRICULUM_2026-12-04.md).
- Próximo: auditoria da Fase 17, desafios avançados e interações.

## Fase 16: curriculum e generalização

### Objetivo
Ensinar habilidades progressivamente sem transformar o sistema em memorizador de um único mapa.

- [~] Criar variações determinísticas de posição da chegada.
- [~] Criar variações determinísticas da geometria de obstáculos e elementos do mapa.
- [~] Introduzir variações de corredor por reposicionamento determinístico de obstáculos.
- [~] Gerar layouts inéditos de avaliação por reorganização determinística de obstáculos, preservando corredor direto livre.
- [~] Implementar scheduler de progressão gradual por taxa de sucesso em janela, com avanço/regressão configuráveis e estado serializável.
- [~] Integrar scheduler ao orquestrador evolutivo, trocando fases entre gerações e preservando os cérebros.
- [~] Reintroduzir fases antigas após novos aprendizados por agenda de retenção determinística.
- [~] Medir retenção de habilidades por objetivos explícitos após intervalo configurável.
- [~] Medir transferência entre fases usando evidência-fonte e objetivos-alvo explícitos.
- [~] Detectar dependência excessiva de mapas decorados comparando coortes de treino, avaliação e mapas inéditos.
- [~] Criar conjuntos separados de treino e avaliação, agrupando variantes pela fase-fonte para evitar vazamento.
- [~] Registrar quais habilidades foram demonstradas e em quais condições, usando objetivos explicitamente associados a cada habilidade.

**Estado:** `PhaseVariationGenerator`, `AlternativeRouteGenerator`, `NovelPhaseGenerator`, `PhaseDatasetSplitter` e `DifficultyScheduler` possuem implementação. `CurriculumTrainingOrchestrator` conecta o scheduler ao ciclo evolutivo: agrega sucesso por geração, solicita a próxima fase ao provedor, recria episódios e preserva os parâmetros neurais entre fases; estado, ledger de habilidades, retenção, transferência e coortes acompanham os metadados e checkpoints, inclusive no encerramento final. CP-104 preserva metadados de habilidades/coortes nas variações, atribui retenção aos descendentes atuais do demonstrador por meio da genealogia, evita cruzar habilidades entre membros, corrige o checkpoint curricular final e rejeita identidades duplicadas/inconsistentes no split. A configuração/curadoria dos metadados ainda depende das fases fornecidas; navegabilidade física e eficácia empírica permanecem sem validação.

**Entrega:** agentes que demonstram aprendizado transferível em mapas variados.

## CP-105: auditoria da Fase 17 e contrato de armadilha temporizada (2026-12-04)

- Confirmados loader/runtime de armadilhas, saúde, inventário, chaves/portas, teletransportadores, rotas, inimigos, CarrySystem, regras e grafo de objetivos.
- Confirmado contrato documentado: armadilhas de contato/proximidade rearmam após a zona esvaziar; armadilhas temporizadas são de disparo único nesta versão. Teste de regressão adicionado para impedir mudança acidental dessa semântica.
- Lacunas preservadas: interações manuais ainda dependem de regras; perseguição sem oclusão; patrulha/guarda cinemáticas; sem combate; mapas compostos e navegação ainda não executados.
- Nenhum teste, build, benchmark ou experimento executado. Auditoria: [AUDIT_PHASE17_ADVANCED_CHALLENGES_2026-12-04.md](audits/AUDIT_PHASE17_ADVANCED_CHALLENGES_2026-12-04.md).
- Próximo: auditoria da Fase 18, editor avançado e experiência de criação.

## Fase 17: desafios avançados e interações

### Objetivo
Expandir a linguagem de desafios do editor e as capacidades exigidas do indivíduo.

- [~] Adicionar armadilhas com regras de contato, proximidade e temporização, dano e vida do indivíduo.
- [~] Adicionar obstáculos móveis com patrulha por rota.
- [~] Adicionar caminhos cíclicos que retornam ao primeiro ponto da rota.
- [~] Adicionar teletransportes seguros e perigosos, com cooldown e rearmamento.
- [~] Adicionar inimigos com patrulha e perseguição.
- [~] Adicionar inimigos com estados de cenário, guarda e objetivos.
- [~] Implementar interação com itens e inventário de chaves.
- [~] Implementar pegar, carregar, soltar e arrastar objetos por CarrySystem e regras.
- [~] Implementar empurrar objetos móveis com limite de impulso e proximidade.
- [~] Implementar portas condicionais ligadas a chaves e inventário.
- [~] Implementar enigmas simples com chave/porta e regras.
- [~] Implementar enigmas compostos com ObjectiveGraph, grupos e dependências.
- [~] Implementar neutralização de inimigos por regras de cenário.
- [~] Implementar transporte de objetos com soltura automática ao atingir destino.
- [~] Criar cenários de referência com objetivos distantes que exigem exploração e retorno.
- [~] Criar desafios com múltiplas etapas e dependências por grafo de objetivos.
- [ ] Verificar que habilidades antigas continuam funcionando em fases combinadas na validação final.

**Estado:** CP-105 auditou o runtime e confirmou saúde/inventário persistíveis; armadilhas contact/proximity/timed (as temporizadas são deliberadamente de disparo único nesta versão); teletransportadores seguros/perigosos com cooldown/rearmamento; rotas cíclicas; inimigos patrol/pursue/guard; caixas carregáveis/empurráveis; regras de pickup/drop/push/neutralize; portas condicionais por chave; e ObjectiveGraph com dependências, grupos e detecção de ciclos. Foi adicionado teste de contrato para o ciclo de vida das armadilhas temporizadas, ainda não executado. Limites: interações manuais dependem de regras/coleta automática, perseguição não tem oclusão por paredes, patrulha/guarda são cinemáticas e não há sistema de combate. Mapas de referência para exploração/retorno e enigma composto existem, mas não foram executados; a validação combinada de habilidades antigas e navegabilidade física permanece pendente. Auditoria: [AUDIT_PHASE17_ADVANCED_CHALLENGES_2026-12-04.md](audits/AUDIT_PHASE17_ADVANCED_CHALLENGES_2026-12-04.md).

**Entrega:** biblioteca de desafios que exige navegação, exploração, interação e planejamento.

## CP-106: hierarquia de entidades no editor Android (2026-12-04)

- Adicionada lista horizontal de blocos/entidades com seleção direta.
- Selecionar um item sincroniza seleção do canvas e carrega as propriedades do bloco no inspetor; itens ocultos/bloqueados permanecem indisponíveis.
- Adicionado contrato em `tests/test_android_ui_contract.py`, ainda não executado. Nenhum build ou validação em aparelho.
- Próximo: alinhamento/distribuição e operações de grupo.

## CP-107: alinhamento e distribuição de blocos (2026-12-04)

- `EditorDraft` agora alinha por esquerda/centro X/direita/topo/centro Y/base e distribui uniformemente na horizontal/vertical.
- As operações usam bounds físicos incluindo rotação e offsets; recusam colisões, saída da grade e cobertura de A/B sem alterar o rascunho.
- UI mostra os comandos em seleção múltipla; distribuição exige três ou mais itens.
- Corrigido argumento nomeado duplicado `targetEntityId` na atualização do bloco.
- Testes JUnit e contratos Python adicionados, não executados. Nenhum build ou teste físico.
- Auditoria: [AUDIT_PHASE18_ALIGNMENT_DISTRIBUTION_2026-12-04.md](audits/AUDIT_PHASE18_ALIGNMENT_DISTRIBUTION_2026-12-04.md).
- Próximo: grupos persistentes e prefabs/modelos reutilizáveis.

## CP-108/109: grupos persistentes e rotação de grupos (2026-12-04)

- Adicionado `group_id` opcional a `GridBlock`; Android e `grid_phase.py` preservam a identidade no rascunho canônico e em `PhaseEntity.group_id`.
- Agrupar/desagrupar e seleção de grupo como unidade; duplicação de grupos cria IDs novos sem fundir cópias ao original.
- Rotação em grupo de 90° ao redor do centro comum, com validação de colisões, limites, camadas e A/B.
- Testes JUnit/Python e contratos adicionados, não executados. Nenhum build/teste físico.
- Auditoria: [AUDIT_PHASE18_GROUPS_2026-12-04.md](audits/AUDIT_PHASE18_GROUPS_2026-12-04.md).
- Próximo: biblioteca de prefabs/modelos reutilizáveis.

## CP-110: biblioteca de prefabs reutilizáveis (2026-12-04)

- Criado `FilePrefabRepository` em `prefabs/` com schema 1 e IDs seguros; operações `prefabs.list/get/save/delete` expostas pelo `CoreService`.
- Android permite salvar seleção, listar modelos, inserir por toque na âncora e excluir com confirmação.
- Geometria validada pelo serviço; grupos e pares de teletransportadores recebem IDs independentes ao inserir. Vínculos externos/incompletos são recusados.
- Backup e NLGBundle já incluem `prefabs/`.
- Testes Python/JUnit e contrato Android adicionados, não executados; sem build ou validação em aparelho.
- Auditoria: [AUDIT_PHASE18_PREFABS_2026-12-04.md](audits/AUDIT_PHASE18_PREFABS_2026-12-04.md).
- Próximo: desenho dedicado de caminhos/paredes e edição visual de sensores/áreas de percepção.

## CP-111: desenho contínuo de caminhos (2026-12-04)

- `EditorDraft.addPathSegment()` cria segmento entre centros de células, com ângulo, comprimento e offsets calculados; suporta diagonais.
- Ferramenta Caminho: toque cria segmento curto, arraste desenha entre células; espessura configurável. Ferramenta Parede já cria retângulos por arraste.
- Validação de camada, espessura, limites físicos, A/B e colisões.
- Testes JUnit e contrato Python adicionados, não executados. Sem build.
- Auditoria: [AUDIT_PHASE18_PATH_DRAWING_2026-12-04.md](audits/AUDIT_PHASE18_PATH_DRAWING_2026-12-04.md).
- Próximo: edição visual de rotas de patrulha.

## CP-112: edição visual de rotas de patrulha (2026-12-04)

- Adicionado modo contextual para obstáculo móvel/inimigo: pontos por toque, prévia em tempo real, desfazer último, limpar, cancelar e aplicar.
- O commit da rota passa por `EditorDraft.updateBlock()` e mantém validação de pontos distintos/limites.
- Testes JUnit e contrato Python adicionados, não executados. Sem build.
- Auditoria: [AUDIT_PHASE18_ROUTE_EDITOR_2026-12-04.md](audits/AUDIT_PHASE18_ROUTE_EDITOR_2026-12-04.md).
- Próximo: edição visual de sensores e áreas de percepção.

## CP-113: edição visual de sensores e percepção (2026-12-04)

- Inimigos oferecem modo Sensor visual: raio de detecção e cone FOV são desenhados no canvas.
- Arraste ajusta raio ou ângulo; aplicar salva `detection_range`/`fov_degrees`, cancelar descarta a prévia.
- Testes JUnit e contrato Python adicionados, não executados. Sem build.
- Auditoria: [AUDIT_PHASE18_SENSOR_EDITOR_2026-12-04.md](audits/AUDIT_PHASE18_SENSOR_EDITOR_2026-12-04.md).
- Próximo: editor visual de gatilhos e conexões entre eventos.

## CP-114: gatilhos visuais e conexões entre eventos (2026-12-04)

- Adicionados modelos e round-trip de regras no `EditorDraft`; inspetor permite criar/editar/remover regras por entidade.
- Condições: proximidade, posse de item e evento recebido. Ações: estado, emissão de evento, porta, ativação, coleta, soltar, empurrar e neutralizar.
- `grid_phase.py` propaga regras para todos os tipos de entidade. Canvas desenha conexões tracejadas entre eventos emitidos e recebidos, respeitando origem explícita.
- Testes JUnit/Python e contrato adicionados, não executados. Sem build.
- Limites: ação principal editável; ações adicionais são preservadas; grafo não é arrastável e não há análise de ciclos. Auditoria: [AUDIT_PHASE18_EVENT_RULE_EDITOR_2026-12-04.md](audits/AUDIT_PHASE18_EVENT_RULE_EDITOR_2026-12-04.md).
- Próximo: ferramenta de teste da fase dentro do editor, com pausa, reinício e inspeção.

## CP-115: playtest manual dentro do editor (2026-12-04)

- `phases.test.start/move/step/restart/inspect/stop` criam e controlam sessão temporária a partir do rascunho atual.
- Núcleo usa PhaseLoader, ManualPhaseSession, física, cenário e objetivos.
- Android mostra grade/entidades, executar/pausar, +1 tick, reiniciar, D-pad discreto, inspeção de componentes/colisores e objetivos.
- Testes Python de API e contrato Android adicionados, não executados. Sem build.
- Limites: sessão volátil, sem joystick contínuo e sem edição de componentes durante runtime. Auditoria: [AUDIT_PHASE18_PLAYTEST_2026-12-04.md](audits/AUDIT_PHASE18_PLAYTEST_2026-12-04.md).
- Próximo: hierarquia em árvore, reorganização de camadas e referências após exclusão.

## CP-116: hierarquia, camadas e referências (2026-12-04)

- Lista de entidades agora é árvore expansível por grupo, com seleção de grupo em unidade.
- Camadas podem subir/descer; excluir camada move blocos para Principal e exige confirmação. Principal protegida.
- Excluir blocos remapeia referências válidas e marca alvos removidos com sentinelas; a hierarquia exibe alertas, incluindo pares de teletransportadores incompletos.
- Testes JUnit e contrato Python adicionados, não executados. Sem build.
- Limites: sem subgrupos aninhados e sem escolha de camada de destino. Auditoria: [AUDIT_PHASE18_HIERARCHY_LAYERS_2026-12-04.md](audits/AUDIT_PHASE18_HIERARCHY_LAYERS_2026-12-04.md).
- Próximo: ajuda contextual, documentação navegável e revisão final da Fase 18.

## Fase 18: editor avançado e experiência de criação

### Objetivo
Transformar o editor em uma ferramenta completa para construir, testar e organizar cenários.

- [~] Criar hierarquia/lista de entidades da fase (CP-106: lista sincronizada; CP-116: árvore expansível por grupos com seleção em unidade; subgrupos aninhados ainda pendentes).
- [~] Criar painel de camadas (camada ativa, visibilidade, bloqueio, criação, reordenação e exclusão com migração de blocos para Principal; escolha de destino e painel dedicado ainda pendentes).
- [~] Criar painel de propriedades contextual (inspetor por tipo de bloco existente; cobertura do catálogo completo e edição contextual avançada ainda pendentes).
- [~] Criar ferramenta de seleção, alinhamento e distribuição (CP-106/107: hierarquia selecionável, alinhamento por seis âncoras físicas e distribuição horizontal/vertical com validação de colisão/limites).
- [~] Criar grupos e prefabs/modelos reutilizáveis (CP-108/109: grupos persistentes por `group_id`, seleção em unidade, agrupar/desagrupar, duplicação com identidade independente e rotação; CP-110: biblioteca de prefabs do projeto com salvar/inserir/excluir).
- [~] Criar duplicação e rotação de grupos (CP-108/109: duplicação preserva composição com novos IDs de grupo; rotação em torno do centro comum com validação geométrica).
- [~] Criar ferramentas de desenho de caminhos e paredes (CP-111: segmento reto contínuo horizontal/vertical/diagonal por arraste, espessura configurável; paredes já aceitam retângulo por arraste).
- [~] Criar edição de rotas de patrulha visualmente (CP-112: adicionar pontos por toque, prévia no canvas, desfazer/limpar/cancelar/aplicar; arrastar/reordenar pontos e validação física pendentes).
- [~] Criar edição de sensores e áreas de percepção de entidades (CP-113: raio de detecção e cone FOV de inimigos com prévia/ajuste por arraste; outras entidades e oclusão ainda pendentes).
- [~] Criar edição visual de gatilhos e conexões entre eventos (CP-114: condições proximity/has_item/event, ações de cenário e conexões tracejadas por evento no canvas; grafo arrastável/ciclo ainda pendente).
- [~] Criar ferramenta de teste da fase dentro do editor (CP-115: sessão temporária baseada no rascunho atual).
- [~] Permitir pausar, reiniciar e inspecionar entidades durante o teste (CP-115: play/pause, +1 tick, reinício, controle discreto e inspeção de componentes/colisores).
- [~] Exibir erros de configuração e referências quebradas.
- [~] Criar templates de fases.
- [~] Criar miniaturas e metadados das fases.
- [~] Criar organização por projetos, pastas e categorias.
- [~] Criar importação/exportação de fases.
- [~] Criar compatibilidade entre versões do formato de fase por registry de migrações.
- [ ] Criar documentação e ajuda contextual do editor.

**Estado:** CP-106 adicionou a hierarquia/lista plana de blocos, sincronizada com canvas e inspetor. CP-107 adicionou alinhamento por seis âncoras físicas e distribuição horizontal/vertical. CP-108/109 adicionaram grupos persistentes, seleção como unidade, agrupar/desagrupar, duplicação com IDs independentes e rotação de grupo. CP-110 adicionou biblioteca de prefabs de projeto com persistência em `prefabs/`, API de listar/obter/salvar/excluir e fluxo Android de salvar seleção/inserir por toque/excluir com confirmação. CP-111 adicionou desenho de caminhos retos contínuos por arraste, incluindo diagonais e espessura configurável; paredes já são desenhadas como retângulos por arraste. CP-112 adicionou edição visual de rotas de patrulha com pontos por toque e prévia no canvas. CP-113 adicionou edição visual do raio de detecção e cone FOV dos inimigos, com ajuste por arraste e prévia em tempo real. CP-114 adicionou construtor visual de regras (proximity/has_item/event e ações de cenário) e conexões tracejadas entre emissores/receptores no canvas. CP-115 adicionou playtest manual temporário a partir do rascunho, com execução/pausa, avanço de tick, reinício, deslocamento discreto e inspeção de entidades/objetivos. CP-116 adicionou árvore expansível por grupos, reordenação/exclusão de camadas e remapeamento/alerta de referências quebradas após exclusão de entidades. Testes JUnit/Python e contratos foram adicionados, não executados. Ainda faltam subgrupos aninhados, sensores de outras entidades/oclusão, grafo de eventos arrastável e análise de ciclos, joystick contínuo/inspeção editável em runtime e ajuda contextual. Auditorias: [AUDIT_PHASE18_EDITOR_2026-12-04.md](audits/AUDIT_PHASE18_EDITOR_2026-12-04.md), [AUDIT_PHASE18_ALIGNMENT_DISTRIBUTION_2026-12-04.md](audits/AUDIT_PHASE18_ALIGNMENT_DISTRIBUTION_2026-12-04.md), [AUDIT_PHASE18_GROUPS_2026-12-04.md](audits/AUDIT_PHASE18_GROUPS_2026-12-04.md) e [AUDIT_PHASE18_PREFABS_2026-12-04.md](audits/AUDIT_PHASE18_PREFABS_2026-12-04.md) e [AUDIT_PHASE18_PATH_DRAWING_2026-12-04.md](audits/AUDIT_PHASE18_PATH_DRAWING_2026-12-04.md) e [AUDIT_PHASE18_ROUTE_EDITOR_2026-12-04.md](audits/AUDIT_PHASE18_ROUTE_EDITOR_2026-12-04.md) e [AUDIT_PHASE18_SENSOR_EDITOR_2026-12-04.md](audits/AUDIT_PHASE18_SENSOR_EDITOR_2026-12-04.md) e [AUDIT_PHASE18_EVENT_RULE_EDITOR_2026-12-04.md](audits/AUDIT_PHASE18_EVENT_RULE_EDITOR_2026-12-04.md) e [AUDIT_PHASE18_PLAYTEST_2026-12-04.md](audits/AUDIT_PHASE18_PLAYTEST_2026-12-04.md) e [AUDIT_PHASE18_HIERARCHY_LAYERS_2026-12-04.md](audits/AUDIT_PHASE18_HIERARCHY_LAYERS_2026-12-04.md). Validação Android permanece pendente.

**Entrega:** editor completo o suficiente para criar e manter uma biblioteca de fases sem programação.

## Fase 19: laboratório, métricas e observabilidade

### Objetivo
Tornar o aprendizado compreensível, comparável, reproduzível e auditável.

- [~] Criar painel geral de experimentos.
- [~] Mostrar geração e população atual.
- [~] Mostrar score e métricas por indivíduo.
- [~] Mostrar taxa de conclusão.
- [~] Mostrar tempo e quantidade de ações.
- [~] Mostrar erros, colisões e mortes.
- [~] Mostrar descobertas novas e reutilizadas.
- [~] Mostrar trajetórias percorridas.
- [ ] Mostrar sensores e observações.
- [ ] Mostrar entradas, saídas e ativações neurais.
- [ ] Mostrar pesos e mudanças entre gerações.
- [ ] Mostrar memória coletiva e origem das descobertas.
- [ ] Permitir comparar experimentos com configurações diferentes.
- [ ] Criar gráficos históricos de evolução.
- [ ] Permitir exportar relatórios e dados brutos.
- [ ] Permitir reproduzir episódios por seed e revisão exata da fase.
- [ ] Registrar parâmetros, versão do código e versão do conhecimento.

**Estado:** criado o pacote `lab` com repositório de experimentos, metadata reprodutível, gravação por geração, métricas individuais, trajetórias, registros brutos, traces neurais por tick, snapshots de pesos, deltas entre descendentes/progenitores, snapshots da memória coletiva, comparação, séries históricas, exportação JSON/CSV e replay por ações/seed/fingerprint da fase. O painel do laboratório será feito na interface Android (Fase 24). Os módulos estão escritos e integrados ao coordenador, mas não foram executados; todos os itens seguem parciais até a validação final.

**Entrega:** laboratório que explica o comportamento e a evolução da rede neural.

## Fase 20: novos corpos, sensores e capacidades

### Objetivo
Comprovar que a arquitetura modular permite trocar o corpo sem reconstruir os sistemas centrais.

- [~] Definir contrato descritivo de perfil corporal (BodyProfile) e assinatura sensório-motora.
- [~] Criar segundo corpo experimental retangular (RectangleVisual + RectangleCollider).
- [~] Criar colisor correspondente e integrá-lo à física com colisões retângulo-retângulo, retângulo-círculo e limites do mundo.
- [~] Definir ação específica por corpo: direção XY para círculo e direção diferencial (rodas esquerda/direita) para retângulo.
- [~] Definir sensores disponíveis por corpo; o retângulo inclui sensor de dimensões e suite própria de raios.
- [~] Definir como a rede recebe observações por vetores de dimensão declarada e estável.
- [~] Adaptar a topologia neural às dimensões de entrada/saída declaradas pelo indivíduo e registrar a interface no perfil da população.
- [~] Criar testes de compatibilidade entre corpo, colisor, sensores, cérebro, snapshots e física (escritos, ainda não executados).
- [~] Avaliação de robôs/humanoides/animais explicitamente adiada até que a validação final comprove estabilidade dos fundamentos; não ampliar os formatos durante a Fase 20.
- [~] Registrar evidências com perfil corporal de origem e avaliar compatibilidade de habilidades entre corpos por SkillTransferRegistry (sem copiar pesos automaticamente).

**Estado:** primeira integração retangular escrita: factory de corpo, perfil, ação diferencial, sensor de dimensões, seleção por metadata de fase, adaptação automática da entrada da MLP, persistência versionada compatível com snapshots circulares antigos, renderização já suportada e colisões mistas no motor. Testes de compatibilidade foram adicionados como código, mas não executados. SkillTransferRegistry agora avalia elegibilidade de navegação, prevenção de perigos e aproximação de itens a partir de evidências e perfis sensório-motores; transferência de pesos/políticas entre topologias permanece fora do escopo implementado. Novos tipos de corpo permanecem pendentes. A fase continua parcial.

**Entrega:** prova de que o sistema modular aceita novas formas físicas sem reescrever população, gerações e memória.

## Fase 21: robustez, desempenho e segurança dos dados

### Objetivo
Preparar o laboratório para experimentos longos e projetos de fases maiores.

- [~] Expor contadores da broad phase física (pares possíveis versus candidatos) e harness de benchmark para física/renderização; executar e comparar resultados somente na validação final.
- [~] Otimizar colisões com sweep-and-prune por AABB antes da narrow phase.
- [~] Adicionar orçamento configurável de passos de população, tempo de parede e workers; benchmark de execução em lote permanece pendente.
- [~] Implementar limites operacionais de tempo, passos, paralelismo, tamanho da população, entidades por mundo e teto de memória residente amostrado por tick. Limite rígido imposto pelo sistema operacional: `hard_memory_limit_bytes` (RLIMIT_AS no Android; ambientes sem o mecanismo são recusados), escrito e não validado.
- [~] Salvamento automático de checkpoints nas fronteiras de cada geração via EvolutionCoordinator + FileGenerationCheckpointRepository.
- [~] Recuperar simulação após encerramento inesperado a partir do checkpoint íntegro anterior via RunRecoveryJournal.
- [~] Implementar scanner somente leitura para integridade sintática de JSON de fases, gerações, conhecimento e experimentos e verificador de artefatos binários por manifesto SHA-256.
- [~] Validar integridade semântica dos arquivos de fase via PhaseValidator.
- [~] Validar integridade estrutural dos bancos SQLite via PRAGMA integrity_check e foreign_key_check (a integridade lógica do grafo de conhecimento ainda requer verificações específicas).
- [~] Implementar migrações explícitas e não destrutivas para checkpoints v1→v2 e snapshots de indivíduos v1→v2; memória coletiva SQLite já migra schema 1→2. Outros formatos legados só devem ser adicionados com fixtures e transformação definida.
- [~] Evitar perda de dados por backup portátil com manifesto, SHA-256 e restauração conservadora.
- [~] Criar ferramentas de backup e restauração para JSONs das áreas de dados.
- [~] Registrar eventos de início, conclusão e falha de geração no diário durável de execução.
- [~] Documentar requisitos provisórios de hardware e plano de benchmarks; medições reais continuam pendentes.

**Estado:** scanner somente leitura para JSON, validação semântica de fases e auditoria estrutural/lógica de SQLite foram implementados. ProjectBackup usa manifesto/checksums, snapshot consistente de SQLite, limites configuráveis por arquivo e totais e rejeita entradas symlink no arquivo compactado. RunRecoveryJournal registra início/falha/conclusão, e EvolutionCoordinator retoma da fronteira íntegra, inclusive reconciliando crash entre salvar checkpoint e atualizar o diário. A física usa sweep-and-prune por AABB; ExecutionBudget limita passos, tempo, workers, tamanho da população, entidades por mundo e memória residente amostrada antes/depois de cada tick. Se o teto é excedido, a geração parcial não é avaliada/reproduzida. O limite rígido do sistema operacional existe como `hard_memory_limit_bytes` (`core/hard_memory_limit.py`), com semântica diferente (espaço virtual/commit) e sem validação em execução. Migrações explícitas não destrutivas cobrem checkpoint v1→v2 e snapshot individual v1→v2; a memória coletiva possui migração SQLite v1→v2. Harness de benchmark foi criado, mas não executado. A memória coletiva usa conexão persistente, `synchronous=NORMAL` e uma transação por rodada (CP-041), com contadores de tempo/operações e `lab/storage_benchmark.py`; a medição em aparelho Android continua pendente. Benchmark real, validação do limite rígido nas plataformas e migrações para outros formatos continuam pendentes. O verificador binário por manifesto explícito já está implementado, com limites de quantidade/tamanho e detecção de symlinks, arquivos ausentes, divergência de tamanho e hash. Testes escritos, não executados.

**Entrega:** sistema estável para execuções longas, com recuperação e preservação dos dados.

## Fase 22: cooperação, topologias e pesquisa experimental

### Objetivo
Investigar extensões avançadas sem comprometer o núcleo já validado.

- [~] Criar infraestrutura experimental de mensagens entre indivíduos com destinatário/canal, TTL, ordenação determinística, capacidade limitada, métricas e snapshot/restauração; codec de observação/ação integrado à MLP, PopulationFactory, PopulationBreeder, EvolutionCoordinator e PopulationRunner com execução síncrona em duas fases.
- [~] Integrar quadro de objetivos compartilhados ao ObjectiveSystem: claims/leases impedem execução duplicada, conclusão de um membro sincroniza o objetivo para a equipe e falhas liberam claims.
- [~] Definir papéis por membro, codificar papel como vetor one-hot de entrada neural, preservar atribuições entre gerações/checkpoints e medir resultados por papel; especialização causal ainda depende de experimentos.
- [~] Criar mutação topológica experimental integrada ao breeder: adicionar/remover neurônios e podar/reativar conexões, com preservação de caminhos até todas as saídas.
- [~] Suportar indivíduos com topologias heterogêneas em avaliação, diversidade genética e checkpoints; a qualidade da métrica heurística e a estabilidade evolutiva ainda precisam de experimentos.
- [~] Instrumentar avaliação descritiva por papel e permitir condicionamento one-hot da MLP; a avaliação causal de especialização exige executar e analisar experimentos.
- [~] Criar ObservationMask determinística por membro/tick, com sensores fixos visíveis ou dropout probabilístico, aplicada dentro do EpisodeRunner e configurável por variante experimental.
- [~] Permitir variantes com replay episódico e/ou memória coletiva persistente via factories isoladas por variante/seed; executar comparações ainda pendente.
- [~] Manter memória episódica/coletiva entre gerações em protocolos controlados; política de retenção não destrutiva já filtra replay por idade, confiança e quantidade por contexto, sem apagar dados. Consolidação e esquecimento físico permanecem fora do escopo até política explícita e auditável.
- [~] Criar SkillTransferMatrixEvaluator para medir compatibilidade de evidências e interfaces entre famílias de desafios; transferência efetiva de pesos/políticas não é automática.
- [~] Criar ResearchMatrixRunner para comparar variantes com mesmos seeds, fase, população, gerações e execução sequencial; resultados só existem quando o usuário executar explicitamente o protocolo.
- [~] Registrar resultados negativos, taxas de sucesso, scores, diversidade, assinaturas topológicas e limitações em JSON versionado; comparação pareada agora inclui bootstrap 95% e teste bilateral de permutação por inversão de sinais, sem correção múltipla; nenhum experimento foi executado.

**Estado:** submódulo inicial de cooperação implementado em cooperation/team.py e cooperation/codec.py. A pesquisa de topologia agora inclui EvolvableTopologyMutator opcional no PopulationBreeder, com mutações determinísticas de neurônios/conexões e métricas/checkpoints capazes de carregar topologias heterogêneas. Bus limitado/thread-safe, quadro de objetivos com leases, papéis one-hot, codec neural e mutação topológica estão integrados opcionalmente ao ciclo evolutivo. PopulationFactory amplia a interface neural, PopulationBreeder preserva papéis/dimensões e PopulationRunner faz lockstep em duas fases; conclusões de objetivos compartilhados são confirmadas somente na fronteira do tick, evitando vazamento temporal. ObjectiveSystem usa claims e sincroniza conclusão entre episódios. ObservationMask, replay episódico/coletivo, política de retenção não destrutiva e matriz de compatibilidade entre famílias estão disponíveis para protocolos controlados. ResearchMatrixRunner registra resultados negativos/limitações. Especialização causal, validação empírica da política de retenção e transferência efetiva ainda dependem de experimentos. A análise estatística pareada foi implementada (bootstrap 95% e permutação exata/Monte Carlo), mas nenhum experimento foi executado; resultados e interpretação permanecem pendentes. Nenhum teste/experimento foi executado.

**Entrega:** linha de pesquisa avançada baseada em experimentos reproduzíveis.

## Fase 23: distribuição e ecossistema de fases

### Objetivo
Organizar o projeto para uso contínuo e compartilhamento de experimentos.

- [x] Definir identidade visual e nome das ferramentas. Nome NeuralLinkGame, nomes das ferramentas, direção visual/paleta e símbolo vetorial SVG `src/neural_link_game/assets/brand.svg` estão definidos em `docs/BRAND.md`; a aplicação no tema Compose está pendente.
- [x] Criar fluxo de inicialização. `pyproject.toml` declara entry points, incluindo `nlg` (uso no Termux/validação do núcleo); CLI e `ProjectInitializer` não destrutivo estão documentados. O APK/AAB pertence à preparação de release.
- [x] Criar pacote de exemplo com fases demonstrativas. `python -m neural_link_game.examples` ou `neural-link-game examples` instala quatro mapas de referência sem sobrescrever arquivos existentes.
- [x] Criar documentação de usuário em `docs/USER_GUIDE.md`.
- [x] Criar documentação técnica para extensões em `docs/EXTENDING.md`.
- [x] Criar exemplos de entidades e componentes. Quatro mapas demonstrativos exercitam paredes, obstáculos, zonas de dano, itens/chaves, portas condicionais, inimigos, caixas transportáveis, regras e grafos de objetivos.
- [x] Criar galeria local de fases. `PhaseGallery` e o comando `gallery` adicionam listagem/validação somente leitura; a galeria visual será feita na interface Android.
- [~] Criar exportação de fase e experimento em pacote portátil. `PortableBundleManager` cria/importa/verifica ZIP versionado com manifesto, SHA-256, validação semântica de fases, validação dos manifestos de experimentos, caminhos seguros, limites de tamanho e recusa de sobrescrita. Inclui `generations/`, `knowledge/` e `checkpoints/` quando presentes; bancos SQLite são copiados por snapshot consistente e WALs auxiliares não são transportados separadamente. Bases configuradas fora dessas áreas podem ser transportadas por seleção explícita de arquivos via `--external-file NOME=CAMINHO`, mapeados para `knowledge/external/`; diretórios externos não são varridos automaticamente.
- [x] Definir política de compatibilidade entre versões em `docs/DISTRIBUTION.md`: versão do bundle independente dos schemas internos, recusa de versões desconhecidas e migrações explícitas.
- [x] Definir licença do próprio projeto após análise: MIT, registrada em `LICENSE`. A licença não altera as licenças das dependências.
- [~] Verificar licenças de todas as dependências. Runtime usa biblioteca padrão; setuptools (build) é MIT; o Python embarcado vem do Chaquopy. `scripts/create_sbom.py` gera SPDX 2.3 das declarações diretas e componentes externos conhecidos e possui modo `--include-installed` para inventariar versões, PURLs e licenças disponíveis das distribuições Python no ambiente de build. O inventário de bibliotecas nativas por ABI Android agora tem script (`scripts/inventory_native_libraries.py`), integração opcional ao SBOM (`--native-inventory`, licença NOASSERTION) e guia (`docs/NATIVE_LIBRARIES.md`); falta executá-lo em cada ABI e confirmar licenças/avisos.
- [~] Preparar versão experimental distribuível. Núcleo Python, entry points, CLI de validação e verificação de bundle estão definidos; `scripts/create_sbom.py` gera SBOM SPDX e `scripts/create_release_manifest.py` gera manifesto/checksums após o build. APK/AAB assinado e publicação permanecem pendentes da validação final.
- [x] Criar processo de atualização e migração. `update-check` planeja migrações sem alterar dados; `migrate` cria cópias de documentos selecionados em `.neural_link_game/migrations/`; backup completo inclui snapshot SQLite e `restore-backup` restaura em nova pasta sem sobrescrever. Atualização automática da aplicação não faz parte do fluxo experimental; migrações de dados são copy-on-write e reversíveis pela restauração do backup em uma nova pasta.

**Estado:** a Fase 23 avançou com CLI unificado (`nlg`/`neural-link-game` para init, exemplos, galeria, validação de fase e operações de bundle), entry points instaláveis, inicializador não destrutivo de projeto, instalador idempotente de quatro fases demonstrativas, galeria somente leitura, documentação de usuário/extensões/distribuição, direção visual inicial e licença MIT. O pacote portátil NLGBundle preserva arquivos de fases, experimentos, gerações, conhecimento e checkpoints, registra tamanho e SHA-256, cria snapshots consistentes de SQLite, permite verificação sem extração, valida fases e manifestos, rejeita traversal, symlinks, entradas duplicadas, arquivos excessivos e colisões; importação não sobrescreve dados. Inventário de bibliotecas nativas: ferramenta escrita, execução por ABI pendente. Validação final, artefatos de release e publicação permanecem pendentes. Arquivos externos individuais podem ser incluídos por seleção explícita para `knowledge/external/`, sem varredura automática de diretórios. O SBOM pode capturar as distribuições Python instaladas no ambiente virtual isolado de build, e o manifesto de release agora exige pacote Android (APK/AAB) e SBOM. O fluxo de migração/backup/recuperação não destrutiva foi implementado como ferramenta explícita; atualização automática da aplicação permanece fora do escopo experimental. Testes foram escritos, mas não executados conforme a regra de validação final.

**Entrega:** versão utilizável por outras pessoas, com documentação e exemplos.

---

## Fase 24: Android (núcleo Python, interface Kotlin)

### Objetivo
Executar o laboratório no Android, preservando o núcleo autoral e permitindo evoluir a interface e os trechos críticos de desempenho sem reescrever o projeto. Decisão em `docs/decisions/ADR-012-android-hybrid.md`; resumo em `docs/ANDROID.md`.

- [x] Registrar a decisão arquitetural (ADR-012) e o guia `docs/ANDROID.md`.
- [~] Reconhecer `sys.platform == "android"` nos medidores de memória e na aplicação de `RLIMIT_AS` (escrito, não executado em Android).
- [x] Garantir que não existam pacotes de interface no núcleo; verificação estática em `scripts/check_core_boundaries.py` (AST), sem exceções declaradas. `phase_codec` vive em `persistence`. Os pacotes `rendering` e `editor` foram removidos (CP-026).
- [~] Definir a fachada de serviço do núcleo (`service.CoreService`, API v1): experimentos (criar/retomar, uma geração por chamada, status, histórico, finalização), fases (galeria, leitura, validação, salvamento sem sobrescrita implícita) e bundles (exportar/verificar/importar em `exports/` e `inbox/`), com respostas JSON e erros estruturados. Pendem a ponte do editor por toque, pausa cooperativa dentro de uma geração e execução em Android.
- [~] Criar o projeto Android (módulo Gradle) integrando o núcleo Python: `android/` com catálogo de versões, módulo `app`, Chaquopy 17.0.0 (MIT nos POMs; Python 3.13; ABIs arm64-v8a e x86_64), tarefa `syncNlgPython`, `CoreBridge` e `service/android_entry.py`. Escrito sem compilar (sem Android SDK/Gradle aqui); versões do catálogo não confirmadas por build; faltam `gradle-wrapper.jar`/`gradlew`, confirmar a disponibilidade da Chaquopy 17.2 e o primeiro build.
- [~] Criar a interface Compose: biblioteca de fases, painel de população/experimentos e painel do laboratório escritos (CP-033, sem build); falta o visualizador de episódio, que exige método novo na fachada de serviço. Refinamento visual e de acessibilidade escrito no CP-034 (tema claro/escuro, gráficos, seleção no mapa), também sem build.
- [~] Tela de configuração e indicadores no app (CP-042, sem build): o diálogo “Novo experimento” ganhou o interruptor “Decisão por chat” (`chat_decision`), o cartão do experimento mostra o estado vindo do núcleo e o Laboratório consome `experiments.learning` (veredito de tendência, métricas, gráficos, canais de conhecimento, filhos contra pais). `life_policy` também está no diálogo (CP-043). Faltam compilar e validar em aparelho.
- [~] Custo por tick e chat por rodada (CP-044/CP-045, escrito, não executado): V1 observação reaproveitada no `step`, V2 uma leitura do chat por tick, V3 uma consulta de chat por rodada, V4 evidência de transição em lote. Pendente: V5 e a medição antes/depois.
- [~] Ciclo de vida da mensagem e histórico do chat (CP-046, escrito, não executado): C3 (remetente guarda antes de publicar; descoberta do serviço ao vivo chega ao banco geral pelo classificador), C1 (TTL de 2 rodadas com arquivamento antes de apagar, no serviço e no exemplo 2+X), C2 (2+X em `continuous` com sobreposição somente leitura) e C4 (histórico devolve as mensagens mais recentes). Pendente: executar `tests/test_message_lifecycle.py`, medir (M1) e conferir o efeito do recebimento por rodada no 2+X.
- [~] Criar editor de fases por toque (arrastar, pinça, rotação, seleção múltipla) sobre o mesmo formato de fase. CP-035: editor de grade (tamanho, A, B, paredes/obstáculos/perigos, zoom, desfazer) via `phases.create_from_grid`. CP-049: seleção visual de blocos, movimentação por arraste, duplicação e exclusão. CP-050: rotação de 90° integrada ao transform físico e à ocupação da grade. CP-051: seleção múltipla e operações em grupo. CP-052: copiar/colar de conjuntos com validação. CP-053: painel contextual de propriedades para tipo/dimensões dos blocos. Faltam edição abrangente de fases existentes, mais elementos, ângulos arbitrários, propriedades avançadas e camadas. Testes escritos, sem build/execução.
- [~] Definir armazenamento no Android: diretório privado do app já é usado; importação/exportação de NLGBundle pelo seletor de arquivos do sistema implementadas em CP-074; build e validação em aparelho pendentes.
- [~] Executar experimentos longos em serviço em primeiro plano, com retomada por checkpoint após encerramento pelo sistema (CP-075: serviço, notificação e ação Segundo plano escritos; validação final pendente).
- [~] Definir perfis de recursos móveis (workers, população, memória, energia/temperatura) e mapeá-los para `ExecutionBudget` (CP-076: três presets adaptativos implementados; calibração em aparelhos pendente).
- [~] Preparar medição de desempenho em dispositivos reais: protocolo reprodutível definido em `docs/ANDROID_BENCHMARK_PROTOCOL.md`; executar MLP, raios, física e geração completa em três classes de aparelho e registrar hotspots ainda pendente (CP-077).
- [ ] Portar para Kotlin, de forma autoral, somente os hotspots comprovados, mantendo a implementação Python como referência.
- [ ] Criar testes de paridade numérica e determinismo por seed entre Python e Kotlin.
- [~] Preparar APK/AAB assinado e estender SBOM/inventário nativo: CP-078 mantém seleção de ABIs por `nlgAbis`/`ndk.abiFilters` e assinatura por variáveis de ambiente. O bloco `splits.abi` foi removido por conflito com Chaquopy; a configuração atual não gera APKs separados por ABI. CI #267–#270 compilou somente APK debug. Keystore, build release, assinatura, SBOM/inventário real e validação dos artefatos continuam pendentes.
- [~] Verificar licenças de Kotlin, Jetpack/AndroidX, Chaquopy (ou alternativa) e demais componentes: licenças diretas documentadas em `docs/DEPENDENCIES.md`; transitivas e componentes realmente empacotados pendentes do grafo Gradle/SBOM final.
- [ ] Validar em aparelho físico (com autorização), incluindo rotação, tamanhos de tela, acessibilidade e consumo de energia.

**Estado:** foram escritos o projeto Gradle (sem build), a decisão, o guia, o reconhecimento de plataforma, a verificação de fronteira sem exceções e a fachada de serviço v1 com experimentos, fases e bundles (sem execução). O restante depende de ambiente Android, medições reais e validação final.

**Entrega:** aplicativo Android capaz de criar/importar fases, executar e acompanhar evolução e retomar experimentos longos, com o núcleo reaproveitado.

---

## Critérios gerais de conclusão

O NeuralLinkGame não será considerado completo apenas porque o círculo consegue chegar ao destino. O projeto deverá demonstrar:

1. O usuário consegue criar uma fase no editor, posicionar e girar elementos, configurar propriedades e salvar o resultado.
2. O motor executa a fase sem depender do editor estar aberto.
3. Entidades do cenário possuem regras e objetivos próprios, separados do indivíduo neural.
4. O indivíduo tem corpo, colisor, sensores, movimento e cérebro modulares.
5. O cérebro pertence ao indivíduo e não é confundido com a lógica do cenário.
6. A população consegue executar tentativas e evoluir entre gerações.
7. Uma descoberta válida é preservada mesmo quando seu autor tem saldo negativo, morre ou é eliminado.
8. Outros indivíduos conseguem consultar e aproveitar conhecimento coletivo dentro das regras definidas.
9. O sistema mede conclusão, eficiência, exploração e sobrevivência sem confundir essas métricas.
10. Os resultados podem ser reproduzidos e comparados.
11. O projeto consegue adicionar novos elementos, entidades e corpos sem reescrever o núcleo.
12. Fases, experimentos, parâmetros e descobertas podem ser salvos, carregados e versionados.

## Regras permanentes de desenvolvimento

- Desenvolver o núcleo do projeto de forma autoral.
- Não copiar nem adaptar código de outros repositórios.
- Estudar ideias, conceitos e fundamentos sem incorporar implementações de terceiros.
- Avaliar e documentar licenças das dependências utilizadas.
- Não usar bibliotecas prontas para substituir a rede neural, o aprendizado ou a evolução que o projeto pretende implementar.
- Manter editor, motor, cérebro, evolução e memória desacoplados.
- Não misturar entidades do cenário com indivíduos da população.
- Não apagar uma descoberta válida porque o indivíduo que a encontrou foi eliminado.
- Não marcar planejamento como implementação concluída.
- Registrar decisões arquiteturais e motivos de mudanças.
- Preservar dados, fases, experimentos e descobertas durante migrações.
- Implementar primeiro uma versão pequena e verificável de cada sistema, expandindo após validar seus fundamentos.
- Toda funcionalidade nova deve ser demonstrável no editor, no motor ou no laboratório, conforme seu papel.

## Ordem macro recomendada

1. Especificação e arquitetura.
2. Motor 2D e sistema de componentes.
3. Editor de fases básico.
4. Física, colisores e entidades simples.
5. Sensores e interface de ações.
6. Cérebro neural autoral.
7. Aprendizado individual.
8. População e evolução.
9. Memória coletiva.
10. Editor avançado, objetivos compostos e entidades complexas.
11. Curriculum, generalização e desafios avançados.
12. Laboratório, robustez, novos corpos e distribuição.
13. Android: núcleo Python, interface Kotlin, medições em aparelho e portabilidade de hotspots.

- Benchmark multi-seed: harness e teste smoke aprovados no CI #273; workflow manual `.github/workflows/learning-benchmark.yml` disponível para produzir relatório JSON. O experimento de referência completo ainda não foi executado; aprendizagem continua não comprovada. Guia: [LEARNING_BENCHMARK.md](LEARNING_BENCHMARK.md).
