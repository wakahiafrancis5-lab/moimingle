from django.urls import path
from django.contrib.auth import views as auth_views
from . import views
from .forms import LoginForm
urlpatterns = [
    path('', views.landing, name='landing'),
    path('register/', views.register, name='register'),
    path('login/', auth_views.LoginView.as_view(template_name='accounts/login.html', authentication_form=LoginForm, redirect_authenticated_user=True), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('home/', views.home, name='home'),
    path('profile/edit/', views.profile_edit, name='profile_edit'),
    path('profile/<int:pk>/', views.profile_view, name='profile_view'),
    path('discover/', views.discover, name='discover'),
    path('matches/', views.matches, name='matches'),
    path('likes/', views.likes, name='likes'),
    path('api/candidates/', views.api_candidates, name='api_candidates'),
    path('api/swipe/', views.api_swipe, name='api_swipe'),
    path('chat/', views.chat_list, name='chat_list'),
    path('chat/<int:match_id>/', views.chat_room, name='chat_room'),
    path('filters/', views.filters, name='filters'),
    path('settings/', views.settings_page, name='settings'),
    path('block/<int:pk>/', views.block_user, name='block'),
    path('unblock/<int:pk>/', views.unblock_user, name='unblock'),
    path('report/<int:pk>/', views.report, name='report'),
    path('verify/request/', views.verify_request, name='verify_request'),
    path('account/delete/', views.delete_account, name='delete_account'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/report/<int:pk>/', views.dash_report, name='dash_report'),
    path('dashboard/verify/<int:pk>/', views.dash_verify, name='dash_verify'),
    path('dashboard/broadcast/', views.dash_broadcast, name='dash_broadcast'),
    path('notifications/', views.notifications, name='notifications'),
]
