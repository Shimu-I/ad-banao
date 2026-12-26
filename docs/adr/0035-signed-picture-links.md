# ADR 0035: Pictures in the bucket are shown through signed links that work for five minutes

Status: proposed (2026-12-26, agent, task P7-01). Becomes accepted when the owner merges the pull request.

## Context
With `STORAGE_BACKEND=s3` every picture would travel twice, bucket to app and app to browser, through a server with 512 MB.
The bucket is private. MinIO, which the plan named as the local S3 server, is archived: its downloads are gone and it gets no
security fixes. The live site keeps its photos in the database until go-live (P8-06).

## Decision
- The picture routes check the session and the owner as before, then answer 307 with a signed address of that one key. The address
  works for 5 minutes and the redirect is `no-store`. The page's `img-src` policy allows the bucket's origin, and only when a bucket is used.
- `GET /ads/{id}/download` still sends the bytes itself: it depends on the approval, records the download and is read by a script.
- The bucket's name goes in the path (`S3_PATH_STYLE=true`), which Supabase Storage needs; `false` puts it in the host name.
- The storage tests run against moto, locally and in CI, instead of MinIO.
- `python -m app.cli copy-files` copies `stored_files` to the bucket and compares the SHA-256 of what the bucket gives back. It
  deletes nothing and can run again.
- Online, `STORAGE_BACKEND=database` is refused once `S3_BUCKET` is set. Without a bucket it is still accepted, because the live site
  must be able to start before the copy.

## Alternatives
- A public bucket: anyone with an address could read the picture for ever.
- Refusing `database` online at once: the next merge would stop the live site before its photos are copied.
- Another S3 server for the tests: one more program to install; the interface of Supabase itself is tried in P8-04.

## Consequences
- Whoever gets a signed address can read that picture for up to 5 minutes, also after its owner signed out.
- A picture is loaded again each time it is shown, because its address changes; caching is P7-02.
- When a file is missing in the bucket, the browser gets the bucket's error instead of our 404.
- moto does not check signatures. That a wrong or expired one is refused is checked against Supabase in P8-04.
- P8-15 may drop the bytes from the database only after a copy that ended without a complaint, and a backup (P7-04).
