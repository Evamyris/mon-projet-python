-- ============================================================
-- Script SQL - Système de Gestion des Présences
-- Compatible PostgreSQL (pgAdmin 4)
-- ============================================================

-- 1. Table UTILISATEUR (classe mère)
CREATE TABLE utilisateur (
    id               SERIAL PRIMARY KEY,
    nom              VARCHAR(100) NOT NULL,
    prenom           VARCHAR(100) NOT NULL,
    email            VARCHAR(150) NOT NULL UNIQUE,
    numero_telephone VARCHAR(20),
    mot_de_passe     VARCHAR(255) NOT NULL,
    role             VARCHAR(30)  NOT NULL
        CHECK (role IN ('administrateur', 'enseignant', 'etudiant'))
);

-- 2. Table ADMINISTRATEUR (hérite de UTILISATEUR)
CREATE TABLE administrateur (
    id           INT PRIMARY KEY REFERENCES utilisateur(id) ON DELETE CASCADE,
    service      VARCHAR(50) CHECK (service IN ('scolarite', 'IT', 'direction', 'autre')),
    niveau_acces INT     DEFAULT 1,
    est_cloturee BOOLEAN DEFAULT FALSE
);

-- 3. Table ENSEIGNANT (hérite de UTILISATEUR)
CREATE TABLE enseignant (
    id         INT PRIMARY KEY REFERENCES utilisateur(id) ON DELETE CASCADE,
    code       VARCHAR(20) UNIQUE,
    specialite VARCHAR(100),
    grade      VARCHAR(50)
);

-- 4. Table FILIERE
CREATE TABLE filiere (
    id           SERIAL PRIMARY KEY,
    nom          VARCHAR(100) NOT NULL,
    description  TEXT,
    responsable  VARCHAR(150)
);

-- 5. Table ETUDIANT (hérite de UTILISATEUR)
CREATE TABLE etudiant (
    id         INT PRIMARY KEY REFERENCES utilisateur(id) ON DELETE CASCADE,
    matricule  VARCHAR(30) UNIQUE NOT NULL,
    id_filiere INT REFERENCES filiere(id) ON DELETE SET NULL,
    niveau     VARCHAR(20)
);

-- 6. Table COURS
CREATE TABLE cours (
    id             SERIAL PRIMARY KEY,
    id_filiere     INT REFERENCES filiere(id) ON DELETE SET NULL,
    nom            VARCHAR(150) NOT NULL,
    credits        INT,
    volume_horaire INT
);

-- 7. Table SALLE_DE_CLASSE
CREATE TABLE salle_de_classe (
    id             SERIAL PRIMARY KEY,
    nom            VARCHAR(100) NOT NULL,
    latitude       DOUBLE PRECISION,
    longitude      DOUBLE PRECISION,
    effectif       INT,
    rayon_geofence DOUBLE PRECISION
);

-- 8. Table SEANCE_COURS
CREATE TABLE seance_cours (
    id                 SERIAL PRIMARY KEY,
    id_enseignant      INT REFERENCES enseignant(id) ON DELETE SET NULL,
    id_salle           INT REFERENCES salle_de_classe(id) ON DELETE SET NULL,
    id_cours           INT REFERENCES cours(id) ON DELETE SET NULL,
    date               DATE NOT NULL,
    heure_debut_prevue TIME,
    heure_fin_prevue   TIME,
    heure_debut_reelle TIME,
    statut             VARCHAR(20) DEFAULT 'ouvert'
        CHECK (statut IN ('ouvert', 'ferme', 'annule')),
    qr_code_dynamique  TEXT
);

-- 9. Table PRESENCE
CREATE TABLE presence (
    id                  SERIAL PRIMARY KEY,
    id_etudiant         INT REFERENCES etudiant(id) ON DELETE CASCADE,
    id_seance_cours     INT REFERENCES seance_cours(id) ON DELETE CASCADE,
    heure_arrivee       TIME,
    heure_depart        TIME,
    statut              VARCHAR(20)
        CHECK (statut IN ('present', 'absent', 'retard', 'excuse')),
    est_valide_par_prof BOOLEAN DEFAULT FALSE,
    latitude_capture    DOUBLE PRECISION,
    longitude_capture   DOUBLE PRECISION,
    UNIQUE (id_etudiant, id_seance_cours)
);

-- 10. Table ALERTE
CREATE TABLE alerte (
    id              SERIAL PRIMARY KEY,
    id_etudiant     INT REFERENCES etudiant(id) ON DELETE CASCADE,
    id_seance_cours INT REFERENCES seance_cours(id) ON DELETE SET NULL,
    type            VARCHAR(20)
        CHECK (type IN ('sms', 'email', 'push')),
    message         TEXT,
    date_envoi      TIMESTAMP DEFAULT NOW()
);
