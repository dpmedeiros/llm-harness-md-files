#!/bin/sh
# Tests for links_test.sh, the relative-Markdown-link checker. Run from any directory with:
#   sh tests/links_checker_test.sh
#
# Every scenario runs in its own subshell, inside its own mktemp directory, which it receives as $1. The runner removes
# that directory after the scenario, whatever its outcome. A failed assertion exits the scenario's subshell, so the
# assert_* helpers must only be called from inside a scenario.
#
# A scenario is a function whose definition line starts with given_. The runner refuses to start when it finds none,
# or when a line starting with given_ would not be discovered, so a misnamed scenario cannot be skipped silently.
#
# Fixtures give every document at least one link, so the expected "<M> documents" count does not depend on whether a
# document without links is counted.

set -u
unset CDPATH
LC_ALL=C
export LC_ALL

TEST_FILE=$0
TEST_DIR=$(cd "$(dirname "$0")" && pwd -P)
REPO_ROOT=$(dirname "$TEST_DIR")
CHECKER=$TEST_DIR/links_test.sh
HARNESS=dpmedeiros-llm-harness
SCENARIO_DEFINITION='^given_[a-z0-9_]*() {$'
FENCE='```'
CURRENT_WORKDIR=
PASSED=0
FAILED=0

remove_workdir() {
    if [ -n "$CURRENT_WORKDIR" ]; then
        rm -rf "$CURRENT_WORKDIR"
        CURRENT_WORKDIR=
    fi
}

# Writes each argument after the path as one line of the file, creating the file's directory first.
write_doc() {
    doc_path=$1
    shift

    mkdir -p "$(dirname "$doc_path")"
    printf '%s\n' "$@" >"$doc_path"
}

# Creates the smallest layout the checker accepts: an README.md and an empty harness directory.
make_root() {
    mkdir -p "$1/$HARNESS"
    write_doc "$1/README.md" "# Harness Gate"
}

# Runs a checker script with the given arguments. Sets CHECK_STATUS and CHECK_OUTPUT (stdout and stderr, in write
# order).
run_script() {
    script=$1
    shift

    CHECK_STATUS=0
    CHECK_OUTPUT=$(sh "$script" "$@" 2>&1) || CHECK_STATUS=$?
}

run_checker() {
    run_script "$CHECKER" "$@"
}

indent() {
    sed 's/^/    /'
}

last_line() {
    printf '%s\n' "$1" | tail -n 1
}

count_lines() {
    if [ -z "$1" ]; then
        printf '0\n'
        return
    fi
    printf '%s\n' "$1" | wc -l | tr -d ' '
}

assert_equals() {
    description=$1
    expected=$2
    actual=$3

    if [ "$expected" != "$actual" ]; then
        printf '%s\n  expected: %s\n  actual:   %s\n' "$description" "$expected" "$actual"
        exit 1
    fi
}

assert_status() {
    expected=$1

    if [ "$CHECK_STATUS" != "$expected" ]; then
        printf 'exit status\n  expected: %s\n  actual:   %s\n  output:\n' "$expected" "$CHECK_STATUS"
        printf '%s\n' "$CHECK_OUTPUT" | indent
        exit 1
    fi
}

# Compares the lines before the summary with the expected lines, ignoring order. No arguments means no broken links.
assert_broken_lines() {
    expected=$(printf '%s\n' "$@" | sort)
    actual=$(printf '%s\n' "$CHECK_OUTPUT" | sed '$d' | sort)

    if [ "$expected" != "$actual" ]; then
        printf 'lines before the summary\n  expected:\n'
        printf '%s\n' "$expected" | indent
        printf '  actual:\n'
        printf '%s\n' "$actual" | indent
        exit 1
    fi
}

assert_summary() {
    expected=$1
    actual=$(last_line "$CHECK_OUTPUT")

    if [ "$expected" != "$actual" ]; then
        printf 'last output line\n  expected: %s\n  actual:   %s\n' "$expected" "$actual"
        exit 1
    fi
}

assert_reports_a_summary() {
    case $(last_line "$CHECK_OUTPUT") in
        "Checked "*" relative links in "*" documents: "*" broken.") ;;
        *)
            printf 'last output line is not a summary line\n  output:\n'
            printf '%s\n' "$CHECK_OUTPUT" | indent
            exit 1
            ;;
    esac
}

