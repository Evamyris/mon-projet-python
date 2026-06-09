from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.db import transaction
from .models import Utilisateur, Etudiant, Enseignant, Administrateur, Filiere


class UtilisateurSerializer(serializers.ModelSerializer):
    class Meta:
        model = Utilisateur
        fields = ('id', 'nom', 'prenom', 'email', 'numero_telephone', 'role')


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        # Ajout des claims personnalisés dans le payload du JWT
        token['email'] = user.email
        token['role'] = user.role
        token['nom'] = user.nom
        token['prenom'] = user.prenom
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        # Ajout des informations utilisateur dans la réponse de connexion
        data['user'] = UtilisateurSerializer(self.user).data
        return data


class RegistrationSerializer(serializers.Serializer):
    nom = serializers.CharField(max_length=100)
    prenom = serializers.CharField(max_length=100)
    email = serializers.EmailField()
    numero_telephone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    password = serializers.CharField(max_length=255, write_only=True)
    role = serializers.ChoiceField(choices=['administrateur', 'enseignant', 'etudiant'])
    
    # Champs spécifiques pour Étudiant
    matricule = serializers.CharField(max_length=30, required=False)
    id_filiere = serializers.IntegerField(required=False, allow_null=True)
    niveau = serializers.CharField(max_length=20, required=False)
    
    # Champs spécifiques pour Enseignant
    code = serializers.CharField(max_length=20, required=False)
    specialite = serializers.CharField(max_length=100, required=False)
    grade = serializers.CharField(max_length=50, required=False)
    
    # Champs spécifiques pour Administrateur
    service = serializers.ChoiceField(choices=['scolarite', 'IT', 'direction', 'autre'], required=False)
    niveau_acces = serializers.IntegerField(required=False)

    def validate(self, data):
        # Validation d'email unique
        if Utilisateur.objects.filter(email=data['email']).exists():
            raise serializers.ValidationError({"email": "Cet email est déjà utilisé"})
            
        role = data['role']
        if role == 'etudiant':
            if not data.get('matricule'):
                raise serializers.ValidationError({"matricule": "Le matricule est requis pour un étudiant"})
            if Etudiant.objects.filter(matricule=data['matricule']).exists():
                raise serializers.ValidationError({"matricule": "Ce matricule est déjà utilisé"})
        elif role == 'enseignant':
            if not data.get('code'):
                raise serializers.ValidationError({"code": "Le code enseignant est requis"})
            if Enseignant.objects.filter(code=data['code']).exists():
                raise serializers.ValidationError({"code": "Ce code enseignant est déjà utilisé"})
        return data

    def create(self, validated_data):
        role = validated_data['role']
        password = validated_data.pop('password')
        
        # Extraction des données de profils spécifiques
        profile_data = {}
        for key in ['matricule', 'id_filiere', 'niveau', 'code', 'specialite', 'grade', 'service', 'niveau_acces']:
            if key in validated_data:
                profile_data[key] = validated_data.pop(key)
                
        with transaction.atomic():
            # Création de l'utilisateur de base
            user = Utilisateur.objects.create_user(
                email=validated_data['email'],
                password=password,
                nom=validated_data['nom'],
                prenom=validated_data['prenom'],
                numero_telephone=validated_data.get('numero_telephone', ''),
                role=role
            )
            
            # Création du profil spécifique selon le rôle
            if role == 'etudiant':
                filiere = None
                if 'id_filiere' in profile_data and profile_data['id_filiere']:
                    try:
                        filiere = Filiere.objects.get(id=profile_data['id_filiere'])
                    except Filiere.DoesNotExist:
                        pass
                Etudiant.objects.create(
                    id=user,
                    matricule=profile_data['matricule'],
                    id_filiere=filiere,
                    niveau=profile_data.get('niveau', '')
                )
            elif role == 'enseignant':
                Enseignant.objects.create(
                    id=user,
                    code=profile_data['code'],
                    specialite=profile_data.get('specialite', ''),
                    grade=profile_data.get('grade', '')
                )
            elif role == 'administrateur':
                Administrateur.objects.create(
                    id=user,
                    service=profile_data.get('service', 'autre'),
                    niveau_acces=profile_data.get('niveau_acces', 1)
                )
            return user
