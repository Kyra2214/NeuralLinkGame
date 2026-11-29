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
