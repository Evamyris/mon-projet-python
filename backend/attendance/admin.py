import csv
import io
import datetime
from django import forms
from django.contrib import admin
from django.contrib.auth.forms import ReadOnlyPasswordHashField
from django.shortcuts import render, redirect
from django.contrib import messages
from django.urls import path
from django.db import transaction
from .models import (
    Utilisateur, Etudiant, Enseignant, Administrateur, 
    Filiere, Cours, SalleDeClasse, SeanceCours, Presence, Alerte
)


class UtilisateurCreationForm(forms.ModelForm):
    """Formulaire de création d'un utilisateur avec mot de passe hashé."""
    password1 = forms.CharField(label='Mot de passe', widget=forms.PasswordInput)
    password2 = forms.CharField(label='Confirmer le mot de passe', widget=forms.PasswordInput)

    class Meta:
        model = Utilisateur
        fields = ('email', 'nom', 'prenom', 'numero_telephone', 'role')

    def clean_password2(self):
        p1 = self.cleaned_data.get('password1')
        p2 = self.cleaned_data.get('password2')
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError('Les mots de passe ne correspondent pas.')
        return p2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password1'])
        if commit:
            user.save()
        return user


class UtilisateurChangeForm(forms.ModelForm):
    """Formulaire de modification : affiche le mot de passe hashé en lecture seule."""
    password = ReadOnlyPasswordHashField(
        label='Mot de passe',
        help_text=(
            'Les mots de passe ne sont pas stockés en clair. '
            'Utilisez l\'action <a href="../password/">Changer le mot de passe</a> pour le modifier.'
        )
    )

    class Meta:
        model = Utilisateur
        fields = ('email', 'nom', 'prenom', 'numero_telephone', 'role', 'password')


