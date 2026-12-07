# Auditoria: propriedades de objetos, affordances, investigação e causalidade

Data: 2026-12-07  
Branch: `fix/key-door-chat-stall-audit-2026-12-07`  
Escopo: leitura estática do código e dos testes existentes. Nenhum código de produção/teste foi alterado e nenhum teste foi executado nesta etapa.

## Resumo

O projeto já possui um catálogo de elementos com propriedades tipadas para autoria/validação e componentes de runtime que implementam comportamentos específicos. Porém, não foi encontrado um contrato universal que exponha propriedades observáveis, capacidades/affordances e operações investigáveis ao indivíduo.

O documento de fase conhece detalhes como `key_id`, `damage`, `trigger`, `auto_pickup`, `maximum_impulse`, `target_entity_id` e `dangerous`. Esses valores são usados pelo carregador para construir componentes concretos. A entidade executável (`WorldEntity`) não mantém um dicionário genérico de propriedades nem um contrato público de affordances. Os sensores padrão entregam sinais geométricos/categorias, não identidade, propriedades, estado funcional detalhado ou ações possíveis.

Consequência: o motor pode executar regras pré-configuradas, mas isso não demonstra que o indivíduo consiga descobrir por experiência como um objeto funciona, formular uma hipótese, testar uma ação e aprender a relação causal.

## Evidências no código

### 1. Catálogo de elementos é principalmente contrato de autoria

Arquivo: `src/neural_link_game/domain/elements.py`

- `PropertySpec` define chave, tipo, obrigatoriedade, default, mínimo e escolhas.
- `ElementDefinition` agrega propriedades, categoria, forma, cor e suporte a rotação.
- `ElementCatalog.create_entity()` combina defaults e overrides e cria um `PhaseEntity`.
- O catálogo builtin define propriedades específicas para porta, chave, teletransportador, armadilha, caixa e inimigo.

Isso permite editar e validar dados de fase. Não define, por si só, o que um agente consegue perceber, investigar ou fazer com a entidade.

### 2. Propriedades pertencem ao documento de fase, não a um modelo genérico de objeto em runtime

Arquivos: `src/neural_link_game/domain/phase.py`, `src/neural_link_game/engine/entity.py`, `src/neural_link_game/engine/phase_loader.py`

- `PhaseEntity` guarda `properties: dict[str, Any]`, valida serialização JSON e dimensões geométricas básicas.
- `PhaseDocument` serializa essas propriedades no documento da fase.
- `WorldEntity` contém ID, tipo, transform, enabled e `ComponentHost`; não contém propriedades genéricas nem descrição/capacidades.
- `PhaseLoader._create_entity()` lê o dicionário e converte propriedades em componentes concretos. Exemplos: porta → `DoorState`; chave → `Collectible`; caixa → `Carryable` e `Pushable`; teletransportador → `TeleporterLink`; armadilha → `TrapState`.

A transformação é orientada ao comportamento do motor. Não foi encontrado um componente universal que preserve a semântica das propriedades para consulta do indivíduo, com proveniência e política de acesso.

### 3. A percepção de objetos é comprimida em sinais geométricos

Arquivo: `src/neural_link_game/domain/sensors.py`

- `ProximitySensor` retorna dois valores: distância normalizada e código numérico de categoria do alvo mais próximo.
- O sensor seleciona apenas o alvo mais próximo dentre os tipos configurados.
- Não entrega ID do alvo, propriedades, componentes, estado, affordances, inventário, relações ou histórico de interação.
- `RaySensor` retorna distância e categoria do primeiro colisor por raio.
- `SensorSuite.observe()` concatena os vetores e valida dimensão/valores finitos, mas não adiciona significado semântico ao conteúdo.
- `SensorDescriptor` tem nome, tamanho e descrição textual; não especifica contrato versionado de propriedades, unidades, capacidades ou permissões.

Portanto, perceber que existe algo próximo não equivale a saber o que é ou como pode ser usado. O código atual não oferece um canal geral para examinar propriedades.

### 4. Ações de cenário são regras pré-configuradas, não investigação escolhida pelo cérebro

Arquivo: `src/neural_link_game/engine/scenario.py`

- `ScenarioSystem.update()` percorre entidades e executa `RuleSetComponent` quando as condições declarativas são satisfeitas.
- `OpenDoorAction`, `ActivateEntityAction`, `PickupEntityAction`, `PushEntityAction` e `NeutralizeEntityAction` executam operações específicas.
- `OpenDoorAction` verifica inventário quando a porta declara uma chave requerida e emite `door.opened` quando muda de fechada para aberta.
- As ações são selecionadas pelas regras do cenário. Não foi encontrada uma interface geral em que o cérebro escolha entidade-alvo, operação e parâmetros a partir de affordances percebidas.
- O catálogo/loader cria capacidades específicas em componentes, mas não publica um inventário universal dessas capacidades para o indivíduo.

