"""Deterministic peer-review and synthesis for implemented agent roles."""
from __future__ import annotations


def run_peer_review(agent_results: list[dict]) -> dict:
    """Let completed roles cross-review each other's evidence without silently changing votes."""
    active = [
        item for item in agent_results
        if item.get("status") == "completed" and isinstance(item.get("result"), dict)
        and item["result"].get("vote") in {"WATCH", "WAIT", "REJECT"}
    ]
    reviews = []
    vote_counts: dict[str, int] = {}
    for item in active:
        vote = item["result"]["vote"]
        vote_counts[vote] = vote_counts.get(vote, 0) + 1

    for reviewer in active:
        reviewer_id = reviewer["agent_id"]
        reviewer_vote = reviewer["result"]["vote"]
        for target in active:
            if target["agent_id"] == reviewer_id:
                continue
            target_vote = target["result"]["vote"]
            disagreement = reviewer_vote != target_vote
            reviews.append({
                "reviewer": reviewer_id,
                "reviewed_agent": target["agent_id"],
                "reviewer_vote": reviewer_vote,
                "reviewed_vote": target_vote,
                "disagreement": disagreement,
                "review_note": (
                    "Vote differs; preserve both positions and require evidence-led resolution."
                    if disagreement else
                    "Vote aligns; independently verify the cited evidence and data freshness."
                ),
                "reviewed_evidence": target["result"].get("evidence", []),
            })

    distinct_votes = sorted(vote_counts)
    disagreement_pairs = [
        {
            "agents": [item["reviewer"], item["reviewed_agent"]],
            "votes": [item["reviewer_vote"], item["reviewed_vote"]],
        }
        for item in reviews if item["disagreement"]
    ]
    if not active:
        disposition = "WAIT"
        agreement = "unavailable"
    elif "REJECT" in vote_counts:
        disposition = "REJECT"
        agreement = "unanimous" if len(distinct_votes) == 1 else "disagreement"
    elif "WAIT" in vote_counts or len(distinct_votes) > 1:
        disposition = "WAIT"
        agreement = "unanimous" if len(distinct_votes) == 1 else "disagreement"
    else:
        disposition = "WATCH"
        agreement = "unanimous"

    return {
        "stage": "deterministic_peer_review",
        "review_count": len(reviews),
        "reviews": reviews,
        "vote_counts": vote_counts,
        "agreement": agreement,
        "disagreement_pairs": disagreement_pairs,
        "final_disposition": disposition,
        "votes_changed_by_peer_review": False,
        "limitations": (
            "Peer review is deterministic and rule-based, not free-form autonomous debate. "
            "It surfaces disagreements but does not invent evidence or alter an agent vote."
        ),
    }
