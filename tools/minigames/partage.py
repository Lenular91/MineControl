"""The rooms and the maps of a game do the same things: what they share is written once (ADR 0100).

Every command of the data pack stays in the memory of the server, played or not. A room was a copy of its game, with its
own name everywhere. When a function is the same for all the arenas of a game but for that name, it is kept once, as a
macro: ``function minijeux:partage/rush/-/partie {i:"rush_s2"}``. The game reads a macro the first time somebody plays
there, then keeps what it read for eight arenas: nothing is slower after that.

Nothing is lost: ``spread`` gives back every function as it was, and the bundle is not written otherwise.
"""

import re

NS = "minijeux"
ROOT = "partage"
MARK = "-"  # stands for the id in the path of what is shared
LEAST = 3  # lines: below, a call would save nothing
CALL = re.compile(rf"(?:^|(?<= run ))function {NS}:([a-z0-9_/\0]+)$", re.M)
SHARED = re.compile(rf'function {NS}:{ROOT}/([a-z0-9_]+)/([a-z0-9_/-]+) \{{i:"([^"]+)"\}}$', re.M)
PATH = re.compile(r"[a-z0-9_]+(?:/[a-z0-9_]+)+")


def _named(arena):
    """The name of an arena, alone: « rush » is not in « rush_s2 »."""
    return re.compile(rf"(?<![a-z0-9]){arena}(?![a-z0-9]|_[sm]\d)")


def _bound(functions, others):
    """The functions that something else than a plain call names: a schedule, an advancement, a list in a storage."""
    bound = set()
    for text in functions.values():
        bound |= set(PATH.findall(CALL.sub("", text)))
    for text in others:
        bound |= set(PATH.findall(text))
    moving = [  # « function minijeux:$(i)/partie »
        re.compile(re.sub(r"\\\$\\\(\w+\\\)", "[a-z0-9_]+", re.escape(name)))
        for text in functions.values()
        for name in re.findall(rf"function {NS}:([a-z0-9_/$()]*\$\([a-z0-9_/$()]*)", text)
        if not re.fullmatch(r"\$\(\w+\)", name)  # a whole name comes from a storage, that holds it in full
    ]
    return bound | {name for name in functions if any(m.fullmatch(name) for m in moving)}


def share(functions, families, others=()):
    """functions: text by name; families: the arenas of each game; others: the files that may name a function."""
    bound = _bound(functions, others)
    called = {name for text in functions.values() for name in CALL.findall(text)}
    kept, groups = {}, {}  # the texts, "\0" for the id, by game and path; what each function became
    for base, arenas in families.items():
        named = {arena: _named(arena) for arena in arenas}
        for name, text in functions.items():
            if (
                len(arenas) < 2
                or len(named[base].findall(name)) != 1
                or text.count("\n") < LEAST
                or "$(" in text
            ):
                continue
            twins = {arena: named[base].sub(arena, name) for arena in arenas}
            if bound & set(twins.values()) or not set(twins.values()) <= called & set(functions):
                continue
            if len({named[arena].sub("\0", functions[twin]) for arena, twin in twins.items()}) > 1:
                continue
            path = named[base].sub(MARK, name)
            kept[base, path] = named[base].sub("\0", text)
            groups |= {twin: (base, path, arena) for arena, twin in twins.items()}

    def shared(base, path, arena):
        return f'function {NS}:{ROOT}/{base}/{path} {{i:"{arena}"}}'

    def turned(text, base=None):
        """A text that calls what is shared; in a shared one, the functions of the same arena too."""

        def one(found):
            name = found[1]
            if name in groups:
                return shared(*groups[name])
            own = base, name.replace("\0", MARK)
            return shared(*own, "\0") if "\0" in name and own in kept else found[0]

        return CALL.sub(one, text)

    out = {name: turned(text) for name, text in functions.items() if name not in groups}
    for (base, path), text in kept.items():
        out[f"{ROOT}/{base}/{path}"] = "".join(
            ("$" if "\0" in line else "") + line.replace("\0", "$(i)")
            for line in turned(text, base).splitlines(keepends=True)
        )
    assert spread(out) == functions
    return out


def spread(functions):
    """Every function as the game plays it, by the name it would have without the sharing."""
    out = {name: text for name, text in functions.items() if not name.startswith(ROOT + "/")}
    todo = [found.groups() for text in out.values() for found in SHARED.finditer(text)]
    plain = lambda text: SHARED.sub(lambda m: f"function {NS}:{m[2].replace(MARK, m[3])}", text)
    seen = set()
    while todo:
        base, path, arena = one = todo.pop()
        if one in seen:
            continue
        seen.add(one)
        text = "".join(
            line[1:].replace("$(i)", arena) if line[0] == "$" else line
            for line in functions[f"{ROOT}/{base}/{path}"].splitlines(keepends=True)
        )
        out[path.replace(MARK, arena)] = text
        todo += [found.groups() for found in SHARED.finditer(text)]
    return {name: plain(text) for name, text in out.items()}
