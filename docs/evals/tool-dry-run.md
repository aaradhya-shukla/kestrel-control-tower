# Tool dry run

> **No language model involved. These are tool outputs, not model answers.**

For each sample question from the brief and the West question: the tool call a scripted
model makes (`backend/tests/evals/dry_run.py`), run on the real store through the same
validation and scope path as `/ask`, and the tool's output exactly as returned. What a
real model would write from these outputs is unknown until `make evals` runs with a key.

Store built 2026-12-05T12:01:25.240464+05:30; as of 2026-06-30. Regenerate
with `cd backend && uv run python -m tests.evals.dry_run` after `make build`.

## q1_lowest_fill_outlets

**Question:** Which five outlets had the lowest case fill rate last month, excluding closed and test outlets?  
**View:** national  
**Call:** `lowest_fill_outlets({"period": "last_month", "n": 5})`

<details><summary>Tool output</summary>

```json
{
  "analysis": "lowest_fill_outlets",
  "label": "Lowest case fill outlets",
  "entity": "outlets",
  "definition": "The outlets with the lowest case fill rate in a period, worst first, ranked only among outlets with at least 5 orders in the period. Closed and deleted outlets are excluded here; test outlets are excluded everywhere. Each outlet shows its order count and cases short beside its rate, with the view's average for comparison. Same order set as the case fill rate; dated by order date.",
  "note": "Anything with few orders swings a lot from sample size alone, so a low rank does not by itself separate an outlet, route or warehouse from the rest. Read each rate with its order count and against the view's average.",
  "scope": {
    "region_id": null,
    "label": "National"
  },
  "period": {
    "label": "June 2026",
    "start": "2026-06-01",
    "end": "2026-06-30",
    "range": "1 Jun 2026 – 30 Jun 2026"
  },
  "params": {
    "n": 5,
    "min_orders": 5
  },
  "rows": [
    {
      "key": 565,
      "outlet_code": "OUT00565",
      "outlet_name": "Balaji Provision",
      "city": "Hyderabad",
      "region": "South",
      "orders": 5,
      "cases_short": 179.55833333333334,
      "value": 0.4146109541404042,
      "label": "OUT00565 Balaji Provision",
      "rank": 1,
      "formatted": "41.5%"
    },
    {
      "key": 272,
      "outlet_code": "OUT00272",
      "outlet_name": "Sri Stores",
      "city": "Mumbai",
      "region": "West",
      "orders": 6,
      "cases_short": 165.33333333333337,
      "value": 0.523076923076923,
      "label": "OUT00272 Sri Stores",
      "rank": 2,
      "formatted": "52.3%"
    },
    {
      "key": 102,
      "outlet_code": "OUT00102",
      "outlet_name": "Sri Stores",
      "city": "Guwahati",
      "region": "East",
      "orders": 6,
      "cases_short": 177.41666666666669,
      "value": 0.5645415311611544,
      "label": "OUT00102 Sri Stores",
      "rank": 3,
      "formatted": "56.5%"
    },
    {
      "key": 599,
      "outlet_code": "OUT00599",
      "outlet_name": "Royal Bazaar",
      "city": "Gurugram",
      "region": "North",
      "orders": 5,
      "cases_short": 148.94166666666663,
      "value": 0.628774976114319,
      "label": "OUT00599 Royal Bazaar",
      "rank": 4,
      "formatted": "62.9%"
    },
    {
      "key": 537,
      "outlet_code": "OUT00537",
      "outlet_name": "Shree Mart",
      "city": "Hyderabad",
      "region": "South",
      "orders": 8,
      "cases_short": 282.375,
      "value": 0.6299067257913017,
      "label": "OUT00537 Shree Mart",
      "rank": 5,
      "formatted": "63.0%"
    }
  ],
  "qualifying": 459,
  "min_qualifying": 5,
  "considered": 624,
  "ranked_among": "459 of 624 outlets had 5+ orders in this period",
  "excluded": {
    "closed_or_deleted": 96
  },
  "message": null,
  "view_average": {
    "label": "National average",
    "value": 0.8449454311512647,
    "formatted": "84.5%",
    "orders": 4376
  },
  "as_of": "2026-06-30",
  "data_built_at": "2026-12-05T12:01:25.240464+05:30"
}
```

</details>

## q2_otif_by_region

**Question:** What was OTIF by region for the last complete quarter?  
**View:** national  
**Call:** `otif_by_region({"period": "last_quarter"})`

<details><summary>Tool output</summary>

```json
{
  "analysis": "otif_by_region",
  "label": "OTIF by region",
  "definition": "OTIF for each region in a period (default: the last complete quarter), at the 95% in-full tolerance and at 80%, 85% and 90%, because strict in-full is near zero (no order line is ever delivered in full). Each region shows its order count. Dated by order date.",
  "scope": {
    "region_id": null,
    "label": "National"
  },
  "period": {
    "label": "Q1 FY27",
    "start": "2026-04-01",
    "end": "2026-06-30",
    "range": "1 Apr 2026 – 30 Jun 2026"
  },
  "params": {},
  "caveat": null,
  "as_of": "2026-06-30",
  "data_built_at": "2026-12-05T12:01:25.240464+05:30",
  "rows": [
    {
      "key": 1,
      "label": "West",
      "value": 0.006993006993006993,
      "formatted": "0.7%",
      "count": 2288,
      "numerator": 16,
      "denominator": 2288,
      "sensitivity": {
        "0.80": "60.3%",
        "0.85": "42.3%",
        "0.90": "13.2%",
        "0.95": "0.7%"
      }
    },
    {
      "key": 2,
      "label": "South",
      "value": 0.006640106241699867,
      "formatted": "0.7%",
      "count": 3012,
      "numerator": 20,
      "denominator": 3012,
      "sensitivity": {
        "0.80": "61.7%",
        "0.85": "42.2%",
        "0.90": "12.3%",
        "0.95": "0.7%"
      }
    },
    {
      "key": 3,
      "label": "North",
      "value": 0.00993271387375841,
      "formatted": "1.0%",
      "count": 3121,
      "numerator": 31,
      "denominator": 3121,
      "sensitivity": {
        "0.80": "63.2%",
        "0.85": "42.9%",
        "0.90": "14.1%",
        "0.95": "1.0%"
      }
    },
    {
      "key": 4,
      "label": "East",
      "value": 0.005780346820809248,
      "formatted": "0.6%",
      "count": 2249,
      "numerator": 13,
      "denominator": 2249,
      "sensitivity": {
        "0.80": "61.8%",
        "0.85": "41.9%",
        "0.90": "13.3%",
        "0.95": "0.6%"
      }
    },
    {
      "key": 5,
      "label": "Central",
      "value": 0.009472817133443162,
      "formatted": "0.9%",
      "count": 2428,
      "numerator": 23,
      "denominator": 2428,
      "sensitivity": {
        "0.80": "63.0%",
        "0.85": "44.2%",
        "0.90": "13.0%",
        "0.95": "0.9%"
      }
    }
  ],
  "total": {
    "value": 0.00786379599938922,
    "formatted": "0.8%",
    "count": 13098
  },
  "count_noun": "orders",
  "params_used": {
    "tolerance": 0.95,
    "on_time_minutes": 60
  }
}
```

