# Auditoria de integridade, autenticidade, isolamento e privacidade dos dados cognitivos
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base inspecionada:** `c23cc925f180b166e5626d17442ae558ac4f05bb`  
**Escopo:** inspeção estática de memória coletiva, chat, depósito de experiências, herança 2+X, snapshots, checkpoints, recuperação, importação/exportação e auditoria de integridade. Nenhum código de produção ou teste foi alterado. Nenhum teste foi executado.

## 1. Resumo executivo

Há proteções reais e úteis:
- transações SQLite e rollback em vários repositórios;
- SHA-256 de evidências e de checkpoints;
- validação de schema, referências e integridade SQLite;
- importação da memória coletiva que exige duas identidades individuais distintas e evidência de estado/ação/consequência para registros validados;
- sanitização recursiva de campos espaciais e de ação no chat principal;
- isolamento operacional por diretórios de memória próprios por experimento;
- memória individual separada e slots órfãos não reutilizados sem consolidação confirmada;
- evidência herdada deduplicada pela identidade da mensagem original, evitando contar cada receptor como uma fonte independente.

Essas proteções não equivalem a autenticidade criptográfica, classificação semântica de informação, isolamento imposto pelo schema, nem autorização de acesso. A principal lacuna encontrada é que os hashes provam consistência com o conteúdo apresentado, mas não provam quem produziu a evidência. Há também caminhos de memória que confiam no diretório fornecido e caminhos de comunicação auxiliares que não usam a mesma sanitização do chat principal.

## 2. Achados

### S1. SHA-256 detecta alteração acidental, mas não autentica a origem da evidência
**Severidade:** alta.

`CollectiveMemory` calcula `evidence_id` com SHA-256 de JSON canônico. `CollectiveMemoryIntegrityAuditor` recalcula hashes de contexto, registros e evidências. Checkpoint de geração versão 2 calcula `payload_sha256` sobre o documento canônico.

Esses mecanismos detectam corrupção ou alteração que não atualizou o hash. Porém, os hashes são públicos e não usam chave secreta, assinatura digital nem cadeia de confiança. Quem consegue editar uma exportação pode alterar payload, IDs de indivíduos e evidências, recalcular os hashes e produzir um arquivo estruturalmente consistente.

**Limite demonstrado pelo código:** consistência e integridade interna, não autoria/autenticidade.

**Exigência:** separar checksum de autenticidade. Quando a procedência externa for relevante, usar assinatura/verificação com identidade de origem confiável ou um mecanismo equivalente; preservar também a declaração explícita de que arquivos sem assinatura são não autenticados.

### S2. Importação valida duas identidades declaradas, mas não prova que são dois indivíduos reais
**Severidade:** alta.

A importação rejeita registro validado com menos de duas fontes individuais distintas, e exige estado, ação e consequência por confirmação. Isso é uma defesa estrutural correta.

Entretanto, as identidades `individual_id`, `episode_id` e os respectivos hashes vêm do próprio JSON importado. Sem assinatura ou registro confiável de origem, um documento pode declarar duas identidades inventadas e recalcular todos os hashes. Os testes existentes cobrem o caso de uma única identidade e evidência incompleta, mas não autenticidade das duas fontes.

**Classificação:** lacuna de autenticidade inferida estaticamente; nenhum arquivo malicioso foi criado nem importado nesta auditoria.

**Exigência:** a promoção importada deve distinguir evidência autenticada, evidência local confiável e evidência externa não autenticada. Duas strings diferentes não devem, por si só, provar independência real.

### S3. A privacidade coletiva depende de blacklist de nomes de campos
**Severidade:** alta.

`WorldKnowledgeMemory._sanitize_collective_payload()` e `CollectiveMemory._agent_safe_payload()` removem recursivamente nomes conhecidos como `x`, `y`, `position`, `coordinates`, `route`, `path`, `action`, `vector` etc.

Isso impede várias formas conhecidas de vazamento, inclusive em estruturas aninhadas, e há testes para coordenadas e ações. Mas uma blacklist não reconhece o significado de um valor. Coordenadas podem ser codificadas sob nomes alternativos, texto livre, arrays posicionais, identificadores que codificam posição, campos novos ou descrições semânticas. O nome do campo não prova que o conteúdo é seguro.

A sanitização atual também não é uma política semântica central compartilhada por todos os canais de memória.

**Exigência:** classificação de acesso por tipo/semântica e política de fluxo. Dados de objetivo secreto, posição, rota e sinais derivados devem carregar classificação explícita; destinos coletivos devem aceitar apenas classes permitidas. A política deve ser aplicada na origem, no armazenamento, na leitura, na exportação e na herança.

