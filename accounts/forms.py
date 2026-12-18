from django import forms
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm
from .models import User

class RegisterForm(forms.Form):
    full_name = forms.CharField(max_length=120, label='Full name')
    email = forms.EmailField(label='Student email')
    password1 = forms.CharField(widget=forms.PasswordInput, label='Password', min_length=6)
    password2 = forms.CharField(widget=forms.PasswordInput, label='Confirm password')

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        allowed = email.endswith('@' + settings.STUDENT_EMAIL_DOMAIN) or email in settings.ADMIN_EMAILS
        if not allowed:
            raise forms.ValidationError(f'MOIMINGLE is only for Moi University students. Use your @{settings.STUDENT_EMAIL_DOMAIN} email.')
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists. Log in instead.')
        return email

    def clean(self):
        data = super().clean()
        if data.get('password1') and data.get('password1') != data.get('password2'):
            self.add_error('password2', 'Passwords do not match.')
        return data

    def save(self):
        d = self.cleaned_data
        user = User(username=d['email'], email=d['email'], full_name=d['full_name'])
        if d['email'] in settings.ADMIN_EMAILS:
            user.is_staff = user.is_superuser = True
        user.set_password(d['password1'])
        user.save()
        return user

class LoginForm(AuthenticationForm):
    username = forms.EmailField(label='Student email')
    def clean_username(self):
        return self.cleaned_data['username'].strip().lower()


# ---------- Profile ----------
import io
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile
from PIL import Image
from .models import Profile, INTERESTS

def _shrink(upload):
    img = Image.open(upload)
    img = img.convert('RGB')
    img.thumbnail((1200, 1600))
    buf = io.BytesIO()
    img.save(buf, 'JPEG', quality=85)
    return ContentFile(buf.getvalue(), name=upload.name.rsplit('.', 1)[0] + '.jpg')

class ProfileForm(forms.ModelForm):
    full_name = forms.CharField(max_length=120, label='Your name')
    interests = forms.MultipleChoiceField(choices=[(i, i) for i in INTERESTS], widget=forms.CheckboxSelectMultiple, required=False, label='Interests (pick up to 8)')

    class Meta:
        model = Profile
        fields = ['photo1', 'photo2', 'photo3', 'age', 'gender', 'interested_in', 'course', 'year', 'bio', 'looking_for', 'hometown']
        labels = {'photo1': 'Main photo', 'photo2': 'Photo 2', 'photo3': 'Photo 3', 'interested_in': 'Show me', 'year': 'Year of study',
                  'looking_for': "I'm looking for", 'hometown': 'Hometown'}
        widgets = {'bio': forms.Textarea(attrs={'rows': 4, 'maxlength': 400, 'placeholder': 'Say something that makes people want to message you.'}),
                   'photo1': forms.FileInput(attrs={'accept': 'image/*'}), 'photo2': forms.FileInput(attrs={'accept': 'image/*'}),
                   'photo3': forms.FileInput(attrs={'accept': 'image/*'})}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        inst = self.instance
        self._orig = {n: getattr(inst, n).name for n in ('photo1', 'photo2', 'photo3') if getattr(inst, n)}
        self.fields['full_name'].initial = inst.user.full_name
        self.fields['interests'].initial = inst.interest_list
        for f in ('gender', 'interested_in', 'year', 'looking_for'):
            self.fields[f].choices = [('', 'Choose...')] + list(self.fields[f].choices)[1:] if self.fields[f].choices[0][0] == '' else [('', 'Choose...')] + list(self.fields[f].choices)
        for f in ('age', 'gender', 'interested_in', 'course', 'year', 'bio'):
            self.fields[f].required = True
        self.fields['photo1'].required = not bool(inst.photo1)
        self.order_fields(['full_name', 'photo1', 'photo2', 'photo3', 'age', 'gender', 'interested_in', 'course', 'year', 'hometown', 'looking_for', 'bio', 'interests'])

    def clean_age(self):
        age = self.cleaned_data['age']
        if age < 18 or age > 45:
            raise forms.ValidationError('You must be 18 or older to use MOIMINGLE.')
        return age

    def clean_interests(self):
        v = self.cleaned_data['interests']
        if len(v) > 8:
            raise forms.ValidationError('Pick up to 8 interests.')
        return v

    def _clean_photo(self, name):
        f = self.cleaned_data.get(name)
        if isinstance(f, UploadedFile):
            if f.size > 8 * 1024 * 1024:
                raise forms.ValidationError('Photo must be under 8 MB.')
            try:
                Image.open(f).verify(); f.seek(0)
            except Exception:
                raise forms.ValidationError('That file is not a valid image.')
        return f
    clean_photo1 = lambda self: self._clean_photo('photo1')
    clean_photo2 = lambda self: self._clean_photo('photo2')
    clean_photo3 = lambda self: self._clean_photo('photo3')

    def save(self, commit=True):
        p = super().save(commit=False)
        old = []
        for n in ('photo1', 'photo2', 'photo3'):
            f = self.cleaned_data.get(n)
            if isinstance(f, UploadedFile):
                if self._orig.get(n):
                    old.append((n, self._orig[n]))
                setattr(p, n, _shrink(f))
        p.interests = ','.join(self.cleaned_data['interests'])
        p.user.full_name = self.cleaned_data['full_name']
        p.user.save()
        p.save()
        for n, name in old:   # remove replaced photos from storage
            try:
                p._meta.get_field(n).storage.delete(name)
            except Exception:
                pass
        return p


class FilterForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['pref_min_age', 'pref_max_age', 'pref_year', 'pref_course']
        labels = {'pref_min_age': 'Youngest', 'pref_max_age': 'Oldest', 'pref_year': 'Year of study', 'pref_course': 'Course contains'}
        widgets = {'pref_course': forms.TextInput(attrs={'placeholder': 'e.g. Computer, Law, Nursing'})}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields['pref_year'].choices = [('', 'Any year')] + list(Profile.YEARS)
        self.fields['pref_year'].required = False
        self.fields['pref_course'].required = False

    def clean(self):
        d = super().clean()
        lo, hi = d.get('pref_min_age'), d.get('pref_max_age')
        if lo is not None and hi is not None:
            if lo < 18 or hi > 60:
                raise forms.ValidationError('Ages must be between 18 and 60.')
            if lo > hi:
                raise forms.ValidationError('Youngest cannot be older than oldest.')
        return d
