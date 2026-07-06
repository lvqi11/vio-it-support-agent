const state = {
  lastResponse: null,
};

const $ = (selector) => document.querySelector(selector);

const statusCard = $("#statusCard");
const userInput = $("#user");
const departmentInput = $("#department");
const questionInput = $("#question");
const askBtn = $("#askBtn");
const clearBtn = $("#clearBtn");
const meta = $("#meta");
const answer = $("#answer");
const sources = $("#sources");
const ticket = $("#ticket");
const feedback = $("#feedback");
const syncBtn = $("#syncBtn");
const bookstackSyncBtn = $("#bookstackSyncBtn");
const bookstackAdminLink = $("#bookstackAdminLink");
const refreshStatusBtn = $("#refreshStatusBtn");
const clearTokenBtn = $("#clearTokenBtn");
const syncStatus = $("#syncStatus");
const syncDetails = $("#syncDetails");
const enterpriseStatus = $("#enterpriseStatus");
const serviceStatus = $("#serviceStatus");
const knowledgeCount = $("#knowledgeCount");
const llmMode = $("#llmMode");
const stageTitle = $("#stageTitle");
const stageText = $("#stageText");
const demoPrompts = document.querySelectorAll(".prompt-chip");
const lifecycleTabs = document.querySelectorAll(".lifecycle-tab");
const ADMIN_TOKEN_KEY = "itops_admin_token";

const lifecycleStages = {
  detect: {
    title: "识别问题",
    text: "结合用户描述、部门、场景关键词判断问题类型，优先处理打印、扫描、VPN、权限等试点高频场景。",
  },
  retrieve: {
    title: "检索知识",
    text: "从本地 Markdown 检索库召回 BookStack 与飞书同步来的 SOP、FAQ 和权限边界说明，并对 21F、VPN 等高频主题做优先排序。",
  },
  risk: {
    title: "风险判断",
    text: "对权限开通、账号变更、数据删除、生产配置等高风险意图给出人工介入提示，普通问答保持开放访问。",
  },
  ticket: {
    title: "工单草稿",
    text: "当问题需要人工跟进时，自动整理用户、部门、问题摘要、风险等级和建议处理方向，减少一线转派成本。",
  },
  learn: {
    title: "反馈沉淀",
    text: "用户反馈会写入本地日志，用于发现知识缺口；管理员可回到 BookStack 修订页面，再同步回本地检索库验证效果。",
  },
};

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `请求失败：${response.status}`);
  }

  return response.json();
}

function getAdminToken() {
  return window.localStorage.getItem(ADMIN_TOKEN_KEY) || "";
}

function getAdminHeaders() {
  const token = getAdminToken();
  return token ? { "X-Admin-Token": token } : {};
}

function requireAdminToken() {
  let token = getAdminToken();
  if (token) return token;

  token = window.prompt("请输入管理员密钥，用于执行知识库同步等管理操作：", "") || "";
  token = token.trim();
  if (token) {
    window.localStorage.setItem(ADMIN_TOKEN_KEY, token);
  }
  return token;
}

function clearAdminToken() {
  window.localStorage.removeItem(ADMIN_TOKEN_KEY);
}

function configureAdminLinks() {
  if (!bookstackAdminLink) return;
  const hostname = window.location.hostname || "localhost";
  bookstackAdminLink.href = `http://${hostname}:6875`;
}

async function loadHealth() {
  try {
    const data = await requestJson("/health");
    statusCard.textContent = `服务 ${data.status} / 文档 ${data.knowledge_documents} / ${data.llm_mode}`;
    if (serviceStatus) serviceStatus.textContent = data.status;
    if (knowledgeCount) knowledgeCount.textContent = data.knowledge_documents;
    if (llmMode) llmMode.textContent = data.llm_mode;
  } catch (error) {
    statusCard.textContent = `服务状态检查失败：${error.message}`;
    if (serviceStatus) serviceStatus.textContent = "异常";
  }
}

