// background.js - CareerForge AI Chrome Extension Service Worker
"use strict";

const DEFAULT_CONFIG = {
  backendUrl: "http://localhost:8005",
  ollamaUrl: "http://localhost:11434",
  model: "llama3.2:3b",
  authToken: "",
  user: null,
  geminiApiKey: ""
};

/**
 * Retrieves configuration from chrome.storage.local
 */
async function getConfig() {
  return new Promise((resolve) => {
    chrome.storage.local.get(["backendUrl", "ollamaUrl", "model", "authToken", "user", "geminiApiKey"], (res) => {
      resolve({
        backendUrl: (res.backendUrl || DEFAULT_CONFIG.backendUrl).replace(/\/+$/, ""),
        ollamaUrl: (res.ollamaUrl || DEFAULT_CONFIG.ollamaUrl).replace(/\/+$/, ""),
        model: res.model || DEFAULT_CONFIG.model,
        authToken: res.authToken || "",
        user: res.user || null,
        geminiApiKey: res.geminiApiKey || ""
      });
    });
  });
}

/**
 * Saves partial configuration to chrome.storage.local
 */
async function saveConfig(updates) {
  return new Promise((resolve) => {
    chrome.storage.local.set(updates, resolve);
  });
}

/**
 * Checks connectivity to both Backend and Ollama servers
 */
async function checkConnections() {
  const cfg = await getConfig();
  let backendOk = false;
  let ollamaOk = false;
  let ollamaModels = [];

  try {
    const bResp = await fetch(`${cfg.backendUrl}/health`, { method: "GET" });
    backendOk = bResp.ok;
  } catch (_) {}

  try {
    const oResp = await fetch(`${cfg.ollamaUrl}/api/tags`, { method: "GET" });
    if (oResp.ok) {
      ollamaOk = true;
      const data = await oResp.json();
      ollamaModels = (data.models || []).map(m => m.name);
    }
  } catch (_) {}

  return { backendOk, ollamaOk, ollamaModels, backendUrl: cfg.backendUrl, ollamaUrl: cfg.ollamaUrl, geminiApiKey: cfg.geminiApiKey, model: cfg.model };
}

/**
 * Analyzes webpage data via Ollama LLM with structured JSON output
 */
