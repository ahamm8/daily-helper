from dataclasses import dataclass, field
from datetime import date
from itertools import product

NEUTRALS = {"black", "white", "gray", "navy", "beige", "brown", "denim"}
BOLDS = {"red", "orange", "yellow", "green", "blue", "purple", "pink"}
COLORS = NEUTRALS | BOLDS
TYPES = ("top", "bottom", "outerwear", "shoes")

RAIN_LIKELY_PCT = 50
WARMTH_TOLERANCE = 1
FORMALITY_TOLERANCE = 1
FORMALITY_TARGETS = {"casual": 1, "class": 2, "dressy": 4}
RAIN_TYPES = {"shoes", "outerwear"}
LAUNDRY_TYPES = {"top", "bottom"}
MAX_FRESHNESS_DAYS = 14


@dataclass
class Item:
    id: int
    name: str
    type: str
    color: str
    warmth: int
    formality: int
    rain_ok: bool
    last_worn: date | None = None
    clean: bool = True
    photo_path: str | None = None


@dataclass
class Weather:
    high_f: float
    low_f: float
    precip_pct: int


@dataclass
class Pick:
    item: Item
    reason: str


@dataclass
class Outfit:
    picks: list[Pick]
    score: float


@dataclass
class Result:
    outfits: list[Outfit]
    notes: list[str] = field(default_factory=list)


def body_warmth_target(avg_f: float) -> int:
    if avg_f >= 85:
        return 1
    if avg_f >= 75:
        return 2
    if avg_f >= 62:
        return 3
    if avg_f >= 50:
        return 4
    return 5


def outerwear_warmth_target(low_f: float, rain_likely: bool) -> int | None:
    if low_f >= 60:
        return 1 if rain_likely else None
    if low_f >= 50:
        return 2
    if low_f >= 40:
        return 3
    if low_f >= 30:
        return 4
    return 5


def is_bold(color: str) -> bool:
    return color not in NEUTRALS


def days_since_worn(item: Item, today: date) -> int:
    if item.last_worn is None:
        return MAX_FRESHNESS_DAYS
    return min((today - item.last_worn).days, MAX_FRESHNESS_DAYS)


def item_fits(item, warmth_target, formality_target, rain_likely, allow_dirty):
    if abs(item.warmth - warmth_target) > WARMTH_TOLERANCE:
        return False
    if abs(item.formality - formality_target) > FORMALITY_TOLERANCE:
        return False
    if rain_likely and item.type in RAIN_TYPES and not item.rain_ok:
        return False
    if not allow_dirty and item.type in LAUNDRY_TYPES and not item.clean:
        return False
    return True


def item_score(item, warmth_target, formality_target, today) -> float:
    return (
        -2 * abs(item.warmth - warmth_target)
        - abs(item.formality - formality_target)
        + days_since_worn(item, today) / 7
    )


def item_reason(item, ctx) -> str:
    parts = []
    if item.type == "outerwear":
        parts.append(f"warmth {item.warmth} for a low of {ctx['low']:.0f}°F")
    else:
        parts.append(f"warmth {item.warmth} fits a {ctx['avg']:.0f}°F day")
    parts.append(f"formality {item.formality} fits {ctx['level']}")
    if ctx["rain_likely"] and item.type in RAIN_TYPES:
        parts.append(f"rain-safe ({ctx['precip']}% rain)")
    if is_bold(item.color):
        parts.append(f"{item.color} is the one bold color")
    if item.type in LAUNDRY_TYPES and not item.clean:
        parts.append("not washed since last worn (nothing clean fits)")
    elif item.last_worn is None:
        parts.append("never worn")
    else:
        days = (ctx["today"] - item.last_worn).days
        parts.append("worn today" if days == 0 else f"last worn {days} day{'s' if days != 1 else ''} ago")
    return " · ".join(parts)


EMPTY_WARDROBE = "Your wardrobe is empty. Add clothes in the Wardrobe tab to get outfit picks."


def rank_outfits(items: list[Item], weather: Weather, level: str, today: date) -> Result:
    if not items:
        return Result([], [EMPTY_WARDROBE])
    avg = (weather.high_f + weather.low_f) / 2
    rain_likely = weather.precip_pct >= RAIN_LIKELY_PCT
    formality_target = FORMALITY_TARGETS[level]
    targets = {
        "top": body_warmth_target(avg),
        "bottom": body_warmth_target(avg),
        "shoes": body_warmth_target(avg),
        "outerwear": outerwear_warmth_target(weather.low_f, rain_likely),
    }
    notes = []

    slots = ["top", "bottom", "shoes"]
    if targets["outerwear"] is not None:
        slots.insert(2, "outerwear")

    candidates = {}
    for slot in slots:
        of_type = [i for i in items if i.type == slot]
        fits = [i for i in of_type if item_fits(i, targets[slot], formality_target, rain_likely, False)]
        if not fits and slot in LAUNDRY_TYPES:
            fits = [i for i in of_type if item_fits(i, targets[slot], formality_target, rain_likely, True)]
            if fits:
                notes.append(f"No clean {slot} fits today, so a worn one is included. Time for laundry?")
        if not fits:
            if slot == "outerwear":
                kind = "rain-safe outerwear" if rain_likely else "outerwear"
                notes.append(f"No {kind} fits a low of {weather.low_f:.0f}°F. Skipping it.")
                continue
            notes.append(f"No {slot} fits today (warmth near {targets[slot]}, {level}). Add one to your wardrobe.")
            return Result([], notes)
        candidates[slot] = fits

    ctx = {"avg": avg, "low": weather.low_f, "level": level, "rain_likely": rain_likely,
           "precip": weather.precip_pct, "today": today}
    outfits = []
    for combo in product(*candidates.values()):
        if sum(is_bold(i.color) for i in combo) > 1:
            continue
        score = sum(item_score(i, targets[i.type], formality_target, today) for i in combo)
        picks = [Pick(i, item_reason(i, ctx)) for i in combo]
        outfits.append(Outfit(picks, round(score, 2)))

    if not outfits:
        notes.append("Every combination has more than one bold color. Add some neutral pieces.")
    outfits.sort(key=lambda o: (-o.score, [p.item.id for p in o.picks]))
    return Result(outfits, notes)
