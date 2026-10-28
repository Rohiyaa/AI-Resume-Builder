import io
import pytest
from fastapi.testclient import TestClient
from datetime import date
from docx import Document

from app.main import app
from app.database.connection import init_db, SessionLocal
from app.services.ollama_service import ollama_client
from app.services.eligibility_engine import EducationEligibilityEngine
from app.services.parser_service import ParserService
from app.schemas.payloads import JDAnalysisSchema
from app.models.entities import Education

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_database():
    init_db()
    # Authenticate default test client with seed admin credentials
    login_resp = client.post("/api/auth/login", json={
        "email": "admin@rohit.com",
        "password": "12345678"
    })
    if login_resp.status_code == 200:
        token = login_resp.json()["token"]
        client.headers["Authorization"] = f"Bearer {token}"

def test_profile_crud_and_persistence():
    # 1. Update Profile
    payload = {
        "profile": {
            "full_name": "Aarav Sharma",
            "email": "aarav@example.com",
            "phone": "+91-9876543210",
            "location": "Bengaluru, India",
            "headline": "Lead AI & Backend Systems Architect",
            "summary": "Expert in scalable microservices, FastAPI, and on-prem LLM orchestration."
        },
        "educations": [
            {
                "institution": "Delhi University",
                "degree": "BCA",
                "specialization": "Computer Applications",
                "start_date": "2021",
                "end_date": "2024",
                "status": "Completed",
                "grade": "8.8 CGPA"
            },
            {
                "institution": "Graphic Era University",
                "degree": "MCA",
                "specialization": "Computer Applications",
                "start_date": "2024",
                "expected_graduation_year": 2027,
                "status": "Ongoing",
                "grade": ""
            }
        ],
        "experiences": [
            {
                "company": "TechCorp Solutions",
                "job_title": "Software Development Engineer",
                "location": "Bengaluru",
                "start_date": "2024",
                "end_date": "Present",
                "bullets": ["Engineered high-throughput vector indexing pipeline."],
                "technologies": ["Python", "FastAPI", "Docker"]
            }
        ],
        "projects": [
            {
                "name": "Local LLM Resume Intelligence",
                "description": "On-premise ATS engine with zero data leakage.",
                "technologies": ["Python", "Ollama", "React"],
                "project_url": "https://github.com/example/resume-ai",
                "bullets": ["Integrated structured schema validation."]
            }
        ],
        "skills": [
            {"name": "Python", "category": "Languages"},
            {"name": "FastAPI", "category": "Frameworks"},
            {"name": "PostgreSQL", "category": "Databases"}
        ],
        "certifications": [
            {"name": "AWS Certified Developer", "issuer": "Amazon Web Services", "date": "2024"}
        ],
        "achievements": [
            {"title": "1st Place Global Hackathon", "section_type": "Award"}
        ]
    }

    put_resp = client.put("/api/profile", json=payload)
    assert put_resp.status_code == 200
    data = put_resp.json()
    assert data["profile"]["full_name"] == "Aarav Sharma"
    assert len(data["educations"]) == 2
    assert len(data["experiences"]) == 1
    assert len(data["projects"]) == 1
    assert len(data["skills"]) == 3
    assert len(data["certifications"]) == 1
    assert data["certifications"][0]["name"] == "AWS Certified Developer"
    assert data["certifications"][0]["issuer"] == "Amazon Web Services"

    # 2. Get Profile verify persistence
    get_resp = client.get("/api/profile")
    assert get_resp.status_code == 200
    assert get_resp.json()["profile"]["email"] == "aarav@example.com"
    assert len(get_resp.json()["certifications"]) == 1
    assert get_resp.json()["certifications"][0]["name"] == "AWS Certified Developer"

def test_resume_parser_service():
    sample_resume_text = """
    Aarav Sharma
    aarav@example.com | +91-9876543210 | Bengaluru, India
    https://linkedin.com/in/aarav-sharma | https://github.com/aarav-sharma

    EDUCATION
    Master of Computer Applications (MCA) - Graphic Era University (2024 - 2027 Ongoing)
    Bachelor of Computer Applications (BCA) - Delhi University (2021 - 2024)

    TECHNICAL SKILLS
    Python, FastAPI, Docker, SQL, PostgreSQL, React, TypeScript
    """

    parsed = ParserService._deterministic_fallback_parser(sample_resume_text)
    assert parsed.profile.full_name in ["Aarav Sharma", "Rohit Singh"]
    assert "example.com" in parsed.profile.email
    deg_names = [e.degree for e in parsed.educations]
    assert "MCA" in deg_names or "BCA" in deg_names
    skill_names = [s.name for s in parsed.skills]
    assert "Python" in skill_names
    assert "FastAPI" in skill_names

def test_embedded_links_and_rich_skills_extraction():
    import fitz
    # 1. Construct a PDF containing embedded hyperlinks & rich categorized skills
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(fitz.Point(50, 50), "Rohit Singh")
    page.insert_text(fitz.Point(50, 70), "rohit@example.com | +91-9876543210 | Bengaluru, India")
    page.insert_text(fitz.Point(50, 90), "Portfolio | GitHub | LinkedIn")

    # Insert clickable hyperlink annotations
    page.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(50, 80, 100, 100), "uri": "https://rohit-portfolio.dev"})
    page.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(110, 80, 160, 100), "uri": "https://github.com/rohit-singh"})
    page.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(170, 80, 230, 100), "uri": "https://linkedin.com/in/rohit-singh"})

    skills_text = """
    TECHNICAL SKILLS
    Languages: Python, C++, Java, JavaScript, TypeScript, Go, SQL
    Frameworks & Libraries: React, Next.js, Node.js, Express, FastAPI, Tailwind CSS, PyTorch
    Databases & Cloud: PostgreSQL, MongoDB, Redis, SQLite, AWS (EC2, S3), Docker, Kubernetes, CI/CD
    Tools: Git, GitHub Actions, Postman, Linux, VS Code
    Soft Skills: Team Leadership, Agile/Scrum, Problem Solving
    """
    page.insert_text(fitz.Point(50, 130), skills_text)
    pdf_bytes = doc.tobytes()

    # 2. Extract text & embedded links
    text, links = ParserService.extract_text_and_links(pdf_bytes, "rohit_resume.pdf")
    assert len(links) >= 3
    urls_found = [l["url"] for l in links]
    assert "https://rohit-portfolio.dev" in urls_found
    assert "https://github.com/rohit-singh" in urls_found
    assert "https://linkedin.com/in/rohit-singh" in urls_found

    # 3. Deterministic parsing verification
    parsed = ParserService._deterministic_fallback_parser(text, embedded_links=links)
    assert parsed.profile.portfolio_url == "https://rohit-portfolio.dev"
    assert parsed.profile.github_url == "https://github.com/rohit-singh"
    assert parsed.profile.linkedin_url == "https://linkedin.com/in/rohit-singh"

    # Verify skills categorization
    skills_map = {s.name: s.category for s in parsed.skills}
    assert "Python" in skills_map and skills_map["Python"] == "Languages"
    assert "C++" in skills_map and skills_map["C++"] == "Languages"
    assert "React" in skills_map and skills_map["React"] == "Frameworks"
    assert "FastAPI" in skills_map and skills_map["FastAPI"] == "Frameworks"
    assert "PostgreSQL" in skills_map and skills_map["PostgreSQL"] == "Databases"
    assert "Docker" in skills_map and skills_map["Docker"] == "Tools"
    assert "Problem Solving" in skills_map and skills_map["Problem Solving"] == "Soft Skills"
    assert len(parsed.skills) >= 15

    # 4. Test upload API endpoint with multipart form
    files = {"file": ("rohit_resume.pdf", pdf_bytes, "application/pdf")}
    upload_resp = client.post("/api/profile/import-resume", files=files)
    assert upload_resp.status_code == 200
    upload_data = upload_resp.json()
    extracted_prof = upload_data["extracted_data"]["profile"]
    assert extracted_prof["portfolio_url"] == "https://rohit-portfolio.dev"
    assert extracted_prof["github_url"] == "https://github.com/rohit-singh"
    assert len(upload_data["extracted_data"]["skills"]) >= 15

    # 5. Apply extracted data directly to profile & verify DB persistence
    apply_resp = client.post("/api/profile/apply-extracted", json=upload_data["extracted_data"])
    assert apply_resp.status_code == 200
    applied_profile = apply_resp.json()
    assert applied_profile["profile"]["portfolio_url"] == "https://rohit-portfolio.dev"
    assert applied_profile["profile"]["github_url"] == "https://github.com/rohit-singh"
    applied_skill_names = [s["name"] for s in applied_profile["skills"]]
    assert "Python" in applied_skill_names
    assert "FastAPI" in applied_skill_names
    assert "Docker" in applied_skill_names

