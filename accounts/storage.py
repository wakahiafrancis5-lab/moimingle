"""Stores uploaded files in a public Supabase Storage bucket.
The public URL of the file is what gets saved in the database, so nothing is kept on the server disk."""
import mimetypes, os, uuid
from urllib import request as urlrequest, error, parse
from django.conf import settings
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible

@deconstructible
class SupabaseStorage(Storage):
    def __init__(self):
        self.base = settings.SUPABASE_URL.rstrip('/')
        self.bucket = settings.SUPABASE_BUCKET
        self.key = settings.SUPABASE_SERVICE_KEY

    @property
    def _prefix(self):
        return f'{self.base}/storage/v1/object/public/{self.bucket}/'

    def _headers(self, ctype=None):
        h = {'Authorization': f'Bearer {self.key}', 'apikey': self.key}
        if ctype:
            h['Content-Type'] = ctype
        return h

    def get_available_name(self, name, max_length=None):
        folder, fname = os.path.split(name)
        ext = os.path.splitext(fname)[1].lower() or '.jpg'
        unique = f'{uuid.uuid4().hex}{ext}'
        return f'{folder}/{unique}' if folder else unique

    def _save(self, name, content):
        if hasattr(content, 'seek'):
            content.seek(0)
        data = content.read()
        ctype = mimetypes.guess_type(name)[0] or 'application/octet-stream'
        headers = self._headers(ctype)
        headers['x-upsert'] = 'true'
        req = urlrequest.Request(f'{self.base}/storage/v1/object/{self.bucket}/{parse.quote(name)}',
                                 data=data, method='POST', headers=headers)
        try:
            urlrequest.urlopen(req, timeout=40).read()
        except error.HTTPError as e:
            raise IOError(f'Supabase upload failed ({e.code}): {e.read()[:300]!r}')
        except error.URLError as e:
            raise IOError(f'Could not reach Supabase: {e.reason}')
        return self._prefix + parse.quote(name)   # this link is stored in the database

    def exists(self, name):
        return False

    def url(self, name):
        if not name:
            return ''
        if name.startswith('http'):
            return name
        return settings.MEDIA_URL + name          # old photos uploaded before Supabase was switched on

    def delete(self, name):
        if not name or not name.startswith(self._prefix):
            return
        path = name[len(self._prefix):]
        req = urlrequest.Request(f'{self.base}/storage/v1/object/{self.bucket}/{path}', method='DELETE', headers=self._headers())
        try:
            urlrequest.urlopen(req, timeout=20).read()
        except Exception:
            pass

    def size(self, name):
        return 0
