from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from rendezvous.models import Medecin, RendezVous, Specialite

SPECIALITES = [
    ('Cardiologie', 'cardio.png', 'Cœur et système cardiovasculaire'),
    ('Pédiatrie', 'pediatrie.png', "Santé des nourrissons et des enfants"),
    ('Ophtalmologie', 'ophtalmo.png', 'Vue et maladies des yeux'),
    ('Dermatologie', 'dermato.png', 'Peau, cheveux et ongles'),
    ('Dentaire', 'dentaire.png', 'Soins et chirurgie dentaires'),
    ('Médecine générale', 'generale.png', 'Consultations et suivi du quotidien'),
]

# nom, prénom, spécialité, expérience, langues, tarif, cabinet, note, avis, jours
MEDECINS = [
    ('Alaoui', 'Karim', 'Cardiologie', 12, 'français, arabe, anglais', 350,
     'Étage 2, cabinet 5', '4.9', 124, '0,1,2,3,4'),
    ('Idrissi', 'Salma', 'Pédiatrie', 8, 'français, arabe', 250,
     'Étage 1, cabinet 2', '4.8', 90, '0,1,2,3,4,5'),
    ('Benani', 'Youssef', 'Ophtalmologie', 15, 'français, arabe, anglais', 300,
     'Étage 3, cabinet 7', '4.7', 65, '0,2,3,4'),
    ('Tazi', 'Nadia', 'Dermatologie', 10, 'français, arabe', 300,
     'Étage 2, cabinet 4', '4.6', 48, '1,2,3,4,5'),
    ('Fassi', 'Omar', 'Dentaire', 9, 'français, arabe', 200,
     'Étage 1, cabinet 6', '4.5', 72, '0,1,2,3,4'),
    ('Berrada', 'Leila', 'Médecine générale', 14, 'français, arabe, anglais', 150,
     'Étage 1, cabinet 1', '4.9', 210, '0,1,2,3,4,5'),
]


class Command(BaseCommand):
    help = "Charge les spécialités et les médecins de démonstration (sans doublons)."

    def add_arguments(self, parser):
        parser.add_argument('--demo', action='store_true',
                            help='Ajoute aussi quelques rendez-vous pour illustrer les créneaux pris.')

    def handle(self, *args, **options):
        specs = {}
        for nom, icone, desc in SPECIALITES:
            specs[nom], _ = Specialite.objects.update_or_create(
                nom=nom, defaults={'icone': icone, 'description': desc})

        for nom, prenom, spec, exp, langues, tarif, cabinet, note, avis, jours in MEDECINS:
            Medecin.objects.update_or_create(
                nom=nom, prenom=prenom,
                defaults=dict(specialite=specs[spec], experience=exp, langues=langues,
                              tarif=tarif, cabinet=cabinet, note=note, nombre_avis=avis,
                              jours_travail=jours,
                              biographie=f"Spécialiste en {spec.lower()}, "
                                         f"{exp} ans d'expérience au service des patients."))
        self.stdout.write(self.style.SUCCESS(
            f'{Specialite.objects.count()} spécialités et {Medecin.objects.count()} médecins en base.'))

        if options['demo']:
            self.ajouter_demo()

    def ajouter_demo(self):
        medecin = Medecin.objects.get(nom='Alaoui')
        jour = timezone.localdate() + timedelta(days=1)
        for _ in range(14):  # prochain jour travaillé
            if medecin.travaille_le(jour):
                break
            jour += timedelta(days=1)
        horaires = medecin.horaires_theoriques()
        for h, (nom, prenom) in zip(horaires[1:5:2], [('Demo', 'Patient'), ('Exemple', 'Ali')]):
            RendezVous.objects.get_or_create(
                medecin=medecin, date=jour, heure=h,
                defaults=dict(nom=nom, prenom=prenom, age=40, telephone='0612345678',
                              email='demo@exemple.com', motif='Rendez-vous de démonstration'))
        self.stdout.write(self.style.SUCCESS('Rendez-vous de démonstration ajoutés.'))
