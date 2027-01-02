# ADR 0063: A sentence of the server has a code and values, and the page says it

Status: proposed (2027-01-01, agent, task P6-09). Becomes accepted when the owner merges the pull request.

## Context
Refusals, check results, remarks about photos and the site's own notifications were written in English by the server and shown like that on the Bangla pages. The error `code` cannot name a
sentence: `not_found` or `conflict` stands for dozens of them, and programs and tests depend on those codes.

## Decision
- **One catalogue:** `backend/app/domain/sentences.py` has every sentence with its code, such as `image.too_small`. `say("image.too_small", width=200, height=100, least=320)` makes it.
- **The result is ordinary text that knows its code and values,** so it goes through exceptions, constants and comparisons as before. `AppError` takes only such a sentence; mypy refuses plain text.
- **Answers carry both:** the English `message` stays as it was, and `words: {code, values}` stands beside it, also for each problem of a form and in the error of a job. A value may be the words of
  another sentence. Check results keep `code` and `values` from P6-01.
- **Kinds of problems that Pydantic finds** share a few sentences of ours (`invalid.missing`, `invalid.string_too_long`, ...).
- **Notifications** store the words of title and body (migration 0068). What an admin writes has none and stays as written.
- **The web app translates** (`serverText` and `findingText` in `web/src/shared/i18n/serverWords.ts`, texts under `server.` in `locales/server.en.ts` and `server.bn.ts`). Without words, or with a code it
  does not know, it shows the server's sentence.
- **`tests/contract/messages.json` lists all codes** (`make messages`). A test of the backend compares it with the code, one of the web app fails when a code has no text in
  English or Bangla, or other values.

## Alternatives
- The server translates by `Accept-Language`: then stored findings and notifications keep the language of the moment they were made, and a page that changes its language has to ask again.
- A finer error `code` per sentence: breaks clients, tests and the Postman collection.
- A table in the web app from English text to Bangla: a changed comma silently loses the translation.

## Consequences
- A new sentence needs three texts; the tests name the one that is missing.
- The error body has one more field (`words`).
- Texts of the server make the first JavaScript file about 15 KB larger (compressed); P7-10 decides whether each language loads on its own.
- Notifications and check results from before stay English.
