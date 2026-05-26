import asyncio
from datetime import datetime, timezone, timedelta

from playwright.async_api import async_playwright

from dufe_ginkgo_client import (
    BASE_URL,
    get_current_semester_info,
    get_courses,
    get_latest_rollcall_id,
    get_number_code,
    read_browser_auth,
    wait_for_browser_token,
)


async def login_and_get_cookie():
    print("❤ 正在打开浏览器喵 ❤，连接东北财经大学白果云登录系统喵❤")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()

        await page.goto(BASE_URL, wait_until="domcontentloaded")
        print("👉 请在浏览器中完成东北财经大学统一身份认证登录，登录成功后脚本会自动继续喵~❤")
        if not await wait_for_browser_token(page, timeout=120):
            print("⚠️ 登录等待超时：没有在白果云页面读取到 token")
            await browser.close()
            return None, None
        auth = await read_browser_auth(page)
        await browser.close()

        if not auth.get("token"):
            print("❌ 未能获取白果云 token。呜喵")
            return None, None

        student_no = auth.get("student_no")
        if student_no:
            print(f"✅ 找到主人学号了喵❤：{student_no}")
        return auth, student_no


def format_time(raw):
    try:
        dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        return dt.astimezone(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(raw)


async def main():
    print("=" * 50)
    print("   ❤ zako又要用的东北财经大学白果云签到码查询工具喵~ (无限连发版) ❤")
    print("=" * 50)

    auth, student_no = await login_and_get_cookie()
    if not auth:
        print("❌ 流程终止：未能拿到必要的白果云登录凭证。")
        return

    batch_no, term_name = get_current_semester_info(auth)
    courses = get_courses(auth, batch_no, term_name)
    if not courses:
        print("❌ 获取课程列表失败，请检查上面是否有报错信息。")
        return

    print("\n❤你的课程列表喵：")
    for i, course in enumerate(courses):
        name = course.get("display_name") or course.get("name") or "未知课程"
        cid = course.get("id")
        print(f"  {i + 1}. {name}  (ID: {cid})")

    while True:
        print("\n" + "-" * 40)
        user_input = input("👉 请输入课程编号喵❤ (直接按 Enter 回车键退出程序)：")
        if user_input.strip() == "":
            print("👋 拜拜喵~ 辛苦啦❤")
            break

        try:
            choice = int(user_input) - 1
            if choice < 0 or choice >= len(courses):
                print("❌ 编号无效，请看看上面的列表重新输入喵~")
                continue
        except ValueError:
            print("❌ 必须输入数字喵！")
            continue

        selected = courses[choice]
        course_id = selected.get("weekTimeId") or selected.get("id")
        course_name = selected.get("display_name") or selected.get("name")
        print(f"\n已选择：{course_name}")

        print("❤ 正在获取最新白果云签到记录...")
        sign_id, sign_time = get_latest_rollcall_id(course_id, auth, student_no)
        if not sign_id:
            print("❌ 这门课暂无签到记录喵哦！换一门试试吧~")
            continue

        time_str = format_time(sign_time)
        print(f"❤ 找到最新签到~：{time_str}（ID: {sign_id}）")
        number_code, status, _, refresh_after = get_number_code(sign_id, auth)

        print()
        print("=" * 40)
        if number_code:
            print(f"  白果云签到码是：【 {number_code} 】")
            status_map = {"1": "未参与", "2": "已参与", "3": "已结束", "active": "进行中", "finished": "已结束"}
            print(f"  状态：{status_map.get(str(status), status)}")
            print(f"  签到时间：{time_str}")
            if refresh_after:
                print(f"  参考刷新间隔：约 {refresh_after:.1f} 秒")
        else:
            print("  这次签到接口没有返回数字签到码喵~（可能是普通签到、扫码、定位，或平台未向学生端下发签到码）")
            print(f"  签到时间：{time_str}")
        print("=" * 40)


if __name__ == "__main__":
    asyncio.run(main())
