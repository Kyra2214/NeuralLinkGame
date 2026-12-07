# Auditoria final de consistência entre regras, documentação, contratos e arquitetura
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base inspecionada:** `8d020d8dd56c8a50f26576a8baaeeea2c8b7351f`  
**Escopo:** conciliação das oito frentes com regras normativas, README, documentação de engenharia/status e implementação observada. Inspeção estática; nenhum teste executado.

## 1. Resultado geral

A auditoria percorreu oito frentes complementares: tempo/atenção temporal; planejamento de longo prazo; experimentação causal; linguagem/comunicação; adaptação a ambientes novos; autonomia de objetivos; integração entre subsistemas; consistência final.

O branch contém **45 documentos de auditoria** datados de 2026-12-07 antes deste relatório. O inventário não equivale a 45 defeitos independentes: há documentos de aprofundamento, atualização e contratos de regressão sobre áreas que se cruzam.

O resultado mais importante é uma distinção que precisa permanecer explícita em toda a documentação:

- **Implementado:** existe classe, protocolo, sensor, armazenamento ou executor.
- **Conectado:** o fluxo padrão realmente chama o componente.
- **Percebido:** a informação chega à observação do indivíduo.
- **Decidido:** o indivíduo possui saída/ação para escolher o que fazer com ela.
- **Aprendido:** existe retenção ou mudança demonstrável no comportamento.
- **Generalizado/transferido:** o conhecimento funciona em contexto novo.
- **Causalmente validado:** controles e evidências permitem atribuir o resultado ao mecanismo investigado.

Não promover uma categoria à seguinte sem evidência.

## 2. Tensões e divergências encontradas

### C1. Segredo de B: caminho padrão protegido, API de baixo nível permite exceção
**Prioridade:** crítica.

As regras normativas proíbem fornecer direção, distância, posição, localização provável ou caminho de B. O executor A→B remove `GoalVectorSensor` e exclui goal dos sensores de proximidade/raios. Entretanto, `PhaseLoader` aceita `allow_goal_guidance=true` em metadata e repassa essa autorização a `build_sensors_from_config()`, que pode construir `GoalVectorSensor` ou proximidade para goal.

Não foi encontrada evidência de vazamento no caminho padrão A→B auditado. A divergência é de contrato: a regra permanente é absoluta, mas a API genérica contém um caminho que pode violá-la. Deve existir uma barreira explícita por classe de missão/experimento, ou uma decisão normativa formal antes de usar essa capacidade.

### C2. Experimentos devem ficar em documentação, mas o executor contém ID padrão de experimento
**Prioridade:** alta.

`docs/ENGINE.md` afirma que IDs, perfis, configurações e diretórios fixos de experimento não devem entrar em `src/` ou `tests/`. Porém, `run_a_to_b_population.py` declara `DEFAULT_EXPERIMENT_ID = "a-to-b-2plusx"` e usa esse identificador para o diretório padrão.

Pode ser uma exceção deliberada do executor de referência, mas a exceção não está conciliada com a regra escrita. É necessário escolher: tornar o executor genérico e receber o ID por configuração, ou documentar formalmente a exceção sem transformar a regra em letra morta.

### C3. Exploração válida e pressão por falta de descoberta dependem da classificação de eventos
**Prioridade:** alta.

A regra permanente diz que exploração legítima não deve ser punida apenas por não encontrar imediatamente B ou não produzir uma descoberta global. O executor protege a pressão quando o indivíduo entra em célula ainda desconhecida ou quando `produced_information()` reconhece evento relevante. A pressão continua aplicável quando nenhuma dessas condições é reconhecida.

Isso deixa uma lacuna para investigações não espaciais, espera temporal, observação prolongada, hipóteses, interação nova ou fenômeno que ainda não tenha produtor/classificador reconhecido. A proteção depende de cobertura do pipeline de eventos; não é uma garantia universal de que toda exploração válida seja protegida.

### C4. A visão promete aprendizagem individual, mas o cérebro não tem plasticidade durante a vida
**Prioridade:** alta para precisão conceitual.

A rede neural padrão é feedforward. O caminho de decisão não atualiza pesos por gradiente, regra hebbiana, recompensa ou elegibilidade. Existem memórias de contexto-ação, memória semântica, recuperação de conhecimento e evolução por mutação entre indivíduos.

Esses mecanismos podem alterar decisões futuras e constituir aprendizagem externa/mediada por memória, mas não devem ser descritos como atualização dos pesos do cérebro durante a vida. A documentação deve separar: memória individual, memória herdada, recuperação que influencia ação, plasticidade neural e evolução genética.

### C5. “Memória conectada” não significa “memória usada”
**Prioridade:** alta.

Os sensores de memória chegam ao vetor neural no executor A→B. Isso demonstra conectividade estrutural. Não demonstra que o cérebro selecionou uma evidência, compreendeu seu conteúdo, aceitou sua origem, alterou uma ação ou melhorou a consequência. Os quatro sinais coletivos e os resumos de habilidade são agregados, não conteúdo semântico selecionável.

A documentação de integração precisa dizer “exposto à rede” até que haja traço causal de consulta, influência e uso.

### C6. Objetivo final externo e agenda autônoma ainda são níveis diferentes
**Prioridade:** alta.

As regras dizem que o usuário fornece a missão e o indivíduo descobre como cumpri-la. O `ObjectiveGraph` é definido externamente, e `ObjectiveSystem` ativa/avalia objetivos elegíveis automaticamente. O indivíduo não possui decisão neural geral para criar, priorizar ou abandonar objetivos intermediários.

