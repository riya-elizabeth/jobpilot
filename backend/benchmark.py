"""
JobPilot Benchmark Script — BAX-423 Final Project
Measures:
  1. BGE vs BM25 — NDCG@10 across 4 personas
  2. Q-Learning — relevance improvement over 0 / 5 / 10 feedback rounds

Run from project root:
    python3 benchmark.py
"""
import json
import math
import os
import sys
from pathlib import Path

# Make sure project root is on path
sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
load_dotenv()

from sentence_transformers import SentenceTransformer
from matching.retrieval import retrieve_bge, retrieve_bm25, get_collection
from matching.filters import apply_hard_filters
from matching.scorer import rank_jobs
from learning.qlearning import process_feedback
from learning.feedback_store import save_weights, load_weights, derive_profile_id

# ── Embed model ──────────────────────────────────────────────────────────────
print("Loading BGE model...")
model = SentenceTransformer("BAAI/bge-small-en-v1.5")

# ── 4 Test Personas ──────────────────────────────────────────────────────────
PERSONAS = [
    {
        "name": "Career Pivoter",
        "profile": {
            "name": "Alex Chen",
            "current_title": "Software Engineer",
            "skills": ["Python", "SQL", "Machine Learning", "scikit-learn", "Statistics"],
            "years_experience": 4,
            "education": "BS Computer Science",
            "target_roles": ["Data Scientist", "ML Engineer"],
            "salary_min": 110000,
            "locations": ["Remote", "San Francisco", "New York"],
            "preferred_industries": ["tech"],
            "excluded_industries": ["defense"],
            "min_company_size": 0,
            "needs_visa": False,
            "exclude_senior": False,
            "exclude_junior": True,
            "require_full_time": False,
            "max_experience_years": 8,
        },
        # Jobs are "relevant" if they match target roles and key skills
        "relevant_keywords": ["data scientist", "machine learning", "ml engineer", "python"],
    },
    {
        "name": "New Grad",
        "profile": {
            "name": "Priya Sharma",
            "current_title": "Student",
            "skills": ["Python", "R", "SQL", "pandas", "NumPy", "Statistics", "Tableau"],
            "years_experience": 0,
            "education": "MS Data Science, UC Davis, 2026",
            "target_roles": ["Data Analyst", "Junior Data Scientist", "Business Analyst"],
            "salary_min": 70000,
            "locations": ["Remote", "Bay Area", "Los Angeles", "Seattle"],
            "preferred_industries": ["tech", "finance"],
            "excluded_industries": ["defense"],
            "min_company_size": 0,
            "needs_visa": False,
            "exclude_senior": True,
            "exclude_junior": False,
            "require_full_time": False,
            "max_experience_years": 3,
        },
        "relevant_keywords": ["data analyst", "analyst", "junior", "entry level", "sql", "python"],
    },
    {
        "name": "Experienced / Niche",
        "profile": {
            "name": "Jordan Lee",
            "current_title": "Senior MLOps Engineer",
            "skills": ["Python", "Kubernetes", "Docker", "MLOps", "Airflow", "Spark", "AWS", "Terraform", "CI/CD"],
            "years_experience": 8,
            "education": "MS Computer Science, Stanford, 2018",
            "target_roles": ["MLOps Engineer", "ML Platform Engineer", "Staff ML Engineer"],
            "salary_min": 160000,
            "locations": ["Remote"],
            "preferred_industries": ["tech"],
            "excluded_industries": ["defense"],
            "min_company_size": 50,
            "needs_visa": False,
            "exclude_senior": False,
            "exclude_junior": True,
            "require_full_time": False,
            "max_experience_years": 15,
        },
        "relevant_keywords": ["mlops", "platform", "infrastructure", "kubernetes", "devops", "pipeline"],
    },
    {
        "name": "International / Visa",
        "profile": {
            "name": "Wei Zhang",
            "current_title": "Data Engineer",
            "skills": ["Python", "Spark", "Kafka", "dbt", "Airflow", "BigQuery", "SQL", "GCP"],
            "years_experience": 3,
            "education": "MS Data Engineering, UT Austin, 2023",
            "target_roles": ["Data Engineer", "Analytics Engineer", "Cloud Data Engineer"],
            "salary_min": 100000,
            "locations": ["Remote", "Austin", "Houston", "Dallas"],
            "preferred_industries": ["tech", "finance"],
            "excluded_industries": ["defense"],
            "min_company_size": 100,
            "needs_visa": True,
            "exclude_senior": False,
            "exclude_junior": False,
            "require_full_time": True,
            "max_experience_years": 7,
        },
        "relevant_keywords": ["data engineer", "spark", "kafka", "airflow", "pipeline", "etl", "visa"],
    },
]


