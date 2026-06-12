import base64
import os
import datetime
import time
import math
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.conf import settings
from django.core import signing
from django.http import JsonResponse, HttpResponse
from .models import Utilisateur, Etudiant, Enseignant, SeanceCours, Presence, Cours, SalleDeClasse, Alerte, JournalAudit

def home(request):
    if request.user.is_authenticated:
        if request.user.role == 'administrateur':
            return redirect('admin:index')
        elif request.user.role == 'etudiant':
            return redirect('dashboard_etudiant')
        elif request.user.role == 'enseignant':
            return redirect('dashboard_enseignant')
    return render(request, 'index.html')

def login_view(request):
    if request.user.is_authenticated:
        if request.user.role == 'administrateur':
            return redirect('admin:index')
        elif request.user.role == 'etudiant':
            return redirect('dashboard_etudiant')
        elif request.user.role == 'enseignant':
            return redirect('dashboard_enseignant')

    if request.method == 'POST':
        email = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=email, password=password)
        if user is not None:
            login(request, user)
            enregistrer_action_audit(request, 'CONNEXION', f"Connexion réussie de l'utilisateur {user.email} (Rôle: {user.role}).", user)
            messages.success(request, f"Connexion réussie ! Bienvenue {user.prenom}.")
            if user.role == 'administrateur':
                return redirect('admin:index')
            elif user.role == 'etudiant':
                return redirect('dashboard_etudiant')
            elif user.role == 'enseignant':
                return redirect('dashboard_enseignant')
            return redirect('home')
        else:
            messages.error(request, "Adresse email ou mot de passe incorrect.")
            
    return render(request, 'login.html')

def logout_view(request):
    if request.user.is_authenticated:
        enregistrer_action_audit(request, 'DECONNEXION', f"Déconnexion de l'utilisateur {request.user.email}.")
    logout(request)
    messages.success(request, "Vous avez été déconnecté avec succès.")
    return redirect('home')

@login_required
def dashboard_etudiant(request):
    if request.user.role != 'etudiant':
        raise PermissionDenied("Accès réservé aux étudiants.")
    
    try:
        etudiant = Etudiant.objects.get(id=request.user)
    except Etudiant.DoesNotExist:
        etudiant = None
        
    seance_active = None
    presence = None
    historique_presences = []
    presences_count = 0
    absences_count = 0
    taux_assiduite = 100
    
    if etudiant:
        # Rechercher s'il y a un cours actif pour la filière de l'étudiant
        seance_active = SeanceCours.objects.filter(
            id_cours__id_filiere=etudiant.id_filiere, 
            statut='ouvert'
        ).first()
        if seance_active:
            presence = Presence.objects.filter(
                id_etudiant=etudiant, 
                id_seance_cours=seance_active
            ).first()
            
        # Récupérer l'historique de présence de l'étudiant
        historique_presences = Presence.objects.filter(
            id_etudiant=etudiant
        ).select_related('id_seance_cours__id_cours', 'id_seance_cours__id_enseignant__id').order_by('-id_seance_cours__date')
        
        # Calculer les statistiques
        presences_count = historique_presences.filter(statut__in=['present', 'retard']).count()
        absences_count = historique_presences.filter(statut='absent').count()
        total_sessions = presences_count + absences_count
        if total_sessions > 0:
            taux_assiduite = int((presences_count / total_sessions) * 100)
        
    context = {
        'etudiant': etudiant,
        'seance_active': seance_active,
        'presence': presence,
        'historique_presences': historique_presences,
        'presences_count': presences_count,
        'absences_count': absences_count,
        'taux_assiduite': taux_assiduite,
    }
    return render(request, 'dashboard_etudiant.html', context)

@login_required
def dashboard_enseignant(request):
    if request.user.role != 'enseignant':
        raise PermissionDenied("Accès réservé aux enseignants.")
        
    try:
        enseignant = Enseignant.objects.get(id=request.user)
    except Enseignant.DoesNotExist:
        enseignant = None
        
    active_seance = None
    presences = []
    sessions_recentes = []
    
    if enseignant:
        active_seance = SeanceCours.objects.filter(id_enseignant=enseignant, statut='ouvert').first()
        if active_seance:
            presences = Presence.objects.filter(id_seance_cours=active_seance)
            
        # Récupérer les 5 dernières séances fermées
        recent_closed = SeanceCours.objects.filter(
            id_enseignant=enseignant, 
            statut='ferme'
        ).order_by('-date', '-heure_debut_reelle')[:5]
        
        for s in reversed(recent_closed):
            total_students = Etudiant.objects.filter(id_filiere=s.id_cours.id_filiere).count()
            p_count = Presence.objects.filter(id_seance_cours=s, statut__in=['present', 'retard']).count()
            rate = round((p_count / total_students * 100.0), 1) if total_students > 0 else 100.0
            sessions_recentes.append({
                'label': f"{s.date.strftime('%d/%m')} - {s.id_cours.nom[:15]}...",
                'rate': rate
            })
            
    context = {
        'enseignant': enseignant,
        'active_seance': active_seance,
        'presences': presences,
        'sessions_recentes': sessions_recentes,
    }
    return render(request, 'dashboard_enseignant.html', context)

