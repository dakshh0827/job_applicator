"""
FastAPI Web Server - India Optimized AI Job Application Agent
"""

import json
import os
import sys
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

import aiofiles
import uvicorn

from fastapi import (
    FastAPI,
    File,
    Form,
    UploadFile,
    HTTPException,
    BackgroundTasks,
)

from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

from loguru import logger


# --------------------------------------------------
# Windows asyncio fix for Playwright
# --------------------------------------------------
if sys.platform == "win32":
    asyncio.set_event_loop_policy(
        asyncio.WindowsSelectorEventLoopPolicy()
    )


# --------------------------------------------------
# Local imports
# --------------------------------------------------
sys.path.insert(0, str(Path(__file__).parent))

from orchestrator import JobApplicationOrchestrator


# --------------------------------------------------
# Logging
# --------------------------------------------------
log_level = os.getenv("LOG_LEVEL", "INFO")

logger.remove()

logger.add(
    sys.stderr,
    level=log_level,
    colorize=True,
)

logger.add(
    "logs/agent.log",
    rotation="10 MB",
    retention="7 days",
    level="DEBUG",
)


# --------------------------------------------------
# In-memory job storage
# --------------------------------------------------
job_store: dict[str, dict] = {}


# --------------------------------------------------
# App lifecycle
# --------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):

    Path("logs").mkdir(exist_ok=True)
    Path("uploads").mkdir(exist_ok=True)
    Path("output").mkdir(exist_ok=True)

    logger.info("India AI Job Agent API starting up...")

    yield

    logger.info("India AI Job Agent API shutting down...")


# --------------------------------------------------
# FastAPI App
# --------------------------------------------------
app = FastAPI(
    title="India AI Job Application Agent",
    description="AI-powered automated LinkedIn + Glassdoor India job applier",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# Background Pipeline
# --------------------------------------------------
async def run_job_pipeline(
    job_id: str,
    user_profile: dict,
    resume_bytes: bytes,
    filename: str,
    platforms: list[str],
):

    job_store[job_id]["status"] = "running"
    job_store[job_id]["started_at"] = datetime.now().isoformat()

    try:

        orchestrator = JobApplicationOrchestrator()

        result = await orchestrator.run(
            user_profile=user_profile,
            resume_bytes=resume_bytes,
            resume_filename=filename,
            platforms=platforms,
        )

        applications = []

        for app_result in result.applications:

            applications.append({
                "platform": app_result.platform,
                "job_title": app_result.job_title,
                "company": app_result.company,
                "location": app_result.location,
                "url": app_result.url,
                "applied": app_result.applied,
                "status": app_result.status,
                "timestamp": app_result.timestamp,
            })

        applied_urls = [
            a["url"]
            for a in applications
            if a["applied"]
        ]

        job_store[job_id].update({
            "status": "completed",
            "completed_at": datetime.now().isoformat(),
            "candidate_name": result.candidate_name,
            "resume_analysis": result.resume_analysis,
            "applications": applications,
            "applied_urls": applied_urls,
            "total_applied": result.total_applied,
            "total_found": result.total_found,
            "duration_seconds": result.duration_seconds,
        })

        logger.success(
            f"Job {job_id} completed: "
            f"{result.total_applied} applications submitted"
        )

        output_path = Path("output") / f"{job_id}.json"

        async with aiofiles.open(output_path, "w") as f:
            await f.write(
                json.dumps(
                    job_store[job_id],
                    indent=2,
                )
            )

    except Exception as e:

        logger.error(f"Job {job_id} failed: {e}")

        job_store[job_id].update({
            "status": "failed",
            "error": str(e),
            "completed_at": datetime.now().isoformat(),
        })


# --------------------------------------------------
# Frontend
# --------------------------------------------------
@app.get("/", response_class=HTMLResponse)
async def index():

    html = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">

<title>India AI Job Agent</title>

<style>

*{
    box-sizing:border-box;
    margin:0;
    padding:0;
}

body{
    font-family:'Segoe UI',system-ui,sans-serif;
    background:#0f0f13;
    color:#e2e8f0;
    min-height:100vh;
}

.hero{
    background:linear-gradient(
        135deg,
        #1a1a2e 0%,
        #16213e 50%,
        #0f3460 100%
    );
    padding:60px 40px;
    text-align:center;
    border-bottom:1px solid #2d3748;
}

.hero h1{
    font-size:2.5rem;
    font-weight:800;
    background:linear-gradient(
        90deg,
        #60a5fa,
        #a78bfa
    );
    -webkit-background-clip:text;
    -webkit-text-fill-color:transparent;
    margin-bottom:12px;
}

.hero p{
    color:#94a3b8;
    font-size:1.1rem;
}

.container{
    max-width:900px;
    margin:40px auto;
    padding:0 24px;
}

.card{
    background:#1e1e2e;
    border:1px solid #2d3748;
    border-radius:16px;
    padding:32px;
    margin-bottom:24px;
}

.card h2{
    font-size:1.3rem;
    font-weight:700;
    color:#60a5fa;
    margin-bottom:24px;
    padding-bottom:12px;
    border-bottom:1px solid #2d3748;
}

.grid{
    display:grid;
    grid-template-columns:1fr 1fr;
    gap:16px;
}

.field{
    display:flex;
    flex-direction:column;
    gap:6px;
}

.field.full{
    grid-column:1/-1;
}

label{
    font-size:.85rem;
    font-weight:600;
    color:#94a3b8;
    text-transform:uppercase;
}

input,
textarea{
    background:#0f0f18;
    border:1px solid #374151;
    border-radius:8px;
    padding:10px 14px;
    color:#e2e8f0;
    font-size:.95rem;
    width:100%;
}

input:focus,
textarea:focus{
    outline:none;
    border-color:#60a5fa;
}

textarea{
    resize:vertical;
    min-height:80px;
}

.file-zone{
    border:2px dashed #374151;
    border-radius:12px;
    padding:32px;
    text-align:center;
    cursor:pointer;
}

.file-zone:hover{
    border-color:#60a5fa;
    background:#1a1a2e;
}

.platforms{
    display:flex;
    gap:12px;
}

.platform-btn{
    flex:1;
    padding:12px;
    background:#0f0f18;
    border:2px solid #374151;
    border-radius:10px;
    cursor:pointer;
    text-align:center;
}

.platform-btn.active{
    border-color:#60a5fa;
    background:#1a1a2e;
}

.submit-btn{
    width:100%;
    padding:16px;
    background:linear-gradient(
        135deg,
        #3b82f6,
        #8b5cf6
    );
    border:none;
    border-radius:12px;
    color:white;
    font-size:1.1rem;
    font-weight:700;
    cursor:pointer;
}

.submit-btn:disabled{
    opacity:.5;
}

#status-box{
    display:none;
}

