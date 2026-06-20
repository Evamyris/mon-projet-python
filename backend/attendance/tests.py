import datetime
from django.test import TestCase, RequestFactory
from django.contrib.auth import get_user_model
from django.urls import reverse
from .models import (
    Utilisateur, Etudiant, Enseignant, Filiere, Cours,
    SalleDeClasse, SeanceCours, Presence, JournalAudit, Alerte
)
from .views import calculer_duree_heures, enregistrer_action_audit

User = get_user_model()

class VacationCalculationTestCase(TestCase):
    def test_calculer_duree_heures(self):
        # 1. Standard duration (2 hours)
        t1 = datetime.time(8, 0, 0)
        t2 = datetime.time(10, 0, 0)
        self.assertEqual(calculer_duree_heures(t1, t2), 2.0)

        # 2. Part hour duration (1.5 hours)
        t3 = datetime.time(14, 30, 0)
        t4 = datetime.time(16, 0, 0)
        self.assertEqual(calculer_duree_heures(t3, t4), 1.5)

        # 3. Overnight duration crossing midnight (2 hours)
        t5 = datetime.time(23, 0, 0)
        t6 = datetime.time(1, 0, 0)
        self.assertEqual(calculer_duree_heures(t5, t6), 2.0)

        # 4. Fallback on missing time
        self.assertEqual(calculer_duree_heures(None, t2), 2.0)


