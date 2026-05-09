# orchestrator.py

"""
India Job Application Orchestrator
LinkedIn + Naukri
"""

import os

from pathlib import Path
from dataclasses import dataclass
from datetime import datetime

from dotenv import load_dotenv
from loguru import logger

from resume_parser import ResumeParser
from ai_agent import JobAgentAI
from linkedin_applier import LinkedInApplier
from naukri_applier import NaukriApplier

load_dotenv()


# ---------------------------------------------------
# Result Models
# ---------------------------------------------------
@dataclass
class ApplicationResult:
    platform: str
    job_title: str
    company: str
    location: str
    url: str
    applied: bool
    status: str
    timestamp: str


@dataclass
class OrchestratorResult:
    candidate_name: str
    resume_analysis: dict
    applications: list[ApplicationResult]
    total_applied: int
    total_found: int
    duration_seconds: float


# ---------------------------------------------------
# Main Orchestrator
# ---------------------------------------------------
class JobApplicationOrchestrator:

    def __init__(self):

        groq_api_key = os.getenv(
            "GROQ_API_KEY"
        )

        if not groq_api_key:
            raise ValueError(
                "GROQ_API_KEY not set"
            )

        self.ai_agent = JobAgentAI(
            api_key=groq_api_key
        )

        self.resume_parser = ResumeParser()

        self.headless = (
            os.getenv(
                "HEADLESS",
                "false"
            ).lower() == "true"
        )

        self.delay = float(
            os.getenv(
                "APPLICATION_DELAY_SECONDS",
                "5"
            )
        )

        self.max_jobs = int(
            os.getenv(
                "MAX_JOBS_PER_PLATFORM",
                "5"
            )
        )

    # ---------------------------------------------------
    # Main Pipeline
    # ---------------------------------------------------
    async def run(
        self,
        user_profile: dict,
        resume_bytes: bytes,
        resume_filename: str,
        platforms: list[str] = None,
    ) -> OrchestratorResult:

        start_time = datetime.now()

        platforms = platforms or [
            "linkedin",
            "naukri",
        ]

        candidate_name = user_profile.get(
            "full_name",
            "Unknown"
        )

        logger.info(
            f"Starting pipeline for "
            f"{candidate_name}"
        )

        # ---------------------------------------------------
        # Parse Resume
        # ---------------------------------------------------
        resume_text = self.resume_parser.parse(
            resume_bytes,
            resume_filename,
        )

        logger.info(
            f"Resume parsed: "
            f"{len(resume_text)} chars"
        )

        # ---------------------------------------------------
        # Save uploaded resume temporarily
        # ---------------------------------------------------
        resume_ext = (
            Path(resume_filename)
            .suffix
        )

        temp_resume_path = Path(
            f"temp_resume{resume_ext}"
        )

        with open(
            temp_resume_path,
            "wb"
        ) as f:

            f.write(resume_bytes)

        user_profile[
            "resume_path"
        ] = str(
            temp_resume_path.absolute()
        )

        logger.success(
            f"Resume stored at "
            f"{temp_resume_path}"
        )

        # ---------------------------------------------------
        # AI Resume Analysis
        # ---------------------------------------------------
        analysis = self.ai_agent.analyze_resume(
            resume_text,
            user_profile,
        )

        desired_role = user_profile.get(
            "desired_job_title",
            "Software Engineer"
        ).strip()

        location = user_profile.get(
            "location",
            "India"
        ).strip()

        search_queries = (
            self._build_search_queries(
                desired_role,
                location,
            )
        )

        logger.info(
            f"Search queries: "
            f"{search_queries}"
        )

        analysis[
            "linkedin_search_queries"
        ] = search_queries

        analysis[
            "naukri_search_queries"
        ] = search_queries

        analysis[
            "job_titles_to_search"
        ] = [desired_role]

        # ---------------------------------------------------
        # Run Platforms
        # ---------------------------------------------------
        all_applications = []

        # LinkedIn
        if "linkedin" in platforms:

            linkedin_apps = (
                await self._run_linkedin(
                    user_profile,
                    analysis,
                )
            )

            all_applications.extend(
                linkedin_apps
            )

        # Naukri
        if "naukri" in platforms:

            naukri_apps = (
                await self._run_naukri(
                    user_profile,
                    analysis,
                )
            )

            all_applications.extend(
                naukri_apps
            )

        # ---------------------------------------------------
        # Final Result
        # ---------------------------------------------------
        duration = (
            datetime.now() - start_time
        ).total_seconds()

        total_applied = sum(
            1
            for a in all_applications
            if a.applied
        )

        result = OrchestratorResult(
            candidate_name=candidate_name,
            resume_analysis=analysis,
            applications=all_applications,
            total_applied=total_applied,
            total_found=len(all_applications),
            duration_seconds=duration,
        )

        logger.success(
            f"Pipeline complete: "
            f"{total_applied}/"
            f"{len(all_applications)} "
            f"applications submitted"
        )

        # ---------------------------------------------------
        # Cleanup Temp Resume
        # ---------------------------------------------------
        try:

            if temp_resume_path.exists():

                temp_resume_path.unlink()

                logger.info(
                    "Temporary resume deleted"
                )

        except Exception as e:

            logger.warning(
                f"Cleanup failed: {e}"
            )

        return result

    # ---------------------------------------------------
    # Build Queries
    # ---------------------------------------------------
    def _build_search_queries(
        self,
        role: str,
        location: str,
    ) -> list[str]:

        queries = [

            f"{role} {location}",

            f"{role} Remote India",

            f"{role} Bangalore",

            f"{role} Hyderabad",

            f"{role} Pune",

            f"{role} Noida",
        ]

        unique = []

        for q in queries:

            if q not in unique:
                unique.append(q)

        return unique[:6]

    # ---------------------------------------------------
    # LinkedIn
    # ---------------------------------------------------
    async def _run_linkedin(
        self,
        user_profile: dict,
        analysis: dict,
    ) -> list[ApplicationResult]:

        applier = LinkedInApplier(
            headless=self.headless,
            delay=self.delay,
        )

        applications = []

        try:

            await applier.start()

            results = (
                await applier.search_and_apply(
                    search_queries=analysis.get(
                        "linkedin_search_queries",
                        [],
                    ),
                    user_profile=user_profile,
                    analysis=analysis,
                    ai_agent=self.ai_agent,
                    max_jobs=self.max_jobs,
                )
            )

            for r in results:

                applications.append(
                    ApplicationResult(
                        platform="LinkedIn",
                        job_title=r.title,
                        company=r.company,
                        location=r.location,
                        url=r.url,
                        applied=r.applied,
                        status=r.status,
                        timestamp=datetime.now().isoformat(),
                    )
                )

        except Exception as e:

            logger.error(
                f"LinkedIn error: {e}"
            )

        finally:

            await applier.close()

        return applications

    # ---------------------------------------------------
    # Naukri
    # ---------------------------------------------------
    async def _run_naukri(
        self,
        user_profile: dict,
        analysis: dict,
    ) -> list[ApplicationResult]:

        applier = NaukriApplier(
            headless=self.headless,
            delay=self.delay,
        )

        applications = []

        try:

            await applier.start()

            results = (
                await applier.search_and_apply(
                    search_queries=analysis.get(
                        "naukri_search_queries",
                        [],
                    ),
                    user_profile=user_profile,
                    analysis=analysis,
                    ai_agent=self.ai_agent,
                    max_jobs=self.max_jobs,
                )
            )

            for r in results:

                applications.append(
                    ApplicationResult(
                        platform="Naukri",
                        job_title=r.title,
                        company=r.company,
                        location=r.location,
                        url=r.url,
                        applied=r.applied,
                        status=r.status,
                        timestamp=datetime.now().isoformat(),
                    )
                )

        except Exception as e:

            logger.error(
                f"Naukri error: {e}"
            )

        finally:

            await applier.close()

        return applications