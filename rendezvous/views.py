import unicodedata
from datetime import datetime

from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import ReservationForm
from .models import Medecin, RendezVous, Specialite
from .services import (MOIS, bornes_reservation, calendrier_mois, decaler_mois,
                       premier_jour_disponible)


def _normaliser(texte):
    """Minuscules sans accents, pour une recherche tolérante (« pediatrie » trouve « Pédiatrie »)."""
    texte = unicodedata.normalize('NFD', texte.lower())
    return ''.join(c for c in texte if unicodedata.category(c) != 'Mn')


def accueil(request):
    specialites = Specialite.objects.annotate(
        nb=Count("medecins", filter=Q(medecins__actif=True))).order_by('nom')
    medecins = Medecin.objects.filter(actif=True).select_related('specialite')
    mis_en_avant = medecins.order_by('-note', '-nombre_avis')[:3]
    return render(request, 'rendezvous/accueil.html', {
        'specialites': specialites,
        'mis_en_avant': mis_en_avant,
        'nb_medecins': medecins.count(),
        'nb_specialites': specialites.count(),
    })


def liste_medecins(request):
    q = request.GET.get('q', '').strip()
    spec_id = request.GET.get('specialite', '')
    medecins = Medecin.objects.filter(actif=True).select_related('specialite')
    if spec_id.isdigit():
        medecins = medecins.filter(specialite_id=int(spec_id))
    if q:
        mots = _normaliser(q).split()
        medecins = [m for m in medecins if all(
            mot in _normaliser(f'{m.prenom} {m.nom} {m.specialite.nom}') for mot in mots)]
    return render(request, 'rendezvous/liste_medecins.html', {
        'medecins': medecins, 'q': q,
        'specialites': Specialite.objects.all(),
        'specialite_active': int(spec_id) if spec_id.isdigit() else None,
    })


def _lire_date(valeur):
    try:
        return datetime.strptime(valeur, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return None


def _lire_heure(valeur):
    try:
        return datetime.strptime(valeur, '%H:%M').time()
    except (TypeError, ValueError):
        return None


def medecin(request, id):
    m = get_object_or_404(Medecin, pk=id, actif=True)
    auj = timezone.localdate()
    (a_min, m_min), (a_max, m_max) = bornes_reservation()

    # Jour sélectionné (par défaut : premier jour disponible)
    jour = _lire_date(request.GET.get('date'))
    if jour is None or jour < auj:
        jour = premier_jour_disponible(m)

    # Mois affiché : celui du jour sélectionné, sauf navigation explicite
    mois_param = request.GET.get('mois', '')
    try:
        annee, mois = (int(x) for x in mois_param.split('-'))
        if not (a_min, m_min) <= (annee, mois) <= (a_max, m_max):
            raise ValueError
    except ValueError:
        ref = jour or auj
        annee, mois = ref.year, ref.month

    prec = decaler_mois(annee, mois, -1)
    suiv = decaler_mois(annee, mois, 1)
    return render(request, 'rendezvous/medecin.html', {
        'medecin': m,
        'semaines': calendrier_mois(m, annee, mois),
        'titre_mois': f'{MOIS[mois]} {annee}',
        'mois_courant': f'{annee}-{mois:02d}',
        'mois_prec': f'{prec[0]}-{prec[1]:02d}' if prec >= (a_min, m_min) else None,
        'mois_suiv': f'{suiv[0]}-{suiv[1]:02d}' if suiv <= (a_max, m_max) else None,
        'jour': jour,
        'creneaux': m.creneaux(jour) if jour else [],
    })


def reservation(request, id):
    m = get_object_or_404(Medecin, pk=id, actif=True)
    jour = _lire_date(request.POST.get('date') or request.GET.get('date'))
    heure = _lire_heure(request.POST.get('heure') or request.GET.get('heure'))

    if jour is None or heure is None or not m.creneau_valide(jour, heure):
        messages.error(
            request, "Ce créneau n'est plus disponible. Veuillez en choisir un autre.")
        return redirect('medecin', id=m.id)

    if request.method == 'POST':
        form = ReservationForm(request.POST)
        if form.is_valid():
            rdv = form.save(commit=False)
            rdv.medecin, rdv.date, rdv.heure = m, jour, heure
            try:
                # Le verrou en base empêche deux patients de réserver le même créneau
                # au même instant (contrainte d'unicité).
                with transaction.atomic():
                    rdv.save()
            except IntegrityError:
                messages.error(
                    request, "Ce créneau vient d'être réservé par un autre patient. "
                             "Veuillez en choisir un autre.")
                return redirect('medecin', id=m.id)
            return redirect('ticket', code=rdv.code)
    else:
        form = ReservationForm()

    return render(request, 'rendezvous/reservation.html', {
        'medecin': m, 'form': form, 'jour': jour, 'heure': heure,
    })


def ticket(request, code):
    rdv = get_object_or_404(RendezVous.objects.select_related('medecin__specialite'), code=code)
    return render(request, 'rendezvous/ticket.html', {'rdv': rdv, 'medecin': rdv.medecin})


@require_POST
def annuler(request, code):
    rdv = get_object_or_404(RendezVous, code=code)
    if rdv.peut_etre_annule:
        rdv.statut = RendezVous.ANNULE
        rdv.save(update_fields=['statut'])
        messages.success(request, 'Votre rendez-vous a bien été annulé.')
    elif rdv.est_annule:
        messages.info(request, 'Ce rendez-vous est déjà annulé.')
    else:
        messages.error(
            request, "L'annulation n'est plus possible : elle doit se faire au moins "
                     "24 heures avant le rendez-vous. Contactez la clinique.")
    return redirect('ticket', code=rdv.code)


def contact(request):
    return render(request, 'rendezvous/contact.html')


def page_introuvable(request, exception):
    return render(request, 'rendezvous/404.html', status=404)
