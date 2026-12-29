from io import BytesIO
from unittest.mock import patch
import pytest

from services.market_data import fetch_aytemiz_diesel, fetch_tcmb_eur


@pytest.mark.parametrize("fetcher, payload, expected", [
    (fetch_tcmb_eur, '<r><Currency CurrencyCode="EUR"><ForexSelling>NaN</ForexSelling></Currency></r>', (55.50, False)),
    (fetch_aytemiz_diesel, '<tr><td>Ortaca<td>75,00<tr><td>Ula<td>78,00', (81.81, False)),
    (fetch_aytemiz_diesel, '<thead><tr><th>İl<th>Motorin (Aytemiz Dizel) (TL/lt)<th>Benzin<tbody><tr><td>Ortaca<td>102,01<td>79,00<tr>', (102.01, True)),
])
def test_market_schema(fetcher, payload, expected):
  fetcher.clear()
  try:
    with patch("urllib.request.urlopen", return_value=BytesIO(payload.encode())):
      assert fetcher() == expected
  finally:
    fetcher.clear()
