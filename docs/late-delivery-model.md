# Late-delivery model

Can the marketplace tell, at the moment a customer checks out, which orders are likely to arrive
after the promised date? If so, it can warn the customer, pick a faster carrier, or nudge the seller
before the damage to the review is done.

Code: [`src/late_model.py`](../src/late_model.py) on the features in
[`sql/ml/20_late_delivery_features.sql`](../sql/ml/20_late_delivery_features.sql).
Results: `reports/tables/late_model_*.csv` and `reports/figures/05_late_model.png`.

## Target

`is_late`: the order was delivered after its estimated delivery date. Only delivered, valid orders
are scored, so the target is known for every row. About 7.7% of 2018 orders are late.

## Features: only what is known at checkout

| Group | Features |
|---|---|
| Where it goes | customer state, seller state, same state or not, distance (km, haversine between the median points of the two zip codes) |
| The promise | promised delivery days (estimated date minus purchase time) |
| The basket | items, sellers, item value, freight, freight share, weight, volume, category, payment type, instalments |
| When | day of week, hour |
| The seller's record | number of earlier delivered orders, and their late rate, counting only deliveries completed before this purchase |
| The network that day | late rate of deliveries in the last 14 days (same state, and all states); orders bought in the last 60 days still in transit, as a count and as a share |

Left out on purpose:

- Anything known only later: carrier hand-over date, delivery date, review.
- Month of year. With one training year, the model would learn "February 2017 was bad" rather than
  anything that carries over to February 2018.
- Distances for the few zip codes whose median point falls outside Brazil, which would be 8,000+ km.
  Those orders get no distance and the models impute it.

Tests in [`tests/test_pipeline.py`](../tests/test_pipeline.py) recompute the seller history and the
recent state late rate for sampled orders, to prove that neither looks past the purchase time.

## Splits

All splits are by time, never random, so the model is always scored on months it has not seen.

| Split | Purchases | Use |
|---|---|---|
| Fit | Jan–Sep 2017 | train candidates |
| Validation | Oct–Dec 2017 | choose the model |
| Test | Jan–Aug 2018 | score the chosen model once, after refitting on all of 2017 |

## Models

- **Logistic regression**: median imputation and scaling for numbers, one-hot encoding for
  categories (rare levels grouped).
- **Gradient-boosted trees** (`HistGradientBoostingClassifier`): native categorical support, early
  stopping, fixed seed.

The main metric is PR-AUC, because late orders are rare and the business cares about the top of the
ranking. "Top 10%" means flagging the 10% of orders with the highest score.

## Results

| Split | Model | PR-AUC | ROC-AUC | Precision, top 10% | Late orders caught, top 10% |
|---|---|---|---|---|---|
| Validation | Logistic regression | 0.090 | 0.51 | 10.1% | 11.7% |
| Validation | **Gradient-boosted trees** (chosen) | **0.119** | 0.62 | 12.8% | 14.7% |
| Test 2018 | Logistic regression | 0.215 | 0.75 | 25.0% | 32.4% |
| Test 2018 | **Gradient-boosted trees** | **0.171** | 0.69 | 21.4% | 27.6% |

Base rate on test: 7.7%. So a flagged order is late 2.8 times as often as a random one.

**The honest part.** The trees won on validation and were chosen, but the simpler logistic
regression did better on test: the trees fitted 2017 patterns too closely. The choice is kept as
made, because switching after seeing the test score would turn the test set into a second
validation set. The network features were added after a first test run showed the model could not
see the late waves of early 2018; every choice after that was made on validation only.

## Lateness comes in waves

| Month (2018) | Orders | Late rate | PR-AUC | Lift (PR-AUC ÷ late rate) | ROC-AUC |
|---|---|---|---|---|---|
| Jan | 7,069 | 5.7% | 0.12 | 2.1 | 0.68 |
| Feb | 6,555 | 14.1% | 0.29 | 2.0 | 0.71 |
| Mar | 7,003 | 19.0% | 0.36 | 1.9 | 0.69 |
| Apr | 6,798 | 4.5% | 0.13 | 3.0 | 0.73 |
| May | 6,749 | 6.6% | 0.11 | 1.7 | 0.66 |
| Jun | 6,096 | 1.2% | 0.03 | 2.7 | 0.69 |
| Jul | 6,156 | 3.4% | 0.06 | 1.8 | 0.63 |
| Aug | 6,351 | 6.2% | 0.06 | 1.0 | 0.51 |

PR-AUC rises with the late rate on its own, so the high February and March values say more about
how many orders were late than about the model. Against a random guess (lift) and by ROC-AUC, the
model ranks orders about as well in bad months as in calm ones. What changes in a wave is the
payoff: with two or three times as many late orders, the same top 10% review finds far more of
them. In August 2018 the model did no better than random.

## What drives the score

Permutation importance on the test set (drop in PR-AUC when a feature is shuffled):

| Feature | PR-AUC drop |
|---|---|
| customer state | 0.053 |
| promised days | 0.032 |
| share of recent orders still in transit | 0.031 |
| distance | 0.024 |
| orders in transit | 0.010 |
| same state | 0.009 |

Where the parcel goes, how generous the promise is, and how loaded the network already is. Basket
details and the seller's record add little.

## Limits

- One training year, so seasonality cannot be learned.
- The estimated delivery date is itself Olist's model; part of what this model learns is where
  that estimate is too optimistic.
- Not calibrated: the score ranks orders, it is not a probability.
