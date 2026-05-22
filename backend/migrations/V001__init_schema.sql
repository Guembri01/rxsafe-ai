-- RxSafe AI — V001 Initial Schema
-- PostgreSQL 14+

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ─── USERS ────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id             VARCHAR(36)  PRIMARY KEY,
    email          VARCHAR(255) NOT NULL UNIQUE,
    hashed_password VARCHAR(255) NOT NULL,
    full_name      VARCHAR(255) NOT NULL,
    npi            VARCHAR(50),
    role           VARCHAR(50)  NOT NULL DEFAULT 'clinical_pharmacist',
    institution    VARCHAR(255),
    account_status VARCHAR(20)  NOT NULL DEFAULT 'active',
    created_at     TIMESTAMP    NOT NULL DEFAULT NOW(),
    updated_at     TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_users_email  ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_role   ON users(role);
CREATE INDEX IF NOT EXISTS idx_users_status ON users(account_status);

-- ─── PATIENTS ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS patients (
    id              VARCHAR(36)  PRIMARY KEY,
    mrn             VARCHAR(100) NOT NULL UNIQUE,
    full_name       VARCHAR(255) NOT NULL,
    dob             DATE,
    weight_kg       FLOAT,
    egfr            FLOAT,
    child_pugh_class VARCHAR(5),
    created_by      VARCHAR(36)  NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at      TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_patients_mrn        ON patients(mrn);
CREATE INDEX IF NOT EXISTS idx_patients_created_by ON patients(created_by);

-- ─── PATIENT MEDICATIONS ──────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS patient_medications (
    id          VARCHAR(36)  PRIMARY KEY,
    patient_id  VARCHAR(36)  NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    rxnorm_cui  VARCHAR(50)  NOT NULL,
    drug_name   VARCHAR(255) NOT NULL,
    dose        VARCHAR(100),
    route       VARCHAR(50),
    frequency   VARCHAR(50),
    source      VARCHAR(20)  NOT NULL DEFAULT 'manual',
    is_active   VARCHAR(5)   NOT NULL DEFAULT 'true',
    start_date  DATE,
    end_date    DATE,
    added_by    VARCHAR(36)  NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at  TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_medications_patient   ON patient_medications(patient_id);
CREATE INDEX IF NOT EXISTS idx_medications_rxnorm    ON patient_medications(rxnorm_cui);
CREATE INDEX IF NOT EXISTS idx_medications_active    ON patient_medications(is_active);

-- ─── DRUG INTERACTIONS ────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS drug_interactions (
    id              VARCHAR(36)  PRIMARY KEY,
    drug_a_cui      VARCHAR(50)  NOT NULL,
    drug_b_cui      VARCHAR(50)  NOT NULL,
    drug_a_name     VARCHAR(255) NOT NULL,
    drug_b_name     VARCHAR(255) NOT NULL,
    severity        VARCHAR(20)  NOT NULL,
    mechanism_text  TEXT         NOT NULL,
    cyp450_pathway  VARCHAR(100),
    evidence_level  VARCHAR(50),
    source          VARCHAR(100) NOT NULL DEFAULT 'FDA',
    created_at      TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ddi_drug_a ON drug_interactions(drug_a_cui);
CREATE INDEX IF NOT EXISTS idx_ddi_drug_b ON drug_interactions(drug_b_cui);
CREATE INDEX IF NOT EXISTS idx_ddi_severity ON drug_interactions(severity);

-- ─── CLINICAL ALERTS ──────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS clinical_alerts (
    id             VARCHAR(36)  PRIMARY KEY,
    patient_id     VARCHAR(36)  NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    interaction_id VARCHAR(36)  NOT NULL REFERENCES drug_interactions(id) ON DELETE RESTRICT,
    drug_a_name    VARCHAR(255) NOT NULL,
    drug_b_name    VARCHAR(255) NOT NULL,
    severity       VARCHAR(20)  NOT NULL,
    status         VARCHAR(20)  NOT NULL DEFAULT 'new',
    assigned_to    VARCHAR(36)  REFERENCES users(id) ON DELETE SET NULL,
    created_at     TIMESTAMP    NOT NULL DEFAULT NOW(),
    updated_at     TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_alerts_patient     ON clinical_alerts(patient_id);
CREATE INDEX IF NOT EXISTS idx_alerts_interaction ON clinical_alerts(interaction_id);
CREATE INDEX IF NOT EXISTS idx_alerts_status      ON clinical_alerts(status);
CREATE INDEX IF NOT EXISTS idx_alerts_severity    ON clinical_alerts(severity);
CREATE INDEX IF NOT EXISTS idx_alerts_created_at  ON clinical_alerts(created_at DESC);

-- ─── OVERRIDE AUDIT ───────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS override_audit (
    id                 VARCHAR(36) PRIMARY KEY,
    alert_id           VARCHAR(36) NOT NULL REFERENCES clinical_alerts(id) ON DELETE CASCADE,
    pharmacist_id      VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    reason_code        VARCHAR(100) NOT NULL,
    justification_text TEXT         NOT NULL,
    override_at        TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_overrides_alert      ON override_audit(alert_id);
CREATE INDEX IF NOT EXISTS idx_overrides_pharmacist ON override_audit(pharmacist_id);
CREATE INDEX IF NOT EXISTS idx_overrides_at         ON override_audit(override_at DESC);

-- ─── POLYPHARMACY SCORES ──────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS polypharmacy_scores (
    id               VARCHAR(36) PRIMARY KEY,
    patient_id       VARCHAR(36) NOT NULL UNIQUE REFERENCES patients(id) ON DELETE CASCADE,
    medication_count INTEGER     NOT NULL,
    risk_band        VARCHAR(20) NOT NULL,
    dbi_score        FLOAT,
    ars_score        FLOAT,
    amplifiers_json  TEXT        NOT NULL DEFAULT '{}',
    computed_at      TIMESTAMP   NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_poly_patient  ON polypharmacy_scores(patient_id);
CREATE INDEX IF NOT EXISTS idx_poly_risk     ON polypharmacy_scores(risk_band);

-- ─── AUDIT LOG ────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS audit_log (
    id          SERIAL       PRIMARY KEY,
    actor_id    VARCHAR(36),
    action      VARCHAR(255) NOT NULL,
    entity_type VARCHAR(100) NOT NULL,
    entity_id   VARCHAR(255),
    details     TEXT         NOT NULL DEFAULT '{}',
    created_at  TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_action     ON audit_log(action);
CREATE INDEX IF NOT EXISTS idx_audit_actor      ON audit_log(actor_id);
CREATE INDEX IF NOT EXISTS idx_audit_created    ON audit_log(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_entity     ON audit_log(entity_type, entity_id);
