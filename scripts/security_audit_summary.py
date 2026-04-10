"""Build a markdown summary from weekly security scan reports.

This script aggregates the JSON outputs from ``pip-audit`` and ``bandit`` into a
single markdown report that is suitable for GitHub Actions job summaries and
tracking issues.
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Literal, Mapping, Sequence

ScanStatus = Literal["clean", "findings", "error"]
MAX_DETAIL_LINES = 20


@dataclass(frozen=True)
class ScanResult:
    """Represent the parsed outcome of one security scan.

    Attributes:
        name: Human-readable scan name.
        findings: Total number of findings reported by the scan.
        status: High-level scan status.
        details: Human-readable detail lines to include in the markdown report.
    """

    name: str
    findings: int
    status: ScanStatus
    details: tuple[str, ...]


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments.

    Returns:
        argparse.Namespace: Parsed command-line arguments.
    """

    parser = argparse.ArgumentParser(
        description="Summarize security scan JSON reports for GitHub Actions."
    )
    parser.add_argument(
        "--environment-report",
        type=Path,
        required=True,
        help="Path to the pip-audit JSON report for the installed environment.",
    )
    parser.add_argument(
        "--docs-report",
        type=Path,
        required=True,
        help="Path to the pip-audit JSON report for docs/requirements.txt.",
    )
    parser.add_argument(
        "--bandit-report",
        type=Path,
        required=True,
        help="Path to the Bandit JSON report.",
    )
    parser.add_argument(
        "--summary-path",
        type=Path,
        required=True,
        help="Destination path for the generated markdown summary.",
    )
    parser.add_argument(
        "--github-output",
        type=Path,
        help="Optional GitHub Actions output file path.",
    )
    return parser.parse_args()


def load_json_report(path: Path) -> Any:
    """Load a JSON report from disk.

    Args:
        path: Path to the report file.

    Returns:
        Any: Parsed JSON content.

    Raises:
        FileNotFoundError: If the report does not exist.
        json.JSONDecodeError: If the report contains invalid JSON.
    """

    return json.loads(path.read_text(encoding="utf-8"))


def parse_pip_audit_report(name: str, path: Path) -> ScanResult:
    """Parse a ``pip-audit`` JSON report.

    Args:
        name: Human-readable scan name.
        path: Path to the JSON report.

    Returns:
        ScanResult: Parsed scan result.
    """

    try:
        payload = load_json_report(path)
    except FileNotFoundError:
        return ScanResult(
            name=name,
            findings=1,
            status="error",
            details=(f"Report file is missing: `{path.name}`.",),
        )
    except json.JSONDecodeError as error:
        return ScanResult(
            name=name,
            findings=1,
            status="error",
            details=(f"Report file is invalid JSON: `{path.name}` ({error.msg}).",),
        )

    dependencies = extract_pip_audit_dependencies(payload)
    if dependencies is None:
        return ScanResult(
            name=name,
            findings=1,
            status="error",
            details=(f"Unexpected report format in `{path.name}`.",),
        )

    details: list[str] = []
    total_findings = 0
    for dependency in dependencies:
        dependency_name = str(dependency.get("name", "unknown"))
        dependency_version = str(dependency.get("version", "unknown"))
        vulnerabilities = dependency.get("vulns", [])
        if not isinstance(vulnerabilities, list):
            continue

        for vulnerability in vulnerabilities:
            if not isinstance(vulnerability, Mapping):
                continue

            aliases = join_items(vulnerability.get("aliases", []))
            advisory_id = str(vulnerability.get("id", "unknown"))
            fix_versions = join_items(vulnerability.get("fix_versions", []))
            alias_text = aliases or advisory_id
            fix_text = fix_versions or "no fixed version reported"
            details.append(
                f"- `{dependency_name}=={dependency_version}`: "
                f"{alias_text} (fix: {fix_text})"
            )
            total_findings += 1

    if total_findings == 0:
        return ScanResult(
            name=name,
            findings=0,
            status="clean",
            details=("No vulnerabilities detected.",),
        )

    return ScanResult(
        name=name,
        findings=total_findings,
        status="findings",
        details=tuple(details),
    )


def extract_pip_audit_dependencies(payload: Any) -> Sequence[Mapping[str, Any]] | None:
    """Extract dependency entries from a ``pip-audit`` JSON payload.

    Args:
        payload: Parsed JSON payload from ``pip-audit``.

    Returns:
        Sequence[Mapping[str, Any]] | None: Dependency entries when the payload
        matches a supported format, otherwise ``None``.
    """

    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, Mapping)]

    if isinstance(payload, Mapping):
        dependencies = payload.get("dependencies")
        if isinstance(dependencies, list):
            return [item for item in dependencies if isinstance(item, Mapping)]

    return None


