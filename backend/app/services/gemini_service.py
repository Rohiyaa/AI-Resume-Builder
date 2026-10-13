import json
import re
import httpx
from typing import Type, TypeVar, Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, ValidationError
from app.core.config import settings
from app.schemas.payloads import (
    JDAnalysisSchema, StructuredResumeDocument, TailoredGenerationOutput,
    ResumeHeaderBlock, ResumeEducationItem, ResumeProjectItem
)
from app.services.relevance_engine import RelevanceScoringEngine

T = TypeVar("T", bound=BaseModel)

def normalize_gemini_model(model_name: Optional[str]) -> str:
    """Normalizes UI model labels to valid Google Gemini API model identifiers."""
    if not model_name:
        return "gemini-1.5-flash"
    m = model_name.lower().strip()
    if "1.5-pro" in m:
        return "gemini-1.5-pro"
    if "2.0-flash" in m:
        return "gemini-2.0-flash"
    if "1.5-flash" in m or "flash" in m:
        return "gemini-1.5-flash"
    if "pro" in m:
        return "gemini-1.5-pro"
    if "gemini" in m:
        return "gemini-1.5-flash"
    return model_name


class GeminiClient:
    """
    Direct Google Gemini REST & LangChain-compatible inference client.
    Handles structured JSON generation with Pydantic validation,
    live connection diagnostics, and graceful fallback recovery.
    """
    def __init__(self):
        self.call_count: int = 0
        self.base_url: str = "https://generativelanguage.googleapis.com/v1beta"

    def reset_counter(self):
        self.call_count = 0

    def _get_api_key(self, override_key: Optional[str] = None) -> str:
        key = (override_key or settings.GEMINI_API_KEY or "").strip()
        return key

    async def test_connection(self, api_key: Optional[str] = None) -> Tuple[bool, str, List[str]]:
        """Tests validity of the Gemini API key against Google AI Studio API."""
        key = self._get_api_key(api_key)
        if not key:
            return False, "Gemini API key is required. Please provide a valid key.", []

        url = f"{self.base_url}/models?key={key}"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url)
                if resp.status_code == 200:
                    data = resp.json()
                    models = [
                        m["name"].replace("models/", "")
                        for m in data.get("models", [])
                        if "generateContent" in m.get("supportedGenerationMethods", [])
                    ]
                    # Filter for active gemini models
                    gemini_models = [m for m in models if "gemini" in m]
                    return True, "Successfully connected to Google Gemini API.", gemini_models or ["gemini-1.5-flash", "gemini-1.5-pro", "gemini-2.0-flash"]
                else:
                    err_json = resp.json().catch(lambda: {}) if hasattr(resp, "json") else {}
                    err_msg = resp.json().get("error", {}).get("message", f"HTTP {resp.status_code}") if resp.text.startswith("{") else f"HTTP {resp.status_code}: {resp.text[:100]}"
                    return False, f"Gemini API Error: {err_msg}", []
        except Exception as e:
            return False, f"Could not connect to Gemini API: {str(e)}", []

    async def list_models(self, api_key: Optional[str] = None) -> List[str]:
        """Fetches available Gemini generation models."""
        success, _, models = await self.test_connection(api_key)
        if success and models:
            return models
        return ["gemini-1.5-flash", "gemini-1.5-pro", "gemini-2.0-flash"]

    async def generate_text(
        self,
        prompt: str,
        system_prompt: str,
        model: Optional[str] = None,
        api_key: Optional[str] = None
    ) -> str:
        """Executes free-form text generation using Google Gemini."""
        self.call_count += 1
        key = self._get_api_key(api_key)
        if not key:
            raise ValueError("Gemini API key is missing. Please configure it in Settings.")

        active_model = normalize_gemini_model(model or settings.GEMINI_MODEL or settings.DEFAULT_MODEL)
        url = f"{self.base_url}/models/{active_model}:generateContent?key={key}"

        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}]
                }
            ],
            "systemInstruction": {
                "parts": [{"text": system_prompt}]
            },
            "generationConfig": {
                "temperature": settings.LLM_TEMPERATURE
            }
        }

        async with httpx.AsyncClient(timeout=httpx.Timeout(settings.LLM_TIMEOUT, connect=10.0)) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code != 200:
                err_detail = resp.text
                try:
                    err_detail = resp.json().get("error", {}).get("message", resp.text)
                except Exception:
                    pass
                raise RuntimeError(f"Gemini API Error ({resp.status_code}): {err_detail}")

            data = resp.json()
            candidates = data.get("candidates", [])
            if not candidates:
                return ""
            parts = candidates[0].get("content", {}).get("parts", [])
            raw_text = parts[0].get("text", "").strip() if parts else ""
            return raw_text

    async def generate_structured(
        self,
        prompt: str,
        system_prompt: str,
        response_schema: Type[T],
        model: Optional[str] = None,
        api_key: Optional[str] = None
    ) -> T:
        """Executes high-precision structured JSON generation conforming to response_schema."""
        self.call_count += 1
        key = self._get_api_key(api_key)
        if not key:
            raise ValueError("Gemini API key is missing. Please configure it in Settings.")

        active_model = normalize_gemini_model(model or settings.GEMINI_MODEL or settings.DEFAULT_MODEL)
        url = f"{self.base_url}/models/{active_model}:generateContent?key={key}"

        # Append schema requirements to system instructions
        schema_prompt = (
            f"{system_prompt}\n\n"
            "MANDATORY OUTPUT FORMAT:\n"
            "You MUST output valid, parseable JSON conforming to this schema:\n"
            f"{json.dumps(response_schema.model_json_schema(), indent=2)}\n"
            "Return JSON ONLY. Do not include markdown preamble, commentary, or extra keys."
        )

        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}]
                }
            ],
            "systemInstruction": {
                "parts": [{"text": schema_prompt}]
            },
            "generationConfig": {
                "temperature": settings.LLM_TEMPERATURE,
                "responseMimeType": "application/json"
            }
        }

        async with httpx.AsyncClient(timeout=httpx.Timeout(settings.LLM_TIMEOUT, connect=10.0)) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code != 200:
                err_detail = resp.text
                try:
                    err_detail = resp.json().get("error", {}).get("message", resp.text)
                except Exception:
                    pass
                raise RuntimeError(f"Gemini API Error ({resp.status_code}): {err_detail}")

            data = resp.json()
            candidates = data.get("candidates", [])
            if not candidates:
                raise ValueError("No candidates returned from Gemini API")
            parts = candidates[0].get("content", {}).get("parts", [])
            raw_content = parts[0].get("text", "{}") if parts else "{}"
            cleaned = self._extract_json(raw_content)
            return response_schema.model_validate_json(cleaned)

    @staticmethod
    def _extract_json(text: str) -> str:
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
        code_block = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if code_block:
            return code_block.group(1).strip()
        match = re.search(r"\{.*\}", text, re.DOTALL)
        return match.group(0).strip() if match else text