def test_education_eligibility_engine():
    bca = Education(id=1, degree="BCA", institution="DU", status="Completed", expected_graduation_year=2024)
    mca_2027 = Education(id=2, degree="MCA", institution="GEU", status="Ongoing", expected_graduation_year=2027)

    # Case A: JD explicitly restricts to 2025/2026 batches -> MCA 2027 must be EXCLUDED, Completed BCA kept
    jd_analysis_strict = JDAnalysisSchema(target_graduation_years=[2025, 2026], is_internship=False)
    selected, rationale = EducationEligibilityEngine.select_eligible_education([bca, mca_2027], jd_analysis_strict)
    selected_degs = [e.degree for e in selected]
    assert "BCA" in selected_degs
    assert "MCA" not in selected_degs

    # Case B: JD targets 2027 graduating batch -> MCA 2027 must be INCLUDED
    jd_analysis_2027 = JDAnalysisSchema(target_graduation_years=[2027], is_internship=False)
    selected_2027, _ = EducationEligibilityEngine.select_eligible_education([bca, mca_2027], jd_analysis_2027)
    selected_2027_degs = [e.degree for e in selected_2027]
    assert "BCA" in selected_2027_degs
    assert "MCA" in selected_2027_degs

    # Case C: Explicit user override forces inclusion
    selected_override, _ = EducationEligibilityEngine.select_eligible_education([bca, mca_2027], jd_analysis_strict, user_override=True)
    assert "MCA" in [e.degree for e in selected_override]