# A rejected root prints exactly one message and exits 1, so a mistyped root cannot pass.
assert_root_rejected() {
    description=$1

    if [ "$CHECK_STATUS" -ne 1 ] || [ "$(count_lines "$CHECK_OUTPUT")" -ne 1 ]; then
        printf '%s: expected one message line and exit status 1\n  exit status: %s\n  output:\n' \
            "$description" "$CHECK_STATUS"
        printf '%s\n' "$CHECK_OUTPUT" | indent
        exit 1
    fi
}

given_all_links_resolve_when_checked_then_exits_0_and_prints_summary() {
    root=$1/root
    docs=$root/$HARNESS

    # Given documents whose relative links all resolve, at the top level and in a subdirectory
    make_root "$root"
    write_doc "$root/README.md" "See [alpha]($HARNESS/Alpha.md)."
    write_doc "$docs/Alpha.md" "# Alpha" "Next: [beta](sub/Beta.md)."
    write_doc "$docs/sub/Beta.md" "# Beta" "Back to [alpha](../Alpha.md#alpha)." "[agents](../../README.md)"

    # When the checker runs
    run_checker "$root"

    # Then it reports no broken link, prints only the summary and exits 0
    assert_status 0
    assert_broken_lines
    assert_summary "Checked 4 relative links in 3 documents: 0 broken."
}

given_missing_target_file_when_checked_then_prints_file_line_target_and_exits_1() {
    root=$1/root

    # Given an README.md whose third line links to a file that does not exist
    make_root "$root"
    write_doc "$root/README.md" "# Harness Gate" "" "See [gone]($HARNESS/gone.md)."

    # When the checker runs
    run_checker "$root"

    # Then it reports the file, line and target as a missing file and exits 1
    assert_status 1
    assert_broken_lines "README.md:3: $HARNESS/gone.md (missing file)"
    assert_summary "Checked 1 relative links in 1 documents: 1 broken."
}

given_link_in_nested_file_when_checked_then_resolves_relative_to_that_file() {
    root=$1/root
    docs=$root/$HARNESS

    # Given a nested document linking to a sibling that exists only beside it, and to a parent-directory file
    make_root "$root"
    write_doc "$root/README.md" "[top]($HARNESS/Top.md)"
    write_doc "$docs/Top.md" "# Top" "[child](sub/Child.md)"
    write_doc "$docs/sub/Sibling.md" "# Sibling" "[child](Child.md)"
    write_doc "$docs/sub/Child.md" "[sibling](Sibling.md)" "[top](../Top.md)"

    # When the checker runs from a directory that is neither the root nor the nested document's directory
    run_checker "$root"

    # Then every link resolves against the directory of the file containing it
    assert_status 0
    assert_broken_lines
    assert_summary "Checked 5 relative links in 4 documents: 0 broken."
}

given_md_in_nested_subdirectory_when_checked_then_it_is_scanned() {
    root=$1/root
    docs=$root/$HARNESS

    # Given a document four directories below the harness directory, containing a broken link
    make_root "$root"
    write_doc "$root/README.md" "[deep]($HARNESS/a/b/c/Deep.md)"
    write_doc "$docs/a/b/c/Deep.md" "# Deep" "[missing](missing.md)"

    # When the checker runs
    run_checker "$root"

    # Then the broken link is reported with the file's path relative to the root
    assert_status 1
    assert_broken_lines "$HARNESS/a/b/c/Deep.md:2: missing.md (missing file)"
    assert_summary "Checked 2 relative links in 2 documents: 1 broken."
}

given_skill_links_to_shared_guides_when_checked_then_resolves_from_the_skill_directory() {
    root=$1/root

    make_root "$root"
    write_doc "$root/README.md" "[skill](skills/example/SKILL.md)"
    write_doc "$root/skills/example/SKILL.md" "[rules](../../$HARNESS/Guide.md#rules)"
    write_doc "$root/$HARNESS/Guide.md" "# Rules" "[home](../README.md)"

    run_checker "$root"

    assert_status 0
    assert_broken_lines
    assert_summary "Checked 3 relative links in 3 documents: 0 broken."
}

