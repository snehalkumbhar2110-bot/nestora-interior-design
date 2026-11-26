"""
Views for the Nestora upgrade features:

  Design Studio (photo upload + preview), My Gallery, Dashboard,
  Budget Planner, Colour Palette Generator, Recommendations,
  Design Comparison, and the private media streamer.

Every view that touches a user's photos or designs filters by request.user,
so one user can never open another user's data (a wrong id gives a 404).
"""

import mimetypes
from functools import wraps

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST
from django.contrib import messages

from PIL import Image, ImageOps

from .design_engine import (
    PREFERRED_COLOURS, ROOMS, STYLES, ai_backend_status, build_budget,
    build_palette, format_inr, generate_ai_image, generate_preview,
    image_to_jpeg_bytes, normalise_hex, parse_budget, recommend_products,
)
from .models import RoomPhoto, SavedDesign, Wishlist

ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_PHOTOS_PER_USER = 30
PREFERENCE_CHOICES = ["Sofa", "Bed", "Curtains", "Lighting", "Indoor plants", "Wall art", "Rugs", "Storage"]
CHART_COLOURS = ["#98745d", "#8a8f5c", "#c9a27a", "#5e7a6b", "#311b14"]


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def member_required(view):
    """Like login_required, but shows a friendly page that links to the login form."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return render(request, "studio/login_required.html", {"page_title": "Please log in"})
        return view(request, *args, **kwargs)
    return wrapper


def clean_room_image(upload):
    """Validate an uploaded photo and return a safe, re-encoded JPEG (ContentFile).

    * size limit   * real image check (not just the file extension)
    * allowed formats only   * removes EXIF/GPS data by re-encoding
    Raises ValidationError with a message that is safe to show to the user.
    """
    limit = settings.MAX_UPLOAD_MB * 1024 * 1024
    if upload.size > limit:
        raise ValidationError(f"The photo is larger than {settings.MAX_UPLOAD_MB} MB. Please choose a smaller one.")
    try:
        probe = Image.open(upload)
        probe.verify()
        upload.seek(0)
        img = Image.open(upload)
        fmt = img.format
        width, height = img.size
    except Exception:
        raise ValidationError("That file is not a valid image. Please choose a JPG, PNG or WEBP photo.")
    if fmt not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError("Only JPG, PNG and WEBP photos are supported.")
    if width * height > 40_000_000:
        raise ValidationError("That photo has too many pixels. Please use a smaller photo.")
    if min(width, height) < 300:
        raise ValidationError("The photo is too small. Please use one that is at least 300 pixels wide.")
    try:
        # Fully decoding catches damaged or truncated files that pass the quick check above.
        img = ImageOps.exif_transpose(img).convert("RGB")
        img.thumbnail((2000, 2000), Image.LANCZOS)
        data = image_to_jpeg_bytes(img, quality=90)
    except Exception:
        raise ValidationError("That photo looks damaged and could not be read. Please try another one.")
    return ContentFile(data, name="room.jpg")


def _media_url(kind, pk, download=False):
    url = reverse("private_media", args=[kind, pk])
    return url + "?download=1" if download else url


def _with_price_text(products):
    for item in products:
        item["price_fmt"] = format_inr(item["price"])
    return products


def _design_context(design):
    budget = design.budget
    return {
        "design": design,
        "style_label": STYLES.get(design.style, {}).get("label", design.style),
        "room_label": ROOMS.get(design.room_type, design.room_type),
        "original_url": _media_url("photo", design.photo_id),
        "result_url": _media_url("design", design.id),
        "download_url": _media_url("design", design.id, download=True),
        "palette": build_palette(design.room_type, design.style, design.colour or None),
        "products": _with_price_text(recommend_products(design.room_type, design.style, budget)),
        "budget_plan": _budget_for_template(design.room_type, budget) if budget else None,
        "budget_fmt": format_inr(budget) if budget else "",
    }


def _budget_for_template(room, total):
    plan = build_budget(room, total)
    start, stops = 0, []
    for i, row in enumerate(plan["rows"]):
        row["amount_fmt"] = format_inr(row["amount"])
        row["colour"] = CHART_COLOURS[i % len(CHART_COLOURS)]
        end = start + row["percent"]
        stops.append(f"{row['colour']} {start}% {end}%")
        start = end
    plan["total_fmt"] = format_inr(plan["total"])
    plan["donut"] = "conic-gradient(" + ", ".join(stops) + ")"
    return plan


def _studio_context(request, **extra):
    ai_ok, ai_msg = ai_backend_status(settings.NESTORA_AI_BACKEND, settings.NESTORA_AI_MODEL)
    ctx = {
        "page_title": "Design Studio",
        "rooms": ROOMS, "styles": STYLES, "colours": list(PREFERRED_COLOURS),
        "preference_choices": PREFERENCE_CHOICES,
        "photos": RoomPhoto.objects.filter(user=request.user).order_by("-uploaded_at")[:12],
        "max_mb": settings.MAX_UPLOAD_MB,
        "ai_available": ai_ok, "ai_message": ai_msg,
        "form": {},
    }
    ctx.update(extra)
    return ctx


# --------------------------------------------------------------------------
# Design Studio
# --------------------------------------------------------------------------

@member_required
@require_GET
def studio(request):
    form = {}
    photo_id = request.GET.get("photo", "")
    if photo_id.isdigit():
        photo = RoomPhoto.objects.filter(pk=int(photo_id), user=request.user).first()
        if photo:
            form = {"existing_photo": str(photo.pk), "room_type": photo.room_type}
    return render(request, "studio/studio.html", _studio_context(request, form=form))


@member_required
@require_POST
def studio_generate(request):
    post = request.POST
    errors = []

    room = post.get("room_type", "")
    style = post.get("style", "")
    colour_name = post.get("colour_name", "")
    budget_raw = post.get("budget", "").strip()
    prefs = [p for p in post.getlist("preferences") if p in PREFERENCE_CHOICES]

    if room not in ROOMS:
        errors.append("Please choose a room type.")
    if style not in STYLES:
        errors.append("Please choose an interior style.")
    colour_hex = ""
    if colour_name:
        colour_hex = normalise_hex(colour_name) or ""
        if not colour_hex:
            errors.append("Please choose a colour from the list.")
    budget = None
    if budget_raw:
        budget = parse_budget(budget_raw)
        if budget is None:
            errors.append("Please enter a budget between ₹5,000 and ₹10 crore.")

    # Where does the photo come from: a new upload or one already in the gallery?
    upload = request.FILES.get("photo")
    existing_id = post.get("existing_photo", "")
    photo, created_here = None, False
    if upload:
        if RoomPhoto.objects.filter(user=request.user).count() >= MAX_PHOTOS_PER_USER:
            errors.append(f"You have reached the limit of {MAX_PHOTOS_PER_USER} photos. Delete some in My Gallery first.")
        else:
            try:
                safe_file = clean_room_image(upload)
            except ValidationError as exc:
                errors.append(exc.messages[0])
                safe_file = None
    elif existing_id.isdigit():
        photo = RoomPhoto.objects.filter(pk=int(existing_id), user=request.user).first()
        if photo is None:
            errors.append("That photo could not be found.")
    else:
        errors.append("Please take a photo or upload one from your gallery.")

    if errors:
        form = {"room_type": room, "style": style, "colour_name": colour_name,
                "budget": budget_raw, "preferences": prefs, "existing_photo": existing_id}
        return render(request, "studio/studio.html", _studio_context(request, form=form, errors=errors), status=400)

    if upload:
        photo = RoomPhoto(user=request.user, room_type=room)
        photo.image.save("room.jpg", safe_file, save=True)
        created_here = True

    ai_ok, _ = ai_backend_status(settings.NESTORA_AI_BACKEND, settings.NESTORA_AI_MODEL)
    want_ai = post.get("use_ai") == "1" and ai_ok
    mode = SavedDesign.MODE_PREVIEW
    try:
        result_img = None
        if want_ai:
            try:
                result_img = generate_ai_image(
                    photo.image.path, room, style, colour_name, ", ".join(prefs),
                    settings.NESTORA_AI_MODEL,
                )
                mode = SavedDesign.MODE_AI
            except Exception:
                messages.warning(request, "The local AI model could not run, so a colour & mood preview was made instead.")
                result_img = None
        if result_img is None:
            result_img, info = generate_preview(photo.image.path, style, colour_hex or None)
            if info["wall_coverage"] < 0.03:
                messages.info(request, "Few plain wall areas were found in this photo, so the colour change is subtle. "
                                       "A photo with a clearer, evenly lit wall works best.")
        design = SavedDesign(
            user=request.user, photo=photo, room_type=room, style=style,
            colour=colour_hex, budget=budget, preferences=", ".join(prefs), mode=mode,
        )
        design.result_image.save("design.jpg", ContentFile(image_to_jpeg_bytes(result_img)), save=True)
    except Exception:
        if created_here:
            photo.delete()
        form = {"room_type": room, "style": style, "colour_name": colour_name,
                "budget": budget_raw, "preferences": prefs}
        return render(request, "studio/studio.html", _studio_context(
            request, form=form,
            errors=["Sorry, we could not process that photo. Please try a different JPG or PNG photo."]), status=500)

    return redirect("design_detail", pk=design.pk)


# --------------------------------------------------------------------------
# Design pages
# --------------------------------------------------------------------------

@member_required
@require_GET
def design_detail(request, pk):
    design = get_object_or_404(SavedDesign.objects.select_related("photo"), pk=pk, user=request.user)
    ctx = _design_context(design)
    ctx["page_title"] = "Your design"
    return render(request, "studio/design_detail.html", ctx)


@member_required
@require_GET
def design_compare(request, pk):
    design = get_object_or_404(SavedDesign.objects.select_related("photo"), pk=pk, user=request.user)
    ctx = _design_context(design)
    ctx["page_title"] = "Compare designs"
    ctx["style_previews"] = [
        {"key": key, "label": data["label"],
         "url": reverse("design_style_preview", args=[design.pk, key])}
        for key, data in STYLES.items()
    ]
    return render(request, "studio/compare.html", ctx)


@member_required
@require_GET
def design_style_preview(request, pk, style):
    """Colour & mood preview of the same photo in another style (made on the fly)."""
    design = get_object_or_404(SavedDesign.objects.select_related("photo"), pk=pk, user=request.user)
    if style not in STYLES:
        raise Http404()
    img, _info = generate_preview(design.photo.image.path, style, design.colour or None, max_side=720)
    response = HttpResponse(image_to_jpeg_bytes(img, quality=82), content_type="image/jpeg")
    response["Cache-Control"] = "private, max-age=300"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@member_required
@require_POST
def design_favourite(request, pk):
    design = get_object_or_404(SavedDesign, pk=pk, user=request.user)
    design.is_favourite = not design.is_favourite
    design.save(update_fields=["is_favourite"])
    if request.POST.get("next") == "gallery":
        return redirect("gallery")
    return redirect("design_detail", pk=design.pk)


@member_required
@require_POST
def design_delete(request, pk):
    design = get_object_or_404(SavedDesign, pk=pk, user=request.user)
    design.delete()
    messages.success(request, "Design deleted.")
    return redirect("gallery")


@member_required
@require_POST
def photo_delete(request, pk):
    photo = get_object_or_404(RoomPhoto, pk=pk, user=request.user)
    photo.delete()  # also removes its designs and the files on disk
    messages.success(request, "Photo and its designs deleted.")
    return redirect("gallery")


# --------------------------------------------------------------------------
# Gallery and dashboard
# --------------------------------------------------------------------------

@member_required
@require_GET
def gallery(request):
    only_fav = request.GET.get("favourites") == "1"
    designs = SavedDesign.objects.filter(user=request.user).select_related("photo").order_by("-created_at")
    if only_fav:
        designs = designs.filter(is_favourite=True)
    photos = RoomPhoto.objects.filter(user=request.user).order_by("-uploaded_at")
    return render(request, "studio/gallery.html", {
        "page_title": "My Gallery",
        "designs": [{"obj": d, "style_label": STYLES.get(d.style, {}).get("label", d.style),
                     "room_label": ROOMS.get(d.room_type, d.room_type)} for d in designs],
        "photos": [{"obj": p, "room_label": ROOMS.get(p.room_type, p.room_type)} for p in photos],
        "only_fav": only_fav,
    })


@member_required
@require_GET
def dashboard(request):
    user = request.user
    designs = SavedDesign.objects.filter(user=user).order_by("-created_at")
    return render(request, "studio/dashboard.html", {
        "page_title": "My Dashboard",
        "photo_count": RoomPhoto.objects.filter(user=user).count(),
        "photos": RoomPhoto.objects.filter(user=user).order_by("-uploaded_at")[:4],
        "design_count": designs.count(),
        "designs": designs[:4],
        "favourites": designs.filter(is_favourite=True)[:4],
        "wishlist": Wishlist.objects.filter(user=user).order_by("-added_at")[:5],
        "wishlist_count": Wishlist.objects.filter(user=user).count(),
        "consultations": user.consultations.order_by("-created_at")[:5],
    })


# --------------------------------------------------------------------------
# Public tools (no login needed): budget, palette, recommendations
# --------------------------------------------------------------------------

@require_GET
def budget_planner(request):
    room = request.GET.get("room", "living_room")
    raw = request.GET.get("budget", "").strip()
    plan, error = None, ""
    if room not in ROOMS:
        room = "living_room"
    if raw:
        total = parse_budget(raw)
        if total is None:
            error = "Please enter a budget between ₹5,000 and ₹10 crore."
        else:
            plan = _budget_for_template(room, total)
    return render(request, "studio/budget_planner.html", {
        "page_title": "Budget Planner", "rooms": ROOMS, "room": room,
        "budget_raw": raw, "plan": plan, "error": error,
    })


@require_GET
def colour_palette(request):
    room = request.GET.get("room", "living_room")
    style = request.GET.get("style", "modern")
    colour = request.GET.get("colour_name", "")
    if room not in ROOMS:
        room = "living_room"
    if style not in STYLES:
        style = "modern"
    if colour and not normalise_hex(colour):
        colour = ""
    return render(request, "studio/palette.html", {
        "page_title": "Colour Palette Generator", "rooms": ROOMS, "styles": STYLES,
        "colour_names": list(PREFERRED_COLOURS), "room": room, "style": style,
        "colour": colour, "palette": build_palette(room, style, colour or None),
    })


@require_GET
def recommendations(request):
    room = request.GET.get("room", "living_room")
    style = request.GET.get("style", "modern")
    raw = request.GET.get("budget", "").strip()
    if room not in ROOMS:
        room = "living_room"
    if style not in STYLES:
        style = "modern"
    budget, error = None, ""
    if raw:
        budget = parse_budget(raw)
        if budget is None:
            error = "Please enter a budget between ₹5,000 and ₹10 crore."
    products = _with_price_text(recommend_products(room, style, budget, limit=12))
    return render(request, "studio/recommendations.html", {
        "page_title": "Product Recommendations", "rooms": ROOMS, "styles": STYLES,
        "room": room, "style": style, "budget_raw": raw, "error": error, "products": products,
    })


# --------------------------------------------------------------------------
# Private media: only the owner can open their own photos and designs
# --------------------------------------------------------------------------

@member_required
@require_GET
def private_media(request, kind, pk):
    if kind == "photo":
        obj = get_object_or_404(RoomPhoto, pk=pk, user=request.user)
        field, label = obj.image, f"nestora-room-{obj.pk}.jpg"
    elif kind == "design":
        obj = get_object_or_404(SavedDesign, pk=pk, user=request.user)
        field, label = obj.result_image, f"nestora-design-{obj.pk}.jpg"
    else:
        raise Http404()
    if not field:
        raise Http404()
    try:
        handle = field.open("rb")
    except FileNotFoundError:
        raise Http404()
    content_type = mimetypes.guess_type(field.name)[0] or "image/jpeg"
    response = FileResponse(handle, content_type=content_type,
                            as_attachment=request.GET.get("download") == "1", filename=label)
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
