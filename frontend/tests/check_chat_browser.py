"""Run against a Vite preview with Playwright and an installed Chromium browser."""

import os
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright


BASE_URL = os.environ.get("RADAR_PREVIEW_URL", "http://127.0.0.1:4175")
TODAY = "2026-12-22"
YEARS = [2022, 2023, 2024, 2025]
USER = {
    "id": 1, "login_id": "demo", "nickname": "탐색자", "email": "demo@example.test",
    "can_change_nickname": True, "requires_consent": False,
}
SOURCE = {
    "source_block_id": 1, "fiscal_year": 2025, "quote": "매출액은 100억 원입니다.",
    "source_url": "https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20260301000001",
    "section_path": ["재무에 관한 사항"],
}
CASE = {
    "company_id": 1, "company_name": "검증 기업 1",
    "case_id": 4, "observation_id": 6,
    "expansion_business": "검증 사업", "title": "검증 사업",
    "fiscal_year": 2025, "stage": "development", "summary": "공시에서 확인된 개발 활동",
    "citations": [], "source_url": SOURCE["source_url"],
}
POST = {
    "id": 1, "title": "검증 게시글", "body": "게시글 본문",
    "created_at": "2026-12-22T00:00:00Z", "is_mine": True, "like_count": 0, "liked": False,
}
COMMENT = {**POST, "id": 2, "body": "검증 댓글"}


def company(company_id):
    return {
        "id": company_id, "name": f"검증 기업 {company_id}", "stock_code": "000001",
        "profile": {}, "available_years": [], "collected_years": YEARS,
        "analysis_status": "data_pending", "report": None, "changes": [],
        "operations": [], "coverage": [], "revenue_structures": [],
    }


def mock_api(page, *, signed_in=True):
    questions = []
    nickname_changes = []
    unexpected = []
    comments = [COMMENT]
    comparison = {
        "company": {**company(1), "changes": [CASE]},
        "peer": company(2), "fiscal_year": 2025, "as_of": TODAY,
        "available_years": YEARS, "shared_years": YEARS,
        "industry_status": "unavailable", "business_similarity": {"status": "data_pending"},
        "financial_comparison": {"status": "data_pending"},
    }

    def respond(route):
        request = route.request
        url = urlparse(request.url)
        path = url.path
        if request.method == "DELETE" and path == "/api/radar/comments/2/":
            comments.clear()
            route.fulfill(status=204)
            return
        if request.method == "DELETE" and path == "/api/radar/posts/1/":
            route.fulfill(status=409, json={"error": {"message": "게시글을 삭제하지 못했어요."}})
            return
        payload = {
            "/api/accounts/session-status/": {"has_refresh_cookie": signed_in},
            "/api/accounts/csrf/": {"csrf_token": "test-only"},
            "/api/accounts/token/refresh/": {"access": "test-only"},
            "/api/accounts/me/": {"user": USER},
            "/api/accounts/me/analysis-target/": {"target": company(1)},
            "/api/companies/1/": company(1),
            "/api/companies/2/": company(2),
            "/api/companies/1/reports/": {"results": []},
            "/api/companies/1/financials/": {"status": "data_pending", "history": [], "operations": []},
            "/api/companies/1/revenue-structures/": {"results": []},
            "/api/companies/1/research-evidence/": {"statistics": []},
            "/api/companies/compare/": comparison,
            "/api/radar/chat/": {"quota": {"enabled": False}},
            "/api/radar/posts/1/": POST,
            "/api/radar/posts/1/comments/": {"count": len(comments), "next": None, "results": comments},
        }.get(path)
        if path == "/api/accounts/me/" and request.method == "PATCH":
            nickname_changes.append(request.post_data_json)
            payload = {"user": {**USER, **nickname_changes[-1], "can_change_nickname": False}}
        if path == "/api/radar/company-chat/" and request.method == "GET":
            company_id = int(parse_qs(url.query)["company_id"][0])
            payload = {
                "today": TODAY, "quota": {"enabled": False},
                "company": {"company_id": company_id, "company_name": company(company_id)["name"], "years": YEARS},
            }
        if path in {"/api/radar/company-chat/", "/api/radar/chat/"} and request.method == "POST":
            questions.append(request.post_data_json)
            unknown = len(questions) == 1
            payload = {
                "unknown": unknown, "answer": "선택 범위에서 확인하지 못했어요.",
                "claims": [] if unknown else [{"statement": SOURCE["quote"], "citation": SOURCE}],
                "retrieval": {"returned_chunks": 3},
            }
        if payload is None:
            unexpected.append(f"{request.method} {path}")
            route.fulfill(status=404, json={})
            return
        route.fulfill(json=payload)

    page.route("**/api/**", respond)
    return questions, nickname_changes, unexpected