given_broken_links_in_a_skill_and_nested_reference_when_checked_then_reports_both() {
    root=$1/root
    reference=skills/example/references/mode/usage.md
    target=../../../../$HARNESS/Guide.md#gone

    make_root "$root"
    write_doc "$root/README.md" "[guide]($HARNESS/Guide.md)"
    write_doc "$root/$HARNESS/Guide.md" "# Rules" "[home](../README.md)"
    write_doc "$root/skills/example/SKILL.md" "[missing](missing.md)"
    write_doc "$root/$reference" "# Usage" "[old rules]($target)"

    run_checker "$root"

    assert_status 1
    assert_broken_lines \
        "skills/example/SKILL.md:1: missing.md (missing file)" \
        "$reference:2: $target (missing anchor)"
    assert_summary "Checked 4 relative links in 4 documents: 2 broken."
}

given_missing_anchor_in_other_file_when_checked_then_reports_missing_anchor() {
    root=$1/root
    docs=$root/$HARNESS

    # Given a link to an existing file with an anchor that matches none of its headings
    make_root "$root"
    write_doc "$root/README.md" "[alpha]($HARNESS/Alpha.md)"
    write_doc "$docs/Alpha.md" "# Alpha" "[bad](Beta.md#nope)"
    write_doc "$docs/Beta.md" "# Real heading" "[home](Alpha.md)"

    # When the checker runs
    run_checker "$root"

    # Then the link is reported as a missing anchor, with the target as written
    assert_status 1
    assert_broken_lines "$HARNESS/Alpha.md:2: Beta.md#nope (missing anchor)"
    assert_summary "Checked 3 relative links in 3 documents: 1 broken."
}

given_same_file_anchor_matching_heading_when_checked_then_passes() {
    root=$1/root
    docs=$root/$HARNESS

    # Given a document with a heading and a link to that heading's anchor alone
    make_root "$root"
    write_doc "$root/README.md" "[overview]($HARNESS/Overview.md)"
    write_doc "$docs/Overview.md" "# Overview" "Back to the [top](#overview)."

    # When the checker runs
    run_checker "$root"

    # Then the anchor resolves within the same file
    assert_status 0
    assert_broken_lines
    assert_summary "Checked 2 relative links in 2 documents: 0 broken."
}

given_heading_with_punctuation_and_spaces_when_linked_by_github_slug_then_passes() {
    root=$1/root
    docs=$root/$HARNESS

    # Given headings with an ampersand, an apostrophe, a question mark, parentheses, an underscore and a hyphen
    make_root "$root"
    write_doc "$root/README.md" "[slugs]($HARNESS/Slugs.md)"
    write_doc "$docs/Slugs.md" \
        "# A & B" \
        "## What's new? (v2)" \
        "### snake_case and-dash" \
        "[ampersand](#a--b)" \
        "[punctuation](#whats-new-v2)" \
        "[kept characters](#snake_case-and-dash)"

    # When the checker runs
    run_checker "$root"

    # Then each link matches the GitHub slug of its heading
    assert_status 0
    assert_broken_lines
    assert_summary "Checked 4 relative links in 2 documents: 0 broken."
}

given_repeated_heading_when_linked_with_numeric_suffix_then_passes() {
    root=$1/root
    docs=$root/$HARNESS

    # Given three headings with the same text
    make_root "$root"
    write_doc "$root/README.md" "[notes]($HARNESS/Notes.md)"
    write_doc "$docs/Notes.md" \
        "## Notes" "First." \
        "## Notes" "Second." \
        "## Notes" "Third." \
        "[first](#notes)" \
        "[second](#notes-1)" \
        "[third](#notes-2)"

    # When the checker runs
    run_checker "$root"

    # Then the first copy is the plain slug and the later copies get -1 and -2
    assert_status 0
    assert_broken_lines
    assert_summary "Checked 4 relative links in 2 documents: 0 broken."
}

