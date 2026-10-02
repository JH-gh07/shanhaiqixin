"use strict";

const API = "/api/v1";

const SKILL_NAMES = {
  skill_sound_relax_001: "五音音景",
  skill_movement_breathing_001: "道家呼吸调息",
  skill_aroma_relax_001: "和香空间香氛",
};

const SCENES = {
  late_night_home: { goal: "relax", energy: 2, tension: 4, scene_type: "home", duration_min: 10, audio: true, display: true, diffuser: true },
  afternoon_office: { goal: "refresh", energy: 2, tension: 3, scene_type: "office", duration_min: 8, audio: true, display: true, diffuser: false },
  morning_hotel: { goal: "refresh", energy: 3, tension: 2, scene_type: "hotel", duration_min: 6, audio: true, display: true, diffuser: true },
};

let sessionId = null;
let plan = null;
let execId = null;
let pollTimer = null;
let currentFeedback = {};

const $ = (id) => document.getElementById(id);

async function api(path, method = "GET", body = null) {
  const opts = { method, headers: { "Content-Type": "application/json" } };
  if (body) opts.body = JSON.stringify(body);
  const resp = await fetch(API + path, opts);
  return resp.json();
}

function fmtDur(sec) {
  if (sec >= 60) return `${Math.round(sec / 60)} 分钟`;
  return `${sec} 秒`;
}

function showSection(id) {
  ["scene-section", "plan-section", "exec-section", "feedback-section"].forEach((s) => {
    $(s).classList.toggle("hidden", s !== id);
  });
}

function setButtons({ plan = false, execute = false, feedback = false }) {
  $("btn-plan").classList.toggle("hidden", !plan);
  $("btn-execute").classList.toggle("hidden", !execute);
  $("btn-feedback").classList.toggle("hidden", !feedback);
}

// ---------- form ----------
function readState() {
  return {
    goal: $("goal").value,
    energy: +$("energy").value,
    tension: +$("tension").value,
    scene_type: $("scene_type").value,
    duration_min: +$("duration_min").value,
    devices: {
      audio: $("dev_audio").checked,
      display: $("dev_display").checked,
      diffuser: $("dev_diffuser").checked,
    },
  };
}

function applyState(s) {
  $("goal").value = s.goal;
  $("energy").value = s.energy; $("energy-val").textContent = s.energy;
  $("tension").value = s.tension; $("tension-val").textContent = s.tension;
  $("scene_type").value = s.scene_type;
  $("duration_min").value = s.duration_min;
  $("dev_audio").checked = s.audio;
  $("dev_display").checked = s.display;
  $("dev_diffuser").checked = s.diffuser;
}

document.querySelectorAll(".scene").forEach((btn) => {
  btn.addEventListener("click", () => applyState(SCENES[btn.dataset.scene]));
});
$("energy").addEventListener("input", (e) => ($("energy-val").textContent = e.target.value));
$("tension").addEventListener("input", (e) => ($("tension-val").textContent = e.target.value));
$("rating").addEventListener("input", (e) => ($("rating-val").textContent = e.target.value));

// ---------- plan ----------
$("btn-plan").addEventListener("click", async () => {
  $("btn-plan").disabled = true;
  $("btn-plan").textContent = "生成中…";
  try {
    const ctxRes = await api("/context", "POST", readState());
    if (!ctxRes.success) return alert(JSON.stringify(ctxRes.error));
    const context = ctxRes.data.context;
    sessionId = ctxRes.data.session_id;

    const planRes = await api("/plans", "POST", { context_id: context.id, session_id: sessionId });
    if (!planRes.success) return alert(JSON.stringify(planRes.error));
    plan = planRes.data.plan;

    renderPlan(plan, planRes.data.planner, planRes.data.protocol_result, context);
    showSection("plan-section");
    setButtons({ execute: true });
    $("plan-section").scrollIntoView({ behavior: "smooth" });
  } finally {
    $("btn-plan").disabled = false;
    $("btn-plan").textContent = "生成调摄方案";
  }
});

function renderPlan(plan, planner, pr, context) {
  $("plan-planner").textContent = planner === "llm" ? "LLM 编排" : "规则编排";
  $("plan-title").textContent = plan.title;
  $("plan-summary").textContent = plan.summary;

  $("protocol-info").innerHTML =
    `<strong>时辰/节气：</strong>${context.time.period} · ${context.time.solar_term} · ${context.time.traditional_period}<br>` +
    `<strong>命中 Protocol：</strong>${pr.matched_protocols.join("、")}<br>` +
    `<strong>偏好：</strong>${pr.prefer.join("、")} &nbsp; <strong>避免：</strong>${(pr.avoid.length ? pr.avoid.join("、") : "—")}`;

  $("plan-steps").innerHTML = "";
  plan.steps.forEach((s) => {
    const li = document.createElement("li");
    const skillName = SKILL_NAMES[s.skill_id] || s.skill_id;
    li.innerHTML =
      `<div class="step-head"><span class="step-name">${skillName}</span><span class="step-dur">${fmtDur(s.duration_sec)}</span></div>` +
      `<div class="step-detail">${stepDetail(s)}</div>`;
    $("plan-steps").appendChild(li);
  });
}

