"use strict";

const API = "/api/v1";

const SKILL_NAMES = {
  skill_sound_relax_001: "舒缓音景",
  skill_movement_breathing_001: "吐纳调息",
  skill_aroma_relax_001: "柔和香氛",
  skill_food_seasonal_001: "节气食养",
  skill_light_ambient_001: "环境调摄",
};

const SCENES = {
  late_night_home: { goal: "relax", energy: 2, tension: 4, scene_type: "home", duration_min: 10, audio: true, display: true, diffuser: true },
  afternoon_office: { goal: "refresh", energy: 2, tension: 3, scene_type: "office", duration_min: 8, audio: true, display: true, diffuser: false },
  morning_hotel: { goal: "refresh", energy: 3, tension: 2, scene_type: "hotel", duration_min: 6, audio: true, display: true, diffuser: true },
};

let sessionId = null, plan = null, execId = null, pollTimer = null, currentFeedback = {}, currentExecution = null;
let recommendedPlanId = null, recommendedContextKey = null;
let planLoading = false, feedbackSubmitting = false, completionTimeout = null;
let homeRequestVersion = 0, planRequestVersion = 0, recommendationCanStart = false;

const $ = (id) => document.getElementById(id);

function updateHomeStartButton() {
  $("btn-start").disabled = !currentExecution && (!recommendedPlanId || !recommendationCanStart);
  $("btn-start").textContent = currentExecution ? "返回本次调摄" : !recommendedPlanId ? "正在准备建议…" : recommendationCanStart ? "开始调摄" : "暂无可用方案";
}

function invalidatePendingPlan() {
  if (currentExecution || executionControlPending) return;
  ++planRequestVersion;
  planLoading = false;
  plan = null;
  sessionId = null;
  execId = null;
  if (!$("immersive-overlay").classList.contains("hidden")) leaveImmersive(false);
  $("adjust-plan").innerHTML = '<div class="empty"><p>当前状态已变化，请重新获取方案。</p><button id="btn-plan-retry" class="plan-primary">重新获取方案</button></div>';
}

async function api(path, method = "GET", body = null) {
  const opts = { method, headers: { "Content-Type": "application/json" } };
  if (body) opts.body = JSON.stringify(body);
  try {
    const resp = await fetch(API + path, opts);
    return await resp.json();
  } catch (_error) {
    return {
      success: false,
      data: null,
      error: { code: "NETWORK_ERROR", message: "无法连接本地服务，请刷新页面后重试。" },
    };
  }
}

// ============ Tab 切换 ============
/**
 * 切换标签页功能
 * @param {string} tab - 要切换到的标签页标识符
 */
function switchTab(tab) {
  // 检查是否处于沉浸式模式，如果是则退出
  if (!$("immersive-overlay").classList.contains("hidden")) leaveImmersive();
  // 隐藏所有视图
  document.querySelectorAll(".view").forEach((v) => v.classList.add("hidden"));
  const target = $("view-" + tab);
  target.classList.remove("hidden");
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === tab));
  target.scrollTo(0, 0);
  window.scrollTo(0, 0);
  if (tab !== "adjust") setActionbar({});
  else if (!$("feedback-section").classList.contains("hidden")) setActionbar({ feedback: true });
  if (tab === "adjust" && !plan) loadAdjustPlan();
  if (tab === "history") loadHistory();
}
document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => switchTab(t.dataset.tab)));

// ============ 首页 ============
async function loadHome() {
  const version = ++homeRequestVersion;
  try {
    const res = await api("/home");
    if (version !== homeRequestVersion || !res.success) return null;
    const d = res.data;

    recommendedPlanId = d.plan.id;
    recommendedContextKey = d.plan.context_key;
    recommendationCanStart = d.plan.can_start;
    if (plan && plan.id !== recommendedPlanId) invalidatePendingPlan();
    updateHomeStartButton();

    $("t-ganzhi").textContent = `${d.time.ganzhi} · ${d.time.lunar}`;
    $("t-date").textContent = d.time.date;
    $("t-term").textContent = d.time.solar_term;
    $("t-meaning").textContent = d.time.term_meaning;
    $("t-shichen").textContent = d.time.shichen;

    $("w-src").textContent = d.watch.source;
    $("w-updated").textContent = d.watch.updated_at;
    renderMetrics(d.watch.metrics);

    $("s-summary").textContent = d.state.summary;
    $("s-detail").textContent = d.state.detail;

    $("p-title").textContent = d.plan.title;
    $("p-updated").textContent = d.plan.updated_at;
    $("p-advice").textContent = d.plan.advice;
    $("p-prefer").textContent = d.plan.prefer.join(" · ");
    $("p-avoid").textContent = d.plan.avoid.join(" · ");
    renderSteps(d.plan.steps);
    buildWhyDetail(d);
    renderRecent(d.recent);
    return d;
  } catch (e) { return null; }
}

function renderMetrics(metrics) {
  const box = $("metrics");
  box.innerHTML = "";
  metrics.forEach((m) => {
    const row = document.createElement("div");
    row.className = "metric";
    const val = m.unit ? `${m.value} <span class="unit">${m.unit}</span>` : m.value.toLocaleString();
    row.innerHTML =
      `<div class="metric-top"><span class="metric-key">${m.key}</span><span class="metric-val">${val}</span></div>` +
      `<div class="metric-bar"><span class="center"></span><span class="marker ${m.bias}" style="left:50%"></span></div>` +
      `<div class="metric-judge">${m.judge}</div>`;
    box.appendChild(row);

    const marker = row.querySelector(".marker");
    requestAnimationFrame(() => { marker.style.left = barPos(m.value, m.baseline) + "%"; });
  });
}

function barPos(value, baseline) {
  const ratio = (value - baseline) / baseline;
  return Math.round(Math.max(10, Math.min(90, 50 + ratio * 100)));
}

function renderSteps(steps) {
  const box = $("p-steps");
  box.innerHTML = "";
  steps.forEach((s) => {
    const div = document.createElement("div");
    div.className = "step";
    div.innerHTML = `<span class="step-name">${esc(s.display_name || s.name)}</span><span class="step-dur">${fmtDur(s.duration_sec)}</span>`;
    box.appendChild(div);
  });
}

function buildWhyDetail(d) {
  const evidence = d.plan.evidence || { basis: [], sources: [], logic: "" };
  const basis = evidence.basis.map((item) =>
    `<div class="basis-row"><span>${esc(item.label)}</span><strong>${esc(item.value)}</strong></div>`
  ).join("");
  const sources = evidence.sources.length ? evidence.sources.map((source) =>
    `<article class="source-item"><div class="source-role">${esc(source.role)}</div><h4>${esc(source.title)}</h4><div class="source-locator">${esc(source.locator)} · ${esc(source.source_id)}</div><blockquote>${esc(source.quote)}</blockquote></article>`
  ).join("") : `<p class="evidence-empty">本地文献索引当前不可用；本次仅显示已命中的规则，不生成不可定位的引用。</p>`;
  $("why-detail").innerHTML =
    `<section class="evidence-section"><h3>当前依据</h3>${basis}</section>` +
    `<section class="evidence-section"><h3>文献来源</h3>${sources}</section>` +
    `<section class="evidence-section"><h3>建议逻辑</h3><p class="logic-copy">${esc(evidence.logic)}</p><p class="evidence-note">${esc(evidence.note || "")}</p></section>`;
  $("why-detail").classList.add("hidden");
  $("btn-why").setAttribute("aria-expanded", "false");
  $("btn-why").innerHTML = `查看依据 <span class="chev">⌄</span>`;
}

$("btn-why").addEventListener("click", () => {
  const detail = $("why-detail");
  const opening = detail.classList.contains("hidden");
  detail.classList.toggle("hidden", !opening);
  $("btn-why").setAttribute("aria-expanded", String(opening));
  $("btn-why").innerHTML = `${opening ? "收起依据" : "查看依据"} <span class="chev">${opening ? "⌃" : "⌄"}</span>`;
});
$("btn-start").addEventListener("click", () => switchTab("adjust"));

// ============ 近期变化 + 历程 ============
function drawTrend(svgId, data, showFatigue) {
  const svg = document.getElementById(svgId);
  if (!svg || !data) return;
  const w = svg.viewBox.baseVal.width, h = svg.viewBox.baseVal.height;
  const pad = 8, padY = 10, n = data.length;
  const x = (i) => pad + (i / (n - 1)) * (w - pad * 2);
  const y = (v) => h - padY - v * (h - padY * 2);
  const line = (key) => {
    let drawing = false;
    return data.map((d, i) => {
      if (d[key] == null) { drawing = false; return ""; }
      const command = drawing ? "L" : "M";
      drawing = true;
      return `${command}${x(i).toFixed(1)},${y(d[key]).toFixed(1)}`;
    }).join(" ");
  };
  const parts = [];
  if (showFatigue) parts.push(`<path d="${line("fatigue")}" fill="none" stroke="#8c5a3c" stroke-width="2" stroke-dasharray="5 4" stroke-linecap="round" stroke-linejoin="round"/>`);
  parts.push(`<path d="${line("recovery")}" fill="none" stroke="#3d5a52" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>`);
  parts.push(data.map((d, i) => d.recovery == null ? "" : `<circle cx="${x(i).toFixed(1)}" cy="${y(d.recovery).toFixed(1)}" r="2.6" fill="#3d5a52"/>`).join(""));
  parts.push(data.map((d, i) => `<text x="${x(i).toFixed(1)}" y="${h - 1}" font-size="8" fill="#8a8478" text-anchor="middle">${d.label}</text>`).join(""));
  svg.innerHTML = parts.join("");
}

