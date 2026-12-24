# Change log

## 0.2.0 — 2026-12-15 (local, not released)
- Added database-backed official packages and versioned terms.
- Added administration for catalogue, services, departments, proposals, subscriptions, invoices, payments, campaigns and placements.
- Added Decimal instalment calculations and advance-payment activation gate.
- Added immutable package/terms editing policy in administration.
- Added billing and catalogue regression tests. Eight test groups pass.
- Git initialization blocked by workspace filesystem permissions; no commit or push completed.

## 0.1.0
- Public pages, enquiries, client approvals, sales logging, delivery queues and account invitations.

## Catalogue safeguards — 2026-12-15
- Package duplication now copies recurring/one-time service lines and optional add-ons.
- Added new-version action and editable service-line inlines for unsigned versions.
- Accepted proposals capture price, terms text, payment policy, quotas and custom service snapshots; subsequent edits are rejected.
- Added negotiated discount reason validation and custom client quantities.
- Public and client screens display additional service lines.
- Ten automated test methods pass; Django checks pass. Browser validation remains outstanding.

## Billing and service quota milestone
- Added configurable instalment rules per package version and snapshotted them on agreement acceptance.
- Invoice generation now supports arbitrary percentages and dates from actual cycle start, with Decimal rounding.
- Production activation checks every required advance invoice against verified payments.
- Added cycle service quotas and unique work items for categories beyond reels and graphics.
- Added scoped service billing and manual advertising campaign reporting to the workspace.
- Eleven integration tests pass. Browser review and full CRM flow remain outstanding.

## Acquisition and operational views
- Public enquiries can select an official package and supply a business name.
- Admins can assign enquiries and follow-up dates; only the assigned salesperson sees the record.
- Generic service quota work supports client review and staff publishing with access checks.
- Billing highlights overdue balances and displays manual campaign metrics without mixing ad spend with service fees.
- Twelve test groups pass. Full end-to-end acquisition automation, role configurability and production readiness remain outstanding.

## Enquiry to proposal milestone
- Added an admin-only, idempotent action to prepare a fictional prospect company and proposal from a selected public package enquiry.
- Public package selection now carries into the enquiry form; assigned sales staff can see their own enquiry follow-ups.
- Added a permission regression test for direct proposal URLs. Thirteen test groups pass.

## Public visual pass
- Refined shared colors, typography, navigation, buttons and responsive layout.
- Rebuilt the homepage with original editorial headline, CSS motion artwork, a four-stage process and a conversion section.
- Motion honors reduced-motion settings. No external 3D assets or paid libraries were added.
- Django checks and 13 automated tests pass. Visual browser inspection and performance measurements remain pending.
