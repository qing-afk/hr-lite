import requests


def test_health(base_url):
    resp = requests.get(f"{base_url}/health", timeout=5)
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_login_success(base_url):
    resp = requests.post(
        f"{base_url}/api/auth/login",
        json={"username": "hr", "password": "hr123"},
        timeout=5,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["role"] == "hr"
    assert data["token"].startswith("token-")


def test_login_wrong_password(base_url):
    resp = requests.post(
        f"{base_url}/api/auth/login",
        json={"username": "hr", "password": "wrong"},
        timeout=5,
    )
    assert resp.status_code == 401
    assert "用户名或密码错误" in resp.json()["detail"]


def test_jobs_without_token_401(base_url):
    resp = requests.get(f"{base_url}/api/jobs", timeout=5)
    assert resp.status_code == 401


def test_jobs_with_invalid_token_401(base_url):
    resp = requests.get(
        f"{base_url}/api/jobs",
        headers={"Authorization": "Bearer fake-token"},
        timeout=5,
    )
    assert resp.status_code == 401


def test_interviewer_create_job_403(base_url, interviewer_headers):
    resp = requests.post(
        f"{base_url}/api/jobs",
        headers=interviewer_headers,
        json={"title": "越权岗位", "required_skills": "Python", "min_years": 0},
        timeout=5,
    )
    assert resp.status_code == 403
    assert "无权限" in resp.json()["detail"]


def test_interviewer_audit_logs_403(base_url, interviewer_headers):
    resp = requests.get(
        f"{base_url}/api/audit-logs",
        headers=interviewer_headers,
        timeout=5,
    )
    assert resp.status_code == 403


def test_hr_audit_logs_200(base_url, hr_headers):
    resp = requests.get(
        f"{base_url}/api/audit-logs",
        headers=hr_headers,
        timeout=5,
    )
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)