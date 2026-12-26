from nick_ai.agents.governance import AgentGovernanceStore


def test_unimplemented_agents_are_not_scored(tmp_path):
    store = AgentGovernanceStore(str(tmp_path / "governance.db"))
    store.record_review("task-1", [{"agent_id": "financial_analyst", "status": "not_implemented"}])
    report = store.report()
    assert report["agents"] == {}
    assert report["policy"]["unimplemented_or_unassigned_agents_are_not_scored"] is True


def test_three_consecutive_failures_trigger_temporary_suspension(tmp_path):
    store = AgentGovernanceStore(str(tmp_path / "governance.db"))
    for index in range(3):
        store.record_review(f"task-{index}", [{
            "agent_id": "hunter", "status": "failed", "error": "invalid_output"
        }])
    report = store.report()
    assert report["agents"]["hunter"]["status"] == "suspended"
    assert report["audit"][-1]["action"] == "temporary_suspend"


def test_successful_agent_is_not_suspended_and_can_be_reinstated(tmp_path):
    store = AgentGovernanceStore(str(tmp_path / "governance.db"))
    for index in range(5):
        store.record_review(f"task-{index}", [{"agent_id": "hunter", "status": "completed"}])
    assert store.report()["agents"]["hunter"]["status"] == "active"


def test_reinstatement_is_audited(tmp_path):
    store = AgentGovernanceStore(str(tmp_path / "governance.db"))
    for index in range(3):
        store.record_review(f"task-{index}", [{"agent_id": "hunter", "status": "failed"}])
    assert store.reinstate("hunter", "Passed supervised retest") is True
    report = store.report()
    assert report["agents"]["hunter"]["status"] == "active"
    assert {item["action"] for item in report["audit"]} == {"temporary_suspend", "reinstate"}
