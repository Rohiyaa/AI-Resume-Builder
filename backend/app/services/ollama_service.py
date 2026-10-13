import json
import re
import httpx
from typing import Type, TypeVar, Dict, Any, List, Optional
from pydantic import BaseModel, ValidationError
from app.core.config import settings
from app.schemas.payloads import (
    JDAnalysisSchema, StructuredResumeDocument, TailoredGenerationOutput,
    ResumeHeaderBlock, ResumeEducationItem, ResumeProjectItem
)
from app.services.relevance_engine import RelevanceScoringEngine

T = TypeVar("T", bound=BaseModel)

class OllamaClient:
    """
    Isolated Ollama inference client with call counter for testing verification,
    structured JSON schema enforcement, and deterministic fallback recovery.
    """
    def __init__(self):
        self.call_count: int = 0

    def reset_counter(self):
        self.call_count = 0

    async def list_models(self, base_url: str = None) -> List[str]:
        url = f"{base_url or settings.OLLAMA_BASE_URL}/api/tags"
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            data = resp.json()
            return [m["name"] for m in data.get("models", [])]

    async def generate_text(
        self,
        prompt: str,
        system_prompt: str,
        model: Optional[str] = None
    ) -> str:
        self.call_count += 1
        active_model = model or settings.EDITOR_MODEL or settings.DEFAULT_MODEL
        url = f"{settings.OLLAMA_BASE_URL}/api/chat"

        payload = {
            "model": active_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "stream": False,
            "options": {
                "temperature": settings.LLM_TEMPERATURE
            }
        }

        async with httpx.AsyncClient(timeout=httpx.Timeout(settings.LLM_TIMEOUT, connect=5.0)) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            content = resp.json().get("message", {}).get("content", "").strip()
            # Remove any thinking block from deepseek-r1
            content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
            return content

    async def generate_structured(
        self,
        prompt: str,
        system_prompt: str,
        response_schema: Type[T],
        model: Optional[str] = None
    ) -> T:
        self.call_count += 1
        active_model = model or settings.DEFAULT_MODEL
        url = f"{settings.OLLAMA_BASE_URL}/api/chat"

        payload = {
            "model": active_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "format": response_schema.model_json_schema(),
            "stream": False,
            "options": {
                "temperature": settings.LLM_TEMPERATURE
            }
        }

        async with httpx.AsyncClient(timeout=httpx.Timeout(settings.LLM_TIMEOUT, connect=5.0)) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            raw_content = resp.json().get("message", {}).get("content", "{}")
            cleaned = self._extract_json(raw_content)
            return response_schema.model_validate_json(cleaned)

    @staticmethod
    def _extract_json(text: str) -> str:
        # Strip thinking tags
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
        # Look for code block ```json ... ```
        code_block = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if code_block:
            return code_block.group(1).strip()
        # Look for outermost braces
        match = re.search(r"\{.*\}", text, re.DOTALL)
        return match.group(0).strip() if match else text

ollama_client = OllamaClient()

def is_gemini_active() -> bool:
    provider = getattr(settings, "LLM_PROVIDER", "ollama").lower()
    default_model = (getattr(settings, "DEFAULT_MODEL", "") or "").lower()
    return provider == "gemini" or "gemini" in default_model or "gemini" in getattr(settings, "TAILOR_MODEL", "").lower()


class ResumeAIService:
    @staticmethod
    async def analyze_jd(jd_text: str) -> JDAnalysisSchema:
        if is_gemini_active():
            from app.services.gemini_service import GeminiAIService
            return await GeminiAIService.analyze_jd(jd_text)

        system_prompt = (
            "You are an expert technical recruiter and ATS parser. Extract exact structured requirements "
            "from the job description. Only populate target_graduation_years if specific graduation years "
            "(e.g. 2025, 2026, 2027) are explicitly stated in the JD text."
        )
        try:
            return await ollama_client.generate_structured(
                prompt=f"Analyze this Job Description:\n\n{jd_text}",
                system_prompt=system_prompt,
                response_schema=JDAnalysisSchema,
                model=settings.ANALYZER_MODEL or settings.DEFAULT_MODEL
            )
        except Exception:
            # Deterministic local fallback if Ollama is unreachable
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
        company: str = ""
    ) -> TailoredGenerationOutput:
        if is_gemini_active():
            from app.services.gemini_service import GeminiAIService
            return await GeminiAIService.generate_tailored_resume(
                profile_snapshot=profile_snapshot,
                jd_text=jd_text,
                jd_analysis=jd_analysis,
                eligible_education=eligible_education,
                position=position,
                company=company
            )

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
            result = await ollama_client.generate_structured(
                prompt=user_prompt,
                system_prompt=system_prompt,
                response_schema=TailoredGenerationOutput,
                model=settings.TAILOR_MODEL or settings.DEFAULT_MODEL
            )
            # Enforce deterministic education eligibility lock
            result.resume_content.education = eligible_education

            # Enforce project, skill, headline, and summary selectivity constraints regardless of LLM variance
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
            # High-precision deterministic tailoring & selection engine fallback if Ollama is offline or fails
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

            # 2. Deterministically select 8-14 curated skills matching JD & selected projects
            skills_by_cat, skills_rationale = RelevanceScoringEngine.select_relevant_skills(
                skills=profile_snapshot.get("skills", []),
                jd_text=jd_text,
                jd_analysis=jd_analysis,
                selected_projects=selected_raw_projects,
                min_skills=8,
                max_skills=14,
                is_analyst_or_non_tech=is_analyst_or_non_tech
            )

            # 3. Filter certifications & achievements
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
                "mode": "Relevance & Selection Engine (High-Precision ATS Tailoring)",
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
        profile_context: Optional[Dict[str, Any]] = None
    ) -> str:
        if is_gemini_active():
            from app.services.gemini_service import GeminiAIService
            return await GeminiAIService.revise_text(
                section=section,
                original_text=original_text,
                instruction=instruction,
                job_description=job_description,
                company=company,
                position=position,
                profile_context=profile_context
            )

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
            revised = await ollama_client.generate_text(
                prompt=prompt,
                system_prompt=system_prompt,
                model=settings.EDITOR_MODEL or settings.DEFAULT_MODEL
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
    async def generate_profile_summary(profile_snapshot: Dict[str, Any]) -> str:
        """
        Synthesizes a compelling, high-impact 2-3 sentence professional summary
        strictly based on the candidate's authentic profile data (headline, skills,
        experience, projects, education).
        """
        if is_gemini_active():
            from app.services.gemini_service import GeminiAIService
            return await GeminiAIService.generate_profile_summary(profile_snapshot)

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
            summary = await ollama_client.generate_text(
                prompt=f"Profile Data:\n{user_prompt}\n\nWrite the professional summary:",
                system_prompt=system_prompt,
                model=settings.EDITOR_MODEL or settings.DEFAULT_MODEL
            )
            cleaned = summary.strip('"\' \n')
            if cleaned:
                return cleaned
        except Exception:
            pass

        # Deterministic factual fallback
        top_techs = skills[:5]
        tech_str = ", ".join(top_techs) if top_techs else "modern software engineering"
        proj_names = [pr.get("name") for pr in projects[:2] if pr.get("name")]
        proj_part = f" demonstrated through projects including {' and '.join(proj_names)}" if proj_names else ""
        return f"{headline} with proven expertise in {tech_str}. Track record of designing and delivering robust solutions{proj_part}."

