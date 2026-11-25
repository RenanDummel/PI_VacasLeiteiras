/* Rebanho — ativar/inativar vaca sem recarregar a página.
 *
 * Atualização otimista: a linha muda na hora e o pedido segue em segundo plano; se falhar,
 * volta ao estado anterior e avisa. Sem JavaScript, o formulário continua funcionando
 * (envia e recarrega a lista).
 */
(function () {
    "use strict";

    var tabela = document.getElementById("tabela-vacas");
    var aviso = document.getElementById("status-aviso");
    if (!tabela) return;

    var COLUNAS = 6;

    function mostrarErro(texto) {
        aviso.textContent = texto;
        aviso.hidden = false;
    }

    function limparErro() {
        aviso.hidden = true;
    }

    /* Põe a linha no estado `ativa` e deixa o botão pronto para o clique seguinte. */
    function aplicar(form, ativa) {
        var linha = form.closest("tr");
        var selo = linha.querySelector("[data-status-badge]");
        selo.textContent = ativa ? "Ativa" : "Inativa";
        selo.classList.toggle("badge--ok", ativa);
        form.querySelector("button").textContent = ativa ? "Inativar" : "Ativar";
        form.elements.ativa.value = ativa ? "0" : "1";
    }

    /* Com filtro de status ativo, a vaca que deixou de combinar some da lista. */
    function ajustarFiltro(form, ativa) {
        var filtro = tabela.dataset.filtroStatus;
        if ((filtro === "ativa" && ativa) || (filtro === "inativa" && !ativa) || !filtro) return;

        form.closest("tr").remove();
        var corpo = tabela.tBodies[0];
        if (!corpo.querySelector("[data-vaca-row]")) {
            var vazia = corpo.insertRow();
            var celula = vazia.insertCell();
            celula.colSpan = COLUNAS;
            celula.textContent = "Nenhuma vaca encontrada.";
        }
    }

    function alterar(form) {
        var botao = form.querySelector("button");
        var quer = form.elements.ativa.value === "1";
        // O corpo do pedido sai ANTES de a linha mudar, senão iria o valor já invertido.
        var corpo = new FormData(form);

        limparErro();
        aplicar(form, quer);
        botao.disabled = true;
        form.dataset.ocupado = "1";

        fetch(form.action, {
            method: "POST",
            body: corpo,
            credentials: "same-origin",
            headers: { "X-Requested-With": "XMLHttpRequest" }
        }).then(function (resposta) {
            // Sessão expirada: o servidor manda para o login; recarregar leva até lá.
            if (resposta.redirected) {
                window.location.reload();
                return null;
            }
            if (!resposta.ok) throw new Error("HTTP " + resposta.status);
            return resposta.json();
        }).then(function (dados) {
            if (!dados) return;
            aplicar(form, dados.ativa);
            ajustarFiltro(form, dados.ativa);
        }).catch(function () {
            aplicar(form, !quer);
            mostrarErro("Não foi possível alterar o status. Tente novamente.");
        }).then(function () {
            botao.disabled = false;
            delete form.dataset.ocupado;
        });
    }

    tabela.addEventListener("submit", function (evento) {
        var form = evento.target;
        if (!form.classList || !form.classList.contains("js-status-form")) return;
        evento.preventDefault();
        if (form.dataset.ocupado) return;
        alterar(form);
    });
})();
