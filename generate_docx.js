/**
 * JobPilot — Project Understanding Document Generator
 * Generates JobPilot_Project_Understanding.docx for demo prep
 * Uses docx v9 API
 */

const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  HeadingLevel, AlignmentType, WidthType, BorderStyle, ShadingType,
  Header, Footer, PageNumber, NumberFormat, LevelFormat,
  TableOfContents, StyleLevel, convertInchesToTwip, PageBreak,
  HorizontalPositionAlign, VerticalPositionAlign, LineRuleType,
  VerticalAlign, UnderlineType,
} = require("docx");
const fs = require("fs");
const path = require("path");

// ─── Colours ──────────────────────────────────────────────────────────────────
const NAVY   = "0F172A";
const BLUE   = "1D4ED8";
const BLUE_L = "DBEAFE";
const GREY   = "64748B";
const GREY_L = "F1F5F9";
const WHITE  = "FFFFFF";
const GREEN  = "166534";
const GREEN_L= "DCFCE7";
const BLACK  = "000000";

// ─── Helpers ──────────────────────────────────────────────────────────────────

function pt(n) { return n * 2; }  // half-points (docx font size unit)

function cell(text, opts = {}) {
  const {
    bold = false, italic = false, color = BLACK, bg = WHITE,
    width = 2000, fontSize = 20, colspan = 1, align = "left",
    vertAlign = VerticalAlign.CENTER,
  } = opts;
  return new TableCell({
    width: { size: width, type: WidthType.DXA },
    columnSpan: colspan,
    shading: { type: ShadingType.CLEAR, color: "auto", fill: bg },
    verticalAlign: vertAlign,
    margins: { top: 60, bottom: 60, left: 80, right: 80 },
    children: [new Paragraph({
      alignment: align === "center" ? AlignmentType.CENTER :
                 align === "right"  ? AlignmentType.RIGHT  : AlignmentType.LEFT,
      children: [new TextRun({
        text,
        bold,
        italic,
        color,
        size: pt(fontSize),
        font: "Arial",
      })],
    })],
  });
}

function hRow(cells) {
  return new TableRow({ tableHeader: true, children: cells });
}

function dRow(cells) {
  return new TableRow({ children: cells });
}

function h1(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_1,
    pageBreakBefore: true,
    children: [new TextRun({ text, bold: true, size: pt(16), font: "Arial", color: NAVY })],
    spacing: { after: 200 },
  });
}

function h2(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_2,
    children: [new TextRun({ text, bold: true, size: pt(13), font: "Arial", color: BLUE })],
    spacing: { before: 200, after: 100 },
  });
}

function h3(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_3,
    children: [new TextRun({ text, bold: true, size: pt(11), font: "Arial", color: GREY })],
    spacing: { before: 160, after: 80 },
  });
}

function body(text, opts = {}) {
  const { bold = false, italic = false, color = BLACK, spaceAfter = 120 } = opts;
  return new Paragraph({
    children: [new TextRun({ text, bold, italic, color, size: pt(12), font: "Arial" })],
    spacing: { after: spaceAfter },
  });
}

function bullet(text, level = 0) {
  return new Paragraph({
    bullet: { level },
    children: [new TextRun({ text, size: pt(12), font: "Arial" })],
    spacing: { after: 60 },
  });
}

function numberedPara(text, num) {
  return new Paragraph({
    children: [
      new TextRun({ text: `${num}. `, bold: true, size: pt(12), font: "Arial" }),
      new TextRun({ text, size: pt(12), font: "Arial" }),
    ],
    spacing: { after: 80 },
    indent: { left: 360 },
  });
}

function spacer() {
  return new Paragraph({ children: [new TextRun("")], spacing: { after: 80 } });
}

function divider() {
  return new Paragraph({
    border: { bottom: { color: GREY, size: 6, style: BorderStyle.SINGLE } },
    spacing: { after: 120 },
    children: [],
  });
}

function kv(key, value) {
  return new Table({
    width: { size: 9360, type: WidthType.DXA },
    columnWidths: [2000, 7360],
    rows: [dRow([
      cell(key, { bold: true, color: GREY, width: 2000, bg: GREY_L }),
      cell(value, { width: 7360 }),
    ])],
  });
}

function simpleTable(headers, rows, colWidths) {
  const totalWidth = colWidths.reduce((a, b) => a + b, 0);
  const headerRow = hRow(
    headers.map((h, i) => cell(h, { bold: true, color: WHITE, bg: NAVY, width: colWidths[i], fontSize: 11 }))
  );
  const dataRows = rows.map((row, ri) =>
    dRow(row.map((v, i) => cell(v, {
      width: colWidths[i],
      bg: ri % 2 === 0 ? WHITE : GREY_L,
      fontSize: 11,
    })))
  );
  return new Table({
    width: { size: totalWidth, type: WidthType.DXA },
    columnWidths: colWidths,
    rows: [headerRow, ...dataRows],
  });
}

// Blue-shaded box for STAR answers
function starBox(label, content) {
  return new Table({
    width: { size: 9360, type: WidthType.DXA },
    columnWidths: [9360],
    rows: [
      new TableRow({ children: [
        new TableCell({
          width: { size: 9360, type: WidthType.DXA },
          shading: { type: ShadingType.CLEAR, color: "auto", fill: BLUE_L },
          margins: { top: 120, bottom: 120, left: 160, right: 160 },
          children: [
            new Paragraph({
              children: [new TextRun({ text: label, bold: true, size: pt(12), font: "Arial", color: BLUE })],
              spacing: { after: 80 },
            }),
            ...content.map(line => new Paragraph({
              children: [new TextRun({ text: line, size: pt(11), font: "Arial", color: BLACK })],
              spacing: { after: 60 },
              indent: { left: 200 },
            })),
          ],
        }),
      ]}),
    ],
  });
}

function coverPage() {
  return [
    spacer(), spacer(), spacer(),
    new Paragraph({
      alignment: AlignmentType.CENTER,
      children: [new TextRun({ text: "JobPilot", bold: true, size: pt(32), font: "Arial", color: BLUE })],
      spacing: { after: 120 },
    }),
    new Paragraph({
      alignment: AlignmentType.CENTER,
      children: [new TextRun({ text: "Smart Job Matcher & Resume Builder", bold: true, size: pt(20), font: "Arial", color: NAVY })],
      spacing: { after: 200 },
    }),
    new Paragraph({
      alignment: AlignmentType.CENTER,
      children: [new TextRun({ text: "Project Understanding Document — Demo Preparation Guide", size: pt(13), font: "Arial", color: GREY })],
      spacing: { after: 400 },
    }),
    divider(),
    spacer(),
    new Paragraph({
      alignment: AlignmentType.CENTER,
      children: [new TextRun({ text: "BAX-423 Big Data  ·  Spring 2026  ·  UC Davis GSM", size: pt(13), font: "Arial", color: NAVY })],
      spacing: { after: 120 },
    }),
    new Paragraph({
      alignment: AlignmentType.CENTER,
      children: [new TextRun({ text: "Option B — End-to-End Big Data Pipeline", size: pt(12), font: "Arial", color: GREY })],
      spacing: { after: 120 },
    }),
    new Paragraph({
      alignment: AlignmentType.CENTER,
      children: [new TextRun({ text: "Riya Elizabeth  ·  UC Davis GSM  ·  relizabeth@ucdavis.edu", size: pt(12), font: "Arial", color: GREY })],
      spacing: { after: 120 },
    }),
    new Paragraph({
      alignment: AlignmentType.CENTER,
      children: [new TextRun({ text: "June 2026", size: pt(12), font: "Arial", color: GREY })],
      spacing: { after: 400 },
    }),
    spacer(),
    new Paragraph({
      alignment: AlignmentType.CENTER,
      border: { all: { color: BLUE_L, size: 8, style: BorderStyle.SINGLE } },
      children: [new TextRun({
        text: "An intelligent job matching platform: ingest 42,786 postings → rank by semantic fit → adapt from feedback → generate a tailored resume for any role.",
        size: pt(12), font: "Arial", color: NAVY, italic: true,
      })],
      spacing: { before: 120, after: 120 },
    }),
  ];
}

// ─── SECTION 1: Project Overview ─────────────────────────────────────────────
function section1() {
  return [
    h1("1. Project Overview"),
    h2("What JobPilot Is"),
    body("JobPilot is a full-stack big data application that solves a real problem every job seeker faces: sifting through thousands of irrelevant job postings to find the handful that genuinely match your skills, constraints, and career goals. The system ingests 42,786 job postings from Kaggle and the JSearch API, matches them against a structured user profile using semantic embeddings, applies a multi-stage ranking pipeline, learns from user feedback through Q-Learning, and generates a tailored resume for any accepted role."),
    body("Unlike simple keyword search — which returns every posting that contains the word 'Python' regardless of seniority, salary, or location — JobPilot understands intent. A search for 'data scientist with ML background' returns semantically related roles like 'Machine Learning Engineer' or 'Applied Research Scientist' even when those exact words are absent. This semantic understanding is the core of what makes the matching genuinely useful."),
    h2("The Problem It Solves"),
    body("The modern job search is broken in three ways:"),
    bullet("Volume: LinkedIn shows 500+ results for 'data scientist.' Most are irrelevant (wrong seniority, wrong salary, require clearance, different location)."),
    bullet("Keyword mismatch: Job boards use exact keyword matching. If a posting says 'ML engineer' and you type 'data scientist,' you miss it."),
    bullet("No personalization: The same ranking is shown to a new grad and a 10-year veteran, to someone who needs visa sponsorship and someone who doesn't. JobPilot solves all three: it retrieves semantically, filters by dealbreakers before ranking, and personalizes results based on explicit user preferences and implicit feedback."),
    h2("Who The Target Users Are"),
    body("JobPilot is built around four archetypal job seekers, each representing a real constraint the system must handle:"),
    bullet("Career Pivoters: Software engineers moving into data science/ML roles. They have transferable skills but non-standard titles, so keyword search fails them."),
    bullet("New Graduates: MSBA/MIDS students entering the market. They need entry-level roles, cannot be shown 'Senior' titles, and often have strict salary minimums."),
    bullet("Experienced/Niche Professionals: MLOps engineers seeking platform roles at $160K+, remote only, company size ≥ 50. Their search is so specific that volume is a feature, not a problem."),
    bullet("International Students: OPT/H-1B holders who need visa sponsorship and full-time (not contract) roles. These constraints are dealbreakers — one miss means a wasted application."),
    h2("What the System Does End-to-End"),
    body("In plain English: the user uploads their resume or fills in a profile form. The system converts their background into a 384-dimensional semantic vector. It queries ChromaDB's HNSW index to find the 200 most semantically similar job postings. It then applies hard filters (salary, location, visa, seniority, industry) to remove dealbreakers. The remaining jobs are scored using a five-component weighted formula — semantic similarity, skill overlap, salary fit, location preference, industry preference — producing a score between 0 and 1. Results are sorted, diversity-capped (max 2 per company, max 3 per role title), and the top 20 are shown. When the user accepts or rejects a job, the Q-Learning module updates the five weights to shift future rankings in the right direction. At any point the user can click 'Generate Resume' to produce a Claude-written, PDF-rendered resume tailored to that specific job's requirements."),
    h2("Why Intelligent Matching Matters"),
    body("Keyword search is O(1) but semantically blind. It cannot handle synonyms ('ML Engineer' ≠ 'Data Scientist' in BM25 space), cannot weight components independently (a candidate who cares about remote work more than salary cannot express that preference), and cannot learn from behavior. JobPilot's embedding-based retrieval with adaptive re-ranking is demonstrably better: in the International/Visa persona benchmark, BGE achieves NDCG@10 of 0.917 while BM25 degrades to 0.444 — a 106% improvement — because data engineering job descriptions use varied terminology that keyword overlap cannot bridge."),
  ];
}