given_heading_inside_fence_when_linked_then_reports_missing_anchor() {
    root=$1/root
    docs=$root/$HARNESS

    # Given a heading that appears only inside a fenced code block, and a link to its slug
    make_root "$root"
    write_doc "$root/README.md" "[doc]($HARNESS/Doc.md)"
    write_doc "$docs/Doc.md" \
        "# Real" \
        "${FENCE}markdown" \
        "# Hidden heading" \
        "$FENCE" \
        "[hidden](#hidden-heading)"

    # When the checker runs
    run_checker "$root"

    # Then the fenced heading is not an anchor
    assert_status 1
    assert_broken_lines "$HARNESS/Doc.md:5: #hidden-heading (missing anchor)"
    assert_summary "Checked 2 relative links in 2 documents: 1 broken."
}

given_http_https_and_mailto_links_when_checked_then_they_are_skipped() {
    root=$1/root

    # Given links with http, https and mailto targets next to one valid relative link
    make_root "$root"
    write_doc "$root/README.md" \
        "[web](http://example.invalid/page.md)" \
        "[secure](https://example.invalid/page.md#missing)" \
        "[mail](mailto:nobody@example.invalid)" \
        "[self](README.md)"

    # When the checker runs
    run_checker "$root"

    # Then only the relative link is checked and nothing is reported broken
    assert_status 0
    assert_broken_lines
    assert_summary "Checked 1 relative links in 1 documents: 0 broken."
}

given_link_in_fenced_block_when_checked_then_it_is_ignored() {
    root=$1/root

    # Given a broken link inside a fenced block that has a language tag, followed by a valid link after the fence
    make_root "$root"
    write_doc "$root/README.md" \
        "# Harness Gate" \
        "${FENCE}sh" \
        "[ghost](ghost.md)" \
        "$FENCE" \
        "[self](README.md)"

    # When the checker runs
    run_checker "$root"

    # Then the fenced link is ignored and the link after the closing fence is checked
    assert_status 0
    assert_broken_lines
    assert_summary "Checked 1 relative links in 1 documents: 0 broken."
}

given_link_in_single_backtick_inline_code_when_checked_then_it_is_ignored() {
    root=$1/root

    # Given a broken link inside inline code, on the same line as a valid link outside it
    make_root "$root"
    write_doc "$root/README.md" 'Write `[ghost](ghost.md)` to link, as in [self](README.md).'

    # When the checker runs
    run_checker "$root"

    # Then the inline-code link is ignored and the other link on the line is still checked
    assert_status 0
    assert_broken_lines
    assert_summary "Checked 1 relative links in 1 documents: 0 broken."
}

given_unclosed_fence_in_one_file_when_next_file_checked_then_its_links_are_still_checked() {
    root=$1/root
    docs=$root/$HARNESS

    # Given two documents that each open a fence and never close it, after a broken link on their first line
    # (the same shape twice, so the second document scanned is hit whichever order the checker reads them in)
    make_root "$root"
    write_doc "$root/README.md" "[first]($HARNESS/First.md)"
    write_doc "$docs/First.md" "[gone](gone-first.md)" "${FENCE}sh" "text"
    write_doc "$docs/Second.md" "[gone](gone-second.md)" "${FENCE}sh" "text"

    # When the checker runs
    run_checker "$root"

    # Then the broken link in each document is reported, so no fence state carried over between documents
    assert_status 1
    assert_broken_lines \
        "$HARNESS/First.md:1: gone-first.md (missing file)" \
        "$HARNESS/Second.md:1: gone-second.md (missing file)"
    assert_summary "Checked 3 relative links in 3 documents: 2 broken."
}

given_several_broken_links_when_checked_then_prints_one_line_each_and_count_in_summary() {
    root=$1/root
    docs=$root/$HARNESS

    # Given two broken links on one line of README.md and a broken anchor in a second document
    make_root "$root"
    write_doc "$root/README.md" "Two bad links: [one](one.md) and [two](two.md)."
    write_doc "$docs/Alpha.md" "# Alpha" "Bad anchor: [three](Beta.md#nope)."
    write_doc "$docs/Beta.md" "# Beta" "Back to [alpha](Alpha.md)."

    # When the checker runs
    run_checker "$root"

    # Then each broken link has its own line and the summary counts all three
    assert_status 1
    assert_broken_lines \
        "README.md:1: one.md (missing file)" \
        "README.md:1: two.md (missing file)" \
        "$HARNESS/Alpha.md:2: Beta.md#nope (missing anchor)"
    assert_summary "Checked 4 relative links in 3 documents: 3 broken."
}