</details>

## q3_returns_by_category

**Question:** Which categories drive the largest value of returns, and what is the leading reason code?  
**View:** national  
**Call:** `returns_by_category_reason({"period": "all_time"})`

<details><summary>Tool output</summary>

```json
{
  "analysis": "returns_by_category_reason",
  "label": "Returns by category and leading reason",
  "definition": "Credit notes per product category in a period (by return date), ranked by count, with the leading return reason code and its share in each category. Credited values are shown but flagged: they are implausibly low against the goods returned and half the notes are rejected or pending, so rank and compare by count, not value.",
  "scope": {
    "region_id": null,
    "label": "National"
  },
  "period": {
    "label": "All time",
    "start": "2025-01-01",
    "end": "2026-06-30",
    "range": "1 Jan 2025 – 30 Jun 2026"
  },
  "params": {},
  "caveat": {
    "text": "Credited values are not reliable: about a tenth of the goods returned at order price, with half the credit notes rejected or pending, and the two return sources disagree.",
    "findings": [
      "F-21",
      "F-40"
    ]
  },
  "as_of": "2026-06-30",
  "data_built_at": "2026-12-05T12:01:25.240464+05:30",
  "rows": [
    {
      "category": "Dairy",
      "notes": 1903,
      "credited_inr": 1181677.6800000002,
      "rejected": 487,
      "pending": 490,
      "reasons": [
        {
          "reason": "RT01_NEAR_EXPIRY",
          "notes": 654,
          "share": 0.34366789280084076,
          "share_formatted": "34.4%"
        },
        {
          "reason": "RT02_DAMAGE_TRANSIT",
          "notes": 435,
          "share": 0.22858644245927484,
          "share_formatted": "22.9%"
        },
        {
          "reason": "RT05_OVERSUPPLY",
          "notes": 302,
          "share": 0.1586967945349448,
          "share_formatted": "15.9%"
        },
        {
          "reason": "RT04_QUALITY",
          "notes": 216,
          "share": 0.11350499211770888,
          "share_formatted": "11.4%"
        },
        {
          "reason": "RT03_WRONG_SKU",
          "notes": 192,
          "share": 0.10089332632685234,
          "share_formatted": "10.1%"
        },
        {
          "reason": "RT06_COLD_CHAIN_BREACH",
          "notes": 104,
          "share": 0.05465055176037835,
          "share_formatted": "5.5%"
        }
      ],
      "credited_formatted": "₹11.8 lakh",
      "leading_reason": "RT01_NEAR_EXPIRY",
      "leading_notes": 654,
      "leading_share": 0.34366789280084076,
      "leading_share_formatted": "34.4%"
    },
    {
      "category": "Staples",
      "notes": 1872,
      "credited_inr": 1472320.7100000004,
      "rejected": 472,
      "pending": 444,
      "reasons": [
        {
          "reason": "RT01_NEAR_EXPIRY",
          "notes": 641,
          "share": 0.3424145299145299,
          "share_formatted": "34.2%"
        },
        {
          "reason": "RT02_DAMAGE_TRANSIT",
          "notes": 421,
          "share": 0.2248931623931624,
          "share_formatted": "22.5%"
        },
        {
          "reason": "RT05_OVERSUPPLY",
          "notes": 295,
          "share": 0.15758547008547008,
          "share_formatted": "15.8%"
        },
        {
          "reason": "RT04_QUALITY",
          "notes": 214,
          "share": 0.11431623931623931,
          "share_formatted": "11.4%"
        },
        {
          "reason": "RT03_WRONG_SKU",
          "notes": 193,
          "share": 0.10309829059829059,
          "share_formatted": "10.3%"
        },
        {
          "reason": "RT06_COLD_CHAIN_BREACH",
          "notes": 108,
          "share": 0.057692307692307696,
          "share_formatted": "5.8%"
        }
      ],
      "credited_formatted": "₹14.7 lakh",
      "leading_reason": "RT01_NEAR_EXPIRY",
      "leading_notes": 641,
      "leading_share": 0.3424145299145299,
      "leading_share_formatted": "34.2%"
    },
    {
      "category": "Bakery",
      "notes": 1867,
      "credited_inr": 1241139.92,
      "rejected": 459,
      "pending": 450,
      "reasons": [
        {
          "reason": "RT01_NEAR_EXPIRY",
          "notes": 625,
          "share": 0.3347616497054097,
          "share_formatted": "33.5%"
        },
        {
          "reason": "RT02_DAMAGE_TRANSIT",
          "notes": 426,
          "share": 0.2281735404392073,
          "share_formatted": "22.8%"
        },
        {
          "reason": "RT05_OVERSUPPLY",
          "notes": 285,
          "share": 0.15265131226566683,
          "share_formatted": "15.3%"
        },
        {
          "reason": "RT04_QUALITY",
          "notes": 238,
          "share": 0.12747723620782003,
          "share_formatted": "12.7%"
        },
        {
          "reason": "RT03_WRONG_SKU",
          "notes": 189,
          "share": 0.10123192287091591,
          "share_formatted": "10.1%"
        },
        {
          "reason": "RT06_COLD_CHAIN_BREACH",
          "notes": 104,
          "share": 0.05570433851098018,
          "share_formatted": "5.6%"
        }
      ],
      "credited_formatted": "₹12.4 lakh",
      "leading_reason": "RT01_NEAR_EXPIRY",
      "leading_notes": 625,
      "leading_share": 0.3347616497054097,
      "leading_share_formatted": "33.5%"
    },
    {
      "category": "Snacks",
      "notes": 1759,
      "credited_inr": 1092173.0200000003,
      "rejected": 417,
      "pending": 491,
      "reasons": [
        {
          "reason": "RT01_NEAR_EXPIRY",
          "notes": 568,
          "share": 0.3229107447413303,
          "share_formatted": "32.3%"
        },
        {
          "reason": "RT02_DAMAGE_TRANSIT",
          "notes": 378,
          "share": 0.21489482660602616,
          "share_formatted": "21.5%"
        },
        {
          "reason": "RT05_OVERSUPPLY",
          "notes": 300,
          "share": 0.17055144968732233,
          "share_formatted": "17.1%"
        },
        {
          "reason": "RT03_WRONG_SKU",
          "notes": 214,
          "share": 0.12166003411028994,
          "share_formatted": "12.2%"
        },
        {
          "reason": "RT04_QUALITY",
          "notes": 214,
          "share": 0.12166003411028994,
          "share_formatted": "12.2%"
        },
        {
          "reason": "RT06_COLD_CHAIN_BREACH",
          "notes": 85,
          "share": 0.04832291074474133,
          "share_formatted": "4.8%"
        }
      ],
      "credited_formatted": "₹10.9 lakh",
      "leading_reason": "RT01_NEAR_EXPIRY",
      "leading_notes": 568,
      "leading_share": 0.3229107447413303,
      "leading_share_formatted": "32.3%"
    },
    {
      "category": "Beverages",
      "notes": 1653,
      "credited_inr": 1089973.6900000002,
      "rejected": 444,
      "pending": 402,
      "reasons": [
        {
          "reason": "RT01_NEAR_EXPIRY",
          "notes": 547,
          "share": 0.3309134906231095,
          "share_formatted": "33.1%"
        },
        {
          "reason": "RT02_DAMAGE_TRANSIT",
          "notes": 364,
          "share": 0.22020568663036902,
          "share_formatted": "22.0%"
        },
        {
          "reason": "RT05_OVERSUPPLY",
          "notes": 260,
          "share": 0.1572897761645493,
          "share_formatted": "15.7%"
        },
        {
          "reason": "RT04_QUALITY",
          "notes": 197,
          "share": 0.1191772534785239,
          "share_formatted": "11.9%"
        },
        {
          "reason": "RT03_WRONG_SKU",
          "notes": 193,
          "share": 0.11675741076830005,
          "share_formatted": "11.7%"
        },
        {
          "reason": "RT06_COLD_CHAIN_BREACH",
          "notes": 92,
          "share": 0.05565638233514821,
          "share_formatted": "5.6%"
        }
      ],
      "credited_formatted": "₹10.9 lakh",
      "leading_reason": "RT01_NEAR_EXPIRY",
      "leading_notes": 547,
      "leading_share": 0.3309134906231095,
      "leading_share_formatted": "33.1%"
    },
    {
      "category": "Frozen",
      "notes": 1602,
      "credited_inr": 1193860.98,
      "rejected": 436,
      "pending": 403,
      "reasons": [
        {
          "reason": "RT01_NEAR_EXPIRY",
          "notes": 553,
          "share": 0.34519350811485644,
          "share_formatted": "34.5%"
        },
        {
          "reason": "RT02_DAMAGE_TRANSIT",
          "notes": 341,
          "share": 0.2128589263420724,
          "share_formatted": "21.3%"
        },
        {
          "reason": "RT05_OVERSUPPLY",
          "notes": 275,
          "share": 0.17166042446941324,
          "share_formatted": "17.2%"
        },
        {
          "reason": "RT04_QUALITY",
          "notes": 195,
          "share": 0.12172284644194757,
          "share_formatted": "12.2%"
        },
        {
          "reason": "RT03_WRONG_SKU",
          "notes": 158,
          "share": 0.0986267166042447,
          "share_formatted": "9.9%"
        },
        {
          "reason": "RT06_COLD_CHAIN_BREACH",
          "notes": 80,
          "share": 0.049937578027465665,
          "share_formatted": "5.0%"
        }
      ],
      "credited_formatted": "₹11.9 lakh",
      "leading_reason": "RT01_NEAR_EXPIRY",
      "leading_notes": 553,
      "leading_share": 0.34519350811485644,
      "leading_share_formatted": "34.5%"
    },
    {
      "category": "Sauces",
      "notes": 1413,
      "credited_inr": 922548.0499999999,
      "rejected": 352,
      "pending": 348,
      "reasons": [
        {
          "reason": "RT01_NEAR_EXPIRY",
          "notes": 518,
          "share": 0.36659589525831565,
          "share_formatted": "36.7%"
        },
        {
          "reason": "RT02_DAMAGE_TRANSIT",
          "notes": 284,
          "share": 0.20099079971691436,
          "share_formatted": "20.1%"
        },
        {
          "reason": "RT05_OVERSUPPLY",
          "notes": 191,
          "share": 0.13517338995046002,
          "share_formatted": "13.5%"
        },
        {
          "reason": "RT04_QUALITY",
          "notes": 166,
          "share": 0.11748053786270347,
          "share_formatted": "11.7%"
        },
        {
          "reason": "RT03_WRONG_SKU",
          "notes": 159,
          "share": 0.11252653927813164,
          "share_formatted": "11.3%"
        },
        {
          "reason": "RT06_COLD_CHAIN_BREACH",
          "notes": 95,
          "share": 0.06723283793347487,
          "share_formatted": "6.7%"
        }
      ],
      "credited_formatted": "₹9.2 lakh",
      "leading_reason": "RT01_NEAR_EXPIRY",
      "leading_notes": 518,
      "leading_share": 0.36659589525831565,
      "leading_share_formatted": "36.7%"
    },
    {
      "category": "Ready to Eat",
      "notes": 1237,
      "credited_inr": 928699.9100000001,
      "rejected": 294,
      "pending": 312,
      "reasons": [
        {
          "reason": "RT01_NEAR_EXPIRY",
          "notes": 421,
          "share": 0.3403395311236863,
          "share_formatted": "34.0%"
        },
        {
          "reason": "RT02_DAMAGE_TRANSIT",
          "notes": 263,
          "share": 0.21261115602263542,
          "share_formatted": "21.3%"
        },
        {
          "reason": "RT05_OVERSUPPLY",
          "notes": 175,
          "share": 0.14147130153597412,
          "share_formatted": "14.1%"
        },
        {
          "reason": "RT04_QUALITY",
          "notes": 161,
          "share": 0.1301535974130962,
          "share_formatted": "13.0%"
        },
        {
          "reason": "RT03_WRONG_SKU",
          "notes": 126,
          "share": 0.10185933710590138,
          "share_formatted": "10.2%"
        },
        {
          "reason": "RT06_COLD_CHAIN_BREACH",
          "notes": 91,
          "share": 0.07356507679870655,
          "share_formatted": "7.4%"
        }
      ],
      "credited_formatted": "₹9.3 lakh",
      "leading_reason": "RT01_NEAR_EXPIRY",
      "leading_notes": 421,
      "leading_share": 0.3403395311236863,
      "leading_share_formatted": "34.0%"
    }
  ],
  "total_notes": 13306,
  "message": "RT01_NEAR_EXPIRY is the leading reason in every category (32.3%–36.7% of credit notes).",
  "ranked_by": "credit-note count (values are flagged, see caveat)"
}
```

