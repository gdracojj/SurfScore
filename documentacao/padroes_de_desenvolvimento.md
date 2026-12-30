# Padrões de desenvolvimento

## Idioma dos nomes

- Usar português para nomes internos de arquivos, pastas, módulos, funções, classes, tabelas, colunas e variáveis.
- Usar `snake_case` sem acentos em identificadores; texto de comentários e documentação usa ortografia portuguesa normal.
- Preservar os nomes exigidos por ferramentas e os nomes de origem das APIs externas. Mapear cada chave externa para um identificador interno em português.
- Preservar payloads originais sem traduzir nem reformatar.

## Organização de arquivos

- Módulos Python ficam em `codigo/` e usam nomes curtos como `cliente_maritimo.py`.
- Pacotes Python usam diretórios em português e incluem `__init__.py` quando forem importados como pacote.
- Arquivos SQL ficam em `banco/definicoes/`, `banco/migracoes/` e `banco/consultas/`; usam nomes em português com prefixo numérico, como `001_criar_tabelas_centrais.sql`.
- Configurações versionadas ficam em `configuracao/`; segredos nunca entram em arquivos versionados.
- Documentos ficam em `documentacao/` com nomes em português.
- Dados coletados ou gerados ficam em `dados/{bruto,tratado,analitico}/` e não devem ser adicionados ao Git por padrão.
- Nomes padronizados exigidos por ferramentas permanecem como `README.md`, `AGENTS.md`, `requirements.txt`, `Dockerfile` e `docker-compose.yml`.

## Python

- Usar `snake_case` para funções e variáveis, e nomes em português para classes.
- Usar dicas de tipos e limitar cada função a uma responsabilidade clara.
- Cada módulo, função e ramo condicional (`if`/`else`) deve ter comentário em português iniciado por `#`, explicando sua finalidade.
- Tratar erros de rede e validação de forma explícita; registros de execução devem ter contexto útil sem expor credenciais.
- Ler variáveis de ambiente em um ponto claro da aplicação, sem valores secretos no código.

## Dados e SQL

- Usar prefixos `bruto_`, `tratado_` e `analitico_` nas tabelas.
- Usar nomes de colunas em português e sufixos ASCII de unidade, como `_m`, `_graus`, `_s`, `_kmh`, `_c` e `_mm`.
- Persistir instantes normalizados em UTC.
- Usar consultas SQL parametrizadas; não interpolar valores de entrada em SQL.
- Preservar proveniência e histórico das execuções; nunca sobrescrever respostas Brutas.

## Validação

- Conferir entregáveis e atualizar o roteiro antes de iniciar outra etapa.
- Documentar comandos de instalação, execução e validação junto à implementação correspondente.
