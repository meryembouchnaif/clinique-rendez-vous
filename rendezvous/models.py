import secrets
import string
from datetime import datetime, time, timedelta

from django.db import models
from django.db.models import Q
from django.utils import timezone

JOURS_SEMAINE = [
    (0, 'Lundi'), (1, 'Mardi'), (2, 'Mercredi'), (3, 'Jeudi'),
    (4, 'Vendredi'), (5, 'Samedi'), (6, 'Dimanche'),
]

def _neuf_heures():
    return time(9, 0)


def _dix_sept_heures():
    return time(17, 0)


def _midi_et_demi():
    return time(12, 30)


def _quatorze_heures():
    return time(14, 0)


ALPHABET_CODE = string.ascii_uppercase.replace('O', '').replace('I', '') + '23456789'


class Specialite(models.Model):
    nom = models.CharField(max_length=80, unique=True)
    icone = models.CharField(
        max_length=60, blank=True,
        help_text="Nom du fichier dans static/rendezvous/img/ (ex : cardio.png)")
    description = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['nom']

    def __str__(self):
        return self.nom


class Medecin(models.Model):
    nom = models.CharField(max_length=100)
    prenom = models.CharField(max_length=100)
    specialite = models.ForeignKey(Specialite, on_delete=models.PROTECT, related_name='medecins')
    biographie = models.TextField(blank=True)
    experience = models.PositiveSmallIntegerField(help_text="Années d'expérience")
    langues = models.CharField(max_length=120, default='français, arabe')
    tarif = models.PositiveIntegerField(help_text='Tarif de la consultation (dh)')
    cabinet = models.CharField(max_length=80)
    note = models.DecimalField(max_digits=2, decimal_places=1, default=0)
    nombre_avis = models.PositiveIntegerField(default=0)

    # Horaires de travail
    jours_travail = models.CharField(
        max_length=20, default='0,1,2,3,4',
        help_text='Numéros des jours travaillés, séparés par des virgules (0 = lundi … 6 = dimanche)')
    heure_debut = models.TimeField(default=_neuf_heures)
    heure_fin = models.TimeField(default=_dix_sept_heures)
    pause_debut = models.TimeField(null=True, blank=True, default=_midi_et_demi)
    pause_fin = models.TimeField(null=True, blank=True, default=_quatorze_heures)
    duree_creneau = models.PositiveSmallIntegerField(default=30, help_text='Durée en minutes')

    actif = models.BooleanField(default=True)

    class Meta:
        ordering = ['nom', 'prenom']
        verbose_name_plural = 'médecins'

    def __str__(self):
        return self.nom_complet

    @property
    def nom_complet(self):
        return f'Dr. {self.prenom} {self.nom}'

    @property
    def initiales(self):
        return f'{self.prenom[:1]}{self.nom[:1]}'.upper()

    @property
    def jours_travailles(self):
        return {int(j) for j in self.jours_travail.split(',') if j.strip().isdigit()}

    @property
    def liste_jours(self):
        noms = dict(JOURS_SEMAINE)
        return [noms[j] for j in sorted(self.jours_travailles)]

    def est_absent(self, jour):
        return self.absences.filter(date_debut__lte=jour, date_fin__gte=jour).exists()

    def travaille_le(self, jour):
        return jour.weekday() in self.jours_travailles and not self.est_absent(jour)

    def horaires_theoriques(self):
        """Tous les créneaux d'une journée de travail (liste d'objets time)."""
        horaires = []
        cur = datetime.combine(datetime.today(), self.heure_debut)
        fin = datetime.combine(datetime.today(), self.heure_fin)
        pas = timedelta(minutes=self.duree_creneau)
        while cur + pas <= fin:
            h = cur.time()
            en_pause = (self.pause_debut and self.pause_fin
                        and self.pause_debut <= h < self.pause_fin)
            if not en_pause:
                horaires.append(h)
            cur += pas
        return horaires

    def creneaux(self, jour):
        """Liste de (heure, libre) pour une date. Vide si le médecin ne travaille pas ce jour-là."""
        if not self.travaille_le(jour):
            return []
        pris = set(self.rendez_vous.filter(date=jour).exclude(statut=RendezVous.ANNULE)
                   .values_list('heure', flat=True))
        maintenant = timezone.localtime()
        resultat = []
        for h in self.horaires_theoriques():
            passe = datetime.combine(jour, h) <= maintenant.replace(tzinfo=None)
            resultat.append((h, h not in pris and not passe))
        return resultat

    def a_des_creneaux_libres(self, jour):
        return any(libre for _, libre in self.creneaux(jour))

    def creneau_valide(self, jour, heure):
        return any(h == heure and libre for h, libre in self.creneaux(jour))


class Absence(models.Model):
    medecin = models.ForeignKey(Medecin, on_delete=models.CASCADE, related_name='absences')
    date_debut = models.DateField()
    date_fin = models.DateField()
    motif = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ['date_debut']

    def __str__(self):
        return f'{self.medecin} absent du {self.date_debut} au {self.date_fin}'


def generer_code():
    while True:
        code = f'RDV-{timezone.localdate().year}-' + ''.join(
            secrets.choice(ALPHABET_CODE) for _ in range(6))
        if not RendezVous.objects.filter(code=code).exists():
            return code


class RendezVous(models.Model):
    CONFIRME = 'confirme'
    EN_ATTENTE = 'attente'
    ANNULE = 'annule'
    STATUTS = [(CONFIRME, 'Confirmé'), (EN_ATTENTE, 'En attente'), (ANNULE, 'Annulé')]

    code = models.CharField(max_length=20, unique=True, default=generer_code, editable=False)
    medecin = models.ForeignKey(Medecin, on_delete=models.PROTECT, related_name='rendez_vous')
    date = models.DateField()
    heure = models.TimeField()

    nom = models.CharField(max_length=100)
    prenom = models.CharField(max_length=100)
    age = models.PositiveSmallIntegerField()
    telephone = models.CharField(max_length=20)
    email = models.EmailField()
    motif = models.TextField(blank=True)

    statut = models.CharField(max_length=10, choices=STATUTS, default=CONFIRME)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date', 'heure']
        verbose_name = 'rendez-vous'
        verbose_name_plural = 'rendez-vous'
        constraints = [
            # Un médecin ne peut pas avoir deux rendez-vous actifs au même moment.
            models.UniqueConstraint(
                fields=['medecin', 'date', 'heure'],
                condition=~Q(statut='annule'),
                name='un_seul_rdv_actif_par_creneau'),
        ]

    def __str__(self):
        return f'{self.code} - {self.prenom} {self.nom} ({self.date} {self.heure:%H:%M})'

    @property
    def debut(self):
        return timezone.make_aware(datetime.combine(self.date, self.heure))

    @property
    def est_annule(self):
        return self.statut == self.ANNULE

    @property
    def peut_etre_annule(self):
        """Règle de gestion : annulation possible au moins 24 h avant le rendez-vous."""
        return not self.est_annule and self.debut - timezone.now() >= timedelta(hours=24)
