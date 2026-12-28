# Egyptian data sources

A small business in Egypt keeps its money history in many places. Each connector turns one of them into the same two records: an invoice or a transaction.

| Source | File | How the format is known |
|---|---|---|
| ETA e-invoice (Egyptian Tax Authority) | JSON | [Published specification](https://sdk.invoicing.eta.gov.eg/documents/invoice-v1-0/) |
| Paymob payments | JSON | [Published callback and HMAC signature](https://developers.paymob.com/paymob-docs/developers/webhook-callbacks-and-hmac/hmac/hmac-transaction-callback) |
| Excel or CSV ledger | XLSX, CSV | Arabic or English column names |
| Bank and InstaPay messages | TXT | Our own patterns, from synthetic samples |
| WhatsApp chat | TXT | WhatsApp's text export |
| Bank statement | PDF, CSV | v0.1 parser |

Try them: sign in as the owner, open **Connect data** and import a file from `data/samples/connectors/`.

## Rules every connector follows

- It never guesses. A line that is not understood is skipped and reported.
- The ETA document has no due date, so we read the payment terms ("Net 45", "خلال ٣٠ يوم"). Without terms we assume 30 days and say so. It also does not say whether the invoice was paid.
- An invoice issued by another company is refused.
- A Paymob record with a wrong signature is refused when `PAYMOB_HMAC_SECRET` is set.
- A payment that is already in the bank statement is counted once.
- WhatsApp messages that are not about payments are never stored.

## Add a source

Write one class with `matches` and `parse` in `backend/connectors/`, and add it to `REGISTRY`.

## Next

These connectors read files. Live connections (ETA API, Paymob webhook, Fawry, open banking) need agreements and credentials, so they come after the competition's next stage.
