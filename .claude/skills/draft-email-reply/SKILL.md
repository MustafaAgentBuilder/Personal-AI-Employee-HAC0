---
name: draft-email-reply
description: Use to compose a reply to an email action item that has been claimed into In_Progress/local/ — writes the reply text in the Handbook voice for a human to approve; never sends anything
---

# Draft Email Reply

Input: one `EMAIL_*` item in `AI_Employee_Vault/In_Progress/local/`.

1. Read the email item (sender, subject, snippet) and `Company_Handbook.md` (voice,
   tone, and the exact signature block).
2. Write a reply that is professional, warm, concise, and directly answers what the
   sender asked. If you lack a fact needed to answer (a price, a date, an
   attachment), do NOT invent it — write the reply with a clearly-marked
   `[NEEDS: …]` placeholder and note it, so the approval preview shows Mustafa what
   is missing.
3. End the body with the Handbook signature block, verbatim.
4. Append the drafted reply to the item's plan under a `## Drafted reply` section
   (to / subject / body). Do not create the approval file yourself — hand off to
   `request-approval`, which is the only skill that writes into Pending_Approval/.

Hard limits: never send; never guess a factual answer; never edit the Handbook.
