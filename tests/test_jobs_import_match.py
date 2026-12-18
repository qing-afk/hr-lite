import random
import requests


def _random_phone(prefix="139"):
    return prefix + "".join(str(random.randint(0, 9)) for _ in range(8))


def test_create_job_empty_title_400(base_url, hr_headers):
    resp = requests.post(
        f"{base_url}/api/jobs",
        headers=hr_headers,
        json={"title": "   ", "required_skills": "Python", "min_years": 0},
        timeout=5,
    )
    assert resp.status_code == 400


def test_import_csv_and_reconcile(base_url, hr_headers):
    phone_ok_1 = _random_phone("139")
    phone_ok_2 = _random_phone("138")
    phone_dup = phone_ok_1
    phone_bad = "12345"

    csv_content = f"""name,phone,email,skills,years
测试甲,{phone_ok_1},a@example.com,"Python,SQL",2
测试乙,{phone_ok_2},b@example.com,"Java,Linux",3
,{_random_phone("137")},empty@example.com,"Python",1
测试丁,{phone_dup},dup@example.com,"Python",1
测试戊,{phone_bad},bad@example.com,"C++",2
"""

    resp = requests.post(
        f"{base_url}/api/candidates/import",
        headers=hr_headers,
        files={"file": ("auto_test.csv", csv_content.encode("utf-8"), "text/csv")},
        timeout=10,
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["total_rows"] == 5
    assert data["success_rows"] == 2
    assert data["failed_rows"] == 3
    assert data["reconciled"] is True
    assert data["total_rows"] == data["success_rows"] + data["failed_rows"]

    reasons = "；".join(e["reason"] for e in data["errors"])
    assert "姓名不能为空" in reasons
    assert "手机号已存在" in reasons
    assert "手机号格式不正确" in reasons

    # 再核对一次总台账：列表数量应 >= 成功导入的 2 条
    list_resp = requests.get(
        f"{base_url}/api/candidates",
        headers=hr_headers,
        timeout=5,
    )
    assert list_resp.status_code == 200
    phones = {row["phone"] for row in list_resp.json()}
    assert phone_ok_1 in phones
    assert phone_ok_2 in phones
    assert phone_bad not in phones


def test_import_bad_header_400(base_url, hr_headers):
    csv_content = "name,phone\n张三,13900000000\n"
    resp = requests.post(
        f"{base_url}/api/candidates/import",
        headers=hr_headers,
        files={"file": ("bad.csv", csv_content.encode("utf-8"), "text/csv")},
        timeout=5,
    )
    assert resp.status_code == 400


def test_interviewer_import_403(base_url, interviewer_headers):
    csv_content = "name,phone,email,skills,years\nA,13912345678,a@example.com,Python,1\n"
    resp = requests.post(
        f"{base_url}/api/candidates/import",
        headers=interviewer_headers,
        files={"file": ("x.csv", csv_content.encode("utf-8"), "text/csv")},
        timeout=5,
    )
    assert resp.status_code == 403


def test_stats_reconciled(base_url, hr_headers):
    resp = requests.get(
        f"{base_url}/api/stats/summary",
        headers=hr_headers,
        timeout=5,
    )
    assert resp.status_code == 200
    data = resp.json()
    batch = data["import_batches"]
    assert batch["reconciled"] is True
    assert batch["total_rows"] == batch["success_rows"] + batch["failed_rows"]


def test_match_404(base_url, hr_headers):
    resp = requests.post(
        f"{base_url}/api/matches/999999/999999",
        headers=hr_headers,
        timeout=5,
    )
    assert resp.status_code == 404


def test_match_flow_and_score(base_url, hr_headers):
    # 1. 创建岗位
    job_resp = requests.post(
        f"{base_url}/api/jobs",
        headers=hr_headers,
        json={
            "title": "自动化测试岗位",
            "required_skills": "Python,SQL,测试",
            "min_years": 0,
        },
        timeout=5,
    )
    assert job_resp.status_code == 200
    job_id = job_resp.json()["id"]

    # 2. 导入一个候选人
    phone = _random_phone("136")
    csv_content = f"""name,phone,email,skills,years
匹配候选人,{phone},match@example.com,"Python,SQL",2
"""
    import_resp = requests.post(
        f"{base_url}/api/candidates/import",
        headers=hr_headers,
        files={"file": ("match.csv", csv_content.encode("utf-8"), "text/csv")},
        timeout=5,
    )
    assert import_resp.status_code == 200
    assert import_resp.json()["success_rows"] == 1

    cand_resp = requests.get(
        f"{base_url}/api/candidates",
        headers=hr_headers,
        timeout=5,
    )
    candidate = next(c for c in cand_resp.json() if c["phone"] == phone)
    candidate_id = candidate["id"]

    # 3. 执行匹配
    match_resp = requests.post(
        f"{base_url}/api/matches/{job_id}/{candidate_id}",
        headers=hr_headers,
        timeout=5,
    )
    assert match_resp.status_code == 200
    result = match_resp.json()

    # 技能命中 2/3 -> int(46.66)=46，年限满 30，总分 76 中匹配
    assert result["score"] == 76
    assert result["level"] == "中匹配"
    assert "python" in result["reason"].lower()

    # 4. 重复匹配应覆盖更新，不新增脏数据
    again = requests.post(
        f"{base_url}/api/matches/{job_id}/{candidate_id}",
        headers=hr_headers,
        timeout=5,
    )
    assert again.status_code == 200
    assert again.json()["score"] == 76

    list_matches = requests.get(
        f"{base_url}/api/matches",
        headers=hr_headers,
        timeout=5,
    ).json()
    same_pairs = [
        m for m in list_matches
        if m["job_id"] == job_id and m["candidate_id"] == candidate_id
    ]
    assert len(same_pairs) == 1


def test_interviewer_match_403(base_url, interviewer_headers):
    resp = requests.post(
        f"{base_url}/api/matches/1/1",
        headers=interviewer_headers,
        timeout=5,
    )
    assert resp.status_code == 403