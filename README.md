# ESOKONI

Uganda-first, multi-category classified advertising and discovery marketplace. Buyers discover and contact advertisers; item transactions are completed directly between the parties. No compulsory item checkout in the initial release.

## Stack
- Backend: Python, Django, Django REST Framework, PostgreSQL
- Website: Next.js, TypeScript, Tailwind CSS
- Future mobile app: Flutter, sharing the same API

## Backend setup (terminal in backend/)
```bash
python -m venv .venv
.venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
Create a PostgreSQL database named `esokoni` and configure backend/.env.

## Website setup (terminal in website/)
```bash
npm install
copy .env.local.example .env.local
npm run dev
```
Open http://localhost:3000.

The login and registration pages are starter UI only. Connect them to secure Django authentication before enabling real accounts. Add OTP, moderation, payment verification, privacy controls, tests, backups and monitoring before production.
