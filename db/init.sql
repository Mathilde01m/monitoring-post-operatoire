-- 1. Création de la table des patients (OBLIGATOIRE avant les seuils d'alerte)
-- ==========================================
-- 1. TABLE PRINCIPALE DES PATIENTS
-- ==========================================
CREATE TABLE IF NOT EXISTS patients (
    id SERIAL PRIMARY KEY,
    first_name VARCHAR(50),
    last_name VARCHAR(50),
    date_of_birth DATE,
    surgery_type VARCHAR(100),
    surgery_date TIMESTAMP,
    medical_history TEXT,
    room_number VARCHAR(10),
    status VARCHAR(20) DEFAULT 'stable'
);

-- ==========================================
-- 2. PREMIER CSV : DONNÉES ML (Diabète)
-- ==========================================
CREATE TABLE IF NOT EXISTS patients_ml_data (
    id SERIAL PRIMARY KEY,
    age INTEGER,
    gender VARCHAR(20),
    medication VARCHAR(100),
    blood_sugar_level DECIMAL,
    systolic_bp INTEGER,
    hba1c DECIMAL,
    cholesterol DECIMAL,
    status VARCHAR(50)
);

-- Importation (J'ai remplacé l'espace par un "_" pour éviter les crashs)
COPY patients_ml_data(age, gender, medication, blood_sugar_level, systolic_bp, hba1c, cholesterol, status)
FROM '/docker-entrypoint-initdb.d/cleaned_diabete_data_1.csv'
DELIMITER ','
CSV HEADER;

-- ==========================================
-- 3. DEUXIÈME CSV : PROFILS PATIENTS (Nouveau !)
-- ==========================================
CREATE TABLE IF NOT EXISTS diabetes_profiles (
    profile_id VARCHAR(50) PRIMARY KEY,
    state VARCHAR(50),
    age_group VARCHAR(20),
    gender VARCHAR(20),
    patient_id VARCHAR(50), -- <<< CORRECTION ICI : VARCHAR au lieu de INTEGER !
    age INTEGER,
    medication VARCHAR(100),
    blood_sugar_level DECIMAL,
    systolic_bp INTEGER,
    hba1c DECIMAL,
    cholesterol DECIMAL,
    status VARCHAR(50),
    risk_score DECIMAL
);

-- Importation du fichier des profils
COPY diabetes_profiles(profile_id, state, age_group, gender, patient_id, age, medication, blood_sugar_level, systolic_bp, hba1c, cholesterol, status, risk_score)
FROM '/docker-entrypoint-initdb.d/diabetes_profiles.csv'
DELIMITER ','
CSV HEADER;

-- ==========================================
-- 4. TABLE DES SEUILS D'ALERTE (Must-Have M5)
-- ==========================================
CREATE TABLE IF NOT EXISTS alert_thresholds (
    id SERIAL PRIMARY KEY,
    patient_id INTEGER REFERENCES patients(id) ON DELETE CASCADE,
    metric_name VARCHAR(20) NOT NULL,
    warning_min DECIMAL,
    warning_max DECIMAL,
    critical_min DECIMAL,
    critical_max DECIMAL,
    UNIQUE(patient_id, metric_name)
);

-- Quelques données de test basiques pour l'API
INSERT INTO patients (first_name, last_name, surgery_type, surgery_date, status)
VALUES ('Jean', 'Dupont', 'Pontage coronarien', '2026-03-05 10:00:00', 'à risque');

INSERT INTO alert_thresholds (patient_id, metric_name, warning_min, warning_max, critical_min, critical_max)
VALUES (1, 'FC', 60, 100, 50, 120);