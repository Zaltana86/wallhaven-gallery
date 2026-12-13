#!/usr/bin/env python3
"""Wallhaven 账号自动化：注册 / 登录 / 抓 API Key。

不依赖 Playwright 或 Selenium —— 它们都要拉起 Node 子进程，
在受限环境里会被 EPERM 挡住。这里直接用 Chrome 的 DevTools Protocol，
纯 Python + WebSocket，只需要系统里装好的 Chrome。

用法：
    python wallhaven_login.py          # 登录已有账号，并抓取 API Key
    python wallhaven_login.py --register   # 打开注册页并预填表单

依赖：
    pip install websocket-client
    （cdp.py 必须和本文件在同一目录）

──────────────────── 能做到什么，做不到什么 ────────────────────
能：
  * 启动一个真实的有头 Chrome（headless 模式过不了 Cloudflare Turnstile）
  * 自动填用户名 / 密码 / 邮箱，自动提交
  * 检测登录是否成功
  * 登录后进入 Settings → Account，把 API Key 抓出来存成文件
  * 把登录态持久化到独立 profile，下次免登录

不能：
  * 过 Turnstile 人机校验 —— 有头模式下它通常自动通过，但如果弹出点击
    验证，需要你在窗口里点一下
  * 收验证邮件 —— 注册要邮箱验证码，脚本到提交那步就交给你
  * 无凭据登录 —— 用户名密码必须你自己填进 Config

设计取向：把机械的部分（开页、填表、跳转、抓 key、存 cookie）全自动化，
把需要"你是人"的部分（人机校验、查邮箱）留给你，脚本在那些点停下来等。
"""
import argparse
import json
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

# cdp.py 现在在上级的 common/ 包里。直接 python wallhaven_login.py 运行时
# sys.path[0] 是本脚本所在目录，找不到 common，所以把项目根加进来。
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common.cdp import CDP  # noqa: E402

BASE_DIR = Path(__file__).resolve().parent


# ============================================================
#                         配 置 区
# ============================================================


@dataclass
class Config:
    """改这里就够了。"""

    # 账号凭据：**不要写在这里**，填到项目根的 config.json（username / password）里，
    # README「配置」一节有说明；config.json 已在 .gitignore 里。
    # 留空则脚本只打开登录页，由你自己输。
    username: str = ""
    password: str = ""

    # 注册时用（--register 模式）。email 必须能收信。
    email: str = ""

    # 是否显示浏览器窗口。
    # 必须是 False（也就是有头）。headless 会被 Cloudflare 挡在验证页。
    headless: bool = False

    # Chrome 用户目录。保留 cookie，第二次跑就不用重新登录。
    profile_dir: Path = BASE_DIR / ".wallhaven_profile"

    # 调试端口。多个实例同时跑时改一下避免冲突。
    port: int = 9336

    # Chrome 可执行文件。留空自动在 Program Files 里找。
    chrome_path: str = ""

    # 登录态导出文件（cookie 等）
    auth_file: Path = BASE_DIR / "auth.json"

    # API Key 输出文件
    key_file: Path = BASE_DIR / "apikey.txt"

    # 等待 Cloudflare 校验通过 / 页面就绪的秒数
    page_ready_timeout: int = 60

    # 等待你手动登录的超时秒数（凭据为空时使用）
    manual_login_timeout: int = 300

    # config.json 里写了明确代理（不是 auto）时，让 Chrome 也走这个代理
    proxy_hint: str = ""


CONFIG = Config()

LOGIN_URL = "https://wallhaven.cc/login"
REGISTER_URL = "https://wallhaven.cc/register"
ACCOUNT_URL = "https://wallhaven.cc/settings/account"


# ============================================================
#                         页 面 探 针
# ============================================================