def build_query(profile: dict) -> str:
    roles = " ".join(profile.get("target_roles", []))
    skills = " ".join(profile.get("skills", [])[:10])
    base = f"{roles}. Skills: {skills}"
    if profile.get("needs_visa"):
        base += " Visa sponsorship available, H-1B sponsor, OPT/CPT friendly."
    return base


def is_relevant(job: dict, keywords: list[str]) -> bool:
    """Simple relevance: job title or description contains any keyword."""
    text = (
        job.get("title", "") + " " + job.get("description", "")
    ).lower()
    return any(kw.lower() in text for kw in keywords)


def ndcg_at_k(ranked_jobs: list[dict], relevant_keywords: list[str], k: int = 10) -> float:
    """
    Compute NDCG@k.
    Relevance: binary (1 if job is relevant, 0 otherwise).
    """
    gains = []
    for job in ranked_jobs[:k]:
        gains.append(1.0 if is_relevant(job, relevant_keywords) else 0.0)

    # DCG
    dcg = sum(g / math.log2(i + 2) for i, g in enumerate(gains))

    # Ideal DCG — best possible ordering
    n_relevant = sum(gains)
    ideal_gains = [1.0] * int(n_relevant) + [0.0] * (k - int(n_relevant))
    idcg = sum(g / math.log2(i + 2) for i, g in enumerate(ideal_gains[:k]))

    return dcg / idcg if idcg > 0 else 0.0


# ── Benchmark 1: BGE vs BM25 NDCG@10 ────────────────────────────────────────
print("\n" + "="*60)
print("BENCHMARK 1: BGE vs BM25 — NDCG@10")
print("="*60)

collection = get_collection()
# Load all docs once for BM25 (needed to build the corpus)
print("Loading all job docs from ChromaDB for BM25 corpus...")
all_results = collection.get(include=["metadatas", "documents"], limit=50000)
all_job_docs = []
for i, meta in enumerate(all_results["metadatas"]):
    job = dict(meta)
    job["job_id"] = all_results["ids"][i]
    job["embed_text"] = all_results["documents"][i] if all_results["documents"] else ""
    all_job_docs.append(job)
print(f"  Loaded {len(all_job_docs):,} job docs")

bge_scores = []
bm25_scores = []

for persona in PERSONAS:
    query_text = build_query(persona["profile"])
    query_embedding = model.encode(query_text, normalize_embeddings=True).tolist()

    # BGE retrieval
    bge_jobs = retrieve_bge(query_embedding, n_results=50)
    bge_ndcg = ndcg_at_k(bge_jobs, persona["relevant_keywords"], k=10)
    bge_scores.append(bge_ndcg)

    # BM25 retrieval
    bm25_jobs = retrieve_bm25(query_text, all_job_docs, n_results=50)
    bm25_ndcg = ndcg_at_k(bm25_jobs, persona["relevant_keywords"], k=10)
    bm25_scores.append(bm25_ndcg)

    print(f"\n  Persona: {persona['name']}")
    print(f"    BGE  NDCG@10 = {bge_ndcg:.4f}")
    print(f"    BM25 NDCG@10 = {bm25_ndcg:.4f}")
    print(f"    BGE improvement: {((bge_ndcg - bm25_ndcg) / max(bm25_ndcg, 0.001) * 100):+.1f}%")

avg_bge  = sum(bge_scores)  / len(bge_scores)
avg_bm25 = sum(bm25_scores) / len(bm25_scores)
print(f"\n  AVERAGE BGE  NDCG@10 = {avg_bge:.4f}")
print(f"  AVERAGE BM25 NDCG@10 = {avg_bm25:.4f}")
print(f"  BGE avg improvement:  {((avg_bge - avg_bm25) / max(avg_bm25, 0.001) * 100):+.1f}%")


# ── Benchmark 2: Q-Learning improvement ─────────────────────────────────────
print("\n" + "="*60)
print("BENCHMARK 2: Q-Learning — Relevance Score vs Feedback Rounds (all 4 personas)")
print("="*60)


