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

A classificação e a inserção da evidência são transacionais. A primeira ocorrência contextual retorna `True`, mas permanece como candidata e não é disponibilizada ao cérebro. A promoção para `validated` exige evidências elegíveis de pelo menos dois indivíduos distintos; repetição do mesmo indivíduo não conta como segunda fonte. A consulta do agente só expõe o registro depois da promoção. A recompensa +2 é criada uma única vez e atribuída à primeira evidência, não ao segundo confirmador. A memória não consulta score, status de vida ou flag de eliminação do autor.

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

O `EpisodeRunner.report_discovery()` aceita o classificador conectado pelo `EvolutionCoordinator`. Quando a memória coletiva está configurada no coordenador, a novidade é decidida pelo repositório, não pelo booleano fornecido pelo chamador. O método de episódio registra uma confirmação observacional elegível, mas não valida sozinho a descoberta: a memória exige duas fontes individuais distintas no mesmo contexto. O método direto também permite registrar evidências não elegíveis com `validated=False`. Com memória conectada, o EpisodeRunner produz descobertas automaticamente para célula nova, item coletado, porta aberta, entidade ativada, objetivo concluído e solução da fase. A solução permanece candidata até uma segunda confirmação independente. Outras interações sem produtor automático continuam exigindo chamadas explícitas das regras.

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
- `import_json()` importa de forma idempotente, sem duplicar IDs de registros ou evidências. A importação exige duas fontes individuais distintas e evidências próprias completas para aceitar status `validated`; ao juntar candidatos de bancos diferentes, recalcula a validação e cria a reivindicação única de +2 para a primeira evidência.
- A memória episódica oferece busca por indivíduo, geração ou fase e exportação/importação JSON. `EpisodeRunner.query_episodic_memory()` disponibiliza o histórico persistido do próprio indivíduo quando o repositório está conectado.

## Recompensas de validação tardia

Candidatos podem ser promovidos a `validated` por `set_validation()` ou quando uma nova evidência validada promove um candidato existente. A memória coletiva cria uma reivindicação única de recompensa, atribuída ao indivíduo/episódio da primeira evidência. `EvolutionCoordinator.apply_pending_discovery_rewards()` aplica essas reivindicações depois do lote e antes da avaliação/seleção da geração: atualiza o `ScoreTracker`, o histórico do membro e o registro episódico persistido. A reivindicação é idempotente e acompanha a exportação da memória coletiva.

Se a validação ocorrer depois da seleção da geração, o registro histórico do autor ainda pode receber o ajuste, mas a seleção já concluída não é refeita. Se o autor não estiver mais na população atual, é necessário ter o repositório episódico conectado para atualizar seu registro; sem ele, a reivindicação permanece pendente para processamento posterior.

## Limites desta versão

- A produção automática não cobre todas as semânticas possíveis do mundo: os produtores existentes cobrem célula nova, item, porta, entidade, objetivo e solução da fase. Outras regras devem chamar explicitamente `report_discovery()` com contexto e evidências.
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

O EpisodeRunner oferece um canal de mensagens coletivo persistido em WorldKnowledgeMemory. Mensagens são append-only, identificadas por autor, geração, episódio, tick e destinatário. recipient_id=None transmite para toda a população; mensagens direcionadas só aparecem para o destinatário. Novas vidas consultam o mesmo histórico, portanto a morte do remetente não apaga suas descobertas.

A API send_collective_chat() aceita mensagens estruturadas dos tipos:

- area-discovery: área descoberta e classificação, como verde ou vermelha;
- interaction-result: objeto/ferramenta, alvo, resultado e consequência;
- object-property: propriedade descoberta de um objeto;
- npc-dialogue: diálogo, pergunta ou resposta de NPC;
- experience-note: experiência parcial, sucesso ou fracasso.

A API collective_chat_history() consulta o histórico e collective_chat_knowledge expõe as mensagens recebidas pela vida atual. O executor A/B já publica automaticamente descobertas de novas células como mensagens area-discovery; eventos observados de coleta, abertura de portas e ativação de entidades são publicados como interaction-result.

O chat compartilha fatos e evidências, não comandos de movimento nem ações para copiar. A ingestão mantém a proveniência e não descarta experiências por morte do autor. Tipos como object-property e npc-dialogue já fazem parte do protocolo para expansão do ambiente; dependem de produtores de eventos/interações próprios para serem gerados automaticamente.

**Interpretação semântica estruturada**

O módulo `SemanticKnowledgeMemory` recebe as mensagens coletivas e as converte em relações normalizadas com proveniência: sujeito, relação, alvo, resultado, contexto, consequências, autor, geração, episódio e tick. A tabela é append-only e deduplica pelo ID da mensagem, mantendo evidências de sucesso, fracasso e resultado parcial mesmo após a morte do autor.

Exemplos de consulta contextual:
- chave + porta 83 = tentativa de abrir a porta; isso não é generalizado para “chave funciona em madeira”;
- graveto + porta 83 = falha registrada, sem virar habilidade bem-sucedida;
- machado + destruição + material madeira = hipótese específica de que o machado pode destruir madeira;
- machado + monstro = evidência separada, com dano parcial e morte preservados.

`query_relation()` permite recuperar as evidências e `hypothesize_tool_material()` apresenta uma hipótese limitada ao material observado, com confiança, sucessos, falhas, parciais e proveniência. A ausência de evidência para pedra não herda automaticamente a conclusão sobre madeira.

O novo `CollectiveSemanticSensor` acrescenta quatro entradas à rede neural: presença de conhecimento, proporção de sucessos, proporção de falhas e confiança média das evidências. O cérebro recebe esses sinais antes de escolher sua ação; o sistema não reproduz a ação do indivíduo que descobriu o fato. O snapshot serializa a dimensão do sensor sem copiar o banco semântico.

**Limites desta etapa:** esses quatro sinais ainda são um resumo global da memória coletiva. A rede ainda não associa automaticamente cada entidade/material percebido no ambiente à consulta semântica correspondente, nem interpreta texto livre. A generalização contextual está disponível pela API, mas o elo entre percepção de objetos e recuperação contextual será uma próxima etapa. O protocolo aceita classificação verde/vermelha, mas o produtor automático atual ainda publica apenas novas células verdes. `npc-dialogue` é um tipo de mensagem disponível, não uma interação de NPC já ativa. Não se deve afirmar que o cérebro compreende linguagem ou que já resolve sozinho os exemplos completos da porta e do monstro.