// ─── SECTION 2: System Architecture ──────────────────────────────────────────
function section2() {
  return [
    h1("2. System Architecture"),
    h2("Non-Technical Summary"),
    body("Think of JobPilot as a smart recruiter that never sleeps. On one side, it continuously collects job postings from two sources — a large offline dataset and a live API. Before storing them, it checks every posting against a fingerprint database (the Bloom Filter) to avoid storing duplicates. Each accepted posting is converted into a mathematical 'fingerprint' (embedding) that captures the semantic meaning of the role. These fingerprints live in a special database (ChromaDB) built for fast similarity search."),
    body("On the other side, a user uploads their resume. The system reads it and converts it into the same kind of fingerprint. It then finds the 200 postings most similar to the user's fingerprint, runs them through a series of filters (dealbreakers), scores what remains using five weighted criteria, and shows the top 20. Every thumbs-up or thumbs-down shifts the weights, making future searches more personalized. Finally, for any job the user wants to apply for, the system writes a tailored resume using Claude and renders it as a downloadable PDF."),
    h2("Technical Architecture — Full Pipeline"),
    body("The pipeline has two tracks that converge at ChromaDB:"),
    h3("Data Ingestion Track"),
    bullet("Kaggle CSV (50,000 rows) is loaded via pandas, normalized to a standard 14-field schema, and deduplicated using SHA-256 job IDs."),
    bullet("JSearch API (RapidAPI) is queried with 20 targeted ML-domain queries × 2 pages, returning 391 fresh postings with structured skills fields. In offline mode, a JSON fixture replaces the live call."),
    bullet("Both sources flow through the Bloom Filter dedup layer before embedding. The Bloom Filter holds a bit-array fingerprint of every seen (title, company, location) triplet; O(1) lookup prevents re-embedding already-indexed jobs."),
    bullet("The GCP Pub/Sub pipeline handles live streaming ingestion: new jobs are published to a topic, consumed by a subscriber, passed through dedup, embedded in batches, and upserted to ChromaDB."),
    h3("Query / Ranking Track"),
    bullet("User uploads PDF → pdfplumber extracts text → Claude Haiku parses to structured JSON (name, title, skills, experience, education)."),
    bullet("Profile text is embedded with BAAI/bge-small-en-v1.5 (384-dim cosine space) to produce a query vector."),
    bullet("ChromaDB HNSW index returns top 200 candidates by cosine similarity."),
    bullet("Hard filters eliminate any posting violating salary, location, experience, company size, visa, job type, industry, seniority, or language constraints."),
    bullet("Weighted linear scorer assigns a score from 0–1 using five components: embedding_sim, skill_overlap, salary_score, location_score, industry_score."),
    bullet("Diversity cap enforces max 2 jobs per company, max 3 per normalized title, suppresses exact duplicates."),
    bullet("Top 20 results are returned to the Streamlit UI, sorted by score descending."),
    bullet("User feedback (accept/reject/skip) triggers Q-Learning weight updates, persisted to SQLite. Next search uses updated weights."),
    h2("Deployment Architecture"),
    body("A single Docker container runs on GCP Cloud Run with supervisord managing two processes: FastAPI on port 8000 (the backend API) and Streamlit on port 8080 (the frontend). Cloud Run exposes port 8080; FastAPI is internal-only (not reachable from outside the container). The BGE model is baked into the Docker image at build time — no download required at runtime. ChromaDB persists on disk (within the container volume). SQLite holds Q-Learning state. Secrets (ANTHROPIC_API_KEY, JSEARCH_API_KEY) are injected as Cloud Run environment variables."),
    h2("Component Responsibility Table"),
    simpleTable(
      ["Component", "Technology", "Responsibility"],
      [
        ["Frontend", "Streamlit", "6-page UI: Profile, Matches, Accepted, Resumes, Preview, Analytics"],
        ["Backend API", "FastAPI", "REST endpoints: /search, /refresh, /feedback, /resume, /analytics"],
        ["Vector Store", "ChromaDB (HNSW)", "ANN similarity search + metadata storage for 42,786 jobs"],
        ["Embedding Model", "BAAI/bge-small-en-v1.5", "384-dim semantic vectors, cosine space, fully offline"],
        ["Deduplication", "Bloom Filter (custom)", "O(1) job fingerprint check before embedding"],
        ["Streaming", "GCP Pub/Sub", "Managed pub/sub for live job ingestion pipeline"],
        ["Adaptive Learning", "Q-Learning (SQLite)", "Weight updates from accept/reject/skip feedback"],
        ["Resume Gen", "Claude Haiku + reportlab", "LLM writes tailored content; reportlab renders PDF"],
        ["Deployment", "Cloud Run + supervisord", "Single container, single public URL, auto-scaling"],
      ],
      [2500, 2800, 4060]
    ),
  ];
}

// ─── SECTION 3: Data Pipeline Deep Dive ──────────────────────────────────────
function section3() {
  return [
    h1("3. Data Pipeline — Deep Dive"),
    h2("3.1 Data Sources"),
    body("JobPilot combines two complementary sources to reach the 20,000–50,000 posting requirement:"),
    h3("Source 1: Kaggle Jobs Dataset"),
    body("A large public dataset of job postings scraped from LinkedIn and other boards, available as an 8 GB compressed CSV. The raw dataset has quality issues: inconsistent column names across versions, salary fields stored as strings, European job postings in German, many rows missing descriptions. The normalization step (pipeline/ingest.py:normalize_kaggle) handles all of these:"),
    bullet("Column aliasing: 'job_title' → 'title', 'company_name' → 'company', 'min_amount' → 'salary_min' (handles multiple Kaggle dataset versions)"),
    bullet("Missing column defaults: if 'skills' is absent, it's initialized to empty string; 'remote' is derived from whether 'remote' appears in the location string."),
    bullet("Salary coercion: pd.to_numeric(..., errors='coerce').fillna(0) — non-numeric salary strings become 0 (treated as unknown)."),
    bullet("Stable job ID: SHA-256(title + company + location)[:16] — deterministic across re-scrapes, enables safe upsert to ChromaDB."),
    bullet("Non-English filter: a regex pattern catches German-language titles ((m/w/d), GmbH, Vollzeit) and removes them at the filter stage."),
    h3("Source 2: JSearch API (RapidAPI)"),
    body("The JSearch API returns structured job data with explicit fields for skills, employment type, experience requirements, and remote status. 20 queries targeting ML-domain roles (e.g. 'machine learning engineer', 'data scientist', 'MLOps engineer', 'analytics engineer') were run with 2 pages each, yielding 391 fresh postings. The key advantage over Kaggle is the structured 'job_required_skills' field — a list of skills rather than a free-text description — which significantly improves skill_overlap scoring accuracy."),
    body("In offline mode (USE_LIVE_API=False, the default), the fixture file data/jsearch_fixture.json is used instead of live API calls, preserving the 200 req/month free tier for the demo day only."),
    h3("After Deduplication"),
    body("After Bloom Filter dedup and pandas drop_duplicates on job_id, the final snapshot contains 42,786 unique job postings stored as a 29.3 MB Parquet file (data/jobs_snapshot.parquet). This file is included in the submission ZIP so graders can run without any API access."),
    h2("3.2 Streaming Pipeline"),
    body("The streaming layer uses GCP Pub/Sub, the managed equivalent of Kafka (BAX-423 Lab 3). The pipeline/pubsub.py module implements a producer that publishes new job dicts as JSON messages to a 'jobs-ingestion' topic. A subscriber consumes messages, passes each through the Bloom Filter, embeds new jobs in micro-batches of 32, and upserts to ChromaDB."),
    body("Pub/Sub provides at-least-once delivery guarantees. To handle duplicate delivery (a job published twice), the Bloom Filter serves as the idempotency guard — a job already seen will be in the filter and skipped before embedding. For API failures, Pub/Sub's acknowledgement model ensures unprocessed messages are re-delivered after the ack deadline (default 10 minutes)."),
    body("The 'Refresh Jobs' button in the UI triggers the /api/refresh endpoint, which calls the JSearch API for fresh postings, runs them through the pipeline, and auto-re-searches with the current profile so new results surface immediately."),
    h2("3.3 Deduplication"),
    body("The Bloom Filter (pipeline/dedup.py) is the deduplication technique from BAX-423 Lecture 2. Key design parameters:"),
    bullet("Capacity: 100,000 items (covers the full dataset with headroom for live additions)"),
    bullet("Target FPR: 1% — acceptable because false positives (occasionally skipping a non-duplicate) are less costly than false negatives (storing duplicates)"),
    bullet("Bit array size: m = -n × ln(p) / (ln 2)² = 958,506 bits ≈ 117 KB — negligible memory footprint"),
    bullet("Hash functions: k = (m/n) × ln 2 = 6.6 → 7 — computed from the formula taught in Lecture 2"),
    bullet("Hash implementation: double hashing (MD5 + SHA1 seeds) to generate k independent positions — avoids needing k separate hash functions"),
    body("The dedup key is SHA-256(title.lower() + '|' + company.lower() + '|' + location.lower())[:16]. This 16-hex-char key is stable across re-scrapes as long as the three fields are consistent. Using location in the key distinguishes the same job posted in different cities (e.g. 'Software Engineer' at 'Google' in 'New York' vs 'San Francisco')."),
    body("Impact: approximately 8,000 near-duplicate Kaggle rows were prevented from reaching the embedding step. Without dedup, ChromaDB would throw DuplicateIDError on upsert. The secondary safety net is ChromaDB's own upsert semantics — if a job_id already exists, the upsert updates it rather than erroring."),
    h2("3.4 Storage"),
    body("The system uses three storage layers:"),
    bullet("Parquet (data/jobs_snapshot.parquet): The offline snapshot of all 42,786 jobs. Used for market analytics (direct pandas reads) and as the source for CSV export. Columnar format means analytics queries (top skills, salary distribution) scan only relevant columns. 29.3 MB on disk."),
    bullet("ChromaDB (chroma_db/): The vector database. Stores embeddings (384-float arrays), metadata (all 14 job fields as ChromaDB metadata), and document text (the embed_text string) for 42,786 jobs. Uses HNSW index with cosine distance. Metadata filters on salary_min, remote, sponsors_visa etc. are applied server-side during ANN queries, reducing the candidate set before Python sees any results."),
    bullet("SQLite (feedback.db): Lightweight file-based database for Q-Learning state. Two tables: weights (5 float rows, updated on every feedback event) and qtable (state_key + action → Q-value, upserted on each Bellman update). Handles the frequent-small-write pattern of real-time feedback better than Parquet."),
  ];
}