def avg_relevance(jobs: list[dict], keywords: list[str], top_n: int = 10) -> float:
    """Fraction of top-N jobs that are relevant."""
    top = jobs[:top_n]
    return sum(1 for j in top if is_relevant(j, keywords)) / max(len(top), 1)


DEFAULT_QL_WEIGHTS = {
    "w1_embedding": 0.35,
    "w2_skill": 0.30,
    "w3_salary": 0.15,
    "w4_location": 0.10,
    "w5_industry": 0.10,
}

ql_results = {}  # {persona_name: {"r0": float, 5: float, 10: float}}

for persona in PERSONAS:
    profile = persona["profile"]
    pid = derive_profile_id(profile)
    query_text = build_query(profile)
    query_embedding = model.encode(query_text, normalize_embeddings=True).tolist()

    print(f"\n  Persona: {persona['name']}  (profile_id={pid})")

    # Round 0 — no feedback, default weights
    candidates = retrieve_bge(query_embedding, n_results=100)
    filtered = apply_hard_filters(candidates, profile)
    ranked_r0 = rank_jobs(filtered, profile, DEFAULT_QL_WEIGHTS)
    rel_r0 = avg_relevance(ranked_r0, persona["relevant_keywords"])
    print(f"    Round  0 (no feedback):  relevance@10 = {rel_r0:.2%}")

    persona_results = {"r0": rel_r0}

    for round_num in [5, 10]:
        # Reset this persona's weights to default before each run
        save_weights(DEFAULT_QL_WEIGHTS, pid)
        w = dict(DEFAULT_QL_WEIGHTS)

        for _ in range(round_num):
            cands = retrieve_bge(query_embedding, n_results=100)
            filt = apply_hard_filters(cands, profile)
            ranked = rank_jobs(filt, profile, w)
            for job in ranked[:5]:
                action = "accept" if is_relevant(job, persona["relevant_keywords"]) else "reject"
                w = process_feedback(job, profile, action)

        cands = retrieve_bge(query_embedding, n_results=100)
        filt = apply_hard_filters(cands, profile)
        ranked_final = rank_jobs(filt, profile, w)
        rel = avg_relevance(ranked_final, persona["relevant_keywords"])
        persona_results[round_num] = rel
        print(f"    Round {round_num:<2} ({round_num} feedback acts): relevance@10 = {rel:.2%}  "
              f"weights={{{', '.join(f'{k}: {v:.3f}' for k, v in w.items())}}}")

    ql_results[persona["name"]] = persona_results

# Legacy flat keys for backwards-compatible JSON output (Career Pivoter = PERSONAS[0])
_cp = ql_results[PERSONAS[0]["name"]]
rel_r0 = _cp["r0"]

# ── Summary ──────────────────────────────────────────────────────────────────
print("\n" + "="*60)
print("BENCHMARK SUMMARY (copy into brief.pdf)")
print("="*60)
print(f"\nBGE vs BM25 NDCG@10:")
for i, p in enumerate(PERSONAS):
    print(f"  {p['name']:<30} BGE={bge_scores[i]:.3f}  BM25={bm25_scores[i]:.3f}")
print(f"  {'Average':<30} BGE={avg_bge:.3f}  BM25={avg_bm25:.3f}")
print(f"\nQ-Learning relevance@10 (per persona):")
for pname, pr in ql_results.items():
    print(f"  {pname:<35} R0={pr['r0']:.2%}  R5={pr.get(5, 0):.2%}  R10={pr.get(10, 0):.2%}")

# Save results to JSON for brief.pdf
results = {
    "bge_vs_bm25": [
        {"persona": PERSONAS[i]["name"], "bge": bge_scores[i], "bm25": bm25_scores[i]}
        for i in range(len(PERSONAS))
    ],
    "avg_bge": avg_bge,
    "avg_bm25": avg_bm25,
    "qlearning_r0": rel_r0,
    "qlearning_r5": _cp.get(5),
    "qlearning_r10": _cp.get(10),
    "qlearning_per_persona": {
        pname: {"r0": pr["r0"], "r5": pr.get(5), "r10": pr.get(10)}
        for pname, pr in ql_results.items()
    },
}
with open("benchmark_results.json", "w") as f:
    json.dump(results, f, indent=2)
print("\nResults saved to benchmark_results.json")