</details>

## q4_excursions_by_month

**Question:** Temperature excursions per hundred chilled deliveries, by month.  
**View:** national  
**Call:** `excursions_by_month({"period": "all_time"})`

<details><summary>Tool output</summary>

```json
{
  "analysis": "excursions_by_month",
  "label": "Excursions per 100 chilled deliveries by month",
  "definition": "Temperature excursions per 100 chilled deliveries for each month (dispatch month), with chilled deliveries per month. Indicative only: the excursion flag disagrees with recorded temperatures and fires at about 3% on every load type.",
  "scope": {
    "region_id": null,
    "label": "National"
  },
  "period": {
    "label": "All time",
    "start": "2025-01-01",
    "end": "2026-06-30",
    "range": "1 Jan 2025 – 30 Jun 2026"
  },
  "params": {},
  "caveat": {
    "text": "Indicative. The excursion flag disagrees with recorded temperatures (16k trips above 8 °C unflagged) and fires at about 3% on every load type, chilled or not.",
    "findings": [
      "F-16",
      "F-17"
    ]
  },
  "as_of": "2026-06-30",
  "data_built_at": "2026-12-05T12:01:25.240464+05:30",
  "rows": [
    {
      "key": "2025-01",
      "label": "2025-01",
      "value": 2.804642166344294,
      "formatted": "2.80",
      "count": 3102,
      "numerator": 87,
      "denominator": 3102
    },
    {
      "key": "2025-02",
      "label": "2025-02",
      "value": 2.894555478980014,
      "formatted": "2.89",
      "count": 2902,
      "numerator": 84,
      "denominator": 2902
    },
    {
      "key": "2025-03",
      "label": "2025-03",
      "value": 2.9945553539019962,
      "formatted": "2.99",
      "count": 3306,
      "numerator": 99,
      "denominator": 3306
    },
    {
      "key": "2025-04",
      "label": "2025-04",
      "value": 3.2817923635216157,
      "formatted": "3.28",
      "count": 3169,
      "numerator": 104,
      "denominator": 3169
    },
    {
      "key": "2025-05",
      "label": "2025-05",
      "value": 2.975839717147908,
      "formatted": "2.98",
      "count": 3394,
      "numerator": 101,
      "denominator": 3394
    },
    {
      "key": "2025-06",
      "label": "2025-06",
      "value": 3.199015687480775,
      "formatted": "3.20",
      "count": 3251,
      "numerator": 104,
      "denominator": 3251
    },
    {
      "key": "2025-07",
      "label": "2025-07",
      "value": 2.829064919594997,
      "formatted": "2.83",
      "count": 3358,
      "numerator": 95,
      "denominator": 3358
    },
    {
      "key": "2025-08",
      "label": "2025-08",
      "value": 2.8554778554778557,
      "formatted": "2.86",
      "count": 3432,
      "numerator": 98,
      "denominator": 3432
    },
    {
      "key": "2025-09",
      "label": "2025-09",
      "value": 3.4547738693467336,
      "formatted": "3.45",
      "count": 3184,
      "numerator": 110,
      "denominator": 3184
    },
    {
      "key": "2025-10",
      "label": "2025-10",
      "value": 3.3684210526315788,
      "formatted": "3.37",
      "count": 3325,
      "numerator": 112,
      "denominator": 3325
    },
    {
      "key": "2025-11",
      "label": "2025-11",
      "value": 2.8994447871684144,
      "formatted": "2.90",
      "count": 3242,
      "numerator": 94,
      "denominator": 3242
    },
    {
      "key": "2025-12",
      "label": "2025-12",
      "value": 3.3251982916412444,
      "formatted": "3.33",
      "count": 3278,
      "numerator": 109,
      "denominator": 3278
    },
    {
      "key": "2026-01",
      "label": "2026-01",
      "value": 3.5703747418117437,
      "formatted": "3.57",
      "count": 3389,
      "numerator": 121,
      "denominator": 3389
    },
    {
      "key": "2026-02",
      "label": "2026-02",
      "value": 3.290974258716194,
      "formatted": "3.29",
      "count": 3069,
      "numerator": 101,
      "denominator": 3069
    },
    {
      "key": "2026-03",
      "label": "2026-03",
      "value": 3.696037847427558,
      "formatted": "3.70",
      "count": 3382,
      "numerator": 125,
      "denominator": 3382
    },
    {
      "key": "2026-04",
      "label": "2026-04",
      "value": 2.5285229725562752,
      "formatted": "2.53",
      "count": 3243,
      "numerator": 82,
      "denominator": 3243
    },
    {
      "key": "2026-05",
      "label": "2026-05",
      "value": 3.0498533724340176,
      "formatted": "3.05",
      "count": 3410,
      "numerator": 104,
      "denominator": 3410
    },
    {
      "key": "2026-06",
      "label": "2026-06",
      "value": 3.180428134556575,
      "formatted": "3.18",
      "count": 3270,
      "numerator": 104,
      "denominator": 3270
    }
  ],
  "total": {
    "value": 3.1240418355875037,
    "formatted": "3.12",
    "count": 58706
  },
  "count_noun": "deliveries",
  "params_used": {}
}
```

