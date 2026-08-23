# Olist Raw Data Audit

Status: Phase 1 complete (historical audit)  
Audit date: 2026-08-20

This document is the raw-CSV evidence record. It is not the current
operational contract. Day 0 mapping is `docs/ops_baseline.md`. Frozen source
behavior is `docs/source-mutation-spec.md` and `docs/anomaly-capability-spec.md`.

## Purpose

This document records the evidence gathered from the Olist CSV data after it
was loaded unchanged into the `raw_olist` PostgreSQL schema. It establishes the
source grain, keys, relationships, quality limitations, operational
distributions, and temporal boundaries that will guide the source simulator.

The raw schema is evidence and must remain unchanged. Cleaning, normalization,
constraints, and simulated mutations belong in a separate operational schema.

## Raw Inventory

| Raw table | Rows | Role in v1 |
|---|---:|---|
| `customers` | 99,441 | Operational core |
| `orders` | 99,441 | Operational core |
| `order_items` | 112,650 | Operational core |
| `products` | 32,951 | Operational core |
| `sellers` | 3,095 | Operational core |
| `geolocation` | 1,000,163 | Reference input |
| `product_category_name_translation` | 71 | Reference input |
| `order_payments` | 103,886 | Deferred |
| `order_reviews` | 99,224 | Deferred |

v1 mutates customers, a small planned set of products, and orders. Sellers
stay static. Geolocation and category translation remain raw reference
inputs. Payments and reviews remain in raw storage and are outside v1.

## Grain and Candidate Keys

| Entity | Confirmed grain | Candidate key |
|---|---|---|
| `customers` | One order-scoped customer/address snapshot | `customer_id` |
| `orders` | One order snapshot at dataset extraction time | `order_id` |
| `order_items` | One purchased item occurrence in an order | `(order_id, order_item_id)` |
| `products` | One product description snapshot | `product_id` |
| `sellers` | One seller/location snapshot | `seller_id` |

The hashed identifiers are opaque source-system identifiers rather than
human-readable natural keys. Location and descriptive attributes must not be
combined to invent natural keys.

## Core Relationships

The observed relationship structure is:

```text
customer identity 1 --- * customer/address snapshots
customer snapshot 1 --- 1 order
order             1 --- 0..* order items
product           1 --- 1..* order items
seller            1 --- 1..* order items
```

Relationship findings:

- Every order references an existing `customer_id`.
- Every customer snapshot is referenced by exactly one order.
- Every item references an existing order, product, and seller.
- Every product and every seller is referenced by at least one item.
- `(order_id, order_item_id)` is unique, starts at 1 per order, and has no
  numbering gaps.
- Repeated `(order_id, product_id, seller_id)` groups use additional item IDs,
  so quantity is represented by repeated item rows.
- There are 775 orders without items: 603 unavailable, 164 canceled, five
  created, two invoiced, and one shipped.
- Invoiced or shipped orders without items are inconsistent with the expected
  fulfillment process. Earlier unavailable, canceled, or created orders can
  plausibly have no items in this extract.

## Customer Findings

### Identity and address semantics

- `customer_id` is complete and unique across 99,441 rows.
- There are 96,096 distinct `customer_unique_id` values.
- A persistent person may have several `customer_id` values.
- Each `customer_id` is associated with exactly one order.
- The same persistent person can have different ZIP prefixes, cities, or
  states across order-scoped snapshots.

`customer_unique_id` is therefore the persistent person-level business key,
while `customer_id` identifies the address/customer snapshot used by an order.
An address difference can represent a move, an alternate delivery address, or
a source correction. It must not automatically be interpreted as a permanent
address change.

The customer table has no timestamp. Address observations can only be ordered
by joining `customer_id` to the corresponding order and using
`order_purchase_timestamp`.

### Customer data quality

| Check | Result | Classification |
|---|---:|---|
| Missing location fields | 0 | Clean |
| Bad trim or case | 0 | Clean |
| Invalid state codes | 0 | Clean |
| ZIP not five-digit numeric | 0 | Clean |
| Distinct ZIP prefixes missing from geolocation | 157 | Incomplete reference data |
| Persistent people with same ZIP but differing city observations | 2 | Possible naming inconsistency |
| Same person with different addresses | Observed | Expected from source grain |

Geolocation is an incomplete lookup and must not be enforced as a parent key
for customer records.

## Order Findings

### Status distribution

