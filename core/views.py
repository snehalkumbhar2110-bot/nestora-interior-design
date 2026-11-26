from .models import Contact, Review, Consultation, Newsletter, Wishlist
from .chatbot import reply_for
from django.shortcuts import render
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.contrib.auth.password_validation import validate_password
from datetime import date
from django.contrib.auth import login, logout
from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json
import re
import requests
from bs4 import BeautifulSoup
def home(request):
    reviews = Review.objects.all().order_by("-created_at")

    total_reviews = reviews.count()

    if total_reviews > 0:
        average_rating = round(
            sum(item.rating for item in reviews) / total_reviews, 1
        )
    else:
        average_rating = 0

    return render(request, "index.html", {
        "reviews": reviews,
        "total_reviews": total_reviews,
        "average_rating": average_rating
    })
def _fail(message):
    return JsonResponse({"success": False, "message": message})


def _valid_email(value):
    try:
        validate_email(value or "")
        return True
    except ValidationError:
        return False


def chat(request):
    """Nestora chatbot. Rules live in core/chatbot.py (free, local, no AI API)."""
    if request.method != "POST":
        return JsonResponse({"error": "Invalid request"}, status=400)

    try:
        data = json.loads(request.body)
        message = data.get("message", "")
    except (json.JSONDecodeError, AttributeError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid data"}, status=400)

    if not isinstance(message, str):
        return JsonResponse({"error": "Invalid message"}, status=400)

    return JsonResponse({"reply": reply_for(message)})


def contact(request):
    if request.method == "POST":
        name = request.POST.get("name")
        email = request.POST.get("email")
        subject = request.POST.get("subject")
        message = request.POST.get("message")

        if not (name and subject and message) or not _valid_email(email):
            return _fail("Please fill in your name, a valid email, a subject and a message.")

        Contact.objects.create(
            name=name,
            email=email,
            subject=subject,
            message=message
        )

        return JsonResponse({
            "success": True,
            "message": "Thank you! Your message has been submitted."
        })

    return JsonResponse({
        "success": False,
        "message": "Invalid request"
    }, status=400)


def review(request):
    if request.method == "POST":
        name = request.POST.get("name")
        email = request.POST.get("email")
        rating = request.POST.get("rating")
        review_text = request.POST.get("review")

        try:
            rating_value = int(rating)
        except (TypeError, ValueError):
            rating_value = 0

        if not (name and review_text) or not _valid_email(email) or not 1 <= rating_value <= 5:
            return _fail("Please enter your name, a valid email, a rating from 1 to 5 and your review.")

        Review.objects.create(
            name=name,
            email=email,
            rating=rating_value,
            review=review_text
        )

        return JsonResponse({
            "success": True,
            "message": "Thank you! Your review has been submitted."
        })

    return JsonResponse({
        "success": False,
        "message": "Invalid request"
    }, status=400)
def consultation(request):
    if request.method == "POST":
        name = request.POST.get("name")
        email = request.POST.get("email")
        phone = request.POST.get("phone")
        room_type = request.POST.get("room_type")
        budget = request.POST.get("budget")
        preferred_date = request.POST.get("preferred_date")
        preferred_time = request.POST.get("preferred_time", "")
        message = request.POST.get("message") or ""

        if not (name and phone and room_type and budget) or not _valid_email(email):
            return _fail("Please fill in all required fields with a valid email.")

        if len(phone) > 15:
            return _fail("Please enter a phone number of up to 15 characters.")

        try:
            parsed_date = date.fromisoformat(preferred_date or "")
        except ValueError:
            return _fail("Please choose a valid preferred date.")

        if parsed_date < date.today():
            return _fail("Please choose a date that is today or later.")

        Consultation.objects.create(
            name=name,
            email=email,
            phone=phone,
            room_type=room_type,
            budget=budget,
            preferred_date=parsed_date,
            preferred_time=preferred_time[:20],
            user=request.user if request.user.is_authenticated else None,
            message=message
        )

        return JsonResponse({
            "success": True,
            "message": "Your consultation has been booked successfully!"
        })

    return JsonResponse({
        "success": False,
        "message": "Invalid request"
    }, status=400)

def newsletter(request):
    if request.method == "POST":
        email = request.POST.get("email")

        if not _valid_email(email):
            return _fail("Please enter a valid email address.")

        if Newsletter.objects.filter(email=email).exists():
            return JsonResponse({
                "success": False,
                "message": "You are already subscribed!"
            })

        Newsletter.objects.create(email=email)

        return JsonResponse({
            "success": True,
            "message": "Thank you for subscribing to Nestora!"
        })

    return JsonResponse({
        "success": False,
        "message": "Invalid request"
    }, status=400)
def signup(request):
    if request.method == "POST":
        username = request.POST.get("username")
        email = request.POST.get("email")
        password = request.POST.get("password")

        if not (username and password) or not _valid_email(email):
            return _fail("Please enter a username, a valid email and a password.")

        if User.objects.filter(username=username).exists():
            return JsonResponse({
                "success": False,
                "message": "Username already exists!"
            })

        try:
            validate_password(password, user=User(username=username, email=email))
        except ValidationError as exc:
            return _fail(" ".join(exc.messages))

        if User.objects.filter(email=email).exists():
            return JsonResponse({
                "success": False,
                "message": "Email already registered!"
            })

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password
        )

        login(request, user)

        return JsonResponse({
            "success": True,
            "message": "Account created successfully!"
        })

    return JsonResponse({
        "success": False,
        "message": "Invalid request"
    }, status=400)
