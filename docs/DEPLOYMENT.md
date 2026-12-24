# Deployment

No public deployment is authorized. Run locally using README instructions. Set a unique HALCAN_SECRET, configure allowed hosts and HTTPS secure cookies, disable debug, establish database backups and remove demo accounts before any future approved launch.

Local database is not committed. Run migrations and seed_official on a fresh environment. seed_demo is development-only. Run Django checks and tests before release. Production hosting, WSGI/ASGI configuration and static asset serving are not yet configured.
