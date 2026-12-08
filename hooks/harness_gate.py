#!/usr/bin/env python3
"""Harness gate: a hook that checks the harness guides were read before the work they govern.

Every gate is a proxy. It proves that a file was read or that a path matched, not that a guide was followed. The
checks are discipline aids, not security controls, so any internal error allows the call and prints a visible warning.

The script has two parts. The core is pure: `ledger_entries`, `state_from_entries`, `decide_pre_tool_use`,
`decide_stop` and `bash_segments` take plain data and return plain data. The one exception is the existence probe
for `code-style/<language>.md`, kept in `language_guides`. The adapter (`handle` and `main`) owns every other
side effect: the append-only ledger, the `git diff` lookup and the hook JSON on stdin and stdout.
"""
import collections
import functools
import itertools
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile

DOCS_DIR_NAME = "dpmedeiros-llm-harness"
LEDGER_DIR_NAME = "llm-harness-gate"
LEDGER_DIR_MODE = 0o700
LEDGER_FILE_MODE = 0o600
MAIN_AGENT_KEY = "main"
FORK_AGENT_TYPE = "fork"
GIT_TIMEOUT_SECONDS = 5

DENY = "deny"
ASK = "ask"
BLOCK = "block"

KIND_READ = "read"
KIND_SKILL = "skill"
KIND_REVIEW = "review"
KIND_UNREVIEW = "unreview"

EDIT_PATH_FIELDS = {
    "Edit": "file_path",
    "Write": "file_path",
    "MultiEdit": "file_path",
    "NotebookEdit": "notebook_path",
}

CODE_EXTENSIONS = frozenset(
    ".java .kt .js .jsx .ts .tsx .mjs .cjs .py .sh .go .rs .rb .c .cc .cpp .h .hpp .cs .swift .scala .php".split()
    + [".ipynb"]
)
LANGUAGE_GUIDE_DIR = "code-style"
LANGUAGE_STEMS = {
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "javascript",
    ".tsx": "javascript",
    ".py": "python",
    ".java": "java",
    ".kt": "kotlin",
    ".sh": "shell",
    ".go": "go",
    ".rs": "rust",
}

CODE_EDIT_GUIDES = ("CODE_STYLE.md", "CLEAN_ARCHITECTURE.md")
SKILL_EDIT_GUIDES = ("SKILL_AUTHORING.md",)
AGENT_DISPATCH_GUIDES = ("references/implementation.md",)
REVIEW_GUIDES = ("CLEAN_CODE.md", "CLEAN_ARCHITECTURE.md")

SKILL_FILE_NAME = "SKILL.md"
SKILLS_DIRECTORY = "skills"
READ_ONLY_AGENT_TYPES = frozenset(["Explore", "Plan", "claude-code-guide", "statusline-setup", "web-fetch"])
REVIEW_SKILL_NAMES = frozenset(["code-review", "security-review"])
EXEMPT_REVIEW_PREFIXES = ("mattpocock-skills:",)
REDUCTION_SKILL_NAME = "architectural-reduction-review"
REDUCTION_SKILL_FILE = REDUCTION_SKILL_NAME + "/SKILL.md"
REQUIRED_HEADING = "## Clean code and architecture"

JAVAP_COMMAND = "javap"
PREFIX_COMMANDS = frozenset(["sudo", "env", "command"])
ASSIGNMENT_PATTERN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
GIT_COMMAND = "git"
GIT_COMMIT = "commit"
GIT_OPTIONS_WITH_VALUE = frozenset(["-C", "-c"])
ADDED_STATUS = "A"
STAGED_TEST_STATUSES = frozenset(["A", "M"])
TEST_DIRECTORIES = frozenset(["test", "tests"])
TEST_NAME_PREFIX = "test_"
TEST_STEM_SUFFIXES = ("_test", ".test", ".spec", "Test", "Tests")

