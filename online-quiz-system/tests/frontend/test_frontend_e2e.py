"""Browser tests (Playwright, Chromium) covering the 18 frontend checks of the test plan.

Run against ANY running stack (mock API, local Flask, Docker, Kubernetes service URL):
    pip install playwright && playwright install chromium
    BASE_URL=http://127.0.0.1:5055 ADMIN_PASSWORD=... STUDENT_PASSWORD=... python tests/frontend/test_frontend_e2e.py

The sample quiz 'Introduction to Networking' (3 questions, correct = choices 1,2,3 of the seed) must exist.
Exit code is 0 only if every check passed.
"""
import os
import sys
import time

from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:5055").rstrip("/")
ADMIN = (os.environ.get("ADMIN_USERNAME", "admin"), os.environ.get("ADMIN_PASSWORD", "AdminPass123"))
STUDENT = (os.environ.get("STUDENT_USERNAME", "student1"), os.environ.get("STUDENT_PASSWORD", "StudentPass123"))
RESULTS = []


def check(name):
    def deco(fn):
        def run(*a, **k):
            try:
                fn(*a, **k)
                RESULTS.append((name, "PASS", ""))
            except Exception as exc:  # noqa: BLE001
                RESULTS.append((name, "FAIL", str(exc).splitlines()[0][:200]))
        return run
    return deco


def login(page, creds):
    page.goto(BASE + "/login.html")
    page.fill("#username", creds[0])
    page.fill("#password", creds[1])
    page.click("button[type=submit]")


def logout(page):
    page.click("#logout-link")
    page.wait_for_url("**/login.html")