function renderRecent(recent) {
  if (!recent) return;
  $("rs-sessions").textContent = recent.week_stats.sessions;
  $("rs-duration").textContent = recent.week_stats.duration_min;
  $("rs-rating").textContent = recent.week_stats.avg_rating ?? "—";
  $("frequent").textContent = recent.frequent.length ? "最近较常使用：" + recent.frequent.join(" · ") : "完成一次调摄后，这里会显示你的常用方式。";
  drawTrend("trend-svg", recent.trend, false);
}

async function loadHistory() {
  try {
    const res = await api("/history");
    if (!res.success) return;
    const d = res.data;
    drawTrend("history-trend", d.trend, true);
    $("h-sessions").textContent = d.week_stats.sessions;
    $("h-duration").textContent = d.week_stats.duration_min;
    $("h-rating").textContent = d.week_stats.avg_rating ?? "—";
    renderRecords(d.records);
  } catch (e) {}
}

function renderRecords(records) {
  const box = $("records");
  box.innerHTML = "";
  if (!records.length) {
    box.innerHTML = `<div class="records-empty">还没有真实调摄记录<br><small>开始一次调摄后，完成、中途结束和反馈都会记录在这里。</small></div>`;
    return;
  }
  records.forEach((r) => {
    const div = document.createElement("div");
    div.className = "record";
    div.innerHTML =
      `<div class="record-top"><span class="record-title">${r.title}</span><span class="record-date">${r.date_label}</span></div>` +
      `<div class="record-skills">${r.skills.join(" · ")}</div>` +
      `<div class="record-meta"><span class="record-status ${r.status}">${esc(r.status_label)}</span><span>${r.duration_min} min</span><span>${r.rating == null ? "未反馈" : `${"★".repeat(r.rating)} ${r.rating}`}</span></div>`;
    div.addEventListener("click", () => openDetail(r.id));
    box.appendChild(div);
  });
}

async function openDetail(id) {
  const res = await api(`/history/${id}`);
  if (!res.success) return;
  const d = res.data;
  const kv = (k, v) => `<div class="kv"><span class="k">${k}</span><span class="v">${v}</span></div>`;
  const feedback = d.feedback
    ? kv("总体评分", `${d.feedback.rating} / 5`) + kv("完成比例", `${Math.round(d.feedback.completion * 100)}%`)
    : kv("反馈", "尚未提交");
  $("detail-body").innerHTML =
    `<div class="detail-hero"><div class="detail-title">${esc(d.title)}</div><div class="detail-date">${esc(d.date_label)} · ${esc(d.datetime)}</div><div class="detail-status ${d.status}">${esc(d.status_label)}</div></div>` +
    `<div class="detail-block-title">本次依据</div>` +
    kv("目标", esc(d.context.goal || "—")) + kv("场景", esc(d.context.scene || "—")) + kv("精力", d.context.energy == null ? "—" : `${d.context.energy} / 5`) + kv("紧张", d.context.tension == null ? "—" : `${d.context.tension} / 5`) +
    `<div class="detail-block-title">本次调摄</div>` +
    d.skills.map((s) => kv(s.name, s.duration)).join("") +
    kv("实际用时", `${d.duration_min} min`) + kv("完成进度", `${Math.round(d.execution.progress * 100)}%`) +
    `<div class="detail-block-title">你的反馈</div>` +
    feedback;
  $("detail-overlay").classList.remove("hidden");
}

$("btn-view-all").addEventListener("click", () => switchTab("history"));
$("btn-back").addEventListener("click", () => $("detail-overlay").classList.add("hidden"));

// ============ 调摄流程（系统自动生成方案，无需用户配置） ============
$("rating").addEventListener("input", (e) => ($("rating-val").textContent = e.target.value));

function fmtDur(sec) { return sec >= 60 ? `${Math.round(sec / 60)} 分钟` : `${sec} 秒`; }

function adjustSections(show) {
  ["scene-section", "plan-section", "exec-section", "feedback-section"].forEach((s) => {
    const el = $(s);
    if (el) el.classList.toggle("hidden", s !== show);
  });
  const planBox = $("adjust-plan");
  if (planBox) planBox.classList.toggle("hidden", show === "feedback-section");
}
function setActionbar({ execute = false, feedback = false }) {
  $("btn-execute").classList.toggle("hidden", !execute);
  $("btn-feedback").classList.toggle("hidden", !feedback);
}

// ============ 沉浸式调摄（shanhai-qixin 移植） ============
const ICON_PATHS = {
  back: '<path d="M15 18l-6-6 6-6"/>', play: '<path d="M8 5v14l11-7z"/>', pause: '<path d="M6 5h4v14H6zM14 5h4v14h-4z"/>',
  next: '<path d="M6 5l8 7-8 7zM16 5v14"/>', previous: '<path d="M18 5l-8 7 8 7zM8 5v14"/>',
  check: '<path d="M20 6L9 17l-5-5"/>', settings: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M19.1 4.9L17 7M7 17l-2.1 2.1"/>',
  sound: '<path d="M11 5L6 9H2v6h4l5 4zM15.5 8.5a5 5 0 010 7M18.5 5.5a9 9 0 010 13"/>',
  leaf: '<path d="M5 20c0-8 6-14 14-14 0 8-6 14-14 14zM5 20c3-6 7-10 12-12"/>', chevron: '<path d="M9 18l6-6-6-6"/>',
  breath: '<circle cx="12" cy="12" r="4"/>', spark: '<path d="M12 2l2 6 6 2-6 2-2 6-2-6-6-2 6-2z"/>',
  activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>', scent: '<path d="M12 3c2 4-4 6-2 11M12 3c4 3-2 7 0 11"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/>', cup: '<path d="M4 8h12v6a5 5 0 01-5 5H9a5 5 0 01-5-5zM16 9h2a3 3 0 010 6h-2"/>',
  light: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M19.1 4.9l-1.4 1.4M6.3 17.7l-1.4 1.4"/>',
};
function icon(name, cls) { return `<svg class="icon ${cls || ""}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON_PATHS[name] || ICON_PATHS.spark}</svg>`; }
function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }
function fmtTimer(sec) { sec = Math.max(0, Math.floor(sec)); return `${String(Math.floor(sec / 60)).padStart(2, "0")}:${String(sec % 60).padStart(2, "0")}`; }

const RITUALS = {
  breath: { label: "呼吸调息", en: "呼吸 · 安于此刻", title: "一呼一吸，回到自己", copy: "不用刻意深呼吸，让节奏轻一点。", icon: "breath", skill: "skill_movement_breathing_001", minutes: 3, note: "坐稳，肩颈放松。吸气与呼气自然衔接，不屏息；不舒服时随时停止。" },
  sound: { label: "五音音景", en: "五音 · 寻一处静", title: "把喧嚣，留在山海之外", copy: "一段柔和的音景，陪你慢慢安静。", icon: "sound", skill: "skill_sound_relax_001", minutes: 5, note: "先从低音量开始，以听觉舒适为准。五音是文化入口，不作调式或临床效果判断。" },
  movement: { label: "静坐功法", en: "静坐 · 身随心安", title: "身有所安，心有所栖", copy: "坐稳、沉肩、松开，不必用力。", icon: "activity", skill: "skill_movement_stillness_001", minutes: 3, note: "当前为坐姿放松引导，不含动作识别。避免疼痛、强行拉伸或屏息。" },
  aroma: { label: "和香香道", en: "和香 · 一点留白", title: "一缕轻香，一点留白", copy: "让清淡的气息，陪伴一段安静。", icon: "scent", skill: "skill_aroma_relax_001", minutes: 3, note: "当前只提供视觉与设备模拟。保持通风；香味敏感时跳过。" },
  time: { label: "顺时调摄", en: "顺时 · 随日而行", title: "顺着时光，慢慢歇一会", copy: "此刻的节奏，也可以温柔一点。", icon: "clock", skill: "skill_time_rest_001", minutes: 3, note: "按北京时间显示时辰，提供日常休息提醒。" },
  food: { label: "节气食养", en: "食养 · 温润此刻", title: "一杯温水，照顾此刻", copy: "从日常的小事，温柔照顾自己。", icon: "cup", skill: "skill_food_seasonal_001", minutes: 2, note: "按口渴程度少量饮水。不提供草药配方或自动购买。" },
  light: { label: "光与空间", en: "光 · 让空间柔软", title: "让空间，也慢下来", copy: "留一盏柔光，给自己一点余地。", icon: "light", skill: "skill_light_ambient_001", minutes: 1, note: "当前是灯光视觉与设备模拟。真实亮度与色温由企业设备接口执行。" },
};
const KIND_BY_SKILL = {
  skill_movement_breathing_001: "breath", skill_sound_relax_001: "sound", skill_aroma_relax_001: "aroma",
  skill_food_seasonal_001: "food", skill_light_ambient_001: "light", skill_movement_stillness_001: "movement", skill_time_rest_001: "time",
};
function kindForStep(step) { return KIND_BY_SKILL[step?.skill_id] || "light"; }

