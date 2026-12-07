# Auditoria: autonomia experimental, hipóteses, curiosidade e aprendizagem por tentativa

Data: 2026-12-07  
Branch: `fix/key-door-chat-stall-audit-2026-12-07`  
Escopo: leitura estática de planejamento, repetição, curiosidade, memória de habilidades e integração A→B. Nenhum código de produção/teste foi alterado e nenhum teste foi executado nesta etapa.

## Resumo executivo

O projeto já possui elementos reais de autonomia: a rede neural escolhe ações; uma saída neural adicional escolhe entre modos de plano (explorar, livre, seguir conhecimento); o indivíduo pode replanejar; o mapa espacial individual distingue células conhecidas e desconhecidas; um arquivo mede novidade de estados/transições; e a memória de habilidades registra padrões de contexto + ação que acumulam sucessos e falhas.

Porém, isso ainda não constitui um ciclo geral de investigação experimental. Não foi encontrado um contrato em que o indivíduo formule uma hipótese sobre uma propriedade/relação, escolha uma intervenção para distinguir hipóteses, registre pré-condições e variáveis controladas, observe o efeito, compare com uma previsão e aceite/rejeite/revise a hipótese.

A curiosidade atual mede novidade estatística de vetores de observação/transição. No executor A→B, sua pontuação acumulada participa como critério secundário de seleção entre indivíduos depois da pontuação de missão. Ela não é adicionada ao reward da transição nem alimenta diretamente o cérebro como sinal de curiosidade. Portanto, novidade registrada não equivale a aprendizagem ou compreensão.

## Evidências

### 1. O planejamento neural existe, mas seu domínio é espacial e restrito

Arquivos: `engine/individual_planning.py`, `evolution/planning.py`, `evolution/repetition.py`, `engine/episode.py`.

- Uma saída neural extra (`plan_mode`) é decodificada em três modos: `explore`, `free`, `follow_known`.
- O rumo da ação de movimento define um alvo espacial de lookahead fixo de três células.
- O alvo é classificado como conhecido/desconhecido usando o mapa individual.
- A janela de plano é de até dez ações e replanejar é livre.
- A avaliação reconhece entrada em célula desconhecida, informação nova, coerência com destino conhecido e repetição comprovadamente improdutiva.
- O planejador não lê o objetivo oculto nem o mapa global, o que respeita a fronteira de sigilo de B.
- Não representa hipótese, pergunta, propriedade a investigar, variável, intervenção, previsão, resultado ou relação causal.

Logo, existe planejamento contextual de exploração espacial, não um mecanismo geral de investigação de objetos e fenômenos.

### 2. A repetição é classificada, mas não há experimentação controlada

`RepetitionTracker` classifica célula inédita, informação nova, coerência com plano, parada sem comando, reentrada recente, obstrução e neutralidade.

A regra é deliberadamente conservadora: comando obstruído e deslocamento neutro não são automaticamente considerados repetição improdutiva. Isso evita punir uma ação apenas porque não houve progresso imediato.

Mas a classificação não registra se o indivíduo repetiu uma tentativa para testar uma hipótese, mudou uma variável, comparou resultados ou isolou uma causa. A repetição experimental não possui identidade ou semântica própria.

### 3. Curiosidade mede novidade de estado/transição, não utilidade nem explicação

Arquivo: `evolution/curiosity.py`.

- O arquivo calcula assinaturas quantizadas da observação, ação e próxima observação.
- A novidade diminui conforme aumentam as visitas àquele estado/transição.
- O sinal combina novidade do estado seguinte e da transição.
- O arquivo é coletivo e guarda contadores de assinaturas, não conteúdo explicativo nem proveniência causal.
- Não diferencia uma transição informativa de ruído, oscilação, erro sensorial ou comportamento aleatório.

No executor A→B, `observe_transition()` atualiza `curiosity_scores`, contagens de estados/transições inéditos e métricas de relatório. A pontuação de curiosidade é usada como segundo critério na ordenação de candidatos depois do score. Não é somada ao reward entregue ao `ExperienceStep` e não é entrada neural específica de curiosidade. É uma métrica de novidade usada na seleção, não um mecanismo de aprendizagem por curiosidade diretamente demonstrado.

### 4. A memória de habilidades associa contexto e vetor de ação

Arquivo: `memory/learning_memory.py`.

- A chave é derivada de hash da observação quantizada e do vetor de ação.
- Resultados positivos/negativos são classificados por recompensa e por um conjunto fixo de consequências.
- Uma habilidade fica validada após pelo menos três sucessos e sucessos maiores que falhas.
- Uma falha isolada não cria memória permanente; só atualiza uma habilidade que já existe.
- Três falhas podem refutar um padrão previamente registrado.
- A consulta retorna ações validadas para contexto sensorial correspondente, inclusive herdadas.

Isso é um mecanismo útil de agregação de evidência contexto-ação, mas não representa intenção semântica, objeto/operador, pré-condições, estado resultante, previsão ou explicação causal. A mesma observação e ação podem representar contextos físicos diferentes se os sensores não os distinguirem; inversamente, pequenas diferenças sensoriais podem gerar hashes distintos. A generalização semântica não é garantida por essa chave.

