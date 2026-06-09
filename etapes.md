# 📋 Feuille de Route : Application Intelligente de Suivi des Assiduités (IUC)

Ce document retrace les étapes de conception, de développement et de déploiement de l'application. Vous pouvez l'utiliser pour suivre l'évolution du projet en cochant les cases au fur et à mesure de leur réalisation.

---

## 📑 Légende des statuts
*   `[ ]` En attente / Non démarré
*   `[/]` En cours de réalisation
*   `[x]` Terminé et validé

---

## 🗺️ Phases du Projet

### Phase 0 : Cadrage & Spécifications
- [x] **Analyse du rapport de projet tutore** : Compréhension des objectifs, des cibles et des contraintes.
- [x] **Spécifications fonctionnelles** : Définition des modules (Authentification, Admin, Étudiant, Enseignant, Analyse, Audit).
- [x] **Spécifications techniques** : Validation des choix technologiques :
    *   **Backend** : Python (FastAPI ou Django REST Framework recommandé pour l'API).
    *   **Frontend** : Flutter (développement multiplateforme via Android Studio).
    *   **Base de données** : PostgreSQL (recommandé pour la gestion des données géospatiales) ou MySQL.

---

### Phase 1 : Initialisation de l'Environnement de Développement
- [x] **Initialisation du Backend Python** :
    *   [x] Création de l'environnement virtuel Python (`venv` ou `poetry`).
    *   [x] Choix et installation du framework (ex: FastAPI ou Django).
    *   [x] Configuration de la base de données (PostgreSQL/PostGIS pour le Geofencing).
    *   [x] Configuration de Git pour le suivi de version du backend.
- [/] **Initialisation du Frontend Flutter** :
    *   [x] Création du projet Flutter sous Android Studio.
    *   [x] Configuration des dépendances de base (HTTP/Dio pour les requêtes API, State Management comme Bloc/Provider/Riverpod, Geolocation, QR Code Scanner).
    *   [ ] Configuration de l'émulateur Android et test de build initial.

---

### Phase 2 : Module 1 - Authentification & Sécurité Avancée
- [x] **Base de données & Modèles Utilisateurs** :
    *   [x] Création de la table/modèle `Utilisateur` avec rôles (`Administrateur`, `Enseignant`, `Etudiant`).
- [/] **Développement du Backend (API Auth)** :
    *   [x] API d'inscription/connexion sécurisée (JWT - JSON Web Tokens).
    *   [x] Gestion des permissions et filtrage par rôle sur les endpoints.
- [ ] **Interface Frontend (Flutter)** :
    *   [ ] Écran de connexion (Login) ergonomique et moderne.
    *   [ ] Persistance de la session utilisateur (Stockage sécurisé du token JWT).
    *   [ ] Redirection automatique vers l'interface correspondante selon le rôle.
- [ ] **Sécurité Avancée (Enseignant)** :
    *   [ ] Backend : API pour soumettre et valider un selfie de vérification de vivacité (Liveness).
    *   [ ] Frontend : Intégration de la caméra pour la capture du selfie "vivant" lors d'actions critiques.

---

### Phase 3 : Module 2 - Gestion Académique & Configuration (Admin)
- [ ] **Importation Massive de Données** :
    *   [ ] Backend : API d'importation de fichiers Excel/CSV pour étudiants, enseignants, salles et emplois du temps.
    *   [ ] Frontend : Interface d'importation de fichiers par l'administrateur.
- [ ] **Paramétrage du Geofencing (Salles de classe)** :
    *   [ ] Backend : Modèle `SalleDeClasse` avec latitude, longitude et rayon d'action (geofence).
    *   [ ] Frontend : Formulaire pour enregistrer/modifier les coordonnées GPS précises d'une salle à l'aide d'une carte ou de la position actuelle.
- [ ] **Signalement d'Anomalies (Admin)** :
    *   [ ] Interface pour ajouter manuellement un pointage étudiant (ex: oubli/panne de batterie).
    *   [ ] Journalisation des signalements de tentatives de fraude.

---

### Phase 4 : Module 3 - Pointage Intelligent & Validation Croisée (Étudiant)
- [ ] **Génération & Scan de QR Code** :
    *   [ ] Génération de QR Code dynamique côté serveur ou par le professeur pour chaque séance de cours.
    *   [ ] Intégration du scanner de QR Code dans l'application étudiante Flutter.
- [ ] **Validation de Présence Croisée** :
    *   [ ] Frontend : Récupération des coordonnées GPS de l'étudiant au moment du scan.
    *   [ ] Backend : Validation de la présence (vérification que l'heure du scan est cohérente et que le GPS de l'étudiant se trouve dans le rayon de la `SalleDeClasse` configurée).
- [ ] **Mode Hors-ligne (Offline)** :
    *   [ ] Stockage local des scans dans une base SQLite/Hive (Flutter) si connexion internet absente ou instable.
    *   [ ] Mécanisme de synchronisation automatique en tâche de fond dès le retour du réseau.

---

### Phase 5 : Module 4 - Supervision & Clôture (Enseignant)
- [ ] **Interface de Suivi Enseignant** :
    *   [ ] Tableau de bord affichant le cours actif.
    *   [ ] Liste en temps réel des étudiants ayant validé leur présence (scans de début et de fin).
- [ ] **Audit Visuel & Validation** :
    *   [ ] Interface permettant à l'enseignant de faire un contrôle visuel des étudiants présents physiquement.
    *   [ ] Bouton "Valider le cours" pour verrouiller et confirmer définitivement les présences de la séance.

---

### Phase 6 : Module 5 - Analyse, Alertes & Rapports
- [ ] **Calcul des Vacations des Enseignants** :
    *   [ ] Backend : Algorithme de calcul des heures de cours réellement effectuées par enseignant.
    *   [ ] Génération de rapports au format PDF/Excel pour la comptabilité.
- [ ] **Prédiction du Décrochage Scolaire** :
    *   [ ] Implémentation d'une analyse des tendances d'absences pour identifier précocement les étudiants à risque.
- [ ] **Système d'Alertes Automatiques** :
    *   [ ] Backend : Envoi automatique de notifications (emails ou SMS via passerelle comme Twilio/Orange API) aux parents et à l'administration dès qu'un seuil critique d'absences est atteint.
- [ ] **Tableaux de Bord Graphiques** :
    *   [ ] Frontend : Graphiques dynamiques d'assiduité par étudiant, par matière et par filière (utilisation de packages graphiques Flutter comme `fl_chart`).

---

### Phase 7 : Module 6 - Audit, Conformité (Droit à l'oubli) & Tests
- [ ] **Journalisation d'Audit (Audit Trail)** :
    *   [ ] Historique inaltérable de tous les événements de pointage (qui, quand, quel appareil, quel enseignant a validé).
- [ ] **Respect de la Vie Privée & RGPD/Réglementations locales 2024** :
    *   [ ] Suppression ou anonymisation des données de localisation GPS après validation de présence.
    *   [ ] Option de purge/anonymisation complète des données personnelles d'un étudiant à la fin de son cursus.
- [ ] **Tests & Déploiement** :
    *   [ ] Tests unitaires et d'intégration (Backend Python & Flutter).
    *   [ ] Déploiement du backend sur serveur de test (ex: VPS, Heroku, Render).
    *   [ ] Génération du fichier APK/Bundle pour Android et test en situation réelle à l'IUC.
