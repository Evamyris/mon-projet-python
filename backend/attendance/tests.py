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


