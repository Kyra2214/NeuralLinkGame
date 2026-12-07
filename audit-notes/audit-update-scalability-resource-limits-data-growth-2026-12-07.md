# Auditoria de escalabilidade, consumo de recursos e crescimento dos dados
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base inspecionada:** `21849637022c4ac3991dc6625dfb18de6c35a27d`  
**Escopo:** inspeção estática de execução, gravação episódica, trajetórias/traces, SQLite, expiração do chat, benchmarks e limites operacionais. Nenhum código de produção ou teste foi alterado. Nenhum teste ou benchmark novo foi executado.

## 1. Resumo executivo

O projeto já possui mecanismos úteis:
- `ExecutionBudget` limita passos, tempo, população, entidades por mundo e memória observada;
- há limite rígido opcional por `RLIMIT_AS` no Android;
- `PopulationRunner` pode executar serialmente ou em threads;
- memória coletiva usa conexão persistente, WAL e transações por rodada;
- chat tem TTL e arquivamento para depósito de experiências no fluxo A→B;
- existem benchmarks separados para motor, episódio e armazenamento.

A principal limitação é que os limites operacionais não equivalem a uma política completa de crescimento dos dados. Os registros episódicos e a trajetória são acumulados integralmente em listas, o armazenamento de observações espaciais é append-only, e exportações completas materializam grandes volumes em memória. O orçamento de RAM interrompe uma execução quando detecta excesso, mas não impede que a estrutura de dados cresça até atingir esse limite.

Foi identificado também um risco de perda de dados na expiração do chat: o código materializa no máximo 1.000.000 de mensagens antigas para arquivamento, mas apaga no SQLite todas as mensagens vencidas até o horizonte. Acima desse volume, a seleção arquivada pode ser menor que o conjunto apagado.

## 2. Achados

### R1. Registro episódico cresce linearmente com cada passo
**Severidade:** alta.

`EpisodeRecorder` mantém listas em memória para:
- eventos;
- observações;
- ações;
- traces de rede;
- trajetória.

`EpisodeRunner.step()` acrescenta observação, ação e posição ao longo da execução. Quando a rede oferece `forward_with_trace`, o trace também é registrado. Não há limite de tamanho, gravação incremental em arquivo ou política configurável de amostragem/compactação no recorder inspecionado.

Consequência: o consumo por indivíduo cresce com passos, quantidade de eventos, dimensão sensorial e tamanho do trace. O consumo agregado cresce com a soma dos históricos de todos os indivíduos ativos.

### R2. Trajetória é mantida em mais de uma representação
**Severidade:** alta.

O episódio mantém `trajectory: list[Vector2]` e o recorder mantém outra lista de posições serializáveis. Ao registrar uma geração, `ExperimentRepository.record_generation()`:
- grava o registro completo do episódio como sidecar;
- inclui novamente a trajetória na linha do indivíduo do JSON da geração;
- grava snapshot do cérebro como outro sidecar.

A duplicação aumenta memória temporária de serialização e armazenamento em disco. O histórico completo é útil para auditoria/replay, mas não precisa necessariamente ser copiado para cada índice de geração.

### R3. Registro de geração pode criar pico de RAM proporcional ao tamanho do episódio
**Severidade:** alta.

`record_generation()` chama `episode.result()`, decodifica o registro JSON, constrói listas de eventos/descobertas/trajetória, prepara sidecars e monta o documento integral da geração antes de gravá-lo.

O pico inclui objetos Python já mantidos pelos episódios, estruturas derivadas, strings JSON e buffers de escrita. Em populações maiores e episódios longos, o pico de gravação pode ser maior que a RAM observada durante o passo normal.

**Exigência:** medir pico durante fechamento/persistência da geração, não apenas durante o motor.

### R4. Observações espaciais são append-only e não têm política geral de compactação
**Severidade:** alta para experimentos longos.

A tabela `cell_observations` preserva observações e contradições por origem, episódio, tick, confiança e atributos. Há índices para consulta por célula e por autor, mas não há política geral de retenção/compactação nessa tabela.

Isso é coerente com a exigência de preservar evidências históricas, mas implica crescimento acumulativo em disco e aumento progressivo de custo de índices, backup, cópia e exportação.

**Exigência:** separar evidência canônica imutável de projeções/índices derivados compactáveis. Não apagar evidência apenas para reduzir banco.

### R5. Expiração do chat pode apagar mensagens que não foram arquivadas acima de 1 milhão
<badge color="danger">Risco de integridade</badge>

**Severidade:** crítica em escala extrema.

Em `WorldKnowledgeMemory._expire_messages()`:
1. busca mensagens antigas com `read_all_messages(..., limit=1_000_000)`;
2. entrega essa tupla ao arquivador;
3. executa `DELETE FROM collective_messages WHERE map_id=? AND message_id<=?` até o horizonte inteiro.

