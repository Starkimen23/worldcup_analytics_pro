# Stripe Sales Snapshot

Generated: 2026-06-12

## Current Read

Connected account display name: Draft Analytica.

Confirmed successful payment:

- Amount: `14900`
- Currency: `mxn`
- Interpreted amount: `$149.00 MXN`
- Status: `succeeded`

Searches performed:

- Successful payment intents: one result at `14900 mxn`.
- Successful charges: one result at `14900 mxn`.
- Charges greater than `14900`: no results.
- Payment intents greater than `14900`: no results.
- Paid invoices: no results.
- Active subscriptions: no results.

## Commercial Interpretation

The current Stripe evidence shows one World Cup Pass-style purchase and no larger revenue event visible from the connector.

This supports the current launch strategy:

- Keep the simple $149 MXN one-time pass as the main public offer.
- Focus on increasing checkout volume before adding pricing complexity.
- Associate future payments with customers/users where possible, because the visible successful payment did not expose a customer in the connector response.

## Next Checks After Posting

After each publishing block:

1. Search successful payment intents.
2. Search charges greater than `14900`.
3. Check checkout/session webhook logs.
4. Confirm Supabase plan update for buyers.
5. Record source channel manually until attribution is automated.
