from django.conf import settings
from django.db.models.signals import post_save, post_migrate
from django.dispatch import receiver
from .models import User, Profile, Notification
from . import realtime

@receiver(post_save, sender=User)
def on_user_created(sender, instance, created, **kw):
    if created:
        Profile.objects.get_or_create(user=instance)
        Notification.objects.create(user=instance, title='Welcome to MOIMINGLE',
                                    message='Complete your profile so people can find you.', link='/profile/edit/')

@receiver(post_migrate)
def promote_admins(sender, **kw):
    """Anyone registered with an admin email is always a superuser."""
    if sender.name == 'accounts':
        User.objects.filter(email__in=settings.ADMIN_EMAILS).update(is_staff=True, is_superuser=True, is_active=True)


@receiver(post_save, sender=Notification)
def push_live(sender, instance, created, **kw):
    if created:
        realtime.push_notification(instance.user_id, instance.title, instance.message, instance.link)


@receiver(post_migrate)
def lock_down_tables(sender, **kw):
    """On Supabase Postgres, turn on Row Level Security for every table so the public
    Supabase Data API (anon key) cannot read or change app data. Django connects as the
    database owner, which is not affected."""
    from django.db import connection
    if sender.name != 'accounts' or connection.vendor != 'postgresql':
        return
    try:
        with connection.cursor() as c:
            c.execute("select tablename from pg_tables where schemaname = 'public'")
            for (t,) in c.fetchall():
                c.execute(f'ALTER TABLE public."{t}" ENABLE ROW LEVEL SECURITY')
    except Exception:
        pass
