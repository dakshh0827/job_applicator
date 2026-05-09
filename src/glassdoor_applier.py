"""
Glassdoor Job Applier - India Optimized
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


@dataclass
class JobResult:
    title: str
    company: str
    location: str
    url: str
    applied: bool = False
    status: str = "pending"
    error: Optional[str] = None


class GlassdoorApplier:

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

    async def start(self):

        self.playwright = await async_playwright().start()

        self.browser = await self.playwright.chromium.launch(
            headless=self.headless,
            slow_mo=800,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
                "--start-maximized",
            ],
        )

        storage = (
            "glassdoor_state.json"
            if Path("glassdoor_state.json").exists()
            else None
        )

        self.context = await self.browser.new_context(
            viewport={"width": 1366, "height": 768},
            locale="en-IN",
            timezone_id="Asia/Kolkata",
            geolocation={"longitude": 77.1025, "latitude": 28.7041},
            permissions=["geolocation"],
            storage_state=storage,
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
        )

        self.page = await self.context.new_page()

        # Anti-bot patches
        await self.page.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined
        });

        window.chrome = {
            runtime: {}
        };

        Object.defineProperty(navigator, 'languages', {
            get: () => ['en-IN', 'en']
        });

        Object.defineProperty(navigator, 'plugins', {
            get: () => [1,2,3,4,5]
        });
        """)

        logger.info("Glassdoor browser launched")

    async def manual_login_handoff(self) -> bool:

        logger.info("Opening Glassdoor login page...")

        await self.page.goto(
            "https://www.glassdoor.co.in/profile/login_input.htm",
            wait_until="networkidle"
        )

        logger.info(
            "\n"
            + "=" * 60 +
            "\nLOGIN REQUIRED\n"
            "Please login manually to Glassdoor.\n"
            "Waiting up to 7 minutes...\n"
            + "=" * 60
        )

        try:

            await self.page.wait_for_function(
                """
                () =>
                    window.location.href.includes('glassdoor')
                    &&
                    !window.location.href.includes('login')
                """,
                timeout=420000
            )

            self.is_logged_in = True

            await self.context.storage_state(
                path="glassdoor_state.json"
            )

            logger.success("Glassdoor login successful")

            return True

        except Exception as e:

            logger.error(f"Glassdoor login timeout: {e}")

            try:
                await self.page.screenshot(
                    path="glassdoor_login_failed.png"
                )
            except:
                pass

            return False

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
                "https://www.glassdoor.co.in/index.htm",
                wait_until="domcontentloaded"
            )

            if "glassdoor" in self.page.url.lower():
                self.is_logged_in = True
                logger.success("Using saved Glassdoor session")

            else:

                success = await self.manual_login_handoff()

                if not success:
                    return []

        results: list[JobResult] = []

        applied_count = 0

        for query in search_queries:

            if applied_count >= max_jobs:
                break

            logger.info(f"Searching Glassdoor for: {query}")

            jobs = await self._search_jobs(query)

            for job in jobs:

                if applied_count >= max_jobs:
                    break

                logger.info(
                    f"Processing {job.title} @ {job.company}"
                )

                applied = await self._apply_to_job(
                    job,
                    user_profile,
                    analysis,
                    ai_agent,
                )

                job.applied = applied

                results.append(job)

                if applied:
                    applied_count += 1

                await asyncio.sleep(
                    random.uniform(5, 10)
                )

        return results

    async def _search_jobs(
        self,
        query: str,
        max_results: int = 5
    ) -> list[JobResult]:

        jobs = []

        try:

            search_url = (
                "https://www.glassdoor.co.in/Job/jobs.htm"
                f"?sc.keyword={query.replace(' ', '+')}"
                "&locT=C"
                "&locId=115"
            )

            await self.page.goto(
                search_url,
                wait_until="domcontentloaded"
            )

            await asyncio.sleep(5)

            # Close popups
            for selector in [
                "button[alt='Close']",
                ".CloseButton",
                ".modal_closeIcon",
                "[data-test='close-button']",
            ]:

                try:

                    btn = await self.page.query_selector(
                        selector
                    )

                    if btn:
                        await btn.click()
                        await asyncio.sleep(1)

                except:
                    pass

            # Human-like scrolling
            for _ in range(6):

                await self.page.mouse.wheel(
                    0,
                    random.randint(400, 900)
                )

                await asyncio.sleep(
                    random.uniform(1.5, 3)
                )

            cards = await self.page.query_selector_all(
                "li[data-test='jobListing'], "
                ".JobCard_jobCardContainer__arQlW, "
                "[data-brandviews]"
            )

            logger.info(f"Found {len(cards)} Glassdoor jobs")

            for card in cards[:max_results]:

                try:

                    title_el = await card.query_selector(
                        "[data-test='job-title'], "
                        ".JobCard_jobTitle___7I6y, "
                        "h3 a"
                    )

                    company_el = await card.query_selector(
                        "[data-test='employer-name'], "
                        ".EmployerProfile_employerName__9MGcV"
                    )

                    location_el = await card.query_selector(
                        "[data-test='emp-location'], "
                        ".JobCard_location__N_iYE"
                    )

                    link_el = await card.query_selector(
                        "a[href*='/job-listing/'], "
                        "a[href*='/partner/jobListing']"
                    )

                    title = (
                        (await title_el.inner_text()).strip()
                        if title_el else "Unknown"
                    )

                    company = (
                        (await company_el.inner_text()).strip()
                        if company_el else "Unknown"
                    )

                    location = (
                        (await location_el.inner_text()).strip()
                        if location_el else ""
                    )

                    href = (
                        await link_el.get_attribute("href")
                        if link_el else ""
                    )

                    if href:

                        if href.startswith("/"):
                            url = (
                                "https://www.glassdoor.co.in"
                                + href
                            )
                        else:
                            url = href

                        jobs.append(
                            JobResult(
                                title=title,
                                company=company,
                                location=location,
                                url=url,
                            )
                        )

                except Exception as e:
                    logger.warning(f"Card parse error: {e}")

        except Exception as e:

            logger.error(f"Glassdoor search error: {e}")

        return jobs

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
                wait_until="domcontentloaded"
            )

            await asyncio.sleep(4)

            # CAPTCHA detection
            captcha = await self.page.query_selector(
                "iframe[src*='captcha']"
            )

            if captcha:
                logger.warning("Glassdoor CAPTCHA detected")
                job.status = "captcha_required"
                return False

            # Close popups
            for selector in [
                "button[alt='Close']",
                ".CloseButton",
                ".modal_closeIcon",
            ]:

                try:

                    btn = await self.page.query_selector(
                        selector
                    )

                    if btn:
                        await btn.click()

                except:
                    pass

            desc_el = await self.page.query_selector(
                ".jobDescriptionContent, "
                "[data-test='jobDescription']"
            )

            job_desc = (
                await desc_el.inner_text()
                if desc_el else ""
            )

            should_apply, reason = ai_agent.should_apply_to_job(
                job_desc,
                analysis,
            )

            if not should_apply:

                logger.info(f"Skipping: {reason}")

                job.status = f"skipped: {reason}"

                return False

            apply_btn = await self.page.query_selector(
                "button[data-test='applyButton'], "
                "a[data-test='applyButton'], "
                "button:has-text('Easy Apply'), "
                "button:has-text('Apply Now'), "
                "button:has-text('Apply')"
            )

            if not apply_btn:

                logger.info("No apply button found")

                job.status = "no_apply_button"

                return False

            await apply_btn.click()

            await asyncio.sleep(3)

            current_url = self.page.url

            # External redirects
            if "glassdoor" not in current_url.lower():

                logger.info(
                    f"External redirect: {current_url}"
                )

                job.status = "external_redirect"

                job.url = current_url

                await self._try_fill_external_form(
                    user_profile
                )

                return False

            success = await self._handle_apply_flow(
                user_profile,
                analysis,
                ai_agent,
                job,
            )

            job.status = "applied" if success else "failed"

            return success

        except Exception as e:

            logger.error(f"Apply error: {e}")

            try:

                html = await self.page.content()

                with open(
                    "glassdoor_failed.html",
                    "w",
                    encoding="utf-8"
                ) as f:
                    f.write(html)

            except:
                pass

            job.status = f"error: {str(e)[:100]}"
            job.error = str(e)

            return False

    async def _handle_apply_flow(
        self,
        user_profile: dict,
        analysis: dict,
        ai_agent,
        job: JobResult,
    ) -> bool:

        try:

            for step in range(8):

                await asyncio.sleep(
                    random.uniform(1.5, 3)
                )

                # Resume upload
                file_inputs = await self.page.query_selector_all(
                    "input[type='file']"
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

                            logger.info("Resume uploaded")

                    except Exception as e:
                        logger.warning(
                            f"Upload error: {e}"
                        )

                # Indian phone formatting
                phone = user_profile.get(
                    "phone",
                    ""
                ).strip()

                if phone:

                    phone = (
                        phone
                        .replace(" ", "")
                        .replace("-", "")
                    )

                    if not phone.startswith("+91"):

                        if phone.startswith("0"):
                            phone = phone[1:]

                        phone = "+91" + phone

                # Input filling
                field_map = [
                    (
                        [
                            "input[name*='firstName']",
                            "input[placeholder*='First']",
                        ],
                        user_profile.get("first_name", ""),
                    ),
                    (
                        [
                            "input[name*='lastName']",
                            "input[placeholder*='Last']",
                        ],
                        user_profile.get("last_name", ""),
                    ),
                    (
                        [
                            "input[type='email']",
                        ],
                        user_profile.get("email", ""),
                    ),
                    (
                        [
                            "input[name*='phone']",
                            "input[type='tel']",
                        ],
                        phone,
                    ),
                ]

                for selectors, value in field_map:

                    for sel in selectors:

                        try:

                            el = await self.page.query_selector(
                                sel
                            )

                            if (
                                el
                                and not await el.input_value()
                            ):
                                await el.fill(value)

                        except:
                            pass

                # Cover letter
                textareas = await self.page.query_selector_all(
                    "textarea:visible"
                )

                for ta in textareas:

                    try:

                        val = await ta.input_value()

                        if not val:

                            cover = ai_agent.generate_cover_letter(
                                candidate_name=user_profile.get(
                                    "full_name",
                                    ""
                                ),
                                job_title=job.title,
                                company_name=job.company,
                                analysis=analysis,
                            )

                            await ta.fill(
                                cover[:1800]
                            )

                    except:
                        pass

                # Submit
                submit_btn = await self.page.query_selector(
                    "button[type='submit']:has-text('Submit'), "
                    "button:has-text('Submit Application'), "
                    "button:has-text('Apply')"
                )

                if submit_btn:

                    await submit_btn.click()

                    await asyncio.sleep(5)

                    logger.success(
                        f"Applied to {job.title}"
                    )

                    return True

                # Next
                next_btn = await self.page.query_selector(
                    "button:has-text('Next'), "
                    "button:has-text('Continue')"
                )

                if next_btn:

                    await next_btn.click()

                    await asyncio.sleep(
                        random.uniform(2, 4)
                    )

                else:

                    logger.warning(
                        "No next/submit button"
                    )

                    break

            return False

        except Exception as e:

            logger.error(f"Apply flow error: {e}")

            return False

    async def _try_fill_external_form(
        self,
        user_profile: dict
    ):

        try:

            await asyncio.sleep(3)

            phone = user_profile.get(
                "phone",
                ""
            )

            if phone and not phone.startswith("+91"):
                phone = "+91" + phone

            fields = [
                (
                    "input[type='email']",
                    user_profile.get("email", ""),
                ),
                (
                    "input[name*='first']",
                    user_profile.get("first_name", ""),
                ),
                (
                    "input[name*='last']",
                    user_profile.get("last_name", ""),
                ),
                (
                    "input[type='tel']",
                    phone,
                ),
            ]

            for selector, value in fields:

                try:

                    el = await self.page.query_selector(
                        selector
                    )

                    if (
                        el
                        and not await el.input_value()
                    ):
                        await el.fill(value)

                except:
                    pass

        except:
            pass

    async def close(self):

        try:

            if self.browser:
                await self.browser.close()

            if hasattr(self, "playwright"):
                await self.playwright.stop()

        except:
            pass

        logger.info("Glassdoor browser closed")