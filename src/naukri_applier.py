"""
Naukri Job Applier
Fully Dynamic AI Recruiter Question Automation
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


# =========================================================
# JOB RESULT
# =========================================================
@dataclass
class JobResult:
    title: str
    company: str
    location: str
    url: str
    applied: bool = False
    status: str = "pending"
    error: Optional[str] = None


# =========================================================
# NAUKRI APPLIER
# =========================================================
class NaukriApplier:

    def __init__(
        self,
        headless: bool = False,
        delay: float = 5.0,
    ):

        self.headless = headless
        self.delay = delay

        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None

        self.is_logged_in = False

    # =========================================================
    # START
    # =========================================================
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
                    "--start-maximized",
                    "--disable-dev-shm-usage",
                    "--no-sandbox",
                ],
            )
        )

        storage = (
            "naukri_state.json"
            if Path(
                "naukri_state.json"
            ).exists()
            else None
        )

        self.context = (
            await self.browser.new_context(
                viewport={
                    "width": 1600,
                    "height": 900,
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
            "Naukri browser launched"
        )

    # =========================================================
    # LOGIN
    # =========================================================
    async def manual_login_handoff(
        self
    ) -> bool:

        await self.page.goto(
            "https://www.naukri.com/nlogin/login",
            wait_until="networkidle",
        )

        logger.info(
            "\n"
            + "=" * 60
            + "\nNAUKRI LOGIN REQUIRED\n"
            + "Please login manually.\n"
            + "=" * 60
        )

        try:

            await self.page.wait_for_function(
                """
                () =>
                    !window.location.href.includes('/login')
                """,
                timeout=420000,
            )

            self.is_logged_in = True

            await self.context.storage_state(
                path="naukri_state.json"
            )

            logger.success(
                "Naukri login successful"
            )

            return True

        except Exception as e:

            logger.error(
                f"Login failed: {e}"
            )

            return False

    # =========================================================
    # SEARCH AND APPLY
    # =========================================================
    async def search_and_apply(
        self,
        search_queries: list[str],
        user_profile: dict,
        analysis: dict,
        ai_agent,
        max_jobs: int = 5,
    ) -> list[JobResult]:

        if not self.is_logged_in:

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
                f"Searching Naukri for: {query}"
            )

            jobs = await self._search_jobs(
                query
            )

            for job in jobs:

                if applied_count >= max_jobs:
                    break

                logger.info(
                    f"Processing "
                    f"{job.title} @ {job.company}"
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
                    random.uniform(4, 8)
                )

        return results

    # =========================================================
    # SEARCH JOBS
    # =========================================================
    async def _search_jobs(
        self,
        query: str,
        max_results: int = 5,
    ) -> list[JobResult]:

        jobs = []

        try:

            search_url = (
                "https://www.naukri.com/"
                f"{query.replace(' ', '-')}"
                "-jobs"
            )

            await self.page.goto(
                search_url,
                wait_until="domcontentloaded",
            )

            await asyncio.sleep(5)

            cards = (
                await self.page.query_selector_all(
                    ".srp-jobtuple-wrapper"
                )
            )

            logger.info(
                f"Found {len(cards)} jobs"
            )

            for card in cards[:max_results]:

                try:

                    title_el = (
                        await card.query_selector(
                            "a.title"
                        )
                    )

                    company_el = (
                        await card.query_selector(
                            ".comp-name"
                        )
                    )

                    location_el = (
                        await card.query_selector(
                            ".locWdth"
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

                    location = (
                        (
                            await location_el.text_content()
                        ).strip()
                        if location_el
                        else "India"
                    )

                    href = (
                        await title_el.get_attribute(
                            "href"
                        )
                        if title_el
                        else ""
                    )

                    if href:

                        jobs.append(
                            JobResult(
                                title=title,
                                company=company,
                                location=location,
                                url=href,
                            )
                        )

                except Exception as e:

                    logger.warning(
                        f"Card parse error: {e}"
                    )

        except Exception as e:

            logger.error(
                f"Search error: {e}"
            )

        return jobs

    # =========================================================
    # AI QUESTION HANDLER
    # =========================================================
    async def _handle_questions(
        self,
        user_profile: dict,
        ai_agent,
    ):

        try:

            modal = await self.page.query_selector(
                ".chatbot_MessageContainer, "
                ".botMsg, "
                ".chat-window, "
                ".quesContainer"
            )

            if not modal:
                return False

            modal_text = (
                (
                    await modal.text_content()
                ) or ""
            ).strip()

            logger.info(
                f"Modal text: {modal_text}"
            )

            lines = [

                l.strip()
                for l in modal_text.split("\n")
                if l.strip()
            ]

            question = None

            for line in lines:

                ll = line.lower()

                if any(
                    x in ll
                    for x in [
                        "thank you",
                        "showing interest",
                        "successfully apply",
                    ]
                ):
                    continue

                if len(line) > 5:
                    question = line

            if not question:
                return False

            logger.info(
                f"Detected question: {question}"
            )

            # =========================================================
            # AI GENERATION
            # =========================================================
            prompt = f"""
