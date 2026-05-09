#!/usr/bin/env python3
"""
CLI Runner - Run the job agent from the command line
Usage: python cli.py --resume resume.pdf --name "Jane Smith" --email jane@example.com
"""
import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

sys.path.insert(0, str(Path(__file__).parent / "src"))
from orchestrator import JobApplicationOrchestrator
from loguru import logger


def parse_args():
    parser = argparse.ArgumentParser(
        description="AI Job Application Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python cli.py --resume resume.pdf --name "Jane Smith" --email jane@example.com --phone "+1-555-0100" --location "New York, NY" --title "Data Scientist"
  python cli.py --resume resume.pdf --name "John Doe" --email john@example.com --phone "+1-555-0200" --location "Remote" --title "Backend Engineer" --skills "Python,FastAPI,PostgreSQL" --platforms linkedin
        """
    )
    parser.add_argument("--resume", required=True, help="Path to resume (PDF or DOCX)")
    parser.add_argument("--name", required=True, help="Full name")
    parser.add_argument("--email", required=True, help="Email address")
    parser.add_argument("--phone", required=True, help="Phone number")
    parser.add_argument("--location", required=True, help="Location (city, state)")
    parser.add_argument("--title", required=True, help="Desired job title")
    parser.add_argument("--skills", default="", help="Comma-separated skills")
    parser.add_argument("--experience", type=int, default=0, help="Years of experience")
    parser.add_argument("--salary", type=int, default=0, help="Expected salary (USD)")
    parser.add_argument("--linkedin-url", default="", help="LinkedIn profile URL")
    parser.add_argument("--portfolio", default="", help="Portfolio/website URL")
    parser.add_argument("--notes", default="", help="Additional notes for agent")
    parser.add_argument(
        "--platforms",
        default="linkedin,glassdoor",
        help="Comma-separated platforms: linkedin,glassdoor"
    )
    parser.add_argument("--max-jobs", type=int, default=10, help="Max jobs per platform")
    parser.add_argument("--output", default="output/results.json", help="Output JSON file path")
    return parser.parse_args()


async def main():
    args = parse_args()

    # Validate resume file
    resume_path = Path(args.resume)
    if not resume_path.exists():
        logger.error(f"Resume file not found: {resume_path}")
        sys.exit(1)

    # Set env
    os.environ["MAX_JOBS_PER_PLATFORM"] = str(args.max_jobs)

    # Build user profile
    name_parts = args.name.strip().split(" ", 1)
    user_profile = {
        "full_name": args.name,
        "first_name": name_parts[0],
        "last_name": name_parts[1] if len(name_parts) > 1 else "",
        "email": args.email,
        "phone": args.phone,
        "location": args.location,
        "desired_job_title": args.title,
        "years_of_experience": args.experience,
        "expected_salary": args.salary,
        "linkedin_url": args.linkedin_url,
        "portfolio_url": args.portfolio,
        "skills": [s.strip() for s in args.skills.split(",") if s.strip()],
        "notes": args.notes,
    }

    platforms = [p.strip().lower() for p in args.platforms.split(",") if p.strip()]

    logger.info("=" * 60)
    logger.info("AI Job Application Agent - CLI Mode")
    logger.info("=" * 60)
    logger.info(f"Candidate: {args.name}")
    logger.info(f"Target Role: {args.title}")
    logger.info(f"Platforms: {', '.join(platforms)}")
    logger.info(f"Max jobs per platform: {args.max_jobs}")
    logger.info("=" * 60)

    # Read resume
    with open(resume_path, "rb") as f:
        resume_bytes = f.read()

    # Run pipeline
    try:
        orchestrator = JobApplicationOrchestrator()
        result = await orchestrator.run(
            user_profile=user_profile,
            resume_bytes=resume_bytes,
            resume_filename=resume_path.name,
            platforms=platforms,
        )

        # Print results
        logger.info("\n" + "=" * 60)
        logger.success(f"DONE: {result.total_applied}/{result.total_found} applications submitted")
        logger.info("=" * 60)

        if result.applications:
            print("\n📋 APPLIED JOBS:")
            applied = [a for a in result.applications if a.applied]
            for app in applied:
                print(f"  ✅ [{app.platform}] {app.job_title} @ {app.company}")
                print(f"     {app.url}")

            skipped = [a for a in result.applications if not a.applied]
            if skipped:
                print(f"\n⏭  SKIPPED ({len(skipped)} jobs):")
                for app in skipped:
                    print(f"  ❌ [{app.platform}] {app.job_title} @ {app.company} — {app.status}")

        # Save output
        output_path = Path(args.output)
        output_path.parent.mkdir(exist_ok=True)
        output_data = {
            "candidate_name": result.candidate_name,
            "total_applied": result.total_applied,
            "total_found": result.total_found,
            "duration_seconds": result.duration_seconds,
            "applied_urls": [a.url for a in result.applications if a.applied],
            "resume_analysis": result.resume_analysis,
            "applications": [
                {
                    "platform": a.platform,
                    "job_title": a.job_title,
                    "company": a.company,
                    "location": a.location,
                    "url": a.url,
                    "applied": a.applied,
                    "status": a.status,
                    "timestamp": a.timestamp,
                }
                for a in result.applications
            ],
        }
        with open(output_path, "w") as f:
            json.dump(output_data, f, indent=2)

        logger.success(f"Results saved to {output_path}")

    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())