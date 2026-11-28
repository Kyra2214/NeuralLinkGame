# Biblioteca inicial de elementos

A paleta do editor é alimentada por `domain.elements.ElementCatalog`. Cada definição descreve tipo, rótulo, categoria, geometria visual, cor de prévia, propriedades padrão e propriedades tipadas.

## Tipos iniciais

| Categoria | Elementos |
|---|---|
| Terreno | Piso, caminho, plataforma |
| Colisão | Parede, obstáculo estático, obstáculo móvel |
| Perigo | Armadilha, zona de dano |
| Zonas | Zona segura |
| Marcadores | Início, chegada |
| Interação | Porta, chave, teletransportador |

## Dados e runtime

`PhaseValidator` verifica propriedades, valores mínimos, rotas e referências. `PhaseLoader` converte uma fase validada em entidades do mundo:
- paredes, obstáculos e plataformas recebem visual retangular e colisor retangular;
- obstáculos móveis recebem corpo físico e dados de rota;
- armadilhas e zonas recebem componentes de perigo/segurança;
- portas guardam estado aberto/fechado e colisor quando fechadas;
- chaves recebem estado coletável;
- teletransportadores mantêm referência ao destino;
- início e chegada recebem marcadores e zonas correspondentes.

## Limite de implementação

A conversão dos elementos em dados e componentes está implementada. Comportamentos ativos de patrulha, coleta, abertura de portas, teletransporte e objetivos condicionais pertencem às fases seguintes de entidades, eventos e lógica de fase. A existência do componente de estado não significa que o comportamento já esteja executando.
