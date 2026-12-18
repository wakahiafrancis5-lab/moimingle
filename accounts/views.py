from django.contrib import messages
from django.contrib.auth import login, logout
from django.http import Http404
from .utils import blocked_ids, notify_staff, broadcast
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from .forms import RegisterForm, ProfileForm
from .models import Profile, Ad, User

def landing(request):
    if request.user.is_authenticated:
        return redirect('home')
    return render(request, 'landing.html')

def register(request):
    if request.user.is_authenticated:
        return redirect('home')
    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f'Welcome to MOIMINGLE, {user.full_name.split()[0]}! Let\'s set up your profile.')
        return redirect('profile_edit')
    return render(request, 'accounts/register.html', {'form': form})

def _profile(user):
    return Profile.objects.get_or_create(user=user)[0]

@login_required
def home(request):
    profile = _profile(request.user)
    if not profile.is_complete:
        messages.info(request, 'Finish your profile to start matching.')
        return redirect('profile_edit')
    return render(request, 'home.html', {
        'profile': profile,
        'ads': Ad.running()[:5],
        'recent': request.user.notifications.all()[:4],
        'match_count': Match.objects.filter(Q(user1=request.user) | Q(user2=request.user)).count(),
        'like_count': Swipe.objects.filter(to_user=request.user, action__in=('like', 'super')).exclude(
            from_user_id__in=Swipe.objects.filter(from_user=request.user).values_list('to_user_id', flat=True)).count(),
    })

@login_required
def profile_edit(request):
    profile = _profile(request.user)
    form = ProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Profile saved.')
        return redirect('profile_view', pk=request.user.pk)
    return render(request, 'accounts/profile_edit.html', {'form': form, 'profile': profile})

@login_required
def profile_view(request, pk):
    owner = get_object_or_404(User, pk=pk, is_active=True)
    if owner.pk != request.user.pk and owner.pk in blocked_ids(request.user):
        raise Http404
    mine = Swipe.objects.filter(from_user=request.user, to_user=owner).first()
    match_obj = Match.objects.filter(Q(user1=request.user, user2=owner) | Q(user1=owner, user2=request.user)).first()
    is_match = match_obj
    return render(request, 'accounts/profile_view.html', {'owner': owner, 'p': _profile(owner), 'is_me': owner == request.user,
                                                         'my_swipe': mine, 'is_match': is_match})

@login_required
def notifications(request):
    items = list(request.user.notifications.all()[:60])
    request.user.notifications.filter(is_read=False).update(is_read=True)
    return render(request, 'accounts/notifications.html', {'items': items})


# ---------- Stage 3: discover, swipe, match ----------
import json
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import Swipe, Match, Notification

SUPER_PER_DAY = 3
POSITIVE = ('like', 'super')

def first_name(u):
    return (u.full_name or u.email).split()[0]

def candidates_qs(user):
    p = _profile(user)
    swiped = Swipe.objects.filter(from_user=user).values_list('to_user_id', flat=True)
    qs = (User.objects.filter(is_active=True, profile__age__isnull=False)
          .exclude(pk=user.pk).exclude(pk__in=swiped)
          .exclude(profile__photo1='').exclude(profile__gender='').exclude(profile__bio=''))
    if p.interested_in in ('M', 'F'):
        qs = qs.filter(profile__gender=p.interested_in)
    qs = qs.filter(Q(profile__interested_in='E') | Q(profile__interested_in=p.gender))
    qs = qs.exclude(pk__in=blocked_ids(user)).filter(profile__age__gte=p.pref_min_age, profile__age__lte=p.pref_max_age)
    if p.pref_year:
        qs = qs.filter(profile__year=p.pref_year)
    if p.pref_course:
        qs = qs.filter(profile__course__icontains=p.pref_course)
    return qs.select_related('profile').order_by('?')

