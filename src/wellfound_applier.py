"""
Wellfound Job Applier
India + Remote Startup Jobs
"""

import asyncio
import random

from pathlib import Path
from dataclasses import dataclass
from typing import Optional

from playwright.async_api import (
    async_playwright,
    Browser,
    BrowserContext,
    Page,
)

from loguru import logger


# ---------------------------------------------------
# Job Model
# ---------------------------------------------------
@dataclass
class JobResult:
    title: str
    company: str
    location: str
    url: str
    applied: bool = False
    status: str = "pending"
    error: Optional[str] = None


# ---------------------------------------------------
# Wellfound Applier
# ---------------------------------------------------
class WellfoundApplier:

    def __init__(
        self,
        headless: bool = False,
        delay: float = 7.0,
    ):

        self.headless = headless
        self.delay = delay

        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None

        self.is_logged_in = False

    # ---------------------------------------------------
    # Start Browser
    # ---------------------------------------------------
    async def start(self):

        self.playwright = (
            await async_playwright().start()
        )

        self.browser = (
            await self.playwright.chromium.launch(
                headless=self.headless,
                slow_mo=700,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--disable-dev-shm-usage",
                    "--no-sandbox",
                    "--start-maximized",
                ],
            )
        )

        storage = (
            "wellfound_state.json"
            if Path(
                "wellfound_state.json"
            ).exists()
            else None
        )

        self.context = (
            await self.browser.new_context(
                viewport={
                    "width": 1366,
                    "height": 768,
                },
                locale="en-IN",
                timezone_id="Asia/Kolkata",
                storage_state=storage,
                user_agent=(
                    "Mozilla/5.0 "
                    "(Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 "
                    "(KHTML, like Gecko) "
                    "Chrome/124.0.0.0 "
                    "Safari/537.36"
                ),
            )
        )

        self.page = (
            await self.context.new_page()
        )

        # Anti-bot patches
        await self.page.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined
        });

        window.chrome = {
            runtime: {}
        };

        Object.defineProperty(navigator, 'plugins', {
            get: () => [1,2,3]
        });

        Object.defineProperty(navigator, 'languages', {
            get: () => ['en-IN', 'en']
        });
        """)

        logger.info(
            "Wellfound browser launched"
        )

    # ---------------------------------------------------
    # Login
    # ---------------------------------------------------
    async def manual_login_handoff(
        self
    ) -> bool:

        logger.info(
            "Opening Wellfound login..."
        )

        await self.page.goto(
            "https://wellfound.com/login",
            wait_until="networkidle",
        )

        logger.info(
            "\n"
            + "=" * 60
            + "\nLOGIN REQUIRED\n"
            + "Please login manually.\n"
            + "Waiting up to 7 minutes...\n"
            + "=" * 60
        )

        try:

            await self.page.wait_for_function(
                """
                () =>
                    window.location.href.includes('wellfound.com')
                    &&
                    !window.location.href.includes('/login')
                """,
                timeout=420000,
            )

            self.is_logged_in = True

            await self.context.storage_state(
                path="wellfound_state.json"
            )

            logger.success(
                "Wellfound login successful"
            )

            return True

        except Exception as e:

            logger.error(
                f"Wellfound login failed: {e}"
            )

            return False

    # ---------------------------------------------------
    # Main Search Flow
    # ---------------------------------------------------
    async def search_and_apply(
        self,
        search_queries: list[str],
        user_profile: dict,
        analysis: dict,
        ai_agent,
        max_jobs: int = 5,
    ) -> list[JobResult]:

        if not self.is_logged_in:

            await self.page.goto(
                "https://wellfound.com/jobs",
                wait_until="domcontentloaded",
            )

            if "wellfound.com" in self.page.url:

                self.is_logged_in = True

                logger.success(
                    "Using saved Wellfound session"
                )

            else:

                success = (
                    await self.manual_login_handoff()
                )

                if not success:
                    return []

        results = []

        applied_count = 0

        for query in search_queries:

            if applied_count >= max_jobs:
                break

            logger.info(
                f"Searching Wellfound for: "
                f"{query}"
            )

            jobs = await self._search_jobs(
                query
            )

            for job in jobs:

                if applied_count >= max_jobs:
                    break

                logger.info(
                    f"Processing "
                    f"{job.title} @ "
                    f"{job.company}"
                )

                applied = (
                    await self._apply_to_job(
                        job,
                        user_profile,
                        analysis,
                        ai_agent,
                    )
                )

                job.applied = applied

                results.append(job)

                if applied:
                    applied_count += 1

                await asyncio.sleep(
                    random.uniform(5, 10)
                )

        return results

    # ---------------------------------------------------
    # Search Jobs
    # ---------------------------------------------------
    async def _search_jobs(
        self,
        query: str,
        max_results: int = 5,
    ) -> list[JobResult]:

        jobs = []

        try:

            search_url = (
                "https://wellfound.com/jobs"
                f"?query={query.replace(' ', '%20')}"
            )

            await self.page.goto(
                search_url,
                wait_until="domcontentloaded",
            )

            await asyncio.sleep(5)

            # Human scrolling
            for _ in range(6):

                await self.page.mouse.wheel(
                    0,
                    random.randint(400, 900),
                )

                await asyncio.sleep(
                    random.uniform(1, 2)
                )

            cards = (
                await self.page.query_selector_all(
                    "[data-test='StartupResult'], "
                    ".styles_component__UCLp3"
                )
            )

            logger.info(
                f"Found {len(cards)} "
                f"Wellfound job cards"
            )

            for card in cards[:max_results]:

                try:

                    title_el = (
                        await card.query_selector(
                            "h2, h3, strong"
                        )
                    )

                    company_el = (
                        await card.query_selector(
                            "span"
                        )
                    )

                    link_el = (
                        await card.query_selector(
                            "a[href*='/jobs/']"
                        )
                    )

                    title = (
                        (
                            await title_el.text_content()
                        ).strip()
                        if title_el
                        else "Unknown"
                    )

                    company = (
                        (
                            await company_el.text_content()
                        ).strip()
                        if company_el
                        else "Unknown"
                    )

                    href = (
                        await link_el.get_attribute(
                            "href"
                        )
                        if link_el
                        else ""
                    )

                    if href:

                        if href.startswith("/"):

                            url = (
                                "https://wellfound.com"
                                + href
                            )

                        else:
                            url = href

                        jobs.append(
                            JobResult(
                                title=title,
                                company=company,
                                location="India/Remote",
                                url=url,
                            )
                        )

                except Exception as e:

                    logger.warning(
                        f"Parse error: {e}"
                    )

        except Exception as e:

            logger.error(
                f"Wellfound search error: {e}"
            )

        return jobs

    # ---------------------------------------------------
    # Apply Flow
    # ---------------------------------------------------
    async def _apply_to_job(
        self,
        job: JobResult,
        user_profile: dict,
        analysis: dict,
        ai_agent,
    ) -> bool:

        try:

            await self.page.goto(
                job.url,
                wait_until="domcontentloaded",
            )

            await asyncio.sleep(4)

            desc_el = (
                await self.page.query_selector(
                    "body"
                )
            )

            job_desc = (
                await desc_el.text_content()
                if desc_el else ""
            )

            should_apply, reason = (
                ai_agent.should_apply_to_job(
                    job_desc,
                    analysis,
                )
            )

            if not should_apply:

                logger.info(
                    f"Skipping: {reason}"
                )

                job.status = (
                    f"skipped: {reason}"
                )

                return False

            apply_btn = (
                await self.page.query_selector(
                    "button:has-text('Apply'), "
                    "button:has-text('Easy Apply'), "
                    "a:has-text('Apply')"
                )
            )

            if not apply_btn:

                logger.info(
                    "No apply button found"
                )

                job.status = "no_apply"

                return False

            await apply_btn.click()

            await asyncio.sleep(3)

            success = (
                await self._fill_application(
                    user_profile,
                    analysis,
                    ai_agent,
                    job,
                )
            )

            job.status = (
                "applied"
                if success
                else "failed"
            )

            return success

        except Exception as e:

            logger.error(
                f"Apply error: {e}"
            )

            job.status = (
                f"error: {str(e)[:100]}"
            )

            return False

    # ---------------------------------------------------
    # Fill Application
    # ---------------------------------------------------
    async def _fill_application(
        self,
        user_profile: dict,
        analysis: dict,
        ai_agent,
        job: JobResult,
    ) -> bool:

        try:

            await asyncio.sleep(
                random.uniform(2, 4)
            )

            # Upload Resume
            file_inputs = (
                await self.page.query_selector_all(
                    "input[type='file']"
                )
            )

            for fi in file_inputs:

                try:

                    resume_path = Path(
                        "uploads/resume.pdf"
                    )

                    if resume_path.exists():

                        await fi.set_input_files(
                            str(resume_path)
                        )

                        logger.info(
                            "Resume uploaded"
                        )

                except:
                    pass

            # Fill Inputs
            fields = [

                (
                    "input[type='email']",
                    user_profile.get(
                        "email",
                        "",
                    ),
                ),

                (
                    "input[type='tel']",
                    user_profile.get(
                        "phone",
                        "",
                    ),
                ),
            ]

            for selector, value in fields:

                try:

                    inp = (
                        await self.page.query_selector(
                            selector
                        )
                    )

                    if inp:

                        current = (
                            await inp.input_value()
                        )

                        if not current:
                            await inp.fill(value)

                except:
                    pass

            # Cover letter
            textareas = (
                await self.page.query_selector_all(
                    "textarea"
                )
            )

            for ta in textareas:

                try:

                    val = (
                        await ta.input_value()
                    )

                    if not val:

                        cover = (
                            ai_agent.generate_cover_letter(
                                candidate_name=user_profile.get(
                                    "full_name",
                                    "",
                                ),
                                job_title=job.title,
                                company_name=job.company,
                                analysis=analysis,
                            )
                        )

                        await ta.fill(
                            cover[:1800]
                        )

                except:
                    pass

            # Final submit
            submit_btn = (
                await self.page.query_selector(
                    "button:has-text('Submit'), "
                    "button:has-text('Apply'), "
                    "button[type='submit']"
                )
            )

            if submit_btn:

                await submit_btn.click()

                await asyncio.sleep(5)

                logger.success(
                    f"Applied to "
                    f"{job.title}"
                )

                return True

            return False

        except Exception as e:

            logger.error(
                f"Application form error: {e}"
            )

            return False

    # ---------------------------------------------------
    # Cleanup
    # ---------------------------------------------------
    async def close(self):

        try:

            if self.browser:
                await self.browser.close()

            if hasattr(self, "playwright"):
                await self.playwright.stop()

        except:
            pass

        logger.info(
            "Wellfound browser closed"
        )