# Business rules

Official package seeds are in operations/management/commands/seed_official.py and run idempotently. Public pages query published, unarchived database packages. Create a new PackageVersion to change contractual price or scope; do not edit historical versions.

Default advance is 70%, balance due 15 days from actual start. Decimal arithmetic rounds instalments to two places. Tax percentage is configurable and defaults to 0 pending business configuration; this is not an assertion that GST is zero. Ad spend is client-paid and excluded from service revenue.

Subscription activation requires recorded agreement acceptance and verified advance, or an admin-recorded exception. Generation of advance/balance invoices is idempotent. Legacy directly-created cycles are not yet subject to this gate.

Published totals count deliverable records. Completed edits are separate. Placement records do not increase counts. Revisions reuse the original record.

Catalogue revision workflow: select a package in Operations Admin and choose Create a new editable version. Edit its price and service lines there. Accepted versions remain read-only; accepted proposals contain an immutable snapshot. For client-specific work set custom quantities, service JSON and negotiated price before recording acceptance. A price below the public version requires an authorization reason. Package duplication produces an unpublished copy including all service lines.
