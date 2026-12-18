from django import forms
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from .models import User, Profile, Ad, Notification

admin.site.site_header = 'MOIMINGLE Admin'
admin.site.site_title = 'MOIMINGLE Admin'
admin.site.index_title = 'Manage users, ads and notifications'

class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False

@admin.register(User)
class MUserAdmin(UserAdmin):
    list_display = ('email', 'full_name', 'is_active', 'is_staff', 'date_joined')
    list_filter = ('is_active', 'is_staff', 'date_joined')
    search_fields = ('email', 'full_name')
    ordering = ('-date_joined',)
    fieldsets = UserAdmin.fieldsets + (('MOIMINGLE', {'fields': ('full_name',)}),)
    inlines = [ProfileInline]
    actions = ['suspend', 'reinstate']

    @admin.action(description='Suspend selected users (they cannot log in)')
    def suspend(self, request, qs):
        n = qs.exclude(is_superuser=True).update(is_active=False)
        self.message_user(request, f'{n} user(s) suspended.')

    @admin.action(description='Reinstate selected users')
    def reinstate(self, request, qs):
        self.message_user(request, f'{qs.update(is_active=True)} user(s) reinstated.')

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'age', 'gender', 'course', 'year', 'verified', 'verify_requested', 'updated')
    list_editable = ('verified',)
    list_filter = ('gender', 'interested_in', 'year')
    search_fields = ('user__email', 'user__full_name', 'course')
    actions = ['approve_verification']

    @admin.action(description='Approve verification (give blue check)')
    def approve_verification(self, request, qs):
        for p in qs:
            p.verified, p.verify_requested = True, False
            p.save()
            Notification.objects.create(user=p.user, title='You are verified!', message='Your profile now has the verified badge.', link=f'/profile/{p.user_id}/')
        self.message_user(request, f'{qs.count()} profile(s) verified.')

@admin.register(Ad)
class AdAdmin(admin.ModelAdmin):
    list_display = ('title', 'sponsor', 'active', 'start', 'end')
    list_filter = ('active',)
    list_editable = ('active',)
    search_fields = ('title', 'sponsor')

class NotificationAdminForm(forms.ModelForm):
    send_to_all = forms.BooleanField(required=False, label='Send to ALL users',
                                     help_text='Tick this to send the message to every active user. Then you can leave User empty.')
    class Meta:
        model = Notification
        fields = ['send_to_all', 'user', 'title', 'message', 'link']
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields['user'].required = False
    def clean(self):
        d = super().clean()
        if not d.get('send_to_all') and not d.get('user'):
            raise forms.ValidationError('Pick a user, or tick "Send to ALL users".')
        return d

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    form = NotificationAdminForm
    list_display = ('title', 'user', 'is_read', 'created')
    list_filter = ('is_read', 'created')
    search_fields = ('title', 'message', 'user__email')

    def save_model(self, request, obj, form, change):
        if form.cleaned_data.get('send_to_all') and not change:
            obj.user = request.user
            obj.save()
            others = User.objects.filter(is_active=True).exclude(pk=request.user.pk)
            Notification.objects.bulk_create([Notification(user=u, title=obj.title, message=obj.message, link=obj.link) for u in others])
            from . import realtime
            for u in others:
                realtime.push_notification(u.pk, obj.title, obj.message, obj.link)
            messages.success(request, f'Sent to {others.count() + 1} users.')
        else:
            super().save_model(request, obj, form, change)


from .models import Swipe, Match

@admin.register(Swipe)
class SwipeAdmin(admin.ModelAdmin):
    list_display = ('from_user', 'action', 'to_user', 'created')
    list_filter = ('action', 'created')
    search_fields = ('from_user__email', 'to_user__email')

@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ('user1', 'user2', 'created')
    search_fields = ('user1__email', 'user2__email')


from .models import Message

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('sender', 'short', 'match', 'created', 'read_at')
    search_fields = ('sender__email', 'text')
    def short(self, obj):
        return obj.text[:50]


from .models import Block, Report

@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ('reported', 'reason', 'reporter', 'status', 'created')
    list_filter = ('status', 'reason', 'created')
    search_fields = ('reported__email', 'reporter__email', 'details')
    actions = ['resolve', 'suspend_reported']

    @admin.action(description='Mark selected reports as resolved')
    def resolve(self, request, qs):
        qs.update(status='resolved', handled_by=request.user)

    @admin.action(description='Suspend the reported users and resolve')
    def suspend_reported(self, request, qs):
        for r in qs:
            if not r.reported.is_superuser:
                r.reported.is_active = False
                r.reported.save(update_fields=['is_active'])
        qs.update(status='resolved', handled_by=request.user)

@admin.register(Block)
class BlockAdmin(admin.ModelAdmin):
    list_display = ('blocker', 'blocked', 'created')
    search_fields = ('blocker__email', 'blocked__email')
