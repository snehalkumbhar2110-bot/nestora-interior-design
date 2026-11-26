// Design Studio: Take Photo / Upload from Gallery, preview, change, remove, confirm.
(function () {
    "use strict";

    var form = document.getElementById("studioForm");
    if (!form) return;

    var maxBytes = parseInt(form.getAttribute("data-max-mb"), 10) * 1024 * 1024;
    var allowed = ["image/jpeg", "image/png", "image/webp"];

    var camera = document.getElementById("cameraInput");
    var gallery = document.getElementById("galleryInput");
    var preview = document.getElementById("photoPreview");
    var errorBox = document.getElementById("pickError");
    var hint = document.getElementById("generateHint");
    var existing = form.querySelectorAll("input[name=existing_photo]");

    var activeInput = null;   // the file input that currently holds the photo
    var confirmed = false;    // user pressed "Use this photo"
    var objectUrl = null;

    document.getElementById("takePhotoBtn").addEventListener("click", function () { camera.click(); });
    document.getElementById("galleryBtn").addEventListener("click", function () { gallery.click(); });

    function setError(msg) { errorBox.textContent = msg || ""; }

    function resetPreview() {
        if (objectUrl) { URL.revokeObjectURL(objectUrl); objectUrl = null; }
        preview.innerHTML = '<span id="previewEmpty">Your photo preview will appear here.</span>';
    }

    function clearFiles() {
        camera.value = ""; gallery.value = "";
        camera.removeAttribute("name"); gallery.removeAttribute("name");
        activeInput = null; confirmed = false;
        resetPreview();
    }

    function validate(file) {
        if (allowed.indexOf(file.type) === -1) {
            return "Only JPG, PNG or WEBP photos are supported.";
        }
        if (file.size > maxBytes) {
            return "That photo is larger than " + (maxBytes / 1048576) + " MB. Please choose a smaller one.";
        }
        return "";
    }

    function showPreview(file) {
        if (objectUrl) URL.revokeObjectURL(objectUrl);
        objectUrl = URL.createObjectURL(file);
        preview.innerHTML = "";

        var img = document.createElement("img");
        img.src = objectUrl;
        img.alt = "Preview of your room photo";
        preview.appendChild(img);

        var row = document.createElement("div");
        row.className = "s-row";

        var use = document.createElement("button");
        use.type = "button"; use.className = "s-btn small"; use.textContent = "✓ Use this photo";
        use.addEventListener("click", function () {
            confirmed = true;
            use.textContent = "✓ Photo selected";
            use.disabled = true;
            hint.textContent = "";
        });

        var change = document.createElement("button");
        change.type = "button"; change.className = "s-btn small alt";
        change.textContent = activeInput === camera ? "Retake photo" : "Change photo";
        change.addEventListener("click", function () {
            (activeInput === camera ? camera : gallery).click();
        });

        var remove = document.createElement("button");
        remove.type = "button"; remove.className = "s-btn small alt"; remove.textContent = "Remove";
        remove.addEventListener("click", function () { clearFiles(); setError(""); });

        row.appendChild(use); row.appendChild(change); row.appendChild(remove);
        preview.appendChild(row);
    }

    function onPick(input, other) {
        return function () {
            setError("");
            var file = input.files && input.files[0];
            if (!file) return;               // user cancelled the picker
            var problem = validate(file);
            if (problem) {
                input.value = "";
                setError(problem);
                return;
            }
            other.value = ""; other.removeAttribute("name");
            input.setAttribute("name", "photo");   // only the chosen input is sent to Django
            activeInput = input;
            confirmed = false;
            existing.forEach(function (r) { r.checked = false; });
            showPreview(file);
        };
    }

    camera.addEventListener("change", onPick(camera, gallery));
    gallery.addEventListener("change", onPick(gallery, camera));

    // Choosing an already-uploaded photo replaces any new file.
    existing.forEach(function (r) {
        r.addEventListener("change", function () { if (r.checked) { clearFiles(); setError(""); } });
    });

    form.addEventListener("submit", function (event) {
        var usingExisting = Array.prototype.some.call(existing, function (r) { return r.checked; });
        if (!usingExisting && !activeInput) {
            event.preventDefault();
            setError("Please take a photo or upload one first.");
            return;
        }
        if (!usingExisting && !confirmed) {
            event.preventDefault();
            hint.textContent = "Press “Use this photo” under the preview first.";
            return;
        }
        if (!form.room_type.value || !form.style.value) {
            event.preventDefault();
            hint.textContent = "Please choose a room type and a style.";
            return;
        }
        var btn = document.getElementById("generateBtn");
        btn.disabled = true;
        btn.textContent = "Creating your design…";
    });
})();
