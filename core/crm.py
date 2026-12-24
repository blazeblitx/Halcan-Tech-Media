"""Agency prospecting. Campaign leads and client records never feed these totals."""

from datetime import timedelta

from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, F, Q, Sum, Value
from django.utils import timezone

from .models import Activity, Enquiry, Lead

STAGES = ("New", "Contacted", "Qualified", "Won", "Lost")
CLOSED = ("Won", "Lost")
SALES_REPS = Q(is_active=True, profile__sales=True, profile__company__isnull=True)


def allowed(user):
    if user.is_superuser:
        return True
    profile = getattr(user, "profile", None)
    return bool(profile and profile.sales and not profile.company_id)


def date_input():
    return forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})


class CallForm(forms.ModelForm):
    class Meta:
        model = Activity
        fields = ["date", "calls", "clients_called", "reached", "leads", "notes"]
        widgets = {"date": date_input(), "notes": forms.Textarea(attrs={"rows": 3})}
        labels = {"calls": "Call attempts", "reached": "Calls answered", "leads": "New leads from calls"}
        help_texts = {
            "clients_called": "Count each client once per day across your entries. Leave blank if unknown."
        }

    def clean(self):
        data = super().clean()
        for field, limit, message in (
            ("clients_called", "calls", "Clients called cannot exceed call attempts."),
            ("reached", "calls", "Answered calls cannot exceed call attempts."),
            ("leads", "reached", "New leads cannot exceed answered calls."),
        ):
            if data.get(field) is not None and data.get(limit) is not None and data[field] > data[limit]:
                self.add_error(field, message)
        if data.get("date") and data["date"] > timezone.localdate():
            self.add_error("date", "Choose today or a past date.")
        return data


class ProspectForm(forms.ModelForm):
    def clean(self):
        data = super().clean()
        if data.get("last_contacted") and data["last_contacted"] > timezone.localdate():
            self.add_error("last_contacted", "Choose today or a past date.")
        return data


def edit_form(request, kind, obj):
    """Limit writable fields before binding POST, including staff assignment."""
    admin = request.user.is_superuser
    assignee = "assigned_to" if kind == "enquiry" else "owner"
    current = getattr(obj, assignee + "_id", None)
    if not allowed(request.user) or (not admin and obj and current != request.user.pk):
        raise PermissionDenied
    today = timezone.localdate()
    if kind == "activity":
        fields = list(CallForm.Meta.fields)
        if admin:
            fields.insert(0, "owner")
        form_class = forms.modelform_factory(Activity, form=CallForm, fields=fields)
        initial = {"date": today} if not obj else {}
    else:
        enquiry = kind == "enquiry"
        stage = "status" if enquiry else "progress"
        fields = [stage, "followup", "consultation_notes"] if enquiry else ["name", stage, "followup", "notes"]
        fields += ['phone', 'budget', 'priority', 'last_contacted', 'next_action', 'decision_maker', 'target_start']
        if not enquiry:
            fields = ['name', 'business', 'email', 'website', 'source', 'service'] + fields[1:]
        if admin:
            fields.insert(0, assignee)
            if enquiry:
                fields.append("selected_package")
        form_class = forms.modelform_factory(
            Enquiry if enquiry else Lead, form=ProspectForm, fields=fields, widgets={name: date_input() for name in ("followup", "last_contacted", "target_start")},
            labels={"followup": "Follow-up date", assignee: "Salesperson", "budget": "Estimated budget (₹)", "target_start": "Expected start date"},
            help_texts={"budget": "Prospect estimate only, not a quote, invoice or revenue."},
        )
        initial = {"followup": today} if not obj else {}
    form = form_class(request.POST if request.method == "POST" else None, instance=obj, initial=initial)
    if admin:
        choices = SALES_REPS | Q(pk=current) if current else SALES_REPS
        form.fields[assignee].queryset = User.objects.filter(choices).order_by("username")
    if kind != "activity":
        existing = getattr(obj, stage, "New")
        choices = STAGES if existing in STAGES else (*STAGES, existing)
        form.fields[stage] = forms.ChoiceField(
            label="Stage", choices=[(value, value) for value in choices], initial=existing,
            help_text="Choose Qualified when the buyer confirms a need, budget and interest in proceeding.",
        )
    if "selected_package" in form.fields:
        packages = form.fields["selected_package"].queryset
        form.fields["selected_package"].queryset = packages.filter(
            Q(published=True, archived=False) | Q(pk=getattr(obj, "selected_package_id", None))
        )
    return form