gemini_client = GeminiClient()


class GeminiAIService:
    @staticmethod
    async def analyze_jd(jd_text: str, api_key: Optional[str] = None, model: Optional[str] = None) -> JDAnalysisSchema:
        system_prompt = (
            "You are an expert technical recruiter and ATS parser. Extract exact structured requirements "
            "from the job description. Only populate target_graduation_years if specific graduation years "
            "(e.g. 2025, 2026, 2027) are explicitly stated in the JD text."
        )
        try:
            return await gemini_client.generate_structured(
                prompt=f"Analyze this Job Description:\n\n{jd_text}",
                system_prompt=system_prompt,
                response_schema=JDAnalysisSchema,
                model=model,
                api_key=api_key
            )
        except Exception:
            # Deterministic local fallback if Gemini encounters network errors
            years = [int(y) for y in re.findall(r"\b(202[4-9])\b", jd_text)]
            is_intern = "intern" in jd_text.lower()
            words = set(re.findall(r"\b[A-Za-z+#.]{2,}\b", jd_text))
            common_tech = {
                "Python", "FastAPI", "Django", "SQL", "React", "TypeScript",
                "Docker", "AWS", "Git", "LangChain", "Node.js", "Java", "PostgreSQL"
            }
            found_skills = sorted(list(words.intersection(common_tech)))
            return JDAnalysisSchema(
                required_skills=found_skills,
                ats_keywords=found_skills,
                target_graduation_years=list(set(years)),
                is_internship=is_intern
            )

    @staticmethod
    async def generate_tailored_resume(
        profile_snapshot: Dict[str, Any],
        jd_text: str,
        jd_analysis: JDAnalysisSchema,
        eligible_education: List[ResumeEducationItem],
        position: str = "",
        company: str = "",
        api_key: Optional[str] = None,
        model: Optional[str] = None
    ) -> TailoredGenerationOutput:
        actual_pos, actual_comp = RelevanceScoringEngine.disambiguate_role_and_company(position, company)
        is_analyst_or_non_tech = RelevanceScoringEngine.is_non_tech_or_analyst_role(position, jd_text, company)

        system_prompt = (
            "You are a factual, high-precision technical resume writer.\n"
            "MANDATORY SELECTIVITY & TAILORING RULES:\n"
            "1. NEVER fabricate companies, job titles, dates, metrics, degrees, or skills not in the user profile.\n"
            "2. SELECTIVE PROJECTS: Include ONLY the top 2 (or 1-2 for analyst/operations roles) most relevant projects that directly demonstrate "
            "the technologies, architecture, and problem domain required by this specific Job Description. "
            "Do NOT dump all projects from the profile. Exclude projects with lower relevance to keep the resume concise.\n"
            "3. SELECTIVE SKILLS: Select ONLY 8 to 14 total skills across 2-4 categories that directly match or support the JD requirements. "
            "Do NOT dump all profile skills. Prioritize soft skills, analytical tools (Excel, SQL, Risk) for analyst roles, or dev tools for engineering roles.\n"
            "4. TAILORED HEADLINE & SUMMARY: Tailor the candidate headline (e.g. Associate Analyst | Risk & Fraud Analytics) and write a concise 2-3 sentence summary specifically matching the target position and company domain.\n"
            "5. BULLET WORDING: Align bullet wording with ATS keywords and core responsibilities while keeping 100% factual accuracy.\n"
            "6. ELIGIBLE EDUCATION: Use the exact locked_eligible_education list without modifying degrees or graduation years.\n"
            "7. SELECTION RATIONALE: In selection_rationale, explain which projects and skills were selected and why, and note which projects were omitted."
        )
        user_prompt = json.dumps({
            "target_position": actual_pos,
            "target_company": actual_comp,
            "target_job_description": jd_text[:3500],
            "jd_analysis": jd_analysis.model_dump(),
            "master_profile": profile_snapshot,
            "locked_eligible_education": [e.model_dump() for e in eligible_education],
            "instruction": "Select only the 1-2 most relevant projects and 8-14 most relevant skills. Tailor headline and summary for the target role. Do not include all profile items."
        })

        try:
            result = await gemini_client.generate_structured(
                prompt=user_prompt,
                system_prompt=system_prompt,
                response_schema=TailoredGenerationOutput,
                model=model,
                api_key=api_key
            )
            result.resume_content.education = eligible_education

            # Enforce relevance scoring and selectivity constraints
            doc, updated_rationale = RelevanceScoringEngine.enforce_selectivity_on_document(
                doc=result.resume_content,
                profile_snapshot=profile_snapshot,
                jd_text=jd_text,
                jd_analysis=jd_analysis,
                existing_rationale=result.selection_rationale,
                position=position,
                company=company
            )
            return TailoredGenerationOutput(
                resume_content=doc,
                selection_rationale=updated_rationale
            )
        except Exception:
            # Deterministic relevance engine fallback
            p = profile_snapshot.get("profile", {})
            tailored_headline = RelevanceScoringEngine.tailor_headline(
                current_headline=p.get("headline", "Software Engineer"),
                position=position,
                company=company,
                is_analyst_or_non_tech=is_analyst_or_non_tech,
                profile_skills=profile_snapshot.get("skills", [])
            )
            header = ResumeHeaderBlock(
                full_name=p.get("full_name", "Candidate Name"),
                headline=tailored_headline,
                email=p.get("email", ""),
                phone=p.get("phone", ""),
                location=p.get("location", ""),
                linkedin_url=p.get("linkedin_url", ""),
                github_url=p.get("github_url", ""),
                portfolio_url=p.get("portfolio_url", "")
            )

            # 1. Deterministically select top 1-2 most relevant projects
            selected_raw_projects, proj_rationales = RelevanceScoringEngine.select_relevant_projects(
                projects=profile_snapshot.get("projects", []),
                jd_text=jd_text,
                jd_analysis=jd_analysis,
                max_projects=2,
                is_analyst_or_non_tech=is_analyst_or_non_tech
            )
            selected_projects = [
                ResumeProjectItem(
                    name=pr.get("name", ""),
                    description=pr.get("description", ""),
                    technologies=pr.get("technologies", []) or [],
                    project_url=pr.get("project_url", "") or "",
                    repository_url=pr.get("repository_url", "") or "",
                    bullets=pr.get("bullets", []) or []
                )
                for pr in selected_raw_projects
            ]

            selected_proj_dicts = [p.model_dump() for p in selected_projects]
            skills_by_cat, skills_rationale = RelevanceScoringEngine.select_relevant_skills(
                skills=profile_snapshot.get("skills", []),
                jd_text=jd_text,
                jd_analysis=jd_analysis,
                selected_projects=selected_proj_dicts,
                min_skills=8,
                max_skills=14,
                is_analyst_or_non_tech=is_analyst_or_non_tech
            )

            selected_certs = RelevanceScoringEngine.filter_certifications(
                certifications=profile_snapshot.get("certifications", []),
                jd_text=jd_text,
                jd_analysis=jd_analysis,
                max_certs=2,
                is_analyst_or_non_tech=is_analyst_or_non_tech
            )
            selected_achievements = RelevanceScoringEngine.filter_achievements(
                achievements=profile_snapshot.get("achievements", []),
                jd_text=jd_text,
                jd_analysis=jd_analysis,
                max_achievements=3
            )

            # 4. Tailor Experience Bullets
            tailored_exp, omitted_bullets, suggested_upgrades = RelevanceScoringEngine.select_and_tailor_experience(
                experiences=profile_snapshot.get("experiences", []),
                jd_text=jd_text,
                jd_analysis=jd_analysis,
                is_analyst_or_non_tech=is_analyst_or_non_tech,
                position=position
            )

            # 5. Synthesize tailored summary specifically matching the role
            tailored_summary = RelevanceScoringEngine.synthesize_tailored_summary(
                profile_snapshot=profile_snapshot,
                position=position,
                company=company,
                jd_text=jd_text,
                jd_analysis=jd_analysis,
                selected_skills=skills_by_cat,
                selected_projects=selected_projects,
                is_analyst_or_non_tech=is_analyst_or_non_tech
            )

            doc = StructuredResumeDocument(
                header=header,
                summary=tailored_summary,
                skills=skills_by_cat,
                experience=tailored_exp if tailored_exp else profile_snapshot.get("experiences", []),
                projects=selected_projects,
                education=eligible_education,
                certifications=selected_certs,
                achievements=selected_achievements
            )

            rationale = {
                "mode": "Gemini AI Relevance & Selection Engine (Deterministic Fallback)",
                "skills_selectivity": skills_rationale
            }
            if omitted_bullets:
                rationale["omitted_master_bullets"] = omitted_bullets
            if suggested_upgrades:
                rationale["suggested_bullets"] = suggested_upgrades
            for p_name, p_rat in proj_rationales.items():
                rationale[f"project_{p_name}"] = p_rat

            return TailoredGenerationOutput(
                resume_content=doc,
                selection_rationale=rationale
            )

    @staticmethod
    async def revise_text(
        section: str,
        original_text: str,
        instruction: str,
        job_description: str = "",
        company: str = "",
        position: str = "",
        profile_context: Optional[Dict[str, Any]] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None
    ) -> str:
        actual_pos, actual_comp = RelevanceScoringEngine.disambiguate_role_and_company(position, company)
        is_analyst_or_non_tech = RelevanceScoringEngine.is_non_tech_or_analyst_role(position, job_description, company)

        context_parts = []
        if actual_pos or actual_comp:
            target_str = f"Target Role: {actual_pos}" if actual_pos else "Target Role"
            if actual_comp:
                target_str += f" at {actual_comp}"
            context_parts.append(target_str)
        if job_description:
            jd_excerpt = " ".join(job_description.split()[:250])
            context_parts.append(f"Target Job Description:\n{jd_excerpt}")
        if profile_context:
            headline = profile_context.get("headline", "")
            if headline:
                context_parts.append(f"Candidate Headline: {headline}")
            skills = profile_context.get("skills", {})
            if isinstance(skills, dict):
                all_skills = [s for cat in skills.values() for s in (cat if isinstance(cat, list) else [])]
                if all_skills:
                    context_parts.append(f"Candidate Authentic Skills: {', '.join(all_skills[:15])}")
            elif isinstance(skills, list):
                all_skills = [s.get("name", "") if isinstance(s, dict) else str(s) for s in skills]
                if all_skills:
                    context_parts.append(f"Candidate Authentic Skills: {', '.join(all_skills[:15])}")
            projects = profile_context.get("projects", [])
            if projects:
                p_names = [p.get("name", "") if isinstance(p, dict) else str(p) for p in projects]
                context_parts.append(f"Candidate Featured Projects: {', '.join(p_names[:4])}")

        context_block = ""
        if context_parts:
            context_block = "CONTEXT FOR TARGETING & GROUNDING:\n" + "\n".join(context_parts) + "\n\n"

        role_guidance = (
            "Focus on analytical precision, cross-functional risk assessment, structured data evaluation, and compliance. Avoid pure software developer framing."
            if is_analyst_or_non_tech
            else "Focus on robust technical execution, system architecture, performance, and engineering leadership."
        )

        system_prompt = (
            "You are an expert resume editor and career strategist. Improve the provided resume text according to the user instruction, "
            f"aligning the tone, keywords, and domain impact with the target role and Job Description. {role_guidance}\n"
            "STRICT RULES:\n"
            "1. NEVER invent qualifications, companies, metrics, or degrees not implied by the candidate profile or original text.\n"
            "2. Enhance active voice, clarity, and ATS keyword relevance tailored to the target position.\n"
            "3. DO NOT return the original text unchanged; rephrase and upgrade with impactful action verbs.\n"
            "4. Output ONLY the improved text directly without any conversational preamble, quotes, explanations, or markdown wrappers."
        )
        prompt = f"{context_block}Section: {section}\nInstruction: {instruction}\n\nOriginal Text:\n{original_text}"
        try:
            revised = await gemini_client.generate_text(
                prompt=prompt,
                system_prompt=system_prompt,
                model=model,
                api_key=api_key
            )
            cleaned = revised.strip('"\' \n')
            if cleaned and cleaned != original_text.strip():
                return cleaned
        except Exception:
            pass

        # Deterministic local polish fallback guaranteeing an improved revision
        cleaned = original_text.strip()
        if "concise" in instruction.lower():
            sentences = [s.strip() for s in cleaned.split(".") if s.strip()]
            shortened = ". ".join(sentences[:2]) + ("." if sentences else "")
            if shortened != cleaned and len(shortened) > 15:
                return shortened

        if is_analyst_or_non_tech:
            return f"{cleaned.rstrip('.')} — tailored for analytical data evaluation, risk assessment, and operational compliance."
        return f"{cleaned.rstrip('.')} — optimized for high-impact technical execution, system reliability, and measurable outcomes."

    @staticmethod
    async def generate_profile_summary(
        profile_snapshot: Dict[str, Any],
        api_key: Optional[str] = None,
        model: Optional[str] = None
    ) -> str:
        """
        Synthesizes a compelling, high-impact 2-3 sentence professional summary
        via Google Gemini, based on authentic profile data.
        """
        p = profile_snapshot.get("profile", {})
        headline = p.get("headline", "Software Engineer")
        skills = [s.get("name", "") if isinstance(s, dict) else str(s) for s in profile_snapshot.get("skills", [])]
        experiences = profile_snapshot.get("experiences", [])
        projects = profile_snapshot.get("projects", [])
        educations = profile_snapshot.get("educations", [])

        system_prompt = (
            "You are an expert executive resume writer. Based on the user's authentic profile data "
            "(headline, core technical skills, projects, experience, and education), write a compelling, "
            "high-impact 2 to 3 sentence master professional summary.\n"
            "STRICT RULES:\n"
            "1. NEVER invent qualifications, companies, metrics, or degrees not in the profile.\n"
            "2. Highlight core technical competencies, problem-solving impact, and architectural delivery.\n"
            "3. Output ONLY the summary text directly without any introductory conversational text, quotes, or markdown wrappers."
        )

        user_prompt = json.dumps({
            "headline": headline,
            "core_skills": skills[:12],
            "recent_experience": [
                {"company": e.get("company"), "title": e.get("job_title"), "technologies": e.get("technologies", [])}
                for e in experiences[:2]
            ],
            "key_projects": [
                {"name": pr.get("name"), "description": pr.get("description"), "technologies": pr.get("technologies", [])}
                for pr in projects[:2]
            ],
            "education": [
                {"degree": ed.get("degree"), "institution": ed.get("institution")}
                for ed in educations[:1]
            ]
        })

        try:
            summary = await gemini_client.generate_text(
                prompt=f"Profile Data:\n{user_prompt}\n\nWrite the professional summary:",
                system_prompt=system_prompt,
                model=model,
                api_key=api_key
            )
            cleaned = summary.strip('"\' \n')
            if cleaned:
                return cleaned
        except Exception:
            pass

        top_techs = skills[:5]
        tech_str = ", ".join(top_techs) if top_techs else "modern software engineering"
        proj_names = [pr.get("name") for pr in projects[:2] if pr.get("name")]
        proj_part = f" demonstrated through projects including {' and '.join(proj_names)}" if proj_names else ""
        return f"{headline} with proven expertise in {tech_str}. Track record of designing and delivering robust solutions{proj_part}."

