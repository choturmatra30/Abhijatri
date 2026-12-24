"""Bangla and English text for planner results (Cost-Planner.md 12: "All text is available in Bangla and
English"). Codes stay machine-readable in the API; these strings are shown next to them.

Bangla numerals are left to the client, which formats numbers for the reader's language.
"""

from __future__ import annotations

from app.planner import rules as R

Text = dict[str, str]


def t(bn: str, en: str) -> Text:
    return {"bn": bn, "en": en}


CATEGORY: dict[R.Category, Text] = {
    R.Category.INTERCITY_TRANSPORT: t("দূরপাল্লার যাতায়াত", "Intercity transport"),
    R.Category.ACCOMMODATION: t("থাকার জায়গা", "Accommodation"),
    R.Category.FOOD: t("খাবার", "Food"),
    R.Category.LOCAL_TRANSPORT: t("স্থানীয় যাতায়াত", "Local transport"),
    R.Category.ENTRY_FEE: t("প্রবেশ ফি", "Entry fee"),
    R.Category.GUIDE_PERMIT: t("গাইড ও অনুমতি", "Guide and permit"),
    R.Category.ACTIVITY: t("কার্যক্রম", "Activity"),
    R.Category.OTHER: t("অন্যান্য", "Other"),
}

UNIT: dict[R.PricingUnit, Text] = {
    R.PricingUnit.PER_PERSON: t("জনপ্রতি", "per person"),
    R.PricingUnit.PER_ENTRY: t("প্রতি প্রবেশে জনপ্রতি", "per entry, per person"),
    R.PricingUnit.PER_ROOM: t("প্রতি রুম, প্রতি রাত", "per room, per night"),
    R.PricingUnit.PER_VEHICLE: t("প্রতি গাড়ি, প্রতি দিন", "per vehicle, per day"),
    R.PricingUnit.PER_GROUP: t("প্রতি দল", "per group"),
    R.PricingUnit.PER_MEAL: t("জনপ্রতি প্রতি বেলা", "per person, per meal"),
    R.PricingUnit.PER_DAY_NIGHT: t("প্রতি দিন বা রাত", "per day or night"),
    R.PricingUnit.PER_TRIP: t("পুরো ভ্রমণে একবার", "once per trip"),
}

TIER: dict[R.Tier, Text] = {
    R.Tier.ECONOMY: t("সাশ্রয়ী", "Economy"),
    R.Tier.STANDARD: t("মাঝারি", "Standard"),
    R.Tier.PREMIUM: t("উন্নত", "Premium"),
}

SOURCE: dict[R.SourceType, Text] = {
    R.SourceType.OFFICIAL: t("সরকারি বা দাপ্তরিক উৎস", "Official source"),
    R.SourceType.VERIFIED_OPERATOR: t("যাচাইকৃত পরিচালনাকারী", "Verified operator"),
    R.SourceType.COMMUNITY_REPORT: t("সংবাদ বা ভ্রমণ গাইড", "News or travel guide"),
}
# #270: a price made from reports that travellers shared after their own trips (#267) has the same source type and
# weight, but it is not news. ``ledgers.candidates.use`` marks it with this licence.
TRAVELLER_REPORT_LICENCE = "Shared with consent by the travellers"
TRAVELLER_REPORT = t("ভ্রমণকারীদের জানানো খরচ", "Cost shared by travellers")


def source_label(source_type: R.SourceType, licence: str | None) -> Text:
    if source_type is R.SourceType.COMMUNITY_REPORT and licence == TRAVELLER_REPORT_LICENCE:
        return TRAVELLER_REPORT
    return SOURCE[source_type]


LABEL: dict[R.ConfidenceLabel, Text] = {
    R.ConfidenceLabel.HIGH: t("উচ্চ আস্থা", "High confidence"),
    R.ConfidenceLabel.MEDIUM: t("মাঝারি আস্থা", "Medium confidence"),
    R.ConfidenceLabel.LOW: t("কম আস্থা", "Low confidence"),
}

BAND: dict[R.SeasonBand, Text] = {
    R.SeasonBand.REGULAR: t("সাধারণ দিন", "Regular day"),
    R.SeasonBand.WEEKEND: t("সাপ্তাহিক ছুটি (শুক্র-শনি)", "Weekend (Friday-Saturday)"),
    R.SeasonBand.PEAK: t("ভরা মৌসুম", "Peak season"),
    R.SeasonBand.PUBLIC_HOLIDAY: t("সরকারি ছুটি", "Public holiday"),
}

CHOICE_GROUP: dict[str, Text] = {
    "intercity_transport": t("কীভাবে যাবেন", "Getting there"),
    "accommodation": t("কোথায় থাকবেন", "Where to stay"),
    "local_transport": t("ঘোরাঘুরির যানবাহন", "Getting around"),
}

