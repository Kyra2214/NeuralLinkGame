# Auditoria de adaptação a ambientes desconhecidos e mudanças de regras
**Data:** 2026-12-07  
**Branch:** `fix/key-door-chat-stall-audit-2026-12-07`  
**Base inspecionada:** `d3ed6dbe10120008061b049917a5a5e23d8e6f5e`  
**Escopo:** catálogo de elementos, validação/carregamento de fases, sensores, variação de mapas e avaliação de generalização. Inspeção estática; nenhum teste executado.

## 1. Resumo executivo

O projeto consegue criar variações geométricas reproduzíveis de fases e possui um catálogo de elementos extensível na camada de autoria/validação. Isso é uma boa base para testar robustez a mapas diferentes.

A adaptação a mecânicas realmente novas ainda é limitada por contratos fechados em pontos centrais: o catálogo permite registrar tipos, mas o carregador de mundo usa factories condicionais fixas; o construtor de sensores aceita uma lista fixa de tipos; sensores de proximidade e raios reduzem entidades a categorias numéricas com fallback comum. Assim, um tipo novo pode ser reconhecido na fase customizada e ainda não possuir runtime, percepção ou ação correspondente.

## 2. Achados

### A1. Catálogo de elementos é extensível, mas a execução não herda essa extensibilidade
**Severidade:** crítica para ambientes com mecânicas novas.

`ElementCatalog.register()` permite registrar um novo `ElementDefinition`. `PhaseValidator` pode receber catálogo customizado e validar propriedades. Porém, `PhaseLoader._create_entity()` usa uma cadeia fixa de tipos e termina com `Tipo de elemento sem factory` para tipos não implementados.

Portanto, registrar um novo tipo não basta para torná-lo executável. O sistema de autoria e o runtime não compartilham um contrato de plugin/factory extensível.

### A2. Validação de fase depende de catálogo, mas carregamento depende de outro conjunto fixo
**Severidade:** alta.

O validador consulta `ElementCatalog`, enquanto o loader instancia componentes por condicionais próprias. Mesmo que um catálogo customizado aceite um tipo, não há garantia de que o loader saiba construir seu corpo, propriedades, colisão, comportamento ou eventos. Falta validar a compatibilidade entre definição registrada e implementação runtime antes de iniciar o experimento.

### A3. Tipos de sensores são fechados no construtor de configuração
**Severidade:** alta.

`build_sensors_from_config()` reconhece explicitamente `self_state`, `rays`, `world_bounds`, `contact`, `body_dimensions`, `goal_vector` e `proximity`; qualquer outro tipo resulta em erro. Não há registry/entry point que permita adicionar sensor por definição versionada e capability descriptor.

### A4. Entidades desconhecidas perdem identidade semântica nos sensores espaciais
**Severidade:** alta.

`_entity_category_code()` mapeia um conjunto fixo de tipos para códigos numéricos e todos os demais recebem código 6. `ProximitySensor` só considera os `target_types` configurados; `RaySensor` pode detectar geometria, mas entrega categoria compactada. Um novo tipo de objeto pode ser invisível ao sensor de proximidade ou indistinguível de outros tipos desconhecidos no sinal categórico.

### A5. Variações de fase testam principalmente geometria conhecida
**Severidade:** média-alta.

`PhaseVariationGenerator` usa uma lista fixa de tipos geométricos (`wall`, `obstacle`, `moving_obstacle`, `platform`, `door`) e altera posição de goal/escala de obstáculos conforme configuração. `NovelPhaseGenerator` requer início, chegada e obstáculos e randomiza o layout destes. Isso gera mapas diferentes, mas não introduz novas leis físicas, propriedades, affordances, ferramentas, regras de interação ou tipos de entidade.

### A6. Generalização é avaliada por rótulos externos de coorte
**Severidade:** média-alta.

`OverfittingDetector` calcula taxas por coortes `training`, `evaluation` e `novel`, conforme o rótulo informado em cada `PhaseOutcome`. Ele não verifica se a fase realmente contém entidade, regra, propriedade ou mecânica inédita; não mede distância semântica entre ambientes nem contaminação de conteúdo.

### A7. Mudança de regra durante a vida não possui contrato geral de detecção/adaptação
**Severidade:** alta.

O mundo executa componentes e regras de cenário, mas não há uma interface geral para informar ao indivíduo que uma regularidade observada mudou, comparar versão anterior/nova, invalidar conhecimento afetado e replanejar. Eventos podem registrar alterações pontuais, mas isso não equivale a um mecanismo de detecção de mudança de distribuição ou revisão de modelo de mundo.

### A8. Compatibilidade corporal/sensorial não garante equivalência de significado
**Severidade:** alta.

`BodyProfile.sensor_schema` descreve nomes e dimensões, não semântica versionada por entrada, unidades, normalização, ranges ou affordances. A auditoria anterior de transferência identificou que a compatibilidade nominal de sensores/ações pode aprovar transferência sem demonstrar equivalência funcional. Mudança de significado com mesmo nome/tamanho pode reinterpretar pesos herdados.

