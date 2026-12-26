import pytest

from app.services import nlp


@pytest.mark.parametrize("text", ["Tô phở 40 k ngon", "Giá 25 k rẻ", "Ly trà 120 K ngon"])
def test_price_with_space_is_not_negation(text):
    assert nlp.analyze(text)["sentiment"] == "positive"


def test_price_with_space_counts_as_price():
    price = {"price": ("negative", 0.9)}
    assert nlp.on_topic_aspects("Tô này 279 k", price) == price


@pytest.mark.parametrize("text", ["Phở k ngon", "Lần 2 k ngon", "Món này ko ngon"])
def test_k_alone_still_means_khong(text):
    assert nlp.analyze(text)["sentiment"] == "negative"
