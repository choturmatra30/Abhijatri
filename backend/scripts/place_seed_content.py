"""Sourced places, stays, food and activities (#266), written by ``seed_destinations.py`` after the destinations.

Rules for editing this file (``place_seed_rules.py`` refuses a record that breaks them, also in CI):
- Every record has a source a reviewer can open, the day it was checked and a licence. Never copy from Google or
  from a booking site, and never store a rating.
- A price or fee has its own source and checked day. A figure from a guide or a general range is an estimate
  (``"estimate": True``); a tariff or ticket price published by the owner is not. No price is better than a guess.
- The price band follows the lowest price of the listing: budget under 3,000 taka a night, mid under 8,000,
  premium from 8,000.
- Map points come from OpenStreetMap unless the source says otherwise. A point that stands for an area, not for a
  surveyed spot, makes the place an estimate.
- Keys are permanent (reviews and reports point at them). Remove a record to unpublish it.
"""

from datetime import date

CHECKED = date(2026, 12, 24)
RESEARCHER = "Abhijatri team research"
TEAM_TEXT = "Abhijatri team text; facts attributed to the cited source"
ODBL = "ODbL 1.0, © OpenStreetMap contributors; team text"
CC_BY_SA = "CC BY-SA 4.0"


def _osm(ref: str) -> dict:
    kind = {"n": "node", "w": "way"}[ref[0]]
    return {"source_type": "OPEN_LICENCE", "source_ref": f"https://www.openstreetmap.org/{kind}/{ref[1:]}", "publisher": "OpenStreetMap contributors",
            "effective_on": CHECKED, "licence": ODBL}


def _wiki(title: str) -> dict:
    return {"source_type": "OPEN_LICENCE", "source_ref": f"https://en.wikipedia.org/wiki/{title}", "publisher": "Wikipedia",
            "effective_on": CHECKED, "licence": TEAM_TEXT + " (source CC BY-SA 4.0)"}


def _web(url: str, publisher: str, effective_on: date = CHECKED, *, official: bool = False) -> dict:
    return {"source_type": "OFFICIAL" if official else "TEAM_RESEARCH", "source_ref": url, "publisher": publisher,
            "effective_on": effective_on, "licence": TEAM_TEXT}


def _parjatan(slug: str) -> dict:
    return _web(f"https://hotels.gov.bd/frontend/hotel/{slug}", "Bangladesh Parjatan Corporation", official=True)


def _photo(name: str, credit: str, file: str, alt_bn: str, alt_en: str, licence: str = CC_BY_SA) -> dict:
    return {"src": f"/images/places/{name}.webp", "credit": credit, "licence": licence,
            "source_url": f"https://commons.wikimedia.org/wiki/File:{file}", "alt_bn": alt_bn, "alt_en": alt_en}


def _price(low: int, high: int, unit: str, source: dict, *, estimate: bool = False) -> dict:
    return {"min": low, "max": high, "unit": unit, "source_ref": source["source_ref"], "verified_on": CHECKED, "estimate": estimate}


_BEACHES = _web("https://en.prothomalo.com/bangladesh/local-news/pqk0gwwdvb", "Prothom Alo", date(2026, 10, 19))
_COST_GUIDE = _web("https://thetravelerbd.com/coxs-bazar-trip-cost-from-dhaka/", "The Traveler BD", date(2026, 12, 8))
_SYLHET_GOV = _web("https://sylhet.gov.bd/pages/tourist-spot", "Sylhet District Administration", date(2026, 12, 22), official=True)
_SYLHET_GOV_2 = _web("https://sylhet.gov.bd/pages/tourist-spot?page=2", "Sylhet District Administration", date(2026, 12, 22), official=True)
_RATARGUL_FEES = _web("https://bdnews24.com/bangladesh/07288bad244f", "bdnews24.com", date(2026, 8, 28))
_SEA_PEARL = _web("https://seapearlcoxsbazar.com/", "Sea Pearl Beach Resort & Spa", official=True)
_WATER_PARK = _web("https://seapearlcoxsbazar.com/waterpark/", "Sea Pearl Water Park", official=True)
_REGENCY = _web("https://sylhetregency.com/", "Sylhet Regency", official=True)
_URBAN_ESCAPE = _web("https://sylhetregency.com/urban-escape", "Sylhet Regency", official=True)
_AABHA = _web("https://aabha.beachresort.bd/", "Aabha Beach Resort", official=True)
_DAILY_STAR = _web("https://www.thedailystar.net/country/home-style-cuisine-sylhets-flavour-du-jour-163240", "The Daily Star", date(2015, 10, 27))

