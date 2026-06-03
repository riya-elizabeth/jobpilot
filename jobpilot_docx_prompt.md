# JobPilot — Project Understanding Document (Claude Code Prompt)

Read this entire prompt carefully before writing a single line of code.

---

## Your Task

Read every file in this codebase — all Python files, config files, requirements.txt, 
any data processing scripts, the README, and any notebooks. Then generate a comprehensive 
Word document (.docx) that gives a complete end-to-end understanding of the JobPilot project.

The purpose of this document is demo preparation. The reader needs to be able to walk into 
a 10-minute live demo and confidently answer any technical or non-technical question about 
every decision made in this project. Write it so that someone who built this can re-explain 
it fluently after reading — not just recall facts, but understand the reasoning behind everything.

---

## How to Generate the .docx

Use the `docx` npm library. Install with `npm install -g docx` if not already installed.
Write a JavaScript file, run it with Node, and output `JobPilot_Project_Understanding.docx`
to the outputs directory. Follow all docx-js rules:
- US Letter page size (12240 x 15840 DXA), 1 inch margins
- Use `LevelFormat.BULLET` for all bullet lists — never unicode bullet characters
- Use `ShadingType.CLEAR` for any table shading
- Set both `columnWidths` on tables AND `width` on each cell
- All heading paragraphs use `HeadingLevel.HEADING_1 / HEADING_2 / HEADING_3`
- Include `outlineLevel` on heading styles for TOC compatibility
- Font: Arial throughout, 12pt body

---

## Document Structure

Generate the document with exactly these sections in this order:

---

### Cover Page
- Project name: **JobPilot — Smart Job Matcher & Resume Builder**
- Course: BAX-423 Big Data · Spring 2026 · UC Davis GSM
- Your name, date
- One-line description of the project

---

### 1. Project Overview
- What JobPilot is and what problem it solves (the broken job search problem)
- Who the target users are
- What the system does end-to-end in plain English
- Why this project matters — connect to real pain points a job seeker faces
- What "intelligent job matching" means vs simple keyword search

---

### 2. System Architecture
- A written description of every major component and how they connect
- The full pipeline in order: data ingestion → deduplication → PDF extraction → 
  embedding → retrieval → ranking → adaptive learning → resume generation → UI
- What technology handles each stage and why that technology was chosen
- How data flows from a raw job posting API call all the way to a ranked result 
  displayed on screen
- Describe the architecture as if explaining it to a non-technical interviewer, 
  then again with full technical depth

---

### 3. Data Pipeline — Deep Dive

For each of the following, explain what it does, why it was built this way, 
what alternatives were considered, and what could go wrong:

**3.1 Data Sources**
- Which APIs/datasets were used (Kaggle dataset, Adzuna, JSearch)
- Why these sources specifically
- How many records, what fields, what quality issues existed
- How the Kaggle dataset was preprocessed

**3.2 Streaming Pipeline**
- How new job postings flow into the system in real time
- What streaming framework or approach was used and why
- How the pipeline handles failures or slow APIs

**3.3 Deduplication**
- What deduplication technique was used (e.g. MinHash, exact hash, field matching)
- Why deduplication matters for this use case
- How duplicates were detected across sources with different field formats
- What the false positive/negative tradeoff looks like here

**3.4 Storage**
- How structured job data is stored
- Schema design decisions
- Why this storage approach fits the access patterns

---

### 4. Profile Intake & Skill Extraction

- How resume PDF parsing works — what library, what approach
- What fields are extracted and how reliably
- How skills are normalised and structured for downstream matching
- What happens when the parser fails or returns incomplete data
- How user preferences (salary, location, dealbreakers) are captured and stored
- How the skills multiselect + custom add feature works

---

### 5. Embedding-Based Job Retrieval

**This is a core BAX-423 technique — explain it thoroughly:**

- What embeddings are and why they are better than keyword search for this problem
- What embedding model was used and why (e.g. sentence-transformers, OpenAI embeddings)
- How both job descriptions and user profiles are converted to vectors
- What approximate nearest-neighbour search is and why ANN instead of exact search
- What FAISS is, how it works, and why it was chosen
- Walk through a concrete example: user profile vector → FAISS query → top-K candidates returned
- What the dimensionality of the vectors is and what that means
- What retrieval metric was used to evaluate quality (e.g. recall@K)

---

### 6. Multi-Stage Ranking Pipeline

**This is the second core BAX-423 technique — explain every stage:**

**6.1 Hard Filters**
- What dealbreakers look like in the system
- How salary, location, seniority filters are applied
- What happens to filtered-out jobs

**6.2 Scoring Model**
- What features the scoring model uses
- How semantic match score, skill overlap score, salary fit, and location fit 
  are computed individually
- How the scorer weights combine them into a final score
- Why these weights were chosen / how they were set

**6.3 Re-ranking**
- What re-ranking does on top of the initial score
- How user feedback influences re-ranking over time

**6.4 Evaluation**
- What ranking metric was reported (e.g. NDCG, MRR, Precision@K)
- How it was computed and what the result was
- What the number actually means in plain English