.status-badge{
    display:inline-flex;
    gap:8px;
    padding:6px 14px;
    border-radius:20px;
    font-size:.85rem;
    font-weight:600;
}

.status-running{
    background:#1e3a5f;
    color:#60a5fa;
}

.status-completed{
    background:#14532d;
    color:#4ade80;
}

.status-failed{
    background:#450a0a;
    color:#f87171;
}

.spinner{
    width:18px;
    height:18px;
    border:3px solid #374151;
    border-top-color:#60a5fa;
    border-radius:50%;
    animation:spin .8s linear infinite;
}

@keyframes spin{
    to{
        transform:rotate(360deg);
    }
}

</style>
</head>

<body>

<div class="hero">
    <h1>🤖 India AI Job Application Agent</h1>
    <p>
        LinkedIn India · Glassdoor India · AI Automation
    </p>
</div>

<div class="container">

<div class="card">

<h2>👤 Your Profile</h2>

<div class="grid">

<div class="field">
<label>Full Name *</label>
<input id="full_name" placeholder="Daksh Thakran" />
</div>

<div class="field">
<label>Email *</label>
<input id="email" type="email"
placeholder="daksh@gmail.com" />
</div>

<div class="field">
<label>Phone *</label>
<input id="phone"
placeholder="+91 9876543210" />
</div>

<div class="field">
<label>Location *</label>
<input id="location"
placeholder="Bangalore, India" />
</div>

<div class="field">
<label>Desired Job Title *</label>
<input id="desired_job_title"
placeholder="Full Stack Developer" />
</div>

<div class="field">
<label>Years of Experience</label>
<input id="years_of_experience"
type="number"
placeholder="2" />
</div>