DELEGATE_REASON = (
    "Code edits belong to an implementation agent. Delegate this edit instead of making it from the main thread."
)
JAVAP_REASON = (
    "javap is not allowed. Download the sources jar for the library (mvn dependency:get "
    "-Dartifact=<groupId>:<artifactId>:<version>:jar:sources), unzip it from the local repository and read the "
    ".java files instead."
)
PLAN_EXIT_REASON = (
    "Run the architectural-reduction-review skill (or read its SKILL.md) before presenting the plan, "
    "then call ExitPlanMode again."
)
COMMIT_REASON = "This commit adds a new script but stages no test file. Confirm the missing test is intended."
STOP_REASON = (
    "This turn ran a review. Add a section headed '" + REQUIRED_HEADING + "' that applies CLEAN_CODE.md and "
    "CLEAN_ARCHITECTURE.md to the same diff, then finish."
)

Decision = collections.namedtuple("Decision", ["kind", "reason"])
State = collections.namedtuple("State", ["reads", "skills", "open_reviews"])

OPERATOR_CHARS = ";|&<>\n"
HIDDEN_OPERATOR_CHARS = "\ue000\ue001\ue002\ue003\ue004\ue005"
HIDE_OPERATORS = str.maketrans(OPERATOR_CHARS, HIDDEN_OPERATOR_CHARS)
SHOW_OPERATORS = str.maketrans(HIDDEN_OPERATOR_CHARS, OPERATOR_CHARS)
INLINE_WHITESPACE = " \t\r"
SEPARATOR_PATTERN = re.compile(r"[;|&\n]+")
REDIRECTION_PATTERN = re.compile(r"[;|&<>\n]*[<>][;|&<>\n]*")
# The opener is a `<<DELIMITER` operator and the rest of its line. The body ends at a line holding only the delimiter
# (`<<-` also allows leading tabs). A `<<<` here-string is not a heredoc.
HEREDOC_PATTERN = re.compile(
    r"""(?P<opener>(?<!<)<<(?!<)(?P<dash>-)?[ \t]*\\?(?P<quote>['"]?)(?P<delimiter>[^\s;|&()<>'"\\]+)(?P=quote)"""
    r"""[^\n]*\n)(?:[^\n]*\n)*?(?(dash)\t*)(?P=delimiter)\r?(?:\n|\Z)"""
)
# A quoted string or an escaped character is kept. Dropped: a line continuation, a comment (a `#` that starts a word,
# up to the end of the line) and the file descriptor number of a redirection, as in `2>file`.
QUOTED_OR_DROPPED_PATTERN = re.compile(
    r"""(?P<quoted>'[^']*'|"(?:\\.|[^"\\])*"|\\[^\n])|\\\n"""
    r"""|(?<![^\s;|&()<>])(?:#[^\n]*|\d+(?=[<>]))""",
    re.DOTALL,
)


# ---------------------------------------------------------------------------------------------------------------
# Paths and guides
# ---------------------------------------------------------------------------------------------------------------


def is_main_thread(event):
    """A missing or empty `agent_id` is the main thread; any other value is a subagent."""
    return not event.get("agent_id")


def last_segment(name):
    """The part of a skill name after its final colon, so `plugin:code-review` and `code-review` compare equal."""
    return name.split(":")[-1]


def extension_of(path):
    return os.path.splitext(path)[1].lower()


def is_code_file(path):
    return extension_of(path) in CODE_EXTENSIONS


def is_skill_file(path):
    """A file named SKILL.md, or a file at least two levels below a `skills` directory (`skills/<dir>/<file>`)."""
    parts = path.split("/")
    return parts[-1] == SKILL_FILE_NAME or SKILLS_DIRECTORY in parts[:-2]


def has_path_suffix(path, suffix):
    """True when `path` equals `suffix` or ends with `/` + `suffix`, so a longer directory name never matches."""
    return path == suffix or path.endswith("/" + suffix)


def guide_path(docs_root, relative):
    return os.path.join(docs_root, *relative.split("/"))


def was_read(state, relative):
    """True when a read path ends with the guide's path under the docs directory, wherever that is installed."""
    suffix = DOCS_DIR_NAME + "/" + relative
    return any(has_path_suffix(path, suffix) for path in state.reads)


