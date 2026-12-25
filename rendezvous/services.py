"""Calcul du calendrier de disponibilités d'un médecin."""
import calendar
from collections import defaultdict
from datetime import date, datetime

from django.utils import timezone

from .models import RendezVous

MOIS = ['', 'Janvier', 'Février', 'Mars', 'Avril', 'Mai', 'Juin', 'Juillet',
        'Août', 'Septembre', 'Octobre', 'Novembre', 'Décembre']
MOIS_A_VENIR = 3  # nombre de mois réservables à l'avance en plus du mois courant


def decaler_mois(annee, mois, delta):
    index = annee * 12 + (mois - 1) + delta
    return index // 12, index % 12 + 1


def bornes_reservation():
    """(premier mois, dernier mois) réservables, sous forme (année, mois)."""
    auj = timezone.localdate()
    return (auj.year, auj.month), decaler_mois(auj.year, auj.month, MOIS_A_VENIR)


def calendrier_mois(medecin, annee, mois):
    """Semaines de dates avec l'état de chaque jour : hors, passe, indispo, complet, dispo."""
    auj = timezone.localdate()
    maintenant = timezone.localtime().replace(tzinfo=None)
    semaines = calendar.Calendar(firstweekday=0).monthdatescalendar(annee, mois)
    debut, fin = semaines[0][0], semaines[-1][-1]

    pris = defaultdict(set)
    for d, h in (RendezVous.objects.filter(medecin=medecin, date__range=(debut, fin))
                 .exclude(statut=RendezVous.ANNULE).values_list('date', 'heure')):
        pris[d].add(h)
    absences = list(medecin.absences.filter(date_debut__lte=fin, date_fin__gte=debut))
    horaires = medecin.horaires_theoriques()
    travail = medecin.jours_travailles

    resultat = []
    for semaine in semaines:
        ligne = []
        for d in semaine:
            if d.month != mois:
                etat = 'hors'
            elif d < auj:
                etat = 'passe'
            elif d.weekday() not in travail or any(
                    a.date_debut <= d <= a.date_fin for a in absences):
                etat = 'indispo'
            else:
                libres = [h for h in horaires
                          if h not in pris[d] and datetime.combine(d, h) > maintenant]
                etat = 'dispo' if libres else 'complet'
            ligne.append((d, etat))
        resultat.append(ligne)
    return resultat


def premier_jour_disponible(medecin, depuis=None):
    """Premier jour réservable (dans la fenêtre de réservation), ou None."""
    jour = depuis or timezone.localdate()
    _, (a_fin, m_fin) = bornes_reservation()
    limite = date(a_fin, m_fin, calendar.monthrange(a_fin, m_fin)[1])
    while jour <= limite:
        if medecin.a_des_creneaux_libres(jour):
            return jour
        jour = date.fromordinal(jour.toordinal() + 1)
    return None