COXS_BAZAR: list[dict] = [
    {
        "key": "laboni-beach", "type": "beach", "sort_order": 1, "name_bn": "লাবণী সৈকত", "name_en": "Laboni beach",
        "summary_bn": "শহরের তিনটি প্রধান সৈকত পয়েন্টের একটি। এখানে চিহ্নিত গোসলের এলাকা ও লাইফগার্ড থাকে, আর মোটেল রোডের সরকারি হোটেলগুলো হাঁটা দূরত্বে।",
        "summary_en": "One of the three main beach points in town. It has a marked bathing area and lifeguards, and the government motels of Motel Road are close by.",
        "latitude": "21.428066", "longitude": "91.970533",
        "photo": _photo("laboni-beach", "কুউ পুলক", "Evening_sports,_Laboni_beach.jpg", "লাবণী সৈকতে বিকেলের খেলা", "Evening games on Laboni beach"),
        **_BEACHES,
        "listings": [
            {
                "key": "motel-labonee", "kind": "stay", "name_bn": "মোটেল লাবণী (পর্যটন)", "name_en": "Motel Labonee (Parjatan)",
                "summary_bn": "পর্যটন কর্পোরেশনের মোটেল। ডরমিটরির বিছানা থেকে এসি কক্ষ পর্যন্ত আছে।",
                "summary_en": "A Parjatan Corporation motel, from dormitory beds to air-conditioned rooms.",
                "price_band": "budget", "price": _price(900, 5500, "room_night", _parjatan("11-motel-labonee")),
                "facilities": ["breakfast", "ac", "hot_water", "wifi", "parking"], "phone": "01312884420",
                "website": "https://hotels.gov.bd/frontend/hotel/11-motel-labonee",
                "latitude": "21.429026", "longitude": "91.974135", **_parjatan("11-motel-labonee"),
            },
            {
                "key": "motel-upal", "kind": "stay", "name_bn": "মোটেল উপল (পর্যটন)", "name_en": "Motel Upal (Parjatan)",
                "summary_bn": "মোটেল রোডে পর্যটন কর্পোরেশনের মোটেল; নন-এসি ও এসি কক্ষ।",
                "summary_en": "A Parjatan Corporation motel on Motel Road with non-AC and AC rooms.",
                "price_band": "budget", "price": _price(2500, 3500, "room_night", _parjatan("19-motel-upal")),
                "facilities": ["ac", "hot_water", "wifi", "parking"], "phone": "01991139022",
                "website": "https://hotels.gov.bd/frontend/hotel/19-motel-upal",
                "latitude": "21.435439", "longitude": "91.972466", **_parjatan("19-motel-upal"),
            },
            {
                "key": "hotel-shaibal", "kind": "stay", "name_bn": "হোটেল শৈবাল (পর্যটন)", "name_en": "Hotel Shaibal (Parjatan)",
                "summary_bn": "মোটেল রোডে পর্যটন কর্পোরেশনের হোটেল; সুইমিং পুল ও স্যুট আছে।",
                "summary_en": "The Parjatan Corporation hotel on Motel Road, with a swimming pool and suites.",
                "price_band": "mid", "price": _price(4200, 7500, "room_night", _parjatan("6-hotel-shaibal")),
                "facilities": ["pool", "restaurant", "ac", "hot_water", "wifi", "parking", "room_service"], "phone": "01991139020",
                "website": "https://hotels.gov.bd/frontend/hotel/6-hotel-shaibal",
                "latitude": "21.435550", "longitude": "91.970570", **_parjatan("6-hotel-shaibal"),
            },
            {
                "key": "poushee", "kind": "eat", "name_bn": "পৌষী রেস্তোরাঁ", "name_en": "Poushee Restaurant",
                "summary_bn": "শহরের দিকে রেস্তোরাঁ। দাম নিশ্চিত করা যায়নি; অর্ডারের আগে জেনে নিন।",
                "summary_en": "A restaurant on the town side of the beach. The price is not confirmed; ask before you order.",
                "latitude": "21.442700", "longitude": "91.970500", **_osm("n4544141189"),
            },
            {
                "key": "jhaubon", "kind": "eat", "name_bn": "ঝাউবন রেস্তোরাঁ", "name_en": "Jhaubon Restaurant",
                "summary_bn": "শহরের দিকে রেস্তোরাঁ। দাম নিশ্চিত করা যায়নি; অর্ডারের আগে জেনে নিন।",
                "summary_en": "A restaurant on the town side of the beach. The price is not confirmed; ask before you order.",
                "latitude": "21.441900", "longitude": "91.970600", **_osm("n540053721"),
            },
            {
                "key": "radiant-fish-world", "kind": "do", "name_bn": "রেডিয়েন্ট ফিশ ওয়ার্ল্ড", "name_en": "Radiant Fish World",
                "summary_bn": "শহরের ভেতরে সামুদ্রিক মাছের অ্যাকোয়ারিয়াম; বৃষ্টির দিনে বা সন্ধ্যায় যাওয়া যায়।",
                "summary_en": "A marine aquarium in town, an option for a rainy day or an evening.",
                "price": _price(300, 350, "person", _COST_GUIDE, estimate=True), **_COST_GUIDE,
            },
        ],
    },
    {
        "key": "sugandha-beach", "type": "beach", "sort_order": 2, "name_bn": "সুগন্ধা সৈকত", "name_en": "Sugandha beach",
        "summary_bn": "লাবণী ও কলাতলীর মাঝের প্রধান সৈকত পয়েন্ট; চিহ্নিত গোসলের এলাকা ও লাইফগার্ড থাকে। মানচিত্রের বিন্দুটি আনুমানিক।",
        "summary_en": "The main beach point between Laboni and Kolatoli, with a marked bathing area and lifeguards. The map point is approximate.",
        "latitude": "21.424000", "longitude": "91.974500", "estimate": True,
        "photo": _photo("sugandha-beach", "Munshimiyan", "Sugandha_Beach,_Cox%27s_Bazar.jpg", "সুগন্ধা সৈকতে পর্যটক", "Visitors on Sugandha beach", "CC0"),
        **_BEACHES,
        "listings": [
            {
                "key": "the-cox-today", "kind": "stay", "name_bn": "দ্য কক্স টুডে", "name_en": "The Cox Today",
                "summary_bn": "কলাতলী সড়কের হোটেল এলাকায় মাঝারি দামের হোটেল।", "summary_en": "A mid-priced hotel in the Kolatoli Road hotel area.",
                "price_band": "mid", "price": _price(4000, 8000, "room_night", _COST_GUIDE, estimate=True), "phone": "+8801755598446",
                "latitude": "21.426190", "longitude": "91.976070", **_osm("w382404693"),
            },
            {
                "key": "long-beach-hotel", "kind": "stay", "name_bn": "লং বিচ হোটেল", "name_en": "Long Beach Hotel",
                "summary_bn": "কলাতলী প্রধান সড়কে উচ্চ দামের হোটেল।", "summary_en": "A higher-priced hotel on Kolatoli Main Road.",
                "price_band": "premium", "price": _price(8000, 14000, "room_night", _COST_GUIDE, estimate=True),
                "latitude": "21.425657", "longitude": "91.978388", **_osm("w382404641"),
            },
            {
                "key": "khaza-azmeri", "kind": "eat", "name_bn": "খাজা আজমেরী রেস্তোরাঁ", "name_en": "Khaza Azmeri Restaurant",
                "summary_bn": "কলাতলী সড়কের রেস্তোরাঁ। দাম নিশ্চিত করা যায়নি।", "summary_en": "A restaurant on Kolatoli Road. The price is not confirmed.",
                "phone": "01814477169", "latitude": "21.424990", "longitude": "91.979340", **_osm("n9825712862"),
            },
            {
                "key": "cafe-14", "kind": "eat", "name_bn": "ক্যাফে ১৪", "name_en": "Cafe 14",
                "summary_bn": "সৈকতের কাছে ক্যাফে। দাম নিশ্চিত করা যায়নি।", "summary_en": "A cafe near the beach. The price is not confirmed.",
                "latitude": "21.425920", "longitude": "91.978550", **_osm("n6117571385"),
            },
            {
                "key": "salt-bistro", "kind": "eat", "name_bn": "সল্ট বিস্ট্রো", "name_en": "Salt Bistro",
                "summary_bn": "হোটেল এলাকায় বিস্ট্রো। দাম নিশ্চিত করা যায়নি।", "summary_en": "A bistro in the hotel area. The price is not confirmed.",
                "latitude": "21.427400", "longitude": "91.977700", **_osm("n5598146628"),
            },
        ],
    },
    {
        "key": "kolatoli-beach", "type": "beach", "sort_order": 3, "name_bn": "কলাতলী সৈকত", "name_en": "Kolatoli beach",
        "summary_bn": "শহরের দক্ষিণের সৈকত পয়েন্ট; এখান থেকেই মেরিন ড্রাইভ শুরু। এখানে নিয়মিত লাইফগার্ড নেই বলে প্রতিবেদনে উল্লেখ আছে। মানচিত্রের বিন্দুটি আনুমানিক।",
        "summary_en": "The southern beach point in town, where Marine Drive begins. Reports note that it has no regular lifeguard cover. The map point is approximate.",
        "latitude": "21.415600", "longitude": "91.982000", "estimate": True,
        "photo": _photo("kolatoli-beach", "Thomas Faraday", "Kolatoli,_Cox%27s_Bazar_Sea_Beach.jpg", "কলাতলী সৈকত", "Kolatoli beach"),
        **_BEACHES,
        "listings": [
            {
                "key": "mermaid-cafe", "kind": "eat", "name_bn": "মারমেইড ক্যাফে", "name_en": "Mermaid Cafe",
                "summary_bn": "সৈকতের ধারের ক্যাফে। দাম নিশ্চিত করা যায়নি।", "summary_en": "A beachside cafe. The price is not confirmed.",
                "latitude": "21.421200", "longitude": "91.978600", **_osm("n2496469199"),
            },
            {
                "key": "shalik", "kind": "eat", "name_bn": "শালিক রেস্তোরাঁ", "name_en": "Shalik Restaurant",
                "summary_bn": "কলাতলী মোড়ের কাছে রেস্তোরাঁ। দাম নিশ্চিত করা যায়নি।", "summary_en": "A restaurant near the Kolatoli junction. The price is not confirmed.",
                "latitude": "21.415200", "longitude": "91.984100", **_osm("n13340560702"),
            },
        ],
    },
    {
        "key": "marine-drive", "type": "viewpoint", "sort_order": 4, "name_bn": "মেরিন ড্রাইভ", "name_en": "Marine Drive",
        "summary_bn": "কক্সবাজার থেকে টেকনাফ পর্যন্ত এক পাশে পাহাড়, অন্য পাশে সমুদ্র নিয়ে চলা সড়ক। খোলা জিপ বা সিএনজিতে ঘোরা যায়।",
        "summary_en": "The coastal road from Cox's Bazar to Teknaf, with hills on one side and the sea on the other. People ride it by open jeep or CNG.",
        "latitude": "21.375303", "longitude": "92.012137",
        "photo": _photo("marine-drive", "Rocky Masum", "Marine_drive,_Cox%27s_Bazar.jpg", "মেরিন ড্রাইভ সড়ক", "The Marine Drive road"),
        **_osm("w530547316"),
        "listings": [
            {
                "key": "aabha-beach-resort", "kind": "stay", "name_bn": "আভা বিচ রিসোর্ট", "name_en": "Aabha Beach Resort",
                "summary_bn": "হিমছড়ি ও ইনানীর মাঝে মেরিন ড্রাইভের ধারে রিসোর্ট।", "summary_en": "A resort on Marine Drive between Himchari and Inani.",
                "price_band": "mid", "price": _price(3000, 15000, "room_night", _AABHA), "phone": "+8801814207992", "website": "https://aabha.beachresort.bd/",
                "latitude": "21.305030", "longitude": "92.044460", **_AABHA,
            },
            {
                "key": "mag-darin-seafood", "kind": "eat", "name_bn": "ম্যাগ ডারিন সি-ফুড", "name_en": "Mag Darin Seafood",
                "summary_bn": "মেরিন ড্রাইভের শুরুর দিকে সামুদ্রিক খাবারের রেস্তোরাঁ। দাম নিশ্চিত করা যায়নি।",
                "summary_en": "A seafood restaurant near the start of Marine Drive. The price is not confirmed.",
                "latitude": "21.404100", "longitude": "91.991200", **_osm("w529313266"),
            },
            {
                "key": "open-jeep-ride", "kind": "do", "name_bn": "খোলা জিপে মেরিন ড্রাইভ", "name_en": "Marine Drive by open jeep",
                "summary_bn": "পুরো জিপ ভাড়া করে মেরিন ড্রাইভ ঘোরা। রওনার আগে ভাড়া ও কোথায় কোথায় থামবে ঠিক করে নিন।",
                "summary_en": "Hire a whole jeep for the road. Agree the fare and the stops before you leave.",
                "price": _price(2500, 3500, "vehicle_trip", _COST_GUIDE, estimate=True), **_COST_GUIDE,
            },
        ],
    },
    {
        "key": "himchari", "type": "waterfall", "sort_order": 5, "name_bn": "হিমছড়ি জাতীয় উদ্যান", "name_en": "Himchari National Park",
        "summary_bn": "মেরিন ড্রাইভের ধারে পাহাড়, ছোট ঝরনা ও ওপর থেকে সমুদ্র দেখার জায়গা। শুকনো মৌসুমে ঝরনায় পানি কম থাকে।",
        "summary_en": "Hills beside Marine Drive with a small waterfall and a view over the sea. The fall carries little water in the dry season.",
        "latitude": "21.355140", "longitude": "92.025750",
        "visit": {"fee": (20, 100), "source_ref": _COST_GUIDE["source_ref"], "verified_on": CHECKED, "estimate": True},
        "photo": _photo("himchari", "Moheen Reeyad", "Himchari_Waterfall_(01).jpg", "হিমছড়ির ঝরনা", "The waterfall at Himchari"),
        **_osm("n360606286"),
        "listings": [
            {
                "key": "stone-forest", "kind": "eat", "name_bn": "স্টোন ফরেস্ট রেস্তোরাঁ", "name_en": "Stone Forest Restaurant",
                "summary_bn": "হিমছড়ির প্রবেশপথের কাছে রেস্তোরাঁ। দাম নিশ্চিত করা যায়নি।", "summary_en": "A restaurant close to the Himchari entrance. The price is not confirmed.",
                "latitude": "21.356200", "longitude": "92.024100", **_osm("w529154696"),
            },
            {
                "key": "sun-dancer", "kind": "eat", "name_bn": "সান ড্যান্সার রেস্তোরাঁ", "name_en": "Sun Dancer Restaurant",
                "summary_bn": "হিমছড়ির প্রবেশপথের কাছে রেস্তোরাঁ। দাম নিশ্চিত করা যায়নি।", "summary_en": "A restaurant close to the Himchari entrance. The price is not confirmed.",
                "latitude": "21.355300", "longitude": "92.024400", **_osm("w529154703"),
            },
        ],
    },
    {
        "key": "inani-beach", "type": "beach", "sort_order": 6, "name_bn": "ইনানী সৈকত", "name_en": "Inani beach",
        "summary_bn": "উখিয়ায় মেরিন ড্রাইভের ধারে পাথুরে তীরের দীর্ঘ সৈকত; ভাটার সময় পাথর দেখা যায়। মানচিত্রের বিন্দুটি আনুমানিক।",
        "summary_en": "A long beach with a rocky shore beside Marine Drive in Ukhia; the rocks show at low tide. The map point is approximate.",
        "latitude": "21.227070", "longitude": "92.050348", "estimate": True,
        "photo": _photo("inani-beach", "Arjit Chowdhury", "Inani_Beach_in_the_day_(21_February_2014).jpg", "দিনের আলোয় ইনানী সৈকত", "Inani beach by day"),
        **_wiki("Inani_Beach"),
        "listings": [
            {
                "key": "sea-pearl", "kind": "stay", "name_bn": "সি পার্ল বিচ রিসোর্ট অ্যান্ড স্পা", "name_en": "Sea Pearl Beach Resort & Spa",
                "summary_bn": "জালিয়াপালংয়ে ১৫ একরের রিসোর্ট; একাধিক রেস্তোরাঁ, স্পা ও ওয়াটার পার্ক আছে।",
                "summary_en": "A 15-acre resort at Jaliapalong with several restaurants, a spa and a water park.",
                "price_band": "premium", "price": _price(12000, 25000, "room_night", _COST_GUIDE, estimate=True),
                "facilities": ["restaurant", "spa", "pool", "water_park"], "phone": "+8809638999444", "website": "https://seapearlcoxsbazar.com/",
                "address_bn": "জালিয়াপালং, ইনানী, উখিয়া", "address_en": "Jaliapalong, Inani, Ukhia",
                "latitude": "21.215750", "longitude": "92.048740", **_SEA_PEARL,
            },
            {
                "key": "coco-loco", "kind": "eat", "name_bn": "কোকো লোকো", "name_en": "Coco Loco",
                "summary_bn": "ইনানীতে সৈকতের ধারে খাবারের জায়গা। দাম নিশ্চিত করা যায়নি।", "summary_en": "A place to eat beside the beach at Inani. The price is not confirmed.",
                "latitude": "21.215230", "longitude": "92.047750", **_osm("w1110556836"),
            },
            {
                "key": "one-minute", "kind": "eat", "name_bn": "ওয়ান মিনিট রেস্তোরাঁ", "name_en": "One Minute Restaurant",
                "summary_bn": "ইনানীতে মেরিন ড্রাইভের পাশে রেস্তোরাঁ। দাম নিশ্চিত করা যায়নি।", "summary_en": "A restaurant beside Marine Drive at Inani. The price is not confirmed.",
                "latitude": "21.232500", "longitude": "92.048400", **_osm("n368383248"),
            },
            {
                "key": "sea-pearl-water-park", "kind": "do", "name_bn": "সি পার্ল ওয়াটার পার্ক", "name_en": "Sea Pearl Water Park",
                "summary_bn": "ওয়েভ পুল ও স্লাইডসহ ওয়াটার পার্ক। টিকিটের দাম ও কোন রাইড চালু তা ফোনে জেনে নিন।",
                "summary_en": "A water park with a wave pool and slides. Call for the ticket price and which rides are running.",
                "phone": "+8801844016070", "website": "https://seapearlcoxsbazar.com/waterpark/",
                "latitude": "21.217220", "longitude": "92.049070", **_WATER_PARK,
            },
            {
                "key": "cng-to-inani", "kind": "do", "name_bn": "সিএনজি রিজার্ভ করে ইনানী ঘোরা", "name_en": "Inani and back by reserved CNG",
                "summary_bn": "শহর থেকে পুরো সিএনজি নিয়ে ইনানী যাওয়া-আসা; পথে হিমছড়িতে থামা যায়।",
                "summary_en": "A whole CNG from town to Inani and back; you can stop at Himchari on the way.",
                "price": _price(1200, 1800, "vehicle_trip", _COST_GUIDE, estimate=True), **_COST_GUIDE,
            },
        ],
    },
]