| Status | Orders | Approximate share |
|---|---:|---:|
| delivered | 96,478 | 97.0% |
| shipped | 1,107 | 1.1% |
| canceled | 625 | 0.6% |
| unavailable | 609 | 0.6% |
| invoiced | 314 | 0.3% |
| processing | 301 | 0.3% |
| created | 5 | <0.1% |
| approved | 2 | <0.1% |

The table is a snapshot rather than an order-event history. Most orders had
already reached the terminal delivered state at extraction time.

### Timestamp completeness

Purchase and estimated-delivery timestamps are complete. Missing milestone
timestamps generally match the order's current state, with several exceptions:

- Fourteen delivered orders lack an approval timestamp.
- Two delivered orders lack a carrier timestamp.
- Eight delivered orders lack a customer-delivery timestamp.
- Nine distinct delivered orders lack a carrier or customer-delivery
  timestamp; one of those lacks both.
- Shipped orders correctly lack customer delivery timestamps.
- Canceled orders can lack milestones depending on the stage of cancellation.
- Unavailable orders have approval timestamps but no carrier or delivery
  timestamps.
- Invoiced, processing, and approved orders have not shipped.
- Created orders have not been approved.

The total number of delivered rows missing any lifecycle milestone must be
calculated as a distinct-row union; the counts above overlap.

### Timestamp ordering and status contradictions

| Check | Violations | Classification |
|---|---:|---|
| Approval before purchase | 0 | Clean |
| Customer delivery before purchase | 0 | Clean |
| Carrier handoff before approval | 1,359 | Process or timestamp anomaly |
| Customer delivery before carrier handoff | 23 | Invalid logistics sequence |
| Canceled with customer delivery timestamp | 6 | Contradictory or post-delivery state |
| Canceled with carrier timestamp | 75 | Plausible cancellation after shipping |

Of the carrier-before-approval inversions, 242 are within one hour, 659 are
within one day, and 458 exceed one day. The extreme inversion is approximately
171 days. Small inversions may be clock or event-recording noise; multi-day
inversions are substantive quality issues.

Sixteen of the 23 customer-before-carrier inversions exceed one day. These rows
do not provide a valid delivery sequence.

### Delivery performance

Among 96,470 delivered orders with a customer-delivery timestamp:

- 88,644 were delivered on or before the estimated date.
- Of those, 1,292 were delivered on the same calendar date as the estimate.
- 7,826 were delivered late, or approximately 8.1%.
- Late delivery had a median of 5.8 days, p95 of 29.6 days, and maximum of 189
  days.

Late delivery is operational performance, not inherently bad data.

### Delivered lifecycle intervals

| Interval | p50 | p95 | p99 | Maximum |
|---|---:|---:|---:|---:|
| Purchase to approval | 0.01 days | 2.0 days | 3.7 days | 30.9 days |
| Approval to carrier | 1.8 days | 8.1 days | 17.1 days | 125.8 days |
| Carrier to customer | 7.1 days | 24.2 days | 41.0 days | 205.2 days |
| Purchase to customer | 10.2 days | 29.3 days | 46.1 days | 209.6 days |

There are 1,296 instant approvals and nine zero-duration carrier-to-customer
intervals. Instant approval is normal. Lifecycle baselines should be calculated
only from rows with a valid timestamp sequence; invalid rows must be reported
separately.

Other long-tail observations:

- 68 orders waited more than seven days for approval.
- 4,550 deliveries took more than 30 days from purchase.
- 306 took more than 60 days.
- 64 took more than 100 days.

## Order Item Findings

### Monetary values

| Statistic | Price | Freight |
|---|---:|---:|
| Missing | 0 | 0 |
| Zero | 0 | 383 |
| Negative | 0 | 0 |
| Minimum | R$0.85 | R$0.00 |
| Median | R$74.99 | R$16.26 |
| p95 | R$349.90 | R$45.12 |
| p99 | R$890.00 | R$84.52 |
| Maximum | R$6,735.00 | R$409.68 |

Zero freight represents free shipping. There are 844 items priced above
R$1,000 and 25 above R$3,000. There are 671 freight charges above R$100.

Freight exceeds price for 4,124 items, mostly inexpensive goods with average
price R$17.62. This is economically plausible and not a structural error.

### Basket and quantity behavior

- 88,863 orders contain one item.
- 7,516 contain two items.
- 1,322 contain three items.
- Median basket size is one and p99 is three.
- The maximum basket size is 21.
- There are 102,425 distinct `(order_id, product_id, seller_id)` groups.
- 7,088 groups have quantity greater than one.
- Maximum observed quantity for one product group is 20.

The simulator must represent quantity as individual item rows, matching the
source grain.