<div class="field">
<label>Expected Salary (INR / LPA)</label>
<input id="expected_salary"
placeholder="1200000" />
</div>

<div class="field">
<label>LinkedIn URL</label>
<input id="linkedin_url"
placeholder="https://linkedin.com/in/..." />
</div>

<div class="field full">
<label>Skills</label>
<input id="skills"
placeholder="React, Node.js, Next.js, Python" />
</div>

<div class="field full">
<label>Additional Notes</label>
<textarea id="notes"
placeholder="Remote preferred, Bangalore/Hyderabad/Pune jobs preferred"></textarea>
</div>

</div>
</div>

<div class="card">

<h2>📄 Resume</h2>

<div class="file-zone"
onclick="document.getElementById('resume').click()">

<div style="font-size:2rem">📎</div>

<strong id="file-label">
Click to upload resume
</strong>

<p>
PDF or DOCX · Max 10MB
</p>

</div>

<input
type="file"
id="resume"
accept=".pdf,.doc,.docx"
style="display:none"
onchange="
document.getElementById('file-label').textContent =
this.files[0]?.name || 'Click to upload'
"
/>

</div>

<div class="card">

<h2>🎯 Platforms</h2>

<div class="platforms">

<div class="platform-btn active"
id="btn-linkedin"
onclick="togglePlatform('linkedin')">

💼 LinkedIn India

</div>

<div class="platform-btn active"
id="btn-glassdoor"
onclick="togglePlatform('glassdoor')">

🏢 Glassdoor India

</div>

</div>

</div>

<button
class="submit-btn"
id="submit-btn"
onclick="submitJob()">

🚀 Start AI Job Agent

</button>

<div class="card"
id="status-box"
style="margin-top:24px;">

<h2>📊 Agent Status</h2>

<div id="status-content"></div>

</div>

</div>

<script>

let selectedPlatforms = [
    'linkedin',
    'glassdoor'
];

let pollingInterval = null;

function togglePlatform(p){

    const btn =
        document.getElementById(
            'btn-' + p
        );

    if(selectedPlatforms.includes(p)){

        selectedPlatforms =
            selectedPlatforms.filter(
                x => x !== p
            );

        btn.classList.remove('active');

    }else{

        selectedPlatforms.push(p);

        btn.classList.add('active');
    }
}

async function submitJob(){

    const required = [
        'full_name',
        'email',
        'phone',
        'location',
        'desired_job_title'
    ];

    for(const f of required){

        if(
            !document.getElementById(f)
            .value.trim()
        ){
            alert(
                'Please fill ' + f
            );
            return;
        }
    }

    const resume =
        document.getElementById(
            'resume'
        ).files[0];

    if(!resume){
        alert('Upload resume');
        return;
    }

    const fd = new FormData();

    fd.append('resume', resume);

    [
        'full_name',
        'email',
        'phone',
        'location',
        'desired_job_title',
        'years_of_experience',
        'expected_salary',
        'linkedin_url',
        'skills',
        'notes'
    ].forEach(k => {

        fd.append(
            k,
            document.getElementById(k)
            .value
        );

    });

    fd.append(
        'platforms',
        selectedPlatforms.join(',')
    );

    const btn =
        document.getElementById(
            'submit-btn'
        );

    btn.disabled = true;

    btn.textContent =
        '⏳ Starting Agent...';

    try{

        const resp = await fetch(
            '/apply',
            {
                method:'POST',
                body:fd
            }
        );

        const data =
            await resp.json();

        if(data.job_id){

            showStatus(
                'running',
                data
            );

            startPolling(
                data.job_id
            );

        }else{

            alert(
                JSON.stringify(data)
            );

            btn.disabled = false;
        }

    }catch(e){

        alert(e.message);

        btn.disabled = false;
    }
}

function startPolling(jobId){

    pollingInterval = setInterval(
        async () => {

        const resp = await fetch(
            '/status/' + jobId
        );

        const data =
            await resp.json();

        showStatus(
            data.status,
            data
        );

        if(
            data.status === 'completed'
            ||
            data.status === 'failed'
        ){

            clearInterval(
                pollingInterval
            );

            document
            .getElementById(
                'submit-btn'
            )
            .disabled = false;
        }

    }, 4000);
}

