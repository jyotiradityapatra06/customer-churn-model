#!/usr/bin/env python3
"""ChurnIQ synthetic data generator. ALL DATA IS SYNTHETIC (fictional company).

Usage: python generate_churniq.py [--customers 15000] [--seed 42] [--out data]
                                  [--activity-scale 1.0] [--support-scale 1.0]
"""
import argparse
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

START = date(2025, 1, 15)       # first possible registration
LAST_REG = date(2026, 5, 31)    # last possible registration
END = date(2026, 6, 30)         # data extract date
GRACE = 30                      # days after expiry before a customer is churned
SNAPSHOT = date(2026, 3, 31)    # cutoff for the leakage-safe ML labels
HORIZON = 90                    # ML label looks this many days past SNAPSHOT

# name: (price INR, duration days)
PLANS = {
    "Student Monthly": (59, 30), "Individual Monthly": (119, 30),
    "Duo Monthly": (149, 30), "Family Monthly": (179, 30),
    "Individual Quarterly": (329, 90), "Individual Annual": (1189, 365),
}
CITIES = ["Mumbai", "Delhi", "Bengaluru", "Hyderabad", "Chennai", "Kolkata", "Pune",
          "Ahmedabad", "Jaipur", "Lucknow", "Bhubaneswar", "Indore", "Kochi", "Guwahati"]
CITY_P = [.15, .14, .14, .10, .09, .08, .08, .06, .04, .035, .025, .025, .02, .015]
SOURCES = ["Organic", "Paid Social", "Referral", "App Store", "Telecom Bundle", "Influencer"]
SOURCE_P = [.27, .22, .14, .18, .11, .08]
SOURCE_RISK = {"Organic": -.1, "Paid Social": .2, "Referral": -.25,
               "App Store": 0, "Telecom Bundle": .15, "Influencer": .25}
ISSUES = ["Payment/Billing", "Playback/Streaming", "App Crash", "Account/Login",
          "Content Availability", "Subscription/Cancellation"]
ISSUE_P = [.24, .23, .17, .13, .13, .10]


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


def pick(rng, items, p):
    return items[rng.choice(len(items), p=np.array(p) / sum(p))]


def segment_and_plan(rng, age):
    if age <= 23 and rng.random() < .75:
        seg = "Student"
    elif age <= 32:
        seg = pick(rng, ["Young Professional", "Casual Listener", "Audiophile"], [.6, .28, .12])
    else:
        seg = pick(rng, ["Family", "Working Adult", "Casual Listener", "Audiophile"], [.33, .35, .22, .10])
    names = list(PLANS)
    weights = {
        "Student":            [.72, .18, .03, .01, .04, .02],
        "Young Professional": [.01, .55, .13, .04, .16, .11],
        "Family":             [0, .12, .14, .58, .07, .09],
        "Working Adult":      [0, .50, .12, .10, .14, .14],
        "Casual Listener":    [.03, .70, .09, .06, .09, .03],
        "Audiophile":         [.02, .35, .06, .07, .22, .28],
    }[seg]
    return seg, pick(rng, names, weights)


