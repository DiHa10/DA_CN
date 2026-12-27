import pytest

from app.services.spam import is_gibberish


@pytest.mark.parametrize("text", ["10/10", "10đ", "9 điểm", "Ngon 10/10", "OK 10/10", "Ngon :)) 9/10", "Ngon 😍👍❤️🔥", "Ngon 👍🏻👍🏻👍🏻"])
def test_short_real_feedback_is_not_spam(text):
    assert not is_gibberish(text)


@pytest.mark.parametrize("text", ["😀😀😀😀", "a 😀", "0909 123 456", "12345", "$$$ 0909 123 456", "1/2/2026", "150đ", "110/10", "!!! 10 !!!", "-_-"])
def test_junk_is_still_spam(text):
    assert is_gibberish(text)
