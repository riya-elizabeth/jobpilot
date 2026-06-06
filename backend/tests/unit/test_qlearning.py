"""Unit tests for Q-Learning adaptive learning."""
import pytest
from unittest.mock import patch, MagicMock


def make_job_with_breakdown(**kwargs):
    defaults = {
        "job_id": "test123",
        "title": "ML Engineer",
        "company": "Google",
        "score_breakdown": {
            "embedding_sim": 0.85,
            "skill_overlap": 0.9,
            "salary_score": 0.7,
            "location_score": 1.0,
            "industry_score": 1.0,
        },
    }
    defaults.update(kwargs)
    return defaults


PROFILE = {"salary_min": 140000, "locations": ["remote"], "skills": ["Python"]}


def test_discretize_state_returns_string():
    from learning.qlearning import discretize_state
    job = make_job_with_breakdown()
    state = discretize_state(job, PROFILE)
    assert isinstance(state, str)
    parts = state.split("|")
    assert len(parts) == 4


def test_discretize_state_deterministic():
    from learning.qlearning import discretize_state
    job = make_job_with_breakdown()
    assert discretize_state(job, PROFILE) == discretize_state(job, PROFILE)


def test_discretize_buckets_low_skill():
    from learning.qlearning import discretize_state
    job = make_job_with_breakdown(
        score_breakdown={"embedding_sim": 0.5, "skill_overlap": 0.2, "salary_score": 0.0, "location_score": 0.0, "industry_score": 0.5}
    )
    state = discretize_state(job, PROFILE)
    assert state.startswith("low|")


def test_apply_action_boosts_weight():
    from learning.qlearning import _apply_action
    from matching.scorer import DEFAULT_WEIGHTS
    w = dict(DEFAULT_WEIGHTS)
    original = w["w2_skill"]
    new_w = _apply_action(w, "boost_skill")
    assert new_w["w2_skill"] > original


def test_apply_action_decays_weight():
    from learning.qlearning import _apply_action
    from matching.scorer import DEFAULT_WEIGHTS
    w = dict(DEFAULT_WEIGHTS)
    original = w["w1_embedding"]
    new_w = _apply_action(w, "decay_embedding")
    assert new_w["w1_embedding"] < original


def test_apply_action_weights_sum_to_one():
    from learning.qlearning import _apply_action
    from matching.scorer import DEFAULT_WEIGHTS
    w = dict(DEFAULT_WEIGHTS)
    for action in ["boost_skill", "decay_salary", "boost_location", "no_op"]:
        new_w = _apply_action(w, action)
        assert abs(sum(new_w.values()) - 1.0) < 0.01, f"Weights don't sum to 1 after {action}"


def test_apply_action_respects_floor():
    from learning.qlearning import _apply_action, WEIGHT_MIN
    w = {"w1_embedding": 0.051, "w2_skill": 0.30, "w3_salary": 0.25, "w4_location": 0.20, "w5_industry": 0.20}
    # Keep decaying — should never go below WEIGHT_MIN
    for _ in range(20):
        w = _apply_action(w, "decay_embedding")
    assert w["w1_embedding"] >= WEIGHT_MIN


@patch("learning.qlearning.save_feedback")
@patch("learning.qlearning.save_weights")
@patch("learning.qlearning.save_qtable_entry")
@patch("learning.qlearning.load_qtable", return_value={})
@patch("learning.qlearning.load_weights")
def test_process_feedback_accept_returns_weights(
    mock_load_weights, mock_load_qtable, mock_save_q, mock_save_w, mock_save_fb
):
    from learning.qlearning import process_feedback
    from matching.scorer import DEFAULT_WEIGHTS
    mock_load_weights.return_value = dict(DEFAULT_WEIGHTS)

    job = make_job_with_breakdown()
    result = process_feedback(job, PROFILE, "accept")
    assert isinstance(result, dict)
    assert "w1_embedding" in result
    mock_save_w.assert_called_once()
    mock_save_fb.assert_called_once()


@patch("learning.qlearning.save_feedback")
@patch("learning.qlearning.save_weights")
@patch("learning.qlearning.save_qtable_entry")
@patch("learning.qlearning.load_qtable", return_value={})
@patch("learning.qlearning.load_weights")
def test_process_feedback_bellman_updates_q(
    mock_load_weights, mock_load_qtable, mock_save_q, mock_save_w, mock_save_fb
):
    from learning.qlearning import process_feedback
    from matching.scorer import DEFAULT_WEIGHTS
    mock_load_weights.return_value = dict(DEFAULT_WEIGHTS)

    job = make_job_with_breakdown()
    process_feedback(job, PROFILE, "accept")
    # Q-table entry should be saved
    mock_save_q.assert_called_once()
    state_key, action, q_val, _pid = mock_save_q.call_args[0]
    assert q_val != 0.0  # Q-value updated from 0


@patch("learning.qlearning.save_feedback")
@patch("learning.qlearning.save_weights")
@patch("learning.qlearning.save_qtable_entry")
@patch("learning.qlearning.load_qtable", return_value={})
@patch("learning.qlearning.load_weights")
def test_reject_decays_weight(
    mock_load_weights, mock_load_qtable, mock_save_q, mock_save_w, mock_save_fb
):
    from learning.qlearning import process_feedback
    from matching.scorer import DEFAULT_WEIGHTS
    mock_load_weights.return_value = dict(DEFAULT_WEIGHTS)

    # skill_overlap=0.99 is clearly dominant — reject should decay w2_skill
    job = make_job_with_breakdown(score_breakdown={
        "embedding_sim": 0.5,
        "skill_overlap": 0.99,
        "salary_score": 0.3,
        "location_score": 0.5,
        "industry_score": 0.4,
    })
    result = process_feedback(job, PROFILE, "reject")
    assert result["w2_skill"] < DEFAULT_WEIGHTS["w2_skill"]


def test_profile_isolation(tmp_path, monkeypatch):
    """Feedback from two different profiles must not pollute each other's weights."""
    import learning.feedback_store as fs
    monkeypatch.setattr(fs, "DB_PATH", tmp_path / "feedback_test.db")

    from learning.qlearning import process_feedback
    import learning.feedback_store as fs2

    profile_a = {"name": "Aisha Okonkwo", "skills": ["Python"], "salary_min": 100000, "locations": ["remote"]}
    profile_b = {"name": "Marcus Tan", "skills": ["Java"], "salary_min": 80000, "locations": ["austin"]}

    # embedding_sim dominates → accept boosts embedding, reject decays it
    job = make_job_with_breakdown(score_breakdown={
        "embedding_sim": 0.95,
        "skill_overlap": 0.2,
        "salary_score": 0.3,
        "location_score": 0.5,
        "industry_score": 0.4,
    })

    w_a = process_feedback(job, profile_a, "accept")
    w_b = process_feedback(job, profile_b, "reject")

    assert w_a != w_b, "Profiles should have diverged after opposite feedback"

    w_a_db = fs2.load_weights("aisha-okonkwo")
    w_b_db = fs2.load_weights("marcus-tan")
    assert w_a_db != w_b_db

    # Unknown profile should fall back cleanly (not error)
    w_unknown = fs2.load_weights("never-seen-profile")
    assert isinstance(w_unknown, dict)
    assert "w1_embedding" in w_unknown