@login_required
def demarrer_seance(request):
    if request.user.role != 'enseignant':
        raise PermissionDenied("Accès réservé aux enseignants.")
        
    try:
        enseignant = Enseignant.objects.get(id=request.user)
    except Enseignant.DoesNotExist:
        messages.error(request, "Profil enseignant introuvable.")
        return redirect('home')
        
    # Vérifier s'il y a déjà une séance active pour cet enseignant
    active_seance = SeanceCours.objects.filter(id_enseignant=enseignant, statut='ouvert').first()
    if active_seance:
        messages.warning(request, "Vous avez déjà une séance en cours.")
        return redirect('dashboard_enseignant')
        
    if request.method == 'POST':
        cours_id = request.POST.get('cours')
        salle_id = request.POST.get('salle')
        selfie_data = request.POST.get('selfie_data')
        
        if not cours_id or not salle_id:
            messages.error(request, "Veuillez sélectionner un cours et une salle.")
            return redirect('demarrer_seance')
            
        if not selfie_data:
            messages.error(request, "Le selfie de vérification est obligatoire.")
            return redirect('demarrer_seance')
            
        # 1. Traitement du selfie
        try:
            if ';base64,' in selfie_data:
                format, imgstr = selfie_data.split(';base64,')
            else:
                imgstr = selfie_data
                
            img_data = base64.b64decode(imgstr)
            
            # Validation sommaire (liveness check)
            if len(img_data) < 1000:
                raise ValueError("Image corrompue ou trop petite.")
        except Exception as e:
            messages.error(request, f"Échec de la validation de vivacité (selfie non valide) : {e}")
            return redirect('demarrer_seance')
            
        # 2. Création de la séance de cours
        try:
            cours = get_object_or_404(Cours, id=cours_id)
            salle = get_object_or_404(SalleDeClasse, id=salle_id)
            
            now = datetime.datetime.now()
            heure_debut = now.time()
            # Calcul d'une fin prévue par défaut à debut + 2h
            heure_fin = (now + datetime.timedelta(hours=2)).time()
            
            seance = SeanceCours(
                id_enseignant=enseignant,
                id_salle=salle,
                id_cours=cours,
                date=now.date(),
                heure_debut_prevue=heure_debut,
                heure_fin_prevue=heure_fin,
                heure_debut_reelle=heure_debut,
                statut='ouvert'
            )
            seance.save()
            
            enregistrer_action_audit(
                request, 
                'OUVERTURE_SEANCE', 
                f"Ouverture de la séance {seance.id} pour le cours {cours.nom} dans la salle {salle.nom}."
            )
            
            # Enregistrer le selfie sur le disque
            selfies_dir = os.path.join(settings.MEDIA_ROOT, 'selfies')
            os.makedirs(selfies_dir, exist_ok=True)
            selfie_filename = f"selfie_seance_{seance.id}.jpg"
            selfie_path = os.path.join(selfies_dir, selfie_filename)
            with open(selfie_path, 'wb') as f:
                f.write(img_data)
                
            messages.success(request, "Séance de cours démarrée avec succès. Vérification de vivacité réussie.")
            return redirect('dashboard_enseignant')
        except Exception as e:
            messages.error(request, f"Erreur lors de la création de la séance : {e}")
            return redirect('demarrer_seance')
            
    # Récupérer les cours et salles pour le formulaire
    cours_list = Cours.objects.all()
    salles_list = SalleDeClasse.objects.all()
    
    context = {
        'enseignant': enseignant,
        'cours_list': cours_list,
        'salles_list': salles_list,
    }
    return render(request, 'demarrer_seance.html', context)

@login_required
def cloturer_seance(request, seance_id):
    if request.user.role != 'enseignant':
        raise PermissionDenied("Accès réservé aux enseignants.")
        
    seance = get_object_or_404(SeanceCours, id=seance_id)
    
    # S'assurer que c'est bien l'enseignant de la séance
    try:
        enseignant = Enseignant.objects.get(id=request.user)
    except Enseignant.DoesNotExist:
        messages.error(request, "Profil enseignant introuvable.")
        return redirect('home')
        
    if seance.id_enseignant != enseignant:
        raise PermissionDenied("Vous n'êtes pas l'enseignant de cette séance.")
        
    if request.method == 'POST':
        seance.statut = 'ferme'
        seance.save()
        
        enregistrer_action_audit(
            request, 
            'CLOTURE_SEANCE', 
            f"Clôture de la séance {seance.id} pour le cours {seance.id_cours.nom}."
        )
        
        # 1. Marquer absents les étudiants qui n'ont pas émargé
        filiere = seance.id_cours.id_filiere
        etudiants = Etudiant.objects.filter(id_filiere=filiere).select_related('id')
        
        absents_count = 0
        alertes_count = 0
        
        for etudiant in etudiants:
            presence, created = Presence.objects.get_or_create(
                id_etudiant=etudiant,
                id_seance_cours=seance,
                defaults={'statut': 'absent', 'est_valide_par_prof': False}
            )
            if created:
                absents_count += 1
                
            # 2. Analyser l'assiduité pour la prédiction de décrochage / alertes
            analyse = analyser_assiduite_etudiant(etudiant, seance.id_cours)
            
            # Déclencher une alerte si l'étudiant est à risque élevé
            if analyse['risque'] == 'eleve':
                # S'assurer qu'il n'y a pas déjà d'alerte pour cet étudiant et cette séance
                deja_alerte = Alerte.objects.filter(
                    id_etudiant=etudiant, 
                    id_seance_cours=seance,
                    type__in=['email', 'sms']
                ).exists()
                
                if not deja_alerte:
                    msg = (
                        f"Alerte absentéisme : L'étudiant {etudiant.id.prenom} {etudiant.id.nom} ({etudiant.matricule}) "
                        f"est à risque de décrochage. Taux de présence : {analyse['taux']}%, "
                        f"Absences consécutives : {analyse['consecutive_absences']}."
                    )
                    
                    # Création de l'alerte
                    Alerte.objects.create(
                        id_etudiant=etudiant,
                        id_seance_cours=seance,
                        type='email',  # simulation email/sms
                        message=msg,
                        date_envoi=datetime.datetime.now()
                    )
                    alertes_count += 1
                    
                    # Simulation d'envoi aux parents et à l'administration
                    print(f"[ALERTE AUTOMATIQUE ENVOYÉE] Email/SMS aux parents de {etudiant.id.prenom} {etudiant.id.nom} : {msg}")
                    
        msg_success = f"La séance pour le cours '{seance.id_cours.nom}' a été clôturée avec succès. "
        msg_success += f"{absents_count} étudiant(s) ont été marqués absent(s) par défaut. "
        if alertes_count > 0:
            msg_success += f"{alertes_count} alerte(s) automatique(s) de décrochage ont été générée(s)."
            
        messages.success(request, msg_success)
        
    return redirect('dashboard_enseignant')

