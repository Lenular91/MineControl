"""The rooms and the maps of a game do the same things: what they share is written once (ADR 0100, ADR 0101).

Every command of the data pack stays in the memory of the server, played or not. A room was a copy of its game, with its
own name everywhere, and a map had its own coordinates besides. When a function is the same for all the arenas of a game
but for that name and some numbers, it is kept once, as a macro, that receives them:
``function minijeux:partage/rush/-/partie {i:"rush_s2"}``, ``... /dropper/-/course {i:"dropper_m4",a:"11500"}``. The game
reads a macro the first time somebody plays there, then keeps what it read for eight arenas: nothing is slower after that.

Nothing is lost: ``spread`` gives back every function as it was, and the bundle is not written otherwise.
"""

import re

NS = "minijeux"
ROOT = "partage"
MARK = "-"  # stands for the id in the path of what is shared
LEAST = 3  # lines: below, a call would save nothing
CALL = re.compile(rf"(?:^|(?<= run ))function {NS}:([a-z0-9_/\0]+)$", re.M)
SHARED = re.compile(rf"function {NS}:{ROOT}/([a-z0-9_]+)/([a-z0-9_/-]+) \{{([^{{}}]+)\}}$", re.M)
GIVEN = re.compile(r'([a-z]+):"([^"]*)"')
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
KEPT = 8  # readings of a macro that the game keeps
MOST = 40  # numbers a function receives: with more, it is another function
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


def groups(arenas):
    """The arenas of a game, by as many as the game keeps the readings of a macro for."""
    return [arenas[k : k + KEPT] for k in range(0, len(arenas), KEPT)]


def _letters(k):
    """The name of what a macro receives: a, b... « i » is the arena."""
    name = ""
    while True:
        k, one = divmod(k, 25)
        name = "abcdefghjklmnopqrstuvwxyz"[one] + name
        if not k:
            return name
        k -= 1


def _alike(texts):
    """The text the arenas share, cut at the numbers, and these numbers arena by arena. None: they differ otherwise."""
    if len({NUMBER.sub("\1", text) for text in texts}) > 1:
        return None
    return NUMBER.split(texts[0]), list(zip(*(NUMBER.findall(text) for text in texts)))


def share(functions, families, others=()):
    """functions: text by name; families: the arenas of each game, by the first one; others: the files that may name a function."""
    bound = _bound(functions, others)
    called = {name for text in functions.values() for name in CALL.findall(text)}
    kept, became = {}, {}  # by game and path: the text, cut, and its numbers; what each function became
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
            alike = _alike([named[arena].sub("\0", functions[twin]) for arena, twin in twins.items()])
            if alike is None or len({one for one in alike[1] if len(set(one)) > 1}) > MOST:
                continue
            path = named[base].sub(MARK, name)
            kept[base, path] = alike
            became |= {twin: (base, path, arena) for arena, twin in twins.items()}

    # What a function receives: the numbers that change with the arena, and those of the functions it calls in turn
    whole = lambda key: "".join(
        x for pair in zip(kept[key][0], [*(n[0] for n in kept[key][1]), ""]) for x in pair
    )
    calls = {
        (base, path): {
            (base, name.replace("\0", MARK)) for name in CALL.findall(whole((base, path))) if "\0" in name
        }
        & kept.keys()
        for base, path in kept
    }
    needs = {key: {one for one in numbers if len(set(one)) > 1} for key, (_, numbers) in kept.items()}
    again = True
    while again:
        again = False
        for key, inner in calls.items():
            more = set().union(*(needs[one] for one in inner)) - needs[key]
            if more:
                needs[key] |= more
                again = True
    takes = {key: {one: _letters(k) for k, one in enumerate(sorted(needs[key]))} for key in kept}

    def shared(key, arena, value):
        """The call of what is shared; value: how the caller writes a number."""
        given = [f'i:"{arena}"', *(f'{name}:"{value(one)}"' for one, name in takes[key].items())]
        return f"function {NS}:{ROOT}/{key[0]}/{key[1]} {{{','.join(given)}}}"

    def turned(found):
        if found[1] not in became:
            return found[0]
        base, path, arena = became[found[1]]
        where = families[base].index(arena)
        return shared((base, path), arena, lambda one: one[where])

    out = {name: CALL.sub(turned, text) for name, text in functions.items() if name not in became}
    for key, (parts, numbers) in kept.items():
        mine = takes[key]

        def inner(found):
            own = key[0], found[1].replace("\0", MARK)  # noqa: B023
            if "\0" in found[1] and own in kept:
                return shared(own, "$(i)", lambda one: f"$({mine[one]})")  # noqa: B023
            return turned(found)

        text = "".join(
            x
            for part, one in zip(parts, [*numbers, ("",)])
            for x in (part, f"\2{mine[one]}\3" if one in mine else one[0])
        )
        text = CALL.sub(inner, text).replace("\0", "$(i)").replace("\2", "$(").replace("\3", ")")
        out[f"{ROOT}/{key[0]}/{key[1]}"] = "".join(
            ("$" if "$(" in line else "") + line for line in text.splitlines(keepends=True)
        )
    assert spread(out) == functions
    return out


def spread(functions):
    """Every function as the game plays it, by the name it would have without the sharing."""
    out = {name: text for name, text in functions.items() if not name.startswith(ROOT + "/")}
    todo = [found.groups() for text in out.values() for found in SHARED.finditer(text)]
    arena = lambda given: dict(GIVEN.findall(given))["i"]
    plain = lambda text: SHARED.sub(lambda m: f"function {NS}:{m[2].replace(MARK, arena(m[3]))}", text)
    seen = set()
    while todo:
        base, path, given = one = todo.pop()
        if one in seen:
            continue
        seen.add(one)
        values = dict(GIVEN.findall(given))
        text = "".join(
            re.sub(r"\$\(([a-z]+)\)", lambda m: values[m[1]], line[1:]) if line[0] == "$" else line  # noqa: B023
            for line in functions[f"{ROOT}/{base}/{path}"].splitlines(keepends=True)
        )
        name = path.replace(MARK, values["i"])
        assert out.get(name, plain(text)) == plain(text), name  # called twice, with the same numbers
        out[name] = plain(text)
        todo += [found.groups() for found in SHARED.finditer(text)]
    return {name: plain(text) for name, text in out.items()}