function stepDetail(s) {
  const p = s.parameters || {};
  if (s.skill_id === "skill_sound_relax_001") return `曲目 ${p.name || p.track_id} · 音量 ${p.volume_pct}% · 强度 ${p.intensity_pct}%`;
  if (s.skill_id === "skill_movement_breathing_001") return `${p.name || ""} · 呼吸节奏 ${p.breath_cycle_sec}s`;
  if (s.skill_id === "skill_aroma_relax_001") return `${p.name || ""} · 强度 ${p.intensity_pct}%`;
  return JSON.stringify(p);
}

// ---------- execution ----------
$("btn-execute").addEventListener("click", async () => {
  // iOS 音频解锁：在用户手势内预初始化 audio 元素
  const player = $("player");
  player.muted = true;
  player.play().catch(() => {});
  player.pause();
  player.muted = false;

  $("btn-execute").disabled = true;
  $("btn-execute").textContent = "执行中…";
  const res = await api("/executions", "POST", { plan_id: plan.id, session_id: sessionId, speed: 60 });
  if (!res.success) {
    $("btn-execute").disabled = false;
    $("btn-execute").textContent = "开始执行";
    return alert(JSON.stringify(res.error));
  }
  execId = res.data.execution_id;
  $("player").pause();
  showSection("exec-section");
  setButtons({});
  $("exec-section").scrollIntoView({ behavior: "smooth" });
  poll();
});

function poll() {
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = setInterval(async () => {
    const res = await api(`/executions/${execId}`);
    if (!res.success) return;
    renderExecution(res.data);
    if (res.data.status === "completed") {
      clearInterval(pollTimer);
      onExecutionDone();
    }
  }, 800);
}

function renderExecution(ex) {
  $("exec-status").textContent = ex.status;
  $("progress-bar").style.width = `${Math.round((ex.progress || 0) * 100)}%`;

  $("exec-steps").innerHTML = "";
  ex.steps.forEach((s) => {
    const li = document.createElement("li");
    const skillName = SKILL_NAMES[s.skill_id] || s.skill_id;
    const icon = s.status === "completed" ? "✓" : s.status === "running" ? "●" : "○";
    li.innerHTML =
      `<div class="step-head"><span class="step-name"><span class="step-status ${s.status}">${icon}</span>${skillName}</span><span class="step-dur">${s.status === "running" ? "进行中" : s.status}</span></div>`;
    $("exec-steps").appendChild(li);

    if (s.skill_id === "skill_sound_relax_001" && s.status === "running" && s.result && s.result.file) {
      const player = $("player");
      player.src = `/media/music/${encodeURIComponent(s.result.file)}`;
      player.volume = (s.result.volume_pct || 40) / 100;
      player.play().catch(() => {});
    }
  });
}

function onExecutionDone() {
  $("player").pause();
  showSection("feedback-section");
  setButtons({ feedback: true });
  buildFeedbackForm();
  $("feedback-section").scrollIntoView({ behavior: "smooth" });
}

// ---------- feedback ----------
function buildFeedbackForm() {
  currentFeedback = {};
  const box = $("skill-feedback");
  box.innerHTML = "";
  plan.steps.forEach((s) => {
    const skillName = SKILL_NAMES[s.skill_id] || s.skill_id;
    const row = document.createElement("div");
    row.className = "fb-row";
    row.innerHTML = `<span>${skillName}</span>`;
    ["喜欢", "不喜欢", "太强", "太弱", "跳过"].forEach((label, i) => {
      const key = ["like", "dislike", "too_strong", "too_weak", "skip"][i];
      const lab = document.createElement("label");
      lab.innerHTML = `<input type="radio" name="fb-${s.skill_id}" value="${key}"> ${label}`;
      lab.addEventListener("change", () => { currentFeedback[s.skill_id] = key; });
      row.appendChild(lab);
    });
    box.appendChild(row);
  });
}

$("btn-feedback").addEventListener("click", async () => {
  const skill_feedback = Object.entries(currentFeedback).map(([skill_id, result]) => ({ skill_id, result }));
  $("btn-feedback").disabled = true;
  const res = await api("/feedback", "POST", {
    session_id: sessionId,
    plan_id: plan.id,
    execution_id: execId,
    rating: +$("rating").value,
    completion: 1.0,
    skill_feedback,
  });
  if (res.success) {
    $("btn-feedback").textContent = "已记录 · 感谢体验 🎋";
    alert("反馈已记录，感谢体验 🎋");
  }
});
