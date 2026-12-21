from app.scenarios import BY_ERROR, BY_ID, DOCS, SCENARIOS

REQUIRED_SCENARIO_KEYS = {
    "id",
    "category",
    "severity",
    "title",
    "symptom",
    "error_code",
    "expected_root_cause",
    "remediation",
    "remediation_action",
    "probe",
}
REQUIRED_DOC_KEYS = {"title", "tags", "body"}


def test_has_fifteen_scenarios():
    assert len(SCENARIOS) == 15


def test_unique_ids():
    ids = [s["id"] for s in SCENARIOS]
    assert len(ids) == len(set(ids))


def test_unique_error_codes():
    codes = [s["error_code"] for s in SCENARIOS]
    assert len(codes) == len(set(codes))


def test_unique_remediation_actions():
    actions = [s["remediation_action"] for s in SCENARIOS]
    assert len(actions) == len(set(actions))


def test_by_id_and_by_error_consistency():
    assert len(BY_ID) == len(SCENARIOS)
    assert len(BY_ERROR) == len(SCENARIOS)
    for sc in SCENARIOS:
        assert BY_ID[sc["id"]] is sc
        assert BY_ERROR[sc["error_code"]] is sc


def test_scenario_required_keys_and_nonempty_values():
    for sc in SCENARIOS:
        assert REQUIRED_SCENARIO_KEYS.issubset(sc.keys())
        for key in REQUIRED_SCENARIO_KEYS - {"probe"}:
            assert isinstance(sc[key], str) and sc[key].strip()


def test_scenario_probe_shapes():
    for sc in SCENARIOS:
        probe = sc["probe"]
        assert isinstance(probe, tuple) and len(probe) == 3
        method, path, headers = probe
        assert method in {"GET", "POST"}
        assert isinstance(path, str) and path.startswith("/")
        assert isinstance(headers, dict)


def test_docs_nonempty_with_required_keys():
    assert len(DOCS) > 0
    for doc in DOCS:
        assert REQUIRED_DOC_KEYS.issubset(doc.keys())
        assert isinstance(doc["title"], str) and doc["title"].strip()
        assert isinstance(doc["body"], str) and doc["body"].strip()
        assert isinstance(doc["tags"], list) and len(doc["tags"]) > 0