class AuditTrailTestCase(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        # Create a test user
        self.user = User.objects.create_user(
            email='testuser@iuc.com',
            password='testpassword',
            nom='Test',
            prenom='User',
            role='etudiant'
        )

    def test_enregistrer_action_audit(self):
        # Create a simulated request
        request = self.factory.post('/seance/pointer/')
        request.user = self.user
        request.META['REMOTE_ADDR'] = '192.168.1.1'
        request.META['HTTP_USER_AGENT'] = 'Mozilla/5.0 TestBrowser'

        # Record audit log
        enregistrer_action_audit(request, 'TEST_ACTION', 'Detailed audit explanation')

        # Check in DB
        logs = JournalAudit.objects.filter(action='TEST_ACTION')
        self.assertEqual(logs.count(), 1)
        log = logs.first()
        self.assertEqual(log.utilisateur, self.user)
        self.assertEqual(log.ip_adresse, '192.168.1.1')
        self.assertEqual(log.user_agent, 'Mozilla/5.0 TestBrowser')
        self.assertEqual(log.details, 'Detailed audit explanation')


class GDPRComplianceTestCase(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        
        # Filiere
        self.filiere = Filiere.objects.create(nom='Génie Logiciel')
        
        # Student user
        self.student_user = User.objects.create_user(
            email='student_rgpd@iuc.com',
            password='password123',
            nom='Student',
            prenom='Rgpd',
            role='etudiant'
        )
        self.etudiant = Etudiant.objects.create(
            id=self.student_user,
            matricule='IUC26RGPD01',
            id_filiere=self.filiere,
            niveau='L3'
        )
        
        # Teacher user
        self.teacher_user = User.objects.create_user(
            email='prof_rgpd@iuc.com',
            password='password123',
            nom='Prof',
            prenom='Rgpd',
            role='enseignant'
        )
        self.enseignant = Enseignant.objects.create(
            id=self.teacher_user,
            code='ENS_RGPD',
            specialite='Securite',
            grade='Maitre de conf'
        )
        
        # Course & Room
        self.cours = Cours.objects.create(id_filiere=self.filiere, nom='Securité Web')
        self.salle = SalleDeClasse.objects.create(nom='Salle A', latitude=4.0, longitude=9.0, rayon_geofence=100)
        
        # Session
        self.seance = SeanceCours.objects.create(
            id_enseignant=self.enseignant,
            id_salle=self.salle,
            id_cours=self.cours,
            date=datetime.date.today(),
            heure_debut_reelle=datetime.time(9, 0),
            heure_fin_prevue=datetime.time(11, 0),
            statut='ouvert'
        )
        
        # Presence with GPS coordinates
        self.presence = Presence.objects.create(
            id_etudiant=self.etudiant,
            id_seance_cours=self.seance,
            statut='present',
            heure_arrivee=datetime.time(9, 5),
            latitude_capture=4.0001,
            longitude_capture=9.0001,
            est_valide_par_prof=False
        )

    def test_gps_anonymization_upon_validation(self):
        # Prepare request
        request = self.factory.post(reverse('valider_presence', args=[self.presence.id]))
        request.user = self.teacher_user
        
        # Call the view
        from .views import valider_presence
        response = valider_presence(request, self.presence.id)
        self.assertEqual(response.status_code, 200)

        # Refresh presence from DB
        self.presence.refresh_from_db()
        self.assertTrue(self.presence.est_valide_par_prof)
        # Verify GPS coordinates were anonymized (set to None)
        self.assertIsNone(self.presence.latitude_capture)
        self.assertIsNone(self.presence.longitude_capture)

        # Verify audit trail logs the validation
        logs = JournalAudit.objects.filter(action='VALIDATION_PRESENCE')
        self.assertEqual(logs.count(), 1)
        self.assertIn('anonymisé', logs.first().details)

    def test_student_data_purge(self):
        # Verify student exists first
        self.assertEqual(Etudiant.objects.filter(matricule='IUC26RGPD01').count(), 1)
        self.assertEqual(User.objects.filter(email='student_rgpd@iuc.com').count(), 1)
        self.assertEqual(Presence.objects.filter(id_etudiant=self.etudiant).count(), 1)
        # Prepare request
        request = self.factory.post(reverse('admin_purger_etudiant', args=[self.etudiant.pk]))
        # Create a admin user
        admin_user = User.objects.create_user(
            email='admin_rgpd@iuc.com',
            password='adminpassword',
            nom='Admin',
            prenom='Rgpd',
            role='administrateur'
        )
        request.user = admin_user
        
        # Call the view
        from .views import admin_purger_etudiant
        
        # Mock session on request
        from django.contrib.sessions.middleware import SessionMiddleware
        middleware = SessionMiddleware(lambda r: None)
        middleware.process_request(request)
        
        # Mock message middleware
        from django.contrib.messages.storage.fallback import FallbackStorage
        setattr(request, '_messages', FallbackStorage(request))
        
        response = admin_purger_etudiant(request, self.etudiant.pk)
        self.assertEqual(response.status_code, 302) # Redirects on successful POST

        # Verify student and user have been deleted (cascade cleaned up presence)
        self.assertEqual(Etudiant.objects.filter(matricule='IUC26RGPD01').count(), 0)
        self.assertEqual(User.objects.filter(email='student_rgpd@iuc.com').count(), 0)
        self.assertEqual(Presence.objects.filter(id_etudiant=self.etudiant).count(), 0)

        # Verify audit log was successfully written
        logs = JournalAudit.objects.filter(action='PURGE_RGPD')
        self.assertEqual(logs.count(), 1)
        self.assertIn('Purge', logs.first().details)


class StudentCardPointageTestCase(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        
        # Filiere
        self.filiere = Filiere.objects.create(nom='Génie Logiciel')
        
        # Student user
        self.student_user = User.objects.create_user(
            email='student_pointage@iuc.com',
            password='password123',
            nom='Student',
            prenom='Pointage',
            role='etudiant'
        )
        self.etudiant = Etudiant.objects.create(
            id=self.student_user,
            matricule='IUC26PNT01',
            id_filiere=self.filiere,
            niveau='L3'
        )
        
        # Teacher user
        self.teacher_user = User.objects.create_user(
            email='prof_pointage@iuc.com',
            password='password123',
            nom='Prof',
            prenom='Pointage',
            role='enseignant'
        )
        self.enseignant = Enseignant.objects.create(
            id=self.teacher_user,
            code='ENS_PNT',
            specialite='Securite',
            grade='Maitre de conf'
        )
        
        # Course & Room (IUC Logbessou: Lat 4.0612, Lng 9.7348)
        self.cours = Cours.objects.create(id_filiere=self.filiere, nom='Securité Web')
        self.salle = SalleDeClasse.objects.create(nom='Salle A', latitude=4.0612, longitude=9.7348, rayon_geofence=100)
        
        # Session (Active/ouvert)
        self.seance = SeanceCours.objects.create(
            id_enseignant=self.enseignant,
            id_salle=self.salle,
            id_cours=self.cours,
            date=datetime.date.today(),
            heure_debut_reelle=datetime.time(9, 0),
            heure_fin_prevue=datetime.time(11, 0),
            statut='ouvert'
        )

    def test_pointage_arrivee_success(self):
        # Prepare request at correct room GPS location
        request = self.factory.post(
            reverse('pointer_seance') + '?type=arrivee',
            {
                'token': 'IUC26PNT01',
                'latitude': '4.0612',
                'longitude': '9.7348'
            }
        )
        request.user = self.student_user
        
        # Mock session & messages
        from django.contrib.sessions.middleware import SessionMiddleware
        middleware = SessionMiddleware(lambda r: None)
        middleware.process_request(request)
        from django.contrib.messages.storage.fallback import FallbackStorage
        setattr(request, '_messages', FallbackStorage(request))
        
        # Call views
        from .views import pointer_seance
        response = pointer_seance(request)
        self.assertEqual(response.status_code, 302)
        
        # Check DB presence record
        presence = Presence.objects.get(id_etudiant=self.etudiant, id_seance_cours=self.seance)
        self.assertIsNotNone(presence.heure_arrivee)
        self.assertEqual(presence.statut, 'present')
        self.assertIsNone(presence.heure_depart)
        
        # Check Audit Log
        logs = JournalAudit.objects.filter(action='POINTAGE_ARRIVEE')
        self.assertEqual(logs.count(), 1)
        self.assertEqual(logs.first().utilisateur, self.student_user)

    def test_pointage_incorrect_matricule_fraud(self):
        # Prepare request with another student's matricule
        request = self.factory.post(
            reverse('pointer_seance') + '?type=arrivee',
            {
                'token': 'IUC_FRAUD_MATRICULE',
                'latitude': '4.0612',
                'longitude': '9.7348'
            }
        )
        request.user = self.student_user
        
        # Mock session & messages
        from django.contrib.sessions.middleware import SessionMiddleware
        middleware = SessionMiddleware(lambda r: None)
        middleware.process_request(request)
        from django.contrib.messages.storage.fallback import FallbackStorage
        setattr(request, '_messages', FallbackStorage(request))
        
        # Call views
        from .views import pointer_seance
        response = pointer_seance(request)
        self.assertEqual(response.status_code, 302)
        
        # Verify no presence was created
        self.assertEqual(Presence.objects.filter(id_etudiant=self.etudiant, id_seance_cours=self.seance).count(), 0)
        
        # Check Fraud Audit Log & Alert
        self.assertEqual(JournalAudit.objects.filter(action='FRAUDE_CARTE_ETUDIANT').count(), 1)
        self.assertEqual(Alerte.objects.filter(id_etudiant=self.etudiant, type='push').count(), 1)

    def test_pointage_out_of_geofence_range_fraud(self):
        # Prepare request far away (e.g. latitude 5.0 instead of 4.0612)
        request = self.factory.post(
            reverse('pointer_seance') + '?type=arrivee',
            {
                'token': 'IUC26PNT01',
                'latitude': '5.0000',
                'longitude': '9.0000'
            }
        )
        request.user = self.student_user
        
        # Mock session & messages
        from django.contrib.sessions.middleware import SessionMiddleware
        middleware = SessionMiddleware(lambda r: None)
        middleware.process_request(request)
        from django.contrib.messages.storage.fallback import FallbackStorage
        setattr(request, '_messages', FallbackStorage(request))
        
        # Call views
        from .views import pointer_seance
        response = pointer_seance(request)
        self.assertEqual(response.status_code, 302)
        
        # Verify no presence was created
        self.assertEqual(Presence.objects.filter(id_etudiant=self.etudiant, id_seance_cours=self.seance).count(), 0)
        
        # Check GPS Fraud Audit Log & Alert
        self.assertEqual(JournalAudit.objects.filter(action='FRAUDE_GPS').count(), 1)
        self.assertEqual(Alerte.objects.filter(id_etudiant=self.etudiant, id_seance_cours=self.seance).count(), 1)

    def test_pointage_arrivee_with_url_token_link(self):
        # Prepare request using a URL token link containing the student's matricule
        request = self.factory.post(
            reverse('pointer_seance') + '?type=arrivee',
            {
                'token': 'https://iuc.cm/student/IUC26PNT01',
                'latitude': '4.0612',
                'longitude': '9.7348'
            }
        )
        request.user = self.student_user
        
        # Mock session & messages
        from django.contrib.sessions.middleware import SessionMiddleware
        middleware = SessionMiddleware(lambda r: None)
        middleware.process_request(request)
        from django.contrib.messages.storage.fallback import FallbackStorage
        setattr(request, '_messages', FallbackStorage(request))
        
        # Call views
        from .views import pointer_seance
        response = pointer_seance(request)
        self.assertEqual(response.status_code, 302)
        
        # Check DB presence record is successfully created
        presence = Presence.objects.get(id_etudiant=self.etudiant, id_seance_cours=self.seance)
        self.assertIsNotNone(presence.heure_arrivee)
        self.assertEqual(presence.statut, 'present')


class SmartParserTestCase(TestCase):
    def test_extraire_matricule_intelligent(self):
        from .views import extraire_matricule_intelligent
        
        # 1. Raw matricule
        self.assertEqual(extraire_matricule_intelligent("IUC26GL001"), "IUC26GL001")
        self.assertEqual(extraire_matricule_intelligent("iuc26gl001"), "IUC26GL001")
        
        # 2. URL query parameters
        self.assertEqual(extraire_matricule_intelligent("https://iuc.cm/scan?matricule=IUC26GL001"), "IUC26GL001")
        self.assertEqual(extraire_matricule_intelligent("https://iuc.cm/scan?id=IUC26GL001"), "IUC26GL001")
        
        # 3. URL path components
        self.assertEqual(extraire_matricule_intelligent("https://iuc.cm/student/IUC26GL001"), "IUC26GL001")
        self.assertEqual(extraire_matricule_intelligent("https://iuc.cm/student/IUC26GL001/"), "IUC26GL001")
        self.assertEqual(extraire_matricule_intelligent("iuc.cm/student/iuc26gl001"), "IUC26GL001")
        
        # 4. Raw text containing matricule
        self.assertEqual(extraire_matricule_intelligent("Matricule de l'étudiant: IUC26GL001"), "IUC26GL001")
        self.assertEqual(extraire_matricule_intelligent("   IUC26GL001   "), "IUC26GL001")


class CourseLevelFilteringTestCase(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        
        # Filieres
        self.filiere_gl = Filiere.objects.create(nom='Génie Logiciel')
        
        # Students
        # L3 GL
        self.student_user_l3 = User.objects.create_user(
            email='student_l3@iuc.com', password='password123',
            nom='Student', prenom='L3', role='etudiant'
        )
        self.etudiant_l3 = Etudiant.objects.create(
            id=self.student_user_l3, matricule='IUC_L3_GL',
            id_filiere=self.filiere_gl, niveau='Licence 3'
        )
        
        # L1 GL
        self.student_user_l1 = User.objects.create_user(
            email='student_l1@iuc.com', password='password123',
            nom='Student', prenom='L1', role='etudiant'
        )
        self.etudiant_l1 = Etudiant.objects.create(
            id=self.student_user_l1, matricule='IUC_L1_GL',
            id_filiere=self.filiere_gl, niveau='Licence 1'
        )
        
        # Teacher
        self.teacher_user = User.objects.create_user(
            email='prof_filter@iuc.com', password='password123',
            nom='Prof', prenom='Filter', role='enseignant'
        )
        self.enseignant = Enseignant.objects.create(
            id=self.teacher_user, code='ENS_FILT', specialite='Algorithmique', grade='Maitre de conf'
        )
        
        # Courses
        # GL L3 Course
        self.cours_l3 = Cours.objects.create(id_filiere=self.filiere_gl, nom='GL L3 Course', niveau='Licence 3')
        # GL L1 Course
        self.cours_l1 = Cours.objects.create(id_filiere=self.filiere_gl, nom='GL L1 Course', niveau='Licence 1')
        
        # Room
        self.salle = SalleDeClasse.objects.create(nom='Salle B', latitude=4.0612, longitude=9.7348, rayon_geofence=100)
        
    def test_dashboard_filters_by_niveau(self):
        # Start a session for L3 course
        seance_l3 = SeanceCours.objects.create(
            id_enseignant=self.enseignant, id_salle=self.salle, id_cours=self.cours_l3,
            date=datetime.date.today(), heure_debut_prevue=datetime.time(8, 0),
            heure_fin_prevue=datetime.time(10, 0), statut='ouvert'
        )
        
        # L3 student dashboard should see the session
        request_l3 = self.factory.get(reverse('dashboard_etudiant'))
        request_l3.user = self.student_user_l3
        
        from .views import dashboard_etudiant
        response_l3 = dashboard_etudiant(request_l3)
        self.assertEqual(response_l3.status_code, 200)
        content_l3 = response_l3.content.decode('utf-8')
        self.assertIn('GL L3 Course', content_l3)
        
        # L1 student dashboard should NOT see the L3 session
        request_l1 = self.factory.get(reverse('dashboard_etudiant'))
        request_l1.user = self.student_user_l1
        
        response_l1 = dashboard_etudiant(request_l1)
        self.assertEqual(response_l1.status_code, 200)
        content_l1 = response_l1.content.decode('utf-8')
        self.assertNotIn('GL L3 Course', content_l1)

    def test_pointer_seance_validates_niveau(self):
        # Start a session for L3 course
        seance_l3 = SeanceCours.objects.create(
            id_enseignant=self.enseignant, id_salle=self.salle, id_cours=self.cours_l3,
            date=datetime.date.today(), heure_debut_prevue=datetime.time(8, 0),
            heure_fin_prevue=datetime.time(10, 0), statut='ouvert'
        )
        
        from django.contrib.sessions.middleware import SessionMiddleware
        from django.contrib.messages.storage.fallback import FallbackStorage
        from .views import pointer_seance

        # L1 Student trying to check in to the L3 session using their own card
        request_l1 = self.factory.post(
            reverse('pointer_seance') + '?type=arrivee',
            {'token': 'IUC_L1_GL', 'latitude': '4.0612', 'longitude': '9.7348'}
        )
        request_l1.user = self.student_user_l1
        
        # Mock session & messages
        middleware = SessionMiddleware(lambda r: None)
        middleware.process_request(request_l1)
        setattr(request_l1, '_messages', FallbackStorage(request_l1))
        
        response_l1 = pointer_seance(request_l1)
        self.assertEqual(response_l1.status_code, 302)
        # L1 Student presence must NOT be recorded
        self.assertEqual(Presence.objects.filter(id_etudiant=self.etudiant_l1, id_seance_cours=seance_l3).count(), 0)

        # L3 Student check in to L3 session
        request_l3 = self.factory.post(
            reverse('pointer_seance') + '?type=arrivee',
            {'token': 'IUC_L3_GL', 'latitude': '4.0612', 'longitude': '9.7348'}
        )
        request_l3.user = self.student_user_l3
        middleware.process_request(request_l3)
        setattr(request_l3, '_messages', FallbackStorage(request_l3))
        
        response_l3 = pointer_seance(request_l3)
        self.assertEqual(response_l3.status_code, 302)
        # Presence must be recorded
        self.assertEqual(Presence.objects.filter(id_etudiant=self.etudiant_l3, id_seance_cours=seance_l3).count(), 1)


class StudentCardAutoEmargementTestCase(TestCase):
    def setUp(self):
        from django.test import RequestFactory
        from django.contrib.sessions.middleware import SessionMiddleware
        from django.contrib.messages.storage.fallback import FallbackStorage
        
        self.factory = RequestFactory()
        
        # Filiere
        self.filiere = Filiere.objects.create(nom='Génie Logiciel')
        
        # Students
        self.student_user_1 = User.objects.create_user(
            email='student1@iuc.com', password='password123', nom='S1', prenom='S1', role='etudiant'
        )
        self.etudiant_1 = Etudiant.objects.create(
            id=self.student_user_1, matricule='IUC26ST01', id_filiere=self.filiere, niveau='L3'
        )
        
        self.student_user_2 = User.objects.create_user(
            email='student2@iuc.com', password='password123', nom='S2', prenom='S2', role='etudiant'
        )
        self.etudiant_2 = Etudiant.objects.create(
            id=self.student_user_2, matricule='IUC26ST02', id_filiere=self.filiere, niveau='L3'
        )
        
        # Teacher & Course
        self.teacher_user = User.objects.create_user(
            email='prof@iuc.com', password='password123', nom='P1', prenom='P1', role='enseignant'
        )
        self.enseignant = Enseignant.objects.create(
            id=self.teacher_user, code='ENS_TEST', specialite='Securite', grade='Prof'
        )
        
        self.cours = Cours.objects.create(nom='Test Course', id_filiere=self.filiere, niveau='L3')
        self.salle = SalleDeClasse.objects.create(nom='Lab 1', latitude=4.0612, longitude=9.7348, rayon_geofence=100.0)

    def test_emarger_carte_direct_student_flow(self):
        from django.contrib.sessions.middleware import SessionMiddleware
        from django.contrib.messages.storage.fallback import FallbackStorage
        from .views import emarger_carte_direct
        
        # Start a course session
        seance = SeanceCours.objects.create(
            id_enseignant=self.enseignant, id_salle=self.salle, id_cours=self.cours,
            date=datetime.date.today(), heure_debut_prevue=datetime.time(8, 0),
            heure_fin_prevue=datetime.time(10, 0), statut='ouvert'
        )
        
        # 1. Student 1 scans their own card
        request = self.factory.get(reverse('emarger_carte_direct') + '?matricule=IUC26ST01')
        request.user = self.student_user_1
        
        # Add session and messages middlewares support
        middleware = SessionMiddleware(lambda r: None)
        middleware.process_request(request)
        setattr(request, '_messages', FallbackStorage(request))
        
        response = emarger_carte_direct(request)
        
        # Should redirect to the rapid emargement flow for Arrival
        self.assertEqual(response.status_code, 302)
        self.assertIn('/seance/emarger/?type=arrivee', response.url)

        # 2. Student 1 tries to scan Student 2's card
        request_fraud = self.factory.get(reverse('emarger_carte_direct') + '?matricule=IUC26ST02')
        request_fraud.user = self.student_user_1
        middleware.process_request(request_fraud)
        setattr(request_fraud, '_messages', FallbackStorage(request_fraud))
        
        response_fraud = emarger_carte_direct(request_fraud)
        
        # Should redirect to student dashboard with error
        self.assertEqual(response_fraud.status_code, 302)
        self.assertEqual(response_fraud.url, reverse('dashboard_etudiant'))




