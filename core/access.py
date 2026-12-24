"""Account lifecycle for the agency workspace."""

import hashlib
import secrets
from datetime import timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth import SESSION_KEY
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.debug import sensitive_post_parameters

from .models import Audit, Company, Invite, Profile


def require_admin(user):
    if not user.is_active or not user.is_superuser:
        raise PermissionDenied


def identity(email):
    # Demo accounts predate the email field and store email in username.
    return User.objects.filter(Q(username__iexact=email) | Q(email__iexact=email))


def validate_scope(company, sales, delivery, admin):
    if company and (sales or delivery or admin):
        raise ValidationError('A client cannot also have staff or administrator access.')
    if not (company or sales or delivery or admin):
        raise ValidationError('Select a client company or a staff role.')


class RoleForm(forms.Form):
    company = forms.ModelChoiceField(
        Company.objects.filter(archived=False).order_by('name'), required=False,
        label='Client company', empty_label='Staff or administrator',
        help_text='For a client, select their company and leave all staff roles unchecked.',
    )
    sales = forms.BooleanField(required=False, label='Sales')
    delivery = forms.BooleanField(required=False, label='Delivery')
    admin = forms.BooleanField(required=False, label='Administrator · full access')

    def clean(self):
        data = super().clean()
        if not self.errors:
            validate_scope(**{key: data[key] for key in RoleForm.base_fields})
        return data


class InviteForm(RoleForm):
    email = forms.EmailField(max_length=150)
    field_order = ['email']

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if identity(email).exists():
            raise ValidationError('This email already has an account. Manage its access from Accounts.')
        return email


class CreateAccountForm(InviteForm):
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
        strip=False, min_length=8, max_length=256,
        help_text='Use at least 8 characters. The password will be hidden after saving.',
    )
    field_order = ['email', 'password']


def revoke_sessions(user_ids):
    """A later restoration must never revive an old signed-in session."""
    targets = {str(pk) for pk in user_ids}
    if not targets:
        return
    sessions = Session.objects.filter(expire_date__gt=timezone.now())
    keys = [s.pk for s in sessions.iterator() if s.get_decoded().get(SESSION_KEY) in targets]
    Session.objects.filter(pk__in=keys).delete()


def lock_company(company):
    if company and not Company.objects.select_for_update().filter(pk=company.pk, archived=False).exists():
        raise ValidationError('Select a current client company.')


@transaction.atomic
def create_pending(*, actor, email, password, company, sales, delivery, admin):
    # actor=None only when redeeming an existing, administrator-issued invitation.
    if actor is not None:
        require_admin(actor)
    validate_scope(company, sales, delivery, admin)
    lock_company(company)
    email = email.lower()
    account = User(username=email, email=email, is_active=False, is_staff=admin, is_superuser=admin)
    validate_password(password, user=account)
    if len(password) > 256:
        raise ValidationError('Use a password of at most 256 characters.')
    duplicate = 'This email already has an account.'
    if identity(email).exists():
        raise ValidationError(duplicate)
    account.set_password(password)
    try:
        account.save()
    except IntegrityError as exc:
        raise ValidationError(duplicate) from exc
    Profile.objects.create(user=account, company=company, sales=sales, delivery=delivery, approval_pending=True)
    Invite.objects.filter(email__iexact=email, used=False).update(used=True)
    Audit.objects.create(actor=actor, action=f'Account {account.pk} created pending approval')
    return account


@transaction.atomic
def issue_invite(actor, data):
    require_admin(actor)
    lock_company(data['company'])
    Invite.objects.filter(email__iexact=data['email'], used=False).update(used=True)
    token = secrets.token_urlsafe(32)
    invite = Invite.objects.create(
        **data, digest=hashlib.sha256(token.encode()).hexdigest(),
        expires=timezone.now() + timedelta(days=2),
    )
    Audit.objects.create(actor=actor, action=f'Invitation {invite.pk} issued')
    return f'/accept/{token}/'


@transaction.atomic
def redeem_invite(token, password=None):
    query = Invite.objects.filter(Q(company=None) | Q(company__archived=False))
    if password is not None:
        query = query.select_for_update(of=('self',))
    invitation = get_object_or_404(
        query, digest=hashlib.sha256(token.encode()).hexdigest(),
        used=False, expires__gt=timezone.now(),
    )
    if password is not None:
        return create_pending(
            actor=None, email=invitation.email, password=password,
            company=invitation.company, sales=invitation.sales,
            delivery=invitation.delivery, admin=invitation.admin,
        )


def role_fields(account):
    profile = account.profile
    return dict(company=profile.company, sales=profile.sales, delivery=profile.delivery,
                admin=account.is_superuser)


@transaction.atomic
def change_access(actor, pk, action, roles=None):
    require_admin(actor)
    # Lock all administrators in the same order before testing the last-admin rule.
    admins = list(User.objects.select_for_update().filter(
        is_active=True, is_superuser=True,
    ).order_by('pk').values_list('pk', flat=True))
    if actor.pk not in admins:
        raise PermissionDenied
    account = get_object_or_404(User.objects.select_for_update(), pk=pk)
    profile, _ = Profile.objects.get_or_create(user=account)
    if action == 'update':
        validate_scope(**roles)
        account.is_superuser = account.is_staff = roles['admin']
        profile.company = roles['company']
        profile.sales, profile.delivery = roles['sales'], roles['delivery']
    elif action in ('approve', 'deny') and profile.approval_pending:
        profile.approval_pending = False
        account.is_active = action == 'approve'
    elif action == 'suspend' and account.is_active:
        account.is_active = False
    elif action == 'restore' and not account.is_active and not profile.approval_pending:
        account.is_active = True
    else:
        raise ValidationError('This account has changed. Review its current status.')
    if admins == [pk] and not (account.is_active and account.is_superuser):
        raise ValidationError('The last active administrator must remain active.')
    if account.is_active or action == 'update':
        lock_company(profile.company)
        validate_scope(profile.company, profile.sales, profile.delivery, account.is_superuser)
    account.save(update_fields=['is_active', 'is_superuser', 'is_staff'])
    profile.save(update_fields=['sales', 'delivery', 'company', 'approval_pending'])
    revoke_sessions([pk])
    Audit.objects.create(actor=actor, action=(
        f'Account {pk} · {action} · company {profile.company_id}, '
        f'admin {account.is_superuser}, sales {profile.sales}, delivery {profile.delivery}'
    ))


@login_required
def access_list(request):
    require_admin(request.user)
    accounts = User.objects.select_related('profile__company').order_by('username')
    return render(request, 'core/access_list.html', {
        'pending_accounts': accounts.filter(profile__approval_pending=True, is_active=False),
        'accounts': accounts.exclude(profile__approval_pending=True, is_active=False),
        'invites': Invite.objects.filter(used=False, expires__gt=timezone.now()).order_by('expires'),
    })


@login_required
@sensitive_post_parameters('password')
def create_account(request):
    require_admin(request.user)
    form = CreateAccountForm(
        request.POST if request.method == 'POST' else None,
        initial={'company': request.GET.get('company')},
    )
    if form.is_valid():
        try:
            create_pending(actor=request.user, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            messages.success(request, 'Account created. Review and approve access below.')
            return redirect('/accounts/')
    return render(request, 'core/create_account.html', {'form': form})
