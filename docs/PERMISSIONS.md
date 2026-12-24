# Portal access

Django sessions and server-side query filters enforce access. A new account is inactive pending an administrator decision. Redeeming an invitation sets a password and opens the same approval step. Sign-in becomes available after approval. Denial keeps the account disabled. Suspension and role changes invalidate existing sessions. The last active administrator cannot be suspended or demoted through the portal.

| Scope | Can see and change |
| --- | --- |
| Administrator | Client roster, subscriptions, billing, staff access, team CRM, enquiries, work and audit records |
| Client | Own company's plans, requests, invoices, campaign reporting and deliverables. May respond to eligible review items and request a different plan. |
| Sales | Own activity, own named leads and assigned enquiries. May update progress and notes without changing the assignee. |
| Delivery | Assigned work and managed campaigns. May update assigned work without reassigning it. |

A staff account may combine sales and delivery. Client profiles cannot also hold staff roles. Department membership alone grants no access. Operations administration requires staff access and superuser permission for business models.

Removing a client from the roster archives it, revokes open invitations, disables its logins and invalidates sessions. Restoring the business leaves each account disabled until an administrator explicitly enables it.
