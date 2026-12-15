# FlipFinder
Mobile-first resale research web application (development MVP).

## Run for free on your computer
Python 3.11+ required. Clone this repository and check out the development branch until merged.
```sh
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
# Generate a random secret:
python -c "import secrets; print(secrets.token_hex(32))"
# Set FF_SECRET to that secret in your shell.
# For local HTTP only, set FF_HTTPS=0. For production HTTPS leave it enabled.
python app.py
```
Open http://127.0.0.1:8000. Register a free account. The local database persists on disk; do not commit it. Create an admin account locally with `flask --app app:create_app create-admin` after setting the same environment variables.

## What's included
- Responsive account registration/login, navigation, dashboard and saved opportunities.
- Profit/ROI calculator and manual sold-comparable research; eBay search links (no live listing feed).
- Optional AI photo identification via a configured Ollama vision model. Install Ollama separately on your own machine, choose an installed vision-capable model and set FF_OLLAMA_URL (e.g. http://127.0.0.1:11434) and FF_OLLAMA_MODEL to its exact model name. No provider configured means no scan charge. Model outputs are unverified identification, not real resale market prices. Local AI needs sufficient hardware; hosting or API usage may cost money.
- Three free daily AI scans, server-side transactional quota, £19.99 Pro plan display, admin controls and stored ad preferences. Actual payments and paid entitlement sync are not connected.
- Web-app manifest (installation support varies by browser; no offline private-data cache).

## Before public launch
This is a local MVP, not production-ready. Add verified email and password reset, admin MFA, durable server-side sessions/revocation, account deletion/export, privacy notices and retention, abuse controls and rate limiting behind a correctly configured proxy, production DB/backups, secure HTTPS WSGI deployment and monitoring. Add genuine marketplace data integrations subject to their terms, validated sold-price data, and billing webhooks/store entitlements. Choose actual Pro scan allowance and cost controls before enabling Pro. Integrate the ad SDK and certified CMP, signed callback routes, reporting integrations and native store builds as applicable. Ads and rewards are hard-disabled at the host API until those integrations are implemented; settings alone cannot activate ads. Never expose a local Ollama endpoint publicly. No live subscriptions or advertising are enabled. Development server is localhost only. GitHub hosts code, not this Python server.

See [monetisation guide](monetisation/README.md) for provider architecture and tests. Test locally:
```sh
python -m unittest -v test_app
cd monetisation
python -m unittest -v
```

## Hosted AI scanner (admin testing)
Cloudflare Workers AI is optional. Stay on Workers Free to avoid paid overages. In the Cloudflare dashboard use Workers AI > Use REST API and create an account-scoped Workers AI token. On the host, run `python setup_ai.py`, enter your Account ID and hidden token, and reload the web app. The secret file is outside the repository and created with private permissions. Only administrators can scan through this adapter, subject to provider and per-account rate limits. Do not upload personal data. Verify the provider call with a non-sensitive product image; live price data and production privacy review remain pending. Disable by removing `~/.ff_ai.json` and reloading. No credentials belong in GitHub or chat.

## Resale valuation
Use the Valuation tab to open eBay sold search and enter 3–10 comparable completed sales in GBP from the last 90 days. Median, range, profit, ROI and break-even are calculated server-side; duplicate listing IDs are rejected. All entries are user-reported, not independently checked; the tool does not fetch or scrape listings. Use the result in the existing calculator and save an opportunity. Valuation does not consume AI scans. Live automatic sold data remains unavailable without an approved licensed feed.

## eBay Browse integration (admin testing)
Join the free eBay Developers Program. Start with Sandbox keysets; production requires the applicable eBay approval and compliance with Buy API requirements and licence. Run `python setup_ebay.py` on the host, supply matching keyset credentials privately and reload. Admins can use Deal Finder API search. Sandbox results are clearly labelled and never linked as genuine deals. Active production prices are asking prices only. No completed-sale data is retrieved. Verify actual provider access, required listing display, disclosures, terms and quota before enabling beyond admin testing. Disable by removing `~/.ff_ebay.json` and reloading.

## Stripe sandbox checkout
In Stripe test mode create FlipFinder Pro with a GBP 19.99 monthly recurring price. Run `python setup_billing.py` on the host and enter the test secret key and recurring price ID. Reload, sign in as admin, and open Settings. The hosted checkout is test-only and its status is retrieved from Stripe by the server. No real payment, entitlement, or revenue entry is possible. Before production implement verified webhook reconciliation, lifecycle/cancellation, tax and consumer disclosures, and a production security review. Remove `~/.ff_billing_test.json` and reload to disable.

### Sandbox membership lifecycle
After returning from Stripe, Settings automatically verifies the session and subscription ownership, price, test mode and active status server-side. Verified test sessions display their billing status only to administrators. Administrators automatically receive complimentary Pro based on their server-side role, independent of any Stripe test subscription. They have no Free daily scan cap and no ads, subject to existing rate limits and provider availability. Removing the administrator role removes the complimentary entitlement unless the account has a separately verified paid entitlement. Complimentary access is excluded from customer conversion and revenue metrics; no paid entitlement or revenue is written. Test cancellations and undo are applied at period end through Stripe and reverified. The preview refreshes on sign-in, Settings entry or manual refresh; no background webhook sync exists yet. Production requires verified webhook-driven entitlement reconciliation and full lifecycle and security testing.

## Local advertising preview
All Free accounts can see test placements without a provider when they select a non-personalised or personalised preference and an administrator enables the master switch and desired placements (test only). Administrative controls remain restricted to administrators. Home and Saved banners use the configured cooldown; Deal Finder inserts a clearly labelled placeholder after every configured number of real production listings (none in sandbox or empty feeds). This is local UI only: no third-party calls, tracking, paid impressions, earnings or rewards. Pro and verified test membership previews suppress these placeholders. Live mode is rejected by the app until provider/CMP integration is ready. Reward settings remain stored for future use; no reward is granted in this preview. Changes are refreshed on navigation, focus and 30-second checks on eligible surfaces. Before public advertising, integrate a certified CMP as applicable, actual ad adapters and verified rewarded callbacks; see monetisation guide.

## Account security and self-service export
Existing databases gain an auth_sessions table automatically. Old signed cookies without a server-side session token require one fresh login after deployment. Sessions have a fixed 24-hour expiry; only token hashes are stored server-side. Password changes require the current password, rotate the current session and revoke all other sessions. Sign out all devices revokes every session for the account. The authenticated, CSRF-protected password-confirmed JSON export includes saved items, AI results, usage and advertising preference history; it does not include password hashes, session tokens or provider secrets. It is a limited self-service export, not a complete data subject rights process. Full account deletion, email verification, password recovery, MFA, retention policy and production security review are still needed. Requests already in flight may finish after session revocation.

## Optional administrator authenticator MFA
Settings > Account security > Administrator two-factor authentication: confirm your password, enter the displayed private setup key manually into a time-based authenticator (six digits, 30 seconds, SHA-1), and confirm a fresh code. Enrollment expires after ten minutes and revokes other sessions. Subsequent logins require the password and a fresh code; accepted time steps cannot be replayed. The seed is encrypted with a key derived from FF_SECRET, which must be securely backed up; it is not exported. No SMS or external service is required. To avoid locking out existing administrators, enrollment is optional during development. If the device is lost, the hosting-console owner may run `flask --app app:create_app reset-admin-mfa` with the same FF_SECRET and FF_DB configuration as WSGI, then re-enroll immediately. No public MFA reset endpoint. Backup codes, mandatory MFA, independent security testing and recovery policy remain production tasks.

### One-time authenticator recovery codes
New MFA enrolments return eight randomly generated 128-bit recovery codes once. Existing enrolled users can generate codes in Settings using their password and a fresh authenticator code. Store codes offline; the database retains only SHA-256 digests. Login accepts one unused recovery code in place of TOTP together with the password, consumes it atomically, and revokes previous sessions. Regeneration invalidates the entire previous set, requires fresh TOTP, and revokes other sessions. Hosting-console recovery remains the fallback. No SMS fees. Optional enrolment and independent security review remain outstanding.

## Email verification and password recovery (delivery disabled by default)
Configure authenticated implicit TLS SMTP port 465 in private ~/.ff_mail.json (keys host, user, password, from; permissions 0600) using a verified sender on a provider that supports this transport. Do not commit credentials. Verification requests are explicit in Settings; existing and new accounts can continue without verification in development. Password reset requires a previously verified email, applies to non-admin accounts only, preserves MFA and revokes all sessions. Administrator recovery remains via the hosting console. Links contain random 256-bit tokens in URL fragments, not request URLs; only hashes are stored, verification expires in 24h and reset in 30 minutes, and both are single-use. SMTP delivery is synchronous; generic reset replies do not disclose eligibility in the response body, but timing side channels and distributed abuse require further mitigation before production. No email is sent until configured. Verify actual deliverability and sender authentication, and update the fixed origin if migrating domains.

### Brevo HTTPS alternative (recommended)
If SMTP is refused, create a Brevo API key (not an SMTP key) and run `python setup_mail.py` interactively on the host. This replaces the private mail configuration with API credentials and the verified sender. `python setup_mail.py --test` submits one email to the configured sender and prints only HTTP status/error code on failure. Reload WSGI after configuration. API calls use HTTPS and refuse redirects; no secrets or verification tokens are logged. Brevo acceptance does not guarantee inbox delivery. Sender approval, API IP restrictions and delivery must be verified separately. Existing SMTP configuration remains supported until replaced.

## Controlled AI scanner beta
Admin > AI scanner controls enables Cloudflare scans for non-admin accounts with verified email (off by default). Free accounts retain three successful daily scans; administrators and paid-entitled accounts retain their exemption from the Free cap. A shared Cloudflare request-attempt limit, default 30 per UTC day and configurable 1–200, applies to everyone including admins. It is reserved atomically with user quota; a duplicate or denied scan consumes no additional shared slot. Provider errors restore the user's Free allowance but not the shared attempt budget since the provider may already have processed the request. This is not a token, neuron, or monetary spending cap; check the actual provider plan and usage and keep billing disabled or provider-side spending controls enabled before opening the beta. Existing per-account rate limits still apply. Verify email delivery, privacy notices and actual AI provider usage before enabling. Manual research remains available.

## Inventory and actual profit tracking
Saved opportunities start in Watching. Record purchase cost and incurred fees/shipping to move to Purchased, then enter actual sale proceeds and total actual fees/shipping/other costs to mark Sold. Actual amounts are user-entered, not marketplace-verified; realised profit equals proceeds minus actual purchase, fees and shipping/other. Include all relevant costs to avoid overstating profit. Overview separates unsold estimated profit, actual capital tied up in stock, realised profit and completed sales. A sold record can be corrected but not moved backward; deleting it removes its figures. Existing items stay intact via a separate lifecycle table. Account export includes lifecycle fields. This is a simple tracker, not tax or accounting software.

## AI scan history
The AI scan page lists up to 200 recent completed results for the authenticated account. Existing results remain available without invented timestamps. Users can reopen and delete results without calling AI or changing their quota; deleted request IDs remain reserved for replay protection. Confirm a product name before transferring it to manual Deal Finder or sold-price research. Titles and timestamps are included in the account export. Original photos are not stored by FlipFinder, though provider processing/retention is separate. History retention limits and production privacy review remain pending.

## Saved Deal Finder searches
All signed-in accounts can save up to 50 distinct keyword/maximum-price/sort combinations. Search records are private, synced through SQLite, and included in the account export. Active eBay links carry maximum item price and optional price-plus-postage sorting; sold links omit the active maximum and sort by ended recently. Gumtree and Facebook Marketplace shortcuts open their own search surfaces, not scraped or integrated listings. The admin-only Browse API reuses the same price and sort inputs. No background polling, alerts, marketplace scraping or automatic valuation. External filters are subject to marketplace behaviour; actual results must be checked.

## Deal assessment and purchase targets
Calculator and valuation accept a minimum estimated profit (default £20) and integer ROI target (default 30%). Maximum purchase price meets both constraints using fixed entered fees and shipping, rounded down to a penny; impossible targets are labelled rather than represented as a zero-price opportunity. Valuation also shows profit at the lowest/highest user-entered comparable and a lower-price target purchase ceiling. Assessment is a deterministic target check, not a probability, demand forecast or verified recommendation. Margin uses selling price as denominator; ROI uses total entered cost. Targets are calculation inputs, not persisted membership or inventory settings. No additional AI or marketplace calls.

## Sales analytics
All accounts can review 3, 6 or 12 calendar months including the current month. The dashboard aggregates existing authenticated inventory rows (maximum 200 items) locally, in GBP pence, using Europe/London calendar months and the original recorded sale timestamp, not a marketplace transaction date. Shows revenue, entered costs, realised profit, ROI, margin, average profit, monthly signed profit bars and table, highest-profit recorded sales and current stock separately. No new API, external chart library, AI usage or estimated revenue. Empty periods and undefined ratios are labelled. Corrections/deletions affect totals; this is not an accounting ledger. Optional frontend aggregation test: `node test_analytics.mjs` (requires Node.js).

## CSV reports
Saved exports all inventory (including watching, purchased and sold items) with separate estimated and actual GBP figures, recorded timestamps and notes. Analytics exports individual recorded sales and monthly totals for the selected 3, 6 or 12 UK calendar months, matching dashboard inclusion rules. Files are generated locally in the browser from the authenticated account's existing item response, with UTF-8 BOM, quoted cells and formula-like user text neutralised. Numeric cells have decimal GBP values, with unknown actual figures blank. No external export provider or new charges; private files should be stored securely. These are editable records, not formal accounting or tax statements. Optional frontend tests: `node test_analytics.mjs` and `node test_reports.mjs`.

## Installable web app
FlipFinder includes a standalone web app manifest, raster home-screen icons at 180/192/512 pixels and a root-scope network-only service worker. Installation instructions and a browser install button (where supported) appear below the workspace. HTTPS and a compatible browser are required. No account pages, API responses, photos or credentials are saved by the service worker; offline navigation displays a generic reconnect message. This is a web app, not a native App Store or Google Play package. Verify installation on real iOS/Android devices after deployment.

## Mobile navigation
At viewport widths up to 700px the signed-in workspace uses a fixed bottom bar (Home, Deals, Scan, Saved, More). More opens Valuation, Calculator, Analytics, Settings and Admin for authorised administrators only. Desktop retains the full navigation. Active pages are marked with aria-current; More supports Escape, close and focus return. Mobile layouts include safe-area padding and larger touch targets. This is a responsive web interface, not a new native app. Verify actual phone layout, keyboard behaviour and scrolling after deployment.

## Welcome and optional onboarding
Signed-out users see a three-step introduction and accurate beta availability messaging. The signed-in home page includes a non-blocking first-flip guide with progress derived from saved searches, scan results, saved items and recorded sales. Manual research is an alternative to AI. Dismissal is stored per account and included in the data export; Settings can reopen the guide. Existing users may see it once after updating unless they hide it. Progress reflects current records, so deleting them can change progress. No new AI calls, email sends or analytics tracking are triggered by onboarding.
