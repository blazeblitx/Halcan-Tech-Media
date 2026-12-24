from datetime import timedelta

from django.contrib.auth.models import User
from django.test import RequestFactory, TestCase
from django.utils import timezone

from . import crm
from .models import Activity, Enquiry, Lead, Profile


class SalesTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.rep = User.objects.create_user("sales@example.test")
        self.other = User.objects.create_user("other@example.test")
        self.admin = User.objects.create_user("admin@example.test", is_superuser=True, is_staff=True)
        self.editor = User.objects.create_user("editor@example.test")
        for user in (self.rep, self.other, self.admin, self.editor):
            Profile.objects.create(user=user, sales=user in (self.rep, self.other), delivery=user == self.editor)
        self.log = dict(date=self.today, calls=17, reached=9, leads=3, clients_called=13)
        self.lead = dict(name="Prospect", followup=self.today, progress="Qualified")
        self.client.force_login(self.rep)

    def dashboard(self, user, **params):
        request = RequestFactory().get("/workspace/", params)
        request.user = user
        return crm.dashboard(request)

    def test_team_totals_separate_calls_from_current_pipeline(self):
        Activity.objects.create(owner=self.rep, **self.log)
        Activity.objects.create(owner=self.rep, **self.log)
        Activity.objects.create(owner=self.other, **self.log)
        yesterday = self.today - timedelta(days=1)
        Activity.objects.create(owner=self.rep, date=yesterday, calls=3, reached=2, leads=1)
        Lead.objects.create(owner=self.rep, **self.lead)
        Lead.objects.create(owner=self.other, name="Won deal", followup=self.today, progress="Won")
        Enquiry.objects.create(assigned_to=self.rep, name="Incoming", status="Qualified")
        Enquiry.objects.create(name="Unassigned", followup=yesterday)
        totals = self.dashboard(self.admin, date=self.today)
        self.assertEqual((totals["attempts"], totals["contacts"], totals["generated"]), (51, 39, 9))
        self.assertEqual((totals["qualified"], totals["won"], totals["due"]), (2, 1, 2))
        rows = {r["person"]: r for r in totals["team"]}
        self.assertEqual((rows[self.rep]["attempts"], rows[self.rep]["qualified"]), (34, 2))
        self.assertEqual(rows[None]["due"], 1)
        self.assertEqual(self.dashboard(self.admin, person=self.other.pk)["attempts"], 17)
        mine = self.dashboard(self.rep, person=self.other.pk, filter="followup", date="not-a-date")
        self.assertEqual((mine["attempts"], mine["unknown"], mine["due"]), (37, 1, 1))
        self.assertEqual([p["name"] for p in mine["prospects"]], ["Prospect"])
        self.assertIsNone(self.dashboard(self.editor))

    def test_cannot_reassign_records_or_view_another_rep(self):
        activity = Activity.objects.create(owner=self.other, notes="Another rep's log", **self.log)
        prospect = Lead.objects.create(owner=self.other, notes="Private conversation", **self.lead)
        enquiry = Enquiry.objects.create(name="Website prospect", assigned_to=self.other)
        for kind, obj in (("activity", activity), ("lead", prospect), ("enquiry", enquiry)):
            self.assertEqual(self.client.post(f"/edit/{kind}/{obj.pk}/", {}).status_code, 403)
        self.client.post("/edit/activity/", self.log | {"owner": self.other.pk})
        self.client.post("/edit/lead/", self.lead | {"owner": self.other.pk})
        self.assertEqual(Activity.objects.get(owner=self.rep).clients_called, 13)
        self.assertEqual(Lead.objects.get(owner=self.rep).progress, "Qualified")
        response = self.client.get("/workspace/", {"person": self.other.pk})
        for secret in ("Another rep", "Private conversation", "Website prospect"):
            self.assertNotContains(response, secret)
        self.assertEqual(response.context["crm"]["attempts"], 17)
        self.assertContains(response, "Qualified buyers")
        self.assertContains(response, "Prospect")
        self.assertContains(response, "Clients called")

    def test_invalid_call_counts_and_unauthorized_owner(self):
        for invalid in ({"reached": 18}, {"clients_called": 18}, {"leads": 10},
                        {"calls": -1}, {"date": self.today + timedelta(days=1)}):
            self.assertFalse(crm.CallForm(self.log | invalid).is_valid())
        self.client.force_login(self.admin)
        self.client.post("/edit/activity/", self.log | {"owner": self.editor.pk})
        self.assertFalse(Activity.objects.exists())
        self.client.post("/edit/activity/", self.log | {"owner": self.rep.pk})
        self.assertEqual(Activity.objects.get().owner, self.rep)

    def test_legacy_progress_preserved_and_closed_prospects_no_longer_due(self):
        lead = Lead.objects.create(owner=self.rep, **(self.lead | {"progress": "Callback requested"}))
        path = f"/edit/lead/{lead.pk}/"
        self.assertContains(self.client.get(path), "Callback requested")
        self.client.post(path, self.lead | {"progress": "Won"})
        lead.refresh_from_db()
        self.assertEqual(lead.progress, "Won")
        self.assertEqual(self.dashboard(self.rep)["due"], 0)

    def test_qualifying_an_enquiry_cannot_change_the_assignee(self):
        enquiry = Enquiry.objects.create(name="Incoming", assigned_to=self.rep)
        request = RequestFactory().post("/edit/enquiry/", {
            "status": "Qualified", "followup": self.today,
            "consultation_notes": "Ready to discuss pricing", "assigned_to": self.other.pk,
        })
        request.user = self.rep
        form = crm.edit_form(request, "enquiry", enquiry)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().assigned_to, self.rep)
        self.assertEqual(self.dashboard(self.rep)["qualified"], 1)
        self.assertEqual(self.dashboard(self.other)["qualified"], 0)
