# ADR 0060: The browser reads the words of an ad back, the server judges what it read

Status: proposed (2027-01-01, agent, task P6-05). Becomes accepted when the owner merges the pull request.

## Context
The rules of tier 1 look at the design and at measurements. None of them looks at the finished picture as a reader does. Reading it (OCR) takes too much memory for the free
server (512 MB), and a paid service is against invariant 7.

## Decision
- **Tesseract.js 7** (Apache-2.0) with the small English and Bangla language files (`@tesseract.js-data`, MIT) runs in a worker of the seller's browser. Everything is a file of
  this site, in `assets/reader-<fingerprint>/`; nothing comes from or goes to another company. The user agreed to these packages, which are over 1 MB, on 2027-01-01.
- **Only when asked.** A button on the ad's page starts it. The first use loads about 4 MB for English, 2.6 MB for Bangla, 5.5 MB for both; the browser keeps the files.
- **The browser only reads.** `GET /ads/{id}/words` says where the words are and in which letters, `POST /ads/{id}/versions/{version_no}/findings` takes the text that was read. The
  server compares it with the ad's words, so a browser cannot send a verdict.
- **Advice only.** The rule `words_read_back` (tier 2, module `ocr`, migration 0066) does not block: a reader makes mistakes, and a browser can send anything. It changes neither
  the result of the check nor an approval. Nothing read at all is `cannot_verify`.
- **Same from 0.85 on.** Letters and digits are compared; case, spaces, stops and the kind of digits do not count, and up to two stray letters in front of a price are the sign ৳,
  which no language file knows.
- **Piece by piece,** each with the language of its own letters, in black on white with a plain edge. The whole picture, or both languages at once, was read much worse: a third to
  nine tenths of the buttons, badges and Bangla prices were missed. Of a price only the amount is read, because the struck-through old one cannot be.
- **The reading stays with its version.** A new check of the same version takes it over, because the picture of a version never changes. An edit drops it.

## Alternatives
- Tesseract on the server: too big for it. A vision model: a free quota, and no fixed answer (that is P6-12).
- `POST /ad-versions/{id}/findings` as the plan names it: the other addresses of versions are `/ads/{id}/versions/{version_no}/...`, and the web app knows no other number.
- Language files handed over as bytes: Tesseract.js 7 then takes the bytes for the name of the language.
- Run it after every check: it would load megabytes on a phone without being asked.

## Consequences
- Of 736 texts in 136 ads (every arrangement, template and size, both languages, also on a picture) none was missed. Words with other words printed over them were noticed in only 5 of 16
  ads: the comparison forgives a few wrong letters. The rules on contrast and places stay the ones that stop an ad.
- The button is on the ad's page, not in the editor; the editor shows the result when there is one.
- The web build is 15 MB bigger. Browsers without WebAssembly SIMD (before 2021, Safari before 2023) get a message that the picture could not be read; the ad is not affected.
