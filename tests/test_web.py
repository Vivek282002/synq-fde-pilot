"""Optional homepage checks: do not connect to PostgreSQL."""
from secrets import token_urlsafe
from fastapi.testclient import TestClient
from app.config import IDENTITIES, Settings
from app.main import create_app


def test_homepage_and_assets():
    tokens = {name: token_urlsafe(32) for name in IDENTITIES}
    settings = Settings("postgresql://unused-for-web-test", tokens)
    with TestClient(create_app(settings)) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert "How to use" in page.text
        assert "Payment terms lookup" in page.text
        assert "Feed playground" in page.text
        assert "script-src 'self'" in page.headers["Content-Security-Policy"]
        js = client.get("/pilot-assets/pilot.js")
        assert js.status_code == 200
        assert client.get("/pilot-assets/pilot.css").status_code == 200
        assert all(token not in page.text and token not in js.text for token in tokens.values())


def test_swagger_bearer_and_missing_credentials():
    settings = Settings("postgresql://unused-for-web-test",
                        {name: token_urlsafe(32) for name in IDENTITIES})
    with TestClient(create_app(settings)) as client:
        spec = client.get("/openapi.json").json()
        assert spec["components"]["securitySchemes"]["HTTPBearer"]["scheme"] == "bearer"
        for path in ("/answers", "/events"):
            assert spec["paths"][path]["post"]["security"] == [{"HTTPBearer": []}]
        question = {"supplier": "Kite Bearings", "question": "What are the payment terms?"}
        assert client.post("/answers", json=question).status_code == 401
        denied = client.post("/answers", json=question,
                             headers={"Authorization": "Bearer " + settings.tokens["alder_feed"]})
        assert denied.status_code == 403