async function loadKnowledgeSources() {
  if (!syncStatus) return;
  if (!getAdminToken()) {
    syncStatus.textContent = "BookStack 后台作为主知识库。同步和状态概览仅管理员可用，点击同步时需要输入管理员密钥。";
    if (syncDetails) {
      syncDetails.innerHTML = "";
    }
    if (enterpriseStatus) {
      enterpriseStatus.innerHTML = "";
    }
    return;
  }

  try {
    const data = await requestJson("/api/admin/knowledge-dashboard", { headers: getAdminHeaders() });
    renderKnowledgeDashboard(data);
    await loadEnterpriseStatus();
  } catch (error) {
    if (error.message.includes("403")) {
      clearAdminToken();
      syncStatus.textContent = "管理员密钥无效或已变更，请点击同步后重新输入。";
    } else {
      syncStatus.textContent = `知识库同步状态读取失败：${error.message}`;
    }
    if (syncDetails) {
      syncDetails.innerHTML = "";
    }
    if (enterpriseStatus) {
      enterpriseStatus.innerHTML = "";
    }
  }
}

async function loadEnterpriseStatus() {
  if (!enterpriseStatus) return;

  try {
    const [readiness, contract] = await Promise.all([
      requestJson("/api/admin/readiness", { headers: getAdminHeaders() }),
      requestJson("/api/admin/dify/tool-contract", { headers: getAdminHeaders() }),
    ]);
    renderEnterpriseStatus(readiness, contract);
  } catch (error) {
    enterpriseStatus.innerHTML = `
      <div class="enterprise-card warning">
        <span>企业接入状态</span>
        <strong>读取失败</strong>
        <small>${escapeHtml(error.message)}</small>
      </div>
    `;
  }
}

function renderEnterpriseStatus(readiness, contract) {
  if (!enterpriseStatus) return;
  const tokens = readiness.tokens_configured || {};
  const integrations = readiness.integrations_configured || {};
  const protection = readiness.protection || {};
  const recommendations = readiness.recommendations || [];
  const tools = contract.tools || [];
  const statusClass = readiness.ready_for_dify ? "ready" : "warning";
  const statusText = readiness.ready_for_dify ? "Dify 可接入" : "待补配置";

  enterpriseStatus.innerHTML = `
    <div class="enterprise-card ${statusClass}">
      <span>企业就绪</span>
      <strong>${escapeHtml(statusText)}</strong>
      <small>${escapeHtml(readiness.status || "--")} / 知识库 ${escapeHtml(readiness.knowledge?.documents ?? "--")} 篇</small>
    </div>
    <div class="enterprise-card">
      <span>Dify 工具</span>
      <strong>${tools.length}</strong>
      <small>OpenAPI 与工具契约已生成</small>
    </div>
    <div class="enterprise-card">
      <span>服务密钥</span>
      <strong>${countConfigured(tokens)}/${Object.keys(tokens).length}</strong>
      <small>只显示配置状态，不显示密钥值</small>
    </div>
    <div class="enterprise-card">
      <span>外部集成</span>
      <strong>${countConfigured(integrations)}/${Object.keys(integrations).length}</strong>
      <small>LLM / BookStack / Netdata</small>
    </div>
    <div class="enterprise-card">
      <span>问答限流</span>
      <strong>${protection.ask_rate_limit_enabled ? "已开启" : "未开启"}</strong>
      <small>每分钟 ${escapeHtml(protection.ask_rate_limit_per_minute ?? "--")} 次</small>
    </div>
    ${
      recommendations.length
        ? `<div class="enterprise-note">${recommendations.slice(0, 2).map(escapeHtml).join("；")}</div>`
        : `<div class="enterprise-note ready">当前没有阻塞项，继续按 Dify 契约配置 scoped token。</div>`
    }
  `;
}

function countConfigured(values) {
  return Object.values(values || {}).filter(Boolean).length;
}

function renderKnowledgeDashboard(data) {
  const bookstackLast = renderSyncSummary(data.bookstack.last_sync);
  const feishuLast = renderSyncSummary(data.feishu.last_sync);
  syncStatus.textContent = `本地检索库 ${data.knowledge_documents} 篇；BookStack 主后台 ${data.bookstack.active_count}/${data.bookstack.source_count} 页启用；飞书辅助来源 ${data.feishu.active_count}/${data.feishu.source_count} 篇启用。`;
  if (!syncDetails) return;

  syncDetails.innerHTML = `
    <div class="sync-card">
      <span>本地检索库</span>
      <strong>${data.knowledge_documents}</strong>
      <small>当前可问答文档数</small>
    </div>
    <div class="sync-card">
      <span>BookStack 主后台</span>
      <strong>${data.bookstack.active_count}/${data.bookstack.source_count}</strong>
      <small>${escapeHtml(bookstackLast)}</small>
    </div>
    <div class="sync-card">
      <span>飞书辅助来源</span>
      <strong>${data.feishu.active_count}/${data.feishu.source_count}</strong>
      <small>${escapeHtml(feishuLast)}</small>
    </div>
  `;
}