O runtime provar que uma ação roteirizada funciona não prova que um indivíduo aprendeu a selecionar essa ação.

### 5. Eventos de interação não constituem automaticamente um modelo causal investigável

O sistema tem eventos de resultados como abertura, coleta, ativação, derrota e teleporte. A auditoria anterior já confirmou que o gravador wildcard pode registrar eventos, enquanto a aprendizagem individual/coletiva ainda depende de caminhos específicos e allowlists.

Nesta frente, a lacuna é semântica: um evento isolado pode informar que algo ocorreu, mas o contrato não garante de forma universal:
- quem realizou a ação;
- qual alvo foi afetado;
- qual operação foi tentada;
- quais condições estavam presentes;
- qual estado mudou antes/depois;
- qual efeito foi observado;
- se houve falha, ausência de efeito ou efeito parcial;
- se o agente observou e atribuiu corretamente a consequência à sua ação.

Há inconsistências históricas de nomes de campos de ator/alvo entre produtores. O envelope comum ainda precisa padronizar identidade e causalidade sem depender do nome específico do evento.

## Conclusões

1. O projeto possui um catálogo extensível para autoria de elementos, mas não um contrato equivalente de propriedades observáveis para o agente.
2. Propriedades de fase são transformadas em componentes de runtime; não foi encontrada preservação genérica da semântica dessas propriedades para inspeção individual.
3. Sensores de proximidade/raio informam geometria e categoria, não identidade, estado detalhado ou capacidades.
4. Interações concretas existem, mas são executadas por regras declarativas do cenário, não por uma decisão neural universal.
5. Não há evidência suficiente de um ciclo geral de investigação, experimentação, observação de consequência e formação de relação causal.
6. Não se deve resolver isso adicionando sensores ou eventos específicos para chave, porta, teletransportador ou caixa. A solução precisa ser orientada a contratos e registries extensíveis, capaz de lidar com um objeto/mecânica inventado em teste.

## Direção arquitetural a avaliar

- Separar dados privados de simulação/debug de fatos que podem ser percebidos pelo indivíduo.
- Definir um envelope universal de objeto/estado observável, com identidade contextual, propriedades tipadas, versão, unidades, proveniência e política de acesso.
- Definir affordances como capacidades/ações possíveis com pré-condições e efeitos esperados, sem revelar automaticamente como resolver a missão ou a relação privilegiada com B.
- Fornecer mecanismos gerais de investigação/ação escolhidos pelo indivíduo, com parâmetros e feedback de resultado.
- Registrar tentativa, condições, resultado, mudança de estado e evidência observada no envelope universal de experiência.
- Permitir hipóteses e relações causais com confiança/proveniência; uma única ocorrência não deve ser automaticamente tratada como causalidade comprovada.
- Preservar payload desconhecido e extensões sem exigir edição de allowlists por tipo.
- Permitir ao indivíduo aceitar, ignorar, testar ou rejeitar conhecimento coletivo sem transformar recebimento em adoção automática.

## Testes de regressão necessários

1. Criar em teste um elemento de tipo novo, com propriedades e affordances não conhecidas pelo motor; garantir que o contrato genérico preserve sua identidade, propriedades autorizadas e proveniência.
2. Demonstrar que o agente não recebe propriedades privadas, metadados de debug ou qualquer informação que revele B.
3. Demonstrar que o agente pode perceber um objeto, investigar uma propriedade e receber evidência sem que uma regra roteirizada execute a resposta por ele.
4. Permitir ação genérica selecionada pelo agente e registrar tentativa, pré-condições, sucesso/falha, estado anterior/posterior e consequência.
5. Demonstrar que um resultado não observado pelo agente não vira automaticamente conhecimento individual.
6. Demonstrar que uma correlação isolada não vira relação causal com confiança máxima.
7. Demonstrar que tentativas repetidas e evidências independentes podem fortalecer, enfraquecer ou refutar uma hipótese sem apagar evidências originais.
8. Demonstrar que payload de tipo desconhecido atravessa memória episódica, depósito, consolidação, snapshot e herança sem perda.
9. Demonstrar que o descendente pode consultar a relação herdada específica e sua proveniência, não apenas um agregado numérico.
10. Demonstrar o mesmo fluxo com uma mecânica inventada para teste, sem adicionar nomes específicos a múltiplos arquivos do pipeline.

## Limites desta auditoria

- Leitura estática de arquivos e testes; nenhum teste foi executado nesta etapa.
- Não foi realizada simulação comportamental nem experimento com indivíduos vivos.
- Não se conclui que o motor não possa executar comportamentos específicos; a conclusão é que a execução configurada não equivale a descoberta e aprendizagem autônomas.
- Não foi alterado código de produção ou teste.
- Nenhuma CI, PR ou merge foi iniciado.
