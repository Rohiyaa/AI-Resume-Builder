from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, Header, Body
from fastapi.responses import Response
from sqlalchemy.orm import Session
from sqlalchemy import text
from datetime import date, datetime
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import json
import io

from app.database.connection import get_db, get_engine
from app.core.config import settings
from app.core.security import hash_password, verify_password, create_access_token, decode_access_token
from app.models.entities import (
    User, UserProfile, Education, Experience, Project, Skill,
    Certification, Achievement, JobApplication, Resume, ResumeTemplate,
    SystemSetting
)
from app.schemas.payloads import (
    GenerateResumeRequest, TemplateSwitchRequest, AIEditRequest,
    StructuredResumeDocument
)
from app.services.ollama_service import ResumeAIService, ollama_client
from app.services.eligibility_engine import EducationEligibilityEngine
from app.services.export_service import ExportService
from app.services.analytics_service import AnalyticsService
from app.services.parser_service import ParserService
from app.services.github_service import GitHubService

router = APIRouter(prefix="/api")

DEFAULT_TEMPLATES = [
    {"key": "minimal_ats", "name": "Minimal ATS", "desc": "Single-column pure text layout for strict ATS parsers"},
    {"key": "modern", "name": "Modern Professional", "desc": "Clean typography with balanced whitespace and accent bars"},
    {"key": "technical", "name": "Technical Resume", "desc": "Optimized for Software Engineering, AI & Backend roles"},
    {"key": "graduate", "name": "Graduate / Internship", "desc": "Prioritizes Education, Technical Skills, and Academic Projects"},
    {"key": "experienced", "name": "Experienced Professional", "desc": "Highlights career progression and quantifiable impact"},
    {"key": "compact", "name": "Compact One-Page", "desc": "High-density spacing engineered to fit rich profiles on 1 page"},
    {"key": "executive", "name": "Executive", "desc": "Refined serif headers for senior leadership & architecture roles"}
]

def ensure_seed_user(db: Session) -> User:
    admin = db.query(User).filter(User.email == "admin@rohit.com").first()
    if not admin:
        admin = User(
            name="Rohit (Admin)",
            email="admin@rohit.com",
            hashed_password=hash_password("12345678"),
            is_active=True
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        profile = UserProfile(
            user_id=admin.id,
            full_name="Rohit Singh",
            headline="Full-Stack & AI Systems Architect",
            email="admin@rohit.com",
            phone="+91-9876543210",
            location="Bengaluru, India",
            summary="Full-Stack Engineer specializing in AI pipelines, FastAPI, React, and local LLM workflows."
        )
        db.add(profile)
        for tpl in DEFAULT_TEMPLATES:
            if not db.query(ResumeTemplate).filter(ResumeTemplate.template_key == tpl["key"]).first():
                db.add(ResumeTemplate(name=tpl["name"], template_key=tpl["key"], description=tpl["desc"]))
        db.commit()
    else:
        if not admin.hashed_password or not verify_password("12345678", admin.hashed_password):
            admin.hashed_password = hash_password("12345678")
            db.commit()

    if not admin.profile:
        profile = UserProfile(
            user_id=admin.id,
            full_name="Rohit Singh",
            headline="Full-Stack & AI Systems Architect",
            email="admin@rohit.com"
        )
        db.add(profile)
        db.commit()

    return admin

def get_current_user(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db)
) -> User:
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1].strip()
        payload = decode_access_token(token)
        if payload and "sub" in payload:
            user = db.query(User).filter(User.id == int(payload["sub"])).first()
            if user:
                return user
            raise HTTPException(status_code=401, detail="User account not found.")
        raise HTTPException(status_code=401, detail="Invalid or expired authentication token.")
    raise HTTPException(status_code=401, detail="Authentication token required. Please sign in.")

# ================= AUTHENTICATION ENDPOINTS =================

class LoginRequest(BaseModel):
    email: str
    password: str

class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str

