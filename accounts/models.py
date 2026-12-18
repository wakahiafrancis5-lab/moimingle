from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone

class User(AbstractUser):
    """Username is the student's email, so people log in with email."""
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=120)

    def __str__(self):
        return self.full_name or self.email

INTERESTS = ['Music','Football','Gym','Movies','Books','Gaming','Travel','Cooking','Dancing','Art',
             'Tech','Faith','Hiking','Photography','Anime','Poetry','Business','Fashion','Basketball','Volunteering']

class Profile(models.Model):
    GENDERS = [('M', 'Man'), ('F', 'Woman'), ('O', 'Other')]
    INTERESTED = [('M', 'Men'), ('F', 'Women'), ('E', 'Everyone')]
    YEARS = [(1, 'Year 1'), (2, 'Year 2'), (3, 'Year 3'), (4, 'Year 4'), (5, 'Year 5'), (6, 'Year 6'), (7, 'Postgraduate')]
    GOALS = [('serious', 'A serious relationship'), ('casual', 'Something casual'),
             ('friends', 'New friends first'), ('unsure', 'Still figuring it out')]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    photo1 = models.ImageField(upload_to='profiles/', blank=True, max_length=500)
    photo2 = models.ImageField(upload_to='profiles/', blank=True, max_length=500)
    photo3 = models.ImageField(upload_to='profiles/', blank=True, max_length=500)
    age = models.PositiveSmallIntegerField(null=True, blank=True)
    gender = models.CharField(max_length=1, choices=GENDERS, blank=True)
    interested_in = models.CharField(max_length=1, choices=INTERESTED, blank=True)
    course = models.CharField(max_length=120, blank=True)
    year = models.PositiveSmallIntegerField(choices=YEARS, null=True, blank=True)
    bio = models.TextField(max_length=400, blank=True)
    looking_for = models.CharField(max_length=10, choices=GOALS, blank=True)
    hometown = models.CharField(max_length=80, blank=True)
    interests = models.CharField(max_length=300, blank=True)  # comma separated
    updated = models.DateTimeField(auto_now=True)
    last_seen = models.DateTimeField(null=True, blank=True)
    verified = models.BooleanField(default=False)
    verify_requested = models.BooleanField(default=False)
    pref_min_age = models.PositiveSmallIntegerField(default=18)
    pref_max_age = models.PositiveSmallIntegerField(default=60)
    pref_year = models.PositiveSmallIntegerField(choices=YEARS, null=True, blank=True)
    pref_course = models.CharField(max_length=80, blank=True)

    @property
    def interest_list(self):
        return [i for i in self.interests.split(',') if i]

    @property
    def photos(self):
        return [p for p in (self.photo1, self.photo2, self.photo3) if p]

    @property
    def main_photo(self):
        return self.photo1 or self.photo2 or self.photo3 or None

    @property
    def is_complete(self):
        return all([self.photo1, self.age, self.gender, self.interested_in, self.course, self.year, self.bio])

    @property
    def completeness(self):
        checks = [self.photo1, self.photo2, self.age, self.gender, self.interested_in, self.course,
                  self.year, self.bio, self.looking_for, self.hometown, self.interests]
        return int(100 * sum(1 for c in checks if c) / len(checks))

    def __str__(self):
        return f'Profile of {self.user}'

class Ad(models.Model):
    title = models.CharField(max_length=80)
    text = models.CharField(max_length=200, blank=True)
    image = models.ImageField(upload_to='ads/', blank=True, max_length=500)
    link_url = models.URLField(blank=True, help_text='Where the ad takes people when tapped')
    sponsor = models.CharField(max_length=80, blank=True)
    active = models.BooleanField(default=True)
    start = models.DateTimeField(default=timezone.now)
    end = models.DateTimeField(null=True, blank=True, help_text='Leave empty to run until you switch it off')
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']

    def __str__(self):
        return self.title

    @classmethod
    def running(cls):
        now = timezone.now()
        return cls.objects.filter(active=True, start__lte=now).filter(models.Q(end__isnull=True) | models.Q(end__gte=now))

class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=100)
    message = models.CharField(max_length=300, blank=True)
    link = models.CharField(max_length=200, blank=True, help_text='Optional page, e.g. /home/')
    is_read = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']

    def __str__(self):
        return f'{self.title} -> {self.user}'


class Swipe(models.Model):
    ACTIONS = [('like', 'Like'), ('pass', 'Pass'), ('super', 'Super like')]
    from_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='swipes_made')
    to_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='swipes_received')
    action = models.CharField(max_length=5, choices=ACTIONS)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('from_user', 'to_user')
        ordering = ['-created']

    def __str__(self):
        return f'{self.from_user} {self.action} {self.to_user}'

class Match(models.Model):
    user1 = models.ForeignKey(User, on_delete=models.CASCADE, related_name='matches_as_1')
    user2 = models.ForeignKey(User, on_delete=models.CASCADE, related_name='matches_as_2')
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user1', 'user2')
        ordering = ['-created']
        verbose_name_plural = 'matches'

    def other(self, user):
        return self.user2 if self.user1_id == user.id else self.user1

    def __str__(self):
        return f'{self.user1} + {self.user2}'


class Message(models.Model):
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    text = models.TextField(max_length=1000)
    created = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['created']

    def __str__(self):
        return f'{self.sender}: {self.text[:30]}'


class Block(models.Model):
    blocker = models.ForeignKey(User, on_delete=models.CASCADE, related_name='blocks_made')
    blocked = models.ForeignKey(User, on_delete=models.CASCADE, related_name='blocks_received')
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('blocker', 'blocked')

    def __str__(self):
        return f'{self.blocker} blocked {self.blocked}'

class Report(models.Model):
    REASONS = [('fake', 'Fake profile or catfishing'), ('harass', 'Harassment or abuse'),
               ('inappropriate', 'Inappropriate photos or messages'), ('scam', 'Scam or asking for money'),
               ('underage', 'Appears to be under 18'), ('other', 'Something else')]
    reporter = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reports_made')
    reported = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reports_received')
    reason = models.CharField(max_length=15, choices=REASONS)
    details = models.TextField(max_length=500, blank=True)
    status = models.CharField(max_length=10, default='open', choices=[('open', 'Open'), ('resolved', 'Resolved')])
    handled_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='reports_handled')
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']

    def __str__(self):
        return f'{self.reporter} reported {self.reported} ({self.get_reason_display()})'
