# Atualização da auditoria: eventos, chat, inventário e interação
Data: 2026-12-07
Branch: `fix/key-door-chat-stall-audit-2026-12-07`

## Escopo desta etapa

Leitura estática do código e dos testes existentes. Nenhum código de produção ou teste foi alterado. Nenhum teste foi executado nesta etapa. Nenhum CI, PR ou merge foi iniciado.

## 1. Confirmação do problema de extensibilidade no chat

Em `engine/episode.py`:

- `send_collective_chat()` aceita somente `interaction-result`, `object-property`, `npc-dialogue` e `experience-note`.
- `collective_chat_history()` mantém outra allowlist, que inclui também `green-discovery`.
- `_ingest_collective_messages()` mantém uma terceira allowlist de tipos de chat.
- O cursor `_collective_message_cursor` é avançado antes da classificação do tipo.
- Tipos que não pertencem aos caminhos reconhecidos não são colocados em quarentena nem registrados como falha de ingestão; depois que o cursor avança, não são reprocessados por aquela instância.

Consequência: adicionar um novo tipo de experiência exige alterações em vários pontos. Se uma mensagem desse tipo já estiver persistida e não reconhecida pelo consumidor, ela pode ser consumida sem virar conhecimento, sem motivo observável e sem oportunidade de reprocessamento.

A correção arquitetural não deve ser adicionar o próximo nome à lista. O envelope deve ser genérico e a classificação deve ser extensível. Tipos desconhecidos precisam permanecer recuperáveis e produzir diagnóstico explícito. Comandos operacionais e instruções espaciais continuam sujeitos a uma política de segurança separada.

## 2. Captura de eventos não equivale a aprendizagem

O barramento `engine/events.py` fornece sequência, tick, nome e payload e aceita inscrição wildcard. Isso permite observação genérica do fluxo, mas o envelope não padroniza ator, destinatário, origem causal ou identidade da experiência.

O `EpisodeRunner` ainda produz evidência coletiva a partir de conjuntos explícitos de nomes de eventos no loop de step. O caminho de publicação de resultado de interação reconhece somente `item.collected`, `door.opened` e `entity.activated`. Outros eventos podem existir no mundo e no gravador sem percorrer o mesmo caminho de aprendizagem.

`report_discovery()` é uma API separada, com exigência de state, action e consequence, e não representa por si só a ingestão automática de todo evento relevante.

Consequência: o sistema possui captura genérica e múltiplos mecanismos de memória, mas não um contrato único que ligue toda experiência relevante à memória episódica individual, interpretação, possível publicação e uso posterior.

## 3. Receber, aceitar e incorporar

O código atual distingue parcialmente essas etapas:

- A ingestão coloca mensagens reconhecidas em `collective_chat_knowledge`.
- A interpretação semântica depende de `accept_collective_semantic_message(message_id)`.
- A API exige mensagem recebida de outro indivíduo e mantém aceite idempotente.

Isso é uma base útil e deve ser preservada. Porém, o sensor semântico expõe agregados, não uma interface neural para examinar cada mensagem individual e decidir aceitar ou ignorar. A API de aceite existe, mas não foi encontrado um output neural correspondente para mensagens semânticas individuais. A decisão neural espacial existente é outro caminho e não resolve esse requisito.

A arquitetura futura deve preservar a diferença entre recebido, examinado, aceito, incorporado, corroborado, refutado e utilizado. O cérebro deve ter acesso controlado ao conteúdo relevante e poder ignorá-lo sem penalidade.

## 4. Porta, chave e inventário: fluxo real

- `ModularIndividual.create_circle()` e `create_rectangle()` adicionam um componente `Inventory`, mas a interface neural padrão continua com duas saídas de movimento.
- O contrato de ação de `ModularIndividual` aplica movimento/direção ou controle diferencial. Não há ação neural geral de interação.
- `InventoryCondition` consegue consultar o inventário do agente.
- `OpenDoorAction` verifica `DoorState.required_key_id` no inventário antes de abrir. Se a chave exigida não estiver presente, não abre.
- A abertura é executada por uma regra do `ScenarioSystem` quando a condição configurada fica verdadeira. O sistema de regras percorre condições e executa ações automaticamente. Isso não é uma decisão de interação escolhida pelo cérebro.
- Se `required_key_id` estiver vazio, a ação não exige chave.
- A chave como entidade `Collectible` e o inventário não garantem, isoladamente, que o fluxo de objetivo padrão a colete; a coleta precisa estar ligada ao mecanismo correto.
- Não foi encontrado sensor padrão que exponha ao cérebro o conteúdo do inventário.

