from app.config import Settings
from scripts.deployment_check import verify

def test_unique_deployment_marker(api, db_url):
    client, tokens = api
    verify(client, Settings(db_url, tokens), allow_local=True)
