-- V001 · Esquema del Agente de Gestión de Incidentes y Brechas de Privacidad (Grupo 4)
-- Reproduce las tablas que usa la aplicación (antes en gestitel.demo, modelo Django).
-- NO destructiva: solo CREATE ... IF NOT EXISTS. No toca public, core ni otros esquemas.
-- {{ESQUEMA}} lo sustituye db/gestionar_bd.py con el valor validado de DB_SCHEMA.
-- El esquema NO se crea aquí: en PIMS ya existe y el rol limitado no tiene CREATE sobre la base.
-- En local, db/gestionar_bd.py lo crea solo si falta y el rol tiene permiso.

CREATE TABLE IF NOT EXISTS {{ESQUEMA}}.auth_user (
    id            BIGSERIAL PRIMARY KEY,
    password      VARCHAR(128) NOT NULL,
    last_login    TIMESTAMPTZ NULL,
    is_superuser  BOOLEAN NOT NULL DEFAULT FALSE,
    username      VARCHAR(150) NOT NULL UNIQUE,
    first_name    VARCHAR(150) NOT NULL DEFAULT '',
    last_name     VARCHAR(150) NOT NULL DEFAULT '',
    email         VARCHAR(254) NOT NULL DEFAULT '',
    is_staff      BOOLEAN NOT NULL DEFAULT FALSE,
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    date_joined   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS {{ESQUEMA}}.core_incident (
    id                           BIGSERIAL PRIMARY KEY,
    created_at                   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at                   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_deleted                   BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at                   TIMESTAMPTZ NULL,
    incident_code                VARCHAR(20) NOT NULL UNIQUE,
    rep_document_number          VARCHAR(20) NULL,
    rep_document_expiry          DATE NULL,
    rep_first_name               VARCHAR(100) NULL,
    rep_last_name_p              VARCHAR(100) NULL,
    rep_last_name_m              VARCHAR(100) NULL,
    rep_position                 VARCHAR(150) NULL,
    rep_phone                    VARCHAR(20) NULL,
    rep_email                    VARCHAR(254) NULL,
    entity_type                  CHAR(1) NULL,
    entity_ruc                   VARCHAR(11) NULL,
    entity_name                  VARCHAR(200) NULL,
    entity_phone                 VARCHAR(20) NULL,
    entity_extension             VARCHAR(10) NULL,
    entity_department            VARCHAR(100) NULL,
    entity_province              VARCHAR(100) NULL,
    entity_district              VARCHAR(100) NULL,
    involves_personal_data       BOOLEAN NOT NULL DEFAULT FALSE,
    incident_date                DATE NOT NULL,
    incident_time                TIME NULL,
    detection_date               DATE NULL,
    detection_time               TIME NULL,
    incident_type                VARCHAR(2) NOT NULL,
    status                       CHAR(1) NOT NULL,
    severity                     CHAR(1) NULL,
    impact                       CHAR(1) NULL,
    title                        VARCHAR(150) NOT NULL,
    description                  TEXT NULL,
    reported_by                  VARCHAR(150) NULL,
    assigned_to                  VARCHAR(150) NULL,
    affected_treatment           VARCHAR(200) NULL,
    dpo_contact_name             VARCHAR(150) NULL,
    dpo_contact_email            VARCHAR(254) NULL,
    dpo_contact_phone            VARCHAR(20) NULL,
    affected_data_types          JSONB NOT NULL DEFAULT '[]'::jsonb,
    num_affected_subjects        INTEGER NULL CHECK (num_affected_subjects IS NULL OR num_affected_subjects >= 0),
    compromised_system           VARCHAR(200) NULL,
    affected_url                 VARCHAR(500) NULL,
    evidence_refs                TEXT NULL,
    measure_updated_registry     CHAR(1) NULL,
    measure_new_security         CHAR(1) NULL,
    measure_improved_policies    CHAR(1) NULL,
    measure_considered_resolved  CHAR(1) NULL,
    measure_reported_authorities CHAR(1) NULL,
    security_measures_adopted    JSONB NOT NULL DEFAULT '[]'::jsonb,
    resolved_date                DATE NULL,
    affected_cid                 JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_by_id                BIGINT NULL REFERENCES {{ESQUEMA}}.auth_user(id) ON DELETE SET NULL,
    updated_by_id                BIGINT NULL REFERENCES {{ESQUEMA}}.auth_user(id) ON DELETE SET NULL,
    deleted_by_id                BIGINT NULL REFERENCES {{ESQUEMA}}.auth_user(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS core_incident_activos_idx ON {{ESQUEMA}}.core_incident (is_deleted, incident_date DESC);

CREATE TABLE IF NOT EXISTS {{ESQUEMA}}.core_incidentaction (
    id           BIGSERIAL PRIMARY KEY,
    incident_id  BIGINT NOT NULL REFERENCES {{ESQUEMA}}.core_incident(id) ON DELETE CASCADE,
    action_type  CHAR(1) NOT NULL,
    responsible  VARCHAR(150) NULL,
    action_date  DATE NULL,
    description  TEXT NOT NULL,
    evidence     TEXT NULL,
    position     INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS core_incidentaction_incident_idx ON {{ESQUEMA}}.core_incidentaction (incident_id);

CREATE TABLE IF NOT EXISTS {{ESQUEMA}}.core_incidentattachment (
    id              BIGSERIAL PRIMARY KEY,
    incident_id     BIGINT NOT NULL REFERENCES {{ESQUEMA}}.core_incident(id) ON DELETE CASCADE,
    file            VARCHAR(255) NOT NULL,
    file_name       VARCHAR(255) NOT NULL,
    uploaded_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    uploaded_by_id  BIGINT NULL REFERENCES {{ESQUEMA}}.auth_user(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS core_incidentattachment_incident_idx ON {{ESQUEMA}}.core_incidentattachment (incident_id);

CREATE TABLE IF NOT EXISTS {{ESQUEMA}}.core_incidenthistory (
    id                   BIGSERIAL PRIMARY KEY,
    incident_id          BIGINT NOT NULL REFERENCES {{ESQUEMA}}.core_incident(id) ON DELETE CASCADE,
    event_type           VARCHAR(20) NOT NULL,
    changed_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actor                VARCHAR(150) NULL,
    changed_by_id        BIGINT NULL REFERENCES {{ESQUEMA}}.auth_user(id) ON DELETE SET NULL,
    description          TEXT NULL,
    recipients_snapshot  TEXT NULL
);
CREATE INDEX IF NOT EXISTS core_incidenthistory_incident_idx ON {{ESQUEMA}}.core_incidenthistory (incident_id, changed_at DESC);

-- Figura en el diagrama entidad-relación; el código actual aún no la usa.
CREATE TABLE IF NOT EXISTS {{ESQUEMA}}.core_incidentrecipient (
    id          BIGSERIAL PRIMARY KEY,
    email       VARCHAR(254) NOT NULL,
    label       VARCHAR(100) NULL,
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