### S4. Existe um caminho auxiliar de ChatMemory que persiste e devolve payload sem sanitização
**Severidade:** média-alta, com escopo limitado.

Em `population_memory.py`, `ChatMemory.publish()` grava `payload` diretamente com JSON; `read_cycle()` devolve o JSON diretamente. Diferentemente de `WorldKnowledgeMemory.publish_message()` e `read_messages()`, esse caminho não chama `_sanitize_collective_payload()`.

A busca por chamadas no código de produção não encontrou consumidor ativo desse helper além das referências de teste/localização; portanto, não há evidência nesta auditoria de que o caminho esteja expondo B no fluxo padrão A→B. Ainda assim, é uma API auxiliar de comunicação coletiva que não herda a mesma fronteira de privacidade.

**Exigência:** aplicar o mesmo contrato universal de classificação/sanitização, ou tornar explícito e verificável que esse helper só aceita payload de uma classe diferente e não pode ser usado como canal de agente.

### S5. Isolamento entre experimentos é imposto principalmente pela escolha do diretório
**Severidade:** alta.

`PopulationMemoryManager(root)` cria `heritage.sqlite3`, `chat.sqlite3` e bancos individuais sob o root recebido. O executor A→B normal fornece diretório específico do experimento; a auditoria anterior confirmou que há override por `--memory-dir`. O schema de herança, evidência e chat não exige `experiment_id` em cada registro.

Isso significa que o isolamento normal é real quando cada execução recebe um root exclusivo, mas não é uma invariante do banco. Reutilizar o mesmo root por engano ou configurar override compartilhado pode unir herança e mensagens entre experimentos. A memória coletiva de descobertas também é criada separadamente a partir do diretório configurado.

**Limite:** não foi encontrado vazamento real no fluxo padrão. O risco é de configuração/integração.

**Exigência:** associar cada banco e registro a um identificador imutável de experimento e validar esse identificador na abertura, importação, consolidação, consulta e recuperação. Uma configuração incompatível deve falhar fechada, não compartilhar silenciosamente.

### S6. Checkpoints não carregam identidade de experimento/código autenticada
**Severidade:** média-alta.

O checkpoint registra fase/revisão, seed, configuração, metadata, população, cérebros e SHA-256. A carga verifica formato, versão, ID do checkpoint, hash, fase/revisão e consistência dos indivíduos. Isso é uma base sólida contra corrupção acidental.

Porém, o hash não autentica o produtor. O documento não exige SHA real do commit como identidade de código nem uma identidade de experimento que seja comparada com um manifesto confiável. Metadados podem declarar uma origem, mas não provam essa origem. O diário de recuperação usa schema e gravação atômica, mas não tem hash, assinatura nem validação cruzada completa com o checkpoint.

**Exigência:** checkpoint e diário devem compartilhar um manifesto verificável: experimento, execução, commit real, versão de schema, fase/revisão, configuração, seed, identidade do checkpoint e digest. A validação deve comparar com o contexto solicitado para retomada.

### S7. Snapshots de indivíduo serializam dados de estado e sensores, mas não são um envelope de proveniência/segurança
**Severidade:** média.

`IndividualSnapshot` serializa posição, movimento, saúde, inventário, sensores, geração, score e brain ID. A restauração valida o tipo/schema e os sensores suportados; o sensor de orientação ao objetivo exige `allow_goal_guidance=True` explícito. Essa barreira é positiva.

Entretanto, o snapshot não carrega `experiment_id`, origem autenticada, classificação de acesso por campo, versão semântica completa dos sensores nem política de compartilhamento. A validade estrutural do snapshot não significa que seja seguro reutilizá-lo em outro experimento ou expô-lo ao agente como conhecimento.

**Exigência:** separar snapshot físico, estado cognitivo, configuração de sensores e envelope de proveniência/acesso. Restauração deve validar o contexto autorizado e não converter metadados de observador em entradas neurais.

### S8. Memória 2+X não grava experiment_id em cada evidência; slot_id é local ao gerenciador
**Severidade:** média-alta.

Os bancos individuais guardam `slot_id` e os registros de evidência guardam indivíduo, geração, episódio e tick. O banco de herança registra indivíduo, slot, geração e lote de consolidação. O gerenciador mantém root exclusivo e evita reutilizar slots órfãos sem confirmação de limpeza.