def user_card(u):
    p = u.profile
    return {'id': u.id, 'name': first_name(u), 'age': p.age, 'course': p.course,
            'year': p.get_year_display() if p.year else '', 'bio': p.bio, 'hometown': p.hometown,
            'looking_for': p.get_looking_for_display() if p.looking_for else '',
            'interests': p.interest_list, 'verified': p.verified, 'photos': [ph.url for ph in p.photos]}

def supers_left(user):
    start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    used = Swipe.objects.filter(from_user=user, action='super', created__gte=start).count()
    return max(0, SUPER_PER_DAY - used)

@login_required
def discover(request):
    if not _profile(request.user).is_complete:
        return redirect('profile_edit')
    return render(request, 'accounts/discover.html', {'supers_left': supers_left(request.user)})

@login_required
def api_candidates(request):
    users = list(candidates_qs(request.user)[:10])
    return JsonResponse({'users': [user_card(u) for u in users], 'supers_left': supers_left(request.user)})

@login_required
@require_POST
def api_swipe(request):
    try:
        data = json.loads(request.body)
        target = User.objects.get(pk=int(data['user_id']), is_active=True)
        action = data['action']
        assert action in ('like', 'pass', 'super')
    except Exception:
        return JsonResponse({'error': 'Bad request'}, status=400)
    me = request.user
    if target.pk in blocked_ids(me):
        return JsonResponse({'error': 'This person is not available'}, status=400)
    if target == me:
        return JsonResponse({'error': 'You cannot swipe on yourself'}, status=400)
    if Swipe.objects.filter(from_user=me, to_user=target).exists():
        return JsonResponse({'ok': True, 'matched': False, 'dup': True, 'supers_left': supers_left(me)})
    if action == 'super' and supers_left(me) <= 0:
        return JsonResponse({'error': f'You used all {SUPER_PER_DAY} super likes today. They refill tomorrow.'}, status=400)
    Swipe.objects.create(from_user=me, to_user=target, action=action)
    matched = False
    if action in POSITIVE:
        mutual = Swipe.objects.filter(from_user=target, to_user=me, action__in=POSITIVE).exists()
        if mutual:
            a, b = sorted([me, target], key=lambda u: u.pk)
            m, _ = Match.objects.get_or_create(user1=a, user2=b)
            matched = True
            Notification.objects.create(user=target, title=f"It's a match with {first_name(me)}!",
                                        message='You both swiped right. Say hi!', link=f'/chat/{m.pk}/')
            Notification.objects.create(user=me, title=f"It's a match with {first_name(target)}!",
                                        message='You both swiped right. Say hi!', link=f'/chat/{m.pk}/')
        else:
            if action == 'super':
                Notification.objects.create(user=target, title=f'{first_name(me)} super liked you',
                                            message='They really want to meet you. Take a look.', link=f'/profile/{me.pk}/')
            else:
                Notification.objects.create(user=target, title=f"{first_name(me)} thinks you're a match",
                                            message='Go check them out and swipe back to start chatting.', link=f'/profile/{me.pk}/')
    resp = {'ok': True, 'matched': matched, 'supers_left': supers_left(me)}
    if matched:
        tp, mp = _profile(target), _profile(me)
        resp['match'] = {'chat': f'/chat/{m.pk}/', 'name': first_name(target), 'photo': tp.main_photo.url if tp.main_photo else '',
                         'my_photo': mp.main_photo.url if mp.main_photo else ''}
    return JsonResponse(resp)

@login_required
def matches(request):
    ms = Match.objects.filter(Q(user1=request.user) | Q(user2=request.user)).select_related('user1__profile', 'user2__profile')
    bl = blocked_ids(request.user)
    people = [(m, m.other(request.user)) for m in ms if m.other(request.user).pk not in bl]
    return render(request, 'accounts/matches.html', {'people': people})

