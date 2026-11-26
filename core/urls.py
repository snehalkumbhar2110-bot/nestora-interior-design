from django.urls import path
from . import views, features

urlpatterns = [
    path('', views.home, name='home'),
    path('chat', views.chat, name='chat'),
    path('contact/', views.contact, name='contact'),
    path('review/', views.review, name='review'),
    path('consultation/', views.consultation, name='consultation'),
    path('newsletter/', views.newsletter, name='newsletter'),
    path('signup/', views.signup, name='signup'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('wishlist/add/', views.add_to_wishlist, name='add_to_wishlist'),
    path('wishlist/', views.my_wishlist, name='my_wishlist'),
    path('wishlist/product-details/', views.get_product_details, name='get_product_details'),
    path(
    'wishlist/remove/<int:item_id>/',
    views.remove_from_wishlist,
    name='remove_from_wishlist',
),

    # ---- Nestora upgrade features ----
    path('studio/', features.studio, name='studio'),
    path('studio/generate/', features.studio_generate, name='studio_generate'),
    path('design/<int:pk>/', features.design_detail, name='design_detail'),
    path('design/<int:pk>/compare/', features.design_compare, name='design_compare'),
    path('design/<int:pk>/style/<str:style>/', features.design_style_preview, name='design_style_preview'),
    path('design/<int:pk>/favourite/', features.design_favourite, name='design_favourite'),
    path('design/<int:pk>/delete/', features.design_delete, name='design_delete'),
    path('photo/<int:pk>/delete/', features.photo_delete, name='photo_delete'),
    path('gallery/', features.gallery, name='gallery'),
    path('dashboard/', features.dashboard, name='dashboard'),
    path('budget-planner/', features.budget_planner, name='budget_planner'),
    path('colour-palette/', features.colour_palette, name='colour_palette'),
    path('recommendations/', features.recommendations, name='recommendations'),
    path('private-media/<str:kind>/<int:pk>/', features.private_media, name='private_media'),
]
