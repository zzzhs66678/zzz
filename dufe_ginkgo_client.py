import asyncio
import time
from datetime import datetime

import requests

BASE_URL = "https://ginkgostu.dufe.edu.cn"
BASE_DOMAIN = "ginkgostu.dufe.edu.cn"
COOKIE_DOMAIN = "dufe.edu.cn"

HEADERS_BASE = {
    "accept": "application/json, text/plain, */*",
    "accept-language": "zh-CN,zh;q=0.9",
    "origin": BASE_URL,
    "referer": f"{BASE_URL}/",
    "user-agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/147.0.0.0 Safari/537.36"
    ),
}


def build_auth(token, batch="", fingerprint="", student_no="", student_name=""):
    return {
        "token": token or "",
        "batch": batch or "",
        "fingerprint": fingerprint or "",
        "student_no": student_no or "",
        "student_name": student_name or "",
    }


async def read_browser_auth(page):
    last_error = None
    for _ in range(20):
        try:
            return await page.evaluate(
                """() => ({
                    token: localStorage.getItem("token") || "",
                    batch: localStorage.getItem("batch") || "",
                    fingerprint: localStorage.getItem("fingerprint") || "",
                    student_no: localStorage.getItem("STUDENTNO") || localStorage.getItem("user") || "",
                    student_name: localStorage.getItem("STUDENTNAME") || localStorage.getItem("studentName") || ""
                })"""
            )
        except Exception as e:
            last_error = e
            await asyncio.sleep(0.5)
    raise last_error


def read_browser_auth_sync(page):
    last_error = None
    for _ in range(20):
        try:
            return page.evaluate(
                """() => ({
                    token: localStorage.getItem("token") || "",
                    batch: localStorage.getItem("batch") || "",
                    fingerprint: localStorage.getItem("fingerprint") || "",
                    student_no: localStorage.getItem("STUDENTNO") || localStorage.getItem("user") || "",
                    student_name: localStorage.getItem("STUDENTNAME") || localStorage.getItem("studentName") || ""
                })"""
            )
        except Exception as e:
            last_error = e
            time.sleep(0.5)
    raise last_error


async def wait_for_browser_token(page, timeout=120, log=print):
    deadline = time.monotonic() + timeout
    last_url = ""
    while time.monotonic() < deadline:
        try:
            current_url = page.url
            if current_url != last_url:
                last_url = current_url
                if log:
                    log(f"🔎 当前登录页：{current_url}")
            if BASE_DOMAIN in current_url:
                token = await page.evaluate('() => localStorage.getItem("token") || ""')
                if token:
                    return True
        except Exception:
            pass
        await asyncio.sleep(0.5)
    return False


def wait_for_browser_token_sync(page, timeout=120, log=print):
    deadline = time.monotonic() + timeout
    last_url = ""
    while time.monotonic() < deadline:
        try:
            current_url = page.url
            if current_url != last_url:
                last_url = current_url
                if log:
                    log(f"🔎 当前登录页：{current_url}")
            if BASE_DOMAIN in current_url:
                token = page.evaluate('() => localStorage.getItem("token") || ""')
                if token:
                    return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def _headers(auth, content_type="application/x-www-form-urlencoded"):
    headers = {**HEADERS_BASE}
    if content_type:
        headers["content-type"] = content_type
    if isinstance(auth, dict):
        if auth.get("token"):
            headers["token"] = auth["token"]
        if auth.get("batch"):
            headers["batchNo"] = auth["batch"]
        if auth.get("fingerprint"):
            headers["fingerprint"] = auth["fingerprint"]
    elif auth:
        headers["cookie"] = str(auth)
    return headers


def _unwrap(resp):
    resp.raise_for_status()
    data = resp.json()
    if isinstance(data, dict) and "data" in data:
        return data["data"]
    return data


def _truthy(value):
    return value is True or str(value).lower() in {"1", "true", "yes"}


def _request_get(path, auth, **params):
    return _unwrap(
        requests.get(
            f"{BASE_URL}{path}",
            headers=_headers(auth, None),
            params={k: v for k, v in params.items() if v is not None},
            timeout=15,
        )
    )


def _request_post(path, auth, data=None, json=None):
    content_type = "application/json;charset=UTF-8" if json is not None else "application/x-www-form-urlencoded"
    return _unwrap(
        requests.post(
            f"{BASE_URL}{path}",
            headers=_headers(auth, content_type),
            data=data,
            json=json,
            timeout=15,
        )
    )