def user_login(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:
            login(request, user)

            return JsonResponse({
                "success": True,
                "message": "Login successful!"
            })

        return JsonResponse({
            "success": False,
            "message": "Invalid username or password!"
        })

    return JsonResponse({
        "success": False,
        "message": "Invalid request"
    }, status=400)

def user_logout(request):
    if request.method == "POST":
        logout(request)

        return JsonResponse({
            "success": True,
            "message": "You have been logged out successfully!"
        })

    return JsonResponse({
        "success": False,
        "message": "Invalid request"
    }, status=400)
def my_wishlist(request):

    if not request.user.is_authenticated:
        return render(request, "wishlist.html", {
            "wishlist_items": [],
            "login_required": True
        })

    wishlist_items = Wishlist.objects.filter(
        user=request.user
    ).order_by("-added_at")

    return render(request, "wishlist.html", {
        "wishlist_items": wishlist_items,
        "login_required": False
    })
@csrf_exempt
def get_product_details(request):

    if request.method != "POST":
        return JsonResponse({
            "success": False,
            "message": "Invalid request"
        }, status=400)

    product_url = request.POST.get("product_url", "").strip()

    if not product_url.startswith(("https://", "http://")):
        return JsonResponse({
            "success": False,
            "message": "Please enter a valid product link."
        })

    allowed_domains = [
        "amazon.in",
        "www.amazon.in",
        "ikea.com",
        "www.ikea.com"
    ]

    from urllib.parse import urlparse

    domain = urlparse(product_url).hostname

    if domain not in allowed_domains:
        return JsonResponse({
            "success": False,
            "message": "Only Amazon India and IKEA links are supported."
        })
    try:
        response = requests.get(
            product_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-IN,en;q=0.9"
            },
            timeout=15
        )

        soup = BeautifulSoup(response.text, "html.parser")


        title_tag = soup.find("meta", property="og:title")
        image_tag = soup.find("meta", property="og:image")

        product_name = title_tag.get("content", "") if title_tag else ""
        product_image = image_tag.get("content", "") if image_tag else ""

        if not product_name:
            return JsonResponse({
                "success": False,
                "message": "Product details could not be fetched. Please try another link."
            })

        return JsonResponse({
            "success": True,
            "product_name": product_name,
            "product_image": product_image,
            "product_link": product_url
        })

    except requests.RequestException:
        return JsonResponse({
            "success": False,
            "message": "Unable to fetch product details."
        })
def add_to_wishlist(request):
    if request.method == "POST":

        if not request.user.is_authenticated:
            return JsonResponse({
                "success": False,
                "message": "Please login first!"
            })

        product_name = request.POST.get("product_name")
        product_image = request.POST.get("product_image")
        product_link = request.POST.get("product_link")

        if not product_name:
            return JsonResponse({
                "success": False,
                "message": "Product name is required!"
            })

        product_image = product_image or ""
        product_link = product_link or ""
        if product_image and not product_image.startswith(("https://", "http://")):
            product_image = ""
        if product_link and not product_link.startswith(("https://", "http://")):
            product_link = ""

        Wishlist.objects.get_or_create(
            user=request.user,
            product_name=product_name,
            defaults={
                "product_image": product_image,
                "product_link": product_link
            }
        )

        return JsonResponse({
            "success": True,
            "message": "Product added to your wishlist!"
        })

    return JsonResponse({
        "success": False,
        "message": "Invalid request"
    }, status=400)
def remove_from_wishlist(request, item_id):

    if request.method == "POST" and request.user.is_authenticated:

        Wishlist.objects.filter(
            id=item_id,
            user=request.user
        ).delete()

        return JsonResponse({
            "success": True,
            "message": "Product removed from wishlist!"
        })

    return JsonResponse({
        "success": False,
        "message": "Invalid request"
    }, status=400)