# Architecture

Django modular monolith using SQLite for local development. `core` contains identity profiles, company records, cycle snapshots, sales activity, enquiries and delivery. `operations` introduces catalogue versions, agreements, subscription activation, billing and campaign reporting. These are initial boundaries; the requested full domain separation remains planned.

Server-rendered templates share the base layout and design tokens. Django admin at /admin/manage/ provides an interim operational interface for super administrators. It is linked from the custom command centre. Admin-only operations models deny non-superuser access.

No microservices or paid dependencies are used. Future integration adapters must implement explicit outbound operations behind a feature flag and must never run during model saves or tests by default.
