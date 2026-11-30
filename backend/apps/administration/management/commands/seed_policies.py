"""Draft legal documents for ESOKONI (Terms, Privacy and seven more), written for how ESOKONI
actually works. They are saved as DRAFTS so they can be read and checked by a Ugandan lawyer first.

    python manage.py seed_policies                     # create drafts (never overwrites edited ones)
    python manage.py seed_policies --publish           # also publish v1.0 where nothing is published yet
    python manage.py seed_policies --company "Teso Digital Technologies Ltd" --email support@esokoni.com \
        --phone "+256 700 000000" --address "Plot .., Soroti City"

Company details come from the options above, or from settings: ESOKONI_LEGAL_NAME, ESOKONI_ADDRESS,
ESOKONI_SUPPORT_EMAIL, ESOKONI_SUPPORT_PHONE. Publishing is refused while any detail is missing.
"""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.administration.models import PolicyDocument

VERSION = "1.0"

TERMS = """
These Terms and Conditions ("Terms") apply to everyone who uses ESOKONI at [[SITE]] or in the ESOKONI app.
ESOKONI is operated by [[COMPANY]], [[ADDRESS]], Uganda ("ESOKONI", "we", "us"). By creating an account,
posting an advert, contacting a seller or placing an order you agree to these Terms. If you do not agree,
do not use ESOKONI.

## 1. What ESOKONI is
- ESOKONI is an online classified marketplace. It lets sellers, businesses and service providers ("sellers")
  advertise, and lets buyers find them, contact them and place orders.
- **ESOKONI is not the seller, buyer, agent or owner of anything advertised.** The sale, rental or service is a
  contract between the buyer and the seller only. We do not inspect, own, store, deliver or guarantee items.
- Except for ESOKONI's own paid services (packages, promotions and advertising), **ESOKONI does not receive or
  hold money for any sale.** Buyers pay sellers directly.

## 2. Accounts
- You must be at least 18 years old, or use ESOKONI with a parent or guardian's permission.
- Give true details and keep your phone number and e-mail up to date. You are responsible for everything done with
  your account. Keep your password private and use two-step sign-in if offered. Staff accounts must use it.
- One person or business may hold more than one account only for a genuine reason (for example a business and a
  personal account). Accounts used to get around a suspension will be closed.
- Verification badges ("Phone verified", "Verified business", "Identity verified") show only that we checked
  the stated document or number at that time. They are not a guarantee of honesty or quality.

## 3. Adverts
- You may advertise only things you own or are authorised to sell, rent or offer. Agents must say so and be able to
  show the owner's authorisation.
- Adverts must be truthful: correct title, category, price, condition, location and real photos of the item.
- Do not post anything in the Prohibited Items Policy, anything illegal in Uganda, or the same item more than once.
- Adverts may be checked before or after they appear. We may refuse, edit the category of, suspend or remove an
  advert, and may suspend an account, if we reasonably believe these Terms or the law are broken. You can appeal
  from your account.
- Adverts run for the period shown when you post them and then expire. You can renew or repost them.
- You keep ownership of your text and photos. You allow ESOKONI to show, resize, store and share them (for example on
  social media, in search engines and in ESOKONI's own promotion) while the advert is on ESOKONI and for a reasonable
  time after.

## 4. Contacting sellers, messages and orders
- Use ESOKONI Messages, calls and WhatsApp only to discuss the advert. No spam, harassment or requests for codes,
  PINs or passwords.
- **Online orders** are requests from a buyer to a seller. The seller may accept or decline. When accepted, the buyer
  pays the seller on pickup or delivery as agreed between them. Stock numbers and delivery fees are set by the seller.
- Disputes about price, quality, delivery or refunds of goods are between buyer and seller. We may help by looking at
  messages and order history and may act against accounts that break these Terms, but we cannot force a refund.
- For your safety: meet in public places, inspect before you pay, never send money in advance to someone you do not
  know, and check land and vehicles with the official registries before paying.

## 5. ESOKONI's paid services
- Packages, promotions (for example Featured or Boosted adverts) and advertising are charged at the prices shown
  in Uganda Shillings when you buy. Payments are processed by our payment partners (such as Pesapal and mobile money).
- A package or promotion starts only after the payment is confirmed to us by the payment partner.
- Refunds follow the Subscription and Refund Policy. Promotion improves visibility; it does not guarantee a sale.

## 6. Reviews and ratings
Buyers who received an order may rate the seller. Ratings must be honest and about that order. We may hide ratings
that are fake, abusive, or written for payment.

## 7. Things you must not do
Break the law; post false, misleading or stolen content; use another person's photos or identity; collect other
users' details for other purposes; copy ESOKONI's content or data in bulk (scraping); interfere with the site's
security or operation; or try to move a payment for ESOKONI's own services outside ESOKONI.

## 8. Our responsibility
- We work to keep ESOKONI available and safe, but we provide it "as is". We do not promise that it will always be
  available, error-free, or that adverts are accurate.
- To the extent the law allows, ESOKONI is not liable for losses from dealings between users, from items or services
  advertised, or for indirect losses. Our total liability to you for any claim is limited to what you paid ESOKONI in
  the 3 months before the claim. Nothing in these Terms removes rights you have under Ugandan law that cannot be removed.

## 9. Ending use
You can close your account at any time from Account settings. We may suspend or close accounts that break these Terms,
with notice where reasonable. Some records are kept after closing as explained in the Privacy Policy.

## 10. Changes
We may update these Terms. The current version and its date are always on this page. For important changes we will
tell you by notice on ESOKONI or by e-mail, and may ask you to accept them.

## 11. Law and disputes
These Terms are governed by the laws of Uganda. Please contact us first at [[EMAIL]] or [[PHONE]] so we can try to
solve the matter. If it is not solved, the courts of Uganda will decide.
"""

