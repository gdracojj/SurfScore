# Usa Python slim e instala somente as dependências já fixadas pelo projeto.
FROM python:3.14-slim

# Define o diretório de trabalho da aplicação dentro da imagem.
WORKDIR /app

# Instala dependências antes de copiar o código para aproveitar o cache de camadas.
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copia apenas os arquivos do repositório permitidos pelo .dockerignore.
COPY codigo ./codigo
COPY configuracao ./configuracao

# Documenta a porta usada pelo servidor local.
EXPOSE 8765
