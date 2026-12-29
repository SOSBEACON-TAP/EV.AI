"""
core/profile_options.py
-----------------------
The choices offered on the sign-up screens (age ranges, countries, languages and their voices, time zones,
interests, answer styles) and the rules for what a profile may hold. Data only, no imports from the app.
"""
from __future__ import annotations

import time

AGE_RANGES = ("Under 18", "18–24", "25–34", "35–44", "45–54", "55 and over", "Prefer not to say")

RESPONSE_STYLES = (
    ("short", "Short", "Quick answers, only what I asked for"),
    ("conversational", "Conversational", "Natural and friendly, like talking to a person"),
    ("detailed", "Detailed", "Complete explanations with the reasons"),
    ("technical", "Technical", "Precise, with the exact terms, code and numbers"),
)
STYLE_HINTS = {
    "short": "Answer style: keep replies short, one to three sentences unless the user asks for more.",
    "conversational": "Answer style: conversational. Talk naturally, the way a friendly person would.",
    "detailed": "Answer style: detailed. Explain fully with the reasons and steps, but stay organised.",
    "technical": "Answer style: technical. Be precise, use the exact terms, and include code, commands and numbers where they help.",
}

# (key, label, what it does) -> the home-screen buttons that become large for people who pick it
INTERESTS = (
    ("study", "Study and focus", ("focus", "insights", "deep")),
    ("work", "Work and email", ("automatic", "finder", "serious")),
    ("fun", "Music and entertainment", ("song", "video")),
    ("safety", "Awareness and safety", ("observe", "insights")),
    ("chat", "Everyday assistant", ("normal",)),
)

# code, name, the voices EV can speak it with (Edge neural voice id, label). English uses core.voices.VOICE_CHOICES.
LANGUAGES = (
    ("en", "English", ()),
    ("hi", "हिन्दी (Hindi)", (("hi-IN-SwaraNeural", "Swara — female"), ("hi-IN-MadhurNeural", "Madhur — male"))),
    ("bn", "বাংলা (Bengali)", (("bn-IN-TanishaaNeural", "Tanishaa — female"), ("bn-IN-BashkarNeural", "Bashkar — male"))),
    ("ta", "தமிழ் (Tamil)", (("ta-IN-PallaviNeural", "Pallavi — female"), ("ta-IN-ValluvarNeural", "Valluvar — male"))),
    ("te", "తెలుగు (Telugu)", (("te-IN-ShrutiNeural", "Shruti — female"), ("te-IN-MohanNeural", "Mohan — male"))),
    ("mr", "मराठी (Marathi)", (("mr-IN-AarohiNeural", "Aarohi — female"), ("mr-IN-ManoharNeural", "Manohar — male"))),
    ("ur", "اردو (Urdu)", (("ur-IN-GulNeural", "Gul — female"), ("ur-IN-SalmanNeural", "Salman — male"))),
    ("es", "Español (Spanish)", (("es-ES-ElviraNeural", "Elvira — female"), ("es-ES-AlvaroNeural", "Alvaro — male"))),
    ("fr", "Français (French)", (("fr-FR-DeniseNeural", "Denise — female"), ("fr-FR-HenriNeural", "Henri — male"))),
    ("de", "Deutsch (German)", (("de-DE-KatjaNeural", "Katja — female"), ("de-DE-ConradNeural", "Conrad — male"))),
    ("pt", "Português (Portuguese)", (("pt-BR-FranciscaNeural", "Francisca — female"), ("pt-BR-AntonioNeural", "Antonio — male"))),
    ("it", "Italiano (Italian)", (("it-IT-ElsaNeural", "Elsa — female"), ("it-IT-DiegoNeural", "Diego — male"))),
    ("ru", "Русский (Russian)", (("ru-RU-SvetlanaNeural", "Svetlana — female"), ("ru-RU-DmitryNeural", "Dmitry — male"))),
    ("ar", "العربية (Arabic)", (("ar-SA-ZariyahNeural", "Zariyah — female"), ("ar-SA-HamedNeural", "Hamed — male"))),
    ("zh", "中文 (Chinese)", (("zh-CN-XiaoxiaoNeural", "Xiaoxiao — female"), ("zh-CN-YunxiNeural", "Yunxi — male"))),
    ("ja", "日本語 (Japanese)", (("ja-JP-NanamiNeural", "Nanami — female"), ("ja-JP-KeitaNeural", "Keita — male"))),
    ("ko", "한국어 (Korean)", (("ko-KR-SunHiNeural", "SunHi — female"), ("ko-KR-InJoonNeural", "InJoon — male"))),
    ("id", "Bahasa Indonesia", (("id-ID-GadisNeural", "Gadis — female"), ("id-ID-ArdiNeural", "Ardi — male"))),
    ("tr", "Türkçe (Turkish)", (("tr-TR-EmelNeural", "Emel — female"), ("tr-TR-AhmetNeural", "Ahmet — male"))),
    ("nl", "Nederlands (Dutch)", (("nl-NL-ColetteNeural", "Colette — female"), ("nl-NL-MaartenNeural", "Maarten — male"))),
)
LANGUAGE_NAMES_EN = {
    "en": "English", "hi": "Hindi", "bn": "Bengali", "ta": "Tamil", "te": "Telugu", "mr": "Marathi", "ur": "Urdu",
    "es": "Spanish", "fr": "French", "de": "German", "pt": "Portuguese", "it": "Italian", "ru": "Russian",
    "ar": "Arabic", "zh": "Chinese", "ja": "Japanese", "ko": "Korean", "id": "Indonesian", "tr": "Turkish", "nl": "Dutch",
}
LANGUAGE_CODES = tuple(c for c, _n, _v in LANGUAGES)

