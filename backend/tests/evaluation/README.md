# Evaluation set

`briefs.jsonl` holds 50 briefs, 25 in English and 25 in Bangla, over all buyers, goals, festivals and formats of the playbook.
`scripts/evaluate.py` sends them through the app's own steps and measures them (docs/08-testing.md, "Evaluation").

One brief per line:

| Key | What it is |
| --- | --- |
| `id` | its name in the results |
| `words` | how a seller asks for the ad; about half avoid the words that the plain rules look for, some are Bangla in Latin letters |
| `said` | what a careful reader finds in these words, by the names of the form of a brief; prices as text |
| `brief` | the filled-in form, without the product |
| `product` | the product, its facts and its shop |

Shops and products are made up. No line has a phone number, a link or a real person. `backend/tests/unit/test_evaluate.py` checks that every brief fits the
form and that every fact in `said` is in the words. Changing `words` or `said` changes the numbers, so results from before cannot be compared any more.

The errors that are put into the finished ads to test the checks are in `scripts/evaluation_checks.py` (P6-10).
