// Copy-HEX buttons on the palette pages.
document.addEventListener("click", function (event) {
    var btn = event.target.closest(".s-copy");
    if (!btn) return;
    var hex = btn.getAttribute("data-hex");
    function done() { var old = btn.textContent; btn.textContent = "Copied!"; setTimeout(function () { btn.textContent = old; }, 1200); }
    if (navigator.clipboard && window.isSecureContext !== false) {
        navigator.clipboard.writeText(hex).then(done, function () { window.prompt("Copy this colour code:", hex); });
    } else {
        window.prompt("Copy this colour code:", hex);
    }
});
