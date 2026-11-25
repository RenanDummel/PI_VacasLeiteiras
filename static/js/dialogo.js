/* Janelas de confirmação (<dialog>).
 *
 * Marcação:
 *   <button type="button" data-abrir-dialogo="meu-dialogo">Abrir</button>
 *   <dialog id="meu-dialogo"> ... <button type="button" data-fechar-dialogo>Cancelar</button> </dialog>
 *
 * Esc fecha (nativo do <dialog>); clicar no fundo escurecido também.
 */
(function () {
    "use strict";

    function abrir(dialogo) {
        if (typeof dialogo.showModal === "function") {
            dialogo.showModal();
        } else {
            dialogo.setAttribute("open", "");   // navegadores sem suporte a modal: abre sem o fundo
        }
    }

    function fechar(dialogo) {
        if (typeof dialogo.close === "function") {
            dialogo.close();
        } else {
            dialogo.removeAttribute("open");
        }
    }

    document.addEventListener("click", function (evento) {
        var gatilho = evento.target.closest("[data-abrir-dialogo]");
        if (gatilho) {
            var alvo = document.getElementById(gatilho.dataset.abrirDialogo);
            if (alvo) abrir(alvo);
            return;
        }

        var cancelar = evento.target.closest("[data-fechar-dialogo]");
        if (cancelar) {
            var dialogo = cancelar.closest("dialog");
            if (dialogo) fechar(dialogo);
            return;
        }

        // O <dialog> não tem padding (o conteúdo fica em .dialog__body): se o alvo do clique
        // é o próprio <dialog>, foi no fundo escurecido.
        if (evento.target.tagName === "DIALOG" && evento.target.open) {
            fechar(evento.target);
        }
    });
})();