# (IANA name, cities, standard-time offset in hours)
TIMEZONES = (
    ("Pacific/Honolulu", "Honolulu", -10), ("America/Anchorage", "Anchorage", -9),
    ("America/Los_Angeles", "Los Angeles, Vancouver", -8), ("America/Denver", "Denver, Phoenix", -7),
    ("America/Chicago", "Chicago, Mexico City", -6), ("America/New_York", "New York, Toronto", -5),
    ("America/Halifax", "Halifax", -4), ("America/Sao_Paulo", "São Paulo, Buenos Aires", -3),
    ("Atlantic/Azores", "Azores", -1), ("UTC", "UTC, Reykjavik", 0), ("Europe/London", "London, Dublin, Lisbon", 0),
    ("Europe/Paris", "Paris, Berlin, Madrid, Rome", 1), ("Europe/Athens", "Athens, Helsinki, Cairo, Johannesburg", 2),
    ("Europe/Moscow", "Moscow, Istanbul, Riyadh, Nairobi", 3), ("Asia/Tehran", "Tehran", 3.5),
    ("Asia/Dubai", "Dubai, Baku", 4), ("Asia/Kabul", "Kabul", 4.5), ("Asia/Karachi", "Karachi, Tashkent", 5),
    ("Asia/Kolkata", "India, Sri Lanka", 5.5), ("Asia/Kathmandu", "Kathmandu", 5.75), ("Asia/Dhaka", "Dhaka, Almaty", 6),
    ("Asia/Yangon", "Yangon", 6.5), ("Asia/Bangkok", "Bangkok, Jakarta, Hanoi", 7),
    ("Asia/Shanghai", "Beijing, Singapore, Perth, Manila", 8), ("Asia/Tokyo", "Tokyo, Seoul", 9),
    ("Australia/Adelaide", "Adelaide", 9.5), ("Australia/Sydney", "Sydney, Melbourne", 10),
    ("Pacific/Noumea", "Noumea, Solomon Islands", 11), ("Pacific/Auckland", "Auckland, Fiji", 12),
)


def tz_label(iana: str) -> str:
    for name, cities, off in TIMEZONES:
        if name == iana:
            sign = "+" if off >= 0 else "−"
            h, m = divmod(int(round(abs(off) * 60)), 60)
            return f"(UTC{sign}{h:02d}:{m:02d}) {cities}"
    return iana


def local_timezone() -> str:
    """The list entry that matches this PC's clock (standard time), as a starting choice."""
    try:
        off = -time.timezone / 3600.0
    except Exception:
        return "UTC"
    best = min(TIMEZONES, key=lambda t: abs(t[2] - off))
    return best[0]