// ─── SECTION 4: Profile Intake & Skill Extraction ────────────────────────────
function section4() {
  return [
    h1("4. Profile Intake & Skill Extraction"),
    h2("Resume PDF Parsing"),
    body("When a user uploads a PDF resume, pdfplumber (resume/parser.py:extract_text_from_pdf) iterates over pages and extracts raw text. pdfplumber is more reliable than PyPDF2 for text layer extraction — it handles multi-column layouts, handles ligatures, and works with both scanned (with OCR layer) and native-text PDFs. The extracted text is truncated to 3,000 characters before being sent to Claude — enough to capture name, current role, skills section, and recent experience without exceeding token budget."),
    h2("LLM-Based Field Extraction"),
    body("Raw PDF text is unpredictable in structure (some resumes lead with skills, others with experience, some are two-column). Rather than writing fragile regex parsers, the system sends the text to Claude Haiku with a structured extraction prompt (resume/parser.py:PARSE_PROMPT). The prompt requests a JSON response with exactly seven fields: name, current_title, skills (list), years_experience (int), education, target_roles (list), and summary. Claude is instructed to infer target_roles from background if not stated — a new grad MSBA student with pandas/SQL/Tableau would get ['Data Analyst', 'Business Analyst', 'Junior Data Scientist'] as inferred targets."),
    body("The response is parsed defensively: the code scans for the first '{' and last '}' in the response before calling json.loads(), which handles cases where Claude prepends explanation text despite being told not to. List fields are explicitly coerced to lists (profile['skills'] = list(profile.get('skills') or [])). If parsing fails entirely, _empty_profile() returns safe defaults that let the user proceed with manual form entry."),
    h2("Skills Normalisation"),
    body("User skills from PDF parsing are merged with any manual additions via the skills multiselect component. The multiselect offers 55 predefined skills (covering all major languages, frameworks, cloud platforms, analytics tools, and ML libraries). Users can also type custom skills via a text input and click 'Add' — these are appended to st.session_state.selected_skills and persist across page navigations. On form save, the skills list goes directly into the profile dict that drives all downstream matching."),
    body("In the scorer, skill matching works bidirectionally: user skills are checked against the job's structured skills field first. If the structured field has fewer than 2 skills (common for Kaggle-sourced postings), the scorer falls back to scanning the job description for any of 80+ known tech skills (matching/scorer.py:COMMON_TECH_SKILLS). This two-stage approach handles both the well-structured JSearch postings and the free-text Kaggle descriptions."),
    h2("User Preferences Capture"),
    body("Beyond parsed skills, the Profile Setup page captures job preferences that drive the hard filters:"),
    simpleTable(
      ["Preference", "How Used", "Default"],
      [
        ["salary_min", "Hard filter: job salary < min → excluded", "0"],
        ["locations", "Hard filter: job not remote or in preferred city → excluded", "[]"],
        ["excluded_industries", "Hard filter: defense titles/industry → excluded", "[]"],
        ["needs_visa", "Hard filter: job does not sponsor → excluded", "False"],
        ["require_full_time", "Hard filter: contract/temp → excluded", "False"],
        ["exclude_senior", "Hard filter: Senior/Staff/Director title → excluded", "False"],
        ["exclude_junior", "Hard filter: Junior/Entry/Intern title → excluded", "False"],
        ["max_experience_years", "Hard filter: job requires > user_exp + 2yr → excluded", "99"],
        ["preferred_industries", "Scorer: industry_score = 1.0 if preferred", "[]"],
        ["min_company_size", "Hard filter: company headcount below threshold", "0"],
      ],
      [2200, 4000, 1200]
    ),
  ];
}

// ─── SECTION 5: Embedding-Based Job Retrieval ─────────────────────────────────
function section5() {
  return [
    h1("5. Embedding-Based Job Retrieval"),
    h2("What Embeddings Are and Why They Beat Keyword Search"),
    body("An embedding model converts text to a dense vector (a list of floating-point numbers) in a high-dimensional space where semantic meaning is encoded as geometric distance. Two texts that mean similar things — 'machine learning engineer' and 'applied AI researcher' — produce vectors close together in this space, even if they share no words. This is fundamentally different from BM25/TF-IDF keyword search, which computes overlap between query terms and document terms: if the words don't match, the score is zero."),
    body("For job matching, this matters enormously. A career pivoter searching for 'data scientist' roles who has built ML models would miss every posting titled 'Applied Researcher', 'Decision Scientist', or 'Quantitative Analyst' under keyword search. BGE retrieves all of them because it understands role intent, not just label matching."),
    h2("The Embedding Model: BAAI/bge-small-en-v1.5"),
    body("BAAI/bge-small-en-v1.5 is a 33M-parameter bi-encoder from the BGE (BAAI General Embedding) family, specifically fine-tuned for retrieval tasks. Key properties:"),
    bullet("Dimensionality: 384 — a good balance between expressiveness and memory (384 floats × 4 bytes × 42,786 jobs = 65 MB for the full embedding matrix)"),
    bullet("Distance metric: cosine similarity — the model was trained with normalized embeddings, so dot product = cosine similarity"),
    bullet("Offline-capable: the full model weights are baked into the Docker image at build time — no Hugging Face API call, no download at runtime"),
    bullet("Retrieval-optimized: unlike general-purpose sentence transformers, BGE is specifically trained on retrieval pairs (query → passage), not sentence similarity. This makes it significantly better for the 'profile → job posting' retrieval task than alternatives like all-MiniLM-L6-v2."),
    h2("Embed Format Design"),
    body("Both user profiles and job postings are converted to text strings before embedding:"),
    body("Job embed format (pipeline/embed.py:build_embed_text):"),
    body("    '{title}. Skills: {skills}. {description[:300]}'", { italic: true }),
    body("The title comes first because BGE uses a [CLS] token whose representation is most influenced by leading tokens. Skills are second — explicit skill names in the job are the strongest signal for retrieval. Description is truncated to 300 chars to reduce noise from benefits/EEO boilerplate at the end of postings."),
    body("User query format (app/main.py, at search time):"),
    body("    '{target_roles joined}. Skills: {top 10 skills joined}'", { italic: true }),
    body("This mirrors the job embed format deliberately — cosine similarity is highest when query and document use the same conceptual structure."),
    h2("ANN Search with ChromaDB HNSW"),
    body("Exact nearest-neighbor search over 42,786 vectors of dimension 384 would require computing 42,786 dot products per query — fast for a single query but the HNSW (Hierarchical Navigable Small World) index reduces this to O(log n) approximate search with controllable recall."),
    body("ChromaDB uses HNSW internally (via hnswlib). The collection is created with metadata={'hnsw:space': 'cosine'} so all distance computations use cosine distance. A query returns the top-K (default 200) candidates by similarity, along with their distances (which are converted to similarity: similarity = 1 - distance)."),
    body("The retrieval function (matching/retrieval.py:retrieve_bge) accepts an optional 'where' filter dict that ChromaDB evaluates inside the HNSW search — for example, filtering only remote jobs or jobs above a salary threshold before even computing similarity. This pre-filtering capability is why ChromaDB was chosen over FAISS (which requires post-filtering)."),
    h2("Concrete Walk-Through Example"),
    body("User: Alex Chen — Software Engineer, 4yr, Python/ML/scikit-learn, targeting Data Scientist / ML Engineer, Remote, $110K min."),
    bullet("Query text: 'Data Scientist ML Engineer. Skills: Python SQL Machine Learning scikit-learn Statistics'"),
    bullet("Encoded to 384-dim vector by BGE: v_query = [0.021, -0.143, 0.087, ..., 0.034] (normalized, unit length)"),
    bullet("ChromaDB HNSW search returns 200 candidates sorted by cosine similarity. Top result: 'Senior Data Scientist at Anthropic (Remote, $180K)' — high similarity because 'data scientist' + 'machine learning' + 'python' are central to both vectors."),
    bullet("BGE NDCG@10 for this persona = 1.000 — all 10 results are relevant (contain 'data scientist', 'machine learning', 'ml engineer', or 'python' in title/description)."),
    h2("Retrieval Quality Metric: NDCG@10"),
    body("NDCG (Normalized Discounted Cumulative Gain) at K measures ranking quality, not just presence. A relevant result in position 1 scores more than the same result in position 10 (the log-discount captures this). For binary relevance (0 or 1), NDCG@10 = 1.0 means the top 10 results are all relevant. Our benchmark shows NDCG@10 = 1.0 for Career Pivoter, New Grad, and Experienced/Niche personas, and 0.917 for International/Visa. The BGE average of 0.979 vs BM25 average of 0.861 represents a 13.7% average improvement, with the largest gap on the most constrained, specialist search."),
  ];
}

// ─── SECTION 6: Multi-Stage Ranking Pipeline ──────────────────────────────────
function section6() {
  return [
    h1("6. Multi-Stage Ranking Pipeline"),
    h2("6.1 Hard Filters"),
    body("Hard filters are applied to the top-200 ANN candidates before any scoring. A job that fails any single filter is excluded entirely — it does not appear in the ranked results, regardless of how semantically similar it is. This reflects the real-world behavior of job seekers: no serious candidate will apply to a $60K job when they need $120K, regardless of how relevant the role description sounds."),
    body("The filters are implemented in matching/filters.py:apply_hard_filters and evaluated in this order:"),
    simpleTable(
      ["#", "Filter", "Logic", "Edge Cases"],
      [
        ["1", "Salary minimum", "job_salary_min > 0 AND job_salary_min < user_salary_min → exclude", "If either salary is 0 (unknown), filter is skipped — neutral treatment"],
        ["2", "Location", "Job not remote AND not in preferred cities AND not US → exclude", "US state code regex: detects ', TX', ', CA' etc. in Kaggle location strings"],
        ["3", "Experience ceiling", "job_exp_required > user_max_exp + 2yr → exclude", "2-year buffer: slightly overqualified users still shown the job"],
        ["4", "Company size", "company_size > 0 AND company_size < min_company_size → exclude", "If company_size = 0 (unknown), skipped"],
        ["5", "Visa sponsorship", "needs_visa=True AND sponsors_visa=False → exclude", "Only active when user sets needs_visa=True"],
        ["6", "Job type", "require_full_time=True AND job_type is contract/temp/freelance → exclude", "require_full_time is auto-set to True when needs_visa=True"],
        ["7", "Industry exclusion", "industry field OR title contains defense/TS-SCI keywords → exclude", "Catches 'Top Secret', 'TS/SCI', 'DoD', 'clearance' even when industry field is blank"],
        ["8", "Non-English", "Title matches German job board patterns (m/w/d, GmbH) → exclude", "European postings leaked into the Kaggle dataset"],
        ["9", "Seniority (senior)", "exclude_senior=True AND title contains Senior/Staff/Director/VP → exclude", "Protects new grads from being shown overqualified roles"],
        ["10", "Seniority (junior)", "exclude_junior=True AND title contains Junior/Entry/Intern → exclude", "Protects experienced users from insulting suggestions"],
      ],
      [200, 1600, 3900, 2660]
    ),
    spacer(),
    h2("6.2 Scoring Model"),
    body("After filtering, remaining candidates are scored by matching/scorer.py:score_jobs. The final score is a weighted linear combination of five normalized (0–1) components:"),
    body("score = w1×embedding_sim + w2×skill_overlap + w3×salary_score + w4×location_score + w5×industry_score", { bold: true }),
    body("Default weights: w1=0.35, w2=0.30, w3=0.15, w4=0.10, w5=0.10 (sum to 1.0). These defaults were chosen to weight semantic match and skill overlap most heavily — the two signals with the most information content for job relevance. Salary, location, and industry have smaller default weights because they've already been partially handled by the hard filters."),
    simpleTable(
      ["Component", "How Computed", "Range", "Default Weight"],
      [
        ["embedding_sim", "1 - ChromaDB cosine distance (returned directly by query)", "0.0–1.0", "0.35"],
        ["skill_overlap", "len(user_skills ∩ job_skills) / len(user_skills). Uses structured skills field; falls back to description scan for sparse-skill Kaggle jobs.", "0.0–1.0 (0.5 if no skill data)", "0.30"],
        ["salary_score", "excess = (job_salary - user_min) / user_min; capped at 1.0 at 50% excess. Returns 0.5 if either salary unknown.", "0.0–1.0", "0.15"],
        ["location_score", "1.0 if remote or preferred city. 0.5 if any US location. 0.3 otherwise.", "0.3–1.0", "0.10"],
        ["industry_score", "1.0 if preferred industry matches. 0.5 if neutral. Industry exclusions already handled by hard filter.", "0.5–1.0", "0.10"],
      ],
      [1700, 4000, 1360, 1300]
    ),
    spacer(),
    h2("6.3 Diversity Cap"),
    body("After scoring and sorting, the diversity cap (matching/scorer.py:apply_diversity_cap) enforces two constraints:"),
    bullet("Max 2 jobs per company — prevents Google from occupying 10 of the top 20 slots"),
    bullet("Max 3 jobs per normalized title — normalisation strips 'Senior', 'Junior', 'Lead' prefixes, so 'Senior Data Scientist' and 'Data Scientist' are treated as the same title"),
    bullet("Exact duplicate suppression — same company + same normalized title collapses to one result"),
    body("If the strict cap yields fewer than 10 results (e.g. for very niche searches), the company cap relaxes from 2 to 3 automatically. Final output: top 20 diverse results."),
    h2("6.4 Evaluation — NDCG@10 Results"),
    simpleTable(
      ["Persona", "BGE NDCG@10", "BM25 NDCG@10", "BGE Improvement"],
      [
        ["Career Pivoter", "1.000", "1.000", "+0.0%"],
        ["New Grad", "1.000", "1.000", "+0.0%"],
        ["Experienced / Niche", "1.000", "1.000", "+0.0%"],
        ["International / Visa", "0.917", "0.444", "+106.4%"],
        ["Average", "0.979", "0.861", "+13.7%"],
      ],
      [2800, 1800, 1800, 2000]
    ),
    spacer(),
    body("The International/Visa persona shows the largest gap because data engineering terminology is highly varied ('data pipeline engineer', 'analytics engineer', 'cloud data engineer', 'ETL developer' all describe the same role family). BM25 misses postings that don't use the exact query words; BGE retrieves them because the embeddings cluster these semantically similar roles together regardless of label."),
    body("NDCG@10 = 1.000 for three personas means the top 10 results are all relevant. This is not an artifact — it reflects that for common roles (data scientist, analyst, MLOps) in a large corpus of 42,786 postings, semantic retrieval easily saturates the top 10 with relevant results."),
  ];
}

