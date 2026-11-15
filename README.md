# CareerForge AI — AI-Powered Resume Builder & Job Application Tracker

A complete, production-ready, local-first **AI-Powered Resume Builder and Job Application Tracker** built with FastAPI, React, Vite, TypeScript, Tailwind CSS, ReportLab, and local Ollama inference.

---

## Default Login Setup

The application features full user authentication with token persistence in `localStorage`:

- **Email:** `admin@rohit.com`
- **Password:** `12345678`
- **Quick Login:** On the login screen, click the **"🚀 Sign In as Admin (admin@rohit.com)"** button to log in with 1 click. You can also register custom accounts.

---

## Key Highlights & Architectural Guarantees

1. **Zero-LLM Template Switching**:
   Structured resume content is generated once and stored transactionally as canonical JSON in the database. Switching between templates (Minimal ATS, Modern Professional, Technical, Graduate, Experienced, Compact, Executive), adjusting typography, margins, or colors executes instantly on the frontend and backend with **0 additional LLM calls**.

2. **Deterministic Education & Batch Eligibility Engine**:
   Evaluates graduating-batch requirements directly from target Job Descriptions (JDs). For instance:
   - If a JD strictly targets 2025/2026 graduation batches, ongoing post-graduate degrees (e.g., MCA expected in 2027) are automatically excluded while completed undergraduate degrees (e.g., BCA) are preserved.
   - If the JD targets 2027 graduates or has no batch restrictions, ongoing degrees are included.
   - Users can also override this behavior explicitly per application.

3. **Strict Separation: Resume Generations vs. Application Submissions**:
   Generating a tailored resume records a `RESUME_GENERATED` event and marks the application as `Draft`. It **never** automatically counts as a job submission. Only moving an application to `Applied` (or interview/offer stages) records an `APPLICATION_SUBMITTED` event and counts toward actual job application streaks on the 365-day GitHub-style heatmap.

4. **Master Profile Integrity & Direct Resume Autofill**:
   - Upload any PDF or DOCX resume to extract all fields (Name, Headline, Email, Phone, Location, Summary, Degrees, Experiences, Projects with bullets, Skills, Certifications).
   - Review extracted data with 1-click **"Apply & Save to Profile and Database"** to populate all fields and persist them immediately.
   - Editing tailored resume snapshots for specific job applications does **not** silently mutate the Master Profile.

5. **GitHub Integration with Full Project Management**:
   - Fetch all public repositories (with fork inclusion support, search filtering, and star/fork counts).
   - 1-click import into Master Profile projects with pre-populated descriptions, technical achievements, and repository links.
   - Fully editable project cards with bullet point editors, technology stacks, URLs, and reordering.

---

## Technology Stack

- **Backend:** Python 3.11+, FastAPI, SQLAlchemy, Pydantic v2, PyMuPDF (fitz), python-docx, ReportLab
- **Frontend:** React 18, Vite, TypeScript, Tailwind CSS
- **Database:** SQLite (default local file) with configurable MySQL support (Windows MySQL server compatible)
- **Local LLM Engine:** Ollama (default: `llama3.2:3b`, dynamically configurable per task)
- **Document Export:** High-fidelity PDF (ReportLab) and editable DOCX (python-docx)

---

## Quick Start (Windows)

### Option A: 1-Click Launch (Batch Script)
Double-click `start_win.bat` or run in PowerShell / CMD:
```bat
start_win.bat
```
*(Alternative alias: `start_windows.bat`)*

This script automatically:
1. Verifies the local Ollama inference server.
2. Activates the Python virtual environment (`.venv`).
3. Runs the automated verification test suite (`pytest tests/test_suite.py`).
4. Launches the FastAPI backend server on `http://localhost:8005`.
5. Launches the Vite React frontend dev server on `http://localhost:5173`.

---

### Option B: Manual Step-by-Step Launch

#### 1. Backend Setup & Tests
```powershell
# Open terminal in project root
cd backend

# Activate virtual environment
..\.venv\Scripts\activate

# Set PYTHONPATH and run test suite
$env:PYTHONPATH="."
pytest tests/test_suite.py

# Launch FastAPI server
uvicorn app.main:app --reload --port 8005
```
- API Documentation (Swagger UI): **http://localhost:8005/docs**

#### 2. Frontend Setup & Launch
```powershell
# Open second terminal in project root
cd frontend

# Install dependencies (first time only)
npm install

# Launch frontend dev server
npm run dev
```
- Web Application UI: **http://localhost:5173**

---

## Automated Verification Suite

Run the full automated test suite anytime with:
```powershell
$env:PYTHONPATH="backend"
.\.venv\Scripts\pytest backend/tests/test_suite.py -v
```

Tests included:
1. `test_auth_admin_login_and_token`: Validates authentication with `admin@rohit.com` / `12345678` and bearer token access.
2. `test_apply_extracted_resume_to_database`: Tests direct population and database persistence of extracted resume fields.
3. `test_profile_crud_and_persistence`: Validates profile updates, schema validation, and database persistence.
4. `test_resume_parser_service`: Tests extraction of degrees, ongoing education, skills, and contact info from documents.
5. `test_education_eligibility_engine`: Tests inclusion/exclusion of ongoing degrees (e.g. MCA 2027) vs completed degrees (e.g. BCA) based on JD graduation batch criteria and user overrides.
6. `test_no_llm_call_on_template_switching_and_exports`: **Strictly verifies that switching across templates and exporting PDF/DOCX triggers ZERO additional LLM inference calls**.
7. `test_tailored_resume_isolation_from_master_profile`: Confirms that modifying tailored resume snapshots never corrupts the Master Profile.
8. `test_application_tracking_and_streak_separation`: Proves that resume generations and application submissions are counted independently for analytics and streaks.
9. `test_settings_and_connection`: Tests database configuration, SQLite/MySQL connection validation, and JSON backups.
