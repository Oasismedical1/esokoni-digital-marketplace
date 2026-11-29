# Deploying ESOKONI

Render (API, website, database, jobs) + Cloudflare (esokoni.com DNS, R2 photos) + Brevo (e-mail).

| Address | What | Render service |
|---|---|---|
| https://esokoni.com (and www) | the website | esokoni-web |
| https://api.esokoni.com | Django API and admin | esokoni-api |
| https://media.esokoni.com | photos and videos | Cloudflare R2 bucket `esokoni-media` |

**Expected monthly cost to start:** 2 web services on Starter ($7 each) + Postgres Basic-256mb ($6)
+ 3 scheduled jobs (about $1 each minimum) = **about $23-30**. R2 and Brevo start free.
Check Render's pricing page before you subscribe; prices change.

> **Never upload `.env` to GitHub.** All secrets go into Render's dashboard only.
> **Payments stay in sandbox** (`PESAPAL_ENV=sandbox`) until Pesapal approves the merchant account.

---

## Step 0 - Before anything (on your computer)

1. GitHub repository is **private**.
2. `.env` is not tracked. In the project folder:
   ```
   git rm --cached .env
   git status
   ```
   `git status` must NOT list `.env`. (The old database password that was exposed must be changed:
   you will use a brand-new Render database anyway.)
3. The frontend has no `.git` folder of its own (one repository for everything), and
   `frontend/package-lock.json` is committed.
4. Install the new packages and check nothing broke:
   ```
   cd backend
   pip install -r requirements.txt
   python manage.py check
   python manage.py test apps --keepdb
   cd ..
   cd frontend
   npm run build
   cd ..
   ```
5. Commit and push:
   ```
   git add -A
   git commit -m "Deploy kit for Render"
   git push
   ```

## Step 1 - Cloudflare R2 (photos)

1. Cloudflare dashboard -> **R2 Object Storage** -> enable it (free tier: 10 GB stored, free downloads).
2. Create bucket **esokoni-media** (photos, logos, videos - public).
3. Create bucket **esokoni-private** (IDs, licences, evidence - stays private, no public access).
4. Open **esokoni-media** -> Settings -> **Custom Domains** -> Connect domain -> `media.esokoni.com`.
   Do NOT connect any domain or public URL to esokoni-private.
5. R2 -> **Manage API tokens** -> Create token: *Object Read & Write*, limited to the two buckets.
   Copy the **Access Key ID**, **Secret Access Key** and your **Account ID** (shown on the R2 page).
   Keep them for step 4.

## Step 2 - Brevo (e-mail)

1. Sign up at brevo.com (free plan: 300 e-mails a day).
2. **Senders, Domains & Dedicated IPs -> Domains -> Add a domain** -> `esokoni.com`.
   Brevo shows DNS records (a `brevo-code` TXT, DKIM records, and a DMARC TXT).
   Add each one in Cloudflare -> esokoni.com -> **DNS** -> Add record, with the proxy **off (grey cloud)**.
   Click *Authenticate* in Brevo when done. This keeps ESOKONI e-mails out of spam.
3. Add sender `no-reply@esokoni.com` (name: ESOKONI).
4. **SMTP & API -> SMTP** tab -> *Generate a new SMTP key*. Copy the **Login** (looks like
   `xxxx@smtp-brevo.com`) and the **SMTP key**. Keep them for step 4.

## Step 3 - Render Blueprint

1. Sign up at render.com with GitHub and allow access to the ESOKONI repository.
2. Add a payment card (Starter services are paid; the free tier sleeps and loses uploads).
3. **New -> Blueprint** -> pick the repository. Render reads `render.yaml` and shows:
   esokoni-db, esokoni-api, esokoni-web, esokoni-outbox, esokoni-hourly, esokoni-daily, and the
   environment group esokoni-shared. Click **Apply**.
4. The first deploy of esokoni-api runs `migrate` automatically. Wait until both web services are *Live*.
   They work at their `.onrender.com` addresses before the domain is connected.

## Step 4 - Secrets (Render dashboard -> Environment Groups -> esokoni-shared)

Add these keys (Add Environment Variable), then **Save**. Every service using the group restarts.