def prospect_rows(records, kind, stage, owner):
    return records.values(
        "pk", "name", "business", "email", "phone", "budget", "priority", "next_action", "last_contacted", "followup", record_kind=Value(kind), stage=F(stage),
        rep=F(owner + "__username"), rep_id=F(owner + "_id"),
        note=F("notes" if kind == "lead" else "consultation_notes"),
    )


def dashboard(request):
    """Group call logs and current sales stages independently to avoid multiplying rows."""
    if not allowed(request.user):
        return None
    today = timezone.localdate()
    monday = today - timedelta(days=today.weekday())
    admin = request.user.is_superuser
    activities = Activity.objects.all()
    leads, enquiries = Lead.objects.all(), Enquiry.objects.all()
    reps = {}
    if admin:
        historical = (Q(pk__in=activities.values("owner_id")) | Q(pk__in=leads.values("owner_id"))
                      | Q(pk__in=enquiries.values("assigned_to_id")))
        reps = {str(u.pk): u for u in User.objects.filter(SALES_REPS | historical).order_by("username")}
        selected = reps.get(request.GET.get("person"))
    else:
        selected = request.user
    if selected:
        activities = activities.filter(owner=selected)
        leads = leads.filter(owner=selected)
        enquiries = enquiries.filter(assigned_to=selected)

    try:
        day = forms.DateField(required=False).clean(request.GET.get("date"))
    except ValidationError:
        day = None
    recent = activities.filter(date__range=(monday, today)).aggregate(
        today_calls=Sum("calls", filter=Q(date=today), default=0),
        today_leads=Sum("leads", filter=Q(date=today), default=0),
        week_calls=Sum("calls", default=0), week_leads=Sum("leads", default=0),
    )
    if day:
        activities = activities.filter(date=day)
    totals = activities.values("owner_id").annotate(
        attempts=Sum("calls"), contacts=Sum("clients_called"), answered=Sum("reached"),
        generated=Sum("leads"), unknown=Count("pk", filter=Q(clients_called=None)),
    )
    team = {u.pk: {"person": u} for u in reps.values() if not selected or selected == u}
    metrics = dict.fromkeys(("attempts", "contacts", "answered", "generated", "unknown",
                             "qualified", "won", "due", "total"), 0)
    for row in totals:
        owner = row.pop("owner_id")
        for label, value in row.items():
            metrics[label] += value or 0
        if admin:
            team.setdefault(owner, {"person": None}).update(row)

    due = Q(followup__lte=today) & ~Q(stage__in=CLOSED)
    prospects = prospect_rows(leads, "lead", "progress", "owner")
    inbound = prospect_rows(enquiries, "enquiry", "status", "assigned_to")
    for records in (prospects, inbound):
        counts = records.values("rep_id").annotate(
            total=Count("pk"), qualified=Count("pk", filter=Q(stage="Qualified")),
            won=Count("pk", filter=Q(stage="Won")), due=Count("pk", filter=due),
        )
        for row in counts:
            owner = row.pop("rep_id")
            for key, value in row.items():
                metrics[key] += value
                if admin:
                    member = team.setdefault(owner, {"person": None})
                    member[key] = member.get(key, 0) + value

    stage = request.GET.get("filter")
    if stage not in ("followup", *STAGES):
        stage = ""
    search = request.GET.get("q", "").strip()[:120]
    if search:
        condition = Q(name__icontains=search) | Q(business__icontains=search) | Q(email__icontains=search) | Q(phone__icontains=search)
        prospects, inbound = prospects.filter(condition), inbound.filter(condition)
    if stage:
        condition = due if stage == "followup" else Q(stage=stage)
        prospects, inbound = prospects.filter(condition), inbound.filter(condition)
    records = prospects.union(inbound, all=True).order_by(F("followup").asc(nulls_last=True), "record_kind", "-pk")
    logs = activities.select_related("owner").order_by("-date", "-pk")
    return {
        **metrics, **recent, "search": search, "answer_rate": round(metrics["answered"] * 100 / metrics["attempts"], 1) if metrics["attempts"] else None, "day": day, "selected": selected, "reps": reps.values(),
        "team": team.values(), "stages": STAGES, "stage": stage, "closed": CLOSED,
        "prospects": Paginator(records, 12).get_page(request.GET.get("prospects")),
        "logs": Paginator(logs, 12).get_page(request.GET.get("logs")),
    }
