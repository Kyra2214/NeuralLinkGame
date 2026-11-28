# NeuralLinkGame: retomada de sessão

**Atualizado em:** 2026-11-28  
**Branch autorizada:** `main`  
**Último checkpoint publicado:** HEAD da branch `main`; este arquivo é atualizado no próprio commit de retomada.

## Estado real

- Repositório: `Kyra2214/NeuralLinkGame`.
- Roadmap oficial: `docs/ROADMAP.md`, fases 0 a 23.
- Fase 0: especificação documental concluída.
- Fases 1 a 13: implementação-base escrita em diferentes graus; integração e validação final ainda pendentes conforme o roadmap.
- Fase 14: implementação-base do ciclo evolutivo escrita e conectada; integração/validação final e evidências experimentais continuam pendentes.
- Fase 15: memória episódica e coletiva implementadas em base funcional; replay coletivo exato integrado à decisão; coletas de itens (`item.collected`) abertura de portas (`door.opened`) e ativação de entidades (`entity.activated`) pelo agente agora alimentam descobertas com estado/ação/consequência; faltam produtores semânticos adicionais, generalização de memória e consolidação da validação.
- Fases 16 a 23: ainda não iniciadas.
- Percentual global: não calculado. Não há base honesta para declarar percentual sem inventariar e validar todos os critérios.
- Nenhum teste, build ou bateria de validação foi executado nesta sequência. Tudo permanece reservado para depois de 100% da implementação.

## Fase 14: evolução

Implementado:
- `evolution/evaluation.py`: ranking por score e métricas secundárias separadas; conclusão, sobrevivência, mortes, erros, passos e novidade genética.
- `evolution/selection.py`: seleção de progenitores e marcação de eliminados sem apagar indivíduos ou descobertas.
- `evolution/mutation.py`: mutação gaussiana determinística dos parâmetros.
- `evolution/breeding.py`: próxima geração, seleção ponderada e elitismo configurável.
- `evolution/diversity.py`: seleção farthest-first de até quatro progenitores geneticamente diversos entre os sobreviventes.
- `evolution/stagnation.py`: estagnação com restauração da geração exata.
- `evolution/genealogy.py`: grafo de linhagem e restauração.
- `evolution/reporting.py`: relatórios e tendências entre gerações.
- `evolution/coordinator.py`: ciclo de execução, avaliação, seleção, reprodução, histórico, genealogia e checkpoints.
- `persistence/generation_checkpoint_repository.py`: salvamento atômico, validação de IDs/topologias e preservação de checkpoints existentes; checkpoints são gravados antes da geração e na fronteira seguinte.
- Checkpoints carregam também políticas de seleção, mutação, diversidade e estagnação.
- ADR-008 registra score primário, métricas de desempate, elitismo desligado por padrão e cruzamento desativado.

Pendências Fase 14:
- Integrar e validar o ciclo completo somente na etapa final.
- Fazer experimentos comparativos para avaliar parâmetros e eventual cruzamento, atualmente desativado por ADR-008.

## Fase 15: memória individual e coletiva

Implementado:
- `persistence/experience_repository.py`: memória episódica SQLite, com transições, métricas, eventos, snapshots e intercâmbio JSON.
- `memory/collective_memory.py`: descobertas contextualizadas, evidências, deduplicação por fase/revisão/contexto, estados candidate/validated/refuted/disputed, confiança, histórico de validação, busca e intercâmbio JSON.
- `memory/decision.py`: replay coletivo exato e replay episódico de transições não negativas de episódios bem-sucedidos, com fallback neural para ausência/conflito.
- `EpisodeRunner.decide()` e `PopulationRunner`: consultam memória coletiva antes da ação; o contexto pré-ação é reutilizado no registro da consequência.
- `EpisodeRunner.report_discovery()`: delega novidade à memória coletiva quando conectada e despacha imediatamente eventos explícitos para pontuação e gravação.
- `EpisodeRunner.query_collective_memory()` e `CollectiveMemory.query_for_agent()`: consultam somente fatos validados no mesmo contexto.
- `EpisodeRunner.query_episodic_memory()`: consulta o histórico persistido do próprio indivíduo.
- `EpisodeRunner.reset()` preserva os conectores de memória e o callback de persistência.
- `EpisodeRecorder` registra o UUID do episódio no JSON, mantendo a ligação entre memória coletiva e episódio original.
- Eventos explícitos de descoberta/erro são rejeitados após o encerramento para impedir mutação retroativa do resultado.
- Conclusões de objetivos e da fase geram automaticamente descobertas validadas com contexto pré-ação; outros produtores ainda dependem das regras concretas do mundo.
- `EvolutionCoordinator`: conecta a memória coletiva aos episódios, persiste cada episódio imediatamente quando o indivíduo termina e aplica reivindicações de recompensa tardia antes da avaliação/seleção.
- `CollectiveMemory`: mantém reivindicações idempotentes atribuídas à primeira evidência quando candidatos são promovidos a validados.
- `EpisodeMemoryRepository`: ajusta score histórico persistido sem duplicar recompensas.
- `ScoreTracker`: aplica recompensa tardia ao score e histórico de eventos do autor ainda presente.
- Documentação: `docs/MEMORY.md`.

