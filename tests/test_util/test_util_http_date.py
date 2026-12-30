"""Test sphinx.util.http_date."""

from __future__ import annotations

import sys
import time

import pytest

from sphinx.util.http_date import epoch_to_rfc1123, rfc1123_to_epoch


@pytest.mark.parametrize(
    'epoch',
    [
        1768435200.0,  # 2026-01-15 00:00:00 UTC (winter)
        1784073600.0,  # 2026-07-15 00:00:00 UTC (summer)
    ],
)
@pytest.mark.parametrize('tz', ['UTC', 'America/New_York', 'Europe/Paris'])
def test_rfc1123_roundtrip_across_dst(
    monkeypatch: pytest.MonkeyPatch, epoch: float, tz: str
) -> None:
    if sys.platform == 'win32':
        pytest.skip('time.tzset is unavailable on Windows')
    with monkeypatch.context() as m:
        m.setenv('TZ', tz)
        time.tzset()
        header = epoch_to_rfc1123(epoch)
        assert rfc1123_to_epoch(header) == epoch
    time.tzset()


@pytest.mark.parametrize(
    'bad_header',
    [
        'not a date',
        'Thu, 15 Jan 2026 00:00:00 UTC',
        'Thu, 15 Jan 2026 00:00:00 +0100',
    ],
)
def test_rfc1123_to_epoch_rejects_invalid(bad_header: str) -> None:
    with pytest.raises(ValueError):
        rfc1123_to_epoch(bad_header)