PRIVACY = """
This Privacy Policy explains how [[COMPANY]] ("ESOKONI", "we") collects and uses personal data when you use
ESOKONI at [[SITE]] and in the ESOKONI app, and the rights you have under the Data Protection and Privacy Act, 2019
of Uganda and its regulations.

**Contact for privacy matters:** [[EMAIL]] · [[PHONE]] · [[ADDRESS]]

## 1. Data we collect
- **Account:** name, e-mail, phone number, password (stored only in scrambled form), account type, profile photo,
  district/location and any description you add.
- **Verification:** for business or identity checks, the documents you upload (for example business registration or
  ID), kept in private storage that only authorised staff can open.
- **Adverts:** text, photos, videos, price and location you publish. These are public.
- **Messages, enquiries and orders:** what buyers and sellers send each other on ESOKONI, order details (items,
  quantity, pickup or delivery address, phone, notes) and order history.
- **Payments for ESOKONI services:** invoice details and the payment reference and status from our payment partner.
  We do not receive or store your mobile money PIN or full card number.
- **Use of the site:** pages viewed, searches, saved adverts, device and browser type, IP address and approximate
  location, and counts of advert views and clicks used for seller statistics.
- **Safety:** reports, appeals, moderation decisions and security logs (for example sign-in attempts).

## 2. Why we use it (and our legal basis)
- To create and run your account and show your adverts (to perform our agreement with you).
- To let buyers and sellers contact each other, send orders and keep order history (agreement).
- To send messages you asked for or need: sign-in codes, order and enquiry alerts, payment receipts (agreement and
  legitimate interest). You choose optional channels such as e-mail, SMS, WhatsApp and push in Notification settings.
- To keep ESOKONI safe: check adverts, detect fraud, spam and duplicate photos, handle reports and appeals
  (legitimate interest and legal obligation).
- To improve ESOKONI and give sellers statistics such as views and clicks, using counts rather than personal details
  where possible (legitimate interest).
- To keep accounting and tax records (legal obligation).
- Offers and news only with your consent; you can turn them off at any time.

## 3. Who can see your data
- **Other users:** your adverts, public profile name, business page and ratings are public. Your phone number is shown
  when a buyer presses to see it or contacts you. When a buyer places an order, the seller sees the buyer's name,
  phone, delivery address and note.
- **Service providers** who work for us under contract: hosting and storage (for example Render and Cloudflare),
  e-mail and SMS delivery (for example Brevo and SMS providers), payment partners (for example Pesapal). They may use
  the data only to provide their service to us.
- **Authorities** when the law requires it, or to protect people from fraud or harm.
- We do not sell your personal data.

## 4. Data outside Uganda
Some of our service providers store data on servers outside Uganda. We use providers that protect data to a standard
at least equal to Ugandan law, and we transfer only what the service needs.

## 5. How long we keep data
- Account details: while your account is open. After you close it, we remove or anonymise it within 90 days, except
  what we must keep below.
- Adverts: removed from public view when they expire or are deleted; kept privately for up to 12 months for safety
  and disputes.
- Messages and orders: kept while your account is open and up to 12 months after, so disputes can be checked.
- Payment and invoice records: kept for the period required by tax law (generally at least 5 years).
- Reports, moderation and security records: up to 24 months, longer if a case is open.

## 6. Your rights
You may ask to: get a copy of your data; correct wrong data; delete your data (where we are not required to keep it);
object to or stop certain processing, including direct marketing; and withdraw consent. Use Account settings or write
to [[EMAIL]]. We reply within the time set by law. If you are not satisfied, you may complain to the Personal Data
Protection Office (PDPO) of Uganda.

## 7. Security
Passwords are stored scrambled; connections use HTTPS; private documents are kept in private storage; staff access is
limited by role, protected with two-step sign-in and recorded. No system is perfectly secure; if a breach puts your
data at risk, we will inform you and the regulator as the law requires.

## 8. Children
ESOKONI is not meant for children under 18 without a parent or guardian. We do not knowingly collect children's data
for marketing.

## 9. Cookies
See the Cookie Policy for how ESOKONI uses cookies and similar storage.

## 10. Changes
We may update this policy. The current version and date are on this page; for important changes we will tell you on
ESOKONI or by e-mail.
"""

