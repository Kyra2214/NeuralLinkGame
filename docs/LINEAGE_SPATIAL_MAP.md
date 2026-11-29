# Mapa espacial por linhagem e adoção voluntária pelo chat

## Estado

Implementação inicial na branch `feature/lineage-spatial-map-chat-choice`. O EXP-004 em execução permanece intocado: nenhuma alteração foi feita em sua branch, banco ou configuração.

## Mapa emergente

- Não existe mapa pré-carregado nem grade desenhada para os indivíduos.
- O mapa do observatório é reconstruído a partir de células realmente alcançadas.
- Cada entrada registra coordenadas/bloco, origem, indivíduo, geração, episódio, turno e célula anterior.
- O ponto de nascimento A é registrado como conhecimento inicial do próprio indivíduo, sem recompensa de descoberta.
- A regra de pontuação permanece independente: +2 somente na primeira descoberta global de cada bloco.

## Herança espacial

No nascimento, `PopulationMemoryManager.load_inheritance()` já carrega os registros consolidados referenciados pelo pai e o snapshot do pai vivo. Registros do tipo `spatial-cell` passam a compor `EpisodeRunner.spatial_map_knowledge`.

Assim, o herdeiro recebe o mapa espacial acumulado pela linhagem, incluindo:
- células alcançadas pelos ancestrais;
- coordenadas e IDs dos blocos;
- proveniência dos registros;
- célula anterior registrada para reconstrução de trechos de caminho;
- informações de outras linhagens que algum ancestral decidiu aceitar pelo chat.

A herança é automática. O descendente pode usar o mapa, explorá-lo de outra forma ou ignorar qualquer parte dele. Não herda obrigação de repetir rotas.

## Chat espacial: decisão individual

Mensagens `area-discovery` recebidas não são mais incorporadas automaticamente ao mapa pessoal. Elas entram em uma caixa de mensagens pendentes.

A interface disponível ao controlador/indivíduo é:
- `pending_collective_map_messages()`: consulta mensagens espaciais ainda pendentes;
- `accept_collective_map_message(message_id)`: incorpora a célula ao mapa pessoal e à memória individual;
- `ignore_collective_map_message(message_id)`: descarta a mensagem sem alterar o mapa pessoal.

Mensagens ignoradas não são herdadas. Mensagens aceitas passam a fazer parte da memória individual e podem ser herdadas pelos descendentes.

A interface de decisão está separada do armazenamento. O loop neural atual ainda não possui uma saída específica para aceitar/ignorar mensagens; portanto, a integração do seletor autônomo ao controlador cerebral é uma etapa posterior. Até essa integração, mensagens permanecem pendentes, não são tratadas como conhecimento conhecido e não influenciam o mapa pessoal.

## Limite de informação

- O indivíduo consulta apenas seu mapa herdado, suas próprias células e as mensagens que aceitou.
- `query_world_cell_knowledge()` foi restringido ao mapa conhecido pelo próprio indivíduo.
- A memória espacial global continua disponível ao observatório/pesquisador, não como mapa completo para os cérebros.
- Mensagens não recebidas não viram conhecimento.
- O objetivo B, sua posição, distância, direção e o tamanho total do mapa não são adicionados ao mapa individual.

## Próximas integrações

1. Conectar o seletor aceitar/ignorar à camada de decisão autônoma sem adicionar comandos obrigatórios.
2. Expor o mapa parcial ao planejador de 10 turnos para que uma intenção possa usar apenas destinos e caminhos conhecidos pelo indivíduo.
3. Criar visualização do mapa global do pesquisador separada da visão parcial de cada indivíduo.
4. Validar o fluxo em um experimento novo, com memória vazia e isolamento total. Não reutilizar dados do EXP-003 ou EXP-004.
