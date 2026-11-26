// Before/after slider: the original photo sits on top and is clipped by the range value.
(function () {
    var top = document.getElementById("compareTop");
    var range = document.getElementById("compareRange");
    if (!top || !range) return;
    function update() { top.style.clipPath = "inset(0 " + (100 - range.value) + "% 0 0)"; }
    range.addEventListener("input", update);
    update();
})();
