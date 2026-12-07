#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

report=static-analysis-report.md
printf '# Фактический отчёт статического анализа и тестирования\n\n' > "$report"
printf 'Дата запуска (UTC): %s.\n\n' "$(date -u '+%Y-%m-%d %H:%M:%S')" >> "$report"

run_check() {
    local title=$1 status
    shift
    printf '## %s\n\n' "$title" | tee -a "$report"
    printf '```text\n' >> "$report"
    printf '$' >> "$report"
    printf ' %q' "$@" >> "$report"
    printf '\n' >> "$report"

    if "$@" 2>&1 | tee -a "$report"; then
        status=0
    else
        status=$?
    fi

    printf '\n```\n\nКод завершения: **%s**.\n\n' "$status" >> "$report"
    return "$status"
}

run_check '1. black' black --check --diff --quiet src tests scripts vulture_whitelist.py vulture_tests_whitelist.py
run_check '2. flake8' flake8 src --extend-ignore=CCR001
run_check '3. flake8-cognitive-complexity' flake8 src --select=CCR001 --max-cognitive-complexity=7
run_check '4. pyrefly' pyrefly check --config pyrefly.toml
run_check '5. vulture' vulture src vulture_whitelist.py
run_check '5.1. vulture (дополнительный анализ tests)' vulture tests vulture_tests_whitelist.py
run_check '6. bandit' bandit -r src
run_check '6.1. bandit (дополнительный анализ tests)' python scripts/check_test_bandit.py
run_check '7. pytest' python -m pytest

printf 'Все проверки успешно завершены в заданном порядке.\n' >> "$report"
