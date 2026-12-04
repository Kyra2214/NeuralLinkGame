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