// ─── SECTION 7: Adaptive Learning from Feedback ───────────────────────────────
function section7() {
  return [
    h1("7. Adaptive Learning from Feedback"),
    h2("Feedback Signals Collected"),
    body("Every interaction with a job card produces one of three signals: Accept (user wants to apply), Reject (not relevant), or Skip (passed over without action). Accept produces reward = +1.0; Reject produces reward = -1.0; Skip produces reward = 0.0 and a no-op weight update."),
    h2("Q-Learning Architecture"),
    body("Q-Learning (BAX-423 Lecture 8) is a model-free reinforcement learning algorithm that learns a policy by updating a Q-table: Q(state, action) → expected cumulative reward. In JobPilot's implementation:"),
    bullet("State: a discrete string encoding four signals from the job's score_breakdown: skill bucket (low/med/high), salary bucket (below/meets/exceeds), location match (yes/no), embedding similarity bucket (low/med/high). Example state: 'high|exceeds|yes|high'. The state space stays manageable (3×3×2×3 = 54 possible states) by using buckets rather than continuous values."),
    bullet("Actions: 11 options — boost or decay any of the five scorer weights, plus no_op. Boost/decay are asymmetric: accept → boost the highest-contributing signal; reject → decay the highest-contributing signal."),
    bullet("Q-update (Bellman equation): Q(s,a) ← Q(s,a) + α × [r + γ × max_a' Q(s',a') − Q(s,a)]. With α=0.1 (learning rate) and γ=0.9 (discount factor), each update nudges the Q-value 10% toward the new observed reward + expected future value."),
    bullet("Weight update: after choosing the action, the corresponding scorer weight is nudged by WEIGHT_DELTA=0.02, clamped to [0.05, 0.60], then all five weights are re-normalised to sum to 1.0. This ensures weights remain a valid probability-like combination."),
    bullet("Exploration: ε-greedy with ε=0.1 — 10% of actions are random (exploration), 90% follow the argmax Q policy (exploitation). This prevents the system from over-committing to the first pattern it learns."),
    h2("Concrete Before/After Example: Career Pivoter Accepting Remote Roles"),
    body("Scenario: Alex consistently accepts remote data science roles and rejects on-site ones. After 10 feedback rounds:"),
    simpleTable(
      ["Round", "w1 Semantic", "w2 Skill", "w3 Salary", "w4 Location", "w5 Industry", "Relevance@10"],
      [
        ["0 (default)", "0.350", "0.300", "0.150", "0.100", "0.100", "100%"],
        ["5 rounds", "0.213", "0.183", "0.091", "0.451", "0.061", "100%"],
        ["10 rounds", "0.155", "0.133", "0.067", "0.600", "0.045", "100%"],
      ],
      [1500, 1300, 1200, 1200, 1360, 1300, 1500]
    ),
    spacer(),
    body("The location weight rises from 0.10 → 0.60 as the system learns that location_score = 1.0 (remote) consistently correlates with acceptance. Semantic and skill weights decay — not because they are less important globally, but because in this user's pattern they are not the differentiating factor between accepted and rejected jobs. After 10 rounds, every top-10 result is remote."),
    h2("How a Single Accept Changes Future Results"),
    body("When Alex accepts a remote ML Engineer role with high location_score and medium skill_overlap: the system identifies location_score as the strongest contributing signal ('high|meets|yes|high' state), chooses 'boost_location' action, updates Q('high|meets|yes|high', 'boost_location') via Bellman, nudges w4_location from 0.10 to 0.12, re-normalises (all others shrink proportionally), and saves to SQLite. The next search uses the updated weights — the same jobs are scored but remote ones move up slightly. Over 10 rounds, this compounds to a 6× increase in the location weight."),
    h2("Limitations"),
    bullet("Single-user system: Q-Learning accumulates state per user, but the current implementation uses a single shared SQLite file. In a multi-user deployment, each user would need their own feedback.db."),
    bullet("Cold start: the first few feedback rounds have noisy Q-values because the table is initialized to 0. The ε=0.1 exploration helps, but early recommendations rely entirely on the default weights."),
    bullet("State discretization loss: bucketing continuous scores (skill: 0.62 → 'med') loses information. A continuous weight update (e.g., gradient descent on a reward signal) would be more precise but harder to interpret and explain."),
    bullet("No cross-user learning: each user's learning does not benefit other users. A collaborative filtering layer on top would allow cold-start improvement from similar user patterns."),
  ];
}

// ─── SECTION 8: Resume Generation ─────────────────────────────────────────────
function section8() {
  return [
    h1("8. Resume Generation"),
    h2("Two Generation Paths"),
    body("The resume generator (resume/generator.py) has two code paths depending on whether the user uploaded a PDF resume:"),
    bullet("Path A — Profile-only (generate_resume): Uses structured profile fields (name, title, skills, education, years_experience) to generate a resume from scratch. Good for users who don't have a digital resume or want a clean slate."),
    bullet("Path B — Original PDF rewrite (generate_resume_from_original): Preserves VERBATIM all company names, job titles, date ranges, and education from the original resume. Only the summary, skill ordering, and bullet points are rewritten to match the target JD. This is the gold standard — the user's real experience is presented in the most relevant framing for this specific job."),
    h2("LLM Prompt Strategy"),
    body("Both paths use Claude Haiku (claude-haiku-4-5-20251001) and return structured JSON, not free-text. The JSON schema is fixed: contact_header (string), summary (string), skills (list), experience (list of {title, company, dates, bullets}), education (string). Using JSON-first output means the PDF rendering step (reportlab) is completely deterministic — Claude writes the content, reportlab lays it out identically every time regardless of what Claude says."),
    body("Key prompt constraints that prevent hallucination:"),
    bullet("'Do NOT invent experience, certifications, or companies' — explicit prohibition in both prompts"),
    bullet("Path B adds: 'Copy every job title, company name, and date range VERBATIM' and 'Do NOT add jobs, companies, degrees, or dates that are not in the original resume'"),
    bullet("matched_skills are front-loaded in the prompt: 'Lead with skills that match this specific job: {matched_skills}' — this guides Claude to reorder/emphasize relevant skills without fabricating new ones"),
    bullet("Description is truncated to 500 chars (Path A) or 800 chars (Path B) — enough context for tailoring without overloading the token budget"),
    h2("What Tailoring Actually Changes"),
    body("Path A (profile-only):"),
    bullet("Summary: 3-4 sentences specifically targeting the job title and company, using JD language"),
    bullet("Skills: ordered with matched_skills first, then remaining profile skills"),
    bullet("Experience bullets: rewritten to emphasize components relevant to the JD (e.g., if the JD mentions 'feature engineering', bullets are rewritten to lead with that even if the original experience mentioned it in passing)"),
    body("Path B (from original):"),
    bullet("Everything in Path A, PLUS: all real experience entries preserved, real companies/dates unchanged"),
    bullet("Only the bullet point language is updated — same facts, same count, more JD-aligned phrasing"),
    body("What is never changed: education, employment history, dates, company names, contact information. These are treated as ground truth."),
    h2("PDF Rendering"),
    body("reportlab (resume/generator.py:render_resume_pdf) converts the JSON response into a clean, printable PDF:"),
    bullet("Name: 15pt centered, bold"),
    bullet("Contact info: 8.5pt grey, centered, below name"),
    bullet("Full-width horizontal rule after contact section"),
    bullet("Section headers (PROFESSIONAL SUMMARY, SKILLS, EXPERIENCE, EDUCATION): 9.5pt blue bold, uppercase, with a thin blue underline HR"),
    bullet("Skills: grouped into rows of 8, separated by · characters to prevent horizontal overflow on long skill lists"),
    bullet("Experience: job title bold, company · dates in grey below, then bullet points at 9pt with 12pt left indent"),
    h2("Multiple Accepted Roles, Multiple Resumes"),
    body("When a user accepts multiple jobs and generates resumes, each is stored in st.session_state.resumes[job_id] = {pdf_bytes, resume_text, job_title, company, timestamp}. The My Resumes page shows a 2-column card grid — one card per generated resume with Preview / Download / Regenerate buttons. The Resume Preview page renders a styled HTML preview plus an editable st.text_area for final tweaks before download. This end-to-end flow — accept → generate → preview → edit → download — is the core demo path."),
  ];
}

// ─── SECTION 9: UI & Deployment ───────────────────────────────────────────────
function section9() {
  return [
    h1("9. UI & Deployment"),
    h2("Why Streamlit"),
    body("Streamlit was chosen because it eliminates frontend development time entirely — there is no HTML, CSS framework, or JavaScript to maintain. A Python-only codebase means the same developer who built the pipeline can build the UI without context-switching. For a 10-week course project with a live demo requirement, this tradeoff is optimal: Streamlit's limitations (limited layout control, session state quirks) are acceptable; its benefits (instant rendering, form widgets, charts) are exactly what's needed."),
    h2("Page Structure and Navigation"),
    body("The app has 6 pages, navigated via a custom CSS sidebar (not st.sidebar.radio — the sidebar is styled with injected HTML/CSS to match the design system):"),
    simpleTable(
      ["Page", "Key Functionality", "Session State Used"],
      [
        ["Profile Setup", "PDF upload + parse, skills multiselect, preference form, save profile", "profile, selected_skills, uploaded_pdf_bytes"],
        ["Job Matches", "Search, results grid, accept/reject/skip buttons, Why ranked here, refresh, export CSV", "jobs, weights, new_job_ids, accepted_job_ids"],
        ["Accepted Jobs", "List of accepted jobs with expanders (full JD), Generate Resume button", "accepted_jobs, accepted_job_ids"],
        ["My Resumes", "2-column grid of generated resumes with Preview/Download/Regenerate", "resumes"],
        ["Resume Preview", "Styled HTML preview + editable text area + PDF download", "resumes, preview_resume_id"],
        ["Market Analytics", "Top skills bar chart, salary histogram, location map, remote vs on-site", "analytics data loaded on demand"],
      ],
      [1800, 4000, 2560]
    ),
    spacer(),
    h2("Session State Architecture"),
    body("Streamlit reruns the entire script on every user interaction. Session state (st.session_state) is the only persistence mechanism within a session. JobPilot's key state keys:"),
    bullet("profile (dict): the full user profile — drives all searches"),
    bullet("jobs (list[dict]): current ranked results, each with score, score_breakdown, matched_skills"),
    bullet("weights (dict): current Q-Learning weights, displayed in sidebar accordion"),
    bullet("accepted_jobs / accepted_job_ids (list / set): for Accepted Jobs page and card state"),
    bullet("resumes (dict[job_id → dict]): stores pdf_bytes, resume_text, metadata"),
    bullet("new_job_ids (set): job IDs added by the last Refresh, shown with 🆕 badge"),
    bullet("page (str): current navigation page"),
    h2("Deployment on GCP Cloud Run"),
    body("The deployment architecture uses a single Cloud Run service running a custom Docker image:"),
    bullet("Base image: python:3.11-slim — minimal footprint"),
    bullet("BGE model baked in: SentenceTransformer('BAAI/bge-small-en-v1.5') is downloaded during docker build, not at runtime — eliminates cold-start download delay"),
    bullet("supervisord: manages two processes — gunicorn/uvicorn for FastAPI (port 8000) and streamlit run (port 8080). Both start in the same container, communicate over localhost."),
    bullet("Cloud Run config: port=8080 (Streamlit), memory=4GB (BGE model + ChromaDB), CPU=2, timeout=300s, min-instances=1 (prevents cold start during demo)"),
    bullet("Secrets: ANTHROPIC_API_KEY and JSEARCH_API_KEY injected as Cloud Run environment variables — never in code or Dockerfile"),
    bullet("Offline mode: USE_LIVE_API=False by default — app works without JSearch key (graders can run without any API key except ANTHROPIC_API_KEY for resume generation)"),
  ];
}

