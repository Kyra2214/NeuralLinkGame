# Atualização da auditoria: persistência, recuperação e confiança
Data: 2026-12-07
Branch: `fix/key-door-chat-stall-audit-2026-12-07`

## Escopo

Inspeção estática dos módulos de memória, configuração dos executores e testes de ciclo de vida. Nenhum código de produção ou teste foi alterado. Nenhum teste foi executado nesta etapa. Nenhum CI, PR ou merge foi iniciado.

## 1. Arquitetura de armazenamento encontrada

O código implementa uma arquitetura de memória distribuída em camadas:

- Banco individual: `local_knowledge`, `local_evidence`, snapshots herdados, evidência semântica interpretada e habilidades.
- Banco de herança: `knowledge_records`, `knowledge_evidence`, referências por indivíduo e `consolidation_batches`.
- Banco de chat: mensagens coletivas com ID crescente, remetente, geração, episódio, tick, tipo, payload e destinatário.
- Banco auxiliar por experimento: descobertas globais e depósito de experiências discretas/agregadas.
- Banco de conhecimento espacial: observações de células e mensagens coletivas, conforme a configuração do executor.

A evidência individual é append-only em `local_evidence`; a consolidação usa hash de evidência e evita duplicação. O conhecimento consolidado mantém origem, geração, episódio, tick, resultado e evidência. O mecanismo de consolidação tem estado próprio e só limpa/libera o slot após registrar a consolidação.

Isso é uma base útil para o contrato universal. Não é necessário substituir a arquitetura 2+X por uma coleção arbitrária de bancos. O necessário é padronizar a experiência e garantir transições verificáveis entre essas camadas.

## 2. Lacuna de recuperação do TTL após reinício

Em `WorldKnowledgeMemory`:

- `_round_marks` é mantido somente em memória do processo.
- `configure_message_lifecycle()` reinicializa as marcas apenas para mapas que já estão presentes no dicionário em memória.
- `_track_map()` adiciona um mapa somente quando uma mensagem é publicada ou enfileirada naquela instância.
- `_expire_messages()` percorre somente os mapas que estão em `_round_marks`.

Consequência: depois de reiniciar o processo, mensagens antigas continuam no SQLite, mas a instância nova não reconstrói automaticamente os mapas que precisam de expiração. Configurar TTL não consulta os mapas já existentes. Se um mapa persistido não receber uma nova publicação nessa instância, ele pode nunca voltar a entrar no ciclo de expiração.

Os testes de TTL cobrem publicação, rodadas seguintes, arquivamento, falha do arquivador e cursor após exclusão, mas não cobrem fechar/reabrir o processo com mensagens pendentes e continuar o TTL.

**Regressão necessária:** publicar mensagem, fechar a instância, reabrir o mesmo banco, reconfigurar o ciclo de vida, avançar as rodadas e comprovar que a mensagem antiga é arquivada e expirada sem depender de nova publicação. O progresso do TTL precisa ser persistido ou reconstruível de forma determinística.

## 3. Arquivamento em bancos separados

Há dois modos de configuração:

- O teste 2+X configura chat e depósito no mesmo arquivo SQLite. Nesse caso, `archive_in_transaction` permite arquivar e excluir na mesma transação.
- O caminho de sessão de `CoreService._new_session()` cria `world-knowledge.sqlite3` e `experience-deposit.sqlite3` separados e usa uma função lambda que chama `deposit.archive()`. O executor A→B também usa um depósito separado do banco de chat.

No modo de arquivos separados, arquivamento e exclusão não são uma única transação SQLite. A operação de depósito tem cursor persistente e é idempotente, e a mensagem original permanece no chat até a exclusão. Isso reduz o risco de perda, mas a recuperação depende da ordem e da repetição segura após interrupção entre os dois commits.

**Regressões necessárias:**
- Falha antes do commit do depósito: mensagem original permanece e pode ser arquivada na tentativa seguinte.
- Depósito confirmado e processo interrompido antes da exclusão: repetição não duplica evidência e a mensagem pode ser excluída com segurança.
- Exclusão só acontece depois de o cursor durável confirmar que a mensagem foi tratada ou explicitamente classificada como descartável.
- Estado e motivo de mensagens excluídas intencionalmente ficam auditáveis.

Não assumir que a presença de WAL, por si só, torna dois arquivos atomicamente consistentes.

## 4. Depósito durável aceita tipos novos, interpretação semântica não

