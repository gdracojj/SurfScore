-- Limita a conta do pipeline a leitura e escrita sem permissões de DDL ou exclusão.
REVOKE ALL PRIVILEGES ON waveview.* FROM 'waveview_app'@'%';
GRANT SELECT, INSERT, UPDATE ON waveview.* TO 'waveview_app'@'%';