ADVERTISER = """
This Advertiser Agreement adds to the Terms and Conditions for anyone who posts adverts, runs a business page or buys
packages, promotions or banner advertising on ESOKONI, operated by [[COMPANY]].

## 1. Your promises
- You own, or are authorised to sell, rent or offer, everything you advertise, and you have the right to use the photos
  and text you upload.
- Your adverts are truthful and kept up to date. Mark items as sold and keep your stock correct if you accept online orders.
- You hold any licence the law requires for what you sell or offer (for example food, medicines, alcohol, property
  agency or transport services) and you follow Uganda's consumer protection and tax laws.
- You will answer enquiries and orders honestly and promptly, and honour orders you accept.

## 2. Online orders
- If you switch on online orders, buyers may send orders. Accept or decline each one; orders not answered within the
  set time close automatically.
- You collect payment from the buyer on pickup or delivery. ESOKONI is not part of the sale and does not collect,
  hold or guarantee the money.
- You are responsible for the item, delivery, returns and any refund to the buyer.

## 3. Business pages and team members
Business owners are responsible for what their team members do on ESOKONI. Remove access for people who leave.

## 4. Packages, promotions and advertising
- Prices, limits (for example number of live adverts, photos, staff, featured credits) and durations are those shown
  when you buy. A package or promotion starts after the payment is confirmed by the payment partner.
- Promotion and banners improve visibility. They do not guarantee views, enquiries or sales. Advert statistics are
  provided for guidance.
- Banner and campaign advertising may be agreed by custom invoice; artwork must follow these rules and Ugandan
  advertising law, and may be refused.
- Refunds follow the Subscription and Refund Policy.

## 5. Moderation
We may check, refuse, suspend or remove adverts or business pages that break the rules, and may suspend accounts.
Paid time is not refunded when an advert is removed for breaking the rules. You can appeal from your account.

## 6. Responsibility
You are responsible for claims that arise from your adverts or your dealings with buyers, and you agree to cover
ESOKONI's reasonable costs if a claim is brought against ESOKONI because of them.
"""

