# NeuralLinkGame: especificação funcional e técnica inicial

**Status:** especificação de fundação. Não substitui as decisões experimentais ainda abertas em `DESIGN_NOTES.md`.

## 1. Perfis de uso

O projeto começa como ferramenta local, voltada a uma pessoa que cria desafios e conduz experimentos. Não há requisito de conta, serviço remoto ou colaboração online nesta etapa.

### 1.1 Autor de fases
- Cria, abre, edita, valida e organiza fases.
- Posiciona, gira e configura elementos e entidades.
- Executa testes manuais da fase antes de treinar agentes.
- Importa e exporta arquivos de fase.

### 1.2 Pesquisador/operador de experimentos
- Configura ambiente, população, sementes e parâmetros de execução.
- Inicia, pausa, retoma e encerra experimentos.
- Observa indivíduos, gerações, métricas, trajetórias e descobertas.
- Compara execuções e exporta resultados.

### 1.3 Desenvolvedor de extensões
- Adiciona componentes, sensores, ações, entidades e tipos de objetivo.
- Usa interfaces documentadas sem precisar alterar sistemas não relacionados.
- Cria novos corpos sem acoplar a rede neural à geometria física.

Uma mesma pessoa pode exercer todos os perfis. Não haverá permissões ou autenticação no protótipo local.

## 2. Vocabulário e ciclo de vida

- **Projeto:** contêiner local que reúne fases, configurações, experimentos e metadados.
- **Fase:** definição versionada de um mundo, entidades, regras, objetivos e ponto(s) de início.
- **Episódio:** execução delimitada de uma fase sob uma configuração e uma semente determinadas.
- **Tentativa:** participação de um indivíduo em um episódio. Uma fase pode conter tentativas de vários indivíduos, conforme o modo de execução.
- **Indivíduo:** agente com identidade própria, componentes físicos, sensores, ações, estado e cérebro próprio quando conectado.
- **Geração:** conjunto/população submetido a um ciclo comum de avaliação e evolução.
- **Experimento:** unidade reproduzível que reúne fase(s), população, parâmetros, sementes, versão do código e resultados.
- **Descoberta candidata:** registro de uma observação, ação e consequência que pode representar conhecimento novo. Ainda não é conhecimento validado.
- **Descoberta validada:** descoberta candidata que passou pelos critérios de novidade, contexto e validação definidos no subsistema de memória.

### 2.1 Ciclo de episódio
1. Resolver a versão imutável da fase e a configuração do episódio.
2. Inicializar o mundo e os indivíduos com sementes registradas.
3. Executar passos de simulação, coletando observações, ações e eventos.
4. Encerrar por objetivo concluído, morte/falha, limite de passos ou cancelamento.
5. Persistir o resultado e os registros configurados.
6. Encaminhar descobertas candidatas para validação, sem depender da pontuação ou sobrevivência do autor.

A tentativa é a participação individual; o episódio é a execução do ambiente. Essa distinção permite que vários indivíduos compartilhem condições do mesmo episódio sem compartilhar estado interno.

### 2.2 Ciclo de geração
Uma geração agrupa indivíduos avaliados sob regras comparáveis. Aprendizado individual, avaliação, seleção e reprodução são etapas distintas. O algoritmo de evolução permanece em aberto até a fase correspondente.

### 2.3 Ciclo de experimento
Um experimento referencia versões exatas de fases, parâmetros, sementes, versão do programa e versão do conhecimento coletivo. Resultados não devem ser sobrescritos por uma execução posterior.

## 3. Critérios de aceite por sistema

Os critérios abaixo são condições observáveis de aceite, não afirmações de implementação concluída.

| Sistema | Critério mínimo de aceite |
|---|---|
| Fundamentos e configuração | Configuração inválida produz erro compreensível; semente repetida reproduz a sequência pseudoaleatória do mesmo fluxo. |
| Motor 2D | Atualização lógica funciona sem renderização; pausa, passo único e reinício têm efeitos distintos e previsíveis. |
| Componentes/indivíduo | Componentes são anexáveis/removíveis por contrato; Transform usa origem local central; corpo visual e colisor são independentes. |
| Física | Colisões e limites produzem resultados consistentes nas mesmas condições iniciais. |
| Editor | Criar, selecionar, mover, girar, configurar, desfazer/refazer, salvar e reabrir uma fase preserva os dados. |
| Biblioteca de elementos | Elementos têm tipo, ID estável e propriedades validadas; referências inválidas são reportadas. |
| Entidades do cenário | Comportamentos são configuráveis e não usam o cérebro da população por acidente. |
| Objetivos/eventos | Condições simples e compostas têm resultado determinístico e podem ser inspecionadas. |
| Ambiente de treinamento | Uma fase pode ser executada manualmente e por controlador de referência; sucesso, falha e morte são distinguíveis. |
| Sensores | O cérebro recebe somente observações explicitamente expostas pelo contrato; observações podem ser inspecionadas. |
| Cérebro neural | Entradas/saídas têm dimensões declaradas; propagação e persistência são reproduzíveis com parâmetros iguais. |
| Aprendizado individual | O ciclo observar-decidir-agir-consequência gera histórico e permite comparar estado anterior e posterior. |
| População | Cada indivíduo possui estado isolado; tamanho e sementes são configuráveis; resultados são rastreáveis por ID. |
| Evolução | Gerações, parentesco, seleção e alterações de parâmetros ficam registrados; descobertas não são descartadas por pontuação negativa. |
| Memória coletiva | Descobertas validadas persistem após morte/eliminação do autor e são consultáveis com seu contexto. |
| Curriculum/generalização | Avaliação inclui fases inéditas e mede retenção/transferência, não apenas desempenho em mapas vistos. |
| Desafios avançados | Interações e objetivos compostos podem ser descritos pela fase sem codificar a solução no cérebro. |
| Editor avançado | Fluxos de edição, teste, inspeção e organização funcionam sem editar código-fonte da engine. |
| Laboratório | Um experimento pode ser reproduzido por versão da fase, semente, parâmetros e versão do conhecimento. |
| Novos corpos | Um corpo adicional implementa os contratos sem alterar população, gerações ou memória coletiva. |
| Robustez/dados | Backup e recuperação preservam fases, experimentos e descobertas; migrações são explícitas e reversíveis quando possível. |
| Pesquisa experimental | Variantes são comparáveis sob protocolo registrado; resultados negativos também são preservados. |
| Distribuição | Uma instalação limpa consegue abrir exemplos, criar fase e executar um experimento seguindo a documentação. |

