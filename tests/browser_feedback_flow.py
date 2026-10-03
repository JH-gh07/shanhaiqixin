"""Browser regression for returning to a fresh practice after feedback.

Run against the local web server with Python Playwright. API responses are
intercepted in the browser so this check never writes practice history.
"""

import os
from copy import deepcopy

from playwright.sync_api import sync_playwright


BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8000")
SKILL = "skill_movement_breathing_001"
AMBIENT = "M010_riverside-retreat-master.mp3"


def check(condition, label, detail=None):
    if not condition:
        raise AssertionError(f"{label}: {detail}")
    print(f"PASS {label}", flush=True)


class ApiFixture:
    def __init__(self):
        self.plan_calls = 0
        self.plans = 0
        self.executions = 0
        self.feedback_calls = 0
        self.feedback_bodies = []
        self.fail_next_plan = False
        self.fail_feedback = None
        self.execution = None

    def new_plan(self):
        self.plans += 1
        number = self.plans
        step = {
            "step_id": f"step-{number}", "skill_id": SKILL, "order": 1,
            "duration_sec": 120,
            "parameters": {
                "name": "基础慢呼吸", "breath_cycle_sec": 10,
                "ambient_file": AMBIENT, "ambient_volume_pct": 18,
                "breath_cues": True,
            },
        }
        return {
            "session_id": f"session-{number}", "execution_speed": 1,
            "planner": "rule", "time": {"shichen": "子时", "solar_term": "秋分"},
            "state": {"summary": "平和"},
            "plan": {
                "id": f"plan-{number}", "title": f"栖心方案 {number}",
                "summary": "呼吸练习", "steps": [step],
            },
        }

    def execution_snapshot(self):
        execution = deepcopy(self.execution)
        execution["steps"][0]["status"] = (
            "completed" if execution["status"] in ("cancelled", "completed")
            else execution["status"]
        )
        return execution

    def route(self, route):
        request = route.request
        path = request.url.split("/api/v1", 1)[1].split("?", 1)[0]
        method = request.method
        if path == "/plans/auto" and method == "POST":
            self.plan_calls += 1
            if self.fail_next_plan:
                self.fail_next_plan = False
                return route.fulfill(json={"success": False, "error": {"message": "方案暂时不可用"}})
            data = self.new_plan()
        elif path == "/executions" and method == "POST":
            body = request.post_data_json
            self.executions += 1
            number = self.executions
            check(body["plan_id"] == f"plan-{number}" and body["session_id"] == f"session-{number}",
                  "execution starts from the fresh plan and session", body)
            step = {**deepcopy(self.newest_step()), "status": "running", "result": None}
            self.execution = {
                "id": f"execution-{number}", "status": "running", "steps": [step],
                "current_step_id": step["step_id"], "current_step_elapsed_sec": 0,
                "current_step_duration_sec": 120, "elapsed_sec": 0,
                "total_duration_sec": 120, "progress": 0,
            }
            data = self.execution_snapshot()
        elif path.startswith("/executions/execution-") and path.endswith("/actions"):
            action = request.post_data_json["action"]
            if action == "stop":
                self.execution["status"] = "cancelled"
                self.execution["current_step_elapsed_sec"] = 18
                self.execution["elapsed_sec"] = 18
                self.execution["progress"] = .15
            elif action == "pause":
                self.execution["status"] = "paused"
            elif action == "resume":
                self.execution["status"] = "running"
            data = self.execution_snapshot()
        elif path.startswith("/executions/execution-") and method == "GET":
            data = self.execution_snapshot()
        elif path == "/feedback" and method == "POST":
            self.feedback_calls += 1
            body = request.post_data_json
            self.feedback_bodies.append(body)
            if self.fail_feedback == "network":
                self.fail_feedback = None
                return route.abort("failed")
            if self.fail_feedback == "server":
                self.fail_feedback = None
                return route.fulfill(json={"success": False, "error": {"message": "反馈保存失败"}})
            check(body["session_id"] == f"session-{self.executions}"
                  and body["plan_id"] == f"plan-{self.executions}"
                  and body["execution_id"] == f"execution-{self.executions}",
                  "feedback references the current practice only", body)
            data = {"feedback_id": f"feedback-{self.feedback_calls}", "skill_scores": {}}
        elif path in ("/home", "/history"):
            # The UI keeps its placeholders; no real session data is read.
            return route.fulfill(json={"success": False, "data": None})
        else:
            return route.fulfill(status=404, json={"success": False, "error": {"message": path}})
        route.fulfill(json={"success": True, "data": data})

    def newest_step(self):
        return {
            "step_id": f"step-{self.plans}", "skill_id": SKILL, "order": 1,
            "duration_sec": 120,
            "parameters": {
                "name": "基础慢呼吸", "breath_cycle_sec": 10,
                "ambient_file": AMBIENT, "ambient_volume_pct": 18,
                "breath_cues": True,
            },
        }

    def complete(self):
        self.execution["status"] = "completed"
        self.execution["current_step_elapsed_sec"] = 120
        self.execution["elapsed_sec"] = 120
        self.execution["progress"] = 1