ACCEPTABLE = """
This policy explains how everyone must behave on ESOKONI. It is part of the Terms and Conditions.

## Do
- Be honest in adverts, messages, orders and ratings.
- Be respectful. Reply politely, even when you decline.
- Keep conversations about the advert or order.
- Report adverts, messages or users that look like fraud or abuse.

## Do not
- Post fake, misleading or duplicate adverts, or adverts in the wrong category to get more views.
- Use someone else's photos, name, business name or identity.
- Ask for or send money in advance by tricks, fake receipts, fake payment messages or "agent fees".
- Ask anyone for sign-in codes, PINs or passwords. ESOKONI staff will never ask for them.
- Harass, threaten, insult or discriminate against anyone, or send sexual content.
- Send spam, chain messages or advertising for other websites in messages.
- Place fake orders, or orders you do not mean to collect.
- Write fake ratings or offer anything in return for a rating.
- Copy ESOKONI's adverts or data in bulk, or use bots.
- Try to break into accounts or the system, or test our security without written permission.

## What happens if the rules are broken
Depending on how serious it is: a warning, removal of content, limits on posting or messaging, suspension, or closing
the account. Serious crimes may be reported to the police. You can appeal decisions from your account.
"""

PROHIBITED = """
These items and services may not be advertised or ordered on ESOKONI. The list is not complete: anything illegal in
Uganda is also prohibited. When unsure, contact us before posting.

## Never allowed
- Illegal drugs, and equipment for using them.
- Firearms, ammunition, explosives and parts; weapons meant to injure.
- Stolen goods, goods without proof of ownership, and items with removed or changed serial numbers or chassis numbers.
- Counterfeit, fake or pirated goods, and copies of films, music, software or books.
- Human body parts, organs, blood, and any service related to human trafficking or forced labour.
- Wildlife and wildlife products protected by law (for example ivory, pangolin scales, skins of protected species).
- Prescription medicines, injectable drugs, and medical devices that need a licence, unless the seller is a licensed
  pharmacy or supplier and the law allows it.
- Fake documents: IDs, passports, certificates, number plates, land titles, academic papers.
- Lottery, gambling and "investment" schemes promising returns, pyramid schemes, and loans by unlicensed lenders.
- Personal data, hacked accounts, SIM cards registered to other people, and spying software.
- Adult sexual content and services.
- Hazardous chemicals and pesticides that are banned in Uganda.
- Government or official property, uniforms and equipment not for public sale.

## Allowed only with conditions
- **Land and houses:** only by the owner or an authorised agent; see the Property Advertising Disclaimer.
- **Vehicles:** must have papers in the seller's name or the owner's authority.
- **Food, herbal and cosmetic products:** must be safe, correctly labelled and, where required, approved by the
  relevant authority.
- **Alcohol and tobacco:** not to under-18s, and only where the seller is licensed.
- **Animals and livestock:** healthy, legally owned, with movement permits where required.
- **Jobs and opportunities:** real jobs only; never ask applicants for money.

Adverts that break this policy are removed and the account may be suspended or reported to the authorities.
"""

PROPERTY = """
ESOKONI shows property adverts (land, houses, rentals, commercial spaces) supplied by owners, agents and businesses.

- **ESOKONI does not check land titles or confirm who legally owns a property.** The details in an advert come from
  the advertiser.
- Adverts by agents are marked. Ask the agent for written authority from the owner.
- Before paying anything: visit the property; meet the owner; get a search of the title at the Ministry of Lands land
  registry (or the local land board for customary land); check boundaries, access and any disputes with neighbours
  and local leaders; and use a lawyer for the sale agreement.
- Never pay a deposit or "viewing fee" before you have seen the property and checked the papers.
- Rentals: get a written tenancy agreement and a receipt for every payment.
- Report adverts that look false. ESOKONI may remove property adverts that cannot be supported.
"""

