const apiBase = window.location.protocol === "file:" ? "http://localhost:8000" : "";
let trendChart = null;
let emotionChart = null;
let viewVersion = 0;
let requestInProgress = false;

async function apiRequest(path, options) {
  const response = await fetch(apiBase + path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || data.detail || `Request failed (${response.status})`);
  return data;
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function titleCase(value) {
  if (value.toLowerCase() === "youtube") return "YouTube";
  return value.charAt(0).toUpperCase() + value.slice(1);
}

const emotionColors = {
  joy: "#eab308", sadness: "#4169e1", anger: "#ef4444", fear: "#8b5cf6",
  surprise: "#22c55e", neutral: "#94a3b8", disgust: "#0d9488"
};

function renderEmotions(stats = {}) {
  const list = document.querySelector("#emotions .emotion-list");
  list.replaceChildren();
  if (emotionChart) {
    emotionChart.destroy();
    emotionChart = null;
  }
  const entries = Object.entries(stats).sort((a, b) => b[1] - a[1]);
  document.querySelector(".emotion-chart-wrap").hidden = !entries.length || typeof Chart === "undefined";
  if (!entries.length) {
    list.append(element("p", "", "Analyze a URL to see its emotion breakdown."));
    return;
  }
  for (const [name, value] of entries) {
    const item = element("div", "emotion-item");
    const info = element("div", "emotion-info");
    info.append(element("span", "", titleCase(name)), element("span", "emotion-value", value + "%"));
    const bar = element("div", "progress-bar");
    const progress = element("div", "progress");
    progress.style.width = value + "%";
    progress.style.backgroundColor = emotionColors[name] || "#94a3b8";
    bar.append(progress);
    item.append(info, bar);
    list.append(item);
  }
  if (typeof Chart !== "undefined") {
    emotionChart = new Chart(document.getElementById("emotionPieChart"), {
      type: "pie",
      data: {
        labels: entries.map(([name]) => titleCase(name)),
        datasets: [{ data: entries.map(([, value]) => value),
          backgroundColor: entries.map(([name]) => emotionColors[name] || "#94a3b8") }]
      },
      options: { responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false },
          tooltip: { callbacks: { label: ctx => `${ctx.label}: ${ctx.raw}%` } } } }
    });
  }
}

let trendBounds = null;
let trendRequest = 0;

function localDateTime(date) {
  const value = new Date(date);
  const offset = value.getTimezoneOffset() * 60000;
  return new Date(value.getTime() - offset).toISOString().slice(0, 19);
}

function resetTrendControls() {
  trendBounds = null;
  document.getElementById("trend-range").value = "all";
  document.getElementById("custom-range").hidden = true;
}