def state(page):
    return page.evaluate("""() => ({
      sessionId, planId: plan?.id, execId,
      currentExecution: currentExecution?.status ?? null,
      visualSeconds, curStepId, pollTimer: Boolean(pollTimer),
      progressTimer: Boolean(progressTimer),
      immersiveRunning, audioPaused: document.querySelector('#im-player').paused,
      audioSrc: document.querySelector('#im-player').getAttribute('src'),
      feedbackVisible: !document.querySelector('#feedback-section').classList.contains('hidden'),
      planVisible: !document.querySelector('#adjust-plan').classList.contains('hidden'),
      submitHidden: document.querySelector('#btn-feedback').classList.contains('hidden')
    })""")


def start_and_finish(page, number):
    page.locator("#btn-plan-start").click()
    page.locator("#ritual-play").wait_for()
    idle = state(page)
    check(idle["currentExecution"] is None and idle["execId"] is None
          and idle["visualSeconds"] == 0 and idle["audioPaused"],
          f"round {number} opens idle at zero with no stale execution or sound", idle)
    page.locator("#ritual-play").click()
    page.wait_for_function("currentExecution?.status === 'running'")
    running = state(page)
    check(running["execId"] == f"execution-{number}", f"round {number} starts a new execution", running)
    page.locator('[data-action="finish"]').click()
    page.locator("#feedback-section").wait_for(state="visible", timeout=5000)
    check(page.locator("#btn-feedback").is_visible(), f"round {number} presents feedback")


def check_fresh_plan(page, number):
    page.locator("#btn-plan-start").wait_for(state="visible")
    now = state(page)
    check(now["sessionId"] == f"session-{number}" and now["planId"] == f"plan-{number}"
          and now["execId"] is None and now["currentExecution"] is None
          and now["curStepId"] is None and now["visualSeconds"] == 0,
          f"new plan {number} has fresh IDs and cleared practice state", now)
    check(now["planVisible"] and not now["feedbackVisible"] and now["submitHidden"]
          and now["audioPaused"] and not now["immersiveRunning"]
          and not now["pollTimer"] and not now["progressTimer"],
          f"new plan {number} shows preparation without sound or timers", now)


