"""Geração dos PDFs dos relatórios (reportlab, Python puro — sem dependências de sistema).

Cada relatório monta um `Relatorio` (título, filtros, resumo, tabelas e notas) a partir dos
mesmos dados que a tela usa; `gerar_pdf` só cuida do layout, igual para todos.
"""
from dataclasses import dataclass, field
from io import BytesIO

from django.template.defaultfilters import floatformat
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

# Mesma paleta de static/css/base.css e dashboard.css.
VERDE = colors.HexColor("#4C8A1A")
VERDE_SOFT = colors.HexColor("#ECF3E3")
TEXTO = colors.HexColor("#1C1F1A")
TEXTO_SUAVE = colors.HexColor("#71756B")
BORDA = colors.HexColor("#E4E4DC")
FUNDO = colors.HexColor("#F7F7F3")
COR_OK = (colors.HexColor("#ECF3E3"), colors.HexColor("#3F7315"))
COR_ALERTA = (colors.HexColor("#FBF0D5"), colors.HexColor("#8A5A00"))
COR_PERIGO = (colors.HexColor("#FBE3E0"), colors.HexColor("#A32A1D"))


@dataclass
class Tabela:
    titulo: str
    colunas: list
    linhas: list                      # lista de listas de str
    larguras: list = None             # fração da largura útil por coluna (opcional)
    vazio: str = "Nenhum registro encontrado."
    # {índice_da_linha: (cor_fundo, cor_texto)} — destaca a célula de situação.
    destaque: dict = field(default_factory=dict)
    coluna_destaque: int = None


@dataclass
class Relatorio:
    titulo: str
    subtitulo: str = ""
    filtros: list = field(default_factory=list)      # ["Raça: Jersey", ...]
    resumo: list = field(default_factory=list)       # [(rótulo, valor, dica), ...]
    tabelas: list = field(default_factory=list)
    paragrafo: tuple = None                          # (título, texto)
    notas: list = field(default_factory=list)        # bullets de "Como ler"


def num(valor, casas=1, sufixo=""):
    """Número no formato pt-BR (vírgula decimal); None vira travessão."""
    if valor is None:
        return "—"
    return f"{floatformat(valor, casas)}{sufixo}"


def _estilos():
    base = getSampleStyleSheet()
    return {
        "titulo": ParagraphStyle("titulo", parent=base["Title"], fontName="Helvetica-Bold",
                                 fontSize=18, leading=22, textColor=TEXTO, alignment=0,
                                 spaceAfter=2),
        "sub": ParagraphStyle("sub", parent=base["Normal"], fontSize=9.5, leading=13,
                              textColor=TEXTO_SUAVE),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName="Helvetica-Bold",
                             fontSize=12, leading=15, textColor=TEXTO, spaceBefore=12,
                             spaceAfter=6),
        "corpo": ParagraphStyle("corpo", parent=base["Normal"], fontSize=9, leading=12.5,
                                textColor=TEXTO),
        "nota": ParagraphStyle("nota", parent=base["Normal"], fontSize=8.5, leading=12,
                               textColor=TEXTO_SUAVE, leftIndent=10, bulletIndent=0),
        "cel": ParagraphStyle("cel", parent=base["Normal"], fontSize=8.5, leading=11,
                              textColor=TEXTO),
        "cel_h": ParagraphStyle("cel_h", parent=base["Normal"], fontName="Helvetica-Bold",
                                fontSize=8.5, leading=11, textColor=colors.white),
        "card_rotulo": ParagraphStyle("card_rotulo", parent=base["Normal"], fontSize=7.5,
                                      leading=10, textColor=TEXTO_SUAVE),
        "card_valor": ParagraphStyle("card_valor", parent=base["Normal"],
                                     fontName="Helvetica-Bold", fontSize=14, leading=17,
                                     textColor=TEXTO),
        "card_dica": ParagraphStyle("card_dica", parent=base["Normal"], fontSize=7.5,
                                    leading=10, textColor=TEXTO_SUAVE),
    }


