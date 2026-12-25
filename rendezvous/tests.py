from datetime import date, time, timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Absence, Medecin, RendezVous, Specialite


def prochain_jour(weekday, apres=1):
    """Prochaine date (au moins `apres` jours dans le futur) tombant un jour de semaine donné."""
    d = timezone.localdate() + timedelta(days=apres)
    while d.weekday() != weekday:
        d += timedelta(days=1)
    return d


class BaseTest(TestCase):
    def setUp(self):
        self.spec = Specialite.objects.create(nom='Cardiologie', icone='cardio.png')
        self.med = Medecin.objects.create(
            nom='Alaoui', prenom='Karim', specialite=self.spec, experience=10,
            tarif=300, cabinet='Étage 2', jours_travail='0,1,2,3,4')
        self.lundi = prochain_jour(0, apres=3)
        self.dimanche = prochain_jour(6, apres=3)

    def donnees(self, **extra):
        d = {'nom': 'Bennani', 'prenom': 'ahmed', 'age': '34', 'telephone': '06 12 34 56 78',
             'email': 'ahmed@exemple.com', 'motif': '', 'date': self.lundi.isoformat(), 'heure': '10:00'}
        d.update(extra)
        return d

    def rdv(self, jour=None, heure=time(10, 0), **kw):
        return RendezVous.objects.create(
            medecin=self.med, date=jour or self.lundi, heure=heure, nom='X', prenom='Y',
            age=30, telephone='0612345678', email='x@y.com', **kw)


class CreneauxTest(BaseTest):
    def test_pas_de_creneau_le_week_end(self):
        self.assertEqual(self.med.creneaux(self.dimanche), [])

    def test_pas_de_creneau_pendant_la_pause(self):
        heures = [h for h, _ in self.med.creneaux(self.lundi)]
        self.assertNotIn(time(13, 0), heures)
        self.assertIn(time(14, 0), heures)

    def test_creneau_pris_nest_plus_libre(self):
        self.rdv()
        etat = dict(self.med.creneaux(self.lundi))
        self.assertFalse(etat[time(10, 0)])
        self.assertTrue(etat[time(10, 30)])

    def test_creneau_annule_redevient_libre(self):
        self.rdv(statut=RendezVous.ANNULE)
        self.assertTrue(dict(self.med.creneaux(self.lundi))[time(10, 0)])

    def test_absence_du_medecin(self):
        Absence.objects.create(medecin=self.med, date_debut=self.lundi, date_fin=self.lundi)
        self.assertEqual(self.med.creneaux(self.lundi), [])

    def test_creneaux_passes_indisponibles(self):
        passe = timezone.localdate() - timedelta(days=1)
        while passe.weekday() > 4:
            passe -= timedelta(days=1)
        self.assertFalse(any(libre for _, libre in self.med.creneaux(passe)))


class ConflitsTest(BaseTest):
    def test_double_reservation_refusee_par_la_base(self):
        self.rdv()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.rdv()

    def test_on_peut_reserver_un_creneau_annule(self):
        self.rdv(statut=RendezVous.ANNULE)
        self.rdv()  # ne doit pas lever d'erreur
        self.assertEqual(RendezVous.objects.count(), 2)

    def test_meme_heure_chez_deux_medecins_ok(self):
        autre = Medecin.objects.create(
            nom='Tazi', prenom='Nadia', specialite=self.spec, experience=5, tarif=200,
            cabinet='Étage 1')
        self.rdv()
        RendezVous.objects.create(medecin=autre, date=self.lundi, heure=time(10, 0), nom='A',
                                  prenom='B', age=20, telephone='0612345678', email='a@b.com')

    def test_codes_uniques(self):
        codes = {self.rdv(heure=time(9, 0) if i == 0 else time(9, 30)).code for i in range(2)}
        self.assertEqual(len(codes), 2)
        self.assertTrue(all(c.startswith('RDV-') for c in codes))


