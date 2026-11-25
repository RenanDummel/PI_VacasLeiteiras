"""Define o cargo de uma conta do Supabase pela linha de comando.

Serve para promover o primeiro administrador: depois dele, os demais são gerenciados pela
tela de Usuários. Uso:

    python manage.py definir_cargo pessoa@fazenda.com administrador
    python manage.py definir_cargo pessoa@fazenda.com operador
"""
from django.core.management.base import BaseCommand, CommandError

from contas import permissoes, supabase_auth


class Command(BaseCommand):
    help = "Define o cargo (operador ou administrador) de uma conta, buscando-a pelo e-mail."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("cargo", choices=list(permissoes.CARGOS))

    def handle(self, *args, email, cargo, **options):
        try:
            contas = supabase_auth.list_users()
            alvo = next((c for c in contas if (c.get("email") or "").lower() == email.strip().lower()), None)
            if alvo is None:
                raise CommandError(f"Nenhuma conta com o e-mail {email}.")
            supabase_auth.update_user_admin(alvo["id"], cargo=cargo)
        except supabase_auth.SupabaseAuthError as exc:
            raise CommandError(exc.friendly_message)

        self.stdout.write(self.style.SUCCESS(
            f"{alvo['email']} agora é {permissoes.CARGOS[cargo].lower()}. "
            "Se a pessoa já estiver logada, o cargo vale no próximo acesso."
        ))
