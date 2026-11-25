"""Monta o `Relatorio` de cada tela a partir do mesmo contexto que o template recebe."""
from . import services
from .pdf import Relatorio, Tabela, cor_situacao, num


def _destaques(linhas, perigo, alerta, ok):
    """{índice: (fundo, texto)} para colorir a célula de situação, como os badges da tela."""
    destaque = {}
    for i, l in enumerate(linhas):
        cor = cor_situacao(l["situacao"], perigo=perigo, alerta=alerta, ok=ok)
        if cor:
            destaque[i] = cor
    return destaque


def _rotulo_situacao(codigo, tabela):
    return tabela[codigo][0] if codigo in tabela else None


def producao_temperatura(ctx):
    resumo, linhas = ctx["resumo"], ctx["linhas"]

    filtros = []
    if ctx["filtro_raca"]:
        nome = next((r.rac_nome for r in ctx["racas"] if str(r.rac_id) == ctx["filtro_raca"]), None)
        if nome:
            filtros.append(f"Raça: {nome}")
    situacao = _rotulo_situacao(ctx["filtro_situacao"], services.SITUACOES)
    if situacao:
        filtros.append(f"Situação: {situacao}")

    def temperatura(l):
        if l["temperatura"] is not None:
            return num(l["temperatura"], 1, " °C")
        return "sem leitura" if l["tem_coleira"] else "sem coleira"

    tabela = Tabela(
        titulo="Vacas",
        colunas=["Vaca", "Raça", "Ordenhas", "Total (L)", "Média/ordenha (L)", "Temperatura", "Situação"],
        linhas=[[
            str(l["vaca"]),
            l["vaca"].vac_rac.rac_nome if l["vaca"].vac_rac else "—",
            str(l["qtd_ordenhas"]),
            num(l["total_litros"]),
            num(l["media_litros"]),
            temperatura(l),
            l["situacao_label"],
        ] for l in linhas],
        larguras=[2.2, 1.8, 1.3, 1.4, 1.9, 1.8, 2.2],
        vazio="Nenhuma vaca encontrada.",
        destaque=_destaques(linhas, ("investigar", "temperatura"), ("producao",), ("ok",)),
        coluna_destaque=6,
    )

    return Relatorio(
        titulo="Produção × Temperatura corporal",
        subtitulo="Cruza a produção de leite com a temperatura das vacas para identificar animais doentes.",
        filtros=filtros,
        resumo=[
            ("Vacas ativas", str(resumo["total_vacas"]), ""),
            ("Leite acumulado", num(resumo["total_litros"], 1, " L"), ""),
            ("Média por ordenha", num(resumo["media_rebanho"], 1, " L"),
             "média do rebanho"),
            ("Vacas em atenção", str(resumo["em_atencao"]),
             f"{resumo['sem_leitura']} sem leitura de temperatura"),
        ],
        tabelas=[tabela],
        notas=[
            f"<b>Temperatura anormal:</b> fora de {num(ctx['temp_min'])}–{num(ctx['temp_max'])} °C (possível doença).",
            f"<b>Produção baixa:</b> média por ordenha abaixo de {ctx['fracao_baixa']}% da média do rebanho.",
            "<b>Investigar:</b> temperatura anormal <i>e</i> produção baixa ao mesmo tempo — prioridade para avaliação.",
            "A temperatura é a última leitura da coleira. As ordenhas ainda não têm data registrada, "
            "então o relatório usa o acumulado, não a produção por dia.",
        ],
    )


def _sensores(ctx, coluna, chave, valor, perigo, alerta):
    linhas = ctx["linhas"]
    return Tabela(
        titulo="Sensores",
        colunas=["Sensor", coluna, "Situação"],
        linhas=[[str(l["sensor"]), valor(l[chave]), l["situacao_label"]] for l in linhas],
        larguras=[2, 2, 3],
        vazio="Nenhum sensor encontrado.",
        destaque=_destaques(linhas, perigo, alerta, ("ideal",)),
        coluna_destaque=2,
    )


