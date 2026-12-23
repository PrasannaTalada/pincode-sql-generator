
import asyncio

import httpx

from app.services.pincode_service import get_pincode_details


def test_get_pincode_details(monkeypatch):
    monkeypatch.setattr("config.POSTAL_API_REQUEST_DELAY_SECONDS", 0)

    async def handler(request):
        assert request.url.path.endswith("/500001")
        return httpx.Response(
            200,
            json=[{
                "Status": "Success",
                "PostOffice": [
                    {
                        "Name": "Hyderabad",
                        "Pincode": "500001",
                        "State": "Telangana",
                        "District": "Hyderabad"
                    },
                    {
                        "Name": "Moazzampura",
                        "Pincode": "500001",
                        "State": "Telangana",
                        "District": "Hyderabad"
                    }
                ]
            }],
        )

    async def run_test():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            return await get_pincode_details("500001", client=client)

    result = asyncio.run(run_test())

    assert len(result) == 2
    assert result[0]["pincode"] == "500001"
    assert result[0]["name"] == "Hyderabad"
    assert result[1]["name"] == "Moazzampura"
