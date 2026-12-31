"""Directional stress tests. Questions are editorial prompts, never findings."""

from itertools import permutations


def challenges(seats):
    """Use the leading supported case per seat to bound the round to n*(n-1)."""
    return [
        {"author": author, "target": target, "origin": "BrainForge",
         "author_case": own["case"], "target_case": other["case"],
         "proposal": other["proposal"], "question": own["check"],
         "target_check": other["check"],
         "follow_up": "Si la propuesta supera su propia prueba pero falla esta comprobación, "
                      "¿qué habría que cambiar antes de ampliarla?"}
        for (author, own), (target, other) in permutations(seats.items(), 2)
    ]


def enterprise_challenges(positions):
    seats = {}
    for row in positions:
        if row["status"] != "supported":
            continue
        if row["guidance"]:
            item = row["guidance"][0]
            seats[row["expert"]] = dict(case=item["case"], proposal=item["application"], check=item["test"])
        elif row["patterns"]:
            item = row["patterns"][0]
            seats[row["expert"]] = dict(case=f"pattern-{item['version']}", proposal=item["summary"],
                                        check=item["test"])
    return challenges(seats)