def language_guides(path, docs_root):
    """The `code-style/<language>.md` guide for this file, only when that guide exists under `docs_root`.

    This is the core's only file system access. It lets a new language guide turn on its gate with no script change.
    """
    stem = LANGUAGE_STEMS.get(extension_of(path))
    if stem is None:
        return []
    relative = LANGUAGE_GUIDE_DIR + "/" + stem + ".md"
    return [relative] if os.path.isfile(guide_path(docs_root, relative)) else []


def deny_unread(state, docs_root, relatives, action):
    """A deny naming every guide in `relatives` that was not read, or None when all were read."""
    unread = [relative for relative in relatives if not was_read(state, relative)]
    if not unread:
        return None
    listing = "\n".join("- " + guide_path(docs_root, relative) for relative in unread)
    return Decision(DENY, "Read these files in full before " + action + ", then retry:\n" + listing)


# ---------------------------------------------------------------------------------------------------------------
# Bash parsing
# ---------------------------------------------------------------------------------------------------------------


def blank_heredoc_bodies(command):
    """Drop every heredoc body. Each pass drops one body per line, so `cat <<A <<B` needs a second pass for B."""
    blanked = HEREDOC_PATTERN.sub(r"\g<opener>", command)
    if blanked == command:
        return command
    return blank_heredoc_bodies(blanked)


def hidden_operators_in_quoted_text(match):
    """Quoted text with its operator characters hidden, so a quoted `;` is a word. Every other match becomes empty."""
    return (match.group("quoted") or "").translate(HIDE_OPERATORS)


def plain_shell_text(command):
    """The command without what `shlex` cannot see through (heredoc bodies, comments, line continuations)."""
    return QUOTED_OR_DROPPED_PATTERN.sub(hidden_operators_in_quoted_text, blank_heredoc_bodies(command))


def shell_tokens(command):
    """The words (quotes removed) and operators of `command`, in order. Raises ValueError for an unterminated quote."""
    lexer = shlex.shlex(plain_shell_text(command), posix=True, punctuation_chars=OPERATOR_CHARS)
    lexer.whitespace = INLINE_WHITESPACE
    lexer.whitespace_split = True
    lexer.commenters = ""
    return list(lexer)


def drop_redirections(tokens):
    """The tokens without redirection operators (`>`, `<<`, `&>`, the `>&` of `2>&1`) and the word each one names."""
    remaining = iter(tokens)
    for token in remaining:
        if REDIRECTION_PATTERN.fullmatch(token):
            next(remaining, None)
        else:
            yield token


def show_operators(words):
    """The words with the operator characters that `hidden_operators_in_quoted_text` hid put back."""
    return [word.translate(SHOW_OPERATORS) for word in words]


def is_separator(token):
    return SEPARATOR_PATTERN.fullmatch(token) is not None


def is_prefix_word(word):
    return os.path.basename(word) in PREFIX_COMMANDS or ASSIGNMENT_PATTERN.match(word) is not None


def command_words(words):
    """Drop leading `sudo`, `env`, `command` and `VAR=value` words, then reduce the command word to its basename."""
    rest = list(itertools.dropwhile(is_prefix_word, words))
    if not rest:
        return []
    return [os.path.basename(rest[0])] + rest[1:]


def bash_segments(command):
    """The words of each command segment, split on `;`, `|`, `&`, `&&`, `||` and newlines outside quotes.

    Redirections, comments, heredoc bodies and line continuations add no words. Raises ValueError for an unterminated
    quote. Known gaps, not handled: `bash -c "javap X"`, `$(javap X)` and edits made through Bash.
    """
    tokens = drop_redirections(shell_tokens(command))
    runs = itertools.groupby(tokens, key=is_separator)
    segments = [command_words(run) for separates, run in runs if not separates]
    return [show_operators(segment) for segment in segments if segment]