@admin.register(Utilisateur)
class UtilisateurAdmin(admin.ModelAdmin):
    form = UtilisateurChangeForm
    add_form = UtilisateurCreationForm
    list_display = ('email', 'nom', 'prenom', 'role')
    list_filter = ('role',)
    search_fields = ('email', 'nom', 'prenom')
    ordering = ('nom',)
    change_list_template = 'admin/utilisateur_change_list.html'

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'nom', 'prenom', 'numero_telephone', 'role', 'password1', 'password2'),
        }),
    )
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Informations personnelles', {'fields': ('nom', 'prenom', 'numero_telephone', 'role')}),
    )

    def get_form(self, request, obj=None, **kwargs):
        """Utilise le formulaire de création pour les nouveaux utilisateurs."""
        defaults = {}
        if obj is None:
            defaults['form'] = self.add_form
            defaults['fields'] = (
                'email', 'nom', 'prenom', 'numero_telephone', 'role', 'password1', 'password2'
            )
        defaults.update(kwargs)
        return super().get_form(request, obj, **defaults)

    def get_fieldsets(self, request, obj=None):
        """Retourne add_fieldsets lors de la création, fieldsets lors de la modification."""
        if obj is None:
            return self.add_fieldsets
        return super().get_fieldsets(request, obj)

    def save_model(self, request, obj, form, change):
        """S'assure que le mot de passe est bien hashé à la sauvegarde."""
        if not change:  # Création
            obj.set_password(form.cleaned_data.get('password1'))
        obj.save()

    def get_urls(self):
        urls = super().get_urls()
        my_urls = [
            path('import-csv/', self.admin_site.admin_view(self.import_csv_view), name='import-csv'),
        ]
        return my_urls + urls

    def import_csv_view(self, request):
        if request.method == 'POST':
            import_type = request.POST.get('import_type')
            csv_file = request.FILES.get('csv_file')
            
            if not csv_file or not csv_file.name.endswith('.csv'):
                messages.error(request, "Veuillez téléverser un fichier au format .csv valide.")
                return redirect('..')
                
            try:
                # Lecture et décodage (prise en charge du BOM UTF-8)
                csv_data = csv_file.read().decode('utf-8-sig')
                io_string = io.StringIO(csv_data)
                
                # Détection automatique du séparateur (virgule ou point-virgule pour Excel FR)
                first_line = io_string.readline()
                separator = ';' if ';' in first_line else ','
                io_string.seek(0)
                
                reader = csv.reader(io_string, delimiter=separator)
                
                # Ignorer la ligne d'en-tête
                header = next(reader)
                
                count = 0
                with transaction.atomic():
                    for row in reader:
                        if not row or len(row) == 0:
                            continue
                        
                        # Import des Étudiants
                        if import_type == 'etudiant':
                            if len(row) < 8:
                                raise ValueError(f"Ligne incorrecte (colonnes insuffisantes) : {row}")
                            nom, prenom, email, tel, pwd, matricule, filiere_nom, niveau = [val.strip() for val in row[:8]]
                            
                            if Utilisateur.objects.filter(email=email).exists():
                                continue
                                
                            filiere = None
                            if filiere_nom:
                                filiere, _ = Filiere.objects.get_or_create(nom=filiere_nom)
                                
                            user = Utilisateur.objects.create_user(
                                email=email,
                                password=pwd,
                                nom=nom,
                                prenom=prenom,
                                numero_telephone=tel,
                                role='etudiant'
                            )
                            Etudiant.objects.create(
                                id=user,
                                matricule=matricule,
                                id_filiere=filiere,
                                niveau=niveau
                            )
                            count += 1
                            
                        # Import des Enseignants
                        elif import_type == 'enseignant':
                            if len(row) < 8:
                                raise ValueError(f"Ligne incorrecte : {row}")
                            nom, prenom, email, tel, pwd, code, specialite, grade = [val.strip() for val in row[:8]]
                            
                            if Utilisateur.objects.filter(email=email).exists():
                                continue
                                
                            user = Utilisateur.objects.create_user(
                                email=email,
                                password=pwd,
                                nom=nom,
                                prenom=prenom,
                                numero_telephone=tel,
                                role='enseignant'
                            )
                            Enseignant.objects.create(
                                id=user,
                                code=code,
                                specialite=specialite,
                                grade=grade
                            )
                            count += 1
                            
                        # Import des Salles de classe
                        elif import_type == 'salle':
                            if len(row) < 5:
                                raise ValueError(f"Ligne incorrecte : {row}")
                            nom, lat, lng, effectif, rayon = [val.strip() for val in row[:5]]
                            
                            if SalleDeClasse.objects.filter(nom=nom).exists():
                                continue
                                
                            SalleDeClasse.objects.create(
                                nom=nom,
                                latitude=float(lat) if lat else None,
                                longitude=float(lng) if lng else None,
                                effectif=int(effectif) if effectif else None,
                                rayon_geofence=float(rayon) if rayon else None
                            )
                            count += 1
                            
                        # Import des Cours / Matières
                        elif import_type == 'cours':
                            if len(row) < 4:
                                raise ValueError(f"Ligne incorrecte : {row}")
                            row_vals = [val.strip() for val in row]
                            filiere_nom = row_vals[0]
                            cours_nom = row_vals[1]
                            credits = row_vals[2]
                            volume = row_vals[3]
                            niveau = row_vals[4] if len(row_vals) >= 5 else None
                            
                            filiere = None
                            if filiere_nom:
                                filiere, _ = Filiere.objects.get_or_create(nom=filiere_nom)
                                
                            if Cours.objects.filter(nom=cours_nom, id_filiere=filiere, niveau=niveau).exists():
                                continue
                                
                            Cours.objects.create(
                                id_filiere=filiere,
                                nom=cours_nom,
                                credits=int(credits) if credits else None,
                                volume_horaire=int(volume) if volume else None,
                                niveau=niveau
                            )
                            count += 1
                            
                        # Import des Séances de cours (Emploi du temps)
                        elif import_type == 'seance':
                            if len(row) < 6:
                                raise ValueError(f"Ligne incorrecte (colonnes insuffisantes) : {row}")
                            cours_nom, enseignant_code, salle_nom, date_str, heure_debut, heure_fin = [val.strip() for val in row[:6]]
                            
                            cours = Cours.objects.filter(nom=cours_nom).first()
                            if not cours:
                                raise ValueError(f"Cours introuvable : '{cours_nom}'")
                                
                            enseignant = Enseignant.objects.filter(code=enseignant_code).first()
                            if not enseignant:
                                raise ValueError(f"Enseignant introuvable : '{enseignant_code}'")
                                
                            salle = SalleDeClasse.objects.filter(nom=salle_nom).first()
                            if not salle:
                                raise ValueError(f"Salle introuvable : '{salle_nom}'")
                                
                            try:
                                date_val = datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
                            except ValueError:
                                raise ValueError(f"Format de date invalide (attendu YYYY-MM-DD) : '{date_str}'")
                                
                            SeanceCours.objects.create(
                                id_cours=cours,
                                id_enseignant=enseignant,
                                id_salle=salle,
                                date=date_val,
                                heure_debut_prevue=heure_debut if heure_debut else None,
                                heure_fin_prevue=heure_fin if heure_fin else None,
                                heure_debut_reelle=heure_debut if heure_debut else None,
                                statut='ouvert'
                            )
                            count += 1
                
                messages.success(request, f"Importation réussie : {count} lignes importées avec succès.")
                return redirect('..')
            except Exception as e:
                messages.error(request, f"Erreur lors de l'importation du fichier CSV : {e}")
                return redirect('..')
                
        # Affichage du formulaire d'importation (GET)
        context = self.admin_site.each_context(request)
        context['title'] = "Importation CSV"
        return render(request, 'admin/import_csv.html', context)

