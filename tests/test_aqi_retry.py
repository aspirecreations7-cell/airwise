import httpx
import pytest
import respx

from app.services import aqi
from app.services.aqi import AirDataError, fetch_air_quality
from tests.test_aqi import AIR, PLACE


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(aqi, "RETRY_DELAY_SECONDS", 0.0)
    aqi.clear_cache()
    yield
    aqi.clear_cache()


@respx.mock
async def test_a_transient_error_is_retried():
    route = respx.get(aqi.AIR_URL).mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json=AIR)]
    )
    async with httpx.AsyncClient() as client:
        reading = await fetch_air_quality(client, PLACE)
    assert reading.us_aqi == 99
    assert route.call_count == 2


@respx.mock
async def test_gives_up_after_the_last_attempt():
    route = respx.get(aqi.AIR_URL).mock(return_value=httpx.Response(503))
    async with httpx.AsyncClient() as client:
        with pytest.raises(AirDataError):
            await fetch_air_quality(client, PLACE)
    assert route.call_count == aqi.RETRY_ATTEMPTS
