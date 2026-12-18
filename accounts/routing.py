from django.urls import path
from . import consumers
websocket_urlpatterns = [
    path('ws/notify/', consumers.NotifyConsumer.as_asgi()),
    path('ws/chat/<int:match_id>/', consumers.ChatConsumer.as_asgi()),
]
