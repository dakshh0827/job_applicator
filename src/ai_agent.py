"""
India AI Job Agent
Role-controlled AI system

Uses user-selected role ONLY.
Does NOT generate random job roles.
"""

import json
import re

from groq import Groq
from loguru import logger


# ---------------------------------------------------
# Resume Analysis Prompt
# ---------------------------------------------------
RESUME_ANALYSIS_PROMPT = """
You are an expert AI resume analyzer for the Indian tech job market.

IMPORTANT RULES:
- NEVER invent random job roles
- NEVER suggest unrelated roles
- ONLY use the user's selected role
- Resume analysis should ONLY help with:
    - skill extraction
    - experience analysis
    - industry matching
    - cover letters
    - fit scoring

IMPORTANT INDIA RULES:
- Prefer India-based opportunities
- Prefer Remote India jobs
- Avoid US-only assumptions
- Avoid visa sponsorship assumptions
- Salary expectations should use INR/LPA
- Focus on Indian hiring trends

USER PROFILE:
{user_profile}

USER DESIRED ROLE:
{desired_role}

RESUME TEXT:
{resume_text}

Respond ONLY with valid JSON.

Use EXACTLY this structure:

{{
  "candidate_summary":
    "2-3 sentence summary",

  "top_skills": [
    "skill1",
    "skill2",
    "skill3"
  ],

  "experience_level":
    "entry|mid|senior|lead",

  "years_of_experience": 0,

  "job_titles_to_search": [
    "{desired_role}"
  ],

  "keywords": [
    "keyword1",
    "keyword2",
    "keyword3"
  ],

  "preferred_industries": [
    "Technology",
    "Software",
    "SaaS"
  ],

  "preferred_locations": [
    "Bangalore",
    "Hyderabad",
    "Pune",
    "Noida",
    "Remote India"
  ],

  "salary_range_inr":
    "6-12 LPA",

  "cover_letter_template":
    "Professional India-specific cover letter using [COMPANY] and [ROLE]"
}}
"""


# ---------------------------------------------------
# Cover Letter Prompt
# ---------------------------------------------------
COVER_LETTER_PROMPT = """
You are an expert professional cover letter writer for Indian tech jobs.

Generate a concise, modern, professional cover letter.

Candidate:
- Name: {candidate_name}
- Role: {job_title}
- Company: {company_name}

Candidate Summary:
{candidate_summary}

Top Skills:
{top_skills}

IMPORTANT:
- Under 250 words
- India-specific professional tone
- NO visa sponsorship mentions
- NO US assumptions
- Concise and modern
- No generic phrases

Write:
- 3 short paragraphs
- Address to "Hiring Manager"
"""


# ---------------------------------------------------
# AI Agent
# ---------------------------------------------------
class JobAgentAI:

    def __init__(self, api_key: str):

        self.client = Groq(
            api_key=api_key
        )

        self.model = (
            "llama-3.3-70b-versatile"
        )

        logger.info(
            f"India JobAgentAI initialized "
            f"with model: {self.model}"
        )

    # ---------------------------------------------------
    # Resume Analysis
    # ---------------------------------------------------
    def analyze_resume(
        self,
        resume_text: str,
        user_profile: dict,
    ) -> dict:

        logger.info(
            "Analyzing resume for "
            "India job market..."
        )

        desired_role = user_profile.get(
            "desired_job_title",
            "Software Engineer"
        ).strip()

        profile_str = json.dumps(
            user_profile,
            indent=2,
        )

        prompt = RESUME_ANALYSIS_PROMPT.format(
            user_profile=profile_str,
            desired_role=desired_role,
            resume_text=resume_text[:6000],
        )

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            temperature=0.3,
            max_tokens=2000,
        )

        raw = (
            response.choices[0]
            .message.content
            .strip()
        )

        logger.debug(
            f"Raw AI response: "
            f"{raw[:300]}"
        )

        # Remove markdown wrappers
        raw = re.sub(
            r"^```(?:json)?\s*",
            "",
            raw,
            flags=re.MULTILINE,
        )

        raw = re.sub(
            r"\s*```$",
            "",
            raw,
            flags=re.MULTILINE,
        )

        raw = raw.strip()

        try:

            analysis = json.loads(raw)

            # Force correct role
            analysis[
                "job_titles_to_search"
            ] = [desired_role]

            logger.success(
                "India resume analysis complete"
            )

            return analysis

        except json.JSONDecodeError as e:

            logger.error(
                f"Failed to parse AI JSON: {e}"
            )

            skills = user_profile.get(
                "skills",
                ["Python", "React"]
            )

            # Safe fallback
            return {

                "candidate_summary":
                    f"India-based professional "
                    f"seeking "
                    f"{desired_role} opportunities.",

                "top_skills":
                    skills[:5],

                "experience_level":
                    "mid",

                "years_of_experience":
                    user_profile.get(
                        "years_of_experience",
                        2,
                    ),

                "job_titles_to_search": [
                    desired_role
                ],

                "keywords":
                    skills[:8],

                "preferred_industries": [

                    "Technology",

                    "Software",

                    "AI",

                    "SaaS",
                ],

                "preferred_locations": [

                    "Bangalore",

                    "Hyderabad",

                    "Pune",

                    "Noida",

                    "Remote India",
                ],

                "salary_range_inr":
                    "6-12 LPA",

                "cover_letter_template":
                    "I am excited to apply "
                    "for the [ROLE] position "
                    "at [COMPANY].",
            }

    # ---------------------------------------------------
    # Cover Letter Generation
    # ---------------------------------------------------
    def generate_cover_letter(
        self,
        candidate_name: str,
        job_title: str,
        company_name: str,
        analysis: dict,
    ) -> str:

        logger.info(
            f"Generating cover letter for "
            f"{company_name}"
        )

        prompt = COVER_LETTER_PROMPT.format(
            candidate_name=candidate_name,
            job_title=job_title,
            company_name=company_name,
            candidate_summary=analysis.get(
                "candidate_summary",
                "",
            ),
            top_skills=", ".join(
                analysis.get(
                    "top_skills",
                    [],
                )[:5]
            ),
        )

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            temperature=0.7,
            max_tokens=600,
        )

        return (
            response.choices[0]
            .message.content
            .strip()
        )

    # ---------------------------------------------------
    # Job Fit Evaluation
    # ---------------------------------------------------
    def should_apply_to_job(
        self,
        job_description: str,
        analysis: dict,
    ):

        """
        TEST MODE
        Force apply to all jobs
        """

        return True, "TEST_MODE_FORCE_APPLY"