from django.contrib import admin
from .models import Contact, Review, Consultation, Newsletter, Wishlist, RoomPhoto, SavedDesign


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'subject', 'created_at')
    search_fields = ('name', 'email', 'subject')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('name', 'rating', 'created_at')
    list_filter = ('rating',)


@admin.register(Consultation)
class ConsultationAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'phone', 'room_type', 'budget', 'preferred_date', 'preferred_time')
    search_fields = ('name', 'email', 'phone')
    list_filter = ('room_type', 'budget', 'preferred_date')


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    list_display = ('email', 'subscribed_at')
    search_fields = ('email',)


@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ('user', 'product_name', 'added_at')
    search_fields = ('user__username', 'product_name')


@admin.register(RoomPhoto)
class RoomPhotoAdmin(admin.ModelAdmin):
    list_display = ('user', 'room_type', 'uploaded_at')
    list_filter = ('room_type',)
    search_fields = ('user__username',)


@admin.register(SavedDesign)
class SavedDesignAdmin(admin.ModelAdmin):
    list_display = ('user', 'room_type', 'style', 'mode', 'is_favourite', 'created_at')
    list_filter = ('style', 'mode', 'is_favourite')
    search_fields = ('user__username',)