Pendências Fase 15:
- Ligar regras concretas do mundo à produção de descobertas semânticas; não se deve inferir descoberta válida de qualquer movimento/colisão.
- Definir e aplicar validação semântica reproduzível para cada família de descoberta.
- Expandir o replay para estados próximos/generalização controlada e integrar memória episódica individual à decisão sem reutilizar tentativas malsucedidas.
- Integração/validação final.

## Arquivos modificados nesta sequência

- `src/neural_link_game/evolution/stagnation.py`
- `src/neural_link_game/evolution/diversity.py` (novo)
- `src/neural_link_game/evolution/coordinator.py`
- `src/neural_link_game/persistence/generation_checkpoint_repository.py`
- `src/neural_link_game/memory/__init__.py` (novo)
- `src/neural_link_game/memory/collective_memory.py` (novo)
- `src/neural_link_game/memory/decision.py` (novo)
- `src/neural_link_game/persistence/experience_repository.py` (novo)
- `src/neural_link_game/engine/episode.py`
- `src/neural_link_game/engine/population_runner.py`
- `src/neural_link_game/engine/recording.py`
- `src/neural_link_game/domain/experience.py`
- `src/neural_link_game/domain/scoring.py`
- `docs/ROADMAP.md`
- `docs/MEMORY.md` (novo)
- `docs/ARCHITECTURE.md`
- `docs/POPULATION.md`
- `docs/DESIGN_NOTES.md`
- `docs/decisions/ADR-008-evolution-v1.md` (novo)
- `docs/decisions/ADR-009-contextual-memory.md` (novo)
- `README.md`
- `CHANGELOG.md`
- `RESUME_SESSION.md`

## Commits recentes

- `0e3ea22`: restauração exata da geração de estagnação.
- `ad1bf89`: metadados completos do ciclo no checkpoint.
- `22fc9dc`: integridade e proteção de checkpoints.
- `b8c07ea`: memória coletiva contextual.
- `bd9e8ec`: memória episódica individual.
- `49589e8`, `50d8ae0`: integração de descoberta e memória com episódios/coordenador.
- `bab622f`: restauração de configurações evolutivas.
- `41ff04b`: progresso das Fases 14 e 15 no roadmap.
- `658ff94`, `3126069`, `58383a0`: documentação de memória, arquitetura e população.
- `51ff558`, `e5eaaa1`: README e changelog.
- `5bab1cf`, `654ab66`, `5effc5a`: consulta contextual validada pelos episódios.
- `96746f5`, `7b87ef9`, `86e2672`, `59bd0e2`, `929854d`, `353b8ce`: consulta à memória episódica e documentação das duas consultas.
- `db0025b`, `c5fc1fb`, `366d463`: registro inicial da limitação de recompensa em validações tardias.
- `9ff0154`, `b45ef4a`, `39aedd`, `90e5b2d`: reivindicações idempotentes e exportação/importação de recompensas tardias.
- `815c872`, `a8caa30`, `e618b78`, `ac4dbc1`, `77f2ef5`: ajuste de score episódico, histórico e aplicação antes da seleção.
- `c405544`, `d6031f7`, `cb1303a`, `edc11c6`: documentação e roadmap da recompensa tardia.
- `1c818f8`, `38f2255`, `41308af`: migração e integridade de reivindicações de recompensa.
- `83526a0`: changelog da migração de memória coletiva.
- `9bc60e5`, `20391da`: sincronização das pendências de retomada e roadmap.
- `622a6b7`, `813ab1c`, `8db7ec2`, `92f4b5c`, `dcdec94`, `ad20084`: política de replay coletivo na decisão e sua configuração.
- `213b615`, `b70832a`, `5ff8396`, `9c00595`: produtores por objetivo e contexto pré-ação consistente.
- `622a6b7`, `813ab1c`, `8db7ec2`, `92f4b5c`, `dcdec94`, `ad20084`, `87ff08f`, `e9ee18a`, `3161a14`, `41e1ea4`: replay exato de ações validadas e persistência de configuração.
- `2e4c7da`, `c17c2da`, `89b5645`, `07823bf`, `c7d603c`, `829e899`: decisões e documentação do replay contextual.
- `213b615`, `b70832a`, `5ff8396`, `9c00595`, `96f8b01`: produtores de objetivo e contexto pré-ação.
- `c68302f`, `4a4a651`, `ac85eee`, `374b1ae`, `7ba6931`: documentação do contexto dinâmico.
- `7e44443`, `a671572`, `91444ec`: estabilidade do resolvedor de contexto.
- `c68302f`, `4a4a651`, `ac85eee`, `374b1ae`, `7ba6931`: documentação de contexto dinâmico e descobertas de objetivos.
- `2e4c7da`, `c17c2da`, `89b5645`, `07823bf`, `c7d603c`: documentação da recuperação contextual e replay exato.
- `829e899`: atualização das decisões de arquitetura após integrar replay.
- `87ff08f`, `e9ee18a`, `3161a14`, `41e1ea4`: persistência das configurações, validação de ações e otimização da consulta.
- `ec5adeb`, `e08f1d5`: atualização do checkpoint de retomada.
- `0aaddd3`: histórico de validação e evidência conflitante.
- `de8f8cd`, `0c89e3e`, `4f57d10`: checkpoints de início de geração e restauração de parâmetros.
- `a4369da`, `a90e01e`, `c8fde2a`: documentação de recuperação em fronteiras de geração.
- `8d9b6b5`, `2ed41d2`, `d1d0782`: correção de elitismo e documentação da política farthest-first.
- `b5fce7e`, `e469f9c`, `6a78e11`, `14714a6`: descoberta automática ao concluir fase.
- `e309cdb`, `4e2e922`: persistência episódica imediata no encerramento de cada indivíduo.
- `96746f5`, `7b87ef9`, `86e2672`, `59bd0e2`, `929854d`, `353b8ce`: consultas individual e coletiva.
- `db0025b`, `c5fc1fb`, `366d463`: documentação da limitação de validação tardia.
- `16003bb`: atualização do estado de retomada.
- `3253e52`: preservação de integrações de memória ao reiniciar episódios.
- `72079d4`, `1a71c59`, `ab9f8b4`: identidade do episódio no registro e documentação.
- `fa6ce39`, `791388d`: proteção de resultados finalizados.
- `b01233a`, `c616095`, `77dd85c`: consultas priorizam memórias recentes sem limitar exportações.
- `d3795c1`, `46ebf69`: ADR-009 e índice de decisões de memória.
- `914bba8`, `19ae28b`, `ebcef50`, `28afef4`: ADR-008 e índice de decisões.
- `e4cfd43`, `e4d6035`, `1660da0`: preservação ativa de diversidade e restauração da política.
- `8d9b6b5`, `2ed41d2`, `d1d0782`: correção de elitismo e documentação da política.
- `b5fce7e`, `e469f9c`, `6a78e11`, `14714a6`: descoberta automática ao concluir fase e documentação.
- `e309cdb`, `4e2e922`, `28ad3a2`, `a751754`, `ce2a890`: persistência imediata dos episódios e atualização documental.
- `4eddeaf`, `48cf5e0`, `b6c98b0`, `634f950`: ADR, documentação e roadmap da política farthest-first.
- `c49cc84`, `f8998b2`: fechamento correto de conexões SQLite.
- `250ea41`, `8541b49`, `0541787`: evidências obrigatórias para validação e exportação completa da memória episódica.
- `b2ca033`, `30e179d`: verificações de topologia e integridade do ranking.

