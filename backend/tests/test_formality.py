from datetime import time

from formality import get_today_formality, infer_level


def event(title, start=time(9, 0), all_day=False, category=""):
    return {"title": title, "start_time": None if all_day else start, "all_day": all_day, "category": category}


def test_dressy_keyword_wins_with_time():
    events = [event("ECE 2020"), event("Career Fair", time(13, 30))]
    assert infer_level(events) == ("dressy", "Career Fair at 1:30 PM")


def test_whole_words_only():
    assert infer_level([event("Collaborate"), event("Informal hangout")]) == ("casual", "No classes today")


def test_all_day_dressy_has_no_time():
    assert infer_level([event("Sister's wedding", all_day=True)]) == ("dressy", "Sister's wedding")


def test_two_classes_mean_class():
    events = [event("ECE 2020", category="class"), event("Physics lab"), event("Gym")]
    assert infer_level(events) == ("class", "2 classes today")


def test_one_class_is_casual():
    assert infer_level([event("Gym"), event("Calc lecture")]) == ("casual", "Only 1 class today")


def test_empty_day_is_casual():
    assert infer_level([]) == ("casual", "No classes today")


def test_manual_choice_overrides():
    assert get_today_formality("casual", [event("Interview")]) == ("casual", "Picked by you")
