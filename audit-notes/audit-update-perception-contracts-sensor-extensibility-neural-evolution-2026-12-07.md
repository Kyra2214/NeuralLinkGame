# Atualização da auditoria: percepção, contratos sensório-motores e evolução neural
Data: 2026-12-07
Branch: `fix/key-door-chat-stall-audit-2026-12-07`

## Escopo e método

Inspeção estática dos sensores, composição de observação, perfis corporais, snapshots, restauração de sensores, expansão de redes e avaliação de transferência de habilidades.

Nenhum código de produção ou teste foi alterado. Nenhum teste foi executado nesta etapa. Nenhum CI, PR ou merge foi iniciado.

## 1. A observação é um vetor ordenado, não uma representação de objetos

`SensorSuite.observe()` concatena os resultados dos sensores em ordem e valida dimensão e valores finitos. Cada sensor declara nome, tamanho e descrição.

Isso dá estabilidade estrutural, mas os sensores padrão entregam sinais comprimidos:
- `ProximitySensor` retorna apenas distância normalizada e código numérico de categoria;
- seleciona somente o alvo mais próximo entre os tipos configurados;
- não informa ID do alvo, identidade de instância, propriedades, capacidades, inventário, affordances ou relação com outros objetos;
- quando não há alvo no alcance, retorna um vetor sentinela.

Os raios também entregam distância e categoria por direção, não identidade nem propriedades do objeto atingido. O cérebro pode inferir que algo de determinada categoria ocupa uma direção, mas não consegue consultar um contrato genérico de capacidades do objeto.

**Efeito:** proximidade de chave e porta pode ser detectada como categorias, mas o cérebro não recebe a chave específica, seu estado, seu conteúdo ou o requisito da porta. Também não recebe uma lista de alvos que possa selecionar numa ação de interação.

## 2. A semântica do sensor não está completamente descrita no perfil

`SensorDescriptor` contém `name`, `output_size` e `description`. `BodyProfile.sensor_schema` persiste somente pares `(name, output_size)`.

Não ficam registrados no perfil:
- versão do contrato semântico;
- ordem e significado individual de cada dimensão;
- unidades, normalização e convenções de valores sentinela;
- parâmetros que alteram o que o sensor enxerga, como alcance, campo de visão e categorias;
- política de acesso/classificação dos dados percebidos.

Dois sensores podem ter o mesmo nome e tamanho, mas produzir significados diferentes. O perfil atual não consegue distinguir esses contratos. Isso é importante porque o projeto usa o perfil para metadados populacionais e para avaliar transferência de habilidades.

## 3. Transferência de habilidade pode aprovar compatibilidade superficial

`SkillTransferRegistry.evaluate()` compara:
- `action_schema` com uma lista de schemas permitidos;
- nomes de sensores por igualdade ou prefixo.

Não compara tamanho do sensor, versão semântica, parâmetros, normalização, alcance, política de acesso ou compatibilidade de cada canal. A regra `item_approach`, por exemplo, aceita qualquer sensor cujo nome seja `proximity` ou comece com `proximity_`, desde que o schema de ação seja permitido.

O próprio relatório avisa que elegibilidade não significa transferência efetiva de pesos. Ainda assim, o booleano `transferable=True` pode sugerir uma compatibilidade maior do que a verificada.

**Direção:** a compatibilidade precisa ser baseada em contratos versionados e capacidades semânticas explícitas, com níveis separados para compatibilidade de observação, compatibilidade de ação, transferibilidade de representação e transferência empiricamente validada. Nome semelhante não é prova de equivalência.

## 4. Snapshot de sensores é uma lista fechada de tipos

`IndividualSnapshot.capture()` chama `_sensor_to_dict()` para cada sensor. A função reconhece uma lista fixa de classes. Um novo sensor, mesmo implementando o protocolo `Sensor`, causa erro `Sensor sem serializador`.

A restauração `_sensor_from_dict()` também possui uma tabela fixa de tipos. Um tipo futuro não pode ser restaurado sem editar essa função.

A configuração de fase `build_sensors_from_config()` repete o mesmo padrão: cadeia de condições para cada tipo conhecido. Portanto, o protocolo de sensor é aberto na tipagem, mas fechado em configuração e persistência.

Isso cria manutenção duplicada e impede que um sensor novo percorra automaticamente criação → perfil → snapshot → restauração → herança. Não basta aceitar qualquer tipo sem validação: cada contrato precisa de identificador, versão, parâmetros validados e política de acesso, preservando a rejeição segura de sensores desconhecidos ou privilegiados.

## 5. Restauração de snapshot preserva a dimensão, mas pode restaurar placeholders

Para sensores de memória sem banco local, o snapshot restaura `_SnapshotMemoryFeatureSensor`, que retorna zeros com o número de entradas esperado. Isso mantém a forma do vetor, mas não restaura a fonte de conhecimento nem a semântica ativa do sensor.

Essa distinção deve ser explícita: snapshot estrutural não equivale a restaurar contexto de memória, proveniência ou capacidade de consulta. O ciclo de vida precisa reconectar dependências por identificadores e escopo do experimento, ou marcar o sensor como indisponível em vez de apresentar zeros como se fossem uma observação legítima sem origem.

