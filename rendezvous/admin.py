from django.contrib import admin

from .models import Absence, Medecin, RendezVous, Specialite

admin.site.site_header = 'Clinique du centre - Secrétariat'
admin.site.site_title = 'Clinique du centre'
admin.site.index_title = 'Gestion de la clinique'


@admin.register(Specialite)
class SpecialiteAdmin(admin.ModelAdmin):
    list_display = ('nom', 'icone')
    search_fields = ('nom',)


class AbsenceInline(admin.TabularInline):
    model = Absence
    extra = 0


@admin.register(Medecin)
class MedecinAdmin(admin.ModelAdmin):
    list_display = ('nom_complet', 'specialite', 'cabinet', 'tarif', 'note', 'actif')
    list_filter = ('specialite', 'actif')
    search_fields = ('nom', 'prenom')
    inlines = [AbsenceInline]


@admin.action(description='Annuler les rendez-vous sélectionnés')
def annuler(modeladmin, request, queryset):
    queryset.update(statut=RendezVous.ANNULE)


@admin.action(description='Confirmer les rendez-vous sélectionnés')
def confirmer(modeladmin, request, queryset):
    queryset.update(statut=RendezVous.CONFIRME)


@admin.register(RendezVous)
class RendezVousAdmin(admin.ModelAdmin):
    list_display = ('code', 'date', 'heure', 'medecin', 'prenom', 'nom', 'telephone', 'statut')
    list_filter = ('statut', 'date', 'medecin')
    search_fields = ('code', 'nom', 'prenom', 'telephone')
    date_hierarchy = 'date'
    actions = [confirmer, annuler]
    readonly_fields = ('code', 'cree_le')