@login_required
def likes(request):
    swiped = Swipe.objects.filter(from_user=request.user).values_list('to_user_id', flat=True)
    liked_me = (Swipe.objects.filter(to_user=request.user, action__in=POSITIVE).exclude(from_user_id__in=swiped).exclude(from_user_id__in=blocked_ids(request.user))
                .select_related('from_user__profile'))
    return render(request, 'accounts/likes.html', {'items': liked_me})


# ---------- Stage 4: chat ----------
from .consumers import ONLINE
from .models import Message

ICEBREAKERS = ["What's your go-to meal at the cafeteria?", "Best spot on campus to study or hide from lectures?",
               "What's the last song you had on repeat?", "Which unit are you struggling with this semester?",
               "If we skipped class today, where would we go?"]

def _my_matches(user):
    return Match.objects.filter(Q(user1=user) | Q(user2=user)).select_related('user1__profile', 'user2__profile')

@login_required
def chat_list(request):
    rows = []
    bl = blocked_ids(request.user)
    for m in _my_matches(request.user):
        other = m.other(request.user)
        if other.pk in bl:
            continue
        last = m.messages.last()
        rows.append({'match': m, 'other': other, 'last': last, 'online': other.id in ONLINE,
                     'unread': m.messages.filter(read_at__isnull=True).exclude(sender=request.user).count()})
    rows.sort(key=lambda r: r['last'].created if r['last'] else r['match'].created, reverse=True)
    return render(request, 'accounts/chat_list.html', {'rows': rows})

@login_required
def chat_room(request, match_id):
    m = get_object_or_404(_my_matches(request.user), pk=match_id)
    other = m.other(request.user)
    if other.pk in blocked_ids(request.user):
        raise Http404
    msgs = list(m.messages.order_by('-created')[:100])[::-1]
    return render(request, 'accounts/chat_room.html', {
        'match': m, 'other': other, 'op': _profile(other), 'msgs': msgs,
        'online': other.id in ONLINE, 'icebreakers': ICEBREAKERS[:4]})


# ---------- Stage 5: safety, filters, verification, dashboard ----------
from datetime import timedelta
from functools import wraps
from django.core.exceptions import PermissionDenied
from .forms import FilterForm
from .models import Block, Report

def staff_required(view):
    @login_required
    @wraps(view)
    def wrapper(request, *a, **kw):
        if not request.user.is_staff:
            raise PermissionDenied
        return view(request, *a, **kw)
    return wrapper

@login_required
def filters(request):
    form = FilterForm(request.POST or None, instance=_profile(request.user))
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Filters saved.')
        return redirect('discover')
    return render(request, 'accounts/filters.html', {'form': form})

@login_required
def settings_page(request):
    ids = Block.objects.filter(blocker=request.user).values_list('blocked_id', flat=True)
    return render(request, 'accounts/settings.html', {'blocked': User.objects.filter(pk__in=ids)})