Não é necessário alterar a verificação externa de B para resolver isso. A agenda individual deve ser uma camada separada, com objetivos intermediários próprios e sem acesso privilegiado ao segredo de B.

### C7. Variação de mapas não equivale a ambiente aberto
**Prioridade:** alta.

Os geradores de fase variam geometria e posição de entidades conhecidas. O catálogo pode registrar tipos customizados, mas o loader, sensores e categorias usam factories/listas fixas. Portanto, “mapa inédito” não deve ser descrito como “mecânica inédita” ou “adaptação a regras desconhecidas”.

### C8. Infraestrutura cooperativa não equivale a cooperação cognitiva validada
**Prioridade:** alta.

Há bus, papéis, quadro de objetivos e codec numérico. A auditoria encontrou falta de confirmação de compreensão e risco de tick parcialmente aplicado após falha. O teste cooperativo principal usa `FakeEpisode`, não o `EpisodeRunner` real com todas as saídas extras. A documentação deve chamar isso de infraestrutura/protótipo até que os contratos integrados e experimentos comportamentais passem.

### C9. Documentação de estado contém fotografias históricas
**Prioridade:** média.

`README.md` e `docs/STATUS.md` identificam commits/fotografias de 2026-12-05/06 e uma branch de auditoria anterior. Esses registros são úteis como histórico, mas não descrevem automaticamente o estado deste branch em 2026-12-07. A auditoria atual deve permanecer marcada como inspeção estática deste SHA e não reescrever silenciosamente o estado canônico da `main`.

## 3. Mapa de dependências para correção

A ordem importa. Corrigir um subsistema isolado antes dos contratos compartilhados pode recriar as mesmas falhas.

1. **Barreiras normativas e envelope universal:** segredo de B, classificação de acesso, identidade/proveniência, evento/experiência e isolamento por experimento.
2. **Contrato de percepção/ação versionado:** sensores, dimensões, semântica, ações, interação, espera, investigação e decisões extras.
3. **Ciclo de memória e comunicação:** disponível → examinado → aceito/ignorado → interpretado → incorporado → recuperado → usado, com estados duráveis e proveniência.
4. **Aprendizagem e experimentação:** hipótese → previsão → intervenção → consequência percebida → atribuição → revisão, distinguindo memória, plasticidade e evolução.
5. **Agenda e planejamento autônomos:** objetivo externo separado de objetivos intermediários escolhidos pelo indivíduo, com planejamento temporal e revisão.
6. **Ambiente extensível:** elementos, propriedades, affordances, regras, sensores e ações registráveis/versionados, incluindo fallback genérico observável.
7. **Integração transacional:** tick populacional, bus, objetivos, mundos, memória e recuperação com commit/rollback ou journal recuperável.
8. **Avaliação científica:** controles, múltiplas seeds, retenção, generalização, transferência, causalidade e métricas com incerteza.
9. **Observabilidade e Android:** trilha de decisão completa, reconciliação UI/serviço e validação real no dispositivo.

## 4. Portões de aceite para considerar a arquitetura pronta para correções

- Nenhuma rota padrão ou API usada pelo experimento pode expor B ou proxy equivalente.
- Toda experiência relevante tem caminho verificável até percepção, memória, classificação e proveniência.
- Toda mensagem coletiva permite distinguir recebimento, exame, aceitação, incorporação e uso.
- Nenhuma experiência desconhecida é silenciosamente descartada por allowlist ou merge de tipo.
- Nenhuma falha parcial de tick deixa episódios, bus, quadro e bancos em estados incompatíveis sem journal/recuperação explícita.
- Sensores/ações têm semântica versionada, não apenas nome e dimensão.
- Espera, investigação e interação são distinguíveis de imobilidade improdutiva.
- Objetivos intermediários podem ser escolhidos pelo indivíduo sem revelar B.
- O conhecimento herdado é recuperável por conteúdo, não apenas por sinal agregado.
- Generalização e transferência são demonstradas em contextos realmente novos, não inferidas de nomes de coorte.
- Os testes verificam efeitos comportamentais e causais além de conectividade estrutural.
- O inventário de configuração efetiva registra os valores usados por cada experimento/vida.

## 5. Plano de validação após a auditoria

Os documentos propõem centenas de casos de regressão específicos. Eles devem ser consolidados em uma suíte por contratos, evitando duplicar testes que verificam o mesmo requisito em módulos diferentes.

A execução futura deve ocorrer em camadas:
1. testes unitários dos contratos e invariantes;
2. testes integrados com `EpisodeRunner` real;
3. falhas injetadas em persistência, cooperação e recuperação;
4. testes multi-geração e herança;
5. experimentos controlados multi-seed;
6. validação Android/Termux e aparelho.

Um CI verde será necessário, mas não suficiente para afirmar aprendizagem, generalização ou cooperação eficaz.

## 6. Estado desta auditoria

- Oito frentes concluídas documentalmente.
- 45 documentos de auditoria anteriores a este relatório inventariados no branch.
- Este relatório é uma conciliação estática, não uma aprovação funcional.
- Nenhum teste foi executado nesta rodada de auditoria.
- Nenhum código de produção ou teste foi alterado.
- Nenhum CI, PR ou merge foi iniciado.
- A branch `main` não foi alterada.
- Base deste relatório: `8d020d8dd56c8a50f26576a8baaeeea2c8b7351f`.

## 7. Próxima etapa recomendada

Encerrar a fase de descoberta e iniciar a **consolidação do plano de correção**, primeiro convertendo os achados críticos em contratos comuns e dependências, depois implementando por camadas. Não começar com uma correção isolada da porta/chave: os achados mostram que o problema envolve percepção, decisão, ação, eventos, memória e validação.