class ReservationVueTest(BaseTest):
    def url(self, **params):
        base = reverse('reservation', args=[self.med.id])
        return base + '?date=%s&heure=%s' % (params.get('date', self.lundi), params.get('heure', '10:00'))

    def test_formulaire_affiche(self):
        self.assertEqual(self.client.get(self.url()).status_code, 200)

    def test_reservation_valide_cree_le_ticket(self):
        r = self.client.post(self.url(), self.donnees())
        rdv = RendezVous.objects.get()
        self.assertRedirects(r, reverse('ticket', args=[rdv.code]))
        self.assertEqual(rdv.prenom, 'Ahmed')
        self.assertEqual(rdv.nom, 'BENNANI')
        self.assertEqual(rdv.telephone, '0612345678')

    def test_champs_obligatoires(self):
        r = self.client.post(self.url(), self.donnees(nom='', email=''))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Ce champ est obligatoire', count=2)
        self.assertEqual(RendezVous.objects.count(), 0)

    def test_telephone_invalide(self):
        r = self.client.post(self.url(), self.donnees(telephone='123'))
        self.assertContains(r, 'Numéro invalide')
        self.assertEqual(RendezVous.objects.count(), 0)

    def test_age_invalide(self):
        r = self.client.post(self.url(), self.donnees(age='200'))
        self.assertEqual(RendezVous.objects.count(), 0)
        self.assertEqual(r.status_code, 200)

    def test_creneau_deja_pris_redirige(self):
        self.rdv()
        r = self.client.post(self.url(), self.donnees(), follow=True)
        self.assertRedirects(r, reverse('medecin', args=[self.med.id]))
        self.assertContains(r, 'plus disponible')
        self.assertEqual(RendezVous.objects.count(), 1)

    def test_jour_de_repos_refuse(self):
        r = self.client.get(self.url(date=self.dimanche))
        self.assertRedirects(r, reverse('medecin', args=[self.med.id]))

    def test_date_passee_refusee(self):
        r = self.client.get(self.url(date=date.today() - timedelta(days=2)))
        self.assertEqual(r.status_code, 302)

    def test_date_invalide_refusee(self):
        r = self.client.get(self.url(date='n-importe-quoi'))
        self.assertEqual(r.status_code, 302)


class AnnulationTest(BaseTest):
    def test_annulation_possible_a_plus_de_24h(self):
        rdv = self.rdv(jour=prochain_jour(0, apres=5))
        self.assertTrue(rdv.peut_etre_annule)
        self.client.post(reverse('annuler', args=[rdv.code]))
        rdv.refresh_from_db()
        self.assertEqual(rdv.statut, RendezVous.ANNULE)

    def test_annulation_refusee_a_moins_de_24h(self):
        maintenant = timezone.localtime() + timedelta(hours=3)
        rdv = RendezVous.objects.create(
            medecin=self.med, date=maintenant.date(), heure=maintenant.time().replace(
                second=0, microsecond=0),
            nom='A', prenom='B', age=20, telephone='0612345678', email='a@b.com')
        self.assertFalse(rdv.peut_etre_annule)
        self.client.post(reverse('annuler', args=[rdv.code]))
        rdv.refresh_from_db()
        self.assertNotEqual(rdv.statut, RendezVous.ANNULE)

    def test_annuler_par_get_interdit(self):
        rdv = self.rdv(jour=prochain_jour(0, apres=5))
        self.assertEqual(self.client.get(reverse('annuler', args=[rdv.code])).status_code, 405)


class PagesTest(BaseTest):
    def test_pages_publiques(self):
        for nom, args in [('accueil', []), ('medecins', []), ('contact', []),
                          ('medecin', [self.med.id])]:
            with self.subTest(page=nom):
                self.assertEqual(self.client.get(reverse(nom, args=args)).status_code, 200)

    def test_recherche_sans_accent(self):
        r = self.client.get(reverse('medecins'), {'q': 'cardiologie alaoui'})
        self.assertContains(r, 'Dr. Karim Alaoui')
        r = self.client.get(reverse('medecins'), {'q': 'zzz'})
        self.assertContains(r, 'Aucun médecin trouvé')

    def test_filtre_par_specialite(self):
        autre = Specialite.objects.create(nom='Pédiatrie')
        r = self.client.get(reverse('medecins'), {'specialite': autre.id})
        self.assertNotContains(r, 'Alaoui')

    def test_medecin_inconnu_404(self):
        self.assertEqual(self.client.get(reverse('medecin', args=[999])).status_code, 404)

    def test_ticket_inconnu_404(self):
        self.assertEqual(self.client.get(reverse('ticket', args=['RDV-0000-XXXXXX'])).status_code, 404)

    def test_ticket_affiche_le_code(self):
        rdv = self.rdv(jour=prochain_jour(0, apres=5))
        self.assertContains(self.client.get(reverse('ticket', args=[rdv.code])), rdv.code)