</details>

## q5_routes_late

**Question:** Which routes are more than two hours late on more than one delivery in ten?  
**View:** national  
**Call:** `routes_late({"threshold_min": 120, "share": 0.1})`

<details><summary>Tool output</summary>

```json
{
  "analysis": "routes_late",
  "label": "Routes with late deliveries",
  "definition": "For each route, the share of deliveries more than threshold_min minutes late (default 120) in a period (by dispatch date), and which routes exceed share (default 10%). When every route exceeds it, says so instead of giving a worst list: lateness is network-wide then. Only routes with 5+ deliveries are compared.",
  "scope": {
    "region_id": null,
    "label": "National"
  },
  "period": {
    "label": "All time",
    "start": "2025-01-01",
    "end": "2026-06-30",
    "range": "1 Jan 2025 – 30 Jun 2026"
  },
  "params": {
    "threshold_min": 120,
    "share": 0.1
  },
  "caveat": null,
  "as_of": "2026-06-30",
  "data_built_at": "2026-12-05T12:01:25.240464+05:30",
  "every_route_breaches": true,
  "routes_compared": 140,
  "routes_breaching": 140,
  "routes_below_min_deliveries": 0,
  "share_range": {
    "min": 0.20256410256410257,
    "max": 0.31339031339031337,
    "median": 0.2534276037468731,
    "formatted": "20.3%–31.3%"
  },
  "overall": {
    "late": 19353,
    "deliveries": 76379,
    "share": 0.2533811649799029,
    "share_formatted": "25.3%"
  },
  "rows": [],
  "message": "Every route (140 of 140 with 5+ deliveries) has more than 10% of deliveries over 120 minutes late (20.3%–31.3%), so there is no 'worst' list: lateness is network-wide, not route-specific."
}
```