SYLHET: list[dict] = [
    {
        "key": "ratargul", "type": "nature", "sort_order": 1, "name_bn": "রাতারগুল জলাবন", "name_en": "Ratargul Swamp Forest",
        "summary_bn": "গোয়াইনঘাট উপজেলার মিঠাপানির জলাবন। বর্ষায় গাছের গোড়া পানিতে ডুবে থাকে, তখন ছোট নৌকায় বনের ভেতরে ঘোরা যায়।",
        "summary_en": "A freshwater swamp forest in Gowainghat Upazila. In the monsoon the trees stand in water and small boats go in among them.",
        "latitude": "25.012106", "longitude": "91.922927",
        "visit": {
            "fee": (30, 58), "fee_note_bn": "প্রতিজন ৫৭.৫০ টাকা, শিক্ষার্থী ৩০ টাকা", "fee_note_en": "57.50 taka a person, students 30 taka",
            "source_ref": _RATARGUL_FEES["source_ref"], "verified_on": CHECKED,
        },
        "photo": _photo("ratargul", "Abdulmominbd", "Ratargul_0276.jpg", "রাতারগুল জলাবনে নৌকা", "A boat in Ratargul Swamp Forest"),
        **_osm("w449462135"),
        "listings": [
            {
                "key": "ratargul-boat", "kind": "do", "name_bn": "নৌকায় রাতারগুল", "name_en": "Boat into the swamp forest",
                "summary_bn": "ঘাটে নির্ধারিত ভাড়া: মাঝের ঘাট ও চৌরঙ্গী ঘাট ৭৫০ টাকা, মোটর ঘাট ৮৫০ টাকা, প্রতি নৌকা।",
                "summary_en": "Fixed fares at the ghats, per boat: 750 taka from Majher Ghat and Chourangi Ghat, 850 taka from Motor Ghat.",
                "price": _price(750, 850, "boat_trip", _RATARGUL_FEES), **_RATARGUL_FEES,
            },
        ],
    },
    {
        "key": "jaflong", "type": "river", "sort_order": 2, "name_bn": "জাফলং", "name_en": "Jaflong",
        "summary_bn": "পিয়াইন নদীর তীরে খাসিয়া পাহাড়ের পাদদেশে, ভারত সীমান্তঘেঁষা পাথুরে নদী এলাকা। সীমান্তরেখা পার হবেন না।",
        "summary_en": "A stony river landscape on the Piyain River at the foot of the Khasi Hills, on the Indian border. Do not cross the border line.",
        "latitude": "25.172965", "longitude": "92.020288",
        "photo": _photo("jaflong", "Rocky Masum", "Tea_Garden_of_Jaflong.jpg", "জাফলংয়ের চা বাগান", "A tea garden at Jaflong"),
        **_osm("n5379578776"),
        "listings": [
            {
                "key": "motel-jaflong", "kind": "stay", "name_bn": "মোটেল জাফলং (পর্যটন)", "name_en": "Motel Jaflong (Parjatan)",
                "summary_bn": "গুচ্ছগ্রামে পর্যটন কর্পোরেশনের মোটেল।", "summary_en": "The Parjatan Corporation motel at Guccha Gram.",
                "price_band": "budget", "price": _price(1800, 2000, "room_night", _parjatan("20-motel-jaflong")),
                "phone": "+8801991139029", "website": "https://hotels.gov.bd/frontend/hotel/20-motel-jaflong",
                "address_bn": "গুচ্ছগ্রাম, জাফলং", "address_en": "Guccha Gram, Jaflong", **_parjatan("20-motel-jaflong"),
            },
            {
                "key": "cng-to-jaflong", "kind": "do", "name_bn": "সিএনজিতে জাফলং যাত্রা", "name_en": "To Jaflong by CNG",
                "summary_bn": "সিলেট শহর থেকে পুরো সিএনজি; বাসে জনপ্রতি ৮০ টাকা। সময় লাগে এক থেকে দেড় ঘণ্টা।",
                "summary_en": "A whole CNG from Sylhet city; the bus costs 80 taka a person. The ride takes one to one and a half hours.",
                "price": _price(1000, 1200, "vehicle_trip", _SYLHET_GOV_2), **_SYLHET_GOV_2,
            },
        ],
    },
    {
        "key": "lalakhal", "type": "river", "sort_order": 3, "name_bn": "লালাখাল", "name_en": "Lalakhal",
        "summary_bn": "জৈন্তাপুরে সারী নদীর নীলচে পানির অংশ। সিলেট শহর থেকে প্রায় ৪২ কিমি দূরের সারীঘাট থেকে নৌকা ছাড়ে।",
        "summary_en": "A stretch of blue-green water on the Shari River in Jaintiapur. Boats leave from Sarighat, about 42 km from Sylhet city.",
        "latitude": "25.106800", "longitude": "92.179000",
        "photo": _photo("lalakhal", "Sadiakorobi", "Lalakhal_Sylhet.jpg", "লালাখালে নৌকা", "Boats on the river at Lalakhal"),
        **_wiki("Lalakhal"),
        "listings": [
            {
                "key": "river-queen", "kind": "eat", "name_bn": "রিভারকুইন রেস্টুরেন্ট", "name_en": "River Queen Restaurant",
                "summary_bn": "নদীর ধারে দুপুরের খাবার; এখান থেকে ৩০ মিনিটের জন্য ৫০০ টাকায় নৌকাও পাওয়া যায়।",
                "summary_en": "Lunch by the river; it also hires out boats at 500 taka for 30 minutes.",
                "price": _price(400, 500, "person_meal", _SYLHET_GOV_2), **_SYLHET_GOV_2,
            },
            {
                "key": "lalakhal-boat", "kind": "do", "name_bn": "সারীঘাট থেকে নৌকা", "name_en": "Boat from Sarighat",
                "summary_bn": "স্থানীয় ইঞ্জিন নৌকায় নদীর উৎসমুখ পর্যন্ত প্রায় সোয়া এক ঘণ্টা লাগে।",
                "summary_en": "A local engine boat takes about an hour and a quarter to the river mouth.",
                "price": _price(1000, 1500, "boat_trip", _SYLHET_GOV_2), **_SYLHET_GOV_2,
            },
        ],
    },
    {
        "key": "sada-pathor", "type": "river", "sort_order": 4, "name_bn": "সাদা পাথর, ভোলাগঞ্জ", "name_en": "Sada Pathor, Bholaganj",
        "summary_bn": "ধলাই নদীর সাদা পাথরের বিস্তার, পেছনে মেঘালয়ের পাহাড়। সিলেট থেকে ৩৩ কিমি। মানচিত্রের বিন্দুটি আনুমানিক।",
        "summary_en": "A bed of white stones on the Dhalai River with the hills of Meghalaya behind, 33 km from Sylhet. The map point is approximate.",
        "latitude": "25.140285", "longitude": "91.749407", "estimate": True,
        "photo": _photo("sada-pathor", "Rahirafsan", "Bholaganj_Sada_Pathor.jpg", "ভোলাগঞ্জের সাদা পাথর ও পাহাড়", "White stones and hills at Bholaganj"),
        **_SYLHET_GOV,
        "listings": [
            {
                "key": "sada-pathor-boat", "kind": "do", "name_bn": "ভোলাগঞ্জ থেকে নৌকা", "name_en": "Boat from Bholaganj",
                "summary_bn": "ভোলাগঞ্জ ঘাট থেকে সাদা পাথর পর্যন্ত ইঞ্জিন নৌকার ভাড়া।", "summary_en": "The engine boat from Bholaganj to the white stones.",
                "price": _price(800, 800, "boat_trip", _SYLHET_GOV), **_SYLHET_GOV,
            },
        ],
    },
    {
        "key": "shah-jalal-dargah", "type": "religious", "sort_order": 5, "name_bn": "হযরত শাহজালাল (রহ.) দরগাহ", "name_en": "Shah Jalal Dargah",
        "summary_bn": "সিলেট শহরে চতুর্দশ শতকের সুফি সাধক শাহজালালের মাজার ও মসজিদ। শালীন পোশাক পরুন এবং নামাজের সময় মেনে চলুন।",
        "summary_en": "The shrine and mosque of the 14th-century Sufi saint Shah Jalal in Sylhet city. Dress modestly and respect prayer times.",
        "latitude": "24.902600", "longitude": "91.866600",
        "photo": _photo("shah-jalal-dargah", "এ.এস পার্থ", "Shahjalal_mazar_gate.jpg", "শাহজালাল মাজারের ফটক", "The gate of the Shah Jalal shrine"),
        **_wiki("Shah_Jalal_Dargah"),
        "listings": [
            {
                "key": "sylhet-regency", "kind": "stay", "name_bn": "সিলেট রিজেন্সি", "name_en": "Sylhet Regency",
                "summary_bn": "আম্বরখানার শাহজালাল মাজার সড়কে হোটেল। এখানে তালিকাভুক্ত ভাড়া দেওয়া হলো; ছাড় থাকতে পারে।",
                "summary_en": "A hotel on Shah Jalal Mazar Road in Ambarkhana. These are the list rates; discounts are common.",
                "price_band": "mid", "price": _price(3600, 12000, "room_night", _REGENCY), "facilities": ["breakfast", "restaurant"],
                "phone": "+8801313223366", "website": "https://sylhetregency.com/",
                "address_bn": "শাহজালাল মাজার রোড, আম্বরখানা", "address_en": "Shah Jalal Mazar Road, Ambarkhana",
                "latitude": "24.903850", "longitude": "91.870120", **_REGENCY,
            },
            {
                "key": "motel-sylhet", "kind": "stay", "name_bn": "মোটেল সিলেট (পর্যটন)", "name_en": "Motel Sylhet (Parjatan)",
                "summary_bn": "এয়ারপোর্ট রোডের বড়শলায় পর্যটন কর্পোরেশনের মোটেল; শহরের কেন্দ্রের বাইরে।",
                "summary_en": "The Parjatan Corporation motel at Borosola on Airport Road, outside the city centre.",
                "price_band": "budget", "price": _price(2800, 4500, "room_night", _parjatan("14-motel-sylhet")),
                "phone": "01795594790", "website": "https://hotels.gov.bd/frontend/hotel/14-motel-sylhet",
                "address_bn": "বড়শলা, এয়ারপোর্ট রোড", "address_en": "Borosola, Airport Road", **_parjatan("14-motel-sylhet"),
            },
            {
                "key": "urban-escape", "kind": "eat", "name_bn": "আরবান এস্কেপ", "name_en": "Urban Escape",
                "summary_bn": "সিলেট রিজেন্সি হোটেলের রেস্তোরাঁ; দাম মূল পদের।", "summary_en": "The restaurant of the Sylhet Regency hotel; the price is for a main dish.",
                "price": _price(250, 650, "person_meal", _URBAN_ESCAPE), "website": "https://sylhetregency.com/urban-escape",
                "latitude": "24.903850", "longitude": "91.870120", **_URBAN_ESCAPE,
            },
        ],
    },
    {
        "key": "keane-bridge", "type": "heritage", "sort_order": 6, "name_bn": "কীন ব্রিজ ও আলী আমজদের ঘড়ি", "name_en": "Keane Bridge and Ali Amjad's Clock",
        "summary_bn": "সুরমা নদীর ওপর ১৯৩৬ সালের লোহার সেতু, আর উত্তর পাড়ে পুরোনো ঘড়িঘর। সেতুতে এখন শুধু হেঁটে চলা যায়।",
        "summary_en": "The 1936 steel bridge over the Surma, with the old clock tower on the north bank. The bridge is for pedestrians only.",
        "latitude": "24.887420", "longitude": "91.868093",
        "photo": _photo("keane-bridge", "CAPTAIN RAJU", "Keane_Bridge_(Sylhet)_in_2021.04.jpg", "সুরমা নদীর ওপর কীন ব্রিজ", "Keane Bridge over the Surma River"),
        **_wiki("Keane_Bridge"),
        "listings": [
            {
                "key": "panshi", "kind": "eat", "name_bn": "পানসী রেস্টুরেন্ট", "name_en": "Panshi Restaurant",
                "summary_bn": "জিন্দাবাজারের কাছে ভর্তা-ভাতের জন্য পরিচিত রেস্তোরাঁ। এখনকার দাম নিশ্চিত করা যায়নি।",
                "summary_en": "Near Zindabazar, known for rice with bhorta. The present price is not confirmed.",
                "latitude": "24.894400", "longitude": "91.867600", **_osm("n3720250374"),
            },
            {
                "key": "panch-bhai", "kind": "eat", "name_bn": "পাঁচ ভাই রেস্টুরেন্ট", "name_en": "Panch Bhai Restaurant",
                "summary_bn": "জিন্দাবাজারে ২০০৮ সাল থেকে চলা দেশি খাবারের রেস্তোরাঁ। এখনকার দাম নিশ্চিত করা যায়নি।",
                "summary_en": "Bangladeshi food in Zindabazar since 2008. The present price is not confirmed.",
                "latitude": "24.895300", "longitude": "91.866500", **_DAILY_STAR,
            },
            {
                "key": "woondal", "kind": "eat", "name_bn": "উনদাল", "name_en": "Woondal",
                "summary_bn": "জিন্দাবাজার এলাকার রেস্তোরাঁ। দাম নিশ্চিত করা যায়নি।", "summary_en": "A restaurant in the Zindabazar area. The price is not confirmed.",
                "latitude": "24.895310", "longitude": "91.870930", **_osm("n4550714890"),
            },
        ],
    },
    {
        "key": "khadimnagar", "type": "park", "sort_order": 7, "name_bn": "খাদিমনগর জাতীয় উদ্যান", "name_en": "Khadimnagar National Park",
        "summary_bn": "সিলেট শহর থেকে ১৩ কিমি পূর্বে প্রায় ৬৭৯ হেক্টরের বন; ২০০৬ সালে জাতীয় উদ্যান ঘোষিত।",
        "summary_en": "About 679 hectares of forest, 13 km east of Sylhet city, declared a national park in 2006.",
        "latitude": "24.957222", "longitude": "91.940250",
        "photo": _photo("khadimnagar", "Rocky Masum", "Khadimnagar_National_Park_02.jpg", "খাদিমনগর জাতীয় উদ্যানের ক্যাম্পিং এলাকা", "The camping area in Khadimnagar National Park"),
        **_wiki("Khadimnagar_National_Park"),
        "listings": [],
    },
]

PLACES: dict[str, list[dict]] = {"coxs-bazar": COXS_BAZAR, "sylhet": SYLHET}