Se o número de mensagens vencidas até o horizonte exceder 1.000.000, a seleção enviada ao arquivador pode conter apenas o primeiro milhão, enquanto o DELETE remove todas as mensagens até o horizonte. As excedentes podem ser apagadas sem arquivamento.

O limite não deve existir como truncamento silencioso. O arquivamento e a exclusão precisam usar paginação transacional/cursor ou uma operação SQL que processe exatamente o conjunto completo antes de confirmar o DELETE.

### R6. Expiração materializa todas as mensagens vencidas em memória
**Severidade:** alta.

Mesmo abaixo do limite de 1 milhão, a expiração lê e materializa mensagens antigas numa tupla, potencialmente incluindo payload JSON. O custo de RAM e tempo de serialização cresce com o backlog. O arquivador recebe o conjunto inteiro de uma vez.

**Exigência:** arquivamento paginado e transacional, com cursor estável, idempotência e exclusão somente do intervalo confirmado. O teste precisa simular falha entre páginas e reinício.

### R7. TTL de mensagens não é política de retenção de todo o conhecimento
**Severidade:** média-alta.

O TTL de duas rodadas é configurado pelo serviço e pelo executor A→B para mensagens do chat, que são arquivadas no depósito antes de serem apagadas. Isso reduz o crescimento do canal ativo, mas não reduz por si só:
- observações espaciais append-only;
- depósito de experiências agregadas;
- registros episódicos;
- snapshots de conhecimento por geração;
- snapshots de cérebros e registros de geração.

A política de retenção de habilidades limita registros por contexto/idade em um subsistema específico. Não é uma cota global do experimento.

### R8. Exportação integral materializa o histórico inteiro
**Severidade:** alta para experimentos extensos.

`EpisodeMemoryRepository.export_json()` busca todos os episódios e constrói uma lista completa antes de serializar. `ExperimentRepository.export_json()` carrega todas as gerações e, por padrão, também todos os registros episódicos brutos num único documento.

Essas APIs são convenientes para experimentos pequenos, mas podem exigir RAM proporcional ao tamanho total do experimento, além do arquivo final. Não há variante streaming/paginada no caminho inspecionado.

### R9. Benchmark de armazenamento não mede crescimento prolongado
**Severidade:** média.

`storage_benchmark.py` compara três configurações SQLite com carga sintética, repetições e mediana. Ele mede custo por rodada e contadores de operação, o que é útil para comparar modos de conexão e sincronização.

Limites:
- cada execução remove o diretório temporário ao terminar;
- o relatório mede linhas/mensagens e tempo, não tamanho final do banco, WAL, índices, crescimento por milhão de eventos, latência de consulta em banco já grande ou custo de arquivamento/expiração;
- a carga é declaradamente sintética e não inclui o motor completo;
- não há curva de escalabilidade por população e duração no mesmo protocolo.

### R10. Benchmark completo de episódio não representa execução concorrente nem persistência
**Severidade:** média-alta.

`episode_benchmarks.py` mede um conjunto de EpisodeRunner sequencialmente e registra RSS antes/depois. Não mede paralelismo, backup, I/O de persistência ou o pico transitório durante fechamento/exportação.

O artefato versionado `bench_episode.json` contém uma medição Android ARM64 de 20 indivíduos e 300 passos por indivíduo:
- RSS antes: 30.019.584 bytes;
- RSS depois: 111.718.400 bytes;
- aproximadamente 2,834 ms por passo de agente na mediana de três execuções;
- sem reinícios de episódio.

É uma medição histórica útil daquela carga e daquele ambiente, não uma projeção linear confiável nem uma capacidade máxima do aparelho. O arquivo não registra PSS, temperatura, bateria, pico amostrado durante a execução ou persistência de geração. Não usar esses números para declarar que populações maiores cabem com segurança.

### R11. Limite de memória é amostrado, não contínuo
**Severidade:** média-alta.

`PopulationRunner.run_batch()` e o serviço ao vivo verificam RSS antes/depois de cada tick ou lote. Isso detecta excesso entre amostras, mas uma alocação transitória grande dentro do tick pode exceder o limite antes da próxima medição.

O limite rígido opcional Android usa `RLIMIT_AS`, que mede espaço virtual, não RSS, e tem requisitos de folga. O próprio código/documentação reconhece que o Android pode encerrar o processo por pressão de memória independentemente desse limite.

Amostragem de RSS e RLIMIT_AS protegem grandezas diferentes; não devem ser apresentadas como garantia absoluta de sobrevivência do processo.

### R12. Alguns limites existem no contrato, mas sua cobertura depende do caminho de execução
**Severidade:** média.

`ExecutionBudget` define limites para tamanho da população e entidades por mundo, e `EvolutionCoordinator.run_generation()` os valida. O runner de população também aplica orçamento de passos, tempo e memória. É importante preservar a aplicação em todos os pontos de entrada: execução rápida, execução ao vivo, retomada, criação de população, recuperação e execução de benchmark.

