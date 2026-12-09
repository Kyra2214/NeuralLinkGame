# Atualização da auditoria: interação universal, percepção e ação neural
Data: 2026-12-07
Branch: `fix/key-door-chat-stall-audit-2026-12-07`

## Escopo e método

Inspeção estática de `ModularIndividual`, sensores padrão, componentes de inventário/interação, `ObjectiveSystem`, regras de cenário, carregamento de entidades, gerador de fases em grade e testes relacionados.

Nenhum código de produção ou teste foi alterado. Nenhum teste foi executado nesta etapa. Nenhum CI, PR ou merge foi iniciado.

## 1. O contrato de ação neural ainda é somente movimento

`ModularIndividual.action_size` retorna duas saídas para o corpo circular e duas para o corpo diferencial. `action_schema` identifica `direction_xy_v1` ou o esquema de direção diferencial.

`ModularIndividual.act()` consome essas saídas exclusivamente em `DirectionalMovement.apply_action()` ou `DifferentialDriveMovement.apply_action()`. Não existe no contrato do indivíduo uma saída para:
- selecionar um alvo percebido;
- iniciar interação;
- coletar deliberadamente um objeto;
- tentar abrir uma porta;
- usar ferramenta ou item;
- examinar/ativar um mecanismo.

O ciclo `observe → decide → act` está conectado, mas o conjunto de ações que o cérebro pode escolher não inclui interação geral. Os componentes de cenário podem executar ações, porém por regras declarativas avaliadas pelo `ScenarioSystem`, não por uma escolha neural geral.

## 2. O inventário existe, mas não é observado pelo cérebro

`ModularIndividual.create()` e `create_rectangle()` adicionam `Inventory`. O componente guarda IDs de itens e permite `add()`/ `contains()`.

Os sensores padrão são:
- estado próprio;
- raios;
- contato;
- proximidade de categorias como inimigo, chave, porta e armadilha.

Não existe `InventorySensor` no conjunto padrão nem foi encontrado outro sensor que exponha os itens atualmente carregados. `ProximitySensor` pode indicar presença/distância e categoria de uma chave ou porta, mas não revela se a chave já está no inventário.

Consequência: uma regra de porta pode consultar o inventário no motor, mas o cérebro não recebe diretamente essa informação pela observação neural.

## 3. A coleta de chave depende de objetivo COLLECT, não da presença da chave

`PhaseLoader` transforma uma entidade de tipo `key` em `Collectible`, com `key_id` padrão `main-key`.

No `ObjectiveSystem`, o código que marca `Collectible.collected`, adiciona o `item_id` ao inventário, desativa a entidade e emite `item.collected` está no ramo `ObjectiveKind.COLLECT`. A mera presença de um componente `Collectible` não ativa esse ramo.

O gerador de fases em grade cria somente um objetivo `REACH` para o ponto B. Não cria um objetivo `COLLECT` para cada bloco `key`. Portanto, no caminho padrão da grade, a chave pode existir e ser visível ao sensor de proximidade, mas não há garantia de que seja coletada ou adicionada ao inventário.

Isso confirma uma falha de integração entre editor/gerador de fase, objetivo e inventário, não uma falha isolada do componente `Inventory`.

## 4. A porta pode ser aberta por regra externa, sem escolha neural de interação

`OpenDoorAction` verifica `DoorState.required_key_id` contra o inventário e emite `door.opened` quando abre pela primeira vez. Essa verificação é útil, mas:
- a ação é chamada pelo `ScenarioSystem` ao satisfazer uma regra;
- a ação recebe um alvo fixo `door_entity_id`;
- a própria ação não exige proximidade do indivíduo em relação à porta;
- não existe saída neural de interação que escolha a porta percebida;
- se `required_key_id` estiver vazio, a verificação de chave é ignorada.

A proximidade pode ser incluída em uma regra declarativa separada, mas isso ainda é lógica de cenário predeterminada. Não equivale ao indivíduo escolher interagir com uma porta com base na percepção e no que aprendeu.

Os testes existentes comprovam a condição de inventário em `OpenDoorAction` e a emissão única de `door.opened`. Não comprovam o ciclo completo conduzido pelo cérebro.

## 5. O sistema de cenário já tem outras ações, mas não um protocolo universal

Existem ações de pegar/soltar objetos carregáveis, empurrar, neutralizar entidade, ativar entidade, abrir porta, emitir eventos e alterar estado.

Elas são classes de ação específicas do sistema de regras, acionadas por condições declarativas. Não constituem um espaço de ação neural universal. Acrescentar uma nova mecânica atualmente tende a exigir:
- componente/estado da mecânica;
- condição e/ou ação de cenário;
- configuração da regra;
- evento de resultado;
- código de interpretação/publicação, quando aplicável.

