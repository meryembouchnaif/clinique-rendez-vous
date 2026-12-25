# Clinique du centre - Gestion des rendez-vous

Application web Django de prise de rendez-vous pour une clinique pluridisciplinaire.

## Fonctionnalités
- Catalogue des spécialités et des médecins, avec recherche (insensible aux accents) et filtres
- Page portfolio du médecin : fiche détaillée, note, horaires, calendrier mensuel des disponibilités
- Créneaux calculés automatiquement (horaires de travail, pauses, absences, rendez-vous déjà pris, créneaux passés)
- Formulaire de réservation validé côté serveur (champs obligatoires, téléphone marocain, âge, e-mail)
- Gestion des conflits d'horaires : contrainte d'unicité en base + contrôle au moment de la réservation
- Ticket de confirmation avec code unique (`RDV-2026-XXXXXX`), imprimable
- Annulation par le patient jusqu'à 24 h avant le rendez-vous
- Espace secrétariat via l'administration Django (`/admin/`) : rendez-vous, médecins, spécialités, absences

## Prérequis
- Python 3.12 ou plus récent

## Installation
```bash
git clone https://github.com/meryembouchnaif/clinique-rendez-vous.git
cd clinique-rendez-vous
python -m venv venv
source venv/Scripts/activate        # Git Bash (Windows)  |  venv\Scripts\activate sous PowerShell
pip install -r requirements.txt
python manage.py migrate
python manage.py charger_donnees --demo   # spécialités, médecins, quelques rendez-vous d'exemple
python manage.py createsuperuser          # compte du secrétariat (/admin/)
python manage.py runserver
```
Ouvrir http://127.0.0.1:8000/

## Tests
```bash
python manage.py test
```
28 tests couvrent les créneaux, les conflits d'horaires, la validation du formulaire, l'annulation à 24 h et les pages.

## Variables d'environnement (production)
| Variable | Rôle |
|---|---|
| `DJANGO_SECRET_KEY` | clé secrète (obligatoire en production) |
| `DJANGO_DEBUG` | `0` pour désactiver le mode debug |
| `DJANGO_ALLOWED_HOSTS` | domaines autorisés, séparés par des virgules |

Aucun mot de passe n'est stocké dans le code.

## Structure
```
config/        réglages et URLs du projet
rendezvous/    models.py (Specialite, Medecin, Absence, RendezVous), views.py, forms.py,
               services.py (calendrier), admin.py, tests.py, templates/, static/
```

## Équipe
Chigri Salma · Bouchnaif Meryem
