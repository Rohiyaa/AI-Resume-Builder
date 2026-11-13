// popup.js - CareerForge AI Extension Controller
(() => {
  "use strict";

  // State
  let currentTab = null;
  let activePageData = null;
  let currentAnalysis = null;
  let currentResume = null;
  let currentAppId = null;
  let currentResumeId = null;
  let activeTemplate = "technical";
  let backendBaseUrl = "http://localhost:8005";

  // Elements
  const backendBadge = document.getElementById("backendBadge");
  const ollamaBadge = document.getElementById("ollamaBadge");
  const userBtn = document.getElementById("userBtn");
  const navTabs = document.querySelectorAll(".nav-tab");
  const tabPanes = document.querySelectorAll(".tab-pane");

  // Generator View Elements
  const scanningBox = document.getElementById("scanningBox");
  const scanSubtitle = document.getElementById("scanSubtitle");
  const noJobAlert = document.getElementById("noJobAlert");
  const noJobMsg = document.getElementById("noJobMsg");
  const manualInputBtn = document.getElementById("manualInputBtn");
  const rescanBtn = document.getElementById("rescanBtn");
  const jobFormBox = document.getElementById("jobFormBox");
  const confidencePill = document.getElementById("confidencePill");
  const toggleDetailsBtn = document.getElementById("toggleDetailsBtn");
  const pageMetaInfo = document.getElementById("pageMetaInfo");
  const metaUrl = document.getElementById("metaUrl");
  const metaTitle = document.getElementById("metaTitle");

  // Form Controls
  const companyInput = document.getElementById("companyInput");
  const positionInput = document.getElementById("positionInput");
  const dateInput = document.getElementById("dateInput");
  const templateSelect = document.getElementById("templateSelect");
  const locationInput = document.getElementById("locationInput");
  const empTypeSelect = document.getElementById("empTypeSelect");
  const jdInput = document.getElementById("jdInput");
  const jdWordCount = document.getElementById("jdWordCount");
  const generateBtn = document.getElementById("generateBtn");

  // Progress Box
  const genProgressBox = document.getElementById("genProgressBox");
  const progressSubtitle = document.getElementById("progressSubtitle");

  // Result Box & Preview
  const resumeResultBox = document.getElementById("resumeResultBox");
  const switchTemplateSelect = document.getElementById("switchTemplateSelect");
  const tplSwitchSpinner = document.getElementById("tplSwitchSpinner");
  const downloadPdfBtn = document.getElementById("downloadPdfBtn");
  const downloadDocxBtn = document.getElementById("downloadDocxBtn");
  const openWebAppBtn = document.getElementById("openWebAppBtn");
  const appStatusSelect = document.getElementById("appStatusSelect");
  const markAppliedBtn = document.getElementById("markAppliedBtn");
  const rationaleContent = document.getElementById("rationaleContent");
  const resumePreviewContainer = document.getElementById("resumePreviewContainer");
  const resetViewBtn = document.getElementById("resetViewBtn");

  // Analytics Elements
  const statResumes = document.getElementById("statResumes");
  const statApplications = document.getElementById("statApplications");
  const statStreak = document.getElementById("statStreak");
  const statCompanies = document.getElementById("statCompanies");
  const applicationsList = document.getElementById("applicationsList");
  const refreshAnalyticsBtn = document.getElementById("refreshAnalyticsBtn");

  // Settings Elements
  const loggedInUserBox = document.getElementById("loggedInUserBox");
  const loginFormBox = document.getElementById("loginFormBox");
  const userAvatarChar = document.getElementById("userAvatarChar");
  const userName = document.getElementById("userName");
  const userEmail = document.getElementById("userEmail");
  const logoutBtn = document.getElementById("logoutBtn");
  const loginEmail = document.getElementById("loginEmail");
  const loginPass = document.getElementById("loginPass");
  const loginBtn = document.getElementById("loginBtn");
  const quickAdminLoginBtn = document.getElementById("quickAdminLoginBtn");
  const authErrorMsg = document.getElementById("authErrorMsg");
  const cfgBackendUrl = document.getElementById("cfgBackendUrl");
  const cfgOllamaUrl = document.getElementById("cfgOllamaUrl");
  const cfgModelSelect = document.getElementById("cfgModelSelect");
  const geminiKeyGroup = document.getElementById("geminiKeyGroup");
  const cfgGeminiKey = document.getElementById("cfgGeminiKey");
  const testGeminiBtn = document.getElementById("testGeminiBtn");
  const geminiStatusSpan = document.getElementById("geminiStatusSpan");
  const saveConfigBtn = document.getElementById("saveConfigBtn");
  const testConnectionsBtn = document.getElementById("testConnectionsBtn");
  const connStatusMsg = document.getElementById("connStatusMsg");

  /**
   * Helper: Send message to background service worker
   */
  function sendBackground(msg) {
    return new Promise((resolve) => {
      chrome.runtime.sendMessage(msg, (response) => {
        if (chrome.runtime.lastError) {
          resolve({ success: false, error: chrome.runtime.lastError.message });
        } else {
          resolve(response || { success: false, error: "Empty response" });
        }
      });
    });
  }

  /**
   * Tab Navigation
   */
  navTabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      navTabs.forEach((t) => t.classList.remove("active"));
      tabPanes.forEach((p) => p.classList.add("hidden"));
      tab.classList.add("active");
      const targetId = tab.getAttribute("data-tab");
      const targetPane = document.getElementById(targetId);
      if (targetPane) targetPane.classList.remove("hidden");

      if (targetId === "tab-analytics") {
        loadAnalytics();
      }
    });
  });

  if (userBtn) {
    userBtn.addEventListener("click", () => {
      const settingsTab = document.querySelector('[data-tab="tab-settings"]');
      if (settingsTab) settingsTab.click();
    });
  }

  /**
   * Word Count helper
   */
  function updateWordCount() {
    const text = jdInput.value.trim();
    const count = text ? text.split(/\s+/).length : 0;
    jdWordCount.innerText = `${count} words`;
  }
  jdInput.addEventListener("input", updateWordCount);

  /**
   * Initialization
   */
  async function init() {
    // Set default application date to today
    dateInput.value = new Date().toISOString().split("T")[0];

    // Load connection and auth states
    await checkConnections();
    await checkAuth();

    // Query active tab
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tabs || tabs.length === 0) {
      showNoJob("No active browser tab found.");
      return;
    }
    currentTab = tabs[0];

    // Check if the tab is an internal or restricted browser URL
    const url = currentTab.url || "";
    if (url.startsWith("chrome://") || url.startsWith("chrome-extension://") || url.startsWith("about:") || url.startsWith("edge://")) {
      showNoJob("The current webpage is an internal browser tab or settings page. Navigate to an active job posting, or paste the job description manually.");
      return;
    }

    // Begin scan
    scanActiveTab();
  }

  /**
   * Checks backend and Ollama connectivity
   */
  async function checkConnections() {
    const res = await sendBackground({ action: "CHECK_CONNECTIONS" });
    if (res && res.success) {
      backendBaseUrl = res.backendUrl || "http://localhost:8005";
      cfgBackendUrl.value = res.backendUrl || "http://localhost:8005";
      cfgOllamaUrl.value = res.ollamaUrl || "http://localhost:11434";

      if (res.backendOk) {
        backendBadge.className = "status-pill dot-ok";
        backendBadge.title = "Backend: Connected (Port 8005)";
      } else {
        backendBadge.className = "status-pill dot-err";
        backendBadge.title = "Backend: Offline (Check port 8005)";
      }

      if (res.ollamaOk) {
        ollamaBadge.className = "status-pill dot-ok";
        ollamaBadge.title = "Ollama: Online (Model ready)";
        if (res.ollamaModels && res.ollamaModels.length > 0) {
          cfgModelSelect.innerHTML = `
            <optgroup label="Local Ollama Models">
              ${res.ollamaModels.map(m => `<option value="${m}" ${m.includes("llama3.2") ? "selected" : ""}>${m}</option>`).join("")}
            </optgroup>
            <optgroup label="Google Gemini Cloud Models">
              <option value="gemini-1.5-flash">Gemini 1.5 Flash (Recommended)</option>
              <option value="gemini-1.5-pro">Gemini 1.5 Pro</option>
              <option value="gemini-2.0-flash">Gemini 2.0 Flash</option>
              <option value="gemini">Gemini</option>
            </optgroup>
          `;
        }
      } else {
        ollamaBadge.className = "status-pill dot-err";
        ollamaBadge.title = "Ollama: Offline (Launch 'ollama serve')";
      }

      if (res.model) {
        cfgModelSelect.value = res.model;
      }
      if (res.geminiApiKey) {
        cfgGeminiKey.value = res.geminiApiKey;
        geminiStatusSpan.innerText = "Status: Key Configured";
        geminiStatusSpan.style.color = "#16a34a";
      }
      if (cfgModelSelect.value.toLowerCase().includes("gemini")) {
        geminiKeyGroup.classList.remove("hidden");
      } else {
        geminiKeyGroup.classList.add("hidden");
      }
    }
  }

  /**
   * Checks current user authentication
   */
  async function checkAuth() {
    const res = await sendBackground({ action: "GET_CURRENT_USER" });
    if (res && res.success && res.user) {
      loggedInUserBox.classList.remove("hidden");
      loginFormBox.classList.add("hidden");
      userName.innerText = res.user.name || "Rohit (Admin)";
      userEmail.innerText = res.user.email || "admin@rohit.com";
      userAvatarChar.innerText = (res.user.name || "R").charAt(0).toUpperCase();
    } else {
      loggedInUserBox.classList.add("hidden");
      loginFormBox.classList.remove("hidden");
    }
  }

  /**
   * Scans active tab: extracts content and asks background LLM service
   */
  async function scanActiveTab() {
    scanningBox.classList.remove("hidden");
    noJobAlert.classList.add("hidden");
    jobFormBox.classList.add("hidden");
    resumeResultBox.classList.add("hidden");
    genProgressBox.classList.add("hidden");
    scanSubtitle.innerText = `Inspecting page structure: ${currentTab.title ? currentTab.title.slice(0, 35) + "..." : "Loading"}`;

    let pageData = null;
    try {
      const resp = await chrome.tabs.sendMessage(currentTab.id, { action: "EXTRACT_PAGE_DATA" });
      if (resp && resp.success && resp.data) {
        pageData = resp.data;
      }
    } catch (_) {
      // Content script might not be injected yet (e.g. extension just installed)
      try {
        await chrome.scripting.executeScript({
          target: { tabId: currentTab.id },
          files: ["content.js"]
        });
        const retry = await chrome.tabs.sendMessage(currentTab.id, { action: "EXTRACT_PAGE_DATA" });
        if (retry && retry.success && retry.data) {
          pageData = retry.data;
        }
      } catch (err) {
        console.warn("Script injection failed:", err);
      }
    }

    if (!pageData) {
      pageData = {
        url: currentTab.url || "",
        title: currentTab.title || "",
        metaDescription: "",
        siteName: "",
        pageTextSample: "",
        heuristics: { isProbableJob: false, confidence: 0.1, reason: "Unable to read DOM content on this page." }
      };
    }

    activePageData = pageData;
    scanSubtitle.innerText = "Querying Ollama LLM for job specifications & requirements...";

    const analysisResp = await sendBackground({
      action: "ANALYZE_PAGE_FOR_JOB",
      pageData: activePageData
    });

    scanningBox.classList.add("hidden");

    if (analysisResp && analysisResp.success && analysisResp.analysis) {
      const a = analysisResp.analysis;
      currentAnalysis = a;

      if (!a.is_job_posting) {
        showNoJob(a.reason || "The current webpage does not appear to contain an active job description or vacancy.");
      } else {
        showJobForm(a, pageData);
      }
    } else {
      showNoJob("Could not determine job details. You can paste the job description manually.");
    }
  }

  /**
   * Displays "No Job Found" alert with fallback options
   */
  function showNoJob(reason) {
    scanningBox.classList.add("hidden");
    jobFormBox.classList.add("hidden");
    resumeResultBox.classList.add("hidden");
    noJobAlert.classList.remove("hidden");
    noJobMsg.innerText = reason || "The current webpage does not appear to contain an active job description or posting.";
  }

  /**
   * Displays the populated job form
   */
  function showJobForm(analysis, pageData) {
    noJobAlert.classList.add("hidden");
    resumeResultBox.classList.add("hidden");
    jobFormBox.classList.remove("hidden");

    companyInput.value = analysis.company || pageData.siteName || "";
    positionInput.value = analysis.position || pageData.title || "";
    jdInput.value = analysis.job_description || pageData.pageTextSample || "";
    locationInput.value = analysis.location || "";
    if (analysis.employment_type) empTypeSelect.value = analysis.employment_type;

    const confPct = Math.round((analysis.confidence || 0.85) * 100);
    confidencePill.innerText = `Confidence: ${confPct}%`;
    metaUrl.innerText = pageData.url;
    metaTitle.innerText = pageData.title;

    updateWordCount();
  }

  // Fallback buttons on No Job alert
  manualInputBtn.addEventListener("click", () => {
    noJobAlert.classList.add("hidden");
    jobFormBox.classList.remove("hidden");
    companyInput.value = activePageData && activePageData.siteName ? activePageData.siteName : "";
    positionInput.value = activePageData && activePageData.title ? activePageData.title.split(/[-–|]/)[0].trim() : "";
    jdInput.value = "";
    confidencePill.innerText = "Manual Input";
    companyInput.focus();
  });

  rescanBtn.addEventListener("click", () => {
    scanActiveTab();
  });

  toggleDetailsBtn.addEventListener("click", () => {
    pageMetaInfo.classList.toggle("hidden");
    toggleDetailsBtn.innerText = pageMetaInfo.classList.contains("hidden") ? "View Page Info" : "Hide Page Info";
  });

  resetViewBtn.addEventListener("click", () => {
    resumeResultBox.classList.add("hidden");
    jobFormBox.classList.remove("hidden");
  });

  /**
   * GENERATE TAILORED RESUME ACTION
   */
  generateBtn.addEventListener("click", async () => {
    const company = companyInput.value.trim();
    const position = positionInput.value.trim();
    const jd = jdInput.value.trim();
    const appDate = dateInput.value;
    const tplKey = templateSelect.value;
    const loc = locationInput.value.trim();
    const empType = empTypeSelect.value;
    const jobUrl = activePageData ? activePageData.url : (currentTab ? currentTab.url : "");

    if (!company) {
      alert("Please provide the Company Name.");
      companyInput.focus();
      return;
    }
    if (!position) {
      alert("Please provide the Job Position / Title.");
      positionInput.focus();
      return;
    }
    if (!jd || jd.length < 20) {
      alert("Job Description must be at least 20 characters long.");
      jdInput.focus();
      return;
    }

    // Auto-login fallback if user hasn't explicitly logged in
    const authCheck = await sendBackground({ action: "GET_CURRENT_USER" });
    if (!authCheck.success) {
      await sendBackground({ action: "LOGIN", email: "admin@rohit.com", password: "12345678" });
    }

    // Show Progress Box
    jobFormBox.classList.add("hidden");
    genProgressBox.classList.remove("hidden");
    progressSubtitle.innerText = "Extracting target technical skills & ATS keywords...";

    const payload = {
      company: company,
      position: position,
      job_description: jd,
      application_date: appDate,
      template_key: tplKey,
      location: loc,
      employment_type: empType,
      job_url: jobUrl,
      notes: "Generated via CareerForge Chrome Extension"
    };

    const genResp = await sendBackground({
      action: "GENERATE_RESUME",
      payload: payload
    });

    genProgressBox.classList.add("hidden");

    if (genResp && genResp.success && genResp.data) {
      const data = genResp.data;
      currentResume = data.structured_content;
      currentResumeId = data.resume_id;
      currentAppId = data.application_id;
      activeTemplate = data.template_key || tplKey;

      showResumeResult(data);
    } else {
      jobFormBox.classList.remove("hidden");
      alert("Resume Generation Failed: " + (genResp.error || "Backend error. Ensure backend server is online on port 8005."));
    }
  });

  /**
   * Renders the Generated Resume Result view
   */
  function showResumeResult(data) {
    resumeResultBox.classList.remove("hidden");
    switchTemplateSelect.value = activeTemplate;

    // Populate Selection Rationale
    rationaleContent.innerHTML = "";
    if (data.selection_rationale) {
      const rats = data.selection_rationale;
      for (const [k, v] of Object.entries(rats)) {
        const item = document.createElement("div");
        item.className = "rat-item";
        item.innerHTML = `<strong>${escapeHtml(k.replace(/^project_/, "Project: "))}:</strong> ${escapeHtml(v)}`;
        rationaleContent.appendChild(item);
      }
    }

    renderLivePreview(currentResume, activeTemplate);
  }

  /**
   * Live Resume Visual Renderer (Matches Frontend Templates)
   */
  function renderLivePreview(doc, tplKey) {
    resumePreviewContainer.className = `resume-preview ${tplKey}`;
    resumePreviewContainer.innerHTML = "";

    if (!doc) return;
    const h = doc.header || {};

    // Header
    const headerEl = document.createElement("div");
    headerEl.className = "pv-header";
    headerEl.innerHTML = `
      <div class="pv-name">${escapeHtml(h.full_name || "Rohit Singh")}</div>
      ${h.headline ? `<div class="pv-headline">${escapeHtml(h.headline)}</div>` : ""}
      <div class="pv-contacts">
        ${h.email ? `<a href="mailto:${escapeHtml(h.email)}">${escapeHtml(h.email)}</a>` : ""}
        ${h.phone ? `<span>• ${escapeHtml(h.phone)}</span>` : ""}
        ${h.location ? `<span>• ${escapeHtml(h.location)}</span>` : ""}
        ${h.portfolio_url ? `<span>• <a href="${escapeHtml(h.portfolio_url)}" target="_blank">Portfolio</a></span>` : ""}
        ${h.github_url ? `<span>• <a href="${escapeHtml(h.github_url)}" target="_blank">GitHub</a></span>` : ""}
        ${h.linkedin_url ? `<span>• <a href="${escapeHtml(h.linkedin_url)}" target="_blank">LinkedIn</a></span>` : ""}
      </div>
    `;
    resumePreviewContainer.appendChild(headerEl);

    // Summary
    if (doc.summary) {
      const sumSec = document.createElement("div");
      sumSec.innerHTML = `
        <div class="pv-section-title">Professional Summary</div>
        <div class="pv-summary">${escapeHtml(doc.summary)}</div>
      `;
      resumePreviewContainer.appendChild(sumSec);
    }

    // Skills
    if (doc.skills && Object.keys(doc.skills).length > 0) {
      const skillSec = document.createElement("div");
      let skillHtml = `<div class="pv-section-title">Technical Skills</div>`;
      for (const [cat, list] of Object.entries(doc.skills)) {
        skillHtml += `<div class="pv-skills-cat"><strong>${escapeHtml(cat)}:</strong> ${escapeHtml(list.join(", "))}</div>`;
      }
      skillSec.innerHTML = skillHtml;
      resumePreviewContainer.appendChild(skillSec);
    }

    // Projects (Selective)
    if (doc.projects && doc.projects.length > 0) {
      const projSec = document.createElement("div");
      let projHtml = `<div class="pv-section-title">Featured Projects (Tailored)</div>`;
      doc.projects.forEach((p) => {
        const repoLink = p.repository_url ? `<a href="${escapeHtml(p.repository_url)}" target="_blank" class="pv-link-badge">[GitHub ↗]</a>` : "";
        const liveLink = p.project_url ? `<a href="${escapeHtml(p.project_url)}" target="_blank" class="pv-link-badge">[Live Demo ↗]</a>` : "";
        const techs = (p.technologies || []).join(", ");
        const bullets = (p.bullets || []).map((b) => `<li>${escapeHtml(b)}</li>`).join("");

        projHtml += `
          <div class="pv-item">
            <div class="pv-item-header">
              <span>${escapeHtml(p.name)} ${repoLink} ${liveLink}</span>
            </div>
            ${techs ? `<div class="pv-item-sub">Tech: ${escapeHtml(techs)}</div>` : ""}
            ${bullets ? `<ul class="pv-bullets">${bullets}</ul>` : ""}
          </div>
        `;
      });
      projSec.innerHTML = projHtml;
      resumePreviewContainer.appendChild(projSec);
    }

    // Experience
    if (doc.experience && doc.experience.length > 0) {
      const expSec = document.createElement("div");
      let expHtml = `<div class="pv-section-title">Experience</div>`;
      doc.experience.forEach((e) => {
        const bullets = (e.bullets || []).map((b) => `<li>${escapeHtml(b)}</li>`).join("");
        expHtml += `
          <div class="pv-item">
            <div class="pv-item-header">
              <span>${escapeHtml(e.company)} — ${escapeHtml(e.job_title)}</span>
              <span>${escapeHtml(e.start_date)} - ${escapeHtml(e.end_date)}</span>
            </div>
            ${bullets ? `<ul class="pv-bullets">${bullets}</ul>` : ""}
          </div>
        `;
      });
      expSec.innerHTML = expHtml;
      resumePreviewContainer.appendChild(expSec);
    }

    // Education
    if (doc.education && doc.education.length > 0) {
      const eduSec = document.createElement("div");
      let eduHtml = `<div class="pv-section-title">Education</div>`;
      doc.education.forEach((ed) => {
        eduHtml += `
          <div class="pv-item">
            <div class="pv-item-header">
              <span>${escapeHtml(ed.institution)} — ${escapeHtml(ed.degree)}</span>
              <span>${escapeHtml(ed.start_date)} - ${escapeHtml(ed.end_date)}</span>
            </div>
            ${ed.grade ? `<div class="pv-item-sub">Grade: ${escapeHtml(ed.grade)}</div>` : ""}
          </div>
        `;
      });
      eduSec.innerHTML = eduHtml;
      resumePreviewContainer.appendChild(eduSec);
    }
  }

  /**
   * Template Switching (0 LLM Calls Guaranteed)
   */
  switchTemplateSelect.addEventListener("change", async () => {
    if (!currentResumeId) return;
    const newTpl = switchTemplateSelect.value;
    tplSwitchSpinner.classList.remove("hidden");

    const resp = await sendBackground({
      action: "SWITCH_TEMPLATE",
      resumeId: currentResumeId,
      templateKey: newTpl
    });

    tplSwitchSpinner.classList.add("hidden");
    if (resp && resp.success) {
      activeTemplate = newTpl;
      renderLivePreview(currentResume, activeTemplate);
    } else {
      alert("Failed to switch template: " + (resp.error || "Unknown"));
    }
  });

  /**
   * Application Status Tracking
   */
  appStatusSelect.addEventListener("change", async () => {
    if (!currentAppId) return;
    const newStatus = appStatusSelect.value;
    await sendBackground({
      action: "UPDATE_APPLICATION_STATUS",
      appId: currentAppId,
      status: newStatus
    });
  });

  markAppliedBtn.addEventListener("click", async () => {
    if (!currentAppId) return;
    appStatusSelect.value = "Applied";
    const res = await sendBackground({
      action: "UPDATE_APPLICATION_STATUS",
      appId: currentAppId,
      status: "Applied"
    });
    if (res && res.success) {
      markAppliedBtn.innerText = "✓ Applied!";
      setTimeout(() => { markAppliedBtn.innerText = "Mark as Applied"; }, 2000);
    }
  });

  /**
   * Export Downloads
   */
  downloadPdfBtn.addEventListener("click", () => {
    if (!currentResumeId) return;
    const exportUrl = `${backendBaseUrl}/api/resumes/${currentResumeId}/export/pdf`;
    chrome.tabs.create({ url: exportUrl });
  });

  downloadDocxBtn.addEventListener("click", () => {
    if (!currentResumeId) return;
    const exportUrl = `${backendBaseUrl}/api/resumes/${currentResumeId}/export/docx`;
    chrome.tabs.create({ url: exportUrl });
  });

  openWebAppBtn.addEventListener("click", () => {
    chrome.tabs.create({ url: "http://localhost:5173" });
  });

  /**
   * Analytics Tab Data Loader
   */
  async function loadAnalytics() {
    applicationsList.innerHTML = `<div class="empty-state">Loading application records...</div>`;
    const res = await sendBackground({ action: "GET_ANALYTICS_SUMMARY" });
    if (res && res.success && res.data) {
      const d = res.data;
      statResumes.innerText = d.total_resumes_generated || "0";
      statApplications.innerText = d.total_applications || "0";
      statStreak.innerText = (d.active_streak || 0) + "d";
      statCompanies.innerText = d.unique_companies || "0";

      if (d.recent_applications && d.recent_applications.length > 0) {
        applicationsList.innerHTML = "";
        d.recent_applications.forEach((a) => {
          const item = document.createElement("div");
          item.className = "app-item";
          const statusClass = a.status === "Applied" ? "app-status-applied" : (a.status === "Interview" ? "app-status-interview" : "app-status-draft");
          item.innerHTML = `
            <div>
              <div class="app-company">${escapeHtml(a.company)}</div>
              <div class="app-role">${escapeHtml(a.position)} • ${escapeHtml(a.application_date || "")}</div>
            </div>
            <span class="app-status-badge ${statusClass}">${escapeHtml(a.status)}</span>
          `;
          applicationsList.appendChild(item);
        });
      } else {
        applicationsList.innerHTML = `<div class="empty-state">No tracked applications yet. Generate a resume to start tracking!</div>`;
      }
    } else {
      applicationsList.innerHTML = `<div class="empty-state">Sign in to view tracked applications.</div>`;
    }
  }

  if (refreshAnalyticsBtn) {
    refreshAnalyticsBtn.addEventListener("click", loadAnalytics);
  }

  /**
   * Settings & Authentication
   */
  loginBtn.addEventListener("click", async () => {
    const email = loginEmail.value.trim();
    const pass = loginPass.value;
    authErrorMsg.classList.add("hidden");

    const res = await sendBackground({ action: "LOGIN", email, password: pass });
    if (res && res.success) {
      await checkAuth();
    } else {
      authErrorMsg.innerText = res.error || "Invalid email or password";
      authErrorMsg.classList.remove("hidden");
    }
  });

  quickAdminLoginBtn.addEventListener("click", async () => {
    loginEmail.value = "admin@rohit.com";
    loginPass.value = "12345678";
    loginBtn.click();
  });

  logoutBtn.addEventListener("click", async () => {
    await sendBackground({ action: "LOGOUT" });
    await checkAuth();
  });

  cfgModelSelect.addEventListener("change", () => {
    if (cfgModelSelect.value.toLowerCase().includes("gemini")) {
      geminiKeyGroup.classList.remove("hidden");
    } else {
      geminiKeyGroup.classList.add("hidden");
    }
  });

  if (testGeminiBtn) {
    testGeminiBtn.addEventListener("click", async () => {
      const key = cfgGeminiKey.value.trim();
      if (!key) {
        geminiStatusSpan.innerText = "Status: Enter Key First";
        geminiStatusSpan.style.color = "#ef4444";
        return;
      }
      geminiStatusSpan.innerText = "Status: Testing...";
      geminiStatusSpan.style.color = "#64748b";
      const resp = await sendBackground({
        action: "TEST_GEMINI_CONNECTION",
        apiKey: key,
        model: cfgModelSelect.value
      });
      if (resp && resp.success && resp.status === "connected") {
        geminiStatusSpan.innerText = "Status: Online (Connected)";
        geminiStatusSpan.style.color = "#16a34a";
      } else {
        geminiStatusSpan.innerText = `Status: Failed (${resp.message || resp.error || "Invalid Key"})`;
        geminiStatusSpan.style.color = "#ef4444";
      }
    });
  }

  saveConfigBtn.addEventListener("click", async () => {
    const bUrl = cfgBackendUrl.value.trim();
    const oUrl = cfgOllamaUrl.value.trim();
    const m = cfgModelSelect.value;
    const gKey = cfgGeminiKey.value.trim();

    await sendBackground({
      action: "SAVE_CONFIG",
      data: { backendUrl: bUrl, ollamaUrl: oUrl, model: m, geminiApiKey: gKey }
    });

    connStatusMsg.innerText = "✓ Configuration saved!";
    setTimeout(() => { connStatusMsg.innerText = ""; }, 2500);
    await checkConnections();
  });

  testConnectionsBtn.addEventListener("click", async () => {
    connStatusMsg.innerText = "Testing connectivity...";
    await checkConnections();
    connStatusMsg.innerText = "Connectivity test completed.";
    setTimeout(() => { connStatusMsg.innerText = ""; }, 2500);
  });

  /**
   * HTML escape utility
   */
  function escapeHtml(str) {
    if (!str) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  // Run init on DOM load
  document.addEventListener("DOMContentLoaded", init);
})();
