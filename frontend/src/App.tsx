import React, { useState, useEffect } from "react";
import { api } from "./services/api";
import {
  MasterProfileResponse,
  ApplicationRecord,
  AnalyticsSummary,
  StreakResponse,
  TemplateOption,
  GenerateResumeResponse,
  GitHubRepoItem,
} from "./types";
import { TemplateRenderer, StructuredResume } from "./components/TemplateRenderer";
import { ActivityHeatmap } from "./components/Heatmap";

type ActiveTab = "dashboard" | "builder" | "profile" | "settings";

const APPLICATION_STATUSES = [
  "Draft",
  "Ready to Apply",
  "Applied",
  "Assessment",
  "Interview",
  "Offer",
  "Rejected",
  "Withdrawn",
];

const SKILL_CATEGORIES = [
  "Languages",
  "Frameworks",
  "Databases",
  "Tools",
  "Cloud",
  "Soft Skills",
  "Technical",
  "Other",
];

export const App: React.FC = () => {
  // Authentication State
  const [currentUser, setCurrentUser] = useState<{ id: number; name: string; email: string } | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [loginForm, setLoginForm] = useState({ email: "admin@rohit.com", password: "12345678" });
  const [isRegisterMode, setIsRegisterMode] = useState(false);
  const [registerForm, setRegisterForm] = useState({ name: "Rohit", email: "admin@rohit.com", password: "12345678" });

  // Navigation & Theme State
  const [activeTab, setActiveTab] = useState<ActiveTab>("dashboard");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [darkMode, setDarkMode] = useState(false);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  // Shared Data State
  const [templates, setTemplates] = useState<TemplateOption[]>([]);
  const [profileData, setProfileData] = useState<MasterProfileResponse | null>(null);
  const [applications, setApplications] = useState<ApplicationRecord[]>([]);
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [streaks, setStreaks] = useState<StreakResponse | null>(null);
  const [streakMode, setStreakMode] = useState<"applications" | "generations">("applications");

  // Resume Builder Wizard State
  const [builderForm, setBuilderForm] = useState({
    company: "",
    position: "",
    job_description: "",
    application_date: new Date().toISOString().split("T")[0],
    job_url: "",
    location: "",
    employment_type: "Full-time",
    notes: "",
    template_key: "technical",
    include_ongoing_education_override: null as boolean | null,
  });
  const [isGenerating, setIsGenerating] = useState(false);
  const [activeResumeId, setActiveResumeId] = useState<number | null>(null);
  const [activeTemplateKey, setActiveTemplateKey] = useState<string>("technical");
  const [activeResumeDoc, setActiveResumeDoc] = useState<StructuredResume | null>(null);
  const [jdAnalysisResult, setJdAnalysisResult] = useState<GenerateResumeResponse["jd_analysis"] | null>(null);
  const [selectionRationale, setSelectionRationale] = useState<Record<string, any>>({});
  const [undoStack, setUndoStack] = useState<StructuredResume[]>([]);

  // AI Assistance Modal / Popover State
  const [aiRevisePrompt, setAiRevisePrompt] = useState("Emphasize technical impact, quantifiable outcomes, and conciseness");
  const [isRevisingAi, setIsRevisingAi] = useState(false);
  const [proposedSummary, setProposedSummary] = useState<string | null>(null);
  const [isExportingPdf, setIsExportingPdf] = useState(false);
  const [isExportingDocx, setIsExportingDocx] = useState(false);

  // Dashboard Filter State
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");

  // Profile Autofill & GitHub Import State
  const [autofillPreview, setAutofillPreview] = useState<{ filename: string; text: string; data?: any } | null>(null);
  const [isUploadingResume, setIsUploadingResume] = useState(false);
  const [githubUsername, setGithubUsername] = useState("");
  const [githubToken, setGithubToken] = useState("");
  const [includeForks, setIncludeForks] = useState(true);
  const [githubRepoSearch, setGithubRepoSearch] = useState("");
  const [githubRepos, setGithubRepos] = useState<GitHubRepoItem[]>([]);
  const [loadingGithub, setLoadingGithub] = useState(false);

  // New Skill Form State
  const [newSkillName, setNewSkillName] = useState("");
  const [newSkillCategory, setNewSkillCategory] = useState("Languages");

  // Settings State
  const [settingsState, setSettingsState] = useState({
    ollama_base_url: "http://localhost:11434",
    default_model: "llama3.2:3b",
    parser_model: "llama3.2:3b",
    analyzer_model: "llama3.2:3b",
    tailor_model: "llama3.2:3b",
    editor_model: "llama3.2:3b",
    temperature: 0.2,
    timeout: 120,
    database_type: "sqlite",
    mysql_url: "mysql+pymysql://root:password@localhost:3306/resume_tracker",
    default_template: "technical",
    llm_provider: "ollama",
    gemini_api_key: "",
    gemini_model: "gemini-1.5-flash",
  });
  const [installedModels, setInstalledModels] = useState<string[]>([
    "llama3.2:3b",
    "qwen2.5:3b",
    "deepseek-r1:1.5b",
    "granite4.1:3b",
    "phi3:latest"
  ]);
  const [ollamaStatus, setOllamaStatus] = useState<string>("Online");
  const [geminiStatus, setGeminiStatus] = useState<string>("Not Configured");
  const [isTestingGemini, setIsTestingGemini] = useState<boolean>(false);
  const [isGeneratingSummary, setIsGeneratingSummary] = useState<boolean>(false);
  const [dbTestMessage, setDbTestMessage] = useState<string | null>(null);

  const notify = (message: string, type: "success" | "error" = "success") => {
    setToast({ message, type });
    setTimeout(() => setToast(null), 4000);
  };

  // Verify auth session on mount
  useEffect(() => {
    const checkAuth = async () => {
      try {
        const me = await api.getMe();
        setCurrentUser(me);
      } catch {
        setCurrentUser(null);
      } finally {
        setAuthLoading(false);
      }
    };
    checkAuth();
  }, []);

  const refreshDashboardAndProfile = async () => {
    try {
      const [prof, tplList, appList, sumData, streakData, savedSettings] = await Promise.all([
        api.getProfile(),
        api.getTemplates(),
        api.getApplications(),
        api.getAnalyticsSummary(),
        api.getStreaks(streakMode),
        api.getSettings().catch(() => null),
      ]);
      setProfileData(prof);
      setTemplates(tplList);
      setApplications(appList);
      setSummary(sumData);
      setStreaks(streakData);
      if (savedSettings) {
        setSettingsState((prev) => ({ ...prev, ...savedSettings }));
        if (savedSettings.gemini_api_key) {
          setGeminiStatus("API Key Configured");
        }
      }
    } catch (err: any) {
      if (currentUser) {
        notify(err.message || "Failed to load initial data", "error");
      }
    }
  };

  useEffect(() => {
    if (currentUser) {
      refreshDashboardAndProfile();
    }
  }, [currentUser, streakMode]);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", darkMode);
  }, [darkMode]);

  // --- Handlers: Authentication ---
  const handleLogin = async (e?: React.FormEvent, customCreds?: { email: string; password: string }) => {
    if (e) e.preventDefault();
    const creds = customCreds || loginForm;
    try {
      const res = await api.login(creds);
      setCurrentUser(res.user);
      notify(`Welcome back, ${res.user.name}!`);
      await refreshDashboardAndProfile();
    } catch (err: any) {
      notify(err.message || "Login failed", "error");
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.register(registerForm);
      setCurrentUser(res.user);
      notify(`Account created! Welcome, ${res.user.name}.`);
      await refreshDashboardAndProfile();
    } catch (err: any) {
      notify(err.message || "Registration failed", "error");
    }
  };

  const handleLogout = () => {
    api.logout();
    setCurrentUser(null);
    notify("Signed out successfully.");
  };

  // --- Handlers: Resume Builder ---
  const handleGenerateResume = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!builderForm.company.trim() || !builderForm.position.trim() || builderForm.job_description.trim().length < 20) {
      notify("Please enter Company, Position, and a valid Job Description (min 20 chars).", "error");
      return;
    }
    setIsGenerating(true);
    try {
      const res = await api.generateResume(builderForm);
      setActiveResumeId(res.resume_id);
      setActiveTemplateKey(res.template_key);
      setActiveResumeDoc(res.structured_content);
      setJdAnalysisResult(res.jd_analysis);
      setSelectionRationale(res.selection_rationale);
      setUndoStack([]);
      notify(`Tailored resume generated for ${builderForm.company}!`);
      await refreshDashboardAndProfile();
    } catch (err: any) {
      notify(err.message || "Generation failed", "error");
    } finally {
      setIsGenerating(false);
    }
  };

  const handleInstantTemplateSwitch = async (newTemplateKey: string) => {
    setActiveTemplateKey(newTemplateKey);
    setBuilderForm((prev) => ({ ...prev, template_key: newTemplateKey }));
    if (activeResumeId) {
      try {
        await api.switchTemplate(activeResumeId, newTemplateKey);
        notify(`Switched template to '${newTemplateKey}' (0 LLM calls)`);
        await refreshDashboardAndProfile();
      } catch (err: any) {
        notify(err.message, "error");
      }
    }
  };

  const pushUndoAndModifyResume = (updater: (draft: StructuredResume) => StructuredResume) => {
    if (!activeResumeDoc) return;
    setUndoStack((prev) => [...prev.slice(-9), JSON.parse(JSON.stringify(activeResumeDoc))]);
    const updated = updater(JSON.parse(JSON.stringify(activeResumeDoc)));
    setActiveResumeDoc(updated);
  };

  const handleUndoResumeEdit = () => {
    if (undoStack.length === 0) return;
    const previous = undoStack[undoStack.length - 1];
    setActiveResumeDoc(previous);
    setUndoStack((prev) => prev.slice(0, -1));
  };

  const handleSaveTailoredResume = async () => {
    if (!activeResumeId || !activeResumeDoc) return;
    try {
      await api.saveManualResumeEdits(activeResumeId, activeResumeDoc);
      notify("Saved tailored resume snapshot (Master Profile left untouched).");
      await refreshDashboardAndProfile();
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  const handleSyncSummaryToMasterProfile = async () => {
    if (!activeResumeDoc || !profileData) return;
    try {
      const updatedProfile = {
        ...profileData,
        profile: { ...profileData.profile, summary: activeResumeDoc.summary },
      };
      const saved = await api.updateProfile(updatedProfile);
      setProfileData(saved);
      notify("Explicitly synced tailored summary back to Master Profile.");
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  const handleRequestAiSummaryPolish = async () => {
    if (!activeResumeId || !activeResumeDoc) return;
    setIsRevisingAi(true);
    try {
      const res = await api.aiReviseText(
        activeResumeId,
        "summary",
        activeResumeDoc.summary,
        aiRevisePrompt,
        {
          job_description: builderForm.job_description,
          company: builderForm.company,
          position: builderForm.position,
          profile_context: {
            headline: activeResumeDoc.header.headline,
            skills: activeResumeDoc.skills,
            projects: activeResumeDoc.projects.map((p) => p.name),
            experience: activeResumeDoc.experience.map((e) => `${e.job_title} at ${e.company}`),
          },
        }
      );
      setProposedSummary(res.revised_text);
    } catch (err: any) {
      notify(err.message, "error");
    } finally {
      setIsRevisingAi(false);
    }
  };

  // --- Handlers: Tailored Project & Skill Customization ---
  const handleRemoveTailoredSkill = (category: string, skillName: string) => {
    pushUndoAndModifyResume((doc) => {
      const currentList = doc.skills[category] || [];
      const updatedList = currentList.filter((s) => s !== skillName);
      const updatedSkills = { ...doc.skills };
      if (updatedList.length > 0) {
        updatedSkills[category] = updatedList;
      } else {
        delete updatedSkills[category];
      }
      return { ...doc, skills: updatedSkills };
    });
  };

  const handleAddTailoredSkillFromMaster = (skillName: string) => {
    if (!profileData || !skillName) return;
    const masterSkill = profileData.skills.find((s) => s.name === skillName);
    const category = masterSkill?.category || "Technical";
    pushUndoAndModifyResume((doc) => {
      const currentList = doc.skills[category] || [];
      if (currentList.includes(skillName)) return doc;
      return {
        ...doc,
        skills: { ...doc.skills, [category]: [...currentList, skillName] },
      };
    });
  };

  const handleRemoveTailoredProject = (projIndex: number) => {
    pushUndoAndModifyResume((doc) => ({
      ...doc,
      projects: doc.projects.filter((_, idx) => idx !== projIndex),
    }));
  };

  const handleMoveTailoredProject = (fromIdx: number, toIdx: number) => {
    pushUndoAndModifyResume((doc) => {
      if (toIdx < 0 || toIdx >= doc.projects.length) return doc;
      const copy = [...doc.projects];
      const item = copy.splice(fromIdx, 1)[0];
      copy.splice(toIdx, 0, item);
      return { ...doc, projects: copy };
    });
  };

  const handleIncludeProjectFromMaster = (projectName: string) => {
    if (!profileData || !projectName) return;
    const masterProj = profileData.projects.find((p) => p.name === projectName);
    if (!masterProj) return;
    pushUndoAndModifyResume((doc) => {
      if (doc.projects.some((p) => p.name.toLowerCase() === projectName.toLowerCase())) return doc;
      const newProj = {
        name: masterProj.name,
        description: masterProj.description || "",
        technologies: masterProj.technologies || [],
        project_url: masterProj.project_url || "",
        repository_url: masterProj.repository_url || "",
        bullets: masterProj.bullets || [],
      };
      return { ...doc, projects: [...doc.projects, newProj] };
    });
  };

  // --- Handlers: Tailored Certifications Customization ---
  const handleUpdateTailoredCert = (index: number, field: "name" | "issuer" | "date", val: string) => {
    pushUndoAndModifyResume((doc) => {
      const list = [...(doc.certifications || [])];
      if (list[index]) {
        list[index] = { ...list[index], [field]: val };
      }
      return { ...doc, certifications: list };
    });
  };

  const handleRemoveTailoredCert = (index: number) => {
    pushUndoAndModifyResume((doc) => ({
      ...doc,
      certifications: (doc.certifications || []).filter((_, i) => i !== index),
    }));
  };

  const handleAddTailoredCertFromMaster = (certName: string) => {
    const masterCert = (profileData?.certifications || []).find((c) => c.name === certName);
    if (!masterCert) return;
    pushUndoAndModifyResume((doc) => ({
      ...doc,
      certifications: [
        ...(doc.certifications || []),
        { name: masterCert.name, issuer: masterCert.issuer, date: masterCert.date || "" },
      ],
    }));
  };

  const handleAddCustomCert = () => {
    pushUndoAndModifyResume((doc) => ({
      ...doc,
      certifications: [
        ...(doc.certifications || []),
        { name: "New Certification", issuer: "Issuing Organization", date: new Date().getFullYear().toString() },
      ],
    }));
  };

  // --- Handlers: Tailored Experience Bullets Customization ---
  const handleUpdateExperienceBullet = (expIndex: number, bulletIndex: number, val: string) => {
    pushUndoAndModifyResume((doc) => {
      const exps = [...doc.experience];
      if (exps[expIndex]) {
        const bullets = [...(exps[expIndex].bullets || [])];
        bullets[bulletIndex] = val;
        exps[expIndex] = { ...exps[expIndex], bullets };
      }
      return { ...doc, experience: exps };
    });
  };

  const handleRemoveExperienceBullet = (expIndex: number, bulletIndex: number) => {
    pushUndoAndModifyResume((doc) => {
      const exps = [...doc.experience];
      if (exps[expIndex]) {
        const bullets = (exps[expIndex].bullets || []).filter((_, i) => i !== bulletIndex);
        exps[expIndex] = { ...exps[expIndex], bullets };
      }
      return { ...doc, experience: exps };
    });
  };

  const handleAddExperienceBullet = (expIndex: number, bulletText: string) => {
    if (!bulletText.trim()) return;
    pushUndoAndModifyResume((doc) => {
      const exps = [...doc.experience];
      if (exps[expIndex]) {
        const bullets = [...(exps[expIndex].bullets || []), bulletText.trim()];
        exps[expIndex] = { ...exps[expIndex], bullets };
      }
      return { ...doc, experience: exps };
    });
  };

  // --- Handlers: High-Fidelity Export Handlers (Auto-Saves Active Snapshot First) ---
  const handleExportPdf = async () => {
    if (!activeResumeId || !activeResumeDoc) return;
    setIsExportingPdf(true);
    try {
      await api.saveManualResumeEdits(activeResumeId, activeResumeDoc);
      const blob = await api.exportPdfBlob(activeResumeId);
      const blobUrl = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = blobUrl;
      const safeName = (activeResumeDoc.header?.full_name || "Tailored").replace(/\s+/g, "_");
      link.download = `${safeName}_Resume.pdf`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(blobUrl);
      notify("Exported PDF matching exact screen content.");
    } catch (err: any) {
      notify(`PDF Export failed: ${err.message}`, "error");
    } finally {
      setIsExportingPdf(false);
    }
  };

  const handleExportDocx = async () => {
    if (!activeResumeId || !activeResumeDoc) return;
    setIsExportingDocx(true);
    try {
      await api.saveManualResumeEdits(activeResumeId, activeResumeDoc);
      const blob = await api.exportDocxBlob(activeResumeId);
      const blobUrl = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = blobUrl;
      const safeName = (activeResumeDoc.header?.full_name || "Tailored").replace(/\s+/g, "_");
      link.download = `${safeName}_Resume.docx`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(blobUrl);
      notify("Exported DOCX matching exact screen content.");
    } catch (err: any) {
      notify(`DOCX Export failed: ${err.message}`, "error");
    } finally {
      setIsExportingDocx(false);
    }
  };

  // --- Handlers: Application Tracking ---
  const handleStatusChange = async (appId: number, newStatus: string) => {
    try {
      await api.updateApplication(appId, { status: newStatus });
      notify(`Application status updated to '${newStatus}'`);
      await refreshDashboardAndProfile();
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  const handleDeleteApplication = async (appId: number) => {
    if (!confirm("Are you sure you want to delete this job application and its tailored resumes?")) return;
    try {
      await api.deleteApplication(appId);
      notify("Application removed.");
      await refreshDashboardAndProfile();
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  const handleOpenSavedResume = async (resumeId: number | null) => {
    if (!resumeId) return;
    try {
      const res = await api.getResume(resumeId);
      setActiveResumeId(res.resume_id);
      setActiveTemplateKey(res.template_key);
      setActiveResumeDoc(res.structured_content);
      setSelectionRationale(res.selection_rationale || {});
      setActiveTab("builder");
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  // --- Handlers: Master Profile & Resume Parsing ---
  const handleSaveMasterProfile = async () => {
    if (!profileData) return;
    try {
      const res = await api.updateProfile(profileData);
      setProfileData(res);
      notify("Master profile saved to database!");
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  const handleGenerateAiSummary = async () => {
    if (!profileData) return;
    setIsGeneratingSummary(true);
    try {
      const res = await api.generateProfileSummary(profileData);
      if (res && res.summary) {
        setProfileData((prev: any) => ({
          ...prev,
          profile: {
            ...prev.profile,
            summary: res.summary,
          },
        }));
        notify(`Professional summary generated using ${settingsState.default_model}!`);
      }
    } catch (err: any) {
      notify(err.message || "Failed to generate summary with AI", "error");
    } finally {
      setIsGeneratingSummary(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setIsUploadingResume(true);
    try {
      const data = await api.uploadResumeForAutofill(file);
      setAutofillPreview({
        filename: data.filename,
        text: data.extracted_text_preview,
        data: data.extracted_data,
      });
      notify("Resume parsed successfully! Review and apply to your profile.");
    } catch (err: any) {
      notify(err.message, "error");
    } finally {
      setIsUploadingResume(false);
    }
  };

  const handleApplyExtractedResumeToProfile = async () => {
    if (!autofillPreview?.data) return;
    const d = autofillPreview.data;
    try {
      // Direct database commit + local state update
      const updated = await api.applyExtractedResume(d);
      setProfileData(updated);
      setAutofillPreview(null);
      notify("Extracted details populated into fields and saved to database!");
    } catch (err: any) {
      notify(err.message || "Failed to apply extracted resume", "error");
    }
  };

  // --- Handlers: GitHub Project Import ---
  const handleFetchGithub = async () => {
    if (!githubUsername.trim()) {
      notify("Please enter a GitHub username", "error");
      return;
    }
    setLoadingGithub(true);
    try {
      const repos = await api.fetchGitHubRepos(githubUsername.trim(), githubToken.trim() || undefined, includeForks);
      setGithubRepos(repos);
      notify(`Fetched ${repos.length} repositories from GitHub.`);
    } catch (err: any) {
      notify(err.message, "error");
    } finally {
      setLoadingGithub(false);
    }
  };

  const handleImportRepoToProfile = (repo: GitHubRepoItem) => {
    if (!profileData) return;
    const alreadyExists = profileData.projects.some((p) => p.name.toLowerCase() === repo.name.toLowerCase());
    if (alreadyExists) {
      notify(`Project '${repo.name}' is already in your profile.`, "error");
      return;
    }
    const newProject = {
      name: repo.name,
      description: repo.description || `Open-source project built with ${repo.language || "modern tech stack"}.`,
      technologies: [repo.language, ...(repo.topics || [])].filter(Boolean),
      project_url: "",
      repository_url: repo.html_url,
      bullets: [
        `Architected and built ${repo.name} utilizing ${repo.language || "modern engineering stack"}.`,
        `Integrated scalable modules with ${repo.stars} GitHub stars.`,
      ],
    };
    const updated = {
      ...profileData,
      projects: [...profileData.projects, newProject],
    };
    setProfileData(updated);
    notify(`Imported '${repo.name}' into projects. Click 'Save Master Profile' to persist!`);
  };

  const handleImportAllFilteredRepos = () => {
    if (!profileData) return;
    let count = 0;
    const updatedProjects = [...profileData.projects];
    for (const repo of filteredGithubRepos) {
      if (!updatedProjects.some((p) => p.name.toLowerCase() === repo.name.toLowerCase())) {
        updatedProjects.push({
          name: repo.name,
          description: repo.description || "Open source project.",
          technologies: [repo.language, ...(repo.topics || [])].filter(Boolean),
          project_url: "",
          repository_url: repo.html_url,
          bullets: [`Maintained ${repo.name} with ${repo.language || "modern stack"}.`],
        });
        count++;
      }
    }
    setProfileData({ ...profileData, projects: updatedProjects });
    notify(`Imported ${count} new repositories into projects. Click 'Save Master Profile' to persist.`);
  };

  const handleAddSkill = () => {
    if (!newSkillName.trim() || !profileData) return;
    if (profileData.skills.some((s) => s.name.toLowerCase() === newSkillName.trim().toLowerCase())) {
      notify("Skill already exists in profile", "error");
      return;
    }
    setProfileData({
      ...profileData,
      skills: [...profileData.skills, { name: newSkillName.trim(), category: newSkillCategory }],
    });
    setNewSkillName("");
  };

  const handleRemoveSkill = (skillName: string) => {
    if (!profileData) return;
    setProfileData({
      ...profileData,
      skills: profileData.skills.filter((s) => s.name !== skillName),
    });
  };

  // --- Handlers: Master Profile Certifications ---
  const handleAddMasterCertification = () => {
    if (!profileData) return;
    setProfileData({
      ...profileData,
      certifications: [
        ...(profileData.certifications || []),
        {
          name: "",
          issuer: "",
          date: new Date().getFullYear().toString(),
          credential_url: "",
        },
      ],
    });
  };

  const handleUpdateMasterCertification = (
    index: number,
    field: "name" | "issuer" | "date" | "credential_url",
    value: string
  ) => {
    if (!profileData) return;
    const list = [...(profileData.certifications || [])];
    if (list[index]) {
      list[index] = { ...list[index], [field]: value };
      setProfileData({ ...profileData, certifications: list });
    }
  };

  const handleRemoveMasterCertification = (index: number) => {
    if (!profileData) return;
    setProfileData({
      ...profileData,
      certifications: (profileData.certifications || []).filter((_, i) => i !== index),
    });
  };

  const handleMoveMasterCertification = (fromIdx: number, toIdx: number) => {
    if (!profileData) return;
    const list = [...(profileData.certifications || [])];
    if (toIdx < 0 || toIdx >= list.length) return;
    const item = list.splice(fromIdx, 1)[0];
    list.splice(toIdx, 0, item);
    setProfileData({ ...profileData, certifications: list });
  };

  // Filtered lists
  const filteredApplications = applications.filter((app) => {
    const matchesQuery =
      app.company.toLowerCase().includes(searchQuery.toLowerCase()) ||
      app.position.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesStatus = statusFilter === "ALL" || app.status === statusFilter;
    return matchesQuery && matchesStatus;
  });

  const filteredGithubRepos = githubRepos.filter((r) => {
    const q = githubRepoSearch.toLowerCase();
    return (
      r.name.toLowerCase().includes(q) ||
      r.description.toLowerCase().includes(q) ||
      (r.language && r.language.toLowerCase().includes(q))
    );
  });

  const omittedMasterProjects = (profileData?.projects || []).filter(
    (mp) => !(activeResumeDoc?.projects || []).some((p) => (p?.name || "").toLowerCase() === (mp?.name || "").toLowerCase())
  );

  const allTailoredSkills = activeResumeDoc
    ? Object.values(activeResumeDoc.skills || {}).flat().map((s) => String(s || "").toLowerCase())
    : [];
  const omittedMasterSkills = (profileData?.skills || []).filter(
    (ms) => !allTailoredSkills.includes((ms?.name || "").toLowerCase())
  );

  const omittedSkillsByCategory = omittedMasterSkills.reduce<Record<string, typeof omittedMasterSkills>>((acc, s) => {
    const cat = s.category || "Other";
    if (!acc[cat]) acc[cat] = [];
    acc[cat].push(s);
    return acc;
  }, {});

  const recommendedOmittedSkills = omittedMasterSkills.filter((s) => {
    const sName = (s?.name || "").toLowerCase();
    const jdTextLower = (builderForm.job_description || "").toLowerCase();
    const atsKeywords = (jdAnalysisResult?.ats_keywords || []).map((k) => String(k || "").toLowerCase());
    const requiredSkills = (jdAnalysisResult?.required_skills || []).map((k) => String(k || "").toLowerCase());
    return (
      s?.category === "Soft Skills" ||
      atsKeywords.includes(sName) ||
      requiredSkills.includes(sName) ||
      jdTextLower.includes(sName)
    );
  });

  const allTailoredCerts = activeResumeDoc
    ? (activeResumeDoc.certifications || []).map((c) => (c?.name || "").toLowerCase().trim())
    : [];
  const omittedMasterCerts = (profileData?.certifications || []).filter(
    (mc) => !allTailoredCerts.includes((mc?.name || "").toLowerCase().trim())
  );

  // ================= AUTHENTICATION MODAL / SCREEN =================
  if (authLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 text-white">
        <div className="text-center space-y-3">
          <div className="w-8 h-8 border-4 border-blue-500 border-t-transparent rounded-full animate-spin mx-auto"></div>
          <p className="text-sm font-medium text-slate-400">Loading CareerForge AI...</p>
        </div>
      </div>
    );
  }

  if (!currentUser) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-100 p-4">
        {toast && (
          <div
            className={`fixed bottom-5 right-5 z-50 px-4 py-3 rounded-lg shadow-lg text-sm font-medium text-white ${
              toast.type === "error" ? "bg-rose-600" : "bg-emerald-600"
            }`}
          >
            {toast.message}
          </div>
        )}

        <div className="w-full max-w-md bg-slate-900 border border-slate-800 rounded-2xl p-8 shadow-2xl space-y-6">
          <div className="text-center space-y-1">
            <div className="inline-block p-3 rounded-xl bg-blue-600/20 text-blue-400 text-2xl mb-1">⚡</div>
            <h1 className="text-2xl font-bold tracking-tight text-white">CareerForge AI</h1>
            <p className="text-xs text-slate-400">Production AI Resume Builder & Job Application Tracker</p>
          </div>

          {/* Prominent Quick Login for Admin */}
          <div className="p-4 rounded-xl bg-gradient-to-r from-blue-900/40 to-indigo-900/40 border border-blue-700/50 space-y-2">
            <div className="flex justify-between items-center">
              <span className="text-xs font-bold text-blue-300">Default Admin Credentials</span>
              <span className="text-[10px] bg-emerald-500/20 text-emerald-300 px-2 py-0.5 rounded font-mono font-bold">1-Click</span>
            </div>
            <p className="text-xs text-slate-300 font-mono">
              Email: <strong>admin@rohit.com</strong><br />
              Password: <strong>12345678</strong>
            </p>
            <button
              type="button"
              onClick={() => handleLogin(undefined, { email: "admin@rohit.com", password: "12345678" })}
              className="w-full py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-xs font-bold shadow transition flex items-center justify-center gap-2"
            >
              <span>🚀</span> Sign In as Admin (admin@rohit.com)
            </button>
          </div>

          <div className="relative flex py-1 items-center">
            <div className="flex-grow border-t border-slate-800"></div>
            <span className="flex-shrink mx-4 text-slate-500 text-xs uppercase font-medium">Or Sign In Manually</span>
            <div className="flex-grow border-t border-slate-800"></div>
          </div>

          {!isRegisterMode ? (
            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold mb-1 text-slate-300">Email Address</label>
                <input
                  type="email"
                  required
                  value={loginForm.email}
                  onChange={(e) => setLoginForm({ ...loginForm, email: e.target.value })}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-700 bg-slate-800 text-white focus:outline-none focus:border-blue-500"
                  placeholder="admin@rohit.com"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1 text-slate-300">Password</label>
                <input
                  type="password"
                  required
                  value={loginForm.password}
                  onChange={(e) => setLoginForm({ ...loginForm, password: e.target.value })}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-700 bg-slate-800 text-white focus:outline-none focus:border-blue-500"
                  placeholder="••••••••"
                />
              </div>
              <button
                type="submit"
                className="w-full py-2.5 bg-slate-800 hover:bg-slate-700 text-white rounded-lg text-sm font-semibold border border-slate-700 transition"
              >
                Sign In
              </button>
              <div className="text-center pt-2">
                <button
                  type="button"
                  onClick={() => setIsRegisterMode(true)}
                  className="text-xs text-blue-400 hover:underline"
                >
                  Need a new account? Register here
                </button>
              </div>
            </form>
          ) : (
            <form onSubmit={handleRegister} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold mb-1 text-slate-300">Full Name</label>
                <input
                  type="text"
                  required
                  value={registerForm.name}
                  onChange={(e) => setRegisterForm({ ...registerForm, name: e.target.value })}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-700 bg-slate-800 text-white"
                  placeholder="Rohit Singh"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1 text-slate-300">Email Address</label>
                <input
                  type="email"
                  required
                  value={registerForm.email}
                  onChange={(e) => setRegisterForm({ ...registerForm, email: e.target.value })}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-700 bg-slate-800 text-white"
                  placeholder="you@domain.com"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1 text-slate-300">Password</label>
                <input
                  type="password"
                  required
                  value={registerForm.password}
                  onChange={(e) => setRegisterForm({ ...registerForm, password: e.target.value })}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-700 bg-slate-800 text-white"
                  placeholder="••••••••"
                />
              </div>
              <button
                type="submit"
                className="w-full py-2.5 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-semibold transition"
              >
                Create Account
              </button>
              <div className="text-center pt-2">
                <button
                  type="button"
                  onClick={() => setIsRegisterMode(false)}
                  className="text-xs text-blue-400 hover:underline"
                >
                  Already have an account? Sign In
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    );
  }

  // ================= MAIN APPLICATION UI =================
  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Toast Notification */}
      {toast && (
        <div
          className={`fixed bottom-5 right-5 z-50 px-4 py-3 rounded-lg shadow-lg text-sm font-medium text-white transition-all ${
            toast.type === "error" ? "bg-rose-600" : "bg-emerald-600"
          }`}
        >
          {toast.message}
        </div>
      )}

      {/* Collapsible Sidebar */}
      <aside
        className={`${
          sidebarCollapsed ? "w-16" : "w-64"
        } transition-all duration-200 bg-slate-900 text-slate-100 flex flex-col justify-between border-r border-slate-800`}
      >
        <div>
          <div className="p-4 flex items-center justify-between border-b border-slate-800">
            {!sidebarCollapsed && (
              <div>
                <span className="font-bold text-lg tracking-tight text-white flex items-center gap-2">
                  <span>⚡</span> CareerForge AI
                </span>
                <span className="text-[10px] text-blue-400 block tracking-wider uppercase font-semibold">
                  Resume & Application Tracker
                </span>
              </div>
            )}
            <button
              onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
              className="p-1.5 rounded bg-slate-800 hover:bg-slate-700 text-xs"
            >
              {sidebarCollapsed ? "»" : "«"}
            </button>
          </div>

          <nav className="p-3 space-y-1.5">
            {[
              { id: "dashboard", label: "Dashboard & Analytics", icon: "📊" },
              { id: "builder", label: "Resume Builder", icon: "📄" },
              { id: "profile", label: "Master Profile", icon: "👤" },
              { id: "settings", label: "Settings & Ollama", icon: "⚙️" },
            ].map((item) => (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id as ActiveTab)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                  activeTab === item.id
                    ? "bg-blue-600 text-white shadow-sm"
                    : "text-slate-400 hover:bg-slate-800 hover:text-white"
                }`}
              >
                <span className="text-base">{item.icon}</span>
                {!sidebarCollapsed && <span>{item.label}</span>}
              </button>
            ))}
          </nav>
        </div>

        <div className="p-4 border-t border-slate-800 space-y-3">
          {!sidebarCollapsed && (
            <div className="p-2.5 rounded-lg bg-slate-800/80 border border-slate-700/60 space-y-1">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-white truncate">{currentUser.name}</span>
                <button
                  onClick={handleLogout}
                  title="Sign Out"
                  className="text-[11px] text-rose-400 hover:text-rose-300 font-semibold"
                >
                  Sign Out
                </button>
              </div>
              <p className="text-[10px] text-slate-400 truncate">{currentUser.email}</p>
            </div>
          )}
          <button
            onClick={() => setDarkMode(!darkMode)}
            className="w-full py-2 px-3 rounded bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-300"
          >
            {sidebarCollapsed ? "🌓" : darkMode ? "☀️ Light Theme" : "🌙 Dark Theme"}
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="flex-1 p-6 overflow-y-auto">
        {/* ================= TAB 1: DASHBOARD & ANALYTICS ================= */}
        {activeTab === "dashboard" && (
          <div className="space-y-6 max-w-7xl mx-auto">
            <div className="flex justify-between items-center">
              <div>
                <h1 className="text-2xl font-bold">Application Analytics & History</h1>
                <p className="text-sm text-slate-500">
                  Tracks tailored resume generations separately from confirmed job submissions.
                </p>
              </div>
              <button
                onClick={() => setActiveTab("builder")}
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold shadow-sm"
              >
                + Tailor New Resume
              </button>
            </div>

            {/* Summary Cards */}
            {summary && (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="p-4 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 shadow-sm">
                  <span className="text-xs text-slate-500 uppercase tracking-wider font-semibold">Resumes Generated</span>
                  <p className="text-2xl font-bold mt-1 text-blue-600">{summary.total_resumes_generated}</p>
                  <span className="text-[11px] text-slate-400">Tailored snapshots created</span>
                </div>
                <div className="p-4 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 shadow-sm">
                  <span className="text-xs text-slate-500 uppercase tracking-wider font-semibold">Applications Submitted</span>
                  <p className="text-2xl font-bold mt-1 text-emerald-600">{summary.total_applications_submitted}</p>
                  <span className="text-[11px] text-slate-400">Marked Applied / Later stage</span>
                </div>
                <div className="p-4 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 shadow-sm">
                  <span className="text-xs text-slate-500 uppercase tracking-wider font-semibold">Applied Today / Week / Month</span>
                  <p className="text-xl font-bold mt-1 text-indigo-600">
                    {summary.applications_today} / {summary.applications_this_week} / {summary.applications_this_month}
                  </p>
                  <span className="text-[11px] text-slate-400">Submission velocity</span>
                </div>
                <div className="p-4 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 shadow-sm">
                  <span className="text-xs text-slate-500 uppercase tracking-wider font-semibold">Top Targeted Role</span>
                  <p className="text-base font-bold mt-1 truncate text-slate-800 dark:text-slate-100">{summary.most_targeted_role}</p>
                  <span className="text-[11px] text-slate-400">Top Template: {summary.most_used_template}</span>
                </div>
              </div>
            )}

            {/* GitHub-Style 365-Day Streak Heatmap */}
            {streaks && (
              <ActivityHeatmap
                cells={streaks.cells}
                mode={streakMode}
                currentStreak={streaks.current_streak}
                longestStreak={streaks.longest_streak}
                totalActiveDays={streaks.total_active_days}
                onModeChange={setStreakMode}
              />
            )}

            {/* Searchable, Filterable Application History Table */}
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
              <div className="flex flex-wrap justify-between items-center gap-4 mb-4">
                <h2 className="text-lg font-semibold">Tracked Job Applications</h2>
                <div className="flex gap-3">
                  <input
                    type="text"
                    placeholder="Search company or role..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    className="px-3 py-1.5 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
                  />
                  <select
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                    className="px-3 py-1.5 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-medium"
                  >
                    <option value="ALL">All Statuses</option>
                    {APPLICATION_STATUSES.map((st) => (
                      <option key={st} value={st}>
                        {st}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                    <tr>
                      <th className="py-3 px-2">Company</th>
                      <th className="py-3 px-2">Position</th>
                      <th className="py-3 px-2">Application Date</th>
                      <th className="py-3 px-2">Template (v)</th>
                      <th className="py-3 px-2">Status</th>
                      <th className="py-3 px-2 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {filteredApplications.map((app) => (
                      <tr key={app.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/50">
                        <td className="py-3 px-2 font-semibold text-slate-900 dark:text-white">{app.company}</td>
                        <td className="py-3 px-2">{app.position}</td>
                        <td className="py-3 px-2 text-xs text-slate-500">{app.application_date}</td>
                        <td className="py-3 px-2 text-xs">
                          <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
                            {app.template_key} (v{app.resume_version})
                          </span>
                        </td>
                        <td className="py-3 px-2">
                          <select
                            value={app.status}
                            onChange={(e) => handleStatusChange(app.id, e.target.value)}
                            className="text-xs px-2.5 py-1 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-semibold text-blue-600 dark:text-blue-400"
                          >
                            {APPLICATION_STATUSES.map((st) => (
                              <option key={st} value={st}>
                                {st}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td className="py-3 px-2 text-right">
                          <div className="inline-flex gap-2">
                            {app.resume_id && (
                              <>
                                <button
                                  onClick={() => handleOpenSavedResume(app.resume_id)}
                                  className="text-xs px-2.5 py-1 rounded bg-blue-50 text-blue-700 hover:bg-blue-100 font-semibold"
                                >
                                  Open / Edit
                                </button>
                                <a
                                  href={api.getPdfDownloadUrl(app.resume_id)}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="text-xs px-2.5 py-1 rounded bg-emerald-50 text-emerald-700 hover:bg-emerald-100 font-semibold"
                                >
                                  PDF
                                </a>
                                <a
                                  href={api.getDocxDownloadUrl(app.resume_id)}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="text-xs px-2.5 py-1 rounded bg-slate-100 text-slate-700 hover:bg-slate-200 font-semibold"
                                >
                                  DOCX
                                </a>
                              </>
                            )}
                            <button
                              onClick={() => handleDeleteApplication(app.id)}
                              className="text-xs px-2 py-1 rounded text-rose-600 hover:bg-rose-50 font-medium"
                            >
                              ✕
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                    {filteredApplications.length === 0 && (
                      <tr>
                        <td colSpan={6} className="py-8 text-center text-slate-400">
                          No job applications match your search. Generate a tailored resume to begin tracking!
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* ================= TAB 2: RESUME BUILDER WIZARD ================= */}
        {activeTab === "builder" && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 max-w-7xl mx-auto">
            {/* Left Column: JD Input, Eligibility Rules, & Section Editor */}
            <div className="lg:col-span-5 space-y-6">
              <form
                onSubmit={handleGenerateResume}
                className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800 space-y-4 shadow-sm"
              >
                <div className="flex justify-between items-center">
                  <h2 className="text-lg font-bold">Step 1: Target Job Details</h2>
                  <span className="text-[11px] bg-blue-50 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300 px-2 py-0.5 rounded font-medium">
                    Ollama Powered
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold mb-1">Company Name *</label>
                    <input
                      type="text"
                      required
                      value={builderForm.company}
                      onChange={(e) => setBuilderForm({ ...builderForm, company: e.target.value })}
                      className="w-full px-3 py-2 text-sm rounded border border-slate-300 dark:border-slate-700 bg-transparent"
                      placeholder="e.g., Google / Razorpay"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold mb-1">Position / Role *</label>
                    <input
                      type="text"
                      required
                      value={builderForm.position}
                      onChange={(e) => setBuilderForm({ ...builderForm, position: e.target.value })}
                      className="w-full px-3 py-2 text-sm rounded border border-slate-300 dark:border-slate-700 bg-transparent"
                      placeholder="e.g., Python Backend Engineer"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold mb-1">Application Date *</label>
                    <input
                      type="date"
                      required
                      value={builderForm.application_date}
                      onChange={(e) => setBuilderForm({ ...builderForm, application_date: e.target.value })}
                      className="w-full px-3 py-2 text-sm rounded border border-slate-300 dark:border-slate-700 bg-transparent"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold mb-1">Ongoing Degree Rule (e.g. MCA 2027)</label>
                    <select
                      value={
                        builderForm.include_ongoing_education_override === null
                          ? "auto"
                          : builderForm.include_ongoing_education_override
                          ? "include"
                          : "exclude"
                      }
                      onChange={(e) => {
                        const val = e.target.value;
                        setBuilderForm({
                          ...builderForm,
                          include_ongoing_education_override: val === "auto" ? null : val === "include",
                        });
                      }}
                      className="w-full px-3 py-2 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
                    >
                      <option value="auto">Auto (Evaluate JD Batch Eligibility)</option>
                      <option value="include">Force Include Ongoing Degree</option>
                      <option value="exclude">Exclude Ongoing (Completed Only)</option>
                    </select>
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold mb-1">Job Description (JD) *</label>
                  <textarea
                    rows={6}
                    required
                    value={builderForm.job_description}
                    onChange={(e) => setBuilderForm({ ...builderForm, job_description: e.target.value })}
                    className="w-full px-3 py-2 text-xs rounded border border-slate-300 dark:border-slate-700 bg-transparent"
                    placeholder="Paste job description or requirements here..."
                  />
                </div>

                <button
                  type="submit"
                  disabled={isGenerating}
                  className="w-full py-2.5 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-semibold rounded-lg text-sm shadow transition"
                >
                  {isGenerating ? "Analyzing JD & Tailoring with Ollama..." : "Analyze JD & Generate Tailored Resume"}
                </button>
              </form>

              {/* JD Analysis & Education Eligibility Rationale */}
              {jdAnalysisResult && (
                <div className="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800 space-y-2 text-xs shadow-sm">
                  <h3 className="font-bold text-sm text-blue-600">ATS & Eligibility Analysis</h3>
                  <p>
                    <strong>Target Grad Batch:</strong>{" "}
                    {jdAnalysisResult.target_graduation_years?.length
                      ? jdAnalysisResult.target_graduation_years.join(", ")
                      : "Any / Not restricted"}
                  </p>
                  <p>
                    <strong>Matched ATS Keywords:</strong> {jdAnalysisResult.ats_keywords?.join(", ") || "None"}
                  </p>
                  {selectionRationale.education_rules && (
                    <p className="text-emerald-700 dark:text-emerald-400">
                      <strong>Education Decision:</strong> {selectionRationale.education_rules}
                    </p>
                  )}
                </div>
              )}

              {/* Live Content & AI-Assisted Editor */}
              {activeResumeDoc && (
                <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800 space-y-4 shadow-sm">
                  <div className="flex justify-between items-center">
                    <h3 className="font-bold text-sm">Tailored Content Editor</h3>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={handleUndoResumeEdit}
                        disabled={undoStack.length === 0}
                        className="px-2.5 py-1 text-xs rounded bg-slate-100 dark:bg-slate-800 disabled:opacity-40"
                      >
                        Undo ({undoStack.length})
                      </button>
                      <button
                        type="button"
                        onClick={handleSaveTailoredResume}
                        className="px-3 py-1 text-xs rounded bg-emerald-600 text-white font-semibold hover:bg-emerald-700"
                      >
                        Save Snapshot
                      </button>
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold mb-1">Tailored Professional Headline</label>
                    <input
                      type="text"
                      value={activeResumeDoc.header.headline || ""}
                      onChange={(e) =>
                        pushUndoAndModifyResume((doc) => ({
                          ...doc,
                          header: { ...doc.header, headline: e.target.value },
                        }))
                      }
                      placeholder="e.g. Associate Analyst | Risk & Fraud Analytics"
                      className="w-full p-2 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 font-medium"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold mb-1">Tailored Professional Summary</label>
                    <textarea
                      rows={3}
                      value={activeResumeDoc.summary}
                      onChange={(e) =>
                        pushUndoAndModifyResume((doc) => ({ ...doc, summary: e.target.value }))
                      }
                      className="w-full p-2 text-xs rounded border border-slate-300 dark:border-slate-700 bg-transparent"
                    />
                    <div className="flex gap-2 mt-2">
                      <input
                        type="text"
                        value={aiRevisePrompt}
                        onChange={(e) => setAiRevisePrompt(e.target.value)}
                        className="flex-1 px-2 py-1 text-xs rounded border border-slate-300 dark:border-slate-700 bg-transparent"
                      />
                      <button
                        type="button"
                        onClick={handleRequestAiSummaryPolish}
                        disabled={isRevisingAi}
                        className="px-3 py-1 bg-indigo-600 text-white text-xs rounded font-medium hover:bg-indigo-700"
                      >
                        {isRevisingAi ? "..." : "✨ AI Polish"}
                      </button>
                    </div>

                    {proposedSummary && (
                      <div className="mt-2 p-2.5 rounded bg-indigo-50 dark:bg-indigo-950/60 border border-indigo-200 text-xs space-y-2">
                        <p className="font-semibold text-indigo-900 dark:text-indigo-200">Proposed AI Revision:</p>
                        <p>{proposedSummary}</p>
                        <div className="flex gap-2">
                          <button
                            type="button"
                            onClick={() => {
                              pushUndoAndModifyResume((doc) => ({ ...doc, summary: proposedSummary }));
                              setProposedSummary(null);
                            }}
                            className="px-2.5 py-1 bg-emerald-600 text-white rounded font-medium"
                          >
                            Accept
                          </button>
                          <button
                            type="button"
                            onClick={() => setProposedSummary(null)}
                            className="px-2.5 py-1 bg-slate-300 dark:bg-slate-700 rounded font-medium"
                          >
                            Discard
                          </button>
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Curated Technical Skills */}
                  <div className="pt-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
                    <div className="flex justify-between items-center">
                      <label className="text-xs font-bold text-slate-800 dark:text-slate-200">
                        Curated ATS Skills ({Object.values(activeResumeDoc.skills || {}).flat().length} Selected)
                      </label>
                      <span className="text-[10px] text-slate-500 font-medium">Click × to exclude</span>
                    </div>

                    <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                      {Object.entries(activeResumeDoc.skills || {}).map(([category, skillList]) => (
                        <div key={category} className="text-xs">
                          <span className="font-semibold text-slate-500 text-[11px] block mb-1">{category}</span>
                          <div className="flex flex-wrap gap-1.5">
                            {skillList.map((skill) => (
                              <span
                                key={skill}
                                className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-blue-50 dark:bg-blue-900/30 text-blue-700 dark:text-blue-300 border border-blue-200 dark:border-blue-800 text-xs font-medium"
                              >
                                {skill}
                                <button
                                  type="button"
                                  onClick={() => handleRemoveTailoredSkill(category, skill)}
                                  className="text-blue-400 hover:text-blue-600 font-bold ml-0.5"
                                  title={`Exclude ${skill} from this tailored resume`}
                                >
                                  ×
                                </button>
                              </span>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>

                    {omittedMasterSkills.length > 0 && (
                      <div className="pt-1">
                        <select
                          value=""
                          onChange={(e) => {
                            if (e.target.value) handleAddTailoredSkillFromMaster(e.target.value);
                          }}
                          className="w-full text-xs px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-medium"
                        >
                          <option value="">+ Include Skill from Master Profile ({omittedMasterSkills.length} available)...</option>
                          {Object.entries(omittedSkillsByCategory).map(([category, skills]) => (
                            <optgroup key={category} label={category}>
                              {skills.map((s) => (
                                <option key={s.name} value={s.name}>
                                  {s.name}
                                </option>
                              ))}
                            </optgroup>
                          ))}
                        </select>
                      </div>
                    )}

                    {recommendedOmittedSkills.length > 0 && (
                      <div className="pt-2 border-t border-dashed border-slate-200 dark:border-slate-800">
                        <span className="text-[10px] font-bold text-amber-600 dark:text-amber-400 block mb-1">
                          ✨ Recommended for this Job:
                        </span>
                        <div className="flex flex-wrap gap-1">
                          {recommendedOmittedSkills.slice(0, 6).map((s) => (
                            <button
                              key={s.name}
                              type="button"
                              onClick={() => handleAddTailoredSkillFromMaster(s.name)}
                              className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded-full bg-amber-50 hover:bg-amber-100 dark:bg-amber-950/40 text-amber-700 dark:text-amber-300 border border-amber-300 dark:border-amber-700 font-medium cursor-pointer"
                              title={`Add ${s.name} (${s.category}) to tailored resume`}
                            >
                              + {s.name}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Selected Relevant Projects */}
                  <div className="pt-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
                    <div className="flex justify-between items-center">
                      <div>
                        <label className="text-xs font-bold text-slate-800 dark:text-slate-200 block">
                          Selected Projects ({activeResumeDoc.projects.length} Included)
                        </label>
                        <p className="text-[11px] text-slate-500">
                          Curated for {builderForm.company || "target JD"}. Only the most relevant projects are added.
                        </p>
                      </div>
                    </div>

                    <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
                      {activeResumeDoc.projects.map((proj, pIdx) => (
                        <div
                          key={pIdx}
                          className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/40 space-y-1.5 text-xs"
                        >
                          <div className="flex justify-between items-start gap-2">
                            <div>
                              <div className="flex items-center gap-1.5 flex-wrap">
                                <span className="font-bold text-slate-900 dark:text-white">{proj.name}</span>
                                {proj.repository_url && (
                                  <a
                                    href={proj.repository_url.startsWith("http") ? proj.repository_url : `https://${proj.repository_url}`}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="text-[10px] px-1.5 py-0.2 rounded bg-slate-100 hover:bg-slate-200 text-blue-700 dark:text-blue-400 border border-slate-300 dark:border-slate-700 underline"
                                  >
                                    GitHub ↗
                                  </a>
                                )}
                                {proj.project_url && (
                                  <a
                                    href={proj.project_url.startsWith("http") ? proj.project_url : `https://${proj.project_url}`}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="text-[10px] px-1.5 py-0.2 rounded bg-emerald-50 hover:bg-emerald-100 text-emerald-700 border border-emerald-300 underline"
                                  >
                                    Live Project ↗
                                  </a>
                                )}
                              </div>
                              {proj.technologies && proj.technologies.length > 0 && (
                                <div className="flex flex-wrap gap-1 mt-0.5">
                                  {proj.technologies.map((t, ti) => (
                                    <span
                                      key={ti}
                                      className="text-[10px] px-1.5 py-0.2 rounded bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300"
                                    >
                                      {t}
                                    </span>
                                  ))}
                                </div>
                              )}
                            </div>
                            <div className="flex items-center gap-1">
                              <button
                                type="button"
                                disabled={pIdx === 0}
                                onClick={() => handleMoveTailoredProject(pIdx, pIdx - 1)}
                                className="p-1 rounded text-slate-400 hover:text-slate-700 disabled:opacity-30"
                                title="Move Up"
                              >
                                ▲
                              </button>
                              <button
                                type="button"
                                disabled={pIdx === activeResumeDoc.projects.length - 1}
                                onClick={() => handleMoveTailoredProject(pIdx, pIdx + 1)}
                                className="p-1 rounded text-slate-400 hover:text-slate-700 disabled:opacity-30"
                                title="Move Down"
                              >
                                ▼
                              </button>
                              <button
                                type="button"
                                onClick={() => handleRemoveTailoredProject(pIdx)}
                                className="px-2 py-0.5 rounded text-[11px] bg-rose-50 text-rose-600 hover:bg-rose-100 font-semibold"
                                title="Exclude project from this tailored resume"
                              >
                                ✕ Exclude
                              </button>
                            </div>
                          </div>
                          {proj.bullets && proj.bullets.length > 0 && (
                            <ul className="list-disc list-inside text-[11px] text-slate-600 dark:text-slate-300 space-y-0.5 mt-1">
                              {proj.bullets.slice(0, 2).map((b, bi) => (
                                <li key={bi} className="truncate">
                                  {b}
                                </li>
                              ))}
                            </ul>
                          )}
                        </div>
                      ))}
                    </div>

                    {omittedMasterProjects.length > 0 && (
                      <div className="pt-1">
                        <select
                          value=""
                          onChange={(e) => {
                            if (e.target.value) handleIncludeProjectFromMaster(e.target.value);
                          }}
                          className="w-full text-xs px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-medium"
                        >
                          <option value="">+ Include Project from Master Profile ({omittedMasterProjects.length} available)...</option>
                          {omittedMasterProjects.map((p) => (
                            <option key={p.name} value={p.name}>
                              {p.name} ({p.technologies?.slice(0, 3).join(", ") || "Project"})
                            </option>
                          ))}
                        </select>
                      </div>
                    )}
                  </div>

                  {/* Tailored Experience & Bullet Editor */}
                  <div className="pt-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
                    <div className="flex justify-between items-center">
                      <div>
                        <label className="text-xs font-bold text-slate-800 dark:text-slate-200 block">
                          Experience Bullets ({(activeResumeDoc.experience || []).length} Roles)
                        </label>
                        <p className="text-[11px] text-slate-500">
                          Tailor bullet points, add unused master pointers, or apply AI-suggested upgrades.
                        </p>
                      </div>
                    </div>

                    <div className="space-y-3 max-h-96 overflow-y-auto pr-1">
                      {(activeResumeDoc.experience || []).map((exp, expIdx) => {
                        const expCompany = (exp?.company || "").toLowerCase().trim();
                        const masterExp = (profileData?.experiences || []).find(
                          (me) => (me?.company || "").toLowerCase().trim() === expCompany
                        );
                        const expBullets = exp?.bullets || [];
                        const omittedPointers = (masterExp?.bullets || []).filter(
                          (mb) => !expBullets.some((b) => String(b || "").trim().toLowerCase() === String(mb || "").trim().toLowerCase())
                        );

                        const aiSuggestions = (
                          Array.isArray(selectionRationale?.suggested_bullets)
                            ? selectionRationale.suggested_bullets
                            : []
                        )
                          .filter((s: any) => !s?.company || (s?.company || "").toLowerCase().trim() === expCompany)
                          .map((s: any) => (typeof s === "string" ? s : s?.bullet || ""));

                        return (
                          <div
                            key={expIdx}
                            className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/40 space-y-2 text-xs"
                          >
                            <div className="flex justify-between items-baseline">
                              <span className="font-bold text-slate-900 dark:text-white">
                                {exp?.job_title} at {exp?.company}
                              </span>
                              <span className="text-[10px] text-slate-500">{exp?.start_date} – {exp?.end_date}</span>
                            </div>

                            {/* Active Bullets */}
                            <div className="space-y-1.5">
                              {expBullets.map((bullet, bIdx) => (
                                <div key={bIdx} className="flex items-start gap-1.5">
                                  <span className="text-slate-400 font-bold mt-1">•</span>
                                  <textarea
                                    rows={2}
                                    value={typeof bullet === "string" ? bullet : JSON.stringify(bullet)}
                                    onChange={(e) => handleUpdateExperienceBullet(expIdx, bIdx, e.target.value)}
                                    className="flex-1 p-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 leading-relaxed"
                                  />
                                  <button
                                    type="button"
                                    onClick={() => handleRemoveExperienceBullet(expIdx, bIdx)}
                                    className="text-rose-500 hover:text-rose-700 font-bold p-1 cursor-pointer"
                                    title="Remove bullet from this tailored resume"
                                  >
                                    ✕
                                  </button>
                                </div>
                              ))}
                            </div>

                            {/* Master Pointers Available to Add */}
                            {omittedPointers.length > 0 && (
                              <div className="pt-2 border-t border-dashed border-slate-200 dark:border-slate-700/60">
                                <span className="text-[10px] font-semibold text-slate-500 block mb-1">
                                  Available Master Pointers ({omittedPointers.length}):
                                </span>
                                <div className="space-y-1">
                                  {omittedPointers.map((op, opIdx) => (
                                    <div
                                      key={opIdx}
                                      className="flex justify-between items-center gap-2 p-1.5 rounded bg-slate-100 dark:bg-slate-800 text-[11px] text-slate-600 dark:text-slate-300"
                                    >
                                      <span className="truncate flex-1">• {typeof op === "string" ? op : JSON.stringify(op)}</span>
                                      <button
                                        type="button"
                                        onClick={() => handleAddExperienceBullet(expIdx, typeof op === "string" ? op : JSON.stringify(op))}
                                        className="px-2 py-0.5 text-[10px] font-semibold rounded bg-blue-600 text-white hover:bg-blue-700 shrink-0 cursor-pointer"
                                      >
                                        + Add
                                      </button>
                                    </div>
                                  ))}
                                </div>
                              </div>
                            )}

                            {/* AI Suggested Bullet Upgrades */}
                            {aiSuggestions.length > 0 && (
                              <div className="pt-2 border-t border-dashed border-slate-200 dark:border-slate-700/60">
                                <span className="text-[10px] font-semibold text-indigo-600 dark:text-indigo-400 block mb-1">
                                  ✨ AI Suggested Upgrade for this Role:
                                </span>
                                <div className="space-y-1">
                                  {aiSuggestions.map((as: string, asIdx: number) => {
                                    if (!as || expBullets.includes(as)) return null;
                                    return (
                                      <div
                                        key={asIdx}
                                        className="flex justify-between items-center gap-2 p-1.5 rounded bg-indigo-50 dark:bg-indigo-950/40 border border-indigo-200 dark:border-indigo-800 text-[11px] text-indigo-900 dark:text-indigo-200"
                                      >
                                        <span className="flex-1 leading-snug">{typeof as === "string" ? as : JSON.stringify(as)}</span>
                                        <button
                                          type="button"
                                          onClick={() => handleAddExperienceBullet(expIdx, typeof as === "string" ? as : JSON.stringify(as))}
                                          className="px-2 py-0.5 text-[10px] font-semibold rounded bg-indigo-600 text-white hover:bg-indigo-700 shrink-0 cursor-pointer"
                                        >
                                          + Add to Resume
                                        </button>
                                      </div>
                                    );
                                  })}
                                </div>
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  {/* Tailored Certifications */}
                  <div className="pt-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
                    <div className="flex justify-between items-center">
                      <div>
                        <label className="text-xs font-bold text-slate-800 dark:text-slate-200 block">
                          Certifications ({activeResumeDoc.certifications?.length || 0} Included)
                        </label>
                        <p className="text-[11px] text-slate-500">
                          Tailor certifications for this job or add from Master Profile.
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={handleAddCustomCert}
                        className="px-2 py-0.5 text-[11px] bg-blue-50 text-blue-700 hover:bg-blue-100 rounded font-semibold border border-blue-200 dark:border-blue-800 dark:bg-blue-900/30 dark:text-blue-300"
                      >
                        + Add Custom
                      </button>
                    </div>

                    <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                      {(activeResumeDoc.certifications || []).map((cert, cIdx) => (
                        <div
                          key={cIdx}
                          className="p-2.5 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/40 space-y-1.5 text-xs"
                        >
                          <div className="flex justify-between items-center gap-2">
                            <input
                              type="text"
                              value={cert.name}
                              placeholder="Certification Name"
                              onChange={(e) => handleUpdateTailoredCert(cIdx, "name", e.target.value)}
                              className="font-bold text-slate-900 dark:text-white bg-transparent flex-1 border-b border-dashed border-slate-300 dark:border-slate-700 px-1 py-0.5 focus:border-blue-500 outline-none"
                            />
                            <button
                              type="button"
                              onClick={() => handleRemoveTailoredCert(cIdx)}
                              className="px-1.5 py-0.5 rounded text-[11px] bg-rose-50 text-rose-600 hover:bg-rose-100 font-semibold cursor-pointer"
                              title="Exclude certification from this tailored resume"
                            >
                              ✕ Exclude
                            </button>
                          </div>
                          <div className="grid grid-cols-2 gap-2 text-[11px]">
                            <div>
                              <span className="text-[10px] text-slate-400 block font-medium">Issuer</span>
                              <input
                                type="text"
                                value={cert.issuer}
                                placeholder="e.g. AWS, Microsoft"
                                onChange={(e) => handleUpdateTailoredCert(cIdx, "issuer", e.target.value)}
                                className="w-full bg-white dark:bg-slate-800 rounded px-2 py-1 border border-slate-200 dark:border-slate-700"
                              />
                            </div>
                            <div>
                              <span className="text-[10px] text-slate-400 block font-medium">Date / Year</span>
                              <input
                                type="text"
                                value={cert.date || ""}
                                placeholder="e.g. 2024"
                                onChange={(e) => handleUpdateTailoredCert(cIdx, "date", e.target.value)}
                                className="w-full bg-white dark:bg-slate-800 rounded px-2 py-1 border border-slate-200 dark:border-slate-700"
                              />
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>

                    {omittedMasterCerts.length > 0 && (
                      <div className="pt-1">
                        <select
                          value=""
                          onChange={(e) => {
                            if (e.target.value) handleAddTailoredCertFromMaster(e.target.value);
                          }}
                          className="w-full text-xs px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-medium"
                        >
                          <option value="">+ Include Certification from Master Profile ({omittedMasterCerts.length} available)...</option>
                          {omittedMasterCerts.map((c) => (
                            <option key={c.name} value={c.name}>
                              {c.name} ({c.issuer})
                            </option>
                          ))}
                        </select>
                      </div>
                    )}
                  </div>

                  {/* Selectivity Rationale Breakdown */}
                  {Object.keys(selectionRationale).length > 0 && (
                    <details className="pt-2 border-t border-slate-200 dark:border-slate-800 text-xs">
                      <summary className="font-semibold text-slate-600 dark:text-slate-400 cursor-pointer hover:text-blue-600">
                        View ATS Relevance & Selection Rationale ({Object.keys(selectionRationale).filter((k) => k !== "omitted_master_bullets" && k !== "suggested_bullets").length} rules)
                      </summary>
                      <div className="mt-2 space-y-1.5 p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-[11px]">
                        {Object.entries(selectionRationale)
                          .filter(([k]) => k !== "omitted_master_bullets" && k !== "suggested_bullets")
                          .map(([k, val]) => (
                            <div key={k} className="leading-snug">
                              <span className="font-bold text-slate-700 dark:text-slate-300">
                                {k.replace("project_", "Project: ").replace("education_rules", "Education: ").replace("skills_selectivity", "Skills: ")}
                              </span>
                              : <span className="text-slate-600 dark:text-slate-400">{typeof val === "string" ? val : JSON.stringify(val)}</span>
                            </div>
                        ))}
                      </div>
                    </details>
                  )}

                  <div className="pt-2 border-t border-slate-200 dark:border-slate-800 flex justify-between items-center">
                    <span className="text-[11px] text-slate-500">
                      Edits here only affect this tailored resume snapshot.
                    </span>
                    <button
                      type="button"
                      onClick={handleSyncSummaryToMasterProfile}
                      className="text-xs text-blue-600 hover:underline font-semibold"
                    >
                      Apply Summary to Master Profile →
                    </button>
                  </div>
                </div>
              )}
            </div>

            {/* Right Column: Instant Template Switcher & Live Document Preview */}
            <div className="lg:col-span-7 space-y-4">
              <div className="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800 shadow-sm">
                <div className="flex flex-wrap justify-between items-center gap-2 mb-3">
                  <div>
                    <h3 className="text-sm font-bold">Instant Template Switcher (Zero LLM Calls)</h3>
                    <p className="text-xs text-slate-500">
                      Select any template below to re-render the structured document immediately.
                    </p>
                  </div>
                  {activeResumeId && (
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={isExportingPdf}
                        onClick={handleExportPdf}
                        className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-xs font-semibold flex items-center gap-1.5 transition disabled:opacity-50 cursor-pointer shadow-sm"
                        title="Exports the exact current on-screen document to PDF"
                      >
                        {isExportingPdf ? (
                          <>
                            <span className="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin"></span>
                            Exporting PDF...
                          </>
                        ) : (
                          <>⬇ Download PDF</>
                        )}
                      </button>
                      <button
                        type="button"
                        disabled={isExportingDocx}
                        onClick={handleExportDocx}
                        className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-white rounded text-xs font-semibold flex items-center gap-1.5 transition disabled:opacity-50 cursor-pointer shadow-sm"
                        title="Exports the exact current on-screen document to DOCX"
                      >
                        {isExportingDocx ? (
                          <>
                            <span className="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin"></span>
                            Exporting DOCX...
                          </>
                        ) : (
                          <>⬇ Download DOCX</>
                        )}
                      </button>
                    </div>
                  )}
                </div>

                <div className="flex flex-wrap gap-2">
                  {templates.map((tpl) => (
                    <button
                      key={tpl.key}
                      type="button"
                      onClick={() => handleInstantTemplateSwitch(tpl.key)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
                        activeTemplateKey === tpl.key
                          ? "bg-blue-600 text-white border-blue-600 shadow"
                          : "bg-slate-50 dark:bg-slate-800 border-slate-200 dark:border-slate-700 hover:border-blue-400"
                      }`}
                    >
                      {tpl.name}
                    </button>
                  ))}
                </div>
              </div>

              {activeResumeDoc ? (
                <TemplateRenderer data={activeResumeDoc} templateKey={activeTemplateKey} />
              ) : (
                <div className="bg-white dark:bg-slate-900 rounded-xl border border-dashed border-slate-300 dark:border-slate-800 p-16 text-center text-slate-400">
                  Enter a target Job Description on the left and click <strong>Analyze JD & Generate Tailored Resume</strong> to preview across all 7 ATS-friendly templates.
                </div>
              )}
            </div>
          </div>
        )}

        {/* ================= TAB 3: COMPLETE MASTER PROFILE PAGE ================= */}
        {activeTab === "profile" && profileData && (
          <div className="max-w-5xl mx-auto space-y-6">
            {/* Header with Save & Resume Upload */}
            <div className="flex flex-wrap justify-between items-center gap-4 bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800 shadow-sm sticky top-0 z-10">
              <div>
                <h1 className="text-xl font-bold">Canonical Master Profile</h1>
                <p className="text-xs text-slate-500">
                  Profile Completeness: <strong>{profileData.completeness.score}%</strong>
                  {profileData.completeness.missing_fields.length > 0 &&
                    ` (Missing: ${profileData.completeness.missing_fields.join(", ")})`}
                </p>
              </div>
              <div className="flex gap-3">
                <label className="px-3 py-2 bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 rounded-lg text-xs font-semibold cursor-pointer border border-slate-200 dark:border-slate-700 flex items-center gap-1.5">
                  <span>📄</span> {isUploadingResume ? "Parsing with AI..." : "Upload Existing Resume (PDF/DOCX)"}
                  <input type="file" accept=".pdf,.docx" disabled={isUploadingResume} onChange={handleFileUpload} className="hidden" />
                </label>
                <button
                  onClick={handleSaveMasterProfile}
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-xs font-semibold shadow flex items-center gap-1.5"
                >
                  <span>💾</span> Save Master Profile
                </button>
              </div>
            </div>

            {/* Extracted Resume Confirmation Review Dialog */}
            {autofillPreview && (
              <div className="p-5 bg-blue-50 dark:bg-blue-950/60 border-2 border-blue-400 dark:border-blue-700 rounded-xl space-y-3 shadow-lg">
                <div className="flex justify-between items-center">
                  <div className="flex items-center gap-2">
                    <span className="text-lg">✨</span>
                    <span className="font-bold text-blue-950 dark:text-blue-100 text-sm">
                      Parsed Resume: {autofillPreview.filename}
                    </span>
                  </div>
                  <button onClick={() => setAutofillPreview(null)} className="text-slate-500 font-bold hover:text-slate-700">
                    ✕ Dismiss
                  </button>
                </div>

                <p className="text-xs text-slate-700 dark:text-slate-300">
                  Ollama has extracted structured candidate data from your uploaded document. Click the button below to populate all fields and commit immediately to your database.
                </p>

                {autofillPreview.data && (
                  <div className="space-y-2.5">
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-[11px] p-3 rounded-lg bg-white dark:bg-slate-900 border border-blue-200 dark:border-blue-900">
                      <div>
                        <span className="text-slate-400 block font-semibold">Name</span>
                        <span className="font-medium">{autofillPreview.data.profile?.full_name || "N/A"}</span>
                      </div>
                      <div>
                        <span className="text-slate-400 block font-semibold">Email</span>
                        <span className="font-medium">{autofillPreview.data.profile?.email || "N/A"}</span>
                      </div>
                      <div>
                        <span className="text-slate-400 block font-semibold">Education</span>
                        <span className="font-medium">
                          {autofillPreview.data.educations?.map((e: any) => e.degree).join(", ") || "None"}
                        </span>
                      </div>
                      <div>
                        <span className="text-slate-400 block font-semibold">Experience & Projects</span>
                        <span className="font-medium">
                          {autofillPreview.data.experiences?.length || 0} jobs, {autofillPreview.data.projects?.length || 0} projects
                          {autofillPreview.data.certifications && autofillPreview.data.certifications.length > 0 && `, ${autofillPreview.data.certifications.length} certs`}
                        </span>
                      </div>
                    </div>

                    {/* Extracted Embedded & Profile Links */}
                    <div className="p-3 rounded-lg bg-white dark:bg-slate-900 border border-blue-200 dark:border-blue-900 text-[11px] space-y-1.5">
                      <span className="text-slate-400 block font-semibold text-[10px] uppercase tracking-wider">
                        Extracted Embedded & Social Links
                      </span>
                      <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
                        <div className="flex items-center gap-1.5 truncate">
                          <span className="text-blue-500 font-bold">🌐 Portfolio:</span>
                          {autofillPreview.data.profile?.portfolio_url ? (
                            <a
                              href={autofillPreview.data.profile.portfolio_url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-blue-600 dark:text-blue-400 underline font-mono truncate"
                            >
                              {autofillPreview.data.profile.portfolio_url}
                            </a>
                          ) : (
                            <span className="text-slate-400 italic">None detected</span>
                          )}
                        </div>
                        <div className="flex items-center gap-1.5 truncate">
                          <span className="text-blue-500 font-bold">💼 LinkedIn:</span>
                          {autofillPreview.data.profile?.linkedin_url ? (
                            <a
                              href={autofillPreview.data.profile.linkedin_url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-blue-600 dark:text-blue-400 underline font-mono truncate"
                            >
                              {autofillPreview.data.profile.linkedin_url}
                            </a>
                          ) : (
                            <span className="text-slate-400 italic">None detected</span>
                          )}
                        </div>
                        <div className="flex items-center gap-1.5 truncate">
                          <span className="text-blue-500 font-bold">🐙 GitHub:</span>
                          {autofillPreview.data.profile?.github_url ? (
                            <a
                              href={autofillPreview.data.profile.github_url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-blue-600 dark:text-blue-400 underline font-mono truncate"
                            >
                              {autofillPreview.data.profile.github_url}
                            </a>
                          ) : (
                            <span className="text-slate-400 italic">None detected</span>
                          )}
                        </div>
                      </div>
                    </div>

                    {/* Extracted Skills Preview */}
                    <div className="p-3 rounded-lg bg-white dark:bg-slate-900 border border-blue-200 dark:border-blue-900 text-[11px] space-y-1.5">
                      <div className="flex justify-between items-center">
                        <span className="text-slate-400 block font-semibold text-[10px] uppercase tracking-wider">
                          Extracted Skills ({autofillPreview.data.skills?.length || 0})
                        </span>
                        <span className="text-[10px] text-emerald-600 dark:text-emerald-400 font-medium">
                          Auto-Categorized
                        </span>
                      </div>
                      {autofillPreview.data.skills && autofillPreview.data.skills.length > 0 ? (
                        <div className="flex flex-wrap gap-1.5 max-h-36 overflow-y-auto pr-1">
                          {autofillPreview.data.skills.map((s: any, idx: number) => (
                            <span
                              key={idx}
                              className="px-2 py-0.5 rounded-full text-[10px] font-medium bg-blue-50 dark:bg-blue-950/80 text-blue-700 dark:text-blue-300 border border-blue-200 dark:border-blue-800 flex items-center gap-1"
                            >
                              <span>{s.name}</span>
                              <span className="text-[9px] opacity-60">({s.category || "Technical"})</span>
                            </span>
                          ))}
                        </div>
                      ) : (
                        <p className="text-slate-400 italic text-[10px]">No skills detected in document.</p>
                      )}
                    </div>

                    {/* Extracted Certifications Preview */}
                    {autofillPreview.data.certifications && autofillPreview.data.certifications.length > 0 && (
                      <div className="p-3 rounded-lg bg-white dark:bg-slate-900 border border-blue-200 dark:border-blue-900 text-[11px] space-y-1.5">
                        <div className="flex justify-between items-center">
                          <span className="text-slate-400 block font-semibold text-[10px] uppercase tracking-wider">
                            Extracted Certifications ({autofillPreview.data.certifications.length})
                          </span>
                        </div>
                        <div className="flex flex-wrap gap-1.5 max-h-28 overflow-y-auto pr-1">
                          {autofillPreview.data.certifications.map((c: any, idx: number) => (
                            <span
                              key={idx}
                              className="px-2 py-0.5 rounded-full text-[10px] font-medium bg-emerald-50 dark:bg-emerald-950/80 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 flex items-center gap-1"
                            >
                              <span>📜</span>
                              <span>{c.name}</span>
                              {c.issuer && <span className="opacity-70">({c.issuer})</span>}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}

                <div className="flex gap-3 pt-1">
                  <button
                    onClick={handleApplyExtractedResumeToProfile}
                    className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-xs font-bold shadow flex items-center gap-1.5"
                  >
                    <span>✅</span> Apply & Save to Profile and Database
                  </button>
                  <button
                    onClick={() => setAutofillPreview(null)}
                    className="px-3 py-2 bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300 rounded-lg text-xs font-medium"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            )}

            {/* Section 1: Personal Info & Summary */}
            <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800 space-y-4 shadow-sm">
              <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <span>👤</span> Personal Information & Summary
              </h2>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {(
                  [
                    ["full_name", "Full Name *"],
                    ["headline", "Professional Headline *"],
                    ["email", "Email Address *"],
                    ["phone", "Phone Number"],
                    ["location", "Location (City, Country)"],
                    ["github_url", "GitHub URL"],
                    ["linkedin_url", "LinkedIn URL"],
                    ["portfolio_url", "Portfolio / Website URL"],
                  ] as const
                ).map(([field, label]) => (
                  <div key={field}>
                    <label className="block text-xs font-semibold mb-1 text-slate-600 dark:text-slate-400">{label}</label>
                    <input
                      type="text"
                      value={profileData.profile[field] || ""}
                      onChange={(e) =>
                        setProfileData({
                          ...profileData,
                          profile: { ...profileData.profile, [field]: e.target.value },
                        })
                      }
                      className="w-full px-3 py-1.5 text-sm rounded border border-slate-300 dark:border-slate-700 bg-transparent focus:border-blue-500"
                    />
                  </div>
                ))}
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1 text-slate-600 dark:text-slate-400">Master Professional Summary</label>
                <textarea
                  rows={3}
                  value={profileData.profile.summary || ""}
                  onChange={(e) =>
                    setProfileData({
                      ...profileData,
                      profile: { ...profileData.profile, summary: e.target.value },
                    })
                  }
                  className="w-full px-3 py-2 text-sm rounded border border-slate-300 dark:border-slate-700 bg-transparent focus:border-blue-500"
                  placeholder="Summary of qualifications, engineering background, and technical expertise..."
                />
                <div className="flex flex-wrap items-center justify-between gap-2 mt-2 pt-1">
                  <button
                    type="button"
                    disabled={isGeneratingSummary}
                    onClick={handleGenerateAiSummary}
                    className="inline-flex items-center gap-2 px-3 py-1.5 text-xs font-semibold rounded-lg bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white shadow-sm transition disabled:opacity-50 cursor-pointer"
                  >
                    {isGeneratingSummary ? (
                      <>
                        <span className="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin"></span>
                        Generating with AI...
                      </>
                    ) : (
                      <>
                        <span>✨</span>
                        Generate with AI ({settingsState.default_model})
                      </>
                    )}
                  </button>
                  <span className="text-[11px] text-slate-500 dark:text-slate-400">
                    Synthesizes profile skills, projects & experience using configured {settingsState.default_model.toLowerCase().includes("gemini") ? "Gemini" : "Ollama"} model
                  </span>
                </div>
              </div>
            </div>

            {/* Section 2: Projects (Fully Editable) */}
            <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800 space-y-4 shadow-sm">
              <div className="flex justify-between items-center">
                <div>
                  <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                    <span>🚀</span> Featured Projects ({profileData.projects.length})
                  </h2>
                  <p className="text-xs text-slate-500">Edit project titles, descriptions, technologies, links, and bullet points.</p>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    setProfileData({
                      ...profileData,
                      projects: [
                        ...profileData.projects,
                        {
                          name: "New Project",
                          description: "Project description and technical achievements.",
                          technologies: ["Python", "React"],
                          project_url: "",
                          repository_url: "",
                          bullets: ["Engineered core microservices architecture."],
                        },
                      ],
                    })
                  }
                  className="px-3 py-1.5 text-xs rounded-lg bg-blue-50 text-blue-700 dark:bg-blue-900/50 dark:text-blue-200 font-semibold hover:bg-blue-100"
                >
                  + Add Project
                </button>
              </div>

              <div className="space-y-4">
                {profileData.projects.map((proj, pIdx) => (
                  <div key={pIdx} className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/30 space-y-3">
                    <div className="flex justify-between items-center">
                      <span className="text-xs font-bold text-blue-600 dark:text-blue-400">Project #{pIdx + 1}</span>
                      <div className="flex gap-2">
                        {pIdx > 0 && (
                          <button
                            type="button"
                            onClick={() => {
                              const list = [...profileData.projects];
                              const temp = list[pIdx - 1];
                              list[pIdx - 1] = list[pIdx];
                              list[pIdx] = temp;
                              setProfileData({ ...profileData, projects: list });
                            }}
                            className="text-xs px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-700"
                            title="Move Up"
                          >
                            ↑
                          </button>
                        )}
                        {pIdx < profileData.projects.length - 1 && (
                          <button
                            type="button"
                            onClick={() => {
                              const list = [...profileData.projects];
                              const temp = list[pIdx + 1];
                              list[pIdx + 1] = list[pIdx];
                              list[pIdx] = temp;
                              setProfileData({ ...profileData, projects: list });
                            }}
                            className="text-xs px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-700"
                            title="Move Down"
                          >
                            ↓
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() =>
                            setProfileData({
                              ...profileData,
                              projects: profileData.projects.filter((_, i) => i !== pIdx),
                            })
                          }
                          className="text-xs text-rose-600 font-bold hover:underline"
                        >
                          Delete Project
                        </button>
                      </div>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-medium mb-1">Project Name</label>
                        <input
                          value={proj.name}
                          onChange={(e) => {
                            const list = [...profileData.projects];
                            list[pIdx].name = e.target.value;
                            setProfileData({ ...profileData, projects: list });
                          }}
                          className="w-full px-2.5 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium mb-1">Technologies (comma separated)</label>
                        <input
                          value={proj.technologies?.join(", ") || ""}
                          onChange={(e) => {
                            const list = [...profileData.projects];
                            list[pIdx].technologies = e.target.value.split(",").map((t) => t.trim()).filter(Boolean);
                            setProfileData({ ...profileData, projects: list });
                          }}
                          className="w-full px-2.5 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                          placeholder="e.g. Python, FastAPI, Docker"
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-medium mb-1">Repository URL (GitHub)</label>
                        <input
                          value={proj.repository_url || ""}
                          onChange={(e) => {
                            const list = [...profileData.projects];
                            list[pIdx].repository_url = e.target.value;
                            setProfileData({ ...profileData, projects: list });
                          }}
                          className="w-full px-2.5 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                          placeholder="https://github.com/..."
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium mb-1">Live Demo / Project URL</label>
                        <input
                          value={proj.project_url || ""}
                          onChange={(e) => {
                            const list = [...profileData.projects];
                            list[pIdx].project_url = e.target.value;
                            setProfileData({ ...profileData, projects: list });
                          }}
                          className="w-full px-2.5 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                          placeholder="https://..."
                        />
                      </div>
                    </div>

                    <div>
                      <label className="block text-xs font-medium mb-1">Short Description</label>
                      <input
                        value={proj.description}
                        onChange={(e) => {
                          const list = [...profileData.projects];
                          list[pIdx].description = e.target.value;
                          setProfileData({ ...profileData, projects: list });
                        }}
                        className="w-full px-2.5 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                      />
                    </div>

                    {/* Bullet Points Editor for Project */}
                    <div className="space-y-1.5 pt-1">
                      <div className="flex justify-between items-center">
                        <label className="block text-[11px] font-semibold text-slate-500">Key Features / Bullets</label>
                        <button
                          type="button"
                          onClick={() => {
                            const list = [...profileData.projects];
                            list[pIdx].bullets = [...(list[pIdx].bullets || []), "Implemented scalable feature."];
                            setProfileData({ ...profileData, projects: list });
                          }}
                          className="text-[11px] text-blue-600 hover:underline font-medium"
                        >
                          + Add Bullet
                        </button>
                      </div>
                      {(proj.bullets || []).map((bullet, bIdx) => (
                        <div key={bIdx} className="flex gap-2 items-center">
                          <input
                            value={bullet}
                            onChange={(e) => {
                              const list = [...profileData.projects];
                              list[pIdx].bullets[bIdx] = e.target.value;
                              setProfileData({ ...profileData, projects: list });
                            }}
                            className="flex-1 px-2.5 py-1 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                          />
                          <button
                            type="button"
                            onClick={() => {
                              const list = [...profileData.projects];
                              list[pIdx].bullets = list[pIdx].bullets.filter((_, i) => i !== bIdx);
                              setProfileData({ ...profileData, projects: list });
                            }}
                            className="text-xs text-rose-500 hover:text-rose-700 font-bold px-1"
                          >
                            ✕
                          </button>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}

                {profileData.projects.length === 0 && (
                  <p className="text-xs text-slate-400 text-center py-4">No projects added yet. Click "+ Add Project" or import from GitHub below.</p>
                )}
              </div>
            </div>

            {/* Section 3: Professional Experience (Fully Editable) */}
            <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800 space-y-4 shadow-sm">
              <div className="flex justify-between items-center">
                <div>
                  <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                    <span>💼</span> Professional Experience ({profileData.experiences.length})
                  </h2>
                  <p className="text-xs text-slate-500">Add past roles, internships, achievements, and responsibilities.</p>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    setProfileData({
                      ...profileData,
                      experiences: [
                        ...profileData.experiences,
                        {
                          company: "Company Name",
                          job_title: "Software Engineer",
                          location: "Bengaluru, India",
                          start_date: "2023",
                          end_date: "Present",
                          bullets: ["Architected microservices with Python and FastAPI."],
                          technologies: ["Python", "FastAPI", "SQL"],
                        },
                      ],
                    })
                  }
                  className="px-3 py-1.5 text-xs rounded-lg bg-blue-50 text-blue-700 dark:bg-blue-900/50 dark:text-blue-200 font-semibold hover:bg-blue-100"
                >
                  + Add Experience
                </button>
              </div>

              <div className="space-y-4">
                {profileData.experiences.map((exp, eIdx) => (
                  <div key={eIdx} className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/30 space-y-3">
                    <div className="flex justify-between items-center">
                      <span className="text-xs font-bold text-blue-600 dark:text-blue-400">Experience #{eIdx + 1}</span>
                      <div className="flex gap-2">
                        {eIdx > 0 && (
                          <button
                            type="button"
                            onClick={() => {
                              const list = [...profileData.experiences];
                              const temp = list[eIdx - 1];
                              list[eIdx - 1] = list[eIdx];
                              list[eIdx] = temp;
                              setProfileData({ ...profileData, experiences: list });
                            }}
                            className="text-xs px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-700"
                            title="Move Up"
                          >
                            ↑
                          </button>
                        )}
                        {eIdx < profileData.experiences.length - 1 && (
                          <button
                            type="button"
                            onClick={() => {
                              const list = [...profileData.experiences];
                              const temp = list[eIdx + 1];
                              list[eIdx + 1] = list[eIdx];
                              list[eIdx] = temp;
                              setProfileData({ ...profileData, experiences: list });
                            }}
                            className="text-xs px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-700"
                            title="Move Down"
                          >
                            ↓
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() =>
                            setProfileData({
                              ...profileData,
                              experiences: profileData.experiences.filter((_, i) => i !== eIdx),
                            })
                          }
                          className="text-xs text-rose-600 font-bold hover:underline"
                        >
                          Delete Experience
                        </button>
                      </div>
                    </div>

                    <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                      <div>
                        <label className="block text-xs font-medium mb-1">Company</label>
                        <input
                          value={exp.company}
                          onChange={(e) => {
                            const list = [...profileData.experiences];
                            list[eIdx].company = e.target.value;
                            setProfileData({ ...profileData, experiences: list });
                          }}
                          className="w-full px-2.5 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium mb-1">Job Title</label>
                        <input
                          value={exp.job_title}
                          onChange={(e) => {
                            const list = [...profileData.experiences];
                            list[eIdx].job_title = e.target.value;
                            setProfileData({ ...profileData, experiences: list });
                          }}
                          className="w-full px-2.5 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium mb-1">Start Date</label>
                        <input
                          value={exp.start_date}
                          onChange={(e) => {
                            const list = [...profileData.experiences];
                            list[eIdx].start_date = e.target.value;
                            setProfileData({ ...profileData, experiences: list });
                          }}
                          className="w-full px-2.5 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                          placeholder="e.g. Jan 2023"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium mb-1">End Date</label>
                        <input
                          value={exp.end_date}
                          onChange={(e) => {
                            const list = [...profileData.experiences];
                            list[eIdx].end_date = e.target.value;
                            setProfileData({ ...profileData, experiences: list });
                          }}
                          className="w-full px-2.5 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                          placeholder="e.g. Present"
                        />
                      </div>
                    </div>

                    <div className="space-y-1.5 pt-1">
                      <div className="flex justify-between items-center">
                        <label className="block text-[11px] font-semibold text-slate-500">Responsibilities / Accomplishments</label>
                        <button
                          type="button"
                          onClick={() => {
                            const list = [...profileData.experiences];
                            list[eIdx].bullets = [...(list[eIdx].bullets || []), "Spearheaded technical development."];
                            setProfileData({ ...profileData, experiences: list });
                          }}
                          className="text-[11px] text-blue-600 hover:underline font-medium"
                        >
                          + Add Bullet
                        </button>
                      </div>
                      {(exp.bullets || []).map((bullet, bIdx) => (
                        <div key={bIdx} className="flex gap-2 items-center">
                          <input
                            value={bullet}
                            onChange={(e) => {
                              const list = [...profileData.experiences];
                              list[eIdx].bullets[bIdx] = e.target.value;
                              setProfileData({ ...profileData, experiences: list });
                            }}
                            className="flex-1 px-2.5 py-1 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                          />
                          <button
                            type="button"
                            onClick={() => {
                              const list = [...profileData.experiences];
                              list[eIdx].bullets = list[eIdx].bullets.filter((_, i) => i !== bIdx);
                              setProfileData({ ...profileData, experiences: list });
                            }}
                            className="text-xs text-rose-500 hover:text-rose-700 font-bold px-1"
                          >
                            ✕
                          </button>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}

                {profileData.experiences.length === 0 && (
                  <p className="text-xs text-slate-400 text-center py-4">No experience entries added yet. Click "+ Add Experience" above.</p>
                )}
              </div>
            </div>

            {/* Section 4: Education (Supports Completed + Ongoing e.g. MCA 2027) */}
            <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800 space-y-4 shadow-sm">
              <div className="flex justify-between items-center">
                <div>
                  <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                    <span>🎓</span> Education (Completed & Ongoing Degrees)
                  </h2>
                  <p className="text-xs text-slate-500">Supports ongoing degrees (e.g., MCA expected in 2027) alongside completed degrees (e.g. BCA).</p>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    setProfileData({
                      ...profileData,
                      educations: [
                        ...profileData.educations,
                        {
                          institution: "",
                          degree: "",
                          specialization: "",
                          start_date: "",
                          end_date: "",
                          expected_graduation_year: 2027,
                          status: "Ongoing",
                          grade: "",
                        },
                      ],
                    })
                  }
                  className="px-3 py-1.5 text-xs rounded-lg bg-blue-50 text-blue-700 dark:bg-blue-900/50 dark:text-blue-200 font-semibold hover:bg-blue-100"
                >
                  + Add Degree
                </button>
              </div>

              <div className="space-y-3">
                {profileData.educations.map((edu, idx) => (
                  <div key={idx} className="grid grid-cols-2 md:grid-cols-6 gap-2 p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/30 items-center">
                    <div>
                      <label className="block text-[10px] text-slate-400 mb-0.5">Degree</label>
                      <input
                        placeholder="e.g. BCA / MCA"
                        value={edu.degree}
                        onChange={(e) => {
                          const list = [...profileData.educations];
                          list[idx].degree = e.target.value;
                          setProfileData({ ...profileData, educations: list });
                        }}
                        className="w-full px-2 py-1 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-semibold"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] text-slate-400 mb-0.5">Institution</label>
                      <input
                        placeholder="University"
                        value={edu.institution}
                        onChange={(e) => {
                          const list = [...profileData.educations];
                          list[idx].institution = e.target.value;
                          setProfileData({ ...profileData, educations: list });
                        }}
                        className="w-full px-2 py-1 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] text-slate-400 mb-0.5">Status</label>
                      <select
                        value={edu.status}
                        onChange={(e) => {
                          const list = [...profileData.educations];
                          list[idx].status = e.target.value;
                          setProfileData({ ...profileData, educations: list });
                        }}
                        className="w-full px-2 py-1 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
                      >
                        <option value="Completed">Completed</option>
                        <option value="Ongoing">Ongoing</option>
                      </select>
                    </div>
                    <div>
                      <label className="block text-[10px] text-slate-400 mb-0.5">Expected Grad Year</label>
                      <input
                        type="number"
                        placeholder="e.g. 2027"
                        value={edu.expected_graduation_year || ""}
                        onChange={(e) => {
                          const list = [...profileData.educations];
                          list[idx].expected_graduation_year = e.target.value ? Number(e.target.value) : null;
                          setProfileData({ ...profileData, educations: list });
                        }}
                        className="w-full px-2 py-1 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] text-slate-400 mb-0.5">CGPA / Grade</label>
                      <input
                        placeholder="8.9 CGPA"
                        value={edu.grade}
                        onChange={(e) => {
                          const list = [...profileData.educations];
                          list[idx].grade = e.target.value;
                          setProfileData({ ...profileData, educations: list });
                        }}
                        className="w-full px-2 py-1 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                      />
                    </div>
                    <div className="text-right">
                      <button
                        type="button"
                        onClick={() =>
                          setProfileData({
                            ...profileData,
                            educations: profileData.educations.filter((_, i) => i !== idx),
                          })
                        }
                        className="text-xs text-rose-600 font-bold hover:underline"
                      >
                        Remove
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Section 5: Technical Skills (Categorized & Editable) */}
            <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800 space-y-4 shadow-sm">
              <div className="flex justify-between items-center">
                <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                  <span>⚡</span> Technical Skills ({profileData.skills.length})
                </h2>
              </div>

              {/* Add Skill Bar */}
              <div className="flex gap-2">
                <select
                  value={newSkillCategory}
                  onChange={(e) => setNewSkillCategory(e.target.value)}
                  className="px-3 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-medium"
                >
                  {SKILL_CATEGORIES.map((cat) => (
                    <option key={cat} value={cat}>
                      {cat}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  placeholder="Skill name (e.g. Python, Docker, Redis)..."
                  value={newSkillName}
                  onChange={(e) => setNewSkillName(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      handleAddSkill();
                    }
                  }}
                  className="flex-1 px-3 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-transparent"
                />
                <button
                  type="button"
                  onClick={handleAddSkill}
                  className="px-4 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded text-xs font-semibold"
                >
                  + Add Skill
                </button>
              </div>

              {/* Categorized Badges */}
              <div className="space-y-3 pt-2">
                {SKILL_CATEGORIES.map((cat) => {
                  const catSkills = profileData.skills.filter((s) => s.category.toLowerCase() === cat.toLowerCase());
                  if (catSkills.length === 0) return null;
                  return (
                    <div key={cat} className="space-y-1">
                      <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider">{cat}</span>
                      <div className="flex flex-wrap gap-2">
                        {catSkills.map((s) => (
                          <span
                            key={s.name}
                            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                          >
                            <span>{s.name}</span>
                            <button
                              type="button"
                              onClick={() => handleRemoveSkill(s.name)}
                              className="text-slate-400 hover:text-rose-500 text-xs"
                            >
                              ✕
                            </button>
                          </span>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Section 6: Certifications & Licenses (Fully Editable) */}
            <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800 space-y-4 shadow-sm">
              <div className="flex justify-between items-center">
                <div>
                  <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                    <span>📜</span> Certifications & Licenses ({profileData.certifications?.length || 0})
                  </h2>
                  <p className="text-xs text-slate-500">
                    Add verified credentials (AWS, GCP, CKA, Coursera, etc.) to showcase qualified domain expertise on your resume.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={handleAddMasterCertification}
                  className="px-3 py-1.5 text-xs rounded-lg bg-blue-50 text-blue-700 dark:bg-blue-900/50 dark:text-blue-200 font-semibold hover:bg-blue-100 flex items-center gap-1 cursor-pointer"
                >
                  <span>+</span> Add Certification
                </button>
              </div>

              {(!profileData.certifications || profileData.certifications.length === 0) ? (
                <div className="p-6 rounded-lg border border-dashed border-slate-300 dark:border-slate-700 text-center space-y-2 bg-slate-50/50 dark:bg-slate-800/20">
                  <span className="text-2xl block">📜</span>
                  <p className="text-xs text-slate-500 font-medium">No certifications added to your Master Profile yet.</p>
                  <button
                    type="button"
                    onClick={handleAddMasterCertification}
                    className="text-xs text-blue-600 dark:text-blue-400 font-semibold hover:underline cursor-pointer"
                  >
                    + Add your first certification
                  </button>
                </div>
              ) : (
                <div className="space-y-3">
                  {profileData.certifications.map((cert, cIdx) => (
                    <div
                      key={cIdx}
                      className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/30 space-y-3"
                    >
                      <div className="flex justify-between items-center">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-bold text-blue-600 dark:text-blue-400">
                            Certification #{cIdx + 1}
                          </span>
                          {cert.name && (
                            <span className="text-xs font-semibold text-slate-800 dark:text-slate-200 truncate max-w-xs">
                              — {cert.name}
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-1.5">
                          {cIdx > 0 && (
                            <button
                              type="button"
                              onClick={() => handleMoveMasterCertification(cIdx, cIdx - 1)}
                              className="text-xs px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-700 hover:bg-slate-300 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200"
                              title="Move Up"
                            >
                              ↑
                            </button>
                          )}
                          {cIdx < (profileData.certifications?.length || 0) - 1 && (
                            <button
                              type="button"
                              onClick={() => handleMoveMasterCertification(cIdx, cIdx + 1)}
                              className="text-xs px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-700 hover:bg-slate-300 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200"
                              title="Move Down"
                            >
                              ↓
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => handleRemoveMasterCertification(cIdx)}
                            className="text-xs px-2 py-0.5 text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 rounded font-semibold cursor-pointer"
                          >
                            Remove
                          </button>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
                        <div className="md:col-span-4">
                          <label className="block text-[10px] text-slate-400 mb-0.5 font-medium">Certification Name *</label>
                          <input
                            type="text"
                            placeholder="e.g. AWS Certified Solutions Architect"
                            value={cert.name || ""}
                            onChange={(e) => handleUpdateMasterCertification(cIdx, "name", e.target.value)}
                            className="w-full px-2.5 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-semibold focus:border-blue-500 outline-none"
                          />
                        </div>
                        <div className="md:col-span-3">
                          <label className="block text-[10px] text-slate-400 mb-0.5 font-medium">Issuing Body / Provider</label>
                          <input
                            type="text"
                            placeholder="e.g. Amazon Web Services, Microsoft"
                            value={cert.issuer || ""}
                            onChange={(e) => handleUpdateMasterCertification(cIdx, "issuer", e.target.value)}
                            className="w-full px-2.5 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 focus:border-blue-500 outline-none"
                          />
                        </div>
                        <div className="md:col-span-2">
                          <label className="block text-[10px] text-slate-400 mb-0.5 font-medium">Issue Date / Year</label>
                          <input
                            type="text"
                            placeholder="e.g. 2024 or Oct 2023"
                            value={cert.date || ""}
                            onChange={(e) => handleUpdateMasterCertification(cIdx, "date", e.target.value)}
                            className="w-full px-2.5 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 focus:border-blue-500 outline-none"
                          />
                        </div>
                        <div className="md:col-span-3">
                          <label className="block text-[10px] text-slate-400 mb-0.5 font-medium">Credential Link / Verification URL</label>
                          <div className="flex items-center gap-1">
                            <input
                              type="text"
                              placeholder="https://credly.com/..."
                              value={cert.credential_url || ""}
                              onChange={(e) => handleUpdateMasterCertification(cIdx, "credential_url", e.target.value)}
                              className="w-full px-2.5 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 focus:border-blue-500 outline-none"
                            />
                            {cert.credential_url && (
                              <a
                                href={cert.credential_url.startsWith("http") ? cert.credential_url : `https://${cert.credential_url}`}
                                target="_blank"
                                rel="noreferrer"
                                className="p-1.5 text-blue-600 hover:text-blue-700 text-xs rounded hover:bg-slate-100 dark:hover:bg-slate-800"
                                title="Open verification link"
                              >
                                ↗
                              </a>
                            )}
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Section 7: GitHub Repository Importer */}
            <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800 space-y-4 shadow-sm">
              <div className="flex justify-between items-center">
                <div>
                  <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                    <span>🐙</span> GitHub Project Importer
                  </h2>
                  <p className="text-xs text-slate-500">Fetch all public repositories and 1-click import them as profile projects.</p>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <div>
                  <label className="block text-[11px] text-slate-500 mb-1">GitHub Username *</label>
                  <input
                    type="text"
                    placeholder="e.g. rohit or username..."
                    value={githubUsername}
                    onChange={(e) => setGithubUsername(e.target.value)}
                    className="w-full px-3 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-transparent"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-500 mb-1">Personal Token (Optional - higher rate limits)</label>
                  <input
                    type="password"
                    placeholder="ghp_••••••••••••••••••••"
                    value={githubToken}
                    onChange={(e) => setGithubToken(e.target.value)}
                    className="w-full px-3 py-1.5 text-xs rounded border border-slate-300 dark:border-slate-700 bg-transparent"
                  />
                </div>
                <div className="flex items-end gap-3">
                  <label className="inline-flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-400 pb-2">
                    <input
                      type="checkbox"
                      checked={includeForks}
                      onChange={(e) => setIncludeForks(e.target.checked)}
                      className="rounded text-blue-600"
                    />
                    Include Forks
                  </label>
                  <button
                    type="button"
                    onClick={handleFetchGithub}
                    disabled={loadingGithub}
                    className="flex-1 py-2 bg-slate-800 dark:bg-slate-700 text-white rounded text-xs font-semibold hover:bg-slate-700 transition"
                  >
                    {loadingGithub ? "Fetching all repos..." : "Fetch All Repositories"}
                  </button>
                </div>
              </div>

              {githubRepos.length > 0 && (
                <div className="space-y-3 pt-2">
                  <div className="flex justify-between items-center">
                    <input
                      type="text"
                      placeholder="Filter fetched repos..."
                      value={githubRepoSearch}
                      onChange={(e) => setGithubRepoSearch(e.target.value)}
                      className="px-3 py-1 text-xs rounded border border-slate-300 dark:border-slate-700 bg-transparent w-64"
                    />
                    <button
                      type="button"
                      onClick={handleImportAllFilteredRepos}
                      className="px-3 py-1 bg-blue-50 text-blue-700 dark:bg-blue-900/50 dark:text-blue-200 rounded text-xs font-semibold hover:bg-blue-100"
                    >
                      + Import All ({filteredGithubRepos.length})
                    </button>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 max-h-72 overflow-y-auto pr-1">
                    {filteredGithubRepos.map((repo) => (
                      <div
                        key={repo.repository_id}
                        className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/30 flex justify-between items-start gap-3"
                      >
                        <div className="space-y-1 flex-1">
                          <p className="font-semibold text-xs text-slate-900 dark:text-white flex items-center gap-1.5">
                            <span>{repo.name}</span>
                            {repo.is_fork && <span className="text-[9px] bg-slate-200 dark:bg-slate-700 px-1 rounded">Fork</span>}
                          </p>
                          <p className="text-[11px] text-slate-500 line-clamp-2">{repo.description}</p>
                          <div className="flex gap-2 text-[10px] text-slate-400">
                            <span className="text-blue-600 font-medium">{repo.language}</span>
                            <span>★ {repo.stars}</span>
                            <span>🍴 {repo.forks}</span>
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleImportRepoToProfile(repo)}
                          className="px-2.5 py-1 bg-blue-600 hover:bg-blue-700 text-white rounded text-[11px] font-semibold whitespace-nowrap shadow-sm"
                        >
                          + Import
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* ================= TAB 4: SETTINGS & OLLAMA CONFIGURATION ================= */}
        {activeTab === "settings" && (
          <div className="max-w-3xl mx-auto space-y-6">
            <div className="bg-white dark:bg-slate-900 p-6 rounded-xl border border-slate-200 dark:border-slate-800 space-y-4 shadow-sm">
              <h2 className="text-lg font-bold">Local Ollama & Google Gemini Inference Configuration</h2>
              <div className="flex gap-3 items-end">
                <div className="flex-1">
                  <label className="block text-xs font-semibold mb-1">Ollama Server Endpoint</label>
                  <input
                    type="text"
                    value={settingsState.ollama_base_url}
                    onChange={(e) => setSettingsState({ ...settingsState, ollama_base_url: e.target.value })}
                    className="w-full px-3 py-2 text-sm rounded border border-slate-300 dark:border-slate-700 bg-transparent"
                  />
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      const res = await api.listOllamaModels(settingsState.ollama_base_url);
                      if (res.models.length > 0) setInstalledModels(res.models);
                      setOllamaStatus(`Connected (${res.models.length} models available)`);
                      notify("Connected to local Ollama instance!");
                    } catch (err: any) {
                      setOllamaStatus("Offline - Fallback mode active");
                      notify("Could not reach Ollama server", "error");
                    }
                  }}
                  className="px-4 py-2 bg-blue-600 text-white rounded text-xs font-semibold hover:bg-blue-700"
                >
                  Test & Fetch Models
                </button>
              </div>
              <p className="text-xs text-slate-500">Status: <strong>{ollamaStatus}</strong></p>

              <div className="grid grid-cols-2 gap-4 pt-2">
                <div>
                  <label className="block text-xs font-semibold mb-1">Default / Tailoring Model</label>
                  <select
                    value={settingsState.default_model}
                    onChange={(e) => {
                      const val = e.target.value;
                      const isGem = val.toLowerCase().includes("gemini");
                      setSettingsState({
                        ...settingsState,
                        default_model: val,
                        llm_provider: isGem ? "gemini" : "ollama",
                        gemini_model: isGem ? val : settingsState.gemini_model,
                      });
                    }}
                    className="w-full px-3 py-2 text-sm rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
                  >
                    <optgroup label="Local Ollama Models">
                      {installedModels
                        .filter((m) => !m.toLowerCase().includes("gemini"))
                        .map((m) => (
                          <option key={m} value={m}>
                            {m}
                          </option>
                        ))}
                    </optgroup>
                    <optgroup label="Google Gemini Cloud Models">
                      <option value="gemini-1.5-flash">Gemini 1.5 Flash (Google Cloud - Fast & Recommended)</option>
                      <option value="gemini-1.5-pro">Gemini 1.5 Pro (Google Cloud - Deep Reasoning)</option>
                      <option value="gemini-2.0-flash">Gemini 2.0 Flash (Google Cloud - Next-Gen)</option>
                      <option value="gemini">Gemini</option>
                    </optgroup>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">LLM Temperature</label>
                  <input
                    type="number"
                    step="0.05"
                    min="0"
                    max="1"
                    value={settingsState.temperature}
                    onChange={(e) => setSettingsState({ ...settingsState, temperature: parseFloat(e.target.value) })}
                    className="w-full px-3 py-2 text-sm rounded border border-slate-300 dark:border-slate-700 bg-transparent"
                  />
                </div>

                {settingsState.default_model.toLowerCase().includes("gemini") && (
                  <div className="col-span-2 p-4 bg-indigo-50/70 dark:bg-indigo-950/40 border border-indigo-200 dark:border-indigo-900 rounded-lg space-y-3">
                    <div>
                      <label className="block text-xs font-semibold mb-1 text-indigo-950 dark:text-indigo-200">
                        Gemini API Key (Google AI Studio) *
                      </label>
                      <input
                        type="password"
                        placeholder="Paste your Gemini API key (e.g. AIzaSy...)"
                        value={settingsState.gemini_api_key || ""}
                        onChange={(e) => setSettingsState({ ...settingsState, gemini_api_key: e.target.value })}
                        className="w-full px-3 py-2 text-sm rounded border border-indigo-300 dark:border-indigo-800 bg-white dark:bg-slate-900 font-mono"
                      />
                    </div>
                    <div className="flex items-center gap-3">
                      <button
                        type="button"
                        disabled={isTestingGemini}
                        onClick={async () => {
                          if (!settingsState.gemini_api_key?.trim()) {
                            notify("Please enter a Gemini API Key first", "error");
                            return;
                          }
                          setIsTestingGemini(true);
                          setGeminiStatus("Checking connection...");
                          try {
                            const res = await api.testGeminiConnection({
                              api_key: settingsState.gemini_api_key,
                              model: settingsState.default_model,
                            });
                            if (res.status === "connected") {
                              setGeminiStatus("Online - Valid API Key");
                              notify("Connected to Google Gemini API!");
                            } else {
                              setGeminiStatus(`Failed: ${res.message || "Invalid key"}`);
                              notify(res.message || "Could not connect to Gemini", "error");
                            }
                          } catch (err: any) {
                            setGeminiStatus(`Failed: ${err.message || "Connection error"}`);
                            notify(err.message || "Connection failed", "error");
                          } finally {
                            setIsTestingGemini(false);
                          }
                        }}
                        className="px-4 py-2 bg-indigo-600 text-white rounded text-xs font-semibold hover:bg-indigo-700 disabled:opacity-50 transition"
                      >
                        {isTestingGemini ? "Checking..." : "Check Gemini Status"}
                      </button>
                      <span className="text-xs text-slate-600 dark:text-slate-400">
                        Status:{" "}
                        <strong
                          className={
                            geminiStatus.includes("Online")
                              ? "text-emerald-600 dark:text-emerald-400 font-bold"
                              : geminiStatus.includes("Failed")
                              ? "text-rose-600 dark:text-rose-400 font-bold"
                              : "text-slate-700 dark:text-slate-300"
                          }
                        >
                          {geminiStatus}
                        </strong>
                      </span>
                    </div>
                  </div>
                )}
              </div>
            </div>

            <div className="bg-white dark:bg-slate-900 p-6 rounded-xl border border-slate-200 dark:border-slate-800 space-y-4 shadow-sm">
              <h2 className="text-lg font-bold">Database Engine & Backups</h2>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold mb-1">Active Engine</label>
                  <select
                    value={settingsState.database_type}
                    onChange={(e) => setSettingsState({ ...settingsState, database_type: e.target.value })}
                    className="w-full px-3 py-2 text-sm rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
                  >
                    <option value="sqlite">SQLite (Local File Default)</option>
                    <option value="mysql">MySQL Server</option>
                  </select>
                </div>
                {settingsState.database_type === "mysql" && (
                  <div>
                    <label className="block text-xs font-semibold mb-1">MySQL Connection URL</label>
                    <input
                      type="text"
                      value={settingsState.mysql_url}
                      onChange={(e) => setSettingsState({ ...settingsState, mysql_url: e.target.value })}
                      className="w-full px-3 py-2 text-sm rounded border border-slate-300 dark:border-slate-700 bg-transparent"
                    />
                  </div>
                )}
              </div>

              <div className="flex gap-3 pt-2">
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      const res = await api.testDbConnection({
                        database_type: settingsState.database_type,
                        mysql_url: settingsState.mysql_url,
                      });
                      setDbTestMessage(res.message);
                      notify(res.message);
                    } catch (err: any) {
                      setDbTestMessage(err.message);
                      notify(err.message, "error");
                    }
                  }}
                  className="px-3 py-2 bg-slate-100 dark:bg-slate-800 rounded text-xs font-semibold border border-slate-200 dark:border-slate-700"
                >
                  Test Connection
                </button>
                <a
                  href={api.getBackupDownloadUrl()}
                  target="_blank"
                  rel="noreferrer"
                  className="px-3 py-2 bg-indigo-50 dark:bg-indigo-900/40 text-indigo-700 dark:text-indigo-300 rounded text-xs font-semibold border border-indigo-200 dark:border-indigo-800"
                >
                  Download Backup (JSON)
                </a>
              </div>
              {dbTestMessage && <p className="text-xs text-slate-500">{dbTestMessage}</p>}

              <div className="pt-2">
                <button
                  type="button"
                  onClick={async () => {
                    await api.updateSettings(settingsState);
                    notify("Settings saved to system configuration.");
                  }}
                  className="px-4 py-2 bg-emerald-600 text-white rounded text-xs font-semibold hover:bg-emerald-700"
                >
                  Save Configuration
                </button>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
};

interface ErrorBoundaryProps {
  children: React.ReactNode;
}
interface ErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
}
class ErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, error: null };
  }
  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, error };
  }
  componentDidCatch(error: Error, errorInfo: React.ErrorInfo) {
    console.error("CareerForge UI Runtime Error:", error, errorInfo);
  }
  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-slate-950 text-white p-6">
          <div className="max-w-xl w-full bg-slate-900 border border-rose-500/50 rounded-2xl p-6 shadow-2xl space-y-4">
            <div className="flex items-center gap-3 text-rose-400">
              <span className="text-2xl">⚠️</span>
              <h2 className="text-lg font-bold">Something went wrong while rendering</h2>
            </div>
            <p className="text-xs text-slate-400 leading-relaxed">
              An unexpected render error occurred. You can reload the page or return to the dashboard.
            </p>
            {this.state.error && (
              <pre className="p-3 bg-slate-950 text-rose-300 text-[11px] rounded border border-rose-950 overflow-x-auto whitespace-pre-wrap font-mono">
                {this.state.error.message}
              </pre>
            )}
            <div className="flex gap-3 pt-2">
              <button
                type="button"
                onClick={() => {
                  this.setState({ hasError: false, error: null });
                  window.location.reload();
                }}
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded-lg"
              >
                Reload Application
              </button>
            </div>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

export const SafeApp: React.FC = () => (
  <ErrorBoundary>
    <App />
  </ErrorBoundary>
);

export default SafeApp;