`CollectiveExperienceDeposit.archive_in_transaction()` arquiva tipos não excluídos como eventos discretos, sem exigir uma allowlist positiva de tipos. Isso é extensível e evita perder imediatamente um evento novo no arquivamento.

Entretanto, `SemanticKnowledgeMemory.interpret()` reconhece tipos específicos (`area-discovery`, `object-property`, `interaction-result`, `npc-dialogue`, `experience-note`, `green-discovery`) e retorna `None` para os demais.

Consequência: um evento novo pode chegar ao depósito durável, mas não se torna automaticamente uma experiência semântica consultável pelo indivíduo. A etapa de interpretação ainda depende de nomes de mensagem e não de um contrato genérico de experiência + classificador extensível.

O futuro pipeline deve arquivar o envelope universal e permitir classificadores/interpretadores extensíveis. Um tipo ainda não interpretado precisa continuar preservado como experiência não classificada, com estado pendente e diagnóstico, em vez de desaparecer ou ser promovido a conhecimento factual.

## 5. Confiança sem corroboração suficiente

Em `SemanticKnowledgeMemory.interpret()`, a confiança inicial gravada é 0.5 apenas para resultados `partial`, `unknown` ou `uncertain`; os demais resultados recebem 1.0. Isso inclui um único relato de sucesso ou falha.

A consulta `query_relation()` calcula a taxa de sucesso sobre os resultados reconhecidos. Assim, uma única mensagem relatando sucesso pode produzir confiança 1.0 para a relação, sem confirmação independente. A proveniência do remetente é guardada, mas a métrica não distingue confiança no relato, confiança na classificação e força da hipótese sustentada por evidências independentes.

Isso não atende ao requisito de que uma alegação isolada seja hipótese, não fato estabelecido.

**Contrato de confiança necessário:**
- Separar autenticidade/proveniência do relato, confiança na interpretação e suporte empírico da hipótese.
- Um relato isolado pode iniciar uma hipótese, mas não deve marcar relação como validada.
- Evidências do mesmo remetente/mesma experiência não contam como corroborações independentes.
- Evidências independentes concordantes aumentam suporte; evidências contraditórias reduzem suporte ou marcam disputa.
- Falhas e sucessos devem permanecer disponíveis como evidência, não ser apagados pela média.
- O cérebro pode consultar hipótese e evidências, mas não recebe como fato uma relação apenas porque uma mensagem foi aceita.

## 6. Testes atuais e lacunas

Já existem testes de:
- TTL e arquivamento antes da exclusão;
- falha de arquivador mantendo mensagem;
- cursor monotônico após exclusão;
- depósito idempotente;
- linha de base congelada no cursor de nascimento;
- herança e consolidação de evidências;
- integridade de hashes;
- persistência de conhecimento semântico e proveniência.

Ainda faltam testes para:
- retomada de TTL após reinício do processo;
- interrupção entre commit do depósito externo e exclusão do chat;
- evento novo arquivado, preservado como não classificado e reprocessado posteriormente;
- interpretação genérica sem allowlist por nome;
- um único relato de sucesso não produzir confiança de fato corroborado;
- duas fontes independentes alterarem suporte de hipótese;
- contradição posterior reduzir suporte sem apagar a evidência original;
- falha de persistência/arquivamento produzir estado observável e recuperável;
- garantia de que nenhuma mensagem, baseline, sensor ou herança inclua coordenadas, vetores, rotas ou informação privilegiada de B.

## 7. Prioridade arquitetural atualizada

1. Envelope universal de experiência com identidade, ator, origem, tick, entidades, contexto, resultado e evidências.
2. Estado persistente de processamento: capturado, registrado, classificado, pendente, arquivado, interpretado, aceito, rejeitado, corroborado/refutado e consolidado.
3. Recuperação idempotente após falha ou reinício, com cursor e progresso persistidos.
4. Interpretadores extensíveis que preservem eventos desconhecidos sem promoção automática a fatos.
5. Modelo de confiança que separe relato, interpretação e corroboração independente.
6. Consulta neural e decisão individual de aceitar/ignorar.
7. Consolidação/herança preservando evidências e isolamento entre experimentos.
8. Só depois, conectar interação neural, inventário e chave-porta ao mesmo contrato.

**Conclusão:** o armazenamento tem mecanismos sólidos de proveniência, idempotência e consolidação, mas o pipeline ainda não é universal nem completamente recuperável após reinício. O ponto mais importante desta etapa é que persistir uma mensagem não significa interpretá-la, corroborá-la ou torná-la utilizável pelo cérebro.