### Marketplace composition

Of 98,666 orders with items:

| Sellers on order | Orders |
|---:|---:|
| 1 | 97,388 |
| 2 | 1,219 |
| 3 | 54 |
| 4 | 3 |
| 5 | 2 |

There are 1,278 multi-seller orders, approximately 1.3%. No observed order buys
the same product from two different sellers.

### Shipping limits

- `shipping_limit_date` is complete and never precedes purchase.
- It precedes approval for 127 items: 67 within one day and 60 by more than one
  day.
- There are 10,423 item comparisons where the order-level carrier timestamp is
  after the item-level shipping limit.

The shipping limit is a seller deadline, not a customer-delivery promise. A
late comparison is an operational signal rather than a load error. It is also
imperfect for multi-seller orders because carrier handoff is recorded once at
the order level while deadlines are recorded per item.

### Product pricing behavior

- All 32,951 products were sold.
- 5,900 products, or 18%, have more than one observed price.
- 1,225 products were sold by multiple sellers.
- 1,186 multi-seller products also vary in price.
- 4,714 products vary in price even when sold by the same seller.

Price is not a stable product attribute. An eventual seller-product offer may
hold a mutable current price, while `order_items.price` must preserve the price
paid at purchase time.

## Product Findings

### Category coverage

- 610 products, or 1.85%, have no category.
- Products use 73 non-null Portuguese categories.
- The translation table covers 71 categories and every translation row is
  used.
- `portateis_cozinha_e_preparadores_de_alimentos` lacks a translation and has
  ten products.
- `pc_gamer` lacks a translation and has three products.
- Nine categories contain ten or fewer products.

Rare categories are a valid catalog long tail. Portuguese category values are
canonical source values; English translation is optional reference data.

### Physical measurements

- 32,949 products have weight, length, height, and width.
- Two products lack all four measurements; no product has a partially complete
  measurement group.
- No measurement is negative.
- Four products have zero weight and non-zero dimensions. Zero weight is a
  placeholder or invalid measurement, not a physically valid value.
- Median weight is 700 g, p99 is approximately 22.5 kg, and maximum is 40.4 kg.
- Maximum observed length is 105 cm and maximum width is 118 cm.

The large measurements appear consistent with bulky goods rather than obvious
typing errors.

### Descriptive completeness

The descriptive fields fail as a bundle:

- 32,341 products have category, name length, description length, and photo
  count.
- 610 products lack all four fields.
- No mixed completeness pattern was observed.
- When present, name length ranges from 5 to 76, description length from 4 to
  3,992, and photo count from 1 to 20.

The source provides only name and description lengths, not actual product names
or descriptions.

Incomplete products are real sold SKUs:

- 610 incomplete products appear in 1,603 item rows and 1,451 orders.
- Their gross item value is approximately R$179,500.
- They represent approximately 1.4% of item rows and 1.3% of gross item value.

These products must not be discarded. Their sparse catalog metadata should
remain nullable in the operational source.

## Seller Findings

### Location quality

| Check | Result | Classification |
|---|---:|---|
| Missing ZIP, city, or state | 0 | Clean |
| ZIP or state with outer whitespace | 0 | Clean |
| City not lowercase or state not uppercase | 0 | Clean |
| ZIP not five-digit numeric | 0 | Clean |
| Invalid state code | 0 | Clean |
| City with doubled spaces | 3 | Minor formatting issue |
| Seller ZIP absent from geolocation | 7 sellers | Incomplete reference data |
| Noncanonical city values | 19 | Source-quality issue |

Twenty-three of Brazil's 27 states have sellers. The absence of sellers in AL,
AP, RR, and TO reflects marketplace concentration rather than missing data.

Thirty-four ZIP prefixes are shared by 112 sellers with differing city strings.
These include spelling differences, locality-versus-metro naming, and clearly
noncanonical values such as an email address or a ZIP placed in the city field.
A ZIP prefix is not precise enough to make every cross-seller city difference
an error.

### Geographic concentration

| State | Sellers |
|---|---:|
| SP | 1,849 |
| PR | 349 |
| MG | 244 |
| SC | 190 |
| RJ | 171 |

Sao Paulo city alone contains 694 sellers. This concentration is expected
marketplace geography.

### Activity distribution

Every seller has at least one item and one order.

| Metric | Items | Orders |
|---|---:|---:|
| Median | 8 | 6 |
| p90 | 80 | 70 |
| p99 | 431 | 402 |
| Maximum | 2,033 | 1,854 |