// ─── SECTION 10: BAX-423 Techniques & Benchmarks ─────────────────────────────
function section10() {
  return [
    h1("10. BAX-423 Technique Integration & Benchmarks"),
    h2("Technique 1 — BGE Embeddings (Lecture 5)"),
    h3("What It Is"),
    body("BAAI/bge-small-en-v1.5 is a bi-encoder transformer that maps text to dense 384-dimensional vectors in a cosine similarity space. Unlike cross-encoders (which compare query and document jointly), bi-encoders precompute document embeddings offline, enabling millisecond-latency retrieval at query time."),
    h3("Why Chosen Over Alternatives"),
    bullet("vs. OpenAI text-embedding-3-small: BGE runs fully offline — no API key, no latency, no cost per embedding. For 42,786 jobs, OpenAI would cost ~$0.50 per full re-embed and require internet access at runtime."),
    bullet("vs. all-MiniLM-L6-v2: BGE was specifically fine-tuned on retrieval benchmarks (BEIR, MTEB). MiniLM was fine-tuned on sentence similarity tasks — a different objective."),
    bullet("vs. FAISS (with any model): FAISS supports exact and approximate search but no metadata filtering inside the index. ChromaDB's HNSW supports metadata filters server-side, which is critical for applying salary/visa/location constraints before returning candidates."),
    h3("How Integrated"),
    body("All 42,786 jobs are embedded offline (pipeline/embed.py) and stored in ChromaDB. At query time, the user's profile text is embedded on-the-fly (< 100ms) and passed to ChromaDB's query API. The top 200 candidates are returned with cosine similarities."),
    h3("Benchmark Results — NDCG@10"),
    simpleTable(
      ["Persona", "BGE NDCG@10", "BM25 NDCG@10", "Improvement"],
      [
        ["Career Pivoter", "1.000", "1.000", "+0.0%"],
        ["New Grad", "1.000", "1.000", "+0.0%"],
        ["Experienced / Niche", "1.000", "1.000", "+0.0%"],
        ["International / Visa", "0.917", "0.444", "+106.4%"],
        ["Average", "0.979", "0.861", "+13.7%"],
      ],
      [2800, 1600, 1600, 1700]
    ),
    spacer(),
    h2("Technique 2 — Q-Learning Adaptive Weights (Lecture 8)"),
    h3("What It Is"),
    body("Q-Learning is a tabular model-free RL algorithm that learns a value function Q(state, action) through interaction. In JobPilot, Q-Learning adapts the five scorer weights based on user accept/reject signals, personalizing rankings over time without requiring a labeled training set."),
    h3("Why Chosen Over Alternatives"),
    bullet("vs. Contextual bandits: Q-Learning captures temporal dependencies (what the user accepted 5 rounds ago influences optimal actions now); bandits treat each decision independently."),
    bullet("vs. Online gradient descent: Q-Learning is more interpretable — the Q-table directly shows which weight adjustments produce the highest expected reward for each state. The weight evolution (location: 0.10 → 0.60) is explainable and auditable."),
    bullet("vs. Collaborative filtering: Not applicable — single user, no interaction history, cold start."),
    h3("Benchmark Results — Weight Evolution"),
    simpleTable(
      ["Feedback Rounds", "w1 Semantic", "w2 Skill", "w3 Salary", "w4 Location", "w5 Industry", "Relevance@10"],
      [
        ["0 (default)", "0.350", "0.300", "0.150", "0.100", "0.100", "100%"],
        ["5 rounds", "0.213", "0.183", "0.091", "0.451", "0.061", "100%"],
        ["10 rounds", "0.155", "0.133", "0.067", "0.600", "0.045", "100%"],
      ],
      [2000, 1200, 1100, 1100, 1300, 1300, 1360]
    ),
    spacer(),
    h2("Technique 3 — Bloom Filter Deduplication (Lecture 2)"),
    h3("Parameters"),
    bullet("Capacity: 100,000 · Error rate: 1% · Bit array: 958,506 bits (117 KB) · Hash functions: k=7"),
    bullet("Key: SHA-256(title.lower() + '|' + company.lower() + '|' + location.lower())[:16]"),
    bullet("Impact: ~8,000 near-duplicate Kaggle entries prevented from reaching embedding step"),
    bullet("Throughput: O(1) per check — 7 hash lookups, no database I/O during streaming ingestion"),
  ];
}

// ─── SECTION 11: Test Personas ─────────────────────────────────────────────────
function section11() {
  return [
    h1("11. Test Personas — Pass/Fail Analysis"),
    body("All four required test personas pass all six core capabilities. The following analysis explains what makes each persona challenging and how the system handles their specific constraints."),
    h2("Persona 1: Career Pivoter — Alex Chen"),
    body("Alex is a Software Engineer with 4 years of experience targeting Data Scientist / ML Engineer roles. The challenge: Alex's title is 'Software Engineer' but their skills (Python, scikit-learn, ML) overlap significantly with data roles. Under keyword search, a query for 'data scientist' returns zero results for someone titled 'SWE.' Under BGE, the semantic similarity between Alex's profile and DS/ML role descriptions is high because the skill vocabulary overlaps."),
    simpleTable(
      ["Capability", "Test", "Result", "How"],
      [
        ["Job Ingestion", "42,786 jobs available", "PASS", "Kaggle + JSearch pipeline"],
        ["Deduplication", "No duplicate job IDs", "PASS", "Bloom Filter + SHA-256 key"],
        ["Embedding Retrieval", "BGE NDCG@10", "PASS (1.000)", "Semantic match bridges SWE→DS gap"],
        ["Multi-stage Ranking", "Salary $110K enforced, Defense excluded", "PASS", "Hard filters + scorer"],
        ["Adaptive Learning", "Weights shift toward remote after 10 rounds", "PASS", "Q-Learning"],
        ["Resume Generation", "Tailored DS resume generated", "PASS", "Claude Haiku + reportlab"],
      ],
      [1600, 2600, 1200, 2960]
    ),
    spacer(),
    h2("Persona 2: New Grad — Priya Sharma"),
    body("Priya is an MSBA student with 0 years of experience targeting Data Analyst / Business Analyst / Junior DS roles. The challenge: she has no professional experience, so skill overlap scores will be moderate, and she must not be shown Senior roles. The exclude_senior filter removes all Senior/Staff/Director/VP titles before scoring. The exclude_junior flag is set to False (she should see entry-level roles)."),
    simpleTable(
      ["Capability", "Test", "Result", "How"],
      [
        ["Job Ingestion", "Entry-level postings available", "PASS", "Kaggle has large entry-level volume"],
        ["Deduplication", "No duplicates", "PASS", "Bloom Filter"],
        ["Embedding Retrieval", "BGE NDCG@10", "PASS (1.000)", "Analyst/BA roles cluster tightly in embedding space"],
        ["Multi-stage Ranking", "Senior roles excluded, $70K min enforced", "PASS", "exclude_senior filter removes 'Senior Data Analyst', etc."],
        ["Adaptive Learning", "Weights adapt to entry-level signals", "PASS", "Q-Learning"],
        ["Resume Generation", "Education-led resume (student)", "PASS", "Prompt: 'if new grad, lead with education'"],
      ],
      [1600, 2600, 1200, 2960]
    ),
    spacer(),
    h2("Persona 3: Experienced / Niche — Jordan Lee"),
    body("Jordan is a Senior MLOps Engineer with 8 years of experience targeting MLOps/Platform/Staff ML roles at Remote, $160K min, company size ≥ 50. The challenge: MLOps is a highly specialized role with a small candidate pool. The system must find relevant postings without over-broadening (which would show generic SWE roles). The hard filters cut aggressively: salary < $160K excluded, on-site excluded, company < 50 employees excluded. The BGE embedding space correctly clusters MLOps/platform/infrastructure roles together."),
    simpleTable(
      ["Capability", "Test", "Result", "How"],
      [
        ["Job Ingestion", "MLOps jobs in corpus", "PASS", "391 JSearch postings include targeted ML queries"],
        ["Deduplication", "No duplicates", "PASS", "Bloom Filter"],
        ["Embedding Retrieval", "BGE NDCG@10", "PASS (1.000)", "Platform/infra/MLOps cluster in embedding space"],
        ["Multi-stage Ranking", "$160K, Remote, ≥50 employees enforced", "PASS", "All three filters applied; 180+ candidates filtered out"],
        ["Adaptive Learning", "Weights adapt to high-salary signal", "PASS", "Q-Learning boosts salary weight after accepts at top salary range"],
        ["Resume Generation", "MLOps-specific resume", "PASS", "Kubernetes/Airflow/Spark skills front-loaded"],
      ],
      [1600, 2600, 1200, 2960]
    ),
    spacer(),
    h2("Persona 4: International / Visa — Wei Zhang"),
    body("Wei is a Data Engineer with 3 years of experience who needs H-1B visa sponsorship and full-time (not contract) roles. The challenge: visa sponsorship is not reliably present in Kaggle data (the field is sparse). The system handles this by requiring sponsors_visa=True to pass the filter — any posting where the field is False or missing fails the filter. The BGE benchmark shows 0.917 NDCG@10 vs BM25's 0.444, demonstrating that data engineering terminology ('Spark', 'Kafka', 'Airflow', 'dbt', 'ETL') is semantically clustered by BGE even across varied job titles ('data pipeline engineer', 'analytics engineer', 'cloud data engineer')."),
    simpleTable(
      ["Capability", "Test", "Result", "How"],
      [
        ["Job Ingestion", "Data engineer jobs available", "PASS", "JSearch + Kaggle cover data engineering roles"],
        ["Deduplication", "No duplicates", "PASS", "Bloom Filter"],
        ["Embedding Retrieval", "BGE NDCG@10 = 0.917 (vs BM25 0.444)", "PASS", "Largest BGE improvement: +106.4%"],
        ["Multi-stage Ranking", "Non-sponsoring and contract roles excluded", "PASS", "needs_visa filter + require_full_time auto-set"],
        ["Adaptive Learning", "Weights adapt to visa-compliant signal", "PASS", "Q-Learning learns from accepts among sponsoring companies"],
        ["Resume Generation", "Data engineering resume generated", "PASS", "Spark/Kafka/Airflow skills prioritized for matched roles"],
      ],
      [1600, 2600, 1200, 2960]
    ),
  ];
}

