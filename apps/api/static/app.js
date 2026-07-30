const API = window.APP_CONFIG.apiPrefix;

const state = {
  token: localStorage.getItem("access_token") || "",
  csrf: readCookie("csrf_token"),
  user: null,
  currentView: "overview",
  selectedWorkflowId: null,
  workflows: [],
  builder: { nodes: [], edges: [], selectedNodeId: null, linkMode: false, linkSource: null },
  socket: null,
};

const $ = (id) => document.getElementById(id);

function readCookie(name) {
  return document.cookie
    .split("; ")
    .find((row) => row.startsWith(`${name}=`))
    ?.split("=")[1] || "";
}

async function api(path, options = {}) {
  const headers = options.headers || {};
  if (!(options.body instanceof FormData)) headers["Content-Type"] = "application/json";
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  state.csrf = state.csrf || readCookie("csrf_token");
  if (state.csrf) headers["X-CSRF-Token"] = decodeURIComponent(state.csrf);
  const response = await fetch(`${API}${path}`, { ...options, headers, credentials: "same-origin" });
  if (response.status === 401) {
    showAuth("Session expired.");
    throw new Error("Authentication required.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(Array.isArray(body.detail) ? JSON.stringify(body.detail) : body.detail);
  }
  if (response.status === 204) return null;
  return response.json();
}

function showAuth(message = "") {
  $("auth-screen").classList.remove("hidden");
  $("app-shell").classList.add("hidden");
  $("auth-error").textContent = message;
}

function showApp() {
  $("auth-screen").classList.add("hidden");
  $("app-shell").classList.remove("hidden");
}

function setView(name) {
  state.currentView = name;
  document.querySelectorAll(".sidebar nav button").forEach((button) => {
    button.classList.toggle("active", button.dataset.view === name);
  });
  document.querySelectorAll(".view").forEach((view) => view.classList.remove("active"));
  $(`view-${name}`).classList.add("active");
  $("view-title").textContent = name.charAt(0).toUpperCase() + name.slice(1);
  refreshCurrentView();
}

function addEvent(event, payload = {}) {
  const item = document.createElement("div");
  item.className = "event-item";
  item.innerHTML = `<strong>${event}</strong><small>${new Date().toLocaleTimeString()}</small><pre>${escapeHtml(JSON.stringify(payload, null, 2))}</pre>`;
  $("event-stream").prepend(item);
  while ($("event-stream").children.length > 50) $("event-stream").lastChild.remove();
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[char]);
}

async function login(event) {
  event.preventDefault();
  $("auth-error").textContent = "";
  try {
    const data = await api("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email: $("auth-email").value, password: $("auth-password").value }),
    });
    state.token = data.access_token;
    state.csrf = data.csrf_token;
    state.user = data.user;
    localStorage.setItem("access_token", state.token);
    afterAuth();
  } catch (error) {
    $("auth-error").textContent = error.message;
  }
}

async function register() {
  $("auth-error").textContent = "";
  try {
    await api("/auth/register", {
      method: "POST",
      body: JSON.stringify({
        email: $("auth-email").value,
        full_name: $("auth-email").value.split("@")[0],
        password: $("auth-password").value,
      }),
    });
    await login(new Event("submit"));
  } catch (error) {
    $("auth-error").textContent = error.message;
  }
}

async function afterAuth() {
  if (!state.user) state.user = await api("/auth/me");
  $("current-user").textContent = `${state.user.full_name} (${state.user.role})`;
  showApp();
  connectSocket();
  await refreshCurrentView();
}

function connectSocket() {
  if (state.socket) state.socket.close();
  const protocol = location.protocol === "https:" ? "wss" : "ws";
  state.socket = new WebSocket(`${protocol}://${location.host}/ws/events?token=${encodeURIComponent(state.token)}`);
  state.socket.onopen = () => {
    $("connection-state").textContent = "online";
    $("connection-state").classList.add("online");
  };
  state.socket.onclose = () => {
    $("connection-state").textContent = "offline";
    $("connection-state").classList.remove("online");
  };
  state.socket.onmessage = (message) => {
    const data = JSON.parse(message.data);
    addEvent(data.event, data.payload);
    if (["agent.run.completed", "workflow.run.completed", "workflow.run.failed"].includes(data.event)) {
      refreshCurrentView();
    }
  };
}

