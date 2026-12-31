from merge_editions import choose_pages


def test_low_count_is_replaced():
    assert choose_pages(3, [3, 250, 260]) == 250


def test_short_story_stays_short():
    assert choose_pages(3, [3, 3]) == 3


def test_missing_count_uses_editions():
    assert choose_pages(None, [200, 310, 320]) == 310


def test_normal_count_is_kept():
    assert choose_pages(280, [900]) == 280


def test_no_editions_keeps_count():
    assert choose_pages(3, []) == 3