def parse_bandit_report(path: Path) -> ScanResult:
    """Parse a Bandit JSON report.

    Args:
        path: Path to the Bandit JSON report.

    Returns:
        ScanResult: Parsed scan result.
    """

    name = "Source code scan (`bandit`)"
    try:
        payload = load_json_report(path)
    except FileNotFoundError:
        return ScanResult(
            name=name,
            findings=1,
            status="error",
            details=(f"Report file is missing: `{path.name}`.",),
        )
    except json.JSONDecodeError as error:
        return ScanResult(
            name=name,
            findings=1,
            status="error",
            details=(f"Report file is invalid JSON: `{path.name}` ({error.msg}).",),
        )

    if not isinstance(payload, Mapping):
        return ScanResult(
            name=name,
            findings=1,
            status="error",
            details=(f"Unexpected report format in `{path.name}`.",),
        )

    errors = payload.get("errors", [])
    results = payload.get("results", [])
    details: list[str] = []

    if isinstance(errors, list):
        for bandit_error in errors:
            details.append(f"- Bandit error: {bandit_error}")

    if isinstance(results, list):
        for item in results:
            if not isinstance(item, Mapping):
                continue

            filename = str(item.get("filename", "unknown"))
            line_number = item.get("line_number", "?")
            test_id = str(item.get("test_id", "unknown"))
            severity = str(item.get("issue_severity", "UNKNOWN"))
            text = str(item.get("issue_text", "No description provided."))
            details.append(
                f"- `{filename}:{line_number}`: {test_id} " f"({severity}) - {text}"
            )

    total_findings = len(details)
    if total_findings == 0:
        return ScanResult(
            name=name,
            findings=0,
            status="clean",
            details=("No Bandit findings detected.",),
        )

    status: ScanStatus = "error" if errors else "findings"
    return ScanResult(
        name=name,
        findings=total_findings,
        status=status,
        details=tuple(details),
    )


def join_items(items: Any) -> str:
    """Join a sequence of values into a comma-separated string.

    Args:
        items: Candidate sequence of values.

    Returns:
        str: Comma-separated text or an empty string.
    """

    if not isinstance(items, Iterable) or isinstance(items, (str, bytes)):
        return ""
    return ", ".join(str(item) for item in items)


def build_summary(scan_results: Sequence[ScanResult]) -> str:
    """Build the markdown summary body.

    Args:
        scan_results: Ordered scan results to include.

    Returns:
        str: Markdown summary text.
    """

    total_findings = sum(result.findings for result in scan_results)
    lines = ["# Weekly security audit", ""]

    run_url = build_run_url()
    if run_url:
        lines.append(f"Latest run: [view workflow run]({run_url})")
        lines.append("")

    lines.extend(
        [
            "## Summary",
            f"- Total findings: {total_findings}",
        ]
    )
    for result in scan_results:
        lines.append(f"- {result.name}: {result.findings} ({result.status})")

    for result in scan_results:
        lines.extend(["", f"## {result.name}"])
        lines.append(status_sentence(result))

        visible_details = result.details[:MAX_DETAIL_LINES]
        lines.extend(visible_details)
        hidden_count = len(result.details) - len(visible_details)
        if hidden_count > 0:
            lines.append(
                f"- ... {hidden_count} additional finding(s) omitted from this summary."
            )

    lines.append("")
    return "\n".join(lines)


def build_run_url() -> str:
    """Build the URL for the current GitHub Actions run, if available.

    Returns:
        str: Actions run URL or an empty string when the relevant environment
        variables are unavailable.
    """

    server_url = os.environ.get("GITHUB_SERVER_URL", "").strip()
    repository = os.environ.get("GITHUB_REPOSITORY", "").strip()
    run_id = os.environ.get("GITHUB_RUN_ID", "").strip()
    if not server_url or not repository or not run_id:
        return ""
    return f"{server_url}/{repository}/actions/runs/{run_id}"


def status_sentence(result: ScanResult) -> str:
    """Convert a scan result into a short status sentence.

    Args:
        result: Scan result to describe.

    Returns:
        str: Human-readable status sentence.
    """

    if result.status == "clean":
        return "Status: clean."
    if result.status == "error":
        return "Status: scan error or incomplete report."
    return "Status: findings detected."


def write_github_outputs(
    github_output: Path | None,
    *,
    has_findings: bool,
    finding_count: int,
) -> None:
    """Write GitHub Actions step outputs.

    Args:
        github_output: Destination output file path, when running in GitHub Actions.
        has_findings: Whether any findings or scan errors were detected.
        finding_count: Total number of findings across all scans.
    """

    if github_output is None:
        return

    with github_output.open("a", encoding="utf-8") as handle:
        handle.write(f"has_findings={'true' if has_findings else 'false'}\n")
        handle.write(f"finding_count={finding_count}\n")


def main() -> int:
    """Run the CLI entrypoint.

    Returns:
        int: Process exit code.
    """

    args = parse_args()
    scan_results = (
        parse_pip_audit_report(
            "Installed environment audit (`pip-audit`)", args.environment_report
        ),
        parse_pip_audit_report(
            "Documentation dependencies audit (`pip-audit`)", args.docs_report
        ),
        parse_bandit_report(args.bandit_report),
    )

    summary = build_summary(scan_results)
    args.summary_path.write_text(summary, encoding="utf-8")

    total_findings = sum(result.findings for result in scan_results)
    has_findings = total_findings > 0
    write_github_outputs(
        args.github_output,
        has_findings=has_findings,
        finding_count=total_findings,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
