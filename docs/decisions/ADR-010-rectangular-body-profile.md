# ADR-010: segundo perfil corporal e direção diferencial

- **Estado:** Aceita para a prova experimental da Fase 20.
- **Data:** 2026-11-28

## Contexto

O primeiro indivíduo é circular e usa duas saídas direcionais. A Fase 20 precisa demonstrar que um segundo corpo pode usar geometria, colisão, sensores e semântica de ação diferentes sem reescrever população, cérebro ou memória.

## Decisão

Adicionar um corpo retangular experimental com colisor retangular independente e controle diferencial de duas rodas. O perfil declara IDs de corpo/visual/colisor, schema de ação, quantidade de saídas e lista ordenada de sensores/dimensões. A população deriva dimensões da MLP do indivíduo criado pela fase.

A suite retangular adiciona observação explícita das dimensões do corpo. Snapshots passam ao schema 2, mantendo leitura do schema 1 circular. A física passa a resolver colisões mistas necessárias ao segundo corpo.

## Consequências

- O círculo continua padrão e mantém a interface anterior.
- O retângulo usa duas saídas neurais com significado diferente, apesar de manter a mesma dimensão de saída.
- A MLP do retângulo possui dimensão de entrada distinta, portanto pesos não são intercambiáveis automaticamente.
- A transferência de habilidades entre corpos exige mecanismo próprio e permanece pendente.
- A validação de física, sensores e persistência fica reservada à bateria final.
