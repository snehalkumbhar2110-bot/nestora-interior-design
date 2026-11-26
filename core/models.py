import os
import uuid

from django.db import models
from django.contrib.auth.models import User

class Contact(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Review(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    rating = models.IntegerField()
    review = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Consultation(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=15)
    room_type = models.CharField(max_length=100)
    budget = models.CharField(max_length=100)
    preferred_date = models.DateField()
    preferred_time = models.CharField(max_length=20, blank=True, default='')
    user = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='consultations',
    )
    message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Newsletter(models.Model):
    email = models.EmailField(unique=True)
    subscribed_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.email

    from django.contrib.auth.models import User


class Wishlist(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    product_name = models.CharField(max_length=200)
    product_image = models.URLField(blank=True)
    product_link = models.URLField(blank=True)
    added_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.user.username + " - " + self.product_name


# ---------------------------------------------------------------------------
# Room photos and saved designs (private to each user)
# ---------------------------------------------------------------------------

def room_photo_path(instance, filename):
    # Random file name: never trust the name the browser sent.
    return f"room_photos/user_{instance.user_id}/{uuid.uuid4().hex}.jpg"


def design_result_path(instance, filename):
    return f"designs/user_{instance.user_id}/{uuid.uuid4().hex}.jpg"


class RoomPhoto(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='room_photos')
    room_type = models.CharField(max_length=30)
    image = models.ImageField(upload_to=room_photo_path)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.room_type} photo"

    def delete(self, *args, **kwargs):
        # Remove the files from disk as well as the database rows.
        paths = [self.image.name] + [d.result_image.name for d in self.designs.all()]
        storage = self.image.storage
        result = super().delete(*args, **kwargs)
        for name in paths:
            if name:
                storage.delete(name)
        return result


class SavedDesign(models.Model):
    MODE_PREVIEW = 'preview'
    MODE_AI = 'ai'
    MODE_CHOICES = [
        (MODE_PREVIEW, 'Colour & mood preview'),
        (MODE_AI, 'Local AI image'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='saved_designs')
    photo = models.ForeignKey(RoomPhoto, on_delete=models.CASCADE, related_name='designs')
    room_type = models.CharField(max_length=30)
    style = models.CharField(max_length=30)
    colour = models.CharField(max_length=7, blank=True)
    budget = models.PositiveIntegerField(null=True, blank=True)
    preferences = models.CharField(max_length=200, blank=True)
    result_image = models.ImageField(upload_to=design_result_path)
    mode = models.CharField(max_length=10, choices=MODE_CHOICES, default=MODE_PREVIEW)
    is_favourite = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.style} {self.room_type}"

    def delete(self, *args, **kwargs):
        name = self.result_image.name
        storage = self.result_image.storage
        result = super().delete(*args, **kwargs)
        if name:
            storage.delete(name)
        return result