## 4. Dados que precisam ser persistidos

### 4.1 Projeto e fases
- ID do projeto, nome, versão do formato e metadados.
- ID estável da fase, versão, dimensões/unidades, entidades, componentes, propriedades, camadas, objetivos e referências.
- Histórico de alterações suficiente para identificar a versão usada por um experimento.

### 4.2 Execução e experimentos
- ID do experimento, fase e versão exata, parâmetros, sementes e versão do programa.
- ID do episódio/tentativa, indivíduo, geração, estado inicial/final, eventos, observações e ações conforme política de registro.
- Resultados: conclusão, duração/passos, erros, colisões, mortes e pontuação, sem misturar dimensões diferentes.
- Checkpoints necessários para retomar execuções longas.

### 4.3 Indivíduos e evolução
- Identidade, linhagem, geração e estado do indivíduo.
- Arquitetura e parâmetros neurais, estado interno persistível e configuração de componentes.
- Métricas e histórico de avaliação usados na seleção.

### 4.4 Conhecimento
- Descobertas candidatas e validadas, contexto, evidências, origem, episódio, autor, estado de validação e histórico.
- Relações entre descobertas equivalentes, contraditórias ou contextualmente incompatíveis.
- A identidade do autor é metadado de proveniência; a validade não depende de ele sobreviver.

### 4.5 Política de integridade
- Dados de origem não são silenciosamente sobrescritos.
- Formatos persistidos têm versão explícita.
- Migrações devem registrar versão de origem e destino.
- Exportações devem incluir metadados suficientes para interpretar o conteúdo.

## 5. Estratégia de formatos e versionamento

1. Arquivos de fase usarão JSON UTF-8, com um campo obrigatório `schema_version`, IDs estáveis e tipos explícitos.
2. A primeira versão do esquema será definida e validada antes da implementação do salvamento do editor. Este documento define a estratégia, não congela prematuramente todos os campos.
3. Configurações de projeto e experimento também terão versão de esquema explícita.
4. Dados tabulares e relacionais de execução/conhecimento poderão usar SQLite; arquivos de fase continuarão portáteis e independentes do banco.
5. Cada experimento guardará a versão exata da fase e do código. Uma fase editada depois gera nova versão, sem alterar a referência histórica.
6. Mudanças incompatíveis exigem migração explícita. O carregador deve rejeitar versões desconhecidas com mensagem acionável, nunca interpretar silenciosamente como versão atual.
7. Exportações portáteis devem incluir fase(s), metadados e referências necessárias, sem incorporar dependências ou código de terceiros sem revisão.

## 6. Processo de decisões técnicas (ADR)

Decisões arquiteturais relevantes serão registradas em `docs/decisions/ADR-NNN-titulo.md` e indexadas em `docs/DESIGN_NOTES.md`.

Cada ADR contém:
- contexto e problema;
- decisão e estado: proposta, aceita, substituída ou rejeitada;
- alternativas consideradas;
- consequências positivas, negativas e riscos;
- dependências e impacto nos formatos persistidos;
- data e referência aos commits relacionados.

Uma proposta não vira decisão aceita apenas por aparecer em documentação ou código. Decisões que afetem requisitos do usuário devem preservar a regra original ou registrar claramente a mudança e sua justificativa.

## 7. Decisões deliberadamente não fechadas

Esta especificação não escolhe:
- arquitetura neural, topologia ou funções de ativação;
- mecanismo de aprendizado individual;
- seleção, mutação, elitismo ou cruzamento;
- definição matemática final de aptidão;
- critério formal de descoberta válida, novidade e confiança;
- momento exato de disponibilização do conhecimento coletivo;
- política de compartilhamento de pesos neurais;
- linguagem final de regras/condições do editor;
- biblioteca gráfica ou dependências externas.

Esses tópicos permanecem em aberto até que seus requisitos sejam estudados na fase correspondente. A especificação não autoriza substituir o núcleo autoral por bibliotecas prontas.

## 8. Limites desta entrega

Este documento completa a especificação inicial da Fase 0. Não implementa motor, editor, cérebro, aprendizado, evolução ou persistência. Esses itens continuam pendentes no roadmap até existir código integrado e validação na etapa final.