Isso é funcional para cenários roteirizados, mas não satisfaz o requisito do projeto de o indivíduo descobrir e escolher como operar mecanismos ainda desconhecidos.

## 6. Consequências e memória: a captura ainda é parcial e baseada em nomes

O episódio captura resultados de alguns nomes de eventos de interação para gerar registros `interaction-result` e oportunidades de publicação. A descoberta explícita também percorre blocos separados para coleta, abertura de porta e ativação.

Isso preserva algumas consequências, mas é novamente uma lista fechada de nomes. Um mecanismo novo pode emitir um evento válido e ser gravado pelo recorder wildcard, mas não necessariamente criar experiência semântica individual ou publicação coletiva.

Além disso, o evento `item.collected` carrega `item_id` e `key_id`, enquanto `door.opened` carrega entidade da porta e ator. A associação entre chave e porta pode ser inferida se esses detalhes forem publicados juntos em mensagens ou evidências consultáveis. A política de sigilo deve filtrar relações privilegiadas, não apenas coordenadas e nomes de campos.

## 7. Matriz de regressão ponta a ponta necessária

A validação precisa usar uma mecânica fictícia de teste, não um caso especial codificado como chave/porta.

1. Um objeto desconhecido é percebido sem revelar propriedades não observadas.
2. O cérebro pode selecionar uma interação genérica com o alvo percebido.
3. A tentativa produz resultado observável, inclusive falha e ausência de efeito.
4. O evento/experiência é registrado automaticamente na memória episódica individual.
5. A consequência pode ser classificada e compartilhada sem uma allowlist de nomes de evento.
6. O destinatário examina a descoberta e escolhe aceitar ou ignorar.
7. O conhecimento aceito pode ser consultado e usado em contexto posterior.
8. A ação de interação não é executada automaticamente só porque o alvo está próximo.
9. A chave no inventário aparece na percepção neural, sem revelar a associação privilegiada com a porta.
10. A chave só entra no inventário após coleta válida.
11. A porta fechada sem chave rejeita a tentativa e preserva evidência de falha.
12. A porta com chave correspondente só abre após escolha de interação do indivíduo.
13. A chave não abre outra porta com requisito diferente.
14. Múltiplos pares funcionam sem regra específica por nome ou ID.
15. Uma interação nova inventada no teste percorre o mesmo pipeline de evento, memória, comunicação e herança.
16. Resultado de interação preserva ator, alvo, contexto, ação tentada, consequência, proveniência e confiança.
17. Nenhuma percepção, mensagem, memória herdada ou saída neural revela B ou a associação secreta.
18. Snapshot e expansão do cérebro mantêm compatibilidade do esquema de ação e sensores sem atribuir significado falso às novas dimensões.

## 8. Direção arquitetural recomendada

A solução deve introduzir um contrato genérico de ação/interação:
- observação fornece entidades/capacidades percebidas e estado acessível ao indivíduo;
- cérebro escolhe uma intenção de interação e um alvo dentro do conjunto percebido;
- dispatcher valida alcance, capacidade, pré-condições e permissões;
- mundo executa a tentativa e emite um envelope universal de resultado;
- sucesso, falha, bloqueio e ausência de efeito são experiências;
- memória individual registra a tentativa e consequência;
- classificador determina se a experiência é candidata a conhecimento;
- comunicação coletiva oferece conteúdo com proveniência e classificação de acesso;
- cada destinatário decide aceitar/ignorar;
- memória herdada mantém conteúdo e evidência sem impor ação.

A ação deve ser declarativa quanto à intenção, não uma chamada direta a classe de mecânica específica. Componentes de mundo fornecem capacidades/contratos extensíveis; o cérebro não recebe acesso direto a objetos Python nem regras privilegiadas do ambiente.

A percepção também precisa respeitar política de acesso. O inventário do próprio indivíduo pode ser observado; a associação secreta entre chave e porta, o destino B e metadados de debug permanecem privados.

## 9. Conclusão

A auditoria confirma que o motor tem componentes de inventário, coleta, porta e várias ações de cenário, mas não possui uma interface neural geral de interação. A rede escolhe movimento; regras do cenário executam as interações. O inventário não aparece nos sensores padrão. No gerador de grade, uma chave não ganha automaticamente um objetivo `COLLECT`, embora o coletor só seja processado por esse tipo de objetivo.

Portanto, a chave/porta não deve ser corrigida apenas com mais uma regra de cenário. É necessário fechar a cadeia percepção → intenção neural → validação → consequência → memória → conhecimento.

**Status:** auditoria estática. Sem alterações de motor/testes e sem execução de testes.
