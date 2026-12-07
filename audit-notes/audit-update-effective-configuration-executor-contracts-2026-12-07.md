# Auditoria de configuração efetiva e divergência de contratos entre executores
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** inspeção estática de configuração de fase, fábrica de sensores, criação de indivíduos e configuração de executores. Nenhum código de produção ou teste foi alterado. Nenhum teste foi executado.

## 1. Resumo executivo

A configuração efetiva não nasce de um único contrato central. Ela é composta em pontos diferentes: metadata da fase, defaults do corpo, fábrica de sensores, executor A→B, `EpisodeRunner`, serviço e política de vida. Há proteções importantes já implementadas, inclusive autorização estritamente booleana para expor B, mas a mesma configuração declarada pode resultar em interfaces sensoriais diferentes conforme a forma de serialização ou o tipo de corpo.

O achado concreto desta rodada está no caminho de corpo retangular: a ausência de `agent_sensors` e a presença explícita de `agent_sensors: null` não são equivalentes. O segundo caminho troca silenciosamente o conjunto padrão retangular pelo conjunto padrão circular. Isso muda dimensão e significado das entradas neurais sem que o documento de fase declare uma mudança semântica.

## 2. Achados

### C1. `agent_sensors: null` altera silenciosamente o default do corpo retangular
**Severidade:** alta para compatibilidade de cérebro e reprodutibilidade; média para execução isolada.

Em `PhaseLoader.load()`, o caminho circular sempre chama `build_sensors_from_config(phase.metadata.get("agent_sensors"), ...)`. O caminho retangular chama `build_sensors_from_config(phase.metadata["agent_sensors"], ...)` somente quando a chave existe; se a chave estiver ausente, passa `sensors=None` para `ModularIndividual.create_rectangle()`.

O construtor retangular sem sensores explícitos usa `default_rectangle_sensors()`. Esse conjunto inclui:
- `SelfStateSensor`;
- `RaySensor` com FOV de 270°;
- `ContactSensor`;
- `ProximitySensor`;
- `BodyDimensionsSensor`.

Porém, `build_sensors_from_config(None)` retorna `default_agent_sensors()`, que usa:
- `SelfStateSensor`;
- `RaySensor` com FOV de 360°;
- `ContactSensor`;
- `ProximitySensor`;
- sem `BodyDimensionsSensor`.

Logo, para corpo retangular:
- metadata sem a chave `agent_sensors` usa o default retangular;
- metadata com `agent_sensors: null` usa o default circular.

Isso altera a dimensão da observação (duas entradas a menos no segundo caso), o campo de visão e o conteúdo sensorial. Como o tamanho da observação alimenta a dimensão de entrada do cérebro, também muda o contrato de compatibilidade para snapshots, herança e transferência. A fase não registra uma intenção explícita de mudar o sensor apenas por representar o campo como null.

**Evidência estática:** `engine/phase_loader.py`, construção dos corpos circular/retangular; `domain/individual.py`, default de `create_rectangle`; `domain/sensors.py`, `default_rectangle_sensors`, `build_sensors_from_config(None)` e `default_agent_sensors`.

**Limite:** não foi executada uma fase com as duas formas de metadata nesta auditoria; a divergência decorre diretamente dos caminhos e retornos implementados. Não se afirma que um arquivo de fase atualmente salvo já contenha essa combinação.

### C2. Os defaults de raios dependem da rota de construção, não apenas do tipo de corpo
**Severidade:** média.

O default implícito retangular usa 270°. A fábrica declarativa `build_sensors_from_config` usa 360° quando um item `{"type": "rays"}` não informa `field_of_view_degrees`. Assim, configurar sensores por metadata com parâmetros omitidos pode mudar o FOV em relação ao default implícito do mesmo corpo.

A configuração declarativa permite personalização, portanto um FOV diferente pode ser intencional. O problema contratual é que não há um default contextual ao corpo nem uma normalização explícita que permita distinguir “parâmetro omitido, usar default do corpo” de “usar 360° deliberadamente”.

**Recomendação:** definir um único catálogo de defaults por perfil de corpo e fazer a configuração declarativa resolver valores ausentes a partir desse perfil. Registrar o perfil e os valores efetivos no manifesto do episódio.

### C3. A configuração efetiva é espalhada por múltiplas camadas e executores
**Severidade:** alta para comparação entre experimentos.

O executor A→B monta uma configuração específica em `run_a_to_b_population.py`:
- `SimulationConfig.max_steps_per_episode=400`;
- `IndividualLifePolicy(max_steps=400, minimum_score=-30)`;
- `penalty_regime` contextual por padrão;
- `contextual_planning_enabled=True`;
- flags de mapa individual e decisão de chat enriquecida são fixadas como `True` no CLI, sem opção correspondente para o usuário.

