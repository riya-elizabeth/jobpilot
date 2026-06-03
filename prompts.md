# prompts.md — AI-Assisted Prompts Log

**Project:** JobPilot — BAX-423 Big Data Final Project · Spring 2026
**Author:** Riya Elizabeth · UC Davis GSM

This file documents key prompts used during development where AI assistance (Claude Code / Claude API) shaped design decisions, code structure, or generated significant content.

---

## 1. System Architecture Design

**Prompt (Claude Code):**
> "I'm building a smart job matcher for my BAX-423 final project. I need to: ingest 20–50k jobs from Kaggle + an API, deduplicate, embed, rank them against a user profile using course techniques, and generate tailored resumes. What tech stack would you recommend and why? I need to incorporate at least 2 BAX-423 course techniques that are benchmarkable."

**What it shaped:**
- ChromaDB chosen over FAISS for metadata pre-filtering inside ANN call
- Bloom Filter (Lecture 2) as streaming dedup layer
- Q-Learning (Lecture 8) as the adaptive re-ranking mechanism
- BGE embeddings over OpenAI to stay offline-capable for graders
- GCP Pub/Sub over Kafka (managed, no cluster overhead)
- Single Cloud Run container with supervisord for simplified deployment

---

## 2. Weighted Linear Scorer Formula

**Prompt (Claude Code):**
> "Design a weighted linear scorer for job-to-profile matching. I need 5 components: embedding similarity, skill overlap, salary match, location preference, industry preference. The weights should be updatable by Q-Learning. How should I compute each component?"

**What it shaped:**
- `score = 0.35×embedding_sim + 0.30×skill_overlap + 0.15×salary_score + 0.10×location_score + 0.10×industry_score`
- Salary score: excess above user minimum, saturating at +50%; defaults to 0.5 if unknown
- Location: 1.0 remote/preferred · 0.5 any US · 0.3 other
- Industry: 1.0 preferred · 0.5 neutral · 0.0 excluded

---

## 3. Q-Learning Weight Update (Bellman Equation)

**Prompt (Claude Code):**
> "Implement Q-Learning for adaptive job ranking weights. State = current weights vector (5 dims). Action = accept/reject/skip on a job. The reward should reinforce components that contributed to a good match (accept) and penalize them on reject. Use a simplified Bellman update — not full RL with state-action tables since weights are continuous."

**What it shaped:**
- Bellman update: `w_i += α × reward × contribution_i` where α=0.1, γ=0.9
- Accept reward = +1, reject = −0.5, skip = −0.1
- Contribution per component = component score (how much it contributed to total)
- Weights re-normalised to sum to 1.0 after each update
- Stored in SQLite for persistence across sessions

---

## 4. Resume Generation Prompt (Claude Haiku via API)

**Prompt used in `resume/generator.py` (sent to Claude Haiku):**

```
You are a professional resume writer. Given a candidate profile and a specific job description,
generate a tailored resume that maximises the candidate's fit for this role.

Return ONLY a JSON object with this structure:
{
  "contact_header": { "name": "...", "email": "...", "phone": "...", "location": "..." },
  "summary": "2-3 sentence professional summary tailored to the JD",
  "skills": ["skill1", "skill2", ...],
  "experience": [
    {
      "title": "Job Title",
      "company": "Company",
      "dates": "MMM YYYY – MMM YYYY",
      "bullets": ["achievement 1", "achievement 2", "achievement 3"]
    }
  ],
  "education": [{ "degree": "...", "school": "...", "year": "..." }]
}

Rules:
- Prioritise skills from the JD that the candidate has
- Rewrite bullets to echo JD language where honest
- If original resume PDF is provided, preserve VERBATIM: names, companies, dates, institutions
- Only rewrite bullet points — never fabricate experience
- Keep summary under 60 words
```

**What it shaped:**
- JSON-first response enforced so reportlab can render structured output
- "VERBATIM" preservation rule prevents hallucinated work history
- Bullet rewriting scoped to echo JD language — not fabrication

---

## 5. Hard Filter Logic

