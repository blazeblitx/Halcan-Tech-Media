# Halcan Tech Media · 17 December 2026

The local Django address is http://127.0.0.1:8020/. Operational records are fictional. The published package catalogue and terms are business configuration. No public deployment, real client import, outbound invitations, third-party publishing or payment processing occurred.

## Implemented

- The public header shows Home, Services, Pricing, Website Pricing and BA Pricing. Contact and portal access sit alongside the navigation. The public footer lists all 15 services in four groups, the Halcan logo and copyright, and a designer credit linked to CharanTeja's GitHub profile. Package, contact, policy, cookie and motion controls are visible directly in the footer. The authenticated workspace keeps its role-specific menu.
- The website pricing page at `/website-pricing/` uses the same five examples and fees as Website design. The Business Analyst page at `/ba-pricing/` shows standalone fees and monthly marketing bundles from the Integrated Service & Pricing Guide. Its enquiry link fills an editable brief. These prices do not change the subscription catalogue, invoices, activation or quotas.
- The home, services, packages, contact and sign-in pages use a local Three.js falcon reconstructed from the two shapes of the logo in the Halcan pricing PDF. The original transparent Library PNG could not be transferred. Visitors can drag, rotate by keyboard, reset, pause or switch between three finishes. Reduced motion starts paused. A vector version is available if WebGL is unavailable.
- The public directory has 15 services in four groups. The services page adds React tabs to server-rendered content. Each service has a process, scope, example and evaluation criteria. The campaign cost comparison and sample architecture portfolio are interactive illustrations. They do not report real customer outcomes.
- A service choice follows the visitor into the enquiry form and is visible in scoped enquiry and client views. It cannot create an entitlement, change the negotiated package or add a charge.
- Privacy and cookie pages describe the current local data flows. A first-party cookie remembers the selected falcon finish only after an opt-in. It can be removed in Cookie settings. No ad or analytics script was added.
- The public catalogue reads the current published version of each available package. A selected plan carries through to the enquiry form. Signed-in client requests use the account's company and email. Anonymous submissions do not claim an existing company by matching its email.
- The client workspace shows service periods, usage, approvals, package requests, invoices and campaign reports. Reels and graphics count deliverables once across publishing platforms.
- The sales CRM tracks attempts, reported clients called, answered calls, new leads, current qualified buyers, follow-ups and wins. Sales staff only see their own logs, prospects and assigned enquiries. The administrator can filter the team view.
- The admin dashboard shows active clients, package demand, active service by package, account approvals, sales and delivery. Client management supports search, addition, archiving, restoration and package changes. An archive disables client logins and invalidates sessions and invitations while preserving contracts, financial history and work.
- New accounts and accepted invitations require an explicit administrator approval. The built-in client, sales, delivery and administrator roles are enforced on the server. Client accounts cannot also have staff roles.
- A package change creates a proposal. Recording acceptance locks the negotiated terms and schedules invoices. Work activation requires verified advance payment or a recorded administrator exception. The guided flow rejects overlapping service periods. Existing directly created demo cycles remain available. No new manual cycles can be created through the workspace.

- Administrative overview now links to distinct sales, enquiries, periods, delivery, billing, campaigns and activity pages. Billing includes verified service-payment totals and overdue client groups. CRM prospect fields include contact channels, source, budget, priority and next action. Staff and client scopes remain server-enforced.
- Pricing uses the supplied React Bits PixelCard source with server-rendered official plans and a separate quote request; no pricing or terms were changed.
- Public pages wait for the first React Bits Aero Shards WebGPU frame over the base gradient. The Canvas fallback starts only when the bundle is absent, fails to load, reports a failure or the browser lacks WebGPU.
- Website design at `/services/#website-design` shows five linked demos with local WebP previews, one-time starting fees and totals including 18% GST where applicable. The tier labels follow the five standard scopes on page 1 of Halcan_Website_Pricing.pdf (version 6) in order. The examples illustrate the design, while the listed scope determines the estimate. A quote link fills the editable enquiry brief without setting a monthly plan, bill or entitlement.
- Mobile workspace sections wrap into touch-friendly navigation, with contained horizontal data-table scrolling. Native mobile apps are not implemented.

## Verification and limits

On December 28, migrations were up to date, Django checks found no issues and all 64 tests passed. Chrome checks on the local HTTP server covered widths from 320 to 1440 px, the sign-in header, pricing layouts, reduced motion and keyboard use of the service directory, footer and cookie dialog. No changes were deployed. Git could not create the feature branch in the read-only repository metadata.

The December 27 website changes passed 61 Django tests. Chrome checks used Django-rendered HTML with local assets because the workspace could not bind a development port. Checks covered keyboard focus, reduced motion, 320–1440 px widths, WebGPU startup and a simulated unsupported browser. All five external homepages opened. The changes remain local because Git could not create the feature branch.

See [testing](TESTING.md) for checks and [the roadmap](../ROADMAP.md) for open work. A separate design preview contains fictional, temporary examples. The Django application is the persistent local implementation.

The environment denied creation of the local Git metadata directory. No feature branch, commit or push was created. The database and local development accounts must stay off the public remote.

## Finance workspace
Administrators can visit /workspace/finance/ for invoice-based management reporting, payment verification, receipt attachments, expenses and approvals, salary and commission records, founder financing, subscription renewal tracking, reserve and GST records, bank matching, audit history and workbook exports. Existing sample companies are tagged and excluded. No financial transactions are seeded. Client invoices and staff pay history are restricted to their own accounts. Secure or remove demo logins before entering private information.

Signed schedules determine amounts and dates. Profit uses service invoices when issued net of GST and approved expenses when recorded net of entered eligible credits. The 10% target uses that invoiced revenue. Set-asides are internal earmarks. Cash reflects an optional single opening balance plus verified payments and settled cash entries. One ₹1,250 commission may be entered per activated company with verified advance. Expenses can be approved by the same administrator. Reminders are in-app only. Reconciliation is manual, one statement line per book record. GST is an estimate, HTML documents are printable service statements.

Excel export uses the local bundled Node runtime with @oai/artifact-tool. Set HALCAN_NODE_RUNTIME to a directory containing bin/node and node_modules when deploying elsewhere. Files are independent snapshots. No outbound payment or message is initiated. The optional --review run of the builder is for empty template QA only.

## Finance and public headings update

- New Finance forms have an unbound initial state. Payment setup directs administrators to live clients, accepted agreements and unpaid invoices. Pending receipts reserve capacity without affecting outstanding balances, activation or cash. An administrator can verify or reject each pending receipt. Rejected receipts retain their proof and history. Live invoices and payments are read-only through the legacy operations admin.
- The salary selector includes founders, approved staff and payroll-only employees. Payroll-only records cannot sign in. Use one identity per person. Each identity has a monthly salary uniqueness check. Only eligible sales recipients can receive the fixed commission. The directory does not link or merge an existing payroll-only identity into a subsequent portal account.
- New invoices use half-up paise rounding, with the final instalment absorbing any remainder. Check the displayed package GST rate before confirming the agreement. Historic signed amounts remain unchanged. Bank lines require signed amounts and a unique reference. Settlement evidence can be stored separately from a submitted expense receipt.
- React Bits StrokeText and GSAP animate public page titles and selected section headings. Motion preferences keep static headings available. Build with `npm run build:headings`. Glowing section-label dots were removed.
