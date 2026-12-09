# Contrato de regressão — aprendizagem universal, interação e proteção de B

**Repositório:** `Kyra2214/NeuralLinkGame`  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Natureza:** especificação de testes e critérios de aceite. Não substitui os testes executáveis.  
**Regra:** nenhuma implementação pode ser considerada concluída apenas porque os exemplos atuais passaram. Os testes devem demonstrar extensibilidade com eventos e mecânicas inéditas.

## 1. Invariantes não negociáveis

1. B determina sucesso, mas não orienta direção, distância, rota, prioridade, currículo ou ritmo de exploração.
2. Captura de evento, percepção, memória, classificação, publicação, entrega, aceite, consolidação, herança e uso são estados distintos.
3. Receber não significa aceitar. Aceitar não significa comprovar. Comprovar não significa executar automaticamente.
4. Eventos desconhecidos não podem ser descartados apenas porque seu nome não está em uma lista de tipos conhecida.
5. Eventos operacionais podem ser registrados sem necessariamente serem publicados como conhecimento coletivo.
6. Toda evidência preserva origem, autor, contexto, tempo, observador, consequência e grau de confiança.
7. Conhecimento herdado mantém proveniência e incerteza. Herança não prescreve rota nem ação.
8. Experimentos permanecem isolados.
9. Nenhum caminho alternativo de configuração, snapshot, restauração, cache, trace ou sensor pode contornar a política de proteção de B.
10. Diagnóstico de estagnação não altera silenciosamente recompensas, penalidades ou regras de sobrevivência.

## 2. Contrato de evento e experiência

Cada ocorrência do mundo deve poder ser representada por um envelope extensível, sem depender de um nome de evento específico:

- `event_id`: identidade estável e idempotente da ocorrência;
- `event_type`: nome livre, não usado como filtro obrigatório de captura;
- `schema_version`: versão do envelope;
- `tick` e `episode_id`;
- `actor_id`, `source_id` e `observer_id`, quando aplicáveis;
- `entities`: entidades envolvidas, com papéis e identificadores;
- `context`: contexto observável e não privilegiado;
- `action`: ação ou interação que antecedeu o evento, quando conhecida;
- `outcome`: resultado observado;
- `evidence`: fatos observados, medições e referências;
- `visibility` e `sharing_policy`: classificação de privacidade/compartilhamento;
- `provenance`: cadeia de origem e transformação.

Campos opcionais ausentes não podem impedir o registro básico. Dados internos proibidos, incluindo coordenadas e vetores privilegiados de B, não podem entrar no envelope perceptível ou compartilhável.

### Estados rastreáveis

`produced → captured → perceived → remembered → classified → (private | share_candidate | operational_only) → queued → delivered → pending_decision → accepted | ignored | rejected → consolidated → inherited → retrieved → used`

Nem toda experiência percorre todos os estados. A transição ausente deve ter razão explícita. Falhas, expiração, overflow, invalidação e descarte precisam de métricas e motivo legível. A repetição do mesmo `event_id` não pode duplicar evidência nem publicação.

## 3. Testes do pipeline universal

### P-01 — evento futuro desconhecido
Criar evento de teste com nome inédito, payload tipado e duas entidades envolvidas. Sem registrar seu nome em allowlist, provar captura, percepção, memória episódica e classificação genérica.

### P-02 — mecânica inédita com consequência
Uma entidade de teste emite um fenômeno que altera temporariamente outra entidade. Registrar ação antecedente, resultado e consequência. O sistema não pode exigir implementação especial no pipeline para o novo nome.

### P-03 — captura não equivale a aprendizagem
Emitir evento operacional sem relevância cognitiva. Provar que ele pode ser auditado sem virar automaticamente fato semântico ou mensagem coletiva.

### P-04 — identidade e idempotência
Reentregar o mesmo evento. Provar que o histórico não duplica a ocorrência e que a origem permanece igual.

### P-05 — origem do ator
Eventos com campos legados diferentes devem ser normalizados para identidade de ator/origem, sem perder os campos originais.

### P-06 — memória individual
Dois indivíduos observam resultados diferentes. Provar que cada memória registra somente o que cada um percebeu, sem cópia indevida da experiência privada do outro.

