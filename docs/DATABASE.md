# Database

SQLite persists local records in db.sqlite3, excluded from Git. Django migrations create and evolve schema; do not edit already-applied migration history.

Package → PackageVersion → Proposal → Subscription → Cycle. Terms are referenced by version and proposal. Invoice → Payment records verified receipts independently. Campaign reported spend is separate from invoices. Placement is unique per deliverable/platform and does not consume production quota.

Accepted proposals preserve a snapshot of the negotiated scope, price, quotas, service lines, terms and payment schedule. Amendments create new proposals. Existing cycles keep their fee, dates and quotas.

Company.archived controls roster visibility. Profile.approval_pending distinguishes an unreviewed request from a disabled account. Activity.clients_called may be empty on historical logs. Enquiry.company is only populated for authenticated client submissions.
