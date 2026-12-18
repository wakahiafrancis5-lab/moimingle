from django.db.models import Q
from .models import Message

def unread(request):
    u = request.user
    if not u.is_authenticated:
        return {}
    msgs = (Message.objects.filter(read_at__isnull=True).filter(Q(match__user1=u) | Q(match__user2=u))
            .exclude(sender=u).count())
    return {'unread_count': u.notifications.filter(is_read=False).count(), 'msg_unread': msgs}
