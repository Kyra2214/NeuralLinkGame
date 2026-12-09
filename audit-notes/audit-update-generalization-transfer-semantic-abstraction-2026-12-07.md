# Auditoria: generalização, transferência e abstração semântica

Data: 2026-12-07  
Branch: `fix/key-door-chat-stall-audit-2026-12-07`  
Escopo: leitura estática de memória contexto-ação, perfis sensório-motores, ledger de habilidades, avaliação de transferência e conhecimento semântico. Nenhum código de produção/teste foi alterado e nenhum teste foi executado nesta etapa.

## Resumo executivo

Há três mecanismos diferentes que não devem ser confundidos:

1. A memória contexto-ação recupera ações validadas quando o vetor sensorial quantizado é praticamente igual ao contexto observado.
2. O currículo registra demonstrações explícitas de habilidades definidas por objetivos e avalia compatibilidade sensório-motora entre corpos.
3. A memória semântica pode manter relações específicas entre ferramenta, alvo, material e resultado, incluindo uma hipótese contextual de ferramenta/material.

Esses mecanismos são úteis e alguns já evitam generalizações indevidas. Porém, não foi encontrado um mecanismo geral que aprenda uma regra abstrata a partir de experiências, identifique quais propriedades são relevantes, compare contextos novos, determine quando a regra é transferível e valide a transferência por desempenho. Compatibilidade de interfaces não demonstra generalização comportamental.

## Evidências

### 1. Memória de habilidades é baseada em assinatura numérica do contexto

Arquivo: `memory/learning_memory.py`.

- `_signature()` arredonda cada dimensão sensorial para uma casa decimal e gera SHA-256 da lista ordenada.
- A chave da habilidade combina esse hash com o vetor de ação arredondado a duas casas.
- `query()` procura somente o mesmo `context_hash`, com status `validated`.
- A consulta não usa identidade/semântica do objeto, propriedade, relação, capacidade, material ou causa.
- A habilidade recuperada é o padrão contexto-ação que obteve evidência; não contém uma regra explicativa geral.
- Evidência positiva repetida pode validar a ação; falhas repetidas podem refutar o padrão. Falha isolada não cria memória permanente.

Consequência: duas situações semanticamente equivalentes podem não recuperar a mesma habilidade se seus vetores diferirem além da quantização; situações semanticamente diferentes podem colidir no mesmo contexto numérico. A quantização é uma aproximação numérica, não uma abstração conceitual.

### 2. Perfil corporal descreve dimensão e nomes, não semântica completa

Arquivos: `domain/body_profile.py`, `domain/individual.py`, `domain/sensors.py`.

`BodyProfile` registra:
- ID do corpo, visual e colisor;
- nome do schema de ação e quantidade de saídas;
- lista ordenada de nomes de sensores e dimensões.

`SensorDescriptor` contém nome, dimensão e descrição. O perfil não carrega versão semântica por dimensão, unidades, normalização, parâmetros, identidade dos alvos, affordances, política de acesso ou transformação entre representações.

A ordem da lista e as dimensões compõem a interface observacional, mas não provam que duas entradas com mesmo nome/tamanho tenham o mesmo significado.

### 3. Transferência do currículo verifica compatibilidade estrutural superficial

Arquivo: `curriculum/skills.py`.

- O registro padrão define apenas três habilidades: `goal_navigation`, `hazard_avoidance` e `item_approach`.
- As regras definem nomes de sensores requeridos e schemas de ação permitidos.
- `_has_sensor()` aceita nome igual ou prefixo `required + "_"`.
- A avaliação verifica os mesmos requisitos no perfil de origem e no destino.
- A avaliação positiva afirma expressamente que interfaces atendem aos requisitos, mas não transfere pesos automaticamente.

A API não compara versão, dimensão do sensor requerido, semântica de cada entrada, unidades, normalização, parâmetros, alcance, affordances ou política de acesso. Portanto, a avaliação pode aprovar perfis estruturalmente parecidos sem demonstrar equivalência semântica.

