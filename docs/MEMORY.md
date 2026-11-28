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

A chave de deduplicação combina fase, revisão, contexto e ID da descoberta. O contexto é obrigatório na classificação coletiva para impedir que um fato local seja tratado como universal. A mesma descoberta em outra fase/revisão/contexto forma outro registro. Uma descoberta reportada como validada precisa conter evidências não vazias de estado, ação e consequência; a validação posterior também rejeita registros sem esses três elementos.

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

Quando a memória coletiva está conectada ao `EvolutionCoordinator`, a política `MemoryReplayPolicy` fica habilitada por padrão com distância máxima zero. O `EpisodeRunner` consulta descobertas validadas em um contexto determinístico composto por fase, revisão e estado lógico dos objetivos antes da ação neural. O mesmo contexto pré-ação é anexado às descobertas produzidas naquele passo. Se encontrar um estado sensorial exatamente igual, com vetor de ação compatível e sem qualquer ação conflitante dentro do limite de distância, reutiliza a ação registrada. Caso contrário, mantém a ação do cérebro neural.

O evento `memory.action_replayed` registra a decisão, o ID da descoberta e a distância. O limite pode ser configurado por `memory_replay_maximum_state_distance`; o resolvedor de contexto pode ser substituído por `memory_context_resolver`, um callback que recebe o episódio e a observação. O contexto resolvido antes da ação é reutilizado ao registrar a consequência. O checkpoint persiste se o replay está habilitado e seu limite. Um resolvedor customizado é código de configuração e precisa ser fornecido novamente ao reconstruir o coordenador.

Essa camada não altera pesos, topologia ou dimensão da entrada neural. É replay conservador de estado/ação, não treinamento nem generalização. A `EpisodicReplayPolicy` também pode reutilizar transições do próprio indivíduo, mas somente de episódios concluídos com sucesso, recompensa da transição não negativa e contexto pré-ação idêntico. Tentativas malsucedidas permanecem armazenadas para inspeção, mas não são reproduzidas como ações. A memória coletiva validada tem prioridade; a memória episódica é consultada quando não há fatos coletivos naquele contexto.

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

`MemoryRetentionPolicy` controla quais registros são considerados durante o replay, sem apagar ou alterar a memória coletiva/episódica persistida. Pode limitar idade em gerações, quantidade de registros recuperados por contexto e confiança mínima; para replay episódico, considera apenas episódios bem-sucedidos por padrão. A política é aplicada no caminho de consulta do EpisodeRunner e pode ser configurada pelo EvolutionCoordinator ou por cada variante do ResearchMatrixRunner. A opção `consolidate_exact_duplicates` permite consolidar somente registros coletivos/episódios com conteúdo idêntico, mantendo IDs de origem, contagem de suporte e referência auditável no resultado de replay.

A consolidação é uma visão virtual de consulta, nunca uma reescrita do banco. O esquecimento é lógico: registros fora da janela de idade/confiança deixam de participar do replay, mas continuam disponíveis para auditoria e exportação. Não há exclusão física nem compactação destrutiva.