COUNTRIES = tuple(sorted(set("""
Afghanistan|Albania|Algeria|Andorra|Angola|Antigua and Barbuda|Argentina|Armenia|Australia|Austria|Azerbaijan|Bahamas|
Bahrain|Bangladesh|Barbados|Belarus|Belgium|Belize|Benin|Bhutan|Bolivia|Bosnia and Herzegovina|Botswana|Brazil|Brunei|
Bulgaria|Burkina Faso|Burundi|Cabo Verde|Cambodia|Cameroon|Canada|Central African Republic|Chad|Chile|China|Colombia|
Comoros|Congo|Costa Rica|Côte d'Ivoire|Croatia|Cuba|Cyprus|Czechia|Democratic Republic of the Congo|Denmark|Djibouti|
Dominica|Dominican Republic|Ecuador|Egypt|El Salvador|Equatorial Guinea|Eritrea|Estonia|Eswatini|Ethiopia|Fiji|Finland|
France|Gabon|Gambia|Georgia|Germany|Ghana|Greece|Grenada|Guatemala|Guinea|Guinea-Bissau|Guyana|Haiti|Honduras|Hong Kong|
Hungary|Iceland|India|Indonesia|Iran|Iraq|Ireland|Israel|Italy|Jamaica|Japan|Jordan|Kazakhstan|Kenya|Kiribati|Kosovo|
Kuwait|Kyrgyzstan|Laos|Latvia|Lebanon|Lesotho|Liberia|Libya|Liechtenstein|Lithuania|Luxembourg|Madagascar|Malawi|Malaysia|
Maldives|Mali|Malta|Marshall Islands|Mauritania|Mauritius|Mexico|Micronesia|Moldova|Monaco|Mongolia|Montenegro|Morocco|
Mozambique|Myanmar|Namibia|Nauru|Nepal|Netherlands|New Zealand|Nicaragua|Niger|Nigeria|North Korea|North Macedonia|Norway|
Oman|Pakistan|Palau|Palestine|Panama|Papua New Guinea|Paraguay|Peru|Philippines|Poland|Portugal|Qatar|Romania|Russia|
Rwanda|Saint Kitts and Nevis|Saint Lucia|Saint Vincent and the Grenadines|Samoa|San Marino|São Tomé and Príncipe|
Saudi Arabia|Senegal|Serbia|Seychelles|Sierra Leone|Singapore|Slovakia|Slovenia|Solomon Islands|Somalia|South Africa|
South Korea|South Sudan|Spain|Sri Lanka|Sudan|Suriname|Sweden|Switzerland|Syria|Taiwan|Tajikistan|Tanzania|Thailand|
Timor-Leste|Togo|Tonga|Trinidad and Tobago|Tunisia|Türkiye|Turkmenistan|Tuvalu|Uganda|Ukraine|United Arab Emirates|
United Kingdom|United States|Uruguay|Uzbekistan|Vanuatu|Vatican City|Venezuela|Vietnam|Yemen|Zambia|Zimbabwe
""".replace("\n", "").split("|")) - {""}))

HEIGHT_CM = (50, 260)
WEIGHT_KG = (10, 400)
NAME_MAX = 60
NICKNAME_MAX = 30

# profile keys a person may keep, and the check each value must pass
PROFILE_KEYS = ("nickname", "age_range", "country", "language", "timezone", "height_cm", "weight_kg", "units",
                "interests", "response_style", "voice", "voice_on", "theme", "personality", "startup", "notify")
BODY_KEYS = ("height_cm", "weight_kg")


def clean_profile(raw: dict) -> dict:
    """Keeps only known keys with sane values; anything else is dropped (never raises)."""
    out: dict = {}
    if not isinstance(raw, dict):
        return out
    s = lambda v, n: " ".join(str(v).split())[:n]          # noqa: E731
    if "nickname" in raw:
        out["nickname"] = s(raw["nickname"], NICKNAME_MAX)
    if raw.get("age_range") in AGE_RANGES:
        out["age_range"] = raw["age_range"]
    if raw.get("country") in COUNTRIES:
        out["country"] = raw["country"]
    if raw.get("language") in LANGUAGE_CODES:
        out["language"] = raw["language"]
    if raw.get("timezone") in {t[0] for t in TIMEZONES}:
        out["timezone"] = raw["timezone"]
    for key, (lo, hi) in (("height_cm", HEIGHT_CM), ("weight_kg", WEIGHT_KG)):
        if key in raw:
            try:
                v = round(float(raw[key]), 1)
            except (TypeError, ValueError):
                continue
            if lo <= v <= hi:
                out[key] = v
    if raw.get("units") in ("metric", "imperial"):
        out["units"] = raw["units"]
    if isinstance(raw.get("interests"), (list, tuple)):
        known = {k for k, _l, _b in INTERESTS}
        out["interests"] = [k for k in raw["interests"] if k in known][:len(INTERESTS)]
    if raw.get("response_style") in {k for k, _l, _d in RESPONSE_STYLES}:
        out["response_style"] = raw["response_style"]
    if "voice" in raw:
        v = str(raw["voice"])
        if len(v) <= 60 and all(c.isalnum() or c == "-" for c in v):
            out["voice"] = v
    if "voice_on" in raw:
        out["voice_on"] = bool(raw["voice_on"])
    if raw.get("theme") in ("dark", "light"):
        out["theme"] = raw["theme"]
    if raw.get("personality") in ("default", "professional", "friendly", "humorous"):
        out["personality"] = raw["personality"]
    if isinstance(raw.get("startup"), dict):
        out["startup"] = {k: bool(raw["startup"].get(k)) for k in ("with_windows", "in_tray", "briefing")
                          if k in raw["startup"]}
    if isinstance(raw.get("notify"), dict):
        out["notify"] = {k: bool(raw["notify"].get(k)) for k in ("care", "device", "updates") if k in raw["notify"]}
    return out