## 6. Expansão neural preserva pesos antigos, mas não transfere significado novo

`_expand_brain_inputs()` delega a `expand_brain()`. O mecanismo é desenhado para preservar parâmetros existentes ao aumentar dimensões; entradas novas são inicializadas sem pesos herdados relevantes (documentação/testes históricos descrevem pesos novos zerados). Saídas adicionais são inicializadas deterministicamente pela semente.

Isso evita deslocar o significado das entradas antigas, mas não significa que a rede compreenda a nova dimensão. Um sensor de inventário ou uma saída de interação pode existir estruturalmente sem que o cérebro saiba interpretar ou usar essa informação.

A evolução também pode mutar parâmetros e topologia depois da expansão. Não há evidência nesta inspeção de um mecanismo que atribua semântica ou currículo específico às dimensões recém-adicionadas. A aprendizagem precisa ocorrer por experiência, e a compatibilidade de linhagem deve distinguir:
- dimensões herdadas com significado preservado;
- dimensões novas ainda não interpretadas;
- dimensões removidas/incompatíveis;
- mudanças de significado em posição já existente.

## 7. A ordem de sensores é parte do contrato e precisa ser imutável ou versionada

A observação é concatenação sequencial. Alterar a ordem, inserir um sensor no meio ou mudar o significado de uma posição pode fazer pesos herdados receberem outro dado sem erro dimensional.

O `BodyProfile` registra nomes e tamanhos ordenados, o que detecta algumas mudanças, mas não mudanças semânticas sob o mesmo nome/tamanho. A política recomendada é identidade estável por canal, versão semântica, migração explícita e compatibilidade por mapeamento, nunca por coincidência de dimensão.

## 8. Matriz de regressão necessária

1. Sensor de teste inventado implementa o protocolo e é registrado sem editar múltiplas listas centrais.
2. O sensor percorre configuração, observação, perfil, snapshot, restauração e herança.
3. Sensor sem serializador ou versão incompatível falha de forma explícita e observável.
4. Snapshot com dependência de memória indisponível não substitui conhecimento por zeros indistinguíveis.
5. Dois sensores com mesmo tamanho e nomes parecidos, mas semânticas diferentes, não são considerados equivalentes.
6. Alterar parâmetros/normalização/ordem gera nova assinatura de contrato.
7. Adicionar dimensão preserva o significado e os pesos das dimensões antigas.
8. A dimensão nova é identificada como não aprendida, sem atribuir conhecimento fictício.
9. Alterar ou remover saída de ação não reinterpreta silenciosamente saídas herdadas.
10. Transferência de habilidade rejeita perfil que só compartilha prefixo de nome, mas difere em contrato semântico.
11. Compatibilidade de perfil não é reportada como transferência empiricamente comprovada.
12. Sensores e canais privados não entram em perfil compartilhável, snapshot herdável ou entrada neural sem autorização positiva.
13. A percepção de objetos disponibiliza apenas propriedades/capacidades efetivamente observáveis pelo indivíduo.
14. O conjunto de alvos percebidos permite seleção de instância sem revelar IDs ou relações privadas do ambiente.
15. A observação neural e os dados de depuração são estruturas separadas e não intercambiáveis.

## 9. Direção arquitetural recomendada

Adotar contratos versionados de percepção e ação:
- cada canal tem identidade estável, versão, dimensão, significado, unidade/normalização, parâmetros e classificação de acesso;
- sensores são registrados por um mecanismo extensível validado, sem listas de tipos replicadas em criação, snapshot e restauração;
- capacidades percebidas são descrições observáveis, não referências a componentes internos do mundo;
- cada observação de entidade tem proveniência e escopo, permitindo selecionar um alvo percebido sem conceder acesso ao estado oculto;
- snapshots guardam identidade/versionamento dos contratos e reconectam dependências externas explicitamente;
- migrações de contrato preservam dados antigos e registram quais dimensões ficaram novas/incompatíveis;
- avaliação de herança e transferência separa compatibilidade estrutural, semântica e evidência empírica.

Esse mecanismo deve ser genérico. Não criar registries especiais para chave, porta, teleporte ou NPC. São capacidades de objetos e ações que obedecem ao mesmo contrato.

## 10. Conclusão

A arquitetura atual tem uma base útil: sensores tipados, vetor com dimensão validada, perfil corporal e expansão de rede que preserva parâmetros anteriores. Porém, a percepção de objetos é fortemente comprimida, os contratos de sensor não carregam semântica suficiente, a serialização depende de listas fixas e a avaliação de transferência pode aprovar interfaces apenas por nome/prefixo.

A expansão dimensional mantém compatibilidade numérica, não compreensão. Para o objetivo do NeuralLinkGame, a rede precisa receber observações semanticamente identificáveis e ter espaço de ação versionado, enquanto aprende por experiência o que fazer com elas.

**Status:** auditoria estática. Sem alterações de motor/testes e sem execução de testes.