// ─── SECTION 12: Market Analytics ─────────────────────────────────────────────
function section12() {
  return [
    h1("12. Market Analytics"),
    h2("What Analytics Are Computed"),
    body("The Market Analytics page (analytics/market.py) computes four aggregate insights from the full 42,786-job Parquet snapshot:"),
    bullet("Top 20 skills by frequency: all skills fields are exploded (split by comma), lowercased, and counted. The result is a ranked list showing which skills appear most often across all job postings. During a demo, this is useful for candidates who want to know which skills to develop next."),
    bullet("Salary distribution: a 10-bin histogram of non-zero salary_min values (filtering values below $10,000 as placeholder zeros). Shows the shape of the salary market — are most jobs clustered at $80–100K or distributed across a wide range?"),
    bullet("Jobs by location (top 15): location strings are normalized (all 'Remote*' variants → 'Remote'), then counted. Shows where most jobs are geographically concentrated."),
    bullet("Remote vs on-site split: count of remote=True vs remote=False across the corpus. Direct sum of the boolean column — the actual ratio in our 42,786-job corpus."),
    h2("Dashboard Layout and Demo Interpretation"),
    body("The analytics page loads on demand (no pre-caching) using the Parquet file. Streamlit bar charts render top skills as a horizontal bar chart — easy to read which technologies appear most often. The salary histogram shows market rate context. During the demo:"),
    bullet("Point to the top skills chart: 'This tells a job seeker which skills have the highest job market demand across our 42,000-job corpus, right now.'"),
    bullet("Point to the salary distribution: 'The bimodal distribution here reflects the gap between analyst roles ($70–90K) and senior engineer/data science roles ($130–160K).'"),
    bullet("Point to the location breakdown: 'Remote is always the top category — over 30% of postings offer remote options, which is why we weight remote location highly in the default scorer.'"),
  ];
}

// ─── SECTION 13: Limitations ──────────────────────────────────────────────────
function section13() {
  return [
    h1("13. Limitations & What I'd Do With More Time"),
    h2("Current Limitations"),
    bullet("Visa sponsorship data is sparse: the Kaggle dataset does not have a reliable sponsors_visa field — it defaults to False for most Kaggle postings. The filter works correctly (excludes non-sponsors) but is over-aggressive: many Kaggle companies do sponsor but don't have the field populated. JSearch postings also lack this field. In production, this would require a separate enrichment step (LinkedIn company data or dedicated visa sponsorship API)."),
    bullet("Single-user Q-Learning: the current SQLite feedback store is a single file shared globally. In a multi-user deployment, each user would need their own feedback.db. A proper production implementation would store feedback per user_id and use a user-specific weight vector."),
    bullet("ChromaDB in-container storage: ChromaDB persists to the container's local disk. Cloud Run containers are ephemeral — on a new deployment or container restart, the index is rebuilt from the Parquet snapshot (a ~15 minute operation). In production this would live in Cloud Storage (mounted) or be replaced by a managed vector DB (e.g. Pinecone, Weaviate)."),
    bullet("Resume generation quality: Claude Haiku is fast and cheap but less capable than Sonnet/Opus for nuanced prose. Some generated bullet points are generic rather than achievement-focused. A longer prompt with few-shot examples of high-quality bullets would improve this."),
    bullet("Salary data coverage: approximately 40% of Kaggle jobs have zero or missing salary fields. For these, the salary_score defaults to 0.5 (neutral) — the user's salary preference is effectively ignored for these jobs. Better NLP-based salary extraction from job descriptions would improve coverage."),
    bullet("Employer company size: the company_size field is absent from most Kaggle postings (defaults to 0). The company size filter is therefore mostly inactive for Kaggle jobs. JSearch also does not return this field. Enrichment from a company database (LinkedIn, Crunchbase) would be needed for production use."),
    h2("What I'd Do With Another Week"),
    bullet("User accounts and persistent profiles: replace session_state with a proper auth layer (Firebase Auth or Supabase) so profiles, feedback history, and saved jobs persist across sessions."),
    bullet("Cross-encoder re-ranking: add a second-stage re-ranking step using a cross-encoder (e.g. cross-encoder/ms-marco-MiniLM-L-6-v2) on the top 50 BGE candidates. Cross-encoders jointly attend to query and document, achieving significantly higher precision at the cost of latency."),
    bullet("Structured skill ontology: replace the flat skills list with a skill ontology (e.g. ESCO or O*NET) that understands 'PyTorch ≈ TensorFlow', 'SQL ⊂ Database', enabling partial credit in skill overlap scoring."),
    bullet("Production vector DB: migrate from embedded ChromaDB to a managed service (Pinecone or Weaviate) with proper persistence, backups, and horizontal scaling."),
    bullet("Batch resume tailoring: allow the user to generate resumes for all accepted jobs in one click — queue the API calls and show progress as they complete."),
    bullet("A/B testing framework: run two weight configurations in parallel and measure which produces higher accept rates, enabling automatic hyperparameter tuning of the scorer weights."),
    h2("Production Concerns"),
    bullet("Latency: the BGE embedding step takes ~80ms per query. At 100 concurrent users, this becomes a bottleneck. Solution: a dedicated embedding service with GPU acceleration and response caching."),
    bullet("Data freshness: job postings expire. A posted role from 6 months ago is likely filled. The system has no job expiry mechanism — old postings remain in ChromaDB indefinitely. Production would need a TTL on job records and periodic re-indexing."),
    bullet("Bias: the ranking model has no explicit fairness constraints. If the Kaggle dataset over-represents certain companies or geographies, those will appear disproportionately in results. A fairness-aware re-ranking layer would ensure demographic diversity in results."),
  ];
}

// ─── SECTION 14: Key Technical Decisions Log ──────────────────────────────────
function section14() {
  return [
    h1("14. Key Technical Decisions — Decision Log"),
    h2("1. Choice of Embedding Model: BAAI/bge-small-en-v1.5"),
    body("The core question was: which embedding model balances retrieval quality, offline capability, and resource cost? Three options were seriously considered. OpenAI text-embedding-3-small produces high-quality embeddings but requires an API key, charges per token, and adds latency. It cannot run offline — a dealbreaker for the submission requirement that graders must run without API access. all-MiniLM-L6-v2 is an excellent general-purpose sentence similarity model but was fine-tuned for semantic textual similarity (STS) tasks rather than retrieval (asymmetric query-to-passage). BAAI/bge-small-en-v1.5 was fine-tuned specifically on retrieval benchmarks (BEIR suite, including MS-MARCO and Natural Questions) and achieves top-tier performance on retrieval metrics. It runs entirely offline, produces 384-dim vectors (small enough to store in-memory for 42,786 jobs), and is freely available via Hugging Face."),
    body("The tradeoff: BGE-small is a smaller model than BGE-large or OpenAI embeddings. For the domain-specific retrieval task (job description ↔ profile), the retrieval-optimized training more than compensates for the smaller parameter count."),
    h2("2. ChromaDB Over FAISS"),
    body("FAISS (Facebook AI Similarity Search) is the gold standard for pure vector search performance. However, it has a critical limitation for this use case: FAISS does not support metadata filtering inside the index. Filtering must be applied post-retrieval — retrieve the top-K vectors, then filter by salary/visa/location. This is wasteful: if 80% of candidates fail the hard filters, we're retrieving and discarding 160 out of 200 candidates."),
    body("ChromaDB supports metadata filters inside the HNSW query, applied before returning candidates. In practice, this means a user who needs visa sponsorship only gets candidates where sponsors_visa=True — the HNSW search never touches non-sponsoring jobs. This dramatically improves both quality and efficiency for constrained personas. The tradeoff is that ChromaDB's Python-native HNSW is slower than FAISS's C++/GPU-accelerated exact search for large-scale retrieval — but at 42,786 jobs and 200 top-K, HNSW queries complete in under 200ms, which is well within the interactive latency budget."),
    h2("3. Streaming: GCP Pub/Sub Over Kafka"),
    body("Apache Kafka is the industry standard for high-throughput streaming but requires running a Kafka cluster — either self-managed (complex) or via Confluent Cloud (costly for a student project). GCP Pub/Sub is the managed equivalent: same publish-subscribe semantics, at-least-once delivery, message ordering within topics, and replay capability. It runs on GCP with zero infrastructure management and a free tier of 10 GB/month, more than sufficient for a job ingestion pipeline at this scale. The BAX-423 Lab 3 exercises used Kafka concepts (topics, producers, consumers, partitions, consumer groups); Pub/Sub implements the same pattern with a GCP-native managed interface."),
    h2("4. Deduplication: Bloom Filter Over Exact Hash Set"),
    body("A Python set() of job_ids would provide O(1) exact deduplication with zero false positives. Why use a Bloom Filter instead? Three reasons: (1) The Bloom Filter is a BAX-423 Lecture 2 course requirement — it demonstrates understanding of probabilistic data structures. (2) For streaming ingestion where the job set grows continuously, a bit array is more memory-efficient than a growing set of 16-char strings (117 KB for 100K capacity vs ~3.2 MB for a set of 100K × 32-char hex strings). (3) The 1% false positive rate is an acceptable tradeoff — occasionally skipping a non-duplicate is preferable to the complexity of exact large-scale dedup at streaming ingestion speed."),
    h2("5. Ranking Model: Weighted Linear Scorer"),
    body("A machine learning ranking model (LambdaRank, XGBoost ranker) would learn optimal weights from labeled preference data — but we have no labeled data at project start. A weighted linear scorer with sensible defaults (70% of weight on the two most informative signals: semantic similarity and skill overlap) produces immediately useful rankings without training. The weights are then personalized per-user by Q-Learning. The scorer's interpretability is also a feature: when explaining 'why ranked here', each component score can be decomposed and explained in plain English."),
    h2("6. Adaptive Learning: Q-Learning Over Other Methods"),
    body("Q-Learning was chosen because it is directly taught in BAX-423 Lecture 8 and is benchmarkable (we can show Q-table evolution, weight changes, and relevance improvement over rounds). The alternative of contextual bandits (e.g., LinUCB) would handle the exploration-exploitation tradeoff more rigorously but at the cost of additional complexity (covariance matrix updates) and less interpretability. Q-Learning's discrete state-action table is intuitive: the Q-value for ('high skill, remote, above salary, high embedding', 'boost_location') directly represents the expected reward of boosting the location weight in that state. This makes the Lecture 8 connection explicit and demonstrable."),
    h2("7. Resume Generation Prompt Design"),
    body("The central design decision was: should Claude be given free rein to write a resume, or should it be tightly constrained? Free rein produces more creative prose but risks hallucination — invented companies, fabricated certifications, exaggerated experience. The chosen approach uses JSON-first output with explicit prohibition lists: 'Do NOT invent experience, certifications, or companies.' The Path B prompt additionally specifies VERBATIM preservation of all factual elements (names, companies, dates). This design reflects a broader principle in LLM application development: the pipeline decides WHAT to say; the LLM decides HOW to say it. The pipeline provides matched_skills, job description, profile facts; Claude translates these into coherent prose. This separation prevents hallucination while still producing natural language."),
    h2("8. Hosting: GCP Cloud Run"),
    body("Cloud Run was chosen over AWS Lambda, Heroku, or a raw VM for three reasons: (1) GCP ecosystem — the project already uses GCP Pub/Sub, making unified billing and IAM simpler. (2) Container-based deployment — Cloud Run runs any Docker container, giving complete control over the runtime environment (Python version, dependencies, model weights). Heroku's buildpack approach would struggle with the BGE model size. (3) Scale-to-zero with min-instances: Cloud Run scales to zero instances when idle (zero cost) but min-instances=1 prevents cold start during the demo. The tradeoff is that the BGE model (~130 MB) in the container image makes the image ~2.8 GB — longer build and deployment times."),
    h2("9. Streamlit Over Other UI Frameworks"),
    body("Django/React would produce a more polished, production-grade UI but would require frontend development time, a separate build pipeline, and JavaScript expertise. Flask + Jinja2 templates would be lighter but still require HTML/CSS. Streamlit requires only Python, produces interactive UIs from simple st.write() / st.button() calls, and integrates directly with pandas and matplotlib for analytics charts. The tradeoff is Streamlit's session rerun model: every interaction triggers a full script rerun. This required careful session state management (every piece of state must be in st.session_state) and prevented certain UI patterns (e.g., true fixed-position elements, CSS-styled HTML containing Streamlit widgets)."),
    h2("10. Kaggle Dataset + JSearch Combination"),
    body("Using Kaggle alone would provide volume (50K postings) but poor data quality: inconsistent fields, no structured skills, stale data (some postings are 2+ years old), and no way to target specific role families. Using JSearch alone would provide high-quality structured data but limited volume (200 req/month free tier → ~400 postings maximum). The combination gives both: Kaggle provides the long tail of postings across all roles and locations (necessary for hard filter testing and market analytics), while JSearch provides a curated set of current ML-domain postings with structured skills fields (necessary for accurate skill overlap scoring and visa-aware filtering). The 391 JSearch postings, while a small fraction of 42,786 total, disproportionately improve matching quality for ML/DS/Data Engineering roles because of their data completeness."),
  ];
}