function formatTrendTime(value, interval) {
  const date = new Date(value);
  return interval === "hour"
    ? date.toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric" })
    : date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

function drawTrendFallback(points, start, end, interval, sentiment) {
  const host = document.getElementById("trend-fallback");
  const ns = "http://www.w3.org/2000/svg";
  function svgElement(tag, attrs, text) {
    const node = document.createElementNS(ns, tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    if (text !== undefined) node.textContent = text;
    return node;
  }
  const svg = svgElement("svg", { viewBox: "0 0 600 270", role: "img", "aria-label": titleCase(sentiment) + " sentiment over time" });
  const left = 44, right = 580, top = 15, bottom = 222;
  const x = time => left + (time - start) / Math.max(1, end - start) * (right - left);
  const y = value => bottom - value / 100 * (bottom - top);
  for (const value of [0, 25, 50, 75, 100]) {
    svg.append(svgElement("line", { x1: left, x2: right, y1: y(value), y2: y(value), stroke: "var(--line)" }),
      svgElement("text", { x: left - 6, y: y(value) + 4, "text-anchor": "end", fill: "var(--muted)", "font-size": 12 }, value + "%"));
  }
  const coords = points.map(point => [x(point.x), y(point.y)]);
  svg.append(svgElement("polyline", { points: coords.map(pair => pair.join(",")).join(" "), fill: "none",
    stroke: "#168b90", "stroke-width": 3, "stroke-linejoin": "round" }));
  points.forEach((point, index) => {
    const dot = svgElement("circle", { cx: coords[index][0], cy: coords[index][1], r: 4, fill: "#168b90" });
    dot.append(svgElement("title", {}, formatTrendTime(point.x, interval) + ": " + point.y + "% " + sentiment + " (" + point.count + " comments)"));
    svg.append(dot);
  });
  svg.append(svgElement("text", { x: left, y: 249, fill: "var(--muted)", "font-size": 12 }, formatTrendTime(start, interval)),
    svgElement("text", { x: right, y: 264, "text-anchor": "end", fill: "var(--muted)", "font-size": 12 }, formatTrendTime(end, interval)));
  host.append(svg);
}

async function initializeCharts() {
  const request = ++trendRequest;
  const platform = document.getElementById("platform").value;
  const status = document.getElementById("trend-status");
  const range = document.getElementById("trend-range").value;
  const interval = document.getElementById("trend-interval").value;
  const sentiment = document.getElementById("trend-sentiment").value;
  const params = new URLSearchParams({ platform, interval });
  if (trendBounds && range !== "all") {
    const end = new Date(trendBounds.end);
    if (range === "custom") {
      const startInput = document.getElementById("trend-start").value;
      const endInput = document.getElementById("trend-end").value;
      if (!startInput || !endInput || new Date(startInput) > new Date(endInput)) {
        status.textContent = "Choose a valid start and end time.";
        return;
      }
      params.set("start", new Date(startInput).toISOString());
      params.set("end", new Date(endInput).toISOString());
    } else {
      const hours = { "24h": 24, "7d": 168, "30d": 720 }[range];
      params.set("start", new Date(end.getTime() - hours * 3600000).toISOString());
    }
  }
  status.textContent = "Loading trend…";
  try {
    const data = await apiRequest("/sentiment-trends?" + params);
    if (request !== trendRequest || platform !== document.getElementById("platform").value) return;
    if (trendChart) { trendChart.destroy(); trendChart = null; }
    const fallback = document.getElementById("trend-fallback");
    const wrapper = document.querySelector(".chart-wrapper");
    fallback.replaceChildren();
    wrapper.hidden = true;
    if (!data.uploaded_at) {
      trendBounds = null;
      status.textContent = "Analyze a URL to see its sentiment timeline.";
      return;
    }
    trendBounds = { start: data.uploaded_at, end: data.available_until };
    const startInput = document.getElementById("trend-start");
    const endInput = document.getElementById("trend-end");
    if (range !== "custom") {
      startInput.value = localDateTime(trendBounds.start);
      endInput.value = localDateTime(trendBounds.end);
    }
    startInput.min = endInput.min = localDateTime(trendBounds.start);
    startInput.max = endInput.max = localDateTime(trendBounds.end);
    const start = new Date(data.start).getTime();
    const end = new Date(data.end).getTime();
    const points = data.buckets.map(bucket => ({
      x: Math.max(start, new Date(bucket.time).getTime()), y: bucket[sentiment], count: bucket.count
    }));
    const sample = data.comments_analyzed + " analyzed";
    status.textContent = points.length
      ? titleCase(sentiment) + " share by " + data.interval + " · " + sample + " of " + data.comments_seen + " comments"
      : "No analyzed comments in this time range.";
    if (!points.length) return;
    if (typeof Chart === "undefined") {
      drawTrendFallback(points, start, end, data.interval, sentiment);
      return;
    }
    wrapper.hidden = false;
    trendChart = new Chart(document.getElementById("redditChart"), {
      type: "line",
      data: { datasets: [{ label: titleCase(sentiment) + " sentiment", data: points, borderColor: "#168b90",
        backgroundColor: "#168b90", tension: 0.15, pointRadius: 4, pointHoverRadius: 6 }] },
      options: {
        responsive: true, maintainAspectRatio: false, parsing: false,
        plugins: { legend: { display: false }, tooltip: { callbacks: {
          title: items => items.length ? formatTrendTime(items[0].raw.x, data.interval) : "",
          label: item => item.raw.y + "% " + sentiment + " · " + item.raw.count + " comments"
        } } },
        scales: {
          x: { type: "linear", min: start, max: Math.max(start + 1000, end),
            ticks: { maxTicksLimit: 5, callback: value => formatTrendTime(value, data.interval) } },
          y: { min: 0, max: 100, ticks: { callback: value => value + "%" } }
        }
      }
    });
  } catch (error) {
    if (request !== trendRequest) return;
    if (trendChart) { trendChart.destroy(); trendChart = null; }
    document.getElementById("trend-fallback").replaceChildren();
    document.querySelector(".chart-wrapper").hidden = true;
    status.textContent = "Could not load trend. " + error.message;
  }
}

function renderAnalysis(data) {
  const results = document.getElementById("results");
  results.replaceChildren();
  const card = element("div", "analysis-result");
  card.append(element("h3", "", "Analysis Results"));
  card.append(element("p", "", data.comments_analyzed + " comments analyzed"));
  const stats = element("div", "result-details");
  for (const [name, value] of Object.entries(data.sentiment_stats)) {
    stats.append(element("div", "result-detail", titleCase(name) + ": " + value + "%"));
  }
  card.append(stats);
  const filters = element("div", "emotion-buttons");
  const comments = element("div", "comments-list");
  const heading = element("h4", "", "Sample comments");
  function showComments(items) {
    comments.replaceChildren();
    if (!items.length) comments.append(element("p", "", "No matching comments."));
    for (const item of items) {
      const comment = element("div", "comment-item");
      comment.append(element("p", "", item.text));
      comment.append(element("small", "", [item.sentiment.label, item.emotion.label].map(titleCase).join(" · ")));
      comments.append(comment);
    }
  }
  function setActive(button) {
    filters.querySelectorAll("button").forEach(b => b.classList.toggle("active", b === button));
  }
  const all = element("button", "emotion-filter-btn active", "All");
  all.type = "button";
  all.onclick = () => { setActive(all); heading.textContent = "Sample comments"; showComments(data.sample_comments); };
  filters.append(all);
  for (const [name, value] of Object.entries(data.emotion_stats)) {
    const button = element("button", "emotion-filter-btn", titleCase(name) + " " + value + "%");
    button.type = "button";
    button.onclick = async () => {
      setActive(button);
      comments.replaceChildren(element("p", "", "Loading comments…"));
      try {
        const filtered = await apiRequest("/filter-comments", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ keyword: name, filter_type: "emotion", analysis_id: data.analysis_id })
        });
        if (button.classList.contains("active")) {
          heading.textContent = titleCase(name) + " comments (" + filtered.count + ")";
          showComments(filtered.comments);
        }
      } catch (error) {
        if (button.classList.contains("active")) comments.replaceChildren(element("p", "error", error.message));
      }
    };
    filters.append(button);
  }
  card.append(element("h4", "", "Filter by emotion"), filters, heading, comments);
  results.append(card);
  showComments(data.sample_comments);
}