</details>

## q6_competitor_price

**Question:** For our top twenty SKUs by value, how does our MRP compare with the lowest observed competitor price in Mumbai?  
**View:** national  
**Call:** `cannot_answer({"topic": "competitor_price", "closest": "none"})`

<details><summary>Tool output</summary>

```json
{
  "status": "cannot_answer",
  "topic": "competitor_price",
  "closest": "none"
}
```

</details>

## q7_freight_per_case

**Question:** Freight cost per delivered case, by warehouse, for the last quarter.  
**View:** national  
**Call:** `freight_per_case_by_warehouse({"period": "last_quarter"})`

<details><summary>Tool output</summary>

```json
{
  "analysis": "freight_per_case_by_warehouse",
  "label": "Freight cost per case by warehouse",
  "definition": "Freight cost per delivered case for each warehouse in a period (default: the last complete quarter), base and all-in separately, in rupees, with invoice and delivered-case counts. Disputed invoices are included in the rate, with the disputed amount and its share shown beside it per warehouse. National only: invoices are not tied to a region.",
  "scope": {
    "region_id": null,
    "label": "National"
  },
  "period": {
    "label": "Q1 FY27",
    "start": "2026-04-01",
    "end": "2026-06-30",
    "range": "1 Apr 2026 – 30 Jun 2026"
  },
  "params": {},
  "caveat": null,
  "as_of": "2026-06-30",
  "data_built_at": "2026-12-05T12:01:25.240464+05:30",
  "loaded": true,
  "rows": [
    {
      "warehouse": "WH01 Bhiwandi DC",
      "warehouse_code": "WH01",
      "invoices": 828,
      "delivered_cases": 139614.425,
      "base_per_case": 273.6794106339656,
      "base_per_case_formatted": "₹273.68",
      "all_in_per_case": 295.8554563401025,
      "all_in_per_case_formatted": "₹295.86",
      "base_inr": 38209593.54999998,
      "all_in_inr": 41305689.42003601,
      "disputed_invoices": 170,
      "disputed_all_in_inr": 7929965.043687999,
      "disputed_all_in_formatted": "₹79.3 lakh",
      "disputed_all_in_per_case_formatted": "₹56.80",
      "disputed_share": 0.19198239165187345,
      "disputed_share_formatted": "19.2%"
    },
    {
      "warehouse": "WH02 Chakan DC",
      "warehouse_code": "WH02",
      "invoices": 874,
      "delivered_cases": 130678.79166666661,
      "base_per_case": 312.5875485151091,
      "base_per_case_formatted": "₹312.59",
      "all_in_per_case": 338.5206472590534,
      "all_in_per_case_formatted": "₹338.52",
      "base_inr": 40848563.12999999,
      "all_in_inr": 44237469.138030976,
      "disputed_invoices": 168,
      "disputed_all_in_inr": 8735362.799106002,
      "disputed_all_in_formatted": "₹87.4 lakh",
      "disputed_all_in_per_case_formatted": "₹66.85",
      "disputed_share": 0.1974652476580358,
      "disputed_share_formatted": "19.7%"
    },
    {
      "warehouse": "WH03 Hoskote DC",
      "warehouse_code": "WH03",
      "invoices": 863,
      "delivered_cases": 119015.35000000002,
      "base_per_case": 340.6613662859451,
      "base_per_case_formatted": "₹340.66",
      "all_in_per_case": 368.86937415584583,
      "all_in_per_case_formatted": "₹368.87",
      "base_inr": 40543931.739999965,
      "all_in_inr": 43901117.66943895,
      "disputed_invoices": 168,
      "disputed_all_in_inr": 8513760.893669,
      "disputed_all_in_formatted": "₹85.1 lakh",
      "disputed_all_in_per_case_formatted": "₹71.53",
      "disputed_share": 0.19393039051476624,
      "disputed_share_formatted": "19.4%"
    },
    {
      "warehouse": "WH04 Sriperumbudur DC",
      "warehouse_code": "WH04",
      "invoices": 855,
      "delivered_cases": 112917.25833333332,
      "base_per_case": 361.5240314238947,
      "base_per_case_formatted": "₹361.52",
      "all_in_per_case": 390.8798052730151,
      "all_in_per_case_formatted": "₹390.88",
      "base_inr": 40822302.45000003,
      "all_in_inr": 44137075.94929607,
      "disputed_invoices": 162,
      "disputed_all_in_inr": 8549049.332725001,
      "disputed_all_in_formatted": "₹85.5 lakh",
      "disputed_all_in_per_case_formatted": "₹75.71",
      "disputed_share": 0.19369315136657456,
      "disputed_share_formatted": "19.4%"
    },
    {
      "warehouse": "WH05 Bhiwadi DC",
      "warehouse_code": "WH05",
      "invoices": 889,
      "delivered_cases": 87854.57500000004,
      "base_per_case": 456.1140579190098,
      "base_per_case_formatted": "₹456.11",
      "all_in_per_case": 493.87981600037347,
      "all_in_per_case_formatted": "₹493.88",
      "base_inr": 40071706.71000001,
      "all_in_inr": 43389601.33579103,
      "disputed_invoices": 179,
      "disputed_all_in_inr": 8826373.084227998,
      "disputed_all_in_formatted": "₹88.3 lakh",
      "disputed_all_in_per_case_formatted": "₹100.47",
      "disputed_share": 0.20342139158921788,
      "disputed_share_formatted": "20.3%"
    },
    {
      "warehouse": "WH06 Dankuni DC",
      "warehouse_code": "WH06",
      "invoices": 893,
      "delivered_cases": 140221.8583333333,
      "base_per_case": 290.2703265652296,
      "base_per_case_formatted": "₹290.27",
      "all_in_per_case": 313.92815469704647,
      "all_in_per_case_formatted": "₹313.93",
      "base_inr": 40702244.61000002,
      "all_in_inr": 44019589.23477399,
      "disputed_invoices": 163,
      "disputed_all_in_inr": 7933842.376972003,
      "disputed_all_in_formatted": "₹79.3 lakh",
      "disputed_all_in_per_case_formatted": "₹56.58",
      "disputed_share": 0.18023435735980323,
      "disputed_share_formatted": "18.0%"
    },
    {
      "warehouse": "WH07 Hyderabad DC",
      "warehouse_code": "WH07",
      "invoices": 888,
      "delivered_cases": 81758.9333333333,
      "base_per_case": 508.02133695482087,
      "base_per_case_formatted": "₹508.02",
      "all_in_per_case": 549.3707996964738,
      "all_in_per_case_formatted": "₹549.37",
      "base_inr": 41535282.62000006,
      "all_in_inr": 44915970.58766401,
      "disputed_invoices": 199,
      "disputed_all_in_inr": 9814690.767509997,
      "disputed_all_in_formatted": "₹98.1 lakh",
      "disputed_all_in_per_case_formatted": "₹120.04",
      "disputed_share": 0.21851227167304188,
      "disputed_share_formatted": "21.9%"
    },
    {
      "warehouse": "WH08 Butibori DC",
      "warehouse_code": "WH08",
      "invoices": 901,
      "delivered_cases": 150381.19166666668,
      "base_per_case": 276.9387060870813,
      "base_per_case_formatted": "₹276.94",
      "all_in_per_case": 299.26934070224996,
      "all_in_per_case_formatted": "₹299.27",
      "base_inr": 41646372.640000045,
      "all_in_inr": 45004480.08410202,
      "disputed_invoices": 198,
      "disputed_all_in_inr": 10100227.137592997,
      "disputed_all_in_formatted": "₹101.0 lakh",
      "disputed_all_in_per_case_formatted": "₹67.16",
      "disputed_share": 0.22442714855761517,
      "disputed_share_formatted": "22.4%"
    }
  ],
  "note": "Rates include disputed invoices (what carriers billed); the disputed amount and its share of the all-in bill are shown beside them."
}
```

