import re
import io
import json
import fitz  # PyMuPDF
from docx import Document
from typing import Dict, Any, List, Optional, Tuple, Set
from pydantic import BaseModel, Field
from app.core.config import settings
from app.services.ollama_service import ollama_client

class ExtractedProfileSchema(BaseModel):
    full_name: str = ""
    headline: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin_url: str = ""
    github_url: str = ""
    portfolio_url: str = ""
    summary: str = ""

class ExtractedEducationSchema(BaseModel):
    institution: str = ""
    degree: str = ""
    specialization: str = ""
    start_date: str = ""
    end_date: str = ""
    expected_graduation_year: Optional[int] = None
    status: str = "Completed"
    grade: str = ""

class ExtractedExperienceSchema(BaseModel):
    company: str = ""
    job_title: str = ""
    location: str = ""
    start_date: str = ""
    end_date: str = "Present"
    bullets: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)

class ExtractedProjectSchema(BaseModel):
    name: str = ""
    description: str = ""
    technologies: List[str] = Field(default_factory=list)
    project_url: str = ""
    repository_url: str = ""
    bullets: List[str] = Field(default_factory=list)

class ExtractedSkillSchema(BaseModel):
    name: str
    category: str = "Technical"

class ExtractedCertificationSchema(BaseModel):
    name: str = ""
    issuer: str = ""
    date: str = ""
    credential_url: str = ""

class ExtractedAchievementSchema(BaseModel):
    title: str = ""
    section_type: str = "Award"

class ExtractedResumeData(BaseModel):
    profile: ExtractedProfileSchema = Field(default_factory=ExtractedProfileSchema)
    educations: List[ExtractedEducationSchema] = Field(default_factory=list)
    experiences: List[ExtractedExperienceSchema] = Field(default_factory=list)
    projects: List[ExtractedProjectSchema] = Field(default_factory=list)
    skills: List[ExtractedSkillSchema] = Field(default_factory=list)
    certifications: List[ExtractedCertificationSchema] = Field(default_factory=list)
    achievements: List[ExtractedAchievementSchema] = Field(default_factory=list)

# Comprehensive taxonomy mapping standard skill names to canonical casing and categories
SKILL_TAXONOMY: Dict[str, str] = {
    # --- Languages ---
    "Python": "Languages", "JavaScript": "Languages", "TypeScript": "Languages",
    "Java": "Languages", "C++": "Languages", "C": "Languages", "C#": "Languages",
    "Go": "Languages", "Golang": "Languages", "Rust": "Languages", "Kotlin": "Languages",
    "Swift": "Languages", "Dart": "Languages", "Ruby": "Languages", "PHP": "Languages",
    "R": "Languages", "Scala": "Languages", "Bash": "Languages", "Shell": "Languages",
    "PowerShell": "Languages", "SQL": "Languages", "PL/SQL": "Languages", "T-SQL": "Languages",
    "HTML": "Languages", "HTML5": "Languages", "CSS": "Languages", "CSS3": "Languages",
    "SCSS": "Languages", "Sass": "Languages", "MATLAB": "Languages", "Perl": "Languages",
    "Lua": "Languages", "Haskell": "Languages", "Elixir": "Languages", "Clojure": "Languages",
    "Solidity": "Languages", "GraphQL": "Languages", "Zig": "Languages", "Julia": "Languages",

    # --- Frameworks & Libraries ---
    "React": "Frameworks", "React.js": "Frameworks", "React Native": "Frameworks",
    "Next.js": "Frameworks", "Vue": "Frameworks", "Vue.js": "Frameworks",
    "Nuxt.js": "Frameworks", "Angular": "Frameworks", "AngularJS": "Frameworks",
    "Svelte": "Frameworks", "SvelteKit": "Frameworks", "Node.js": "Frameworks",
    "Express": "Frameworks", "Express.js": "Frameworks", "FastAPI": "Frameworks",
    "Flask": "Frameworks", "Django": "Frameworks", "Django REST Framework": "Frameworks",
    "Spring": "Frameworks", "Spring Boot": "Frameworks", "ASP.NET": "Frameworks",
    "ASP.NET Core": "Frameworks", ".NET": "Frameworks", ".NET Core": "Frameworks",
    "Laravel": "Frameworks", "Ruby on Rails": "Frameworks", "Rails": "Frameworks",
    "NestJS": "Frameworks", "Redux": "Frameworks", "Redux Toolkit": "Frameworks",
    "Zustand": "Frameworks", "MobX": "Frameworks", "Tailwind CSS": "Frameworks",
    "Tailwind": "Frameworks", "Bootstrap": "Frameworks", "Material-UI": "Frameworks",
    "MUI": "Frameworks", "Chakra UI": "Frameworks", "Ant Design": "Frameworks",
    "REST APIs": "Frameworks", "RESTful APIs": "Frameworks", "WebSockets": "Frameworks",
    "gRPC": "Frameworks", "PyTorch": "Frameworks", "TensorFlow": "Frameworks",
    "Keras": "Frameworks", "Scikit-learn": "Frameworks", "OpenCV": "Frameworks",
    "Pandas": "Frameworks", "NumPy": "Frameworks", "SciPy": "Frameworks",
    "Matplotlib": "Frameworks", "Seaborn": "Frameworks", "Hugging Face": "Frameworks",
    "Transformers": "Frameworks", "LangChain": "Frameworks", "LlamaIndex": "Frameworks",
    "Ollama": "Frameworks", "Apache Spark": "Frameworks", "Spark": "Frameworks",
    "Hadoop": "Frameworks", "PySpark": "Frameworks", "FastAI": "Frameworks",
    "NLTK": "Frameworks", "spaCy": "Frameworks", "JAX": "Frameworks", "HTMX": "Frameworks",
    "SolidJS": "Frameworks", "Qwik": "Frameworks", "Electron": "Frameworks",

    # --- Databases ---
    "PostgreSQL": "Databases", "Postgres": "Databases", "MySQL": "Databases",
    "SQLite": "Databases", "MongoDB": "Databases", "Redis": "Databases",
    "Cassandra": "Databases", "DynamoDB": "Databases", "Oracle": "Databases",
    "Microsoft SQL Server": "Databases", "MSSQL": "Databases", "MariaDB": "Databases",
    "Elasticsearch": "Databases", "Neo4j": "Databases", "CouchDB": "Databases",
    "Firebase": "Databases", "Firestore": "Databases", "Supabase": "Databases",
    "Prisma": "Databases", "SQLAlchemy": "Databases", "Hibernate": "Databases",
    "CockroachDB": "Databases", "ClickHouse": "Databases", "Pinecone": "Databases",
    "Milvus": "Databases", "ChromaDB": "Databases", "Weaviate": "Databases",

    # --- Cloud ---
    "AWS": "Cloud", "Amazon Web Services": "Cloud", "Azure": "Cloud",
    "Microsoft Azure": "Cloud", "GCP": "Cloud", "Google Cloud": "Cloud",
    "Google Cloud Platform": "Cloud", "Cloudflare": "Cloud", "DigitalOcean": "Cloud",
    "Heroku": "Cloud", "Vercel": "Cloud", "Netlify": "Cloud", "Serverless": "Cloud",
    "AWS Lambda": "Cloud", "Amazon S3": "Cloud", "Amazon EC2": "Cloud", "ECS": "Cloud",
    "EKS": "Cloud", "RDS": "Cloud", "Route 53": "Cloud", "Render": "Cloud",

    # --- Tools & DevOps ---
    "Docker": "Tools", "Kubernetes": "Tools", "K8s": "Tools", "Git": "Tools",
    "GitHub": "Tools", "GitLab": "Tools", "Bitbucket": "Tools", "Linux": "Tools",
    "Ubuntu": "Tools", "CI/CD": "Tools", "GitHub Actions": "Tools", "Jenkins": "Tools",
    "CircleCI": "Tools", "GitLab CI": "Tools", "Terraform": "Tools", "Ansible": "Tools",
    "Vagrant": "Tools", "Nginx": "Tools", "Apache": "Tools", "Postman": "Tools",
    "Swagger": "Tools", "OpenAPI": "Tools", "JIRA": "Tools", "Confluence": "Tools",
    "VS Code": "Tools", "Webpack": "Tools", "Vite": "Tools", "npm": "Tools",
    "yarn": "Tools", "pnpm": "Tools", "Celery": "Tools", "RabbitMQ": "Tools",
    "Kafka": "Tools", "Apache Kafka": "Tools", "Airflow": "Tools", "Prometheus": "Tools",
    "Grafana": "Tools", "Datadog": "Tools", "SonarQube": "Tools", "Figma": "Tools",
    "SerpApi": "Tools", "Playwright": "Tools", "Selenium": "Tools", "Puppeteer": "Tools",
    "BeautifulSoup": "Tools", "Scrapy": "Tools", "Containerization": "Tools",

    # --- Soft Skills ---
    "Problem Solving": "Soft Skills", "Critical Thinking": "Soft Skills",
    "Team Leadership": "Soft Skills", "Leadership": "Soft Skills",
    "Teamwork": "Soft Skills", "Communication": "Soft Skills",
    "Time Management": "Soft Skills", "Agile": "Soft Skills", "Scrum": "Soft Skills",
    "Kanban": "Soft Skills", "Project Management": "Soft Skills", "Mentoring": "Soft Skills",
    "Collaboration": "Soft Skills", "Adaptability": "Soft Skills",
    "Conflict Resolution": "Soft Skills", "Decision Making": "Soft Skills",

    # --- Technical Concepts ---
    "System Design": "Technical", "Microservices": "Technical",
    "Distributed Systems": "Technical", "Data Structures & Algorithms": "Technical",
    "DSA": "Technical", "OOP": "Technical", "Design Patterns": "Technical",
    "TDD": "Technical", "Unit Testing": "Technical", "Integration Testing": "Technical",
    "Machine Learning": "Technical", "Deep Learning": "Technical",
    "Natural Language Processing": "Technical", "NLP": "Technical",
    "Large Language Models": "Technical", "LLMs": "Technical",
    "Computer Vision": "Technical", "High Availability": "Technical",
    "Scalability": "Technical", "Authentication": "Technical", "OAuth": "Technical",
    "JWT": "Technical", "Web Security": "Technical",
    "Large-scale Data Processing": "Technical", "Web Scraping": "Technical",
    "ETL Pipelines": "Technical", "ETL": "Technical", "APIs": "Technical",
    "Agentic AI": "Technical", "Prompt Engineering": "Technical",
    "RAG Concepts": "Technical", "RAG": "Technical", "Local LLMs": "Technical",
    "AI Workflows": "Technical", "Data Pipelines": "Technical", "DeepSeek": "Frameworks",
    "Dolphin3": "Frameworks", "Kokoro TTS": "Frameworks", "REST API": "Frameworks",
    "C/C++": "Languages", "AWS EC2": "Cloud"
}

