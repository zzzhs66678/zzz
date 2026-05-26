from playwright.sync_api import sync_playwright

from dufe_ginkgo_client import (
    BASE_URL,
    get_courses,
    get_current_semester_info,
    get_latest_rollcall_id,
    get_number_code,
    read_browser_auth_sync,
    wait_for_browser_token_sync,
)

USE_COOKIE = True
UPDATE_COOKIE = False


def extract_rollcall_info():
    global USE_COOKIE

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)

        if USE_COOKIE:
            try:
                context = browser.new_context(storage_state="state.json")
            except Exception:
                print("❌ 找不到Cookie文件，请重新登录")
                context = browser.new_context()
                USE_COOKIE = False
        else:
            context = browser.new_context()

        page = context.new_page()
        page.goto(BASE_URL, wait_until="domcontentloaded")

        if not USE_COOKIE:
            print("👉 请在浏览器中完成东北财经大学统一身份认证登录")

        if not wait_for_browser_token_sync(page, timeout=120):
            print("❌ 登录失败或未获取到 token")
            browser.close()
            return

        if UPDATE_COOKIE:
            try:
                context.storage_state(path="state.json")
                print("✅ Cookie已更新到state.json")
            except Exception as e:
                print(f"⚠️ Cookie保存失败: {e}")

        auth = read_browser_auth_sync(page)
        batch_no, term_name = get_current_semester_info(auth)
        courses = get_courses(auth, batch_no, term_name)

        if not courses:
            print("❌ 未找到课程")
            browser.close()
            return

        print("\n📚 课程列表：")
        for i, course in enumerate(courses):
            name = course.get("display_name") or course.get("name") or "未知课程"
            print(f"{i + 1}. {name}")

        choice = input("\n选择课程编号: ")
        idx = int(choice) - 1
        selected = courses[idx]
        course_id = selected.get("weekTimeId") or selected.get("id")

        print("⏳ 获取最新签到...")
        sign_id, sign_time = get_latest_rollcall_id(course_id, auth, auth.get("student_no"))
        if not sign_id:
            print("❌ 未获取到签到记录")
            browser.close()
            return

        number_code, status, end_time, refresh_after = get_number_code(sign_id, auth)

        print("\n✅ 获取成功")
        print("时间:", sign_time or end_time)
        print("sign_id:", sign_id)
        print("status:", status)
        print("number_code:", number_code or "接口未返回数字签到码")
        if refresh_after:
            print("refresh_after:", refresh_after)

        input("\n回车关闭浏览器...")
        browser.close()


if __name__ == "__main__":
    print("说明:\n需要第三方库playwright,使用如下命令安装:\n  pip install playwright\n  playwright install chromium\n")
    use_cookie_input = input("是否使用Cookie登录?(y/n): ").strip().lower()

    if use_cookie_input in {"n", "no"}:
        USE_COOKIE = False
        UPDATE_COOKIE = False
    else:
        USE_COOKIE = True
        update_cookie_input = input("是否需要更新Cookie?(y/n): ").strip().lower()
        if update_cookie_input in {"y", "yes"}:
            USE_COOKIE = False
            UPDATE_COOKIE = True
        else:
            UPDATE_COOKIE = False

    extract_rollcall_info()
