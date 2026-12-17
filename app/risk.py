"""Mutually exclusive receipt pools keep cancellation and sales shocks separate."""


def scenarios(projection, stress, policy):
    rows = []
    for row in projection:
        ordinary, booked, costs = row["ordinary"], row["booked"], row["operating"]
        needs = row["needs"] + row["bills"]
        base = ordinary + booked - costs - needs
        lost = (max(0, ordinary) * stress + 9999) // 10000
        cancellations = (booked * max(stress, policy["cancellations"]) + 9999) // 10000
        pressure = (costs * policy["costPressure"] + 9999) // 10000
        rows.append(
            dict(
                row,
                base=base,
                stress=base - lost - cancellations - pressure,
                optimistic=base + max(0, ordinary) * policy["upside"] // 10000,
            )
        )
    return rows
