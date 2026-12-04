# Auditoria da Fase 15: memória individual e memória coletiva

**Data:** 2026-12-04  
**Branch:** `main`  
**Checkpoint:** CP-103  
**Base:** CP-102

## Cobertura confirmada

- A memória episódica preserva resultado, score, métricas, transições, snapshots e registro do episódio. O repositório não compartilha episódios entre indivíduos: consultas são filtradas pelo próprio `individual_id`.
- A memória individual por slot separa referências herdadas, snapshots de fatos recentes do pai vivo, conhecimento local e evidências locais append-only.
- No nascimento, `load_inheritance()` carrega uma vez referências consolidadas e snapshot dos fatos ainda não consolidados do pai. Os payloads ancestrais não são copiados em massa para o banco do filho.
- Na morte/encerramento, `consolidate_and_release()` consolida fatos e evidências no banco de herança, registra um lote determinístico, limpa o slot somente depois do commit e permite recuperação de lotes confirmados após interrupção.
- A memória coletiva deduplica por fase, revisão, contexto e ID da descoberta. Candidatos não são consultáveis pelo agente; validação exige duas identidades individuais distintas com state/action/consequence próprios. Repetições do mesmo indivíduo não contam como segunda fonte.
- A primeira descoberta global validada cria uma reivindicação idempotente de +2 para a primeira evidência. O autor pode já ter morrido; a aplicação tardia é feita antes da avaliação/seleção quando ainda na geração e permanece registrada em log.
- A consulta ao agente entrega somente fatos validados no contexto exato e remove recursivamente estados sensoriais, ações, vetores, coordenadas, posições, direções e rotas.
- O chat usa TTL de duas rodadas, leitura contínua no executor A→B e arquivamento antes da expiração. O depósito e o catálogo de descobertas ficam em um arquivo auxiliar por experimento para não disputar a transação de rodada da herança/chat.
- O modo de memória do executor A→B usa dez indivíduos ativos por padrão. O gerenciador 2+X controla dois bancos centrais e X slots individuais; o executor mantém adicionalmente o banco local do experimento `collective.sqlite3`.

## Defeitos encontrados e corrigidos

### CP-103.1 — importação podia fabricar status validado

`CollectiveMemory.import_json()` confiava no status `validated` recebido no JSON. Um arquivo poderia declarar uma descoberta validada sem duas fontes individuais distintas ou com evidências sem state/action/consequence.

Correção:
- Exigir fase, descoberta e contexto não vazios.
- Validar JSON e campos de cada evidência marcada como confirmação independente.
- Exigir pelo menos dois indivíduos distintos e state/action/consequence próprios para aceitar um registro exportado como validado.
- Testes de regressão adicionados; não executados.

### CP-103.2 — importar dois candidatos não promovia a descoberta

A importação era idempotente, mas não recalculava o estado depois de juntar evidências. Dois bancos com um candidato cada podiam continuar candidatos mesmo após reunirem duas fontes independentes.

Correção:
- Após inserir evidências, recalcular as fontes independentes e promover candidato quando o limiar for alcançado.
- Criar histórico de validação e reivindicação única de +2 atribuída à primeira evidência.
- Repetir a importação não duplica recompensa nem evidência.

### CP-103.3 — promoção podia preservar payload incompleto

Um candidato inicial não elegível podia deixar um payload sem state/action/consequence. Quando evidências independentes posteriores promoviam o registro, o payload incompleto permanecia como versão consultável.

Correção:
- Na promoção, reconstruir o payload a partir da primeira evidência independente completa quando o payload original estiver incompleto.
- Teste de regressão adicionado; não executado.

## Limites e decisões preservados

- O banco auxiliar `collective.sqlite3` permanece isolado do banco de herança porque a validação coletiva escreve durante as vidas e não deve bloquear a transação por rodada da memória espacial.
- O depósito de chat é idempotente por cursor; o arquivamento periódico é mantido como recuperação adicional.
- Conhecimento espacial genérico herdado ainda não tem um sensor neural específico por tipo/contexto; os sensores contextuais existentes não recebem comandos ou coordenadas de destino.
- A validação semântica de regras não é inferida por colisões ou repetição; produtores explícitos continuam necessários para eventos não cobertos.
- Nenhum teste, build, benchmark ou experimento foi executado nesta etapa.

## Decisão

A infraestrutura principal de memória individual/coletiva está implementada. CP-103 reforçou a integridade de importação, merge e promoção de descobertas. A Fase 15 permanece parcial (`[~]`) até validação final e demonstração empírica de utilidade das heranças nas decisões e resultados dos descendentes.

**Próximo submódulo:** auditoria da Fase 16, curriculum e generalização.