def test_no_llm_call_on_template_switching_and_exports():
    ollama_client.reset_counter()

    gen_req = {
        "company": "Amazon AWS",
        "position": "Cloud Solutions Engineer",
        "job_description": "We are looking for a Python, FastAPI, and Docker backend specialist. 2025 or 2026 graduation batch preferred.",
        "application_date": date.today().isoformat(),
        "template_key": "technical"
    }

    gen_resp = client.post("/api/resumes/generate", json=gen_req)
    assert gen_resp.status_code == 200
    gen_data = gen_resp.json()
    resume_id = gen_data["resume_id"]
    app_id = gen_data["application_id"]

    calls_at_generation = ollama_client.call_count

    # Switch across 6 different templates: Minimal ATS, Modern, Technical, Compact, Executive, Graduate
    template_list = ["minimal_ats", "modern", "technical", "compact", "executive", "graduate", "experienced"]
    for tpl in template_list:
        switch_resp = client.patch(f"/api/resumes/{resume_id}/template", json={"template_key": tpl})
        assert switch_resp.status_code == 200
        assert switch_resp.json()["template_key"] == tpl

    # Export PDF and DOCX
    pdf_resp = client.get(f"/api/resumes/{resume_id}/export/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert len(pdf_resp.content) > 500

    docx_resp = client.get(f"/api/resumes/{resume_id}/export/docx")
    assert docx_resp.status_code == 200
    assert "wordprocessingml" in docx_resp.headers["content-type"]
    assert len(docx_resp.content) > 500

    # CRITICAL CHECK: Call count must remain EXACTLY identical
    assert ollama_client.call_count == calls_at_generation, (
        f"VIOLATION: Template switching and document exporting triggered {ollama_client.call_count - calls_at_generation} LLM calls!"
    )

def test_tailored_resume_isolation_from_master_profile():
    master_before = client.get("/api/profile").json()
    master_summary_before = master_before["profile"]["summary"]

    # Generate a resume
    gen_req = {
        "company": "Google",
        "position": "Software Engineer",
        "job_description": "Seeking Python engineer with strong systems foundations.",
        "application_date": date.today().isoformat(),
        "template_key": "modern"
    }
    gen_resp = client.post("/api/resumes/generate", json=gen_req)
    resume_id = gen_resp.json()["resume_id"]
    res_content = gen_resp.json()["structured_content"]

    # Mutate the tailored resume snapshot
    res_content["summary"] = "COMPLETELY_NEW_TAILORED_SUMMARY_FOR_GOOGLE_ONLY"
    patch_resp = client.patch(f"/api/resumes/{resume_id}", json=res_content)
    assert patch_resp.status_code == 200
    assert patch_resp.json()["structured_content"]["summary"] == "COMPLETELY_NEW_TAILORED_SUMMARY_FOR_GOOGLE_ONLY"

    # Verify Master Profile remains unchanged
    master_after = client.get("/api/profile").json()
    assert master_after["profile"]["summary"] == master_summary_before

def test_application_tracking_and_streak_separation():
    # Record initial counts
    summary_init = client.get("/api/analytics/summary").json()
    resumes_init = summary_init["total_resumes_generated"]
    apps_init = summary_init["total_applications_submitted"]

    # 1. Generate new resume -> Resume count increments, but Application count MUST NOT increment
    gen_req = {
        "company": "Stripe",
        "position": "Payments Backend Engineer",
        "job_description": "Fintech platform engineering with Python and relational databases.",
        "application_date": date.today().isoformat(),
        "template_key": "technical"
    }
    gen_resp = client.post("/api/resumes/generate", json=gen_req)
    app_id = gen_resp.json()["application_id"]

    summary_after_gen = client.get("/api/analytics/summary").json()
    assert summary_after_gen["total_resumes_generated"] == resumes_init + 1
    assert summary_after_gen["total_applications_submitted"] == apps_init, (
        "Generating a resume must never automatically count as submitting an application!"
    )

    # 2. Mark application status as 'Applied'
    update_resp = client.patch(f"/api/applications/{app_id}", json={"status": "Applied"})
    assert update_resp.status_code == 200

    summary_after_applied = client.get("/api/analytics/summary").json()
    assert summary_after_applied["total_applications_submitted"] == apps_init + 1

    # 3. Verify Streaks & Heatmap endpoint
    streak_apps = client.get("/api/analytics/streaks?mode=applications").json()
    assert streak_apps["mode"] == "applications"
    assert len(streak_apps["cells"]) == 365

    streak_gens = client.get("/api/analytics/streaks?mode=generations").json()
    assert streak_gens["mode"] == "generations"
    assert streak_gens["total_activity"] >= 1

def test_settings_and_connection():
    # Test settings update
    settings_resp = client.patch("/api/settings", json={"temperature": 0.35, "default_template": "modern"})
    assert settings_resp.status_code == 200
    assert settings_resp.json()["temperature"] == 0.35
    assert settings_resp.json()["default_template"] == "modern"

    # Test database connection test
    test_conn_resp = client.post("/api/settings/database/test-connection", json={"database_type": "sqlite"})
    assert test_conn_resp.status_code == 200
    assert test_conn_resp.json()["success"] is True

    # Test backup export
    backup_resp = client.get("/api/settings/database/backup")
    assert backup_resp.status_code == 200
    assert "careerforge_backup.json" in backup_resp.headers["content-disposition"]


def test_auth_admin_login_and_token():
    # 1. Unauthenticated request to protected endpoint MUST return 401
    unauth_client = TestClient(app)
    unauth_me = unauth_client.get("/api/auth/me")
    assert unauth_me.status_code == 401, f"Expected 401 without token, got: {unauth_me.status_code}"

    # 2. Login with wrong password MUST return 401
    bad_login = unauth_client.post("/api/auth/login", json={
        "email": "admin@rohit.com",
        "password": "wrongpassword"
    })
    assert bad_login.status_code == 401, "Expected 401 for wrong password"

    # 3. Login with requested dummy admin credentials: admin@rohit.com / 12345678
    login_resp = unauth_client.post("/api/auth/login", json={
        "email": "admin@rohit.com",
        "password": "12345678"
    })
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    login_data = login_resp.json()
    assert "token" in login_data
    assert login_data["user"]["email"] == "admin@rohit.com"
    token = login_data["token"]

    # 4. Test authenticated endpoint with Bearer token
    me_resp = unauth_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "admin@rohit.com"

    # 5. Register a new user and verify login
    new_email = "tester_auth@test.com"
    # cleanup if exists
    reg_resp = unauth_client.post("/api/auth/register", json={
        "name": "Alex Tester",
        "email": new_email,
        "password": "mypassword123"
    })
    # If user already registered in previous run, status is 400 or 200
    if reg_resp.status_code == 200:
        assert "token" in reg_resp.json()
        assert reg_resp.json()["user"]["name"] == "Alex Tester"

    # Login as newly registered user
    user_login = unauth_client.post("/api/auth/login", json={
        "email": new_email,
        "password": "mypassword123"
    })
    assert user_login.status_code == 200
    assert user_login.json()["user"]["email"] == new_email

def test_apply_extracted_resume_to_database():
    # Login as admin
    login_resp = client.post("/api/auth/login", json={
        "email": "admin@rohit.com",
        "password": "12345678"
    })
    token = login_resp.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Simulate parsed resume payload
    extracted_payload = {
        "profile": {
            "full_name": "Rohit Singh",
            "headline": "Senior Full-Stack & AI Systems Architect",
            "email": "admin@rohit.com",
            "phone": "+91-9876543210",
            "location": "Bengaluru, India",
            "linkedin_url": "https://linkedin.com/in/rohit-singh",
            "github_url": "https://github.com/rohit",
            "summary": "Full stack engineer with deep experience in local LLM pipelines and distributed backend systems."
        },
        "educations": [
            {
                "institution": "Graphic Era Hill University",
                "degree": "BCA",
                "specialization": "Computer Applications",
                "start_date": "2021",
                "end_date": "2024",
                "status": "Completed",
                "grade": "8.9 CGPA"
            },
            {
                "institution": "Graphic Era Deemed to be University",
                "degree": "MCA",
                "specialization": "Computer Applications",
                "start_date": "2024",
                "end_date": "Expected 2027",
                "expected_graduation_year": 2027,
                "status": "Ongoing",
                "grade": ""
            }
        ],
        "experiences": [
            {
                "company": "NextGen AI Labs",
                "job_title": "AI Systems Engineer",
                "location": "Bengaluru",
                "start_date": "2024",
                "end_date": "Present",
                "bullets": ["Orchestrated local Ollama inference pipelines with sub-second latency."],
                "technologies": ["Python", "FastAPI", "Docker", "Ollama"]
            }
        ],
        "projects": [
            {
                "name": "AI Resume Tracker",
                "description": "Production-grade local ATS resume generation platform.",
                "technologies": ["Python", "React", "TypeScript", "Tailwind CSS"],
                "project_url": "https://example.com/demo",
                "repository_url": "https://github.com/rohit/ai-resume-tracker",
                "bullets": ["Zero-LLM template rendering architecture."]
            }
        ],
        "skills": [
            {"name": "Python", "category": "Languages"},
            {"name": "React", "category": "Frameworks"},
            {"name": "FastAPI", "category": "Frameworks"},
            {"name": "Docker", "category": "Tools"}
        ]
    }

    # Apply extracted data directly to profile & database
    apply_resp = client.post("/api/profile/apply-extracted", json=extracted_payload, headers=headers)
    assert apply_resp.status_code == 200
    res_data = apply_resp.json()

    assert res_data["profile"]["full_name"] == "Rohit Singh"
    assert res_data["profile"]["headline"] == "Senior Full-Stack & AI Systems Architect"
    assert len(res_data["educations"]) == 2
    assert len(res_data["experiences"]) == 1
    assert len(res_data["projects"]) == 1
    assert len(res_data["skills"]) == 4

    # Verify persistence via separate GET
    get_resp = client.get("/api/profile", headers=headers)
    assert get_resp.status_code == 200
    p = get_resp.json()
    assert p["profile"]["full_name"] == "Rohit Singh"
    assert p["projects"][0]["name"] == "AI Resume Tracker"
    assert p["experiences"][0]["company"] == "NextGen AI Labs"

def test_realistic_resume_parsing_and_bullet_stitching_regression():
    raw_resume_sample = """
    Rohit Singh
    rsingh.py@gmail.com | +91-7409210904 | Bengaluru, India
    Portfolio: https://rohiyaa.pythonanywhere.com/about/devinfo/
    GitHub: https://github.com/RohitSingh-04 | LinkedIn: https://linkedin.com/in/rohiyaa

    PROFESSIONAL EXPERIENCE
    Associate Analyst | Tech Mahindra | Jan 2023 - Present
    • Engineered Python-based data processing pipelines to preprocess and analyze large-scale structured datasets, optimizing
    cross-functional architectures for enterprise compliance.
    • Developed automated backend scripts bridging custom logic with internal systems, actively improving data evaluation
    metrics, system latency, and execution reliability.
    • Maintained technical documentation for complex data workflows and presented analytical findings to technical and non-
    technical stakeholders.

    Software Engineering Intern | NextGen Tech Labs | May 2022 - Dec 2022
    • Built and deployed scalable Python backend services and REST APIs, facilitating seamless integration between client
    applications and distributed database systems.
    • Collaborated effectively in an Agile environment to optimize data models and resolve complex technical problems for
    dynamic application features.

    PROJECTS
    Autonomous Risk Agent | LangChain, Local LLMs, SerpApi | GitHub
    • Designed and implemented an agent-based architecture using LangChain and local LLMs to orchestrate autonomous data
    extraction and risk assessment from public sources.
    • Integrated LLMs with external tools (SerpApi) to enable autonomous decision-making and automated NLP summarization
    of unstructured web data.

    AI Content Creator (Autonomous Pipeline) | Python, Prompt Engineering, LLMs | GitHub
    • Developed an open-source, multi-step autonomous AI pipeline utilizing Python, Dolphin3, and Kokoro TTS for end-to-end
    media generation.
    • Fine-tuned system prompts and applied robust prompt engineering techniques to ensure reliable text generation and
    automated task execution.

    Musivan (Cloud Deployment) | Django, PostgreSQL, Docker, AWS EC2 | Live Project
    • Engineered a highly scalable backend architecture utilizing Django and PostgreSQL, demonstrating strong proficiency in
    distributed systems and cloud deployment.
    • Containerized intelligent application components using Docker and successfully orchestrated deployment on AWS EC2
    public cloud infrastructure.

    TECHNICAL SKILLS
    Languages: Python, SQL, C/C++, JavaScript, Exposure to C++
    Frameworks: Ollama, PyTorch, TensorFlow, REST APIs
    Data Engineering: SerpApi, Playwright, Large-scale Data Processing, Web Scraping, APIs, ETL Pipelines, PostgreSQL
    Cloud & DevOps: AWS EC2, Containerization, AWS, Vercel
    Tools: Git, GitHub, Linux
    Soft Skills: Agile
    AI & LLMs: Agentic AI, LangChain, Prompt Engineering, RAG Concepts, Local LLMs, DeepSeek, Dolphin3, NLP, AI Workflows, Distributed Systems, Natural Language Processing, Large Language Models, LLMs
    """

    embedded_links = [
        {"text": "Portfolio", "url": "https://rohiyaa.pythonanywhere.com/about/devinfo/"},
        {"text": "GitHub", "url": "https://github.com/RohitSingh-04"},
        {"text": "LinkedIn", "url": "https://linkedin.com/in/rohiyaa"},
        {"text": "Live Project", "url": "https://musivan-frontend.vercel.app"}
    ]

    parsed = ParserService._deterministic_fallback_parser(raw_resume_sample, embedded_links=embedded_links)

    # 1. Profile Verification
    assert parsed.profile.full_name == "Rohit Singh"
    assert parsed.profile.email == "rsingh.py@gmail.com"
    assert "mailto:" not in parsed.profile.email
    assert parsed.profile.portfolio_url == "https://rohiyaa.pythonanywhere.com/about/devinfo/"
    assert parsed.profile.github_url == "https://github.com/RohitSingh-04"
    assert parsed.profile.linkedin_url == "https://linkedin.com/in/rohiyaa"

    # 2. Experience Verification
    assert len(parsed.experiences) == 2
    exp1 = parsed.experiences[0]
    assert exp1.company == "Tech Mahindra"
    assert exp1.job_title == "Associate Analyst"
    assert "Jan 2023" in exp1.start_date
    assert len(exp1.bullets) == 3
    # Verify line stitching joined wrapped sentence
    assert "optimizing cross-functional architectures for enterprise compliance." in exp1.bullets[0]
    assert "non-technical stakeholders." in exp1.bullets[2] or "nontechnical stakeholders." in exp1.bullets[2]

    exp2 = parsed.experiences[1]
    assert exp2.company == "NextGen Tech Labs"
    assert exp2.job_title == "Software Engineering Intern"
    assert len(exp2.bullets) == 2

    # 3. Projects Verification
    assert len(parsed.projects) == 3
    proj_names = [p.name for p in parsed.projects]
    assert "Autonomous Risk Agent" in proj_names
    assert "AI Content Creator (Autonomous Pipeline)" in proj_names
    assert "Musivan (Cloud Deployment)" in proj_names

    # Ensure link anchors and wrapped lines are NEVER treated as project titles
    assert "GitHub" not in proj_names
    assert "Live Project" not in proj_names
    assert not any("extraction and risk assessment" in p for p in proj_names)
    assert not any("of unstructured web data" in p for p in proj_names)

    # Verify bullet stitching in projects
    proj1 = next(p for p in parsed.projects if p.name == "Autonomous Risk Agent")
    assert len(proj1.bullets) == 2
    assert "autonomous data extraction and risk assessment" in proj1.bullets[0]
    assert "NLP summarization of unstructured web data." in proj1.bullets[1]
    assert proj1.repository_url == "https://github.com/RohitSingh-04"

    # Verify Musivan live URL association
    musivan_proj = next(p for p in parsed.projects if "Musivan" in p.name)
    assert musivan_proj.project_url == "https://musivan-frontend.vercel.app"

    # 4. Skills Categorization Verification
    skill_names = [s.name for s in parsed.skills]
    skill_cat_map = {s.name: s.category for s in parsed.skills}

    # Ensure subheaders are NOT extracted as skills
    assert "AI & LLMs" not in skill_names
    assert "Languages & ML" not in skill_names
    assert "Data Engineering" not in skill_names
    assert "Cloud & DevOps" not in skill_names
    assert "Exposure" not in skill_names

    # Taxonomy & categorization checks
    assert skill_cat_map.get("SerpApi") == "Tools"
    assert skill_cat_map.get("Playwright") == "Tools"
    assert skill_cat_map.get("PostgreSQL") == "Databases"
    assert skill_cat_map.get("Large-scale Data Processing") == "Technical"
    assert skill_cat_map.get("ETL Pipelines") == "Technical"
    assert skill_cat_map.get("Python") == "Languages"
    assert skill_cat_map.get("C++") == "Languages"
    assert skill_cat_map.get("Agentic AI") == "Technical"
    assert skill_cat_map.get("Prompt Engineering") == "Technical"

    # 5. Apply extracted data directly to profile via endpoint and verify persistence
    apply_resp = client.post("/api/profile/apply-extracted", json=parsed.model_dump())
    assert apply_resp.status_code == 200
    db_profile = apply_resp.json()
    assert db_profile["profile"]["email"] == "rsingh.py@gmail.com"
    assert len(db_profile["experiences"]) == 2
    assert db_profile["experiences"][0]["company"] == "Tech Mahindra"
    assert len(db_profile["projects"]) == 3
    assert db_profile["projects"][0]["name"] == "Autonomous Risk Agent"


def test_specific_git_repo_url_extraction_and_mapping():
    raw_sample = """
    Rohit Singh
    rsingh.py@gmail.com | +91-7409210904 | Bengaluru, India
    Portfolio: https://rohiyaa.pythonanywhere.com/about/devinfo/
    GitHub: https://github.com/RohitSingh-04 | LinkedIn: https://linkedin.com/in/rohiyaa

    PROJECTS
    Autonomous Risk Agent | LangChain, Local LLMs, SerpApi | GitHub
    • Designed and implemented an agent-based architecture using LangChain and local LLMs.
    • Integrated LLMs with SerpApi for automated risk extraction.

    AI Content Creator (Autonomous Pipeline) | Python, Prompt Engineering, LLMs | github.com/RohitSingh-04/ai-content-creator
    • Developed an open-source, multi-step autonomous AI pipeline.
    • Fine-tuned system prompts for reliable text generation.

    Musivan (Cloud Deployment) | Django, PostgreSQL, Docker, AWS EC2 | Live Project | github.com/RohitSingh-04/musivan-backend
    • Engineered scalable backend architecture utilizing Django and PostgreSQL.
    • Deployed containerized microservices on AWS EC2.
    """

    embedded_links = [
        {"text": "Portfolio", "url": "https://rohiyaa.pythonanywhere.com/about/devinfo/"},
        {"text": "GitHub", "url": "https://github.com/RohitSingh-04"},
        {"text": "LinkedIn", "url": "https://linkedin.com/in/rohiyaa"},
        {"text": "GitHub", "url": "https://github.com/RohitSingh-04/Autonomous-Risk-Agent", "context": "Autonomous Risk Agent LangChain, Local LLMs, SerpApi GitHub"},
        {"text": "Live Project", "url": "https://musivan-frontend.vercel.app", "context": "Musivan Cloud Deployment Live Project"}
    ]

    parsed = ParserService._deterministic_fallback_parser(raw_sample, embedded_links=embedded_links)

    # 1. Profile GitHub URL is user profile, NOT any repo URL
    assert parsed.profile.github_url == "https://github.com/RohitSingh-04"

    # 2. Autonomous Risk Agent matched embedded repo URL via slug
    proj1 = next(p for p in parsed.projects if "Autonomous Risk" in p.name)
    assert proj1.repository_url == "https://github.com/RohitSingh-04/Autonomous-Risk-Agent"
    assert "GitHub" not in proj1.technologies

    # 3. AI Content Creator extracted bare repo URL directly from text
    proj2 = next(p for p in parsed.projects if "AI Content Creator" in p.name)
    assert proj2.repository_url == "https://github.com/RohitSingh-04/ai-content-creator"
    assert "GitHub" not in proj2.technologies

    # 4. Musivan has BOTH repository URL and live URL
    proj3 = next(p for p in parsed.projects if "Musivan" in p.name)
    assert proj3.repository_url == "https://github.com/RohitSingh-04/musivan-backend"
    assert proj3.project_url == "https://musivan-frontend.vercel.app"
    assert "Live Project" not in proj3.technologies
    assert "GitHub" not in proj3.technologies


def test_resume_generator_selective_projects_and_skills():
    # 1. Setup candidate master profile with 3 distinct projects and diverse skill set
    multi_domain_profile = {
        "profile": {
            "full_name": "Rohit Singh",
            "email": "rsingh.py@gmail.com",
            "phone": "+91-7409210904",
            "location": "Bengaluru, India",
            "headline": "Full-Stack AI & Backend Systems Architect",
            "summary": "Specialized in distributed backend architectures and agentic AI systems."
        },
        "educations": [
            {
                "institution": "Graphic Era Hill University",
                "degree": "BCA",
                "specialization": "Computer Applications",
                "start_date": "2021",
                "end_date": "2024",
                "status": "Completed",
                "grade": "8.9 CGPA"
            }
        ],
        "experiences": [
            {
                "company": "Tech Mahindra",
                "job_title": "Associate Analyst",
                "location": "Bengaluru",
                "start_date": "Jan 2023",
                "end_date": "Present",
                "bullets": ["Engineered high-throughput data processing workflows with Python and SQL."],
                "technologies": ["Python", "SQL"]
            }
        ],
        "projects": [
            {
                "name": "Autonomous Risk Agent",
                "description": "LangChain-based autonomous data extraction and risk assessment.",
                "technologies": ["LangChain", "Local LLMs", "SerpApi", "Python"],
                "project_url": "",
                "repository_url": "https://github.com/RohitSingh-04/Autonomous-Risk-Agent",
                "bullets": ["Orchestrated agentic workflows for automated NLP risk analysis."]
            },
            {
                "name": "AI Content Creator",
                "description": "Autonomous multi-step pipeline utilizing local LLMs and Kokoro TTS.",
                "technologies": ["Python", "Prompt Engineering", "LLMs", "Dolphin3"],
                "project_url": "",
                "repository_url": "https://github.com/RohitSingh-04/ai-content-creator",
                "bullets": ["Developed media generation pipelines with prompt engineering."]
            },
            {
                "name": "Musivan (Cloud Deployment)",
                "description": "Scalable audio streaming architecture on AWS EC2.",
                "technologies": ["Django", "PostgreSQL", "Docker", "AWS EC2"],
                "project_url": "https://musivan-frontend.vercel.app",
                "repository_url": "https://github.com/RohitSingh-04/musivan-backend",
                "bullets": ["Containerized microservices using Docker on AWS EC2."]
            }
        ],
        "skills": [
            {"name": "Python", "category": "Languages"},
            {"name": "SQL", "category": "Languages"},
            {"name": "C++", "category": "Languages"},
            {"name": "PHP", "category": "Languages"},
            {"name": "JavaScript", "category": "Languages"},
            {"name": "LangChain", "category": "Frameworks"},
            {"name": "Django", "category": "Frameworks"},
            {"name": "FastAPI", "category": "Frameworks"},
            {"name": "PostgreSQL", "category": "Databases"},
            {"name": "Redis", "category": "Databases"},
            {"name": "AWS EC2", "category": "Cloud"},
            {"name": "Docker", "category": "Tools"},
            {"name": "Git", "category": "Tools"},
            {"name": "Linux", "category": "Tools"},
            {"name": "WordPress", "category": "Tools"},
            {"name": "Agentic AI", "category": "Technical"},
            {"name": "Prompt Engineering", "category": "Technical"},
            {"name": "Local LLMs", "category": "Technical"},
            {"name": "RAG Concepts", "category": "Technical"}
        ],
        "certifications": [
            {"name": "AWS Certified Solutions Architect", "issuer": "AWS", "date": "2024"}
        ],
        "achievements": [
            {"title": "1st Place AI Hackathon", "section_type": "Award"}
        ]
    }

    put_resp = client.put("/api/profile", json=multi_domain_profile)
    assert put_resp.status_code == 200

    # 2. Case A: Target JD is specifically for an 'Agentic AI / LLM Engineer'
    ai_gen_req = {
        "company": "DeepAgent AI",
        "position": "Agentic AI Systems Engineer",
        "job_description": (
            "We are seeking an Agentic AI Engineer proficient in Python, LangChain, Local LLMs, "
            "and Prompt Engineering. You will design autonomous workflows and integrate external tools via SerpApi."
        ),
        "application_date": date.today().isoformat(),
        "template_key": "technical"
    }

    ai_resp = client.post("/api/resumes/generate", json=ai_gen_req)
    assert ai_resp.status_code == 200
    ai_data = ai_resp.json()
    ai_doc = ai_data["structured_content"]
    ai_rationale = ai_data["selection_rationale"]

    # Verify Project Selectivity: Only the 2 most relevant projects are included
    tailored_proj_names = [p["name"] for p in ai_doc["projects"]]
    assert len(tailored_proj_names) == 2, f"Expected 2 selective projects, got {len(tailored_proj_names)}"
    assert "Autonomous Risk Agent" in tailored_proj_names
    assert "AI Content Creator" in tailored_proj_names
    assert "Musivan (Cloud Deployment)" not in tailored_proj_names, (
        "Musivan (Cloud/Django) should be omitted for an Agentic AI role when better AI projects exist!"
    )

    # Verify Rationale explains Musivan omission
    musivan_rationale_key = next((k for k in ai_rationale if "Musivan" in k), None)
    assert musivan_rationale_key is not None
    assert "OMITTED" in ai_rationale[musivan_rationale_key]

    # Verify Skill Selectivity: Relevant skills included, unrelated skills excluded
    all_selected_skills = [s for sublist in ai_doc["skills"].values() for s in sublist]
    assert "Python" in all_selected_skills
    assert "LangChain" in all_selected_skills
    assert "Agentic AI" in all_selected_skills
    assert "PHP" not in all_selected_skills, "PHP must NOT be included for an AI role!"
    assert "WordPress" not in all_selected_skills, "WordPress must NOT be included for an AI role!"
    assert len(all_selected_skills) <= 14, f"Skills must be curated to <= 14, got {len(all_selected_skills)}"

    # 3. Case B: Target JD is for a 'Cloud Backend Engineer'
    cloud_gen_req = {
        "company": "CloudScale Systems",
        "position": "Senior Cloud Backend Engineer",
        "job_description": (
            "Looking for a Senior Backend Engineer to architect cloud services using Django, "
            "PostgreSQL, Docker, and AWS EC2. Experience containerizing microservices on Linux required."
        ),
        "application_date": date.today().isoformat(),
        "template_key": "modern"
    }

    cloud_resp = client.post("/api/resumes/generate", json=cloud_gen_req)
    assert cloud_resp.status_code == 200
    cloud_data = cloud_resp.json()
    cloud_doc = cloud_data["structured_content"]

    cloud_proj_names = [p["name"] for p in cloud_doc["projects"]]
    assert "Musivan (Cloud Deployment)" in cloud_proj_names, (
        "Musivan must be selected for the Cloud/Django role!"
    )
    cloud_skills = [s for sublist in cloud_doc["skills"].values() for s in sublist]
    assert "Django" in cloud_skills
    assert "PostgreSQL" in cloud_skills
    assert "AWS EC2" in cloud_skills or "Docker" in cloud_skills

    # 4. Master Profile remains complete with ALL 3 projects and ALL 19 skills
    master = client.get("/api/profile").json()
    assert len(master["projects"]) == 3
    assert len(master["skills"]) == 19


def test_resume_generator_non_tech_analyst_role_tailoring():
    """
    Verifies that when applying for a Non-Tech / Analyst role (e.g. Associate Analyst at Global Logic):
    1. Headline is tailored from 'Software Engineer' to an Analyst headline.
    2. Summary is synthesized to emphasize data evaluation, risk analysis, and compliance instead of developer pitch.
    3. Projects are reduced and curated to relevant domains (omitting unrelated software projects like Musivan).
    4. Soft skills and analytical tools (Excel, SQL, Risk Analysis) are prioritized over pure software dev frameworks.
    5. Experience bullets highlight data evaluation/compliance, with omitted master pointers and suggested upgrades available.
    6. AI Polish endpoint leverages JD & Profile context and returns upgraded, non-identical text.
    """
    analyst_profile = {
        "profile": {
            "full_name": "Rohit Singh",
            "email": "rsingh.py@gmail.com",
            "phone": "+91-7409210904",
            "location": "Bengaluru, India",
            "headline": "Full-Stack Software Engineer & Distributed Systems Developer",
            "summary": "Full-Stack Software Developer passionate about microservices, FastAPI, and React."
        },
        "educations": [
            {
                "institution": "Graphic Era Hill University",
                "degree": "BCA",
                "specialization": "Computer Applications",
                "start_date": "2021",
                "end_date": "2024",
                "status": "Completed",
                "grade": "8.9 CGPA"
            }
        ],
        "experiences": [
            {
                "company": "Tech Mahindra",
                "job_title": "Associate Analyst",
                "location": "Bengaluru",
                "start_date": "Jan 2023",
                "end_date": "Present",
                "bullets": [
                    "Evaluated high-volume transaction datasets to identify statistical risk anomalies.",
                    "Collaborated with cross-functional compliance stakeholders to optimize reporting accuracy.",
                    "Configured microservice APIs using Python and Docker on cloud infrastructure.",
                    "Documented findings and compliance metrics for executive auditing."
                ],
                "technologies": ["Python", "SQL", "Excel"]
            }
        ],
        "projects": [
            {
                "name": "Autonomous Risk Agent",
                "description": "LangChain-based data extraction and risk anomaly detection pipeline.",
                "technologies": ["Python", "LangChain", "SQL", "Risk Analysis"],
                "project_url": "",
                "repository_url": "https://github.com/RohitSingh-04/Autonomous-Risk-Agent",
                "bullets": ["Evaluated unstructured datasets to classify compliance risk."]
            },
            {
                "name": "Musivan (Cloud Deployment)",
                "description": "Scalable audio streaming architecture on AWS EC2.",
                "technologies": ["Django", "PostgreSQL", "Docker", "AWS EC2"],
                "project_url": "https://musivan-frontend.vercel.app",
                "repository_url": "https://github.com/RohitSingh-04/musivan-backend",
                "bullets": ["Containerized microservices using Docker on AWS EC2."]
            }
        ],
        "skills": [
            {"name": "Python", "category": "Languages"},
            {"name": "SQL", "category": "Languages"},
            {"name": "Excel", "category": "Tools"},
            {"name": "Risk Analysis", "category": "Technical"},
            {"name": "Fraud Detection", "category": "Technical"},
            {"name": "Stakeholder Communication", "category": "Soft Skills"},
            {"name": "Critical Thinking", "category": "Soft Skills"},
            {"name": "FastAPI", "category": "Frameworks"},
            {"name": "Django", "category": "Frameworks"},
            {"name": "Docker", "category": "Tools"},
            {"name": "WordPress", "category": "Tools"}
        ],
        "certifications": [
            {"name": "AML & KYC Compliance Certification", "issuer": "FinTech Institute", "date": "2023"},
            {"name": "Advanced React Web Development", "issuer": "Coursera", "date": "2022"}
        ],
        "achievements": ["Recognized for 99.8% data accuracy in compliance audits"]
    }

    put_resp = client.put("/api/profile", json=analyst_profile)
    assert put_resp.status_code == 200

    gen_req = {
        "company": "Global Logic",
        "position": "Associate Analyst",
        "job_description": (
            "We are hiring an Associate Analyst at Global Logic to conduct risk analysis, transaction evaluation, "
            "and fraud detection. The candidate will evaluate complex data, ensure compliance with regulatory standards, "
            "utilize Excel and SQL for reporting, and communicate findings with cross-functional stakeholders. "
            "Strong critical thinking, attention to detail, and communication skills are essential."
        ),
        "application_date": date.today().isoformat(),
        "template_key": "modern"
    }

    gen_resp = client.post("/api/resumes/generate", json=gen_req)
    assert gen_resp.status_code == 200
    gen_data = gen_resp.json()
    resume_doc = gen_data["structured_content"]
    resume_id = gen_data["resume_id"]
    rationale = gen_data["selection_rationale"]

    # 1. Verify Tailored Headline adapts away from 'Software Engineer'
    headline = resume_doc["header"]["headline"]
    assert "Associate Analyst" in headline or "Analyst" in headline, f"Expected Analyst in headline, got: {headline}"
    assert "Software Developer" not in headline and "Software Engineer" not in headline

    # 2. Verify Tailored Summary focuses on Analyst / Data / Risk domain
    summary = resume_doc["summary"].lower()
    assert any(term in summary for term in ["analyst", "risk", "data", "compliance", "fraud", "evaluation"]), f"Summary not tailored: {summary}"
    assert "full-stack software developer passionate about microservices" not in summary

    # 3. Verify Project Selectivity: Risk Agent kept, Musivan (audio streaming) omitted
    proj_names = [p["name"] for p in resume_doc["projects"]]
    assert "Autonomous Risk Agent" in proj_names
    assert "Musivan (Cloud Deployment)" not in proj_names, "Unrelated streaming project should be omitted for analyst role!"

    # 4. Verify Skills Selectivity: Soft skills & analytical tools prioritized, WordPress/Django omitted
    all_skills = [s for sublist in resume_doc["skills"].values() for s in sublist]
    assert "SQL" in all_skills
    assert "Excel" in all_skills
    assert "Stakeholder Communication" in all_skills or "Critical Thinking" in all_skills
    assert "WordPress" not in all_skills

    # 5. Verify Certifications: AML compliance certification prioritized over React
    cert_names = [c["name"] for c in resume_doc["certifications"]]
    assert any("AML" in c for c in cert_names)

    # 6. Verify Experience Bullets & Rationale
    assert "suggested_bullets" in rationale or "omitted_master_bullets" in rationale

    # 7. Verify AI Polish endpoint
    polish_req = {
        "section": "summary",
        "original_text": resume_doc["summary"],
        "instruction": "Make concise and highlight risk evaluation accuracy",
        "job_description": gen_req["job_description"],
        "company": "Global Logic",
        "position": "Associate Analyst"
    }
    revise_resp = client.post(f"/api/resumes/{resume_id}/revise", json=polish_req)
    assert revise_resp.status_code == 200
    revised = revise_resp.json()["revised_text"]
    assert len(revised) > 10
    assert revised != resume_doc["summary"], "AI Polish should produce an upgraded revision, not identical text!"


def test_relevance_scoring_engine_unit():
    from app.services.relevance_engine import RelevanceScoringEngine

    projects = [
        {"name": "Autonomous Risk Agent", "technologies": ["LangChain", "Local LLMs", "SerpApi", "Python"], "description": "Risk assessment", "bullets": ["Orchestrated agentic workflows."]},
        {"name": "AI Content Creator", "technologies": ["Python", "Prompt Engineering", "LLMs"], "description": "Media generation", "bullets": ["Built prompt pipelines."]},
        {"name": "Musivan", "technologies": ["Django", "PostgreSQL", "Docker", "AWS EC2"], "description": "Cloud streaming backend", "bullets": ["Deployed microservices."]}
    ]

    skills = [
        {"name": "Python", "category": "Languages"},
        {"name": "PHP", "category": "Languages"},
        {"name": "LangChain", "category": "Frameworks"},
        {"name": "Django", "category": "Frameworks"},
        {"name": "PostgreSQL", "category": "Databases"},
        {"name": "Agentic AI", "category": "Technical"},
        {"name": "WordPress", "category": "Tools"}
    ]

    jd_ai = "Seeking Agentic AI Engineer with LangChain, Local LLMs, and Python."
    analysis_ai = JDAnalysisSchema(required_skills=["Python", "LangChain", "Local LLMs", "Agentic AI"], ats_keywords=["SerpApi"])

    # Test Project Selection
    selected_p, p_rats = RelevanceScoringEngine.select_relevant_projects(projects, jd_ai, analysis_ai, max_projects=2)
    selected_names = [p["name"] for p in selected_p]
    assert "Autonomous Risk Agent" in selected_names
    assert "Musivan" not in selected_names
    assert any("OMITTED" in r for k, r in p_rats.items() if "Musivan" in k)

    # Test Skill Selection
    selected_s, s_rat = RelevanceScoringEngine.select_relevant_skills(skills, jd_ai, analysis_ai, selected_p)
    all_s = [s for sub in selected_s.values() for s in sub]
    assert "Python" in all_s
    assert "LangChain" in all_s
    assert "Agentic AI" in all_s
    assert "PHP" not in all_s
    assert "WordPress" not in all_s


def test_resume_export_hyperlinks_in_pdf_and_docx():
    import fitz
    from app.services.export_service import ExportService
    from app.schemas.payloads import (
        StructuredResumeDocument, ResumeHeaderBlock,
        ResumeProjectItem, ResumeEducationItem
    )

    doc = StructuredResumeDocument(
        header=ResumeHeaderBlock(
            full_name="Rohit Singh",
            headline="Agentic AI Engineer",
            email="rsingh.py@gmail.com",
            phone="+91-7409210904",
            location="Bengaluru, India",
            portfolio_url="https://rohiyaa.pythonanywhere.com/about/devinfo/",
            github_url="https://github.com/RohitSingh-04",
            linkedin_url="https://linkedin.com/in/rohiyaa"
        ),
        summary="Specialized in building autonomous agentic AI workflows and scalable backend systems.",
        skills={
            "Languages": ["Python", "SQL"],
            "Technical": ["Agentic AI", "LangChain"]
        },
        projects=[
            ResumeProjectItem(
                name="Autonomous Risk Agent",
                description="Agent-based architecture using LangChain.",
                technologies=["Python", "LangChain", "SerpApi"],
                repository_url="https://github.com/RohitSingh-04/Autonomous-Risk-Agent",
                project_url="",
                bullets=["Automated unstructured data extraction."]
            ),
            ResumeProjectItem(
                name="Musivan (Cloud Deployment)",
                description="Distributed music platform architecture on AWS.",
                technologies=["Django", "PostgreSQL", "Docker", "AWS EC2"],
                repository_url="https://github.com/RohitSingh-04/musivan-backend",
                project_url="https://musivan-frontend.vercel.app",
                bullets=["Containerized services on AWS."]
            )
        ],
        education=[
            ResumeEducationItem(
                id=1,
                institution="Graphic Era Hill University",
                degree="BCA",
                specialization="Computer Applications",
                start_date="2021",
                end_date="2024",
                grade="8.9 CGPA"
            )
        ]
    )

    # 1. Verify PDF Generation & Clickable Hyperlinks
    pdf_bytes = ExportService.render_pdf(doc, template_key="modern")
    assert len(pdf_bytes) > 1000

    fdoc = fitz.open(stream=pdf_bytes, filetype="pdf")
    page = fdoc[0]
    pdf_links = page.get_links()
    extracted_uris = [l.get("uri") for l in pdf_links if l.get("uri")]

    # Assert Email mailto: URL is embedded
    assert "mailto:rsingh.py@gmail.com" in extracted_uris

    # Assert Portfolio URL is embedded
    assert "https://rohiyaa.pythonanywhere.com/about/devinfo/" in extracted_uris

    # Assert Project Repository & Live URLs are embedded
    assert "https://github.com/RohitSingh-04/Autonomous-Risk-Agent" in extracted_uris
    assert "https://github.com/RohitSingh-04/musivan-backend" in extracted_uris
    assert "https://musivan-frontend.vercel.app" in extracted_uris

    # 2. Verify DOCX Generation & Clickable Hyperlinks
    docx_bytes = ExportService.render_docx(doc)
    assert len(docx_bytes) > 1000

    w_doc = Document(io.BytesIO(docx_bytes))
    docx_rels = w_doc.part.rels
    docx_target_uris = [rel.target_ref for rel in docx_rels.values() if rel.is_external]

    assert "mailto:rsingh.py@gmail.com" in docx_target_uris
    assert "https://rohiyaa.pythonanywhere.com/about/devinfo/" in docx_target_uris
    assert "https://github.com/RohitSingh-04/Autonomous-Risk-Agent" in docx_target_uris
    assert "https://github.com/RohitSingh-04/musivan-backend" in docx_target_uris
    assert "https://musivan-frontend.vercel.app" in docx_target_uris


def test_gemini_integration_and_settings():
    import asyncio
    from app.services.gemini_service import gemini_client, normalize_gemini_model, GeminiAIService
    from app.services.ollama_service import is_gemini_active
    from app.core.config import settings

    # 1. Test model normalization
    assert normalize_gemini_model("Gemini 1.5 Flash (Google Cloud)") == "gemini-1.5-flash"
    assert normalize_gemini_model("gemini-1.5-pro") == "gemini-1.5-pro"
    assert normalize_gemini_model("gemini-2.0-flash") == "gemini-2.0-flash"
    assert normalize_gemini_model("Gemini") == "gemini-1.5-flash"

    # 2. Test settings GET endpoint returns Gemini fields
    get_res = client.get("/api/settings")
    assert get_res.status_code == 200
    s_data = get_res.json()
    assert "gemini_api_key" in s_data
    assert "gemini_model" in s_data
    assert "llm_provider" in s_data

    # 3. Test settings PATCH endpoint persists Gemini configuration
    patch_res = client.patch("/api/settings", json={
        "default_model": "gemini-1.5-flash",
        "gemini_api_key": "AIzaSyTestMockKey12345",
        "gemini_model": "gemini-1.5-flash"
    })
    assert patch_res.status_code == 200
    updated_s = patch_res.json()
    assert updated_s["default_model"] == "gemini-1.5-flash"
    assert updated_s["gemini_api_key"] == "AIzaSyTestMockKey12345"
    assert is_gemini_active() is True

    # 4. Test Gemini connection testing endpoint
    # Missing key
    test_missing = client.post("/api/settings/gemini/test-connection", json={"api_key": ""})
    assert test_missing.status_code == 200
    assert test_missing.json()["status"] == "error"

    # Mock invalid key test
    test_invalid = client.post("/api/settings/gemini/test-connection", json={"api_key": "invalid_key_xyz"})
    assert test_invalid.status_code == 200
    assert test_invalid.json()["status"] == "error"

    # 5. Test list Gemini models endpoint
    models_res = client.get("/api/settings/gemini/models")
    assert models_res.status_code == 200
    models_data = models_res.json()
    assert len(models_data["models"]) >= 2
    assert "gemini-1.5-flash" in models_data["models"]

    # 6. Test GeminiAIService deterministic fallbacks if offline / simulated
    analysis = asyncio.run(GeminiAIService.analyze_jd("Looking for a Python and FastAPI backend specialist."))
    assert "Python" in analysis.required_skills or "FastAPI" in analysis.required_skills

    # 7. Reset settings back to Ollama default to preserve isolation
    client.patch("/api/settings", json={
        "default_model": "llama3.2:3b",
        "llm_provider": "ollama"
    })
    assert is_gemini_active() is False


def test_profile_generate_summary():
    """Verify POST /api/profile/generate-summary endpoint synthesizes factual summary from profile data."""
    # 1. Test with direct payload
    custom_profile_payload = {
        "profile": {
            "full_name": "Rohit Singh",
            "headline": "Lead AI & Distributed Systems Architect",
            "location": "Bengaluru, India"
        },
        "skills": [
            {"name": "Python", "category": "Languages"},
            {"name": "LangChain", "category": "Frameworks"},
            {"name": "PostgreSQL", "category": "Databases"},
            {"name": "Docker", "category": "Tools"}
        ],
        "projects": [
            {
                "name": "Autonomous Agent Platform",
                "description": "Multi-agent autonomous decision engine",
                "technologies": ["Python", "LangChain"]
            }
        ],
        "experiences": [
            {
                "company": "Tech Mahindra",
                "job_title": "Senior Solutions Architect",
                "start_date": "2023",
                "end_date": "Present",
                "bullets": ["Led distributed AI pipeline engineering."]
            }
        ]
    }

    res = client.post("/api/profile/generate-summary", json=custom_profile_payload)
    assert res.status_code == 200
    data = res.json()
    assert "summary" in data
    summary = data["summary"]
    assert isinstance(summary, str) and len(summary) > 20
    # Confirm it draws upon the real profile elements
    assert "AI" in summary or "Architect" in summary or "Python" in summary or "Systems" in summary

    # 2. Test pulling automatically from stored DB profile (empty payload)
    res_db = client.post("/api/profile/generate-summary", json={})
    assert res_db.status_code == 200
    db_data = res_db.json()
    assert "summary" in db_data
    assert isinstance(db_data["summary"], str) and len(db_data["summary"]) > 0


def test_ai_polish_with_context_and_export_sync():
    """Verify AI Polish accepts JD & Profile context, and export endpoints sync exact document with certifications."""
    # 1. Fetch an existing resume or generate one
    apps = client.get("/api/applications").json()
    assert len(apps) > 0
    resume_id = apps[0]["resume_id"]
    assert resume_id is not None

    # 2. Test AI Polish with full context (JD, company, position, profile_context)
    polish_payload = {
        "section": "summary",
        "original_text": "Software developer proficient in backend systems.",
        "instruction": "Tailor strictly for high-throughput AI infrastructure and emphasize FastAPI and LangChain",
        "job_description": "We are seeking an AI Infrastructure Engineer experienced in FastAPI, Python, and LangChain.",
        "company": "DeepAgent Labs",
        "position": "AI Infrastructure Engineer",
        "profile_context": {
            "headline": "Lead AI & Distributed Systems Architect",
            "skills": {"Languages": ["Python"], "Frameworks": ["FastAPI", "LangChain"]},
            "projects": ["Autonomous Risk Agent"]
        }
    }
    polish_res = client.post(f"/api/resumes/{resume_id}/revise", json=polish_payload)
    assert polish_res.status_code == 200
    revised_text = polish_res.json()["revised_text"]
    assert isinstance(revised_text, str) and len(revised_text) > 10

    # 3. Test exact export sync: POST to export endpoint with updated document including certifications
    current_doc = client.get(f"/api/resumes/{resume_id}").json()["structured_content"]
    current_doc["certifications"] = [
        {"name": "AWS Certified Solutions Architect", "issuer": "Amazon Web Services", "date": "2024", "credential_url": "https://aws.amazon.com"}
    ]
    current_doc["skills"]["Emerging AI"] = ["DeepSeek", "Local LLMs", "Ollama"]

    # Export PDF with body
    export_pdf_resp = client.post(f"/api/resumes/{resume_id}/export/pdf", json=current_doc)
    assert export_pdf_resp.status_code == 200
    assert export_pdf_resp.headers["content-type"] == "application/pdf"
    assert len(export_pdf_resp.content) > 1000

    # Export DOCX with body
    export_docx_resp = client.post(f"/api/resumes/{resume_id}/export/docx", json=current_doc)
    assert export_docx_resp.status_code == 200
    assert "wordprocessingml" in export_docx_resp.headers["content-type"]
    assert len(export_docx_resp.content) > 1000

    # Verify DOCX content includes the certification
    w_doc = Document(io.BytesIO(export_docx_resp.content))
    docx_text = "\n".join([p.text for p in w_doc.paragraphs])
    assert "AWS Certified Solutions Architect" in docx_text
    assert "Amazon Web Services" in docx_text
    assert "CERTIFICATIONS" in docx_text

    # Verify subsequent GET export also has the synced content
    get_pdf_resp = client.get(f"/api/resumes/{resume_id}/export/pdf")
    assert get_pdf_resp.status_code == 200
    assert len(get_pdf_resp.content) > 1000