### P-07 — falha observável
Forçar erro de classificação, persistência, publicação e entrega. Cada falha deve ter estado e motivo rastreáveis; nenhuma falha pode desaparecer silenciosamente.

## 4. Testes de comunicação, decisão e confiança

### C-01 — recebimento sem aceite
Entregar mensagem sem chamar a ação de aceite. Conhecimento aceito/interpretação semântica do destinatário deve permanecer inalterado.

### C-02 — aceite explícito
Aceitar mensagem pendente. Incorporar somente após aceite válido, preservando remetente, evidências, contexto e identificador original.

### C-03 — ignorar/rejeitar
Ignorar ou rejeitar mensagem. Não incorporar como conhecimento aceito; manter o estado da decisão auditável.

### C-04 — remetente único não é verdade
Uma alegação sem confirmação independente não pode receber confiança máxima nem ser consolidada como fato comprovado apenas por ter sido publicada.

### C-05 — corroborar e contradizer
Evidências independentes compatíveis podem aumentar confiança. Evidências contraditórias devem preservar ambas as origens e reduzir, suspender ou revisar a hipótese, sem apagar histórico.

### C-06 — tipo desconhecido
Mensagem com extensão de tipo ainda desconhecida não pode avançar o cursor e desaparecer sem registro. Deve ser preservada como envelope genérico ou rejeitada explicitamente com motivo recuperável.

### C-07 — expiração e overflow
TTL e limites de fila não podem causar perda silenciosa. Contadores e estados por destinatário devem distinguir expirada, excedente, inválida e não entregue.

### C-08 — isolamento entre destinatários
Aceite por um indivíduo não pode significar aceite automático pelos demais.

### C-09 — conhecimento aceito consultável
Após aceite, o conteúdo relacional específico deve ser recuperável por interface cognitiva, não apenas por contadores agregados.

## 5. Testes de memória, consolidação e herança

### H-01 — proveniência preservada
Consolidar experiência e mensagem aceitas. O registro consolidado mantém origem, evidência, confiança e cadeia de transformações.

### H-02 — herança sem rota
Descendente recebe conhecimento e evidências, mas não recebe coordenadas ocultas, caminho obrigatório, direção de B ou ordem fixa de ações.

### H-03 — morte e memória
Ao morrer um indivíduo, apenas conhecimento elegível para consolidação é preservado; dados episódicos privados e transitórios obedecem à política definida.

### H-04 — isolamento de experimentos
Criar evidência em experimento A e iniciar B com armazenamento limpo. B não pode consultar ou herdar dados de A.

### H-05 — conhecimento conflitante herdado
Herdeiro recebe evidências conflitantes e deve preservar incerteza e proveniência, não reduzir tudo a uma verdade única.

## 6. Testes de interação e chave/porta

### I-01 — integridade estrutural de pares
Cada porta trancada deve referenciar uma chave válida e única. Rejeitar chave órfã, porta sem par quando exigir chave, IDs duplicados e ambiguidades. Permitir vários pares independentes.

### I-02 — editor e runtime concordam
Validação do editor Android, validação Python, codec, persistência, carregamento e runtime devem aplicar o mesmo contrato de integridade.

### I-03 — coleta efetiva
Uma chave configurada como coletável deve produzir evento de coleta, atualizar inventário e gerar experiência individual. Não depender de um objetivo `COLLECT` implícito ausente.

### I-04 — sensor de inventário
O indivíduo recebe observação estruturada e limitada do próprio inventário. Não recebe dica sobre qual porta contém B ou sobre a rota até ela.

### I-05 — ação de interação
O cérebro dispõe de ação geral de interação, separada do movimento. Deve poder tentar interagir com entidade percebida ao alcance.

### I-06 — chave não abre automaticamente
Coletar chave não abre porta distante nem porta sem interação explícita.

### I-07 — porta exige a chave certa
Interagir sem chave ou com chave de outro par não abre a porta. A tentativa e a consequência são observáveis e aprendíveis.

### I-08 — porta abre com chave correta
Com a chave correspondente no inventário, alcançar a porta e escolher interagir permite abrir. Não pode haver regra externa que execute a abertura sem decisão do indivíduo.

### I-09 — descoberta sem dica
Nenhuma mensagem, sensor, recompensa ou associação semântica privilegiada revela previamente a correspondência chave/porta. O indivíduo pode descobrir a relação por tentativa, observação e evidência.

