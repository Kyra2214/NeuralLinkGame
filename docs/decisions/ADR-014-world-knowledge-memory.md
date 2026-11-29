# ADR-014: Memória coletiva espacial do mundo

- **Status:** Aceito
- **Data:** 2026-11-29

## Contexto

A memória episódica registra o que um indivíduo fez e o que aconteceu com ele. Isso não basta para representar fatos que a população descobriu sobre o ambiente. Um indivíduo pode observar que a célula (200, 0) é verde e morrer; os herdeiros precisam continuar tendo acesso a essa informação sem confundir a experiência do predecessor com uma ordem de ação.

## Decisão

Criar uma memória espacial coletiva, persistente e separada da memória episódica:

1. Identificar observações por mapa/revisão, camada e coordenadas de célula.
2. Permitir atributos extensíveis, sem limitar o sistema a cores ou a uma topologia linear.
3. Preservar cada evidência com autor, linhagem/geração, episódio, tick, confiança e horário.
4. Nunca apagar evidências antigas quando uma nova observação contradiz a anterior.
5. Expor a visão mais recente por atributo e o histórico de evidências.
6. Permitir que qualquer indivíduo consulte fatos coletivos, mas não impor a estratégia observada por outro indivíduo.
7. Manter memória de mundo, memória episódica e memória genética/neural como conceitos separados.

## Consequências

- A morte de um indivíduo não apaga o conhecimento ambiental que ele registrou.
- Duas observações incompatíveis podem coexistir; a consulta identifica a mais recente e preserva as fontes anteriores.
- Cada adaptador de ambiente será responsável por registrar o que seus sensores realmente observaram.
- A memória simbólica ainda precisa ser convertida em percepção/entradas adequadas ao cérebro para influenciar decisões neurais. A existência do banco, sozinha, não prova aprendizado comportamental.
- Mapas diferentes e camadas diferentes não compartilham fatos por engano.

## Princípio

**O indivíduo herda o conhecimento do mundo, não uma obrigação de repetir o caminho de quem veio antes.**


## Histórico de resultado por célula

Cada registro também pode guardar o resultado daquela exploração: delta de experiência/pontuação (por exemplo, +2 por descoberta ou -2 quando não houve descoberta), direção de entrada e uma nota contextual. Esses valores descrevem o que aconteceu com o indivíduo que explorou a célula. Eles não são creditados automaticamente ao herdeiro.

O herdeiro consulta as experiências e suas origens, compara resultados e decide por conta própria se vale a pena seguir, evitar ou testar novamente aquele caminho. Resultados positivos e negativos permanecem no histórico, inclusive quando observações posteriores divergem. A API mantém esses campos separados dos atributos ambientais e faz migração do banco v1 para v2 sem descartar registros anteriores.


## Unificação com a conversa entre indivíduos

A comunicação entre indivíduos vivos e a herança entre gerações não são dois mecanismos. Ambos são acesso ao mesmo **histórico coletivo compartilhado**:

- Um indivíduo vivo publica uma mensagem ou relato de experiência.
- Outros indivíduos vivos podem consultar as mensagens novas durante a exploração.
- Uma nova geração consulta o mesmo histórico, inclusive mensagens antigas, sem cópia especial de herança.
- Mensagens podem ser transmitidas a toda a população ou endereçadas a um indivíduo.
- Cada registro preserva autor, geração, episódio, tick e conteúdo.
- A leitura não concede pontos nem obriga a repetir a decisão do emissor.

WorldKnowledgeMemory agora mantém observações espaciais e mensagens coletivas no mesmo repositório SQLite. EpisodeRunner.publish_collective_message e EpisodeRunner.read_collective_messages expõem o canal. O cursor after_message_id permite acompanhar somente as mensagens novas, enquanto o valor padrão permite consultar o histórico disponível.

**Definição:** conversar é compartilhar conhecimento enquanto as vidas coexistem; herdar é continuar consultando esse mesmo conhecimento depois que uma vida termina. Não há uma memória de conversa e outra memória de herança.


## Comunicação ativa integrada à decisão

Além de armazenar e expor mensagens, o EpisodeRunner agora possui integração opcional de comunicação ativa (`collective_communication_enabled`). Quando ativada, cada passo publica uma mensagem `action-experience` com célula de origem, ação, recompensa efetivamente obtida, célula seguinte e pontuação. Antes de decidir, o indivíduo ingere mensagens novas pelo cursor e agrega evidências por célula e ação. Se uma ação compartilhada tiver recompensa média positiva na mesma célula, ela pode ser reutilizada; caso contrário, o cérebro neural segue como alternativa. Resultados negativos são armazenados e reduzem a média, mas não são convertidos em uma ordem de evitar a célula. Nenhum ponto é transferido entre indivíduos.

O experimento A-B ativa essa integração para os cinco indivíduos. A comunicação é sequencial no loop atual: um indivíduo pode receber a mensagem de outro que já agiu na mesma rodada; os demais a recebem em sua próxima consulta. Isso não é execução paralela nem prova de aprendizado neural/genético. É reutilização comportamental explícita de experiências compartilhadas, limitada à mesma célula discretizada.
