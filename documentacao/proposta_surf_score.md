# Proposta inicial do Surf Score

## Objetivo e escopo

Esta proposta define um ponto de partida para um Surf Score de 0 a 100 voltado a condições intermediárias. É uma hipótese para revisão; não deve ser implementada até que pesos e limites recebam aprovação explícita. As variáveis representam previsão modelada, não observação da arrebentação.

## Pesos candidatos

| Componente | Colunas internas | Peso candidato |
|---|---|---:|
| Altura da ondulação | `altura_ondulacao_m` | 25 |
| Período da ondulação | `periodo_ondulacao_s` | 20 |
| Direção da ondulação | `direcao_ondulacao_graus` | 25 |
| Velocidade do vento | `velocidade_vento_10m_kmh` | 15 |
| Direção do vento | `direcao_vento_10m_graus` | 15 |
| **Total** |  | **100** |

O swell recebe 70 pontos porque altura, período e direção descrevem o trem de ondas que chega à costa. O vento recebe 30 pontos para considerar textura e orientação local sem deixar a variável meteorológica dominar o resultado. Velocidade e direção do vento recebem pesos separados.

## Limites candidatos por componente

| Componente | Faixa candidata de score 0 | Faixa candidata de score máximo | Justificativa inicial |
|---|---|---|---|
| Altura da ondulação | abaixo de 0,3 m ou acima de 2,5 m | 0,8–1,5 m | Evita pontuar como ideal mar muito pequeno ou grande demais para o perfil intermediário proposto. |
| Período da ondulação | abaixo de 6 s ou acima de 18 s | 8–14 s | Favorece período intermediário a longo sem presumir que maior período sempre é melhor. |
| Direção da ondulação | diferença angular acima de 90° | diferença angular até 45° | Usa a orientação costeira cadastrada como aproximação de exposição. |
| Velocidade do vento | 25 km/h ou mais | até 10 km/h | Favorece vento fraco; degrada condições com vento mais forte. |
| Direção do vento | setor onshore | setor offshore | Usa vento offshore como hipótese inicial, sujeito à validação local. |

Para altura e período, a interpolação candidata é linear entre as faixas de score zero e máximo, com platô na faixa máxima. Para direção, usar distância angular circular. Os detalhes de interpolação permanecem candidatos e exigem aprovação.

## Aplicação provisória por praia

As praias S001 Arpoador, S006 Itacoatiara e S007 Itaúna têm orientação cadastrada SE. S002 Barra da Tijuca, S003 São Conrado, S004 Prainha, S005 Grumari e S008 Recreio têm orientação cadastrada S. Por falta de orientação costeira mais detalhada e de observações locais, a proposta usa os mesmos pesos em todos os oito pontos e personaliza somente o centro angular da compatibilidade de swell e vento a partir da orientação registrada.

Na hipótese candidata, a direção ideal do swell fica centrada na orientação da praia, e o vento offshore fica centrado no rumo oposto. A API Marinha define direção de onda como o rumo de onde as ondas vêm. Essa convenção deve ser preservada na implementação.

## Dados ausentes e limites do modelo

- Não imputar valores ausentes. Se faltar uma das cinco variáveis principais, o Surf Score candidato fica nulo e não participa do ranking.
- Não incluir ondulação secundária na primeira versão, pois sua disponibilidade varia por modelo.
- Não interpretar direções como observações do pico: coordenadas e orientação costeira são aproximações, e células de modelo podem abranger vários quilômetros.
- Validar pesos e limites com observações e conhecimento de surfe por praia antes de produzir ranking operacional.

## Aprovação necessária

Antes de implementar, aprovar ou alterar: perfil intermediário; pesos 25/20/25/15/15; limites candidatos; setor de direção de swell de ±45° a partir da orientação; setor offshore de vento; e regra de score nulo diante de variável ausente.

## Fontes

- [Open-Meteo Marine Weather API](https://open-meteo.com/en/docs/marine-weather-api): convenção da direção das ondas, disponibilidade variável de componentes secundários e resolução dos modelos.
- Cadastro geográfico WaveView em `configuracao/pontos.json`: orientações S/SE e proveniência das coordenadas.
