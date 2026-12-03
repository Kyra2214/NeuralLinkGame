# Memória individual e coletiva

## Separação de responsabilidades

O projeto mantém dois acervos distintos:

- **Memória episódica individual:** guarda o que um indivíduo observou, fez e recebeu como consequência em cada execução. Ela preserva a trajetória e as transições, mesmo depois que o indivíduo morre ou deixa a população.
- **Memória coletiva:** guarda descobertas contextualizadas que podem ser consultadas por outros indivíduos. Ela não é uma cópia de pesos neurais nem substitui a experiência episódica.

Uma descoberta coletiva não transfere automaticamente o cérebro, os parâmetros ou a política de ação de seu autor.

## Memória episódica

`EpisodeMemoryRepository` usa SQLite da biblioteca padrão e armazena:
- identidade única do episódio, indivíduo e geração;
- fase e revisão exatas;
- resultado, pontuação e tick final;
- métricas e transições de experiência;
- registro serializado do episódio;
- snapshots inicial e final.

Os registros são append-only. Um ID de episódio já existente não é sobrescrito.

Exemplo de configuração:

```python
from neural_link_game.persistence.experience_repository import EpisodeMemoryRepository

episodes = EpisodeMemoryRepository(".neural_link_game/memory/episodes.sqlite3")
```

O `EvolutionCoordinator` pode receber esse repositório por `episode_memory_repository`. Cada episódio é persistido no instante em que termina, sem esperar o restante da população e independentemente de pontuação ou seleção.

## Memória coletiva

`CollectiveMemory` usa SQLite e separa descoberta, evidências e histórico de validação.

Cada registro inclui:
- ID semântico informado pelo produtor;
- fase, revisão e contexto explícitos;
- estado observado, ação, consequência e metadados;
- status `candidate`, `validated`, `refuted` ou `disputed`;
- confiança, primeira/última ocorrência e contagem de observações;
- evidências com indivíduo, geração, episódio e tick de origem.

A chave de deduplicação combina fase, revisão, contexto e ID da descoberta. O contexto é obrigatório na classificação coletiva para impedir que um fato local seja tratado como universal. A mesma descoberta em outra fase/revisão/contexto forma outro registro. Uma descoberta reportada como validada precisa conter evidências não vazias de estado, ação e consequência; a validação posterior também rejeita registros sem esses três elementos. Esses dados completos são preservados no acervo de auditoria do pesquisador. A interface de consulta dos agentes filtra estados/observações brutas, ações, vetores e dados espaciais antes de disponibilizar os resultados.

A classificação e a inserção da evidência são transacionais. A primeira ocorrência contextual retorna `True`; ocorrências posteriores retornam `False` e acrescentam evidência, sem apagar a origem. A memória não consulta score, status de vida ou flag de eliminação do autor.

Exemplo:

```python
from neural_link_game.memory.collective_memory import CollectiveMemory

memory = CollectiveMemory(".neural_link_game/memory/collective.sqlite3")

is_new = memory.classify_and_record(
    "corredor-seguro-norte",
    phase_id="fase-labirinto",
    phase_revision=3,
    context_id="setor-norte-com-porta-aberta",
    individual_id="agent-001",
    generation=4,
    episode_id="episode-uuid",
    tick=128,
    metadata={
        "state": {"x": 12, "y": 8},
        "action": {"move": "north"},
        "consequence": {"event": "safe_passage"},
    },
    validated=True,
)
```

O `EpisodeRunner.report_discovery()` aceita o classificador conectado pelo `EvolutionCoordinator`. Quando a memória coletiva está configurada no coordenador, a novidade é decidida pelo repositório, não pelo booleano fornecido pelo chamador. O método de episódio representa uma descoberta já validada pelo produtor; o método direto da memória permite registrar candidatos com `validated=False`. Com memória conectada, a conclusão bem-sucedida de uma fase é o primeiro produtor automático: registra a solução da fase/revisão como descoberta contextual. Outros tipos de descoberta continuam exigindo chamadas explícitas do sistema de regras.

Validação posterior:

```python
memory.set_validation(
    record_id="record-id-retornado-na-busca",
    status="disputed",
    confidence=0.5,
    reviewer="manual-review",
    reason="Há evidência conflitante em outra tentativa.",
)
```

Cada alteração de validação acrescenta uma linha no histórico. Refutar ou disputar uma descoberta não apaga evidências anteriores.

## Uso na decisão

A memória episódica é privada: `EpisodeRunner.query_episodic_memory()` consulta somente episódios cujo `individual_id` corresponde à própria vida. A flag histórica `shared_episodic_memory` é mantida apenas para compatibilidade de checkpoints antigos e não amplia o escopo da consulta.

