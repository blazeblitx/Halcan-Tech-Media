# Remaining work

The local website, client workspace, sales CRM and administrator workflows are implemented. Before a production launch, address the following.

## Public site

- Confirm the page 1 pricing scope for each design example before publishing, particularly the store estimate alongside Zestora. Recheck the demo links, previews and quote flow over HTTP after release. Verify that a cold load shows only the selected background renderer.

- Check the privacy and cookie text against actual retention, contact and vendor arrangements before launch. Add a monitored privacy contact and a review process for requests. Confirm cookie persistence, opt-out and secure flags on the intended HTTPS host.
- Review the illustrative examples before replacing them with approved case studies. Keep web scopes separate from signed package terms. Confirm the React build on a clean non-Mac machine. The current bundle was compiled on Apple silicon.
- Check native Aero Shards WebGPU rendering, battery usage and reduced motion on physical iOS, Android and Mac browsers.
- Before offering direct purchase of Business Analyst bundles, reconcile the guide's fees and payment schedule with the versioned catalogue and signed terms. The public pages currently support enquiries only.

## Access and operations

- Configure production hosting, database, secrets, HTTPS, session settings, static asset serving, monitoring and tested restores. Remove all demo accounts before any public access.
- Add login throttling, password recovery and public enquiry spam protection. Invitation links currently require manual handoff. No email provider is enabled.
- Test concurrent changes to account access, agreement scheduling and payment verification on the intended production database.
- Complete Git setup when the workspace permits it. Verify the branch and remote before any authorised push. Do not publish the local database, fixture credentials or secrets.

## Workflow extensions

- Department-specific permissions and configurable roles are not implemented. The account screen only grants the existing administrator, client, sales and delivery scopes.
- Add renewal, cancellation, contract amendment and verified-payment correction workflows. Older signed proposals without snapshots require a reviewed backfill before billing. Legacy service periods predate the activation gate.
- Extend the guided client controls to cover every alternate operations-admin edit path, including schedule collision checks. Preserve signed snapshots and protect against unsupported bulk edits.
- Add contact-level deduplication if unique callers across days or reps are needed. The current CRM stores daily client counts reported by each rep.
- Extend generic delivery stages, custom reporting and compensation policies as needed. Avoid entering the same work as both a standard deliverable and a separate generic service item.
- Confirm the transparent logo export against the current PDF artwork. Expand accessibility and browser testing to physical devices, Safari and Firefox. Test the software graphics fallback and long account lists.
- Keep payment collection, email delivery, ads sync and social publishing disconnected pending explicit approval. Campaign reporting and payment verification are manual.

## Finance follow-up
- Validate reporting periods, corrections/reversals and statutory tax invoicing with the finance lead before relying on this for filing. Review legacy invoices without signed tax snapshots.
- Future options include delegated finance permissions, separate approval roles, scheduled external reminders, imported bank feeds, split matching and a portable export worker. No such integrations are enabled.
- Test native Excel and Google Sheets imports, large ledgers, mobile browsers and backup/restore of private proof files before rollout.
- Review a documented correction procedure for posted or verified records, plus employee deactivation and linking payroll-only identities to future accounts. Pending receipt rejection is supported. Avoid duplicate people across the payroll directory and staff accounts.
- Before real use, secure the local demo administrator and verify concurrency and recovery on the intended deployment database.
