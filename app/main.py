import csv
import io
import json
import re
import os
from fastapi.responses import FileResponse

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel

from app.database import get_conn, init_db

app = FastAPI(title="HR-Lite 智能招聘与数据核对平台")
security = HTTPBearer(auto_error=False)

TOKENS = {}


class LoginReq(BaseModel):
    username: str
    password: str


class JobCreate(BaseModel):
    title: str
    required_skills: str
    min_years: int = 0


@app.on_event("startup")
def startup():
    init_db()


def log_action(conn, user, action, detail=""):
    conn.execute(
        "INSERT INTO audit_logs (username, role, action, detail) VALUES (?, ?, ?, ?)",
        (user["username"], user["role"], action, detail),
    )

@app.get("/")
def home():
    return FileResponse("static/index.html")

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/auth/login")
def login(req: LoginReq):
    conn = get_conn()
    user = conn.execute(
        "SELECT * FROM users WHERE username = ? AND password = ?",
        (req.username, req.password),
    ).fetchone()

    if not user:
        conn.close()
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    token = f"token-{user['id']}-{user['role']}"
    TOKENS[token] = {"username": user["username"], "role": user["role"]}

    log_action(conn, TOKENS[token], "LOGIN", f"用户 {user['username']} 登录")
    conn.commit()
    conn.close()

    return {"token": token, "role": user["role"]}


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
):
    if credentials is None:
        raise HTTPException(status_code=401, detail="未登录或缺少 token")

    token = credentials.credentials
    user = TOKENS.get(token)
    if not user:
        raise HTTPException(status_code=401, detail="token 无效")
    return user


@app.get("/api/jobs")
def list_jobs(user: dict = Depends(get_current_user)):
    conn = get_conn()
    rows = conn.execute("SELECT * FROM jobs ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(row) for row in rows]


@app.post("/api/jobs")
def create_job(req: JobCreate, user: dict = Depends(get_current_user)):
    if user["role"] not in ("hr", "admin"):
        raise HTTPException(status_code=403, detail="无权限创建岗位")

    if not req.title.strip():
        raise HTTPException(status_code=400, detail="岗位名称不能为空")

    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO jobs (title, required_skills, min_years) VALUES (?, ?, ?)",
        (req.title, req.required_skills, req.min_years),
    )
    log_action(conn, user, "CREATE_JOB", f"创建岗位：{req.title}")
    conn.commit()
    job_id = cur.lastrowid
    conn.close()

    return {"id": job_id, "message": "创建成功"}


def validate_candidate_row(row: dict):
    errors = []

    name = (row.get("name") or "").strip()
    phone = (row.get("phone") or "").strip()
    email = (row.get("email") or "").strip()
    skills = (row.get("skills") or "").strip()
    years_raw = (row.get("years") or "").strip()

    if not name:
        errors.append("姓名不能为空")

    if not re.fullmatch(r"1\d{10}", phone):
        errors.append("手机号格式不正确")

    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        errors.append("邮箱格式不正确")

    if not skills:
        errors.append("技能不能为空")

    years = None
    try:
        years = int(years_raw)
        if years < 0:
            errors.append("工作年限不能为负数")
    except ValueError:
        errors.append("工作年限必须为整数")

    return {
        "name": name,
        "phone": phone,
        "email": email,
        "skills": skills,
        "years": years if years is not None else 0,
        "errors": errors,
    }