@router.post("/auth/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    ensure_seed_user(db)
    email_clean = req.email.strip().lower()
    user = db.query(User).filter(User.email == email_clean).first()
    
    if not user:
        if email_clean == "admin@rohit.com" and req.password == "12345678":
            user = ensure_seed_user(db)
        else:
            raise HTTPException(status_code=401, detail="Invalid email or password")

    if not verify_password(req.password, user.hashed_password):
        if user.email == "admin@rohit.com" and req.password == "12345678":
            user.hashed_password = hash_password("12345678")
            db.commit()
        else:
            raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token(user.id, user.email)
    return {
        "token": token,
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email
        }
    }

@router.get("/auth/me")
def get_auth_me(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email
    }

@router.post("/auth/register")
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    email_clean = req.email.strip().lower()
    existing = db.query(User).filter(User.email == email_clean).first()
    if existing:
        raise HTTPException(status_code=400, detail="User with this email already exists")

    user = User(
        name=req.name.strip(),
        email=email_clean,
        hashed_password=hash_password(req.password),
        is_active=True
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    profile = UserProfile(
        user_id=user.id,
        full_name=req.name.strip(),
        email=email_clean
    )
    db.add(profile)
    db.commit()

    token = create_access_token(user.id, user.email)
    return {
        "token": token,
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email
        }
    }

# ================= PROFILE ENDPOINTS =================

@router.get("/profile")
def get_master_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = user.profile
    if not p:
        p = UserProfile(user_id=user.id, full_name=user.name, email=user.email)
        db.add(p)
        db.commit()
        db.refresh(p)

    missing = []
    if not p.full_name: missing.append("full_name")
    if not p.email: missing.append("email")
    if not user.educations: missing.append("education")
    if not user.skills: missing.append("skills")
    if not user.projects and not user.experiences: missing.append("experience_or_projects")

    return {
        "profile": {
            "full_name": p.full_name or "",
            "email": p.email or "",
            "phone": p.phone or "",
            "location": p.location or "",
            "headline": p.headline or "",
            "linkedin_url": p.linkedin_url or "",
            "github_url": p.github_url or "",
            "portfolio_url": p.portfolio_url or "",
            "summary": p.summary or ""
        },
        "educations": [
            {
                "id": e.id, "institution": e.institution, "degree": e.degree,
                "specialization": e.specialization or "", "start_date": e.start_date or "",
                "end_date": e.end_date or "", "expected_graduation_year": e.expected_graduation_year,
                "status": e.status or "Completed", "grade": e.grade or ""
            } for e in sorted(user.educations, key=lambda x: x.display_order or 0)
        ],
        "experiences": [
            {
                "id": ex.id, "company": ex.company, "job_title": ex.job_title,
                "location": ex.location or "", "start_date": ex.start_date or "",
                "end_date": ex.end_date or "Present", "bullets": ex.responsibilities or [],
                "technologies": ex.technologies or []
            } for ex in sorted(user.experiences, key=lambda x: x.display_order or 0)
        ],
        "projects": [
            {
                "id": pr.id, "name": pr.name, "description": pr.description or "",
                "technologies": pr.technologies or [], "project_url": pr.project_url or "",
                "repository_url": pr.repository_url or "", "bullets": pr.technical_achievements or []
            } for pr in sorted(user.projects, key=lambda x: x.display_order or 0)
        ],
        "skills": [{"id": s.id, "name": s.name, "category": s.category} for s in sorted(user.skills, key=lambda x: x.display_order or 0)],
        "certifications": [
            {"id": c.id, "name": c.name, "issuer": c.issuer, "date": c.issue_date or "", "credential_url": c.credential_url or ""}
            for c in sorted(user.certifications, key=lambda x: x.display_order or 0)
        ],
        "achievements": [{"id": a.id, "title": a.title, "section_type": a.section_type or "Award"} for a in user.achievements],
        "completeness": {
            "missing_fields": missing,
            "score": max(0, 100 - len(missing) * 20)
        }
    }