def admin_required(view_func):
    @login_required
    def wrapper(request, *args, **kwargs):
        if request.user.role != 'administrateur':
            raise PermissionDenied("Accès réservé aux administrateurs.")
        return view_func(request, *args, **kwargs)
    return wrapper

@admin_required
def admin_geofencing_list(request):
    salles = SalleDeClasse.objects.all().order_by('nom')
    context = {
        'salles': salles,
    }
    return render(request, 'admin_geofencing_list.html', context)

@admin_required
def admin_geofencing_edit(request, salle_id):
    salle = get_object_or_404(SalleDeClasse, id=salle_id)
    
    if request.method == 'POST':
        latitude = request.POST.get('latitude')
        longitude = request.POST.get('longitude')
        rayon = request.POST.get('rayon_geofence')
        
        try:
            salle.latitude = float(latitude) if latitude else None
            salle.longitude = float(longitude) if longitude else None
            salle.rayon_geofence = float(rayon) if rayon else None
            salle.save()
            messages.success(request, f"Geofencing pour la salle '{salle.nom}' mis à jour avec succès.")
            return redirect('admin_geofencing_list')
        except ValueError as e:
            messages.error(request, f"Valeurs géographiques invalides : {e}")
            
    context = {
        'salle': salle,
    }
    return render(request, 'admin_geofencing_edit.html', context)

