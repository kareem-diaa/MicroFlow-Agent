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
3. **Keep** plans whose expected balance never falls below one day of spending.
4. **Stress-test**, cheapest first, with 2,000 simulations of payment dates. The simulated errors are the model's real errors on data it had not seen.
5. **Recommend** the first plan with at most a 10% chance of going below zero.

## What happens when people refuse

![Refusals](images/if_people_say_no.png)

The two free levers need other people. If suppliers refuse, the agent already has a plan B: EGP 4,830 and a 10% risk.

## How sure are the predictions?

On 739 unseen synthetic invoices, the average error is 6.5 days, against 7.7 days for "this customer's usual delay". We measured an 80% range of -10 to +10 days on half of them; it contained 80.8% of the real values in the other half.

## Assumptions to test with real businesses

- A reminder removes 20% of a customer's predicted delay.
- Suppliers accept two extra weeks on up to 20% of each bill.
- 40% of customers accept a 2% discount.
- The risk covers payment dates only, not surprises in sales or costs.

They are settings in `backend/config.py` (`POLICY["rescue"]`). They come from us, not from a study; a pilot with real businesses is the next step.
