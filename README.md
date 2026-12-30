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

O banco MySQL chama-se `waveview`. Consulte a [arquitetura](documentacao/arquitetura.md), o [modelo relacional](documentacao/modelo_relacional.md), as [fontes de dados](documentacao/fontes_de_dados.md), os [padrões de desenvolvimento](documentacao/padroes_de_desenvolvimento.md), as [decisões de modelagem](documentacao/decisoes_de_modelagem.md) e o [roadmap](documentacao/roadmap.md).

## Tecnologias

Python, Requests ou HTTPX, Pandas, MySQL, SQL, Docker e Git/GitHub. Airflow será avaliado na etapa de orquestração; Power BI entra na etapa de visualização.

## Estado

O esquema, os coletores e as transformações estão implementados. A inicialização local do MySQL está descrita abaixo; a execução depende de Docker e não apaga o volume persistente ao reiniciar.

## Execução

### Banco local

1. Copie `.env.example` para `.env` e substitua as duas senhas por valores locais fortes.
2. Inicie o banco com `docker compose up -d banco`.
3. Aguarde `docker compose ps` indicar o estado `healthy`.
4. Para executar Python no host com essas variáveis, carregue `.env` no shell (`set -a; . ./.env; set +a`) e use `.venv/bin/python`.

As definições, migrações, privilégios mínimos da aplicação e cadastro dos oito pontos são executados automaticamente somente na primeira inicialização de um volume MySQL vazio. Alterar os arquivos depois não reaplica SQL no volume existente. O serviço publica a porta apenas em `127.0.0.1`; não use as credenciais de desenvolvimento em produção.
