// Shared by every Nestora upgrade page: logout button.
(function () {
    var logout = document.getElementById("s-logout");
    if (!logout) return;
    logout.addEventListener("click", function () {
        var token = document.querySelector("#s-csrf-holder [name=csrfmiddlewaretoken]");
        fetch("/logout/", {
            method: "POST",
            headers: { "X-CSRFToken": token ? token.value : "" }
        })
            .then(function (r) { return r.json(); })
            .then(function (data) { if (data.success) { window.location.href = "/"; } })
            .catch(function () { alert("Logout failed. Please try again."); });
    });
})();
