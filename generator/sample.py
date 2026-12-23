"""Sample invoice *data* — the ground truth. Correct by construction.

Nothing here knows about pixels. `sample_invoice` returns:
  - InvoiceLabel: exactly what is printed on the invoice (the answer key)
  - RenderSpec:   how to print it (layout, digits, date format, ...) — not a label

All money is Decimal, quantised to 0.01 with ROUND_HALF_UP, computed bottom-up:
  line_total = qty * unit_price
  subtotal   = sum(line_total)
  vat_amount = subtotal * vat_rate
  total      = subtotal + vat_amount
"""

from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from faker import Faker
from pydantic import BaseModel

from invoice_processing_agent.schema.schema import InvoiceLabel, LineItemLabel

CENT = Decimal("0.01")
VAT_RATE = Decimal("0.15")

Lang = Literal["en", "ar"]
Layout = Literal["en_classic", "ar_rtl", "en_modern", "ar_boxed", "compact", "bilingual"]
LAYOUTS: tuple[Layout, ...] = ("en_classic", "ar_rtl", "en_modern", "ar_boxed", "compact", "bilingual")
# Language(s) of the printed data for each layout. Two entries = picked at random per invoice.
LAYOUT_LANGS: dict[Layout, tuple[Lang, ...]] = {
    "en_classic": ("en",),
    "ar_rtl": ("ar",),
    "en_modern": ("en",),
    "ar_boxed": ("ar",),
    "compact": ("en", "ar"),
    "bilingual": ("en", "ar"),
}