RESERVED_ANCHORS: Set[str] = {
    "github", "git", "live project", "live demo", "demo", "view live", "code",
    "repository", "source code", "link", "preview", "app link", "website", "deployed"
}

BLACKLISTED_SKILL_NAMES: Set[str] = {
    "ai & llms", "languages & ml", "languages", "data engineering", "cloud & devops",
    "tools & technologies", "tools", "frameworks & libraries", "frameworks", "soft skills",
    "technical skills", "core competencies", "skills", "experience", "projects", "education",
    "resume", "various", "worked", "developed", "building", "using", "exposure", "exposure to"
}

ROLE_PATTERN = re.compile(
    r"\b(engineer|developer|architect|analyst|intern|lead|consultant|manager|specialist|programmer|administrator|designer|director|associate|scientist|fellow|officer)\b",
    re.IGNORECASE
)
DATE_TOKEN = re.compile(
    r"(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+)?\d{4}|present|current",
    re.IGNORECASE
)
BULLET_PREFIX_PATTERN = re.compile(r"^(?:[•\-*–—\u2022\u25e6\u25aa\u2013\u2014]|\d+[\.\)])\s*")
ACTION_VERB_PATTERN = re.compile(
    r"^(?:engineered|developed|built|created|designed|led|managed|collaborated|maintained|implemented|architected|automated|spearheaded|formulated|orchestrated|integrated|deployed|optimized|resolved|executed|fine-tuned|conducted|trained|evaluated|authored|researched)\b",
    re.IGNORECASE
)

