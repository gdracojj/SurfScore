-- Limita a conta do pipeline a leitura e escrita sem permissões de DDL ou exclusão.
REVOKE ALL PRIVILEGES ON surfscore.* FROM 'surfscore_app'@'%';
GRANT SELECT, INSERT, UPDATE ON surfscore.* TO 'surfscore_app'@'%';
