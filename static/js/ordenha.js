/* Ordenha — ajudas de digitação no lançamento.
 *
 * - Enter num campo de litros vai para a próxima vaca (na última, para o botão Salvar).
 * - Resumo ao vivo de quantas vacas foram preenchidas e o total de litros.
 * - Desativa o botão ao enviar, para um duplo clique não mandar o formulário duas vezes.
 * Sem JavaScript o formulário funciona igual; só perde essas ajudas.
 */
(function () {
    "use strict";

    var form = document.getElementById("form-ordenha");
    if (!form) return;

    var resumo = document.getElementById("lancamento-resumo");
    var botao = form.querySelector("button[type=submit]");
    var campos = Array.prototype.slice.call(form.querySelectorAll("[data-litros]"));
    var textoInicial = resumo.textContent;

    function litros(campo) {
        var valor = parseFloat(campo.value.replace(",", "."));
        return isFinite(valor) && valor > 0 ? valor : null;
    }

    function atualizarResumo() {
        var vacas = 0;
        var total = 0;
        campos.forEach(function (campo) {
            var valor = litros(campo);
            if (valor !== null) {
                vacas += 1;
                total += valor;
            }
        });
        if (!vacas) {
            resumo.textContent = textoInicial;
            return;
        }
        var totalTexto = total.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
        resumo.textContent = vacas + (vacas === 1 ? " vaca preenchida" : " vacas preenchidas") +
            " · " + totalTexto + " L no total";
    }

    form.addEventListener("input", function (evento) {
        if (evento.target.hasAttribute("data-litros")) atualizarResumo();
    });

    form.addEventListener("keydown", function (evento) {
        if (evento.key !== "Enter" || !evento.target.hasAttribute("data-litros")) return;
        evento.preventDefault();
        var proximo = campos[campos.indexOf(evento.target) + 1] || botao;
        proximo.focus();
        if (proximo.select) proximo.select();
    });

    form.addEventListener("submit", function () {
        botao.disabled = true;
        botao.textContent = "Salvando…";
    });

    // Voltando pelo histórico do navegador, a página pode vir do cache com o botão travado.
    window.addEventListener("pageshow", function () {
        botao.disabled = false;
        botao.textContent = "Salvar ordenha";
    });

    atualizarResumo();
})();
