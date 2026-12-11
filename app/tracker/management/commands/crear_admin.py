import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Crea el usuario administrador inicial si todavia no existe."

    def handle(self, *args, **options):
        User = get_user_model()
        usuario = os.getenv("ADMIN_USER", "admin")

        if User.objects.filter(username=usuario).exists():
            self.stdout.write(f"El usuario '{usuario}' ya existe, no se toca.")
            return

        User.objects.create_superuser(
            username=usuario,
            email=os.getenv("ADMIN_EMAIL", "admin@local"),
            password=os.getenv("ADMIN_PASSWORD", "admin2026"),
        )
        self.stdout.write(self.style.SUCCESS(f"Usuario '{usuario}' creado."))
