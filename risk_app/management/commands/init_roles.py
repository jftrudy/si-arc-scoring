from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from risk_app.models import DemandePret

class Command(BaseCommand):
    help = 'Crée les groupes utilisateurs par défaut (Conseiller & Manager)'

    def handle(self, *args, **options):
        # 1. Création du Groupe CONSEILLER
        conseiller_group, created = Group.objects.get_or_create(name='Conseiller')
        
        # On récupère les permissions liées au modèle DemandePret
        ct = ContentType.objects.get_for_model(DemandePret)
        
        # Le conseiller peut : Ajouter, Changer (ses dossiers), Voir
        permissions_conseiller = Permission.objects.filter(
            content_type=ct, 
            codename__in=['add_demandepret', 'view_demandepret', 'change_demandepret']
        )
        conseiller_group.permissions.set(permissions_conseiller)
        
        self.stdout.write(self.style.SUCCESS(f'Groupe "Conseiller" configuré avec {permissions_conseiller.count()} permissions.'))

        # 2. Création du Groupe MANAGER RISQUE
        manager_group, created = Group.objects.get_or_create(name='Manager')
        
        # Le manager a TOUTES les permissions sur les demandes + Suppression + Audit
        permissions_manager = Permission.objects.filter(
            content_type=ct,
            codename__in=['add_demandepret', 'view_demandepret', 'change_demandepret', 'delete_demandepret']
        )
        manager_group.permissions.set(permissions_manager)
        
        self.stdout.write(self.style.SUCCESS(f'Groupe "Manager" configuré avec {permissions_manager.count()} permissions.'))