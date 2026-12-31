-- Cadastra os pontos geográficos antes de persistir respostas com chaves estrangeiras.
-- Define UTF-8 completo na conexão para gravar acentos corretamente no MySQL.
SET NAMES utf8mb4;

INSERT INTO tratado_dimensao_ponto (
    id_ponto, nome_ponto, municipio, latitude, longitude, orientacao_costa, ativo
)
SELECT 'S001', 'Arpoador', 'Rio de Janeiro', -22.98944444, -43.19166667, 'SE', TRUE
WHERE NOT EXISTS (SELECT 1 FROM tratado_dimensao_ponto WHERE id_ponto = 'S001');

-- Insere Barra da Tijuca somente quando o identificador ainda não existe.
INSERT INTO tratado_dimensao_ponto (
    id_ponto, nome_ponto, municipio, latitude, longitude, orientacao_costa, ativo
)
SELECT 'S002', 'Barra da Tijuca', 'Rio de Janeiro', -23.01169167, -43.33515000, 'S', TRUE
WHERE NOT EXISTS (SELECT 1 FROM tratado_dimensao_ponto WHERE id_ponto = 'S002');

-- Insere São Conrado somente quando o identificador ainda não existe.
INSERT INTO tratado_dimensao_ponto (
    id_ponto, nome_ponto, municipio, latitude, longitude, orientacao_costa, ativo
)
SELECT 'S003', 'São Conrado', 'Rio de Janeiro', -23.00000556, -43.25752778, 'S', TRUE
WHERE NOT EXISTS (SELECT 1 FROM tratado_dimensao_ponto WHERE id_ponto = 'S003');

-- Insere Prainha somente quando o identificador ainda não existe.
INSERT INTO tratado_dimensao_ponto (
    id_ponto, nome_ponto, municipio, latitude, longitude, orientacao_costa, ativo
)
SELECT 'S004', 'Prainha', 'Rio de Janeiro', -23.04111111, -43.50500000, 'S', TRUE
WHERE NOT EXISTS (SELECT 1 FROM tratado_dimensao_ponto WHERE id_ponto = 'S004');

-- Insere Grumari somente quando o identificador ainda não existe.
INSERT INTO tratado_dimensao_ponto (
    id_ponto, nome_ponto, municipio, latitude, longitude, orientacao_costa, ativo
)
SELECT 'S005', 'Grumari', 'Rio de Janeiro', -23.04972222, -43.53055556, 'S', TRUE
WHERE NOT EXISTS (SELECT 1 FROM tratado_dimensao_ponto WHERE id_ponto = 'S005');

-- Insere Itacoatiara somente quando o identificador ainda não existe.
INSERT INTO tratado_dimensao_ponto (
    id_ponto, nome_ponto, municipio, latitude, longitude, orientacao_costa, ativo
)
SELECT 'S006', 'Itacoatiara', 'Niterói', -22.97583333, -43.03055556, 'SE', TRUE
WHERE NOT EXISTS (SELECT 1 FROM tratado_dimensao_ponto WHERE id_ponto = 'S006');

-- Insere Itaúna somente quando o identificador ainda não existe.
INSERT INTO tratado_dimensao_ponto (
    id_ponto, nome_ponto, municipio, latitude, longitude, orientacao_costa, ativo
)
SELECT 'S007', 'Itaúna', 'Saquarema', -22.93645278, -42.48559167, 'SE', TRUE
WHERE NOT EXISTS (SELECT 1 FROM tratado_dimensao_ponto WHERE id_ponto = 'S007');

-- Insere Recreio somente quando o identificador ainda não existe.
INSERT INTO tratado_dimensao_ponto (
    id_ponto, nome_ponto, municipio, latitude, longitude, orientacao_costa, ativo
)
SELECT 'S008', 'Recreio', 'Rio de Janeiro', -23.01275000, -43.37999444, 'S', TRUE
WHERE NOT EXISTS (SELECT 1 FROM tratado_dimensao_ponto WHERE id_ponto = 'S008');