async function analyzeJobWithLLM(pageData) {
  const cfg = await getConfig();

  // 1. If Schema.org JobPosting was explicitly found by content script, we have trusted ground truth
  if (pageData.jsonLd && pageData.jsonLd.found) {
    const j = pageData.jsonLd;
    return {
      is_job_posting: true,
      confidence: 0.98,
      company: j.company || pageData.siteName || "Target Company",
      position: j.title || pageData.title.split(/[-–|]/)[0].trim() || "Software Engineer",
      job_description: j.description || pageData.pageTextSample,
      location: j.location || "Remote / On-site",
      employment_type: j.employmentType || "Full-time",
      required_skills: [],
      reason: "Detected Schema.org JobPosting structured microdata on page."
    };
  }

  // 2. Early rejection for clearly non-job URLs or minimal text
  if (pageData.heuristics && !pageData.heuristics.isProbableJob && pageData.heuristics.confidence < 0.25) {
    return {
      is_job_posting: false,
      confidence: pageData.heuristics.confidence,
      reason: pageData.heuristics.reason || "Webpage does not contain recognizable job description markers."
    };
  }

  // 3. Prepare prompts and schema for LLM classification & extraction
  const systemPrompt = (
    "You are an expert technical recruiter and job posting detector. " +
    "Carefully analyze the webpage title, metadata, and extracted text. " +
    "STRICT INSTRUCTIONS:\n" +
    "1. Determine whether this page describes an ACTIVE JOB VACANCY / EMPLOYMENT OPPORTUNITY.\n" +
    "2. If this is NOT a job posting (e.g. search engine results, video stream, encyclopedia entry, " +
    "generic company homepage, social media feed, blog post, or user profile), you MUST return is_job_posting: false.\n" +
    "3. If this IS a job posting, extract the exact company name, position/title, full job description " +
    "(including responsibilities, qualifications, and requirements), location, employment type, and key skills.\n" +
    "4. Output valid JSON ONLY matching the schema."
  );

  const userPrompt = JSON.stringify({
    url: pageData.url,
    title: pageData.title,
    meta_description: pageData.metaDescription,
    site_hint: pageData.siteName,
    content_sample: pageData.pageTextSample ? pageData.pageTextSample.slice(0, 3500) : ""
  });

  const schema = {
    type: "object",
    properties: {
      is_job_posting: { type: "boolean" },
      confidence: { type: "number" },
      company: { type: "string" },
      position: { type: "string" },
      job_description: { type: "string" },
      location: { type: "string" },
      employment_type: { type: "string" },
      required_skills: { type: "array", items: { type: "string" } },
      reason: { type: "string" }
    },
    required: ["is_job_posting", "company", "position", "job_description"]
  };

  // Check if Gemini Cloud LLM is configured
  if (cfg.model && cfg.model.toLowerCase().includes("gemini") && cfg.geminiApiKey) {
    try {
      const activeModel = cfg.model.toLowerCase().includes("pro") ? "gemini-1.5-pro" : "gemini-1.5-flash";
      const gUrl = `https://generativelanguage.googleapis.com/v1beta/models/${activeModel}:generateContent?key=${cfg.geminiApiKey}`;
      const gPayload = {
        contents: [
          {
            role: "user",
            parts: [{ text: userPrompt }]
          }
        ],
        systemInstruction: {
          parts: [{ text: systemPrompt + "\nOutput JSON ONLY matching this schema:\n" + JSON.stringify(schema) }]
        },
        generationConfig: {
          temperature: 0.1,
          responseMimeType: "application/json"
        }
      };

      const gResp = await fetch(gUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(gPayload)
      });

      if (gResp.ok) {
        const gData = await gResp.json();
        const cand = gData.candidates && gData.candidates[0];
        let rawContent = cand ? cand.content.parts[0].text : "{}";
        rawContent = rawContent.replace(/```(?:json)?\s*(\{[\s\S]*?\})\s*```/i, "$1").trim();
        const parsed = JSON.parse(rawContent);
        if (parsed.is_job_posting) {
          if (!parsed.company || parsed.company.toLowerCase() === "unknown") parsed.company = pageData.siteName || "Target Company";
          if (!parsed.position || parsed.position.toLowerCase() === "unknown") parsed.position = pageData.title.split(/[-–|]/)[0].trim() || "Software Engineer";
          if (!parsed.job_description || parsed.job_description.length < 50) parsed.job_description = pageData.pageTextSample;
        }
        return parsed;
      }
    } catch (gErr) {
      console.warn("Gemini extraction error in extension, falling back:", gErr);
    }
  }

  try {
    const response = await fetch(`${cfg.ollamaUrl}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        model: cfg.model,
        messages: [
          { role: "system", content: systemPrompt },
          { role: "user", content: userPrompt }
        ],
        format: schema,
        stream: false,
        options: { temperature: 0.1 }
      })
    });

    if (response.ok) {
      const data = await response.json();
      let rawContent = data.message ? data.message.content : "{}";
      rawContent = rawContent.replace(/<think>[\s\S]*?<\/think>/gi, "").trim();
      const parsed = JSON.parse(rawContent);

      // Verify essential fields
      if (parsed.is_job_posting) {
        if (!parsed.company || parsed.company.toLowerCase() === "unknown") {
          parsed.company = pageData.siteName || "Target Company";
        }
        if (!parsed.position || parsed.position.toLowerCase() === "unknown") {
          parsed.position = pageData.title.split(/[-–|]/)[0].trim() || "Software Engineer";
        }
        if (!parsed.job_description || parsed.job_description.length < 50) {
          parsed.job_description = pageData.pageTextSample;
        }
      }
      return parsed;
    }
  } catch (err) {
    console.warn("Ollama LLM extraction error:", err);
  }

  // 4. Deterministic fallback parser if Ollama is unreachable
  if (pageData.heuristics && pageData.heuristics.isProbableJob) {
    let guessedTitle = pageData.title.split(/[-–|:]/)[0].trim();
    if (!guessedTitle || guessedTitle.length < 3) guessedTitle = "Software Engineer";

    let guessedCompany = pageData.siteName || "Target Company";
    const titleParts = pageData.title.split(/[-–|]/);
    if (titleParts.length >= 2) {
      const candidateCompany = titleParts[titleParts.length - 1].trim();
      if (candidateCompany && candidateCompany.length < 30) {
        guessedCompany = candidateCompany;
      }
    }

    return {
      is_job_posting: true,
      confidence: pageData.heuristics.confidence || 0.75,
      company: guessedCompany,
      position: guessedTitle,
      job_description: pageData.pageTextSample,
      location: "Remote / On-site",
      employment_type: "Full-time",
      required_skills: [],
      reason: "Identified via deterministic page structure and job specification keywords."
    };
  }

  return {
    is_job_posting: false,
    confidence: 0.1,
    reason: "No active job posting or vacancy detected on this webpage."
  };
}

/**
 * Message Dispatcher
 */
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  (async () => {
    try {
      if (request.action === "CHECK_CONNECTIONS") {
        const status = await checkConnections();
        sendResponse({ success: true, ...status });
        return;
      }

      if (request.action === "SAVE_CONFIG") {
        await saveConfig(request.data);
        sendResponse({ success: true });
        return;
      }

      if (request.action === "TEST_GEMINI_CONNECTION") {
        const key = request.apiKey || (await getConfig()).geminiApiKey;
        const cfg = await getConfig();
        try {
          const resp = await fetch(`${cfg.backendUrl}/api/settings/gemini/test-connection`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ api_key: key, model: request.model })
          });
          const data = await resp.json();
          if (resp.ok && data.status === "connected") {
            await saveConfig({ geminiApiKey: key });
            sendResponse({ success: true, ...data });
          } else {
            sendResponse({ success: false, ...data });
          }
        } catch (e) {
          sendResponse({ success: false, message: e.message || "Connection failed" });
        }
        return;
      }

      if (request.action === "GET_CONFIG") {
        const cfg = await getConfig();
        sendResponse({ success: true, config: cfg });
        return;
      }

      if (request.action === "ANALYZE_PAGE_FOR_JOB") {
        const analysis = await analyzeJobWithLLM(request.pageData);
        sendResponse({ success: true, analysis });
        return;
      }

      const cfg = await getConfig();
      const authHeaders = {
        "Content-Type": "application/json",
        ...(cfg.authToken ? { "Authorization": `Bearer ${cfg.authToken}` } : {})
      };

      if (request.action === "LOGIN") {
        const resp = await fetch(`${cfg.backendUrl}/api/auth/login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email: request.email, password: request.password })
        });
        const data = await resp.json();
        if (resp.ok && data.token) {
          await saveConfig({ authToken: data.token, user: data.user });
          sendResponse({ success: true, token: data.token, user: data.user });
        } else {
          sendResponse({ success: false, error: data.detail || "Authentication failed" });
        }
        return;
      }

      if (request.action === "GET_CURRENT_USER") {
        if (!cfg.authToken) {
          sendResponse({ success: false, error: "Not logged in" });
          return;
        }
        const resp = await fetch(`${cfg.backendUrl}/api/auth/me`, {
          method: "GET",
          headers: authHeaders
        });
        if (resp.ok) {
          const user = await resp.json();
          await saveConfig({ user });
          sendResponse({ success: true, user });
        } else {
          await saveConfig({ authToken: "", user: null });
          sendResponse({ success: false, error: "Token expired or invalid" });
        }
        return;
      }

      if (request.action === "LOGOUT") {
        await saveConfig({ authToken: "", user: null });
        sendResponse({ success: true });
        return;
      }

      if (request.action === "GENERATE_RESUME") {
        const resp = await fetch(`${cfg.backendUrl}/api/resumes/generate`, {
          method: "POST",
          headers: authHeaders,
          body: JSON.stringify(request.payload)
        });
        const data = await resp.json();
        if (resp.ok) {
          sendResponse({ success: true, data });
        } else {
          sendResponse({ success: false, error: data.detail || "Failed to generate resume" });
        }
        return;
      }

      if (request.action === "SWITCH_TEMPLATE") {
        const resp = await fetch(`${cfg.backendUrl}/api/resumes/${request.resumeId}/template`, {
          method: "PATCH",
          headers: authHeaders,
          body: JSON.stringify({ template_key: request.templateKey })
        });
        const data = await resp.json();
        if (resp.ok) {
          sendResponse({ success: true, data });
        } else {
          sendResponse({ success: false, error: data.detail || "Failed to switch template" });
        }
        return;
      }

      if (request.action === "UPDATE_APPLICATION_STATUS") {
        const resp = await fetch(`${cfg.backendUrl}/api/applications/${request.appId}`, {
          method: "PATCH",
          headers: authHeaders,
          body: JSON.stringify({ status: request.status, notes: request.notes })
        });
        const data = await resp.json();
        if (resp.ok) {
          sendResponse({ success: true, data });
        } else {
          sendResponse({ success: false, error: data.detail || "Failed to update status" });
        }
        return;
      }

      if (request.action === "GET_ANALYTICS_SUMMARY") {
        const resp = await fetch(`${cfg.backendUrl}/api/analytics/summary`, {
          method: "GET",
          headers: authHeaders
        });
        if (resp.ok) {
          const data = await resp.json();
          sendResponse({ success: true, data });
        } else {
          sendResponse({ success: false, error: "Failed to fetch analytics" });
        }
        return;
      }

      if (request.action === "GET_TEMPLATES") {
        const resp = await fetch(`${cfg.backendUrl}/api/templates`, { method: "GET" });
        if (resp.ok) {
          const data = await resp.json();
          sendResponse({ success: true, templates: data });
        } else {
          sendResponse({ success: false, error: "Failed to fetch templates" });
        }
        return;
      }

      sendResponse({ success: false, error: "Unknown action: " + request.action });
    } catch (err) {
      console.error("Background error in " + request.action, err);
      sendResponse({ success: false, error: err.message || String(err) });
    }
  })();
  return true; // Keep message channel open for async response
});