@app.post("/api/candidates/import")
async def import_candidates(
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
):
    if user["role"] not in ("hr", "admin"):
        raise HTTPException(status_code=403, detail="无权限导入候选人")

    content = await file.read()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="CSV 文件必须为 UTF-8 编码")

    reader = csv.DictReader(io.StringIO(text))
    required_fields = {"name", "phone", "email", "skills", "years"}
    if not reader.fieldnames or not required_fields.issubset(set(reader.fieldnames)):
        raise HTTPException(
            status_code=400,
            detail="CSV 表头必须包含 name,phone,email,skills,years",
        )

    conn = get_conn()
    total_rows = 0
    success_rows = 0
    failed_rows = 0
    error_details = []

    for row_no, row in enumerate(reader, start=2):
        total_rows += 1
        result = validate_candidate_row(row)

        if result["errors"]:
            failed_rows += 1
            error_details.append(
                {
                    "row": row_no,
                    "name": result["name"],
                    "phone": result["phone"],
                    "reason": "；".join(result["errors"]),
                }
            )
            continue

        exists = conn.execute(
            "SELECT id FROM candidates WHERE phone = ?",
            (result["phone"],),
        ).fetchone()

        if exists:
            failed_rows += 1
            error_details.append(
                {
                    "row": row_no,
                    "name": result["name"],
                    "phone": result["phone"],
                    "reason": "手机号已存在",
                }
            )
            continue

        conn.execute(
            "INSERT INTO candidates (name, phone, email, skills, years) VALUES (?, ?, ?, ?, ?)",
            (
                result["name"],
                result["phone"],
                result["email"],
                result["skills"],
                result["years"],
            ),
        )
        success_rows += 1

    # 数据对账断言：总行数 = 成功行数 + 失败行数
    assert total_rows == success_rows + failed_rows

    conn.execute(
        """
        INSERT INTO import_batches
        (filename, total_rows, success_rows, failed_rows, errors, created_by)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            file.filename,
            total_rows,
            success_rows,
            failed_rows,
            json.dumps(error_details, ensure_ascii=False),
            user["username"],
        ),
    )

    log_action(
        conn,
        user,
        "IMPORT_CANDIDATES",
        f"{file.filename} 总行数={total_rows}, 成功={success_rows}, 失败={failed_rows}",
    )
    conn.commit()
    conn.close()

    return {
        "filename": file.filename,
        "total_rows": total_rows,
        "success_rows": success_rows,
        "failed_rows": failed_rows,
        "reconciled": total_rows == success_rows + failed_rows,
        "errors": error_details,
    }


@app.get("/api/candidates")
def list_candidates(
    status: str | None = None,
    skill: str | None = None,
    user: dict = Depends(get_current_user),
):
    conn = get_conn()
    sql = "SELECT * FROM candidates WHERE 1=1"
    params = []

    if status:
        sql += " AND status = ?"
        params.append(status)

    if skill:
        sql += " AND skills LIKE ?"
        params.append(f"%{skill}%")

    sql += " ORDER BY id DESC"
    rows = conn.execute(sql, params).fetchall()
    conn.close()

    return [dict(row) for row in rows]


@app.get("/api/stats/summary")
def stats_summary(user: dict = Depends(get_current_user)):
    conn = get_conn()

    total_candidates = conn.execute(
        "SELECT COUNT(*) FROM candidates"
    ).fetchone()[0]

    by_status = [
        dict(row)
        for row in conn.execute(
            "SELECT status, COUNT(*) AS count FROM candidates GROUP BY status"
        ).fetchall()
    ]

    import_total = conn.execute(
        "SELECT COALESCE(SUM(total_rows), 0) FROM import_batches"
    ).fetchone()[0]
    import_success = conn.execute(
        "SELECT COALESCE(SUM(success_rows), 0) FROM import_batches"
    ).fetchone()[0]
    import_failed = conn.execute(
        "SELECT COALESCE(SUM(failed_rows), 0) FROM import_batches"
    ).fetchone()[0]

    conn.close()

    return {
        "total_candidates": total_candidates,
        "by_status": by_status,
        "import_batches": {
            "total_rows": import_total,
            "success_rows": import_success,
            "failed_rows": import_failed,
            "reconciled": import_total == import_success + import_failed,
        },
    }


@app.get("/api/audit-logs")
def list_audit_logs(user: dict = Depends(get_current_user)):
    if user["role"] not in ("admin", "hr"):
        raise HTTPException(status_code=403, detail="无权限查看审计日志")

    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM audit_logs ORDER BY id DESC LIMIT 100"
    ).fetchall()
    conn.close()

    return [dict(row) for row in rows]

def parse_skills(text: str):
    return {
        s.strip().lower()
        for s in re.split(r"[,，;；\s]+", text or "")
        if s.strip()
    }


def calculate_match(job, candidate):
    job_skills = parse_skills(job["required_skills"])
    cand_skills = parse_skills(candidate["skills"])
    min_years = job["min_years"] or 0
    cand_years = candidate["years"] or 0

    if not job_skills:
        skill_score = 0
        matched_skills = []
        missing_skills = []
    else:
        matched_skills = sorted(job_skills & cand_skills)
        missing_skills = sorted(job_skills - cand_skills)
        skill_score = int(len(matched_skills) / len(job_skills) * 70)

    if min_years <= 0:
        year_score = 30
    elif cand_years >= min_years:
        year_score = 30
    else:
        year_score = max(0, int(cand_years / min_years * 30))

    total_score = min(100, skill_score + year_score)

    if total_score >= 80:
        level = "高匹配"
    elif total_score >= 50:
        level = "中匹配"
    else:
        level = "低匹配"

    reason = (
        f"匹配技能：{', '.join(matched_skills) or '无'}；"
        f"缺失技能：{', '.join(missing_skills) or '无'}；"
        f"候选人年限 {cand_years} 年，岗位要求 {min_years} 年。"
    )

    # 可选：如果配置了外部 LLM API，可在此处扩展生成评语；
    # 未配置时使用上述规则兜底，保证离线可运行。
    if os.getenv("USE_LLM_REASON") == "1":
        reason = "[规则兜底] " + reason

    return total_score, level, reason


@app.post("/api/matches/{job_id}/{candidate_id}")
def create_match(job_id: int, candidate_id: int, user: dict = Depends(get_current_user)):
    if user["role"] not in ("hr", "admin"):
        raise HTTPException(status_code=403, detail="无权限执行匹配")

    conn = get_conn()
    job = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if not job:
        conn.close()
        raise HTTPException(status_code=404, detail="岗位不存在")

    candidate = conn.execute(
        "SELECT * FROM candidates WHERE id = ?", (candidate_id,)
    ).fetchone()
    if not candidate:
        conn.close()
        raise HTTPException(status_code=404, detail="候选人不存在")

    score, level, reason = calculate_match(job, candidate)

    conn.execute(
        """
        INSERT INTO matches (job_id, candidate_id, score, level, reason, created_by)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(job_id, candidate_id)
        DO UPDATE SET score = excluded.score, level = excluded.level,
                      reason = excluded.reason, created_by = excluded.created_by
        """,
        (job_id, candidate_id, score, level, reason, user["username"]),
    )
    log_action(
        conn,
        user,
        "CREATE_MATCH",
        f"岗位 {job_id} 候选人 {candidate_id} 得分 {score} ({level})",
    )
    conn.commit()
    conn.close()

    return {
        "job_id": job_id,
        "candidate_id": candidate_id,
        "score": score,
        "level": level,
        "reason": reason,
    }


@app.get("/api/matches")
def list_matches(user: dict = Depends(get_current_user)):
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT m.*, j.title AS job_title, c.name AS candidate_name
        FROM matches m
        LEFT JOIN jobs j ON m.job_id = j.id
        LEFT JOIN candidates c ON m.candidate_id = c.id
        ORDER BY m.score DESC, m.id DESC
        """
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]