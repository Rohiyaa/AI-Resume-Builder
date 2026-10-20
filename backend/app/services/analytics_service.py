from datetime import date, timedelta
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.entities import JobApplication, Resume, ActivityEvent

class AnalyticsService:
    """
    Computes summary cards, status breakdowns, and 365-day GitHub-style contribution streaks.
    Strictly distinguishes between RESUME_GENERATED and APPLICATION_SUBMITTED.
    """
    SUBMITTED_STATUSES = {"Applied", "Assessment", "Interview", "Offer", "Rejected", "Withdrawn"}

    @staticmethod
    def record_unique_daily_event(
        db: Session,
        user_id: int,
        event_type: str,
        event_date: date,
        resume_id: int = None,
        job_application_id: int = None
    ):
        existing = db.query(ActivityEvent).filter(
            ActivityEvent.user_id == user_id,
            ActivityEvent.event_type == event_type,
            ActivityEvent.resume_id == resume_id,
            ActivityEvent.job_application_id == job_application_id,
            ActivityEvent.event_date == event_date
        ).first()
        if not existing:
            ev = ActivityEvent(
                user_id=user_id,
                resume_id=resume_id,
                job_application_id=job_application_id,
                event_type=event_type,
                event_date=event_date
            )
            db.add(ev)

    @staticmethod
    def get_summary(db: Session, user_id: int = 1) -> Dict[str, Any]:
        today = date.today()
        week_start = today - timedelta(days=today.weekday())
        month_start = today.replace(day=1)

        total_resumes = db.query(func.count(Resume.id)).filter(Resume.user_id == user_id).scalar() or 0
        submitted_query = db.query(JobApplication).filter(
            JobApplication.user_id == user_id,
            JobApplication.status.in_(AnalyticsService.SUBMITTED_STATUSES)
        )
        total_submitted = submitted_query.count()
        apps_today = submitted_query.filter(JobApplication.application_date == today).count()
        apps_week = submitted_query.filter(JobApplication.application_date >= week_start).count()
        apps_month = submitted_query.filter(JobApplication.application_date >= month_start).count()

        unique_companies = db.query(func.count(func.distinct(JobApplication.company))).filter(
            JobApplication.user_id == user_id
        ).scalar() or 0

        top_role_row = db.query(
            JobApplication.position, func.count(JobApplication.id).label("cnt")
        ).filter(JobApplication.user_id == user_id).group_by(JobApplication.position).order_by(func.count(JobApplication.id).desc()).first()

        top_tpl_row = db.query(
            Resume.template_key, func.count(Resume.id).label("cnt")
        ).filter(Resume.user_id == user_id).group_by(Resume.template_key).order_by(func.count(Resume.id).desc()).first()

        status_rows = db.query(
            JobApplication.status, func.count(JobApplication.id)
        ).filter(JobApplication.user_id == user_id).group_by(JobApplication.status).all()

        return {
            "total_resumes_generated": total_resumes,
            "total_applications_submitted": total_submitted,
            "applications_today": apps_today,
            "applications_this_week": apps_week,
            "applications_this_month": apps_month,
            "unique_companies": unique_companies,
            "most_targeted_role": top_role_row[0] if top_role_row else "N/A",
            "most_used_template": top_tpl_row[0] if top_tpl_row else "technical",
            "status_breakdown": {status: count for status, count in status_rows}
        }

    @staticmethod
    def get_heatmap_and_streaks(db: Session, user_id: int = 1, mode: str = "applications") -> Dict[str, Any]:
        today = date.today()
        start_date = today - timedelta(days=364)

        events = db.query(ActivityEvent).filter(
            ActivityEvent.user_id == user_id,
            ActivityEvent.event_date >= start_date,
            ActivityEvent.event_date <= today
        ).all()

        daily_map: Dict[str, Dict[str, int]] = {}
        for i in range(365):
            d_str = (start_date + timedelta(days=i)).isoformat()
            daily_map[d_str] = {"generations": 0, "applications": 0}

        for ev in events:
            d_str = ev.event_date.isoformat()
            if d_str in daily_map:
                if ev.event_type == "RESUME_GENERATED":
                    daily_map[d_str]["generations"] += 1
                elif ev.event_type == "APPLICATION_SUBMITTED":
                    daily_map[d_str]["applications"] += 1

        # Calculate streaks based on selected mode ("applications" or "generations")
        longest_streak = 0
        current_streak = 0
        running = 0
        total_active_days = 0
        total_activity = 0

        sorted_dates = sorted(daily_map.keys())
        for d_str in sorted_dates:
            count = daily_map[d_str][mode]
            total_activity += count
            if count > 0:
                running += 1
                total_active_days += 1
                if running > longest_streak:
                    longest_streak = running
            else:
                running = 0

        # Current streak checks today or yesterday backwards
        check_day = today
        if daily_map.get(check_day.isoformat(), {}).get(mode, 0) == 0:
            check_day = today - timedelta(days=1)

        while check_day >= start_date:
            if daily_map.get(check_day.isoformat(), {}).get(mode, 0) > 0:
                current_streak += 1
                check_day -= timedelta(days=1)
            else:
                break

        cells = [
            {
                "date": d_str,
                "generations": counts["generations"],
                "applications": counts["applications"],
                "active_count": counts[mode]
            }
            for d_str, counts in sorted(daily_map.items())
        ]

        return {
            "mode": mode,
            "current_streak": current_streak,
            "longest_streak": longest_streak,
            "total_active_days": total_active_days,
            "total_activity": total_activity,
            "cells": cells
        }