O registro padrão de três habilidades também é um currículo explícito e limitado, não uma taxonomia universal de qualquer habilidade que surja em um mundo novo.

### 4. Ledger registra conclusão de objetivos, não mecanismo aprendido

`SkillLedger.record_episode()` cria demonstrações com base em objetivos concluídos, fase, revisão, geração, episódio e perfil corporal. A propriedade `demonstrated` verifica se todos os IDs de objetivos da definição aparecem entre os concluídos.

Isso prova que a missão/objetivos definidos foram concluídos naquele episódio. Não prova qual mecanismo o indivíduo descobriu, quais ações causaram o resultado, se a solução é transferível ou se ele consegue reproduzi-la em um contexto novo.

O ledger é append-only e deduplica por membro, habilidade, fase e geração. Essa identidade também significa que só uma demonstração por essa combinação é preservada no ledger.

### 5. Existe hipótese semântica contextual, mas o mecanismo é estreito

Arquivo: `memory/semantic_knowledge.py`.

Há uma capacidade valiosa: `interaction-result` pode ser interpretado como relação `can_destroy` quando há material e resultado de destruição bem-sucedida. `hypothesize_tool_material(tool, material)` consulta exatamente a combinação ferramenta/material e retorna suporte, confiança, sucessos, falhas, parciais e proveniência.

O código comenta explicitamente que evidência sobre madeira não deve ser generalizada automaticamente para pedra. Isso é uma proteção contra extrapolação indevida.

Limites:
- O caminho de interpretação reconhece tipos de mensagem específicos e a regra `can_destroy` depende de tokens específicos de efeito (`destroy`, `smash`, `break`).
- A hipótese pública é específica para ferramenta + material e não constitui um mecanismo genérico de abstração para relações arbitrárias.
- `query_relation()` faz consulta por igualdade exata de sujeito, relação e, quando fornecido, objeto.
- A rede neural recebe agregados de conhecimento semântico, não o conteúdo específico da hipótese nem uma escolha neural para consultar hipóteses concorrentes.
- Na interpretação, resultado isolado diferente de `partial`, `unknown` ou `uncertain` recebe confiança 1.0. A presença de proveniência não transforma uma alegação isolada em corroboração independente. Isso deve ser harmonizado com a auditoria anterior de confiança.

### 6. A avaliação de generalização populacional mede sucesso em fases, não transferência causal de uma habilidade

O relatório de generalização agrega execuções e sucessos por fase. É útil para comparar desempenho em diferentes desafios e sementes. Entretanto, desempenho em uma fase nova, por si só, não identifica se o indivíduo reutilizou uma abstração aprendida, descobriu outra solução, teve sorte ou recebeu uma condição mais fácil.

Para demonstrar transferência, é necessário controlar a exposição, a experiência anterior, as condições e a disponibilidade do conhecimento, além de comparar com um grupo sem essa experiência.

### 7. Não há demonstração de transferência neural efetiva entre corpos/contextos

O teste existente de transferência constrói um perfil circular e outro retangular e verifica que `goal_navigation` é considerado transferível. Ele não transfere pesos, não executa o indivíduo de destino, não mede desempenho e não verifica que os sinais sensoriais mantenham o mesmo significado.

O relatório da matriz inclui um aviso explícito de que compatibilidade de interfaces não demonstra transferência efetiva de pesos ou desempenho. A própria API mantém essa distinção.

## Conclusões

