"""Real-browser regression for recommendation identity and stale responses.

Run with BROWSER_BASE_URL pointing to an isolated OPC_LLM_PROVIDER=rule server.
The normal unit-test suite skips this optional browser integration check.
"""
import os

import pytest


BASE_URL = os.environ.get("BROWSER_BASE_URL")
pytestmark = pytest.mark.skipif(not BASE_URL, reason="set BROWSER_BASE_URL for the browser integration check")


def snapshot(page):
    return page.evaluate("""() => ({
        plan: plan?.id ?? null, recommendation: recommendedPlanId,
        context: recommendedContextKey, session: sessionId,
        execution: execId, status: currentExecution?.status ?? null,
        planLoading
    })""")


def home_rows(page):
    return page.locator("#p-steps .step").evaluate_all("""rows => rows.map(row => [
        row.querySelector('.step-name').textContent,
        row.querySelector('.step-dur').textContent
    ])""")


def plan_rows(page):
    return page.locator(".plan-timeline .step-head").evaluate_all("""rows => rows.map(row => [
        row.querySelector('h3').textContent, row.querySelector('span').textContent
    ])""")


def go_home(page):
    page.locator('.tab[data-tab="home"]').click()


def open_demo(page):
    page.locator('.tab[data-tab="me"]').click()
    page.locator('#btn-demo-entry').click()
    page.locator('#dm-modes .mode-option').first.wait_for()


def change_scene(page, scene):
    previous = snapshot(page)['recommendation']
    page.locator(f'[data-demo-scene="{scene}"]').click()
    page.wait_for_function("old => recommendedPlanId && recommendedPlanId !== old", arg=previous)
    page.locator('#btn-demo-back').click()


def test_home_and_practice_share_recommendation_and_resist_stale_responses():
    from playwright.sync_api import sync_playwright

    errors = []
    plan_bodies = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, channel="chrome")
        try:
            page = browser.new_page(viewport={"width": 430, "height": 932})
            page.add_init_script("localStorage.setItem('shanhai-qixin:onboarding:v1', JSON.stringify({outcome:'completed'}))")
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('request', lambda req: plan_bodies.append(req.post_data_json)
                    if req.method == 'POST' and req.url.endswith('/plans/auto') else None)
            page.goto(BASE_URL, wait_until='networkidle')
            page.wait_for_function('Boolean(recommendedPlanId)')
            initial = snapshot(page)
            rows = home_rows(page)
            assert rows
            page.locator('#btn-start').click()
            page.locator('#btn-plan-start').wait_for()
            assert snapshot(page)['plan'] == initial['recommendation']
            assert plan_bodies[-1] == {'plan_id': initial['recommendation']}
            assert plan_rows(page) == rows
            print('PASS home and practice share identity, order, capability names and duration', flush=True)

            open_demo(page)
            change_scene(page, 'office')
            updated = snapshot(page)
            assert updated['plan'] is None and updated['session'] is None
            go_home(page)
            rows = home_rows(page)
            page.locator('#btn-start').click()
            page.locator('#btn-plan-start').wait_for()
            assert snapshot(page)['plan'] == updated['recommendation']
            assert plan_rows(page) == rows
            print('PASS Demo discards the unstarted plan and uses the updated recommendation', flush=True)

            # Hold a completed old home response until a newer world and home
            # request have rendered. This exercises network ordering, not timers.
            held = []
            def hold_home(route):
                if not held:
                    held.append((route, route.fetch()))
                else:
                    route.continue_()
            page.route('**/api/v1/home', hold_home)
            page.evaluate('void loadHome()')
            page.wait_for_function('homeRequestVersion > 0')
            page.wait_for_timeout(100)
            assert held
            old_id = snapshot(page)['recommendation']
            assert page.request.post(BASE_URL + '/api/v1/demo/time/advance', data={'hours': 3}).json()['success']
            page.evaluate('loadHome()')
            newer = snapshot(page)
            assert newer['recommendation'] != old_id
            held[0][0].fulfill(response=held[0][1])
            page.wait_for_timeout(100)
            assert snapshot(page)['recommendation'] == newer['recommendation']
            page.unroute('**/api/v1/home', hold_home)
            print('PASS an older home response cannot overwrite newer advice', flush=True)

            # Hold an old /plans/auto result across another Demo update, then
            # deliver it after the latest plan has loaded.
            held_plan = []
            def hold_auto(route):
                if not held_plan:
                    held_plan.append((route, route.fetch()))
                else:
                    route.continue_()
            page.route('**/api/v1/plans/auto', hold_auto)
            go_home(page)
            page.locator('#btn-start').click()
            page.wait_for_timeout(100)
            assert held_plan
            open_demo(page)
            change_scene(page, 'hotel')
            go_home(page)
            rows = home_rows(page)
            newest = snapshot(page)['recommendation']
            page.locator('#btn-start').click()
            page.locator('#btn-plan-start').wait_for()
            assert snapshot(page)['plan'] == newest
            held_plan[0][0].fulfill(response=held_plan[0][1])
            page.wait_for_timeout(100)
            assert snapshot(page)['plan'] == newest
            assert plan_rows(page) == rows
            page.unroute('**/api/v1/plans/auto', hold_auto)
            print('PASS an old plan response cannot replace the latest plan', flush=True)

            page.locator('#btn-plan-start').click()
            page.locator('#ritual-play').click()
            page.wait_for_function("currentExecution?.status === 'running'")
            running = snapshot(page)
            page.locator('[data-action="leave-immersive"]').click()
            page.wait_for_function("currentExecution?.status === 'paused'")
            open_demo(page)
            change_scene(page, 'home_bedroom')
            preserved = snapshot(page)
            assert preserved['plan'] == running['plan']
            assert preserved['execution'] == running['execution']
            assert preserved['recommendation'] != running['recommendation']
            go_home(page)
            assert page.locator('#btn-start').inner_text() == '返回本次调摄'
            before = len(plan_bodies)
            page.locator('#btn-start').click()
            assert snapshot(page)['execution'] == running['execution']
            assert len(plan_bodies) == before
            print('PASS active practice is preserved and home returns to it', flush=True)
            assert errors == [], errors
        finally:
            browser.close()
