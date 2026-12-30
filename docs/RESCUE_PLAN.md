# The Cash Rescue Plan

Most tools stop at "you will run out of cash". Most lenders answer "take a loan". We look for the cheapest safe way out, and borrowing comes last.

![Cost comparison](images/cost_comparison.png)

## Five levers, from free to expensive

| Lever | Cost | Who must agree |
|---|---|---|
| Remind customers | Free | Owner |
| Pay part of supplier bills two weeks later | Free | Owner, supplier |
| Small discount for early payment | 2% of the invoice | Owner, customer |
| Sell an invoice to a factoring company | Fee | Advisor if the score is below 60, owner |
| Loan | Interest | Advisor if the score is below 60, owner |

## Method

1. **Predict** when each open invoice will be paid (XGBoost).
2. **Combine** the levers. For the sample business that is about 204,000 plans.
3. **Keep** the plans whose expected balance never falls below one day of spending.
4. **Stress-test**, cheapest first, with 2,000 simulations of payment dates. The simulated errors are the model's real errors on data it had not seen.
5. **Recommend** the first plan with at most a 10% chance of going below zero. If none of the cheapest plans is safe, the rest are tested too.

## What if people do not agree?

![Three cases](images/if_people_say_no.png)

Three of the levers need a yes from customers or suppliers. So every option is calculated for three cases:

| Case | A reminder removes | Take the discount | Suppliers | Risk of the rescue plan |
|---|---|---|---|---|
| Better than we expect | 30% of the delay | 60% of customers | Agree | 4% |
| As we expect | 20% of the delay | 40% of customers | Agree | 9% |
| Nobody agrees | Nothing | Nobody | Refuse | 50% |

We do not know how likely each case is. Selling invoices or taking a loan does not need their agreement, so that risk stays the same in all three.

**The fallback.** The plan comes with a way out and a date. For the sample business, if nobody agrees: sell one more invoice this week (EGP 90,440), then decide by 9 November 2026 on a loan of EGP 225,000. We allow two weeks for the loan to arrive.

| Way out | Total cost | Risk |
|---|---|---|
| Rescue plan, people respond as we expect | EGP 1,980 | 9% |
| Only selling invoices | EGP 19,175 | 9% |
| Rescue plan, nobody agrees, then the fallback | EGP 25,781 | 9% |
| Only a loan | EGP 26,706 | 10% |

So the plan can save about EGP 17,200 compared with only selling invoices. If nobody agrees, it costs about EGP 6,600 more. The owner sees both before he decides.

If only the suppliers refuse, plan B costs EGP 4,830 with a 10% risk.

## How sure are the predictions?

On 739 unseen synthetic invoices, the average error is 6.5 days, against 7.7 days for "this customer's usual delay". We measured an 80% range of -10 to +10 days on half of them; it contained 80.8% of the real values in the other half.

## Assumptions to test with real businesses

- How customers and suppliers respond: the three cases above. Suppliers are asked for two extra weeks on up to 20% of each bill, and the discount is 2%.
- A loan arrives two weeks after the decision, and the lenders approve. The lenders and their terms are fictional.
- The risk covers payment dates only, not surprises in sales or costs.

They are settings in `backend/config.py` (`POLICY["rescue"]`). They come from us, not from a study; a pilot with real businesses is the next step.