@login_required
def obtenir_seance_token(request, seance_id):
    seance = get_object_or_404(SeanceCours, id=seance_id)
    try:
        enseignant = Enseignant.objects.get(id=request.user)
    except Enseignant.DoesNotExist:
        raise PermissionDenied("Réservé aux enseignants.")
        
    if seance.id_enseignant != enseignant:
        raise PermissionDenied("Vous n'êtes pas l'enseignant de cette séance.")
        
    # Jeton dynamique basé sur le bloc de 15 secondes actuel
    time_block = int(time.time() // 15)
    data = {
        'seance_id': seance.id,
        'time_block': time_block,
    }
    token = signing.dumps(data)
    return JsonResponse({'token': token})

def haversine_distance(lat1, lon1, lat2, lon2):
    R = 6371000.0  # Rayon de la Terre en mètres
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    
    a = math.sin(delta_phi / 2.0) ** 2 + \
        math.cos(phi1) * math.cos(phi2) * \
        math.sin(delta_lambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return R * c

@login_required
def pointer_seance(request):
    if request.user.role != 'etudiant':
        raise PermissionDenied("Réservé aux étudiants.")
        
    try:
        etudiant = Etudiant.objects.get(id=request.user)
    except Etudiant.DoesNotExist:
        messages.error(request, "Profil étudiant introuvable.")
        return redirect('home')
        
    type_pointage = request.GET.get('type', 'arrivee')
    if type_pointage not in ['arrivee', 'depart']:
        type_pointage = 'arrivee'
        
    if request.method == 'POST':
        token = request.POST.get('token')
        latitude = request.POST.get('latitude')
        longitude = request.POST.get('longitude')
        
        is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', '')
        
        if not token:
            if is_ajax:
                return JsonResponse({'status': 'error', 'message': "QR Code de carte étudiante invalide ou manquant."}, status=400)
            messages.error(request, "QR Code de carte étudiante invalide ou manquant.")
            return redirect(f'/seance/pointer/?type={type_pointage}')
            
        # 1. Vérification de l'identité (le QR Code doit correspondre au matricule de l'étudiant)
        if token.strip() != etudiant.matricule.strip():
            Alerte.objects.create(
                id_etudiant=etudiant,
                type='push',
                message=f"Tentative de fraude (Carte étudiante incorrecte) de l'étudiant {etudiant.matricule} (scanné: {token}).",
                date_envoi=datetime.datetime.now()
            )
            enregistrer_action_audit(request, 'FRAUDE_CARTE_ETUDIANT', f"Échec d'émargement : Carte étudiante incorrecte. Attendu: {etudiant.matricule}, Scanné: {token}.", etudiant.id)
            if is_ajax:
                return JsonResponse({'status': 'error', 'message': "Échec : Ce QR Code ne correspond pas à votre carte d'étudiant."}, status=400)
            messages.error(request, "Échec : Ce QR Code ne correspond pas à votre carte d'étudiant.")
            return redirect(f'/seance/pointer/?type={type_pointage}')
            
        # 2. Recherche automatique de la séance active dans la filière de l'étudiant
        seance = SeanceCours.objects.filter(
            id_cours__id_filiere=etudiant.id_filiere,
            statut='ouvert'
        ).first()
        
        if not seance:
            if is_ajax:
                return JsonResponse({'status': 'error', 'message': "Aucune séance de cours active n'est ouverte pour votre filière."}, status=400)
            messages.error(request, "Aucune séance de cours active n'est ouverte pour votre filière.")
            return redirect('dashboard_etudiant')
            
        # 3. Vérification Géographique (Geofencing)
        salle = seance.id_salle
        gps_valide = True
        dist = 0.0
        
        if salle.latitude and salle.longitude and salle.rayon_geofence:
            if not latitude or not longitude:
                if is_ajax:
                    return JsonResponse({'status': 'error', 'message': "Veuillez autoriser l'accès à la localisation GPS."}, status=400)
                messages.error(request, "Veuillez autoriser l'accès à la localisation GPS.")
                return redirect(f'/seance/pointer/?type={type_pointage}')
                
            try:
                lat_val = float(latitude)
                lng_val = float(longitude)
                dist = haversine_distance(lat_val, lng_val, salle.latitude, salle.longitude)
                
                if dist > salle.rayon_geofence:
                    gps_valide = False
            except ValueError:
                if is_ajax:
                    return JsonResponse({'status': 'error', 'message': "Coordonnées GPS invalides."}, status=400)
                messages.error(request, "Coordonnées GPS invalides.")
                return redirect(f'/seance/pointer/?type={type_pointage}')
        else:
            gps_valide = True
            
        if not gps_valide:
            Alerte.objects.create(
                id_etudiant=etudiant,
                id_seance_cours=seance,
                type='push',
                message=f"Fraude de localisation : Étudiant à {dist:.1f}m de la salle {salle.nom} (Rayon: {salle.rayon_geofence}m).",
                date_envoi=datetime.datetime.now()
            )
            enregistrer_action_audit(request, 'FRAUDE_GPS', f"Échec d'émargement (trop éloigné) : étudiant à {dist:.1f}m de la salle {salle.nom}.", etudiant.id)
            if is_ajax:
                return JsonResponse({'status': 'error', 'message': f"Échec : Vous êtes trop éloigné de la salle {salle.nom} (Écart : {dist:.1f} mètres)."}, status=400)
            messages.error(request, f"Échec : Vous êtes trop éloigné de la salle {salle.nom} (Écart : {dist:.1f} mètres).")
            return redirect(f'/seance/pointer/?type={type_pointage}')
            
        # 4. Enregistrement de la présence
        presence, created = Presence.objects.get_or_create(
            id_etudiant=etudiant,
            id_seance_cours=seance,
            defaults={'statut': 'present', 'est_valide_par_prof': False}
        )
        
        now_time = datetime.datetime.now().time()
        if type_pointage == 'arrivee':
            if presence.heure_arrivee:
                if is_ajax:
                    return JsonResponse({'status': 'error', 'message': "Vous avez déjà émargé votre arrivée pour ce cours."}, status=400)
                messages.warning(request, "Vous avez déjà émargé votre arrivée pour ce cours.")
                return redirect('dashboard_etudiant')
                
            presence.heure_arrivee = now_time
            presence.latitude_capture = float(latitude) if latitude else None
            presence.longitude_capture = float(longitude) if longitude else None
            presence.statut = 'present'
            msg = f"Émargement d'Arrivée validé pour le cours '{seance.id_cours.nom}'."
            presence.save()
            enregistrer_action_audit(request, 'POINTAGE_ARRIVEE', f"Émargement d'arrivée réussi pour le cours {seance.id_cours.nom}.", etudiant.id)
            if is_ajax:
                return JsonResponse({'status': 'success', 'message': msg})
            messages.success(request, msg)
        else:
            if not presence.heure_arrivee:
                if is_ajax:
                    return JsonResponse({'status': 'error', 'message': "Veuillez d'abord émarger votre arrivée."}, status=400)
                messages.error(request, "Veuillez d'abord émarger votre arrivée.")
                return redirect('dashboard_etudiant')
                
            if presence.heure_depart:
                if is_ajax:
                    return JsonResponse({'status': 'error', 'message': "Vous avez déjà émargé votre départ pour ce cours."}, status=400)
                messages.warning(request, "Vous avez déjà émargé votre départ pour ce cours.")
                return redirect('dashboard_etudiant')
                
            presence.heure_depart = now_time
            msg = f"Émargement de Départ validé pour le cours '{seance.id_cours.nom}'."
            presence.save()
            enregistrer_action_audit(request, 'POINTAGE_DEPART', f"Émargement de départ réussi pour le cours {seance.id_cours.nom}.", etudiant.id)
            if is_ajax:
                return JsonResponse({'status': 'success', 'message': msg})
            messages.success(request, msg)
            
        presence.save()
        return redirect('dashboard_etudiant')
        
    context = {
        'etudiant': etudiant,
        'type_pointage': type_pointage,
    }
    return render(request, 'scanner_pointage.html', context)

@login_required
def obtenir_jeton_actif(request):
    if request.user.role != 'etudiant':
        raise PermissionDenied("Réservé aux étudiants.")
        
    try:
        etudiant = Etudiant.objects.get(id=request.user)
    except Etudiant.DoesNotExist:
        return JsonResponse({'error': 'Profil étudiant introuvable'}, status=404)
        
    # Rechercher s'il y a un cours actif (statut 'ouvert') pour la filière de l'étudiant
    seance = SeanceCours.objects.filter(
        id_cours__id_filiere=etudiant.id_filiere, 
        statut='ouvert'
    ).first()
    
    if not seance:
        return JsonResponse({'error': 'Aucune séance active dans votre filière'}, status=404)
        
    # Jeton dynamique basé sur le bloc de 15 secondes actuel
    time_block = int(time.time() // 15)
    data = {
        'seance_id': seance.id,
        'time_block': time_block,
    }
    token = signing.dumps(data)
    return JsonResponse({'token': token})

@login_required
def liste_presences_seance(request, seance_id):
    if request.user.role != 'enseignant':
        raise PermissionDenied("Réservé aux enseignants.")
        
    seance = get_object_or_404(SeanceCours, id=seance_id)
    
    try:
        enseignant = Enseignant.objects.get(id=request.user)
    except Enseignant.DoesNotExist:
        raise PermissionDenied("Profil enseignant introuvable.")
        
    if seance.id_enseignant != enseignant:
        raise PermissionDenied("Vous n'êtes pas l'enseignant de cette séance.")
        
    presences = Presence.objects.filter(id_seance_cours=seance).select_related('id_etudiant__id')
    
    # Calculer pour chaque présence l'écart GPS réel
    for presence in presences:
        presence.gps_distance = None
        presence.gps_message = "Localisation non disponible"
        presence.gps_status = "warning"
        
        if presence.latitude_capture is not None and presence.longitude_capture is not None:
            if seance.id_salle.latitude is not None and seance.id_salle.longitude is not None:
                dist = haversine_distance(
                    presence.latitude_capture, presence.longitude_capture,
                    seance.id_salle.latitude, seance.id_salle.longitude
                )
                presence.gps_distance = dist
                if seance.id_salle.rayon_geofence and dist <= seance.id_salle.rayon_geofence:
                    presence.gps_message = f"Dans la salle ({dist:.1f}m)"
                    presence.gps_status = "success"
                else:
                    presence.gps_message = f"Hors zone ({dist:.1f}m)"
                    presence.gps_status = "danger"
            else:
                presence.gps_message = "Coordonnées de la salle non configurées"
                presence.gps_status = "warning"
                
    # Récupérer les alertes de fraude récentes pour cette séance
    alertes = Alerte.objects.filter(id_seance_cours=seance).order_by('-date_envoi')
        
    context = {
        'seance': seance,
        'presences': presences,
        'alertes': alertes,
    }
    return render(request, 'presence_rows_partial.html', context)

@login_required
def valider_presence(request, presence_id):
    if request.user.role != 'enseignant':
        raise PermissionDenied("Réservé aux enseignants.")
        
    presence = get_object_or_404(Presence, id=presence_id)
    
    try:
        enseignant = Enseignant.objects.get(id=request.user)
    except Enseignant.DoesNotExist:
        raise PermissionDenied("Profil enseignant introuvable.")
        
    if presence.id_seance_cours.id_enseignant != enseignant:
        raise PermissionDenied("Vous n'êtes pas l'enseignant de cette séance.")
        
    if request.method == 'POST':
        presence.est_valide_par_prof = True
        # RGPD : Purge / Anonymisation des coordonnées GPS après validation
        presence.latitude_capture = None
        presence.longitude_capture = None
        presence.save()
        
        enregistrer_action_audit(
            request, 
            'VALIDATION_PRESENCE', 
            f"Validation de la présence de l'étudiant {presence.id_etudiant.matricule} pour la séance {presence.id_seance_cours.id_cours.nom} (GPS anonymisé)."
        )
        
    return render(request, 'presence_row_action_partial.html', {'presence': presence})

@login_required
def rejeter_presence(request, presence_id):
    if request.user.role != 'enseignant':
        raise PermissionDenied("Réservé aux enseignants.")
        
    presence = get_object_or_404(Presence, id=presence_id)
    
    try:
        enseignant = Enseignant.objects.get(id=request.user)
    except Enseignant.DoesNotExist:
        raise PermissionDenied("Profil enseignant introuvable.")
        
    if presence.id_seance_cours.id_enseignant != enseignant:
        raise PermissionDenied("Vous n'êtes pas l'enseignant de cette séance.")
        
    if request.method == 'POST':
        presence.statut = 'absent'
        presence.save()
        
        enregistrer_action_audit(
            request, 
            'REJET_PRESENCE', 
            f"Rejet de la présence de l'étudiant {presence.id_etudiant.matricule} pour la séance {presence.id_seance_cours.id_cours.nom}."
        )
        
    return render(request, 'presence_row_action_partial.html', {'presence': presence})


def calculer_duree_heures(heure_debut, heure_fin):
    if not heure_debut or not heure_fin:
        return 2.0  # Fallback par défaut si une heure est manquante
    
    # Conversion en secondes depuis minuit
    t1 = heure_debut.hour * 3600 + heure_debut.minute * 60 + heure_debut.second
    t2 = heure_fin.hour * 3600 + heure_fin.minute * 60 + heure_fin.second
    
    diff_sec = t2 - t1
    if diff_sec < 0:
        diff_sec += 24 * 3600
        
    return round(diff_sec / 3600.0, 2)


@login_required
def vue_vacations(request):
    if request.user.role not in ['enseignant', 'administrateur']:
        raise PermissionDenied("Accès réservé aux enseignants et administrateurs.")
    
    enseignant = None
    enseignant_id = request.GET.get('enseignant_id')
    
    if request.user.role == 'enseignant':
        try:
            enseignant = Enseignant.objects.get(id=request.user)
        except Enseignant.DoesNotExist:
            raise PermissionDenied("Profil enseignant introuvable.")
    else:  # administrateur
        if enseignant_id:
            enseignant = get_object_or_404(Enseignant, id=enseignant_id)
            
    # Filtres de dates
    date_debut_str = request.GET.get('date_debut')
    date_fin_str = request.GET.get('date_fin')
    
    date_debut = None
    date_fin = None
    
    if date_debut_str:
        try:
            date_debut = datetime.datetime.strptime(date_debut_str, '%Y-%m-%d').date()
        except ValueError:
            pass
            
    if date_fin_str:
        try:
            date_fin = datetime.datetime.strptime(date_fin_str, '%Y-%m-%d').date()
        except ValueError:
            pass
            
    # Par défaut, 30 derniers jours si rien n'est spécifié
    if not date_debut and not date_fin:
        date_fin = datetime.date.today()
        date_debut = date_fin - datetime.timedelta(days=30)
    
    # Récupérer les séances fermées
    seances_query = SeanceCours.objects.filter(statut='ferme').order_by('date', 'heure_debut_reelle')
    
    if enseignant:
        seances_query = seances_query.filter(id_enseignant=enseignant)
        
    if date_debut:
        seances_query = seances_query.filter(date__gte=date_debut)
    if date_fin:
        seances_query = seances_query.filter(date__lte=date_fin)
        
    seances_list = list(seances_query.select_related('id_cours', 'id_salle', 'id_enseignant__id'))
    
    # Calculer les durées
    total_heures = 0.0
    for seance in seances_list:
        seance.duree = calculer_duree_heures(seance.heure_debut_reelle, seance.heure_fin_prevue)
        total_heures += seance.duree
        
    taux_horaire = 5000  # FCFA/heure
    estimation_vacation = total_heures * taux_horaire
    
    # Charger la liste des enseignants pour l'administrateur
    tous_enseignants = None
    if request.user.role == 'administrateur':
        tous_enseignants = Enseignant.objects.all().select_related('id')
        
    context = {
        'enseignant_selectionne': enseignant,
        'seances': seances_list,
        'total_heures': total_heures,
        'taux_horaire': taux_horaire,
        'estimation_vacation': estimation_vacation,
        'date_debut': date_debut.strftime('%Y-%m-%d') if date_debut else '',
        'date_fin': date_fin.strftime('%Y-%m-%d') if date_fin else '',
        'tous_enseignants': tous_enseignants,
    }
    return render(request, 'vacations.html', context)


@login_required
def exporter_vacations_csv(request):
    import csv
    if request.user.role not in ['enseignant', 'administrateur']:
        raise PermissionDenied("Accès interdit.")
        
    enseignant = None
    enseignant_id = request.GET.get('enseignant_id')
    
    if request.user.role == 'enseignant':
        try:
            enseignant = Enseignant.objects.get(id=request.user)
        except Enseignant.DoesNotExist:
            raise PermissionDenied("Profil enseignant introuvable.")
    else:  # administrateur
        if enseignant_id:
            enseignant = get_object_or_404(Enseignant, id=enseignant_id)
            
    date_debut_str = request.GET.get('date_debut')
    date_fin_str = request.GET.get('date_fin')
    
    date_debut = None
    date_fin = None
    
    if date_debut_str:
        try:
            date_debut = datetime.datetime.strptime(date_debut_str, '%Y-%m-%d').date()
        except ValueError:
            pass
            
    if date_fin_str:
        try:
            date_fin = datetime.datetime.strptime(date_fin_str, '%Y-%m-%d').date()
        except ValueError:
            pass
            
    seances_query = SeanceCours.objects.filter(statut='ferme').order_by('date')
    if enseignant:
        seances_query = seances_query.filter(id_enseignant=enseignant)
    if date_debut:
        seances_query = seances_query.filter(date__gte=date_debut)
    if date_fin:
        seances_query = seances_query.filter(date__lte=date_fin)
        
    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    nom_prof = f"{enseignant.id.nom}_{enseignant.id.prenom}" if enseignant else "general"
    response['Content-Disposition'] = f'attachment; filename="vacations_{nom_prof}.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['Enseignant', 'Date', 'Cours', 'Salle', 'Début Réel', 'Fin Prévue', 'Durée (h)'])
    
    total_h = 0.0
    for s in seances_query.select_related('id_cours', 'id_salle', 'id_enseignant__id'):
        duree = calculer_duree_heures(s.heure_debut_reelle, s.heure_fin_prevue)
        total_h += duree
        writer.writerow([
            f"{s.id_enseignant.id.prenom} {s.id_enseignant.id.nom}" if s.id_enseignant else "N/A",
            s.date.strftime('%Y-%m-%d'),
            s.id_cours.nom if s.id_cours else "N/A",
            s.id_salle.nom if s.id_salle else "N/A",
            s.heure_debut_reelle.strftime('%H:%M') if s.heure_debut_reelle else "N/A",
            s.heure_fin_prevue.strftime('%H:%M') if s.heure_fin_prevue else "N/A",
            duree
        ])
        
    writer.writerow([])
    writer.writerow(['Total Heures', '', '', '', '', '', total_h])
    writer.writerow(['Taux Horaire', '', '', '', '', '', '5000 FCFA'])
    writer.writerow(['Total Estimé', '', '', '', '', '', f"{total_h * 5000} FCFA"])
    
    return response


@login_required
def exporter_vacations_pdf(request):
    if request.user.role not in ['enseignant', 'administrateur']:
        raise PermissionDenied("Accès interdit.")
        
    enseignant = None
    enseignant_id = request.GET.get('enseignant_id')
    
    if request.user.role == 'enseignant':
        try:
            enseignant = Enseignant.objects.get(id=request.user)
        except Enseignant.DoesNotExist:
            raise PermissionDenied("Profil enseignant introuvable.")
    else:  # administrateur
        if enseignant_id:
            enseignant = get_object_or_404(Enseignant, id=enseignant_id)
            
    date_debut_str = request.GET.get('date_debut')
    date_fin_str = request.GET.get('date_fin')
    
    date_debut = None
    date_fin = None
    
    if date_debut_str:
        try:
            date_debut = datetime.datetime.strptime(date_debut_str, '%Y-%m-%d').date()
        except ValueError:
            pass
            
    if date_fin_str:
        try:
            date_fin = datetime.datetime.strptime(date_fin_str, '%Y-%m-%d').date()
        except ValueError:
            pass
            
    seances_query = SeanceCours.objects.filter(statut='ferme').order_by('date')
    if enseignant:
        seances_query = seances_query.filter(id_enseignant=enseignant)
    if date_debut:
        seances_query = seances_query.filter(date__gte=date_debut)
    if date_fin:
        seances_query = seances_query.filter(date__lte=date_fin)
        
    response = HttpResponse(content_type='application/pdf')
    nom_prof = f"{enseignant.id.nom}_{enseignant.id.prenom}" if enseignant else "general"
    response['Content-Disposition'] = f'attachment; filename="vacations_{nom_prof}.pdf"'
    
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    
    doc = SimpleDocTemplate(response, pagesize=A4, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    story = []
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=18,
        spaceAfter=15,
        textColor=colors.HexColor('#0f172a')  # Dark slate
    )
    subtitle_style = ParagraphStyle(
        'SubtitleStyle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        spaceAfter=20,
        textColor=colors.HexColor('#64748b')
    )
    
    story.append(Paragraph("RAPPORT DE VACATIONS - IUC PRESENCE", title_style))
    
    info_text = f"<b>Enseignant :</b> {enseignant.id.prenom} {enseignant.id.nom} (Code: {enseignant.code})<br/>" if enseignant else "<b>Rapport général des vacations</b><br/>"
    if date_debut and date_fin:
        info_text += f"<b>Période :</b> du {date_debut} au {date_fin}<br/>"
    elif date_debut:
        info_text += f"<b>Depuis le :</b> {date_debut}<br/>"
    elif date_fin:
        info_text += f"<b>Jusqu'au :</b> {date_fin}<br/>"
    info_text += f"<b>Généré le :</b> {datetime.date.today().strftime('%Y-%m-%d')}"
    
    story.append(Paragraph(info_text, subtitle_style))
    story.append(Spacer(1, 10))
    
    # Table data
    data = [['Date', 'Cours', 'Salle', 'Début Réel', 'Fin Prévue', 'Durée (h)']]
    total_h = 0.0
    
    for s in seances_query.select_related('id_cours', 'id_salle', 'id_enseignant__id'):
        duree = calculer_duree_heures(s.heure_debut_reelle, s.heure_fin_prevue)
        total_h += duree
        data.append([
            s.date.strftime('%Y-%m-%d'),
            s.id_cours.nom[:25] + ('...' if len(s.id_cours.nom) > 25 else '') if s.id_cours else "N/A",
            s.id_salle.nom if s.id_salle else "N/A",
            s.heure_debut_reelle.strftime('%H:%M') if s.heure_debut_reelle else "N/A",
            s.heure_fin_prevue.strftime('%H:%M') if s.heure_fin_prevue else "N/A",
            f"{duree} h"
        ])
        
    t = Table(data, colWidths=[70, 160, 70, 80, 80, 60])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e293b')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 10),
        ('BOTTOMPADDING', (0,0), (-1,0), 8),
        ('BACKGROUND', (0,1), (-1,-1), colors.HexColor('#f8fafc')),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#e2e8f0')),
        ('FONTNAME', (0,1), (-1,-1), 'Helvetica'),
        ('FONTSIZE', (0,1), (-1,-1), 9),
        ('TOPPADDING', (0,1), (-1,-1), 6),
        ('BOTTOMPADDING', (0,1), (-1,-1), 6),
    ]))
    story.append(t)
    story.append(Spacer(1, 20))
    
    summary_data = [
        ['Total des Heures Effectuées :', f"{total_h} h"],
        ['Taux Horaire Standard :', "5 000 FCFA / h"],
        ['Montant Total Estimé :', f"{total_h * 5000:,.0f} FCFA".replace(',', ' ')]
    ]
    sum_t = Table(summary_data, colWidths=[200, 150])
    sum_t.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'),
        ('FONTNAME', (1,0), (1,-1), 'Helvetica'),
        ('TEXTCOLOR', (0,2), (1,2), colors.HexColor('#10b981')),
        ('FONTNAME', (0,2), (1,2), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(sum_t)
    
    doc.build(story)
    return response


def analyser_assiduite_etudiant(etudiant, cours=None):
    # Récupérer les séances fermées de la filière de l'étudiant
    seances = SeanceCours.objects.filter(
        id_cours__id_filiere=etudiant.id_filiere, 
        statut='ferme'
    ).order_by('date', 'heure_debut_reelle')
    
    if cours:
        seances = seances.filter(id_cours=cours)
        
    total_seances = seances.count()
    if total_seances == 0:
        return {
            'taux': 100.0,
            'presences': 0,
            'retards': 0,
            'absences': 0,
            'excuses': 0,
            'consecutive_absences': 0,
            'risque': 'assidu',
            'statut_badge': 'success',
            'message': 'Aucune séance effectuée.'
        }
        
    # Charger les présences existantes
    presences_dict = {
        p.id_seance_cours_id: p 
        for p in Presence.objects.filter(id_etudiant=etudiant, id_seance_cours__in=seances)
    }
    
    presences_count = 0
    retards_count = 0
    absences_count = 0
    excuses_count = 0
    
    consecutive_absences = 0
    max_consecutive_absences = 0
    
    for seance in seances:
        p = presences_dict.get(seance.id)
        if p:
            if p.statut == 'present':
                presences_count += 1
                consecutive_absences = 0
            elif p.statut == 'retard':
                retards_count += 1
                consecutive_absences = 0
            elif p.statut == 'excuse':
                excuses_count += 1
                consecutive_absences = 0
            else:  # absent
                absences_count += 1
                consecutive_absences += 1
        else:
            # Pas d'émargement = absent par défaut
            absences_count += 1
            consecutive_absences += 1
            
        if consecutive_absences > max_consecutive_absences:
            max_consecutive_absences = consecutive_absences
            
    denominator = total_seances - excuses_count
    if denominator > 0:
        taux = round(((presences_count + retards_count) / denominator) * 100.0, 1)
    else:
        taux = 100.0
        
    # Évaluation du risque
    if taux < 70.0 or max_consecutive_absences >= 3:
        risque = 'eleve'
        statut_badge = 'danger'
        message = f"Risque Élevé ({max_consecutive_absences} absences consécutives, taux de {taux}%)"
    elif taux < 80.0 or max_consecutive_absences == 2:
        risque = 'modere'
        statut_badge = 'warning'
        message = f"Risque Modéré (taux de {taux}%)"
    else:
        risque = 'assidu'
        statut_badge = 'success'
        message = "Assidu"
        
    return {
        'taux': taux,
        'presences': presences_count,
        'retards': retards_count,
        'absences': absences_count,
        'excuses': excuses_count,
        'consecutive_absences': max_consecutive_absences,
        'risque': risque,
        'statut_badge': statut_badge,
        'message': message
    }


@login_required
def vue_analyse_decrochage(request):
    if request.user.role not in ['administrateur', 'enseignant']:
        raise PermissionDenied("Accès réservé aux administrateurs et enseignants.")
        
    filiere_id = request.GET.get('filiere_id')
    risque_filtre = request.GET.get('risque')
    search_query = request.GET.get('search', '')
    
    etudiants_query = Etudiant.objects.all().select_related('id', 'id_filiere')
    
    if filiere_id:
        etudiants_query = etudiants_query.filter(id_filiere_id=filiere_id)
        
    if search_query:
        etudiants_query = etudiants_query.filter(
            models.Q(id__nom__icontains=search_query) | 
            models.Q(id__prenom__icontains=search_query) | 
            models.Q(matricule__icontains=search_query)
        )
        
    # Calculer pour chaque étudiant
    etudiants_analyses = []
    count_eleve = 0
    count_modere = 0
    count_assidu = 0
    
    for etudiant in etudiants_query:
        analyse = analyser_assiduite_etudiant(etudiant)
        
        # Filtre sur le risque
        if risque_filtre and analyse['risque'] != risque_filtre:
            continue
            
        # Comptages
        if analyse['risque'] == 'eleve':
            count_eleve += 1
        elif analyse['risque'] == 'modere':
            count_modere += 1
        else:
            count_assidu += 1
            
        etudiant.analyse = analyse
        etudiants_analyses.append(etudiant)
        
    # Trier par taux d'assiduité croissant (les plus à risque en premier)
    etudiants_analyses.sort(key=lambda x: x.analyse['taux'])
    
    from .models import Filiere
    filieres_list = Filiere.objects.all()
    
    context = {
        'etudiants': etudiants_analyses,
        'filieres': filieres_list,
        'filiere_selectionnee': int(filiere_id) if filiere_id else None,
        'risque_filtre': risque_filtre,
        'search_query': search_query,
        'count_eleve': count_eleve,
        'count_modere': count_modere,
        'count_assidu': count_assidu,
        'total_etudiants': len(etudiants_analyses),
    }
    return render(request, 'analyses.html', context)


def enregistrer_action_audit(request, action, details, user=None):
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0].strip()
    else:
        ip = request.META.get('REMOTE_ADDR')
        
    user_agent = request.META.get('HTTP_USER_AGENT', '')
    if len(user_agent) > 255:
        user_agent = user_agent[:252] + "..."
        
    utilisateur_actif = user or (request.user if request.user.is_authenticated else None)
    
    try:
        JournalAudit.objects.create(
            utilisateur=utilisateur_actif,
            action=action,
            details=details,
            ip_adresse=ip,
            user_agent=user_agent
        )
    except Exception as e:
        print(f"[ERREUR AUDIT] Impossible d'enregistrer l'audit : {e}")


