# Plan d'implémentation : Résolution du scan des cartes étudiantes et intégration d'un générateur de QR Code

Ce plan décrit les modifications à apporter pour résoudre les problèmes de lecture des codes QR des cartes étudiantes physiques de l'IUC et enrichir l'application d'un générateur de QR Code. Il s'intègre parfaitement dans votre thématique de recherche : *"Mise en place d'une application intelligente de suivi des assiduités : cas de l'IUC"*.

---

## User Review Required

> [!NOTE]
> **Pourquoi le scan de la carte physique "ne prend pas" actuellement ?**
> Actuellement, le système recherche une correspondance exacte en base de données sur le matricule (`Etudiant.objects.filter(matricule=token.strip())`). Si le QR Code de la carte étudiante de l'IUC contient autre chose que le matricule brut (par exemple, une URL du type `https://iuc.cm/student/IUC26GL001` ou du texte structuré), la recherche échoue.
> 
> **Solution proposée :**
> 1. Ajouter un **parseur intelligent** capable d'extraire automatiquement le matricule à partir de n'importe quel format (URL, texte structuré, préfixe, etc.).
> 2. Intégrer un **générateur de QR Code de secours** directement sur l'application (dans le profil et le tableau de bord de l'étudiant) pour afficher une **carte étudiante virtuelle** avec un QR Code valide contenant le matricule brut pour faciliter les tests.

---

## Open Questions

> [!IMPORTANT]
> Avez-vous la possibilité de scanner votre carte physique IUC avec un lecteur de QR Code classique (comme Google Lens ou l'appareil photo standard de votre téléphone) et de nous dire **quel texte brut ou lien URL s'affiche** ? Cela nous aidera à affiner le parseur intelligent pour qu'il soit parfaitement adapté au format officiel de l'IUC.

---

## Proposed Changes

### [Backend] Analyse et Traitement intelligent du Code QR

#### [MODIFY] [views.py](file:///C:/Users/Client/Desktop/mon-projet-python/backend/attendance/views.py)
* Modifier la fonction `pointer_seance` (autour de la ligne 480) pour y intégrer un parseur intelligent. 
* Si le token décodé commence par `http` ou contient des caractères d'URL, utiliser des expressions régulières ou l'analyseur d'URL standard pour extraire le matricule.
* Gérer les cas où le matricule est précédé de préfixes ou inclus dans du JSON.

```python
# Exemple de logique à intégrer :
import re
from urllib.parse import urlparse, parse_qs

def extraire_matricule_intelligent(token):
    token_str = token.strip()
    # Si c'est une URL
    if token_str.startswith(('http://', 'https://')):
        parsed = urlparse(token_str)
        # Tenter d'extraire depuis les paramètres de requête (?matricule=... ou ?id=...)
        query = parse_qs(parsed.query)
        if 'matricule' in query:
            return query['matricule'][0].strip()
        elif 'id' in query:
            return query['id'][0].strip()
        # Sinon, extraire la dernière partie du chemin (ex: /student/IUC26GL001)
        path_parts = [p for p in parsed.path.split('/') if p]
        if path_parts:
            # Recherche d'un motif ressemblant à un matricule IUC (ex: IUCxxGLxxx ou similaire)
            for part in reversed(path_parts):
                if 'IUC' in part.upper() or re.search(r'\d', part):
                    return part.strip()
            return path_parts[-1].strip()
    
    # Si c'est du texte brut contenant un matricule du genre IUC...
    match = re.search(r'(IUC\d{2}[A-Z]{2,3}\d{3,4})', token_str, re.IGNORECASE)
    if match:
        return match.group(1).upper()
        
    return token_str
```

---

### [Frontend] Générateur de QR Code & Carte Étudiante Virtuelle

#### [MODIFY] [dashboard_etudiant.html](file:///C:/Users/Client/Desktop/mon-projet-python/backend/templates/dashboard_etudiant.html)
* Ajouter un bouton "Afficher ma carte étudiante virtuelle" qui ouvre une fenêtre modale esthétique.
* Cette modale affichera une carte étudiante virtuelle au design premium de l'IUC, avec un QR Code généré dynamiquement à partir du matricule de l'étudiant.
* Utilisation d'un CDN léger de génération de QR Code (ex: `qrcode.js` ou l'API sécurisée et gratuite `goqr.me`) pour éviter l'installation de dépendances python complexes.

#### [MODIFY] [profil.html](file:///C:/Users/Client/Desktop/mon-projet-python/backend/templates/profil.html)
* Afficher également le QR Code de la carte étudiante sur la page de profil pour vérification et test de scan direct d'un écran à un autre.

---

## Verification Plan

### Manual Verification
1. Se connecter avec un compte étudiant de test (ex: `student@iuc.com`).
2. Ouvrir le tableau de bord et cliquer sur "Ma carte virtuelle". Vérifier que la carte étudiante avec le QR Code s'affiche correctement.
3. Tester la fonction d'émargement :
   * Scanner le QR Code de la carte virtuelle depuis un autre écran ou saisir une URL contenant le matricule (ex: `https://iuc.cm/student/IUC26GL001`) dans la saisie manuelle pour s'assurer que le parseur intelligent l'accepte et valide la présence.
   * Simuler ou valider le pointage avec succès.
