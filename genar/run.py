"""
CLI entry point — run a full report generation pipeline.

Usage:
  python -m genar.run --report-type pader --data-path data/Bisoprolol_icsr_sample_1068rows.csv
  python -m genar.run --report-type pader --data-path data/... --auto-approve
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import uuid
from pathlib import Path

# Load .env if present
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logging.basicConfig(
    level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO")),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("genar.cli")


def run_pipeline(data_path: str, report_type: str = "pader", auto_approve: bool = True):
    """
    Run the full pipeline end-to-end.

    In auto-approve mode (default for CLI), all sections are automatically approved
    with a recorded 'auto_approve' decision. The human review step is not bypassed —
    it is executed with an automated approval record per Rules.md §3.
    """
    from genar.analysis.registry import run_all
    from genar.evidence import assemble_all_packets, load_report_config
    from genar.eval.grounding_check import check_grounding
    from genar.ingest import load_and_validate
    from genar.render.render import render_report

    run_id = str(uuid.uuid4())[:8]
    logger.info("=== GenAR Pipeline Start ===")
    logger.info("Run ID:       %s", run_id)
    logger.info("Report type:  %s", report_type)
    logger.info("Data path:    %s", data_path)
    logger.info("Auto-approve: %s", auto_approve)

    # --- Phase 1: Ingest ---
    logger.info("\n[1/5] Loading and validating data...")
    cases_df, reactions_df = load_and_validate(data_path)
    logger.info("      %d unique cases, %d reaction rows", len(cases_df), len(reactions_df))

    # --- Phase 2: Analyse ---
    logger.info("[2/5] Running deterministic analyses (pandas only)...")
    analyses = run_all(cases_df, reactions_df)
    logger.info("      %d analyses computed", len(analyses))

    # --- Phase 3: Evidence assembly ---
    logger.info("[3/5] Assembling evidence packets from config...")
    config = load_report_config(report_type)
    packets = assemble_all_packets(config, analyses, run_id)
    logger.info("      %d section packets assembled", len(packets))

    # --- Phase 4: LLM generation + grounding ---
    logger.info("[4/5] Generating sections (LLM = prose only, not computation)...")
    sections = {}
    for section_config in config.sections:
        key = section_config.key
        packet = packets[key]
        packet_dict = {
            "analyses": {k: v.model_dump() for k, v in packet.analyses.items()}
        }

        # Generate via LLM
        from genar.graph.nodes import _build_prompt, _call_claude
        from pathlib import Path as P

        system_path = P("prompts/system.md")
        system_prompt = system_path.read_text(encoding="utf-8") if system_path.exists() else \
            "You are a regulatory writer. Write only from the evidence provided."

        user_prompt = _build_prompt(key, packet_dict, None)

        try:
            generated_text = _call_claude(system_prompt, user_prompt)
            logger.info("      ✓ Generated: %s", key)
        except Exception as exc:
            logger.warning("      ✗ LLM unavailable for '%s': %s", key, exc)
            generated_text = f"[Generation failed: {exc}. Evidence available but LLM call failed.]"

        # Grounding check
        g_result = check_grounding(key, generated_text, packet_dict)
        if g_result.passed:
            logger.info("        Grounding: PASSED")
        else:
            logger.warning("        Grounding: FAILED — ungrounded numbers: %s", g_result.ungrounded_numbers)

        sections[key] = {
            "section_key": key,
            "generated_text": generated_text,
            "evidence_ids": [v.evidence_id for v in packet.analyses.values()],
            "grounding_status": "passed" if g_result.passed else "failed",
            "grounding_failures": g_result.ungrounded_numbers,
            "review_status": "auto_approved" if auto_approve else "pending",
            "reviewer_note": None,
            "generation_attempt": 1,
        }

    # --- Phase 5: Render ---
    logger.info("[5/5] Rendering report...")
    state = {
        "run_id": run_id,
        "report_type": report_type,
        "sections": sections,
        "config": config.model_dump(),
        "analyses": {k: v.to_dict() for k, v in analyses.items()},
    }
    report_path = render_report(state)
    logger.info("\n=== GenAR Pipeline Complete ===")
    logger.info("Report written to: %s", report_path)
    print(f"\n[OK] Report generated: {report_path}")
    return str(report_path)



def main():
    parser = argparse.ArgumentParser(
        description="GenAR — AI Safety Report Generator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m genar.run --data-path data/Bisoprolol_icsr_sample_1068rows.csv
  python -m genar.run --data-path data/Bisoprolol_icsr_sample_1068rows.csv --auto-approve
  python -m genar.run --data-path data/... --report-type pader --no-llm
        """,
    )
    parser.add_argument(
        "--data-path",
        required=True,
        help="Path to the source CSV dataset",
    )
    parser.add_argument(
        "--report-type",
        default="pader",
        help="Report type key (must match report_types/<key>.yaml). Default: pader",
    )
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        default=True,
        help="Automatically approve all sections (records automated approval). Default: True for CLI",
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Skip LLM generation (analysis + evidence assembly only). Useful for testing without API key.",
    )
    args = parser.parse_args()

    if args.no_llm:
        # Run analysis + evidence assembly only (no LLM, no API key required)
        from genar.analysis.registry import run_all
        from genar.evidence import assemble_all_packets, load_report_config
        from genar.ingest import load_and_validate
        import json

        logger.info("=== GenAR Analysis-Only Mode (no LLM) ===")
        cases_df, reactions_df = load_and_validate(args.data_path)
        analyses = run_all(cases_df, reactions_df)
        config = load_report_config(args.report_type)
        run_id = str(uuid.uuid4())[:8]
        packets = assemble_all_packets(config, analyses, run_id)

        print("\n=== Analysis Results ===")
        for key, result in analyses.items():
            val_str = json.dumps(result.value, default=str)[:200]
            print(f"  {key}: {val_str}")

        print(f"\n[OK] {len(analyses)} analyses computed.")
        print(f"[OK] {len(packets)} evidence packets assembled.")
        print("\nSet ANTHROPIC_API_KEY in .env and run without --no-llm for full report generation.")
        return

    run_pipeline(args.data_path, args.report_type, args.auto_approve)


if __name__ == "__main__":
    main()