@admin.register(Etudiant)
class EtudiantAdmin(admin.ModelAdmin):
    list_display = ('matricule', 'get_nom_complet', 'id_filiere', 'niveau')
    search_fields = ('matricule', 'id__nom', 'id__prenom')
    list_filter = ('id_filiere', 'niveau')

    def get_nom_complet(self, obj):
        return f"{obj.id.prenom} {obj.id.nom}"
    get_nom_complet.short_description = "Nom complet"

@admin.register(Enseignant)
class EnseignantAdmin(admin.ModelAdmin):
    list_display = ('code', 'get_nom_complet', 'specialite', 'grade')
    search_fields = ('code', 'id__nom', 'id__prenom')
    list_filter = ('grade',)

    def get_nom_complet(self, obj):
        return f"{obj.id.prenom} {obj.id.nom}"
    get_nom_complet.short_description = "Nom complet"

@admin.register(SalleDeClasse)
class SalleDeClasseAdmin(admin.ModelAdmin):
    list_display = ('nom', 'latitude', 'longitude', 'effectif', 'rayon_geofence')
    search_fields = ('nom',)

@admin.register(Filiere)
class FiliereAdmin(admin.ModelAdmin):
    list_display = ('nom', 'responsable')
    search_fields = ('nom',)

@admin.register(Cours)
class CoursAdmin(admin.ModelAdmin):
    list_display = ('nom', 'id_filiere', 'niveau', 'credits', 'volume_horaire')
    search_fields = ('nom',)
    list_filter = ('id_filiere', 'niveau')

@admin.register(SeanceCours)
class SeanceCoursAdmin(admin.ModelAdmin):
    list_display = ('date', 'id_cours', 'id_salle', 'id_enseignant', 'statut')
    list_filter = ('statut', 'date')
    search_fields = ('id_cours__nom', 'id_enseignant__id__nom')

@admin.register(Presence)
class PresenceAdmin(admin.ModelAdmin):
    list_display = ('id_etudiant', 'id_seance_cours', 'heure_arrivee', 'heure_depart', 'statut', 'est_valide_par_prof')
    list_filter = ('statut', 'est_valide_par_prof', 'id_seance_cours__date')
    search_fields = ('id_etudiant__matricule', 'id_etudiant__id__nom')

@admin.register(Alerte)
class AlerteAdmin(admin.ModelAdmin):
    list_display = ('id_etudiant', 'type', 'message', 'date_envoi')
    list_filter = ('type', 'date_envoi')
    search_fields = ('id_etudiant__matricule', 'message')

@admin.register(Administrateur)
class AdministrateurAdmin(admin.ModelAdmin):
    list_display = ('get_nom_complet', 'service', 'niveau_acces', 'est_cloturee')
    search_fields = ('id__nom', 'id__prenom', 'service')

    def get_nom_complet(self, obj):
        return f"{obj.id.prenom} {obj.id.nom}"
    get_nom_complet.short_description = "Nom complet"
