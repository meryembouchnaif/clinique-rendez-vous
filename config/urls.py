from django.contrib import admin
from django.urls import path
from rendezvous import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.accueil, name='accueil'),
    path('medecins/', views.liste_medecins, name='medecins'),
    path('medecin/', views.medecin, name='medecin'),
    path('reservation/', views.reservation, name='reservation'),
    path('ticket/', views.ticket, name='ticket'),
    path('contact/', views.contact, name='contact'),
]