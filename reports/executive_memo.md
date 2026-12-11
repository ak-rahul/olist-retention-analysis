# Memo: why customers don't come back, and what to fix first

**To:** Head of Marketplace Operations (hypothetical reader)
**Data:** Olist Brazilian marketplace, 97,905 valid orders from 94,703 customers, Jan 2017 – Aug 2018
**Method:** SQL (DuckDB) over 9 linked tables, chi-square tests and logistic regression. Code and queries are in this repository.

## The short version

1. **Almost nobody comes back.** Only **2.1%** of customers place another order a day or more after their first, and those repeat customers bring only **4.2%** of GMV. Growth comes almost entirely from new customers. Orders placed within 24 hours of the first count as the same shopping trip, not as a return: about 30% of customers with two or more orders placed them that close together.
2. **Late delivery hurts reviews, and the timing of the review request makes it look worse.** A late order gets a 1–2 star review **62%** of the time, against **9%** for orders on time. But Olist asks for the review around the promised date, so **74%** of late orders were reviewed while the parcel was still on its way. Among reviews written after the parcel arrived, late orders get a bad review **25%** of the time against **9%**. After controls, that is **3.4 times the odds**. Lateness matters even once the parcel arrives, but most of the damage is done by customers rating an order they have not received.
3. **Late delivery does not explain the low repeat rate.** Customers whose first order was late came back less often (2.0% against 2.9%, p = 0.002). Once first-order value, state and cohort are controlled for, the difference is no longer significant (odds ratio 0.82, 95% CI 0.64–1.04, p = 0.11). The first review is deliberately not a control here, because a late order is one of the main causes of a bad review. Even if the whole raw gap were caused by lateness, it would cost about 31 repeat customers in 14 months. The low repeat rate is structural, so it needs its own fix.
4. **Delivery failures are concentrated.** They cluster in time (the late rate hit **12%** in Nov 2017 and **19%** in Mar 2018, against a usual 3–6%), in place (north-east states such as AL at **21.5%**, against SP at **4.5%**) and in a few sellers.

## Findings

### Delivery and reviews
- Of the 12,200 bad reviews, about **3,600 (29%)** were written by customers whose late parcel had not yet arrived.
- For orders more than 7 days late, practically every review was written before the parcel arrived. The 78–79% bad-review rate for those orders is therefore the verdict of customers still waiting. The data cannot show how they would rate the order once it came.
- Where reviews were written after arrival, late orders still do worse: **19%** bad reviews when 0–3 days late and **28%** when 3–7 days late, against 9–11% for orders on time.
- **Multi-seller orders** are 1.3% of orders, but **47%** of them get a bad review, against 12% for single-seller orders. This holds for reviews written after arrival (odds ratio 5.1 with controls), and these orders are rarely late. One possible reason is that the parcels from different sellers arrive separately and customers review before the order is complete. The data does not show this directly.

### Sellers
Sellers with 30+ orders were grouped into tiers by review score and late rate. Each order counts once per seller, however many items it holds. The tier thresholds are a judgement call: below 3.5 stars or above 20% late is "at risk", and the top quartile on reviews with a late rate in the better half is "top". Seller review scores include reviews written before arrival.

| Tier | Sellers | Revenue share | Avg review | Late rate | Missed ship-by date | Days to hand to carrier |
|---|---|---|---|---|---|---|
| A - top | 118 | 12.1% | 4.48 | 2.4% | 3.7% | 1.9 |
| B - good | 199 | 35.5% | 4.28 | 5.9% | 5.9% | 2.3 |
| C - watch | 289 | 47.6% | 3.95 | 7.8% | 11.5% | 3.1 |
| D - at risk | 27 | 4.8% | 3.27 | 16.3% | 31.0% | 7.1 |

The 27 at-risk sellers miss their shipping deadline on almost one order in three, and take almost four times as long as top sellers to hand parcels to the carrier.

### Customers
- A bad first review goes with a lower chance of coming back (odds ratio 0.83, 95% CI 0.69–0.99, p = 0.04, with lateness among the controls). A late first order does not, once first-order value, state and cohort are controlled for.
- 21,513 customers (23%) are **lost, high-value** one-time buyers: they spent BRL 300 on average and have not bought in almost a year.
- Installment buyers (7+ installments) spend BRL 335 per order, against BRL 101 for single-payment card orders.

### Can late orders be flagged at checkout?
Partly. A model using only checkout-time information (destination, distance, promised days, seller record, how many recent orders are still in transit) was tested on Jan–Aug 2018. If operations reviews the riskiest **10%** of orders, it finds **28%** of the late ones, and about **1 in 5** flagged orders is late, against 1 in 13 at random. Its edge over a random guess is about the same in bad months as in calm ones (2–3 times), so in the late waves of Feb–Mar 2018 the same review effort finds many more late orders. In Aug 2018 it was no better than random.

## Recommendations

1. **Ask for the review after delivery, not on the promised date.** This is the cheapest fix on the list.
   - Send the review request only once delivery is confirmed. For an overdue order, send a delay notice with tracking instead.
   - Expected effect: fewer of the ~3,600 bad reviews written by customers still waiting. *Scenario, not a forecast:* if those 4,749 orders had been reviewed after arrival at the after-arrival rate for late orders (25%), there would have been about 1,200 bad reviews instead of 3,600. The real gain is probably smaller, because these are the latest orders of all.
2. **Fix delivery where and when it breaks.**
   - Add buffer days to promised dates for AL, MA, SE, PI and CE, and book extra carrier capacity before Black Friday and before February.
   - Use the late-order risk score to choose which orders get a faster carrier or a proactive delay message.
3. **Run a seller SLA programme.**
   - Warn, then coach, then delist sellers who miss the shipping deadline on more than 20% of orders. Start with the 27 at-risk sellers, who hold 4.8% of revenue.
   - Report the late rate and days-to-carrier back to every seller each month.
4. **Look into multi-seller orders.** Test whether showing split shipments at checkout, and sending tracking for each package, lowers their 47% bad-review rate.
5. **Treat retention as its own problem.** A post-purchase programme is needed, because faster delivery alone will not fix it.
   - Start with a win-back test on the 21,513 lost high-value customers, with a random control group.
   - *Scenario, not a forecast:* if 2% of them buy again at the average follow-on spend of BRL 171, that is about **BRL 74k** of GMV. The control group will show the real number.

## Limits
- This is observational data, so the regressions show association, not proof of cause.
- There is no cost, margin or marketing data, so the revenue figures are GMV, not profit.
- Review dates have no time of day, so "reviewed before arrival" means the review was written on an earlier calendar day than the delivery.
- For orders more than a week late, no review was written after arrival, so the after-arrival comparison covers only orders up to about a week late.
- The data ends in Aug 2018, so customers from 2018 cohorts had little time to return. The repurchase test uses only first orders before Mar 2018.
