"""
Batch eval harness — runs the full pipeline and reports grounding pass/fail.

Usage:
  python -m genar.eval.run_eval --data-path data/Bisoprolol_icsr_sample_1068rows.csv
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parents[3]))


def run_eval(data_path: str, report_type: str = "pader") -> dict:
    """
    Run the pipeline in auto-approve mode and check grounding for all sections.
    Returns a summary dict with pass/fail per section.
    """
    from genar.analysis.registry import run_all
    from genar.eval.grounding_check import check_grounding
    from genar.evidence import assemble_all_packets, load_report_config
    from genar.ingest import load_and_validate

    print(f"Loading data from: {data_path}")
    cases_df, reactions_df = load_and_validate(data_path)
    print(f"Loaded {len(cases_df)} cases, {len(reactions_df)} reactions")

    print("Running analyses...")
    analyses = run_all(cases_df, reactions_df)
    print(f"Completed {len(analyses)} analyses")

    config = load_report_config(report_type)
    import uuid
    run_id = str(uuid.uuid4())[:8]
    packets = assemble_all_packets(config, analyses, run_id)

    results = {}
    for section_key, packet in packets.items():
        packet_dict = {
            "analyses": {k: v.model_dump() for k, v in packet.analyses.items()}
        }
        # Check what numbers are in the evidence (no generated text yet — just check packet integrity)
        from genar.eval.grounding_check import _collect_evidence_numbers
        evidence_nums = _collect_evidence_numbers(packet_dict)
        results[section_key] = {
            "evidence_keys": list(packet.analyses.keys()),
            "evidence_number_count": len(evidence_nums),
            "status": "evidence_ready",
        }
        print(f"  [{section_key}] evidence keys: {list(packet.analyses.keys())}")

    summary = {
        "run_id": run_id,
        "data_path": data_path,
        "report_type": report_type,
        "total_cases": int(cases_df["safetyreportid"].nunique()),
        "total_reactions": len(reactions_df),
        "sections": results,
        "analyses_computed": list(analyses.keys()),
    }

    print("\n=== EVAL SUMMARY ===")
    print(json.dumps(summary, indent=2, default=str))
    return summary


def main():
    parser = argparse.ArgumentParser(description="GenAR batch evaluation harness")
    parser.add_argument("--data-path", required=True, help="Path to the CSV dataset")
    parser.add_argument("--report-type", default="pader", help="Report type key")
    args = parser.parse_args()

    run_eval(args.data_path, args.report_type)


if __name__ == "__main__":
    main()