function artwork(kind) {
  const word = { breath: "息", sound: "音", movement: "静", aroma: "香", time: "时", food: "养", light: "光" }[kind] || "息";
  return `<div class="breath-art"><div class="breath-halo halo-one"></div><div class="breath-halo halo-two"></div><div class="breath-halo halo-three"></div><div class="breath-core" id="breath-core"><span class="phase-word" id="breath-word">${word}</span><span class="phase-count" id="breath-count">4</span></div><span class="breath-orbit orbit-one"></span><span class="breath-orbit orbit-two"></span></div>`;
}

let immersiveKind = null, visualSeconds = 0, breathRAF = null, lastFrameTs = 0, immersiveRunning = false, immersivePaused = false;
let curStepId = null, progressTimer = null, execSpeed = 1, executionSyncedAt = 0;
let ritualSoundMuted = false, breathAudioContext = null, lastBreathPhase = null;
let activeBreathCue = null, audioFadeRAF = null, audioRequest = 0, ritualAudioError = false;
let executionControlPending = false, executionUpdateVersion = 0;

const DEFAULT_BREATH_SOUND = {
  file: "M010_riverside-retreat-master.mp3",
  volumePct: 18,
};

function breathSound(step) {
  return {
    file: step?.parameters && "ambient_file" in step.parameters ? step.parameters.ambient_file : DEFAULT_BREATH_SOUND.file,
    volumePct: +(step?.parameters?.ambient_volume_pct ?? DEFAULT_BREATH_SOUND.volumePct),
    cues: step?.parameters?.breath_cues !== false,
  };
}

function ensureBreathAudioContext() {
  if (!breathAudioContext) {
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (AudioContextClass) breathAudioContext = new AudioContextClass();
  }
  if (breathAudioContext?.state === "suspended") breathAudioContext.resume().catch(() => {});
  return breathAudioContext;
}

function stopBreathCue() {
  if (!activeBreathCue) return;
  try { activeBreathCue.oscillator.stop(); } catch (_error) { /* cue already ended */ }
  activeBreathCue.oscillator.disconnect();
  activeBreathCue.gain.disconnect();
  activeBreathCue = null;
}

function playBreathCue(phase) {
  const sound = breathSound(immersiveModel().step);
  if (ritualSoundMuted || !sound.cues || !immersiveRunning) return true;
  const context = breathAudioContext;
  if (!context) return true; // Background audio still works without Web Audio.
  if (context.state !== "running") return false;
  stopBreathCue();
  const now = context.currentTime;
  const oscillator = context.createOscillator();
  const gain = context.createGain();
  oscillator.type = "sine";
  oscillator.frequency.setValueAtTime(phase === "inhale" ? 523.25 : 392, now);
  gain.gain.setValueAtTime(0.0001, now);
  gain.gain.exponentialRampToValueAtTime(phase === "inhale" ? 0.032 : 0.025, now + 0.04);
  gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.72);
  oscillator.connect(gain).connect(context.destination);
  const cue = { oscillator, gain };
  activeBreathCue = cue;
  oscillator.onended = () => {
    oscillator.disconnect();
    gain.disconnect();
    if (activeBreathCue === cue) activeBreathCue = null;
  };
  oscillator.start(now);
  oscillator.stop(now + 0.74);
  return true;
}

function ritualAudioForStep(step) {
  if (kindForStep(step) === "breath") {
    const sound = breathSound(step);
    return sound.file || sound.cues ? { ...sound, loop: true } : null;
  }
  const result = currentExecution?.steps?.find((item) => item.step_id === step?.step_id)?.result;
  const parameters = result?.file ? result : step?.parameters;
  if (kindForStep(step) === "sound" && parameters?.file) {
    return { file: parameters.file, volumePct: parameters.volume_pct ?? 40, loop: false };
  }
  return null;
}

function prepareRitualAudio(userGesture = false) {
  // Unlock both audio APIs in the click handler, before waiting for the server.
  if (userGesture) ensureBreathAudioContext();
  const sound = ritualAudioForStep(immersiveModel().step);
  const preload = !sound && userGesture
    ? plan?.steps.map(ritualAudioForStep).find(Boolean) : null;
  if (!sound && !preload) { pauseRitualAudio(); return; }
  const settings = sound || preload;
  const player = $("im-player");
  if (!settings.file) { pauseRitualAudio(); return; }
  const source = `/media/music/${encodeURIComponent(settings.file)}`;
  if (sound && player.getAttribute("src") === source && !player.paused && player.loop === sound.loop) return;
  pauseRitualAudio();
  const request = audioRequest;
  ritualAudioError = false;
  if (player.getAttribute("src") !== source || player.error) {
    player.src = source;
  }
  player.loop = settings.loop;
  const volume = Number(settings.volumePct);
  const targetVolume = Math.min(1, Math.max(0, (Number.isFinite(volume) ? volume : 18) / 100));
  player.volume = 0;
  player.muted = ritualSoundMuted || Boolean(preload);
  player.play().then(() => {
    if (request !== audioRequest) return;
    if (preload) { player.pause(); player.muted = ritualSoundMuted; return; }
    const started = performance.now();
    const fade = (now) => {
      if (request !== audioRequest) return;
      const progress = Math.min(1, (now - started) / 800);
      player.volume = targetVolume * progress;
      audioFadeRAF = progress < 1 ? requestAnimationFrame(fade) : null;
    };
    audioFadeRAF = requestAnimationFrame(fade);
  }).catch((error) => {
    if (request !== audioRequest || error.name === "AbortError" || preload) return;
    ritualAudioError = true;
    updateSoundControl();
  });
}

function pauseRitualAudio() {
  audioRequest += 1;
  if (audioFadeRAF) cancelAnimationFrame(audioFadeRAF);
  audioFadeRAF = null;
  $("im-player").pause();
  stopBreathCue();
  lastBreathPhase = null;
}

function updateSoundControl() {
  const button = document.querySelector('[data-action="ritual-mute"]');
  if (!button) return;
  const sound = ritualAudioForStep(immersiveModel().step);
  const retry = sound && !ritualSoundMuted && ritualAudioError;
  button.disabled = !sound;
  button.classList.toggle("is-muted", ritualSoundMuted);
  button.setAttribute("aria-pressed", String(ritualSoundMuted));
  button.setAttribute("aria-label", !sound ? "此步骤无音频" : retry ? "重试声音播放" : ritualSoundMuted ? "开启声音" : "关闭声音");
  const label = document.getElementById("ritual-sound-label");
  if (label) label.textContent = !sound ? "无音频" : ritualSoundMuted ? "已静音" : retry ? "点按重试声音" : immersiveKind === "breath" && sound.cues ? "音景＋提示" : "声音";
}

function toggleRitualSound() {
  if (!ritualAudioForStep(immersiveModel().step)) return;
  if (!ritualAudioError || ritualSoundMuted) ritualSoundMuted = !ritualSoundMuted;
  ritualAudioError = false;
  $("im-player").muted = ritualSoundMuted;
  stopBreathCue();
  lastBreathPhase = null;
  if (!ritualSoundMuted && immersiveRunning) prepareRitualAudio(true);
  updateSoundControl();
}

function breathTiming(step) {
  const cycle = Math.max(4, +(step?.parameters?.breath_cycle_sec || 8));
  const inhale = Math.max(1, +(step?.parameters?.inhale_sec || cycle / 2));
  const exhale = Math.max(1, +(step?.parameters?.exhale_sec || cycle - inhale));
  return { cycle: inhale + exhale, inhale, exhale };
}

