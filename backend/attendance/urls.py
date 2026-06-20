from django.urls import path
from django.views.generic import TemplateView
from .views import (
    login_view, logout_view, dashboard_etudiant, dashboard_enseignant,
    demarrer_seance, cloturer_seance, admin_geofencing_list, admin_geofencing_edit,
    obtenir_seance_token, obtenir_jeton_actif, pointer_seance, emargement_rapide,
    emarger_carte_direct,
    liste_presences_seance, valider_presence, rejeter_presence,
    vue_vacations, exporter_vacations_csv, exporter_vacations_pdf,
    vue_analyse_decrochage, admin_audit_log, admin_purger_etudiant, profil_view,
    admin_regularisation_list, admin_regulariser_presence
)

urlpatterns = [
    path('profil/', profil_view, name='profil_view'),
    path('login/', login_view, name='login'),
    path('logout/', logout_view, name='logout'),
    path('dashboard/etudiant/', dashboard_etudiant, name='dashboard_etudiant'),
    path('dashboard/enseignant/', dashboard_enseignant, name='dashboard_enseignant'),
    path('seance/demarrer/', demarrer_seance, name='demarrer_seance'),
    path('seance/cloturer/<int:seance_id>/', cloturer_seance, name='cloturer_seance'),
    path('admin-iuc/geofencing/', admin_geofencing_list, name='admin_geofencing_list'),
    path('admin-iuc/geofencing/edit/<int:salle_id>/', admin_geofencing_edit, name='admin_geofencing_edit'),
    path('seance/token/<int:seance_id>/', obtenir_seance_token, name='obtenir_seance_token'),
    path('seance/active-token/', obtenir_jeton_actif, name='obtenir_jeton_actif'),
    path('seance/pointer/', pointer_seance, name='pointer_seance'),
    path('seance/emarger/', emargement_rapide, name='emargement_rapide'),
    path('seance/emarger-carte/', emarger_carte_direct, name='emarger_carte_direct'),
    path('sw.js', TemplateView.as_view(template_name='sw.js', content_type='application/javascript'), name='sw_js'),
    path('seance/<int:seance_id>/presences/', liste_presences_seance, name='liste_presences_seance'),
    path('seance/presence/<int:presence_id>/valider/', valider_presence, name='valider_presence'),
    path('seance/presence/<int:presence_id>/rejeter/', rejeter_presence, name='rejeter_presence'),
    path('dashboard/enseignant/vacations/', vue_vacations, name='vue_vacations'),
    path('dashboard/enseignant/vacations/csv/', exporter_vacations_csv, name='exporter_vacations_csv'),
    path('dashboard/enseignant/vacations/pdf/', exporter_vacations_pdf, name='exporter_vacations_pdf'),
    path('admin-iuc/analyses/', vue_analyse_decrochage, name='vue_analyse_decrochage'),
    path('admin-iuc/audit/', admin_audit_log, name='admin_audit_log'),
    path('admin-iuc/etudiant/purger/<int:etudiant_id>/', admin_purger_etudiant, name='admin_purger_etudiant'),
    path('admin-iuc/regularisation/', admin_regularisation_list, name='admin_regularisation_list'),
    path('admin-iuc/regularisation/<int:presence_id>/', admin_regulariser_presence, name='admin_regulariser_presence'),
]