### 5. A memória semântica registra recompensa por contexto, não hipótese causal

Arquivo: `memory/semantic_memory.py`.

A memória associa observação sensorial a recompensas e estatísticas agregadas. Ela fornece sinais de confiança, recompensa média e taxa positiva. Isso oferece contexto histórico ao cérebro, mas não guarda um modelo experimental geral que ligue intervenção, condição, resultado observado e explicação.

### 6. Falhas e resultados neutros têm tratamento assimétrico

Na memória de habilidades, resultado neutro sem consequência não é armazenado. Falha isolada não cria um candidato novo. A decisão é intencional para evitar consolidar uma falha isolada como habilidade permanente, mas deixa uma lacuna para investigação: uma tentativa malsucedida pode ser evidência valiosa de uma pré-condição ausente, limite físico ou propriedade do objeto.

Sem um registro episódico universal da tentativa e do resultado, a evidência pode não chegar ao mecanismo de hipótese. A solução não é transformar toda falha em conhecimento confirmado; é preservar a tentativa como evidência com confiança/proveniência e permitir interpretação posterior.

## Conclusões

1. O indivíduo já escolhe ações pela rede e pode declarar intenções espaciais em três modos.
2. O planejamento contextual não é um sistema geral de hipóteses/experimentos.
3. Curiosidade estatística existe, mas mede novidade, não compreensão, utilidade ou causalidade.
4. No A→B, curiosidade acumulada é critério secundário de seleção, não recompensa neural direta.
5. A memória de habilidades exige contexto sensorial + ação e acumula sucesso/falha, mas não explica pré-condições nem efeitos.
6. A memória semântica registra resultados por contexto, sem modelo universal de intervenção causal.
7. Falhas e resultados neutros precisam ser preservados como evidências sem serem promovidos automaticamente a fatos ou habilidades.
8. Não se deve resolver isso adicionando uma lista fixa de experimentos ou ações para cada objeto/mecânica.

## Direção arquitetural a avaliar

- Criar um envelope universal de tentativa/experimento: agente, decisão, alvo opcional, operação, parâmetros autorizados, contexto, pré-condições observadas, previsão opcional, resultado, estado antes/depois, observabilidade e proveniência.
- Permitir hipóteses extensíveis sobre propriedades e relações, sem impor vocabulário fechado por jogo.
- Permitir ações de investigação escolhidas pelo indivíduo a partir de capacidades disponíveis, com limites e custos do mundo, não por scripts que entreguem a resposta.
- Distinguir repetir para testar, repetir por hábito, insistir diante de obstrução e repetir uma ação por falta de alternativa percebida.
- Registrar tentativa sem efeito, sucesso, falha, efeito parcial e resultado desconhecido.
- Comparar previsões com observações; manter hipóteses candidatas, apoiadas, contraditas ou refutadas, sem apagar evidências originais.
- Medir novidade separadamente de utilidade, informação adquirida, confiança causal e sucesso da missão.
- Manter curiosidade e exploração livres de acesso privilegiado a B.
- Fazer o conhecimento experimental percorrer o contrato universal já definido: episódio individual → classificação → publicação opcional → aceite/recusa → consolidação → herança → consulta específica pelo descendente.
- Garantir que a arquitetura aceite uma mecânica fictícia em teste sem novos branches por nome de evento/objeto.

## Testes de regressão necessários

1. Uma hipótese sobre propriedade desconhecida pode ser criada sem o motor conhecer o tipo do objeto.
2. O indivíduo escolhe uma intervenção válida a partir de capacidades observáveis, sem receber a solução.
3. Duas hipóteses concorrentes geram previsões diferentes e um experimento pode distingui-las.
4. Tentativa sem efeito é preservada como evidência, sem virar fato confirmado.
5. Falha isolada pode atualizar hipótese/candidato sem criar habilidade validada.
6. Resultados repetidos independentes aumentam suporte sem duplicar a mesma evidência.
7. Resultado contraditório enfraquece/refuta hipótese sem apagar histórico.
8. Novidade estatística alta mas sem informação semântica não vira compreensão automática.
9. Novidade baixa com resultado causal informativo continua sendo aprendizagem possível.
10. O cérebro pode replanejar livremente e explorar sem penalidade por ausência de sucesso imediato.
11. Uma obstrução física não é classificada como falta de curiosidade nem como tentativa experimental bem-sucedida.
12. Hipótese/experimento atravessa memória, publicação, aceite, consolidação e três gerações preservando proveniência.
13. Conteúdo experimental privado ou derivado de B não pode chegar a chat, sensores ou herança.
14. A mesma infraestrutura funciona com objeto e operação fictícios, sem adicionar allowlists específicas.

## Limites

- Leitura estática; nenhum teste foi executado nesta etapa.
- Não foi realizado experimento populacional nem medida de aprendizagem real.
- Não se conclui que indivíduos atuais não aprendam nada; a conclusão é que não há um ciclo geral de investigação hipotético-experimental demonstrado pelos contratos inspecionados.
- Nenhum código de produção ou teste foi alterado.
- Nenhuma CI, PR ou merge foi iniciado.