REFUNDS = """
This policy covers money paid to ESOKONI ([[COMPANY]]) for packages, promotions and advertising. It does not cover
goods or services bought from sellers; those are between the buyer and the seller.

## 1. Prices and payment
Prices are shown in Uganda Shillings before you pay. Payments go through our payment partners. A package or
promotion starts only when the payment is confirmed to us; leaving the payment page early does not activate it.

## 2. Packages
- Packages run for the period shown (for example 30 days) from activation. They do not renew unless you pay again.
- You may cancel at any time; the package stays active until the end of the paid period.

## 3. When you can get a refund
- **Charged but nothing activated:** if your payment was taken but the package or promotion was not activated and we
  cannot fix it, you get a full refund.
- **Charged twice:** the extra payment is refunded in full.
- **Within 48 hours, unused:** a promotion or package you have not used yet (no promoted advert shown, no credits
  used) can be refunded if you ask within 48 hours of payment.
- **Our fault:** if ESOKONI is unavailable for a long time and you could not use what you paid for, we will extend
  the period or refund the unused part.

## 4. When refunds are not given
- After a promotion has started showing, or package features have been used.
- When an advert or account was removed or suspended for breaking the rules.
- Because a promotion did not bring the number of sales or enquiries you hoped for.

## 5. How to ask
Write to [[EMAIL]] or call [[PHONE]] with your invoice number. We reply within 5 working days. Approved refunds are
paid back by the same method (for example the same mobile money number) within 14 days, less any charge the payment
partner does not return to us.
"""

COOKIES = """
ESOKONI uses cookies and similar storage on your device to make the site work and to understand how it is used.

## Cookies we use
- **Essential:** keep you signed in securely (HttpOnly cookies that page scripts cannot read), protect forms against
  misuse, and remember your choices such as location. ESOKONI cannot work without these.
- **Preferences:** small notes in your browser, for example that you have already seen the welcome message today,
  or your last search filters.
- **Statistics:** counts of advert views and clicks, sent in small batches without names, so sellers can see how their
  adverts perform. If we add a separate analytics tool, it will be listed here.

We do not use cookies to sell your data or for advertising by other companies.

## Your choices
You can delete or block cookies in your browser settings. If you block essential cookies you will not be able to sign in.
"""

COMPLAINTS = """
If something goes wrong on ESOKONI, tell us. Here is how complaints and reports are handled.

## 1. Report an advert, message or user
Use **Report** on the advert, in the chat, or on the seller's page. Choose the reason (for example scam, fake,
stolen, wrong category, abuse) and add details. Reports are confidential: the other person is not told who reported.

## 2. What we do
- Every report is reviewed by ESOKONI staff. Serious reports (fraud, threats, stolen goods, danger to someone) are
  handled first, usually within 24 hours; others within 3 working days.
- We may remove content, limit or suspend accounts, and, for crimes, give information to the police as the law allows.
- You can follow your reports in My ESOKONI > My reports.

## 3. Complaints about ESOKONI itself
For complaints about our service, payments for packages or promotions, or staff, write to [[EMAIL]] or call
[[PHONE]]. We confirm receipt within 2 working days and aim to give a full answer within 10 working days.

## 4. Appeals
If your advert was removed or your account limited, you can appeal from your account within 30 days. A different staff
member reviews the appeal and the decision is explained to you.

## 5. Problems with a seller or buyer
Disputes over goods, delivery or refunds are between buyer and seller, but we will look at the messages and order
history, may contact both sides, and will act against accounts that break our rules.

## 6. Privacy complaints
See the Privacy Policy. You may also complain to the Personal Data Protection Office (PDPO) of Uganda.

## 7. Emergencies
If you are in danger or have been robbed, contact the police first (999 or 112), then report on ESOKONI.
"""

