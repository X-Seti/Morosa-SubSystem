#this belongs in apps/methods/disc_rules.py - Version: 2
# X-Seti - December 23 2026 - Morosa - Machine settings for CD32 / CDTV discs, kept with the folder.

"""
Morosa disc rules - what a disc boots on, set once for a whole folder or for one game.
They live in the folder, in a hidden .morosa.json, so they travel with the collection
(another computer, a drive that mounts under another name):
  {"folder": {"machine": "CDTV"},
   "titles": {"top gear 2": {"fast": "off"}}}
Each setting:
  machine  "CD32" / "CDTV" / ""        (auto: the name and folder decide, CD32 otherwise)
  profile  a saved profile name / ""   (auto: a saved profile of that machine, else one from the ROMs found)
  fast     "auto" / "on" / "off"       (auto: Fast RAM only for floppy games put on CD)
Folder settings apply to the folders below too, the nearest folder winning; a title setting beats
folder settings; --cd32 / --cdtv / --profile on the command line beat both. A title is the name before
the first ( or [, so "Top Gear 2 (1994)(Gremlin)[!].7z" and "Top Gear 2.cue" share one setting.
Where a folder can't be written (a read-only drive) the settings go in Morosa's config instead.
"""

##Methods list -
# describe
# lookup
# read_folder
# save
# title_of

import json
import os
import re

META = ".morosa.json"
ARCHIVE_OR_IMAGE = re.compile(r"(?i)\.(7z|zip|rar|iso|cue|ccd|img|bin|adf|adz)$")
DEFAULT = {"machine": "", "profile": "", "fast": "auto"}


def title_of(path: str) -> str:  #vers 1
    """'top gear 2' for 'Top Gear 2 (1994)(Gremlin)[!].7z': the name before the first ( or [."""
    name = ARCHIVE_OR_IMAGE.sub("", os.path.basename(path.rstrip("/")))
    name = re.split(r"[(\[]", name, 1)[0]
    return re.sub(r"[\s_]+", " ", name).strip().lower()


def _config_rules() -> dict:
    from apps.methods import config
    return config._load().get("disc_rules", {})          # {real folder path: {"folder":..., "titles":...}}


def read_folder(folder: str) -> dict:  #vers 1
    """A folder's settings: its .morosa.json, else what the config keeps for it."""
    try:
        with open(os.path.join(folder, META), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return _config_rules().get(os.path.realpath(folder), {})


def _apply(out: dict, rule: dict) -> bool:
    got = {k: v for k, v in (rule or {}).items() if k in DEFAULT and v not in ("", "auto")}
    out.update(got)
    return bool(got)


def lookup(path: str) -> dict:  #vers 1
    """The settings for a disc. 'from' says where they came from, for the start-up message."""
    out, used = dict(DEFAULT), []
    path = os.path.abspath(path)
    chain = []                                            # the disc's folder and every folder above it
    d = os.path.dirname(path)
    while True:
        chain.append(d)
        up = os.path.dirname(d)
        if up == d:
            break
        d = up
    metas = [(d, read_folder(d)) for d in reversed(chain)]
    for d, meta in metas:
        if _apply(out, meta.get("folder")):
            used.append(os.path.basename(d) or d)
    title = title_of(path)
    for d, meta in reversed(metas):                       # the nearest folder that knows this title
        if title in meta.get("titles", {}):
            if _apply(out, meta["titles"][title]):
                used.append(title)
            break
    out["from"] = used
    return out


def save(folder: str, rule: dict, title: str = "") -> str:  #vers 1
    """Store the folder's settings (title '') or one title's; all-auto settings are removed.
    Returns where they went."""
    folder = os.path.abspath(folder)
    meta = read_folder(folder)
    rule = {k: rule.get(k, v) for k, v in DEFAULT.items() if rule.get(k, v) not in ("", "auto")}
    if title:
        titles = meta.setdefault("titles", {})
        if rule:
            titles[title] = rule
        else:
            titles.pop(title, None)
        if not titles:
            meta.pop("titles")
    elif rule:
        meta["folder"] = rule
    else:
        meta.pop("folder", None)
    target = os.path.join(folder, META)
    try:
        if meta:
            with open(target, "w", encoding="utf-8") as f:
                json.dump(meta, f, indent=1)
        elif os.path.exists(target):
            os.remove(target)
        return target
    except OSError:                                       # read-only: keep it in Morosa's config
        from apps.methods import config
        d = config._load()
        rules = d.setdefault("disc_rules", {})
        if meta:
            rules[os.path.realpath(folder)] = meta
        else:
            rules.pop(os.path.realpath(folder), None)
        config.CONFIG.parent.mkdir(parents=True, exist_ok=True)
        config.CONFIG.write_text(json.dumps(d, indent=1), encoding="utf-8")
        return str(config.CONFIG)


def describe(rule: dict) -> str:  #vers 1
    """'CDTV, profile My CDTV, Fast RAM on' for a message."""
    parts = [rule.get("machine") or "machine by name"]
    if rule.get("profile"):
        parts.append(f"profile {rule['profile']}")
    if rule.get("fast", "auto") != "auto":
        parts.append(f"Fast RAM {rule['fast']}")
    return ", ".join(parts)