def simulate(n, seed, activity_scale, support_scale):
    rng = np.random.default_rng(seed)
    customers, subs, acts, tickets, events, labels, ml = [], [], [], [], [], [], []

    # acquisition grows over time and has some festive-season peaks
    days = pd.date_range(START, LAST_REG)
    w = np.linspace(.8, 1.35, len(days)) * np.where(days.month.isin([10, 11, 1]), 1.25, 1.0)
    reg_dates = np.sort(rng.choice(len(days), size=n, p=w / w.sum()))

    for i in range(n):
        cid = f"CUS{i+1:06d}"
        reg = START + timedelta(days=int(reg_dates[i]))
        age = int(np.clip(rng.gamma(5.2, 3.0) + 14, 18, 68))
        seg, plan = segment_and_plan(rng, age)
        source = pick(rng, SOURCES, SOURCE_P)
        gender = pick(rng, ["Male", "Female", "Non-binary"], [.54, .44, .02])
        city = pick(rng, CITIES, CITY_P)
        customers.append((cid, reg, age if rng.random() > .062 else None,
                          gender if rng.random() > .048 else None,
                          city if rng.random() > .037 else None, source, seg))

        # latent traits (never exported)
        loyalty = rng.normal(0, .75)
        base_freq = rng.beta(2.2, 2.0)                 # share of days active
        base_minutes = rng.lognormal(3.9, .45) * (1.35 if seg == "Audiophile" else 1)
        irregular = rng.random() < .15
        autorenew = rng.random() < (.66 if source != "Telecom Bundle" else .5)
        method = pick(rng, ["UPI", "Credit Card", "Debit Card", "Net Banking", "Wallet"],
                      [.50, .18, .18, .05, .09])

        engagement, declining = 1.0, False
        my_tickets = []        # (date, unresolved, csat)
        month_factor = {}      # 30-day block -> (engagement, multiplier)
        covered, churn_dates = [], []
        start = reg + timedelta(days=int(min(rng.exponential(4), 25)))
        txn_date = start
        first_start = start
        last_active = None
        renewals = 0
        final = None           # (churn_date, reason) if churned at END

        while txn_date <= END:
            price, dur = PLANS[plan]
            expiry = start + timedelta(days=dur - 1)
            discount = (pick(rng, [0, .25, .5], [.65, .2, .15]) if renewals == 0
                        else pick(rng, [0, .1, .2], [.89, .07, .04]))
            sub = [None, cid, plan, method, txn_date, price, round(price * (1 - discount), 2),
                   start, expiry, autorenew, "Not Cancelled", None]
            subs.append(sub)
            covered.append((start, expiry))

            # ---- walk through the cycle in blocks of up to 30 days ----
            block = start
            cycle_unresolved = 0
            while block <= min(expiry, END):
                block_end = min(block + timedelta(days=29), expiry, END)
                length = (block_end - block).days + 1
                if not declining and rng.random() < .065:
                    declining = True
                elif declining and rng.random() < .08:
                    declining = False
                target = .22 if declining else 1.0
                engagement = float(np.clip(engagement + .45 * (target - engagement)
                                           + rng.normal(0, .09), .05, 1.5))
                mult = rng.lognormal(0, .65) if irregular else rng.lognormal(0, .18)
                month_factor[block] = (engagement, block_end, mult)

                rate = .085 * support_scale * (1.5 if declining else 1) * (1.4 if loyalty < -.6 else 1)
                for _ in range(rng.poisson(rate * length / 30)):
                    d = block + timedelta(days=int(rng.integers(length)))
                    issue = pick(rng, ISSUES, ISSUE_P)
                    # repeat contacts are harder to close
                    p_bad = .17 + (.14 if my_tickets and my_tickets[-1][1] else 0)
                    u = rng.random()
                    if (END - d).days < 7 and rng.random() < .5:
                        status = "Pending"
                    elif u < p_bad:
                        status = "Unresolved"
                    elif u < p_bad + .09:
                        status = "Escalated"
                    else:
                        status = "Resolved"
                    hours = round(float(rng.lognormal(2.5, 1.0)), 1) if status == "Resolved" else None
                    if hours is not None and d + timedelta(hours=hours) > END:
                        status, hours = "Pending", None
                    csat = None
                    if status != "Pending" and rng.random() < .68:
                        mean = 4.0 - (1.8 if status != "Resolved" else 0) - (.5 if hours and hours > 48 else 0)
                        csat = int(np.clip(round(rng.normal(mean, .9)), 1, 5))
                    bad = status in ("Unresolved", "Escalated")
                    cycle_unresolved += bad
                    my_tickets.append((d, bad, csat))
                    tickets.append([None, cid, d, issue, status, hours, csat])
                block = block_end + timedelta(days=1)

            if expiry + timedelta(days=1) > END:
                break   # still active at extract date

            # ---- renewal decision, using only information up to expiry ----
            recent = [t for t in my_tickets if (expiry - t[0]).days <= 120]
            unresolved = sum(t[1] for t in recent)
            low_csat = sum(1 for t in recent if t[2] is not None and t[2] <= 2)
            tenure_m = (expiry - first_start).days / 30
            logit = (-2.45
                     + 3.0 * max(0, 1 - engagement)
                     - .35 * (base_freq - .5)
                     + .55 * min(unresolved, 3) + .2 * min(low_csat, 3)
                     - .55 * np.log1p(tenure_m)
                     + (-.75 if autorenew else .65)
                     + SOURCE_RISK[source]
                     + {30: 0, 90: .45, 365: 1.15}[dur]   # longer term: bigger decision per renewal
                     + (.25 if discount >= .25 else 0)
                     - .6 * loyalty
                     + rng.normal(0, .55))
            leaves = rng.random() < sigmoid(logit)

            if not leaves:
                if autorenew and rng.random() < .965:
                    txn = expiry + timedelta(days=1)
                    nxt = txn
                else:   # manual renewal: early, or late but inside the grace period
                    offset = int(rng.integers(-5, 1)) if rng.random() < .45 else int(min(1 + rng.exponential(6), GRACE))
                    txn = expiry + timedelta(days=offset)
                    nxt = max(txn, expiry + timedelta(days=1))
                if txn > END:
                    break   # renewal not yet due / in grace at extract date
                renewals += 1
            else:
                if autorenew or rng.random() < .3:
                    sub[10] = "Cancelled"
                    sub[11] = max(txn_date, expiry - timedelta(days=int(rng.integers(0, 15))))
                churn_date = expiry + timedelta(days=GRACE + 1)
                if churn_date > END:
                    break   # outcome unknown: still in grace
                if unresolved >= 2 or (unresolved and rng.random() < .55):
                    reason = "Unresolved support issues"
                elif engagement < .6 and rng.random() < .75:
                    reason = "Low engagement"
                else:
                    reason = pick(rng, ["Price", "Switched to competitor", "Payment failure",
                                        "Content availability", "Unknown"], [.3, .24, .15, .13, .18])
                churn_dates.append(churn_date)
                events.append([cid, expiry, churn_date, reason, None])
                final = (churn_date, reason)
                if rng.random() >= .13:
                    break
                # win-back: returns some time after churning
                txn = churn_date + timedelta(days=int(5 + rng.exponential(60)))
                if txn > END:
                    break
                events[-1][4] = txn
                final, nxt = None, txn
                engagement, declining, renewals = 1.0, False, 0

            # occasional plan / setting changes
            if rng.random() < .045:
                plan = pick(rng, [p for p in PLANS if p != plan and (seg == "Student" or p != "Student Monthly")],
                            [1] * len([p for p in PLANS if p != plan and (seg == "Student" or p != "Student Monthly")]))
            if rng.random() < .03:
                autorenew = not autorenew
            start, txn_date = nxt, txn

        # ---- activity: sampled daily summaries, only while covered or in grace ----
        windows = []
        for k, (s, e) in enumerate(covered):
            nxt_start = covered[k + 1][0] if k + 1 < len(covered) else None
            gap_end = e + timedelta(days=GRACE)
            if nxt_start:
                gap_end = min(gap_end, nxt_start - timedelta(days=1))
            windows.append((s, min(e, END), 1.0))
            if gap_end > e and e < END:
                windows.append((e + timedelta(days=1), min(gap_end, END), .3))  # free-tier listening
        blocks = sorted(month_factor.items())
        for s, e, damp in windows:
            d = s
            while d <= e:
                eng, mult = 1.0, 1.0
                for b, (g, b_end, m) in blocks:
                    if b <= d:
                        eng, mult = g, m
                    else:
                        break
                chunk_end = min(d + timedelta(days=29), e)
                length = (chunk_end - d).days + 1
                expected = 4.6 * activity_scale * (.35 + 1.3 * base_freq) * eng * mult * damp * length / 30
                k = min(int(rng.poisson(expected)), length)
                for off in sorted(rng.choice(length, size=k, replace=False)):
                    day = d + timedelta(days=int(off))
                    minutes = int(np.clip(base_minutes * (.45 + .55 * eng) * rng.lognormal(0, .5), 2, 720))
                    songs = max(1, int(round(minutes / rng.uniform(3.0, 4.3))))
                    unique = max(1, int(round(songs * rng.beta(7, 3))))
                    sessions = max(1, min(songs, int(rng.poisson(minutes / 38) + 1)))
                    acts.append((None, cid, day, minutes, songs, min(unique, songs), sessions, last_active))
                    last_active = day
                d = chunk_end + timedelta(days=1)

        # ---- labels ----
        labels.append((cid, END, int(final is not None),
                       final[0] if final else None, final[1] if final else None))

        # ML snapshot: customers with paid access on SNAPSHOT
        if any(s <= SNAPSHOT <= e for s, e in covered):
            horizon_end = SNAPSHOT + timedelta(days=HORIZON)
            hit = [c for c in churn_dates if SNAPSHOT < c <= horizon_end]
            ml.append((cid, SNAPSHOT, horizon_end, int(bool(hit))))

    return customers, subs, acts, tickets, events, labels, ml


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--customers", type=int, default=15000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--activity-scale", type=float, default=1.0)
    ap.add_argument("--support-scale", type=float, default=1.0)
    ap.add_argument("--out", default="data")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    cust, subs, acts, tix, events, labels, ml = simulate(
        a.customers, a.seed, a.activity_scale, a.support_scale)

    def frame(rows, cols, sort=None, idcol=None, prefix=None):
        df = pd.DataFrame(rows, columns=cols)
        if sort:
            df = df.sort_values(sort, kind="stable").reset_index(drop=True)
        if idcol:
            df[idcol] = [f"{prefix}{i+1:07d}" for i in range(len(df))]
        return df

    tables = {
        "customers": frame(cust, ["customer_id", "registration_date", "age", "gender", "city",
                                  "subscription_source", "customer_segment"]),
        "subscriptions": frame(subs, ["transaction_id", "customer_id", "subscription_plan", "payment_method",
                                      "transaction_date", "plan_price", "actual_amount_paid",
                                      "subscription_start_date", "subscription_expiry_date", "auto_renew",
                                      "cancellation_status", "cancellation_date"],
                               ["transaction_date", "customer_id"], "transaction_id", "TXN"),
        "customer_activity": frame(acts, ["activity_id", "customer_id", "activity_date", "listening_minutes",
                                          "songs_played", "unique_songs_played", "sessions_count",
                                          "last_active_date"],
                                   ["activity_date", "customer_id"], "activity_id", "ACT"),
        "support_interactions": frame(tix, ["interaction_id", "customer_id", "interaction_date",
                                            "issue_category", "resolution_status", "resolution_time_hours",
                                            "customer_satisfaction_score"],
                                      ["interaction_date", "customer_id"], "interaction_id", "SUP"),
        "churn_labels": frame(labels, ["customer_id", "observation_date", "churn", "churn_date", "churn_reason"]),
        "churn_events": frame(events, ["customer_id", "expiry_date", "churn_date", "churn_reason",
                                       "reactivation_date"], ["churn_date", "customer_id"]),
        "ml_snapshot_labels": frame(ml, ["customer_id", "snapshot_date", "horizon_end_date", "churn_next_90d"]),
    }
    tables["customers"]["age"] = tables["customers"]["age"].astype("Int64")
    s = tables["support_interactions"]
    s["customer_satisfaction_score"] = s["customer_satisfaction_score"].astype("Int64")
    for name, df in tables.items():
        df.to_csv(out / f"{name}.csv", index=False)
        print(f"{name:22s}{len(df):>10,}")


if __name__ == "__main__":
    main()