DOCS = [
    ("terms", "Terms and Conditions", TERMS),
    ("privacy", "Privacy Policy", PRIVACY),
    ("advertiser", "Advertiser Agreement", ADVERTISER),
    ("acceptable_use", "Acceptable Use Policy", ACCEPTABLE),
    ("prohibited_items", "Prohibited Items Policy", PROHIBITED),
    ("property_disclaimer", "Property Advertising Disclaimer", PROPERTY),
    ("refunds", "Subscription and Refund Policy", REFUNDS),
    ("cookies", "Cookie Policy", COOKIES),
    ("complaints", "Complaints and Reporting Procedure", COMPLAINTS),
]


class Command(BaseCommand):
    help = "Create ESOKONI's draft legal documents (Terms, Privacy and 7 more). --publish publishes v1.0."

    def add_arguments(self, parser):
        parser.add_argument("--publish", action="store_true", help="Publish v1.0 of each where nothing is published yet")
        parser.add_argument("--company", default="")
        parser.add_argument("--email", default="")
        parser.add_argument("--phone", default="")
        parser.add_argument("--address", default="")

    def handle(self, *args, **o):
        details = {
            "[[COMPANY]]": o["company"] or getattr(settings, "ESOKONI_LEGAL_NAME", "") or "",
            "[[EMAIL]]": o["email"] or getattr(settings, "ESOKONI_SUPPORT_EMAIL", "") or "",
            "[[PHONE]]": o["phone"] or getattr(settings, "ESOKONI_SUPPORT_PHONE", "") or "",
            "[[ADDRESS]]": o["address"] or getattr(settings, "ESOKONI_ADDRESS", "") or "",
        }
        if details["[[COMPANY]]"] in ("", "ESOKONI"):
            details["[[COMPANY]]"] = ""
        site = (getattr(settings, "ESOKONI_SITE_URL", "") or "https://esokoni.com").replace("https://", "").replace("http://", "").rstrip("/")
        missing = [k.strip("[]").lower() for k, v in details.items() if not v]
        if o["publish"] and missing:
            raise CommandError("Add the company " + ", ".join(missing) + " before publishing "
                               "(options --company --email --phone --address, or the ESOKONI_* settings).")
        created = published = 0
        for kind, title, text in DOCS:
            body = text.strip().replace("[[SITE]]", site)
            for token, value in details.items():
                body = body.replace(token, value or f"[{token.strip('[]').lower()} to be added]")
            doc = PolicyDocument.objects.filter(kind=kind, version=VERSION).first()
            if doc is None:
                doc = PolicyDocument.objects.create(kind=kind, version=VERSION, title=title, content=body)
                created += 1
                self.stdout.write(f"  DRAFT   {title} v{VERSION}")
            elif not doc.is_current and "to be added]" in doc.content and not missing:
                doc.content = body  # fill in the company details in an unpublished draft
                doc.save(update_fields=["content"])
                self.stdout.write(f"  FILLED  {title} v{VERSION} (company details added)")
            else:
                self.stdout.write(f"  SAME    {title} v{VERSION}")
            if o["publish"] and not PolicyDocument.objects.filter(kind=kind, is_current=True).exists():
                with transaction.atomic():
                    doc.is_current, doc.published_at = True, timezone.now()
                    doc.save(update_fields=["is_current", "published_at"])
                published += 1
                self.stdout.write(f"  PUBLISHED {title}")
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS(f"Drafts created: {created}. Published: {published}."))
        if missing:
            self.stdout.write(self.style.WARNING("Missing company details: " + ", ".join(missing) +
                                                 ". Run again with --company/--email/--phone/--address."))
        self.stdout.write("Have a Ugandan lawyer read the Terms, Privacy and Refund policies before going live. "
                          "Edit any document in Django admin > Policy documents.")
