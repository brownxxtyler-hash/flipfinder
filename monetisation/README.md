# FlipFinder monetisation foundation

This is a reference integration, not a running FlipFinder app. The repository contained only a README when this work started. Python/SQLite is a portable starter choice; the final framework, identity, billing, scanner and ad accounts are not yet available. No live advertising, billing or deployment has been enabled.

## Plans
Free: £0, three AI scans per Europe/London calendar day, plus at most two earned scans. Pro: £19.99 per month, entirely ad-free, preserve its eventual scan allowance. Ads and each placement default OFF; test mode is default. Deal Finder ads after every eight genuine listings, home/saved banners with 120-second cooldown. No ads in the scanner, profit calculator, navigation or checkout. No forced interstitials. Earned scans expire at midnight UK time.

## Local testing
Run from this directory with Python 3.11+:
    python -m pip install -r requirements.txt
    python -m unittest -v
    node --check client.mjs
    node --check admin.mjs

## Integrating into the future app
- Authenticate every API request; derive user ID from verified server session. Synchronise roles and subscription entitlements from authoritative identity and billing, never from request bodies. Admin endpoints must require a server-side role check, MFA, CSRF protection for cookie-authenticated writes, and rate limits. Never expose trusted functions directly to clients.
- GET status -> status(session.uid). Intersect reward availability with server-configured verified provider support and CMP permission. PUT privacy -> consent(session.uid, choice, noticeVersion); record certified CMP evidence. Admin GET/PUT -> admin_dashboard and admin_update.
- Every AI call must reserve_scan before dispatch, including all alternate API entry points. Persist jobs/results keyed by request ID, return existing job/result on retry, never re-run a reserved job blindly. Only refund confirmed server failures with finish_scan_trusted. Implement Pro limits separately. Add account verification and proportionate abuse/rate limits.
- POST rewards/start -> start_reward with server-owned provider and unit allowlist. Set opaque ticket as SDK custom data. The AdMob callback GET route must pass untouched raw query to handle_ssv. Retrieve keys only over HTTPS from https://www.gstatic.com/admob/reward/verifier-keys.json; cache less than 24 hours, refresh unknown keys with rate limits. Never accept callback-supplied keys. A verified duplicate is acknowledged without another grant. Keep test and live environments and databases separate. Validate callback format, expiry and retry behaviour against actual provider test tooling. Never use client completion as proof.
- Integrate Google Mobile Ads SDK for actual native iOS/Android applications and an approved web provider (e.g. Ad Manager if approved). Adapters implement supports, load, showRewarded and destroy. Only load an SDK after entitlement, placement and CMP checks. Web rewards stay disabled unless signed server-side completion is supported. Test IDs/devices only in nonproduction. Native SDK installation needs a release; remote controls for preintegrated formats do not.
- Integrate the browser modules with host API and actual SDK-backed creatives. Label clearly and style separately from product listings; include required attribution and AdChoices. Clear ads and cancel pending renders on entitlement/consent/config change, route change or unmount. Refetch remote settings on focus and short bounded intervals; use push for faster changes. Never let ads block core operations. No automatic ad refresh without provider approval. Reward UI is optional: offer one scan after exhaustion, show pending verification, poll server with backoff; offer Pro at £19.99/month and a decline option. Explain pending-ticket expiry and conditions.
- Consent column is an additional gate, not a complete UK GDPR/PECR CMP. Integrate a certified CMP where required, equally accessible accept/reject options, withdrawal, versioned purposes/vendors/evidence, privacy settings, user rights and retention policy. Non-personalised ads may require storage/access consent. No SDK requests before applicable permission. Assess age, ATT, data transfers, DPIA and provider compliance before activation. Never share scan photos or sensitive search data with advertising vendors.
- Actual reporting ingestion only via authenticated internal jobs. Store GBP minor units (except impressions) and record currency conversion, VAT, refunds, reporting definitions and source freshness/coverage. Exclude test data. Imported totals are partial until coverage is checked. Missing revenue is null, not zero. The example user metrics use current plan, rolling 30-day activity, and lifetime first-free conversion. For period ARPU align revenue and active-user date windows in the host integration.
- SQLite is a single-instance reference; use a production database with equivalent transactions and unique constraints before launch. Add data access/deletion retention, log redaction and reliable job recovery.

## Remaining work
No host app exists yet. Actual HTTP endpoints, user-facing scan limit screen, native and web SDK adapters, CMP, secure session/billing integrations, production reporting and deployment are still required. Do not enable live ads until provider and end-to-end compliance tests pass.

Administrators have complimentary effective Pro access derived from the authenticated database role, separate from the paid entitlement flag. Never accept role or entitlement from client input. Admin activity is counted separately from customer conversion metrics.