| Key | Value |
|---|---|
| EMAIL_HOST_USER | Brevo SMTP login |
| EMAIL_HOST_PASSWORD | Brevo SMTP key |
| R2_ACCOUNT_ID | Cloudflare account id |
| R2_ACCESS_KEY_ID | R2 token access key |
| R2_SECRET_ACCESS_KEY | R2 token secret |
| PESAPAL_CONSUMER_KEY | Pesapal **sandbox** key |
| PESAPAL_CONSUMER_SECRET | Pesapal **sandbox** secret |
| PESAPAL_IPN_ID | from step 6 |
| MTN_MOMO_MERCHANT_CODE | MTN merchant code |
| AIRTEL_MERCHANT_CODE | Airtel merchant code |
| ESOKONI_LEGAL_NAME | Teso Digital Technologies Ltd (as registered) |
| ESOKONI_TIN | URA TIN |
| AT_USERNAME / AT_API_KEY / AT_SENDER_ID / COMMS_SMS_PROVIDER=africastalking | only when SMS is ready |
| FLUTTERWAVE_* | only if you use Flutterwave (TEST keys first) |

Until the R2 keys are set, uploads are saved on the server's disk and **lost at the next deploy** -
so set R2 before anyone posts adverts.

## Step 5 - Connect esokoni.com (Cloudflare DNS)

1. Render -> esokoni-web -> **Settings -> Custom Domains**: esokoni.com and www.esokoni.com are listed
   (from render.yaml). Render -> esokoni-api: api.esokoni.com. Each shows the target, e.g.
   `esokoni-web.onrender.com` (copy the exact names from Render).
2. Cloudflare -> esokoni.com -> **DNS -> Records**:

   | Type | Name | Target | Proxy |
   |---|---|---|---|
   | CNAME | `@` | esokoni-web.onrender.com | DNS only first |
   | CNAME | `www` | esokoni-web.onrender.com | DNS only first |
   | CNAME | `api` | esokoni-api.onrender.com | DNS only first |
   (`media` was added by R2 in step 1.)

3. Back in Render click **Verify** on each domain and wait for the certificate (*Certificate issued*).
4. Then in Cloudflare you may turn the proxy on (orange cloud) for `@`, `www` and `api`.
5. Cloudflare -> **SSL/TLS -> Overview -> Full (strict)**. Never "Flexible" (causes endless redirects).
6. Cloudflare -> **Security -> Bots**: keep *Bot Fight Mode* OFF - the website's server talks to
   api.esokoni.com and must not be challenged. Use Security rules for real attacks instead.

## Step 6 - First commands (Render -> esokoni-api -> **Shell**)

```
python manage.py createsuperuser
python manage.py seed_countries
python manage.py seed_uganda
python manage.py admin_seed_roles
python manage.py billing_seed
python manage.py billing_apply_strategy            # shows the new prices (dry run)
python manage.py billing_apply_strategy --apply    # applies them
python manage.py seed_pages
python manage.py pesapal_register_ipn https://api.esokoni.com/api/v1/billing/pesapal/ipn/
python manage.py comms_test --channel email --to you@example.com   # check e-mail works
```
Copy the printed `PESAPAL_IPN_ID` into esokoni-shared (step 4).

**Categories from your computer.** On your computer, in the folder with manage.py:
```
python manage.py dumpdata categories --indent 2 -o categories.json
```
Render -> esokoni-db -> **Connect -> External** - copy the External Database URL. Then, in the same
PowerShell window (it is only used for this window, never saved):
```
$env:DATABASE_URL = "postgresql://...external url..."
python manage.py loaddata categories.json
Remove-Item Env:DATABASE_URL
```
Delete `categories.json` afterwards (do not commit it).

Sign in at https://api.esokoni.com/admin/ - staff must set up two-factor sign-in (it is required live).

## Step 7 - Check

- https://esokoni.com opens; adverts list; https://api.esokoni.com/api/v1/health/ answers.
- Register a test account: the verification e-mail arrives (check spam the first time).
- Post a test advert with a photo: the photo address starts with https://media.esokoni.com/.
- Pay a test invoice with Pesapal **sandbox**: the package activates only after Django confirms it
  with Pesapal (never from the browser redirect).
- Render -> each cron job -> *Trigger Run* once and read the logs.
- Delete the test advert and account.

## Going live with payments (only after Pesapal approval)

1. In esokoni-shared set `PESAPAL_ENV=live` and the **live** key and secret.
2. Run `pesapal_register_ipn` again (live) and replace `PESAPAL_IPN_ID`.
3. Make one small real payment and confirm it on the real statement.
4. MTN/Airtel merchant-code payments: staff confirm each one against the real statement before
   approving.

## Day to day

- **Deploy:** push to GitHub; Render builds and deploys automatically (migrations run first).
- **Logs:** Render -> service -> Logs.
- **Backups:** Render keeps daily database backups on paid plans; also download one monthly:
  Render -> esokoni-db -> Backups (or `pg_dump` with the external URL).
- **Upgrade path when ESOKONI grows:** database 0.5c-1g (Basic-1gb, about $19), API to 1c-2g (Standard,
  about $25), then more instances. Raise `SECURE_HSTS_SECONDS` to 31536000 once https is stable.
