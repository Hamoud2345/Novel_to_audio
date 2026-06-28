"""Best-effort gender guessing for character names.

Used for two things: resolving pronouns during dialogue attribution
("he said" -> the most recent male speaker) and picking a fitting voice during
casting. It is a heuristic, not ground truth — honorifics first, then a modest
list of common given names, then "unknown".
"""

from __future__ import annotations

_MALE_HONORIFICS = {
    "mr", "sir", "lord", "king", "prince", "father", "brother", "uncle",
    "master", "duke", "baron", "count", "captain", "colonel", "sergeant",
    "general", "dr",  # 'dr' is ambiguous but lands male slightly more often in classic fiction
}
_FEMALE_HONORIFICS = {
    "mrs", "ms", "miss", "lady", "queen", "princess", "mother", "sister",
    "aunt", "mistress", "duchess", "baroness", "countess", "madam", "madame",
}

_MALE_NAMES = {
    "james", "john", "robert", "michael", "william", "david", "richard",
    "joseph", "thomas", "charles", "henry", "george", "edward", "frank",
    "harry", "jack", "tom", "peter", "paul", "mark", "andrew", "daniel",
    "samuel", "benjamin", "arthur", "albert", "philip", "walter", "victor",
    "oliver", "jacob", "noah", "ethan", "alexander", "nicholas", "sherlock",
    "watson", "gabriel", "leo", "max", "sam", "ben", "joe", "dan", "ned",
}
_FEMALE_NAMES = {
    "mary", "patricia", "jennifer", "linda", "elizabeth", "barbara", "susan",
    "jessica", "sarah", "karen", "nancy", "lisa", "margaret", "anna", "emma",
    "alice", "grace", "rose", "jane", "lucy", "helen", "clara", "ada", "ruth",
    "edith", "florence", "victoria", "charlotte", "amelia", "olivia", "sophia",
    "isabella", "mia", "ella", "lily", "katherine", "catherine", "kate", "beth",
    "anne", "ann", "molly", "polly", "nell", "irene", "agatha",
}


def guess_gender(name: str | None) -> str:
    """Return ``"male"``, ``"female"`` or ``"unknown"`` for a character name."""
    if not name:
        return "unknown"
    tokens = [t.strip(".,").lower() for t in name.split() if t.strip(".,")]
    if not tokens:
        return "unknown"

    first = tokens[0]
    if first in _MALE_HONORIFICS:
        return "male"
    if first in _FEMALE_HONORIFICS:
        return "female"

    for tok in tokens:
        if tok in _MALE_NAMES:
            return "male"
        if tok in _FEMALE_NAMES:
            return "female"
    return "unknown"