def visible_chat(page):
    chat = page.locator(".evidence-chat")
    expect(chat).to_be_visible()
    return chat


def check_company_chat(page):
    questions, _, unexpected = mock_api(page)
    page.goto(f"{BASE_URL}/companies/1")
    page.get_by_role("tab", name="우리 회사와 비교").click()
    chat = visible_chat(page)
    year = chat.locator(".year-picker > summary")
    expect(year).to_have_text("사업연도 2023–2025")
    assert chat.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    composer = chat.get_by_role("textbox", name="공시에 질문하기")
    send = chat.get_by_role("button", name="보내기")
    consent = chat.get_by_role("checkbox", name="질문과 관련 공시 발췌의 외부 AI 전송에 동의합니다.")
    chat.get_by_role("button", name="연구개발비는 얼마인가요?").click()
    expect(composer).to_have_value("연구개발비는 얼마인가요?")
    expect(send).to_be_disabled()
    composer.press("Enter")
    assert not questions

    consent.check()
    composer.press("Enter")
    expect(chat.get_by_text("선택 범위에서 확인하지 못했어요.")).to_be_visible()
    assert questions[0]["external_ai_consent"] is True
    assert questions[0]["years"] == [2023, 2024, 2025]
    user_bubble = chat.locator(".chat-message.user .message-bubble").bounding_box()
    answer_bubble = chat.locator(".chat-message.assistant .message-bubble").bounding_box()
    assert user_bubble["x"] > answer_bubble["x"]
    chat.get_by_role("button", name="검색 연도 변경").click()
    expect(chat.locator(".year-picker")).to_have_attribute("open", "")
    year.press("Escape")

    chat.get_by_role("button", name="최근 매출 변화는?").click()
    send.click()
    chat.get_by_role("button", name="답변 근거 1 확인").click()
    expect(chat.get_by_role("link", name="공시 전체 보기")).to_have_attribute("href", SOURCE["source_url"])
    assert questions[1]["previous_questions"] == [questions[0]["question"]]

    date = chat.get_by_label("기준일")
    date.fill("2026-12-01")
    date.dispatch_event("change")
    expect(chat.locator(".chat-message")).to_have_count(0)
    expect(consent).not_to_be_checked()
    expect(year).to_have_text("사업연도 2023–2025")
    year.click()
    expect(chat.get_by_role("checkbox", name="2022년")).to_be_disabled()
    chat.get_by_role("checkbox", name="2023년").uncheck()
    chat.get_by_role("checkbox", name="2022년").check()
    year.press("Escape")
    expect(year).to_have_text("사업연도 2022, 2024, 2025")
    assert not unexpected, unexpected