function renderImmersiveScreen({ kind, step, index, count, title, subtitle, source }) {
  const r = RITUALS[kind];
  if (immersiveKind !== kind) lastBreathPhase = null;
  immersiveKind = kind;
  const name = step?.parameters?.name || r.label;
  const timing = breathTiming(step);
  const speedLabel = execSpeed > 1 ? `演示加速 · ${execSpeed}×` : "正常时长";
  return `<section class="immersive-screen ritual-${kind}">
    <header class="ritual-topbar"><button class="ritual-icon" data-action="leave-immersive" aria-label="返回">${icon("back")}</button><div class="ritual-page-title">${r.label}<span>山海调摄</span></div><button class="ritual-icon" data-action="theme" aria-label="主题"><span class="theme-mini"></span></button></header>
    <div class="ritual-body"><div class="ritual-intro"><div class="ritual-eyebrow">${r.en}</div><h1>${r.title}</h1><p>${r.copy}</p></div><div class="ritual-art" aria-hidden="true">${artwork(kind)}</div><div class="ritual-guidance"><span class="ritual-phase" id="ritual-phase">准备好，再开始</span><p id="ritual-instruction">${kind === "breath" ? `吸气 ${timing.inhale} 秒 · 呼气 ${timing.exhale} 秒 · 不屏息` : "舒服就好，不用追求任何效果"}</p></div><button class="ritual-guide-button" data-action="ritual-guide" aria-label="练习引导">${icon("leaf")} 练习引导 ${icon("chevron")}</button></div>
    <footer class="ritual-player"><div class="player-track"><span class="track-symbol">${icon(r.icon)}</span><div><strong id="track-name">${esc(name)}</strong><span id="track-caption">${count > 1 ? `${String(index + 1).padStart(2, "0")} / ${String(count).padStart(2, "0")} · ${speedLabel}` : `独立练习 · ${speedLabel}`}</span></div><button class="ritual-icon" data-action="ritual-options" aria-label="设置">${icon("settings")}</button></div><div class="player-controls"><button class="ritual-icon" data-action="previous-step" aria-label="上一个">${icon("previous")}</button><button class="player-play" id="ritual-play" data-action="ritual-play" aria-label="开始疗愈">${icon("play")}</button><button class="ritual-icon" data-action="next-step" aria-label="下一个">${icon("next")}</button></div><div class="player-footer"><button class="player-text-button" data-action="ritual-mute" aria-label="关闭声音" aria-pressed="false">${icon("sound")}<span id="ritual-sound-label">${kind === "breath" ? "音景＋提示" : "声音"}</span></button><span class="player-state" id="player-state">等待开始</span><button class="player-text-button" data-action="finish" aria-label="结束疗愈并反馈">结束 ${icon("check")}</button></div><div class="player-progress"><div class="progress-label"><span>当前步骤</span><span id="player-percent">0%</span></div><input id="ritual-seek" type="range" min="0" max="100" step="1" value="0" aria-label="当前步骤进度" disabled><div class="player-times"><span id="player-elapsed">00:00</span><span id="player-duration">${fmtTimer(step?.duration_sec || 0)}</span></div></div></footer>
  </section>`;
}

function breathFrame(now) {
  if (!breathRAF) return;
  const delta = Math.min(0.1, (now - lastFrameTs) / 1000); lastFrameTs = now;
  if (immersiveKind === "breath") {
    const timing = breathTiming(immersiveModel().step);
    const cycle = timing.cycle;
    if (immersiveRunning) visualSeconds += delta * execSpeed;
    const t = visualSeconds % cycle, inhaling = t < timing.inhale;
    const phaseKey = inhaling ? "inhale" : "exhale";
    const phaseDuration = inhaling ? timing.inhale : timing.exhale;
    const progress = inhaling ? t / timing.inhale : (t - timing.inhale) / timing.exhale;
    const core = document.getElementById("breath-core");
    if (core) core.style.transform = `scale(${0.84 + 0.20 * (0.5 - 0.5 * Math.cos((visualSeconds / cycle) * Math.PI * 2))})`;
    const started = Boolean(currentExecution && currentExecution.status !== "pending");
    const count = document.getElementById("breath-count");
    if (count) count.textContent = started ? String(Math.max(1, Math.ceil(phaseDuration * (1 - progress)))) : "·";
    const word = document.getElementById("breath-word");
    if (word) word.textContent = started ? (inhaling ? "吸" : "呼") : "息";
    if (started) {
      const phase = document.getElementById("ritual-phase");
      if (phase) phase.textContent = inhaling ? "轻轻吸气" : "缓缓呼气";
      const ins = document.getElementById("ritual-instruction");
      if (ins) ins.textContent = inhaling ? "让空气自然进入，不必吸得很深" : "慢慢呼出，肩膀再放松一点";
    }
    if (started && immersiveRunning && phaseKey !== lastBreathPhase) {
      if (playBreathCue(phaseKey)) lastBreathPhase = phaseKey;
    } else if (!immersiveRunning) {
      lastBreathPhase = null;
    }
  }
  breathRAF = requestAnimationFrame(breathFrame);
}
function startBreathLoop() { if (!breathRAF) { lastFrameTs = performance.now(); breathRAF = requestAnimationFrame(breathFrame); } }
function stopBreathLoop() { if (breathRAF) { cancelAnimationFrame(breathRAF); breathRAF = null; } }

function immersiveModel() {
  const steps = plan?.steps || [];
  const ex = currentExecution;
  const currentId = ex?.current_step_id || ex?.steps?.find((item) => item.status === "running")?.step_id;
  const currentIndex = steps.findIndex((item) => item.step_id === currentId);
  const elapsed = (ex?.progress || 0) * steps.reduce((n, s) => n + s.duration_sec, 0);
  let index = 0, acc = 0;
  for (let i = 0; i < steps.length; i++) { index = i; acc += steps[i].duration_sec; if (elapsed < acc || i === steps.length - 1) break; }
  if (currentIndex >= 0) index = currentIndex;
  const step = steps[index];
  return { kind: kindForStep(step), step, index, count: steps.length, source: "real" };
}

function renderImmersive() {
  const m = immersiveModel();
  if (!m.step) return;
  $("immersive-root").innerHTML = renderImmersiveScreen({ ...m, source: "real" });
  updateImmersiveChrome();
  startBreathLoop();
}
function updateImmersiveChrome() {
  const m = immersiveModel();
  const r = RITUALS[m.kind];
  const name = document.getElementById("track-name");
  if (name) name.textContent = m.step?.parameters?.name || r.label;
  const cap = document.getElementById("track-caption");
  const speedLabel = execSpeed > 1 ? `演示加速 · ${execSpeed}×` : "正常时长";
  if (cap) cap.textContent = m.count > 1 ? `方案 · 第 ${m.index + 1} / ${m.count} 步 · ${speedLabel}` : `独立练习 · ${speedLabel}`;
  const play = document.getElementById("ritual-play");
  if (play) {
    play.innerHTML = icon(immersiveRunning ? "pause" : "play");
    play.disabled = executionControlPending || ["completed", "cancelled"].includes(currentExecution?.status);
    play.setAttribute("aria-label", immersiveRunning ? "暂停练习" : currentExecution ? "继续练习" : "开始疗愈");
  }
  const state = document.getElementById("player-state");
  if (state) state.textContent = !currentExecution ? "等待开始" : immersiveRunning ? (execSpeed > 1 ? `演示 ${execSpeed}×` : "正在陪伴你") : "已暂停";
  updateSoundControl();
  const elapsed = document.getElementById("player-elapsed"), duration = document.getElementById("player-duration");
  if (duration) duration.textContent = fmtTimer(m.step?.duration_sec || 0);
}

function renderImmersivePlan(planObj, planner) {
  $("immersive-root").innerHTML = renderImmersiveScreen({ ...immersiveModel(), source: "real" });
  updateImmersiveChrome();
  startBreathLoop();
}

async function loadAdjustPlan() {
  if (planLoading || currentExecution || executionControlPending) return;
  const version = ++planRequestVersion;
  planLoading = true;
  $("adjust-plan").innerHTML = `<div class="empty"><div class="empty-icon">栖</div><p>正在准备调摄方案…</p></div>`;
  try {
    if (!recommendedPlanId) await loadHome();
    if (version !== planRequestVersion) return;
    if (!recommendedPlanId) throw new Error("暂时无法获取首页建议，请重试。");
    const requestPlanId = recommendedPlanId;
    const requestContextKey = recommendedContextKey;
    const res = await api("/plans/auto", "POST", { plan_id: requestPlanId });
    if (version !== planRequestVersion) return;
    if (requestPlanId !== recommendedPlanId || requestContextKey !== recommendedContextKey) {
      throw new Error("当前建议已更新，请重新获取方案。");
    }
    if (!res.success && res.error?.code === "PLAN_STALE") {
      recommendedPlanId = null;
      recommendedContextKey = null;
      plan = null;
      sessionId = null;
      await loadHome();
      throw new Error("首页推荐已更新，请重新获取当前方案。");
    }
    if (!res.success || !res.data?.plan) throw new Error(res.error?.message || "暂时无法生成方案，请重试。");
    sessionId = res.data.session_id;
    plan = res.data.plan;
    recommendedPlanId = plan.id || recommendedPlanId;
    recommendedContextKey = res.data.context_key || recommendedContextKey;
    execSpeed = res.data.execution_speed || 1;
    currentExecution = null;
    curStepId = null;
    visualSeconds = 0;
    lastBreathPhase = null;
    renderPlanPage(res.data.plan, res.data.planner, res.data.time, res.data.state);
  } catch (error) {
    if (version !== planRequestVersion) return;
    $("adjust-plan").innerHTML = `<div class="empty"><div class="empty-icon">栖</div><p>${esc(error.message || "暂时无法生成方案，请重试。")}</p><button id="btn-plan-retry" class="plan-primary">重新获取方案</button></div>`;
  } finally {
    if (version === planRequestVersion) planLoading = false;
  }
}

