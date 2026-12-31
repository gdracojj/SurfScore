-- Corrige os nomes acentuados que foram gravados com UTF-8 aplicado duas vezes.
-- A conversão parte dos bytes UTF-8 exatos para não depender da codificação do terminal.
SET NAMES utf8mb4;

UPDATE tratado_dimensao_ponto
SET nome_ponto = CONVERT(0x53C3A36F20436F6E7261646F USING utf8mb4)
WHERE id_ponto = 'S003';

UPDATE tratado_dimensao_ponto
SET nome_ponto = CONVERT(0x497461C3BA6E61 USING utf8mb4)
WHERE id_ponto = 'S007';

UPDATE tratado_dimensao_ponto
SET municipio = CONVERT(0x4E69746572C3B369 USING utf8mb4)
WHERE id_ponto = 'S006';