async function refreshCurrentView() {
  if (!state.token) return;
  const loaders = {
    overview: loadOverview,
    agents: loadAgents,
    workflows: loadWorkflows,
    analytics: loadAnalytics,
    users: loadUsers,
    settings: loadSettings,
  };
  await loaders[state.currentView]().catch((error) => addEvent("ui.error", { message: error.message }));
}

async function loadOverview() {
  const summary = await api("/analytics/summary");
  $("metric-users").textContent = summary.users;
  $("metric-agent-runs").textContent = summary.agent_runs;
  $("metric-workflow-runs").textContent = summary.workflow_runs;
  $("metric-queued-jobs").textContent = summary.queued_jobs;
  $("audit-list").innerHTML = summary.recent_events
    .map((event) => `<div class="list-item"><strong>${escapeHtml(event.action)}</strong><small>${escapeHtml(event.resource_type)} ${escapeHtml(event.resource_id || "")}</small></div>`)
    .join("");
}

async function runAgent() {
  const run = await api("/agents/runs", {
    method: "POST",
    body: JSON.stringify({ prompt: $("agent-prompt").value, async_execution: $("agent-async").checked }),
  });
  addEvent("agent.run.queued", { run_id: run.id, status: run.status });
  await loadAgents();
}

async function loadAgents() {
  const runs = await api("/agents/runs");
  $("agent-runs").innerHTML = runs.map((run) => `
    <button class="list-item" data-run-id="${run.id}">
      <strong>${escapeHtml(run.status)}</strong>
      <small>${escapeHtml(run.prompt.slice(0, 120))}</small>
    </button>`).join("");
  document.querySelectorAll("[data-run-id]").forEach((button) => {
    button.addEventListener("click", () => loadAgentMessages(button.dataset.runId));
  });
  if (runs[0]) await loadAgentMessages(runs[0].id);
}

async function loadAgentMessages(runId) {
  const messages = await api(`/agents/runs/${runId}/messages`);
  $("agent-messages").innerHTML = messages.map((message) => `
    <article class="message-item">
      <strong>${escapeHtml(message.agent_name)}</strong>
      <small>${new Date(message.created_at).toLocaleString()}</small>
      <pre>${escapeHtml(message.content)}</pre>
    </article>`).join("");
}

function defaultNodeConfig(type) {
  const configs = {
    "trigger.manual": {},
    "trigger.schedule": {},
    "action.transform": { template: "Input: {{ input }}" },
    "action.http": { method: "GET", url: "https://example.com" },
    "action.ai_task": { prompt: "Process this workflow input: {{ input }}" },
    "action.memory_write": { namespace: "workflow", content: "{{ input }}" },
    "action.memory_search": { namespace: "workflow", query: "{{ input }}", limit: 5 },
    "action.notify": { message: "Workflow completed" },
  };
  return configs[type] || {};
}

function addNode(type) {
  const count = state.builder.nodes.length + 1;
  state.builder.nodes.push({
    id: `${type.replace(".", "-")}-${count}`,
    type,
    position: { x: 80 + count * 28, y: 70 + count * 24 },
    config: defaultNodeConfig(type),
  });
  renderWorkflowBuilder();
}

function renderWorkflowBuilder() {
  const canvas = $("workflow-canvas");
  canvas.innerHTML = "";
  for (const node of state.builder.nodes) {
    const element = document.createElement("div");
    element.className = "workflow-node";
    if (state.builder.selectedNodeId === node.id) element.classList.add("selected");
    if (state.builder.linkSource === node.id) element.classList.add("link-source");
    element.style.left = `${node.position.x}px`;
    element.style.top = `${node.position.y}px`;
    element.dataset.nodeId = node.id;
    element.innerHTML = `<strong>${escapeHtml(node.id)}</strong><small>${escapeHtml(node.type)}</small>`;
    element.addEventListener("mousedown", startDrag);
    element.addEventListener("click", selectOrLinkNode);
    canvas.appendChild(element);
  }
  renderEdges();
}

