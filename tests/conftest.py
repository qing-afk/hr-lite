import pytest
import requests

BASE_URL = "http://127.0.0.1:8000"


def _login(username, password):
    resp = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={"username": username, "password": password},
        timeout=5,
    )
    assert resp.status_code == 200, f"登录失败: {resp.text}"
    token = resp.json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def base_url():
    return BASE_URL


@pytest.fixture(scope="session")
def hr_headers():
    return _login("hr", "hr123")


@pytest.fixture(scope="session")
def admin_headers():
    return _login("admin", "admin123")


@pytest.fixture(scope="session")
def interviewer_headers():
    return _login("interviewer", "it123")