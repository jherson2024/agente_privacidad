-- Reversión de V001. SOLO para entornos de ensayo: elimina las tablas del agente
-- (y sus datos) dentro de {{ESQUEMA}}. No elimina el esquema ni toca otros esquemas.
-- db/gestionar_bd.py exige --confirmar para ejecutarla.

DROP TABLE IF EXISTS {{ESQUEMA}}.core_incidentrecipient;
DROP TABLE IF EXISTS {{ESQUEMA}}.core_incidenthistory;
DROP TABLE IF EXISTS {{ESQUEMA}}.core_incidentattachment;
DROP TABLE IF EXISTS {{ESQUEMA}}.core_incidentaction;
DROP TABLE IF EXISTS {{ESQUEMA}}.core_incident;
DROP TABLE IF EXISTS {{ESQUEMA}}.auth_user;