A memória coletiva não escolhe ações nem reproduz comandos de outros indivíduos. `query_for_agent()` entrega fatos validados no contexto exato, filtrando observações brutas, estados sensoriais, ações, vetores, coordenadas, posições, direções e rotas. O cérebro continua produzindo a própria ação. O replay coletivo por `MemoryReplayPolicy` foi desativado no coordenador; `memory_replay_enabled` controla somente o replay episódico privado.

A `EpisodicReplayPolicy`, quando habilitada, pode reutilizar transições do próprio indivíduo, somente de episódios concluídos com sucesso, recompensa da transição não negativa e contexto pré-ação idêntico. Tentativas malsucedidas permanecem armazenadas para inspeção, mas não são reproduzidas como ações. A memória coletiva mantém resultados e evidências para consulta contextual, auditoria e pesquisa, sem transferir o vetor de ação do autor.

## Consulta e intercâmbio

- `query_for_agent()` devolve somente descobertas validadas na mesma fase, revisão e contexto. `EpisodeRunner.query_collective_memory()` disponibiliza essa consulta aos consumidores do episódio quando o coordenador conecta a memória.
- `search()` permite inspeção e filtros por fase, revisão, contexto e status, retornando evidências e histórico de validação.
- `export_json()` gera um documento versionado.
- `import_json()` importa de forma idempotente, sem duplicar IDs de registros ou evidências.
- A memória episódica oferece busca por indivíduo, geração ou fase e exportação/importação JSON. `EpisodeRunner.query_episodic_memory()` disponibiliza o histórico persistido do próprio indivíduo quando o repositório está conectado.

## Recompensas de validação tardia

Candidatos podem ser promovidos a `validated` por `set_validation()` ou quando uma nova evidência validada promove um candidato existente. A memória coletiva cria uma reivindicação única de recompensa, atribuída ao indivíduo/episódio da primeira evidência. `EvolutionCoordinator.apply_pending_discovery_rewards()` aplica essas reivindicações depois do lote e antes da avaliação/seleção da geração: atualiza o `ScoreTracker`, o histórico do membro e o registro episódico persistido. A reivindicação é idempotente e acompanha a exportação da memória coletiva.

Se a validação ocorrer depois da seleção da geração, o registro histórico do autor ainda pode receber o ajuste, mas a seleção já concluída não é refeita. Se o autor não estiver mais na população atual, é necessário ter o repositório episódico conectado para atualizar seu registro; sem ele, a reivindicação permanece pendente para processamento posterior.

## Limites desta versão

- O motor ainda não produz automaticamente descobertas semânticas. O comportamento ou regra que identifica uma descoberta deve chamar explicitamente `report_discovery()` com contexto e evidências.
- A validação semântica é responsabilidade do produtor/revisor; o repositório preserva estados e proveniência, mas não inventa que uma rota é segura. A recompensa +2 é aplicada quando o episódio reporta uma descoberta já validada; uma promoção manual posterior de candidato não reescreve retroativamente o score de um episódio encerrado.
- O cérebro ainda não consulta automaticamente a memória coletiva para escolher ações. A consulta contextual está disponível como API e será integrada no fluxo de decisão em uma etapa posterior.
- Os dados SQLite são locais ao caminho configurado. Backup, migração, recuperação e validação de integridade fazem parte das fases posteriores.
- Nenhum teste ou build foi executado durante a implementação; validação permanece reservada para a etapa final.


## Política de retenção não destrutiva

`MemoryRetentionPolicy` controla quais registros são considerados durante o replay, sem apagar ou alterar a memória coletiva/episódica persistida. Pode limitar idade em gerações, quantidade de registros recuperados por contexto e confiança mínima; para replay episódico, considera apenas episódios bem-sucedidos por padrão. A política é aplicada no caminho de consulta do EpisodeRunner e pode ser configurada pelo EvolutionCoordinator ou por cada variante do ResearchMatrixRunner.

Essa política não implementa compactação nem esquecimento físico. Ela separa retenção para consulta de preservação histórica: evidências antigas continuam disponíveis para auditoria, exportação e políticas futuras.

## Memória de aprendizagem consolidada no experimento A/B

O executor `run_a_to_b_population` não persiste mais episódios completos, replay integral, snapshots ou relatórios periódicos de posição. O histórico de execução bruto não é a memória de aprendizado.

`LearningMemoryRepository` mantém uma biblioteca compacta de padrões contexto-ação:
- registra somente transições com recompensa ou consequência relevante;
- não registra deslocamentos comuns sem resultado informativo;
- uma falha isolada não cria um registro permanente;
- uma falha só atualiza um padrão que já possua evidência positiva;
- um padrão precisa de pelo menos três evidências positivas para ser validado;
- padrões repetidamente refutados deixam de ser oferecidos como habilidades;
- a consulta devolve apenas padrões validados no contexto sensorial atual.

