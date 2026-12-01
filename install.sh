#!/bin/sh
# Links AGENTS.md and dpmedeiros-llm-harness from this repository into a target directory, which defaults to
# $HOME/.claude, and makes sure CLAUDE.md there imports AGENTS.md. Running it again is safe: a correct link is left
# alone, a wrong symlink is replaced, and a real file or directory is never touched in place of a link.
# CLAUDE.md is a regular file, not a link. It is created with the line @AGENTS.md when missing; when it exists without
# that line, the line is appended and the rest of the file is kept. A file that already has the line is left alone,
# even when it is not writable. The install is refused with exit status 1, before anything is created or linked, when
# CLAUDE.md is a symlink (never written through, even when dangling), a directory, or a file that lacks the line and
# is not writable.
# Usage: sh install.sh [target-dir]

set -eu
unset CDPATH

LINK_NAMES="AGENTS.md dpmedeiros-llm-harness"
CLAUDE_MD_NAME="CLAUDE.md"
IMPORT_LINE="@AGENTS.md"

refuse_real_path() {
    if [ -e "$1" ] && [ ! -L "$1" ]; then
        printf 'install.sh: refusing to replace %s: it is a real file or directory, not a symlink\n' "$1" >&2
        exit 1
    fi
}

refuse_directory() {
    if [ -d "$1" ]; then
        printf 'install.sh: refusing to use %s: it is a directory, not a file\n' "$1" >&2
        exit 1
    fi
}

refuse_symlink() {
    if [ -L "$1" ]; then
        printf 'install.sh: refusing to use %s: it is a symlink, and writing through it could change another file\n' \
            "$1" >&2
        exit 1
    fi
}

link_points_to() {
    [ -L "$1" ] && [ "$(readlink "$1")" = "$2" ]
}

has_import_line() {
    grep -q -x -F -- "$IMPORT_LINE" "$1"
}

# A file that already has the import line needs no write, so only a file that would be appended to must be writable.
refuse_unwritable_claude_md() {
    file=$1

    if [ -f "$file" ] && ! has_import_line "$file" && [ ! -w "$file" ]; then
        printf 'install.sh: refusing to update %s: it lacks the %s line and is not writable\n' \
            "$file" "$IMPORT_LINE" >&2
        exit 1
    fi
}

# An empty file counts as ending with a newline, because the appended line then needs no line break before it.
ends_with_newline() {
    [ -z "$(tail -c 1 "$1")" ]
}

# Rewrites the link unless it already points at repo_path. rm removes a symlink itself without following it, so a
# symlink to a directory never causes writes inside that directory.
install_link() {
    link=$1
    repo_path=$2

    if link_points_to "$link" "$repo_path"; then
        printf 'unchanged %s\n' "$link"
        return
    fi

    rm -f "$link"
    ln -s "$repo_path" "$link"
    printf 'linked %s\n' "$link"
}

append_import_line() {
    file=$1

    if ! ends_with_newline "$file"; then
        printf '\n' >>"$file"
    fi

    printf '%s\n' "$IMPORT_LINE" >>"$file"
}

# Creates the file, appends to it, or leaves it byte-for-byte alone, depending on whether it holds the import line.
install_claude_md() {
    file=$1

    if [ ! -e "$file" ]; then
        printf '%s\n' "$IMPORT_LINE" >"$file"
        printf 'created %s\n' "$file"
    elif has_import_line "$file"; then
        printf 'unchanged %s\n' "$file"
    else
        append_import_line "$file"
        printf 'updated %s\n' "$file"
    fi
}

repo_root=$(cd "$(dirname -- "$0")" && pwd -P)
target_dir=${1:-$HOME/.claude}

for name in $LINK_NAMES; do
    refuse_real_path "$target_dir/$name"
done
refuse_symlink "$target_dir/$CLAUDE_MD_NAME"
refuse_directory "$target_dir/$CLAUDE_MD_NAME"
refuse_unwritable_claude_md "$target_dir/$CLAUDE_MD_NAME"

mkdir -p "$target_dir"

for name in $LINK_NAMES; do
    install_link "$target_dir/$name" "$repo_root/$name"
done
install_claude_md "$target_dir/$CLAUDE_MD_NAME"
