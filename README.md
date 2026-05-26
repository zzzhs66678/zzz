# dufe_ginkgo_rollcall_zako

东北财经大学白果云数字签到码查询工具。项目基于 Python、Playwright、Requests 和 CustomTkinter，用于在登录东北财经大学白果云课堂后，读取课程列表并查询课程最新数字签到记录。

> **声明：** 本项目仅供技术交流与学习，请遵守学校教学管理规定和平台使用规则。
>
> **环境要求：** 用户电脑上需要安装 `edge` 或 `chrome` 浏览器；如未安装，程序会尝试使用 Playwright 自带 Chromium。

## 开发环境

- **语言**：Python 3.11+
- **框架**：CustomTkinter (GUI), Playwright (Automation), Requests (API)
- **目标平台**：东北财经大学白果云课堂
- **目标地址**：https://ginkgostu.dufe.edu.cn/
- **打包工具**：PyInstaller

## 项目说明

本项目面向东北财经大学白果云课堂，核心入口、会话域、Referer 和登录跳转判断均使用白果云配置：

- `BASE_URL = "https://ginkgostu.dufe.edu.cn"`
- `BASE_DOMAIN = "ginkgostu.dufe.edu.cn"`
- `COOKIE_DOMAIN = "dufe.edu.cn"`（仅用于兼容浏览器会话保存，接口鉴权主要使用白果云 `token`）

程序会启动浏览器并打开白果云课堂，用户完成学校统一身份认证后，脚本会读取浏览器 `localStorage` 中的白果云 `token`，再继续获取当前学期信息、课程列表和最新签到记录。

## 技术路径

1. **登录与会话获取**
   - 使用 Playwright 打开东北财经大学白果云课堂。
   - 登录页由平台自动跳转，脚本不再绑定具体统一身份认证域名。
   - 当白果云前端写入 `token` 时，认为登录完成并继续执行。

2. **学生 ID 捕获**
   - 登录完成后从浏览器本地存储读取学号、姓名、当前批次和鉴权 token。
   - 后续接口请求使用白果云前端一致的 `token`、`batchNo` 和 `fingerprint` 请求头。

3. **课程与学期**
   - 访问 `/student/term/getTermList` 动态获取当前学期批次。
   - 访问 `/student/currentDate` 和 `/student/queryCourseList` 获取当前周课程。
   - 兼容访问 `/student/queryNoWeekTimeCourseList` 和 `/student/queryNetCourseList` 补充课程列表。

4. **签到码查询**
   - 访问 `/student/signIn/getStuSignInList` 获取课程签到活动。
   - 访问 `/student/signIn/getSignInInfo` 获取签到详情、状态和时间。
   - 同时访问 `/student/signIn/getOnlineSignInInfo` 获取在线签到动态信息。
   - GUI 会自动刷新动态数字码；刷新间隔优先使用接口返回值，读不到时会按验证码实际变化节奏自适应调整。
   - 如果当前签到暂时没有进入历史记录，GUI 会在课程结果页持续自动重试。
   - 如果白果云学生端接口没有返回数字码，程序会明确提示“接口未返回数字签到码”。

## 文件说明

- `zako_app_V2.0.py`：推荐使用的 GUI 版本，带课程列表、结果页和日志抽屉。
- `zako_app_V1.0.py`：早期 GUI 版本，保留用于兼容。
- `zako_get_rollcall.py`：命令行版本，适合终端运行。
- `rollcall_capturer.py`：基于 Playwright 页面操作的辅助脚本。
- `requirements.txt`：依赖列表。

## 安装依赖

```bash
pip install -r requirements.txt
playwright install chromium
```

## 使用方式

### GUI 版本

```bash
python zako_app_V2.0.py
```

流程：

1. 点击主页按钮启动浏览器。
2. 在弹出的浏览器中登录东北财经大学统一身份认证。
3. 登录成功后等待程序自动获取课程列表。
4. 点击课程查看最新数字签到码和签到状态。
5. 需要排查问题时，点击日志按钮查看后台输出。

### CLI 版本

```bash
python zako_get_rollcall.py
```

流程：

1. 浏览器打开后完成白果云登录。
2. 终端显示课程列表。
3. 输入课程编号查询最新签到记录。
4. 直接回车退出程序。

## 迁移注意事项

白果云课堂如果后续 API 字段或路径发生变化，需要优先检查以下位置：

- `/student/term/getTermList`
- `/student/currentDate`
- `/student/queryCourseList`
- `/student/signIn/getStuSignInList`
- `/student/signIn/getSignInInfo`
- `/student/signIn/getOnlineSignInInfo`

如果课程能获取但签到码查询失败，通常需要打开日志检查返回数据结构是否和当前解析逻辑一致。
