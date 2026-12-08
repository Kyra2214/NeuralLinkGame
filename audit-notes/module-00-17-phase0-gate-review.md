# Módulo 0.17 — revalidação do portão integrado da Fase 0

**Data:** 2026-12-08  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Escopo:** verificar se os cinco contratos fundamentais da Fase 0 estão integrados nos fluxos reais, sem antecipar o ciclo individual da Fase 2.

## Resultado

**Fase 0 ainda não pode ser encerrada.** Os componentes individuais e várias integrações estão presentes, mas o portão exige que nenhuma API genérica viole as regras, que registros relevantes preservem identidade/classificação/versão e que recuperação mantenha namespace/proveniência. A revalidação encontrou lacunas concretas nesses critérios.

## Achados

### 1. Snapshot individual sem namespace e proveniência vinculantes

`IndividualSnapshot` possui identidade da entidade e versão do formato, mas não carrega `experiment_id`, execução/episódio, fase/revisão ou cadeia de proveniência. A restauração valida o tipo/schema do documento e a autorização booleana do sensor, porém não consegue verificar se o snapshot pertence ao experimento e à configuração semântica que o está restaurando.

Isso impede declarar o requisito de recuperação universal satisfeito. A correção precisa definir a origem canônica do namespace para snapshots capturados fora do `CoreService`, além de compatibilidade/migração para snapshots legados.

### 2. Contexto universal ainda é opcional em produtores legados

`WorldEvent` possui envelope com identidade, classificação, versão e proveniência, e `EpisodeRunner` propaga contexto no fluxo principal. Porém, a compatibilidade de `EventBus.publish(tick, event_name, payload)` continua aceitando publicação sem identidade contextual e assumindo classificação pública. O contrato puro não garante que produtores genéricos ligados ao fluxo real sejam obrigados a fornecer identidade e classificação apropriadas.

A compatibilidade legada é útil, mas precisa ser distinguida de uma rota normativa de produção: eventos relevantes sem contexto devem ser rejeitados ou marcados de forma observável antes de persistência/entrega.

### 3. Barreira de B ainda é uma autorização genérica, não uma política vinculante do experimento

As fábricas públicas de sensores e restauração de snapshots bloqueiam `GoalVectorSensor` e proximidade de `goal` por padrão e exigem `allow_goal_guidance=True`. Os caminhos normais e os testes de regressão estão protegidos por default. Contudo, a própria API genérica permite habilitar a orientação espacial de B sem uma política vinculante de missão/experimento que demonstre que o indivíduo não receberá essa informação em um cenário normativo.

A existência de um opt-in explícito reduz o risco operacional, mas não é evidência suficiente para o critério absoluto da Fase 0 de que nenhuma API genérica consegue violar a regra. O próximo contrato deve separar autorização administrativa de informação disponível ao indivíduo e exigir uma política de acesso verificável.

### 4. Registros persistentes heterogêneos não compartilham ainda um envelope universal

Mensagens coletivas carregam identidade básica, classificação e payload versionável pelo banco, e observações espaciais possuem `observation_id` e proveniência local. Entretanto, tabelas relevantes não carregam uniformemente `experiment_id`, `access_class`, `schema_version` e cadeia de proveniência por registro; em alguns caminhos o isolamento depende do marcador de namespace no arquivo e a semântica depende da classe/repositório que lê a linha.

Isso é compatível com parte da arquitetura atual, mas não satisfaz ainda a afirmação universal do portão para snapshots, recuperação e registros heterogêneos.

## O que não foi implementado neste módulo

Nenhum código foi alterado nesta unidade. Não é seguro adicionar campos isolados a snapshots ou impor rejeição em produtores sem definir a origem canônica do `experiment_id`, a política de migração de dados legados e o comportamento do fluxo standalone versus `CoreService`. Uma mudança parcial poderia quebrar recuperação compatível ou criar falsa aparência de isolamento.

O ciclo individual de recebimento, exame, aceitação, rejeição, adiamento, incorporação e uso continua explicitamente reservado à Fase 2, conforme registrado no módulo 0.16.

## Evidências revalidadas

- Suíte completa após o módulo 0.16: **2.295 passed, 33 subtests passed**.
- Testes de vazamento de B existentes cobrem default seguro, zonas semanticamente goal, restauração fail-closed e autorização booleana explícita.
- Inspeção de `WorldEvent`, `World`, `EpisodeRunner`, `IndividualSnapshot`, `PhaseLoader`, `WorldKnowledgeMemory`, `CollectiveExperienceDeposit`, `PopulationMemoryManager` e `FileGenerationCheckpointRepository` confirmou os limites acima.

## Próxima unidade

Definir e implementar o contrato de identidade/proveniência para snapshots e checkpoints, incluindo a política de contexto obrigatório para produtores genéricos. Em seguida, transformar a autorização de sensores orientados a B em uma política de acesso vinculante ao experimento, sem introduzir coordenadas, vetores, distância ou proxy de B na observação neural não autorizada.