def main():
    suffix = str(int(time.time()))
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.on("dialog", lambda d: d.accept())

        @check("1 Login page loads")
        def t1():
            page.goto(BASE + "/login.html")
            expect(page.locator("h1")).to_have_text("Log in")
            expect(page.locator("#login-form")).to_be_visible()
        t1()

        @check("2 Registration page loads")
        def t2():
            page.goto(BASE + "/register.html")
            expect(page.locator("#register-form")).to_be_visible()
        t2()

        @check("4 Invalid login shows an error")
        def t4():
            login(page, ("nobody", "wrong-password1"))
            expect(page.locator("#message .alert.error")).to_contain_text("Invalid username or password")
        t4()

        @check("5 Registration validates required fields")
        def t5():
            page.goto(BASE + "/register.html")
            page.click("button[type=submit]")
            expect(page.locator("#message .alert.error")).to_contain_text("required")
            page.fill("#username", "x"); page.fill("#email", "bad"); page.fill("#password", "short"); page.fill("#confirm", "short")
            page.click("button[type=submit]")
            expect(page.locator("#message .alert.error")).to_be_visible()
        t5()

        @check("3 Registration then student dashboard loads")
        def t3():
            page.goto(BASE + "/register.html")
            page.fill("#username", "newbie" + suffix); page.fill("#email", f"newbie{suffix}@example.com")
            page.fill("#password", "Passw0rd123"); page.fill("#confirm", "Passw0rd123")
            page.click("button[type=submit]")
            page.wait_for_url("**/dashboard.html")
            expect(page.locator("#welcome")).to_contain_text("newbie" + suffix)
            logout(page)
        t3()

        @check("18 Unauthenticated user is redirected from admin pages")
        def t18a():
            page.goto(BASE + "/admin.html")
            page.wait_for_url("**/login.html")
        t18a()

        login(page, STUDENT)
        page.wait_for_url("**/dashboard.html")

        @check("18 Student cannot use admin pages")
        def t18b():
            page.goto(BASE + "/admin.html")
            page.wait_for_url("**/dashboard.html")
        t18b()

        @check("6 Quiz list displays available quizzes")
        def t6():
            page.goto(BASE + "/quizzes.html")
            expect(page.locator(".quiz-card").first).to_be_visible()
            expect(page.locator("#quiz-list")).to_contain_text("Introduction to Networking")
        t6()

        @check("7 Quiz details display correctly")
        def t7():
            page.locator(".quiz-card", has_text="Introduction to Networking").get_by_text("View details").click()
            expect(page.locator("#quiz-title")).to_have_text("Introduction to Networking")
            expect(page.locator("#quiz-count")).to_have_text("3 questions")
        t7()

        @check("8-11 Take quiz: questions show, answers selectable, submit shows backend-graded result")
        def t8():
            page.click("#start-btn")
            expect(page.locator("#question-stage h2")).to_have_text("What does IP stand for?")
            expect(page.locator(".choice")).to_have_count(4)
            page.locator(".choice").nth(0).click()          # correct (Internet Protocol)
            expect(page.locator(".choice.selected")).to_have_count(1)
            page.click("#next-btn"); page.locator(".choice").nth(1).click()   # TCP, correct
            page.click("#next-btn"); page.locator(".choice").nth(0).click()   # Hub, wrong
            page.click("#submit-btn")
            page.wait_for_url("**/result.html?attempt=*")
            expect(page.locator("#r-score")).to_have_text("66.67%")
            expect(page.locator("#r-correct")).to_have_text("2")
            expect(page.locator("#r-incorrect")).to_have_text("1")
            expect(page.locator("#review .choice.right")).to_have_count(3)
        t8()

        @check("12 Attempt history displays correctly")
        def t12():
            page.goto(BASE + "/results.html")
            expect(page.locator("#history tbody tr").first).to_contain_text("Introduction to Networking")
            expect(page.locator("#history tbody tr").first).to_contain_text("66.67%")
        t12()

        @check("8 Correct answers are not exposed before submit (API)")
        def t8b():
            data = page.evaluate("fetch('/api/quizzes/1').then(r=>r.text())")
            assert "is_correct" not in data, "question API leaked is_correct"
        t8b()
        logout(page)

        login(page, ADMIN)
        page.wait_for_url("**/admin.html")

        @check("13 Admin dashboard displays correctly")
        def t13():
            expect(page.locator("body.admin")).to_have_count(1)
            expect(page.locator("#quiz-rows")).to_contain_text("Introduction to Networking")
        t13()

        title = "E2E Quiz " + suffix

        @check("14 Admin can create a quiz")
        def t14():
            page.goto(BASE + "/admin-quiz.html")
            page.fill("#title", title); page.fill("#description", "Created by browser test")
            page.click("button[type=submit]")
            page.wait_for_url("**/admin-questions.html?quiz=*")
        t14()

        @check("15 Admin can add questions")
        def t15():
            page.fill("#question_text", "2 + 2 = ?")
            for i, v in enumerate(["3", "4", "5", "6"]):
                page.locator(".choice-text").nth(i).fill(v)
            page.locator("#choice-rows input[type=radio]").nth(1).check()
            page.click("#save-question")
            expect(page.locator("#question-list")).to_contain_text("2 + 2 = ?")
            expect(page.locator("#question-list .pill.on")).to_have_count(1)
        t15()

        @check("16 Admin can edit quizzes")
        def t16():
            qid = page.url.split("quiz=")[1]
            page.goto(BASE + "/admin-quiz.html?id=" + qid)
            expect(page.locator("#title")).to_have_value(title)
            page.fill("#title", title + " edited"); page.click("button[type=submit]")
            expect(page.locator("#message .alert.ok")).to_be_visible()
        t16()

        @check("17 Admin can delete quizzes")
        def t17():
            page.goto(BASE + "/admin.html")
            row = page.locator("#quiz-rows tr", has_text=title + " edited")
            expect(row).to_have_count(1)
            row.get_by_text("Delete").click()
            expect(page.locator("#quiz-rows")).not_to_contain_text(title + " edited")
        t17()

        @check("13 Admin sees student results")
        def t13b():
            page.goto(BASE + "/admin-results.html")
            expect(page.locator("#result-rows")).to_contain_text("student1")
        t13b()
        browser.close()

    width = max(len(n) for n, *_ in RESULTS)
    for name, status, detail in RESULTS:
        print(f"{status}  {name.ljust(width)}  {detail}")
    failed = [r for r in RESULTS if r[1] != "PASS"]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