O `EpisodeRunner` genérico começa com `penalty_regime="legacy"` e planejamento contextual desativado. O serviço cria a população com `max_steps_per_episode=10_000` por padrão e configura a política de vida separadamente por `life_policy` (default do núcleo quando omitida). A fábrica de exemplo A→B e o serviço, portanto, não compartilham um objeto único de configuração efetiva.

Essas diferenças podem ser legítimas, pois os executores têm propósitos distintos. O risco é comparar resultados ou retomar uma execução usando apenas parte dos parâmetros, confundindo:
- limite de passos do episódio;
- limite de vida;
- regime de penalidade;
- planejamento contextual;
- sensores e dimensões de entrada;
- capacidades de memória/chat.

A existência de campos de metadata individuais ajuda, mas não substitui um manifesto canônico completo com valores solicitados, resolvidos e efetivamente aplicados.

### C4. O manifesto individual não descreve integralmente o contrato sensorial efetivo
**Severidade:** média-alta.

O executor A→B registra alguns recursos e flags, como `individual_map_sensor`, `enriched_chat_decision`, `contextual_planning_enabled`, regime de penalidade e contagens de conhecimento herdado. Registra também descrições de algumas features semânticas.

Entretanto, a configuração de sensores base é construída dinamicamente a partir do `SensorSuite`, e a metadata não registra ali o catálogo completo de descritores, versão semântica, parâmetros efetivos e ordem integral dos sensores que compõem a entrada neural. A auditoria anterior já identificou que snapshot guarda nomes/tamanhos em vez de semântica por dimensão; este achado conecta essa lacuna à configuração de execução.

Sem um contrato resolvido e persistido, duas redes com o mesmo tamanho de entrada podem receber significados diferentes, e duas configurações com nomes/tamanhos iguais podem ter parâmetros sensoriais distintos.

**Recomendação:** persistir um `effective_configuration` imutável por vida, contendo a origem de cada valor (default, fase, executor, CLI, serviço), o valor final, a versão do schema e o contrato sensorial ordenado. O cérebro/snapshot deve referenciar o hash desse contrato.

## 3. Regras de arquitetura recomendadas

1. Distinguir ausência de campo, `null` e valor explícito. Cada campo deve declarar se null significa default, desativação ou erro.
2. Resolver defaults uma única vez, considerando o tipo de corpo e o executor, antes de criar o cérebro.
3. Não permitir que o mesmo campo tenha defaults incompatíveis em construtores, fábricas declarativas e caminhos de restauração.
4. Persistir tanto a configuração solicitada quanto a configuração efetiva, incluindo origem e normalização.
5. Associar o hash do contrato sensorial à rede neural, ao snapshot, à herança e à transferência.
6. Expor diferenças entre executores em um perfil declarado, em vez de escondê-las em atribuições internas do exemplo.
7. Tratar configurações inválidas ou incompletas como erro explícito; não substituir por outro perfil silenciosamente.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado nesta auditoria.

1. Carregar corpo retangular com `agent_sensors` ausente e registrar descritores, ordem, dimensão e FOV efetivos.
2. Repetir com `agent_sensors: null`; exigir o comportamento contratual escolhido e impedir mudança silenciosa de perfil.
3. Repetir com lista declarativa de sensores sem FOV; validar resolução do default por perfil de corpo.
4. Repetir com FOV explícito de 270° e 360°; garantir que a metadata final reflita o valor resolvido.
5. Confirmar que corpo circular ausente/null preserva o mesmo contrato, caso essa seja a regra declarada.
6. Criar cérebro, salvar snapshot e restaurar com configuração efetiva idêntica; validar hash e semântica do schema.
7. Alterar somente a ordem dos sensores mantendo tamanho total; impedir compatibilidade silenciosa.
8. Alterar parâmetro do sensor mantendo nome e dimensão; impedir transferência automática sem compatibilidade semântica.
9. Comparar manifestos do executor A→B e do serviço; listar diferenças explícitas de política, limites, memória, sensores e planejamento.
10. Validar que flags fixadas internamente no A→B aparecem como valores efetivos e não são confundidas com parâmetros configuráveis pelo usuário.
11. Confirmar que configuração declarada, configuração resolvida e configuração realmente anexada ao indivíduo são iguais ou que a divergência gera erro.
12. Verificar que nenhuma rota de configuração sensorial introduz B sem autorização booleana explícita, inclusive após snapshot e herança.

## 5. Prioridade sugerida

1. Resolver o contrato ausente/null dos sensores por tipo de corpo.
2. Criar manifesto canônico da configuração efetiva e do schema sensorial.
3. Fazer snapshot, herança e transferência validarem o hash/versão semântica desse contrato.
4. Unificar a resolução de defaults entre construtores e fábricas.
5. Documentar perfis de executor e expor seus parâmetros efetivos na UI/diagnóstico.

## 6. Limites desta rodada

- Inspeção estática somente.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` não foi alterada.
