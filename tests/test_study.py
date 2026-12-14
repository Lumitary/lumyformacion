from lumylearn import ai, config, seeds, study


def q(**kw):
    base = {"ef": 2.5, "interval": 0, "reps": 0, "lapses": 0}
    base.update(kw)
    return base


def test_sm2_success_spacing_grows():
    s = study.sm2(q(), True, "2026-12-14")
    assert s["interval"] == 1 and s["due"] == "2026-12-15"
    s = study.sm2(q(**s), True, "2026-12-15")
    assert s["interval"] == 3
    s = study.sm2(q(**s), True, "2026-12-18")
    assert s["interval"] >= 7


def test_sm2_failure_resets_and_lowers_ease():
    s = study.sm2(q(ef=2.5, interval=10, reps=4), False, "2026-12-14")
    assert s["interval"] == 1 and s["reps"] == 0 and s["lapses"] == 1 and s["ef"] < 2.5
    for _ in range(20):
        s = study.sm2(q(**s), False, "2026-12-14")
    assert s["ef"] == study.MIN_EF


def test_seeds_are_ordered_by_level_and_start_basic():
    for seed in seeds.SEEDS:
        levels = [lv for lv, _, _ in seed["topics"]]
        assert levels == sorted(levels) and levels[0] == 1 and max(levels) == len(seed["levels"])
        assert all(t and s for _, t, s in seed["topics"])


def test_validate_lesson_rejects_bad_output():
    import pytest
    with pytest.raises(ai.AIError):
        study.validate_lesson({"explanation": "corta", "questions": []})
    good = study.validate_lesson({"explanation": "x" * 300, "questions": [
        {"question": "¿?", "options": ["a", "b"], "answer": 1}, {"question": "¿2?", "options": ["a", "b", "c"], "answer": 5},
        {"question": "¿3?", "options": ["a", "b"], "answer": 0}]})
    assert len(good["questions"]) == 2


def test_parse_json_tolerates_fences():
    assert ai.parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert ai.parse_json('Aquí va: {"a": 2} fin') == {"a": 2}


def test_config_days_parsing():
    assert config.days("1-5") == "12345"
    assert config.days("1,3,5") == "135"
    assert config.days("") == "12345"
    assert config.hhmm("7:30", "x") == "07:30"
