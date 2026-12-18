from . import realtime
from .models import Block, Notification, User

def blocked_ids(user):
    """Everyone I blocked plus everyone who blocked me."""
    a = Block.objects.filter(blocker=user).values_list('blocked_id', flat=True)
    b = Block.objects.filter(blocked=user).values_list('blocker_id', flat=True)
    return set(a) | set(b)

def notify_staff(title, message='', link='/dashboard/'):
    for u in User.objects.filter(is_staff=True, is_active=True):
        Notification.objects.create(user=u, title=title, message=message, link=link)

def broadcast(title, message='', link=''):
    users = list(User.objects.filter(is_active=True))
    Notification.objects.bulk_create([Notification(user=u, title=title, message=message, link=link) for u in users])
    for u in users:
        realtime.push_notification(u.pk, title, message, link)
    return len(users)
