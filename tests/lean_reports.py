"""Synthetic Lake 4.37 report, with no imported backend implementation."""
def report_for(config, reject=None):
    report = {name: {"judgement": "success"} for name in (
        "resolve_dependencies", "build_challenge", "build_solution", "export_challenge",
        "export_solution", "compare_statements", "check_axioms",
    )}
    if reject:
        report[reject]["judgement"] = "failure"
    report["config"] = dict(config, definition_names=None)
    report["kernel_reports"] = {
        name: {"judgement": "skipped" if reject else "success"}
        for name in ("Lean default", "Lean paranoid", "nanoda", "lean4lean", "con-leche", "con-ron")
    }
    return {"version": "0.1.0", "sandboxed": True, "report": report,
            "judgement": "failure" if reject else "accepted"}