function startDrag(event) {
  if (event.button !== 0) return;
  const node = state.builder.nodes.find((item) => item.id === event.currentTarget.dataset.nodeId);
  const startX = event.clientX;
  const startY = event.clientY;
  const original = { ...node.position };
  function move(moveEvent) {
    node.position.x = Math.max(0, original.x + moveEvent.clientX - startX);
    node.position.y = Math.max(0, original.y + moveEvent.clientY - startY);
    renderWorkflowBuilder();
  }
  function up() {
    window.removeEventListener("mousemove", move);
    window.removeEventListener("mouseup", up);
  }
  window.addEventListener("mousemove", move);
  window.addEventListener("mouseup", up);
}

function selectOrLinkNode(event) {
  event.stopPropagation();
  const nodeId = event.currentTarget.dataset.nodeId;
  if (state.builder.linkMode) {
    if (!state.builder.linkSource) {
      state.builder.linkSource = nodeId;
    } else if (state.builder.linkSource !== nodeId) {
      state.builder.edges.push({ source: state.builder.linkSource, target: nodeId });
      state.builder.linkSource = null;
      state.builder.linkMode = false;
      $("link-mode-button").classList.remove("danger");
    }
  }
  state.builder.selectedNodeId = nodeId;
  showNodeProperties();
  renderWorkflowBuilder();
}

function renderEdges() {
  const svg = $("edge-layer");
  svg.innerHTML = "";
  const lookup = Object.fromEntries(state.builder.nodes.map((node) => [node.id, node]));
  for (const edge of state.builder.edges) {
    const source = lookup[edge.source];
    const target = lookup[edge.target];
    if (!source || !target) continue;
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", source.position.x + 156);
    line.setAttribute("y1", source.position.y + 35);
    line.setAttribute("x2", target.position.x);
    line.setAttribute("y2", target.position.y + 35);
    line.setAttribute("stroke", "#2878d0");
    line.setAttribute("stroke-width", "3");
    line.setAttribute("marker-end", "url(#arrow)");
    svg.appendChild(line);
  }
}

function showNodeProperties() {
  const node = state.builder.nodes.find((item) => item.id === state.builder.selectedNodeId);
  $("selected-node-label").textContent = node ? `${node.id} / ${node.type}` : "No node selected";
  $("node-config").value = node ? JSON.stringify(node.config, null, 2) : "{}";
}

function applyNodeConfig() {
  const node = state.builder.nodes.find((item) => item.id === state.builder.selectedNodeId);
  if (!node) return;
  node.config = JSON.parse($("node-config").value || "{}");
  renderWorkflowBuilder();
}

function workflowDefinition() {
  return {
    nodes: state.builder.nodes.map((node) => ({
      id: node.id,
      type: node.type,
      position: node.position,
      config: node.config,
    })),
    edges: state.builder.edges,
  };
}

async function saveWorkflow() {
  const payload = {
    name: $("workflow-name").value || "Untitled workflow",
    description: "Managed from dashboard",
    definition: workflowDefinition(),
    is_active: true,
    schedule_cron: $("workflow-cron").value || null,
  };
  const method = state.selectedWorkflowId ? "PATCH" : "POST";
  const path = state.selectedWorkflowId ? `/workflows/${state.selectedWorkflowId}` : "/workflows";
  const workflow = await api(path, { method, body: JSON.stringify(payload) });
  state.selectedWorkflowId = workflow.id;
  await loadWorkflows();
  addEvent("workflow.saved", { workflow_id: workflow.id });
}

async function executeWorkflow() {
  if (!state.selectedWorkflowId) await saveWorkflow();
  const run = await api(`/workflows/${state.selectedWorkflowId}/execute`, {
    method: "POST",
    body: JSON.stringify({ input: { source: "dashboard", at: new Date().toISOString() }, async_execution: true }),
  });
  addEvent("workflow.run.queued", { run_id: run.id });
}

async function loadWorkflows() {
  state.workflows = await api("/workflows");
  $("workflow-list").innerHTML = state.workflows.map((workflow) => `
    <button class="secondary" data-workflow-id="${workflow.id}">${escapeHtml(workflow.name)}</button>`).join("");
  document.querySelectorAll("[data-workflow-id]").forEach((button) => {
    button.addEventListener("click", () => loadWorkflow(button.dataset.workflowId));
  });
  if (!state.builder.nodes.length) {
    state.builder.nodes = [
      { id: "manual-1", type: "trigger.manual", position: { x: 64, y: 90 }, config: {} },
      { id: "ai-1", type: "action.ai_task", position: { x: 300, y: 90 }, config: defaultNodeConfig("action.ai_task") },
      { id: "notify-1", type: "action.notify", position: { x: 540, y: 90 }, config: defaultNodeConfig("action.notify") },
    ];
    state.builder.edges = [{ source: "manual-1", target: "ai-1" }, { source: "ai-1", target: "notify-1" }];
    renderWorkflowBuilder();
  }
}

