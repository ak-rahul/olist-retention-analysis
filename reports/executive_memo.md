# Memo: why customers don't come back, and what to fix first

**To:** Head of Marketplace Operations (hypothetical reader)
**Data:** Olist Brazilian marketplace, 97,905 valid orders from 94,703 customers, Jan 2017 – Aug 2018
**Method:** SQL (DuckDB) over 9 linked tables, chi-square tests and logistic regression. Code and queries are in this repository.

## The short version

1. **Almost nobody comes back.** Only **3.0%** of customers ever place a second order, and repeat customers bring only **5.7%** of GMV. Growth comes almost entirely from new customers.
2. **Late delivery wrecks reviews, but it does not explain the low repeat rate.** A late order gets a 1–2 star review **62%** of the time, against **9%** for orders on time. After controlling for basket size, state and month, a late order has **16x the odds** of a bad review. But once state and cohort are controlled for, a late *first* order does not significantly lower the chance of buying again (odds ratio 0.85, 95% CI 0.69–1.05, p = 0.13). The raw gap (4.1% vs 3.2% repeat, p = 0.006) disappears once state and cohort are controlled for. The low repeat rate is structural, so it needs its own fix.
3. **Delivery failures are concentrated.** They cluster in time (the late rate hit **12%** in Nov 2017 and **19%** in Mar 2018, against a usual 3–6%), in place (north-east states such as AL at **21.5%**, against SP at **4.5%**) and in a few sellers.

## Findings

### Delivery and reviews
- Orders 3–7 days late get a bad review **62%** of the time; orders 7+ days late, **78–79%**.
- About **3,400 of the 12,200** bad reviews (28%) would not have happened if late orders were reviewed like on-time orders.
- **Multi-seller orders** are 1.3% of orders, but **47%** of them get a bad review, against 12% for single-seller orders, even though they are rarely late. Split shipments confuse customers.

### Sellers
Sellers with 30+ orders were grouped into tiers by review score and late rate.

| Tier | Sellers | Revenue share | Avg review | Late rate | Missed ship-by date | Days to hand to carrier |
|---|---|---|---|---|---|---|
| A - top | 113 | 10.9% | 4.48 | 2.3% | 4.1% | 2.0 |
| B - good | 203 | 37.0% | 4.26 | 6.0% | 6.1% | 2.2 |
| C - watch | 279 | 46.6% | 3.91 | 7.2% | 11.5% | 3.1 |
| D - at risk | 38 | 5.5% | 3.30 | 15.9% | 25.1% | 5.5 |

The 38 at-risk sellers miss their shipping deadline on one order in four and take almost three times as long as top sellers to hand parcels to the carrier.

### Customers
- 20,993 customers (22%) are **lost, high-value** one-time buyers: they spent BRL 299 on average and have not bought in almost a year.
- Installment buyers (7+ installments) spend BRL 335 per order, against BRL 101 for single-payment card orders.

### Can late orders be flagged at checkout?
Partly. A model using only checkout-time information (destination, distance, promised days, seller record, how many recent orders are still in transit) was tested on Jan–Aug 2018. If operations reviews the riskiest **10%** of orders, it finds **28%** of the late ones, and about **1 in 5** flagged orders is late, against 1 in 13 at random. It works best in the bad months (Feb–Mar 2018), which is when it is needed.

## Recommendations

1. **Protect reviews: fix delivery where and when it breaks.**
   - Add buffer days to promised dates for AL, MA, SE, PI and CE, and book extra carrier capacity before Black Friday and before February.
   - Use the late-order risk score to pick which orders get a proactive "your parcel may be delayed" message or a faster carrier.
   - Expected effect: fewer of the ~3,400 late-driven bad reviews. This matters for product ranking and new-customer conversion more than for repeat purchase.
2. **Run a seller SLA programme.**
   - Warn, then coach, then delist sellers who miss the shipping deadline on more than 20% of orders. Start with the 38 at-risk sellers, who hold 5.5% of revenue.
   - Report the late rate and days-to-carrier back to every seller each month.
3. **Fix the multi-seller experience.** Show split shipments clearly at checkout and send a tracking message for each package.
4. **Treat retention as its own problem.** A post-purchase programme is needed, because faster delivery alone will not fix it.
   - Start with a win-back test on the 20,993 lost high-value customers, with a random control group.
   - *Scenario, not a forecast:* if 2% of them buy again at the average follow-on spend of BRL 163, that is about **BRL 68k** of GMV. The control group will show the real number.

## Limits
- This is observational data, so the regressions show association, not proof of cause.
- There is no cost, margin or marketing data, so the revenue figures are GMV, not profit.
- Reviews are written after delivery, so lateness can be measured before the review but not before the order.
- The data ends in Aug 2018, so customers from 2018 cohorts had little time to return. The repurchase test uses only first orders before Mar 2018.
