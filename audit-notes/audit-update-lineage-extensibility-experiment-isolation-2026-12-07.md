# Atualização da auditoria: linhagens, consolidação tardia e extensibilidade
Data: 2026-12-07
Branch: `fix/key-door-chat-stall-audit-2026-12-07`

## Escopo e método

Inspeção estática de `PopulationMemoryManager`, `IndividualMemory`, executor A→B, criação de vidas, identificação de linhagens e testes de herança. Foram lidos os caminhos de snapshot de pai vivo, reconciliação de evidência publicada, consolidação, liberação de slots e isolamento por diretório de experimento.

Nenhum código de produção ou teste foi alterado. Nenhum teste foi executado nesta etapa. Nenhum CI, PR ou merge foi iniciado.

## 1. O ciclo de snapshot de pai vivo possui reconciliação explícita

`load_inheritance()` diferencia:
- registros canônicos já consolidados em `knowledge_records`;
- evidências canônicas consultadas sob demanda por `LazyEvidence`;
- fatos locais de um pai ainda vivo, mantidos como `live-*` em `inherited_snapshots`.

Quando um ancestral consolida depois do nascimento de um filho, o código compara os hashes das evidências do snapshot com `knowledge_evidence`, reconecta a referência canônica ao pai e evita reaplicar a parcela já publicada.

Quando apenas parte das evidências foi publicada por um descendente/ramo irmão, o código reconstrói o delta para quatro agregadores conhecidos, evitando somar novamente a parte já canônica.

Os testes existentes cobrem:
- avô vivo → nascimento do pai → consolidação do avô → nascimento do neto;
- evidência local do pai publicada por um primeiro filho e herdada por um segundo;
- snapshot com uma evidência já publicada e outra ainda inédita;
- reconstrução dos agregados dos quatro tipos suportados;
- herança transitive de memória semântica contextual em três gerações.

Esses testes são evidência de cobertura existente no repositório, não foram executados nesta auditoria.

## 2. Lacuna confirmada: merge de payload é uma allowlist fechada

`PopulationMemoryManager._merge_inherited_payload()` tem uma tabela fixa de campos somáveis para quatro tipos:
- `semantic-context`;
- `learned-skill`;
- `semantic-relation`;
- `transition-evidence`.

Para qualquer outro `kind`, `fields` vira uma tupla vazia. O método retorna uma cópia do payload atual sem incorporar o payload recebido.

O próprio teste `test_merge_unknown_kind_keeps_current_and_ignores_incoming` exige esse comportamento: o campo `extra` do payload recebido é descartado.

Impacto no ciclo de vida:
1. O sistema aceita `record_knowledge()` com tipos arbitrários.
2. O snapshot pode carregar payload e evidências de um tipo novo.
3. Ao mesclar esse snapshot com um registro existente, o payload recebido é ignorado para tipos não reconhecidos.
4. Na consolidação, `knowledge_records` usa `INSERT OR IGNORE` para a chave canônica; o payload já existente não é substituído por um payload mais novo.
5. O agregador de consolidação também só recalcula campos para os quatro tipos conhecidos.
6. As evidências podem continuar preservadas em `knowledge_evidence`, mas campos e dados do payload específico da descoberta nova não são incorporados ao registro canônico.

Portanto, a evidência bruta pode sobreviver enquanto o conteúdo estruturado da descoberta se perde na passagem entre gerações. Isso contradiz o requisito de que mecânicas e descobertas futuras possam atravessar a herança sem exigir alteração de listas internas.

A correção arquitetural não é adicionar mais tipos à tabela. É separar o envelope universal e a evidência imutável do agregador opcional específico. Para um tipo sem agregador, o sistema deve preservar e expor o payload original e sua proveniência, ou armazenar versões/evidências imutáveis, sem fingir que um agregado vazio é uma consolidação completa.

## 3. Snapshot vivo e herança canônica: o que está coberto e o que falta

O código reconcilia o caso de ancestral que consolida depois do nascimento do descendente e o caso de evidência parcialmente publicada. Os testes citados exercitam esses cenários com memória semântica e agregados conhecidos.

Ainda não há cobertura suficiente, pelos testes inspecionados, para demonstrar:
- três ou mais filhos simultâneos do mesmo pai vivo, cada um herdando o mesmo snapshot sem duplicar evidências;
- ramos irmãos consolidando em ordens diferentes e um neto nascendo entre essas consolidações;
- payload de tipo desconhecido atravessando duas ou mais gerações sem perda;
- colisão de identidade de evidência entre mensagens de experimentos distintos;
- reinício do processo com pai/filho ativo e snapshot transitório em disco, seguido de recuperação/reconciliação;
- alteração de payload para a mesma `knowledge_key` sem evidência nova, garantindo que a versão correta não seja perdida nem silenciosamente substituída.

Esses itens são lacunas de prova, não afirmações de que todos os cenários falham.

## 4. Isolamento de experimento no executor A→B

O executor normaliza `experiment_id` e usa `artifacts/{experiment_id}/memory` como diretório padrão. O diretório é recusado quando já contém dados, e existe lock interprocesso para impedir duas execuções simultâneas no mesmo diretório.

Os bancos e arquivos do executor são criados sob esse diretório:
- memória de herança e chat;
- catálogo de descobertas coletivas;
- conhecimento de mundo;
- depósito de experiências;
- arquivos auxiliares de comportamento e curiosidade.

O código permite `--memory-dir` explícito, independente do ID textual do experimento. A barreira de isolamento operacional, portanto, é o diretório exclusivo e vazio, não uma validação de `experiment_id` gravada em cada registro de herança.

