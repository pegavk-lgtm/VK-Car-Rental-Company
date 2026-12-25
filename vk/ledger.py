"""Generate synthetic operating data and summarize daily accruals."""

import random
from datetime import date, timedelta

import pandas as pd

from vk import DATA, ROOT

RATES = {"Economy": 45, "Standard": 59, "SUV": 85, "Premium": 119}
BRANCHES = ["O'Hare", "Midway", "Downtown"]
START, STOP = date(2024, 1, 1), date(2026, 1, 1)


MODELS = {
    "Economy": ("Kia Rio", "Nissan Versa", "Mitsubishi Mirage", "Chevrolet Spark"),
    "Standard": ("Honda Accord", "Toyota Camry", "Hyundai Sonata", "Kia K5"),
    "SUV": ("Toyota RAV4", "Honda CR-V", "Mazda CX-5", "Ford Escape"),
    "Premium": ("Lexus ES", "BMW 330i", "Audi A4", "Volvo S60"),
}


def quote_cents(rng, category, branch, pickup, lead, days):
    """Lock a quote at pickup, with variable premiums above the listed floor."""
    base = RATES[category]
    seasonal = 10 if pickup.month in (6, 7, 8, 12) else 0
    premium = rng.triangular(0, 0.20, 0.04)
    premium += {"O'Hare": 0.09, "Midway": 0.05, "Downtown": 0}[branch]
    if pickup.weekday() in (4, 5):
        premium += 0.06
    if lead <= 3:
        premium += 0.12
    if days >= 7:
        premium -= 0.10
    return (base + seasonal) * 100 + max(0, round(base * 100 * premium))


def generate():
    rng = random.Random(424)
    # A second seed lets prices and usage vary without moving existing bookings.
    details = random.Random(202412)
    fleet, bookings, service, daily = [], [], [], []
    occupied = set()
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
        model = details.choice(MODELS[category])
        allocation = 850 + 13 * RATES[category] + details.randint(0, 375)
        fleet.append([car, branch, category, model, allocation / 100])
        day = START
        while day < STOP:
            summer = day.month in (6, 7, 8, 12)
            demand = (0.49 if summer else 0.34) + (0.08 if branch == "O'Hare" else 0)
            days, revenue, extra, ref, state = 1, 0, 0, "", "Available"
            typical_miles = 0
            r = rng.random()
            if r < 0.045:
                state = "Service"
                days = min(rng.choice([1, 2, 3]), (STOP - day).days)
                reason, estimate = rng.choice(
                    [
                        ("Oil change", 85),
                        ("Tire replacement", 445),
                        ("Brake service", 320),
                    ]
                )
                extra = round(estimate * details.uniform(0.83, 1.22) * 100)
                service.append([car, day, days, reason, extra / 100])
            elif r < demand + 0.045:
                duration = min(
                    rng.choice([1, 2, 2, 3, 3, 4, 5, 7, 10]), (STOP - day).days
                )
                canceled = rng.random() < 0.105
                bid = f"R{len(bookings) + 10001}"
                customer = rng.randint(1000, 8999)
                lead = rng.randint(1, 52)
                rate = quote_cents(details, category, branch, day, lead, duration)
                if not canceled:
                    # Repeat customers can return, but cannot have concurrent rentals.
                    dates = [day + timedelta(days=n) for n in range(duration)]
                    while any((customer, d) in occupied for d in dates):
                        customer = details.randint(1000, 8999)
                    occupied.update((customer, d) for d in dates)
                bookings.append(
                    [
                        bid,
                        car,
                        f"C{customer}",
                        day - timedelta(days=lead),
                        day,
                        day + timedelta(days=duration),
                        rate / 100,
                        "Canceled" if canceled else "Completed",
                        0 if canceled else duration * rate / 100,
                    ]
                )
                if not canceled:
                    days, revenue, extra, ref, state = (
                        duration,
                        rate,
                        details.randint(1250, 2850),
                        bid,
                        "Rented",
                    )
                    typical_miles = details.choice([26, 42, 65, 85, 118, 155])
            for n in range(days):
                miles = round(typical_miles * details.uniform(0.35, 1.6)) if ref else 0
                cost = allocation + miles * 4 + (extra if n == 0 else 0)
                daily.append(
                    [
                        f"{car}-{day:%Y%m%d}",
                        day,
                        car,
                        state,
                        ref,
                        revenue / 100,
                        cost / 100,
                        miles,
                    ]
                )
                day += timedelta(days=1)
    DATA.mkdir(exist_ok=True)
    for name, rows, columns in [
        ("fleet", fleet, "vehicle branch category model daily_allocation"),
        (
            "reservations",
            bookings,
            "reservation vehicle customer booked pickup returned rate status total",
        ),
        ("maintenance", service, "vehicle start days work cost"),
        (
            "daily",
            daily,
            "record_id date vehicle state reservation revenue expenses miles",
        ),
    ]:
        frame = pd.DataFrame(rows, columns=pd.Index(columns.split()))
        if name == "daily":
            frame = frame.sort_values(["date", "vehicle"])
        frame.to_csv(
            DATA / f"{name}.csv.gz",
            index=False,
            float_format="%.2f",
            lineterminator="\n",
            compression={"method": "gzip", "mtime": 0},
        )


