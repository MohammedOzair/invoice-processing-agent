**Project**: Invoice Processing Agent
**Type**: project
**Created**: 2026-12-20

# What This Is

A concise, 1–2 sentence description of what this project or module does.

A Invoice processing agent that recieves invoices in english or arabic through an upload or a watched inbox, checks if the file has been seen before, rejects if it has been seen already else OCRs the document and extracts the details as per a defined schema, ensures the sums, VAT and QR checks of VAT reg number checkout, finds PO of the invoice, if found and all fields match and are above threshold, the report is posted to the ERP.

# Why This Exists

accounts payable teams receive invoices as PDFs, scans and phone photos. Someone types the header and line items into the ERP, checks the totals and VAT, matches the invoice to the purchase order (PO) and the goods receipt (the "3-way match"), chases mismatches, and catches duplicates before paying.

# Constraints & Boundaries

• In Scope: [Core capabilities]
• Out of Scope: [Explicit non-goals to prevent scope creep]
• Tech/System Constraints: [e.g., Must run locally, latency < 200ms, Python 3.12+]

# Key Decisions

• [Decision 1]: [Choice made] — Reason: [Why it was chosen over alternatives]
• [Decision 2]: [Choice made] — Reason: [Why it was chosen]

# Open Questions

• [Unresolved architectural or product question blocking next steps]
