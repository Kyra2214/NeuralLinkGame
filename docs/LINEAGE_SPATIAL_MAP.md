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
- evidências append-only de cada travessia, incluindo célula anterior, geração, episódio e turno, para reconstrução dos caminhos;
- informações de outras linhagens que algum ancestral decidiu aceitar pelo chat.

As evidências espaciais consolidadas são carregadas junto às referências de herança para que os descendentes não recebam apenas o último predecessor conhecido de cada célula.

A herança é automática. O descendente pode usar o mapa, explorá-lo de outra forma ou ignorar qualquer parte dele. Não herda obrigação de repetir rotas.

## Chat espacial: decisão individual

Mensagens `area-discovery` recebidas não são incorporadas automaticamente ao mapa pessoal. Elas entram em uma fila de mensagens pendentes.

No modo 2+X, a rede neural recebe três sinais adicionais referentes à primeira mensagem pendente:
- existência de mensagem;
- deslocamento relativo em X;
- deslocamento relativo em Y.

Uma saída neural adicional decide a ação:
- valor maior que zero: aceitar;
- valor menor ou igual a zero: ignorar.

As duas primeiras saídas continuam controlando exclusivamente o movimento. A decisão é registrada como evento e evidência individual. Mensagens ignoradas não entram no mapa; mensagens aceitas passam a fazer parte da memória individual e podem ser herdadas.

A escolha é autônoma, não obrigatória. A rede não recebe o mapa global do observatório nem informação sobre B.

## Limite de informação

- O indivíduo consulta apenas seu mapa herdado, suas próprias células e as mensagens que aceitou.
- `query_world_cell_knowledge()` foi restringido ao mapa conhecido pelo próprio indivíduo.
- A memória espacial global continua disponível ao observatório/pesquisador, não como mapa completo para os cérebros.
- Mensagens não recebidas não viram conhecimento.
- O objetivo B, sua posição, distância, direção e o tamanho total do mapa não são adicionados ao mapa individual.

## Próximas integrações

1. Conectar o mapa parcial ao planejador de 10 turnos, permitindo que intenções usem apenas destinos e caminhos conhecidos pelo indivíduo.
2. Criar visualização do mapa global do pesquisador separada da visão parcial de cada indivíduo.
3. Validar o fluxo em um experimento novo, com memória vazia e isolamento total. Não reutilizar dados do EXP-003 ou EXP-004.