class ParserService:
    @staticmethod
    def stitch_section_lines(lines: List[str], is_project: bool = False) -> List[str]:
        """
        Reconstructs multiline wrapped sentences from PDF/DOCX physical lines.
        Ensures bullet points, action verbs, and headers are kept intact while
        joining lines that wrapped mid-sentence.
        """
        stitched: List[str] = []
        for raw in lines:
            line = raw.strip()
            if not line:
                continue
            if not stitched:
                stitched.append(line)
                continue

            prev = stitched[-1]
            is_bullet = bool(BULLET_PREFIX_PATTERN.match(line))
            has_action_verb = bool(ACTION_VERB_PATTERN.match(line))
            has_dates = bool(DATE_TOKEN.search(line))
            has_delims = "|" in line or " – " in line or " — " in line or " - " in line

            is_header = False
            if is_project:
                # Project header: has delimiters or is title-like, not starting with bullet or action verb
                if has_delims and not is_bullet and not has_action_verb:
                    is_header = True
            else:
                # Experience header: has dates and (delimiters or role words)
                if has_dates and (has_delims or ROLE_PATTERN.search(line)):
                    is_header = True

            starts_lower = line[0].islower()
            prev_hyphen = prev.endswith("-") or prev.endswith("–")
            prev_is_bullet = bool(BULLET_PREFIX_PATTERN.match(prev)) or bool(ACTION_VERB_PATTERN.match(prev))
            prev_incomplete = not prev.endswith((".", ":", "!", "?"))

            should_stitch = (
                not is_bullet
                and not is_header
                and (
                    starts_lower
                    or prev_hyphen
                    or (prev_is_bullet and prev_incomplete)
                    or (prev_incomplete and len(prev) > 35 and not has_delims)
                )
            )

            if should_stitch:
                if prev_hyphen:
                    stitched[-1] = prev.rstrip("-– ") + line
                else:
                    stitched[-1] = prev + " " + line
            else:
                stitched.append(line)
        return stitched

    @staticmethod
    def is_repo_url(url: str) -> bool:
        if not url:
            return False
        u = url.strip().rstrip("/")
        m = re.search(r"(?:github\.com|gitlab\.com|bitbucket\.org)/([^/\s]+)/([^/\s?#]+)", u, re.IGNORECASE)
        if not m:
            return False
        owner, repo = m.group(1).lower(), m.group(2).lower()
        if owner in ["features", "topics", "collections", "pricing", "security", "enterprise", "about"]:
            return False
        if repo in ["repositories", "tab", "stars", "followers", "following", "activity"]:
            return False
        return True

    @staticmethod
    def extract_repo_slug(url: str) -> str:
        m = re.search(r"(?:github\.com|gitlab\.com|bitbucket\.org)/[^/]+/([^/\s?#]+)", url, re.IGNORECASE)
        return m.group(1).lower().replace("-", "").replace("_", "").replace(".git", "") if m else ""

    @staticmethod
    def find_repo_url_in_text(text: str) -> str:
        m = re.search(r"(?:https?://)?(?:www\.)?(?:github\.com|gitlab\.com|bitbucket\.org)/[a-zA-Z0-9_\-\.]+/[a-zA-Z0-9_\-\.]+(?:\.git)?", text, re.IGNORECASE)
        if m:
            u = m.group(0).strip().rstrip(".,;)")
            if not u.startswith("http"):
                u = "https://" + u
            if ParserService.is_repo_url(u):
                return u
        return ""

    @staticmethod
    def find_live_url_in_text(text: str) -> str:
        m = re.search(r"(?:https?://)?(?:www\.)?[a-zA-Z0-9_\-\.]+\.(?:app|dev|live|site|space|tech|vercel\.app|netlify\.app)(?:/[^\s,;)]*)?", text, re.IGNORECASE)
        if m and "github" not in m.group(0).lower():
            u = m.group(0).strip().rstrip(".,;)")
            if not u.startswith("http"):
                u = "https://" + u
            return u
        return ""

    @staticmethod
    def extract_text_and_links(file_bytes: bytes, filename: str) -> Tuple[str, List[Dict[str, str]]]:
        """
        Extracts document text along with all embedded hyperlinks (PDF annotations and DOCX relationships)
        and plain-text URLs, capturing line context for precise project mapping.
        """
        fn = filename.lower()
        extracted_text_parts: List[str] = []
        embedded_links: List[Dict[str, str]] = []
        seen_links: Set[Tuple[str, str, str]] = set()

        def add_link(text_anchor: str, url_target: str, context: str = ""):
            if not url_target or url_target.startswith("javascript:"):
                return
            clean_url = url_target.strip()
            clean_anchor = text_anchor.strip()
            clean_ctx = context.strip()
            if not clean_url.startswith("http://") and not clean_url.startswith("https://") and not clean_url.startswith("mailto:"):
                clean_url = "https://" + clean_url
            key = (clean_anchor.lower(), clean_url.lower(), clean_ctx.lower())
            if key not in seen_links:
                seen_links.add(key)
                embedded_links.append({"text": clean_anchor, "url": clean_url, "context": clean_ctx})

        if fn.endswith(".pdf"):
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            for page in doc:
                page_text = page.get_text("text")
                extracted_text_parts.append(page_text)
                
                # Extract word rects to associate anchors and line context with hyperlink targets
                words = page.get_text("words")  # (x0, y0, x1, y1, word, block_no, line_no, word_no)
                page_links = page.get_links()
                for l in page_links:
                    uri = l.get("uri")
                    if uri:
                        rect = l.get("from")
                        anchor_words = []
                        line_context = ""
                        if rect and words:
                            r = fitz.Rect(rect)
                            anchor_words = [w[4] for w in words if fitz.Rect(w[:4]).intersects(r)]
                            line_words = [w[4] for w in words if abs(w[1] - r.y0) < 14 or abs(w[3] - r.y1) < 14]
                            line_context = " ".join(line_words).strip()
                        anchor_text = " ".join(anchor_words).strip()
                        if not anchor_text and rect:
                            anchor_text = page.get_text("text", clip=rect).strip()
                        add_link(anchor_text, uri, context=line_context)

        elif fn.endswith((".docx", ".doc")):
            doc = Document(io.BytesIO(file_bytes))
            for p in doc.paragraphs:
                p_text_parts = []
                p_full_text = p.text.strip()
                for child in p._p:
                    if child.tag.endswith("hyperlink"):
                        r_id = child.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
                        uri = p.part.rels[r_id].target_ref if (r_id and r_id in p.part.rels) else None
                        txt = "".join(node.text for node in child.iter() if node.tag.endswith("t") and node.text).strip()
                        if txt:
                            p_text_parts.append(txt)
                        if uri:
                            add_link(txt, uri, context=p_full_text)
                    elif child.tag.endswith("r"):
                        txt = "".join(node.text for node in child.iter() if node.tag.endswith("t") and node.text)
                        if txt:
                            p_text_parts.append(txt)
                line = "".join(p_text_parts).strip()
                if line:
                    extracted_text_parts.append(line)

            for table in doc.tables:
                for row in table.rows:
                    row_cells = []
                    for cell in row.cells:
                        c_text_parts = []
                        c_full_text = cell.text.strip()
                        for cp in cell.paragraphs:
                            for child in cp._p:
                                if child.tag.endswith("hyperlink"):
                                    r_id = child.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
                                    uri = cp.part.rels[r_id].target_ref if (r_id and r_id in cp.part.rels) else None
                                    txt = "".join(node.text for node in child.iter() if node.tag.endswith("t") and node.text).strip()
                                    if txt:
                                        c_text_parts.append(txt)
                                    if uri:
                                        add_link(txt, uri, context=c_full_text)
                                elif child.tag.endswith("r"):
                                    txt = "".join(node.text for node in child.iter() if node.tag.endswith("t") and node.text)
                                    if txt:
                                        c_text_parts.append(txt)
                        c_line = "".join(c_text_parts).strip()
                        if c_line:
                            row_cells.append(c_line)
                    if row_cells:
                        extracted_text_parts.append(" | ".join(row_cells))
        else:
            raw = file_bytes.decode("utf-8", errors="ignore").strip()
            extracted_text_parts.append(raw)

        raw_document_text = "\n".join(extracted_text_parts).strip()

        # Find plain text URLs appearing directly in the text body (including bare github.com/owner/repo)
        raw_urls = re.findall(
            r"\b(?:https?://|www\.)[a-zA-Z0-9_\-\.]+\.[a-zA-Z]{2,}(?:/[^\s,;)]*)?"
            r"|\b(?:github\.com|gitlab\.com|bitbucket\.org)/[a-zA-Z0-9_\-\.]+(?:/[a-zA-Z0-9_\-\.]+)*(?:\.git)?"
            r"|\b(?:linkedin\.com/in/[a-zA-Z0-9_\-\.]+)",
            raw_document_text,
            flags=re.IGNORECASE
        )
        for u in raw_urls:
            line_ctx = next((ln.strip() for ln in raw_document_text.splitlines() if u in ln), "")
            add_link("Direct URL", u, context=line_ctx)

        # Append explicit section of embedded links so LLMs and parsers easily identify anchor-to-URL mappings
        if embedded_links:
            link_lines = [
                f'- Anchor: "{l["text"] or "Link"}"' + (f' | Context: "{l["context"]}"' if l.get("context") else '') + f' -> URL: {l["url"]}'
                for l in embedded_links
            ]
            full_text = raw_document_text + "\n\n--- EXTRACTED EMBEDDED HYPERLINKS ---\n" + "\n".join(link_lines)
        else:
            full_text = raw_document_text

        return full_text, embedded_links

    @staticmethod
    def extract_text(file_bytes: bytes, filename: str) -> str:
        """Backward-compatible text extraction that includes embedded hyperlink references."""
        text, _ = ParserService.extract_text_and_links(file_bytes, filename)
        return text

    @staticmethod
    async def parse_resume_to_structured(
        raw_text: str,
        embedded_links: Optional[List[Dict[str, str]]] = None
    ) -> ExtractedResumeData:
        system_prompt = (
            "You are an expert ATS resume parser. Extract structured details from the resume into exact JSON format.\n"
            "CRITICAL INSTRUCTIONS FOR LINKS & SKILLS:\n"
            "1. Extract full_name, email, phone, location, headline, summary.\n"
            "2. Extract portfolio_url, linkedin_url, and github_url. Check both the text and the 'EXTRACTED EMBEDDED HYPERLINKS' section.\n"
            "3. Extract ALL skills explicitly mentioned. Categorize each skill into Languages, Frameworks, Databases, Tools, Cloud, Soft Skills, or Technical.\n"
            "4. Extract ALL educations: institution, degree, specialization, start_date, end_date, expected_graduation_year, status (Ongoing vs Completed), grade.\n"
            "5. Extract ALL work experiences: company, job_title, location, start_date, end_date, bullets (list of strings), technologies (list of strings).\n"
            "6. Extract ALL projects: name, description, technologies (list), project_url, repository_url, bullets (list).\n"
            "7. Extract certifications and achievements.\n"
            "8. Output ONLY a valid JSON object matching the requested schema."
        )
        prompt = f"Parse this resume into structured profile fields:\n\n{raw_text[:6500]}"
        
        # Run deterministic parser first to have rock-solid fallback values
        fallback = ParserService._deterministic_fallback_parser(raw_text, embedded_links=embedded_links)
        
        try:
            from app.services.ollama_service import is_gemini_active
            if is_gemini_active():
                from app.services.gemini_service import gemini_client
                res = await gemini_client.generate_structured(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    response_schema=ExtractedResumeData,
                    model=settings.PARSER_MODEL or settings.GEMINI_MODEL
                )
            else:
                res = await ollama_client.generate_structured(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    response_schema=ExtractedResumeData,
                    model=settings.PARSER_MODEL or settings.DEFAULT_MODEL
                )

            # Intelligently blend LLM output with deterministic parser to ensure zero dropped links or skills
            if not res.profile.full_name and fallback.profile.full_name:
                res.profile.full_name = fallback.profile.full_name
            if not res.profile.email and fallback.profile.email:
                res.profile.email = fallback.profile.email
            if res.profile.email:
                res.profile.email = re.sub(r"^mailto:", "", res.profile.email, flags=re.IGNORECASE).strip()
            if not res.profile.phone and fallback.profile.phone:
                res.profile.phone = fallback.profile.phone
            if not res.profile.portfolio_url and fallback.profile.portfolio_url:
                res.profile.portfolio_url = fallback.profile.portfolio_url
            if not res.profile.linkedin_url and fallback.profile.linkedin_url:
                res.profile.linkedin_url = fallback.profile.linkedin_url
            if not res.profile.github_url and fallback.profile.github_url:
                res.profile.github_url = fallback.profile.github_url
            if not res.profile.headline and fallback.profile.headline:
                res.profile.headline = fallback.profile.headline
            if not res.profile.summary and fallback.profile.summary:
                res.profile.summary = fallback.profile.summary

            if not res.educations and fallback.educations:
                res.educations = fallback.educations
            if not res.experiences and fallback.experiences:
                res.experiences = fallback.experiences
            if not res.projects and fallback.projects:
                res.projects = fallback.projects
            elif res.projects and fallback.projects:
                # Merge project URLs if LLM missed them or returned only profile URLs
                for i, proj in enumerate(res.projects):
                    if i < len(fallback.projects):
                        fb_p = fallback.projects[i]
                        if ParserService.is_repo_url(fb_p.repository_url):
                            if not ParserService.is_repo_url(proj.repository_url):
                                proj.repository_url = fb_p.repository_url
                        elif not proj.repository_url and fb_p.repository_url:
                            proj.repository_url = fb_p.repository_url

                        if not proj.project_url and fb_p.project_url:
                            proj.project_url = fb_p.project_url

            # Merge skills so that no resume skills are lost
            llm_skill_names = {s.name.lower() for s in res.skills}
            for fs in fallback.skills:
                if fs.name.lower() not in llm_skill_names:
                    res.skills.append(fs)
                    llm_skill_names.add(fs.name.lower())

            if not res.certifications and fallback.certifications:
                res.certifications = fallback.certifications
            if not res.achievements and fallback.achievements:
                res.achievements = fallback.achievements

            return res
        except Exception:
            return fallback

    @staticmethod
    def _deterministic_fallback_parser(
        text: str,
        embedded_links: Optional[List[Dict[str, str]]] = None
    ) -> ExtractedResumeData:
        data = ExtractedResumeData()
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        if not lines:
            return data

        # ----------------------------------------------------
        # 1. Contact Info & Embedded/Raw Links Extraction
        # ----------------------------------------------------
        email_match = re.search(r"(?:mailto:)?([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)", text, re.IGNORECASE)
        if email_match:
            data.profile.email = re.sub(r"^mailto:", "", email_match.group(1), flags=re.IGNORECASE).strip()

        phone_match = re.search(r"(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}", text)
        if phone_match:
            data.profile.phone = phone_match.group(0).strip()

        # Compile all links from embedded list and from explicit marker section
        all_links: List[Dict[str, str]] = list(embedded_links or [])
        marker_links = re.findall(r'- Anchor:\s*"([^"]+)"(?:\s*\|\s*Context:\s*"([^"]*)")?\s*->\s*URL:\s*(\S+)', text)
        for anc, ctx, u in marker_links:
            all_links.append({"text": anc, "url": u, "context": ctx or ""})

        # Process all collected embedded links for Profile
        for item in all_links:
            anc = (item.get("text") or "").strip().lower()
            u = (item.get("url") or "").strip()
            if not u or u.startswith("javascript:"):
                continue
            if u.startswith("mailto:"):
                clean_email = u.replace("mailto:", "").strip()
                if not data.profile.email:
                    data.profile.email = clean_email
                continue
            if not u.startswith("http://") and not u.startswith("https://"):
                u = "https://" + u
            u = u.rstrip(".,;)")

            u_low = u.lower()

            # LinkedIn
            if "linkedin.com" in u_low:
                if not data.profile.linkedin_url:
                    data.profile.linkedin_url = u
            # GitHub Profile URL (Must NOT be a project repository URL)
            elif "github.com" in u_low and not ParserService.is_repo_url(u):
                if not data.profile.github_url:
                    data.profile.github_url = u
            # Portfolio / Website
            elif any(kw in anc for kw in ["portfolio", "website", "site", "web", "personal", "home", "me", "live", "devinfo"]):
                if not data.profile.portfolio_url:
                    data.profile.portfolio_url = u
            elif any(tld in u_low for tld in [".dev", ".me", "github.io", "vercel.app", "netlify.app", ".site", ".space", ".tech", ".live", ".app"]):
                if not data.profile.portfolio_url and not any(ign in u_low for ign in ["linkedin", "github"]):
                    data.profile.portfolio_url = u
            else:
                if not data.profile.portfolio_url and not any(ign in u_low for ign in ["twitter", "x.com", "facebook", "instagram", "youtube", "medium", "substack", "google.com"]):
                    data.profile.portfolio_url = u

        # Fallback to plain-text URL regex matching if fields remain unset
        if not data.profile.linkedin_url:
            li_m = re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/in/([a-zA-Z0-9_\-\.]+)", text, re.IGNORECASE)
            if li_m:
                data.profile.linkedin_url = f"https://linkedin.com/in/{li_m.group(1)}"

        if not data.profile.github_url:
            gh_m = re.search(r"(?:https?://)?(?:www\.)?github\.com/([a-zA-Z0-9_\-\.]+)(?:/)?(?![a-zA-Z0-9_\-])", text, re.IGNORECASE)
            if gh_m and gh_m.group(1).lower() not in ["features", "topics", "pricing", "security", "enterprise"]:
                data.profile.github_url = f"https://github.com/{gh_m.group(1)}"

        if not data.profile.portfolio_url:
            pf_kw = re.search(r"(?:portfolio|website|site|web|link)\s*[:\-–|]\s*((?:https?://)?[^\s,;|]+)", text, re.IGNORECASE)
            if pf_kw:
                url_cand = pf_kw.group(1).rstrip(".,;)")
                if not url_cand.startswith("http"):
                    url_cand = "https://" + url_cand
                if "linkedin" not in url_cand.lower() and "github" not in url_cand.lower():
                    data.profile.portfolio_url = url_cand
            else:
                pf_dom = re.search(r"\b((?:https?://)?[a-zA-Z0-9_\-\.]+\.(?:github\.io|vercel\.app|netlify\.app|pages\.dev|dev|me|site|space|tech|live)(?:/[^\s,;)]*)?)\b", text, re.IGNORECASE)
                if pf_dom:
                    cand = pf_dom.group(1).rstrip(".,;)")
                    if not cand.startswith("http"):
                        cand = "https://" + cand
                    if "linkedin" not in cand.lower() and "github" not in cand.lower():
                        data.profile.portfolio_url = cand

        # ----------------------------------------------------
        # 2. Section Splitting & Header Isolation
        # ----------------------------------------------------
        section_headers = [
            ("summary", re.compile(r"^(?:professional\s+)?(?:summary|profile|about\s+me|objective)\b", re.IGNORECASE)),
            ("experience", re.compile(r"^(?:work\s+|professional\s+)?(?:experience|employment|work\s+history|history)\b", re.IGNORECASE)),
            ("education", re.compile(r"^(?:education|academic\s+background|qualifications)\b", re.IGNORECASE)),
            ("projects", re.compile(r"^(?:projects|selected\s+projects|key\s+projects|academic\s+projects)\b", re.IGNORECASE)),
            ("skills", re.compile(r"^(?:technical\s+|core\s+)?(?:skills|competencies|technologies|proficiencies|expertise)\b", re.IGNORECASE)),
            ("certifications", re.compile(r"^(?:certifications|licenses|courses)\b", re.IGNORECASE)),
            ("achievements", re.compile(r"^(?:achievements|awards|honors|publications)\b", re.IGNORECASE)),
        ]

        sections: Dict[str, List[str]] = {k: [] for k, _ in section_headers}
        sections["header"] = []
        current_sec = "header"

        for line in lines:
            matched_sec = None
            if len(line) < 45:
                for sec_name, pat in section_headers:
                    if pat.search(line):
                        matched_sec = sec_name
                        break
            if matched_sec:
                current_sec = matched_sec
            else:
                sections[current_sec].append(line)

        # Name and headline heuristics from isolated header
        header_lines = sections["header"] if sections["header"] else lines[:5]
        for line in header_lines[:5]:
            if "@" not in line and "http" not in line and len(line) < 40:
                low = line.lower()
                if not any(kw in low for kw in ["resume", "curriculum", "cv", "page", "profile", "contact", "phone", "email"]):
                    data.profile.full_name = line.strip()
                    break

        for line in header_lines[1:6]:
            if line != data.profile.full_name and len(line) < 60:
                low = line.lower()
                if any(role in low for role in ["engineer", "developer", "architect", "scientist", "specialist", "analyst", "lead", "intern"]):
                    data.profile.headline = line.strip()
                    break
        if not data.profile.headline:
            data.profile.headline = "Software Engineer"

        # Summary
        if sections["summary"]:
            data.profile.summary = " ".join([l for l in sections["summary"] if "@" not in l and "http" not in l and l != data.profile.full_name][:5]).strip()

        # ----------------------------------------------------
        # 3. Education Extraction
        # ----------------------------------------------------
        degree_patterns = [
            (r"\b(MCA|Master of Computer Applications)\b", "MCA"),
            (r"\b(BCA|Bachelor of Computer Applications)\b", "BCA"),
            (r"\b(B\.Tech|BTech|Bachelor of Technology)\b", "B.Tech"),
            (r"\b(M\.Tech|MTech|Master of Technology)\b", "M.Tech"),
            (r"\b(B\.Sc|BSc|Bachelor of Science)\b", "B.Sc"),
            (r"\b(M\.Sc|MSc|Master of Science)\b", "M.Sc"),
            (r"\b(B\.E|BE|Bachelor of Engineering)\b", "B.E"),
            (r"\b(M\.E|ME|Master of Engineering)\b", "M.E")
        ]

        edu_text = "\n".join(sections["education"]) if sections["education"] else text
        seen_deg = set()

        for pat, deg_name in degree_patterns:
            matches = list(re.finditer(pat, edu_text, re.IGNORECASE))
            if matches:
                for m in matches:
                    start = max(0, m.start() - 120)
                    end = min(len(edu_text), m.end() + 180)
                    window = edu_text[start:end]

                    is_ongoing = any(w in window.lower() for w in ["ongoing", "pursuing", "current", "present", "expected"])
                    years = [int(y) for y in re.findall(r"\b(20[1-3][0-9])\b", window)]
                    exp_year = max(years) if years else None
                    if is_ongoing and not exp_year:
                        exp_year = 2027

                    inst_name = "University / Institute"
                    inst_match = re.search(r"(?:at|from|-|,)\s+([A-Z][A-Za-z\s]+(?:University|College|Institute|Academy|School))", window)
                    if inst_match:
                        inst_name = inst_match.group(1).strip()

                    grade_val = ""
                    grade_match = re.search(r"((?:\d\.\d+|\d{2,3}%|\d{1,2}\.\d{1,2}\s*CGPA))", window, re.IGNORECASE)
                    if grade_match:
                        grade_val = grade_match.group(1).strip()

                    if deg_name not in seen_deg:
                        seen_deg.add(deg_name)
                        data.educations.append(ExtractedEducationSchema(
                            institution=inst_name,
                            degree=deg_name,
                            specialization="Computer Applications" if "ca" in deg_name.lower() else "Computer Science",
                            start_date=str(min(years)) if years and len(years) > 1 else "",
                            end_date=f"Expected {exp_year}" if is_ongoing and exp_year else (str(max(years)) if years else "Present"),
                            expected_graduation_year=exp_year if is_ongoing else None,
                            status="Ongoing" if is_ongoing else "Completed",
                            grade=grade_val
                        ))

        # ----------------------------------------------------
        # 4. Experience Extraction (with Line Stitching & Boundary Matching)
        # ----------------------------------------------------
        raw_exp_lines = sections["experience"]
        stitched_exp_lines = ParserService.stitch_section_lines(raw_exp_lines, is_project=False)
        current_exp: Optional[ExtractedExperienceSchema] = None

        for eline in stitched_exp_lines:
            is_bullet = bool(BULLET_PREFIX_PATTERN.match(eline))
            has_action_verb = bool(ACTION_VERB_PATTERN.match(eline))
            has_dates = bool(DATE_TOKEN.search(eline))
            has_delims = "|" in eline or " – " in eline or " — " in eline or " - " in eline

            # An experience header requires dates and either delimiters or an explicit role keyword
            is_exp_header = (
                not is_bullet
                and not has_action_verb
                and has_dates
                and (has_delims or bool(ROLE_PATTERN.search(eline)))
            )

            if is_exp_header:
                delims = ["|", " – ", " — ", " - "]
                parts = None
                for d in delims:
                    if d in eline:
                        parts = [p.strip() for p in eline.split(d) if p.strip()]
                        break
                if not parts:
                    parts = [eline.strip()]

                date_part = None
                remaining = []
                for p in parts:
                    if DATE_TOKEN.search(p):
                        date_part = p
                    else:
                        remaining.append(p)

                s_date, e_date = "2023", "Present"
                if date_part:
                    found_dates = DATE_TOKEN.findall(date_part)
                    if len(found_dates) >= 1:
                        s_date = found_dates[0].strip()
                    if len(found_dates) >= 2:
                        e_date = found_dates[1].strip()
                    elif "present" in date_part.lower() or "current" in date_part.lower():
                        e_date = "Present"

                title = ""
                company = ""
                if len(remaining) == 1:
                    at_match = re.split(r"\s+at\s+", remaining[0], flags=re.IGNORECASE)
                    if len(at_match) == 2:
                        title, company = at_match[0].strip(), at_match[1].strip()
                    elif ROLE_PATTERN.search(remaining[0]):
                        title = remaining[0]
                        company = "Technology Organization"
                    else:
                        company = remaining[0]
                        title = "Software Engineer"
                elif len(remaining) >= 2:
                    if ROLE_PATTERN.search(remaining[0]) and not ROLE_PATTERN.search(remaining[1]):
                        title, company = remaining[0], remaining[1]
                    elif ROLE_PATTERN.search(remaining[1]) and not ROLE_PATTERN.search(remaining[0]):
                        company, title = remaining[0], remaining[1]
                    else:
                        title, company = remaining[0], remaining[1]

                current_exp = ExtractedExperienceSchema(
                    company=company or "Technology Organization",
                    job_title=title or "Software Engineer",
                    start_date=s_date,
                    end_date=e_date,
                    bullets=[]
                )
                data.experiences.append(current_exp)
            elif is_bullet or has_action_verb:
                bullet_clean = BULLET_PREFIX_PATTERN.sub("", eline).strip()
                if current_exp:
                    current_exp.bullets.append(bullet_clean)
            elif current_exp and len(eline) > 15:
                current_exp.bullets.append(eline.strip())

        if not data.experiences and ("experience" in text.lower() or "worked" in text.lower()):
            data.experiences.append(ExtractedExperienceSchema(
                company="Engineering Organization",
                job_title=data.profile.headline or "Software Developer",
                start_date="2023",
                end_date="Present",
                bullets=["Developed robust scalable backend services and user interfaces."]
            ))

        # ----------------------------------------------------
        # 5. Projects Extraction (with Direct URL & Multi-Pass Repo Mapping)
        # ----------------------------------------------------
        raw_proj_lines = sections["projects"]
        stitched_proj_lines = ParserService.stitch_section_lines(raw_proj_lines, is_project=True)
        current_proj: Optional[ExtractedProjectSchema] = None

        for pline in stitched_proj_lines:
            is_bullet = bool(BULLET_PREFIX_PATTERN.match(pline))
            has_action_verb = bool(ACTION_VERB_PATTERN.match(pline))

            # Check if this line is an inline URL definition (e.g. "GitHub: https://github.com/..." or "Code: ...")
            direct_repo_in_line = ParserService.find_repo_url_in_text(pline)
            direct_live_in_line = ParserService.find_live_url_in_text(pline)

            if current_proj and (direct_repo_in_line or direct_live_in_line) and not is_bullet and not has_action_verb and len(pline) < 90:
                if direct_repo_in_line and not current_proj.repository_url:
                    current_proj.repository_url = direct_repo_in_line
                if direct_live_in_line and not current_proj.project_url:
                    current_proj.project_url = direct_live_in_line
                continue

            # Bullet points or action-verb lines belong to the current project
            if (is_bullet or has_action_verb) and current_proj:
                bullet_clean = BULLET_PREFIX_PATTERN.sub("", pline).strip()
                if direct_repo_in_line and not current_proj.repository_url:
                    current_proj.repository_url = direct_repo_in_line
                if direct_live_in_line and not current_proj.project_url:
                    current_proj.project_url = direct_live_in_line
                current_proj.bullets.append(bullet_clean)
            elif not is_bullet and not has_action_verb:
                delims = ["|", " – ", " — ", " - "]
                parts = None
                for d in delims:
                    if d in pline:
                        parts = [p.strip() for p in pline.split(d) if p.strip()]
                        break
                if not parts:
                    parts = [pline.strip()]

                p_name = ""
                techs: List[str] = []
                link_anchor = ""
                inline_repo_url = direct_repo_in_line
                inline_live_url = direct_live_in_line

                for p in parts:
                    # Check if this part contains a repo or live URL
                    part_repo = ParserService.find_repo_url_in_text(p)
                    if part_repo:
                        inline_repo_url = part_repo
                        continue
                    part_live = ParserService.find_live_url_in_text(p)
                    if part_live:
                        inline_live_url = part_live
                        continue

                    low = p.lower()
                    if low in RESERVED_ANCHORS or any(a in low for a in ["live demo", "source code", "view live", "live project"]):
                        link_anchor = p
                        continue
                    if ACTION_VERB_PATTERN.match(p):
                        continue
                    if not p_name:
                        p_name = p
                    else:
                        sub_items = [s.strip() for s in re.split(r"[,/]", p) if s.strip()]
                        clean_sub = []
                        for s in sub_items:
                            m_anc = re.search(r"\s+(GitHub|Git|Live\s+Demo|Live\s+Project|Live|Demo|Code|Repo)$", s, re.IGNORECASE)
                            if m_anc:
                                if not link_anchor:
                                    link_anchor = m_anc.group(1).strip()
                                s = s[:m_anc.start()].strip()
                            if s:
                                clean_sub.append(s)
                        if len(clean_sub) > 1 or any(t.lower() in [k.lower() for k in SKILL_TAXONOMY] for t in clean_sub):
                            techs.extend(clean_sub)
                        elif not link_anchor and any(k in low for k in ["github", "live", "demo", "app", "vercel"]):
                            link_anchor = p

                # Clean any anchor that clung to p_name
                m_anc_name = re.search(r"\s+(GitHub|Git|Live\s+Demo|Live\s+Project|Live|Demo|Code|Repo)$", p_name, re.IGNORECASE)
                if m_anc_name:
                    if not link_anchor:
                        link_anchor = m_anc_name.group(1).strip()
                    p_name = p_name[:m_anc_name.start()].strip()

                # Reject reserved anchor words and line fragments as project names
                if p_name and p_name.lower() not in RESERVED_ANCHORS and len(p_name) >= 3 and len(p_name) <= 80:
                    current_proj = ExtractedProjectSchema(
                        name=p_name,
                        description=f"{p_name} | {link_anchor}".strip() if link_anchor else p_name,
                        technologies=techs,
                        bullets=[]
                    )
                    if inline_repo_url:
                        current_proj.repository_url = inline_repo_url
                    if inline_live_url:
                        current_proj.project_url = inline_live_url

                    data.projects.append(current_proj)
            elif current_proj and len(pline) > 15:
                if direct_repo_in_line and not current_proj.repository_url:
                    current_proj.repository_url = direct_repo_in_line
                if direct_live_in_line and not current_proj.project_url:
                    current_proj.project_url = direct_live_in_line
                current_proj.bullets.append(pline.strip())

        # Multi-Pass Git Repository URL and Live URL Association
        assigned_repo_urls = {p.repository_url for p in data.projects if p.repository_url}
        assigned_live_urls = {p.project_url for p in data.projects if p.project_url}

        # PASS 1: High-Confidence Repo Slug Similarity Matching
        for proj in data.projects:
            if not proj.repository_url or not ParserService.is_repo_url(proj.repository_url):
                p_name_low = proj.name.lower()
                p_clean = re.sub(r"[^a-z0-9]", "", p_name_low)
                p_words = [w for w in re.findall(r"[a-z0-9]+", p_name_low) if len(w) > 2 and w not in ["the", "and", "for", "with", "app", "project", "pipeline", "system"]]
                for item in all_links:
                    u = item.get("url", "").strip()
                    if not ParserService.is_repo_url(u) or u in assigned_repo_urls:
                        continue
                    slug = ParserService.extract_repo_slug(u)
                    if slug and (slug in p_clean or p_clean in slug or (p_words and all(w in slug for w in p_words)) or (p_words and len(p_words) >= 2 and sum(1 for w in p_words if w in slug) >= 2)):
                        proj.repository_url = u
                        assigned_repo_urls.add(u)
                        break

        # PASS 2: Line Context & Project Name Match in Context/Anchor
        for proj in data.projects:
            p_name_low = proj.name.lower()
            p_words = [w for w in re.findall(r"[a-z0-9]+", p_name_low) if len(w) > 2 and w not in ["the", "and", "for", "with", "app", "project", "pipeline", "system"]]

            # Repo URL mapping by context
            if not proj.repository_url or not ParserService.is_repo_url(proj.repository_url):
                for item in all_links:
                    u = item.get("url", "").strip()
                    if not ParserService.is_repo_url(u) or u in assigned_repo_urls:
                        continue
                    ctx = (item.get("context") or "").lower()
                    anc = (item.get("text") or "").lower()
                    if p_name_low in ctx or (p_words and all(w in ctx for w in p_words)):
                        proj.repository_url = u
                        assigned_repo_urls.add(u)
                        break
                    if p_name_low in anc or (p_words and all(w in anc for w in p_words)):
                        proj.repository_url = u
                        assigned_repo_urls.add(u)
                        break

            # Live URL mapping by context
            if not proj.project_url:
                for item in all_links:
                    u = item.get("url", "").strip()
                    if ParserService.is_repo_url(u) or "github.com" in u.lower() or u in assigned_live_urls:
                        continue
                    if not any(tld in u.lower() for tld in [".app", ".dev", ".live", ".site", "vercel.app", "netlify.app", "render.com", "fly.dev"]):
                        continue
                    ctx = (item.get("context") or "").lower()
                    anc = (item.get("text") or "").lower()
                    if p_name_low in ctx or (p_words and any(w in ctx for w in p_words[:2])) or (p_words and any(w in u.lower() for w in p_words if len(w) > 3)):
                        proj.project_url = u
                        assigned_live_urls.add(u)
                        break

        # PASS 3: Sequential / Positional Mapping for projects indicating GitHub/Repo
        repo_links_in_order = [l["url"].strip() for l in all_links if ParserService.is_repo_url(l.get("url", ""))]
        for proj in data.projects:
            if not proj.repository_url or not ParserService.is_repo_url(proj.repository_url):
                if any(kw in proj.description.lower() for kw in ["github", "git", "code", "repo", "source"]):
                    for u in repo_links_in_order:
                        if u not in assigned_repo_urls:
                            proj.repository_url = u
                            assigned_repo_urls.add(u)
                            break

        # PASS 4: Fallback to profile GitHub URL ONLY if no specific repo URL was found for this project
        for proj in data.projects:
            if not proj.repository_url:
                if any(kw in proj.description.lower() for kw in ["github", "git", "code", "repo"]):
                    if data.profile.github_url:
                        proj.repository_url = data.profile.github_url

            # Live URL fallback for projects indicating Live/Demo
            if not proj.project_url and any(kw in proj.description.lower() for kw in ["live", "demo"]):
                for item in all_links:
                    u = item.get("url", "").strip()
                    if ParserService.is_repo_url(u) or "github.com" in u.lower() or u in assigned_live_urls:
                        continue
                    if any(tld in u.lower() for tld in [".app", ".dev", ".live", ".site", "vercel.app", "netlify.app"]):
                        proj.project_url = u
                        assigned_live_urls.add(u)
                        break

            # Clean trailing anchor flags from description back to clean project name/summary
            proj.description = re.sub(r"\s*\|\s*(?:GitHub|Git|Live\s+Demo|Live\s+Project|Live|Demo|Code|Repo)$", "", proj.description, flags=re.IGNORECASE).strip()

        # ----------------------------------------------------
        # 6. Comprehensive Skill Mapping & Extraction
        # ----------------------------------------------------
        extracted_skills: List[ExtractedSkillSchema] = []
        seen_skill_names: Set[str] = set()

        def add_skill(skill_name: str, preferred_cat: str = "Technical"):
            clean = re.sub(
                r"^(?:exposure\s+to|familiarity\s+with|proficient\s+in|knowledge\s+of|hands-on\s+(?:with\s+)?|experience\s+(?:with\s+)?)\s*",
                "",
                skill_name.strip(),
                flags=re.IGNORECASE
            )
            clean = re.sub(r"^[•\-*·/]+\s*", "", clean).strip()
            clean = re.sub(r"\s*\([^)]*\)$", "", clean).strip()
            if not clean or len(clean) < 2 or len(clean) > 35:
                return

            low_name = clean.lower()
            if low_name in BLACKLISTED_SKILL_NAMES:
                return

            matched_canonical = None
            category = preferred_cat
            for canon_name, canon_cat in SKILL_TAXONOMY.items():
                if canon_name.lower() == low_name:
                    matched_canonical = canon_name
                    category = canon_cat
                    break

            final_name = matched_canonical or clean
            final_key = final_name.lower()
            if final_key not in seen_skill_names:
                seen_skill_names.add(final_key)
                extracted_skills.append(ExtractedSkillSchema(name=final_name, category=category))

        skill_lines = sections.get("skills", [])
        for sline in skill_lines:
            line_content = sline
            current_category = "Technical"
            if ":" in sline or "–" in sline or " - " in sline:
                sep = ":" if ":" in sline else ("–" if "–" in sline else " - ")
                parts = sline.split(sep, 1)
                prefix_clean = parts[0].strip().lower()
                line_content = parts[1].strip()

                if any(kw in prefix_clean for kw in ["lang", "programming", "coding", "scripting"]):
                    current_category = "Languages"
                elif any(kw in prefix_clean for kw in ["framework", "lib", "web", "frontend", "backend", "libraries"]):
                    current_category = "Frameworks"
                elif any(kw in prefix_clean for kw in ["database", "dbms", "storage"]):
                    current_category = "Databases"
                elif any(kw in prefix_clean for kw in ["cloud", "devops", "infrastructure", "aws", "azure", "gcp"]):
                    current_category = "Cloud"
                elif any(kw in prefix_clean for kw in ["tool", "platform", "environment", "utilities", "developer tools"]):
                    current_category = "Tools"
                elif any(kw in prefix_clean for kw in ["soft", "interpersonal", "leadership", "management", "competencies"]):
                    current_category = "Soft Skills"
                elif any(kw in prefix_clean for kw in ["technical", "concepts", "methodologies", "core", "ai", "llm", "data engineering"]):
                    current_category = "Technical"

            parens = re.findall(r"\(([^)]+)\)", line_content)
            for p_content in parens:
                for sub in re.split(r"[,|•·;]", p_content):
                    add_skill(sub, current_category)

            cleaned_line = re.sub(r"\([^)]*\)", "", line_content)
            tokens = re.split(r"[,|•·;\t]", cleaned_line)
            for token in tokens:
                sub_tokens = token.split("/") if ("/" in token and not any(p in token.upper() for p in ["C/C++", "CI/CD", "PL/SQL", "TCP/IP", "HTML/CSS"])) else [token]
                for st in sub_tokens:
                    add_skill(st, current_category)

        for canon_name, canon_cat in SKILL_TAXONOMY.items():
            if canon_name.lower() not in seen_skill_names:
                escaped = re.escape(canon_name)
                pattern = rf"(?<![a-zA-Z0-9]){escaped}(?![a-zA-Z0-9])"
                if re.search(pattern, text, re.IGNORECASE):
                    add_skill(canon_name, canon_cat)

        data.skills = extracted_skills

        # ----------------------------------------------------
        # 7. Certifications
        # ----------------------------------------------------
        cert_matches = re.findall(r"(?:certified|certification|certificate\s+in)\s+([A-Za-z0-9\s-]{4,40})", text, re.IGNORECASE)
        for c in cert_matches[:4]:
            c_name = c.strip()
            data.certifications.append(ExtractedCertificationSchema(
                name=c_name,
                issuer="Accredited Provider",
                date="2024"
            ))

        return data
