# WaveView

Fluxo de engenharia de dados para coletar, preservar e analisar previsões oceânicas e meteorológicas de praias do litoral metropolitano do Rio de Janeiro.

O WaveView começa com oito pontos de monitoramento. A API Marinha da Open-Meteo é a fonte principal para ondas e ondulação. O objetivo analítico é calcular o **Surf Score**, de 0 a 100, e apontar praias e horários promissores, documentando os limites das previsões locais. O pipeline será desenvolvido por etapas.

## Praias

| ID | Praia | Município |
|---|---|---|
| S001 | Arpoador | Rio de Janeiro |
| S002 | Barra da Tijuca | Rio de Janeiro |
| S003 | São Conrado | Rio de Janeiro |
| S004 | Prainha | Rio de Janeiro |
| S005 | Grumari | Rio de Janeiro |
| S006 | Itacoatiara | Niterói |
| S007 | Itaúna | Saquarema |
| S008 | Recreio | Rio de Janeiro |

O cadastro e a proveniência geográfica estão em [configuracao/pontos.json](configuracao/pontos.json).

## Camadas de dados

- **Bruta (`bruto_`):** respostas originais e metadados de coleta.
- **Tratada (`tratado_`):** séries horárias normalizadas e validadas.
- **Analítica (`analitico_`):** indicadores, Surf Score, classificações e agregações.

O banco será MySQL, chamado `waveview`. Consulte a [arquitetura](documentacao/arquitetura.md), o [modelo relacional](documentacao/modelo_relacional.md), as [fontes de dados](documentacao/fontes_de_dados.md), os [padrões de desenvolvimento](documentacao/padroes_de_desenvolvimento.md), as [decisões de modelagem](documentacao/decisoes_de_modelagem.md) e o [roadmap](documentacao/roadmap.md).

## Tecnologias

Python, Requests ou HTTPX, Pandas, MySQL, SQL, Docker e Git/GitHub. Airflow será avaliado na etapa de orquestração; Power BI entra na etapa de visualização.

## Estado

A estrutura e as fases geográficas estão documentadas. O esquema MySQL, a coleta Python, as transformações e os indicadores ainda serão implementados conforme o roadmap.

## Execução

As instruções de instalação e execução serão adicionadas junto ao primeiro coletor funcional.