def check_comparison_chat(page):
    questions, _, unexpected = mock_api(page)
    page.goto(f"{BASE_URL}/companies/compare?peer=2")
    page.locator(".consent-line input").check()
    page.get_by_role("button", name="두 기업 비교").click()
    chat = visible_chat(page)
    select = chat.get_by_role("combobox", name="공시에서 질문할 기업")
    expect(select).to_have_value("company")
    select.select_option("peer")
    expect(visible_chat(page).get_by_text("안녕하세요. 검증 기업 2", exact=False)).to_be_visible()
    page.get_by_text("2025년 공시 · 개발 · 검증 사업", exact=True).click()
    page.get_by_role("button", name="이 사례에 질문").click()
    case_chat = page.get_by_role("region", name="검증 사업 공시 질의")
    expect(case_chat.get_by_text(f"기준일 {TODAY}")).to_be_visible()
    case_chat.get_by_role("button", name="검증 사업의 실제 공급·양산 근거는 무엇인가요?").click()
    case_chat.locator(".chat-consent input").check()
    case_chat.get_by_role("button", name="보내기").click()
    expect(case_chat.get_by_text("선택 범위에서 확인하지 못했어요.")).to_be_visible()
    assert questions[0]["case_id"] == CASE["case_id"]
    assert questions[0]["as_of"] == TODAY
    assert not unexpected, unexpected


def check_dialogs(page):
    _, changes, unexpected = mock_api(page)
    page.goto(f"{BASE_URL}/mypage")
    page.get_by_label("닉네임 변경").fill("검증 닉네임")
    page.get_by_role("button", name="닉네임 저장").click()
    confirm = page.get_by_role("dialog", name="닉네임을 변경하시겠습니까?")
    confirm_button = confirm.get_by_role("button", name="변경하기")
    check_dialog_layout(confirm, confirm_button)
    confirm_button.click()
    completed = page.get_by_role("dialog", name="닉네임이 변경되었습니다.")
    button = completed.get_by_role("button", name="확인")
    check_dialog_layout(completed, button)
    button.click()
    expect(completed).not_to_be_visible()
    assert changes == [{"nickname": "검증 닉네임"}]
    assert not unexpected, unexpected


def check_community_dialogs(page):
    _, _, unexpected = mock_api(page)
    page.goto(f"{BASE_URL}/insights/1")
    page.locator(".post-management").get_by_role("button", name="삭제").click()
    post_dialog = page.get_by_role("dialog", name="게시글을 삭제하시겠어요?")
    post_delete = post_dialog.get_by_role("button", name="삭제", exact=True)
    check_dialog_layout(post_dialog, post_delete)
    expect(post_dialog.get_by_role("button", name="취소")).to_be_focused()
    post_delete.click()
    expect(post_dialog.get_by_role("alert")).to_have_text("게시글을 삭제하지 못했어요.")
    check_dialog_layout(post_dialog, post_delete)
    post_dialog.get_by_role("button", name="취소").click()
    expect(post_dialog).not_to_be_visible()

    page.get_by_label("댓글 더보기").click()
    page.locator(".item-menu-panel").get_by_role("button", name="삭제", exact=True).click()
    comment_dialog = page.get_by_role("dialog", name="댓글을 삭제하시겠어요?")
    comment_delete = comment_dialog.get_by_role("button", name="삭제", exact=True)
    check_dialog_layout(comment_dialog, comment_delete)
    comment_delete.click()
    expect(comment_dialog).not_to_be_visible()
    expect(page.get_by_text("아직 댓글이 없어요.")).to_be_visible()
    assert not unexpected, unexpected


def check_dialog_layout(dialog, button):
    for content in dialog.locator("h2, p").all():
        expect(content).to_have_css("text-align", "center")
    content_box = dialog.locator("h2, p").last.bounding_box()
    actions_box = dialog.locator(".dialog-actions").bounding_box()
    button_box = button.bounding_box()
    assert button_box["y"] >= content_box["y"] + content_box["height"]
    assert abs((actions_box["x"] + actions_box["width"]) - (button_box["x"] + button_box["width"])) <= 1


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get("RADAR_CHROMIUM_EXE"))
        for width in (1365, 390, 320):
            for check in (check_company_chat, check_comparison_chat, check_dialogs, check_community_dialogs):
                page = browser.new_page(viewport={"width": width, "height": 950})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                check(page)
                assert not errors, errors
                page.close()
            print(f"{width}px: company chat, comparison scope, nickname and community dialogs passed")
        browser.close()


if __name__ == "__main__":
    main()
