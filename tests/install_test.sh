#!/bin/sh
# Tests for install.sh. Run from any directory with: sh tests/install_test.sh
#
# Every scenario runs in its own subshell, inside its own mktemp directory, with HOME pointed at an empty directory
# in that sandbox, so no scenario can reach the real ~/.claude. A failed assertion exits the scenario's subshell, so
# the assert_* helpers must only be called from inside a scenario.
#
# A scenario is a function whose definition line starts with given_. The runner refuses to start when it finds none,
# or when a line starting with given_ would not be discovered, so a misnamed scenario cannot be skipped silently.

unset CDPATH

TEST_FILE=$0
TEST_DIR=$(cd "$(dirname "$0")" && pwd -P)
REPO_ROOT=$(dirname "$TEST_DIR")
INSTALL_SCRIPT=$REPO_ROOT/install.sh
REPO_AGENTS=$REPO_ROOT/AGENTS.md
REPO_HARNESS=$REPO_ROOT/dpmedeiros-llm-harness
SCENARIO_DEFINITION='^given_[a-z0-9_]*() {$'
SKIP_STATUS=77
NL='
'
EXPECTED_ENTRIES="AGENTS.md${NL}CLAUDE.md${NL}dpmedeiros-llm-harness"

# Runs install.sh as a subprocess. Arguments after the workdir are passed to install.sh.
# Sets INSTALL_STATUS and writes the script's output to $workdir/install.out and $workdir/install.err.
run_install() {
    workdir=$1
    shift

    INSTALL_STATUS=0
    sh "$INSTALL_SCRIPT" "$@" >"$workdir/install.out" 2>"$workdir/install.err" || INSTALL_STATUS=$?
}

# Runs install.sh count times in a row. Sets INSTALL_STATUSES to the space-separated exit status of each run.
run_install_repeatedly() {
    count=$1
    shift
    INSTALL_STATUSES=

    while [ "$count" -gt 0 ]; do
        run_install "$@"
        INSTALL_STATUSES=${INSTALL_STATUSES:+$INSTALL_STATUSES }$INSTALL_STATUS
        count=$((count - 1))
    done
}

# Permission bits do not restrict root, so a scenario that relies on a refused write cannot run as root.
skip_when_root() {
    if [ "$(id -u)" -eq 0 ]; then
        printf 'running as root: file permissions are not enforced\n'
        exit "$SKIP_STATUS"
    fi
}

link_target() {
    readlink "$1" 2>/dev/null || true
}

# Lists each entry of a directory with the target it links to, so two directories can be compared.
describe_entries() {
    for name in $(ls -A "$1"); do
        printf '%s -> %s\n' "$name" "$(link_target "$1/$name")"
    done
}

line_count() {
    awk 'END { print NR }' "$1"
}

