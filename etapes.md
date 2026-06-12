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
- [x] **Analyse du rapport de projet tutoré** : Compréhension des objectifs, des cibles et des contraintes.
- [x] **Spécifications fonctionnelles** : Définition des modules (Authentification, Admin, Étudiant, Enseignant, Analyse, Audit).
- [x] **Spécifications techniques (Pivot Fullstack)** : Validation des choix technologiques :
    *   **Architecture** : Python-Django Fullstack (Monolithe avec Templates Django, HTML5, CSS et JavaScript).
    *   **Base de données** : PostgreSQL (recommandé pour la gestion des données géospatiales) ou SQLite (développement).
    *   **APIs Web Mobiles** : HTML5 Geolocation (GPS), html5-qrcode (caméra/QR), Service Workers (PWA pour le mode hors-ligne).

---

### Phase 1 : Initialisation de l'Environnement de Développement
- [x] **Initialisation du Projet Django** :
    *   [x] Création de l'environnement virtuel Python (`venv`).
    *   [x] Choix et installation du framework Django.
    *   [x] Configuration de la base de données PostgreSQL/PostGIS.
    *   [x] Configuration de Git pour le suivi de version.
- [x] **Configuration de l'Architecture Web Fullstack** :
    *   [x] Configuration du dossier de templates de base et des fichiers statiques.
    *   [x] Mise en place du layout de base responsive (mobile-first) avec un design moderne (CSS personnalisé ou Tailwind).
    *   [x] Intégration de HTMX ou Vanilla JS pour les interactions dynamiques (évitant des frameworks JS lourds).

---

### Phase 2 : Module 1 - Authentification & Sécurité Avancée
- [x] **Base de données & Modèles Utilisateurs** :
    *   [x] Création de la table/modèle `Utilisateur` avec rôles (`Administrateur`, `Enseignant`, `Etudiant`).
- [x] **Développement du Backend (Auth Django)** :
    *   [x] Transition vers l'authentification par session Django (au lieu de JWT).
    *   [x] Gestion des permissions et filtrage par rôle (décorateurs Django ou Mixins).
- [x] **Interface Frontend (Templates Django)** :
    *   [x] Écran de connexion (Login) ergonomique, responsive et moderne en HTML/CSS.
    *   [x] Gestion des sessions utilisateur (cookies sécurisés).
    *   [x] Redirection automatique vers le tableau de bord correspondant selon le rôle.
- [x] **Sécurité Avancée (Enseignant)** :
    *   [x] Backend : Vue Django pour enregistrer et valider le selfie de vérification de vivacité (Liveness).
    *   [x] Frontend : Intégration de la caméra en JS (`getUserMedia`) pour capturer le selfie depuis le navigateur mobile.

---

### Phase 3 : Module 2 - Gestion Académique & Configuration (Admin)
- [x] **Importation Massive de Données (Django Admin)** :
    *   [x] Intégration d'un module d'importation CSV/Excel dans le Django Admin pour les étudiants, enseignants, salles et emplois du temps.
- [x] **Paramétrage du Geofencing (Salles de classe)** :
    *   [x] Backend : Modèle `SalleDeClasse` avec latitude, longitude et rayon d'action (geofence).
    *   [x] Frontend : Interface admin ou formulaire web pour enregistrer/modifier les coordonnées GPS précises d'une salle à l'aide de la position actuelle du mobile.
- [x] **Signalement d'Anomalies (Admin)** :
    *   [x] Interface d'administration pour ajouter manuellement un pointage étudiant (ex: oubli/panne).
    *   [x] Journalisation des tentatives de fraude détectées.

---

### Phase 4 : Module 3 - Pointage Intelligent & Validation Croisée (Étudiant)
- [x] **Génération & Scan de QR Code** :
    *   [x] Backend : Génération de QR Code dynamique côté serveur pour chaque séance de cours.
    *   [x] Frontend : Intégration de la caméra dans la page web étudiante (via bibliothèque JS type `html5-qrcode`).
- [x] **Validation de Présence Croisée** :
    *   [x] Frontend : Récupération des coordonnées GPS de l'étudiant via l'API Geolocation HTML5 au moment du scan.
    *   [x] Backend : Validation de la présence (vérification horaire et géofencing GPS par rapport à la salle).
- [x] **Mode Hors-ligne (Offline PWA)** :
    *   [x] Configuration de l'application en Progressive Web App (PWA) avec un Service Worker pour le cache.
    *   [x] Stockage local des scans dans le `localStorage` ou `IndexedDB` du navigateur en l'absence de réseau.
    *   [x] Mécanisme de synchronisation automatique dès le retour de la connexion internet.

---

### Phase 5 : Module 4 - Supervision & Clôture (Enseignant)
- [x] **Interface de Suivi Enseignant** :
    *   [x] Tableau de bord affichant le cours actif.
    *   [x] Liste en temps réel des étudiants présents (mises à jour dynamiques via HTMX/AJAX).
- [x] **Audit Visuel & Validation** :
    *   [x] Interface de contrôle visuel des étudiants par l'enseignant.
    *   [x] Clôture et validation de la séance pour verrouiller définitivement les présences.

---

### Phase 6 : Module 5 - Analyse, Alertes & Rapports
- [x] **Calcul des Vacations des Enseignants** :
    *   [x] Backend : Algorithme de calcul des heures de cours effectuées.
    *   [x] Génération de rapports au format PDF/Excel (ex: `reportlab` ou `openpyxl`).
- [x] **Prédiction du Décrochage Scolaire** :
    *   [x] Algorithme d'analyse des tendances d'absences.
- [x] **Système d'Alertes Automatiques** :
    *   [x] Envoi automatique de notifications (emails/SMS via API comme Twilio) aux parents et à l'administration en cas d'absences répétées.
- [x] **Tableaux de Bord Graphiques** :
    *   [x] Graphiques d'assiduité interactifs dans l'application web (via une bibliothèque JS comme Chart.js ou ApexCharts).

---

### Phase 7 : Module 6 - Audit, Conformité (Droit à l'oubli) & Tests
- [x] **Journalisation d'Audit (Audit Trail)** :
    *   [x] Historique inaltérable de tous les événements de pointage (qui, quand, appareil, etc.).
- [x] **Respect de la Vie Privée & RGPD** :
    *   [x] Suppression ou anonymisation des données de géolocalisation après validation.
    *   [x] Option de purge complète des données personnelles d'un étudiant en fin de cursus.
- [x] **Tests & Déploiement** :
    *   [x] Tests unitaires et d'intégration en Python/Django.
    *   [x] Déploiement du serveur web Django sur un hébergeur (VPS, Render, Heroku).