SELECTION: dict[str, Text] = {
    "required": t("সবসময় ধরা হয়", "Always included"),
    "choice": t("একটি বেছে নিন", "Choose one"),
    "optional": t("ইচ্ছা হলে যোগ করুন", "Add if you like"),
}


def warning(code: str) -> Text:
    """Bilingual text for an engine warning code (``stale:<id>`` and ``validity_before_trip:<id>`` carry an id)."""
    kind = code.split(":", 1)[0]
    match kind:
        case "stale":
            return t(
                "এই দামের তথ্য পুরনো; ভ্রমণের আগে যাচাই করুন। এর আস্থা কম ধরা হয়েছে।",
                "This price has not been checked recently; confirm it before you travel. Its confidence is reduced.",
            )
        case "validity_before_trip":
            return t(
                "এই দাম আজ বৈধ, তবে আপনার ভ্রমণ শুরুর আগেই এর মেয়াদ শেষ হবে।",
                "This price is valid today but expires before your trip starts.",
            )
        case "incomplete":
            return t(
                "কিছু খরচের দাম আমাদের কাছে নেই; সেগুলো মোট খরচে ধরা হয়নি।",
                "Some costs have no price in our catalogue and are not in the totals.",
            )
        case "low_confidence":
            return t(
                "এই হিসাবের আস্থা কম। যাওয়ার আগে দামগুলো সরাসরি যাচাই করুন।",
                "This estimate has low confidence. Check the prices directly before you go.",
            )
    return t("সতর্কতা", "Warning")


SUGGESTION: dict[str, Text] = {
    "avoid": t(
        "এই তারিখে গুরুতর সতর্কতা আছে; এখন যাওয়ার পরিকল্পনা করবেন না।",
        "A critical advisory covers these dates; do not plan to go.",
    ),
    "check_first": t(
        "এখন একটি গুরুতর সতর্কতা চলছে; বুকিংয়ের আগে পরিস্থিতি জেনে নিন।",
        "A critical advisory is in force now; check the situation before you book.",
    ),
    "within": t("সর্বোচ্চ হিসাবেও আপনার বাজেটের মধ্যে।", "Within your budget even at the high estimate."),
    "tight": t("সম্ভাব্য খরচ বাজেটের মধ্যে, তবে বেশিও হতে পারে।", "The expected cost fits your budget, but it could go over."),
    "unknown": t(
        "জানা খরচ বাজেটের মধ্যে, তবে কিছু দাম আমাদের কাছে নেই।",
        "The known costs fit your budget, but some prices are missing.",
    ),
    "over": t("সম্ভাব্য খরচ আপনার বাজেটের বেশি।", "The expected cost is over your budget."),
    "incomplete": t("কিছু খরচের দাম নেই; আসল খরচ আরও বেশি হবে।", "Some prices are missing, so the real cost will be higher."),
    "cheapest": t("প্রতিটি ধরনে সবচেয়ে কম খরচের বিকল্প ধরা হয়েছে।", "Uses the lowest-cost option of each kind."),
}

LIVE_PLACES_NOTE = t(
    "গুগল ম্যাপস থেকে সরাসরি আনা; এখানকার দাম খরচের হিসাবে ধরা হয় না।",
    "Live from Google Maps; prices shown here are not used in the cost estimate.",
)

DISCLAIMER = t(
    "এটি সিদ্ধান্ত নেওয়ার সহায়ক একটি আনুমানিক হিসাব, কোনো বিক্রেতার দাম বা নিশ্চয়তা নয়। কর, সার্ভিস চার্জ ও মুদ্রা রূপান্তর ধরা হয়নি।",
    "This is decision support, not a vendor quotation or a price guarantee. Taxes, service charges and currency conversion are not included.",
)

DEMO_NOTICE = t(
    "পরীক্ষার জন্য নমুনা দাম ব্যবহার করা হয়েছে; এগুলো গবেষণা করা আসল দাম নয়।",
    "Demo prices for testing are used; they are not researched prices.",
)

ROUNDING_NOTE = t(
    "দেখানো অঙ্কগুলো নিকটতম ১০ টাকায় গোল করা; তাই লাইনগুলোর যোগফল মোটের সাথে সামান্য না-ও মিলতে পারে।",
    "Displayed amounts are rounded to the nearest BDT 10, so the lines may not add up exactly to the total.",
)

TRAVELLER_TYPES_NOTE = t(
    "ভ্রমণকারীর ধরন (প্রাপ্তবয়স্ক, শিক্ষার্থী, শিশু) দেখানো হয়, তবে দাম বদলায় না।",
    "Traveller types (adult, student, child) are shown but do not change any price.",
)