# Prints the file's exact bytes followed by an x, so command substitution cannot strip trailing newlines.
file_bytes() {
    cat "$1" 2>/dev/null
    printf x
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

assert_file_mentions() {
    description=$1
    file=$2
    text=$3

    if ! grep -F -q -- "$text" "$file"; then
        printf '%s does not mention: %s\n  content of %s:\n' "$description" "$text" "$file"
        sed 's/^/    /' "$file"
        exit 1
    fi
}

assert_absent() {
    if [ -e "$1" ] || [ -L "$1" ]; then
        printf 'expected nothing at %s\n' "$1"
        exit 1
    fi
}

assert_regular_file() {
    if [ ! -f "$1" ] || [ -L "$1" ]; then
        printf 'expected a regular file, not a link, at %s\n' "$1"
        exit 1
    fi
}

# Passes when the file holds exactly the expected bytes, including every newline.
assert_file_bytes() {
    description=$1
    file=$2
    expected=$3
    actual=$(file_bytes "$file")

    if [ "$actual" != "${expected}x" ]; then
        printf '%s\n  expected bytes of %s:\n' "$description" "$file"
        printf '%s' "$expected" | od -An -c
        printf '  actual bytes:\n'
        printf '%s' "${actual%x}" | od -An -c
        exit 1
    fi
}

# Passes when exactly one line of the file is the import, so a rerun never duplicates it.
assert_single_import_line() {
    count=$(grep -c -x -F -- '@AGENTS.md' "$1" 2>/dev/null || true)

    assert_equals "number of @AGENTS.md lines in $1" 1 "$count"
}

# Passes when stdout of the last run has a line that starts with "<word> " and mentions the link path.
assert_reported() {
    workdir=$1
    word=$2
    link=$3

    if ! grep "^$word " "$workdir/install.out" | grep -F -q -- "$link"; then
        printf 'stdout has no "%s" line for %s\n  stdout:\n' "$word" "$link"
        sed 's/^/    /' "$workdir/install.out"
        exit 1
    fi
}

assert_no_line_starting_with() {
    workdir=$1
    word=$2

    if grep -q "^$word " "$workdir/install.out"; then
        printf 'stdout has an unexpected "%s" line:\n' "$word"
        sed 's/^/    /' "$workdir/install.out"
        exit 1
    fi
}

assert_target_holds_only_the_three_entries() {
    assert_equals "target entries" "$EXPECTED_ENTRIES" "$(ls -A "$1")"
}

assert_both_links_point_to_repo() {
    target=$1

    assert_equals "AGENTS.md link target" "$REPO_AGENTS" "$(link_target "$target/AGENTS.md")"
    assert_equals "dpmedeiros-llm-harness link target" "$REPO_HARNESS" "$(link_target "$target/dpmedeiros-llm-harness")"
}

given_empty_target_when_installing_then_links_both_paths_to_absolute_repo_paths() {
    # Given an empty target directory
    workdir=$1
    target=$workdir/target
    mkdir "$target"

    # When installing into it
    run_install "$workdir" "$target"

    # Then both links point at the absolute repo paths
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_both_links_point_to_repo "$target"
}

given_empty_target_when_installing_then_reports_linked_once_per_link() {
    # Given an empty target directory
    workdir=$1
    target=$workdir/target
    mkdir "$target"

    # When installing into it
    run_install "$workdir" "$target"

    # Then stdout has one line per entry and reports each link as linked
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_equals "stdout line count, one per entry" 3 "$(line_count "$workdir/install.out")"
    assert_reported "$workdir" linked "$target/AGENTS.md"
    assert_reported "$workdir" linked "$target/dpmedeiros-llm-harness"
}

given_missing_target_when_installing_then_creates_target_with_both_links() {
    # Given a target directory whose parents do not exist
    workdir=$1
    target=$workdir/missing/parents/target

    # When installing into it
    run_install "$workdir" "$target"

    # Then the directory and both links exist
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_both_links_point_to_repo "$target"
}

given_complete_install_when_installing_again_then_reports_unchanged_and_adds_no_entries() {
    # Given a complete install
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    run_install "$workdir" "$target"
    first_status=$INSTALL_STATUS

    # When installing again
    run_install "$workdir" "$target"

    # Then both runs succeed, both links are reported unchanged and the target gains no entries
    assert_equals "first exit status" 0 "$first_status"
    assert_equals "second exit status" 0 "$INSTALL_STATUS"
    assert_reported "$workdir" unchanged "$target/AGENTS.md"
    assert_reported "$workdir" unchanged "$target/dpmedeiros-llm-harness"
    assert_no_line_starting_with "$workdir" linked
    assert_both_links_point_to_repo "$target"
    assert_target_holds_only_the_three_entries "$target"
}

# Removing and recreating a correct link needs write access to the target directory, so a read-only directory
# exposes it. Directory permissions do not stop root, so this scenario can only fail when run as a normal user.
given_complete_install_in_read_only_target_when_installing_again_then_leaves_links_untouched() {
    # Given a complete install in a directory that is no longer writable
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    run_install "$workdir" "$target"
    trap 'chmod u+w "$target"' EXIT
    chmod u-w "$target"

    # When installing again
    run_install "$workdir" "$target"

    # Then the run succeeds and both links are reported unchanged
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_reported "$workdir" unchanged "$target/AGENTS.md"
    assert_reported "$workdir" unchanged "$target/dpmedeiros-llm-harness"
    assert_both_links_point_to_repo "$target"
}

given_correct_agents_link_and_missing_harness_link_when_installing_then_reports_unchanged_and_linked() {
    # Given a correct AGENTS.md link and no harness link
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    ln -s "$REPO_AGENTS" "$target/AGENTS.md"

    # When installing
    run_install "$workdir" "$target"

    # Then AGENTS.md is reported unchanged and the harness link is created
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_reported "$workdir" unchanged "$target/AGENTS.md"
    assert_reported "$workdir" linked "$target/dpmedeiros-llm-harness"
    assert_both_links_point_to_repo "$target"
}

given_refused_install_after_the_real_file_is_removed_when_installing_then_completes_both_links() {
    # Given an install refused because of a real AGENTS.md, which has since been removed
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    printf 'my own notes\n' >"$target/AGENTS.md"
    run_install "$workdir" "$target"
    rm "$target/AGENTS.md"

    # When installing again
    run_install "$workdir" "$target"

    # Then the install completes with both links
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_both_links_point_to_repo "$target"
}

given_empty_target_when_installing_three_times_then_final_state_matches_a_single_run() {
    # Given one target installed once and an empty second target
    workdir=$1
    once=$workdir/once
    thrice=$workdir/thrice
    mkdir "$once" "$thrice"
    run_install "$workdir" "$once"

    # When installing into the second target three times in a row
    run_install_repeatedly 3 "$workdir" "$thrice"

    # Then every run succeeds and the second target matches the first
    assert_equals "exit statuses" "0 0 0" "$INSTALL_STATUSES"
    assert_both_links_point_to_repo "$thrice"
    assert_equals "entries after three runs" "$(describe_entries "$once")" "$(describe_entries "$thrice")"
}

given_empty_target_when_installing_then_creates_claude_md_with_the_agents_import() {
    # Given an empty target directory
    workdir=$1
    target=$workdir/target
    mkdir "$target"

    # When installing into it
    run_install "$workdir" "$target"

    # Then CLAUDE.md is a regular file holding exactly the import, reported as created
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_regular_file "$target/CLAUDE.md"
    assert_file_bytes "CLAUDE.md content" "$target/CLAUDE.md" "@AGENTS.md$NL"
    assert_reported "$workdir" created "$target/CLAUDE.md"
}

given_complete_install_when_installing_again_then_claude_md_is_unchanged_with_one_import() {
    # Given a complete install
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    run_install "$workdir" "$target"
    first_status=$INSTALL_STATUS

    # When installing again
    run_install "$workdir" "$target"

    # Then CLAUDE.md is reported unchanged and still holds exactly one import
    assert_equals "first exit status" 0 "$first_status"
    assert_equals "second exit status" 0 "$INSTALL_STATUS"
    assert_reported "$workdir" unchanged "$target/CLAUDE.md"
    assert_file_bytes "CLAUDE.md content" "$target/CLAUDE.md" "@AGENTS.md$NL"
}

given_claude_md_ending_with_a_newline_when_installing_then_appends_the_import_and_reports_updated() {
    # Given a CLAUDE.md with notes that ends with a newline
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    printf 'my notes\n' >"$target/CLAUDE.md"

    # When installing
    run_install "$workdir" "$target"

    # Then the notes are kept, the import follows them and the file is reported as updated
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_reported "$workdir" updated "$target/CLAUDE.md"
    assert_equals "CLAUDE.md lines" "my notes${NL}@AGENTS.md" "$(cat "$target/CLAUDE.md")"
}

given_claude_md_without_a_trailing_newline_when_installing_then_puts_the_import_on_its_own_line() {
    # Given a CLAUDE.md with notes and no trailing newline
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    printf 'my notes' >"$target/CLAUDE.md"

    # When installing
    run_install "$workdir" "$target"

    # Then the import lands on its own line after the notes
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_equals "CLAUDE.md lines" "my notes${NL}@AGENTS.md" "$(cat "$target/CLAUDE.md")"
}

given_claude_md_with_the_import_among_other_lines_when_installing_then_it_is_unchanged() {
    # Given a CLAUDE.md that already has the import line among other lines
    workdir=$1
    target=$workdir/target
    original="# My rules${NL}@AGENTS.md${NL}Be brief.${NL}"
    mkdir "$target"
    printf '%s' "$original" >"$target/CLAUDE.md"

    # When installing
    run_install "$workdir" "$target"

    # Then the file is reported unchanged and keeps its exact bytes
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_reported "$workdir" unchanged "$target/CLAUDE.md"
    assert_file_bytes "CLAUDE.md content" "$target/CLAUDE.md" "$original"
}

given_claude_md_ending_with_the_import_and_no_newline_when_installing_then_it_is_unchanged() {
    # Given a CLAUDE.md whose last line is the import, with no trailing newline
    workdir=$1
    target=$workdir/target
    original="# My rules${NL}@AGENTS.md"
    mkdir "$target"
    printf '%s' "$original" >"$target/CLAUDE.md"

    # When installing
    run_install "$workdir" "$target"

    # Then the file is reported unchanged and keeps its exact bytes
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_reported "$workdir" unchanged "$target/CLAUDE.md"
    assert_file_bytes "CLAUDE.md content" "$target/CLAUDE.md" "$original"
}

given_claude_md_with_only_similar_lines_when_installing_then_appends_the_import() {
    # Given a CLAUDE.md whose lines resemble the import but none is exactly it
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    printf '%s' "# @AGENTS.md${NL}@AGENTS.md.old${NL} @AGENTS.md${NL}" >"$target/CLAUDE.md"

    # When installing
    run_install "$workdir" "$target"

    # Then the import is appended and the file is reported as updated
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_reported "$workdir" updated "$target/CLAUDE.md"
    assert_equals "CLAUDE.md lines" "# @AGENTS.md${NL}@AGENTS.md.old${NL} @AGENTS.md${NL}@AGENTS.md" \
        "$(cat "$target/CLAUDE.md")"
}

given_claude_md_with_notes_when_installing_three_times_then_final_state_matches_a_single_run() {
    # Given two targets that each hold a CLAUDE.md with notes, one of them installed once
    workdir=$1
    once=$workdir/once
    thrice=$workdir/thrice
    mkdir "$once" "$thrice"
    printf 'my notes\n' >"$once/CLAUDE.md"
    printf 'my notes\n' >"$thrice/CLAUDE.md"
    run_install "$workdir" "$once"

    # When installing into the other target three times in a row
    run_install_repeatedly 3 "$workdir" "$thrice"

    # Then every run succeeds, the import appears once and the state matches the single run
    assert_equals "exit statuses" "0 0 0" "$INSTALL_STATUSES"
    assert_single_import_line "$thrice/CLAUDE.md"
    assert_equals "entries after three runs" "$(describe_entries "$once")" "$(describe_entries "$thrice")"
    assert_equals "CLAUDE.md after three runs" "$(file_bytes "$once/CLAUDE.md")" "$(file_bytes "$thrice/CLAUDE.md")"
}

given_stale_symlink_at_agents_when_installing_then_it_is_replaced() {
    # Given an AGENTS.md symlink that points at another file
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    printf 'old\n' >"$workdir/old-agents.md"
    ln -s "$workdir/old-agents.md" "$target/AGENTS.md"

    # When installing
    run_install "$workdir" "$target"

    # Then both links point at the repo
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_both_links_point_to_repo "$target"
}

given_dangling_symlink_at_harness_when_installing_then_it_is_replaced() {
    # Given a dangling symlink at dpmedeiros-llm-harness
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    ln -s "$workdir/does-not-exist" "$target/dpmedeiros-llm-harness"

    # When installing
    run_install "$workdir" "$target"

    # Then both links point at the repo
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_both_links_point_to_repo "$target"
}

given_symlink_to_other_directory_at_harness_when_installing_then_link_is_replaced_and_directory_untouched() {
    # Given a dpmedeiros-llm-harness symlink that points at another directory
    workdir=$1
    target=$workdir/target
    other=$workdir/other
    mkdir "$target" "$other"
    printf 'keep me\n' >"$other/notes.md"
    ln -s "$other" "$target/dpmedeiros-llm-harness"

    # When installing
    run_install "$workdir" "$target"

    # Then both links point at the repo and the other directory gains no entry
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_both_links_point_to_repo "$target"
    assert_equals "entries of the old link target" "notes.md" "$(ls -A "$other")"
}

given_real_file_at_agents_when_installing_then_refuses_and_changes_nothing() {
    # Given a real file at AGENTS.md
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    printf 'my own notes\n' >"$target/AGENTS.md"

    # When installing
    run_install "$workdir" "$target"

    # Then the install is refused, names the path, and creates nothing else
    assert_equals "exit status" 1 "$INSTALL_STATUS"
    assert_equals "AGENTS.md content" "my own notes" "$(cat "$target/AGENTS.md")"
    assert_file_mentions "stderr" "$workdir/install.err" "$target/AGENTS.md"
    assert_absent "$target/dpmedeiros-llm-harness"
    assert_absent "$target/CLAUDE.md"
}

given_real_directory_at_harness_when_installing_then_refuses_and_changes_nothing() {
    # Given a real directory with a file at dpmedeiros-llm-harness
    workdir=$1
    target=$workdir/target
    mkdir -p "$target/dpmedeiros-llm-harness"
    printf 'keep me\n' >"$target/dpmedeiros-llm-harness/notes.md"

    # When installing
    run_install "$workdir" "$target"

    # Then the install is refused, names the path, keeps the directory and creates nothing else
    assert_equals "exit status" 1 "$INSTALL_STATUS"
    assert_equals "directory entries" "notes.md" "$(ls -A "$target/dpmedeiros-llm-harness")"
    assert_equals "notes.md content" "keep me" "$(cat "$target/dpmedeiros-llm-harness/notes.md")"
    assert_file_mentions "stderr" "$workdir/install.err" "$target/dpmedeiros-llm-harness"
    assert_absent "$target/AGENTS.md"
    assert_absent "$target/CLAUDE.md"
}

given_real_file_at_agents_and_claude_md_without_import_when_installing_then_claude_md_is_untouched() {
    # Given a real file at AGENTS.md and a CLAUDE.md that lacks the import
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    printf 'my own notes\n' >"$target/AGENTS.md"
    printf 'my rules\n' >"$target/CLAUDE.md"

    # When installing
    run_install "$workdir" "$target"

    # Then the install is refused and CLAUDE.md keeps its exact bytes
    assert_equals "exit status" 1 "$INSTALL_STATUS"
    assert_file_bytes "CLAUDE.md content" "$target/CLAUDE.md" "my rules$NL"
}

given_real_directory_at_claude_md_when_installing_then_refuses_and_changes_nothing() {
    # Given a real directory with a file at CLAUDE.md
    workdir=$1
    target=$workdir/target
    mkdir -p "$target/CLAUDE.md"
    printf 'keep me\n' >"$target/CLAUDE.md/notes.md"

    # When installing
    run_install "$workdir" "$target"

    # Then the install is refused, names the path, keeps the directory and creates no link
    assert_equals "exit status" 1 "$INSTALL_STATUS"
    assert_equals "directory entries" "notes.md" "$(ls -A "$target/CLAUDE.md")"
    assert_file_mentions "stderr" "$workdir/install.err" "$target/CLAUDE.md"
    assert_absent "$target/AGENTS.md"
    assert_absent "$target/dpmedeiros-llm-harness"
}

given_symlink_to_existing_file_at_claude_md_when_installing_then_refuses_and_changes_nothing() {
    # Given CLAUDE.md as a symlink to an existing file, and a stale AGENTS.md link
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    printf 'my rules\n' >"$workdir/real-claude.md"
    printf 'old\n' >"$workdir/old-agents.md"
    ln -s "$workdir/real-claude.md" "$target/CLAUDE.md"
    ln -s "$workdir/old-agents.md" "$target/AGENTS.md"

    # When installing
    run_install "$workdir" "$target"

    # Then the install is refused, names the path and changes no link and no file
    assert_equals "exit status" 1 "$INSTALL_STATUS"
    assert_file_mentions "stderr" "$workdir/install.err" "$target/CLAUDE.md"
    assert_file_bytes "file behind the CLAUDE.md link" "$workdir/real-claude.md" "my rules$NL"
    assert_equals "CLAUDE.md link target" "$workdir/real-claude.md" "$(link_target "$target/CLAUDE.md")"
    assert_equals "AGENTS.md link target" "$workdir/old-agents.md" "$(link_target "$target/AGENTS.md")"
    assert_absent "$target/dpmedeiros-llm-harness"
}

given_dangling_symlink_at_claude_md_when_installing_then_refuses_and_creates_nothing() {
    # Given CLAUDE.md as a dangling symlink
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    ln -s "$workdir/missing-claude.md" "$target/CLAUDE.md"

    # When installing
    run_install "$workdir" "$target"

    # Then the install is refused, names the path, creates nothing behind the link and creates no link
    assert_equals "exit status" 1 "$INSTALL_STATUS"
    assert_file_mentions "stderr" "$workdir/install.err" "$target/CLAUDE.md"
    assert_absent "$workdir/missing-claude.md"
    assert_equals "CLAUDE.md link target" "$workdir/missing-claude.md" "$(link_target "$target/CLAUDE.md")"
    assert_absent "$target/AGENTS.md"
    assert_absent "$target/dpmedeiros-llm-harness"
}

# File permissions do not stop root, which would append to the file, so this scenario is skipped when run as root.
given_read_only_claude_md_without_the_import_when_installing_then_refuses_and_changes_nothing() {
    # Given a CLAUDE.md that lacks the import and is not writable
    skip_when_root
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    printf 'my rules\n' >"$target/CLAUDE.md"
    chmod u-w "$target/CLAUDE.md"

    # When installing
    run_install "$workdir" "$target"

    # Then the install is refused, names the path, leaves the file alone and creates no link
    assert_equals "exit status" 1 "$INSTALL_STATUS"
    assert_file_mentions "stderr" "$workdir/install.err" "$target/CLAUDE.md"
    assert_file_bytes "CLAUDE.md content" "$target/CLAUDE.md" "my rules$NL"
    assert_absent "$target/AGENTS.md"
    assert_absent "$target/dpmedeiros-llm-harness"
}

# Rewriting an unchanged CLAUDE.md needs write access to it, so a read-only file exposes that. File permissions do
# not stop root, so this scenario can only fail when run as a normal user.
given_complete_install_with_read_only_claude_md_when_installing_again_then_it_is_unchanged() {
    # Given a complete install whose CLAUDE.md is no longer writable
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    run_install "$workdir" "$target"
    chmod u-w "$target/CLAUDE.md"

    # When installing again
    run_install "$workdir" "$target"

    # Then the run succeeds and CLAUDE.md is reported unchanged with its content intact
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_reported "$workdir" unchanged "$target/CLAUDE.md"
    assert_file_bytes "CLAUDE.md content" "$target/CLAUDE.md" "@AGENTS.md$NL"
}

given_refused_install_after_the_claude_md_symlink_is_removed_when_installing_then_completes_the_install() {
    # Given an install refused because CLAUDE.md was a symlink, which has since been removed
    workdir=$1
    target=$workdir/target
    mkdir "$target"
    printf 'my rules\n' >"$workdir/real-claude.md"
    ln -s "$workdir/real-claude.md" "$target/CLAUDE.md"
    run_install "$workdir" "$target"
    first_status=$INSTALL_STATUS
    rm "$target/CLAUDE.md"

    # When installing again
    run_install "$workdir" "$target"

    # Then the first run was a refusal and the second creates both links and CLAUDE.md
    assert_equals "first exit status, a refusal" 1 "$first_status"
    assert_equals "second exit status" 0 "$INSTALL_STATUS"
    assert_reported "$workdir" linked "$target/AGENTS.md"
    assert_reported "$workdir" linked "$target/dpmedeiros-llm-harness"
    assert_reported "$workdir" created "$target/CLAUDE.md"
    assert_both_links_point_to_repo "$target"
    assert_regular_file "$target/CLAUDE.md"
    assert_file_bytes "CLAUDE.md content" "$target/CLAUDE.md" "@AGENTS.md$NL"
    assert_file_bytes "file behind the removed link" "$workdir/real-claude.md" "my rules$NL"
}

given_home_without_target_argument_when_installing_then_links_under_home_claude() {
    # Given HOME as the empty sandbox directory exported by execute_isolated
    workdir=$1

    # When installing without a target argument
    run_install "$workdir"

    # Then the links appear under $HOME/.claude
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_both_links_point_to_repo "$HOME/.claude"
}

given_unrelated_working_directory_when_installing_then_links_to_repo_paths() {
    # Given a working directory unrelated to the repo
    workdir=$1
    target=$workdir/target
    mkdir "$target" "$workdir/elsewhere"
    cd "$workdir/elsewhere"

    # When installing from there
    run_install "$workdir" "$target"

    # Then both links still point at the repo's own paths
    assert_equals "exit status" 0 "$INSTALL_STATUS"
    assert_both_links_point_to_repo "$target"
}

# Exits with a message when a scenario would be skipped silently: a definition line that starts with given_ but does
# not match SCENARIO_DEFINITION, or no scenario at all.
require_every_scenario_discovered() {
    scenarios=$1
    undiscovered=$2

    if [ -n "$undiscovered" ]; then
        printf 'ERROR: these definitions would be skipped, rename them to match %s:\n%s\n' \
            "$SCENARIO_DEFINITION" "$undiscovered" >&2
        exit 1
    fi

    if [ -z "$scenarios" ]; then
        printf 'ERROR: no scenarios found in %s\n' "$TEST_FILE" >&2
        exit 1
    fi
}

# Runs one scenario in a subshell so its cd, HOME and shell options cannot leak into the next one.
# Everything the scenario prints is kept in $workdir/scenario.log. set -e stops a scenario whose Given step fails;
# the shell ignores it when this runs as part of an if or || condition, so callers run it as a plain command.
execute_isolated() {
    scenario=$1
    workdir=$2

    (
        set -e
        HOME=$workdir/home
        export HOME
        mkdir "$HOME"
        "$scenario" "$workdir"
    ) >"$workdir/scenario.log" 2>&1
}

# Prints PASS, SKIP or FAIL with the scenario's output indented below the last two. Returns 1 only for FAIL.
report_result() {
    scenario=$1
    status=$2
    log=$3

    if [ "$status" -eq 0 ]; then
        printf 'PASS %s\n' "$scenario"
        return 0
    fi

    if [ "$status" -eq "$SKIP_STATUS" ]; then
        printf 'SKIP %s\n' "$scenario"
        sed 's/^/    /' "$log"
        return 0
    fi

    printf 'FAIL %s\n' "$scenario"
    sed 's/^/    /' "$log"
    return 1
}

run_scenario() {
    scenario=$1
    workdir=$(cd "$(mktemp -d "${TMPDIR:-/tmp}/install_test.XXXXXX")" && pwd -P)

    execute_isolated "$scenario" "$workdir"
    status=$?
    report_result "$scenario" "$status" "$workdir/scenario.log"
    result=$?

    rm -rf "$workdir"
    return "$result"
}

scenarios=$(grep "$SCENARIO_DEFINITION" "$TEST_FILE" | sed 's/() {$//')
undiscovered=$(grep '^given_' "$TEST_FILE" | grep -v "$SCENARIO_DEFINITION" || true)
failures=0

require_every_scenario_discovered "$scenarios" "$undiscovered"

for scenario in $scenarios; do
    run_scenario "$scenario"
    failures=$((failures + $?))
done

[ "$failures" -eq 0 ]
