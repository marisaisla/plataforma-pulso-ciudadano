-- Ejecutar conectado a la BD de Go2Win como go2win_mau (propietario)
-- o como administrador PostgreSQL. No requiere contraseñas en este archivo.
-- Permite a las cuentas del rol compartido usar la base histórica existente.
BEGIN;
GRANT USAGE ON SCHEMA electoral_history TO go2win_owner;
GRANT SELECT, INSERT ON ALL TABLES IN SCHEMA electoral_history TO go2win_owner;
GRANT UPDATE (report) ON electoral_history.legacy_runs TO go2win_owner;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA electoral_history TO go2win_owner;
COMMIT;
-- Repetible. No cambia propietarios ni permite borrar registros o crear tablas.