def main():
    fixture = ApiFixture()
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, channel="chrome")
        try:
            page = browser.new_page(viewport={"width": 430, "height": 932})
            page.route("**/api/v1/**", fixture.route)
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("dialog", lambda dialog: dialog.dismiss())
            page.goto(BASE_URL, wait_until="networkidle")
            page.evaluate("localStorage.setItem('shanhai-qixin:onboarding:v1', JSON.stringify({outcome:'completed'}))")
            page.reload(wait_until="networkidle")
            page.locator('.tab[data-tab="adjust"]').click()
            check_fresh_plan(page, 1)

            start_and_finish(page, 1)
            page.locator("#rating").focus()
            page.locator("#rating").press("End")
            page.locator(f'input[name="fb-{SKILL}"][value="like"]').check()
            fixture.fail_next_plan = True
            page.locator("#btn-feedback").click()
            page.locator("#btn-plan-retry").wait_for(state="visible", timeout=5000)
            failed_plan = state(page)
            check(fixture.feedback_calls == 1 and fixture.plan_calls == 2,
                  "feedback saves once before a failed next-plan request")
            check(failed_plan["execId"] is None and failed_plan["planId"] is None
                  and failed_plan["planVisible"] and not failed_plan["feedbackVisible"]
                  and failed_plan["submitHidden"],
                  "plan load failure leaves an independent retry without old feedback", failed_plan)
            check("反馈已记录" in page.locator("#adjust-message").inner_text(),
                  "saved feedback remains confirmed when next plan fails")
            check("方案暂时不可用" in page.locator("#adjust-plan").inner_text(),
                  "failed next-plan request has inline status")
            page.locator("#btn-plan-retry").click()
            check_fresh_plan(page, 2)
            check(fixture.feedback_calls == 1, "retrying plan does not resubmit saved feedback")

            start_and_finish(page, 2)
            page.locator("#rating").focus()
            page.locator("#rating").press("Home")
            page.locator("#rating").press("ArrowRight")
            selected = page.locator(f'input[name="fb-{SKILL}"][value="too_strong"]')
            selected.check()
            fixture.fail_feedback = "server"
            page.locator("#btn-feedback").click()
            page.wait_for_function("!document.querySelector('#btn-feedback').disabled")
            check(state(page)["feedbackVisible"] and selected.is_checked()
                  and page.locator("#rating").input_value() == "2",
                  "server failure keeps feedback selections and rating")
            check("反馈保存失败" in page.locator("#feedback-message").inner_text(),
                  "server failure displays inline error")

            fixture.fail_feedback = "network"
            page.locator("#btn-feedback").click()
            page.wait_for_function("!document.querySelector('#btn-feedback').disabled")
            check(state(page)["feedbackVisible"] and selected.is_checked()
                  and page.locator("#rating").input_value() == "2",
                  "network failure also preserves the feedback form")
            check(page.locator("#feedback-message").inner_text().strip(),
                  "network failure displays inline error")

            # A real button receives two clicks in one event turn; the pending
            # guard must let only the first dispatch a feedback POST.
            previous = fixture.feedback_calls
            page.evaluate("""() => {
              const button = document.querySelector('#btn-feedback');
              button.click(); button.click();
            }""")
            check_fresh_plan(page, 3)
            check(fixture.feedback_calls == previous + 1,
                  "rapid repeated submit clicks create one POST", fixture.feedback_bodies)
            last_body = fixture.feedback_bodies[-1]
            check(last_body["rating"] == 2 and last_body["skill_feedback"] == [
                {"skill_id": SKILL, "result": "too_strong"}],
                "successful retry sends retained feedback selections", last_body)

            page.locator("#btn-plan-start").click()
            page.locator("#ritual-play").click()
            page.wait_for_function("currentExecution?.status === 'running'")
            fixture.complete()
            page.wait_for_function("currentExecution?.status === 'completed' && !immersiveRunning")
            page.locator('[data-action="leave-immersive"]').click()
            page.locator('.tab[data-tab="home"]').click()
            page.wait_for_timeout(1400)
            check(page.locator('.tab[data-tab="home"]').get_attribute("class").find("active") >= 0
                  and not page.locator("#btn-feedback").is_visible(),
                  "natural completion does not expose feedback action on home tab")
            page.locator('.tab[data-tab="adjust"]').click()
            page.locator("#feedback-section").wait_for(state="visible")
            check(page.locator("#btn-feedback").is_visible(),
                  "feedback remains available after returning to adjust tab")
            page.locator("#btn-feedback").click()
            check_fresh_plan(page, 4)
            check(not errors, "no uncaught browser errors", errors)
            page.close()
        finally:
            browser.close()


if __name__ == "__main__":
    main()