# 填写登录表单。用原生 setter 赋值再派发 input 事件，
# 否则前端框架收不到变更（Wallhaven 是服务端渲染表单，但仍沿用这个稳妥写法）。
JS_FILL_LOGIN = """
(() => {
  const set = (el, v) => {
    const proto = Object.getPrototypeOf(el);
    const desc = Object.getOwnPropertyDescriptor(proto, 'value');
    desc.set.call(el, v);
    el.dispatchEvent(new Event('input', {bubbles: true}));
    el.dispatchEvent(new Event('change', {bubbles: true}));
  };
  const u = document.querySelector('input[name="username"]');
  const p = document.querySelector('input[name="password"]');
  if (!u || !p) return 'NOT_READY';
  set(u, %USER%);
  set(p, %PASS%);
  return 'FILLED';
})()
"""

# 提交登录表单：优先点带 Login 文案的提交按钮，退回到 form.submit()
JS_SUBMIT_LOGIN = """
(() => {
  const buttons = [...document.querySelectorAll('button, input[type=submit]')];
  const btn = buttons.find(b => (b.innerText || b.value || '').trim().toLowerCase() === 'login');
  if (btn) { btn.click(); return 'CLICKED'; }
  const form = document.querySelector('form');
  if (form) { form.submit(); return 'SUBMITTED'; }
  return 'NO_FORM';
})()
"""

# 判断登录态：未登录时头部有 Login/Register 链接；登录后有 logout 或 settings 链接
JS_IS_LOGGED_IN = """
(() => {
  const has = sel => document.querySelector(sel) !== null;
  const body = (document.body && document.body.innerText || '').toLowerCase();
  if (has('a[href*="logout"]') || has('a[href*="/settings"]')) return 'YES';
  if (body.includes('logout') || body.includes('sign out')) return 'YES';
  if (body.includes('welcome back')) return 'NO';
  return 'UNKNOWN';
})()
"""

# 页面是否还停在 Cloudflare 验证
JS_CLOUDFLARE = """
(() => {
  const t = (document.title || '').toLowerCase();
  const b = (document.body && document.body.innerText || '');
  return /just a moment|attention required|正在验证|安全验证/.test(t + b) ? 'YES' : 'NO';
})()
"""

# 从账号设置页里找 API Key。
#
# 页面真实结构（2026-12 实测）：
#   <h3>API Key</h3><p>说明…</p>
#   <p><input type="text" readonly value="Ab12Cd34Ef56Gh78Ij90Kl12Mn34Op56">
#      <a class="button">Regenerate</a></p>
#   <input type="hidden" name="_token" value="YYjwJBOo0pjXGo5wOqAKc9WJi0erKVRInCdtIRAK">
#
# 两个坑：
#   1. key 是 32 位大小写字母+数字（base62），**不是十六进制**，按 [0-9a-f]{32} 永远匹配不上；
#   2. 表单里那个 40 位的 `_token` 是 CSRF token，长度也在候选区间里，
#      按「谁先出现」挑就会把它当成 key 存下来。
# 所以：先顺着标题找 input，再兜底；并且把 `_token` 的值单独带回来排除。
JS_FIND_KEY = """
(() => {
  const res = {key: '', csrf: '', others: []};
  const csrf = document.querySelector('input[name="_token"], input[name="csrf-token"]');
  if (csrf) res.csrf = (csrf.value || '').trim();

  // 1) 顺着「API Key」标题找它后面第一个 input
  const heads = [...document.querySelectorAll('h1,h2,h3,h4,h5,label,strong,b,dt,th')];
  for (const h of heads) {
    if (!/api\\s*key/i.test((h.textContent || '').trim())) continue;
    let node = h;
    for (let i = 0; i < 6; i++) {
      node = node.nextElementSibling;
      if (!node) break;
      const inp = (node.matches && node.matches('input'))
        ? node
        : (node.querySelector ? node.querySelector('input') : null);
      const v = inp ? (inp.value || '').trim() : '';
      if (v) { res.key = v; break; }
    }
    if (res.key) break;
  }

  // 2) 兜底：所有 readonly 文本框
  for (const el of document.querySelectorAll('input[readonly]')) {
    const v = (el.value || '').trim();
    if (v && v !== res.csrf) res.others.push(v);
  }
  // 3) 再兜底：页面上的纯文本串（排除 CSRF）
  for (const el of document.querySelectorAll('input, textarea, code, pre')) {
    const v = (el.value || el.innerText || '').trim();
    if (v && v.length >= 24 && v.length <= 64 && !/\\s/.test(v) && v !== res.csrf) {
      res.others.push(v);
    }
  }
  res.others = [...new Set(res.others)].slice(0, 40);
  return JSON.stringify(res);
})()
"""