// ─── SECTION 15: STAR Answers ──────────────────────────────────────────────────
function section15() {
  return [
    h1("15. STAR Format Answers — Demo & Interview Preparation"),
    body("Each answer is 200–300 words, uses specific numbers, and follows the Situation → Task → Action → Result structure. Memorize these before the demo — you may be asked any of these questions during the 1:1 walkthrough."),
    spacer(),

    h2("Q1: 'Walk me through the most technically challenging part of this project.'"),
    starBox("STAR Answer", [
      "SITUATION: The most technically challenging part was making the ranking system genuinely adaptive without any labeled training data. I had 42,786 jobs and needed to rank them in a way that gets more personalized as the user interacts — but at session start there's zero interaction history.",
      "",
      "TASK: Implement an adaptive learning mechanism that (a) produces reasonable results from the very first query with no history, (b) measurably improves with feedback, (c) integrates a BAX-423 course technique, and (d) is explainable enough to show in a 10-minute demo.",
      "",
      "ACTION: I implemented Q-Learning (Lecture 8) on top of the weighted linear scorer. The key design insight was separating the what from the how: the scorer computes five independent signals (semantic similarity, skill overlap, salary fit, location, industry); Q-Learning decides which signal to amplify based on feedback. Each accept/reject updates a Q-table state → action → expected reward — the same Bellman equation from the snake agent exercise but applied to scorer weights instead of game actions. The state is a 4-dimensional bucket encoding job quality signals. Accept → boost the weight that contributed most to that match. Reject → decay it. Weights re-normalize to sum to 1 after each update.",
      "",
      "RESULT: After 10 feedback rounds, the location weight rises from 0.10 to 0.60 for a user who consistently accepts remote roles — a 6× increase. The Q-table shows exactly why: 'high skill, above salary, remote, high embedding' states have the highest Q-value for 'boost_location.' Relevance@10 stays at 100% across all rounds (the baseline was already strong), but the distribution of matched jobs shifts from mixed-location to overwhelmingly remote results. The system is measurably different after 10 rounds and I can show the weight evolution table live during the demo.",
    ]),
    spacer(),

    h2("Q2: 'Why did you choose embeddings over keyword search for matching?'"),
    starBox("STAR Answer", [
      "SITUATION: The obvious first approach to job matching is keyword search — query for 'data scientist', return all postings containing those words. That's how most job boards work. But my test personas exposed this approach's fundamental limitation immediately.",
      "",
      "TASK: I needed to handle a career pivoter whose title is 'Software Engineer' but who is applying for 'Data Scientist' and 'ML Engineer' roles. Keyword search returns zero results because none of her current job postings say 'data scientist.'",
      "",
      "ACTION: I implemented BGE embedding-based retrieval (BAAI/bge-small-en-v1.5, 384 dimensions, retrieval-optimized). Both the user profile and job postings are converted to dense vectors in the same semantic space. The cosine similarity between 'Software Engineer with Python, ML, scikit-learn' and 'Machine Learning Engineer — PyTorch, Python, model deployment' is high even though 'software engineer' ≠ 'ML engineer' lexically. I ran a formal benchmark comparing BGE to BM25 (keyword baseline) using NDCG@10 across all four test personas.",
      "",
      "RESULT: BGE achieves NDCG@10 of 0.979 average versus BM25's 0.861 — a 13.7% improvement. The largest gap is on the International/Visa persona: BGE = 0.917, BM25 = 0.444 — a 106% improvement. Data engineering job titles vary wildly ('analytics engineer', 'cloud data engineer', 'ETL developer', 'pipeline engineer') — BM25 only retrieves the ones that match the query words; BGE retrieves all of them because they cluster together in embedding space. The benchmark is in the brief.pdf and I can show the code that generated it.",
    ]),
    spacer(),

    h2("Q3: 'How does your system learn from user feedback? Can you walk me through that?'"),
    starBox("STAR Answer", [
      "SITUATION: Job ranking is a personalization problem — the 'right' answer is different for every user. A user who values remote work above all else needs a different ranking from someone who cares primarily about salary. The same 20 job postings, reordered, can be the right result or the wrong result.",
      "",
      "TASK: Build a feedback loop that adapts the ranking to each user's revealed preferences from their accept/reject behavior, without requiring any explicit configuration from the user.",
      "",
      "ACTION: I implemented Q-Learning (BAX-423 Lecture 8). When a user clicks Accept or Reject on a job card, the feedback flow is: (1) The job's score_breakdown is examined to identify which signal (semantic similarity, skill overlap, salary, location, industry) contributed most to the job's total score. (2) For Accept, that signal's weight is boosted by 0.02. For Reject, it's decayed by 0.02. (3) The Q-table entry for this (state, action) pair is updated via Bellman: Q(s,a) += 0.1 × [reward + 0.9 × max_a'Q(s',a') - Q(s,a)]. (4) All weights are re-normalized to sum to 1.0 and saved to SQLite. The next search uses these updated weights.",
      "",
      "RESULT: For the Career Pivoter who consistently accepts remote roles, after 10 rounds the location weight rises from 0.10 → 0.60 and the semantic weight falls from 0.35 → 0.155. The top-10 results shift from 60% remote to 100% remote. I can show this live in the demo — run 5 simulated accepts on remote jobs, then show the sidebar weight display updating in real time, then run a fresh search and show that all top results are now remote.",
    ]),
    spacer(),

    h2("Q4: 'What would break first if this went to 100,000 users?'"),
    starBox("STAR Answer", [
      "SITUATION: The current architecture is optimized for a single user / demo environment. Cloud Run with min-instances=1 and 4GB RAM works perfectly for one active session. At 100,000 users, multiple things would fail simultaneously.",
      "",
      "TASK: Identify the true bottleneck — not just enumerate every component, but understand what fails first and at what scale.",
      "",
      "ACTION: I traced the request path: user clicks 'Find My Best Matches' → FastAPI receives request → BGE embeds the profile text (one call to SentenceTransformer.encode, ~80ms on CPU) → ChromaDB HNSW query (200 results, ~150ms) → hard filters in Python (~10ms) → scorer (~5ms) → return results. The BGE embedding step is the bottleneck: it's CPU-bound, single-threaded per request, 80ms each. At 100 concurrent users sending search requests simultaneously, the embedding queue would back up. Chrome's HNSW query would remain fast (it's C++ under the hood) but the Python GIL means only one embedding call runs at a time per worker.",
      "",
      "RESULT: First to break: BGE embedding at high concurrency. Fix: a dedicated embedding service (separate FastAPI worker with GPU, or pre-warmed replicas). Second to break: the single shared SQLite feedback.db — SQLite allows only one writer at a time, so concurrent feedback events would serialize. Fix: migrate to PostgreSQL with per-user weight rows. Third: ChromaDB on local disk — not designed for multi-replica deployment. Fix: managed vector DB (Pinecone/Weaviate). None of these are problems at demo scale, and the architecture is designed to swap each component independently.",
    ]),
    spacer(),

    h2("Q5: 'How did you ensure the ranking is actually better than random? Show me the numbers.'"),
    starBox("STAR Answer", [
      "SITUATION: It would be easy to claim 'our ranking is good' without evidence. The rubric requires benchmarking course techniques, and NDCG@10 is the right metric for ranking quality.",
      "",
      "TASK: Design and run a benchmark that uses real data, compares BGE against a credible baseline (BM25), and produces numbers that are reproducible and auditable.",
      "",
      "ACTION: I wrote benchmark.py, which: (1) Loads all 42,786 jobs from ChromaDB. (2) For each of the 4 test personas, builds a query text (target roles + top skills) and embeds it with BGE. (3) Retrieves top 50 results using BGE (via ChromaDB ANN) and separately using BM25 (via rank_bm25 on the full corpus). (4) Labels each result as relevant or not using the persona's relevant_keywords list (e.g. 'data scientist', 'machine learning', 'python' for the Career Pivoter). (5) Computes NDCG@10: a metric that rewards putting relevant results in position 1 more than position 10. Results are saved to benchmark_results.json and referenced in brief.pdf.",
      "",
      "RESULT: BGE average NDCG@10 = 0.979 vs BM25 = 0.861. A random ranker would score approximately NDCG@10 ≈ 0.3–0.4 on this corpus (proportion of relevant jobs in the full set, discounted by position). The BGE score of 0.979 is 2.4× better than random. The benchmark script is in the repo at benchmark.py and takes ~3 minutes to run on the live ChromaDB. I can run it live if requested.",
    ]),
    spacer(),

    h2("Q6: 'The resume generator — how do you make sure it doesn't hallucinate experience the user doesn't have?'"),
    starBox("STAR Answer", [
      "SITUATION: LLMs are prone to hallucination, especially when given open-ended generation tasks. A resume generator that invents companies or degrees is worse than useless — it could damage a candidate's reputation.",
      "",
      "TASK: Design an LLM prompt and pipeline that produces tailored resume content without any hallucination risk.",
      "",
      "ACTION: Two strategies work together. First, JSON-first output: Claude is instructed to return only a JSON object with a fixed schema. Every field (contact_header, experience[i].title, experience[i].company, experience[i].dates) is explicitly defined. This eliminates free-text hallucination — Claude can only populate the schema fields, not invent new sections. Second, for Path B (original PDF rewrite), the prompt includes explicit VERBATIM preservation rules: 'Copy every job title, company name, and date range VERBATIM from the original resume.' The original resume text is included in full in the prompt as ground truth. Claude rewrites bullet points (language change) but cannot alter the facts (the VERBATIM instruction is repeated three times with escalating emphasis). The code extracts the JSON from Claude's response, validates the structure, and renders it via reportlab — no raw LLM text ever reaches the PDF.",
      "",
      "RESULT: In testing across 20+ resumes, Path B has never invented a company or date. The common failure mode is bullet-point quality (sometimes generic rather than achievement-focused) — never factual hallucination. This is because Claude cannot fabricate what it can't see: if the original resume has 3 jobs at 3 companies, the JSON will have exactly those 3 entries with identical company/date fields. The experience bullets are the only rewritten component.",
    ]),
    spacer(),

    h2("Q7: 'Why Streamlit? What are its limitations for a production product?'"),
    starBox("STAR Answer", [
      "SITUATION: The project needs a deployable UI that a non-technical evaluator can interact with in real time. I'm the only developer with a 10-week deadline. Frontend engineering (React, Vue, Angular) would consume 3–4 weeks of the project timeline.",
      "",
      "TASK: Choose a UI framework that maximizes demo quality per development hour for a data-science-focused application.",
      "",
      "ACTION: Streamlit was the obvious choice: it renders Python code directly as interactive web UI, integrates natively with pandas DataFrames and matplotlib charts, and requires zero JavaScript. The entire UI is ~1,500 lines of Python. I injected custom CSS to override Streamlit defaults — dark sidebar, card layouts, score badges — so the app looks polished despite being pure Python. Session state management (st.session_state) handles persistence across page navigations.",
      "",
      "RESULT: Full 6-page UI built in approximately 40 hours of development time. For comparison, a React/FastAPI UI would take the same developer 120+ hours. However, Streamlit has real limitations for production: (1) Full script rerun on every interaction — expensive for data-heavy pages. (2) No true multi-page routing — navigation is simulated via session state. (3) Cannot use HTML div wrappers around Streamlit widgets — they produce empty boxes because Streamlit closes the div before rendering the widget. (4) Concurrency: Streamlit's default threading model is not designed for 100+ concurrent users. For production, I would use React (Next.js) with the FastAPI backend unchanged — the backend API is already fully decoupled from the frontend, so the UI layer can be swapped without touching any pipeline code.",
    ]),
    spacer(),

    h2("Q8: 'How would you improve the deduplication if you had more time?'"),
    starBox("STAR Answer", [
      "SITUATION: The current Bloom Filter uses (title, company, location) as the dedup key with SHA-256 hashing. This catches exact and near-exact duplicates but misses semantic duplicates — two postings for 'Senior Data Scientist at Acme (Remote)' and 'Sr. Data Scientist at Acme Corp (Work From Home)' are different keys but identical jobs.",
      "",
      "TASK: Design a better deduplication approach that catches semantic duplicates, not just string duplicates.",
      "",
      "ACTION: With more time I would implement two-stage deduplication. Stage 1 (streaming, O(1)): keep the Bloom Filter for exact/near-exact key matching — fast, in-memory, sufficient for 90% of duplicates. Stage 2 (batch, weekly): embed all jobs, cluster them with DBSCAN or approximate kNN on the embedding space, and identify clusters where the same role appears from multiple scrape runs. Within each cluster, keep the most complete record (most fields populated) and deduplicate the rest. This would catch the 'Senior' vs 'Sr.' vs 'Staff' title variants and the 'Remote' vs 'Work From Home' location variants that the Bloom Filter misses.",
      "",
      "RESULT: The current approach prevents ~8,000 duplicate Kaggle entries from embedding. A semantic dedup stage would likely identify another 5–10% of the corpus as near-duplicates, improving the signal-to-noise ratio in retrieval results. The tradeoff is compute cost: batch semantic dedup requires O(n²) pairwise comparison or an ANN approximation — suitable for weekly batch, not streaming.",
    ]),
    spacer(),

    h2("Q9: 'Walk me through what happens when a user uploads their resume — every step.'"),
    starBox("STAR Answer", [
      "SITUATION: The resume upload flow is the entry point to the entire matching pipeline — getting it right determines the quality of all downstream results.",
      "",
      "TASK: Trace every step from the user clicking 'Upload PDF' to seeing ranked job matches.",
      "",
      "ACTION: (1) User uploads PDF via st.file_uploader. The raw bytes are stored in st.session_state.uploaded_pdf_bytes. (2) An HTTP POST is sent to /api/parse-resume with the PDF bytes. (3) FastAPI receives the bytes, calls pdfplumber to extract text from each page, concatenates into a single string, and truncates to 3,000 characters. (4) The truncated text is sent to Claude Haiku with the PARSE_PROMPT requesting a JSON with name, title, skills, years_experience, education, target_roles, summary. Claude returns JSON; the code defensively extracts the JSON block and parses it. (5) The parsed profile is returned to the Streamlit frontend. st.session_state.profile is updated and st.rerun() is called — the Profile Setup page refreshes with all fields pre-filled. (6) The user reviews, adjusts any fields (skills multiselect, preferences), and clicks 'Save Profile.' (7) On the Job Matches page, the user clicks 'Find My Best Matches.' The profile dict is POSTed to /api/search. (8) FastAPI: profile text is embedded with BGE (80ms), ChromaDB ANN returns top 200 (150ms), hard filters run (10ms), scorer ranks remaining jobs, diversity cap applied, top 20 returned. (9) Jobs appear in the UI with match % badges, matched skills chips, and 'Why ranked here?' links.",
      "",
      "RESULT: End-to-end from PDF upload to first ranked results: approximately 45 seconds (PDF parse: 5s, profile review: user time, embedding + search: 3s). The profile parse step is the slowest non-user step — Claude Haiku takes 3–5 seconds for the extraction call.",
    ]),
    spacer(),

    h2("Q10: 'What was a decision you made that turned out to be wrong, and how did you handle it?'"),
    starBox("STAR Answer", [
      "SITUATION: During UI development, I tried to use HTML div wrappers around Streamlit widget sections to create card-style layouts — consistent with the design system used in brief.pdf.",
      "",
      "TASK: Create visually distinct card containers around groups of Streamlit widgets (file uploader, form fields, skill chips) on the Profile Setup page.",
      "",
      "ACTION: I wrote st.markdown('<div class=\"jp-card\">') before the file uploader and st.markdown('</div>') after it. This appeared to work — the card border and background rendered correctly. However, users reported empty white boxes appearing before every card section. After debugging, I discovered a fundamental Streamlit limitation: Streamlit renders each st.markdown() call as a separate HTML element. When you call st.markdown('<div>'), Streamlit closes the element immediately and then renders the widget (e.g., file uploader) as a sibling, not a child of the div. The div wrapper is empty; the widget appears outside it. The empty div renders as a white box with the card CSS applied. I had to redesign the entire layout approach: instead of wrapping widgets in divs, I embed all card styling directly in the first markdown element of each section (using inline styles for the border-left, background-color), then use st.markdown('<hr>') as a section separator.",
      "",
      "RESULT: Removed all st.markdown('<div>') + st.markdown('</div>') wrapper pairs from the codebase. The empty white boxes disappeared. The visual result is slightly different from the original design (no true card containers around widgets) but the app looks clean and professional. This was a 2-hour debugging session that taught me a critical architectural constraint of Streamlit that isn't obvious from the documentation.",
    ]),
    spacer(),

    h2("Q11: 'How does the system handle Wei's visa sponsorship constraint — technically?'"),
    starBox("STAR Answer", [
      "SITUATION: Wei Zhang needs H-1B or OPT visa sponsorship. Applying to jobs that don't sponsor is wasted effort — and for international students on OPT, missing the 60-day application window by chasing non-sponsoring companies has serious consequences.",
      "",
      "TASK: Ensure that visa-constrained users only see jobs from companies that sponsor, with zero tolerance for false negatives (a non-sponsoring job shown as sponsoring is catastrophic).",
      "",
      "ACTION: The hard filter (matching/filters.py line 107): if needs_visa=True AND sponsors_visa=False → exclude. This runs before scoring. Any job where sponsors_visa is False is excluded entirely — it never appears in results regardless of semantic match or salary. Two edge cases: (1) sponsors_visa is also set to False by default for jobs with missing data. This is intentional — we'd rather miss a job that does sponsor (false negative in filtering) than show a job that doesn't (false positive). The user can always search LinkedIn directly for ambiguous cases. (2) require_full_time is auto-set to True when needs_visa=True, because H-1B and OPT require full-time employment. Contract and freelance roles are excluded even if they claim to sponsor.",
      "",
      "RESULT: For Wei's persona, the visa filter excludes a large portion of the Kaggle corpus (Kaggle's sponsors_visa field is sparse, defaulting to False for most records). The JSearch postings are also excluded for the same reason — JSearch does not reliably return the sponsorship status. The result is that Wei's matches come predominantly from the subset of jobs where sponsors_visa=True was explicitly set, which in our dataset is primarily the JSearch-sourced postings that were manually reviewed. The BGE NDCG@10 for this persona (0.917) reflects this constrained candidate set — the system retrieves semantically correct data engineering roles but some are filtered for missing visa data before scoring.",
    ]),
    spacer(),

    h2("Q12: 'What's the difference between your retrieval step and your ranking step? Why both?'"),
    starBox("STAR Answer", [
      "SITUATION: This is a core architectural question. Many simple matching systems just retrieve and display results — why add a separate ranking step?",
      "",
      "TASK: Explain why retrieval and ranking are different problems that require different solutions.",
      "",
      "ACTION: Retrieval (BGE + ChromaDB ANN) answers 'which jobs are semantically relevant to this profile?' It operates over all 42,786 jobs in milliseconds by using approximate nearest-neighbor search on pre-computed embeddings. It returns the 200 most semantically similar jobs — but 'semantically similar' is a single-axis metric. It cannot natively incorporate salary preference, location preference, skill overlap weight, or visa status. Ranking answers 'of the relevant candidates, which are the best fits given all constraints?' It operates over the top-200 candidates from retrieval. It first applies hard filters (removing dealbreakers). Then it scores remaining candidates on five axes simultaneously: semantic similarity, skill overlap, salary fit, location preference, industry preference. These five components are weighted and combined. Then it diversifies (cap per company/title). This two-stage architecture is the standard in production search and recommendation systems: retrieval is fast and handles scale, ranking is slower but handles multi-factor personalization.",
      "",
      "RESULT: The combination delivers what neither alone can. Retrieval alone would show semantically similar jobs that violate salary constraints or are on-site when the user needs remote. Ranking alone (without retrieval) would require scoring all 42,786 jobs on five dimensions per query — 42,786 × 5 operations per search. With retrieval narrowing to 200 candidates, the scorer only needs 200 × 5 = 1,000 operations. This is why search systems universally use two-stage architectures: retrieve fast, rank precisely.",
    ]),
  ];
}

