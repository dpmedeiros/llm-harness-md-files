"""Installed skills: whether a skill is installed under a Claude config directory.

A skill counts as installed when `<config_dir>/plugins/installed_plugins.json` lists a plugin of the same name under its
top-level `plugins` object, keyed `<plugin>@<marketplace>`, or when `<config_dir>/skills/<skill>/SKILL.md` is a file. A
missing, unreadable or malformed plugins file lists no plugins, so the check never raises for it.
"""
import json
import os

from gate_rules import ENGINEERING_WRITING_SKILL_NAME

PLUGIN_MARKETPLACE_SEPARATOR = "@"


def installed_plugins_path(config_dir):
    return os.path.join(config_dir, "plugins", "installed_plugins.json")


def standalone_skill_path(config_dir, skill_name):
    return os.path.join(config_dir, "skills", skill_name, "SKILL.md")


def load_installed_plugins(config_dir):
    """The `plugins` object of the plugins file, or an empty dict when the file is missing, unreadable or malformed."""
    try:
        with open(installed_plugins_path(config_dir), encoding="utf-8") as installed_plugins:
            document = json.load(installed_plugins)
    except (OSError, ValueError):
        return {}
    plugins = document.get("plugins") if isinstance(document, dict) else None
    return plugins if isinstance(plugins, dict) else {}


def plugin_name(plugin_key):
    """The plugin part of a `<plugin>@<marketplace>` key."""
    return plugin_key.split(PLUGIN_MARKETPLACE_SEPARATOR, 1)[0]


def skill_installed(config_dir, skill_name):
    """True when a plugin named exactly `skill_name` is installed, or the skill is installed as a standalone skill."""
    if any(plugin_name(key) == skill_name for key in load_installed_plugins(config_dir)):
        return True
    return os.path.isfile(standalone_skill_path(config_dir, skill_name))


def engineering_writing_installed(config_dir):
    return skill_installed(config_dir, ENGINEERING_WRITING_SKILL_NAME)
