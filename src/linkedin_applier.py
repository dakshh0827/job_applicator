"""
LinkedIn Job Applier - India Optimized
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


class LinkedInApplier:
    """
    India-optimized LinkedIn Easy Apply bot.
    """

    def __init__(self, headless: bool = False, delay: float = 7.0):
        self.headless = headless
        self.delay = delay

        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None

        self.is_logged_in = False

    async def start(self):
        """Launch browser"""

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

        storage = "linkedin_state.json" if Path("linkedin_state.json").exists() else None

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

        # Anti-bot fingerprint patches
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

        logger.info("LinkedIn browser launched")

    async def manual_login_handoff(self) -> bool:
        """
        Manual LinkedIn login.
        """

        logger.info("Opening LinkedIn login page...")

        await self.page.goto(
            "https://www.linkedin.com/login",
            wait_until="networkidle"
        )

        logger.info(
            "\n"
            + "=" * 60 +
            "\nLOGIN REQUIRED\n"
            "Please login manually in the browser.\n"
            "Waiting up to 7 minutes...\n"
            + "=" * 60
        )

        try:
            await self.page.wait_for_function(
                """
                () =>
                    window.location.href.includes('linkedin.com')
                    &&
                    !window.location.href.includes('/login')
                """,
                timeout=420000
            )

            self.is_logged_in = True

            # Save session
            await self.context.storage_state(
                path="linkedin_state.json"
            )

            logger.success("LinkedIn login successful")

            return True

        except Exception as e:
            logger.error(f"Login failed/timed out: {e}")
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

            # Try existing session first
            await self.page.goto(
                "https://www.linkedin.com/feed/",
                wait_until="domcontentloaded"
            )

            if "feed" in self.page.url:
                self.is_logged_in = True
                logger.success("Using saved LinkedIn session")

            else:
                success = await self.manual_login_handoff()

                if not success:
                    return []

        results: list[JobResult] = []

        applied_count = 0

        for query in search_queries:

            if applied_count >= max_jobs:
                break

            logger.info(f"Searching jobs for: {query}")

            jobs = await self._search_jobs(query)

            for job in jobs:

                if applied_count >= max_jobs:
                    break

                logger.info(f"Processing {job.title} @ {job.company}")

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
                f"https://www.linkedin.com/jobs/search/"
                f"?keywords={query.replace(' ', '%20')}"
                f"&location=India"
                f"&geoId=102713980"
                f"&f_AL=true"
            )

            await self.page.goto(
                search_url,
                wait_until="domcontentloaded"
            )

            await asyncio.sleep(5)

            # Human-like scrolling
            for _ in range(6):

                await self.page.mouse.wheel(
                    0,
                    random.randint(400, 900)
                )

                await asyncio.sleep(
                    random.uniform(1.2, 2.5)
                )

            cards = await self.page.query_selector_all(
                ".jobs-search-results__list-item, "
                ".scaffold-layout__list-item, "
                ".job-card-container"
            )

            logger.info(f"Found {len(cards)} job cards")

            for card in cards[:max_results]:

                try:

                    title_el = await card.query_selector(
                        ".job-card-list__title, "
                        ".job-search-card__title, "
                        "strong"
                    )

                    company_el = await card.query_selector(
                        ".job-card-container__company-name, "
                        ".job-search-card__subtitle, "
                        "h4"
                    )

                    location_el = await card.query_selector(
                        ".job-search-card__location"
                    )

                    link_el = await card.query_selector(
                        "a[href*='/jobs/view/']"
                    )

                    title = (
                        (await title_el.text_content() or "").strip()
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

                        # Convert relative LinkedIn URLs to absolute
                        if href.startswith("/"):
                            url = "https://www.linkedin.com" + href
                        else:
                            url = href

                        url = url.split("?")[0]

                    else:
                        url = ""

                    if url:

                        jobs.append(
                            JobResult(
                                title=title,
                                company=company,
                                location=location,
                                url=url,
                            )
                        )

                except Exception as e:
                    logger.warning(f"Job parse error: {e}")

        except Exception as e:
            logger.error(f"LinkedIn search error: {e}")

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
                "iframe[title*='challenge']"
            )

            if captcha:
                logger.warning("LinkedIn CAPTCHA detected")
                job.status = "captcha_required"
                return False

            desc_el = await self.page.query_selector(
                ".jobs-description__content, .description__text"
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

            easy_apply_btn = await self.page.query_selector(
                "button[aria-label*='Easy Apply'], "
                "button.jobs-apply-button, "
                ".jobs-apply-button--top-card"
            )

            if not easy_apply_btn:
                logger.info("No Easy Apply found")
                job.status = "no_easy_apply"
                return False

            await easy_apply_btn.click()

            await asyncio.sleep(3)

            success = await self._fill_application_modal(
                user_profile,
                analysis,
                ai_agent,
                job,
            )

            job.status = "applied" if success else "failed"

            return success

        except Exception as e:
            logger.error(f"Apply error: {e}")

            job.status = f"error: {str(e)[:100]}"
            job.error = str(e)

            return False

    async def _fill_application_modal(
        self,
        user_profile: dict,
        analysis: dict,
        ai_agent,
        job: JobResult,
    ) -> bool:

        try:

            for step in range(10):

                await asyncio.sleep(
                    random.uniform(1.5, 3)
                )

                modal = await self.page.query_selector(
                    ".jobs-easy-apply-modal, [role='dialog']"
                )

                if not modal:
                    logger.success("Application submitted")
                    return True

                # Resume upload
                file_inputs = await self.page.query_selector_all(
                    "input[type='file']"
                )

                for file_input in file_inputs:

                    try:

                        resume_path = Path(
                            "uploads/resume.pdf"
                        )

                        if resume_path.exists():
                            await file_input.set_input_files(
                                str(resume_path)
                            )

                            logger.info("Resume uploaded")

                    except Exception as e:
                        logger.warning(f"Upload failed: {e}")

                # Phone formatting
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

                phone_inputs = await self.page.query_selector_all(
                    "input[id*='phoneNumber'], "
                    "input[name*='phone'], "
                    "input[placeholder*='phone']"
                )

                for inp in phone_inputs:

                    try:

                        val = await inp.input_value()

                        if not val:
                            await inp.fill(phone)

                    except:
                        pass

                # Text fields
                text_inputs = await self.page.query_selector_all(
                    "input[type='text']:visible, "
                    "input[type='email']:visible"
                )

                for inp in text_inputs:

                    try:

                        val = await inp.input_value()

                        if val:
                            continue

                        label_el = await self.page.query_selector(
                            f"label[for='{await inp.get_attribute('id')}']"
                        )

                        label = (
                            (await label_el.inner_text()).lower()
                            if label_el else ""
                        )

                        if "email" in label:
                            await inp.fill(
                                user_profile.get("email", "")
                            )

                        elif (
                            "city" in label
                            or "location" in label
                        ):
                            await inp.fill(
                                user_profile.get("location", "")
                            )

                        elif "linkedin" in label:
                            await inp.fill(
                                user_profile.get(
                                    "linkedin_url",
                                    ""
                                )
                            )

                        elif (
                            "portfolio" in label
                            or "website" in label
                        ):
                            await inp.fill(
                                user_profile.get(
                                    "portfolio_url",
                                    ""
                                )
                            )

                        elif (
                            "salary" in label
                            or "compensation" in label
                        ):
                            await inp.fill(
                                str(
                                    user_profile.get(
                                        "expected_salary",
                                        ""
                                    )
                                )
                            )

                    except:
                        pass

                # Dropdowns
                selects = await self.page.query_selector_all(
                    "select:visible"
                )

                for sel in selects:

                    try:

                        options = await sel.query_selector_all(
                            "option"
                        )

                        if len(options) > 1:

                            val = await options[1].get_attribute(
                                "value"
                            )

                            if val:
                                await sel.select_option(
                                    value=val
                                )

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

                            await ta.fill(cover[:1800])

                    except:
                        pass

                # Radio buttons
                fieldsets = await self.page.query_selector_all(
                    "fieldset:visible"
                )

                for fs in fieldsets:

                    try:

                        txt = (
                            await fs.inner_text()
                        ).lower()

                        yes_radio = await fs.query_selector(
                            "input[type='radio']"
                        )

                        if (
                            yes_radio
                            and (
                                "authorized" in txt
                                or "eligible" in txt
                                or "legally" in txt
                            )
                        ):
                            await yes_radio.click()

                    except:
                        pass

                # Submit
                submit_btn = await self.page.query_selector(
                    "button[aria-label='Submit application'], "
                    "button:has-text('Submit application')"
                )

                if submit_btn:

                    await submit_btn.click()

                    await asyncio.sleep(5)

                    success_msg = await self.page.query_selector(
                        "h3:has-text('application submitted'), "
                        "div:has-text('Your application was sent')"
                    )

                    if success_msg:
                        logger.success(
                            f"Applied to {job.title}"
                        )

                        return True

                # Next
                next_btn = await self.page.query_selector(
                    "button[aria-label='Continue to next step'], "
                    "button[aria-label='Review your application'], "
                    "button:has-text('Next')"
                )

                if next_btn:

                    await next_btn.click()

                    await asyncio.sleep(
                        random.uniform(2, 4)
                    )

                else:
                    logger.warning(
                        "No next/submit button found"
                    )

                    break

            return False

        except Exception as e:
            logger.error(f"Modal error: {e}")

            return False

    async def close(self):

        try:

            if self.browser:
                await self.browser.close()

            if hasattr(self, "playwright"):
                await self.playwright.stop()

        except:
            pass

        logger.info("LinkedIn browser closed")