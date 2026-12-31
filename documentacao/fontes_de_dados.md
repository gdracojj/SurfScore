# Fontes de dados

Os nomes em inglês nas tabelas abaixo são chaves exigidas pela Open-Meteo. As colunas internas do SurfScore usam nomes em português. As respostas Brutas permanecem exatamente como foram recebidas.

## API Marinha da Open-Meteo

- Endpoint: `https://marine-api.open-meteo.com/v1/marine`
- Uso: fonte principal para ondas e ondulação.
- Documentação: <https://open-meteo.com/en/docs/marine-weather-api>

| Chave da API | Coluna interna ou destino | Unidade |
|---|---|---|
| `wave_height` | `altura_onda_m` | m |
| `wave_direction` | `direcao_onda_graus` | ° |
| `wave_period` | `periodo_onda_s` | s |
| `wave_peak_period` | `variaveis_adicionais` | s |
| `wind_wave_height` | `altura_onda_de_vento_m` | m |
| `wind_wave_direction` | `variaveis_adicionais` | ° |
| `wind_wave_period` | `variaveis_adicionais` | s |
| `swell_wave_height` | `altura_ondulacao_m` | m |
| `swell_wave_direction` | `direcao_ondulacao_graus` | ° |
| `swell_wave_period` | `periodo_ondulacao_s` | s |
| `swell_wave_peak_period` | `periodo_pico_ondulacao_s` | s |
| `secondary_swell_wave_height` | `altura_ondulacao_secundaria_m` | m |
| `secondary_swell_wave_direction` | `variaveis_adicionais` | ° |
| `secondary_swell_wave_period` | `variaveis_adicionais` | s |
| `sea_level_height_msl` | `variaveis_adicionais` | m sobre o nível médio global |

`variaveis_adicionais` é um objeto JSON indexado pelos nomes originais da API. Isso mantém a correspondência com a fonte e facilita adicionar componentes marinhos sem criar uma coluna por variável esparsa.

`sea_level_height_msl` representa o nível do mar incluindo marés e efeitos de pressão, temperatura e massa oceânica. O painel identifica máximas e mínimas locais na série horária para indicar próximas marés altas e baixas; os horários são aproximados à hora retornada pelo modelo, não uma tábua maregráfica local. A Open-Meteo informa resolução de cerca de 8 km para marés e correntes, precisão costeira limitada e que esses dados não servem para navegação. A ausência dessa série deve aparecer como indisponível, nunca ser substituída por uma estimativa inventada.

## API Meteorológica da Open-Meteo

- Endpoint: `https://api.open-meteo.com/v1/forecast`
- Uso: complementar as previsões marinhas com medidas meteorológicas para a mesma praia e rodada.
- Documentação: <https://open-meteo.com/en/docs>

| Chave da API | Coluna em `tratado_previsao_maritima` | Unidade | Observação |
|---|---|---|---|
| `wind_speed_10m` | `velocidade_vento_10m_kmh` | km/h | Velocidade do vento a 10 m |
| `wind_direction_10m` | `direcao_vento_10m_graus` | ° | Direção do vento a 10 m |
| `wind_gusts_10m` | `rajadas_vento_10m_kmh` | km/h | Máximo da hora anterior |
| `temperature_2m` | `temperatura_2m_c` | °C | Temperatura a 2 m |
| `precipitation` | `precipitacao_mm` | mm | Acumulado da hora anterior |

Os padrões da API são km/h, °C e mm. O cliente envia esses parâmetros de unidade explicitamente e confere `hourly_units` na resposta. A disponibilidade pode variar conforme o modelo consultado.

## Parâmetros meteorológicos da coleta

O cliente solicita `wind_speed_10m`, `wind_direction_10m`, `wind_gusts_10m`, `temperature_2m` e `precipitation` em `hourly`, com `timezone=GMT`, timestamps ISO 8601, temperatura em Celsius, vento em km/h e precipitação em mm. A seleção de célula usa `cell_selection=sea` para acompanhar a referência oceânica usada na coleta marinha. O parâmetro `models` é omitido para usar a seleção automática padrão (Best Match), que pode combinar modelos e resoluções diferentes. A resposta informa coordenadas efetivas, elevação, fuso, deslocamento UTC e `hourly_units`; o payload bruto preserva esses metadados. O JSON genérico não identifica necessariamente cada modelo componente. O SurfScore registra a política automática padrão e não atribui um modelo efetivo que a API não informou.

Documentação oficial: <https://open-meteo.com/en/docs>. A API informa que variáveis e cobertura podem variar por modelo; a integração mantém valores ausentes e valida `hourly_units`, arrays horários e coordenadas efetivas na tarefa 44.

## Limitações e proveniência

As respostas são previsões modeladas em escala espacial, não medições exatas da arrebentação em cada pico. Cada coleta deverá preservar horário, coordenadas solicitadas, coordenadas efetivas, parâmetros da requisição e modelo/origem disponibilizados pela API. A interpretação também deverá considerar resolução espacial e diferenças entre previsão e observação local.

## Cadastro geográfico

As coordenadas de `configuracao/pontos.json` vêm de estações de amostragem de água do INEA; são referências costeiras, não necessariamente picos exatos de surfe. As células retornadas pela API Marinha foram registradas por praia usando `cell_selection=sea`; duas praias podem compartilhar uma célula de modelo. Orientações de costa são direções cardeais estimadas por fontes de previsão de surfe e precisam de validação prática. Para Prainha, foi registrado sul conforme decisão do usuário, apesar da divergência entre fontes.