You are answering recruiter screening questions.

Candidate Info:
Name: {user_profile.get("full_name", "")}
Location: {user_profile.get("location", "")}
Experience: {user_profile.get("years_of_experience", 0)}
Expected Salary: {user_profile.get("expected_salary", "")}
Skills: {user_profile.get("skills", "")}

Question:
{question}

Rules:
- Give concise direct answer
- Relocation => Yes
- Gender => Male
- Current CTC => 0
- Expected CTC => user's salary
- Experience => user's experience
"""

            ai_response = (
                ai_agent.client.chat.completions.create(
                    model=ai_agent.model,
                    messages=[
                        {
                            "role": "user",
                            "content": prompt,
                        }
                    ],
                    temperature=0.2,
                )
            )

            answer = (
                ai_response
                .choices[0]
                .message.content
                .strip()
            )

            logger.info(
                f"AI answer: {answer}"
            )

            lower_answer = (
                answer.lower()
            )

            # =========================================================
            # RADIO / LABEL OPTIONS
            # =========================================================
            labels = (
                await self.page.query_selector_all(
                    "label"
                )
            )

            for label in labels:

                try:

                    text = (
                        (
                            await label.text_content()
                        ) or ""
                    ).strip().lower()

                    if not text:
                        continue

                    if text == lower_answer:

                        logger.info(
                            f"Selecting option: {text}"
                        )

                        await label.click(
                            force=True
                        )

                        await asyncio.sleep(2)

                        break

                except:
                    pass

            # =========================================================
            # BUTTON CHIPS
            # =========================================================
            buttons = (
                await self.page.query_selector_all(
                    "button"
                )
            )

            for btn in buttons:

                try:

                    text = (
                        (
                            await btn.text_content()
                        ) or ""
                    ).strip().lower()

                    if text == lower_answer:

                        logger.info(
                            f"Clicking button: {text}"
                        )

                        await btn.click(
                            force=True
                        )

                        await asyncio.sleep(2)

                        break

                except:
                    pass

            # =========================================================
            # TEXT INPUTS
            # =========================================================
            text_inputs = (
                await self.page.query_selector_all(
                    "input[type='text'], "
                    "input:not([type])"
                )
            )

            for inp in text_inputs:

                try:

                    current = (
                        await inp.input_value()
                    )

                    if current.strip():
                        continue

                    await inp.click()

                    await asyncio.sleep(1)

                    await inp.fill(answer)

                    logger.info(
                        f"Filled input: {answer}"
                    )

                    await asyncio.sleep(2)

                    break

                except:
                    pass

            # =========================================================
            # NUMBER INPUTS
            # =========================================================
            number_inputs = (
                await self.page.query_selector_all(
                    "input[type='number']"
                )
            )

            for inp in number_inputs:

                try:

                    current = (
                        await inp.input_value()
                    )

                    if current.strip():
                        continue

                    numeric = "".join(
                        c for c in answer
                        if c.isdigit()
                    )

                    if not numeric:
                        numeric = "0"

                    await inp.fill(numeric)

                    logger.info(
                        f"Filled numeric: {numeric}"
                    )

                    await asyncio.sleep(2)

                    break

                except:
                    pass

            # =========================================================
            # TEXTAREAS
            # =========================================================
            textareas = (
                await self.page.query_selector_all(
                    "textarea"
                )
            )

            for ta in textareas:

                try:

                    current = (
                        await ta.input_value()
                    )

                    if current.strip():
                        continue

                    await ta.fill(answer)

                    logger.info(
                        "Filled textarea"
                    )

                    await asyncio.sleep(2)

                    break

                except:
                    pass

            # =========================================================
            # SAVE / SUBMIT
            # =========================================================
            buttons = (
                await self.page.query_selector_all(
                    "button"
                )
            )

            for btn in buttons:

                try:

                    text = (
                        (
                            await btn.text_content()
                        ) or ""
                    ).strip().lower()

                    if text in [

                        "save",

                        "submit",

                        "continue",

                        "next",

                        "apply",
                    ]:

                        logger.info(
                            f"Clicking {text}"
                        )

                        await btn.click(
                            force=True
                        )

                        await asyncio.sleep(5)

                        return True

                except:
                    pass

            return True

        except Exception as e:

            logger.error(
                f"Question handler failed: {e}"
            )

            return False

    # =========================================================
    # APPLY TO JOB
    # =========================================================
    async def _apply_to_job(
        self,
        job: JobResult,
        user_profile: dict,
        analysis: dict,
        ai_agent,
    ) -> bool:

        try:

            logger.info(
                f"Opening {job.title}"
            )

            await self.page.goto(
                job.url,
                wait_until="domcontentloaded",
            )

            await asyncio.sleep(5)

            buttons = (
                await self.page.query_selector_all(
                    "button"
                )
            )

            apply_btn = None

            for btn in buttons:

                try:

                    text = (
                        (
                            await btn.text_content()
                        ) or ""
                    ).strip().lower()

                    logger.info(
                        f"Detected button: {text}"
                    )

                    if (
                        "company site" in text
                        or "external" in text
                    ):
                        continue

                    if text in [

                        "apply",

                        "apply now",

                        "quick apply",
                    ]:

                        apply_btn = btn
                        break

                except:
                    pass

            if not apply_btn:

                logger.info(
                    "No direct apply"
                )

                job.status = (
                    "external_apply_only"
                )

                return False

            logger.info(
                "Direct apply detected"
            )

            await apply_btn.click()

            logger.info(
                "Clicked apply"
            )

            await asyncio.sleep(5)

            # =========================================================
            # APPLICATION FLOW
            # =========================================================
            for step in range(10):

                logger.info(
                    f"Application step "
                    f"{step + 1}"
                )

                await asyncio.sleep(2)

                # =====================================================
                # QUESTIONS
                # =====================================================
                handled = (
                    await self._handle_questions(
                        user_profile,
                        ai_agent,
                    )
                )

                if handled:

                    logger.success(
                        "Recruiter question handled"
                    )

                    await asyncio.sleep(5)

                # =====================================================
                # SUCCESS DETECTION
                # =====================================================
                final_text = (
                    (
                        await self.page.text_content(
                            "body"
                        )
                    ) or ""
                ).lower()

                if any(
                    s in final_text
                    for s in [

                        "applied successfully",

                        "application submitted",

                        "already applied",

                        "application sent",
                    ]
                ):

                    logger.success(
                        f"Applied to "
                        f"{job.title}"
                    )

                    job.status = "applied"

                    return True

                # =====================================================
                # CONTINUE BUTTONS
                # =====================================================
                buttons = (
                    await self.page.query_selector_all(
                        "button"
                    )
                )

                clicked = False

                for btn in buttons:

                    try:

                        text = (
                            (
                                await btn.text_content()
                            ) or ""
                        ).strip().lower()

                        if text in [

                            "continue",

                            "next",

                            "submit",

                            "apply",
                        ]:

                            logger.info(
                                f"Clicking {text}"
                            )

                            await btn.click(
                                force=True
                            )

                            clicked = True

                            await asyncio.sleep(5)

                            break

                    except:
                        pass

                if not clicked:

                    logger.info(
                        "No more buttons"
                    )

                    break

            logger.info(
                "Application unverified"
            )

            job.status = (
                "apply_unverified"
            )

            return False

        except Exception as e:

            logger.error(
                f"Apply error: {e}"
            )

            job.status = (
                f"error: {str(e)[:100]}"
            )

            return False

    # =========================================================
    # CLOSE
    # =========================================================
    async def close(self):

        try:

            if self.browser:
                await self.browser.close()

            if hasattr(self, "playwright"):
                await self.playwright.stop()

        except:
            pass

        logger.info(
            "Naukri browser closed"
        )