---

### 7. Adaptive Learning from Feedback

**Explain the learning mechanism in full:**

- What signals the system collects (accept / reject / skip)
- What learning algorithm was used (e.g. contextual bandit, online gradient descent, 
  weight updates)
- How a single "accept" click changes future recommendations
- How improvement was measured and demonstrated
- Walk through a concrete before/after example with simulated feedback rounds
- What the limits of this approach are

---

### 8. Resume Generation

- How the tailored resume generator works
- What the LLM prompt strategy is and why it was structured that way
- How the original resume layout is preserved while content is updated
- What "tailoring" actually changes vs what stays the same
- How the PDF is generated to match the original formatting
- How multiple accepted roles produce multiple resumes
- What the preview + edit flow looks like before download

---

### 9. UI & Deployment

- What framework was used (Streamlit) and why
- How the sidebar navigation is structured
- What each page does: Profile Setup, Job Matches, Accepted Jobs, My Resumes, 
  Resume Preview, Market Analytics
- How state is managed across pages using st.session_state
- Where the app is hosted and how deployment was done (Google Cloud)
- What the deploy process looks like

---

### 10. BAX-423 Technique Integration & Benchmarks

For each of the two required techniques, write a full explanation:

- **Technique 1** (embeddings / FAISS): what it is, why chosen, how integrated, 
  benchmark result vs baseline (keyword search), what the number means
- **Technique 2** (ranking / adaptive learning / other): same depth

Include a comparison table: Technique vs Baseline, metric name, baseline score, 
technique score, improvement %.

---

### 11. Test Personas — Pass/Fail Analysis

For each of the four personas (Aisha, Marcus, Priya, Kenji), write:
- Who they are and what makes them challenging
- What the system specifically does to handle their constraints
- Which dealbreakers were enforced and how
- Pass/fail result for each of the 6 core capabilities
- Any edge cases or failures encountered and how they were handled

Format this as a table per persona plus a written paragraph explanation.

---

### 12. Market Analytics

- What aggregate insights are computed from the full dataset
- How top skills, salary distributions, and demand by location are calculated
- What the dashboard shows and how to interpret it during a demo

---

### 13. Limitations & What I'd Do With More Time

Be honest and specific:
- What the system does not handle well
- Known failure modes
- What would be improved with another week
- What production-grade concerns exist (latency, scale, data freshness, bias)

---

### 14. Key Technical Decisions — Decision Log

For each major decision below, write 2–3 paragraphs explaining:
what the decision was, what alternatives were considered, why this choice was made, 
and what the tradeoff was:

1. Choice of embedding model
2. Choice of ANN library (FAISS vs alternatives)
3. Streaming approach for data ingestion
4. Deduplication technique
5. Ranking model design (features and weights)
6. Adaptive learning algorithm choice
7. Resume generation prompt design
8. Hosting platform choice (Google Cloud)
9. Streamlit vs other UI frameworks
10. Kaggle dataset + API combination vs one source only

---

### 15. STAR Format Answers — Demo & Interview Preparation

For each of the following likely questions, write a full STAR-format answer 
(Situation, Task, Action, Result). Each answer should be 200–300 words, 
specific, and use real numbers/outcomes from the project where possible.

Write answers for all of the following:

1. **"Walk me through the most technically challenging part of this project."**
2. **"Why did you choose embeddings over keyword search for matching?"**
3. **"How does your system learn from user feedback? Can you walk me through that?"**
4. **"What would break first if this went to 100,000 users?"**
5. **"How did you ensure the ranking is actually better than random? Show me the numbers."**
6. **"The resume generator — how do you make sure it doesn't hallucinate experience the user doesn't have?"**
7. **"Why Streamlit? What are its limitations for a production product?"**
8. **"How would you improve the deduplication if you had more time?"**
9. **"Walk me through what happens when a user uploads their resume — every step."**
10. **"What was a decision you made that turned out to be wrong, and how did you handle it?"**
11. **"How does the system handle Kenji's visa sponsorship constraint — technically?"**
12. **"What's the difference between your retrieval step and your ranking step? Why both?"**

---

## Formatting Requirements

- Professional, clean layout throughout
- Table of contents at the start (use HeadingLevel styles so it auto-populates)
- Each major section (1–15) starts on a new page
- Sub-sections use Heading 2 / Heading 3
- Use tables where comparisons are made (benchmarks, persona pass/fail)
- Use numbered lists for sequential steps, bullet lists for non-sequential points
- Highlight key terms in bold on first use
- The STAR answers (Section 15) should be visually distinct — use a light blue 
  shaded box or indented block for each answer
- Page numbers in footer
- Header on each page: "JobPilot — Project Understanding · BAX-423 · Spring 2026"
- Total target length: 25–35 pages

---

## Final Instruction

Do not summarise or skip any section. The reader needs complete depth on every topic.
If a particular implementation detail is not clear from the code, note it explicitly 
with "[confirm with codebase]" so the reader knows to verify it.

After generating the file, validate it and confirm the page count.
Output the file as: `JobPilot_Project_Understanding.docx`
