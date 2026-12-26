"""Trang Cửa hàng hứa báo cáo gửi 8:00 sáng thứ Hai: bật giữa tuần không được nhận ngay."""

from datetime import datetime, timedelta

import pytest
from conftest import auth_headers

from app.routers import stores
from app.services import weekly_report
from app.timeutil import VN

MONDAY = datetime(2026, 11, 2, tzinfo=VN)


@pytest.fixture
def enable_at(client, monkeypatch, tmp_path):
    monkeypatch.setattr(weekly_report, "OUTBOX", tmp_path)
    headers = auth_headers(client)
    store = client.post("/stores", headers=headers, json={"name": "Quán", "slug": "quan-a"}).json()["id"]

    def run(now, enabled=True):
        monkeypatch.setattr(stores, "datetime", type("Clock", (datetime,), {"now": classmethod(lambda cls, tz=None: now)}))
        res = client.put(f"/stores/{store}/report-settings", headers=headers, json={"report_email": "a@b.vn", "weekly_report": enabled})
        assert res.status_code == 200

    return run


def test_enabled_midweek_waits_for_monday(enable_at):
    wednesday = MONDAY + timedelta(days=2, hours=15)
    enable_at(wednesday)
    assert weekly_report.send_due(wednesday + timedelta(hours=1)) == 0
    assert weekly_report.send_due(MONDAY + timedelta(days=7, hours=9)) == 1


def test_enabled_early_monday_is_sent_that_morning(enable_at):
    enable_at(MONDAY + timedelta(hours=7))
    assert weekly_report.send_due(MONDAY + timedelta(hours=8, minutes=30)) == 1


def test_saving_again_does_not_cancel_a_late_report(enable_at):
    """Máy chủ tắt sáng thứ Hai thì báo cáo vẫn gửi bù, kể cả khi chủ quán bấm Lưu lại trong lúc đó."""
    enable_at(MONDAY - timedelta(days=3))
    enable_at(MONDAY + timedelta(hours=10))
    assert weekly_report.send_due(MONDAY + timedelta(hours=11)) == 1