def _walk_values(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk_values(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_values(child)


def _first_value(data, keys):
    key_set = {k.lower() for k in keys}
    for item in _walk_values(data):
        for key, value in item.items():
            if key.lower() in key_set and value not in (None, ""):
                return value
    return None


def _extract_refresh_after(data):
    value = _first_value(
        data,
        {
            "refreshInterval",
            "refresh_interval",
            "interval",
            "period",
            "expireSeconds",
            "expire_seconds",
            "expiresIn",
            "expires_in",
            "validSeconds",
            "valid_seconds",
            "codeTime",
            "code_time",
            "countdown",
            "leftSeconds",
            "left_seconds",
        },
    )
    try:
        seconds = float(value)
        if seconds > 1000:
            seconds = seconds / 1000
        return max(1.0, min(seconds, 30.0))
    except (TypeError, ValueError):
        return None


def _extract_code(data):
    return _first_value(
        data,
        {
            "number_code",
            "numberCode",
            "signCode",
            "signinCode",
            "signInCode",
            "dynamicCode",
            "verifyCode",
        },
    )


def _extract_signin_ids(data):
    ids = []
    for item in _walk_values(data):
        if not isinstance(item, dict):
            continue
        sign_id = item.get("signInId") or item.get("signinId")
        if sign_id is None and any("sign" in str(k).lower() for k in item):
            sign_id = item.get("id")
        if sign_id and sign_id not in ids:
            ids.append(sign_id)
    return ids


def get_current_semester_info(auth, log=print):
    try:
        terms = _request_get("/student/term/getTermList", auth)
        if not isinstance(terms, list):
            raise ValueError("term list is not a list")
        current = next((t for t in terms if _truthy(t.get("isCurrentTerm"))), None) or (terms[-1] if terms else {})
        batch = current.get("batchNo") or current.get("id") or ""
        if isinstance(auth, dict) and batch:
            auth["batch"] = str(batch)
        return str(batch), current.get("termName") or current.get("name") or ""
    except Exception as e:
        log(f"⚠️ 动态获取学期失败：{e}")
        return (auth.get("batch", "") if isinstance(auth, dict) else ""), ""


def _flatten_schedule_courses(data):
    courses = []
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict) and isinstance(item.get("dayList"), list):
                for day in item["dayList"]:
                    for course in day.get("courseList") or []:
                        merged = {**course}
                        if day.get("date"):
                            merged["date"] = day["date"]
                        courses.append(merged)
            elif isinstance(item, dict) and isinstance(item.get("courseList"), list):
                for course in item["courseList"]:
                    courses.append({**course})
            elif isinstance(item, dict):
                courses.append(item)
    return courses


def _normalize_course(course):
    week_time_id = course.get("weekTimeId") or course.get("weektimeId") or course.get("id")
    course_no = course.get("courseNo") or course.get("courseId") or ""
    course_seq = course.get("courseSeq") or ""
    name = (
        course.get("courseName")
        or course.get("display_name")
        or course.get("name")
        or course.get("title")
        or "未知课程"
    )
    normalized = {**course}
    normalized["id"] = str(week_time_id or f"{course_no}:{course_seq}")
    normalized["weekTimeId"] = str(week_time_id or "")
    normalized["name"] = name
    normalized["display_name"] = name
    return normalized


def get_courses(auth, batch_no="", _term_name="", log=print):
    log("❤ 正在获取白果云课程列表喵~❤...")
    courses = []
    try:
        current = _request_get("/student/currentDate", auth)
        week_no = current.get("theWeek") if isinstance(current, dict) else None
        if week_no:
            courses.extend(_flatten_schedule_courses(_request_get("/student/queryCourseList", auth, weekNo=week_no)))
    except Exception as e:
        log(f"⚠️ 按周课表获取失败：{e}")

    for path in ("/student/queryNoWeekTimeCourseList", "/student/queryNetCourseList"):
        try:
            data = _request_get(path, auth, batchNo=batch_no or (auth.get("batch", "") if isinstance(auth, dict) else ""))
            courses.extend(data if isinstance(data, list) else [])
        except Exception:
            pass

    seen = set()
    unique = []
    for raw in courses:
        if not isinstance(raw, dict):
            continue
        course = _normalize_course(raw)
        key = course.get("weekTimeId") or course.get("id")
        if key and key not in seen:
            seen.add(key)
            unique.append(course)
    return unique


def _course_value(course, key, default=""):
    if isinstance(course, dict):
        return course.get(key, default)
    return default


def get_latest_rollcall_id(course_id, auth, _student_id=None):
    course = course_id if isinstance(course_id, dict) else {}
    week_time_id = _course_value(course, "weekTimeId") or (course_id if not isinstance(course_id, dict) else None)
    if not week_time_id:
        return None, None
    data = _request_post("/student/signIn/getStuSignInList", auth, data={"weekTimeId": week_time_id})
    signins = data if isinstance(data, list) else []

    if not signins and isinstance(course, dict):
        try:
            activity = _request_post(
                "/student/getActivityByWeekTimeId",
                auth,
                data={
                    "weekTimeId": week_time_id,
                    "courseNo": course.get("courseNo", ""),
                    "courseSeq": course.get("courseSeq", ""),
                    "courseId": course.get("courseId", ""),
                },
            )
            for sign_id in _extract_signin_ids(activity):
                signins.append({"id": sign_id, "startTime": activity.get("startTime") if isinstance(activity, dict) else ""})
        except Exception:
            pass

    if not signins:
        return None, None

    def sort_key(item):
        raw = item.get("startTime") or item.get("createTime") or item.get("endTime") or ""
        try:
            return datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        except Exception:
            return datetime.min

    latest = sorted(signins, key=sort_key)[-1]
    sign_id = latest.get("id") or latest.get("signInId")
    sign_time = latest.get("startTime") or latest.get("createTime") or latest.get("endTime")
    return sign_id, sign_time


def get_number_code(signin_id, auth):
    detail = {}
    online = {}
    try:
        detail = _request_post("/student/signIn/getSignInInfo", auth, data={"signInId": signin_id})
    except Exception:
        detail = {}
    try:
        online = _request_post("/student/signIn/getOnlineSignInInfo", auth, data={"signInId": signin_id})
    except Exception:
        online = {}

    merged = {"detail": detail, "online": online}
    code = _extract_code(online) or _extract_code(detail)
    status = _first_value(merged, {"signStatus", "status", "state"})
    end_time = _first_value(merged, {"endTime", "end_time"})
    refresh_after = _extract_refresh_after(merged)
    return code, status, end_time, refresh_after
