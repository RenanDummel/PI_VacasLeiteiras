"""Pequenos apoios de exibição do perfil (avatar com iniciais)."""


def iniciais(nome, email=""):
    """Iniciais para o avatar: primeira e última palavra do nome ("Ana Souza Lima" -> "AL").

    Sem nome, usa a primeira letra do e-mail; sem nada, "?".
    """
    palavras = (nome or "").split()
    if len(palavras) >= 2:
        return (palavras[0][0] + palavras[-1][0]).upper()
    if palavras:
        return palavras[0][:2].upper()
    return (email or "?")[0].upper()