def log(msg):
    print(msg, flush=True)


def load_credentials(cfg) -> str:
    """从 config.json 读账号密码 / 邮箱 / 代理（和下载脚本共用一个文件）。

    分发出去以后用户只改 JSON，不用碰 .py。返回一句说明写进日志；
    没配就返回空串，走「打开登录页等你自己登」的流程。
    """
    try:
        sys.path.insert(0, str(BASE_DIR))
        from wallpaper import config_paths, strip_json_comments   # noqa: PLC0415
        paths = config_paths()
    except Exception:                                            # noqa: BLE001
        return ""

    for path in paths:
        if not path.exists():
            continue
        try:
            data = json.loads(strip_json_comments(path.read_text(encoding="utf-8-sig")))
        except (OSError, ValueError):
            log(f"  Failed to parse config.json ({path.name}); treating as no credentials configured")
            continue
        if not isinstance(data, dict):
            continue

        user = str(data.get("username") or "").strip()
        pwd = str(data.get("password") or "").strip()
        mail = str(data.get("email") or "").strip()
        proxy = str(data.get("proxy") or "").strip()
        if proxy and proxy.lower() != "auto":
            cfg.proxy_hint = proxy
        if not user or not pwd:
            continue
        cfg.username, cfg.password = user, pwd
        if mail:
            cfg.email = mail
        return f"Read account from {path.name}: {user}"
    return ""


