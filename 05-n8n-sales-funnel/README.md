# AI Sales Funnel Automation in n8n (SkilloVilla Generative AI capstone)

A solo creator launching a Rs 599 study toolkit has no team to answer every sign-up. The capstone: research the buyer with AI, write honest sales copy, then automate the funnel so every lead gets the right email without anyone typing it.

## What is here
- `ai-toolkit-free-preview-funnel.json`: the 15-node n8n workflow. Import it in n8n (three-dot menu, Import from File).
- `n8n_flow.webp`: the workflow map.
- `n8n_tests.webp`: the test results.

## What the workflow does
It cleans each sign-up, rejects bad input, sorts the student's challenge into one of four types with a keyword classifier (Hinglish included), saves the lead, sends a matching email and logs what was sent. Unclear answers are flagged for review.

## Results (test data)
Tested on n8n 1.123.97 with 13 self-written test submissions: 13 of 13 runs succeeded and 12 of 13 leads were routed as expected. The one mixed answer was flagged for review, as designed. Google Sheets and Gmail were replaced with local stand-ins for the test, so connect your own accounts in n8n to use them.