function renderPlanPage(planObj, planner, time, state) {
  const steps = planObj.steps || [];
  const total = steps.reduce((n, s) => n + s.duration_sec, 0);
  const contextLine = [time?.shichen, time?.solar_term, state?.summary].filter(Boolean).join(" · ");
  $("adjust-plan").innerHTML =
    `<div class="adjust-context"><span class="ctx-dot"></span>${esc(contextLine)}</div>` +
    `<div class="breathing-orb"><span class="orb-label">待启程</span><span class="orb-time">${fmtTimer(total)}</span></div>` +
    `<div class="plan-title">${esc(planObj.title)}</div>` +
    `<div class="plan-summary">${esc(planObj.summary)}</div>` +
    `<div class="plan-status">${planner === "llm" ? "LLM 编排" : "规则编排"} · ${steps.length} 个步骤 · ${fmtDur(total)}</div>` +
    `<ol class="plan-timeline">${steps.map((s, i) => {
      const r = RITUALS[kindForStep(s)];
      const displayName = s.parameters?.display_name || s.display_name || SKILL_NAMES[s.skill_id] || r.label;
      const detailName = s.parameters?.name && s.parameters.name !== displayName ? ` · ${s.parameters.name}` : "";
      return `<li class="timeline-item"><span class="step-circle">${String(i + 1).padStart(2, "0")}</span><div class="step-head"><h3>${esc(displayName)}</h3><span>${fmtDur(s.duration_sec)}</span></div><div class="step-desc">${esc(s.parameters?.description || r.copy)}${esc(detailName)}</div></li>`;
    }).join("")}</ol>` +
    `<button class="plan-primary" id="btn-plan-start">开始这段栖心</button>` +
    `<div class="plan-safety">日常放松 · 不作健康诊断 · 任何不适都可以暂停或跳过</div>`;
}

function openImmersive() {
  if (!plan || planLoading) return;
  renderImmersivePlan(plan, "real");
  $("immersive-overlay").classList.remove("hidden");
  if (currentExecution) {
    syncExecution(currentExecution);
    poll();
    clearInterval(progressTimer);
    progressTimer = setInterval(renderProgress, 100);
    renderProgress();
  }
}
function leaveImmersive(pauseExecution = true) {
  const version = ++executionUpdateVersion;
  if (pauseExecution && currentExecution?.status === "running") {
    api(`/executions/${execId}/actions`, "POST", { action: "pause" }).then((res) => {
      if (res.success && version === executionUpdateVersion) syncExecution(res.data);
    });
  }
  immersiveRunning = false;
  immersivePaused = true;
  stopBreathLoop();
  clearInterval(progressTimer); progressTimer = null;
  clearInterval(pollTimer); pollTimer = null;
  pauseRitualAudio();
  $("immersive-overlay").classList.add("hidden");
}

document.addEventListener("click", (e) => {
  if (e.target.closest("#btn-plan-start")) openImmersive();
  else if (e.target.closest("#btn-plan-retry")) loadAdjustPlan();
});
async function togglePlay() {
  if (executionControlPending || ["completed", "cancelled"].includes(currentExecution?.status)) return;
  executionControlPending = true;
  executionUpdateVersion += 1;
  try {
    if (!currentExecution) { prepareRitualAudio(true); await startExecution(); return; }
    const action = currentExecution.status === "paused" ? "resume" : "pause";
    if (action === "resume") prepareRitualAudio(true);
    else { immersiveRunning = false; pauseRitualAudio(); }
    updateImmersiveChrome();
    const res = await api(`/executions/${execId}/actions`, "POST", { action });
    if (!res.success) {
      syncExecution(currentExecution);
      alert(res.error?.message || "暂时无法更新练习状态，请重试。");
      return;
    }
    syncExecution(res.data);
    if ($("immersive-overlay").classList.contains("hidden") && res.data.status === "running") leaveImmersive();
  } finally {
    executionControlPending = false;
    updateImmersiveChrome();
  }
}
async function startExecution() {
  if (!plan) return;
  const res = await api("/executions", "POST", { plan_id: plan.id, session_id: sessionId, speed: execSpeed });
  if (!res.success) {
    pauseRitualAudio();
    if (res.error?.code === "PLAN_STALE") {
      leaveImmersive(false);
      plan = null;
      sessionId = null;
      await loadHome();
      $("adjust-plan").innerHTML = '<div class="empty"><p>当前状态已变化，请重新获取方案后开始。</p><button id="btn-plan-retry" class="plan-primary">重新获取方案</button></div>';
      return;
    }
    return alert(res.error?.message || "暂时无法开始，请稍后重试。");
  }
  execId = res.data.id || res.data.execution_id;
  if (!execId) { pauseRitualAudio(); return alert("执行信息不完整，请刷新页面后重试。"); }
  syncExecution(res.data);
  if ($("immersive-overlay").classList.contains("hidden")) { leaveImmersive(); return; }
  updateImmersiveChrome();
  renderProgress();
  poll();
  clearInterval(progressTimer);
  progressTimer = setInterval(renderProgress, 100);
}

function syncExecution(execution) {
  const previousStep = curStepId;
  currentExecution = execution;
  updateHomeStartButton();
  executionSyncedAt = performance.now();
  const model = immersiveModel();
  curStepId = model.step?.step_id || null;
  const visible = !$("immersive-overlay").classList.contains("hidden");
  immersiveRunning = execution.status === "running" && visible;
  immersivePaused = execution.status === "paused";
  const stepChanged = curStepId !== previousStep;
  if (stepChanged) {
    if (previousStep) pauseRitualAudio();
    ritualAudioError = false;
    lastBreathPhase = null;
  }
  if (model.kind === "breath") {
    const elapsed = execution.current_step_elapsed_sec || 0;
    visualSeconds = stepChanged || !immersiveRunning ? elapsed : Math.max(visualSeconds, elapsed);
  }
  if (visible && (stepChanged || immersiveKind !== model.kind)) renderImmersive();
  if (!immersiveRunning) pauseRitualAudio();
  else if (!ritualAudioError) prepareRitualAudio();
}

function poll() {
  if (pollTimer) clearInterval(pollTimer);
  let pending = false;
  pollTimer = setInterval(async () => {
    if (executionControlPending || pending) return;
    pending = true;
    const version = executionUpdateVersion;
    const res = await api(`/executions/${execId}`);
    pending = false;
    if (!res.success || version !== executionUpdateVersion || executionControlPending) return;
    syncExecution(res.data);
    updateImmersiveChrome();
    if (["completed", "cancelled"].includes(res.data.status)) onImmersiveDone();
  }, 500);
}

function renderProgress() {
  const step = plan?.steps.find((item) => item.step_id === curStepId) || plan?.steps[0];
  const curStepDur = currentExecution?.current_step_duration_sec || step?.duration_sec || 0;
  let stepElapsed = currentExecution?.current_step_elapsed_sec || 0;
  if (immersiveRunning && executionSyncedAt) {
    stepElapsed += ((performance.now() - executionSyncedAt) / 1000) * execSpeed;
  }
  stepElapsed = Math.min(curStepDur, Math.max(0, stepElapsed));
  const pct = curStepDur ? Math.round((stepElapsed / curStepDur) * 100) : 0;
  const elapsed = document.getElementById("player-elapsed");
  if (elapsed) elapsed.textContent = fmtTimer(stepElapsed);
  const duration = document.getElementById("player-duration");
  if (duration) duration.textContent = fmtTimer(curStepDur);
  const seek = document.getElementById("ritual-seek");
  if (seek) { seek.value = String(pct); seek.style.setProperty("--value", `${pct}%`); }
  const percent = document.getElementById("player-percent");
  if (percent) percent.textContent = `${pct || 0}%`;
}

function onImmersiveDone() {
  if (completionTimeout) return;
  executionUpdateVersion += 1;
  clearInterval(pollTimer); pollTimer = null;
  immersiveRunning = false;
  stopBreathLoop();
  clearInterval(progressTimer); progressTimer = null;
  pauseRitualAudio();
  completionTimeout = setTimeout(() => {
    completionTimeout = null;
    if (!plan) return;
    leaveImmersive(false);
    adjustSections("feedback-section");
    setActionbar({ feedback: !$("view-adjust").classList.contains("hidden") });
    buildFeedbackForm();
    loadHistory();
    loadHome();
  }, 1200);
}

async function finishExecution() {
  if (executionControlPending) return;
  executionControlPending = true;
  executionUpdateVersion += 1;
  immersiveRunning = false;
  pauseRitualAudio();
  updateImmersiveChrome();
  try {
    if (currentExecution && !["completed", "cancelled"].includes(currentExecution.status)) {
      const res = await api(`/executions/${execId}/actions`, "POST", { action: "stop" });
      if (!res.success) {
        syncExecution(currentExecution);
        alert(res.error?.message || "暂时无法结束练习，请重试。");
        return;
      }
      syncExecution(res.data);
    }
    onImmersiveDone();
  } finally {
    executionControlPending = false;
    updateImmersiveChrome();
  }
}