- 509 sellers have exactly one item.
- 571 sellers have exactly one order.
- 239 sellers with at least 100 items account for 62.5% of item rows.
- The top ten sellers account for 14.2% of item rows.
- The top 50 account for 33.4%.
- Eight hundred twenty-five sellers participate in a multi-seller order.

Seller activity has a strong long tail. Simulation must use weighted seller
selection rather than assigning similar volume to every seller.

## Temporal Coverage

### Purchase activity

- First purchase: `2016-09-04 21:15:19`
- Last purchase: `2018-10-17 17:30:18`
- Calendar span: 774 days
- Days with orders: 634
- Empty days: 140
- Median active day: 148 orders
- Busiest day: 1,176 orders on Black Friday, `2017-11-24`

The source has three distinct periods:

1. Sparse startup from September 2016 through January 2017, including no
   purchases in November 2016.
2. Dense normal activity from February 2017 through July 2018, with orders on
   every calendar day.
3. Wind-down beginning late August 2018. September and October contain only 20
   purchases: 19 canceled and one shipped.

The dense period, not the entire 774-day range, should calibrate normal daily
volume.

### Milestone boundaries

| Field | Minimum | Maximum |
|---|---|---|
| Purchase | 2016-09-04 | 2018-10-17 |
| Approval | 2016-09-15 | 2018-09-03 |
| Carrier handoff | 2016-10-08 | 2018-09-11 |
| Customer delivery | 2016-10-11 | 2018-10-17 |
| Estimated delivery | 2016-09-30 | 2018-11-12 |
| Item shipping limit | 2016-09-19 | 2020-04-09 |

Four item rows have erroneous shipping limits in 2020 even though their orders
were purchased in March through May 2017. These values remain in raw storage
but must be excluded from coverage statistics and recorded as source-quality
anomalies.

### Recommended simulation dates

- Operational snapshot date: end of `2018-10-17`
- First simulated date: `2018-10-18`
- Normal-volume calibration window: `2017-02-01` through `2018-07-31`

September and October records remain part of the starting dataset but do not
represent normal order volume. A 90-day run beginning October 18 crosses Black
Friday and the holiday period, so any major demand peak should be scheduled by
calendar rather than sampled as an arbitrary outlier.

## Baseline Quality Policy

The operational baseline should be coherent without making the data
unrealistically perfect:

- Never modify `raw_olist`.
- Preserve legitimate nullable catalog fields, free shipping, rare categories,
  long-tail prices, long delivery durations, and low-activity sellers.
- Preserve source identifiers for traceability.
- Correct, exclude, or explicitly quarantine only records that cannot support
  the operational model, such as impossible timestamp sequences or bad 2020
  deadlines.
- Record every baseline correction, exclusion, and normalization decision.
- Keep pre-existing source-quality findings separate from anomalies deliberately
  injected by the simulator.

The exact baseline correction rules will be decided during transactional schema
design. This audit does not alter or silently repair any source record.

## Simulation Strategy Derived from the Audit

The simulator should:

1. Maintain persistent customer identities separately from order-scoped address
   snapshots.
2. Generate new customers and orders on a deterministic daily clock.
3. Advance orders by updating snapshot rows through a controlled lifecycle state
   machine and setting milestone timestamps.
4. Stop terminal orders from progressing.
5. Represent item quantity as repeated rows with sequential item IDs.
6. Copy historical basket templates rather than inventing a demand model.
   Daily order counts vary in a bounded deterministic range without
   seasonality.
7. Keep multi-seller baskets rare and preserve marketplace concentration.
8. Keep transaction price immutable after purchase, even when an offer price
   later changes.
9. Preserve sparse catalog records and reference-data gaps as normal source
   limitations.
10. Separate normal mutations from scheduled anomalies and record injected
    anomalies in an answer key.
11. Use a fixed random seed and stored simulation state so runs are reproducible
    and resumable.

## Later Decisions

These audit-open items were resolved in the frozen v1 source. See
`docs/ops_baseline.md` and `docs/source-mutation-spec.md`.

- Persistent customers are one row per raw `customer_unique_id`. Order-scoped
  addresses stay on `orders.shipping_*`.
- No seller-product offer table. Item price stays the immutable purchase-time
  amount.
- Baseline timestamp contradictions, noncanonical cities, and other raw
  imperfections are kept.
- Seller cities are not standardized. ZIP prefix is not treated as a unique
  locality key.
- The 90-day calendar does not model Black Friday or holiday seasonality.
- `created_at` / `updated_at` are source technical time. Customer
  `address_effective_at` is business-effective time.