def git_subcommand(segment):
    """The git subcommand of a segment, after any `-C <dir>` and `-c <key=value>` options, or None."""
    rest = segment[1:]
    while rest and rest[0] in GIT_OPTIONS_WITH_VALUE:
        rest = rest[2:]
    return rest[0] if rest else None


def is_git_commit(segment):
    return segment[0] == GIT_COMMAND and git_subcommand(segment) == GIT_COMMIT


# ---------------------------------------------------------------------------------------------------------------
# Ledger entries and state
# ---------------------------------------------------------------------------------------------------------------


def is_review_skill(name):
    return last_segment(name) in REVIEW_SKILL_NAMES


def opens_review(name):
    """A review skill that must end with the clean code section. The standards-review skill is exempt."""
    return is_review_skill(name) and not name.startswith(EXEMPT_REVIEW_PREFIXES)


def read_entries(tool_input):
    path = tool_input.get("file_path")
    return [{"kind": KIND_READ, "path": path}] if path else []


def skill_entries(name, prompt_id):
    if not name:
        return []
    entries = [{"kind": KIND_SKILL, "name": name}]
    if opens_review(name):
        entries.append({"kind": KIND_REVIEW, "prompt_id": prompt_id})
    return entries


def post_tool_entries(event):
    tool_name = event.get("tool_name")
    tool_input = event.get("tool_input") or {}
    if tool_name == "Read":
        return read_entries(tool_input)
    if tool_name == "Skill":
        return skill_entries(tool_input.get("skill"), event.get("prompt_id"))
    if tool_name == "ReportFindings":
        return [{"kind": KIND_UNREVIEW, "prompt_id": event.get("prompt_id")}]
    return []


def expansion_entries(event):
    if event.get("expansion_type") != "slash_command":
        return []
    return skill_entries(event.get("command_name"), event.get("prompt_id"))


def ledger_entries(event):
    """The ledger entries to append for a PostToolUse or UserPromptExpansion event. Pure; never changes `event`."""
    hook_event_name = event.get("hook_event_name")
    if hook_event_name == "PostToolUse":
        return post_tool_entries(event)
    if hook_event_name == "UserPromptExpansion":
        return expansion_entries(event)
    return []


def field_values(entries, kind, field):
    return frozenset(entry[field] for entry in entries if entry.get("kind") == kind and field in entry)


def open_review_prompts(entries):
    """Prompt ids whose latest review-or-unreview entry is a review. A later unreview closes the review."""
    latest = {
        entry.get("prompt_id"): entry["kind"]
        for entry in entries
        if entry.get("kind") in (KIND_REVIEW, KIND_UNREVIEW)
    }
    return frozenset(prompt_id for prompt_id, kind in latest.items() if kind == KIND_REVIEW)


def state_from_entries(entries):
    """Fold ledger entries (oldest first) into a State. Callers treat the State as opaque."""
    return State(
        reads=field_values(entries, KIND_READ, "path"),
        skills=field_values(entries, KIND_SKILL, "name"),
        open_reviews=open_review_prompts(entries),
    )


# ---------------------------------------------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------------------------------------------


def edited_path(event):
    field = EDIT_PATH_FIELDS[event["tool_name"]]
    return (event.get("tool_input") or {}).get(field) or ""


def required_edit_guides(path, docs_root):
    """Guides an edit of `path` needs: code guides for a code file, the authoring guide for a skill file."""
    guides = []
    if is_code_file(path):
        guides.extend(CODE_EDIT_GUIDES)
        guides.extend(language_guides(path, docs_root))
    if is_skill_file(path):
        guides.extend(SKILL_EDIT_GUIDES)
    return guides


def decide_edit(event, state, docs_root):
    """Rules 1 to 3. A missing read outranks the main thread's request to delegate."""
    path = edited_path(event)
    denial = deny_unread(state, docs_root, required_edit_guides(path, docs_root), "editing " + path)
    if denial is not None:
        return denial
    if is_main_thread(event) and is_code_file(path):
        return Decision(ASK, DELEGATE_REASON)
    return None


