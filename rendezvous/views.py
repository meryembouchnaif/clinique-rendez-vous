from django.shortcuts import render

def accueil(request):
    return render(request, 'rendezvous/accueil.html')

def liste_medecins(request):
    return render(request, 'rendezvous/liste_medecins.html')

def medecin(request):
    return render(request, 'rendezvous/medecin.html')

def reservation(request):
    return render(request, 'rendezvous/reservation.html')

def ticket(request):
    return render(request, 'rendezvous/ticket.html')

def contact(request):
    return render(request, 'rendezvous/contact.html')