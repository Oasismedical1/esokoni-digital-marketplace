from django.core.management.base import BaseCommand

from apps.content.models import Page

PAGES = [
    ("about", "About ESOKONI", "ESOKONI is a Ugandan online marketplace connecting buyers and sellers.", """# About ESOKONI

ESOKONI is an online marketplace made in Uganda by Teso Digital Technologies. Individuals and businesses
advertise land, property, vehicles, phones, livestock, farm produce, equipment and services, and buyers
find them by category and location.

**Building connections. Creating opportunities.**

- Free adverts for individuals, with paid packages for more adverts and promotion
- Verified businesses with their own storefront
- Every advert is checked before it goes live
"""),
    ("how-it-works", "How ESOKONI works", "Post an advert, get enquiries, close the deal safely.", """# How ESOKONI works

## Selling
1. Create a free account and confirm your phone number.
2. Post your advert with clear photos, an honest description and a fair price.
3. Our team checks the advert, usually within a few hours.
4. Buyers contact you through ESOKONI messages, phone or WhatsApp.

## Buying
1. Search or browse by category and district.
2. Save adverts and searches to get alerts when new ones appear.
3. Contact the seller, ask questions and arrange to see the item.
4. Pay only when you are satisfied - see our safety tips.
"""),
    ("safety-tips", "Stay safe on ESOKONI", "How to avoid scams when buying and selling.", """# Stay safe on ESOKONI

- **Meet in a safe public place** during the day, and take someone with you.
- **See the item before you pay.** Never send money in advance for something you have not seen.
- **Land and property:** check the title at the land registry (MLHUD / Ministry Zonal Office) and visit the
  plot with the LC1 chairperson before paying anything. Use a lawyer for the sale agreement.
- **Vehicles:** check the logbook and confirm ownership with URA before you pay.
- **Mobile money:** confirm money has really arrived in your own account. Do not trust screenshots or SMS
  that you did not get from your network.
- ESOKONI staff will **never** ask for your password, PIN or a code sent to your phone.
- Report suspicious adverts or users with the **Report** button.
"""),
    ("help", "Help & FAQ", "Answers to common questions about adverts, payments and accounts.", """# Help & FAQ

**How long does my advert stay up?** 30 days, and we remind you before it expires so you can renew.

**Why was my advert rejected?** We tell you the reason. Fix it and submit again.

**How do I pay for a package?** With MTN Mobile Money, Airtel Money or card through our secure checkout.
Your package starts as soon as the payment is confirmed.

**I forgot my password.** Use "Forgot password" on the sign-in page; we send a code to your e-mail or
verified phone number.

**How do I contact ESOKONI?** Open a support case from your account, or use the contacts on the Contact page.
"""),
    ("contact", "Contact us", "How to reach the ESOKONI team.", """# Contact us

- Support: open a case from **My account > Help & support**
- E-mail: support@esokoni.com
- Phone / WhatsApp: (to be added)
- Office: Soroti, Uganda

Edit this page in the administration area before going live.
"""),
]


class Command(BaseCommand):
    help = "Create the starter information pages (never overwrites pages you have edited)."

    def handle(self, *args, **options):
        made = 0
        for order, (slug, title, summary, body) in enumerate(PAGES):
            _, created = Page.objects.get_or_create(slug=slug, defaults={
                "title": title, "summary": summary, "body": body.strip() + "\n", "sort_order": order * 10})
            made += created
        self.stdout.write(self.style.SUCCESS(f"Created {made} page(s). Edit them at /api/v1/admin/content/pages/."))