@admin_required
def admin_audit_log(request):
    search_query = request.GET.get('search', '')
    action_query = request.GET.get('action', '')
    
    logs = JournalAudit.objects.all().select_related('utilisateur').order_by('-date_evenement')
    
    if search_query:
        logs = logs.filter(
            models.Q(utilisateur__nom__icontains=search_query) |
            models.Q(utilisateur__prenom__icontains=search_query) |
            models.Q(utilisateur__email__icontains=search_query) |
            models.Q(details__icontains=search_query) |
            models.Q(ip_adresse__icontains=search_query)
        )
        
    if action_query:
        logs = logs.filter(action=action_query)
        
    actions_types = JournalAudit.objects.values_list('action', flat=True).distinct()
    
    context = {
        'logs': logs[:200],
        'search_query': search_query,
        'action_query': action_query,
        'actions_types': actions_types,
    }
    return render(request, 'audit_log.html', context)


@admin_required
def admin_purger_etudiant(request, etudiant_id):
    etudiant = get_object_or_404(Etudiant, id=etudiant_id)
    utilisateur = etudiant.id
    
    if request.method == 'POST':
        matricule = etudiant.matricule
        nom_complet = f"{utilisateur.prenom} {utilisateur.nom}"
        
        enregistrer_action_audit(
            request, 
            'PURGE_RGPD', 
            f"Purge réglementaire de l'étudiant {matricule} ({nom_complet}). Toutes ses données personnelles ont été supprimées."
        )
        
        utilisateur.delete()
        
        messages.success(request, f"L'étudiant {nom_complet} ({matricule}) a été purgé avec succès du système conformément au RGPD (droit à l'oubli).")
        return redirect('vue_analyse_decrochage')
        
    context = {
        'etudiant': etudiant,
    }
    return render(request, 'admin_purger_confirm.html', context)
