import asyncio
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.db.models import Q
from django.utils import timezone

ONLINE = {}  # user_id -> number of open tabs

def _first(u):
    return (u.full_name or u.email).split()[0]

class NotifyConsumer(AsyncJsonWebsocketConsumer):
    """One per open tab. Delivers alerts, chat pings and online/offline status."""
    group = None

    async def connect(self):
        self.user = self.scope.get('user')
        if not self.user or not self.user.is_authenticated:
            await self.close()
            return
        self.group = f'user_{self.user.id}'
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()
        was_offline = ONLINE.get(self.user.id, 0) == 0
        ONLINE[self.user.id] = ONLINE.get(self.user.id, 0) + 1
        if was_offline:
            await self._presence(True)

    async def disconnect(self, code):
        if not self.group:
            return
        await self.channel_layer.group_discard(self.group, self.channel_name)
        uid = self.user.id
        ONLINE[uid] = max(0, ONLINE.get(uid, 1) - 1)
        if ONLINE[uid] == 0:
            asyncio.ensure_future(self._go_offline(uid))

    async def _go_offline(self, uid):
        await asyncio.sleep(4)  # page navigation reconnects quickly; don't flicker
        if ONLINE.get(uid, 0) == 0:
            ONLINE.pop(uid, None)
            await self._touch_last_seen(uid)
            await self._presence(False)

    async def _presence(self, online):
        for pid in await self._partners():
            await self.channel_layer.group_send(f'user_{pid}', {'type': 'push', 'payload': {'kind': 'presence', 'user_id': self.user.id, 'online': online}})

    async def push(self, event):
        await self.send_json(event['payload'])

    @database_sync_to_async
    def _partners(self):
        from .models import Match
        ids = set()
        for a, b in Match.objects.filter(Q(user1=self.user) | Q(user2=self.user)).values_list('user1_id', 'user2_id'):
            ids.add(b if a == self.user.id else a)
        return ids

    @database_sync_to_async
    def _touch_last_seen(self, uid):
        from .models import Profile
        Profile.objects.filter(user_id=uid).update(last_seen=timezone.now())


class ChatConsumer(AsyncJsonWebsocketConsumer):
    group = None

    async def connect(self):
        self.user = self.scope.get('user')
        if not self.user or not self.user.is_authenticated:
            await self.close()
            return
        self.match_id = self.scope['url_route']['kwargs']['match_id']
        self.other_id = await self._other_id()
        if not self.other_id:
            await self.close(code=4403)
            return
        if await self._blocked():
            await self.close(code=4403)
            return
        self.group = f'chat_{self.match_id}'
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if self.group:
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive_json(self, content, **kw):
        kind = content.get('type')
        if kind == 'message':
            text = (content.get('text') or '').strip()[:1000]
            if not text:
                return
            if await self._blocked():
                await self.send_json({'type': 'blocked'})
                return
            msg = await self._save(text)
            await self.channel_layer.group_send(self.group, {'type': 'chat.event', 'payload': {
                'type': 'message', 'id': msg['id'], 'sender': self.user.id, 'text': text, 'time': msg['time']}})
            await self.channel_layer.group_send(f'user_{self.other_id}', {'type': 'push', 'payload': {
                'kind': 'message', 'match_id': self.match_id, 'from': _first(self.user), 'text': text[:80], 'unread': await self._unread_for(self.other_id)}})
        elif kind == 'typing':
            await self.channel_layer.group_send(self.group, {'type': 'chat.event', 'payload': {
                'type': 'typing', 'sender': self.user.id, 'typing': bool(content.get('typing'))}})
        elif kind == 'read':
            ids = await self._mark_read()
            if ids:
                await self.channel_layer.group_send(self.group, {'type': 'chat.event', 'payload': {
                    'type': 'read', 'reader': self.user.id, 'ids': ids}})

    async def chat_event(self, event):
        await self.send_json(event['payload'])

    @database_sync_to_async
    def _other_id(self):
        from .models import Match
        m = Match.objects.filter(Q(user1=self.user) | Q(user2=self.user), pk=self.match_id).first()
        if not m:
            return None
        return m.user2_id if m.user1_id == self.user.id else m.user1_id

    @database_sync_to_async
    def _blocked(self):
        from .utils import blocked_ids
        return self.other_id in blocked_ids(self.user)

    @database_sync_to_async
    def _save(self, text):
        from .models import Message
        m = Message.objects.create(match_id=self.match_id, sender=self.user, text=text)
        return {'id': m.id, 'time': timezone.localtime(m.created).strftime('%H:%M')}

    @database_sync_to_async
    def _mark_read(self):
        from .models import Message
        qs = Message.objects.filter(match_id=self.match_id, read_at__isnull=True).exclude(sender=self.user)
        ids = list(qs.values_list('id', flat=True))
        if ids:
            Message.objects.filter(id__in=ids).update(read_at=timezone.now())
        return ids

    @database_sync_to_async
    def _unread_for(self, uid):
        from .models import Message
        return Message.objects.filter(read_at__isnull=True).filter(Q(match__user1_id=uid) | Q(match__user2_id=uid)).exclude(sender_id=uid).count()
