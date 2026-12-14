# Research79 private archive integration

The existing history response keeps its original device-signed
`research6DraftCapture`. A separately signed copy is eligible for
first-write server storage only when the research79 archive is enabled.
The new `research79Archive` status reports enabled/available/storageReady
and recordCount (null on unavailable storage). No legacy receipt is replaced.

The private, authenticated GET
`/api/owner-research79-archive-read?date=YYYYMMDD` returns original archive
receipts after rechecking their separate signature. It returns an explicit
disabled state or a 503 for unavailable storage, not an invented successful
empty archive. These are not the device signatures and must not be mixed into
the existing device-signature verification endpoint.

Before enabling: provision the separate private table using
`migrations/owner_research79_archive.sql`, verify least-privilege SELECT/INSERT
access and backup/recovery, and configure the independent archive key and
existing private archive settings. The new flag
`KEIBA_OWNER_RESEARCH79_ARCHIVE_ENABLED` remains off by default.
No automatic provisioning, migration execution or paid provider reads are
introduced. No existing receipt table or key is modified.

The server capture runs only when an existing history request already
generates eligible research drafts. This is not an unattended scheduler,
official outcome settlement or a validated 100-point evaluation.
Browser integration with archived signatures and unattended result review
remain separate work. Do not treat this integration as proof of live storage.

The authenticated owner GET
`/api/owner-research79-archive-review?date=YYYYMMDD&offset=0`
compares up to four archived races against public JRA pages on request.
Choose today or one of the preceding seven JST dates. For each continuation,
send `nextOffset` as `offset` and the initial response's `archiveRevision`
as `revision`. If the archive changes and the service returns 409 with
`archive_changed`, restart the comparison from offset 0.
A 503 indicates disabled or unavailable storage or an unavailable result
index. A successful batch can still contain pending races. Its
`pendingStakeYen` stays separate from compared stakes and the candidate
return does not constitute a settled payout.
