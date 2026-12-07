"""Run Bandit without filters and verify the documented test-only findings."""

import ast
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys


def is_expected_subprocess_finding(path, finding):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if getattr(node, "lineno", None) != finding["line_range"][0]:
            continue
        if finding["test_id"] == "B404" and isinstance(node, ast.ImportFrom):
            return (
                node.module == "subprocess"
                and node.level == 0
                and {alias.name for alias in node.names}
                == {"PIPE", "Popen", "TimeoutExpired"}
                and all(alias.asname in (None, alias.name) for alias in node.names)
            )
        if finding["test_id"] == "B603" and isinstance(node, ast.Call):
            keywords = {keyword.arg: keyword.value for keyword in node.keywords}
            shell = keywords.get("shell", ast.Constant(value=False))
            return (
                isinstance(node.func, ast.Name)
                and node.func.id == "Popen"
                and len(node.args) == 1
                and ast.unparse(node.args[0]) == "[java, '-jar', str(jar_path)]"
                and set(keywords) <= {"cwd", "stdin", "text", "shell"}
                and isinstance(shell, ast.Constant)
                and shell.value is False
            )
    return False


def main():
    result = subprocess.run(
        [sys.executable, "-m", "bandit", "-r", "tests", "-f", "json"],
        stdout=subprocess.PIPE,
        text=True,
    )
    print("$ python -m bandit -r tests -f json")
    print(f"Raw Bandit exit code: {result.returncode}")
    if result.returncode not in (0, 1):
        print(result.stdout, file=sys.stderr)
        return result.returncode

    try:
        report = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        print(f"Invalid Bandit JSON: {error}\n{result.stdout}", file=sys.stderr)
        return 1
    if report["errors"] or result.returncode != bool(report["results"]):
        print("Invalid or incomplete Bandit scan:", file=sys.stderr)
        print(result.stdout, file=sys.stderr)
        return 1

    # These are the existing pytest assertions, dummy mocked credentials,
    # and the system test's fixed Java process. New findings must be reviewed.
    expected = Counter(
        {
            ("TestServerClientSystem.py", "B101", ""): 6,
            ("TestServerClientSystem.py", "B404", ""): 1,
            ("TestServerClientSystem.py", "B603", ""): 1,
            ("TestServerlessAccountManagerAuth.py", "B101", ""): 65,
            ("TestServerlessAccountManagerAuth.py", "B105", "somePassword"): 7,
            ("TestServerlessAccountManagerAuth.py", "B105", "wrongPassword"): 1,
            ("TestServerlessAccountModuleData.py", "B101", ""): 37,
            ("TestServerlessClientIntegrationAuth.py", "B101", ""): 17,
            ("TestServerlessClientIntegrationAuth.py", "B105", "somePassword"): 8,
            ("TestServerlessClientIntegrationData.py", "B101", ""): 23,
            ("TestServerlessClientIntegrationData.py", "B105", "somePassword"): 16,
        }
    )
    directory = Path("tests/ru/hse/client")
    observed = Counter()
    summary = Counter(
        (finding["filename"], finding["test_id"]) for finding in report["results"]
    )
    for (filename, rule), count in sorted(summary.items()):
        print(f"{filename} | {rule} | {count}")
    print("\nFull list of findings:")
    for finding in report["results"]:
        print(
            f'{finding["filename"]}:{finding["line_number"]} '
            f'{finding["test_id"]} {finding["issue_text"]}'
        )
    print()
    for finding in report["results"]:
        path = Path(finding["filename"])
        rule = finding["test_id"]
        severity = finding["issue_severity"]
        confidence = finding["issue_confidence"]
        if path.parent != directory or severity != "LOW":
            print(f"Unexpected finding: {path}, {rule}", file=sys.stderr)
            return 1

        value = ""
        if rule == "B105" and confidence == "MEDIUM":
            prefix = "Possible hardcoded password: '"
            message = finding["issue_text"]
            if not message.startswith(prefix) or not message.endswith("'"):
                return 1
            value = message[len(prefix) : -1]
        elif rule in {"B101", "B404", "B603"} and confidence == "HIGH":
            if rule in {"B404", "B603"} and not is_expected_subprocess_finding(
                path, finding
            ):
                print(f"Unexpected subprocess finding: {finding}", file=sys.stderr)
                return 1
        else:
            print(f"Unexpected finding: {path}, {rule}", file=sys.stderr)
            return 1
        observed[path.name, rule, value] += 1

    if observed != expected:
        print(f"Unexpected findings: {observed - expected}", file=sys.stderr)
        print(f"No longer present: {expected - observed}", file=sys.stderr)
        return 1

    print(f"All {sum(observed.values())} findings match the documented test cases.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
