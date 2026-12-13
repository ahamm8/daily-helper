from datetime import time

from formality import get_today_formality, infer_level


def event(title, start=time(9, 0), all_day=False):
    return {"title": title, "start_time": None if all_day else start, "all_day": all_day}


def test_dressy_keyword_wins_with_time():
    events = [event("ECE 2020"), event("Career Fair", time(13, 30))]
    assert infer_level(events) == ("dressy", "Career Fair at 1:30 PM")


def test_whole_words_only():
    assert infer_level([event("Collaborate on lab")])[0] == "class"
    assert infer_level([event("Informal hangout")])[0] == "class"


def test_all_day_dressy_has_no_time():
    assert infer_level([event("Sister's wedding", all_day=True)]) == ("dressy", "Sister's wedding")


def test_events_mean_class():
    assert infer_level([event("Gym"), event("Lecture")]) == ("class", "2 events on your calendar today")


def test_empty_day_is_casual():
    assert infer_level([]) == ("casual", "Nothing on your calendar today")


def test_manual_choice_overrides():
    assert get_today_formality("casual", [event("Interview")]) == ("casual", "Picked by you")