@login_required
@require_POST
def block_user(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target != request.user:
        Block.objects.get_or_create(blocker=request.user, blocked=target)
        messages.success(request, 'Blocked. You will not see each other anymore.')
    return redirect('matches')

@login_required
@require_POST
def unblock_user(request, pk):
    Block.objects.filter(blocker=request.user, blocked_id=pk).delete()
    messages.success(request, 'Unblocked.')
    return redirect('settings')

@login_required
def report(request, pk):
    target = get_object_or_404(User, pk=pk, is_active=True)
    if target == request.user:
        raise Http404
    if request.method == 'POST':
        reason = request.POST.get('reason')
        if reason not in dict(Report.REASONS):
            messages.error(request, 'Please choose a reason.')
        else:
            Report.objects.create(reporter=request.user, reported=target, reason=reason, details=request.POST.get('details', '')[:500])
            notify_staff(f'New report: {first_name(target)}', dict(Report.REASONS)[reason])
            messages.success(request, 'Thank you. Our team will review your report.')
            return redirect('home')
    return render(request, 'accounts/report.html', {'target': target, 'reasons': Report.REASONS})

@login_required
@require_POST
def verify_request(request):
    p = _profile(request.user)
    if p.verified:
        return redirect('profile_edit')
    if not p.is_complete or len(p.photos) < 2:
        messages.error(request, 'Complete your profile and add at least 2 photos first.')
        return redirect('profile_edit')
    p.verify_requested = True
    p.save(update_fields=['verify_requested'])
    notify_staff(f'Verification request: {first_name(request.user)}', 'Check their photos and approve.')
    messages.success(request, 'Request sent. We will review your photos.')
    return redirect('profile_edit')

@login_required
@require_POST
def delete_account(request):
    u = request.user
    if u.is_superuser:
        messages.error(request, 'Admin accounts cannot be deleted here.')
        return redirect('settings')
    if request.POST.get('confirm', '').strip().upper() != 'DELETE':
        messages.error(request, 'Type DELETE to confirm.')
        return redirect('settings')
    for f in _profile(u).photos:
        try:
            f.storage.delete(f.name)
        except Exception:
            pass
    logout(request)
    u.delete()
    messages.success(request, 'Your account has been deleted.')
    return redirect('landing')

@staff_required
def dashboard(request):
    today = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    series = []
    for i in range(13, -1, -1):
        d = today - timedelta(days=i)
        series.append({'label': d.strftime('%d %b'), 'n': User.objects.filter(date_joined__gte=d, date_joined__lt=d + timedelta(days=1)).count()})
    top = max([x['n'] for x in series] + [1])
    for x in series:
        x['h'] = max(4, int(100 * x['n'] / top))
    prof = Profile.objects.all()
    stats = [
        ('Students', User.objects.filter(is_staff=False).count()), ('New today', User.objects.filter(date_joined__gte=today).count()),
        ('New this week', User.objects.filter(date_joined__gte=today - timedelta(days=6)).count()), ('Online now', len(ONLINE)),
        ('Profiles complete', prof.exclude(photo1='').exclude(bio='').exclude(gender='').filter(age__isnull=False).count()),
        ('Matches', Match.objects.count()), ('Matches today', Match.objects.filter(created__gte=today).count()),
        ('Swipes today', Swipe.objects.filter(created__gte=today).count()), ('Messages today', Message.objects.filter(created__gte=today).count()),
        ('Suspended', User.objects.filter(is_active=False).count()),
    ]
    return render(request, 'accounts/dashboard.html', {
        'stats': stats, 'series': series,
        'men': prof.filter(gender='M').count(), 'women': prof.filter(gender='F').count(), 'other': prof.filter(gender='O').count(),
        'reports': Report.objects.filter(status='open').select_related('reporter', 'reported')[:25],
        'verifs': Profile.objects.filter(verify_requested=True, verified=False).select_related('user')[:25],
    })

@staff_required
@require_POST
def dash_report(request, pk):
    r = get_object_or_404(Report, pk=pk)
    if request.POST.get('action') == 'suspend' and not r.reported.is_superuser:
        r.reported.is_active = False
        r.reported.save(update_fields=['is_active'])
        messages.success(request, f'{r.reported.email} suspended.')
    r.status = 'resolved'
    r.handled_by = request.user
    r.save()
    return redirect('dashboard')

@staff_required
@require_POST
def dash_verify(request, pk):
    p = get_object_or_404(Profile, pk=pk)
    if request.POST.get('action') == 'approve':
        p.verified = True
        Notification.objects.create(user=p.user, title='You are verified!', message='Your profile now has the verified badge.', link=f'/profile/{p.user_id}/')
    p.verify_requested = False
    p.save()
    return redirect('dashboard')

@staff_required
@require_POST
def dash_broadcast(request):
    title, msg = request.POST.get('title', '').strip(), request.POST.get('message', '').strip()
    if not title:
        messages.error(request, 'Add a title.')
    else:
        n = broadcast(title[:100], msg[:300], '/home/')
        messages.success(request, f'Sent to {n} users.')
    return redirect('dashboard')
