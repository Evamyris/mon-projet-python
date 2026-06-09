from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView
from .models import Utilisateur
from .serializers import CustomTokenObtainPairSerializer, RegistrationSerializer, UtilisateurSerializer


# Vue de connexion JWT personnalisée
class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer


# Vue d'inscription
class RegisterView(generics.CreateAPIView):
    queryset = Utilisateur.objects.all()
    permission_classes = (permissions.AllowAny,)
    serializer_class = RegistrationSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                "message": "Utilisateur créé avec succès",
                "user": UtilisateurSerializer(user).data
            },
            status=status.HTTP_201_CREATED
        )


# Vue profil utilisateur connecté
class UserProfileView(generics.RetrieveAPIView):
    permission_classes = (permissions.IsAuthenticated,)
    serializer_class = UtilisateurSerializer

    def get_object(self):
        return self.request.user


# Permissions basées sur le rôle pour sécuriser les futurs endpoints
class IsAdministrateur(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role == 'administrateur'


class IsEnseignant(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role == 'enseignant'


class IsEtudiant(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role == 'etudiant'