function showStatus(status, data){

    const box =
        document.getElementById(
            'status-box'
        );

    const content =
        document.getElementById(
            'status-content'
        );

    box.style.display = 'block';

    const badges = {

        running:
            '<span class="status-badge status-running"><div class="spinner"></div>Running...</span>',

        completed:
            '<span class="status-badge status-completed">✅ Completed</span>',

        failed:
            '<span class="status-badge status-failed">❌ Failed</span>',
    };

    let html =
        badges[status] || badges.running;

    if(data.total_applied !== undefined){

        html += `
        <div style="margin-top:20px">
        <p>Applied:
        ${data.total_applied}</p>

        <p>Found:
        ${data.total_found}</p>

        <p>Duration:
        ${Math.round(data.duration_seconds || 0)}s</p>
        </div>
        `;
    }

    content.innerHTML = html;
}

</script>

</body>
</html>
"""

    return HTMLResponse(content=html)


# --------------------------------------------------
# Apply Endpoint
# --------------------------------------------------
@app.post("/apply")
async def apply_jobs(

    background_tasks: BackgroundTasks,

    resume: UploadFile = File(...),

    full_name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(...),
    location: str = Form(...),
    desired_job_title: str = Form(...),

    years_of_experience: int = Form(0),
    expected_salary: int = Form(0),

    linkedin_url: str = Form(""),
    portfolio_url: str = Form(""),

    skills: str = Form(""),
    notes: str = Form(""),

    platforms: str = Form(
        "linkedin,glassdoor"
    ),
):

    # Read resume
    resume_bytes = await resume.read()

    # Size check
    if len(resume_bytes) > 10 * 1024 * 1024:
        raise HTTPException(
            400,
            "Resume too large (10MB max)"
        )

    # Save locally
    Path("uploads").mkdir(exist_ok=True)

    with open(
        "uploads/resume.pdf",
        "wb"
    ) as f:
        f.write(resume_bytes)

    # Normalize Indian phone
    phone = (
        phone.strip()
        .replace(" ", "")
        .replace("-", "")
    )

    if not phone.startswith("+91"):

        if phone.startswith("0"):
            phone = phone[1:]

        phone = "+91" + phone

    # Name split
    name_parts = (
        full_name.strip()
        .split(" ", 1)
    )

    first_name = name_parts[0]

    last_name = (
        name_parts[1]
        if len(name_parts) > 1
        else ""
    )

    user_profile = {

        "country": "India",

        "preferred_regions": [
            "Bangalore",
            "Hyderabad",
            "Pune",
            "Noida",
            "Gurgaon",
            "Remote India",
        ],

        "full_name": full_name,
        "first_name": first_name,
        "last_name": last_name,

        "email": email,
        "phone": phone,
        "location": location,

        "desired_job_title":
            desired_job_title,

        "years_of_experience":
            years_of_experience,

        "expected_salary":
            expected_salary,

        "linkedin_url":
            linkedin_url,

        "portfolio_url":
            portfolio_url,

        "skills": [
            s.strip()
            for s in skills.split(",")
            if s.strip()
        ],

        "notes": notes,
    }

    platform_list = [

        p.strip().lower()

        for p in platforms.split(",")

        if p.strip()
    ]

    job_id = (
        "job_"
        + datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )
    )

    job_store[job_id] = {
        "status": "pending",
        "created_at":
            datetime.now().isoformat(),
    }

    background_tasks.add_task(
        run_job_pipeline,
        job_id,
        user_profile,
        resume_bytes,
        resume.filename,
        platform_list,
    )

    return {
        "job_id": job_id,
        "message": "Pipeline started",
    }


# --------------------------------------------------
# Status Endpoint
# --------------------------------------------------
@app.get("/status/{job_id}")
async def get_status(job_id: str):

    if job_id not in job_store:

        raise HTTPException(
            404,
            "Job not found"
        )

    return JSONResponse(
        job_store[job_id]
    )


# --------------------------------------------------
# Health
# --------------------------------------------------
@app.get("/health")
async def health():

    return {
        "status": "ok",
        "timestamp":
            datetime.now().isoformat(),
    }


# --------------------------------------------------
# Run
# --------------------------------------------------
if __name__ == "__main__":

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8001,
        log_level="info",
    )