**Prompt (Claude Code):**
> "Write 8 hard filters for job matching. Filters are dealbreakers — any violation removes the job entirely before scoring. Filters: salary minimum, location (US-only or remote), years experience (with buffer), company size, visa sponsorship, job type (full-time vs contract), industry exclusion (defense), seniority exclusion (senior/junior toggle)."

**What it shaped:**
- 2-year experience buffer on the upper bound (job needs 10yr, user has 9yr → still shown)
- Regex-based US state code detection for Kaggle format locations (e.g. "Austin, TX")
- `TS/SCI` and `Top Secret` keyword detection for defense industry exclusion
- Visa filter: only active when `profile.needs_visa = True`

---

## 6. Bloom Filter Deduplication

**Prompt (Claude Code):**
> "Implement a Bloom Filter for streaming job deduplication. Key = SHA-256(title + company + location)[:16] — should be stable across scrape runs. Capacity 100,000, target FPR ~1%. Calculate k (number of hash functions). Use a pure-Python bit array, no external Bloom library."

**What it shaped:**
- `k = ceil((m/n) × ln2)` → k=7 for m=958,506 bits, n=100,000
- MurmurHash3 via `mmh3` for independent hash functions
- Key normalisation: lowercase + strip whitespace before hashing
- Prevented ~8,000 near-duplicate Kaggle entries from reaching ChromaDB

---

## 7. Embedding Format

**Prompt (Claude Code):**
> "What text format should I use when embedding job postings with BGE for retrieval? I want the embed to concentrate on role title and skills rather than generic company boilerplate."

**What it shaped:**
- Format: `"[title]. Skills: [skills]. [description[:300]]"`
- Title and skills appear first — BGE attention is front-loaded
- Description truncated to 300 chars to reduce noise from boilerplate (benefits, perks, EEO statements)

---

## 8. NDCG@10 Benchmark Design

**Prompt (Claude Code):**
> "Design a benchmark comparing BGE retrieval vs BM25 baseline across 4 personas. Metric: NDCG@10 with binary relevance. Relevance defined as: job title or description contains any of the persona's relevant keywords. BM25 corpus = all 42k docs loaded from ChromaDB. Show improvement % for each persona and average."

**What it shaped:**
- `benchmark.py` structure: 4 persona profiles, `ndcg_at_k()`, `is_relevant()` functions
- BM25 corpus built from ChromaDB `collection.get()` — ensures same dataset for both methods
- Results saved to `benchmark_results.json` for programmatic use in `generate_brief.py`

---

## 9. UI Redesign Direction

**Prompt (Claude Code — referencing `jobpilot_ui_redesign.md`):**
> "Implement the UI redesign from jobpilot_ui_redesign.md. Keep the 1-per-row job card format (not 3-column grid). Remove all HTML div wrappers around Streamlit widget sections — they produce empty white boxes. Embed card styling directly in the first markdown element of each section."

**What it shaped:**
- Discovered fundamental Streamlit limitation: `st.markdown('<div>')` closes before widget renders
- Solution: inline all card borders/backgrounds in the first `st.markdown()` of each section
- SVG wingmark logo injected directly in sidebar CSS
- Score badge color thresholds: ≥85% green, 70-84% blue, <70% grey

---

## 10. Cloud Run Deployment Architecture

**Prompt (Claude Code):**
> "How should I deploy FastAPI + Streamlit together on GCP Cloud Run? I want a single public URL, not two separate services. FastAPI on port 8000, Streamlit on port 8080, Cloud Run exposes 8080."

**What it shaped:**
- `supervisord` process manager in Docker — starts both processes from one container
- Streamlit proxies API calls to `http://localhost:8000` (internal, no auth needed)
- Cloud Run `--port 8080` exposes Streamlit; FastAPI inaccessible externally (security benefit)
- `min-instances=1` set day before demo to prevent cold start during 1:1 walkthrough

---

*Total AI-assisted prompts: 10 key interactions logged above. Additional minor prompts used for debugging, test writing, and CSS styling are not individually listed.*
