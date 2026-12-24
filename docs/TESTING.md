# Verification

Run the following from the project root with the application dependencies installed.

```sh
python3 manage.py migrate
python3 manage.py makemigrations --check --dry-run
python3 manage.py check
python3 manage.py test
node --check core/static/core/site.js
node --check core/static/core/falcon.js
npm run build
```

The Django tests use an isolated database. Coverage includes role and company isolation, account approval, invitation expiry and reuse, suspension and session revocation, last-administrator protection, CSRF, CRM ownership, per-person totals and invalid call counts. The portal tests cover a client request through a signed agreement, Decimal invoices, activation, production usage and cross-posts. Separate tests cover archived clients, service periods, partial payments, custom schedules, quotas and accepted snapshots.

The latest run passed 41 Django tests, including dedicated workspace sections, billing isolation, expanded CRM validation, PixelCard pricing, and public-only background routing. The public directory checks cover the allowlist, service examples, preselection, rejected unsupported choices, assigned enquiry access, policy routes and cookie durations. An existing client request now includes website design while the original Growth billing, activation gate and quota assertions remain in place.

An isolated Node check with a simulated cookie store exercised first use, cancellation, opt-in, persisted style changes, expiry attributes, revocation across tabs and denied storage. Persistence on a live HTTPS site remains to be verified.

## Local Chrome checks

- On the running Django site, checked the falcon and directory at desktop and phone widths, deep links, mobile keyboard navigation, the outline finish and cookie dialog. After the server stopped, rendered anonymous pages with the Django test client and opened those HTML copies in an isolated Chrome context for further interface tests.
- Verified service tabs with the keyboard, Home, End and Back, a change of viewport, the desktop/mobile portfolio switch and the qualified-buyer slider. Verified the falcon with arrow keys and Space, reduced motion, policy pages and the mobile contact layout. No live enquiry was sent.
- The remaining portal checks below were performed during the earlier portal milestone.

- Checked the 3D homepage on desktop and a 393 × 852 phone viewport. Confirmed WebGL canvas output, the logo, reduced-motion pause and the Space key on the animation control.
- Opened the mobile menu using Enter and closed it using Escape. Verified that focus returned to the menu button.
- Signed in with the seeded sales, client and administrator accounts. Checked sales metrics, client progress and package selection on mobile. Opened Growth using Enter and checked that the contact form preselected it and locked the company and email.
- Checked the administrator overview, client roster, pending approval list and account creation fields. Verified the password visibility toggle.

The tests perform changes to accounts, payments and agreements in isolation. No real invitation, payment or client transaction was made in the browser. Physical-device, cross-browser, fallback graphics, concurrency and production deployment testing remain outstanding.

## Aero and mobile milestone

- The Django migration/check/test commands and React production build passed. In an isolated Chrome preview of Django-rendered HTML, the homepage displayed the existing falcon and local shard canvas, at full opacity without blur. At a 393px mobile viewport the homepage and pricing page had no horizontal document overflow. The mobile pricing grid had one column and six cards; ambient opacity was 0.25 with 5px blur. Reduced motion stopped the background and hid the PixelCard decoration. The desktop homepage DOM check showed full opacity and the logo at 1440px. The live server could not be reached, and browser preview is not equivalent to full live login and form testing. The optional WebGPU bundle could not be built due to npm DNS/network restrictions. Native mobile and physical-device testing remain pending.

### Exact Aero Shards correction
Run `npm run build:aero-webgpu` to prepare all nine inline shaders for vgpu 0.6 and rebuild the public assets. The original component is unchanged. Confirm that the homepage background switches from the Canvas preview to `data-renderer="react-bits-aero-shards"` after the first frame. A preview alone does not verify WebGPU. Check the browser console for shader errors. Verify that Space on the background motion button changes both controls and that the logo remains operable.

The in-app browser rendered native shards behind the logo at 764px and 375px widths. Home was full strength and Plans used 25% opacity and 5px blur at 375px. Keyboard pause and resume labels changed together. Physical devices and OS reduced motion are still to be checked.

## Finance flow and StrokeText verification

Run `python3 manage.py makemigrations --check --dry-run`, `python3 manage.py migrate`, `python3 manage.py check` and `python3 manage.py test`. The 57-test run passed locally. Finance tests run on an isolated database. They cover clean GET forms, first-client scheduling, activation, eligibility, pending receipts and rejection, overpayments, salary duplication, proof files, funding, reserve limits, tax rounding, reconciliation, access checks and the workbook payload. On machines with the bundled export runtime the suite also downloads a populated export through the test client and checks its ten worksheet XML files for error cells.

The in-app browser showed the payment setup and package link at phone width and a selectable founder in Payroll. No live forms were submitted. Public headings were checked on Home, Services and Plans, including keyboard slide navigation. Chrome reduced-motion emulation at 375px preserved the plain homepage heading with no animated SVG and no horizontal overflow. Physical phones, simultaneous multi-operator load and native spreadsheet applications remain untested.
