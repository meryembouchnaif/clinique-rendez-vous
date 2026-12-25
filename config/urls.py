from django.contrib import admin
from django.urls import path

from rendezvous import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.accueil, name='accueil'),
    path('medecins/', views.liste_medecins, name='medecins'),
    path('medecin/<int:id>/', views.medecin, name='medecin'),
    path('reservation/<int:id>/', views.reservation, name='reservation'),
    path('ticket/<str:code>/', views.ticket, name='ticket'),
    path('ticket/<str:code>/annuler/', views.annuler, name='annuler'),
    path('contact/', views.contact, name='contact'),
]

handler404 = 'rendezvous.views.page_introuvable'