// ─── Main document builder ─────────────────────────────────────────────────────
async function main() {
  const children = [
    ...coverPage(),
    ...section1(),
    ...section2(),
    ...section3(),
    ...section4(),
    ...section5(),
    ...section6(),
    ...section7(),
    ...section8(),
    ...section9(),
    ...section10(),
    ...section11(),
    ...section12(),
    ...section13(),
    ...section14(),
    ...section15(),
  ];

  const doc = new Document({
    styles: {
      default: {
        document: {
          run: { font: "Arial", size: pt(12), color: BLACK },
        },
      },
      paragraphStyles: [
        {
          id: "Heading1",
          name: "Heading 1",
          basedOn: "Normal",
          next: "Normal",
          quickFormat: true,
          run: { size: pt(16), bold: true, color: NAVY, font: "Arial" },
          paragraph: { spacing: { after: 200 }, outlineLevel: 0 },
        },
        {
          id: "Heading2",
          name: "Heading 2",
          basedOn: "Normal",
          next: "Normal",
          quickFormat: true,
          run: { size: pt(13), bold: true, color: BLUE, font: "Arial" },
          paragraph: { spacing: { before: 200, after: 100 }, outlineLevel: 1 },
        },
        {
          id: "Heading3",
          name: "Heading 3",
          basedOn: "Normal",
          next: "Normal",
          quickFormat: true,
          run: { size: pt(11), bold: true, color: GREY, font: "Arial" },
          paragraph: { spacing: { before: 160, after: 80 }, outlineLevel: 2 },
        },
      ],
    },
    sections: [{
      properties: {
        page: {
          size: { width: convertInchesToTwip(8.5), height: convertInchesToTwip(11) },
          margin: { top: convertInchesToTwip(1), bottom: convertInchesToTwip(1), left: convertInchesToTwip(1), right: convertInchesToTwip(1) },
        },
      },
      headers: {
        default: new Header({
          children: [new Paragraph({
            alignment: AlignmentType.RIGHT,
            children: [new TextRun({
              text: "JobPilot — Project Understanding  ·  BAX-423  ·  Spring 2026",
              size: pt(9), color: GREY, font: "Arial",
            })],
            border: { bottom: { color: GREY, size: 6, style: BorderStyle.SINGLE } },
            spacing: { after: 60 },
          })],
        }),
      },
      footers: {
        default: new Footer({
          children: [new Paragraph({
            alignment: AlignmentType.CENTER,
            children: [
              new TextRun({ text: "Page ", size: pt(9), color: GREY, font: "Arial" }),
              new TextRun({ children: [PageNumber.CURRENT], size: pt(9), color: GREY, font: "Arial" }),
              new TextRun({ text: " of ", size: pt(9), color: GREY, font: "Arial" }),
              new TextRun({ children: [PageNumber.TOTAL_PAGES], size: pt(9), color: GREY, font: "Arial" }),
            ],
          })],
        }),
      },
      children,
    }],
  });

  const buffer = await Packer.toBuffer(doc);
  const outPath = path.join(__dirname, "outputs", "JobPilot_Project_Understanding.docx");
  fs.mkdirSync(path.join(__dirname, "outputs"), { recursive: true });
  fs.writeFileSync(outPath, buffer);
  console.log(`\n✓ Generated: ${outPath}`);
  console.log(`  Size: ${(buffer.length / 1024).toFixed(1)} KB`);
}

main().catch(err => { console.error(err); process.exit(1); });