`LearnedSkillSensor` apresenta à rede neural três sinais: confiança da habilidade e os dois componentes da ação associada. Esses valores são contexto de entrada, não comandos. A rede de cada indivíduo continua escolhendo sua própria ação; nenhuma ação é copiada ou executada automaticamente.

O banco `learned-skills.sqlite3` guarda estatísticas agregadas e proveniência dos indivíduos que contribuíram. A memória semântica também deixou de registrar transições com recompensa zero. O conhecimento coletivo de descobertas e do mundo permanece separado da biblioteca de habilidades.

A memória episódica completa continua disponível como infraestrutura para outros experimentos que realmente precisem de replay ou auditoria, mas não é conectada ao executor A/B. O resumo de execução mantém métricas agregadas e eventos de linhagem, sem arquivo integral de movimentos.

## Chat coletivo estruturado

O EpisodeRunner oferece um canal de mensagens coletivo temporário no `WorldKnowledgeMemory`. Mensagens identificam autor, geração, episódio, tick e destinatário. `recipient_id=None` transmite para a população; mensagens dirigidas só aparecem ao destinatário.

Tipos de mensagem:
- `interaction-result`: objeto/ferramenta, alvo, resultado e consequência;
- `object-property`: propriedade descoberta de um objeto;
- `npc-dialogue`: diálogo, pergunta ou resposta de NPC;
- `experience-note`: experiência parcial, sucesso ou fracasso;
- `world-fact`: fato estruturado do mundo, incluindo posição e relações;
- `green-discovery`: célula espacial nova com coordenadas.

Coordenadas são permitidas somente nos tipos factuais espaciais tipados (`world-fact` e `green-discovery`). Campos que representem comandos, vetores de ação, movimentos ou rotas continuam removidos. Ao receber uma mensagem factual com `area`, a vida pode apresentá-la como oferta espacial pendente; aceitar a oferta atualiza apenas seu mapa individual. O cérebro continua livre para ignorar a informação ou investigar outra oportunidade.

O TTL padrão é de duas rodadas globais da população. As mensagens são apagadas após a janela de leitura, e o executor arquiva as mensagens antes da exclusão. O catálogo geral não depende desse arquivo temporário: os fatos estruturados são persistidos separadamente em `world_facts` dentro do banco de conhecimento do mundo.

## Catálogo geral de conhecimento do mundo

`WorldKnowledgeMemory` mantém a tabela append-only `world_facts` para fatos estruturados por mapa/revisão. Cada evidência registra chave estável, categoria, payload, autor, geração, episódio, tick, confiança e estado. `record_world_fact()` acrescenta evidências; `read_world_facts()` devolve a versão mais recente de cada chave, preservando as versões anteriores para auditoria.

As categorias são abertas, para representar mapa, missões, NPCs, inimigos, itens, habilidades, obstáculos, portas, chaves e relações. O método `EpisodeRunner.report_world_fact()` grava o fato no catálogo e publica a informação no chat para indivíduos vivos. Resultados estruturados enviados por `send_collective_chat()` também são consolidados no catálogo para que não desapareçam com o TTL do chat.

**Regra de distribuição 2+X:**
- **Nascimento:** o indivíduo consulta uma vez o catálogo geral e materializa o snapshot como evidência em sua memória semântica individual. Até 128 fatos com localização também entram como ofertas espaciais pendentes; a ordem inicial é rotacionada deterministicamente pelo ID de cada indivíduo, permitindo que indivíduos diferentes comecem avaliando referências diferentes.
- **Vida ativa:** o snapshot não é atualizado por consulta ao SQL geral. Novas descobertas chegam pelo chat temporário e podem ser avaliadas pelo próprio indivíduo.
- **Limpeza do chat:** apagar mensagens não apaga fatos já consolidados no catálogo geral.

O catálogo é uma biblioteca de fatos, não uma lista de ordens. Conhecer uma chave, uma porta, uma missão ou a posição de um inimigo não obriga o indivíduo a seguir uma rota nem a executar uma tarefa. Requisitos de vitória continuam sendo verificados pelo ambiente; missões opcionais ou obrigatórias devem ser descritas explicitamente pelos produtores de fatos e pelas regras do cenário.

**Limite da integração atual:** o mecanismo genérico de armazenamento e distribuição está disponível, e descobertas espaciais verdes são registradas automaticamente. A publicação automática de missões, NPCs, inimigos, itens e habilidades depende de os respectivos produtores do ambiente chamarem `report_world_fact()` ou `send_collective_chat()` com os dados observados. A existência do catálogo, por si só, não inventa nem descobre entidades que o cenário ainda não reportou.
