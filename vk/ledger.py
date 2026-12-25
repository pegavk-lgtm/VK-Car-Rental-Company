"""Generate synthetic operating data and summarize daily accruals."""

import random
from datetime import date, timedelta

import pandas as pd

from vk import DATA

RATES = {"Economy": 45, "Standard": 59, "SUV": 85, "Premium": 119}
BRANCHES = ["O'Hare", "Midway", "Downtown"]
START, STOP = date(2024, 1, 1), date(2026, 1, 1)


def generate():
    rng = random.Random(424)
    fleet, bookings, service, daily = [], [], [], []
    for i in range(96):
        car = f"VK{i + 101}"
        branch = BRANCHES[i % 3]
        category = (
            "Economy",
            "Standard",
            "SUV",
            "Economy",
            "Premium",
            "SUV",
            "Standard",
            "Economy",
        )[i % 8]
        fleet.append([car, branch, category])
        day = START
        while day < STOP:
            summer = day.month in (6, 7, 8, 12)
            demand = (0.49 if summer else 0.34) + (0.08 if branch == "O'Hare" else 0)
            days, revenue, extra, ref, state = 1, 0, 0, "", "Available"
            r = rng.random()
            if r < 0.045:
                state = "Service"
                days = min(rng.choice([1, 2, 3]), (STOP - day).days)
                reason, extra = rng.choice(
                    [
                        ("Oil change", 85),
                        ("Tire replacement", 445),
                        ("Brake service", 320),
                    ]
                )
                service.append([car, day, days, reason, extra])
            elif r < demand + 0.045:
                duration = min(
                    rng.choice([1, 2, 2, 3, 3, 4, 5, 7, 10]), (STOP - day).days
                )
                rate = RATES[category] + (10 if summer else 0)
                canceled = rng.random() < 0.105
                bid = f"R{len(bookings) + 10001}"
                bookings.append(
                    [
                        bid,
                        car,
                        f"C{rng.randint(1000, 8999)}",
                        day - timedelta(days=rng.randint(1, 52)),
                        day,
                        day + timedelta(days=duration),
                        rate,
                        "Canceled" if canceled else "Completed",
                        0 if canceled else duration * rate,
                    ]
                )
                if not canceled:
                    days, revenue, extra, ref, state = duration, rate, 18, bid, "Rented"
            for n in range(days):
                cost = 12 + RATES[category] // 10 + (extra if n == 0 else 0)
                daily.append([day, car, state, ref, revenue, cost])
                day += timedelta(days=1)
    DATA.mkdir(exist_ok=True)
    for name, rows, columns in [
        ("fleet", fleet, "vehicle branch category"),
        (
            "reservations",
            bookings,
            "reservation vehicle customer booked pickup returned rate status total",
        ),
        ("maintenance", service, "vehicle start days work cost"),
        ("daily", daily, "date vehicle state reservation revenue expenses"),
    ]:
        pd.DataFrame(rows, columns=columns.split()).to_csv(
            DATA / f"{name}.csv.gz",
            index=False,
            compression={"method": "gzip", "mtime": 0},
        )


def load():
    fleet = pd.read_csv(DATA / "fleet.csv.gz")
    return pd.read_csv(DATA / "daily.csv.gz", parse_dates=["date"]).merge(
        fleet, on="vehicle", validate="many_to_one"
    )


def summarize(frame):
    rented = frame.state.eq("Rented")
    end = frame[frame.date == frame.date.max()]
    return dict(
        revenue=int(frame.revenue.sum()),
        expenses=int(frame.expenses.sum()),
        rentals=frame.reservation.nunique(),
        utilization=rented.mean(),
        available=int(end.state.eq("Available").sum()),
        fleet=len(end),
        service=int(end.state.eq("Service").sum()),
    )


if __name__ == "__main__":
    generate()