1. A memória contexto-ação generaliza pouco além da assinatura sensorial quantizada.
2. O currículo possui três regras padrão e avalia compatibilidade por nomes de sensores/prefixos e schemas exatos de ação.
3. O perfil corporal registra dimensão e ordem, mas não contrato semântico completo.
4. O ledger comprova conclusão de objetivos, não descoberta de mecanismo ou capacidade transferível.
5. A memória semântica já protege parcialmente contra extrapolação de material, mas sua hipótese é específica e não universal.
6. Confiança 1.0 para uma alegação isolada continua sendo incompatível com a exigência de corroboração independente.
7. Métrica de sucesso em fases não prova transferência de conhecimento.
8. Não há evidência de que o teste de transferência atual valide comportamento, pesos ou aprendizagem no corpo de destino.

## Direção arquitetural a avaliar

- Separar evidência episódica, hipótese semântica, abstração aprendida, habilidade procedural e sucesso de missão.
- Representar abstrações por relações/propriedades e condições observadas, não por nomes de objetos codificados em regras do motor.
- Preservar escopo: material, ferramenta, ambiente, corpo, capacidade, contexto e condições relevantes.
- Permitir que uma hipótese seja testada em contexto diferente sem presumir que a regra é universal.
- Registrar quais dimensões/propriedades sustentam a equivalência entre dois contextos e quais são desconhecidas.
- Evoluir o contrato de sensores para incluir versão semântica, significado por dimensão, unidades, normalização, parâmetros e política de acesso.
- Avaliar compatibilidade em três níveis separados: estrutural, semântico e empírico.
- Não transferir pesos só porque nomes/dimensões coincidem; exigir migração/adaptação explícita e validação comportamental.
- Medir transferência com tarefas pareadas: experiência original, tarefa nova relacionada, tarefa nova não relacionada e grupo de controle sem a experiência.
- Testar generalização composicional: ferramenta conhecida + material novo; ferramenta nova + propriedade conhecida; relação conhecida em arranjo de objetos novo.
- Preservar falhas e contradições como evidências; não converter uma observação positiva isolada em regra universal.
- Manter B completamente fora das entradas, abstrações e avaliações acessíveis ao cérebro.

## Testes de regressão necessários

1. Dois contextos com vetores diferentes, mas propriedades semânticas equivalentes, podem recuperar uma hipótese candidata sem copiar uma ação automaticamente.
2. Dois contextos com vetores parecidos, mas propriedades/affordances diferentes, não compartilham habilidade sem validação.
3. A mesma relação pode ser consultada com escopo explícito de material, ferramenta, ambiente e condições.
4. Evidência de madeira não autoriza hipótese sobre pedra sem teste.
5. Uma experiência positiva isolada permanece hipótese, não fato corroborado com confiança máxima.
6. Evidências independentes e contraditórias alteram suporte sem apagar proveniência.
7. Um tipo de objeto/relação fictício pode ser aprendido sem branch novo em código por nome.
8. Transferência estrutural positiva não é rotulada como transferência comportamental.
9. Sensores com mesmo nome/tamanho e semânticas diferentes são incompatíveis.
10. Migração entre schemas sensoriais preserva ou transforma explicitamente unidades e significado.
11. Transferência de uma habilidade entre corpo circular e retangular exige avaliação empírica no corpo de destino.
12. O teste de transferência compara grupo com conhecimento herdado e grupo sem conhecimento herdado.
13. O indivíduo consegue adaptar uma regra quando muda apenas uma propriedade relevante e rejeitá-la quando muda uma propriedade crítica.
14. Conhecimento herdado mantém escopo e proveniência após três gerações.
15. O sucesso da missão não é usado como prova automática de qual abstração foi aprendida.
16. Nenhum caminho de transferência introduz coordenadas, direção, distância ou pistas de B.

## Limites

- Leitura estática da branch indicada; nenhum teste foi executado nesta etapa.
- Testes existentes foram inspecionados, não reexecutados.
- Não foi realizado experimento A/B de transferência ou avaliação de desempenho em corpos distintos.
- A existência de hipótese ferramenta/material foi confirmada; não foi demonstrada generalização neural dessa hipótese.
- Nenhum código de produção ou teste foi alterado.
- Nenhuma CI, PR ou merge foi iniciado.
