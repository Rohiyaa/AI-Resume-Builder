from typing import List, Dict, Any, Tuple
from app.models.entities import Education
from app.schemas.payloads import JDAnalysisSchema, ResumeEducationItem

class EducationEligibilityEngine:
    """
    Deterministic application rules for evaluating whether ongoing degrees (e.g. MCA 2027)
    vs completed degrees (e.g. BCA) should be included for a given JD.
    """
    @staticmethod
    def select_eligible_education(
        educations: List[Education],
        jd_analysis: JDAnalysisSchema,
        user_override: bool = None
    ) -> Tuple[List[ResumeEducationItem], List[str]]:
        selected: List[ResumeEducationItem] = []
        rationale: List[str] = []

        for edu in educations:
            is_ongoing = edu.status.lower() in ("ongoing", "pursuing", "in progress", "current")
            
            if not is_ongoing:
                # Rule: Never hide a completed degree merely because an ongoing degree exists or is filtered
                selected.append(EducationEligibilityEngine._to_schema(edu))
                rationale.append(f"Included completed degree '{edu.degree}' ({edu.institution}).")
                continue

            # Evaluate ongoing education (such as MCA expected 2027)
            if user_override is True:
                selected.append(EducationEligibilityEngine._to_schema(edu))
                rationale.append(f"Included ongoing '{edu.degree}' due to explicit user override.")
                continue
            elif user_override is False:
                rationale.append(f"Excluded ongoing '{edu.degree}' due to explicit user override.")
                continue

            grad_year = edu.expected_graduation_year
            target_years = jd_analysis.target_graduation_years

            # Rule 1: Explicit graduation batch match
            if grad_year and target_years and grad_year in target_years:
                selected.append(EducationEligibilityEngine._to_schema(edu))
                rationale.append(
                    f"Included ongoing '{edu.degree}' (Batch {grad_year}) because JD explicitly targets {target_years}."
                )
            # Rule 2: Explicit graduation batch mismatch (e.g., JD strictly wants 2025/2026 grad, ongoing is 2027)
            elif grad_year and target_years and grad_year not in target_years:
                rationale.append(
                    f"Excluded ongoing '{edu.degree}' (Batch {grad_year}) because JD restricts eligibility to {target_years}."
                )
            # Rule 3: Internship or benefits from showing ongoing postgrad when no batch restriction conflicts
            elif jd_analysis.is_internship or not target_years:
                selected.append(EducationEligibilityEngine._to_schema(edu))
                rationale.append(
                    f"Included ongoing '{edu.degree}' as no conflicting graduation batch restriction was stated in the JD."
                )

        return selected, rationale

    @staticmethod
    def _to_schema(edu: Education) -> ResumeEducationItem:
        end_label = edu.end_date or (f"Expected {edu.expected_graduation_year}" if edu.expected_graduation_year else "Present")
        return ResumeEducationItem(
            id=edu.id,
            institution=edu.institution,
            degree=edu.degree,
            specialization=edu.specialization or "",
            start_date=edu.start_date or "",
            end_date=end_label,
            grade=edu.grade or "",
            status=edu.status,
            highlights=edu.achievements or []
        )