def wait_for(cdp, js, want, timeout, interval=1.0, label=""):
    """轮询执行 js，直到返回值等于 want。超时返回 None。"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            value = cdp.eval(js)
        except Exception:
            value = None
        if value == want:
            return True
        if label:
            print(f"  ...{label}", end="\r", flush=True)
        time.sleep(interval)
    if label:
        print()
    return False


def wait_page_ready(cdp, timeout):
    """等 Cloudflare 校验通过 + 目标表单出现。

    有头模式下 Turnstile 通常几秒内自动放行；如果它要求交互，
    这里会一直等到你点完为止。
    """
    deadline = time.time() + timeout
    last_hint = 0
    while time.time() < deadline:
        if cdp.eval(JS_CLOUDFLARE) == "YES":
            print("  Cloudflare check in progress; click the checkbox in the browser window if one appears", flush=True)
            time.sleep(2)
            continue
        if cdp.eval("document.querySelector('input[name=username]') !== null"):
            return True
        if time.time() - last_hint > 8:
            print(f"  Waiting for the login form... ({int(deadline - time.time())}s left)", flush=True)
            last_hint = time.time()
        time.sleep(1)
    return False


def extract_api_key(cdp):
    """从账号页里挑出 API Key。

    key 现在是 32 位大小写字母+数字（base62），不是十六进制；
    页面里还有一个 40 位的 `_token`（CSRF），必须排除，否则会存错东西。
    """
    raw = cdp.eval(JS_FIND_KEY)
    try:
        data = json.loads(raw) if raw else {}
    except (json.JSONDecodeError, TypeError):
        data = {}
    if not isinstance(data, dict):
        data = {}

    key = str(data.get("key") or "").strip()
    csrf = str(data.get("csrf") or "").strip()
    others = [c for c in (data.get("others") or []) if c and c != csrf]

    if key and re.fullmatch(r"[0-9A-Za-z_-]{24,64}", key):
        return key, others
    for cand in others:
        if re.fullmatch(r"[0-9A-Za-z]{24,64}", cand):
            return cand, others
    return None, others


def wait_api_key(cdp, timeout=45, interval=1.5):
    """等账号页把 API Key 渲染出来（Cloudflare / 慢加载都能扛）。"""
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        key, others = extract_api_key(cdp)
        if key:
            return key, others
        last = others
        time.sleep(interval)
    return None, (last or [])


def _proxy_of(setting="auto"):
    """借 wallpaper.resolve_proxy 的探测逻辑（环境变量 → 系统代理 → 常见端口）。"""
    try:
        sys.path.insert(0, str(BASE_DIR))
        from wallpaper import resolve_proxy  # noqa: PLC0415
        return resolve_proxy(setting)
    except Exception:                                     # noqa: BLE001
        return ""


def verify_api_key(key, timeout=25):
    """拿 /api/v1/settings 验一次：返回 (True/False/None, 说明)。None = 没装上 requests。"""
    try:
        import requests                                   # noqa: PLC0415
    except ImportError:
        return None, "requests is not installed; skipping online verification"

    proxy = _proxy_of("auto")
    session = requests.Session()
    session.headers["User-Agent"] = "Mozilla/5.0"
    if proxy:
        session.proxies = {"http": proxy, "https": proxy}
    try:
        resp = session.get("https://wallhaven.cc/api/v1/settings",
                           params={"apikey": key}, timeout=timeout)
    except Exception as exc:                              # noqa: BLE001
        return None, f"Verification request failed ({exc}); if the network is blocked, check the proxy"

    if resp.status_code == 200:
        data = (resp.json() or {}).get("data") or {}
        bits = []
        if data.get("username"):
            bits.append(f"account {data['username']}")
        if data.get("purity"):
            bits.append("purity=" + ",".join(data["purity"]))
        return True, ", ".join(bits) or "API reachable"
    if resp.status_code == 401:
        return False, "HTTP 401; the key is invalid or was replaced by Regenerate"
    return False, f"HTTP {resp.status_code} {resp.text[:120]}"


def do_login(cdp, cfg):
    """打开登录页，填表并提交。凭据为空则等手动登录。"""
    log(f"Opening {LOGIN_URL}")
    cdp.goto(LOGIN_URL, wait=2)

    # 已登录时访问 /login 会被重定向到首页，表单永远等不到 —— 先看一眼
    if cdp.eval(JS_IS_LOGGED_IN) == "YES":
        log("Already signed in in the browser; skipping login")
        return True

    if not wait_page_ready(cdp, cfg.page_ready_timeout):
        log("Page not ready (possibly stuck on Cloudflare); exiting")
        return False

    if cfg.username and cfg.password:
        log("Filling credentials and submitting...")
        filled = cdp.eval(JS_FILL_LOGIN.replace("%USER%", json.dumps(cfg.username))
                          .replace("%PASS%", json.dumps(cfg.password)))
        if filled != "FILLED":
            log(f"  Failed to fill the form: {filled}")
            return False
        time.sleep(0.5)
        action = cdp.eval(JS_SUBMIT_LOGIN)
        log(f"  Submit: {action}")

        if wait_for(cdp, JS_IS_LOGGED_IN, "YES", 25, label="waiting for login result"):
            log("Login succeeded")
            return True

        # 没成功，把页面上的错误提示打出来
        error = cdp.eval(
            "(()=>{const e=document.querySelector('.alert,.error,.message,[class*=error]');"
            "return e?e.innerText.trim().slice(0,200):'(no obvious error message on the page)'})()"
        )
        log(f"Login failed: {error}")
        return False

    log(f"No credentials configured; sign in manually in the browser (waiting up to {cfg.manual_login_timeout}s)")
    if wait_for(cdp, JS_IS_LOGGED_IN, "YES", cfg.manual_login_timeout, label="waiting for manual login"):
        log("Detected an active login")
        return True
    log("Timed out waiting")
    return False


def do_register(cdp, cfg):
    """打开注册页并预填。提交前停下，把验证码留给人。"""
    log(f"Opening {REGISTER_URL}")
    cdp.goto(REGISTER_URL, wait=3)

    if not wait_page_ready(cdp, cfg.page_ready_timeout):
        log("Register page not ready; exiting")
        return False

    if not (cfg.username and cfg.password and cfg.email):
        log("Registration needs username / password / email; fill them in Config first")
        return False

    js = """
    (() => {
      const set = (sel, v) => {
        const el = document.querySelector(sel); if (!el) return false;
        const desc = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el), 'value');
        desc.set.call(el, v);
        el.dispatchEvent(new Event('input', {bubbles: true}));
        el.dispatchEvent(new Event('change', {bubbles: true}));
        return true;
      };
      return JSON.stringify({
        username: set('input[name="username"]', %USER%),
        email:    set('input[name="email"]', %EMAIL%),
        password: set('input[name="password"]', %PASS%),
        confirm:  set('input[name="password_confirmation"]', %PASS%)
      });
    })()
    """.replace("%USER%", json.dumps(cfg.username)) \
       .replace("%EMAIL%", json.dumps(cfg.email)) \
       .replace("%PASS%", json.dumps(cfg.password))

    log("Pre-filled registration form:", cdp.eval(js))
    log("")
    log("=" * 60)
    log("Form pre-filled. In the browser window:")
    log("  1. Complete the Cloudflare human check")
    log("  2. Click the register button")
    log("  3. Open the email and click the verification link")
    log(f"The script waits {cfg.manual_login_timeout}s and continues automatically once you are registered and signed in.")
    log("=" * 60)

    if wait_for(cdp, JS_IS_LOGGED_IN, "YES", cfg.manual_login_timeout, label="waiting for registration"):
        log("Detected an active login; registration flow complete")
        return True
    log("Timed out waiting")
    return False


def page_snapshot(cdp):
    """返回 (url, title)。"""
    return (str(cdp.eval("location.href") or ""),
            str(cdp.eval("document.title") or ""))


def wait_account_or_login(cdp, timeout=15):
    """停在账号页：拿到 key 就返回；被踢到 /login 就立刻返回空（不干等）。"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        key, others = extract_api_key(cdp)
        if key:
            return key, others
        if cdp.eval(JS_CLOUDFLARE) == "YES":
            time.sleep(2)
            continue
        url = str(cdp.eval("location.href") or "")
        if "/login" in url and cdp.eval("!!document.querySelector('input[name=password]')"):
            return None, []
        time.sleep(0.8)
    return None, []


