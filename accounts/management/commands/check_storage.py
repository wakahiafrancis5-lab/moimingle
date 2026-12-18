import base64, urllib.request
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==')

class Command(BaseCommand):
    help = 'Uploads a tiny test image to check your Supabase keys.'
    def handle(self, *a, **kw):
        if not settings.USE_SUPABASE:
            self.stdout.write('Supabase is NOT configured. Photos are saved on this computer (media folder).')
            self.stdout.write('Run setup_supabase.bat to connect Supabase.')
            return
        self.stdout.write(f'Supabase bucket: {settings.SUPABASE_BUCKET}')
        try:
            name = default_storage.save('tests/ping.png', ContentFile(PNG))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Upload FAILED: {e}'))
            self.stdout.write('Check: URL, service_role key (not anon key), and that the bucket name is exact.')
            return
        url = default_storage.url(name)
        self.stdout.write(f'Uploaded. Link that would be stored in the database:\n  {url}')
        try:
            code = urllib.request.urlopen(url, timeout=20).status
            self.stdout.write(self.style.SUCCESS('Public link works (HTTP %s). Supabase is ready.' % code))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Uploaded, but the public link failed: {e}'))
            self.stdout.write('Make sure the bucket is set to PUBLIC in Supabase.')
        default_storage.delete(name)
