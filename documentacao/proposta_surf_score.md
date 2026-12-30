# Proposta inicial do Surf Score

## Objetivo e saída

O resultado final será uma nota de 0 a 10 por praia e horário previsto: 0 significa mar flat sem onda; 10 representa condição ideal para surfe conforme perfil e limites aprovados. A nota combina força geral das ondas, qualidade da ondulação e vento. É uma hipótese para revisão e não deve ser implementada antes da aprovação explícita dos pesos e limites.

## Estrutura e pesos candidatos

Cada componente recebe uma nota parcial de 0 a 10. A nota final é a soma ponderada dos componentes dividida por 100, mantendo a escala de 0 a 10.

| Componente | Colunas internas | Peso candidato |
|---|---|---:|
| Força/tamanho geral do mar | `altura_onda_m` | 25 |
| Altura da ondulação | `altura_ondulacao_m` | 15 |
| Período da ondulação | `periodo_ondulacao_s` | 15 |
| Direção da ondulação | `direcao_ondulacao_graus` | 15 |
| Velocidade do vento | `velocidade_vento_10m_kmh` | 15 |
| Direção do vento | `direcao_vento_10m_graus` | 15 |
| **Total** |  | **100** |

A altura total recebe 25 pontos como medida geral de tamanho/força. As três características do swell recebem 45 pontos, porque ajudam a distinguir uma ondulação organizada de um mar formado principalmente por ondas de vento. O vento recebe 30 pontos para considerar intensidade e orientação. Altura total e altura de swell são relacionadas; a validação prática deverá medir se essa combinação dá peso excessivo ao tamanho.

## Limites candidatos

| Componente | Nota parcial 0 candidata | Nota parcial 10 candidata |
|---|---|---|
| Altura total das ondas | abaixo de 0,3 m ou acima de 2,5 m | 0,8–1,5 m |
| Altura da ondulação | abaixo de 0,3 m ou acima de 2,5 m | 0,8–1,5 m |
| Período da ondulação | abaixo de 6 s ou acima de 18 s | 8–14 s |
| Direção da ondulação | diferença angular maior que 90° | diferença angular de até 45° |
| Velocidade do vento | 25 km/h ou mais | até 10 km/h |
| Direção do vento | setor onshore | setor offshore |

Entre zero e máximo, a proposta usa interpolação linear e platô na faixa máxima. Para direção, a distância angular é circular. A nota final seria 0 se a altura total, quando presente, ficar abaixo de 0,3 m; esse limite é candidato e precisa de aprovação. Uma nota 10 exige que todos os componentes atinjam a faixa máxima aprovada.

## Personalização por praia

S001 Arpoador, S006 Itacoatiara e S007 Itaúna têm orientação cadastrada SE. S002 Barra da Tijuca, S003 São Conrado, S004 Prainha, S005 Grumari e S008 Recreio têm orientação S. A proposta mantém os pesos iguais por falta de observações locais comparáveis e personaliza as direções por praia usando a orientação cadastrada. O swell ideal fica centrado na orientação da praia; o vento offshore fica centrado no rumo oposto. Esses centros angulares são hipóteses, pois a orientação cadastrada é aproximada.

A documentação oficial da API Marinha define a direção das ondas como o rumo de onde elas vêm. A implementação deve preservar essa convenção.

## Dados ausentes e limites

- Se faltar qualquer entrada necessária, a nota final fica nula e a praia não entra no ranking daquele horário. Ausência não significa nota zero.
- Nota zero representa condição flat apenas quando a altura total foi retornada e está abaixo do limite flat aprovado.
- A primeira versão não inclui ondulação secundária, cuja disponibilidade varia por modelo.
- Nota 10 significa ideal segundo o perfil e os limites aprovados; não é uma afirmação universal de que todo surfista considerará a condição perfeita.
- Validar pesos e limites com observações e conhecimento prático por praia antes do uso operacional.

## Parâmetros aprovados

- Nota final de 0 a 10 por praia e horário.
- Pesos 25/15/15/15/15/15 para altura total, altura/período/direção da ondulação e velocidade/direção do vento.
- Perfil intermediário para interpretar as faixas candidatas de condição.
- Faixas de altura total e swell: nota 0 abaixo de 0,3 m ou acima de 2,5 m; nota 10 entre 0,8 e 1,5 m.
- Faixa de período do swell: nota 0 abaixo de 6 s ou acima de 18 s; nota 10 entre 8 e 14 s.
- Direção do swell: nota 10 até 45° da orientação e nota 0 acima de 90°.
- Velocidade do vento: nota 10 até 10 km/h e nota 0 a partir de 25 km/h.
- Direção do vento: setor offshore favorecido e setor onshore com nota 0.
- Direção do vento: nota parcial decresce linearmente com a distância angular circular, de 10 no rumo offshore a 0 no rumo onshore; ventos cross-shore ficam entre esses extremos.
- Interpolação linear entre faixas de nota 0 e 10, com platô na faixa máxima.
- Nota 0 para altura total abaixo de 0,3 m quando as entradas necessárias estão disponíveis; nota nula se faltar qualquer entrada necessária.

## Fontes

- [Open-Meteo Marine Weather API](https://open-meteo.com/en/docs/marine-weather-api): convenção da direção das ondas, disponibilidade variável de componentes secundários e resolução dos modelos.
- Cadastro geográfico SurfScore em `configuracao/pontos.json`: orientações S/SE e proveniência das coordenadas.