</details>

## q8_discontinued_after_date

**Question:** Which outlets ordered a discontinued SKU after its discontinuation date?  
**View:** national  
**Call:** `discontinued_after_date({"period": "all_time"})`

<details><summary>Tool output</summary>

```json
{
  "analysis": "discontinued_after_date",
  "label": "Discontinued SKUs ordered after discontinuation",
  "definition": "Outlets that ordered a SKU after its discontinuation date in a period (by order date): how many outlets, order lines and SKUs, how many of those lines were delivered, and the outlets with the most such lines. When nearly every outlet appears, the product master's discontinuation dates are the likelier error.",
  "scope": {
    "region_id": null,
    "label": "National"
  },
  "period": {
    "label": "All time",
    "start": "2025-01-01",
    "end": "2026-06-30",
    "range": "1 Jan 2025 – 30 Jun 2026"
  },
  "params": {
    "n": 10
  },
  "caveat": null,
  "as_of": "2026-06-30",
  "data_built_at": "2026-12-05T12:01:25.240464+05:30",
  "outlets": 721,
  "outlets_ordering": 721,
  "lines": 14095,
  "delivered_lines": 12555,
  "skus": 24,
  "max_days_after": 374,
  "rows": [
    {
      "outlet_code": "OUT00065",
      "outlet_name": "Balaji Mart",
      "city": "Gurugram",
      "lines": 36,
      "delivered_lines": 31,
      "orders": 31,
      "max_days_after": 321
    },
    {
      "outlet_code": "OUT00673",
      "outlet_name": "New Stores",
      "city": "Kochi",
      "lines": 36,
      "delivered_lines": 34,
      "orders": 27,
      "max_days_after": 336
    },
    {
      "outlet_code": "OUT00301",
      "outlet_name": "New Mart",
      "city": "Gurugram",
      "lines": 34,
      "delivered_lines": 33,
      "orders": 30,
      "max_days_after": 332
    },
    {
      "outlet_code": "OUT00257",
      "outlet_name": "Sri Mart",
      "city": "Jaipur",
      "lines": 33,
      "delivered_lines": 31,
      "orders": 25,
      "max_days_after": 328
    },
    {
      "outlet_code": "OUT00418",
      "outlet_name": "Metro Stores",
      "city": "Gurugram",
      "lines": 33,
      "delivered_lines": 25,
      "orders": 27,
      "max_days_after": 342
    },
    {
      "outlet_code": "OUT00459",
      "outlet_name": "Nova Bazaar",
      "city": "Indore",
      "lines": 33,
      "delivered_lines": 29,
      "orders": 23,
      "max_days_after": 368
    },
    {
      "outlet_code": "OUT00174",
      "outlet_name": "Metro Supermarket",
      "city": "Bengaluru",
      "lines": 32,
      "delivered_lines": 29,
      "orders": 25,
      "max_days_after": 336
    },
    {
      "outlet_code": "OUT00253",
      "outlet_name": "Balaji Stores",
      "city": "Bengaluru",
      "lines": 32,
      "delivered_lines": 29,
      "orders": 28,
      "max_days_after": 364
    },
    {
      "outlet_code": "OUT00328",
      "outlet_name": "Star Bazaar",
      "city": "Bengaluru",
      "lines": 32,
      "delivered_lines": 30,
      "orders": 29,
      "max_days_after": 322
    },
    {
      "outlet_code": "OUT00400",
      "outlet_name": "Shree Bazaar",
      "city": "Pune",
      "lines": 32,
      "delivered_lines": 27,
      "orders": 24,
      "max_days_after": 343
    }
  ],
  "message": "Nearly every outlet that ordered in this period (721 of 721) ordered a discontinued SKU after its date, and 12,555 of 14,095 such lines were delivered: the product master's discontinuation dates are the likelier error."
}
```

