from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager


class UtilisateurManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("L'email est requis")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('role', 'administrateur')
        return self.create_user(email, password, **extra_fields)


class Utilisateur(AbstractBaseUser):
    ROLE_CHOICES = [
        ('administrateur', 'Administrateur'),
        ('enseignant', 'Enseignant'),
        ('etudiant', 'Étudiant'),
    ]
    nom = models.CharField(max_length=100)
    prenom = models.CharField(max_length=100)
    email = models.CharField(unique=True, max_length=150)
    numero_telephone = models.CharField(max_length=20, blank=True, null=True)
    password = models.CharField(max_length=255, db_column='mot_de_passe')  # Utilise la colonne existante
    role = models.CharField(max_length=30, choices=ROLE_CHOICES)

    # Désactiver le champ last_login de base pour éviter l'erreur de colonne manquante
    last_login = None

    objects = UtilisateurManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['nom', 'prenom', 'role']

    @property
    def is_active(self):
        return True

    @property
    def is_staff(self):
        return self.role == 'administrateur'

    def has_perm(self, perm, obj=None):
        return self.role == 'administrateur'

    def has_module_perms(self, app_label):
        return self.role == 'administrateur'

    class Meta:
        managed = False  # Garder False pour ne pas écraser vos tables pgAdmin existantes
        db_table = 'utilisateur'

    def __str__(self):
        return f"{self.nom} {self.prenom} ({self.role})"


class Administrateur(models.Model):
    SERVICE_CHOICES = [
        ('scolarite', 'Scolarité'),
        ('IT', 'IT'),
        ('direction', 'Direction'),
        ('autre', 'Autre'),
    ]
    id = models.OneToOneField(Utilisateur, on_delete=models.CASCADE, db_column='id', primary_key=True)
    service = models.CharField(max_length=50, choices=SERVICE_CHOICES, blank=True, null=True)
    niveau_acces = models.IntegerField(blank=True, null=True)
    est_cloturee = models.BooleanField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'administrateur'

    def __str__(self):
        return f"Admin: {self.id.nom} - {self.service}"


class Enseignant(models.Model):
    id = models.OneToOneField(Utilisateur, on_delete=models.CASCADE, db_column='id', primary_key=True)
    code = models.CharField(unique=True, max_length=20, blank=True, null=True)
    specialite = models.CharField(max_length=100, blank=True, null=True)
    grade = models.CharField(max_length=50, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'enseignant'

    def __str__(self):
        return f"Prof. {self.id.nom} ({self.code})"


class Filiere(models.Model):
    nom = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    responsable = models.CharField(max_length=150, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'filiere'

    def __str__(self):
        return self.nom


class Etudiant(models.Model):
    id = models.OneToOneField(Utilisateur, on_delete=models.CASCADE, db_column='id', primary_key=True)
    matricule = models.CharField(unique=True, max_length=30)
    id_filiere = models.ForeignKey(Filiere, on_delete=models.SET_NULL, db_column='id_filiere', blank=True, null=True)
    niveau = models.CharField(max_length=20, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'etudiant'

    def __str__(self):
        return f"Étudiant: {self.id.nom} ({self.matricule})"


class Cours(models.Model):
    id_filiere = models.ForeignKey(Filiere, on_delete=models.SET_NULL, db_column='id_filiere', blank=True, null=True)
    nom = models.CharField(max_length=150)
    credits = models.IntegerField(blank=True, null=True)
    volume_horaire = models.IntegerField(blank=True, null=True)
    niveau = models.CharField(max_length=20, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'cours'

    def __str__(self):
        return self.nom


class SalleDeClasse(models.Model):
    nom = models.CharField(max_length=100)
    latitude = models.FloatField(blank=True, null=True)
    longitude = models.FloatField(blank=True, null=True)
    effectif = models.IntegerField(blank=True, null=True)
    rayon_geofence = models.FloatField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'salle_de_classe'

    def __str__(self):
        return self.nom


class SeanceCours(models.Model):
    STATUT_CHOICES = [
        ('ouvert', 'Ouvert'),
        ('ferme', 'Fermé'),
        ('annule', 'Annulé'),
    ]
    id_enseignant = models.ForeignKey(Enseignant, on_delete=models.SET_NULL, db_column='id_enseignant', blank=True, null=True)
    id_salle = models.ForeignKey(SalleDeClasse, on_delete=models.SET_NULL, db_column='id_salle', blank=True, null=True)
    id_cours = models.ForeignKey(Cours, on_delete=models.CASCADE, db_column='id_cours', blank=True, null=True)
    date = models.DateField()
    heure_debut_prevue = models.TimeField(blank=True, null=True)
    heure_fin_prevue = models.TimeField(blank=True, null=True)
    heure_debut_reelle = models.TimeField(blank=True, null=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, blank=True, null=True, default='ouvert')
    qr_code_dynamique = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'seance_cours'

    def __str__(self):
        return f"Séance {self.id_cours.nom} le {self.date}"


class Presence(models.Model):
    STATUT_CHOICES = [
        ('present', 'Présent'),
        ('absent', 'Absent'),
        ('retard', 'Retard'),
        ('excuse', 'Excusé'),
    ]
    id_etudiant = models.ForeignKey(Etudiant, on_delete=models.CASCADE, db_column='id_etudiant', blank=True, null=True)
    id_seance_cours = models.ForeignKey(SeanceCours, on_delete=models.CASCADE, db_column='id_seance_cours', blank=True, null=True)
    heure_arrivee = models.TimeField(blank=True, null=True)
    heure_depart = models.TimeField(blank=True, null=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, blank=True, null=True)
    est_valide_par_prof = models.BooleanField(blank=True, null=True)
    latitude_capture = models.FloatField(blank=True, null=True)
    longitude_capture = models.FloatField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'presence'
        unique_together = (('id_etudiant', 'id_seance_cours'),)

    def __str__(self):
        return f"Présence: {self.id_etudiant.id.nom} - Séance: {self.id_seance_cours.id_cours.nom}"


class Alerte(models.Model):
    TYPE_CHOICES = [
        ('sms', 'SMS'),
        ('email', 'E-mail'),
        ('push', 'Notification Push'),
    ]
    id_etudiant = models.ForeignKey(Etudiant, on_delete=models.SET_NULL, db_column='id_etudiant', blank=True, null=True)
    id_seance_cours = models.ForeignKey(SeanceCours, on_delete=models.CASCADE, db_column='id_seance_cours', blank=True, null=True)
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, blank=True, null=True)
    message = models.TextField(blank=True, null=True)
    date_envoi = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'alerte'

    def __str__(self):
        return f"Alerte {self.type} - {self.id_etudiant.id.nom}"


class JournalAudit(models.Model):
    utilisateur = models.ForeignKey(Utilisateur, on_delete=models.SET_NULL, blank=True, null=True)
    action = models.CharField(max_length=100)
    details = models.TextField()
    date_evenement = models.DateTimeField(auto_now_add=True)
    ip_adresse = models.CharField(max_length=45, blank=True, null=True)
    user_agent = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        db_table = 'journal_audit'
        managed = True

    def __str__(self):
        return f"{self.date_evenement} - {self.action} by {self.utilisateur}"
