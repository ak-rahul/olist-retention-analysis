# Data notes

## Source

[Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce),
licensed CC BY-NC-SA 4.0. Nine linked CSV files: orders, items, payments, reviews, customers,
sellers, products, geolocation and a category-name translation. The data is not stored in this
repository; download it with the Kaggle command in the [README](../README.md#run-it-yourself).

## Definitions

| Term | Meaning |
|---|---|
| Customer | `customer_unique_id`. The raw `customer_id` changes with every order, so it cannot track people. |
| Valid sale | An order that is not canceled or unavailable and has at least one item. |
| GMV | Item value plus freight. |
| Late | Delivered on a later calendar day than the estimated delivery date. |
| Repeat customer | A customer with another valid order placed at least 24 hours after their first. About 30% of customers with two or more orders placed them within a day of each other, which is one shopping trip split into several checkouts. Counting those would put the repeat rate at 3.0% instead of 2.1%. |
| Bad review | A review score of 1 or 2 stars. |
| Reviewed before arrival | The review was written on an earlier calendar day than the delivery (review dates carry no time of day). Olist asks for the review around the promised date, so this applies to 74% of late orders and under 1% of orders on time. |
| Cohort | The month of a customer's first valid order. |

## Analysis window

Jan 2017 – Aug 2018. 2016 and Sep–Oct 2018 hold only a few hundred orders each, and including them
would make the first and last months look like collapses.

## Data quality

[`sql/02_quality_checks.sql`](../sql/02_quality_checks.sql) runs every check and `build_db.py`
prints the result. What it finds, and how [`sql/03_model.sql`](../sql/03_model.sql) handles it:

| Check | Rows | Handling |
|---|---|---|
| Duplicate keys, orphan rows, deliveries before purchase | 0 | none needed |
| Orders with no items | 775 | mostly canceled or unavailable; not valid sales |
| Orders with no payment | 1 | kept; GMV comes from items and freight, not payments |
| Delivered orders missing a delivery date | 8 | `is_late` left blank; out of delivery metrics |
| Orders with more than one review | 547 | keep the latest answered review |
| Payment total differs from items + freight by more than 1 BRL | 249 | mostly instalment interest; GMV uses items and freight |
| Products with no category | 610 | category set to `unknown` |

Geolocation has many points per zip code. Staging keeps the median point of each zip code, and the
model ignores the few medians that fall outside Brazil.

The tests in [`tests/test_pipeline.py`](../tests/test_pipeline.py) fail if any other check starts
finding rows.