### A9. Ambiente desconhecido pode ser rejeitado antes de o indivíduo ter oportunidade de explorá-lo
**Severidade:** alta para extensibilidade aberta.

A validação de fase exige que o tipo esteja no catálogo, e o runtime exige factory correspondente. Isso é correto para integridade operacional, mas significa que o sistema não consegue representar/instanciar uma entidade desconhecida como objeto observável genérico, sem comportamento ativo, para que o indivíduo investigue suas propriedades. Não há fallback seguro de entidade desconhecida com identidade, geometria e propriedades observáveis.

## 3. Contrato necessário para adaptação aberta

- Separar identidade de entidade, propriedades observadas, capacidades, affordances e implementação física.
- Permitir que um elemento desconhecido seja instanciado como entidade genérica observável quando for seguro, sem fingir que seu comportamento é conhecido.
- Usar registry extensível e versionado para factories, sensores, ações, eventos e regras.
- Fazer o validador verificar se cada definição possui runtime suportado ou fallback genérico explícito.
- Dar sensores uma representação composicional: identidade local, atributos observáveis, estado, capacidades percebidas e incerteza.
- Preservar atributos desconhecidos em vez de colapsá-los em uma categoria genérica indistinguível.
- Permitir mudanças de regras durante a execução com eventos versionados, observabilidade e proveniência.
- Identificar quais conhecimentos foram afetados pela mudança e pedir revisão/teste, sem apagar evidência histórica.
- Variar não só posição/escala, mas propriedades, mecanismos, causalidade, condições temporais e affordances.
- Medir novidade real do ambiente por conteúdo semântico e mecânico, não apenas rótulo `novel`.
- Separar generalização de mapa, objeto, propriedade, mecânica, regra, corpo e tarefa.
- Não revelar B nem usar conhecimento do avaliador como pista de adaptação.

## 4. Testes de regressão propostos

Nenhum teste abaixo foi executado.

1. Registrar elemento customizado no catálogo e confirmar que a validação/runtime concordam sobre suporte.
2. Tentar carregar tipo validado sem factory e exigir erro antecipado, explícito e rastreável.
3. Instanciar tipo desconhecido como entidade genérica observável, sem ações/física inventadas.
4. Preservar propriedades customizadas desconhecidas em serialização, snapshot e herança.
5. Registrar sensor customizado e construí-lo por registry versionado.
6. Rejeitar versão de sensor incompatível mesmo quando nome e dimensão coincidem.
7. Testar entidade nova no ProximitySensor sem incluí-la em lista fixa de target_types.
8. Distinguir vários tipos desconhecidos sem atribuir a todos a mesma categoria semântica.
9. Permitir descoberta de propriedades sem conceder ao sensor acesso a propriedades ocultas.
10. Variar mecânica de uma porta sem mudar o nome do tipo e confirmar detecção de mudança semântica.
11. Alterar regra durante episódio e verificar evento, percepção, revisão de conhecimento e plano.
12. Variar affordance de objeto mantendo geometria idêntica e avaliar adaptação.
13. Criar fase novel com mecânica nova e não apenas obstáculo em posição diferente.
14. Verificar que a coorte `novel` é validada por diferenças reais de conteúdo.
15. Testar contaminação entre fases de treino e avaliação por entidade/regra/seed compartilhada.
16. Medir transferência em corpo com sensores semanticamente equivalentes e não apenas nomes iguais.
17. Medir falha de transferência quando unidade, normalização ou significado muda.
18. Preservar conhecimentos antigos com validade contextual e marcar os que precisam revalidação.
19. Comparar mapa inédito, objeto inédito, regra inédita e mecânica inédita como condições separadas.
20. Confirmar que mudanças e novos tipos não introduzem pistas sobre objetivo oculto.

## 5. Prioridade sugerida

1. Unificar catálogo, validação e runtime por registry/factory versionado.
2. Criar entidade genérica segura para observação de elementos desconhecidos.
3. Tornar sensores e ações extensíveis sem lista fechada central.
4. Implementar detecção de mudança de regra e revalidação contextual de conhecimento.
5. Ampliar geradores de avaliação para novidades mecânicas/semânticas.
6. Fortalecer compatibilidade de transferência com semântica completa.
7. Validar generalização em famílias independentes de mapas, objetos, regras e tarefas.

## 6. Limites desta rodada

- Inspecionados diretamente: `domain/elements.py`, `domain/phase.py`, `domain/phase_validation.py`, `engine/phase_loader.py`, `domain/sensors.py`, `domain/body_profile.py`, `curriculum/variants.py`, `curriculum/novel.py`, `curriculum/generalization.py` e testes de sensores, fases e transferência.
- Os achados sobre runtime/factory foram inferidos pela leitura conjunta de catálogo, validador e loader; nenhum tipo customizado foi executado.
- Nenhum teste executado.
- Nenhum código de produção ou teste alterado.
- Nenhum CI, PR ou merge iniciado.
- `main` permanece intocada.
