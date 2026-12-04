# Auditoria da arquitetura de memória e da multiplicação de evidências

**Data de abertura:** 2026-12-04  
**Branch auditada:** `main`  
**Status:** investigação em andamento  
**Escopo desta etapa:** leitura estática do código e da documentação; nenhuma alteração no motor de memória, nos bancos de dados ou nos experimentos.  
**Objetivo:** rastrear a origem, a identidade, a interpretação, a consolidação e a eventual multiplicação de evidências semânticas.

> Este documento registra o que foi observado até agora. Fatos confirmados, hipóteses e perguntas em aberto são separados deliberadamente. A existência de um teste não significa que ele tenha sido executado, e a presença de muitos registros não prova, por si só, duplicação.

## 1. Pergunta central

Durante a inspeção de um banco de experimento foram observadas quantidades muito altas de evidências semânticas, incluindo aproximadamente **1.033.678 registros do tipo `semantic-relation`** no levantamento relatado durante a investigação. Também foram observados aproximadamente **11.521 registros** em algumas categorias de conhecimento, como `spatial-cell`, `semantic-relation` e `discovery`.

A pergunta é: **em que etapa essas evidências são criadas e por que o volume pode crescer tanto?**

A investigação precisa distinguir pelo menos quatro fenômenos:

1. várias interpretações locais da mesma mensagem por receptores diferentes;
2. evidências realmente independentes, produzidas por observações diferentes;
3. múltiplas representações do mesmo fato em tabelas ou camadas diferentes;
4. duplicação introduzida por exportação, consolidação, herança, recuperação ou reprocessamento.

Esses fenômenos podem produzir contagens altas, mas não têm o mesmo significado nem exigem a mesma correção.

## 2. Princípios que orientam a auditoria

A análise respeita os princípios já descritos na documentação do projeto:

- **Memória individual e memória coletiva têm responsabilidades distintas.** A memória individual registra experiência e interpretação próprias; a memória coletiva conserva conhecimento e evidências com procedência.
- **Receber não é descobrir.** Receber, retransmitir ou herdar uma mensagem não deve ser contado como uma nova observação independente do fato original.
- **A identidade da origem deve sobreviver à propagação.** A consolidação precisa reconhecer que interpretações de receptores diferentes podem apontar para a mesma mensagem de origem.
- **Evidências independentes devem continuar distintas.** Mensagens ou observações realmente diferentes não podem ser fundidas apenas por tratarem do mesmo assunto.
- **Histórico útil não deve ser apagado para reduzir números.** A auditoria deve corrigir identidade, elegibilidade e agregação, não eliminar evidências válidas sem critério.
- **Diagnóstico antes de implementação.** Nenhuma mudança no código ou nos bancos é autorizada por este documento.

Referências de arquitetura:
- [Memória individual e coletiva](../MEMORY.md)
- [Arquitetura de memória populacional 2+X](../POPULATION_MEMORY_2_PLUS_X.md)

## 3. Modelo de dados relevante

A documentação atual da arquitetura 2+X descreve os seguintes componentes:

### 3.1 Bancos individuais

Cada indivíduo possui um banco SQLite próprio, que reúne, entre outras, as tabelas:

- `local_knowledge` e `local_evidence`;
- `semantic_contexts` e `semantic_evidence`;
- `learned_skills`;
- `interpreted_semantic_evidence`.

As interpretações de mensagens recebidas podem, portanto, existir localmente em bancos de receptores diferentes.

### 3.2 Banco central de herança

O banco `heritage.sqlite3` contém, entre outras:

- `knowledge_records`: identidade canônica e payload consolidado;
- `knowledge_evidence`: evidências com procedência;
- `individual_knowledge_refs`: referências dos indivíduos a registros canônicos;
- `consolidation_batches`: protocolo de consolidação e recuperação.

Essa separação é importante: uma linha em uma tabela individual de interpretação não é automaticamente equivalente a uma linha canônica em `knowledge_evidence`.

### 3.3 Banco de chat e banco auxiliar do experimento

A arquitetura documentada também separa o chat compartilhado (`chat.sqlite3`) e o banco auxiliar isolado do experimento (`collective.sqlite3`). Eles têm finalidades próprias e não devem ser confundidos com o banco central de herança.

**Observação:** a descrição acima vem da documentação da branch `main`. Ainda é necessário verificar se o banco analisado no experimento foi produzido exatamente por essa versão e por esses caminhos de execução.

## 4. Descobertas confirmadas até 2026-12-04

### AUD-01 — O teste de identidade MEM-01 existe na branch main

Arquivo: [`tests/test_semantic_message_evidence_identity.py`](../../tests/test_semantic_message_evidence_identity.py)

O teste simula dois receptores interpretando a mesma mensagem e verifica a consolidação como uma única evidência de origem na herança.

**O que isso sustenta:** existe uma proteção testada em código-fonte para evitar que receptores diferentes sejam tratados como autores de evidências independentes quando interpretam a mesma mensagem original.

**Limite:** a auditoria confirmou a existência do arquivo no GitHub. Não confirmou, nesta etapa, a execução do teste nem seu resultado. A cópia local do usuário não continha o arquivo no momento da comparação relatada, o que exige verificar divergência de checkout/commit.

### AUD-02 — A identidade da evidência recebida não inclui o receptor

Em `population_memory.py`, o caminho de consolidação constrói a identidade da mensagem de origem com os campos do remetente, episódio de origem e identificador da mensagem:

```python
source_message_id = (
    f"collective-message:{source['sender_id']}:"
    f"{source['episode_id']}:{source['message_id']}"
)
```

O identificador do receptor não compõe essa identidade.

**Interpretação:** dois receptores que interpretam a mesma mensagem podem gravar interpretações locais distintas, mas essas interpretações devem convergir para a mesma identidade de origem quando forem consolidadas.

Também foi localizado tratamento de hash e inserção idempotente com `INSERT OR IGNORE` no caminho examinado.