O `slot_id` identifica um arquivo dentro daquele root, não uma identidade global de experimento. O schema não permite detectar sozinho se uma evidência foi copiada de outro experimento ou se dois roots foram confundidos durante consolidação/importação.

**Exigência:** incluir namespace imutável do experimento e da execução em evidências, referências, snapshots e lotes de consolidação; rejeitar misturas sem política explícita de transferência.

### S9. Exportação de episódios e experimentos é ampla e inclui dados brutos
**Severidade:** média.

`ExperimentRepository.export_json()` pode exportar manifesto, gerações e episódios brutos completos. `export_episode_json()` exporta o registro integral de um episódio. Isso é útil para auditoria e reprodutibilidade, mas os dados brutos incluem observações, ações, trajetória, eventos e metadata. Não há, nesse caminho de exportação, uma opção de classificação por destinatário que diferencie pacote de auditoria integral de pacote compartilhável.

A exportação em si não significa que os dados sejam enviados aos agentes, mas aumenta o risco de compartilhamento externo acidental e de reimportação como se fosse conhecimento confiável.

**Exigência:** perfis de exportação explícitos: auditoria integral, compartilhamento sanitizado e pacote de reprodução. Cada pacote deve declarar classificação, escopo, experimento de origem, integridade e autenticidade.

### S10. O depósito coletivo filtra campos, mas não aplica a mesma política semântica do agente
**Severidade:** média-alta.

`CollectiveExperienceDeposit.archive_in_transaction()` sanitiza o payload antes de arquivar eventos discretos e agregados. Mensagens dirigidas são excluídas do depósito coletivo, e ofertas espaciais/avisos são excluídos por tipo.

A política continua baseada em nomes de campos e uma allowlist de tipos excluídos. Novos tipos de evento podem entrar no depósito por padrão, e campos semanticamente sensíveis com nomes novos podem sobreviver. O depósito durável alimenta baseline de herdeiros, então o filtro é parte da fronteira de herança, não apenas de logging.

**Exigência:** classificar eventos por acesso e elegibilidade de herança. O padrão para tipo novo deve ser privado/não herdável até classificação explícita, sem exigir que cada pipeline mantenha uma allowlist paralela.

### S11. A herança preserva origem declarada, mas não uma cadeia de custódia autenticada
**Severidade:** média.

A herança guarda `original_source_id`, referências individuais, evidências e hashes. A consolidação é idempotente e a mesma mensagem coletiva recebida por múltiplos indivíduos usa identidade canônica única para não multiplicar a evidência.

Esses são controles úteis de proveniência lógica. Entretanto, `original_source_id`, `sender_id`, `episode_id` e o conteúdo da evidência não são assinados. Uma origem declarada pode ser preservada com fidelidade e ainda assim ser falsa.

**Exigência:** preservar a cadeia de custódia completa: autor autenticado, experimento, episódio, decisão/ação/evento correlacionados, origem local ou herdada, transformações de consolidação e assinatura/verificação quando houver fronteira de confiança.

### S12. Diário de recuperação é atômico, mas não prova que pertence ao checkpoint correto
**Severidade:** média.

`RunRecoveryJournal` valida schema e campos básicos, e escreve com arquivo temporário, fsync e replace atômico. O checkpoint repository valida digest e fase/revisão. Os mecanismos são separados; o diário não inclui digest do checkpoint, commit de código, experimento ou manifesto assinado que permita confirmar que o arquivo indicado é o checkpoint esperado.

A auditoria anterior também identificou ausência de fallback histórico para diário corrompido e risco de concorrência read-modify-write.

**Exigência:** diário deve referenciar digest e identidade completa do checkpoint; recuperação deve validar o par diário/checkpoint antes de retomar e preservar histórico de estados anteriores.

## 3. Contrato de segurança e isolamento recomendado

Cada registro cognitivo deve carregar, diretamente ou por envelope imutável:
- `experiment_id` e `run_id`;
- `individual_id`, `episode_id`, geração e tick;
- origem/autoria e nível de autenticação;
- classificação de acesso: privada, coletiva, observador, secreta ou outra classe definida pelo contrato;
- proveniência e transformações sofridas;
- versão do schema e do significado;
- digest de integridade e, quando aplicável, assinatura/autenticidade;
- política de retenção, exportação e herança.

