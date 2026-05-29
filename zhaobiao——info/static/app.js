const state = {
  runId: null,
  statusTimer: null,
  category: "bid",
  page: 1,
  pageSize: 20,
  counts: { bid: 0, win: 0, intent: 0 },
};

const els = {
  keywords: document.querySelector("#keywords"),
  startDate: document.querySelector("#startDate"),
  endDate: document.querySelector("#endDate"),
  polite: document.querySelector("#polite"),
  crawlBtn: document.querySelector("#crawlBtn"),
  statusText: document.querySelector("#statusText"),
  runId: document.querySelector("#runId"),
  resultBody: document.querySelector("#resultBody"),
  countBid: document.querySelector("#countBid"),
  countWin: document.querySelector("#countWin"),
  countIntent: document.querySelector("#countIntent"),
  downloadLink: document.querySelector("#downloadLink"),
  prevPage: document.querySelector("#prevPage"),
  nextPage: document.querySelector("#nextPage"),
  pageText: document.querySelector("#pageText"),
  tabs: document.querySelectorAll(".tab"),
};

async function api(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `HTTP ${response.status}`);
  }
  return response.json();
}

function setStatus(text) {
  els.statusText.textContent = text;
}

function setBusy(isBusy) {
  els.crawlBtn.disabled = isBusy;
  els.crawlBtn.textContent = isBusy ? "采集中" : "采集";
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function updateCounts(counts = {}) {
  state.counts = {
    bid: counts.bid || 0,
    win: counts.win || 0,
    intent: counts.intent || 0,
  };
  els.countBid.textContent = state.counts.bid;
  els.countWin.textContent = state.counts.win;
  els.countIntent.textContent = state.counts.intent;
}

function updateDownload() {
  if (!state.runId) {
    els.downloadLink.href = "#";
    els.downloadLink.setAttribute("aria-disabled", "true");
    return;
  }
  els.downloadLink.href = `/api/download/${state.runId}/${state.category}`;
  els.downloadLink.removeAttribute("aria-disabled");
}

function renderRows(rows) {
  if (!rows.length) {
    els.resultBody.innerHTML = '<tr><td colspan="10" class="empty">暂无数据</td></tr>';
    return;
  }
  els.resultBody.innerHTML = rows.map((row) => {
    const detail = row["详情页链接"] && row["详情页链接"] !== "null"
      ? `<a class="detail-link" href="${escapeHtml(row["详情页链接"])}" target="_blank" rel="noopener">打开</a>`
      : "null";
    return `
      <tr>
        <td>${escapeHtml(row["标题"])}</td>
        <td>${escapeHtml(row["搜索关键词"])}</td>
        <td>${escapeHtml(row["招标日期"])}</td>
        <td>${escapeHtml(row["金额信息"])}</td>
        <td>${escapeHtml(row["招标单位或招标人"])}</td>
        <td>${escapeHtml(row["中标单位或供应商"])}</td>
        <td>${escapeHtml(row["代理机构"])}</td>
        <td>${escapeHtml(row["项目编号"])}</td>
        <td>${escapeHtml(row["省份"])}</td>
        <td>${detail}</td>
      </tr>
    `;
  }).join("");
}

async function loadResults() {
  if (!state.runId) {
    renderRows([]);
    return;
  }
  const params = new URLSearchParams({
    category: state.category,
    page: String(state.page),
    page_size: String(state.pageSize),
  });
  const data = await api(`/api/results/${state.runId}?${params.toString()}`);
  renderRows(data.rows || []);
  const totalPages = Math.max(1, Math.ceil((data.total || 0) / state.pageSize));
  els.pageText.textContent = `第 ${state.page} 页 / 共 ${totalPages} 页`;
  els.prevPage.disabled = state.page <= 1;
  els.nextPage.disabled = state.page >= totalPages;
  updateDownload();
}

async function pollStatus() {
  if (!state.runId) return;
  const data = await api(`/api/status/${state.runId}`);
  updateCounts(data.counts || {});
  els.runId.textContent = `任务：${state.runId}`;
  if (data.status === "completed") {
    setStatus("采集完成");
    setBusy(false);
    clearInterval(state.statusTimer);
    state.statusTimer = null;
    await loadResults();
    return;
  }
  if (data.status === "failed") {
    setStatus("采集失败，请查看后端日志");
    setBusy(false);
    clearInterval(state.statusTimer);
    state.statusTimer = null;
    await loadResults();
    return;
  }
  setStatus(`采集中，已写入：招标 ${state.counts.bid} 条，中标 ${state.counts.win} 条，意向 ${state.counts.intent} 条`);
  await loadResults();
}

async function startCrawl() {
  const payload = {
    keywords: els.keywords.value.trim(),
    start_date: els.startDate.value,
    end_date: els.endDate.value,
    polite: els.polite.checked,
  };
  setBusy(true);
  setStatus("任务提交中");
  try {
    const data = await api("/api/crawl", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    state.runId = data.run_id;
    state.page = 1;
    updateCounts();
    await pollStatus();
    state.statusTimer = setInterval(() => {
      pollStatus().catch((error) => {
        setStatus(`状态刷新失败：${error.message}`);
      });
    }, 3000);
  } catch (error) {
    setStatus(`提交失败：${error.message}`);
    setBusy(false);
  }
}

async function loadDefaults() {
  const data = await api("/api/defaults");
  els.startDate.value = data.start_date;
  els.endDate.value = data.end_date;
  els.keywords.value = data.keywords;
}

els.crawlBtn.addEventListener("click", () => {
  startCrawl();
});

els.tabs.forEach((tab) => {
  tab.addEventListener("click", async () => {
    els.tabs.forEach((item) => item.classList.remove("active"));
    tab.classList.add("active");
    state.category = tab.dataset.category;
    state.page = 1;
    await loadResults();
  });
});

els.prevPage.addEventListener("click", async () => {
  state.page = Math.max(1, state.page - 1);
  await loadResults();
});

els.nextPage.addEventListener("click", async () => {
  state.page += 1;
  await loadResults();
});

loadDefaults().catch((error) => {
  setStatus(`默认参数加载失败：${error.message}`);
});
