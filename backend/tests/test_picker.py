from datetime import date, timedelta

from picker import EMPTY_WARDROBE, Item, Weather, body_warmth_target, outerwear_warmth_target, rank_outfits

TODAY = date(2026, 12, 12)
MILD = Weather(high_f=74, low_f=62, precip_pct=10)  # avg 68 -> warmth 3, no jacket


def make(id, type, color="black", warmth=3, formality=2, rain_ok=False, last_worn=None, clean=True):
    return Item(id, f"{type}{id}", type, color, warmth, formality, rain_ok, last_worn, clean)


def basic_wardrobe():
    return [make(1, "top"), make(2, "bottom"), make(3, "shoes")]


def best_ids(result):
    return {p.item.id for p in result.outfits[0].picks}


def all_ids(result):
    return {p.item.id for o in result.outfits for p in o.picks}


def test_body_warmth_bands():
    assert body_warmth_target(90) == 1
    assert body_warmth_target(80) == 2
    assert body_warmth_target(68) == 3
    assert body_warmth_target(55) == 4
    assert body_warmth_target(40) == 5


def test_outerwear_bands():
    assert outerwear_warmth_target(65, rain_likely=False) is None
    assert outerwear_warmth_target(65, rain_likely=True) == 1
    assert outerwear_warmth_target(55, False) == 2
    assert outerwear_warmth_target(45, False) == 3
    assert outerwear_warmth_target(35, False) == 4
    assert outerwear_warmth_target(20, False) == 5


def test_basic_outfit_has_top_bottom_shoes():
    result = rank_outfits(basic_wardrobe(), MILD, "class", TODAY)
    assert best_ids(result) == {1, 2, 3}
    assert all(p.reason for p in result.outfits[0].picks)


def test_warmth_outside_tolerance_is_skipped():
    items = basic_wardrobe() + [make(4, "top", warmth=5)]
    assert 4 not in all_ids(rank_outfits(items, MILD, "class", TODAY))


def test_closer_warmth_scores_higher():
    items = [make(1, "top", warmth=4), make(2, "top", warmth=3), make(3, "bottom"), make(4, "shoes")]
    assert 2 in best_ids(rank_outfits(items, MILD, "class", TODAY))


def test_no_outerwear_on_mild_dry_day():
    items = basic_wardrobe() + [make(4, "outerwear", warmth=2)]
    assert 4 not in all_ids(rank_outfits(items, MILD, "class", TODAY))


def test_outerwear_on_cold_day():
    cold = Weather(high_f=50, low_f=36, precip_pct=0)  # avg 43 -> 5, low 36 -> jacket 4
    items = [make(1, "top", warmth=5), make(2, "bottom", warmth=5), make(3, "shoes", warmth=5),
             make(4, "outerwear", warmth=4)]
    assert best_ids(rank_outfits(items, cold, "class", TODAY)) == {1, 2, 3, 4}


def test_rain_requires_rain_ok_shoes_and_outerwear():
    rainy = Weather(high_f=74, low_f=62, precip_pct=80)
    items = [make(1, "top"), make(2, "bottom"),
             make(3, "shoes", rain_ok=False), make(4, "shoes", rain_ok=True),
             make(5, "outerwear", warmth=1, rain_ok=False), make(6, "outerwear", warmth=1, rain_ok=True)]
    result = rank_outfits(items, rainy, "class", TODAY)
    assert best_ids(result) == {1, 2, 4, 6}
    assert {3, 5}.isdisjoint(all_ids(result))


def test_rain_does_not_filter_tops():
    rainy = Weather(high_f=74, low_f=62, precip_pct=80)
    items = [make(1, "top", rain_ok=False), make(2, "bottom"), make(3, "shoes", rain_ok=True)]
    assert 1 in best_ids(rank_outfits(items, rainy, "class", TODAY))


def test_missing_rain_jacket_still_gives_outfit_with_note():
    rainy = Weather(high_f=74, low_f=62, precip_pct=80)
    items = [make(1, "top"), make(2, "bottom"), make(3, "shoes", rain_ok=True)]
    result = rank_outfits(items, rainy, "class", TODAY)
    assert best_ids(result) == {1, 2, 3}
    assert any("rain-safe outerwear" in n for n in result.notes)


def test_class_allows_casual_but_not_dressy():
    items = basic_wardrobe() + [make(4, "top", formality=1), make(5, "top", formality=4)]
    ids = all_ids(rank_outfits(items, MILD, "class", TODAY))
    assert 4 in ids
    assert 5 not in ids


def test_dressy_picks_formal_items():
    items = [make(1, "top", formality=1), make(2, "top", formality=4),
             make(3, "bottom", formality=4), make(4, "shoes", formality=5)]
    assert best_ids(rank_outfits(items, MILD, "dressy", TODAY)) == {2, 3, 4}


def test_dirty_top_skipped_when_clean_one_exists():
    items = basic_wardrobe() + [make(4, "top", clean=False)]
    assert 4 not in all_ids(rank_outfits(items, MILD, "class", TODAY))


def test_dirty_top_used_as_fallback_with_note():
    items = [make(1, "top", clean=False), make(2, "bottom"), make(3, "shoes")]
    result = rank_outfits(items, MILD, "class", TODAY)
    assert best_ids(result) == {1, 2, 3}
    assert any("laundry" in n for n in result.notes)


def test_shoes_ignore_laundry():
    items = [make(1, "top"), make(2, "bottom"), make(3, "shoes", clean=False)]
    result = rank_outfits(items, MILD, "class", TODAY)
    assert best_ids(result) == {1, 2, 3}
    assert result.notes == []


def test_longer_since_worn_scores_higher():
    items = [make(1, "top", last_worn=TODAY - timedelta(days=1)),
             make(2, "top", last_worn=TODAY - timedelta(days=10)),
             make(3, "bottom"), make(4, "shoes")]
    assert 2 in best_ids(rank_outfits(items, MILD, "class", TODAY))


def test_at_most_one_bold_color():
    items = [make(1, "top", color="red"), make(2, "bottom", color="green"), make(3, "shoes")]
    result = rank_outfits(items, MILD, "class", TODAY)
    assert result.outfits == []
    assert any("bold" in n for n in result.notes)


def test_one_bold_with_neutrals_is_fine():
    items = [make(1, "top", color="red"), make(2, "bottom", color="denim"), make(3, "shoes", color="white")]
    result = rank_outfits(items, MILD, "class", TODAY)
    assert best_ids(result) == {1, 2, 3}
    assert "red is the one bold color" in result.outfits[0].picks[0].reason


def test_missing_slot_returns_no_outfit_with_note():
    result = rank_outfits([make(1, "top"), make(3, "shoes")], MILD, "class", TODAY)
    assert result.outfits == []
    assert any("No bottom" in n for n in result.notes)


def test_ranking_is_sorted_and_deterministic():
    items = basic_wardrobe() + [make(4, "top", warmth=4), make(5, "bottom", warmth=2)]
    first = rank_outfits(items, MILD, "class", TODAY)
    second = rank_outfits(items, MILD, "class", TODAY)
    scores = [o.score for o in first.outfits]
    assert scores == sorted(scores, reverse=True)
    assert len(first.outfits) == 4
    assert [o.score for o in second.outfits] == scores
    assert best_ids(first) == {1, 2, 3}


def test_empty_wardrobe_has_one_clear_note():
    result = rank_outfits([], Weather(70, 55, 0), "casual", date(2027, 1, 12))
    assert result.outfits == [] and result.notes == [EMPTY_WARDROBE]
