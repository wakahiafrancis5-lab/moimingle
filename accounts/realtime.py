"""Helpers to push live events to a user's open browser tabs."""
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

def push_user(user_id, payload):
    try:
        layer = get_channel_layer()
        async_to_sync(layer.group_send)(f'user_{user_id}', {'type': 'push', 'payload': payload})
    except Exception:
        pass  # live push is a bonus, never break the request

def push_notification(user_id, title, message='', link=''):
    from .models import Notification
    unread = Notification.objects.filter(user_id=user_id, is_read=False).count()
    push_user(user_id, {'kind': 'notification', 'title': title, 'message': message, 'link': link, 'unread': unread})