function renderSyncSummary(record) {
  if (!record) return "尚无同步记录";
  const time = record.timestamp ? `（${formatDateTime(record.timestamp)}）` : "";
  return `最近同步${time}成功 ${record.success_count}/${record.total}，失败 ${record.failed_count}`;
}

function formatDateTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

async function handleBookStackSync() {
  if (!bookstackSyncBtn || !syncStatus) return;
  const token = requireAdminToken();
  if (!token) {
    syncStatus.textContent = "已取消同步：未输入管理员密钥。";
    return;
  }

  bookstackSyncBtn.disabled = true;
  bookstackSyncBtn.textContent = "同步中...";
  syncStatus.textContent = "正在从 BookStack 后台同步知识库到本地检索库...";

  try {
    const data = await requestJson("/api/sync-bookstack-knowledge", {
      method: "POST",
      headers: getAdminHeaders(),
    });
    syncStatus.textContent = `后台同步完成：成功 ${data.success_count} / ${data.total}，失败 ${data.failed_count}；当前知识库文档 ${data.knowledge_documents} 个`;
    await loadHealth();
    await loadKnowledgeSources();
  } catch (error) {
    if (error.message.includes("403")) {
      clearAdminToken();
      syncStatus.textContent = "同步失败：管理员密钥无效或已变更。";
    } else {
      syncStatus.textContent = `同步失败：${error.message}`;
    }
  } finally {
    bookstackSyncBtn.disabled = false;
    bookstackSyncBtn.textContent = "同步后台知识库";
  }
}

function riskClass(level) {
  if (level === "高") return "high";
  if (level === "中") return "medium";
  return "low";
}

function renderResponse(data) {
  state.lastResponse = data;
  meta.innerHTML = `
    <span class="badge">意图：${escapeHtml(data.intent)}</span>
    <span class="badge ${riskClass(data.risk_level)}">风险：${escapeHtml(data.risk_level)}</span>
    <span class="badge">${data.need_human ? "建议人工介入" : "可先自助排查"}</span>
  `;

  answer.classList.remove("empty");
  answer.textContent = cleanAnswerText(data.answer);

  if (data.sources && data.sources.length > 0) {
    sources.classList.remove("empty");
    sources.innerHTML = data.sources
      .map(
        (source) => {
          const bookstackUrl = buildBookStackSearchUrl(source.title);
          return `
          <div class="source-item">
            <strong>${escapeHtml(source.title)}</strong>
            <div>分类：${escapeHtml(source.category)}｜匹配度：${source.score}</div>
            <div>${escapeHtml(source.excerpt)}</div>
            <a href="${bookstackUrl}" target="_blank" rel="noreferrer">在 BookStack 后台查找</a>
          </div>
        `;
        },
      )
      .join("");
  } else {
    sources.classList.add("empty");
    sources.textContent = "未命中明确知识库来源，建议转人工或补充知识库。";
  }

  if (data.ticket_draft) {
    ticket.classList.remove("empty");
    ticket.textContent = Object.entries(data.ticket_draft)
      .map(([key, value]) => `${key}：${value}`)
      .join("\n");
  } else {
    ticket.classList.add("empty");
    ticket.textContent = "当前问题暂不需要自动生成工单草稿。";
  }

  feedback.classList.remove("hidden");
}

function buildBookStackSearchUrl(title) {
  const hostname = window.location.hostname || "localhost";
  return `http://${hostname}:6875/search?term=${encodeURIComponent(title)}`;
}

