from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest

from assistant.core.provenance import Provenance, SourceRef, format_provenance

HN = ZoneInfo("Asia/Ho_Chi_Minh")


def test_format_uses_local_time_and_includes_source():
    moveek = SourceRef(key="moveek", name="Moveek", url="https://moveek.com")
    fetched = datetime(2026, 12, 8, 13, 5, tzinfo=UTC)  # = 20:05 giờ Hà Nội
    text = format_provenance([Provenance(moveek, fetched)], HN)
    assert "Moveek" in text
    assert "<https://moveek.com>" in text
    assert "20:05, 08/12/2026 (GMT+7)" in text


def test_multiple_sources_and_note():
    a = Provenance(SourceRef("a", "Nguồn A"), datetime(2026, 1, 1, tzinfo=HN), note="cache 5 phút")
    b = Provenance(SourceRef("b", "Nguồn B"), datetime(2026, 1, 1, tzinfo=HN))
    text = format_provenance([a, b], HN)
    assert text.count("•") == 2
    assert "cache 5 phút" in text


def test_empty_sources_rejected():
    with pytest.raises(ValueError):
        format_provenance([], HN)


def test_naive_datetime_rejected():
    with pytest.raises(ValueError):
        Provenance(SourceRef("a", "A"), datetime(2026, 1, 1))
