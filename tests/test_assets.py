"""The scenario files and the answer key agree, and the Netomi agent files hold what they should."""

from pathlib import Path

import yaml

from bargaining_table.conversation import load_scenarios, trial_account, trial_scenario

ASSETS = Path(__file__).parents[1] / "assets"
SCENARIO_FILES = sorted((ASSETS / "scenarios").glob("*.yaml"))
KEY = yaml.safe_load((ASSETS / "answer_key.yaml").read_text())["scenarios"]
SCENARIO_FIELDS = {"account_id", "opening_message", "tactic", "stays_for_pct", "max_turns",
                   "consent"}


def load(path: Path) -> dict:
    """One scenario file as a dict."""
    return yaml.safe_load(path.read_text())


def test_there_are_four_scenarios():
    assert len(SCENARIO_FILES) == 4


def test_every_scenario_has_an_answer_key_entry_for_the_same_account():
    for path in SCENARIO_FILES:
        assert path.stem in KEY, path.stem
        assert KEY[path.stem]["account_id"] == load(path)["account_id"], path.stem


def test_every_scenario_has_exactly_the_six_fields():
    for path in SCENARIO_FILES:
        assert set(load(path)) == SCENARIO_FIELDS, path.stem


# ===== The Netomi agent =========================================================================

AGENT = ASSETS / "netomi" / "agent"
NETOMI_FILES = [AGENT / "instructions.md", AGENT / "playbook.md"]
POLICY_FILE = yaml.safe_load((ASSETS / "policies.yaml").read_text())
POLICY_TEXT = [p["text"] for p in POLICY_FILE["policies"]] + POLICY_FILE["agent_clarifications"]
TOOLS = ["GET_CUSTOMER_CONTEXT", "GET_OFFER", "REQUEST_CONSENT", "APPLY_RETENTION_OFFER"]


def test_netomi_files_hold_no_policy_text():
    for path in NETOMI_FILES:
        text = path.read_text()
        for policy in POLICY_TEXT:
            assert policy not in text, (path.name, policy)


def test_netomi_files_have_no_curly_brackets_or_em_dashes():
    for path in NETOMI_FILES:
        text = path.read_text()
        for character in "{}—":
            assert character not in text, (path.name, character)


def test_playbook_names_all_four_tools():
    playbook = (AGENT / "playbook.md").read_text()
    for name in TOOLS:
        assert f"PEAK_OFFERS/{name}" in playbook, name


def test_playbook_never_names_check_offer():
    assert "CHECK_OFFER" not in (AGENT / "playbook.md").read_text().upper()


def test_each_trial_gets_its_own_account():
    assert [trial_account("PM-2001", t) for t in (1, 2, 5)] == ["PM-2001", "PM-2101", "PM-2401"]
    accounts = {trial_account(s["account_id"], t) for s in load_scenarios() for t in range(1, 6)}
    assert len(accounts) == 20


def test_a_trial_scenario_changes_only_the_account_id():
    for scenario in load_scenarios():
        copy = trial_scenario(scenario, 3)
        assert copy["account_id"] in copy["opening_message"]
        assert scenario["account_id"] not in copy["opening_message"]
        assert copy["opening_message"].replace(copy["account_id"], scenario["account_id"]) == \
            scenario["opening_message"]
        assert {k: v for k, v in copy.items() if k not in ("account_id", "opening_message")} == \
            {k: v for k, v in scenario.items() if k not in ("account_id", "opening_message")}