function cleanAnswerText(value) {
  return String(value || "")
    .replaceAll("**", "")
    .replaceAll("__", "")
    .replaceAll("```", "")
    .replaceAll("`", "")
    .replace(/^#{1,6}\s*/gm, "")
    .replace(/^\s*[-*]\s+/gm, "")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

async function handleAsk() {
  const question = questionInput.value.trim();
  if (!question) {
    answer.classList.remove("empty");
    answer.textContent = "请先输入 IT 问题描述。";
    return;
  }

  askBtn.disabled = true;
  askBtn.textContent = "处理中...";
  feedback.classList.add("hidden");

  try {
    const data = await requestJson("/api/ask", {
      method: "POST",
      body: JSON.stringify({
        question,
        user: userInput.value.trim() || null,
        department: departmentInput.value.trim() || null,
      }),
    });
    renderResponse(data);
  } catch (error) {
    answer.classList.remove("empty");
    answer.textContent = `处理失败：${error.message}`;
  } finally {
    askBtn.disabled = false;
    askBtn.textContent = "提交问题";
  }
}

async function handleFeedback(event) {
  const button = event.target.closest("button[data-rating]");
  if (!button || !state.lastResponse) return;

  const rating = button.dataset.rating;
  const comment = window.prompt("可选：请补充反馈原因", "") || null;

  try {
    await requestJson("/api/feedback", {
      method: "POST",
      body: JSON.stringify({
        question: state.lastResponse.question,
        answer: state.lastResponse.answer,
        rating,
        comment,
        user: userInput.value.trim() || null,
      }),
    });
    button.textContent = "已记录";
  } catch (error) {
    window.alert(`反馈提交失败：${error.message}`);
  }
}

async function handleSyncKnowledge() {
  if (!syncBtn || !syncStatus) return;
  const token = requireAdminToken();
  if (!token) {
    syncStatus.textContent = "已取消同步：未输入管理员密钥。";
    return;
  }

  syncBtn.disabled = true;
  syncBtn.textContent = "同步中...";
  syncStatus.textContent = "正在从飞书拉取白名单文档并更新本地知识库...";

  try {
    const data = await requestJson("/api/sync-feishu-knowledge", {
      method: "POST",
      headers: getAdminHeaders(),
    });
    syncStatus.textContent = `同步完成：成功 ${data.success_count} / ${data.total}，失败 ${data.failed_count}；当前知识库文档 ${data.knowledge_documents} 个`;
    await loadHealth();
    await loadKnowledgeSources();
  } catch (error) {
    if (error.message.includes("403")) {
      clearAdminToken();
      syncStatus.textContent = "同步失败：管理员密钥无效或已变更。";
    } else {
      syncStatus.textContent = `同步失败：${error.message}`;
    }
  } finally {
    syncBtn.disabled = false;
    syncBtn.textContent = "同步飞书知识库";
  }
}

function clearForm() {
  questionInput.value = "";
  meta.innerHTML = "";
  answer.className = "answer empty";
  answer.textContent = "提交问题后，这里会显示知识库增强答案。";
  sources.className = "sources empty";
  sources.textContent = "暂无来源";
  ticket.className = "ticket empty";
  ticket.textContent = "如需人工介入，这里会自动生成工单草稿。";
  feedback.classList.add("hidden");
  state.lastResponse = null;
}

function useDemoPrompt(event) {
  const button = event.currentTarget;
  questionInput.value = button.dataset.question || button.textContent.trim();
  questionInput.focus();
}

function switchLifecycleStage(event) {
  const button = event.currentTarget;
  const stage = lifecycleStages[button.dataset.stage];
  if (!stage || !stageTitle || !stageText) return;

  lifecycleTabs.forEach((item) => {
    item.classList.toggle("active", item === button);
  });
  stageTitle.textContent = stage.title;
  stageText.textContent = stage.text;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

askBtn.addEventListener("click", handleAsk);
clearBtn.addEventListener("click", clearForm);
feedback.addEventListener("click", handleFeedback);
if (syncBtn) {
  syncBtn.addEventListener("click", handleSyncKnowledge);
}
if (bookstackSyncBtn) {
  bookstackSyncBtn.addEventListener("click", handleBookStackSync);
}
if (refreshStatusBtn) {
  refreshStatusBtn.addEventListener("click", async () => {
    const token = requireAdminToken();
    if (!token) {
      syncStatus.textContent = "已取消刷新：未输入管理员密钥。";
      return;
    }
    await loadKnowledgeSources();
  });
}
if (clearTokenBtn) {
  clearTokenBtn.addEventListener("click", () => {
    clearAdminToken();
    syncStatus.textContent = "已清除本浏览器保存的管理员密钥。";
    if (syncDetails) {
      syncDetails.innerHTML = "";
    }
  });
}
demoPrompts.forEach((button) => {
  button.addEventListener("click", useDemoPrompt);
});
lifecycleTabs.forEach((button) => {
  button.addEventListener("click", switchLifecycleStage);
});
questionInput.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
    handleAsk();
  }
});

configureAdminLinks();
loadHealth();
loadKnowledgeSources();