def _esc(texto):
    """Escapa o texto para o mini-HTML do Paragraph."""
    return (str(texto).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _cards(resumo, est, largura):
    if not resumo:
        return None
    celulas = []
    for rotulo, valor, dica in resumo:
        bloco = [Paragraph(_esc(rotulo).upper(), est["card_rotulo"]),
                 Paragraph(_esc(valor), est["card_valor"])]
        if dica:
            bloco.append(Paragraph(_esc(dica), est["card_dica"]))
        celulas.append(bloco)
    # Quebra em linhas de até 4 cards.
    por_linha = 4
    linhas = [celulas[i:i + por_linha] for i in range(0, len(celulas), por_linha)]
    for linha in linhas:
        linha.extend([""] * (por_linha - len(linha)))
    tabela = Table(linhas, colWidths=[largura / por_linha] * por_linha)
    tabela.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0, colors.white),
        ("INNERGRID", (0, 0), (-1, -1), 4, colors.white),   # "gutter" entre os cards
        ("BACKGROUND", (0, 0), (-1, -1), FUNDO),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return tabela


def _tabela(tab, est, largura):
    cab = [Paragraph(_esc(c), est["cel_h"]) for c in tab.colunas]
    corpo = []
    for i, linha in enumerate(tab.linhas):
        celulas = [Paragraph(_esc(c), est["cel"]) for c in linha]
        if i in tab.destaque:
            _, texto = tab.destaque[i]
            celulas[tab.coluna_destaque] = Paragraph(
                f'<font color="#{texto.hexval()[2:]}"><b>{_esc(linha[tab.coluna_destaque])}</b></font>',
                est["cel"],
            )
        corpo.append(celulas)
    if not corpo:
        corpo = [[Paragraph(_esc(tab.vazio), est["cel"])] + [""] * (len(tab.colunas) - 1)]

    if tab.larguras:
        total = sum(tab.larguras)
        larguras = [largura * f / total for f in tab.larguras]
    else:
        larguras = [largura / len(tab.colunas)] * len(tab.colunas)

    t = Table([cab] + corpo, colWidths=larguras, repeatRows=1)
    estilo = [
        ("BACKGROUND", (0, 0), (-1, 0), VERDE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, FUNDO]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDA),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    if not tab.linhas:
        estilo.append(("SPAN", (0, 1), (-1, 1)))
    for i, (fundo, _) in tab.destaque.items():
        col = tab.coluna_destaque
        estilo.append(("BACKGROUND", (col, i + 1), (col, i + 1), fundo))
    t.setStyle(TableStyle(estilo))
    return t


def _rodape(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(TEXTO_SUAVE)
    canvas.drawString(doc.leftMargin, 10 * mm, "AgroSmart · PI Vacas Leiteiras")
    canvas.drawRightString(A4[0] - doc.rightMargin, 10 * mm, f"Página {doc.page}")
    canvas.restoreState()


def gerar_pdf(rel: Relatorio) -> bytes:
    """Renderiza o relatório e devolve os bytes do PDF."""
    est = _estilos()
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, title=rel.titulo, author="AgroSmart",
        leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
    )
    largura = A4[0] - doc.leftMargin - doc.rightMargin

    gerado = timezone.localtime().strftime("%d/%m/%Y às %H:%M")
    historia = [Paragraph(_esc(rel.titulo), est["titulo"])]
    if rel.subtitulo:
        historia.append(Paragraph(_esc(rel.subtitulo), est["sub"]))
    historia.append(Paragraph(f"Gerado em {gerado}", est["sub"]))
    filtros = "; ".join(rel.filtros) if rel.filtros else "nenhum (todos os registros)"
    historia.append(Paragraph(f"<b>Filtros aplicados:</b> {_esc(filtros)}", est["sub"]))
    historia.append(Spacer(1, 10))

    cards = _cards(rel.resumo, est, largura)
    if cards is not None:
        historia.append(cards)

    for tab in rel.tabelas:
        historia.append(Paragraph(_esc(tab.titulo), est["h2"]))
        historia.append(_tabela(tab, est, largura))

    if rel.paragrafo:
        titulo, texto = rel.paragrafo
        historia.append(KeepTogether([
            Paragraph(_esc(titulo), est["h2"]),
            Paragraph(_esc(texto), est["corpo"]),
        ]))

    if rel.notas:
        bloco = [Paragraph("Como ler este relatório", est["h2"])]
        bloco += [Paragraph(n, est["nota"], bulletText="•") for n in rel.notas]
        historia.append(KeepTogether(bloco))

    doc.build(historia, onFirstPage=_rodape, onLaterPages=_rodape)
    return buf.getvalue()


def cor_situacao(codigo, perigo=(), alerta=(), ok=()):
    """Escolhe a cor do selo de situação, espelhando os badges da tela."""
    if codigo in perigo:
        return COR_PERIGO
    if codigo in alerta:
        return COR_ALERTA
    if codigo in ok:
        return COR_OK
    return None
