#!/bin/sh
# Checks relative Markdown links in AGENTS.md and documents under dpmedeiros-llm-harness/ and skills/ when present.
# Run from any directory with: sh tests/links_test.sh [ROOT]
#
# ROOT is the directory that holds AGENTS.md and dpmedeiros-llm-harness/. It defaults to the repository root, found
# relative to this script, so a fixture tree can be checked by passing its path.
#
# For each [text](target) link outside fenced code blocks and single-backtick inline code:
#   - a target starting with http://, https:// or mailto: is skipped;
#   - a path target must exist relative to the file that contains the link;
#   - a #anchor, alone (same file) or after a path (that file), must match a heading in the target file under
#     GitHub's slug rules: lowercase, spaces to hyphens, characters other than letters, digits, - and _ removed.
#     Repeated headings get -1, -2 suffixes, as on GitHub.
#
# A fence is a line starting with three backticks. A heading is a line outside fences that starts with one or more #
# and a space or tab.
#
# Prints one line per broken link as <file>:<line>: <target> (<reason>), then a summary line.
# Exit status: 0 when every link resolves, 1 when a link is broken or the arguments or ROOT are unusable.
#
# Not handled: reference-style links, links split across lines, parentheses inside a target, angle-bracket or
# root-relative targets, percent-encoding, tilde fences, indented fences, indented code blocks, code spans that use
# more than one backtick, setext headings, indented headings, closing # characters in headings, emphasis or links
# inside headings, and non-ASCII letters in heading slugs. An image link is checked like any other link. An anchor
# on a non-Markdown target is looked up like any other and reported when no heading matches.
#
# The awk programs below sit in single-quoted shell strings, so they must not contain an apostrophe, comments included.

unset CDPATH
LC_ALL=C
export LC_ALL

HARNESS_DIR=dpmedeiros-llm-harness
DEFAULT_ROOT=$(cd "$(dirname "$0")/.." && pwd -P)
TAB=$(printf '\t')

# Shared by both awk programs. Every line of a fenced block, fence lines included, is skipped.
AWK_SKIP_FENCES='
/^```/ {
    fenced = !fenced
    next
}

fenced {
    next
}
'

# Prints "<file><TAB><line><TAB><target>" for each relative link in the one file given to awk. Links inside
# single-backtick code spans are ignored, and so is any "](" that no "[text" opens.
AWK_LINKS='
function print_links(line, file, number,    target) {
    gsub(/`[^`]*`/, "", line)
    while (match(line, /\[[^]]*\]\([^ \t)]+/)) {
        target = substr(line, RSTART, RLENGTH)
        sub(/^\[[^]]*\]\(/, "", target)
        if (target !~ /^(https?:\/\/|mailto:)/) {
            print file "\t" number "\t" target
        }
        line = substr(line, RSTART + RLENGTH)
    }
}

{
    print_links($0, FILENAME, FNR)
}
'

# Prints the GitHub anchor of each heading in the one file given to awk. Code inside a heading keeps its text.
AWK_ANCHORS='
function print_anchor(heading,    slug, repeats) {
    sub(/^#+[ \t]+/, "", heading)
    sub(/[ \t]+$/, "", heading)
    slug = tolower(heading)
    gsub(/[^a-z0-9 _-]/, "", slug)
    gsub(/ /, "-", slug)
    repeats = seen[slug]++
    if (repeats > 0) {
        slug = slug "-" repeats
    }
    print slug
}

/^#+[ \t]/ {
    print_anchor($0)
}
'

is_harness_root() {
    [ -f "$1/AGENTS.md" ] && [ -d "$1/$HARNESS_DIR" ]
}

# Lists the documents under check, one path per line, relative to the current directory.
list_documents() {
    set -- AGENTS.md "$HARNESS_DIR"
    if [ -d skills ]; then
        set -- "$@" skills
    fi
    find -H "$@" -type f -name '*.md' | sort
}

count_documents() {
    list_documents | awk 'END { print NR }'
}

# Lists "<file><TAB><line><TAB><target>" for every relative link in the documents. Runs awk once per document so
# code fence state cannot carry over from one file to the next.
list_relative_links() {
    list_documents | while IFS= read -r document; do
        awk "$AWK_SKIP_FENCES$AWK_LINKS" "$document"
    done
}

has_anchor() {
    [ -f "$1" ] && awk "$AWK_SKIP_FENCES$AWK_ANCHORS" "$1" | grep -Fxq -- "$2"
}

# Prints the file a link points at: the containing file for a bare #anchor, else the path resolved from that file.
link_path() {
    path=${2%%#*}
    if [ -z "$path" ]; then
        printf '%s' "$1"
    else
        printf '%s/%s' "$(dirname "$1")" "$path"
    fi
}

# Prints the part of a target after its first #, or nothing when the target has no #.
link_anchor() {
    case $1 in
        *#*) printf '%s' "${1#*#}" ;;
    esac
}

# Prints why the link in file $1 with target $2 does not resolve, or nothing when it does.
broken_reason() {
    resolved=$(link_path "$1" "$2")
    anchor=$(link_anchor "$2")

    if [ ! -e "$resolved" ]; then
        printf 'missing file'
    elif [ -n "$anchor" ] && ! has_anchor "$resolved" "$anchor"; then
        printf 'missing anchor'
    fi
}

# Reads "<file><TAB><line><TAB><target>" records, prints one line for each link that does not resolve, then the
# summary line. $1 is the number of documents scanned. Returns 1 when any link is broken.
report_links() {
    checked=0
    broken=0
    while IFS=$TAB read -r file line target; do
        checked=$((checked + 1))
        reason=$(broken_reason "$file" "$target")
        if [ -n "$reason" ]; then
            printf '%s:%s: %s (%s)\n' "$file" "$line" "$target" "$reason"
            broken=$((broken + 1))
        fi
    done
    printf 'Checked %s relative links in %s documents: %s broken.\n' "$checked" "$1" "$broken"
    [ "$broken" -eq 0 ]
}

root=${1-$DEFAULT_ROOT}
if [ "$#" -gt 1 ] || ! is_harness_root "$root"; then
    printf 'usage: sh %s [ROOT]; ROOT must hold AGENTS.md and %s/\n' "${0##*/}" "$HARNESS_DIR" >&2
    exit 1
fi

cd "$root" || exit 1

# The script exits with the status of this pipeline, so a broken link exits 1.
list_relative_links | report_links "$(count_documents)"
