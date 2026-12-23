
from app.services.pincode_service import get_pincode_details


def test_get_pincode_details(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return [{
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
            }]

    def fake_get(url, **kwargs):
        assert url.endswith("/500001")
        return FakeResponse()

    monkeypatch.setattr(
        "app.services.pincode_service.requests.get",
        fake_get
    )

    result = get_pincode_details("500001")

    assert len(result) == 2
    assert result[0]["pincode"] == "500001"
    assert result[0]["name"] == "Hyderabad"
    assert result[1]["name"] == "Moazzampura"