def decide_agent_dispatch(event, state, docs_root):
    """Rule 4: every agent type except the read-only ones can write code."""
    subagent_type = (event.get("tool_input") or {}).get("subagent_type")
    if subagent_type in READ_ONLY_AGENT_TYPES:
        return None
    return deny_unread(state, docs_root, AGENT_DISPATCH_GUIDES, "dispatching an agent that can write code")


def decide_review_skill(event, state, docs_root):
    """Rule 5. The standards-review exemption applies to the stop rule only."""
    name = (event.get("tool_input") or {}).get("skill") or ""
    if not is_review_skill(name):
        return None
    return deny_unread(state, docs_root, REVIEW_GUIDES, "running a review")


def reduction_review_done(state):
    skill_called = any(last_segment(name) == REDUCTION_SKILL_NAME for name in state.skills)
    skill_read = any(has_path_suffix(path, REDUCTION_SKILL_FILE) for path in state.reads)
    return skill_called or skill_read


def decide_plan_exit(state):
    """Rule 6."""
    if reduction_review_done(state):
        return None
    return Decision(DENY, PLAN_EXIT_REASON)


def is_test_name(name):
    stem = os.path.splitext(name)[0]
    return name.startswith(TEST_NAME_PREFIX) or stem.endswith(TEST_STEM_SUFFIXES)


def is_test_file(path):
    directory, name = os.path.split(path)
    in_test_directory = any(part in TEST_DIRECTORIES for part in directory.split("/"))
    return in_test_directory or is_test_name(name)


def is_script(path):
    return is_code_file(path) and not is_test_file(path)


def decide_commit(staged):
    """Rule 8: a staged new script with no staged test file asks for confirmation."""
    added_scripts = [path for status, path in staged if status == ADDED_STATUS and is_script(path)]
    has_staged_test = any(status in STAGED_TEST_STATUSES and is_test_file(path) for status, path in staged)
    if not added_scripts or has_staged_test:
        return None
    return Decision(ASK, COMMIT_REASON + " New scripts: " + ", ".join(added_scripts))


def decide_bash(event, staged_lookup):
    """Rules 7 and 8. The staged files are looked up only when a `git commit` segment is present."""
    segments = bash_segments((event.get("tool_input") or {}).get("command") or "")
    if any(segment[0] == JAVAP_COMMAND for segment in segments):
        return Decision(DENY, JAVAP_REASON)
    if any(is_git_commit(segment) for segment in segments):
        return decide_commit(staged_lookup())
    return None


def decide_pre_tool_use(event, state, docs_root, staged_lookup):
    """A Decision for a PreToolUse event, or None for no opinion. `state` holds the calling agent's reads."""
    tool_name = event.get("tool_name")
    if tool_name in EDIT_PATH_FIELDS:
        return decide_edit(event, state, docs_root)
    if tool_name == "Agent":
        return decide_agent_dispatch(event, state, docs_root)
    if tool_name == "Skill":
        return decide_review_skill(event, state, docs_root)
    if tool_name == "ExitPlanMode":
        return decide_plan_exit(state)
    if tool_name == "Bash":
        return decide_bash(event, staged_lookup)
    return None


def decide_stop(event, state):
    """Rule 9: block the first stop of a review turn whose reply lacks the clean code section."""
    if event.get("stop_hook_active"):
        return None
    if event.get("prompt_id") not in state.open_reviews:
        return None
    if REQUIRED_HEADING in (event.get("last_assistant_message") or ""):
        return None
    return Decision(BLOCK, STOP_REASON)


# ---------------------------------------------------------------------------------------------------------------
# Adapter: ledger, git and hook JSON
# ---------------------------------------------------------------------------------------------------------------


def ledger_path(ledger_root, event, agent_key):
    return os.path.join(ledger_root, event["session_id"], agent_key + ".jsonl")


