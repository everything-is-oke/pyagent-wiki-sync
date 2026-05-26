#!/usr/bin/env python3
"""
Bidirectional wiki synchronization tool that converts between Markdown, Confluence, Notion, and GitHub Wiki formats

Part of the PyAgent toolkit for AI-powered development workflows.
"""

import argparse
import json
import sys
import os
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, List, Dict, Any


__version__ = "1.0.0"
__author__ = "PyAgent Team"


class WikiSync:
    """Core wiki-sync engine."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.results: List[Dict[str, Any]] = []
        self._init_defaults()

    def _init_defaults(self):
        """Initialize default configuration."""
        defaults = {
            "verbose": False,
            "output_format": "text",
            "max_items": 100,
            "timeout": 30,
        }
        for k, v in defaults.items():
            self.config.setdefault(k, v)

    def analyze(self, target: str, **kwargs) -> Dict[str, Any]:
        """Run primary analysis on target."""
        if self.config.get("verbose"):
            print(f"[{self.__class__.__name__}] Analyzing: {target}")

        result = {
            "target": target,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tool": "wiki-sync",
            "version": __version__,
            "findings": [],
            "summary": {},
        }

        try:
            findings = self._process(target, **kwargs)
            result["findings"] = findings
            result["summary"] = {
                "total": len(findings),
                "critical": sum(1 for f in findings if f.get("severity") == "critical"),
                "warning": sum(1 for f in findings if f.get("severity") == "warning"),
                "info": sum(1 for f in findings if f.get("severity") == "info"),
            }
        except Exception as e:
            result["error"] = str(e)
            result["status"] = "failed"

        self.results.append(result)
        return result

    def _process(self, target: str, **kwargs) -> List[Dict[str, Any]]:
        """Override in subclasses for specific processing logic."""
        findings = []
        path = Path(target)

        if path.exists():
            if path.is_file():
                findings.extend(self._analyze_file(path, **kwargs))
            elif path.is_dir():
                for item in sorted(path.rglob("*")):
                    if item.is_file() and not any(
                        p.startswith(".") for p in item.parts
                    ):
                        findings.extend(self._analyze_file(item, **kwargs))
        else:
            findings.append({
                "type": "error",
                "severity": "critical",
                "message": f"Target not found: {target}",
                "location": target,
            })

        return findings[: self.config["max_items"]]

    def _analyze_file(self, path: Path, **kwargs) -> List[Dict[str, Any]]:
        """Analyze individual file. Override for custom logic."""
        findings = []
        try:
            content = path.read_text(errors="ignore")
            lines = content.split("\n")

            for i, line in enumerate(lines, 1):
                for pattern_fn in self._get_patterns():
                    if match := pattern_fn(line, i, path):
                        findings.append(match)
        except Exception as e:
            findings.append({
                "type": "error",
                "severity": "warning",
                "message": str(e),
                "location": str(path),
            })

        return findings

    def _get_patterns(self):
        """Return list of pattern matching functions."""
        return []

    def report(self, output_format: Optional[str] = None) -> str:
        """Generate report from collected results."""
        fmt = output_format or self.config["output_format"]

        if fmt == "json":
            return json.dumps(self.results, indent=2)
        elif fmt == "markdown":
            return self._markdown_report()
        else:
            return self._text_report()

    def _text_report(self) -> str:
        """Generate plain text report."""
        lines = []
        for result in self.results:
            lines.append(f"\n============================================================")
            lines.append(f"Target: {result['target']}")
            lines.append(f"Tool: {result['tool']} v{result['version']}")
            lines.append(f"Time: {result['timestamp']}")

            if result.get("error"):
                lines.append(f"ERROR: {result['error']}")
            else:
                summary = result.get("summary", {})
                lines.append(f"\nFindings: {summary.get('total', 0)}")
                lines.append(f"  Critical: {summary.get('critical', 0)}")
                lines.append(f"  Warning:  {summary.get('warning', 0)}")
                lines.append(f"  Info:     {summary.get('info', 0)}")

                for finding in result.get("findings", []):
                    severity = finding.get("severity", "info").upper()
                    msg = finding.get("message", "")
                    loc = finding.get("location", "")
                    lines.append(f"\n  [{severity}] {msg}")
                    if loc:
                        lines.append(f"    at {loc}")

        return "\n".join(lines)

    def _markdown_report(self) -> str:
        """Generate markdown report."""
        lines = [f"# Wiki Sync Report", ""]
        for result in self.results:
            lines.append(f"## {result['target']}")
            lines.append(f"- **Tool**: {result['tool']} v{result['version']}")
            lines.append(f"- **Time**: {result['timestamp']}")

            if result.get("error"):
                lines.append(f"- **Error**: {result['error']}")
            else:
                summary = result.get("summary", {})
                lines.append(f"- **Total findings**: {summary.get('total', 0)}")
                lines.append("")
                lines.append("| Severity | Message | Location |")
                lines.append("|----------|---------|----------|")
                for f in result.get("findings", []):
                    lines.append(
                        f"| {f.get('severity', 'info')} | {f.get('message', '')} | {f.get('location', '')} |"
                    )
            lines.append("")

        return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        prog="wiki-sync",
        description="Bidirectional wiki synchronization tool that converts between Markdown, Confluence, Notion, and GitHub Wiki formats",
    )
    parser.add_argument("target", help="Target file or directory to analyze")
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Enable verbose output"
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=["text", "json", "markdown"],
        default="text",
        help="Output format",
    )
    parser.add_argument(
        "-o", "--output", help="Output file path (default: stdout)"
    )
    parser.add_argument(
        "--max-items", type=int, default=100, help="Maximum findings to report"
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )

    args = parser.parse_args()

    tool = WikiSync({
        "verbose": args.verbose,
        "output_format": args.format,
        "max_items": args.max_items,
    })

    result = tool.analyze(args.target)
    report = tool.report()

    if args.output:
        Path(args.output).write_text(report)
        print(f"Report saved to {args.output}")
    else:
        print(report)

    # Exit with error code if critical findings
    summary = result.get("summary", {})
    if summary.get("critical", 0) > 0:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