Conclusão: a infraestrutura de estado e validação de chave no runtime é parcial e reutilizável, mas ainda não cumpre o comportamento solicitado. O cérebro precisa perceber seu próprio inventário, perceber oportunidades de interação sem receber a associação secreta chave-porta e escolher tentar interagir. A resolução do mundo então verifica capacidade, proximidade, requisito e consequência. Coletar a chave apenas habilita; não abre automaticamente.

## 5. Validação de referências chave-porta

Em `domain/phase_validation.py::_validate_references()`:

- Porta sem `key_id` passa sem exigir chave.
- Uma chave pode satisfazer várias portas.
- IDs duplicados de chave não são rejeitados.
- Chaves sem porta correspondente não são rejeitadas.
- Há duas verificações separadas de referência de chave, parcialmente sobrepostas.
- A primeira usa default `main-key` ao comparar chaves; a segunda só verifica `key_id` explicitamente presente.

A validação deve operar sobre o conjunto completo de entidades e verificar integridade e unicidade dos pares, sem inferir associações ambíguas. O editor Android e os codecs precisam compartilhar o mesmo contrato, para que uma fase inválida não seja salva e só falhe no runtime.

## 6. Lacunas nos testes existentes

Os testes atuais verificam componentes isolados:
- `test_open_door_requires_key_and_emits_once` prova que a ação de runtime exige chave.
- `test_inventory_condition_looks_at_the_acting_agent` prova a consulta da condição.
- `test_pickup_and_drop` cobre transporte de objetos carregáveis.
- `test_collective_chat.py` cobre mensagens estruturadas, persistência entre vidas, direcionamento e rejeição de comandos de movimento.

Não foi encontrado teste de ponta a ponta que prove simultaneamente:
1. indivíduo percebe e coleta a chave;
2. inventário é observado pelo cérebro;
3. indivíduo chega à porta;
4. cérebro escolhe uma ação de interação;
5. sem chave a interação falha com evidência;
6. com a chave a interação abre a porta;
7. a abertura não ocorre automaticamente ao coletar;
8. a experiência percorre o pipeline universal e pode ser aceita/ignorada por outro indivíduo;
9. nenhuma observação ou mensagem revela a associação secreta ou dados de B.

Também não foi encontrado teste de mecânica inédita que percorra o pipeline sem adicionar o nome do evento a allowlists em vários arquivos.

## 7. Matriz adicional de regressão proposta

- Tipo de evento novo, não conhecido previamente, capturado e classificado sem editar consumidor por nome.
- Tipo desconhecido não é descartado ao avançar cursor; falha/pendência é observável e reprocessável.
- Evento com ator, origem, alvo e consequência mantém identidade/proveniência até a memória individual.
- Evento operacional não é publicado automaticamente como descoberta coletiva.
- Mensagem recebida pode ser examinada e ignorada; ignorada não entra na memória semântica aceita.
- Aceite individual incorpora somente o conteúdo aceito.
- Alegação isolada não recebe confiança de fato corroborado.
- Evidências independentes fortalecem hipótese; evidência contraditória pode enfraquecer/refutar.
- Inventário próprio é observável, mas não expõe associação chave-porta nem informação de B.
- Interação é uma saída neural explícita e não altera o movimento de forma acidental.
- Coletar chave não abre porta.
- Interagir na porta sem chave falha; com a chave correta funciona.
- Pares múltiplos e independentes funcionam; IDs duplicados, chaves órfãs e portas sem associação são tratados pela validação.
- A mesma integridade é imposta pelo editor, codec, validador e runtime.
- Experiência de teleporte, ferramenta, NPC e entidade nova percorre o mesmo contrato universal.
- Reinício de experimento não importa conhecimento de outra experiência.

## 8. Próxima ordem de trabalho

1. Fechar o mapa de persistência, cursores, retenção, proveniência e falhas do conhecimento individual/coletivo.
2. Especificar o contrato universal de experiência e a política de mensagens desconhecidas.
3. Definir testes de regressão de ponta a ponta antes de implementar o pipeline.
4. Só então implementar o contrato universal, consulta neural/aceite e ação de interação.
5. Integrar chave-porta no mesmo contrato, sem uma exceção especial.
6. Revalidar a proteção de B e o isolamento entre experimentos.

**Status:** auditoria estática adicional concluída; implementação e execução de testes continuam pendentes de autorização.
