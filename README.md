# SurfScore

Fluxo de engenharia de dados para coletar, preservar e analisar previsões oceânicas e meteorológicas de praias do litoral metropolitano do Rio de Janeiro.

O SurfScore monitora oito pontos de praia. A API Marinha da Open-Meteo é a fonte principal para ondas e ondulação. O **Surf Score**, de 0 a 10, combina ondas, ondulação e vento para ordenar as praias e horários promissores, com os limites das previsões locais documentados.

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

O banco MySQL chama-se `surfscore`. Consulte a [arquitetura](documentacao/arquitetura.md), o [modelo relacional](documentacao/modelo_relacional.md), as [fontes de dados](documentacao/fontes_de_dados.md), os [padrões de desenvolvimento](documentacao/padroes_de_desenvolvimento.md), as [decisões de modelagem](documentacao/decisoes_de_modelagem.md) e o [roadmap](documentacao/roadmap.md).

## Tecnologias

Python, Requests, Pandas, MySQL, SQL, Docker e Git/GitHub. A visualização é uma aplicação web local; não exige conta de Power BI, serviço externo ou dependência adicional de interface.

## Estado

O esquema, os coletores, as transformações e a visualização local estão implementados. A primeira abertura de um clone vazio mostra como iniciar a coleta.

## Execução

### Aplicação local

1. Copie `.env.example` para `.env` e substitua as duas senhas por valores locais fortes.
2. Inicie banco e aplicação com `docker compose up -d --build`.
3. Aguarde `docker compose ps` indicar `healthy` para o banco e `running` para a aplicação.
4. Abra <http://127.0.0.1:8765> no navegador.
5. Em uma instalação nova, clique em **Coletar previsões agora**. A coleta consulta as APIs públicas Marinha e Meteorológica, preserva as respostas Brutas e grava as previsões Tratadas.
6. Para atualizar os dados, clique no mesmo botão. Também é possível executar a coleta no terminal com `docker compose run --rm aplicacao python -m codigo.coleta.executar_pipeline`.

A página inicial mostra a praia com maior Surf Score na hora atual e usa fotografias locais em `codigo/aplicacao/recursos/` no fundo da área em destaque. Em `/ranking`, consulte todas as praias na hora atual, selecione uma delas e alterne entre condições e **Ondas animadas**. A onda ilustrada aumenta ou diminui conforme a altura prevista. `/historico` compara o que coletas anteriores indicavam para a hora em que foram realizadas. O painel também mostra vento, rajadas, temperatura e precipitação. As telas usam fundo azul escuro e layout compacto. Os horários locais usam `America/Sao_Paulo`. O servidor não carrega serviços ou imagens externas. Docker publica a porta do painel somente em `127.0.0.1`.

### Banco local

O serviço MySQL fica disponível no host em `127.0.0.1:3307`. Para executar Python no host com as variáveis definidas em `.env`, carregue o arquivo no shell (`set -a; . ./.env; set +a`) e use `.venv/bin/python`.

As definições, migrações, privilégios mínimos da aplicação e cadastro dos oito pontos são executados automaticamente somente na primeira inicialização de um volume MySQL vazio. Alterar os arquivos depois não reaplica SQL no volume existente. O volume persiste ao reiniciar os serviços. Não use as credenciais de desenvolvimento em produção.

### Migração de instalações WaveView

Em uma instalação anterior, preserve o volume antes de iniciar os novos serviços. Pare os contêineres e copie o volume para o novo nome:

```sh
docker compose stop
docker volume create surfscore_mysql_dados
docker run --rm -v waveview_mysql_dados:/origem:ro -v surfscore_mysql_dados:/destino alpine sh -c 'cd /origem && cp -a . /destino'
docker compose up -d banco
docker compose exec -T banco sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD"' < banco/migracoes/007_renomear_banco_para_surfscore.sql
docker compose up -d aplicacao
```

Execute essa cópia e a migração uma única vez. A migração move as cinco tabelas e renomeia o usuário da aplicação, preservando os dados. Não apague o volume antigo até confirmar a migração. Em um banco `surfscore` já existente, aplique também `banco/migracoes/008_corrigir_codificacao_nomes_praias.sql` uma vez para corrigir os três campos acentuados duplamente codificados.