Regras obrigatórias:
1. Dado privado ou secreto não se torna coletivo por renomear sua chave.
2. Tipo de evento desconhecido não é automaticamente herdável.
3. Hash válido não equivale a evidência autêntica.
4. Duas identidades textuais distintas não provam dois autores independentes.
5. Banco em diretório compartilhado deve ser rejeitado quando o contrato exigir isolamento.
6. Exportação integral não pode ser reimportada automaticamente como conhecimento confiável.
7. Snapshot de observador não pode ser confundido com percepção do indivíduo.
8. Toda transferência entre experimentos é proibida por padrão; exceções exigem declaração explícita, sanitização e proveniência.
9. Nenhum mecanismo de debug, auditoria ou recuperação pode revelar B ao indivíduo ou alimentar seu cérebro com dados do observador.
10. A mesma política deve proteger armazenamento, consulta, chat, consolidação, herança, exportação e restauração.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado nesta auditoria.

1. Alterar payload e recalcular SHA-256; confirmar que o sistema distingue checksum válido de origem autenticada.
2. Construir exportação com duas identidades inventadas e hashes corretos; confirmar que não vira corroboração autenticada.
3. Importar evidência sem assinatura; manter status não autenticado e impedir promoção automática a conhecimento confiável.
4. Tentar importar banco/exportação de outro `experiment_id`; rejeitar por padrão.
5. Abrir dois gerenciadores de experimentos diferentes com o mesmo root; falhar antes de qualquer leitura/gravação compartilhada.
6. Reutilizar `--memory-dir` já associado a outro experimento; exigir override explícito de transferência, não apenas aceitar o caminho.
7. Inserir coordenada/rota/B em campos com nomes alternativos, texto livre, arrays e estruturas aninhadas; validar política semântica, não apenas blacklist.
8. Publicar no helper `ChatMemory` payload sensível; garantir que o canal aplique a mesma política de acesso ou rejeite o tipo.
9. Inserir tipo de evento novo no depósito coletivo; confirmar que não se torna herdável automaticamente.
10. Exportar pacote integral e tentar importá-lo como memória coletiva; exigir transformação/classificação explícita.
11. Alterar checkpoint e recalcular hash; verificar distinção entre integridade e autenticidade.
12. Carregar checkpoint de outro experimento com mesma fase/revisão; rejeitar por identidade de experimento.
13. Alterar journal para apontar a checkpoint diferente; detectar divergência por digest/identidade.
14. Copiar snapshot para outro experimento; exigir validação do envelope e política de acesso.
15. Consolidar a mesma mensagem recebida por vários indivíduos; manter uma única unidade de evidência independente.
16. Consolidar evidência de dois experimentos com mesmo indivíduo/generation/episode IDs; rejeitar mistura de namespaces.
17. Verificar que exportação de observador contendo B nunca é carregada como sensor, chat, memória herdada ou percepção.
18. Interromper transferência/importação no meio; rollback integral, sem estado parcialmente confiável.
19. Remover/alterar registro de origem após herança; verificar que a referência e a evidência continuam rastreáveis ou sinalizam origem indisponível.
20. Verificar que logs de auditoria registram rejeição, motivo, origem e destinatário sem expor o próprio segredo.

## 5. Prioridade recomendada

1. Definir namespace obrigatório de experimento/execução em todos os bancos e envelopes.
2. Separar checksum de autenticidade e definir o nível de confiança de importações.
3. Substituir blacklist de privacidade por classificação semântica central, com padrão fechado para tipos desconhecidos.
4. Unificar política de acesso no chat principal, helper `ChatMemory`, depósito coletivo e herança.
5. Vincular checkpoint, diário, commit real e manifesto do experimento.
6. Definir perfis de exportação e impedir reimportação implícita de dados brutos como conhecimento.
7. Preservar cadeia de custódia nas referências e consolidações.

A implementação deve manter a regra de isolamento: experimentos diferentes não compartilham aprendizado, bancos ou contexto por padrão. A existência de um mecanismo de transferência não autoriza transferência automática.

## 6. Limites desta auditoria

- Inspeção estática da branch indicada.
- Foram lidos os caminhos de memória coletiva, chat, depósito, memória 2+X, snapshots, checkpoints, recuperação e repositório de experimentos.
- Foram consultados os testes existentes de importação, integridade, fronteiras coletivas, herança, slots órfãos e recuperação apenas para avaliar a cobertura declarada; não foram executados.
- Nenhum payload adulterado foi importado nem tentativa real de vazamento foi executada.
- Nenhum teste de segurança, isolamento entre processos ou concorrência foi executado.
- Nenhum APK foi compilado.
- Nenhum código de produção ou teste foi modificado.
- Nenhum CI, PR ou merge.
- `main` permanece intocada.
