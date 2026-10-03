from pathlib import Path


ROOT = Path(__file__).parents[1]
HTML = (ROOT / "client/index.html").read_text(encoding="utf-8")
JS = (ROOT / "client/app.js").read_text(encoding="utf-8")
CSS = (ROOT / "client/style.css").read_text(encoding="utf-8")


def test_guide_has_accessible_controls_and_replay_entry():
    required_ids = {
        "btn-guide-entry",
        "guide-layer",
        "guide-card",
        "guide-title",
        "guide-copy",
        "guide-skip",
        "guide-back",
        "guide-next",
    }
    for element_id in required_ids:
        assert f'id="{element_id}"' in HTML
    assert 'role="dialog"' in HTML
    assert 'aria-labelledby="guide-title"' in HTML
    assert 'aria-describedby="guide-copy"' in HTML


def test_guide_is_versioned_replayable_and_respects_reduced_motion():
    assert 'GUIDE_STORAGE_KEY = "shanhai-qixin:onboarding:v1"' in JS
    assert '$("btn-guide-entry").addEventListener("click"' in JS
    assert 'event.key === "Escape"' in JS
    assert "prefers-reduced-motion: reduce" in CSS
    assert 'window.addEventListener("resize", updateGuidePosition)' in JS


def test_guide_preview_cannot_create_runtime_records():
    guide_source = JS.split("// ============ 首次使用导引 ============", 1)[1].split(
        "// ============ 初始化 ============", 1
    )[0]
    assert 'target: \'.tab[data-tab="adjust"]\'' in guide_source
    assert 'route: "adjust"' not in guide_source
    assert 'api("/executions"' not in guide_source
    assert 'api("/feedback"' not in guide_source
    assert "导引预览 · 不计入历程" in HTML