**Limite:** isso demonstra a intenção e a implementação desse caminho específico. Ainda é necessário rastrear todos os produtores e consumidores das tabelas relacionadas para concluir que não existe outro caminho de duplicação.

### AUD-03 — Há um caminho semântico de ingestão com lista explícita de tipos aceitos

Em `episode.py`, aproximadamente na região das linhas 1460–1610 da versão examinada, o filtro do caminho específico de ingestão semântica inclui:

- `green-discovery`;
- `interaction-result`;
- `object-property`;
- `npc-dialogue`;
- `experience-note`.

O tipo `world-fact` não aparece nessa lista específica.

**Conclusão limitada:** não se deve atribuir automaticamente o volume elevado de evidências semânticas à retransmissão de mensagens `world-fact) por esse caminho de ingestão.

### AUD-04 — world-fact existe em outros caminhos do sistema

A ausência de `world-fact` no filtro específico acima não significa que esse tipo inexista no projeto. Foram encontrados usos de `world-fact` em outros trechos de `episode.py`, inclusive no fluxo de publicação/tratamento de mensagens coletivas.

Na versão examinada, `semantic_knowledge.py` também não apresenta tratamento específico para `world-fact` no método `interpret()`.

**Conclusão limitada:** há uma diferença entre publicação/armazenamento coletivo e ingestão semântica por `interpret()`. A auditoria deve manter esses caminhos separados.

### AUD-05 — A documentação descreve a consolidação por identidade de origem

`docs/POPULATION_MEMORY_2_PLUS_X.md` documenta que:

- a mensagem publicada possui uma identidade única de origem;
- receptores podem manter interpretações locais;
- a consolidação preserva a identidade da mensagem original;
- o receptor não deve ser contado como novo autor;
- consolidações posteriores da mesma mensagem não devem aumentar a contagem de evidências.

Essa descrição é coerente com o teste MEM-01 e com o trecho de construção de `source_message_id` examinado.

**Limite:** documentação e código de um caminho não substituem a auditoria de todos os caminhos de gravação, migração, consolidação e recuperação.

## 5. Hipóteses ainda não confirmadas

As hipóteses abaixo orientam os próximos passos. Nenhuma deve ser tratada como causa raiz antes da coleta de evidências.

### HIP-01 — Multiplicação antes da consolidação

O volume pode estar sendo criado durante a interpretação local, antes de chegar ao banco central de herança. Para verificar, será necessário comparar a contagem e a identidade de registros em `interpreted_semantic_evidence` com as tabelas de evidência local e central.

### HIP-02 — Múltiplas representações do mesmo evento

Um mesmo evento pode ser representado em mais de uma camada (interpretação, evidência semântica, relação semântica e evidência canônica). Isso pode ser intencional, mas precisa haver uma relação de identidade/procedência que impeça contagem indevida como observações independentes.

### HIP-03 — Reprocessamento ou recuperação

Exportação, consolidação em lotes, recuperação de lotes pendentes, importação ou herança podem reprocessar dados. Os mecanismos idempotentes precisam ser examinados em conjunto, incluindo chaves, hashes, cursores e limites transacionais.

### HIP-04 — Diferença de versão entre experimento e main atual

O banco do experimento pode ter sido criado por um commit anterior ou por um caminho legado. O fato de o teste MEM-01 existir na `main` atual, mas não ter sido encontrado na cópia local relatada, torna indispensável identificar o commit que produziu o banco e comparar com a versão atual.

### HIP-05 — Volume legítimo de observações independentes

Uma contagem alta não é, isoladamente, prova de duplicação. Parte do volume pode corresponder a eventos independentes, episódios diferentes ou indivíduos diferentes. A auditoria deve preservar essas diferenças.

## 6. Plano de investigação

A ordem abaixo evita saltar diretamente para uma correção sem identificar a origem do crescimento.

### Etapa 1 — Rastrear a criação das evidências locais

Inspecionar todos os pontos de escrita em:

- `interpreted_semantic_evidence`;
- `semantic_evidence`;
- `knowledge_evidence`;
- tabelas relacionadas a `semantic-relation`, `discovery` e `world_facts`.

Para cada ponto de escrita, registrar:
- função e arquivo;
- evento que dispara a gravação;
- identidade/chave usada;
- se a operação é idempotente;
- se o receptor participa da identidade;
- procedência preservada (indivíduo, geração, episódio, mensagem e tick).

### Etapa 2 — Rastrear a transformação entre camadas

Desenhar o fluxo efetivo, baseado no código:

`mensagem recebida → interpretação local → evidência semântica local → exportação/consolidação → evidência canônica`

A sequência é uma pergunta de investigação, não uma afirmação de que todos os caminhos necessariamente passam por todas essas etapas.

### Etapa 3 — Auditar consolidação e recuperação

Examinar `_export_for_consolidation()`, `_merge_inherited_payload()`, `load_inheritance()` e o protocolo de `consolidation_batches`, verificando:
- identidade da evidência;
- hash e restrições únicas;
- comportamento em repetição;
- fusão de agregados e snapshots;
- recuperação após interrupção;
- possibilidade de dupla contagem sem duplicação física de linhas.

### Etapa 4 — Comparar versão do experimento com o repositório

Identificar o commit, a branch, o schema e a configuração usados para gerar o banco analisado. Comparar esses dados com a `main` atual e localizar quando cada mecanismo foi introduzido.

### Etapa 5 — Validar com testes e dados controlados

Somente depois do rastreamento estático:
- confirmar quais testes cobrem cada caminho;
- executar ou solicitar execução dos testes em ambiente compatível;
- construir casos pequenos com uma mensagem e múltiplos receptores;
- comparar uma mensagem retransmitida com duas mensagens realmente distintas;
- testar repetição de consolidação e recuperação;
- medir contagens antes e depois sem apagar dados originais.

## 7. Critérios para considerar uma causa confirmada

Uma causa de multiplicação só será marcada como confirmada quando houver:

1. um caminho de código identificado que cria ou duplica o registro;
2. uma identidade/chave ou condição de inserção que explique o comportamento;
3. um teste reproduzível ou evidência consistente no banco;
4. distinção explícita entre duplicação física, múltiplas representações e observações independentes;
5. avaliação do efeito sobre conhecimento, validação, herança e contagens.

## 8. Registro de execução da auditoria

| Data | Atividade | Resultado | Estado |
|---|---|---|---|
| 2026-12-04 | Inspeção da documentação de memória e arquitetura 2+X na `main` | Confirmada a separação entre tabelas individuais de interpretação e evidências centrais de herança | Concluído |
| 2026-12-04 | Verificação do teste MEM-01 | Arquivo encontrado na `main`; não foi confirmada execução | Concluído, execução pendente |
| 2026-12-04 | Inspeção da identidade da mensagem na consolidação | Identidade usa remetente, episódio de origem e message_id, sem receptor | Concluído para o trecho examinado |
| 2026-12-04 | Inspeção do filtro de ingestão semântica | `world-fact` ausente do filtro específico; tipo existe em outros caminhos | Concluído para os trechos examinados |
| Pendente | Rastrear todos os produtores de `interpreted_semantic_evidence` e `semantic_evidence` | Ainda não concluído | Aberto |
| Pendente | Rastrear transformação até `knowledge_evidence` | Ainda não concluído | Aberto |
| Pendente | Comparar commit do experimento com a `main` | Ainda não concluído | Aberto |
| Pendente | Validar hipóteses com testes e banco preservado | Ainda não concluído | Aberto |

## 9. Estado atual e decisão

**Estado:** auditoria estática parcial.  
**Causa raiz do volume elevado:** ainda não determinada.  
**Correção de código:** nenhuma proposta foi implementada.  
**Alterações nos bancos/experimentos:** nenhuma.  
**Próximo foco:** rastrear a criação de `interpreted_semantic_evidence`, a passagem para `semantic_evidence` e a consolidação em `knowledge_evidence`, verificando se o crescimento acontece antes ou durante a consolidação.

A documentação será atualizada em novos checkpoints. Adendos devem preservar o que era conhecido em cada data, distinguindo descoberta nova de correção de interpretação anterior.


## 10. Histórico recuperado da investigação do experimento exp005-open-audit (2026-12-03)

Esta seção incorpora informações da conversa de investigação de 2026-12-03. Os números abaixo são os resultados relatados naquela sessão e devem ser tratados como **snapshot da auditoria daquele experimento**, não como contagens atuais da branch `main` ou de qualquer banco em execução.

### 10.1 Snapshot dos bancos e dos indivíduos

Na inspeção do experimento `exp005-open-audit`, foram registrados:

| Origem | Contagem registrada | Observação |
|---|---:|---|
| Chat | 19 mensagens | Mensagens presentes no snapshot inspecionado |
| Memória coletiva | 8.603 discoveries | Contagem reportada na auditoria |
| Memória coletiva | 10.704 evidence | Evidências associadas à memória coletiva |
| Memória de mundo | 21.428 observations | Observações no banco de conhecimento do mundo |
| Herança | 0 consolidation batches | Nenhum lote de consolidação registrado naquele snapshot |
| Indivíduo `000000` | 3.411 local evidence | Evidências locais |
| Indivíduo `000000` | 43 local knowledge | Registros locais de conhecimento |
| Indivíduo `000000` | 20 skills | Habilidades aprendidas |

Esses números descrevem tabelas e categorias diferentes. Não devem ser somados como se fossem eventos únicos, nem interpretados automaticamente como duplicatas. A próxima etapa é cruzar IDs, hashes, origem, episódio, indivíduo e timestamps para descobrir as relações entre elas.

### 10.2 Integridade e preservação dos dados

Naquela sessão foram produzidas **15 cópias consistentes de bancos SQLite**, e todas retornaram `PRAGMA integrity_check = ok`.

O procedimento discutido usou a API de backup do SQLite (`src.backup(dst)`) para gerar cópias consistentes, em vez de simplesmente copiar arquivos enquanto havia possíveis transações em WAL. Os arquivos WAL/SHM foram tratados como parte relevante do estado em uso, pois podem conter transações ainda não incorporadas ao arquivo principal.

A orientação acordada foi preservar os artefatos originais da auditoria antes de qualquer limpeza ou reconstrução do clone. Entre os caminhos e artefatos identificados estavam:

- `artifacts/exp005-open-audit-git/`;
- `artifacts/exp005-open-audit/`;
- `artifacts/individual-logs.jsonl`;
- `exp005-open-audit.log`;
- bancos SQLite e seus arquivos auxiliares WAL/SHM, quando existentes.

Também foi observada uma estrutura duplicada de diretórios/clones (`~/NeuralLinkGame/` e `~/NeuralLinkGame/NeuralLinkGame/`), que ajudava a explicar divergências de arquivos e testes. A conversa registrou a intenção de reconstruir um clone limpo, mas somente depois de preservar os dados da auditoria.

### 10.3 Branches e divergência de versões

Na investigação foi identificada a branch de auditoria `audit/exp005-open-2100` e uma branch remota de implementação `feature/collective-world-knowledge-final`, cujo commit observado naquele momento começava por `6132942`.

A existência de diretórios duplicados e a diferença entre arquivos locais e a branch `main` atual significam que não se pode assumir que o experimento foi produzido pelo código atualmente publicado em `main`. A identificação exata do commit produtor do banco continua pendente.

### 10.4 Hipótese sobre o indivíduo 000000

Foi levantada a hipótese de que o indivíduo `000000` pudesse estar influenciando ou comandando os demais por meio da memória coletiva ou das mensagens.

**Essa hipótese não foi demonstrada.** A contagem alta de evidências locais de `000000` não prova que os outros indivíduos copiaram suas decisões, nem que o indivíduo transmitiu uma estratégia. Para responder, será necessário correlacionar:

- mensagens do chat, remetente, destinatário e horário;
- registros de interpretação de cada receptor;
- evidências locais e sua identidade de origem;
- eventos e decisões nos logs individuais;
- timestamps, episódios e gerações;
- registros de conhecimento coletivo e de mundo.

O objetivo é distinguir uma descoberta independente, uma mensagem recebida, uma interpretação local e uma evidência retransmitida. Não se deve inferir controle de comportamento apenas pela proximidade temporal ou pelo volume de registros.

### 10.5 Perguntas que vieram da auditoria experimental

A investigação de 2026-12-03 também definiu perguntas que devem permanecer no escopo:

1. As evidências locais são descobertas produzidas pelo próprio indivíduo, interpretações repetidas ou registros originados por outros indivíduos?
2. Como os 19 registros de chat se relacionam com as evidências dos bancos individuais?
3. Por que alguns indivíduos terminaram presos nas bordas do mapa?
4. Como decisões, movimentos e pontuação dos dez indivíduos se relacionam ao conhecimento coletivo disponível em cada momento?
5. Por que o banco de herança tinha zero lotes de consolidação naquele snapshot, apesar da existência de outros registros de memória?
6. O comportamento observado é consequência de aprendizagem individual, informação coletiva, limitações do ambiente ou uma combinação desses fatores?

### 10.6 Limites do que foi recuperado

Esta seção recupera os resultados e decisões registrados na conversa de 2026-12-03. Ela **não substitui a inspeção dos arquivos originais**, não reconstitui todas as consultas SQL executadas e não comprova que os artefatos continuam presentes no dispositivo ou no Dropbox.

Antes de conclusões quantitativas finais, é necessário reabrir as cópias preservadas, confirmar seus hashes/identificadores, consultar novamente as tabelas e reproduzir as contagens. Nenhum dado original deve ser apagado ou sobrescrito durante essa etapa.



## 11. Histórico ampliado da investigação de 2026-12-03 a 2026-12-04

Esta seção consolida decisões, medições e propostas discutidas nas conversas desde 2026-12-03. Ela complementa o snapshot do exp005 e a análise estática da seção anterior. Os números são registros históricos da investigação, não uma nova leitura dos bancos.

### 11.1 Inventário geral do projeto enviado para auditoria

Em 2026-12-03, o projeto completo foi enviado ao Dropbox para análise, sem empacotar tudo em um ZIP. O tamanho reportado foi aproximadamente **1,9 GB** (em outra medição, 1,877 GiB / 2.015.236.268 bytes para o conteúdo remoto).

O inventário preliminar reportado para a cópia analisada foi:

| Componente | Tamanho aproximado |
|---|---:|
| `heritage.sqlite3` | 1,7 GB |
| `collective.sqlite3` | 76 MB |
| `world-knowledge.sqlite3` | 25 MB |
| 10 bancos individuais | 69 MB |
| Logs | 20 MB |

Esses valores são aproximados e podem refletir momentos ou critérios de medição diferentes. Não devem ser somados sem conferir se os arquivos e diretórios pertencem ao mesmo snapshot. O dado mais importante para a investigação é a concentração de armazenamento no banco de herança, que motivou rastrear a geração e a consolidação de evidências antes de propor qualquer limpeza.

### 11.2 Execução exp005 e preservação da auditoria

A execução `exp005-open-audit` foi interrompida na rodada 2100. **Não foi uma conclusão natural do experimento.** O snapshot reportado na conversa continha:

| Área | Contagem reportada |
|---|---:|
| Chat | 19 mensagens |
| Memória coletiva | 8.603 descobertas |
| Memória coletiva | 10.704 evidências |
| Reivindicações de recompensa | 0 |
| Conhecimento de mundo | 21.428 observações |
| Experiência | 8.601 eventos |
| Agregados de experiência | 1.932 |
| Herança | 0 lotes de consolidação |
| Herança | 0 registros |

A auditoria também registrou dez agentes com milhares de registros e sem herança inicial naquele experimento. Esses números complementam a tabela da seção 10. Eles descrevem categorias e tabelas diferentes e não são contagens de eventos únicos.

Foi criada/considerada uma branch isolada `audit/exp005-open-2100` para preservar bancos SQLite, chat, conhecimento coletivo e mundial, dados de curiosidade e logs. A intenção era analisar decisões, movimentos, pontuação e comunicação, documentar as conclusões e só então remover a branch temporária, conforme a decisão operacional daquele momento.

**Evolução da decisão de preservação:** em conversa posterior, o usuário pediu limpeza dos dados, históricos, bancos e resultados, preservando somente código-fonte e pastas Git, e determinou que cada experimento começasse sem herança automática de dados anteriores. Essa instrução posterior altera o destino dos dados operacionais para novos experimentos. Ela não autoriza apagar evidências da auditoria antes de garantir que o histórico necessário foi preservado/documentado. O procedimento exato de limpeza deve ser tratado como tarefa separada, com escopo e confirmação próprios.

### 11.3 Divergência de clones e branches

A investigação local relatou duas cópias/repositórios aninhados (`~/NeuralLinkGame` e `~/NeuralLinkGame/NeuralLinkGame`). Isso foi associado à divergência entre arquivos presentes no dispositivo e arquivos disponíveis na branch `main`.

Também foram identificadas, naquele momento:
- branch de auditoria `audit/exp005-open-2100`;
- branch de implementação `feature/collective-world-knowledge-final`;
- commit observado na branch de implementação começando por `6132942`.

A proposta operacional foi preservar os artefatos não rastreados, reconstruir um clone limpo a partir do Git e depois restaurar apenas o que fosse necessário para a auditoria. O estado final dessa reconstrução não está confirmado neste documento. A ausência local do teste `tests/test_semantic_message_evidence_identity.py`, apesar de sua presença na `main` consultada no GitHub, reforça a necessidade de registrar o commit exato de cada clone e experimento.

### 11.4 Direção arquitetural discutida para conter o crescimento

As conversas de 2026-12-04 convergiram para uma direção de arquitetura. Esta seção separa o que foi aceito como princípio do que ainda precisa de especificação técnica.

**Direção aceita pelo usuário:**

1. **Herança básica, não cópia indiscriminada:** descendentes recebem referências e conhecimento herdável necessário, sem clonar o banco inteiro, o cérebro ou todas as memórias do ancestral.
2. **Consulta sob demanda:** o indivíduo consulta o conhecimento coletivo quando seu contexto ou necessidade justificar; não precisa carregar ou varrer todo o acervo em cada passo.
3. **Sem retransmissão automática em cadeia:** receber uma mensagem ou conhecimento não deve gerar automaticamente uma nova publicação que multiplique cópias e referências.
4. **Evitar cópias crescentes:** a arquitetura deve manter uma fonte canônica e referências estáveis, em vez de replicar o mesmo conteúdo em cada indivíduo e geração.
5. **Experimentos isolados:** cada experimento inicia sem importar automaticamente dados, herança ou aprendizagem de experimentos anteriores. Qualquer compartilhamento entre experimentos exige política explícita, não herança implícita.
6. **Separação entre cérebro individual e conhecimento coletivo:** conhecimento compartilhado não transfere pesos neurais, política de ação, trajetória ou estratégia pronta de outro indivíduo.

**Propostas técnicas discutidas, ainda sujeitas à especificação e validação:**

- manter um catálogo global canônico dentro do escopo de cada experimento, organizado por categorias/tipos de conhecimento;
- registrar a descoberta uma vez e associar confirmações independentes à mesma identidade canônica;
- não contar retransmissão, herança, repetição do mesmo indivíduo ou múltiplos receptores da mesma mensagem como novas confirmações independentes;
- consolidar o conhecimento herdável no evento de morte/encerramento da vida, com operação idempotente;
- no nascimento, carregar referências mínimas e disponibilizar consultas ao conteúdo canônico, sem copiar payloads ancestrais em massa;
- manter a memória episódica individual separada do catálogo coletivo;
- investigar uma política de escalonamento/consulta em janelas de cinco ticks, sem adotar esse intervalo como regra antes de medir seu efeito.

A proposta de validação por descoberta e confirmações independentes precisa ser reconciliada com o contrato já documentado em `docs/MEMORY.md`, que exige evidências elegíveis de pelo menos dois indivíduos distintos para promover uma descoberta coletiva. A auditoria deve decidir, com base no requisito do usuário e nos testes, se a descoberta inicial mais uma confirmação independente já satisfaz a regra ou se são necessárias duas confirmações adicionais. Não alterar essa regra por inferência.

### 11.5 Limites de aprendizagem e conhecimento entre experimentos

Foi reafirmado que a aprendizagem de um experimento não deve vazar para o seguinte. Isso inclui bancos de memória, conhecimento coletivo, evidências, estratégias e referências herdadas. O código pode manter mecanismos reutilizáveis, mas os dados de execução devem ser isolados por experimento.

A arquitetura pode oferecer compartilhamento entre indivíduos de uma mesma população/experimento, desde que:
- a informação compartilhada seja conhecimento factual elegível, não uma cópia de cérebro ou plano de ação;
- a procedência seja preservada;
- a identidade da evidência permaneça estável;
- a consulta seja contextual e sob demanda;
- a transferência não crie novas confirmações por mera retransmissão.

### 11.6 Relação entre volume, desempenho e motor neural

O usuário destacou que a prioridade do projeto é o motor/cérebro e não tornar a camada de banco de dados cada vez mais pesada. A auditoria deve, portanto, avaliar as soluções também pelo custo de leitura, escrita, consolidação e consulta por passo/indivíduo.

A redução de duplicação não pode ser obtida sacrificando:
- a aprendizagem individual autêntica;
- a independência das decisões dos agentes;
- a procedência e auditabilidade das evidências;
- a possibilidade de reproduzir experimentos;
- o isolamento entre experimentos.

A arquitetura deve evitar consultas completas ao banco coletivo em cada tick e evitar que o custo de herança cresça proporcionalmente ao número de ancestrais ou receptores.

## 12. Registro de decisões e estado de implementação

| Item | Estado registrado | Próxima validação necessária |
|---|---|---|
| Herança básica por referência | Direção aceita | Confirmar todos os caminhos de nascimento e leitura |
| Consulta sob demanda | Direção aceita | Medir consultas, latência e custo por tick |
| Evitar retransmissão automática | Direção aceita | Rastrear todos os produtores/consumidores de mensagens |
| Fonte canônica e referências estáveis | Proposta técnica | Definir identidade por categoria e migração sem perda |
| Consolidação na morte/encerramento | Proposta alinhada à arquitetura documentada | Testar idempotência, interrupção e recuperação |
| Descoberta + confirmações independentes | Regra conceitual em discussão | Resolver a contagem exata de confirmações e alinhar com `docs/MEMORY.md` |
| Isolamento total entre experimentos | Restrição explícita do usuário | Auditar caminhos de inicialização, configuração e importação |
| Consulta/janela de cinco ticks | Ideia a investigar | Benchmark antes de decidir |
| Limpeza dos dados operacionais antigos | Pedido registrado, execução não comprovada aqui | Definir escopo e preservar evidências necessárias antes de apagar |
| Alterações no código de memória decorrentes desta auditoria | Não implementadas por esta auditoria | Só implementar após causa raiz, especificação e testes |

## 13. Próxima sequência da investigação integrada

1. Fixar o commit produtor do `exp005-open-audit` e identificar o schema dos bancos daquele snapshot.
2. Reabrir os bancos preservados e reproduzir as contagens de cada tabela, incluindo o banco de 1,7 GB.
3. Rastrear produtores e consumidores de `interpreted_semantic_evidence`, `semantic_evidence`, `knowledge_evidence`, `semantic-relation`, `discovery` e `world_facts`.
4. Verificar se o crescimento vem de eventos independentes, múltiplas representações, retransmissão, herança, consolidação ou reprocessamento.
5. Comparar a arquitetura efetiva do experimento com a direção aceita em 11.4 e com a documentação 2+X.
6. Definir um contrato canônico de evidência e confirmação sem alterar dados existentes.
7. Medir o custo no motor neural e testar a arquitetura em experimento novo, isolado e reproduzível.
8. Só então propor migração ou limpeza dos dados antigos, mantendo a decisão de não importar automaticamente conhecimento entre experimentos.

**Nota de escopo:** o trabalho de implementação do roadmap que não altera nem explica a arquitetura de memória deve permanecer em seus próprios registros de checkpoint. Esta auditoria integra apenas implementações, decisões e propostas que afetam memória, evidências, herança, chat, conhecimento coletivo, isolamento de experimentos ou o custo dessas operações no motor.

## 12. Implementação iniciada: colisão de identidade de mensagem (2026-12-04)

### IMP-01 — Rejeitar reutilização conflitante de `message_id`

**Arquivos alterados:**
- `src/neural_link_game/memory/semantic_knowledge.py`
- `tests/test_semantic_knowledge.py`

**Problema confirmado no código anterior:** `SemanticKnowledgeMemory.interpret()` usava `INSERT OR IGNORE` com `message_id` como chave única local. Uma repetição idêntica era corretamente ignorada, mas uma mensagem diferente reutilizando o mesmo ID também era ignorada silenciosamente. Nesse segundo caso, o método ainda devolvia a interpretação recém-calculada, embora o banco mantivesse a primeira linha. Isso criava divergência entre o retorno da API e a evidência persistida.

**Correção aplicada:** após a inserção idempotente, o método lê a linha associada ao ID e compara remetente, geração, episódio, tick, tipo, relação normalizada, resultado, contexto, consequências e confiança. Se qualquer campo divergir, levanta `ValueError` indicando colisão de identidade. Repetições integralmente idênticas continuam aceitas sem criar nova evidência.

**Teste acrescentado:** `test_reused_message_id_with_different_origin_or_content_is_rejected`, que grava uma mensagem e tenta reutilizar o ID com outro remetente e conteúdo. O teste exige erro explícito e confirma que a evidência original permanece intacta.

**Commits:**
- Código: `a48e9df098c3c88f63989d81806327945400bf2e`
- Teste: `615a7d0355273a66e9ee626133ed9d99ebe28ddc`

**Estado da validação:** alteração e teste foram gravados na branch padrão do GitHub. A suíte não foi executada neste ambiente; portanto, o teste está adicionado, mas seu resultado permanece pendente.

**Escopo e limite:** esta correção protege a integridade da identidade dentro de cada banco individual. Ela não é apresentada como causa raiz dos milhões de registros observados e não implementa ainda o catálogo canônico global, as regras de confirmação independente ou a consolidação por referências. Esses pontos continuam sendo etapas seguintes, guiadas pelas evidências já registradas nesta auditoria.

### 12.1 Resultado do CI após IMP-01

O push do commit de código acionou o workflow Android APK, execução #539 (47326894045).

Resultado observado:
- primeira execução (#539): 622 passaram, 16 falharam, 14 subtests passaram;
- após a inclusão do teste de regressão, a execução #541 registrou 623 passaram, 16 falharam e 14 subtests passaram;
- o teste de colisão de identidade foi incluído na execução #541 e não aparece entre as 16 falhas;
- o job falhou na etapa de testes;
- as etapas de configuração Android, compilação e publicação do APK foram ignoradas por consequência;
- o teste novo de colisão de identidade não aparece entre as falhas listadas no log; a execução global, entretanto, não ficou verde.

As falhas reportadas no log incluem áreas de editor de fases, regras de cenário, integração 2+X, importação/validação de memória e comportamento de patrulha. Elas não foram alteradas por IMP-01 e precisam ser tratadas como problemas independentes até comparação com a execução-base do commit anterior. Não atribuir essas falhas à alteração sem reproduzir a suíte no commit-base.

**Decisão de validação:** não avançar para uma migração ampla do esquema ou compactação enquanto o CI geral estiver vermelho. A próxima implementação de memória deve permanecer isolada, com teste direcionado e comparação do CI contra a base para distinguir regressões novas de falhas já existentes.

## 13. Implementação IMP-02: identidade estruturada da evidência coletiva (2026-12-04)

**Arquivo alterado:** `src/neural_link_game/memory/population_memory.py`

**Problema confirmado:** a identidade canônica da mensagem coletiva era formada por concatenação textual com dois-pontos: remetente, episódio e ID da mensagem. Identificadores contendo dois-pontos podiam tornar duas origens diferentes indistinguíveis. Exemplo: remetente `origin:agent` + episódio `origin-episode` e remetente `origin` + episódio `agent:origin-episode`, com o mesmo ID, produziam a mesma string concatenada.

**Correção aplicada:** a identidade agora é serializada como objeto JSON canônico, com namespace explícito e campos separados (`sender_id`, `episode_id`, `message_id`), e então recebe SHA-256. Isso remove a ambiguidade dos delimitadores sem mudar a regra de que a mesma mensagem recebida por vários indivíduos representa uma única evidência.

**Teste acrescentado:** `test_structured_identity_keeps_colon_delimited_origins_independent`. Ele cria as duas origens que colidiam na concatenação antiga, consolida cada uma e exige duas evidências independentes para a mesma relação semântica. O teste anterior `test_same_collective_message_received_by_two_individuals_is_one_evidence` continua protegendo a deduplicação da mesma mensagem entre receptores.

**Commits:**
- Código: `76664bb88ad49d26d1fb9fb72b6f3265e0a593a1`
- Teste: `e697ce0cfdc77b83cddddfa71fd833514bd9c52c`

**Validação:** workflow Android APK #560 concluiu a suíte com **626 aprovados, 16 falhas e 14 subtests aprovados**. Os dois testes de identidade semântica (deduplicação entre receptores e separação de origens com delimitadores) não aparecem entre as falhas. O job continua vermelho por 16 falhas em outras áreas; por isso a compilação Android foi ignorada. A execução #559 também terminou com 625 aprovados e as mesmas 16 falhas.

**Limite:** IMP-02 corrige uma ambiguidade real da chave de evidência. Não altera registros históricos nem prova que essa ambiguidade tenha causado o crescimento observado dos bancos.


## 14. Herança de evidências: materialização desnecessária e consulta sob demanda (2026-12-04)

### 14.1 Comportamento confirmado no código

Arquivo principal: `src/neural_link_game/memory/population_memory.py`, método `PopulationMemoryManager.load_inheritance()`.

Ao carregar a herança já consolidada de um indivíduo, o método:

1. consulta as referências do pai em `individual_knowledge_refs` e os respectivos registros em `knowledge_records`;
2. replica somente as referências canônicas para o filho;
3. em seguida, consulta **todas** as linhas de `knowledge_evidence` dos registros herdados, em blocos de até 900 IDs;
4. converte cada linha e seu JSON em dicionários Python, acumula tudo em `evidence_by_record` e materializa uma tupla completa em cada `InheritedKnowledge.evidence`.

O passo 3 e a materialização do passo 4 fazem o custo de nascimento crescer com o histórico acumulado, mesmo quando o indivíduo precisa apenas dos agregados do conhecimento.

### 14.2 Consumidor verificado

Foram verificados os três consumidores de `inherited_records` ligados pelo executor populacional:

- `SemanticKnowledgeMemory` em `memory/semantic_knowledge.py`: seleciona `semantic-relation` e copia apenas o payload agregado; `features()` usa contagem, sucessos, falhas e confiança.
- `SemanticMemory` em `memory/semantic_memory.py`: seleciona `semantic-context` e copia apenas os agregados de contexto (contagem, soma de recompensa e contadores positivo/negativo).
- `LearningMemoryRepository` em `memory/learning_memory.py`: seleciona `learned-skill` e usa apenas os campos agregados da habilidade (ação, status, contagens, recompensa e contribuidores).

Nenhum desses três construtores lê `InheritedKnowledge.evidence`; os métodos de consulta usam os payloads agregados. O executor populacional entrega o mesmo conjunto de registros herdados aos três consumidores. A inspeção estática, portanto, não encontrou dependência funcional da tupla histórica no caminho cognitivo atualmente conectado. Ainda assim, a remoção da materialização deve ser coberta por testes de integração, inclusive para impedir regressões em consumidores futuros.

### 14.3 Caminho diferente: pai ainda vivo

O snapshot de conhecimento local de um pai ainda ativo é outro fluxo. `load_inheritance()` obtém `inherited_snapshot_records()`, compara hashes publicados e não publicados, exporta o aprendizado ainda não consolidado e persiste o snapshot no banco individual do filho.

As evidências desse snapshot participam do protocolo de consolidação e da prevenção de dupla contagem. Portanto, **não** se deve remover ou esvaziar indiscriminadamente `source_evidence`, `evidence_json` ou a comparação de hashes desse caminho. A otimização inicial deve separar a herança canônica já consolidada do snapshot transitório do pai vivo.

### 14.4 Proposta de otimização, ainda não implementada

- Manter `knowledge_records`, `knowledge_evidence` e `individual_knowledge_refs` como fonte canônica; não apagar nem compactar o histórico.
- Na herança consolidada, carregar o payload agregado e a referência/ID do registro, sem selecionar todas as evidências.
- Disponibilizar uma consulta explícita e paginada/limitada por `record_id` para auditoria ou inspeção de procedência, executada somente quando solicitada.
- Preservar inicialmente a forma pública de `InheritedKnowledge` ou introduzir uma API compatível, após verificar todos os consumidores. Não substituir silenciosamente uma tupla de evidências por um proxy ou por uma tupla vazia sem testes.
- Manter o fluxo do pai vivo e a lógica de exclusão de hashes publicados até que testes específicos demonstrem uma alternativa equivalente.
- Não alterar pontuação, decisões, cérebro, política de aprendizagem, identidade de evidência ou isolamento dos experimentos.

### 14.5 Validação obrigatória antes da implementação

1. Teste com um registro canônico e muitas evidências: carregar herança deve preservar payload, referência e acesso posterior às evidências, sem materializar o histórico no nascimento.
2. Teste de consulta sob demanda: recuperar todas as páginas/limites deve produzir as mesmas evidências, hashes e ordenação da consulta atual.
3. Teste com dois descendentes: ambos recebem a mesma referência canônica; nenhuma linha de evidência é copiada ou alterada.
4. Teste de pai vivo: evidências ainda não publicadas continuam disponíveis no snapshot e são consolidadas uma única vez.
5. Teste de regressão do sensor semântico: as quatro features herdadas devem permanecer idênticas antes e depois da otimização.
6. Testes de consolidação, recuperação após interrupção e identidade MEM-01/IMP-02 devem continuar válidos.
7. Medir tempo e memória de `load_inheritance()` com volume crescente de evidências, separando custo por número de registros de conhecimento e por número de evidências históricas.

**Estado:** gargalo de leitura confirmado; otimização documentada como proposta; nenhuma alteração de código, schema ou banco de experimento nesta etapa.


## 15. Implementação: evidências herdadas sob demanda (2026-12-04)

**Implementado na branch `audit/lazy-inherited-evidence-2026-12-04`:**

- `PopulationMemoryManager.load_inheritance()` não consulta mais `knowledge_evidence` para materializar o histórico dos registros canônicos no nascimento.
- Cada descendente continua recebendo as mesmas referências em `individual_knowledge_refs` e os mesmos payloads agregados de `knowledge_records`.
- Foi adicionada `PopulationMemoryManager.query_inherited_evidence(record_id, limit, offset)`, com ordenação determinística por geração, episódio, tick e hash, limite máximo de 1000 linhas e validação dos parâmetros.
- `InheritedKnowledge.evidence` usa `LazyEvidence`: a consulta ao banco só ocorre quando um consumidor itera sobre a proveniência. A leitura espacial foi ajustada para manter essa avaliação tardia até a consulta explícita da célula.
- Evidências do snapshot transitório de um pai ainda vivo continuam sendo mantidas no objeto e em `inherited_snapshots`; a comparação com hashes já publicados não foi alterada.
- Nenhum dado histórico foi apagado ou reescrito. Nenhuma tabela, schema de banco, pontuação, política de aprendizagem ou isolamento de experimento foi alterado.

**Testes de regressão adicionados:** criam sete evidências para um registro, verificam o proxy lazy no nascimento, recuperam as sete em três páginas e confirmam hashes distintos, ordem e validação de limites. Os testes de integração espacial também verificam que a proveniência ancestral continua acessível quando a célula é consultada.

**Validação:** teste adicionado ao CI da branch. Resultado de execução ainda pendente no momento deste registro.

**Limite da mudança:** a API de consulta sob demanda é explícita no gerenciador populacional. Os consumidores cognitivos continuam recebendo payloads agregados, sem acesso automático ao histórico.


## 16. Ajuste após CI: compatibilidade da proveniência espacial (2026-12-04)

A primeira execução do workflow Android APK (#563) apresentou 18 falhas: 16 já conhecidas em outras áreas e duas regressões novas nos testes de consulta espacial ancestral. A causa foi a remoção da materialização no nascimento sem adaptar o consumidor que solicita a proveniência de uma célula.

Correção aplicada:
- Introduzida a sequência `LazyEvidence`, que consulta `query_inherited_evidence()` somente durante iteração.
- `EpisodeRunner.spatial_map_knowledge` deixa de converter a sequência lazy em tupla durante a montagem do mapa.
- A consulta explícita `query_world_cell_knowledge()` continua materializando a proveniência solicitada, preservando o contrato observado nos testes.
- O teste de memória verifica que a herança recebe o proxy lazy e que a API paginada preserva as sete evidências.

**Validação CI #567:** 627 testes passaram, 16 falharam e 14 subtests passaram. As duas falhas espaciais introduzidas na execução #563 desapareceram; permaneceram as 16 falhas preexistentes em outras áreas. O teste novo de herança paginada e os testes de proveniência espacial passaram. A etapa de compilação do APK foi pulada porque a suíte ainda terminou com falhas.


## 17. Consolidação incremental de evidências (2026-12-04)

**Implementado na mesma branch de trabalho:**

- A reconstrução dos agregados em `consolidate_and_release()` não usa mais `fetchall()` para carregar todas as evidências canônicas de um registro.
- As linhas são percorridas diretamente pelo cursor SQLite; cada JSON é decodificado individualmente e descartado após atualizar os acumuladores.
- Foram preservadas as regras para `semantic-context`, `learned-skill`, `semantic-relation` e `transition-evidence`, incluindo contagens, somas, classificação de sucesso/falha/parcial, contribuidores, consequências e `last_seen`.
- O histórico continua append-only. Nenhuma evidência foi apagada, compactada ou reescrita; nenhuma mudança de schema, identidade, pontuação ou política de aprendizagem foi introduzida.
- Adicionado teste de regressão com múltiplas evidências para os quatro tipos agregados, verificando os valores consolidados.

**Motivação:** reduzir o pico de memória da consolidação, que antes crescia com a quantidade total de evidências históricas de cada registro. A nova passagem mantém em memória apenas os acumuladores e os dados do item atual. O custo de CPU e o tempo de leitura continuam proporcionais ao número de evidências, pois todas ainda precisam participar da reconstrução idempotente.

**Validação:** alteração enviada à branch após o CI #568. O CI anterior terminou com 627 testes aprovados e 16 falhas conhecidas; a nova alteração ainda aguarda sua própria execução automatizada. Não declarar esta otimização validada até o novo CI terminar.
## 18. Publicação coletiva voluntária por decisão neural (2026-12-04)

**Implementação inicial na branch de auditoria:**

- Adicionada a opção collective_publish_decision_enabled, desligada por padrão e ativada no executor populacional 2+X.
- Quando ativada, o cérebro recebe um sinal de contexto indicando se existe uma experiência pendente e ganha uma saída neural dedicada à decisão de compartilhar.
- Valor positivo publica a primeira experiência pendente; valor zero ou negativo retém a mensagem. A fila é limitada a 32 oportunidades e processada em ordem FIFO.
- Evidências locais do autor são registradas antes da decisão de publicação. Recusar o compartilhamento não deve apagar o aprendizado individual.
- Transições, resultados de interação e descobertas espaciais podem gerar oportunidades de publicação; mensagens continuam contendo resultados/experiências, nunca coordenadas, comandos ou trajetórias.
- Controladores externos sem saída neural preservam o comportamento de publicação anterior. A opção permanece desligada por padrão fora do executor populacional.
- Adicionados testes para opt-in/reset, publicação/recusa e retenção privada quando o agente recusa.

**Correção de compatibilidade:** a primeira CI da funcionalidade encontrou três falhas novas por cérebros/controladores de teste que não tinham a saída adicional. O fluxo foi ajustado para distinguir uma decisão neural real de um controlador externo, e os scripts de teste foram alinhados ao novo contrato. Essa correção ainda aguarda CI própria.

**Limitações em aberto:** a fila atual é limitada por quantidade, mas ainda não possui política de expiração por idade nem métricas de descarte por saturação. A decisão é binária e cobre uma oportunidade por tick; não há seleção entre múltiplas mensagens. A persistência privada depende de individual_memory estar conectado pelo executor, o que deve ser confirmado por teste de integração populacional.

**Validação:** pendente. Não considerar a comunicação voluntária concluída até CI verde, teste de integração 2+X com memória individual, e medição de impacto na taxa de publicação e no custo por tick.
