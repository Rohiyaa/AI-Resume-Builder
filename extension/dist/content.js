// content.js - Intelligent Job Posting & Webpage Data Extractor
(() => {
  "use strict";

  /**
   * Cleans and sanitizes extracted text while stripping HTML, navigation, and boilerplate
   */
  function cleanText(raw) {
    if (!raw) return "";
    return raw
      .replace(/<style[\s\S]*?<\/style>/gi, " ")
      .replace(/<script[\s\S]*?<\/script>/gi, " ")
      .replace(/<noscript[\s\S]*?<\/noscript>/gi, " ")
      .replace(/<svg[\s\S]*?<\/svg>/gi, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  /**
   * Attempts to extract Schema.org JobPosting structured JSON-LD data
   */
  function extractJsonLdJob() {
    try {
      const scripts = document.querySelectorAll('script[type="application/ld+json"]');
      for (const s of scripts) {
        try {
          const parsed = JSON.parse(s.textContent || "{}");
          const items = Array.isArray(parsed) ? parsed : [parsed];
          for (const item of items) {
            if (item["@type"] === "JobPosting" || (Array.isArray(item["@type"]) && item["@type"].includes("JobPosting"))) {
              let company = "";
              if (item.hiringOrganization) {
                company = typeof item.hiringOrganization === "string" ? item.hiringOrganization : (item.hiringOrganization.name || "");
              }
              let location = "";
              if (item.jobLocation) {
                const loc = Array.isArray(item.jobLocation) ? item.jobLocation[0] : item.jobLocation;
                if (loc && loc.address) {
                  const addr = loc.address;
                  location = [addr.addressLocality, addr.addressRegion, addr.addressCountry].filter(Boolean).join(", ");
                }
              }

              // Strip HTML tags from description if present
              const tempDiv = document.createElement("div");
              tempDiv.innerHTML = item.description || "";
              const cleanDesc = tempDiv.innerText.trim();

              return {
                found: true,
                title: item.title || "",
                company: company,
                description: cleanDesc || item.description || "",
                location: location,
                employmentType: item.employmentType || "",
                datePosted: item.datePosted || ""
              };
            }
          }
        } catch (_) {}
      }
    } catch (_) {}
    return { found: false };
  }

  /**
   * Identifies candidate job containers commonly found across modern ATS and career sites
   */
  function extractTargetedJobText() {
    // Platform-specific selectors: LinkedIn, Greenhouse, Lever, Workday, Indeed, Glassdoor, etc.
    const selectors = [
      "#job-description",
      ".job-description",
      ".jobs-description",
      ".jobs-description__content",
      "[data-automation-id='jobPostingDescription']",
      ".jobsearch-JobComponent-description",
      ".posting-requirements",
      ".section-page-description",
      "#content-intro",
      ".job-details",
      ".career-description",
      "article.job",
      "main article",
      "[role='main']",
      "main",
      "#main-content",
      "#content",
      "body"
    ];

    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (el) {
        // Clone element to remove unwanted child nodes without mutating DOM
        const clone = el.cloneNode(true);
        const removeSelectors = ["script", "style", "noscript", "nav", "header", "footer", "aside", "svg", "button", ".advertisement", ".cookie-banner"];
        removeSelectors.forEach(rs => {
          clone.querySelectorAll(rs).forEach(n => n.remove());
        });
        const text = clone.innerText ? clone.innerText.trim() : "";
        if (text && text.length > 150) {
          return text;
        }
      }
    }
    return document.body ? document.body.innerText.trim() : "";
  }

  /**
   * Computes preliminary job indicator signals to catch non-job pages immediately
   */
  function analyzeJobIndicators(url, title, text) {
    const nonJobUrlPatterns = [
      /^chrome:\/\//i,
      /^chrome-extension:\/\//i,
      /^about:/i,
      /youtube\.com/i,
      /wikipedia\.org/i,
      /reddit\.com/i,
      /instagram\.com/i,
      /twitter\.com/i,
      /x\.com/i,
      /facebook\.com/i,
      /tiktok\.com/i,
      /netflix\.com/i,
      /news\.ycombinator\.com\/(?!item\?id=)/i,
      /google\.com\/(search|maps|imghp)/i
    ];

    for (const pattern of nonJobUrlPatterns) {
      if (pattern.test(url)) {
        return {
          isProbableJob: false,
          confidence: 0.05,
          reason: "URL pattern corresponds to a search engine, media stream, or social network feed."
        };
      }
    }

    if (!text || text.length < 80) {
      return {
        isProbableJob: false,
        confidence: 0.1,
        reason: "Page contains virtually no readable textual content."
      };
    }

    const jobKeywords = [
      "responsibilities", "requirements", "qualifications", "job description",
      "about the role", "what you'll do", "who you are", "skills required",
      "apply now", "apply for this position", "apply for this job", "experience",
      "years of experience", "salary", "benefits", "compensation", "full-time",
      "part-time", "contract", "internship", "remote", "hybrid", "on-site",
      "minimum qualifications", "preferred qualifications", "hiring", "open position"
    ];

    const lower = text.toLowerCase();
    const titleLower = title.toLowerCase();
    let matches = 0;

    for (const kw of jobKeywords) {
      if (lower.includes(kw)) {
        matches++;
      }
    }

    // Check title clues
    const titleClues = ["hiring", "careers", "job", "engineer", "developer", "architect", "manager", "analyst", "designer", "specialist"];
    const hasTitleClue = titleClues.some(tc => titleLower.includes(tc));

    const isProbable = matches >= 3 || (matches >= 2 && hasTitleClue);
    const score = Math.min(1.0, 0.2 + (matches * 0.1) + (hasTitleClue ? 0.2 : 0));

    return {
      isProbableJob: isProbable,
      confidence: parseFloat(score.toFixed(2)),
      matchCount: matches,
      reason: isProbable 
        ? `Found ${matches} job specification indicators in document text.`
        : "Text lacks core job specification markers (responsibilities, qualifications, requirements)."
    };
  }

  /**
   * Main page scanning function
   */
  function extractPageJobData() {
    const url = window.location.href;
    const title = document.title || "";
    const metaDescEl = document.querySelector('meta[name="description"]') || document.querySelector('meta[property="og:description"]');
    const metaDesc = metaDescEl ? metaDescEl.getAttribute("content") || "" : "";
    const siteNameEl = document.querySelector('meta[property="og:site_name"]');
    const siteName = siteNameEl ? siteNameEl.getAttribute("content") || "" : "";

    const jsonLd = extractJsonLdJob();
    const fullText = extractTargetedJobText();
    const heuristics = analyzeJobIndicators(url, title, fullText);

    // If Schema.org JobPosting was explicitly detected, confidence is guaranteed high
    if (jsonLd.found) {
      heuristics.isProbableJob = true;
      heuristics.confidence = 0.99;
      heuristics.reason = "Detected Schema.org JobPosting structured microdata on page.";
    }

    // Try finding company name from domain or site name
    let domainGuess = "";
    try {
      const hostname = window.location.hostname.replace(/^www\./, "");
      const parts = hostname.split(".");
      if (parts.length >= 2) {
        domainGuess = parts[0].charAt(0).toUpperCase() + parts[0].slice(1);
      }
    } catch (_) {}

    return {
      url: url,
      title: title,
      metaDescription: metaDesc,
      siteName: siteName || domainGuess,
      jsonLd: jsonLd,
      pageTextSample: fullText.slice(0, 5000),
      rawTextLength: fullText.length,
      heuristics: heuristics
    };
  }

  // Listen for extraction requests from extension popup or background worker
  chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
    if (request.action === "EXTRACT_PAGE_DATA") {
      const data = extractPageJobData();
      sendResponse({ success: true, data: data });
      return true;
    }
    if (request.action === "PING") {
      sendResponse({ pong: true });
      return true;
    }
  });

})();
