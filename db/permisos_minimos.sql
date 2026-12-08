-- Propuesta de permisos mínimos para el ADMINISTRADOR de PIMS (no la ejecuta el agente).
-- Sustituir <esquema> y <rol_agente> por los valores asignados al Grupo 4.
-- El rol del agente solo trabaja dentro de su esquema; sin acceso a public, core ni a otros grupos.

-- 1) Esquema y propietario (lo crea el administrador):
-- CREATE SCHEMA IF NOT EXISTS <esquema> AUTHORIZATION <rol_migraciones>;

-- 2) Rol de ejecución del agente (aplicación en marcha):
GRANT USAGE ON SCHEMA <esquema> TO <rol_agente>;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA <esquema> TO <rol_agente>;
GRANT DELETE ON <esquema>.core_incidentaction, <esquema>.core_incidentattachment TO <rol_agente>;  -- el código borra acciones y adjuntos
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA <esquema> TO <rol_agente>;
ALTER DEFAULT PRIVILEGES IN SCHEMA <esquema> GRANT SELECT, INSERT, UPDATE ON TABLES TO <rol_agente>;
ALTER DEFAULT PRIVILEGES IN SCHEMA <esquema> GRANT USAGE, SELECT ON SEQUENCES TO <rol_agente>;
ALTER ROLE <rol_agente> SET search_path = <esquema>;

-- 3) Las migraciones (CREATE TABLE) requieren CREATE sobre el esquema; idealmente con un rol
--    distinto del de ejecución, usado solo durante la ventana de migración aprobada:
-- GRANT USAGE, CREATE ON SCHEMA <esquema> TO <rol_migraciones>;

-- Los incidentes se eliminan de forma lógica (is_deleted), por eso core_incident no necesita DELETE.