def append_to_ledger(ledger_root, event, entries):
    """Append the entries as JSON lines in one `os.write`, so parallel hooks never lose or interleave entries."""
    if not entries:
        return
    path = ledger_path(ledger_root, event, event.get("agent_id") or MAIN_AGENT_KEY)
    os.makedirs(os.path.dirname(path), mode=LEDGER_DIR_MODE, exist_ok=True)
    payload = "".join(json.dumps(entry) + "\n" for entry in entries).encode("utf-8")
    descriptor = os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, LEDGER_FILE_MODE)
    try:
        os.write(descriptor, payload)
    finally:
        os.close(descriptor)


def parse_entry(line):
    """A ledger line as a dict, or None when the line is not a JSON object."""
    try:
        entry = json.loads(line)
    except ValueError:
        return None
    return entry if isinstance(entry, dict) else None


def load_ledger(path):
    try:
        with open(path, encoding="utf-8") as ledger:
            lines = ledger.read().splitlines()
    except FileNotFoundError:
        return []
    return [entry for entry in map(parse_entry, lines) if entry is not None]


def effective_entries(ledger_root, event):
    """The calling agent's own entries. A fork inherits its parent's context, so it also gets the main entries."""
    own = load_ledger(ledger_path(ledger_root, event, event.get("agent_id") or MAIN_AGENT_KEY))
    if event.get("agent_type") != FORK_AGENT_TYPE:
        return own
    return load_ledger(ledger_path(ledger_root, event, MAIN_AGENT_KEY)) + own


def parse_name_status(output):
    """(status, path) tuples from `git diff --cached --name-status`. A rename `R100 old new` is ("R", "new")."""
    rows = [line.split("\t") for line in output.splitlines()]
    return [(row[0][:1], row[-1]) for row in rows if len(row) >= 2]


def staged_files(cwd):
    """The staged (status, path) tuples for the repository at `cwd`, or [] when git cannot say."""
    command = ["git", "diff", "--cached", "--name-status"]
    try:
        result = subprocess.run(
            command, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=GIT_TIMEOUT_SECONDS
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []
    return parse_name_status(result.stdout)


def pre_tool_use_output(decision):
    if decision is None:
        return None
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision.kind,
            "permissionDecisionReason": decision.reason,
        }
    }


def stop_output(decision):
    if decision is None:
        return None
    return {"decision": decision.kind, "reason": decision.reason}


def handle(event, ledger_root, docs_root, staged_lookup):
    """Record ledger entries or decide, for one hook event. Returns the hook's output JSON as a dict, or None."""
    hook_event_name = event.get("hook_event_name")
    if hook_event_name in ("PostToolUse", "UserPromptExpansion"):
        append_to_ledger(ledger_root, event, ledger_entries(event))
        return None
    if hook_event_name == "PreToolUse":
        state = state_from_entries(effective_entries(ledger_root, event))
        return pre_tool_use_output(decide_pre_tool_use(event, state, docs_root, staged_lookup))
    if hook_event_name == "Stop":
        state = state_from_entries(load_ledger(ledger_path(ledger_root, event, MAIN_AGENT_KEY)))
        return stop_output(decide_stop(event, state))
    return None


def default_docs_root():
    """The guides directory next to `hooks/`, resolved from this file so a symlinked install still finds it."""
    plugin_root = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    return os.path.join(plugin_root, DOCS_DIR_NAME)


def failure_output(error):
    message = "Harness gate could not check this call (" + type(error).__name__ + ": " + str(error) + ")."
    return {"systemMessage": message + " The call was allowed."}


def main():
    """Read one hook event from stdin and print the gate's JSON output, if any. Always exits 0 and fails open."""
    try:
        event = json.loads(sys.stdin.read())
        ledger_root = os.path.join(tempfile.gettempdir(), LEDGER_DIR_NAME)
        staged_lookup = functools.partial(staged_files, event.get("cwd"))
        output = handle(event, ledger_root, default_docs_root(), staged_lookup)
    except Exception as error:  # the gate is a discipline aid, so any failure must allow the call and say so
        output = failure_output(error)
    if output is not None:
        print(json.dumps(output))


if __name__ == "__main__":
    main()
