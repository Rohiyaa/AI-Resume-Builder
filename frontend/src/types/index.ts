import { StructuredResume } from "../components/TemplateRenderer";
import { HeatmapCell } from "../components/Heatmap";

export interface MasterProfileResponse {
  profile: {
    full_name: string;
    email: string;
    phone: string;
    location: string;
    headline: string;
    linkedin_url: string;
    github_url: string;
    portfolio_url: string;
    summary: string;
  };
  educations: Array<{
    id?: number;
    institution: string;
    degree: string;
    specialization: string;
    start_date: string;
    end_date: string;
    expected_graduation_year?: number | null;
    status: string;
    grade: string;
  }>;
  experiences: Array<{
    id?: number;
    company: string;
    job_title: string;
    location: string;
    start_date: string;
    end_date: string;
    bullets: string[];
    technologies: string[];
  }>;
  projects: Array<{
    id?: number;
    name: string;
    description: string;
    technologies: string[];
    project_url: string;
    repository_url: string;
    bullets: string[];
  }>;
  skills: Array<{
    id?: number;
    name: string;
    category: string;
  }>;
  certifications: Array<{
    id?: number;
    name: string;
    issuer: string;
    date: string;
    credential_url: string;
  }>;
  achievements: Array<{
    id?: number;
    title: string;
    section_type: string;
  }>;
  completeness: {
    missing_fields: string[];
    score: number;
  };
}

export interface ApplicationRecord {
  id: number;
  company: string;
  position: string;
  application_date: string;
  status: string;
  job_url: string;
  notes: string;
  resume_id: number | null;
  resume_version: number;
  template_key: string;
  updated_at: string;
}

export interface AnalyticsSummary {
  total_resumes_generated: number;
  total_applications_submitted: number;
  applications_today: number;
  applications_this_week: number;
  applications_this_month: number;
  unique_companies: number;
  most_targeted_role: string;
  most_used_template: string;
  status_breakdown: Record<string, number>;
}

export interface StreakResponse {
  mode: "applications" | "generations";
  current_streak: number;
  longest_streak: number;
  total_active_days: number;
  total_activity: number;
  cells: HeatmapCell[];
}

export interface TemplateOption {
  key: string;
  name: string;
  desc: string;
}

export interface GitHubRepoItem {
  repository_id: string;
  name: string;
  description: string;
  html_url: string;
  language: string;
  topics: string[];
  stars: number;
  forks?: number;
  is_fork?: boolean;
  updated_at?: string;
}

export interface GenerateResumeResponse {
  resume_id: number;
  application_id: number;
  template_key: string;
  jd_analysis: {
    required_skills: string[];
    preferred_skills: string[];
    ats_keywords: string[];
    target_graduation_years: number[];
    is_internship: boolean;
    seniority_level: string;
  };
  selection_rationale: Record<string, string>;
  structured_content: StructuredResume;
}