function loadWorkflow(workflowId) {
  const workflow = state.workflows.find((item) => item.id === workflowId);
  if (!workflow) return;
  state.selectedWorkflowId = workflow.id;
  $("workflow-name").value = workflow.name;
  $("workflow-cron").value = workflow.schedule_cron || "";
  state.builder.nodes = workflow.definition.nodes || [];
  state.builder.edges = workflow.definition.edges || [];
  state.builder.selectedNodeId = null;
  renderWorkflowBuilder();
  showNodeProperties();
}

async function loadAnalytics() {
  const summary = await api("/analytics/summary");
  $("analytics-table").innerHTML = Object.entries({
    Users: summary.users,
    "Agent runs": summary.agent_runs,
    "Workflow runs": summary.workflow_runs,
    "Queued jobs": summary.queued_jobs,
    "Failed jobs": summary.failed_jobs,
  }).map(([label, value]) => `<div><strong>${escapeHtml(label)}</strong><p>${escapeHtml(value)}</p></div>`).join("");
}

async function loadUsers() {
  const users = await api("/users");
  $("users-list").innerHTML = users.map((user) => `
    <article class="list-item">
      <strong>${escapeHtml(user.full_name)}</strong>
      <small>${escapeHtml(user.email)} / ${escapeHtml(user.role)} / ${user.is_active ? "active" : "inactive"}</small>
    </article>`).join("");
}

async function loadSettings() {
  const [keys, secrets] = await Promise.all([api("/api-keys"), api("/secrets")]);
  $("api-key-list").innerHTML = keys.map((key) => `
    <article class="list-item"><strong>${escapeHtml(key.name)}</strong><small>${escapeHtml(key.prefix)}...${escapeHtml(key.last_four)}</small></article>`).join("");
  $("secret-list").innerHTML = secrets.map((secret) => `
    <article class="list-item"><strong>${escapeHtml(secret.name)}</strong><small>${new Date(secret.created_at).toLocaleString()}</small></article>`).join("");
}

async function createApiKey() {
  const data = await api("/api-keys", {
    method: "POST",
    body: JSON.stringify({ name: $("api-key-name").value || "Dashboard key" }),
  });
  $("new-api-key").textContent = data.api_key;
  await loadSettings();
}

async function saveSecret() {
  await api("/secrets", {
    method: "POST",
    body: JSON.stringify({ name: $("secret-name").value, value: $("secret-value").value }),
  });
  $("secret-value").value = "";
  await loadSettings();
}

function bindEvents() {
  $("auth-form").addEventListener("submit", login);
  $("register-button").addEventListener("click", register);
  $("logout-button").addEventListener("click", async () => {
    await api("/auth/logout", { method: "POST" }).catch(() => null);
    localStorage.removeItem("access_token");
    state.token = "";
    if (state.socket) state.socket.close();
    showAuth();
  });
  $("refresh-button").addEventListener("click", refreshCurrentView);
  $("run-agent-button").addEventListener("click", runAgent);
  $("save-workflow-button").addEventListener("click", saveWorkflow);
  $("execute-workflow-button").addEventListener("click", executeWorkflow);
  $("apply-node-config").addEventListener("click", applyNodeConfig);
  $("create-key-button").addEventListener("click", createApiKey);
  $("save-secret-button").addEventListener("click", saveSecret);
  $("link-mode-button").addEventListener("click", () => {
    state.builder.linkMode = !state.builder.linkMode;
    state.builder.linkSource = null;
    $("link-mode-button").classList.toggle("danger", state.builder.linkMode);
    renderWorkflowBuilder();
  });
  document.querySelectorAll(".sidebar nav button").forEach((button) => {
    button.addEventListener("click", () => setView(button.dataset.view));
  });
  document.querySelectorAll("[data-node-type]").forEach((button) => {
    button.addEventListener("click", () => addNode(button.dataset.nodeType));
  });
}

bindEvents();
if (state.token) {
  afterAuth().catch(() => showAuth());
} else {
  showAuth();
}