def q2(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


class RenderSpec(BaseModel):
    """Presentation choices. Goes to meta/{id}.json so eval can slice by them."""

    layout: Layout
    lang: Lang  # language of the *data* (names, items). Bilingual layout = bilingual headings only.
    digits: Literal["latin", "arabic_indic"]
    date_fmt: str  # key into render.DATE_FORMATS
    thousands_sep: bool
    currency_label: str  # what is printed: "SAR", "SR", "ر.س", "ريال"
    arabic_font: Literal["Amiri", "Noto Naskh Arabic"]
    latin_font: Literal["sans", "serif"]
    has_qr: bool
    qr_timestamp: datetime | None  # ZATCA tag 3; time-of-day isn't on the label


# --------------------------------------------------------------------------- #
# Bilingual vocabularies (Faker ar_SA has no usable companies/addresses)
# --------------------------------------------------------------------------- #
FAMILIES = [
    ("Al-Rashid", "الراشد"), ("Al-Otaibi", "العتيبي"), ("Al-Harbi", "الحربي"),
    ("Al-Qahtani", "القحطاني"), ("Al-Ghamdi", "الغامدي"), ("Al-Zahrani", "الزهراني"),
    ("Al-Dossari", "الدوسري"), ("Al-Shehri", "الشهري"), ("Al-Mutairi", "المطيري"),
    ("Al-Subaie", "السبيعي"), ("Al-Anazi", "العنزي"), ("Al-Shammari", "الشمري"),
    ("Bin Laden", "بن لادن"), ("Al-Jabri", "الجابري"), ("Al-Faisal", "الفيصل"),
    ("Al-Saud Trading", "آل سعود"), ("Al-Hamad", "الحمد"), ("Al-Nahdi", "النهدي"),
]
BUSINESS = [
    ("Trading Est.", "مؤسسة {} التجارية"), ("Contracting Co.", "شركة {} للمقاولات"),
    ("Industrial Supplies", "{} للتوريدات الصناعية"), ("Office Solutions", "{} لحلول المكاتب"),
    ("Medical Supplies Co.", "شركة {} للمستلزمات الطبية"), ("IT Services", "{} لخدمات تقنية المعلومات"),
    ("Logistics LLC", "شركة {} للخدمات اللوجستية"), ("Food Stuff Co.", "شركة {} للمواد الغذائية"),
    ("Electrical Est.", "مؤسسة {} للأدوات الكهربائية"), ("Cleaning Services", "{} لخدمات النظافة"),
]
CITIES = [
    ("Riyadh", "الرياض"), ("Jeddah", "جدة"), ("Dammam", "الدمام"), ("Khobar", "الخبر"),
    ("Makkah", "مكة المكرمة"), ("Madinah", "المدينة المنورة"), ("Taif", "الطائف"),
    ("Tabuk", "تبوك"), ("Abha", "أبها"), ("Buraydah", "بريدة"), ("Jubail", "الجبيل"),
]
DISTRICTS = [
    ("Al Olaya", "العليا"), ("Al Malaz", "الملز"), ("Al Rawdah", "الروضة"),
    ("Al Naseem", "النسيم"), ("Al Faisaliyah", "الفيصلية"), ("Al Shati", "الشاطئ"),
    ("Al Aziziyah", "العزيزية"), ("Al Safa", "الصفا"), ("Al Yarmouk", "اليرموك"),
]
STREETS = [
    ("King Fahd Rd", "طريق الملك فهد"), ("King Abdulaziz Rd", "طريق الملك عبدالعزيز"),
    ("Prince Sultan St", "شارع الأمير سلطان"), ("Olaya St", "شارع العليا"),
    ("Tahlia St", "شارع التحلية"), ("Makkah Rd", "طريق مكة"), ("Al Madinah Rd", "طريق المدينة"),
]
# (en, ar, price range SAR, fractional qty allowed)
PRODUCTS = [
    ("A4 Copy Paper (box of 5 reams)", "ورق تصوير A4 (كرتون 5 رزم)", (80, 160), False),
    ("Toner Cartridge HP 85A", "حبر طابعة HP 85A", (150, 450), False),
    ("Office Chair, Ergonomic", "كرسي مكتب طبي", (350, 1800), False),
    ("Laptop Dell Latitude 5440", "حاسب محمول ديل لاتيتيود 5440", (3200, 6500), False),
    ("27\" LED Monitor", "شاشة LED مقاس 27 بوصة", (600, 1500), False),
    ("Network Switch 24-Port", "محول شبكة 24 منفذ", (900, 3500), False),
    ("Cat6 Cable (305 m roll)", "كابل شبكة Cat6 (لفة 305 م)", (400, 900), False),
    ("Diesel Fuel (litre)", "وقود ديزل (لتر)", (1, 2), True),
    ("Cement 50kg bag", "أسمنت كيس 50 كجم", (14, 25), False),
    ("Steel Rebar 12mm (ton)", "حديد تسليح 12 مم (طن)", (2400, 3400), True),
    ("Ready-mix Concrete (m3)", "خرسانة جاهزة (م3)", (180, 320), True),
    ("Surgical Gloves (box 100)", "قفازات طبية (علبة 100)", (18, 45), False),
    ("Face Masks 3-ply (box 50)", "كمامات ثلاث طبقات (علبة 50)", (8, 30), False),
    ("Hand Sanitizer 500ml", "معقم يدين 500 مل", (9, 25), False),
    ("Bottled Water 330ml (carton 40)", "مياه معبأة 330 مل (كرتون 40)", (14, 28), False),
    ("Arabic Coffee 1kg", "قهوة عربية 1 كجم", (60, 140), True),
    ("Dates Sukkari 3kg", "تمر سكري 3 كجم", (45, 120), False),
    ("Basmati Rice 40kg", "أرز بسمتي 40 كجم", (180, 320), False),
    ("LED Panel Light 60x60", "إضاءة لوح LED مقاس 60×60", (45, 140), False),
    ("Circuit Breaker 32A", "قاطع كهربائي 32 أمبير", (25, 90), False),
    ("Air Conditioner Split 24000 BTU", "مكيف سبليت 24000 وحدة", (2200, 4200), False),
    ("AC Maintenance Visit", "زيارة صيانة مكيفات", (150, 600), False),
    ("Cleaning Services (monthly)", "خدمات نظافة (شهري)", (2500, 12000), False),
    ("Security Guard Services (month)", "خدمات حراسة أمنية (شهر)", (3500, 9000), False),
    ("Software License - Annual", "ترخيص برنامج - سنوي", (1200, 25000), False),
    ("IT Support (hour)", "دعم فني (ساعة)", (120, 350), True),
    ("Freight Riyadh-Jeddah (trip)", "شحن الرياض-جدة (رحلة)", (1800, 4500), False),
    ("Forklift Rental (day)", "تأجير رافعة شوكية (يوم)", (350, 900), True),
    ("Printing Brochures (1000 pcs)", "طباعة بروشورات (1000 حبة)", (400, 1500), False),
    ("Consulting Fees (day)", "أتعاب استشارية (يوم)", (2500, 8000), True),
]

DATE_FMT_KEYS = ["iso", "dmy_slash", "dmy_dash", "d_mon_y", "mon_d_y", "dmy_dot"]
EPOCH_START = date(2024, 1, 1)
EPOCH_END = date(2026, 11, 30)


# --------------------------------------------------------------------------- #
# Field samplers
# --------------------------------------------------------------------------- #
def vat_number(rng: random.Random) -> str:
    """15 digits, starts and ends with 3 (ZATCA BR-KSA-40: ^3\\d{13}3$)."""
    return "3" + "".join(str(rng.randint(0, 9)) for _ in range(13)) + "3"


def company(rng: random.Random, lang: Lang) -> str:
    fam_en, fam_ar = rng.choice(FAMILIES)
    biz_en, biz_ar = rng.choice(BUSINESS)
    return f"{fam_en} {biz_en}" if lang == "en" else biz_ar.format(fam_ar)


def address(rng: random.Random, lang: Lang) -> str:
    i = 0 if lang == "en" else 1
    building = rng.randint(1000, 9999)
    street = rng.choice(STREETS)[i]
    district = rng.choice(DISTRICTS)[i]
    city = rng.choice(CITIES)[i]
    postal = rng.randint(11000, 34999)
    if lang == "en":
        return f"{building} {street}, {district}, {city} {postal}"
    return f"{building} {street}، حي {district}، {city} {postal}"


def invoice_number(rng: random.Random, issue: date) -> str:
    n = rng.randint(1, 999_999)
    pattern = rng.choice(
        [
            f"INV-{issue.year}-{n:06d}",
            f"SI/{issue.year % 100:02d}/{n % 100000:05d}",
            f"{issue.year}{n:07d}",
            f"TI-{n:06d}",
            f"{n:06d}",
        ]
    )
    return pattern


def po_number(rng: random.Random) -> str:
    return rng.choice(
        [
            f"PO-{rng.randint(100000, 999999)}",
            f"4500{rng.randint(100000, 999999)}",  # SAP-style
            f"PO{rng.randint(2024, 2026)}-{rng.randint(1, 9999):04d}",
        ]
    )


def money(rng: random.Random, lo: float, hi: float) -> Decimal:
    """Price in [lo, hi]; sometimes a round number, as real price lists are."""
    if rng.random() < 0.4:
        step = 5 if hi > 50 else 1
        return Decimal(rng.randint(int(lo // step) or 1, int(hi // step) or 1) * step).quantize(CENT)
    return q2(Decimal(str(rng.uniform(lo, hi))))


def quantity(rng: random.Random, fractional: bool) -> Decimal:
    if fractional and rng.random() < 0.6:
        return Decimal(str(round(rng.uniform(0.5, 500), rng.choice([1, 2]))))
    return Decimal(rng.choice([1, 1, 1, 2, 2, 3, 4, 5, 6, 10, 12, 20, 24, 50, 100]))


def line_items(rng: random.Random, lang: Lang) -> list[LineItemLabel]:
    n = rng.randint(1, 15)
    products = rng.sample(PRODUCTS, k=n)
    items = []
    for en, ar, (lo, hi), frac in products:
        qty = quantity(rng, frac)
        price = money(rng, lo, hi)
        items.append(
            LineItemLabel(
                description=en if lang == "en" else ar,
                quantity=qty,
                unit_price=price,
                line_total=q2(qty * price),
            )
        )
    return items


# --------------------------------------------------------------------------- #
# Top level
# --------------------------------------------------------------------------- #
_FAKERS: dict[Lang, Faker] = {}


def _faker(lang: Lang, seed: int) -> Faker:
    if lang not in _FAKERS:
        _FAKERS[lang] = Faker("en_US" if lang == "en" else "ar_SA")
    f = _FAKERS[lang]
    f.seed_instance(seed)
    return f


def sample_invoice(rng: random.Random, layout: Layout) -> tuple[InvoiceLabel, RenderSpec]:
    langs = LAYOUT_LANGS[layout]
    lang: Lang = langs[0] if len(langs) == 1 else rng.choice(langs)

    fake = _faker(lang, rng.getrandbits(32))

    issue = EPOCH_START + timedelta(days=rng.randint(0, (EPOCH_END - EPOCH_START).days))
    due = issue + timedelta(days=rng.choice([0, 7, 15, 30, 30, 45, 60, 90])) if rng.random() < 0.8 else None

    items = line_items(rng, lang)
    subtotal = q2(sum((it.line_total for it in items), Decimal("0")))
    vat_amount = q2(subtotal * VAT_RATE)
    total = subtotal + vat_amount

    # Buyer is sometimes a person (small business / sole trader), usually a company.
    buyer_name = company(rng, lang) if rng.random() < 0.85 else fake.name()

    label = InvoiceLabel(
        invoice_number=invoice_number(rng, issue),
        issue_date=issue,
        due_date=due,
        po_number=po_number(rng) if rng.random() < 0.85 else None,
        currency="SAR",
        seller_name=company(rng, lang),
        seller_vat_number=vat_number(rng),
        seller_address=address(rng, lang),
        buyer_name=buyer_name,
        buyer_vat_number=vat_number(rng) if rng.random() < 0.7 else None,
        buyer_address=address(rng, lang),
        line_items=items,
        subtotal=subtotal,
        vat_rate=VAT_RATE,
        vat_amount=vat_amount,
        total=total,
    )

    has_qr = rng.random() < 0.8
    arabic_side = lang == "ar" or layout == "bilingual"  # is any Arabic printed?
    spec = RenderSpec(
        layout=layout,
        lang=lang,
        digits="arabic_indic" if (lang == "ar" and rng.random() < 0.35) else "latin",
        date_fmt=rng.choice(DATE_FMT_KEYS if lang == "en" else ["iso", "dmy_slash", "dmy_dash", "dmy_dot"]),
        thousands_sep=rng.random() < 0.75,
        currency_label=rng.choice(["ر.س", "ريال", "SAR"] if lang == "ar" else ["SAR", "SR", "SAR"]),
        arabic_font=rng.choice(["Amiri", "Noto Naskh Arabic"]) if arabic_side else "Noto Naskh Arabic",
        latin_font=rng.choice(["sans", "serif"]),
        has_qr=has_qr,
        qr_timestamp=datetime.combine(issue, time(rng.randint(7, 21), rng.randint(0, 59), rng.randint(0, 59)))
        if has_qr
        else None,
    )
    return label, spec