### I-10 — várias mecânicas
A mesma ação geral deve permitir interagir com outros objetos e mecanismos futuros, sem adicionar uma saída neural exclusiva por nome de entidade.

## 7. Testes de proteção de B

### G-01 — entidade goal padrão
Ray, proximity, visão, contato, sensores semânticos e mapas não podem expor direção/distância de B.

### G-02 — zona semântica alternativa
Uma zona `ZoneKind.GOAL` com `entity_type` diferente de `goal` deve continuar protegida.

### G-03 — snapshot adulterado
Restaurar snapshot contendo `GoalVectorSensor` sem autorização compatível deve falhar de forma segura ou remover o sensor, com diagnóstico explícito.

### G-04 — restauração autorizada
Mesmo quando uma fase autoriza algum sensor especial, a autorização deve ser explícita, validada e vinculada à política daquela fase; não pode ser herdada implicitamente de snapshot arbitrário.

### G-05 — mapa e chat
Descobertas espaciais e mensagens coletivas não podem carregar coordenadas, vetores, distâncias, rotas ou proxies que revelem B.

### G-06 — equivalência de caminhos
Carregamento normal, snapshot, herança, restauração, execução serial/paralela, trace e replay devem obedecer à mesma política de proteção.

### G-07 — regressão de objetivo não coordenado
B pode ser objeto, entidade, porta, desafio ou outro estado de missão. A proteção não pode depender apenas de uma classe ou nome textual.

## 8. Diagnóstico de indivíduos parados

Instrumentar por indivíduo e por tick, sem alterar regras:

- saída neural bruta e ação escolhida;
- sensores e decomposição da observação;
- tentativa de movimento e deslocamento efetivo;
- colisões, entidade e superfície de contato;
- tentativa de interação, alvo percebido e resultado;
- inventário e conhecimento aceito relevante;
- células novas observadas;
- causa de imobilidade e penalidades aplicadas;
- estado de plano/intenção, se existente;
- origem de conhecimento herdado utilizado.

Executar pelo menos dez episódios controlados e classificar cada intervalo parado como: saída neural nula/saturada, bloqueio físico, percepção ausente, ação indisponível, interação inválida, conhecimento indisponível, decisão repetitiva ou causa desconhecida. Não inferir causa sem telemetria suficiente.

## 9. Critérios de aceite para implementação

- Todos os testes acima existem como testes automatizados reproduzíveis.
- Há testes de contrato genérico com nomes e payloads inéditos.
- Não existem allowlists por nome de evento nos caminhos centrais de captura, memória e publicação.
- Listas específicas podem existir apenas em classificadores opcionais e extensíveis, nunca como barreira de captura.
- O aceite individual é obrigatório para incorporação de mensagens semânticas.
- A confiança não é promovida automaticamente a 1.0 por uma única alegação.
- O conteúdo semântico específico aceito é recuperável pelo cérebro.
- Chaves/portas têm integridade validada em editor e runtime.
- Interação é capacidade geral do indivíduo, não automação específica de chave/porta.
- B permanece protegido em todos os caminhos.
- O diagnóstico de estagnação não altera fitness ou regras do experimento.
- Testes antigos relevantes continuam passando.
- CI completo passa antes de qualquer proposta de merge.
- Nenhuma alteração em `main` ou merge ocorre sem autorização explícita.

## 10. Ordem recomendada de execução

1. Criar testes de contrato e testes negativos que reproduzam os defeitos.
2. Corrigir envelope, captura e memória individual.
3. Corrigir recebimento, aceite, confiança e consulta semântica.
4. Corrigir consolidação e herança com proveniência.
5. Implementar percepção de inventário e ação universal de interação.
6. Corrigir integridade chave/porta no editor, codec, loader e runtime.
7. Fechar todos os bypasses de proteção de B.
8. Instrumentar e executar dez episódios de diagnóstico.
9. Executar suíte completa e CI Android.
10. Publicar relatório com evidências, sem merge automático.

**Regra de encerramento:** nenhum item pode ser marcado como concluído por inspeção visual ou por um teste isolado. Cada critério exige teste automatizado, resultado observado e referência ao commit que o implementou.
