"""ローカルの通常操作だけを記録し、ZAP に渡す前に認証情報を除く。"""

import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

FRONT = "http://frontend:8080"
BACK = "http://backend:8000"
ORIGINS = {"frontend": FRONT, "backend": BACK}
GIS = "https://accounts.google.com/gsi/client"
BUTTON = """
window.google = {accounts: {id: {
  initialize(options) { this.callback = options.callback },
  renderButton(parent) {
    const button = document.createElement('button')
    button.textContent = 'Review login'
    button.onclick = () => this.callback({credential: TOKEN})
    parent.replaceChildren(button)
  },
  disableAutoSelect() {}
}}}
"""


def exercise(page, authenticated):
    page.goto(FRONT + "/inspection")
    expect(page).to_have_url(FRONT + "/login")
    button = page.get_by_role("button", name="Review login")
    expect(button).to_be_visible()
    if not authenticated:
        status = page.evaluate(
            "async url => (await fetch(url)).status", BACK + "/api/v1/me"
        )
        if status != 401:
            raise RuntimeError(f"未認証の応答が想定外です ({status})")
        return

    with page.expect_response(BACK + "/api/v1/me") as me:
        button.click()
    if me.value.status != 200 or me.value.json()["email"] != "review@example.invalid":
        raise RuntimeError("検証ユーザーのログインに失敗しました")
    expect(page).to_have_url(FRONT + "/inspection")
    page.reload()
    with page.expect_response(BACK + "/api/v1/inspections") as result:
        page.get_by_role("button", name="チェック", exact=True).click()
    if result.value.status != 200:
        raise RuntimeError(f"グラフ検査に失敗しました ({result.value.status})")
    page.get_by_role("button", name="ユーザーメニュー").click()
    page.get_by_role("menuitem", name="ログアウト").click()
    expect(page).to_have_url(FRONT + "/login")


def filter_har(har, target):
    origins = set(ORIGINS.values()) if target == "all" else {ORIGINS[target]}
    entries = []
    seen = set()
    for entry in har["log"]["entries"]:
        request = entry["request"]
        response = entry["response"]
        url = urlsplit(request["url"])
        origin = f"{url.scheme}://{url.netloc}"
        if origin not in origins or response["status"] <= 0:
            continue
        request["url"] = origin + url.path
        request["queryString"] = []
        request.pop("postData", None)
        for message in (request, response):
            message["cookies"] = []
            message["headers"] = [
                h
                for h in message["headers"]
                if h["name"].lower() not in {"authorization", "cookie", "set-cookie"}
            ]
        seen.add(origin)
        entries.append(entry)
    if seen != origins:
        raise RuntimeError("対象の通信記録が不足しています")
    har["log"]["entries"] = entries
    har["log"].pop("pages", None)
    return json.dumps(har)


def record(target, mode, output):
    authenticated = mode == "authenticated"
    token = sys.stdin.read().strip() if authenticated else ""

    def route_request(route):
        url = route.request.url
        if url == GIS:
            route.fulfill(
                content_type="application/javascript",
                body=BUTTON.replace("TOKEN", json.dumps(token)),
            )
        elif url.startswith((FRONT + "/", BACK + "/")):
            route.continue_()
        else:
            route.abort()

    with TemporaryDirectory() as tmp, sync_playwright() as playwright:
        raw = Path(tmp) / "raw.har"
        browser = playwright.chromium.launch()
        context = browser.new_context(record_har_path=raw, service_workers="block")
        context.route("**/*", route_request)
        exercise(context.new_page(), authenticated)
        context.close()
        browser.close()
        data = filter_har(json.loads(raw.read_text()), target)
        if token and token in data:
            raise RuntimeError("認証情報が記録に残っています")
        output.write_text(data)
        output.chmod(0o644)


if __name__ == "__main__":
    record(os.environ["TARGET"], os.environ["MODE"], Path("/results/review.har"))
