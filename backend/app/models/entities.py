from sqlalchemy import (
    Column, Integer, String, Text, Boolean, Date, DateTime, 
    ForeignKey, JSON, Index
)
from sqlalchemy.orm import relationship
from datetime import datetime, date
from app.database.connection import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False, default="Local User")
    email = Column(String(150), unique=True, index=True, default="user@local.dev")
    hashed_password = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    profile = relationship("UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    educations = relationship("Education", back_populates="user", cascade="all, delete-orphan")
    experiences = relationship("Experience", back_populates="user", cascade="all, delete-orphan")
    projects = relationship("Project", back_populates="user", cascade="all, delete-orphan")
    skills = relationship("Skill", back_populates="user", cascade="all, delete-orphan")
    certifications = relationship("Certification", back_populates="user", cascade="all, delete-orphan")
    achievements = relationship("Achievement", back_populates="user", cascade="all, delete-orphan")
    applications = relationship("JobApplication", back_populates="user", cascade="all, delete-orphan")
    resumes = relationship("Resume", back_populates="user", cascade="all, delete-orphan")
    events = relationship("ActivityEvent", back_populates="user", cascade="all, delete-orphan")

class UserProfile(Base):
    __tablename__ = "user_profiles"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    full_name = Column(String(150), default="")
    email = Column(String(150), default="")
    phone = Column(String(50), default="")
    location = Column(String(150), default="")
    headline = Column(String(250), default="")
    linkedin_url = Column(String(255), default="")
    github_url = Column(String(255), default="")
    portfolio_url = Column(String(255), default="")
    summary = Column(Text, default="")
    career_objective = Column(Text, default="")
    preferred_roles = Column(JSON, default=list)
    preferred_industries = Column(JSON, default=list)
    years_of_experience = Column(String(50), default="0")
    preferences_json = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="profile")

class Education(Base):
    __tablename__ = "educations"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    institution = Column(String(200), nullable=False)
    degree = Column(String(150), nullable=False)
    specialization = Column(String(150), default="")
    start_date = Column(String(50), default="")
    end_date = Column(String(50), default="")
    expected_graduation_year = Column(Integer, nullable=True)
    status = Column(String(50), default="Completed")  # Completed, Ongoing
    grade = Column(String(50), default="")
    coursework = Column(JSON, default=list)
    achievements = Column(JSON, default=list)
    display_order = Column(Integer, default=0)

    user = relationship("User", back_populates="educations")

class Experience(Base):
    __tablename__ = "experiences"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    company = Column(String(150), nullable=False)
    job_title = Column(String(150), nullable=False)
    employment_type = Column(String(50), default="Full-time")
    location = Column(String(100), default="")
    start_date = Column(String(50), nullable=False)
    end_date = Column(String(50), default="Present")
    is_current = Column(Boolean, default=False)
    responsibilities = Column(JSON, default=list)
    achievements = Column(JSON, default=list)
    technologies = Column(JSON, default=list)
    quantifiable_impact = Column(Text, default="")
    display_order = Column(Integer, default=0)

    user = relationship("User", back_populates="experiences")

class Project(Base):
    __tablename__ = "projects"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(150), nullable=False)
    description = Column(Text, nullable=False)
    technologies = Column(JSON, default=list)
    start_date = Column(String(50), default="")
    end_date = Column(String(50), default="")
    project_url = Column(String(255), default="")
    repository_url = Column(String(255), default="")
    key_features = Column(JSON, default=list)
    technical_achievements = Column(JSON, default=list)
    metrics = Column(String(255), default="")
    is_github_imported = Column(Boolean, default=False)
    display_order = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="projects")

class Skill(Base):
    __tablename__ = "skills"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    category = Column(String(100), nullable=False)  # Languages, Frameworks, Databases, Tools, Cloud, Other, Soft
    proficiency = Column(String(50), default="")
    display_order = Column(Integer, default=0)

    user = relationship("User", back_populates="skills")

class Certification(Base):
    __tablename__ = "certifications"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    issuer = Column(String(150), nullable=False)
    issue_date = Column(String(50), default="")
    expiry_date = Column(String(50), default="")
    credential_id = Column(String(100), default="")
    credential_url = Column(String(255), default="")
    display_order = Column(Integer, default=0)

    user = relationship("User", back_populates="certifications")

class Achievement(Base):
    __tablename__ = "achievements"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    section_type = Column(String(50), default="Award")  # Award, Publication, Leadership, Volunteer, Extracurricular
    title = Column(String(200), nullable=False)
    date = Column(String(50), default="")
    description = Column(Text, default="")

    user = relationship("User", back_populates="achievements")

class JobApplication(Base):
    __tablename__ = "job_applications"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    company = Column(String(150), nullable=False, index=True)
    position = Column(String(150), nullable=False, index=True)
    job_description = Column(Text, nullable=False)
    jd_analysis_json = Column(JSON, default=dict)
    job_url = Column(String(500), default="")
    location = Column(String(150), default="")
    employment_type = Column(String(50), default="Full-time")
    application_date = Column(Date, nullable=False, default=date.today, index=True)
    status = Column(String(50), nullable=False, default="Draft", index=True)
    # Statuses: Draft, Ready to Apply, Applied, Assessment, Interview, Offer, Rejected, Withdrawn
    applied_at = Column(Date, nullable=True)
    notes = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="applications")
    resumes = relationship("Resume", back_populates="application", cascade="all, delete-orphan")

class Resume(Base):
    __tablename__ = "resumes"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    job_application_id = Column(Integer, ForeignKey("job_applications.id"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    structured_content_json = Column(JSON, nullable=False)
    selection_rationale_json = Column(JSON, default=dict)
    revision_history_json = Column(JSON, default=list)
    template_key = Column(String(50), nullable=False, default="technical")
    layout_config_json = Column(JSON, default=dict)
    version = Column(Integer, default=1)
    generation_status = Column(String(50), default="Completed")
    generated_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="resumes")
    application = relationship("JobApplication", back_populates="resumes")

class ResumeTemplate(Base):
    __tablename__ = "resume_templates"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    template_key = Column(String(50), unique=True, nullable=False, index=True)
    description = Column(String(255), default="")
    configuration_json = Column(JSON, default=dict)
    is_active = Column(Boolean, default=True)

class ActivityEvent(Base):
    __tablename__ = "activity_events"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    job_application_id = Column(Integer, ForeignKey("job_applications.id", ondelete="SET NULL"), nullable=True)
    event_type = Column(String(50), nullable=False)  # RESUME_GENERATED, APPLICATION_SUBMITTED
    event_date = Column(Date, nullable=False, default=date.today)
    metadata_json = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="events")
    __table_args__ = (
        Index("idx_event_user_date_type", "user_id", "event_date", "event_type"),
    )

class GitHubRepository(Base):
    __tablename__ = "github_repositories"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    repository_id = Column(String(100), unique=True, nullable=False)
    repository_name = Column(String(150), nullable=False)
    description = Column(Text, default="")
    repository_url = Column(String(255), nullable=False)
    languages = Column(JSON, default=list)
    topics = Column(JSON, default=list)
    stars = Column(Integer, default=0)
    forks = Column(Integer, default=0)
    readme_excerpt = Column(Text, default="")
    last_synced_at = Column(DateTime, default=datetime.utcnow)

class SystemSetting(Base):
    __tablename__ = "system_settings"
    id = Column(Integer, primary_key=True)
    key = Column(String(100), unique=True, nullable=False)
    value_json = Column(JSON, nullable=False)