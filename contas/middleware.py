from . import session


class SupabaseUserMiddleware:
    """Expõe request.supabase_user (dict ou None) para views e templates,
    a partir da sessão salva por contas/session.py."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.supabase_user = session.current_user(request)
        return self.get_response(request)
