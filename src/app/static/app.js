"use strict";

(() => {
  const api = {
    token: "",
    user: null,
    reviewerToken: "",
    reviewerUser: null,
    pendingOrder: null,
  };
  const labels = {
    overview: "Vue d’ensemble",
    diagnose: "Diagnostic photo",
    assistant: "Assistant documentaire",
    fleet: "Flotte & garages",
    dispatch: "Ordres de travail",
  };
  const statusLabels = {
    answered: "Réponse documentée",
    needs_clarification: "Précision nécessaire",
    abstained: "Sources insuffisantes",
  };
  let authMode = "login";
  let toastTimer;

  const byId = (id) => document.getElementById(id);
  const node = (tag, className, text) => {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
  };

  async function request(path, { method = "GET", body, file, token = api.token } = {}) {
    const headers = {};
    if (token) headers.Authorization = `Bearer ${token}`;
    if (file) headers["Content-Type"] = file.type;
    else if (body !== undefined) headers["Content-Type"] = "application/json";
    const response = await fetch(path, {
      method,
      headers,
      body: file ?? (body === undefined ? undefined : JSON.stringify(body)),
    });
    const payload = response.status === 204 ? null : await response.json().catch(() => null);
    if (!response.ok) {
      const detail = payload?.detail;
      throw new Error(typeof detail === "string" ? detail : `La requête a échoué (${response.status}).`);
    }
    return payload;
  }

  function showToast(message, error = false) {
    const toast = byId("toast");
    toast.textContent = message;
    toast.classList.toggle("error", error);
    toast.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove("show"), 4200);
  }

  function switchView(name) {
    if (!labels[name]) return;
    document.querySelectorAll(".view").forEach((view) => {
      view.classList.toggle("active", view.id === `view-${name}`);
    });
    document.querySelectorAll("[data-view-link]").forEach((link) => {
      link.classList.toggle("active", link.dataset.viewLink === name && link.classList.contains("nav-link"));
    });
    byId("page-title").textContent = labels[name];
    if (name === "fleet") loadGarages();
    if (name === "dispatch") loadGarageOptions();
  }

  function initials(text) {
    return (text || "?").trim().slice(0, 1).toUpperCase();
  }

  function setAuthenticatedUser(user) {
    api.user = user;
    const display = user.username || "Compte";
    const role = (user.groups || []).includes("gestionnaire") ? "Gestionnaire de flotte" : "Membre de la flotte";
    byId("user-name").textContent = display;
    byId("user-role").textContent = role;
    byId("user-avatar").textContent = initials(display);
    byId("top-avatar").textContent = initials(display);
    byId("welcome-name").textContent = `, ${display}`;
    byId("login-overlay").hidden = true;
  }

  function setBusy(button, busy, busyText = "Traitement en cours…") {
    if (busy) {
      button.dataset.originalText = button.textContent;
      button.textContent = busyText;
      button.disabled = true;
    } else {
      button.textContent = button.dataset.originalText || button.textContent;
      button.disabled = false;
    }
  }

  function addStatusChip(parent, status) {
    const chip = node("span", "status-chip", statusLabels[status] || status || "Information");
    if (status === "needs_clarification") chip.classList.add("warning");
    if (status === "abstained") chip.classList.add("muted");
    parent.append(chip);
  }

  function appendCitations(parent, citations) {
    if (!Array.isArray(citations) || !citations.length) return;
    const list = node("div", "message-sources");
    citations.forEach((citation) => {
      list.append(node("span", "", `${citation.document_id} · p. ${citation.page} · ${citation.element_id}`));
    });
    parent.append(list);
  }

  function appendAnswer(parent, result, { compact = false } = {}) {
    const status = node("div", compact ? "message-meta" : "status-line");
    addStatusChip(status, result.status);
    parent.append(status);
    parent.append(node("p", "", result.answer || "Aucune réponse disponible."));
    if (result.clarification_question) {
      parent.append(node("div", compact ? "message-meta" : "clarification", result.clarification_question));
    }
    appendCitations(parent, result.citations);
    if (Array.isArray(result.uncertainties) && result.uncertainties.length) {
      parent.append(node("div", compact ? "message-meta" : "uncertainty-list", `À noter : ${result.uncertainties.join(" ")}`));
    }
  }

  function renderDiagnostic(description, result) {
    byId("diagnose-empty").hidden = true;
    const output = byId("diagnose-result");
    output.hidden = false;
    byId("visual-description").textContent = description;
    byId("diagnostic-answer").textContent = result.answer || "Aucune réponse disponible.";
    const statusLine = byId("answer-status");
    statusLine.replaceChildren();
    addStatusChip(statusLine, result.status);
    const clarification = byId("diagnostic-clarification");
    clarification.replaceChildren();
    if (result.clarification_question) clarification.append(node("div", "clarification", result.clarification_question));
    const citations = byId("diagnostic-citations");
    citations.replaceChildren();
    (result.citations || []).forEach((citation) => citations.append(
      node("span", "citation-chip", `${citation.document_id} · page ${citation.page} · ${citation.element_id}`),
    ));
    const uncertainties = byId("diagnostic-uncertainties");
    uncertainties.replaceChildren();
    if (result.uncertainties?.length) uncertainties.append(
      node("div", "", `À confirmer : ${result.uncertainties.join(" ")}`),
    );
    const pill = document.querySelector("#view-diagnose .live-pill");
    pill.textContent = "ANALYSE TERMINÉE";
    pill.style.color = "#c6ff8c";
  }

  async function analyzeImage(event) {
    const button = event.currentTarget;
    const file = byId("image-file").files[0];
    const question = byId("diagnose-question").value.trim();
    if (!file) return showToast("Ajoutez une photo du tableau de bord.", true);
    if (!question) return showToast("Ajoutez une question sur le voyant.", true);
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      return showToast("Choisissez une image JPEG, PNG ou WebP.", true);
    }
    if (file.size > 10 * 1024 * 1024) return showToast("L’image doit faire 10 Mo ou moins.", true);
    setBusy(button, true, "Analyse en cours…");
    try {
      const response = await request(`/vision/analyze?prompt=${encodeURIComponent(question)}`, {
        method: "POST",
        file,
      });
      renderDiagnostic(response.description, response.answer);
    } catch (error) {
      showToast(error.message, true);
    } finally {
      setBusy(button, false);
    }
  }

  function appendChatMessage({ role, text, result }) {
    const isUser = role === "user";
    const message = node("div", `chat-message ${isUser ? "user-message" : "assistant-message"}`);
    message.append(node("div", "message-avatar", isUser ? initials(api.user?.username) : "✳"));
    const body = node("div", "message-body");
    const author = node("span", "message-author");
    author.textContent = isUser ? (api.user?.username || "VOUS").toUpperCase() : "AUTOSENSE";
    if (!isUser) author.append(node("small", "", "ASSISTANT"));
    body.append(author);
    if (result) appendAnswer(body, result, { compact: true });
    else body.append(node("p", "", text));
    message.append(body);
    byId("chat-messages").append(message);
    message.scrollIntoView({ block: "nearest", behavior: "smooth" });
    return message;
  }

  async function sendQuestion(text) {
    appendChatMessage({ role: "user", text });
    const messages = byId("chat-messages");
    const waiting = node("div", "chat-message assistant-message");
    waiting.append(node("div", "message-avatar", "✳"), node("div", "message-body", "Recherche dans les documents autorisés…"));
    messages.append(waiting);
    const button = document.querySelector("#chat-form button");
    button.disabled = true;
    try {
      const result = await request("/chat", {
        method: "POST",
        body: { intent: "question", query: text },
      });
      waiting.remove();
      appendChatMessage({ role: "assistant", result });
    } catch (error) {
      waiting.remove();
      appendChatMessage({ role: "assistant", result: { status: "abstained", answer: error.message } });
    } finally {
      button.disabled = false;
      byId("chat-question").focus();
    }
  }

  function renderDataColumn(parent, title, records, emptyText, dateField) {
    const column = node("div", "data-column");
    const heading = node("h3");
    heading.append(document.createTextNode(title), node("span", "", `${records.length} ${records.length === 1 ? "résultat" : "résultats"}`));
    column.append(heading);
    if (!records.length) column.append(node("p", "subtle-empty", emptyText));
    records.forEach((item) => {
      const card = node("article", "data-card");
      card.append(node("strong", "", item.title || "Intervention"));
      card.append(node("small", "", `${item[dateField] || "Date indisponible"} · ${item.garage_id || "Garage non précisé"}`));
      card.append(node("p", "", item.description || ""));
      column.append(card);
    });
    parent.append(column);
  }

  async function lookupVehicle(event) {
    event.preventDefault();
    const vehicleId = byId("vehicle-id").value.trim();
    if (!vehicleId) return;
    const results = byId("vehicle-results");
    results.replaceChildren(node("p", "subtle-empty", "Chargement de l’activité…"));
    try {
      const [history, orders] = await Promise.all([
        request("/chat", { method: "POST", body: { intent: "get_vehicle_history", vehicle_id: vehicleId } }),
        request("/chat", { method: "POST", body: { intent: "get_open_work_orders", vehicle_id: vehicleId } }),
      ]);
      results.replaceChildren();
      const grid = node("div", "data-grid");
      renderDataColumn(grid, "Historique", history.history || [], "Aucune intervention dans l’historique disponible.", "performed_at");
      renderDataColumn(grid, "Ordres ouverts", orders.work_orders || [], "Aucun ordre de travail ouvert.", "opened_at");
      results.append(grid);
    } catch (error) {
      results.replaceChildren(node("div", "notice error", error.message));
    }
  }

  function renderGarages(garages, target) {
    target.replaceChildren();
    if (!garages.length) {
      target.append(node("div", "subtle-empty", "Aucun garage partenaire trouvé pour ce filtre."));
      return;
    }
    garages.forEach((garage) => {
      const card = node("article", "garage-card");
      card.append(node("span", "garage-pin", "⌖"));
      const info = node("div");
      info.append(node("strong", "", garage.name), node("small", "", garage.city));
      card.append(info);
      target.append(card);
    });
  }

  async function loadGarages() {
    const target = byId("garage-list");
    if (target.dataset.loaded === "true") return;
    target.replaceChildren(node("div", "subtle-empty", "Chargement des partenaires…"));
    try {
      const result = await request("/chat", { method: "POST", body: { intent: "list_partner_garages" } });
      renderGarages(result.garages || [], target);
      target.dataset.loaded = "true";
    } catch (error) {
      target.replaceChildren(node("div", "notice error", error.message));
    }
  }

  async function filterGarages(event) {
    event.preventDefault();
    const city = byId("garage-city").value.trim();
    const target = byId("garage-list");
    target.replaceChildren(node("div", "subtle-empty", "Recherche des partenaires…"));
    try {
      const result = await request("/chat", {
        method: "POST",
        body: { intent: "list_partner_garages", ...(city ? { city } : {}) },
      });
      renderGarages(result.garages || [], target);
      target.dataset.loaded = city ? "" : "true";
    } catch (error) {
      target.replaceChildren(node("div", "notice error", error.message));
    }
  }

  async function loadGarageOptions() {
    const select = byId("order-garage");
    if (select.dataset.loaded === "true") return;
    try {
      const result = await request("/chat", { method: "POST", body: { intent: "list_partner_garages" } });
      select.replaceChildren(node("option", "", "Choisir un garage partenaire"));
      (result.garages || []).forEach((garage) => {
        const option = node("option", "", `${garage.name} · ${garage.city}`);
        option.value = garage.garage_id;
        select.append(option);
      });
      select.dataset.loaded = "true";
    } catch (error) {
      select.replaceChildren(node("option", "", "Garages indisponibles"));
      showToast(error.message, true);
    }
  }

  function showOrderPreview(content, idempotencyKey) {
    const target = byId("order-preview");
    target.replaceChildren(node("span", "result-label", "APERÇU DE LA DEMANDE"));
    [
      ["Véhicule", content.vehicle_id],
      ["Garage", content.garage_id],
      ["Objet", content.title],
      ["Description", content.description],
      ["Clé de demande", idempotencyKey],
    ].forEach(([label, value]) => {
      const row = node("div", "preview-line");
      row.append(node("span", "", label), node("span", "", value));
      target.append(row);
    });
  }

  async function prepareWorkOrder(event) {
    event.preventDefault();
    const button = event.submitter;
    const order = {
      intent: "create_work_order",
      vehicle_id: byId("order-vehicle").value.trim(),
      garage_id: byId("order-garage").value,
      title: byId("order-title").value.trim(),
      description: byId("order-description").value.trim(),
      idempotency_key: crypto.randomUUID(),
    };
    setBusy(button, true, "Préparation…");
    byId("order-status").hidden = true;
    byId("approval-controls").hidden = true;
    try {
      const result = await request("/chat", { method: "POST", body: order });
      if (result.status !== "approval_required") throw new Error(result.message || "La demande n’a pas pu être préparée.");
      api.pendingOrder = { request: order, content: result.content, idempotencyKey: result.idempotency_key };
      showOrderPreview(result.content, result.idempotency_key);
      byId("approval-controls").hidden = false;
      const status = byId("order-status");
      status.className = "notice warning";
      status.textContent = "Aucun ordre n’a été créé. Vérifiez le contenu ci-dessus puis demandez l’approbation explicite d’un gestionnaire.";
      status.hidden = false;
    } catch (error) {
      showToast(error.message, true);
    } finally {
      setBusy(button, false);
    }
  }

  async function approveWorkOrder() {
    const button = byId("approve-button");
    if (!api.pendingOrder) return showToast("Préparez d’abord une demande à approuver.", true);
    setBusy(button, true, "Vérification du gestionnaire…");
    const status = byId("order-status");
    status.hidden = true;
    try {
      if (!api.reviewerToken) {
        const credentials = {
          username: byId("reviewer-username").value.trim(),
          password: byId("reviewer-password").value,
        };
        if (!credentials.username || !credentials.password) throw new Error("Saisissez les identifiants du gestionnaire.");
        const login = await request("/auth/login", { method: "POST", body: credentials, token: "" });
        api.reviewerToken = login.access_token;
        api.reviewerUser = await request("/auth/me", { token: api.reviewerToken });
        byId("reviewer-password").value = "";
      }
      if (!(api.reviewerUser.groups || []).includes("gestionnaire")) {
        api.reviewerToken = "";
        api.reviewerUser = null;
        throw new Error("Ce compte n’a pas le rôle gestionnaire requis pour approuver.");
      }
      const { content, idempotencyKey, request: workOrder } = api.pendingOrder;
      const approval = await request("/approvals/work-orders", {
        method: "POST",
        token: api.reviewerToken,
        body: {
          requester_user_id: api.user.user_id,
          content,
          idempotency_key: idempotencyKey,
          approved: true,
        },
      });
      const result = await request("/chat", {
        method: "POST",
        body: { ...workOrder, approval_token: approval.approval_token },
      });
      if (result.status !== "created") throw new Error(result.message || "La création de l’ordre a été refusée.");
      status.className = "notice";
      status.textContent = `Ordre créé — ${result.work_order_id}. ${result.title} · ${result.vehicle_id}. Envoi simulé au garage partenaire.`;
      status.hidden = false;
      byId("approval-controls").hidden = true;
      api.pendingOrder = null;
      api.reviewerToken = "";
      api.reviewerUser = null;
      showToast("L’ordre de travail a été créé après approbation.");
    } catch (error) {
      status.className = "notice error";
      status.textContent = error.message;
      status.hidden = false;
      if (/invalid|expired|match/i.test(error.message)) {
        api.reviewerToken = "";
        api.reviewerUser = null;
      }
    } finally {
      setBusy(button, false);
    }
  }

  function setImage(file) {
    if (!file) return;
    const preview = byId("image-preview");
    if (preview.src.startsWith("blob:")) URL.revokeObjectURL(preview.src);
    preview.src = URL.createObjectURL(file);
    preview.hidden = false;
    byId("upload-placeholder").hidden = true;
    byId("file-clear").hidden = false;
  }

  function clearImage() {
    const preview = byId("image-preview");
    if (preview.src.startsWith("blob:")) URL.revokeObjectURL(preview.src);
    preview.removeAttribute("src");
    preview.hidden = true;
    byId("upload-placeholder").hidden = false;
    byId("file-clear").hidden = true;
    byId("image-file").value = "";
  }

  async function login(event) {
    event.preventDefault();
    const error = byId("login-error");
    error.textContent = "";
    const button = event.submitter;
    setBusy(button, true, "Connexion…");
    try {
      const registering = authMode === "register";
      const result = await request(registering ? "/auth/register" : "/auth/login", {
        method: "POST",
        token: "",
        body: { username: byId("login-username").value.trim(), password: byId("login-password").value },
      });
      api.token = result.access_token;
      byId("login-password").value = "";
      setAuthenticatedUser(await request("/auth/me"));
      showToast(registering ? `Compte créé. Bienvenue, ${api.user.username}.` : `Bienvenue, ${api.user.username}.`);
    } catch (exception) {
      error.textContent = exception.message;
    } finally {
      setBusy(button, false);
    }
  }

  function toggleAuthMode() {
    authMode = authMode === "login" ? "register" : "login";
    const registering = authMode === "register";
    byId("login-title").innerHTML = registering
      ? "Créer votre<br>compte<span class=\"title-period\">.</span>"
      : "Ravi de vous<br>retrouver<span class=\"title-period\">.</span>";
    byId("login-description").textContent = registering
      ? "Créez un compte membre pour accéder aux outils de diagnostic de votre flotte."
      : "Connectez-vous pour accéder aux outils de diagnostic de votre flotte.";
    byId("login-submit").innerHTML = registering
      ? "Créer mon compte <span>→</span>"
      : "Se connecter <span>→</span>";
    byId("login-password").minLength = registering ? 12 : 1;
    byId("login-password").autocomplete = registering ? "new-password" : "current-password";
    byId("auth-mode-toggle").textContent = registering ? "J’ai déjà un compte" : "Créer un compte";
    byId("login-error").textContent = "";
  }

  function logout() {
    api.token = "";
    api.user = null;
    api.reviewerToken = "";
    api.reviewerUser = null;
    api.pendingOrder = null;
    byId("user-name").textContent = "Non connecté";
    byId("user-role").textContent = "Session sécurisée";
    byId("user-avatar").textContent = "—";
    byId("top-avatar").textContent = "—";
    byId("welcome-name").textContent = "";
    byId("login-overlay").hidden = false;
    byId("login-username").focus();
  }

  function initialize() {
    const now = new Date();
    byId("today-label").textContent = new Intl.DateTimeFormat("fr-FR", {
      weekday: "short", day: "numeric", month: "short",
    }).format(now);
    document.querySelectorAll("[data-view-link]").forEach((element) => {
      element.addEventListener("click", () => switchView(element.dataset.viewLink));
    });
    byId("login-form").addEventListener("submit", login);
    byId("auth-mode-toggle").addEventListener("click", toggleAuthMode);
    byId("logout-button").addEventListener("click", logout);
    byId("analyze-button").addEventListener("click", analyzeImage);
    byId("image-file").addEventListener("change", (event) => setImage(event.target.files[0]));
    byId("file-clear").addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      clearImage();
    });
    const dropZone = byId("upload-zone");
    dropZone.addEventListener("dragover", (event) => { event.preventDefault(); dropZone.classList.add("dragging"); });
    dropZone.addEventListener("dragleave", () => dropZone.classList.remove("dragging"));
    dropZone.addEventListener("drop", (event) => {
      event.preventDefault();
      dropZone.classList.remove("dragging");
      const [file] = event.dataTransfer.files;
      if (file) {
        const transfer = new DataTransfer();
        transfer.items.add(file);
        byId("image-file").files = transfer.files;
        setImage(file);
      }
    });
    byId("chat-form").addEventListener("submit", (event) => {
      event.preventDefault();
      const field = byId("chat-question");
      const question = field.value.trim();
      if (!question) return;
      field.value = "";
      sendQuestion(question);
    });
    byId("chat-question").addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        byId("chat-form").requestSubmit();
      }
    });
    byId("vehicle-form").addEventListener("submit", lookupVehicle);
    byId("garage-form").addEventListener("submit", filterGarages);
    byId("work-order-form").addEventListener("submit", prepareWorkOrder);
    byId("approve-button").addEventListener("click", approveWorkOrder);
  }

  initialize();
})();