function showRitualGuide() {
  const m = immersiveModel(), r = RITUALS[m.kind];
  alert(`${r.label} · 练习引导\n\n${r.note}\n\n${m.step?.parameters?.description || r.copy}`);
}

document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-action]");
  if (!b) return;
  const act = b.dataset.action;
  if (act === "leave-immersive") leaveImmersive();
  else if (act === "ritual-play") togglePlay();
  else if (act === "ritual-mute") toggleRitualSound();
  else if (act === "finish") finishExecution();
  else if (act === "ritual-guide") showRitualGuide();
  else if (act === "previous-step" || act === "next-step") { const m = immersiveModel(); if (m.count > 1 && !currentExecution) { const idx = (m.index + (act === "next-step" ? 1 : -1) + m.count) % m.count; plan.steps.splice(0, plan.steps.length, ...plan.steps.map((s, i) => s)); } }
  else if (act === "theme") themePicker();
});

function buildFeedbackForm() {
  currentFeedback = {};
  $("feedback-message").textContent = "";
  $("feedback-message").classList.remove("error");
  const box = $("skill-feedback");
  box.innerHTML = "";
  plan.steps.forEach((s) => {
    const row = document.createElement("div");
    row.className = "fb-row";
    row.innerHTML = `<span>${SKILL_NAMES[s.skill_id] || s.skill_id}</span>`;
    [["like", "喜欢"], ["dislike", "不喜欢"], ["too_strong", "太强"], ["too_weak", "太弱"], ["skip", "跳过"]].forEach(([k, label]) => {
      const lab = document.createElement("label");
      lab.innerHTML = `<input type="radio" name="fb-${s.skill_id}" value="${k}"> ${label}`;
      lab.addEventListener("change", () => { currentFeedback[s.skill_id] = k; });
      row.appendChild(lab);
    });
    box.appendChild(row);
  });
}

$("btn-feedback").addEventListener("click", async () => {
  if (feedbackSubmitting || !plan) return;
  const skill_feedback = Object.entries(currentFeedback).map(([skill_id, result]) => ({ skill_id, result }));
  feedbackSubmitting = true;
  const button = $("btn-feedback");
  button.disabled = true;
  button.textContent = "正在提交…";
  $("feedback-message").textContent = "";
  try {
    const res = await api("/feedback", "POST", {
      session_id: sessionId, plan_id: plan.id, execution_id: execId,
      rating: +$("rating").value, completion: currentExecution?.progress ?? 0, skill_feedback,
    });
    if (!res.success) throw new Error(res.error?.message || "反馈暂时未能保存，请重试。");
    if (completionTimeout) { clearTimeout(completionTimeout); completionTimeout = null; }
    leaveImmersive(false);
    $("im-player").removeAttribute("src");
    $("im-player").load();
    sessionId = null;
    plan = null;
    execId = null;
    currentExecution = null;
    curStepId = null;
    currentFeedback = {};
    visualSeconds = 0;
    executionSyncedAt = 0;
    immersiveKind = null;
    immersivePaused = false;
    execSpeed = 1;
    $("rating").value = "4";
    $("rating-val").textContent = "4";
    $("skill-feedback").innerHTML = "";
    $("feedback-section").classList.add("hidden");
    $("adjust-plan").classList.remove("hidden");
    $("feedback-message").textContent = "";
    $("adjust-message").textContent = "反馈已记录。";
    setActionbar({});
    await loadHome();
    switchTab("adjust");
    loadHistory();
  } catch (error) {
    $("feedback-message").textContent = error.message || "反馈暂时未能保存，请重试。";
    $("feedback-message").classList.add("error");
  } finally {
    button.disabled = false;
    button.textContent = "提交反馈";
    feedbackSubmitting = false;
  }
});

// ============ Demo 演示模式 ============
const MODES = [
  { key: "natural", name: "自然变化" },
  { key: "sleep_deprived", name: "睡眠不足" },
  { key: "sedentary", name: "久坐疲劳" },
  { key: "stressed", name: "工作紧张" },
  { key: "post_exercise", name: "运动后恢复" },
];

async function demoAction(path, body) {
  const res = await api(path, "POST", body || {});
  if (res.success) {
    renderDemo(res.data);
    if (!currentExecution) execSpeed = res.data.time_scale || 1;
    if (path !== "/demo/time/scale") {
      invalidatePendingPlan();
      recommendedPlanId = null;
      recommendedContextKey = null;
      updateHomeStartButton();
    }
    await loadHome();
    if (!plan && !$("view-adjust").classList.contains("hidden")) loadAdjustPlan();
  }
  return res;
}

function renderDemo(d) {
  $("dm-location").textContent = `${d.scene_name} · ${d.location}`;
  $("dm-term-time").textContent = `${d.solar_term} · ${d.shichen} · ${d.virtual_time.slice(11, 16)}`;
  $("dm-date").textContent = `${d.virtual_time.slice(0, 4)}年${d.virtual_time.slice(5, 7)}月${d.virtual_time.slice(8, 10)}日`;
  $("dm-term").textContent = `${d.solar_term} · ${d.shichen}`;
  $("dm-clock").textContent = d.virtual_time.slice(11, 16);
  $("dm-running").textContent = d.devices.watch ? "模拟世界运行中" : "手表已断开";
  $("dm-pulse").textContent = `模拟脉搏 ${d.observation.pulse_rate} 次/min · 波幅 ${Number(d.observation.pulse_amplitude).toFixed(2)}（归一值）`;

  const modeBox = $("dm-modes");
  modeBox.innerHTML = "";
  MODES.forEach((m) => {
    const preset = d.state_modes[m.key] || m;
    const div = document.createElement("div");
    div.className = "mode-option" + (m.key === d.state_mode ? " active" : "");
    div.innerHTML = `<span class="radio"></span><span class="mode-copy"><strong>${esc(preset.name)}</strong><small>脉搏 ${preset.pulse_rate} 次/min · 波幅 ${Number(preset.pulse_amplitude).toFixed(2)}</small></span>`;
    div.addEventListener("click", () => demoAction("/demo/state-mode", { mode: m.key }));
    modeBox.appendChild(div);
  });

  const devBox = $("dm-devices");
  devBox.innerHTML = "";
  Object.entries(d.devices).forEach(([key, on]) => {
    const name = d.device_names[key] || key;
    const row = document.createElement("div");
    row.className = "device-row";
    row.innerHTML = `<span>${name}</span><button class="switch ${on ? "on" : ""}"></button>`;
    row.querySelector(".switch").addEventListener("click", () => demoAction("/demo/device", { name: key, on: !on }));
    devBox.appendChild(row);
  });

  $("dm-temp").textContent = d.environment.temperature + " ℃";
  $("dm-hum").textContent = d.environment.humidity + " %";
  $("dm-lux").textContent = d.environment.brightness + " lux";

  $("dm-obs").textContent = d.last_observation;
  $("dm-state").textContent = d.last_state_update;
  const trig = $("dm-trigger");
  trig.textContent = d.trigger;
  trig.className = d.trigger === "REPLAN" ? "replan" : "";
  $("dm-replan").textContent = d.last_replan;

  document.querySelectorAll(".chip-btn.scale").forEach((b) => b.classList.toggle("on", +b.dataset.scale === d.time_scale));
}

async function loadDemo() {
  const res = await api("/demo/state");
  if (res.success) renderDemo(res.data);
}

function setDemoOpen(open) {
  $("demo-overlay").classList.toggle("hidden", !open);
  document.body.classList.toggle("demo-open", open);
  if (open) $("demo-overlay").querySelector(".demo-body").scrollTop = 0;
}

$("btn-demo-entry").addEventListener("click", () => { setDemoOpen(true); loadDemo(); });
$("btn-demo-back").addEventListener("click", () => setDemoOpen(false));

document.querySelectorAll("[data-demo-scene]").forEach((b) => b.addEventListener("click", () => demoAction("/demo/scene", { key: b.dataset.demoScene })));
document.querySelectorAll("[data-advance]").forEach((b) => b.addEventListener("click", () => {
  if (b.dataset.advance === "custom") {
    const h = prompt("推进几小时？", "1");
    if (h) demoAction("/demo/time/advance", { hours: +h });
  } else {
    demoAction("/demo/time/advance", { hours: +b.dataset.advance });
  }
}));
document.querySelectorAll("[data-scale]").forEach((b) => b.addEventListener("click", () => demoAction("/demo/time/scale", { scale: +b.dataset.scale })));
document.querySelectorAll("[data-event]").forEach((b) => b.addEventListener("click", () => demoAction("/demo/event", { event: b.dataset.event })));
$("btn-reevaluate").addEventListener("click", () => demoAction("/demo/reevaluate", {}));
$("btn-reset").addEventListener("click", () => demoAction("/demo/reset", {}));