A auditoria estática confirmou validações no coordenador e verificações no serviço ao vivo. Não foi executado um teste ponta a ponta de todos os caminhos Android/CLI/retomada nesta etapa.

## 3. Modelo de custo que precisa ser medido

A carga de um experimento depende de mais que população × passos. O modelo mínimo a instrumentar é:

- **RAM ativa:** população, mundos, sensores, cérebros, memórias locais, filas, caches e históricos ainda não persistidos;
- **pico de fechamento:** serialização, JSON, sidecars, snapshot de cérebro e documento da geração;
- **disco:** episódios brutos, trajetórias, traces, eventos, observações espaciais, chat, depósito, checkpoints e índices;
- **CPU:** sensores, rede, física, eventos, consultas, consolidação, serialização e commits;
- **latência:** passo, rodada, vida, geração, checkpoint, recuperação e exportação;
- **pressão acumulada:** WAL, índices, cache, fragmentação, consultas em histórico grande e backup.

Não assumir crescimento linear até medir: caches, índices, payloads, consultas e picos de serialização podem criar mudanças não lineares.

## 4. Testes de regressão e carga propostos

Nenhum teste abaixo foi executado nesta auditoria.

1. Executar a mesma população com horizontes crescentes e registrar RAM por indivíduo-tick, bytes de episódio e tempo de fechamento.
2. Comparar 1, 4, 8, 16 e 32 indivíduos com mesma fase, seed policy e horizonte, registrando P50/P95 e pico de RAM.
3. Variar tamanho de observação e quantidade de sensores mantendo passos fixos.
4. Ativar/desativar network traces e medir diferença de RAM, CPU e tamanho do registro.
5. Medir a duplicação da trajetória entre sidecar episódico e JSON de geração.
6. Gravar uma geração longa e medir pico de RAM durante `record_generation()`, não apenas durante a simulação.
7. Inserir mais de 1.000.000 de mensagens vencidas num mapa e verificar que todas são arquivadas antes de qualquer exclusão.
8. Interromper arquivamento paginado após uma página; reiniciar e garantir que nenhum item desapareça nem seja duplicado no agregado.
9. Criar grande volume de observações espaciais e medir consulta por célula, autor e mapa após crescimento de índices.
10. Medir tamanho do banco principal, banco de chat, depósito, WAL e snapshots ao longo de gerações.
11. Comparar expiração do chat com zero, baixo, médio e alto backlog.
12. Exportar histórico grande em modo completo e streaming; medir pico de RAM e igualdade semântica dos resultados.
13. Simular RSS abaixo do limite antes do tick e acima durante o tick; documentar o atraso de detecção.
14. Validar que excesso de orçamento interrompe antes de avaliação/reprodução e preserva o último checkpoint íntegro.
15. Repetir carga em serial e paralelo, medindo RSS/PSS, throughput, latência e estabilidade térmica em aparelho real.
16. Simular encerramento abrupto durante WAL/checkpoint e verificar recuperação, integridade SQLite e ausência de perda silenciosa.
17. Executar milhares de rodadas com TTL ativo e confirmar que o volume do chat ativo permanece limitado, enquanto o depósito cresce de forma contabilizada.
18. Validar os limites de população/entidades em criação, execução rápida, ao vivo, retomada e recuperação.

## 5. Prioridade recomendada

1. **Corrigir e testar a integridade do arquivamento do chat acima de 1 milhão de mensagens.** Não permitir que DELETE ultrapasse o conjunto confirmado pelo arquivador.
2. Medir e reduzir picos de RAM na gravação de geração.
3. Evitar duplicação desnecessária de trajetória nos documentos de geração, preservando referência ao registro bruto.
4. Introduzir escrita/serialização incremental para episódios longos, mantendo replay completo quando explicitamente solicitado.
5. Separar evidência imutável de projeções compactáveis e definir política explícita de retenção por experimento.
6. Criar benchmark de crescimento de dados e backlog, incluindo tamanho do banco, WAL, índices, expiração e exportação.
7. Ampliar medição física Android com PSS/RSS, pico, temperatura, bateria, paralelismo e recuperação.

Nenhuma otimização deve descartar eventos, traces ou evidências necessárias à aprendizagem e auditoria. A solução deve reduzir duplicação e materialização, não amputar a memória do indivíduo.

## 6. Limites desta auditoria

- Inspeção estática do código na branch indicada.
- O artefato `bench_episode.json` foi lido como medição histórica já versionada; nenhum benchmark novo foi executado.
- Nenhum teste foi executado.
- Nenhum teste de carga com mais de 1 milhão de mensagens foi executado; o risco R5 decorre diretamente da diferença entre o limite de leitura e o predicado do DELETE.
- Nenhuma alteração de produção ou teste.
- Nenhum CI, PR ou merge.
- `main` permanece intocada.
