# HTTP interface

The site uses server-rendered HTML and CSRF-protected form submissions.

| Audience | Paths |
| --- | --- |
| Public | `/`, `/services/`, `/plans/`, `/discuss/?package={id}`, `/signin/`, `/accept/{token}/` |
| Signed in | `/workspace/`, `/signout/`, scoped `/work/{id}/` and `/service-work/{id}/` |
| Sales and admin | `/edit/activity/`, `/edit/lead/`, `/edit/enquiry/{id}/` and existing-record edit paths |
| Admin | `/admin/`, `/clients/`, `/clients/new/`, `/clients/{id}/package/`, `/clients/{id}/package/{proposal_id}/`, `/clients/{id}/archive/`, `/clients/{id}/restore/` |
| Admin | `/accounts/`, `/accounts/new/`, `/accounts/{id}/`, `/invite/`, `/enquiry/{id}/proposal/`, `/admin/manage/` |

A posted company field cannot assign ownership to a public enquiry. The server uses the authenticated client profile when submitting a package request. Authenticated list filters narrow the permitted records.
