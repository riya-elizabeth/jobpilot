"""
Q-Learning adaptive ranking.
Technique from BAX-423 Lecture 8 — Reinforcement Learning.

State: discretized job quality signals → (skill_bucket, salary_bucket, location_match)
Action: which scorer weight to increase (rewards good signals) or decrease (penalizes bad ones)
Reward: +1 accept, -1 reject, 0 skip

Q-update (Bellman equation):
    Q(s,a) ← Q(s,a) + α * [r + γ * max_a' Q(s',a') - Q(s,a)]

The Q-table is persisted in SQLite so learning carries across sessions.
"""
import logging
import random
from typing import Literal

from learning.feedback_store import (
    load_qtable,
    load_weights,
    save_feedback,
    save_qtable_entry,
    save_weights,
)
from matching.scorer import DEFAULT_WEIGHTS

logger = logging.getLogger(__name__)

# Hyperparameters (from Lecture 8 pattern)
LEARNING_RATE = 0.1      # α — how fast we update Q-values
DISCOUNT = 0.9           # γ — how much we value future rewards
EPSILON = 0.1            # ε — exploration rate (10% random actions)
WEIGHT_DELTA = 0.02      # how much to nudge each scorer weight per update
WEIGHT_MIN = 0.05        # floor — no weight goes below this
WEIGHT_MAX = 0.60        # ceiling

Action = Literal[
    "boost_embedding", "boost_skill", "boost_salary", "boost_location", "boost_industry", "boost_experience",
    "decay_embedding", "decay_skill", "decay_salary", "decay_location", "decay_industry", "decay_experience",
    "no_op",
]

ACTIONS: list[str] = [
    "boost_embedding", "boost_skill", "boost_salary", "boost_location", "boost_industry", "boost_experience",
    "decay_embedding", "decay_skill", "decay_salary", "decay_location", "decay_industry", "decay_experience",
    "no_op",
]

WEIGHT_KEYS = ["w1_embedding", "w2_skill", "w3_salary", "w4_location", "w5_industry", "w6_experience"]


def discretize_state(job: dict, profile: dict) -> str:
    """
    Convert job scoring signals to a discrete state key for the Q-table.
    State = (skill_bucket, salary_bucket, location_match, embedding_bucket)

    Buckets keep the state space manageable — same principle as Lecture 8.
    """
    breakdown = job.get("score_breakdown", {})

    # Skill overlap bucket: low / medium / high
    skill = breakdown.get("skill_overlap", 0)
    if skill < 0.4:
        skill_b = "low"
    elif skill < 0.7:
        skill_b = "med"
    else:
        skill_b = "high"

    # Salary bucket: below / meets / exceeds
    salary = breakdown.get("salary_score", 0)
    if salary == 0:
        salary_b = "below"
    elif salary < 0.5:
        salary_b = "meets"
    else:
        salary_b = "exceeds"

    # Location match: yes / no
    loc_b = "yes" if breakdown.get("location_score", 0) >= 1.0 else "no"

    # Semantic match bucket
    emb = breakdown.get("embedding_sim", 0)
    emb_b = "high" if emb >= 0.8 else ("med" if emb >= 0.6 else "low")

    return f"{skill_b}|{salary_b}|{loc_b}|{emb_b}"


def _reward_for_action(action: str) -> float:
    """Reward from +1 accept, -1 reject mapped to weight direction."""
    return 1.0  # caller passes actual reward; this maps action type


def _choose_action(state_key: str, qtable: dict) -> str:
    """ε-greedy action selection — same as Lecture 8 snake agent."""
    if random.random() < EPSILON:
        return random.choice(ACTIONS)
    # Pick action with highest Q-value for this state
    q_vals = {a: qtable.get((state_key, a), 0.0) for a in ACTIONS}
    return max(q_vals, key=q_vals.get)


def _apply_action(weights: dict, action: str) -> dict:
    """Nudge scorer weights based on action. Re-normalize to sum to 1."""
    w = dict(weights)
    action_map = {
        "boost_embedding": "w1_embedding",
        "boost_skill": "w2_skill",
        "boost_salary": "w3_salary",
        "boost_location": "w4_location",
        "boost_industry": "w5_industry",
        "boost_experience": "w6_experience",
        "decay_embedding": "w1_embedding",
        "decay_skill": "w2_skill",
        "decay_salary": "w3_salary",
        "decay_location": "w4_location",
        "decay_industry": "w5_industry",
        "decay_experience": "w6_experience",
    }
    if action == "no_op":
        return w
    key = action_map[action]
    delta = WEIGHT_DELTA if action.startswith("boost") else -WEIGHT_DELTA
    w[key] = max(WEIGHT_MIN, min(WEIGHT_MAX, w[key] + delta))
    # Re-normalize so weights sum to 1
    total = sum(w.values())
    return {k: round(v / total, 4) for k, v in w.items()}


def process_feedback(
    job: dict,
    profile: dict,
    action: Literal["accept", "reject", "skip"],
) -> dict:
    """
    Process user feedback for one job. Update Q-table and scorer weights.

    Returns updated weights dict.
    """
    reward_map = {"accept": 1.0, "reject": -1.0, "skip": 0.0}
    reward = reward_map[action]

    state_key = discretize_state(job, profile)
    qtable = load_qtable()
    weights = load_weights()

    # Choose weight-adjustment action based on reward signal
    if action == "accept":
        # Boost the signal that was strongest for this accepted job
        breakdown = job.get("score_breakdown", {})
        best_signal = max(breakdown, key=breakdown.get) if breakdown else "embedding_sim"
        signal_to_weight = {
            "embedding_sim": "boost_embedding",
            "skill_overlap": "boost_skill",
            "salary_score": "boost_salary",
            "location_score": "boost_location",
            "industry_score": "boost_industry",
            "experience_score": "boost_experience",
        }
        chosen_action = signal_to_weight.get(best_signal, "boost_embedding")
    elif action == "reject":
        # Decay the signal that was strongest (it led us astray)
        breakdown = job.get("score_breakdown", {})
        best_signal = max(breakdown, key=breakdown.get) if breakdown else "embedding_sim"
        signal_to_weight = {
            "embedding_sim": "decay_embedding",
            "skill_overlap": "decay_skill",
            "salary_score": "decay_salary",
            "location_score": "decay_location",
            "industry_score": "decay_industry",
            "experience_score": "decay_experience",
        }
        chosen_action = signal_to_weight.get(best_signal, "decay_embedding")
    else:
        chosen_action = "no_op"

    # Q-table update — Bellman equation (Lecture 8)
    current_q = qtable.get((state_key, chosen_action), 0.0)
    max_next_q = max(
        qtable.get((state_key, a), 0.0) for a in ACTIONS
    )
    new_q = current_q + LEARNING_RATE * (
        reward + DISCOUNT * max_next_q - current_q
    )

    # Persist Q-table entry
    save_qtable_entry(state_key, chosen_action, new_q)

    # Apply weight update
    new_weights = _apply_action(weights, chosen_action)
    save_weights(new_weights)

    # Persist feedback record
    save_feedback(
        job_id=job.get("job_id", "unknown"),
        action=action,
        state_key=state_key,
        reward=reward,
    )

    logger.info(
        f"Q-Learning update: action={action}, state={state_key}, "
        f"chosen={chosen_action}, Q: {current_q:.3f}→{new_q:.3f}"
    )
    return new_weights
