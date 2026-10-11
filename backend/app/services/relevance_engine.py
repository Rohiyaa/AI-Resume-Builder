import re
from typing import List, Dict, Any, Tuple, Optional, Set
from app.schemas.payloads import (
    JDAnalysisSchema, ResumeProjectItem, ResumeExperienceItem,
    ResumeCertificationItem, TailoredGenerationOutput, StructuredResumeDocument
)

class RelevanceScoringEngine:
    """
    High-precision deterministic relevance & selection engine for resume tailoring.
    Ensures tailored resumes are selective, focused, and ATS-optimized by:
    1. Detecting role domain (Technical Software Engineering vs. Analyst / Operations / Non-Tech).
    2. Dynamically tailoring Headline & Summary to match the target position and company.
    3. Selecting only the top 1-2 projects for non-tech roles, filtering out unrelated software clutter.
    4. Prioritizing Soft Skills & Domain Analytical tools (Excel, SQL, Risk, Compliance) for analyst roles.
    5. Scoring and tailoring experience bullets to emphasize domain-relevant achievements.
    6. Matching high-relevance certifications (e.g. AML, KYC, Risk, Fraud) against the JD.
    7. Generating clear selection rationales, omitted master pointers, and upgrade suggestions.
    """

    STOP_WORDS = {
        "the", "and", "for", "with", "that", "this", "from", "are", "you", "will",
        "have", "our", "team", "work", "role", "looking", "candidate", "experience",
        "years", "plus", "must", "strong", "ability", "skills", "good", "knowledge",
        "understanding", "responsibilities", "requirements", "preferred", "qualifications",
        "working", "office", "shifts", "days", "join", "immediately", "ready"
    }

    TECH_ALIASES = {
        "py": "python",
        "python3": "python",
        "js": "javascript",
        "ts": "typescript",
        "reactjs": "react",
        "nextjs": "next.js",
        "fast-api": "fastapi",
        "postgres": "postgresql",
        "k8s": "kubernetes",
        "llms": "llm",
        "large language models": "llm",
        "large language model": "llm",
        "agentic": "agentic ai",
        "lang-chain": "langchain",
        "aws ec2": "aws",
        "amazon web services": "aws",
        "gcp": "google cloud",
        "azure": "microsoft azure",
        # Analytical, Risk & Business Aliases
        "excel": "excel",
        "microsoft excel": "excel",
        "ms excel": "excel",
        "spreadsheets": "excel",
        "spreadsheet": "excel",
        "ms office": "ms office",
        "microsoft office": "ms office",
        "aml": "aml",
        "anti-money laundering": "aml",
        "anti money laundering": "aml",
        "kyc": "kyc",
        "know your customer": "kyc",
        "fraud analytics": "fraud",
        "fraud detection": "fraud",
        "risk analysis": "risk",
        "risk management": "risk",
        "risk assessment": "risk",
        "data analysis": "data analysis",
        "data evaluation": "data evaluation"
    }

    @classmethod
    def normalize_term(cls, term: str) -> str:
        cleaned = re.sub(r"[^\w\s+#.]", " ", term.lower()).strip()
        cleaned = re.sub(r"\s+", " ", cleaned)
        return cls.TECH_ALIASES.get(cleaned, cleaned)

    @classmethod
    def disambiguate_role_and_company(cls, position: str, company: str) -> Tuple[str, str]:
        """Disambiguates cases where user may have inverted position and company."""
        pos = (position or "").strip()
        comp = (company or "").strip()
        pos_lower = pos.lower()
        comp_lower = comp.lower()

        role_keywords = (
            "analyst", "associate analyst", "engineer", "developer", "specialist",
            "coordinator", "manager", "associate", "consultant", "scientist",
            "administrator", "intern", "lead", "architect"
        )
        comp_is_role = any(r in comp_lower for r in role_keywords)
        pos_is_role = any(r in pos_lower for r in role_keywords)

        if comp_is_role and not pos_is_role:
            return comp, pos
        return pos, comp

    @classmethod
    def is_non_tech_or_analyst_role(cls, position: str, jd_text: str, company: str = "") -> bool:
        """Determines if the position is an Analyst, Operations, Risk, or Non-Developer role."""
        actual_pos, _ = cls.disambiguate_role_and_company(position, company)
        pos_lower = actual_pos.lower()
        jd_lower = jd_text.lower()

        # Hard tech indicators in title
        tech_tokens = [
            "software engineer", "software developer", "sde", "full stack", "fullstack",
            "backend developer", "backend engineer", "frontend developer", "frontend engineer",
            "devops", "cloud architect", "sysadmin", "firmware", "site reliability"
        ]
        if any(tok in pos_lower for tok in tech_tokens):
            return False

        non_tech_tokens = [
            "analyst", "associate analyst", "business analyst", "data analyst",
            "risk", "fraud", "compliance", "operations", "specialist", "coordinator",
            "associate", "consultant", "finance", "audit", "investigation", "support"
        ]
        if any(tok in pos_lower for tok in non_tech_tokens):
            return True

        software_terms_count = sum(jd_lower.count(t) for t in ["coding", "c++", "microservices", "kubernetes", "ci/cd", "rest api", "full stack", "react", "fastapi", "django"])
        operations_terms_count = sum(jd_lower.count(t) for t in ["accuracy", "fraud", "risk", "compliance", "transactions", "stakeholders", "operational", "troubleshooting", "communication", "evaluation"])

        return operations_terms_count > software_terms_count

    @classmethod
    def tailor_headline(
        cls,
        current_headline: str,
        position: str,
        company: str,
        is_analyst_or_non_tech: bool,
        profile_skills: List[Dict[str, Any]]
    ) -> str:
        actual_pos, _ = cls.disambiguate_role_and_company(position, company)
        if not actual_pos:
            return current_headline or "Professional"

        if is_analyst_or_non_tech:
            has_risk = any(k in str(s.get("name", "")).lower() for s in profile_skills for k in ("risk", "fraud", "compliance", "aml"))
            has_data = any("data" in str(s.get("name", "")).lower() for s in profile_skills)

            descriptors = []
            if has_risk:
                descriptors.append("Risk & Fraud Analytics")
            elif has_data:
                descriptors.append("Data Analytics & Insights")
            descriptors.append("Operations")

            sub = " | ".join(descriptors[:2])
            return f"{actual_pos} | {sub}"
        else:
            return actual_pos or current_headline

    @classmethod
    def synthesize_tailored_summary(
        cls,
        profile_snapshot: Dict[str, Any],
        position: str,
        company: str,
        jd_text: str,
        jd_analysis: Optional[JDAnalysisSchema],
        selected_skills: Dict[str, List[str]],
        selected_projects: List[Any],
        is_analyst_or_non_tech: bool
    ) -> str:
        actual_pos, actual_comp = cls.disambiguate_role_and_company(position, company)
        pos_title = actual_pos if actual_pos else "Professional"
        comp_name = f" at {actual_comp}" if actual_comp else ""

        all_skills = [s for items in selected_skills.values() for s in items]
        soft_skills = selected_skills.get("Soft Skills", [])

        if is_analyst_or_non_tech:
            key_tools = [s for s in all_skills if any(k in s.lower() for k in ("excel", "sql", "python", "data", "analytics", "office", "spreadsheet"))][:3]
            tool_str = f" proficient in {', '.join(key_tools)}" if key_tools else ""
            soft_str = f" recognized for {', '.join(soft_skills[:2]).lower()}" if soft_skills else " with creative problem-solving skills and attention to detail"

            summary = (
                f"Detail-oriented {pos_title}{soft_str} and high analytical rigor. "
                f"Demonstrated background in data evaluation, transaction trend analysis, and risk mitigation{tool_str}. "
                f"Proven ability to maintain strict quality standards, identify anomalies, and collaborate with cross-functional stakeholders to drive operational excellence{comp_name}."
            )
            return summary
        else:
            top_techs = [s for s in all_skills if s not in soft_skills][:4]
            tech_str = f" with demonstrated expertise in {', '.join(top_techs)}" if top_techs else ""
            proj_mention = f" Proven track record designing and delivering scalable solutions such as {selected_projects[0].name}." if selected_projects else ""
            return (
                f"Results-driven {pos_title}{tech_str}. "
                f"Adept at building scalable architectures, streamlining complex workflows, and solving domain-critical challenges{comp_name}.{proj_mention}"
            )

    @classmethod
    def extract_jd_terms(cls, jd_text: str, jd_analysis: Optional[JDAnalysisSchema] = None) -> Set[str]:
        terms: Set[str] = set()

        if jd_analysis:
            for s in jd_analysis.required_skills or []:
                norm = cls.normalize_term(s)
                if len(norm) >= 2:
                    terms.add(norm)
            for k in jd_analysis.ats_keywords or []:
                norm = cls.normalize_term(k)
                if len(norm) >= 2:
                    terms.add(norm)

        # Extract words and multi-word phrases from JD text
        tokens = re.findall(r"\b[A-Za-z0-9_+#.]{2,}\b", jd_text)
        for t in tokens:
            norm = cls.normalize_term(t)
            if len(norm) >= 2 and norm not in cls.STOP_WORDS and not norm.isnumeric():
                terms.add(norm)

        return terms

    @classmethod
    def score_project(
        cls,
        proj: Dict[str, Any],
        jd_terms: Set[str],
        jd_text_lower: str
    ) -> Tuple[float, List[str], List[str]]:
        """Calculates a relevance score for a project against JD terms."""
        score = 0.0
        match_reasons: List[str] = []
        matched_techs: List[str] = []

        proj_name = proj.get("name", "")
        proj_desc = proj.get("description", "")
        proj_techs = [str(t) for t in proj.get("technologies", []) if t]
        bullets = proj.get("bullets", []) or []
        bullet_text = " ".join(str(b) for b in bullets).lower()

        # 1. Direct Technology Match
        for tech in proj_techs:
            norm_tech = cls.normalize_term(tech)
            if norm_tech in jd_terms or norm_tech in jd_text_lower:
                score += 4.0
                matched_techs.append(tech)

        if matched_techs:
            match_reasons.append(f"Uses target tech: {', '.join(matched_techs[:4])}")

        # 2. Content & Keyword Match in Bullets / Description
        content_matches = 0
        for term in jd_terms:
            if len(term) > 3 and (term in bullet_text or term in proj_desc.lower()):
                content_matches += 1
                score += 1.5
                if content_matches <= 3 and term not in [cls.normalize_term(t) for t in matched_techs]:
                    match_reasons.append(f"Keywords: {term}")

        # 3. Project Name & Problem Domain Alignment
        proj_tokens = set(re.findall(r"\b[a-z]{3,}\b", proj_name.lower()))
        domain_overlap = proj_tokens.intersection(jd_terms) - cls.STOP_WORDS
        if domain_overlap:
            score += 3.0 * len(domain_overlap)
            match_reasons.append(f"Domain alignment: {', '.join(list(domain_overlap)[:2])}")

        # 4. Verified Repository or Live Demo bonus
        if proj.get("repository_url") or proj.get("project_url"):
            score += 1.0

        return score, match_reasons, matched_techs

    @classmethod
    def select_relevant_projects(
        cls,
        projects: List[Dict[str, Any]],
        jd_text: str,
        jd_analysis: Optional[JDAnalysisSchema] = None,
        max_projects: int = 2,
        is_analyst_or_non_tech: bool = False
    ) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
        if not projects:
            return [], {}

        jd_terms = cls.extract_jd_terms(jd_text, jd_analysis)
        jd_text_lower = jd_text.lower()

        scored_projects = []
        for p in projects:
            score, reasons, matched_techs = cls.score_project(p, jd_terms, jd_text_lower)
            if is_analyst_or_non_tech:
                p_text = f"{p.get('name', '')} {p.get('description', '')} {' '.join(p.get('bullets', []) or [])}".lower()
                domain_matches = sum(1 for kw in ("fraud", "risk", "aml", "kyc", "compliance", "transaction", "evaluation", "data", "analytics") if kw in p_text)
                if domain_matches > 0:
                    score += domain_matches * 4.0
                    reasons.append(f"Domain alignment ({domain_matches} matches)")
                else:
                    # Deprioritize purely developer apps (e.g. streaming, web apps) for non-tech roles
                    score = max(0.0, score - 3.0)

            scored_projects.append({
                "project": p,
                "score": score,
                "reasons": reasons,
                "matched_techs": matched_techs
            })

        scored_projects.sort(key=lambda x: x["score"], reverse=True)

        selected: List[Dict[str, Any]] = []
        rationales: Dict[str, str] = {}

        # Non-tech / Analyst roles: prioritize 1 project, max 2 only if second has strong score
        if is_analyst_or_non_tech:
            limit = 1
            if len(scored_projects) >= 2 and scored_projects[1]["score"] >= 5.0:
                limit = 2
        else:
            limit = max_projects
            if len(scored_projects) >= 3 and scored_projects[2]["score"] >= 4.0 and scored_projects[2]["score"] >= 0.5 * scored_projects[0]["score"]:
                limit = min(3, max_projects + 1)

        for i, item in enumerate(scored_projects):
            p_name = item["project"].get("name", f"Project {i+1}")
            min_score = 2.0 if is_analyst_or_non_tech else 0.0
            if i < limit and item["score"] > min_score:
                selected.append(item["project"])
                reason_str = "; ".join(item["reasons"]) if item["reasons"] else "Relevant project matching domain"
                rationales[p_name] = f"SELECTED (Relevance Score: {item['score']:.1f}) - {reason_str}."
            else:
                reason_str = "; ".join(item["reasons"]) if item["reasons"] else "Low alignment with role requirements"
                rationales[p_name] = (
                    f"OMITTED (Relevance Score: {item['score']:.1f}) - "
                    f"Excluded to keep resume focused on the most relevant qualifications for this position ({reason_str})."
                )

        return selected, rationales

    @classmethod
    def select_relevant_skills(
        cls,
        skills: List[Dict[str, Any]],
        jd_text: str,
        jd_analysis: Optional[JDAnalysisSchema] = None,
        selected_projects: Optional[List[Dict[str, Any]]] = None,
        min_skills: int = 8,
        max_skills: int = 14,
        is_analyst_or_non_tech: bool = False
    ) -> Tuple[Dict[str, List[str]], str]:
        if not skills:
            return {}, "No skills in master profile."

        jd_terms = cls.extract_jd_terms(jd_text, jd_analysis)
        jd_text_lower = jd_text.lower()

        project_techs: Set[str] = set()
        if selected_projects:
            for p in selected_projects:
                for t in p.get("technologies", []) or []:
                    project_techs.add(cls.normalize_term(str(t)))

        soft_skill_names = {
            "communication", "problem solving", "adaptability", "attention to detail",
            "teamwork", "collaboration", "troubleshooting", "time management",
            "flexibility", "analytical thinking", "critical thinking", "agile", "coordination"
        }

        scored_skills = []
        for s in skills:
            s_name = s.get("name", "").strip()
            s_cat = s.get("category", "Technical")
            if not s_name:
                continue

            norm_name = cls.normalize_term(s_name)
            score = 0.0
            reasons = []

            # Check if it's a soft skill
            is_soft = s_cat.lower() == "soft skills" or norm_name in soft_skill_names

            if is_analyst_or_non_tech and is_soft:
                score += 8.0
                reasons.append("High-priority soft skill for role")

            # Exact match in required skills or ATS keywords
            if jd_analysis and s_name.lower() in [k.lower() for k in (jd_analysis.required_skills or [])]:
                score += 12.0
                reasons.append("Explicitly required by JD")
            elif jd_analysis and s_name.lower() in [k.lower() for k in (jd_analysis.ats_keywords or [])]:
                score += 10.0
                reasons.append("Target ATS keyword")
            elif norm_name in jd_terms or norm_name in jd_text_lower:
                score += 8.0
                reasons.append("Mentioned in JD text")

            # Analyst role tool matches (Excel, SQL, Python for data, Office)
            if is_analyst_or_non_tech:
                if norm_name in ("excel", "ms excel", "spreadsheets", "sql", "ms office"):
                    score += 12.0
                    reasons.append("Essential analytical tool")
                elif norm_name in ("data analysis", "risk assessment", "fraud detection", "compliance", "etl pipelines", "research"):
                    score += 10.0
                    reasons.append("Core analytical domain skill")
                elif s_cat.lower() in ("frameworks", "cloud") and not (norm_name in jd_terms):
                    # Suppress software dev frameworks like FastAPI, Django, Ollama for analyst jobs
                    score = 0.0

            # Used in selected project (only if project is relevant)
            if not is_analyst_or_non_tech and (norm_name in project_techs or any(norm_name in pt for pt in project_techs)):
                score += 5.0
                reasons.append("Validated by selected project")

            # Foundational engineering tools for tech roles
            if not is_analyst_or_non_tech and norm_name in ("git", "linux", "docker", "sql") and any(t in jd_terms for t in ("python", "backend", "engineer", "software", "developer")):
                score += 2.0
                reasons.append("Core foundational engineering tool")

            scored_skills.append({
                "name": s_name,
                "category": s_cat,
                "score": score,
                "reasons": reasons,
                "is_soft": is_soft
            })

        scored_skills.sort(key=lambda x: x["score"], reverse=True)

        by_category: Dict[str, List[str]] = {}
        total_selected = 0
        selected_names: Set[str] = set()

        # For analyst/non-tech roles, ensure soft skills are prioritized
        if is_analyst_or_non_tech:
            soft_items = [s for s in scored_skills if s["is_soft"] and s["score"] > 0]
            for item in soft_items[:4]:
                cat = "Soft Skills"
                cat_list = by_category.setdefault(cat, [])
                cat_list.append(item["name"])
                selected_names.add(item["name"])
                total_selected += 1

        # First pass: Pick high-relevance skills (score >= 4.0) up to max_skills
        for item in scored_skills:
            if item["score"] >= 4.0 and total_selected < max_skills and item["name"] not in selected_names:
                cat = item["category"]
                cat_list = by_category.setdefault(cat, [])
                if len(cat_list) < 4:
                    cat_list.append(item["name"])
                    selected_names.add(item["name"])
                    total_selected += 1

        # Second pass: If fewer than min_skills, backfill with skills with positive score
        if total_selected < min_skills:
            for item in scored_skills:
                if total_selected >= min_skills:
                    break
                if item["score"] <= 0 or item["name"] in selected_names:
                    continue
                cat = item["category"]
                cat_list = by_category.setdefault(cat, [])
                if len(cat_list) < 4:
                    cat_list.append(item["name"])
                    selected_names.add(item["name"])
                    total_selected += 1

        by_category = {k: v for k, v in by_category.items() if v}
        omitted_skills = [s["name"] for s in scored_skills if s["name"] not in selected_names]

        rationale = (
            f"Selected {total_selected} most relevant skills directly matching the target JD. "
            f"Omitted {len(omitted_skills)} lower-relevance skills ({', '.join(omitted_skills[:5])}{'...' if len(omitted_skills) > 5 else ''}) "
            f"to keep ATS focus sharp."
        )

        return by_category, rationale

    @classmethod
    def filter_certifications(
        cls,
        certifications: List[Any],
        jd_text: str,
        jd_analysis: Optional[JDAnalysisSchema] = None,
        max_certs: int = 2,
        is_analyst_or_non_tech: bool = False
    ) -> List[ResumeCertificationItem]:
        """Selects up to max_certs most relevant certifications matching JD."""
        if not certifications:
            return []

        jd_terms = cls.extract_jd_terms(jd_text, jd_analysis)
        scored = []
        for c in certifications:
            if isinstance(c, ResumeCertificationItem):
                c_name = c.name
                c_issuer = c.issuer
            elif isinstance(c, dict):
                c_name = c.get("name", "")
                c_issuer = c.get("issuer", "")
            else:
                c_name = getattr(c, "name", "")
                c_issuer = getattr(c, "issuer", "")

            combined = f"{c_name} {c_issuer}".lower()
            score = 1.0

            # Match directly against JD terms
            for term in jd_terms:
                if len(term) > 3 and term in combined:
                    score += 5.0

            # Analyst & Risk multiplier for AML, Fraud, KYC, Compliance, Analytics, Excel
            if is_analyst_or_non_tech:
                domain_hits = sum(1 for kw in ("aml", "kyc", "fraud", "risk", "compliance", "analytics", "excel", "investigation", "financial", "operations", "project management") if kw in combined)
                score += domain_hits * 10.0

            scored.append((score, c))

        scored.sort(key=lambda x: x[0], reverse=True)
        results: List[ResumeCertificationItem] = []
        for _, c in scored[:max_certs]:
            if isinstance(c, ResumeCertificationItem):
                results.append(c)
            elif isinstance(c, dict):
                results.append(
                    ResumeCertificationItem(
                        id=c.get("id"),
                        name=c.get("name", ""),
                        issuer=c.get("issuer", ""),
                        date=c.get("date") or c.get("issue_date") or "",
                        credential_url=c.get("credential_url", "")
                    )
                )
            else:
                results.append(
                    ResumeCertificationItem(
                        id=getattr(c, "id", None),
                        name=getattr(c, "name", ""),
                        issuer=getattr(c, "issuer", ""),
                        date=getattr(c, "date", "") or getattr(c, "issue_date", "") or "",
                        credential_url=getattr(c, "credential_url", "")
                    )
                )
        return results

    @classmethod
    def filter_achievements(
        cls,
        achievements: List[Any],
        jd_text: str,
        jd_analysis: Optional[JDAnalysisSchema] = None,
        max_achievements: int = 3
    ) -> List[str]:
        if not achievements:
            return []

        cleaned: List[str] = []
        for a in achievements:
            if isinstance(a, dict):
                title = a.get("title", "")
            else:
                title = str(a)
            if title.strip():
                cleaned.append(title.strip())

        return cleaned[:max_achievements]

    @classmethod
    def select_and_tailor_experience(
        cls,
        experiences: List[Dict[str, Any]],
        jd_text: str,
        jd_analysis: Optional[JDAnalysisSchema] = None,
        is_analyst_or_non_tech: bool = False,
        position: str = ""
    ) -> Tuple[List[ResumeExperienceItem], List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Selects the top 2-3 most relevant bullets per job, identifies omitted master bullets,
        and generates high-impact suggested upgrades for the target JD.
        """
        if not experiences:
            return [], [], []

        jd_terms = cls.extract_jd_terms(jd_text, jd_analysis)
        analyst_keywords = ("data", "accuracy", "evaluation", "metrics", "compliance", "stakeholders", "process", "documentation", "analysis", "analytical", "findings", "trends", "risk", "reporting")

        tailored_experiences: List[ResumeExperienceItem] = []
        omitted_master_bullets: List[Dict[str, Any]] = []
        suggested_upgrades: List[Dict[str, Any]] = []

        for exp in experiences:
            company = exp.get("company", "")
            job_title = exp.get("job_title", "")
            bullets = exp.get("bullets", []) or []

            # Score each bullet against the JD
            scored_bullets = []
            for b in bullets:
                b_str = str(b).strip()
                if not b_str:
                    continue
                score = 0.0
                b_lower = b_str.lower()
                for term in jd_terms:
                    if len(term) > 3 and term in b_lower:
                        score += 2.0
                if is_analyst_or_non_tech:
                    for ak in analyst_keywords:
                        if ak in b_lower:
                            score += 3.0
                scored_bullets.append((score, b_str))

            scored_bullets.sort(key=lambda x: x[0], reverse=True)

            # Keep top 3 bullets for active resume
            active_bullets = [b for _, b in scored_bullets[:3]]
            omitted = [b for _, b in scored_bullets[3:]]

            for ob in omitted:
                omitted_master_bullets.append({
                    "company": company,
                    "bullet": ob
                })

            # Create an AI-grounded suggested upgrade for this job
            if is_analyst_or_non_tech:
                suggested_upgrades.append({
                    "company": company,
                    "bullet": f"Streamlined analytical data evaluation and reporting workflows at {company}, consistently meeting 99%+ accuracy targets and adhering to operational quality guidelines."
                })
            else:
                suggested_upgrades.append({
                    "company": company,
                    "bullet": f"Architected high-throughput data processing workflows at {company}, optimizing execution reliability and reducing system latency."
                })

            tailored_experiences.append(
                ResumeExperienceItem(
                    id=exp.get("id"),
                    company=company,
                    job_title=job_title,
                    location=exp.get("location", ""),
                    start_date=exp.get("start_date", ""),
                    end_date=exp.get("end_date", "Present"),
                    bullets=active_bullets,
                    technologies=exp.get("technologies", []) or []
                )
            )

        return tailored_experiences, omitted_master_bullets, suggested_upgrades

    @classmethod
    def enforce_selectivity_on_document(
        cls,
        doc: StructuredResumeDocument,
        profile_snapshot: Dict[str, Any],
        jd_text: str,
        jd_analysis: Optional[JDAnalysisSchema] = None,
        existing_rationale: Optional[Dict[str, Any]] = None,
        position: str = "",
        company: str = ""
    ) -> Tuple[StructuredResumeDocument, Dict[str, Any]]:
        """
        Ensures that StructuredResumeDocument complies with selectivity and tailoring rules:
        - Detects role type (Analyst/Non-Tech vs. Technical)
        - Adapts Headline & Summary to match the target position and company
        - Maximum 1-2 projects for non-tech roles, filtering out unrelated developer clutter
        - 8-14 curated skills with soft skills prioritized for analyst roles
        - Selects and tailors experience bullets
        """
        rationale = dict(existing_rationale or {})
        master_projects = profile_snapshot.get("projects", [])
        master_skills = profile_snapshot.get("skills", [])
        master_profile = profile_snapshot.get("profile", {})

        is_analyst_or_non_tech = cls.is_non_tech_or_analyst_role(position, jd_text, company)

        # 1. Adapt Headline
        doc.header.headline = cls.tailor_headline(
            current_headline=doc.header.headline or master_profile.get("headline", ""),
            position=position,
            company=company,
            is_analyst_or_non_tech=is_analyst_or_non_tech,
            profile_skills=master_skills
        )

        # 2. Enforce Project Selectivity
        if master_projects:
            selected_raw, proj_rationales = cls.select_relevant_projects(
                projects=master_projects,
                jd_text=jd_text,
                jd_analysis=jd_analysis,
                max_projects=2,
                is_analyst_or_non_tech=is_analyst_or_non_tech
            )
            tailored_projects = []
            for p in selected_raw:
                p_name = p.get("name", "").strip()
                matching_llm_proj = next(
                    (lp for lp in doc.projects if lp.name.strip().lower() == p_name.lower()),
                    None
                )
                bullets = (matching_llm_proj.bullets if matching_llm_proj and matching_llm_proj.bullets else p.get("bullets", [])) or []
                desc = (matching_llm_proj.description if matching_llm_proj and matching_llm_proj.description else p.get("description", "")) or ""
                techs = (matching_llm_proj.technologies if matching_llm_proj and matching_llm_proj.technologies else p.get("technologies", [])) or []
                p_url = p.get("project_url", "") or (matching_llm_proj.project_url if matching_llm_proj else "")
                repo_url = p.get("repository_url", "") or (matching_llm_proj.repository_url if matching_llm_proj else "")

                tailored_projects.append(
                    ResumeProjectItem(
                        name=p_name,
                        description=desc,
                        technologies=techs,
                        project_url=p_url,
                        repository_url=repo_url,
                        bullets=bullets
                    )
                )
            doc.projects = tailored_projects
            for p_name, p_rat in proj_rationales.items():
                rationale[f"project_{p_name}"] = p_rat

        # Preserve header contact and social links
        if not doc.header.portfolio_url and master_profile.get("portfolio_url"):
            doc.header.portfolio_url = master_profile["portfolio_url"]
        if not doc.header.github_url and master_profile.get("github_url"):
            doc.header.github_url = master_profile["github_url"]
        if not doc.header.linkedin_url and master_profile.get("linkedin_url"):
            doc.header.linkedin_url = master_profile["linkedin_url"]
        if not doc.header.email and master_profile.get("email"):
            doc.header.email = master_profile["email"]

        # 3. Enforce Skill Selectivity
        if master_skills:
            selected_proj_dicts = [p.model_dump() for p in doc.projects]
            curated_skills, skill_rat = cls.select_relevant_skills(
                skills=master_skills,
                jd_text=jd_text,
                jd_analysis=jd_analysis,
                selected_projects=selected_proj_dicts,
                min_skills=8,
                max_skills=14,
                is_analyst_or_non_tech=is_analyst_or_non_tech
            )
            doc.skills = curated_skills
            rationale["skills_selectivity"] = skill_rat

        # 4. Tailor Experience Bullets & Generate Suggestions
        tailored_exp, omitted_bullets, suggested_upgrades = cls.select_and_tailor_experience(
            experiences=profile_snapshot.get("experiences", []),
            jd_text=jd_text,
            jd_analysis=jd_analysis,
            is_analyst_or_non_tech=is_analyst_or_non_tech,
            position=position
        )
        if tailored_exp:
            doc.experience = tailored_exp
            if omitted_bullets:
                rationale["omitted_master_bullets"] = omitted_bullets
            if suggested_upgrades:
                rationale["suggested_bullets"] = suggested_upgrades

        # 5. Adapt Summary
        # If doc summary is empty, generic, or still software-developer focused for an analyst role, synthesize tailored summary
        current_sum = (doc.summary or "").strip().lower()
        needs_synthesis = (
            not doc.summary
            or is_analyst_or_non_tech and ("software developer" in current_sum or "software engineer" in current_sum or "modern web frameworks" in current_sum or current_sum == master_profile.get("summary", "").strip().lower())
        )
        if needs_synthesis:
            doc.summary = cls.synthesize_tailored_summary(
                profile_snapshot=profile_snapshot,
                position=position,
                company=company,
                jd_text=jd_text,
                jd_analysis=jd_analysis,
                selected_skills=doc.skills,
                selected_projects=doc.projects,
                is_analyst_or_non_tech=is_analyst_or_non_tech
            )

        # 6. Filter Certifications & Achievements
        selected_certs = cls.filter_certifications(
            certifications=profile_snapshot.get("certifications", []),
            jd_text=jd_text,
            jd_analysis=jd_analysis,
            max_certs=2,
            is_analyst_or_non_tech=is_analyst_or_non_tech
        )
        if selected_certs:
            doc.certifications = selected_certs

        if len(doc.achievements) > 3:
            doc.achievements = doc.achievements[:3]

        return doc, rationale