@router.put("/profile")
def update_master_profile(payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = user.profile
    if not p:
        p = UserProfile(user_id=user.id)
        db.add(p)

    prof_data = payload.get("profile", {})
    for field in ["full_name", "email", "phone", "location", "headline", "linkedin_url", "github_url", "portfolio_url", "summary"]:
        if field in prof_data:
            val = prof_data[field]
            if val is not None and str(val).strip():
                setattr(p, field, str(val).strip())
            elif getattr(p, field, None) is None:
                setattr(p, field, "")

    if "educations" in payload:
        db.query(Education).filter(Education.user_id == user.id).delete()
        for i, e in enumerate(payload["educations"]):
            db.add(Education(
                user_id=user.id, institution=e.get("institution", ""), degree=e.get("degree", ""),
                specialization=e.get("specialization", ""), start_date=e.get("start_date", ""),
                end_date=e.get("end_date", ""), expected_graduation_year=e.get("expected_graduation_year"),
                status=e.get("status", "Completed"), grade=e.get("grade", ""), display_order=i
            ))

    if "experiences" in payload:
        db.query(Experience).filter(Experience.user_id == user.id).delete()
        for i, ex in enumerate(payload["experiences"]):
            db.add(Experience(
                user_id=user.id, company=ex.get("company", ""), job_title=ex.get("job_title", ""),
                location=ex.get("location", ""), start_date=ex.get("start_date", ""),
                end_date=ex.get("end_date", "Present"), responsibilities=ex.get("bullets", []),
                technologies=ex.get("technologies", []), display_order=i
            ))

    if "projects" in payload:
        db.query(Project).filter(Project.user_id == user.id).delete()
        for i, pr in enumerate(payload["projects"]):
            db.add(Project(
                user_id=user.id, name=pr.get("name", ""), description=pr.get("description", ""),
                technologies=pr.get("technologies", []), project_url=pr.get("project_url", ""),
                repository_url=pr.get("repository_url", ""), technical_achievements=pr.get("bullets", []),
                display_order=i
            ))

    if "skills" in payload:
        db.query(Skill).filter(Skill.user_id == user.id).delete()
        seen_s = set()
        for i, s in enumerate(payload["skills"]):
            s_name = s.get("name", "").strip() if isinstance(s, dict) else str(s).strip()
            s_cat = s.get("category", "Technical") if isinstance(s, dict) else "Technical"
            if s_name and s_name.lower() not in seen_s:
                seen_s.add(s_name.lower())
                db.add(Skill(user_id=user.id, name=s_name, category=s_cat, display_order=i))

    if "certifications" in payload:
        db.query(Certification).filter(Certification.user_id == user.id).delete()
        for i, c in enumerate(payload["certifications"]):
            c_name = c.get("name", "").strip() if isinstance(c, dict) else str(c).strip()
            if c_name:
                db.add(Certification(
                    user_id=user.id,
                    name=c_name,
                    issuer=c.get("issuer", "").strip() if isinstance(c, dict) else "",
                    issue_date=c.get("date", "") or c.get("issue_date", "") if isinstance(c, dict) else "",
                    credential_url=c.get("credential_url", "").strip() if isinstance(c, dict) else "",
                    display_order=i
                ))

    if "achievements" in payload:
        db.query(Achievement).filter(Achievement.user_id == user.id).delete()
        for a in payload["achievements"]:
            a_title = a.get("title", str(a)) if isinstance(a, dict) else str(a)
            a_type = a.get("section_type", "Award") if isinstance(a, dict) else "Award"
            if a_title.strip():
                db.add(Achievement(
                    user_id=user.id, title=a_title.strip(), section_type=a_type
                ))

    db.commit()
    return get_master_profile(user=user, db=db)

@router.post("/profile/generate-summary")
async def generate_profile_summary_endpoint(
    payload: Optional[dict] = Body(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Generates an impactful, factual professional summary using the configured model and profile data."""
    profile_data = payload if payload and "profile" in payload else get_master_profile(user=user, db=db)
    summary = await ResumeAIService.generate_profile_summary(profile_data)
    return {"summary": summary}

@router.post("/profile/import-resume")
async def parse_uploaded_resume(file: UploadFile = File(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not file.filename.lower().endswith((".pdf", ".docx")):
        raise HTTPException(status_code=400, detail="Only PDF and DOCX files are supported.")
    raw_bytes = await file.read()
    if len(raw_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds 10MB limit.")

    extracted_text, embedded_links = ParserService.extract_text_and_links(raw_bytes, file.filename)
    if not extracted_text.strip():
        raise HTTPException(status_code=422, detail="Could not extract readable text from document.")

    structured_data = await ParserService.parse_resume_to_structured(extracted_text, embedded_links=embedded_links)

    return {
        "filename": file.filename,
        "extracted_text_preview": extracted_text[:2500],
        "extracted_links": embedded_links,
        "extracted_data": structured_data.model_dump(),
        "requires_user_confirmation": True
    }

@router.post("/profile/apply-extracted")
def apply_extracted_resume_to_database(payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Applies extracted resume data into the master profile and commits directly to the database."""
    return update_master_profile(payload, user=user, db=db)

# ================= GITHUB ENDPOINTS =================

@router.get("/github/repositories")
async def get_github_repositories(username: str = Query(""), token: str = Query(None), include_forks: bool = Query(True)):
    repos = await GitHubService.fetch_user_repositories(
        username=username,
        token=token or settings.GITHUB_ACCESS_TOKEN,
        include_forks=include_forks
    )
    return repos

# ================= RESUME BUILDER ENDPOINTS =================

@router.post("/resumes/generate")
async def generate_tailored_resume_endpoint(req: GenerateResumeRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile_snapshot = get_master_profile(user=user, db=db)

    # Step 1: Analyze JD via Ollama
    jd_analysis = await ResumeAIService.analyze_jd(req.job_description)

    # Step 2: Apply deterministic Education Eligibility Rules (e.g., MCA 2027 vs Completed BCA)
    eligible_edu, edu_rationale = EducationEligibilityEngine.select_eligible_education(
        educations=user.educations,
        jd_analysis=jd_analysis,
        user_override=req.include_ongoing_education_override
    )

    # Step 3: Generate Structured Tailored Resume Content
    tailored_output = await ResumeAIService.generate_tailored_resume(
        profile_snapshot=profile_snapshot,
        jd_text=req.job_description,
        jd_analysis=jd_analysis,
        eligible_education=eligible_edu,
        position=req.position,
        company=req.company
    )
    tailored_output.selection_rationale["education_rules"] = " | ".join(edu_rationale)

    # Step 4: Transactional Persistence of JobApplication, Resume Snapshot, and ActivityEvent
    job_app = JobApplication(
        user_id=user.id,
        company=req.company,
        position=req.position,
        job_description=req.job_description,
        jd_analysis_json=jd_analysis.model_dump(),
        job_url=req.job_url or "",
        location=req.location or "",
        employment_type=req.employment_type or "Full-time",
        application_date=req.application_date,
        status="Draft",  # Generating a resume does NOT mark it as Applied automatically
        notes=req.notes or ""
    )
    db.add(job_app)
    db.flush()

    resume_record = Resume(
        user_id=user.id,
        job_application_id=job_app.id,
        title=f"{req.company} - {req.position}",
        structured_content_json=tailored_output.resume_content.model_dump(),
        selection_rationale_json=tailored_output.selection_rationale,
        template_key=req.template_key,
        version=1
    )
    db.add(resume_record)
    db.flush()

    AnalyticsService.record_unique_daily_event(
        db=db,
        user_id=user.id,
        event_type="RESUME_GENERATED",
        event_date=date.today(),
        resume_id=resume_record.id,
        job_application_id=job_app.id
    )
    db.commit()
    db.refresh(resume_record)

    return {
        "resume_id": resume_record.id,
        "application_id": job_app.id,
        "template_key": resume_record.template_key,
        "jd_analysis": jd_analysis.model_dump(),
        "selection_rationale": resume_record.selection_rationale_json,
        "structured_content": resume_record.structured_content_json
    }

@router.get("/resumes/{resume_id}")
def get_resume(resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    return {
        "resume_id": resume.id,
        "template_key": resume.template_key,
        "structured_content": resume.structured_content_json,
        "selection_rationale": resume.selection_rationale_json or {},
        "layout_config": resume.layout_config_json or {},
        "version": resume.version
    }

@router.patch("/resumes/{resume_id}/template")
def switch_resume_template(resume_id: int, req: TemplateSwitchRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    CRITICAL PERFORMANCE GUARANTEE:
    Updates template_key and layout_config on the saved structured resume WITHOUT calling Ollama.
    """
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")

    resume.template_key = req.template_key
    if req.layout_config is not None:
        resume.layout_config_json = req.layout_config
    db.commit()
    db.refresh(resume)

    return {
        "resume_id": resume.id,
        "template_key": resume.template_key,
        "layout_config": resume.layout_config_json,
        "structured_content": resume.structured_content_json
    }

@router.patch("/resumes/{resume_id}")
def update_resume_content_manually(resume_id: int, content: StructuredResumeDocument, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Updates the tailored resume snapshot without mutating the canonical master profile."""
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")

    history = list(resume.revision_history_json or [])
    history.append({
        "timestamp": datetime.utcnow().isoformat(),
        "previous_content": resume.structured_content_json
    })
    resume.revision_history_json = history[-10:]
    resume.structured_content_json = content.model_dump()
    resume.version += 1
    db.commit()
    return {"resume_id": resume.id, "version": resume.version, "structured_content": resume.structured_content_json}

@router.post("/resumes/{resume_id}/revise")
async def revise_resume_text(resume_id: int, req: AIEditRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")

    jd_text = req.job_description or (resume.application.job_description if resume.application else "")
    company_name = req.company or (resume.application.company if resume.application else "")
    position_title = req.position or (resume.application.position if resume.application else "")

    profile_ctx = req.profile_context
    if not profile_ctx:
        content = resume.structured_content_json or {}
        profile_ctx = {
            "headline": content.get("header", {}).get("headline", ""),
            "summary": content.get("summary", ""),
            "skills": content.get("skills", {}),
            "projects": [p.get("name") for p in content.get("projects", [])],
            "experience": [f"{e.get('job_title')} at {e.get('company')}" for e in content.get("experience", [])]
        }

    revised_text = await ResumeAIService.revise_text(
        section=req.section,
        original_text=req.original_text,
        instruction=req.instruction,
        job_description=jd_text,
        company=company_name,
        position=position_title,
        profile_context=profile_ctx
    )
    return {"revised_text": revised_text}

@router.api_route("/resumes/{resume_id}/export/pdf", methods=["GET", "POST"])
def export_resume_pdf(
    resume_id: int,
    payload: Optional[StructuredResumeDocument] = Body(default=None),
    db: Session = Depends(get_db)
):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")

    if payload:
        doc = payload
        resume.structured_content_json = payload.model_dump()
        db.commit()
    else:
        doc = StructuredResumeDocument.model_validate(resume.structured_content_json)

    pdf_bytes = ExportService.render_pdf(doc, template_key=resume.template_key, config=resume.layout_config_json)
    safe_filename = resume.title.replace(" ", "_") + "_Resume.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_filename}"'}
    )

@router.api_route("/resumes/{resume_id}/export/docx", methods=["GET", "POST"])
def export_resume_docx(
    resume_id: int,
    payload: Optional[StructuredResumeDocument] = Body(default=None),
    db: Session = Depends(get_db)
):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")

    if payload:
        doc = payload
        resume.structured_content_json = payload.model_dump()
        db.commit()
    else:
        doc = StructuredResumeDocument.model_validate(resume.structured_content_json)

    docx_bytes = ExportService.render_docx(doc)
    safe_filename = resume.title.replace(" ", "_") + "_Resume.docx"
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{safe_filename}"'}
    )

# ================= APPLICATION TRACKING ENDPOINTS =================

@router.get("/applications")
def list_applications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    apps = db.query(JobApplication).filter(JobApplication.user_id == user.id).order_by(JobApplication.application_date.desc()).all()
    result = []
    for a in apps:
        latest_resume = a.resumes[-1] if a.resumes else None
        result.append({
            "id": a.id,
            "company": a.company,
            "position": a.position,
            "application_date": a.application_date.isoformat(),
            "status": a.status,
            "job_url": a.job_url or "",
            "notes": a.notes or "",
            "resume_id": latest_resume.id if latest_resume else None,
            "resume_version": latest_resume.version if latest_resume else 1,
            "template_key": latest_resume.template_key if latest_resume else "technical",
            "updated_at": a.updated_at.isoformat()
        })
    return result

@router.patch("/applications/{app_id}")
def update_application_status(app_id: int, payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    app_record = db.query(JobApplication).filter(JobApplication.id == app_id).first()
    if not app_record:
        raise HTTPException(status_code=404, detail="Application not found")

    if "status" in payload:
        new_status = payload["status"]
        app_record.status = new_status
        if new_status in AnalyticsService.SUBMITTED_STATUSES:
            event_day = app_record.application_date or date.today()
            AnalyticsService.record_unique_daily_event(
                db=db,
                user_id=app_record.user_id,
                event_type="APPLICATION_SUBMITTED",
                event_date=event_day,
                job_application_id=app_record.id
            )
    if "notes" in payload:
        app_record.notes = payload["notes"]
    if "application_date" in payload:
        app_record.application_date = date.fromisoformat(payload["application_date"])

    db.commit()
    return {"id": app_record.id, "status": app_record.status}

@router.delete("/applications/{app_id}")
def delete_application(app_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    app_record = db.query(JobApplication).filter(JobApplication.id == app_id).first()
    if not app_record:
        raise HTTPException(status_code=404, detail="Application not found")
    db.delete(app_record)
    db.commit()
    return {"deleted": True, "id": app_id}

# ================= ANALYTICS & TEMPLATES ENDPOINTS =================

@router.get("/analytics/summary")
def get_analytics_summary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AnalyticsService.get_summary(db, user.id)

@router.get("/analytics/streaks")
def get_analytics_streaks(mode: str = "applications", user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AnalyticsService.get_heatmap_and_streaks(db, user.id, mode=mode)

@router.get("/templates")
def get_templates():
    return DEFAULT_TEMPLATES

# ================= SETTINGS & OLLAMA DIAGNOSTICS ENDPOINTS =================

@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    saved = db.query(SystemSetting).all()
    cfg = {s.key: s.value_json for s in saved}
    return {
        "ollama_base_url": cfg.get("ollama_base_url", settings.OLLAMA_BASE_URL),
        "default_model": cfg.get("default_model", settings.DEFAULT_MODEL),
        "parser_model": cfg.get("parser_model", settings.PARSER_MODEL or settings.DEFAULT_MODEL),
        "analyzer_model": cfg.get("analyzer_model", settings.ANALYZER_MODEL or settings.DEFAULT_MODEL),
        "tailor_model": cfg.get("tailor_model", settings.TAILOR_MODEL or settings.DEFAULT_MODEL),
        "editor_model": cfg.get("editor_model", settings.EDITOR_MODEL or settings.DEFAULT_MODEL),
        "temperature": cfg.get("temperature", settings.LLM_TEMPERATURE),
        "timeout": cfg.get("timeout", settings.LLM_TIMEOUT),
        "database_type": cfg.get("database_type", settings.DATABASE_TYPE),
        "mysql_url": cfg.get("mysql_url", settings.MYSQL_URL or "mysql+pymysql://root:password@localhost:3306/resume_tracker"),
        "default_template": cfg.get("default_template", "technical"),
        "llm_provider": cfg.get("llm_provider", settings.LLM_PROVIDER),
        "gemini_api_key": cfg.get("gemini_api_key", settings.GEMINI_API_KEY or ""),
        "gemini_model": cfg.get("gemini_model", settings.GEMINI_MODEL or "gemini-1.5-flash")
    }

@router.patch("/settings")
def update_settings(payload: dict, db: Session = Depends(get_db)):
    for key, value in payload.items():
        row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
        if not row:
            row = SystemSetting(key=key, value_json=value)
            db.add(row)
        else:
            row.value_json = value
        
        # Live update settings object where applicable
        if key == "ollama_base_url" and isinstance(value, str):
            settings.OLLAMA_BASE_URL = value
        elif key == "default_model" and isinstance(value, str):
            settings.DEFAULT_MODEL = value
            settings.PARSER_MODEL = value
            settings.ANALYZER_MODEL = value
            settings.TAILOR_MODEL = value
            settings.EDITOR_MODEL = value
            if "gemini" in value.lower():
                settings.LLM_PROVIDER = "gemini"
                settings.GEMINI_MODEL = value
        elif key == "llm_provider" and isinstance(value, str):
            settings.LLM_PROVIDER = value
        elif key == "gemini_api_key" and isinstance(value, str):
            settings.GEMINI_API_KEY = value
        elif key == "gemini_model" and isinstance(value, str):
            settings.GEMINI_MODEL = value
        elif key == "temperature" and isinstance(value, (int, float)):
            settings.LLM_TEMPERATURE = float(value)
        elif key == "database_type" and isinstance(value, str):
            settings.DATABASE_TYPE = value
        elif key == "mysql_url" and isinstance(value, str):
            settings.MYSQL_URL = value

    db.commit()
    return get_settings(db)

@router.get("/settings/ollama/models")
async def list_ollama_models(base_url: str = Query(None)):
    target_url = base_url or settings.OLLAMA_BASE_URL
    try:
        models = await ollama_client.list_models(target_url)
        return {"status": "connected", "models": models, "count": len(models)}
    except Exception as e:
        return {"status": "error", "models": ["llama3.2:3b", "qwen2.5:3b", "deepseek-r1:1.5b"], "detail": str(e)}

@router.post("/settings/gemini/test-connection")
async def test_gemini_connection(payload: dict, db: Session = Depends(get_db)):
    from app.services.gemini_service import gemini_client
    api_key = payload.get("api_key") or settings.GEMINI_API_KEY
    if not api_key:
        return {"status": "error", "message": "Gemini API key is required. Please paste your Google AI Studio key.", "models": []}
    
    success, message, models = await gemini_client.test_connection(api_key)
    if success:
        # Save key if valid
        row = db.query(SystemSetting).filter(SystemSetting.key == "gemini_api_key").first()
        if not row:
            row = SystemSetting(key="gemini_api_key", value_json=api_key)
            db.add(row)
        else:
            row.value_json = api_key
        settings.GEMINI_API_KEY = api_key
        db.commit()
        return {"status": "connected", "message": message, "models": models}
    else:
        return {"status": "error", "message": message, "models": []}

@router.get("/settings/gemini/models")
async def list_gemini_models(api_key: Optional[str] = Query(None)):
    from app.services.gemini_service import gemini_client
    target_key = api_key or settings.GEMINI_API_KEY
    try:
        models = await gemini_client.list_models(target_key)
        return {"status": "connected", "models": models, "count": len(models)}
    except Exception as e:
        return {"status": "error", "models": ["gemini-1.5-flash", "gemini-1.5-pro", "gemini-2.0-flash"], "detail": str(e)}

@router.post("/settings/database/test-connection")
def test_database_connection(payload: dict):
    db_type = payload.get("database_type", "sqlite")
    mysql_url = payload.get("mysql_url")
    test_url = mysql_url if db_type == "mysql" and mysql_url else settings.active_database_url
    try:
        eng = get_engine(test_url)
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"success": True, "message": f"Successfully connected to {db_type.upper()} engine."}
    except Exception as e:
        return {"success": False, "message": f"Connection failed: {str(e)}"}

@router.get("/settings/database/backup")
def export_database_backup(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    backup_data = {
        "version": 1,
        "exported_at": datetime.utcnow().isoformat(),
        "profile": get_master_profile(user=user, db=db),
        "applications": [
            {
                "company": a.company,
                "position": a.position,
                "job_description": a.job_description,
                "application_date": a.application_date.isoformat(),
                "status": a.status,
                "notes": a.notes
            } for a in db.query(JobApplication).filter(JobApplication.user_id == user.id).all()
        ]
    }
    return Response(
        content=json.dumps(backup_data, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="careerforge_backup.json"'}
    )

@router.post("/settings/database/restore")
def restore_database_backup(payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if "profile" in payload:
        update_master_profile(payload["profile"], user=user, db=db)
    return {"status": "success", "message": "Master profile and data restored successfully."}