A auditoria não encontrou, no caminho de criação do banco de herança, uma coluna obrigatória `experiment_id` em cada `knowledge_record` ou `individual_knowledge_ref`. Isso não prova vazamento entre execuções normais, pois o executor cria diretório exclusivo e recusa reutilização não vazia. Porém, a separação não é autoimposta pelo esquema: qualquer serviço ou consumidor que compartilhe indevidamente o mesmo diretório/gerenciador poderá misturar as linhagens.

Requisito recomendado: manter diretório exclusivo por experimento como barreira primária e adicionar identidade de escopo validada no banco/gerenciador para impedir reutilização acidental por outro executor. A identidade deve abranger fase/revisão quando a memória não puder atravessar versões de mundo. Não basta confiar apenas no nome de pasta ou em metadados do recorder.

## 5. Herança de cérebro e herança de conhecimento são canais distintos

O executor seleciona um pai para o cérebro e para a memória, chama `load_inheritance()` e expande as dimensões do cérebro herdado antes da mutação.

A expansão de entradas/saídas preserva os parâmetros existentes e adiciona dimensões para o novo contrato. Isso evita falha de shape quando a arquitetura cresce, mas não significa que o cérebro herdou compreensão das novas dimensões. As novas entradas precisam ter semântica estável, observação real e decisão treinável; expansão técnica não substitui capacidade cognitiva.

Há ainda uma questão de seleção: o executor pode usar um pai do arquivo comportamental para o cérebro, mas a memória semântica é carregada pelo `parent_memory_id` selecionado no fluxo de nascimento. É necessário garantir que o pai do cérebro e o pai da memória sejam sempre a mesma identidade, ou declarar e registrar explicitamente quando forem diferentes. Caso contrário, o indivíduo pode receber parâmetros de um ancestral e conhecimento de outro sem um contrato claro de recombinação.

A inspeção do trecho de seleção mostra que, quando o pai vem do arquivo comportamental, `parent_id` também é atualizado para o ID arquivado e passado a `_make_life()`; ainda assim, a disponibilidade de memória desse ancestral arquivado precisa ser garantida. O arquivo comportamental pode conter cérebros de vidas já encerradas, enquanto a memória individual é liberada após consolidação. A herança canônica depende de o ID ainda possuir referências no banco, o que deve ser coberto por teste explícito.

## 6. Proteção de B na fronteira da herança

A sanitização identificada anteriormente atua no conhecimento coletivo/chat. O caminho de memória individual tem outro mecanismo: `record_knowledge()`, `inherited_snapshots`, `_export_for_consolidation()` e `knowledge_records`.

A auditoria estática não encontrou uma política universal de classificação de acesso aplicada a todos os payloads antes de gravação local, snapshot, consolidação e herança. Isso deixa uma fronteira distinta da blacklist do chat: dados privados podem chegar à memória populacional por produtores que gravem diretamente em `IndividualMemory`, sem passar pelo sanitizador de mensagens coletivas.

Não foi comprovado vazamento real de B por esse caminho. O achado é ausência de uma barreira positiva universal na fronteira de persistência/herança. O contrato deve classificar o envelope e seus campos como privados do ambiente, privados do indivíduo, compartilháveis ou debug-only. Somente conteúdo autorizado deve entrar em herança consultável. Coordenadas de B, distância, direção, rota, IDs consultáveis do objetivo e descrições equivalentes precisam permanecer inacessíveis ao cérebro, inclusive após consolidação e nascimento de descendentes.

## 7. Regressões adicionais necessárias

- Tipo de conhecimento inventado no próprio teste atravessa três gerações com payload e evidência intactos, sem novo nome em allowlist.
- Tipo desconhecido com payload atualizado mescla/versioa os registros sem sobrescrita silenciosa.
- Vários filhos herdam simultaneamente o mesmo snapshot do pai vivo e preservam uma única identidade por evidência.
- Ramos irmãos consolidam em ordens distintas sem duplicação nem perda.
- Snapshot parcialmente publicado de tipo desconhecido mantém o delta e o payload integral.
- Reinício após nascimento e antes da consolidação do ancestral recupera snapshots e referências.
- Pai arquivado no BehaviorArchive pode ou não fornecer memória: comportamento explicitamente definido e testado, sem herança silenciosamente vazia.
- Pai do cérebro diferente do pai da memória é impossível por padrão ou registrado como recombinação explícita.
- Banco de herança recusa ou isola registros de outro `experiment_id`/escopo de fase.
- Payload privado contendo aliases de B é bloqueado antes de entrar em snapshot, consolidação, consulta e herança.
- Debug/observador não pode ser serializado como percepção ou conhecimento do indivíduo.
- Toda recusa de persistência/herança produz diagnóstico com motivo, sem descartar evidência silenciosamente.

## 8. Conclusão

Há uma base robusta de referências canônicas, evidências lazy, snapshots transitórios e reconciliação de consolidação tardia. A cobertura existente para memória semântica contextual entre gerações é relevante.

A principal lacuna nova é a política de merge fechada: tipos futuros são aceitos no armazenamento, mas seus payloads não são incorporados pelo merge genérico e podem ficar apenas como evidências sem o conteúdo estruturado esperado. A segunda lacuna é a ausência de uma fronteira universal de classificação de acesso na memória populacional, distinta da sanitização do chat.

**Status:** auditoria estática. Sem alterações de motor/testes e sem execução de testes.
