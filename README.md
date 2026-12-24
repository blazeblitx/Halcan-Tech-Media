# Halcan Tech Media

Local Django application with SQLite persistence, Django password hashing, database-backed sessions, CSRF protection and server-scoped records. Fictional data only. No emails, payments or social publishing integrations.

## Run

Python 3.12+ and Django 6.1 were available in the development environment.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_official
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8020
```

Open http://127.0.0.1:8020. Admin entry: /admin/; other roles: /workspace/.

Demo usernames: admin@example.test, client@example.test, sales@example.test, editor@example.test, other@example.test.
All demo passwords: HalcanDemo!2026. These are fictional fixture credentials, not generated invitations. Never seed these on a public deployment.

On this Mac, double-click `Start-Halcan.command` in the project folder to check the existing database and start the local server. Then open [Halcan](http://127.0.0.1:8020/). The launcher does not reseed or modify your catalogue.

## Public site development

Django renders service content and navigation from `core/offerings.py`. The three React components in `frontend/services.jsx` enhance the directory, campaign comparison and responsive portfolio example. The compiled local bundle ships with the site. To rebuild after editing JSX, install the pinned npm dependencies with `npm install` and run `npm run build`. The falcon uses the two SVG outlines in `core/templates/core/falcon.html` for its 3D geometry and fallback.

## Use the site

- Browse `/services/` or use a direct link such as `/services/#website-design`. Use the arrow keys on a tab to switch services. The enquiry button carries the service to the contact form. Pricing stays tied to the agreed package.
- Drag the falcon or focus it and use arrow keys. Space pauses or resumes it and Home resets its angle. Cookie settings in the footer optionally remember the selected finish. Read `/privacy/` and `/cookies/` for details.
- Browse the five official packages at `/plans/`. Open a row to see its monthly scope, payment schedule and enquiry button. The public pages and sign-in screen use locally served Three.js and the Halcan artwork from the pricing PDF.
- Sign in at `/signin/`. Administrators, clients, sales staff and delivery staff share the entry point. The server chooses the workspace from the account.
- Under **Clients**, add a business or open its package controls. To remove a client from active lists, use **Manage → Archive client**. Archiving preserves the history and revokes access.
- Under **Accounts**, create a login with an email and password. Choose a client company or a staff role. Review the pending request and choose **Approve** or **Deny**. A separate invitation flow lets recipients choose their own password. It creates a single-use, 48-hour link without sending email. Both paths require approval.
- Under **Sales CRM**, log calls and track prospects. Mark a buyer **Qualified** when need, budget and interest are confirmed. Call totals and current pipeline counts are separate. Administrators can view the whole team or filter by employee.
- The client portal displays service periods, approvals, remaining work, package requests, billing and campaign reporting. Each signed-in package request stays linked to that client.

## Agreements and billing

A change begins as a new proposal and preserves existing signed periods. Record actual agreement acceptance before scheduling service. Verify the required advance through billing, or record an authorised exception, before activation. The default payment schedule is 70% upfront and 30% after 15 days. Ad spend is separate and no money moves through the app.

## Verification and release

See [testing](docs/TESTING.md), [permissions](docs/PERMISSIONS.md), [project status](docs/PROJECT_STATUS.md) and [remaining work](ROADMAP.md). This configuration is for local development. Never expose the development server or seed demo accounts on a public system.