given_root_without_harness_layout_when_checked_then_exits_1() {
    roots=$1/roots

    # Given a root that does not exist, a root that is a file, an empty directory, and directories missing one entry
    mkdir -p "$roots/empty" "$roots/no_readme/$HARNESS" "$roots/no_harness_dir"
    : >"$roots/a_file"
    write_doc "$roots/no_harness_dir/README.md" "# Harness Gate"

    # When the checker runs against each of them
    # Then every run prints one message and exits 1, so a mistyped root cannot pass
    for name in does_not_exist a_file empty no_readme no_harness_dir; do
        run_checker "$roots/$name"
        assert_root_rejected "$name"
    done
}

given_no_root_argument_when_run_from_another_directory_then_checks_the_repository_root() {
    root=$1/root
    decoy=$1/decoy

    # Given a repository whose README.md has one broken link and which holds a copy of the checker in tests/,
    # and a valid, link-clean harness layout in another directory that will be the current directory
    make_root "$root"
    write_doc "$root/README.md" "[gone](gone.md)"
    mkdir -p "$root/tests"
    cp "$CHECKER" "$root/tests/links_test.sh"
    make_root "$decoy"
    write_doc "$decoy/README.md" "[self](README.md)"
    cd "$decoy" || exit 1

    # When the copy runs, by a relative path, with no ROOT argument
    run_script ../root/tests/links_test.sh

    # Then it checks the repository holding the script, not the current directory
    assert_status 1
    assert_broken_lines "README.md:1: gone.md (missing file)"
    assert_summary "Checked 1 relative links in 1 documents: 1 broken."
}

given_text_with_closing_bracket_paren_but_no_link_opener_when_checked_then_it_is_not_reported() {
    root=$1/root

    # Given a line with "](" that has no preceding "[...]" opener, next to one valid link
    make_root "$root"
    write_doc "$root/README.md" \
        "# Harness Gate" \
        "Some text](notalink.md) here" \
        "See [self](README.md)."

    # When the checker runs
    run_checker "$root"

    # Then the stray text is not treated as a link, so it is neither checked nor reported
    assert_status 0
    assert_broken_lines
    assert_summary "Checked 1 relative links in 1 documents: 0 broken."
}

discover_scenarios() {
    grep "$SCENARIO_DEFINITION" "$TEST_FILE" | sed 's/() {$//'
}

# Refuses to run when no scenario is found or when a given_ line would be skipped by discovery.
require_discoverable_scenarios() {
    discovered=$(count_lines "$1")
    starting_with_given=$(grep -c '^given_' "$TEST_FILE")

    if [ "$discovered" -eq 0 ] || [ "$discovered" -ne "$starting_with_given" ]; then
        printf 'discovered %s scenarios but %s lines start with given_\n' "$discovered" "$starting_with_given"
        exit 1
    fi
}

run_scenario() {
    name=$1
    CURRENT_WORKDIR=$(mktemp -d "${TMPDIR:-/tmp}/links-checker-test.XXXXXX") || exit 1

    SCENARIO_STATUS=0
    SCENARIO_OUTPUT=$(cd "$CURRENT_WORKDIR" && "$name" "$CURRENT_WORKDIR" 2>&1) || SCENARIO_STATUS=$?

    remove_workdir
}

record_result() {
    name=$1

    if [ "$SCENARIO_STATUS" -eq 0 ]; then
        printf 'PASS %s\n' "$name"
        PASSED=$((PASSED + 1))
        return
    fi
    printf 'FAIL %s\n' "$name"
    printf '%s\n' "$SCENARIO_OUTPUT" | indent
    FAILED=$((FAILED + 1))
}

run_all_scenarios() {
    for name in $1; do
        run_scenario "$name"
        record_result "$name"
    done
}

trap remove_workdir EXIT
trap 'exit 1' HUP INT TERM

SCENARIOS=$(discover_scenarios)
require_discoverable_scenarios "$SCENARIOS"
run_all_scenarios "$SCENARIOS"

printf '%s passed, %s failed\n' "$PASSED" "$FAILED"
if [ "$FAILED" -gt 0 ]; then
    exit 1
fi