async function analyzeComments() {
  if (requestInProgress) return;
  const platform = document.getElementById("platform").value;
  const input = document.getElementById("input").value.trim();
  const results = document.getElementById("results");
  if (!input) {
    results.replaceChildren(element("p", "error", "Enter a video or post URL."));
    return;
  }
  requestInProgress = true;
  viewVersion++;
  const button = document.querySelector(".analyze-button");
  button.disabled = true;
  const mode = document.getElementById("analysis-mode").value;
  results.replaceChildren(element("p", "loading", mode === "all"
    ? "Fetching and analyzing all available comments. This may take a long time…"
    : "Fetching and analyzing a random sample…"));
  try {
    const data = await apiRequest("/analyze", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform, input, mode })
    });
    if (platform === document.getElementById("platform").value) {
      viewVersion++;
      renderAnalysis(data);
      renderEmotions(data.emotion_stats);
      resetTrendControls();
    }
    await Promise.all([initializeCharts(), fetchLatestComments()]);
  } catch (error) {
    results.replaceChildren(element("p", "error", error.message));
  } finally {
    requestInProgress = false;
    button.disabled = false;
  }
}

async function fetchLatestComments() {
  const list = document.querySelector(".latest-comments-section .comments-list");
  const platform = document.getElementById("platform").value;
  try {
    const data = await apiRequest("/top-comments?platform=" + encodeURIComponent(platform));
    if (platform !== document.getElementById("platform").value) return;
    list.replaceChildren();
    if (!data.comments.length) list.append(element("p", "", "No analyzed comments for this platform yet."));
    for (const item of data.comments) {
      const comment = element("div", "comment-item");
      comment.append(element("p", "", item.content), element("small", "", titleCase(item.sentiment)));
      list.append(comment);
    }
  } catch (error) {
    list.replaceChildren(element("p", "error", error.message));
  }
}

async function loadPlatformAnalysis() {
  const version = ++viewVersion;
  const platform = document.getElementById("platform").value;
  document.getElementById("results").replaceChildren();
  renderEmotions();
  try {
    const data = await apiRequest("/latest-analysis?platform=" + encodeURIComponent(platform));
    if (version !== viewVersion) return;
    if (data.analysis) {
      renderAnalysis(data.analysis);
      renderEmotions(data.analysis.emotion_stats);
    }
  } catch (error) {
    if (version === viewVersion) {
      document.getElementById("results").replaceChildren(element("p", "error", error.message));
    }
  }
}

function updateChartTheme() {
  if (typeof Chart === "undefined") return;
  const dark = document.documentElement.classList.contains("dark");
  Chart.defaults.color = dark ? "#b0c2cb" : "#506570";
  Chart.defaults.borderColor = dark ? "#344952" : "#d8e2e5";
  if (trendChart) trendChart.update();
  if (emotionChart) emotionChart.update();
}

document.addEventListener("DOMContentLoaded", () => {
  updateChartTheme();
  document.getElementById("platform").addEventListener("change", () => {
    resetTrendControls();
    loadPlatformAnalysis();
    initializeCharts();
    fetchLatestComments();
  });
  document.getElementById("analysis-mode").addEventListener("change", event => {
    document.getElementById("mode-hint").textContent = event.target.value === "all"
      ? "All mode analyzes every comment returned by the platform. This may take a long time and consume API quota. YouTube excludes replies."
      : "Random mode samples up to 200 comments across the available timeline. YouTube includes top-level comments only.";
  });
  document.getElementById("trend-range").addEventListener("change", event => {
    const custom = event.target.value === "custom";
    document.getElementById("custom-range").hidden = !custom;
    if (!custom) initializeCharts();
  });
  document.getElementById("trend-sentiment").addEventListener("change", () => initializeCharts());
  document.getElementById("trend-interval").addEventListener("change", () => initializeCharts());
  document.getElementById("trend-controls").addEventListener("submit", event => {
    event.preventDefault();
    initializeCharts();
  });
  document.getElementById("analysis-form").addEventListener("submit", event => {
    event.preventDefault();
    analyzeComments();
  });
  loadPlatformAnalysis();
  initializeCharts();
  fetchLatestComments();
});
