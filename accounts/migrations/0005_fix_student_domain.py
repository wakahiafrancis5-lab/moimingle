from django.db import migrations

OLD = '@students.mu.ke'
NEW = '@students.mu.ac.ke'

def fix(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    for u in User.objects.filter(email__iendswith=OLD):
        new = u.email[:-len(OLD)].lower() + NEW
        if User.objects.filter(email__iexact=new).exists():
            continue
        u.email = new
        u.username = new
        u.save(update_fields=['email', 'username'])

class Migration(migrations.Migration):
    dependencies = [('accounts', '0004_profile_last_seen_message')]
    operations = [migrations.RunPython(fix, migrations.RunPython.noop)]