def load():
    fleet = pd.read_csv(DATA / "fleet.csv.gz")
    daily = pd.read_csv(DATA / "daily.csv.gz", parse_dates=["date"])
    bookings = pd.read_csv(DATA / "reservations.csv.gz")[
        ["vehicle", "reservation", "customer", "pickup", "returned"]
    ]
    return daily.merge(fleet, on="vehicle", validate="many_to_one").merge(
        bookings, how="left", on=["vehicle", "reservation"], validate="many_to_one"
    )


def daily_records(frame):
    """Display the fleet together on each date, including days without rentals."""
    fields = [
        "date",
        "vehicle",
        "model",
        "state",
        "reservation",
        "revenue",
        "expenses",
        "miles",
        "branch",
        "category",
        "record_id",
        "customer",
    ]
    rows = frame[fields].copy()
    rows["date"] = rows.date.dt.strftime("%Y-%m-%d")
    return rows.fillna("")


def unique_rentals(frame):
    """Keep original contract dates, with amounts limited to the filtered period."""
    return (
        frame[frame.state.eq("Rented")]
        .groupby("reservation", as_index=False, sort=False)
        .agg(
            vehicle=("vehicle", "first"),
            model=("model", "first"),
            customer=("customer", "first"),
            pickup=("pickup", "first"),
            returned=("returned", "first"),
            days=("date", "size"),
            rate=("revenue", "first"),
            revenue=("revenue", "sum"),
            expenses=("expenses", "sum"),
            miles=("miles", "sum"),
            branch=("branch", "first"),
            category=("category", "first"),
        )
        .round({"revenue": 2, "expenses": 2})
        .sort_values(["pickup", "reservation"], ignore_index=True)
    )


def export_csv(records):
    return records.to_csv(index=False, float_format="%.2f", lineterminator="\n")


def summarize(frame):
    rented = frame.state.eq("Rented")
    end = frame[frame.date == frame.date.max()]
    return dict(
        revenue=round(float(frame.revenue.sum()), 2),
        expenses=round(float(frame.expenses.sum()), 2),
        rentals=frame.reservation.nunique(),
        utilization=rented.mean(),
        available=int(end.state.eq("Available").sum()),
        fleet=len(end),
        service=int(end.state.eq("Service").sum()),
    )


if __name__ == "__main__":
    generate()
    exports = ROOT / "exports"
    exports.mkdir(exist_ok=True)
    ledger = load()
    for filename, records in [
        ("vk-rentals.csv", unique_rentals(ledger)),
        ("vk-fleet.csv", daily_records(ledger)),
    ]:
        (exports / filename).write_text(
            export_csv(records), encoding="utf-8", newline=""
        )