## Estado atualizado após os últimos checkpoints

- Fase 15 recebeu produtores semânticos adicionais: `item.collected`, `door.opened` e `entity.activated`, todos vinculados ao agente e com evidências pré-ação. Eventos de porta/ativação são emitidos apenas quando o estado realmente muda. Fase 15 permanece com integração/validação final pendente.
- Fase 16 iniciada: `src/neural_link_game/curriculum/variants.py`, `curriculum/routes.py` e `curriculum/__init__.py` implementam variações determinísticas de posição da chegada e geometria de elementos por dificuldade, preservando IDs lógicos e metadados de origem.
- `docs/CURRICULUM.md` documenta a API e limitações. `AlternativeRouteGenerator` gera corredores alternativos por deslocamento de obstáculos; `PhaseDatasetSplitter` separa treino/avaliação agrupando variantes por fase-fonte. `NovelPhaseGenerator` agora cria layouts inéditos por reposicionamento determinístico de obstáculos, preservando um corredor livre no segmento início-chegada. `DifficultyScheduler` agora ajusta gradualmente o nível pela taxa de sucesso e serializa seu estado, mas ainda não está conectado ao coordenador. Retenção e transferência ainda não foram implementadas.
- Últimos commits desta sequência: `6cea462`, `484e2e9`, `b095a1d`, `8ca5617`, `abbd575`, `a5a73ae`, `c5dae04`, `62c402a`, `43b1fdd`, `b69b14b`, `f139e9c`, `d77e614`, `e0077bc`, `5171d58`, `8f9dd83`, `bc9bc4b` e os commits de documentação subsequentes.

## Próximo submódulo obrigatório

Continuar na Fase 16: conectar o scheduler ao orquestrador de treinamento; em seguida implementar retenção e transferência de habilidades. A navegabilidade das variantes de corredor será verificada na etapa final. Não executar testes/builds até concluir todo o roadmap.

## Restrições permanentes

- Não executar testes, builds ou validações até 100% da implementação do roadmap.
- Não declarar integração ou comportamento validado sem evidência.
- Não gerar ZIP; o GitHub é o checkpoint.
- Trabalhar somente na branch `main`, sem force push e sem sobrescrever trabalho existente.
- Após cada submódulo, atualizar roadmap, changelog e retomada, publicar commit e continuar.