def umidade(ctx):
    resumo = ctx["resumo"]
    pct = lambda v: num(v, 1, "%")  # noqa: E731

    situacao = _rotulo_situacao(ctx["filtro_situacao"], services.SITUACOES_UMIDADE)
    media = resumo["media"]
    texto = {
        "alta": f"Umidade média acima de {num(ctx['umidade_max'], 0)}%: o excesso de umidade reduz o conforto "
                "térmico e favorece mastite e doenças de casco, o que pode derrubar a produção. "
                "Acompanhe a média por ordenha.",
        "baixa": f"Umidade média abaixo de {num(ctx['umidade_min'], 0)}%: o ar muito seco aumenta a poeira e "
                 "os problemas respiratórios, o que pode afetar a produção. Acompanhe a média por ordenha.",
        "ideal": f"Umidade média dentro da faixa ideal ({num(ctx['umidade_min'], 0)}–{num(ctx['umidade_max'], 0)}%): "
                 "não há indício de que o ambiente esteja prejudicando a produção.",
    }.get(resumo["situacao_media"], "Sem leituras de umidade para avaliar o impacto na produção.")

    return Relatorio(
        titulo="Umidade do Estábulo",
        subtitulo="Acompanha a umidade do ambiente e o possível efeito na produção de leite das vacas.",
        filtros=[f"Situação: {situacao}"] if situacao else [],
        resumo=[
            ("Umidade média", pct(media), resumo["situacao_media_label"]),
            ("Mínima / máxima",
             f"{pct(resumo['minima'])} – {pct(resumo['maxima'])}" if resumo["minima"] is not None else "—",
             f"{resumo['total_sensores']} sensor{'es' if resumo['total_sensores'] != 1 else ''}"),
            ("Sensores fora da faixa", str(resumo["fora_da_faixa"]), f"{resumo['sem_leitura']} sem leitura"),
            ("Alertas de umidade", str(resumo["alertas_qtd"]),
             f"maior valor: {pct(resumo['alertas_maior'])}" if resumo["alertas_maior"] is not None
             else "nenhum registrado"),
        ],
        tabelas=[_sensores(ctx, "Umidade", "umidade", pct, ("alta",), ("baixa",))],
        paragrafo=("Impacto na produção",
                   f"Umidade do estábulo: {pct(media)} ({resumo['situacao_media_label']}). "
                   f"Média por ordenha: {num(resumo['producao_media'], 1, ' L')} "
                   f"em {resumo['producao_qtd']} ordenha{'s' if resumo['producao_qtd'] != 1 else ''}. "
                   f"Leite acumulado: {num(resumo['producao_total'], 1, ' L')}. {texto}"),
        notas=[
            f"<b>Ideal:</b> umidade entre {num(ctx['umidade_min'], 0)}% e {num(ctx['umidade_max'], 0)}%.",
            "<b>Umidade alta / baixa:</b> acima ou abaixo dessa faixa.",
            "As leituras dos sensores e as ordenhas ainda não têm data registrada nem vínculo entre si. "
            "Por isso a produção é a do rebanho todo, ao lado da umidade atual, e não há comparação dia a dia.",
        ],
    )


def ph(ctx):
    resumo = ctx["resumo"]
    valor = lambda v: num(v, 1)  # noqa: E731

    situacao = _rotulo_situacao(ctx["filtro_situacao"], services.SITUACOES_PH)
    media = resumo["media"]
    texto = {
        "alto": f"pH médio acima de {num(ctx['ph_max'])}: a água alcalina costuma ter sabor desagradável e pode "
                "reduzir o consumo. Menos água ingerida significa menos leite. Acompanhe a média por ordenha.",
        "baixo": f"pH médio abaixo de {num(ctx['ph_min'])}: a água ácida pode reduzir o consumo e favorecer "
                 "problemas digestivos, o que pode derrubar a produção. Acompanhe a média por ordenha.",
        "ideal": f"pH médio dentro da faixa ideal ({num(ctx['ph_min'])}–{num(ctx['ph_max'])}): não há indício de "
                 "que a qualidade da água esteja prejudicando a produção.",
    }.get(resumo["situacao_media"], "Sem leituras de pH para avaliar o impacto na produção.")

    return Relatorio(
        titulo="pH da Água",
        subtitulo="Acompanha o pH da água de consumo e o possível efeito na produção de leite das vacas.",
        filtros=[f"Situação: {situacao}"] if situacao else [],
        resumo=[
            ("pH médio", valor(media), resumo["situacao_media_label"]),
            ("Mínimo / máximo",
             f"{valor(resumo['minima'])} – {valor(resumo['maxima'])}" if resumo["minima"] is not None else "—",
             f"{resumo['total_sensores']} sensor{'es' if resumo['total_sensores'] != 1 else ''}"),
            ("Sensores fora da faixa", str(resumo["fora_da_faixa"]), f"{resumo['sem_leitura']} sem leitura"),
            ("Alertas de pH", str(resumo["alertas_qtd"]),
             f"de {valor(resumo['alertas_menor'])} a {valor(resumo['alertas_maior'])}" if resumo["alertas_qtd"]
             else "nenhum registrado"),
        ],
        tabelas=[_sensores(ctx, "pH", "ph", valor, ("alto",), ("baixo",))],
        paragrafo=("Impacto na produção",
                   f"pH da água: {valor(media)} ({resumo['situacao_media_label']}). "
                   f"Média por ordenha: {num(resumo['producao_media'], 1, ' L')} "
                   f"em {resumo['producao_qtd']} ordenha{'s' if resumo['producao_qtd'] != 1 else ''}. "
                   f"Leite acumulado: {num(resumo['producao_total'], 1, ' L')}. {texto}"),
        notas=[
            f"<b>Ideal:</b> pH entre {num(ctx['ph_min'])} e {num(ctx['ph_max'])}.",
            "<b>pH alto / baixo:</b> acima ou abaixo dessa faixa (água alcalina ou ácida).",
            "As leituras dos sensores e as ordenhas ainda não têm data registrada nem vínculo entre si. "
            "Por isso a produção é a do rebanho todo, ao lado do pH atual, e não há comparação dia a dia.",
        ],
    )
