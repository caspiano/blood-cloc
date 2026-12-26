"""Require Blood's static safety proofs for selected production operations."""
import json
import os
import subprocess

TARGETS = {
    "bcloc.at": {"StrByte", "int_sub"},
    "bcloc.triple_at": {"StrByte", "int_add"},
    "bcloc.opens_quote": {"StrByte", "int_add", "int_sub"},
    "bcloc.escapes_next": {"StrByte"},
    "bcloc.count_lines": {"shl", "shr", "int_add", "int_sub"},
    "bcloc.classify_line": {"StrByte", "int_add"},
    "bcloc.gap": {"Index", "int_sub"},
    "bcloc.score_row": {"Index", "BufGet", "BufSet", "int_sub"},
    "bcloc.midpoint": {"BufGet", "int_sub"},
    "bcloc.decode": {"BufSlice", "BufGet", "int_add", "int_mul", "int_div"},
    "bcloc.encode_text": {"StrByte", "int_add", "int_sub", "shr"},
    "bcloc.literal_pattern": {"StrByte", "StrSlice", "int_add"},
    "bcloc.definition_for": {"Index", "StrByte", "int_add", "int_sub"},
    "bcloc.filter_lines": {"Index", "int_sub", "int_add"},
    "bcloc.generated_go": {"Index", "int_sub"},
    "bcloc.read_diff_row": {"Index", "int_add"},
    "bcloc.read_row": {"Index", "int_sub", "int_add"},
    "bcloc.read_summary": {"Index"},
    "bcloc.reserve_counts": {"int_sub"},
    "bcloc.object_id": {"StrByte", "int_add"},
}

# Overflow checks on running totals can remain dynamic. All indexed accesses
# in the selected functions must be statically safe.
DYNAMIC_ADDS = {
    "bcloc.classify_line": 3,
    "bcloc.gap": 3,
    "bcloc.score_row": 1,
    "bcloc.midpoint": 1,
}


def check(report):
    definitions = {d["name"]: d for d in report["defs"]}
    if not report["ok"] or report["skipped_fns"] or definitions.keys() != TARGETS.keys():
        raise ValueError(f"incomplete proof report for {list(TARGETS)}")
    for name, required in TARGETS.items():
        sites = definitions[name]["sites"]
        proved = {site["what"] for site in sites if site["proved"]}
        if required - proved:
            raise ValueError(f"{name} missing proofs for {sorted(required - proved)}")
        dynamic = [site for site in sites if not site["proved"]]
        for site in dynamic:
            if site["what"] != "int_add":
                raise ValueError(f"{site['file']}:{site['line']} unproved {site['what']}")
        if len(dynamic) > DYNAMIC_ADDS.get(name, 0):
            raise ValueError(f"{name} has {len(dynamic)} dynamic overflow checks")
        print(f"{name}: {definitions[name]['proved']} proved, {definitions[name]['checked']} dynamic")


if __name__ == "__main__":
    compiler = os.environ.get("BLOOD", "blood")
    check(json.loads(subprocess.check_output(
        [compiler, "--json", "profile", "--prove", *TARGETS], timeout=120)))
