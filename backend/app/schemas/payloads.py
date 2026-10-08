from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import date, datetime

# --- JD Analysis Structured Schema ---
class JDAnalysisSchema(BaseModel):
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    responsibilities: List[str] = Field(default_factory=list)
    experience_requirements: str = ""
    educational_qualifications: List[str] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    seniority_level: str = "Entry/Mid"
    employment_type: str = "Full-time"
    ats_keywords: List[str] = Field(default_factory=list)
    target_graduation_years: List[int] = Field(default_factory=list)
    is_internship: bool = False

# --- Canonical Structured Resume Document (Stored & Rendered across all templates) ---
class ResumeHeaderBlock(BaseModel):
    full_name: str
    headline: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin_url: str = ""
    github_url: str = ""
    portfolio_url: str = ""

class ResumeExperienceItem(BaseModel):
    id: Optional[int] = None
    company: str
    job_title: str
    location: str = ""
    start_date: str
    end_date: str
    bullets: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)

class ResumeProjectItem(BaseModel):
    id: Optional[int] = None
    name: str
    description: str
    technologies: List[str] = Field(default_factory=list)
    project_url: str = ""
    repository_url: str = ""
    bullets: List[str] = Field(default_factory=list)
    relevance_score: int = 85

class ResumeEducationItem(BaseModel):
    id: Optional[int] = None
    institution: str
    degree: str
    specialization: str = ""
    start_date: str = ""
    end_date: str = ""
    grade: str = ""
    status: str = "Completed"
    highlights: List[str] = Field(default_factory=list)

class ResumeCertificationItem(BaseModel):
    id: Optional[int] = None
    name: str
    issuer: str
    date: str = ""
    credential_url: str = ""

class StructuredResumeDocument(BaseModel):
    header: ResumeHeaderBlock
    summary: str = ""
    skills: Dict[str, List[str]] = Field(default_factory=dict)
    experience: List[ResumeExperienceItem] = Field(default_factory=list)
    projects: List[ResumeProjectItem] = Field(default_factory=list)
    education: List[ResumeEducationItem] = Field(default_factory=list)
    certifications: List[ResumeCertificationItem] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    section_order: List[str] = Field(
        default_factory=lambda: [
            "summary", "skills", "experience", "projects", "education", "certifications", "achievements"
        ]
    )

class TailoredGenerationOutput(BaseModel):
    resume_content: StructuredResumeDocument
    selection_rationale: Dict[str, Any] = Field(default_factory=dict)

# --- API Request/Response Models ---
class GenerateResumeRequest(BaseModel):
    company: str = Field(..., min_length=1)
    position: str = Field(..., min_length=1)
    job_description: str = Field(..., min_length=20)
    application_date: date
    job_url: Optional[str] = ""
    location: Optional[str] = ""
    employment_type: Optional[str] = "Full-time"
    notes: Optional[str] = ""
    template_key: str = "technical"
    include_ongoing_education_override: Optional[bool] = None

class TemplateSwitchRequest(BaseModel):
    template_key: str
    layout_config: Optional[Dict[str, Any]] = None

class AIEditRequest(BaseModel):
    section: str
    original_text: str
    instruction: str  # e.g., "Make concise", "Emphasize technical impact"
    job_description: Optional[str] = None
    company: Optional[str] = None
    position: Optional[str] = None
    profile_context: Optional[Dict[str, Any]] = None