def wait_login_or_prompt(cdp, timeout):
    """在登录页等用户自己登录，每 15 秒报一次进度。"""
    deadline = time.time() + timeout
    last = 0.0
    while time.time() < deadline:
        if cdp.eval(JS_IS_LOGGED_IN) == "YES":
            return True
        if time.time() - last > 15:
            log(f"  Still waiting for you to sign in... ({int(deadline - time.time())}s left; continues automatically after login)")
            last = time.time()
        time.sleep(1.0)
    return False


def save_cookies(cdp, cfg):
    cookies = cdp.send("Network.getAllCookies").get("cookies", [])
    cfg.auth_file.write_text(
        json.dumps({"cookies": cookies}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    log(f"Session saved: {cfg.auth_file.name} ({len(cookies)} cookies)")
    return cookies


def grab_key(cdp, cfg, timeout=15):
    """打开账号页抓 key；抓到顺手落盘 cookie。返回 (key, candidates)。"""
    cdp.goto(ACCOUNT_URL, wait=2.5)
    key, candidates = wait_account_or_login(cdp, timeout)
    if key:
        save_cookies(cdp, cfg)
    return key, candidates


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--register", action="store_true", help="run the registration flow instead of login")
    parser.add_argument("--key-only", action="store_true",
                        help="skip login; fetch the API Key from the account page using the existing profile")
    parser.add_argument("--keep-open", action="store_true",
                        help="keep the browser open after fetching (default: exit once fetched)")
    args = parser.parse_args()

    cfg = CONFIG
    note = load_credentials(cfg)
    cdp = CDP(port=cfg.port, profile_dir=cfg.profile_dir,
              chrome_path=cfg.chrome_path or None, headless=cfg.headless,
              proxy=cfg.proxy_hint or None)

    try:
        cdp.send("Page.enable")
        cdp.send("Runtime.enable")
        if note:
            log(note)
        if cfg.proxy_hint:
            log(f"Proxy: Chrome uses {cfg.proxy_hint}")

        # ① 先看现在是什么状态：profile 里已经有登录态的话，这一步就能直接拿到 key
        log("Opening the account settings page to check whether you are already signed in...")
        key, candidates = grab_key(cdp, cfg, timeout=15 if not args.key_only else 25)

        if key:
            log("The browser was already signed in; got the Key directly")
        else:
            url, title = page_snapshot(cdp)
            log(f"Current page: {title or '(no title)'}")
            log(f"          {url}")
            if "/login" in url:
                log("Not signed in right now.")
            elif not title:
                log("The page has not loaded yet (network or Cloudflare).")

            if args.key_only:
                log("--key-only only fetches the key and does not sign in; sign in manually in the browser "
                    "and rerun, or drop --key-only to let the script run the login flow.")
                return 1

            # ② 没登录 → 自动填表 / 交给用户
            if args.register:
                ok = do_register(cdp, cfg)
            elif cfg.username and cfg.password:
                log("Signing in automatically with the credentials from Config...")
                ok = do_login(cdp, cfg)
            else:
                log("Please sign in manually in the browser window (enter credentials and pass the human check there).")
                log(f"The script waits up to {cfg.manual_login_timeout}s and continues automatically after a successful login.")
                cdp.goto(LOGIN_URL, wait=2)
                ok = wait_login_or_prompt(cdp, cfg.manual_login_timeout)
                if not ok:
                    log("Waited too long without detecting a login; exiting. Run it again.")
                    return 1
                log("Detected an active login; fetching the Key...")

            if not ok:
                log("Login failed; exiting")
                return 1

            # ③ 登录完再回账号页抓
            key, candidates = grab_key(cdp, cfg, timeout=max(20, cfg.page_ready_timeout // 2))

        if not key:
            url, title = page_snapshot(cdp)
            log(f"Could not identify the API Key automatically (page: {title!r} {url})")
            if candidates:
                log("Candidates found on the page (possibly a CSRF token); please confirm manually:")
                for c in candidates[:10]:
                    log(f"  {c}")
            else:
                log("No candidates at all on the page - most likely the login did not succeed, or Cloudflare is holding the page at the challenge.")
            log("Run it once more; if it still fails, sign in manually in the window and run --key-only again.")
            return 1

        good, info = verify_api_key(key)
        cfg.key_file.write_text(key, encoding="utf-8")
        log(f"API Key: {key[:8]}...{key[-4:]}")
        log(f"Saved: {cfg.key_file}")
        if good is True:
            log(f"Online verification passed: {info}")
        elif good is False:
            log(f"⚠ Online verification failed: {info}")
            log("  The key was written to the file, but requests will still likely return 401 - go to Settings → Account, click Regenerate, then run again.")
            return 1
        else:
            log(f"(Online verification skipped: {info})")
        log("wallpaper.py reads this file automatically; no need to fill it in by hand.")

        if args.keep_open:
            log("")
            log("--keep-open: leaving the browser open; press Ctrl+C to exit")
            while True:
                time.sleep(1)
        log("")
        log("Done; closing the browser.")
        return 0
    finally:
        cdp.close()


if __name__ == "__main__":
    sys.exit(main())
