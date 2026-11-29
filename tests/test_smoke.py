def test_project_imports():
    import engine  # noqa: F401
    import games  # noqa: F401
    import generators  # noqa: F401


def test_costs_log_has_header():
    with open("metrics/costs.csv", encoding="utf-8") as handle:
        header = handle.readline().strip()
    assert header == "timestamp,issue_or_pr,role,model,input_tokens,output_tokens,cost_usd"
