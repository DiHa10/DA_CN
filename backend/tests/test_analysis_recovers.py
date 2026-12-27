"""Một lô phân tích lỗi không được làm các đánh giá khác đứng mãi ở "Đang phân tích…"."""

import pytest
from conftest import auth_headers

from app.db import SessionLocal, engine
from app.models import Review, ReviewAnalysis
from app.services import analysis


def _store(client, headers, slug: str, n: int) -> tuple[int, list[int]]:
    store = client.post("/stores", headers=headers, json={"name": slug, "slug": slug}).json()["id"]
    with SessionLocal() as db:
        reviews = [Review(store_id=store, source="csv", content=f"Phở ngon {i}") for i in range(n)]
        db.add_all(reviews)
        db.commit()
        return store, [r.id for r in reviews]


def _analyzed(ids: list[int]) -> set[int]:
    with SessionLocal() as db:
        return {i for i in ids if db.get(ReviewAnalysis, i)}


def test_model_error_once_loses_nothing(client, monkeypatch):
    _, ids = _store(client, auth_headers(client), "quan-a", 70)
    real, calls = analysis.analyze_batch, []

    def flaky(texts, ratings):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("CUDA out of memory")
        return real(texts, ratings)

    monkeypatch.setattr(analysis, "analyze_batch", flaky)
    analysis.analyze_reviews(ids)
    assert _analyzed(ids) == set(ids)


def test_one_bad_review_only_skips_itself(client, monkeypatch):
    _, ids = _store(client, auth_headers(client), "quan-a", 70)
    real = analysis.analyze_batch

    def strict(texts, ratings):
        if "Phở ngon 5" in texts:
            raise ValueError("câu này model không đọc được")
        return real(texts, ratings)

    monkeypatch.setattr(analysis, "analyze_batch", strict)
    analysis.analyze_reviews(ids)
    assert _analyzed(ids) == set(ids) - {ids[5]}


@pytest.mark.skipif(engine.dialect.name != "postgresql", reason="SQLite không kiểm tra khóa ngoại")
def test_store_deleted_meanwhile_does_not_stop_the_others(client, monkeypatch):
    headers = auth_headers(client)
    gone, _ = _store(client, headers, "quan-a", 40)
    _, kept = _store(client, headers, "quan-b", 40)
    real, calls = analysis.analyze_batch, []

    def deleting(texts, ratings):
        calls.append(1)
        if len(calls) == 1:
            assert client.delete(f"/stores/{gone}", headers=headers).status_code == 204
        return real(texts, ratings)

    monkeypatch.setattr(analysis, "analyze_batch", deleting)
    analysis.analyze_pending()
    assert _analyzed(kept) == set(kept)