// ============ 主题 / 背景颜色 ============
const THEMES = {
  mist: { label: "晨雾青", hint: "清新、松弛", colors: ["#e8ede2", "#f6f1e6"], accent: "#3d5a52", button: ["#c7d6cb", "#b0c4b9"] },
  sea: { label: "海盐蓝", hint: "澄澈、宁静", colors: ["#e2e9ee", "#efeaf0"], accent: "#4a6070", button: ["#c3d3de", "#cbc6e0"] },
  peach: { label: "桃雾粉", hint: "温柔、轻盈", colors: ["#f0e3de", "#f0e7ed"], accent: "#8a5f66", button: ["#e6c9c0", "#dcc6dd"] },
  apricot: { label: "奶杏光", hint: "温暖、舒适", colors: ["#f2e6d2", "#eaeadd"], accent: "#7d6642", button: ["#e3cfae", "#d6c9ad"] },
  lilac: { label: "丁香紫", hint: "柔和、安定", colors: ["#e8e1f0", "#e7eaef"], accent: "#6c6188", button: ["#d0c3e0", "#c2c7dc"] },
};
let currentTheme = "mist", customColors = ["#d6ece5", "#f2eddf"];

function applyTheme(name, colors) {
  const theme = THEMES[name] || THEMES.mist;
  const isCustom = name === "custom" && colors && colors.every((c) => /^#[0-9a-f]{6}$/i.test(c));
  const c = isCustom ? colors : theme.colors;
  const accent = isCustom ? "#426e65" : theme.accent;
  const button = isCustom ? ["#b9dfcc", "#9ec8c0"] : theme.button;
  const overlay = document.getElementById("immersive-overlay");
  if (!overlay) return;
  overlay.style.setProperty("--gradient-start", c[0]);
  overlay.style.setProperty("--gradient-end", c[1]);
  overlay.style.setProperty("--accent", accent);
  overlay.style.setProperty("--button-start", button[0]);
  overlay.style.setProperty("--button-end", button[1]);
  overlay.style.background = `linear-gradient(165deg, ${c[0]}, ${c[1]})`;
  currentTheme = name;
  if (isCustom) customColors = colors;
}

function themePicker() {
  let modal = document.getElementById("theme-modal");
  if (!modal) {
    modal = document.createElement("div");
    modal.id = "theme-modal";
    modal.className = "theme-modal";
    document.body.appendChild(modal);
  }
  const selected = currentTheme;
  const current = customColors;
  modal.innerHTML =
    `<div class="theme-modal-panel">` +
    `<div class="tm-head"><div><div class="tm-brand">山海栖心 · 为自己留白</div><h2>换一种心情</h2><p>选一片喜欢的天空，让此刻更像自己。</p></div><button class="tm-close" data-theme-close>×</button></div>` +
    `<div class="theme-grid">${Object.entries(THEMES).map(([id, t]) => `<button class="theme-option ${selected === id ? "selected" : ""}" data-theme="${id}"><span class="theme-swatch" style="background:linear-gradient(135deg,${t.colors.join(",")})">${selected === id ? "✓" : ""}</span><strong>${t.label}</strong><small>${t.hint}</small></button>`).join("")}</div>` +
    `<div class="theme-custom"><div class="tm-row"><span>自定义渐变</span><span class="tm-weak">即时预览 · 自动保存</span></div><div class="color-fields"><label>起始颜色<input type="color" id="theme-start" value="${current[0]}"></label><label>结束颜色<input type="color" id="theme-end" value="${current[1]}"></label></div></div>` +
    `<p class="tm-note">已自动保存到本机 · 不影响进行中的栖心</p>` +
    `<div class="tm-actions"><button class="tm-reset" data-theme-reset>恢复默认</button><button class="tm-done" data-theme-done>完成</button></div>` +
    `</div>`;
  modal.classList.remove("hidden");

  modal.querySelectorAll("[data-theme]").forEach((b) => b.addEventListener("click", () => {
    applyTheme(b.dataset.theme, customColors);
    themePicker();
  }));
  modal.querySelectorAll("[data-theme-close], [data-theme-done]").forEach((b) => b.addEventListener("click", () => modal.classList.add("hidden")));
  modal.querySelector("[data-theme-reset]").addEventListener("click", () => { customColors = ["#d6ece5", "#f2eddf"]; applyTheme("mist"); themePicker(); });
  ["theme-start", "theme-end"].forEach((id) => modal.querySelector("#" + id).addEventListener("input", (e) => {
    customColors[0] = modal.querySelector("#theme-start").value;
    customColors[1] = modal.querySelector("#theme-end").value;
    applyTheme("custom", customColors);
  }));
}

// ============ 首次使用导引 ============
const GUIDE_STORAGE_KEY = "shanhai-qixin:onboarding:v1";
const GUIDE_STEPS = [
  {
    id: "welcome", kicker: "初识山海栖心", title: "跟着此刻，找到适合自己的节奏",
    copy: "用一分钟认识状态、建议、调摄与历程。导引只展示界面，不会创建练习或写入历程。",
    next: "开始导引",
  },
  {
    id: "observation", route: "home", target: "#metrics .metric:first-child", kicker: "第一步 · 观此刻",
    title: "先看身体发来的信号", copy: "这里汇总本次实际使用的设备指标。模拟脉搏会明确标注，只用于演示状态变化，不作诊断。",
  },
  {
    id: "advice", route: "home", target: ".card.plan .advice", kicker: "第二步 · 取一事",
    title: "建议先告诉你现在做什么", copy: "行动、时长与宜忌保持在首屏；更完整的依据默认折叠，避免信息一次涌入。",
  },
  {
    id: "evidence-trigger", route: "home", target: "#btn-why", kicker: "第三步 · 查其据",
    title: "每项建议都可以向下追溯", copy: "请直接点击高亮的“查看依据”，亲自展开本次建议的来源。",
    instruction: "点击高亮区域继续", interactive: true,
  },
  {
    id: "evidence-detail", route: "home", target: "#why-detail .evidence-section:first-child", kicker: "依据已展开",
    title: "三层信息，各回答一个问题", copy: "当前依据说明这次用了什么信息；文献来源给出原文定位；建议逻辑解释它们如何导向动作、时长与强度。",
    next: "继续认识",
  },
  {
    id: "practice", route: "home", target: '.tab[data-tab="adjust"]', kicker: "第四步 · 行调摄",
    title: "从“调摄”进入正式练习", copy: "正式练习中，步骤进度回答完成了多少，呼吸圆环提示当前吸气或呼气；暂停时计时、动画与音频同步暂停。",
    preview: true,
  },
  {
    id: "history", route: "history", target: "#view-history .stats-grid", kicker: "第五步 · 见历程",
    title: "完成与中途结束都会留下真实记录", copy: "这里汇总次数、实际时长和已提交的评分；没有反馈时会明确显示“未反馈”，不会补造数据。",
  },
  {
    id: "demo-modes", route: "me", target: "#dm-modes", kicker: "第六步 · 试变化",
    title: "模拟状态从“我的”进入", copy: "五种用户状态模式会同时更新模拟脉搏率、波幅和首页 Watch，方便演示整条联动链路。",
    prepare: "demo",
  },
  {
    id: "finish", kicker: "导引完成", title: "现在，可以从一件小事开始",
    copy: "你可以随时在“我的 → 新手导引”重新观看。退出后会回到开始导引前的页面。",
    next: "完成导引",
  },
];

const guide = {
  active: false,
  index: 0,
  target: null,
  targetHandler: null,
  origin: null,
  renderToken: 0,
  positionFrame: 0,
};

function setWhyExpanded(open) {
  const detail = $("why-detail");
  const button = $("btn-why");
  if (!detail || !button) return;
  detail.classList.toggle("hidden", !open);
  button.setAttribute("aria-expanded", String(open));
  button.innerHTML = `${open ? "收起依据" : "查看依据"} <span class="chev">${open ? "⌃" : "⌄"}</span>`;
}

function activeTabName() {
  return document.querySelector(".tab.active")?.dataset.tab || "home";
}

function guideStorage(outcome) {
  try {
    if (outcome) localStorage.setItem(GUIDE_STORAGE_KEY, JSON.stringify({ outcome, completed_at: new Date().toISOString() }));
    return localStorage.getItem(GUIDE_STORAGE_KEY);
  } catch (_) {
    return null;
  }
}

function clearGuideTargetHandler() {
  if (guide.target && guide.targetHandler) guide.target.removeEventListener("click", guide.targetHandler);
  guide.target = null;
  guide.targetHandler = null;
}

function appViewportBounds() {
  const app = document.querySelector(".app").getBoundingClientRect();
  return {
    left: Math.max(0, app.left), top: Math.max(0, app.top),
    right: Math.min(window.innerWidth, app.right), bottom: Math.min(window.innerHeight, app.bottom),
  };
}

function setGuideMasks(rect) {
  const masks = Object.fromEntries([...document.querySelectorAll("[data-guide-mask]")].map((el) => [el.dataset.guideMask, el]));
  const viewport = appViewportBounds();
  const top = Math.max(viewport.top, rect.top);
  const left = Math.max(viewport.left, rect.left);
  const right = Math.min(viewport.right, rect.right);
  const bottom = Math.min(viewport.bottom, rect.bottom);
  const styles = {
    top: [viewport.left, viewport.top, viewport.right - viewport.left, Math.max(0, top - viewport.top)],
    right: [right, top, Math.max(0, viewport.right - right), Math.max(0, bottom - top)],
    bottom: [viewport.left, bottom, viewport.right - viewport.left, Math.max(0, viewport.bottom - bottom)],
    left: [viewport.left, top, Math.max(0, left - viewport.left), Math.max(0, bottom - top)],
  };
  Object.entries(styles).forEach(([name, values]) => {
    const [x, y, width, height] = values;
    Object.assign(masks[name].style, { left: `${x}px`, top: `${y}px`, width: `${width}px`, height: `${height}px` });
  });
}

function positionGuideCard(rect) {
  const card = $("guide-card");
  const viewport = appViewportBounds();
  const gap = 14;
  const cardRect = card.getBoundingClientRect();
  let top;
  if (!rect) {
    top = viewport.top + Math.max(14, (viewport.bottom - viewport.top - cardRect.height) / 2);
  } else if (rect.bottom + gap + cardRect.height <= viewport.bottom - 12) {
    top = rect.bottom + gap;
  } else if (rect.top - gap - cardRect.height >= viewport.top + 12) {
    top = rect.top - gap - cardRect.height;
  } else {
    top = viewport.bottom - cardRect.height - 14;
  }
  const idealLeft = rect ? rect.left + (rect.width - cardRect.width) / 2 : viewport.left + (viewport.right - viewport.left - cardRect.width) / 2;
  const left = Math.max(viewport.left + 14, Math.min(idealLeft, viewport.right - cardRect.width - 14));
  Object.assign(card.style, { left: `${left}px`, top: `${Math.max(viewport.top + 12, top)}px` });
}

function updateGuidePosition() {
  if (!guide.active) return;
  cancelAnimationFrame(guide.positionFrame);
  guide.positionFrame = requestAnimationFrame(() => {
    const layer = $("guide-layer");
    const highlight = $("guide-highlight");
    if (!guide.target) {
      layer.classList.add("is-centered");
      const viewport = appViewportBounds();
      setGuideMasks({ top: viewport.bottom, left: viewport.left, right: viewport.right, bottom: viewport.bottom });
      positionGuideCard(null);
      return;
    }
    const raw = guide.target.getBoundingClientRect();
    const pad = 7;
    const viewport = appViewportBounds();
    const rect = {
      top: Math.max(viewport.top + 4, raw.top - pad), left: Math.max(viewport.left + 4, raw.left - pad),
      right: Math.min(viewport.right - 4, raw.right + pad), bottom: Math.min(viewport.bottom - 4, raw.bottom + pad),
    };
    rect.width = Math.max(0, rect.right - rect.left);
    rect.height = Math.max(0, rect.bottom - rect.top);
    layer.classList.remove("is-centered");
    Object.assign(highlight.style, { left: `${rect.left}px`, top: `${rect.top}px`, width: `${rect.width}px`, height: `${rect.height}px` });
    setGuideMasks(rect);
    positionGuideCard(rect);
  });
}

async function waitForGuideTarget(selector, token) {
  for (let attempt = 0; attempt < 30; attempt += 1) {
    if (!guide.active || token !== guide.renderToken) return null;
    const target = document.querySelector(selector);
    if (target && target.getClientRects().length) return target;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  return null;
}

async function prepareGuideStep(step) {
  if (step.prepare !== "demo") setDemoOpen(false);
  if (step.route) switchTab(step.route);
  if (step.id === "evidence-trigger") setWhyExpanded(false);
  if (step.id === "evidence-detail") setWhyExpanded(true);
  if (step.prepare === "demo") {
    setDemoOpen(true);
    try { await loadDemo(); } catch (_) { /* 目标等待会在超时后安全跳过此步 */ }
  }
}

async function showGuideStep() {
  if (!guide.active) return;
  const token = ++guide.renderToken;
  const step = GUIDE_STEPS[guide.index];
  clearGuideTargetHandler();
  await prepareGuideStep(step);
  if (!guide.active || token !== guide.renderToken) return;

  $("guide-kicker").textContent = step.kicker;
  $("guide-title").textContent = step.title;
  $("guide-copy").textContent = step.copy;
  $("guide-count").textContent = `${guide.index + 1} / ${GUIDE_STEPS.length}`;
  $("guide-back").disabled = guide.index === 0;
  $("guide-next").textContent = step.next || "下一步";
  $("guide-next").classList.toggle("hidden", Boolean(step.interactive));
  $("guide-preview").classList.toggle("hidden", !step.preview);
  $("guide-instruction").textContent = step.instruction || "";
  $("guide-instruction").classList.toggle("hidden", !step.instruction);
  $("guide-highlight").classList.toggle("interactive", Boolean(step.interactive));

  if (step.target) {
    const target = await waitForGuideTarget(step.target, token);
    if (!target) {
      guide.index = Math.min(guide.index + 1, GUIDE_STEPS.length - 1);
      showGuideStep();
      return;
    }
    guide.target = target;
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    target.scrollIntoView({ block: "center", behavior: reduceMotion ? "auto" : "smooth" });
    await new Promise((resolve) => setTimeout(resolve, reduceMotion ? 20 : 260));
    if (step.interactive) {
      guide.targetHandler = () => setTimeout(() => {
        if (guide.active && GUIDE_STEPS[guide.index].id === step.id) nextGuideStep();
      }, 180);
      target.addEventListener("click", guide.targetHandler);
    }
  }

  updateGuidePosition();
  requestAnimationFrame(() => (step.interactive ? guide.target : $("guide-card"))?.focus({ preventScroll: true }));
}

function startGuide({ force = false } = {}) {
  if (guide.active || (!force && guideStorage())) return;
  guide.active = true;
  guide.index = 0;
  guide.origin = {
    tab: activeTabName(),
    scrollTop: $("view-" + activeTabName())?.scrollTop || 0,
    windowY: window.scrollY,
    evidenceOpen: !$("why-detail").classList.contains("hidden"),
  };
  $("detail-overlay").classList.add("hidden");
  $("plan-overlay").classList.add("hidden");
  $("immersive-overlay").classList.add("hidden");
  setDemoOpen(false);
  switchTab("home");
  setWhyExpanded(false);
  $("guide-layer").classList.remove("hidden");
  $("guide-layer").setAttribute("aria-hidden", "false");
  document.body.classList.add("guide-open");
  showGuideStep();
}

function finishGuide(outcome) {
  if (!guide.active) return;
  const origin = guide.origin;
  guide.active = false;
  guide.renderToken += 1;
  clearGuideTargetHandler();
  guideStorage(outcome);
  $("guide-layer").classList.add("hidden");
  $("guide-layer").setAttribute("aria-hidden", "true");
  setDemoOpen(false);
  document.body.classList.remove("guide-open");
  setWhyExpanded(origin.evidenceOpen);
  switchTab(origin.tab);
  requestAnimationFrame(() => {
    const view = $("view-" + origin.tab);
    if (view) view.scrollTop = origin.scrollTop;
    window.scrollTo(0, origin.windowY);
    const returnFocus = origin.tab === "me" ? $("btn-guide-entry") : document.querySelector(`.tab[data-tab="${origin.tab}"]`);
    returnFocus?.focus({ preventScroll: true });
  });
}

function nextGuideStep() {
  if (!guide.active) return;
  if (guide.index === GUIDE_STEPS.length - 1) {
    finishGuide("completed");
    return;
  }
  guide.index += 1;
  showGuideStep();
}

function previousGuideStep() {
  if (!guide.active || guide.index === 0) return;
  guide.index -= 1;
  showGuideStep();
}

function initGuide() {
  $("guide-next").addEventListener("click", nextGuideStep);
  $("guide-back").addEventListener("click", previousGuideStep);
  $("guide-skip").addEventListener("click", () => finishGuide("skipped"));
  $("btn-guide-entry").addEventListener("click", () => startGuide({ force: true }));
  window.addEventListener("resize", updateGuidePosition);
  document.addEventListener("scroll", updateGuidePosition, true);
  document.addEventListener("keydown", (event) => {
    if (!guide.active) return;
    if (event.key === "Escape") finishGuide("skipped");
    else if (event.key === "ArrowLeft") previousGuideStep();
    else if (event.key === "ArrowRight" && !GUIDE_STEPS[guide.index].interactive) nextGuideStep();
  });
  const force = new URLSearchParams(window.location.search).get("guide") === "1";
  if (force || !guideStorage()) setTimeout(() => startGuide({ force }), 260);
}

// ============ 初始化 ============
updateHomeStartButton();
Promise.allSettled([loadHome(), loadHistory()]).then(initGuide);
