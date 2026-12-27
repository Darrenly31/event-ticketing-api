from main import r, release_hold

KEY = "hold:test:1"


def test_only_the_owner_can_release_a_hold():
    r.set(KEY, 100, px=5000)

    assert release_hold(KEY, 200) is False
    assert r.get(KEY) == "100"

    assert release_hold(KEY, 100) is True
    assert r.get(KEY) is None