</details>

## west_fill_drop

**Question:** Why did fill rate drop in the West last week?  
**View:** West  
**Call:** `explain_change({"metric": "fill_rate_cases", "period": "last_week"})`

<details><summary>Tool output</summary>

```json
{
  "metric": "fill_rate_cases",
  "label": "Fill rate (cases)",
  "scope": {
    "region_id": 1,
    "label": "West"
  },
  "period": {
    "label": "Last week (22 Jun 2026 – 28 Jun 2026)",
    "start": "2026-06-22",
    "end": "2026-06-28",
    "range": "22 Jun 2026 – 28 Jun 2026"
  },
  "previous_period": {
    "label": "Week of 15 Jun 2026",
    "start": "2026-06-15",
    "end": "2026-06-21",
    "range": "15 Jun 2026 – 21 Jun 2026"
  },
  "now": {
    "value": 0.8194081219509013,
    "formatted": "81.9%",
    "count": 181
  },
  "before": {
    "value": 0.8530458181317624,
    "formatted": "85.3%",
    "count": 156
  },
  "change": {
    "value": -3.36376961808611,
    "formatted": "−3.4 pts"
  },
  "noise_floor": {
    "value": 2.376602438645303,
    "formatted": "2.4 pts",
    "sd": 1.1883012193226514,
    "weeks": 77
  },
  "headline": "Fill rate (cases) in West: 85.3% (15 Jun 2026 – 21 Jun 2026) → 81.9% (22 Jun 2026 – 28 Jun 2026), −3.4 pts.",
  "meaningful": true,
  "verdict": "Beyond normal variation (±2.4 pts).",
  "drivers": {
    "order_status": [
      {
        "label": "CANCELLED",
        "contribution_pts": -3.5011292278920547,
        "count_now": 6,
        "count_before": 1,
        "value_now": "0.0%",
        "value_before": "0.0%",
        "formatted": "−3.5 pts",
        "share_of_change": 1.0408350230251793
      }
    ],
    "warehouse": [
      {
        "label": "WH01 Bhiwandi DC",
        "contribution_pts": -1.8716258232974257,
        "count_now": 35,
        "count_before": 24,
        "value_now": "77.1%",
        "value_before": "87.2%",
        "formatted": "−1.9 pts",
        "share_of_change": 0.5564072560838242
      },
      {
        "label": "WH02 Chakan DC",
        "contribution_pts": -1.2060531060084323,
        "count_now": 29,
        "count_before": 26,
        "value_now": "77.4%",
        "value_before": "84.2%",
        "formatted": "−1.2 pts",
        "share_of_change": 0.35854212474118324
      },
      {
        "label": "WH04 Sriperumbudur DC",
        "contribution_pts": -0.6629061747038829,
        "count_now": 14,
        "count_before": 10,
        "value_now": "77.3%",
        "value_before": "83.9%",
        "formatted": "−0.7 pts",
        "share_of_change": 0.19707240684368207
      }
    ],
    "route": [
      {
        "label": "RT0011",
        "contribution_pts": -0.8257240199631102,
        "count_now": 2,
        "count_before": 3,
        "value_now": "37.5%",
        "value_before": "89.8%",
        "formatted": "−0.8 pts",
        "share_of_change": 0.2454757946333209
      },
      {
        "label": "RT0052",
        "contribution_pts": -0.7724281073545306,
        "count_now": 2,
        "count_before": 1,
        "value_now": "13.6%",
        "value_before": "93.1%",
        "formatted": "−0.8 pts",
        "share_of_change": 0.2296316915407603
      },
      {
        "label": "RT0093",
        "contribution_pts": -0.7321537340862824,
        "count_now": 5,
        "count_before": 6,
        "value_now": "64.1%",
        "value_before": "83.7%",
        "formatted": "−0.7 pts",
        "share_of_change": 0.2176587035419082
      }
    ]
  },
  "decomposition": [
    {
      "dimension": "order_status",
      "label": "Order status",
      "drivers": [
        {
          "label": "CANCELLED",
          "contribution_pts": -3.5011292278920547,
          "count_now": 6,
          "count_before": 1,
          "value_now": "0.0%",
          "value_before": "0.0%",
          "formatted": "−3.5 pts",
          "share_of_change": 1.0408350230251793
        }
      ]
    },
    {
      "dimension": "warehouse",
      "label": "Warehouse",
      "drivers": [
        {
          "label": "WH01 Bhiwandi DC",
          "contribution_pts": -1.8716258232974257,
          "count_now": 35,
          "count_before": 24,
          "value_now": "77.1%",
          "value_before": "87.2%",
          "formatted": "−1.9 pts",
          "share_of_change": 0.5564072560838242
        },
        {
          "label": "WH02 Chakan DC",
          "contribution_pts": -1.2060531060084323,
          "count_now": 29,
          "count_before": 26,
          "value_now": "77.4%",
          "value_before": "84.2%",
          "formatted": "−1.2 pts",
          "share_of_change": 0.35854212474118324
        },
        {
          "label": "WH04 Sriperumbudur DC",
          "contribution_pts": -0.6629061747038829,
          "count_now": 14,
          "count_before": 10,
          "value_now": "77.3%",
          "value_before": "83.9%",
          "formatted": "−0.7 pts",
          "share_of_change": 0.19707240684368207
        }
      ]
    },
    {
      "dimension": "route",
      "label": "Route",
      "drivers": [
        {
          "label": "RT0011",
          "contribution_pts": -0.8257240199631102,
          "count_now": 2,
          "count_before": 3,
          "value_now": "37.5%",
          "value_before": "89.8%",
          "formatted": "−0.8 pts",
          "share_of_change": 0.2454757946333209
        },
        {
          "label": "RT0052",
          "contribution_pts": -0.7724281073545306,
          "count_now": 2,
          "count_before": 1,
          "value_now": "13.6%",
          "value_before": "93.1%",
          "formatted": "−0.8 pts",
          "share_of_change": 0.2296316915407603
        },
        {
          "label": "RT0093",
          "contribution_pts": -0.7321537340862824,
          "count_now": 5,
          "count_before": 6,
          "value_now": "64.1%",
          "value_before": "83.7%",
          "formatted": "−0.7 pts",
          "share_of_change": 0.2176587035419082
        }
      ]
    }
  ],
  "concentration": {
    "warehouse": {
      "concentrated": false,
      "text": "Spread across warehouses with no clear concentration (largest: WH01 Bhiwandi DC −1.9 pts, WH02 Chakan DC −1.2 pts, WH04 Sriperumbudur DC −0.7 pts)."
    },
    "route": {
      "concentrated": false,
      "text": "Spread across routes with no clear concentration (largest: RT0011 −0.8 pts, RT0052 −0.8 pts, RT0093 −0.7 pts)."
    }
  },
  "no_stock_cancellations": {
    "now": 6,
    "before": 1,
    "warehouses": [
      {
        "label": "WH01",
        "orders": 3
      },
      {
        "label": "WH02",
        "orders": 2
      },
      {
        "label": "WH04",
        "orders": 1
      }
    ],
    "routes": [
      {
        "label": "RT0005",
        "orders": 1
      },
      {
        "label": "RT0011",
        "orders": 1
      },
      {
        "label": "RT0015",
        "orders": 1
      },
      {
        "label": "RT0052",
        "orders": 1
      },
      {
        "label": "RT0093",
        "orders": 1
      },
      {
        "label": "RT0099",
        "orders": 1
      }
    ],
    "top_sku": {
      "label": "SKU00050",
      "orders": 2
    },
    "concentrated": false,
    "text": "The 6 no-stock cancellations are spread, with no clear concentration: they span 3 warehouses (WH01 3, WH02 2, WH04 1) and 6 routes, and no SKU appears on more than 2 of them."
  },
  "as_of": "2026-06-30",
  "data_built_at": "2026-12-05T12:01:25.240464+05:30",
  "summary": [
    "Fill rate (cases) in West: 85.3% (15 Jun 2026 – 21 Jun 2026) → 81.9% (22 Jun 2026 – 28 Jun 2026), −3.4 pts.",
    "Noise floor 2.4 pts (2 × 1.19 pts weekly standard deviation over 77 complete weeks). The change is beyond it.",
    "No-stock cancellations went from 1 to 6 and account for −3.5 pts; fill on delivered and partial orders accounts for +0.1 pts.",
    "The 6 no-stock cancellations are spread, with no clear concentration: they span 3 warehouses (WH01 3, WH02 2, WH04 1) and 6 routes, and no SKU appears on more than 2 of them.",
    "Spread across warehouses with no clear concentration (largest: WH01 Bhiwandi DC −1.9 pts, WH02 Chakan DC −1.2 pts, WH04 Sriperumbudur DC −0.7 pts).",
    "Spread across routes with no clear concentration (largest: RT0011 −0.8 pts, RT0052 −0.8 pts, RT0093 −0.7 pts)."
  ]
}
```

</details>
