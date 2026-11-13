# CareerForge AI — Chrome Extension Service

CareerForge AI Chrome Extension is an AI-powered browser companion that detects job descriptions from any webpage, analyzes job requirements using local LLMs (Ollama), automatically tailors a professional ATS-friendly resume using only your verified master profile, and tracks job applications with real-time streak analytics.

---

## 🚀 Key Features

1. **Intelligent Page Data Extraction:**
   - Content script inspects the active webpage and reads Schema.org `JobPosting` microdata (standard on LinkedIn, Indeed, Greenhouse, Lever, Workday).
   - Strips DOM boilerplate (scripts, styles, navigation, footers, cookie banners) to extract clean text.

2. **Local LLM Job Specification Analysis (JSON Output):**
   - Automatically queries local Ollama (`llama3.2:3b` or configured model).
   - Analyzes whether the page is an active job posting vs. general content.
   - Extracts Company Name, Role/Position, Job Description, Required Skills, Location, and Employment Type.

3. **Non-Job URL Detection & Error Handling:**
   - When opened on non-job websites (e.g. YouTube, Wikipedia, social feeds, Google search, blogs, internal browser tabs), the extension presents an informative alert:
     > **⚠️ No Job Found:** *"The current webpage does not appear to contain an active job description or posting."*
   - Includes one-click fallback: **"Paste Job Manually"** to enter custom requirements without leaving the popup.

4. **1-Click Tailored Resume Generation:**
   - Connects to the CareerForge FastAPI backend (`http://localhost:8005/api/resumes/generate`).
   - Uses the relevance scoring engine to select the top 2-3 matching projects and 8-14 curated skills from the user's master profile.
   - Transactionally saves the structured resume snapshot and tracked application record.

5. **Instant Template Switching (0 LLM Calls):**
   - Switch between all 7 ATS templates directly in the popup:
     - **Minimal ATS** (`minimal_ats`)
     - **Modern Professional** (`modern`)
     - **Technical Resume** (`technical`)
     - **Compact One-Page** (`compact`)
     - **Executive Leadership** (`executive`)
     - **Graduate / Internship** (`graduate`)
     - **Experienced Professional** (`experienced`)
   - Guaranteed 0-LLM-call template switching with immediate live preview rendering.

6. **Full Export & Application Tracking:**
   - **Download PDF** with clickable `mailto:`, Portfolio, GitHub, and Live Demo hyperlinks.
   - **Download DOCX** with editable formatting.
   - **Open in Web App ↗** links directly to `http://localhost:5173`.
   - **Status Selector & "Mark as Applied"** button advances your application tracking streak in the backend analytics engine.

---

## 📦 How to Install in Google Chrome / Brave / Edge

1. Open your browser and navigate to:
   - Chrome: `chrome://extensions`
   - Brave: `brave://extensions`
   - Edge: `edge://extensions`

2. Enable **Developer Mode** (toggle in the top-right corner).

3. Click **"Load unpacked"** (or **"Load unpacked extension"**).

4. Select the directory:
   ```
   Resume_Builder_V2/extention/dist
   ```
   *(or `Resume_Builder_V2/extension/dist`)*

5. The **CareerForge AI** extension icon will appear in your browser toolbar. Pin it to your toolbar for quick 1-click access!

---

## 🛠 Prerequisites

1. **Backend Server Running:**
   Ensure CareerForge backend is running on port 8005:
   ```powershell
   .\start_windows.bat
   # or manually:
   uvicorn app.main:app --port 8005 --reload
   ```

2. **Ollama Server Running:**
   Ensure Ollama local server is running with `llama3.2:3b`:
   ```powershell
   ollama serve
   ollama run llama3.2:3b
   ```

3. **Frontend Server (Optional for web UI view):**
   ```powershell
   cd frontend
   npm run dev
   # Accessible at http://localhost:5173
   ```

---

## 🔐 Authentication
- The extension automatically authenticates with the default admin credentials:
  - **Email:** `admin@rohit.com`
  - **Password:** `12345678`
- Custom accounts can also sign in via the **Config** tab in the extension popup.
