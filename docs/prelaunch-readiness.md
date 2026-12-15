# Prelaunch readiness — 15 December 2026

## Reference review

Ligonier's article page places the date and category above the title, gives the author a clear byline, uses a restrained hero image, and follows with reading time and a narrow, hierarchical text column. Its headings and quotations are distinct without large ornamental graphics. YTR retains its own brown and gold identity and uses the existing Fraunces heading face and Work Sans body face. Both are available under the SIL Open Font License. Article content remains in a roughly 720 px reading column with responsive images and related articles.

Solid Joys opens with a concise explanation, highlights current devotions with reading time and Scripture, and presents an archive by date. YTR's featured devotion now surfaces its authored title, verse, author when present, publication date, excerpt and computed reading time. The archive remains ordered by date and paginated.

## Local content inventory

The inspected local database contains **0 articles (draft or published), 0 devotions, 0 podcast episodes, 2 empty podcast collections (Abba and Altar Talks), and 0 library records**. This does not verify what is available in production or with the ministry team.

| Collection | Launch target | Verified locally | Pending source or approval |
| --- | ---: | ---: | --- |
| Articles | 5 | 0 | Team reports 2 articles; Kazuba to supply and approve 3 more. Confirm the reported 2 in the publishing portal. |
| Devotions | 5 | 0 | Ministry to confirm 5 approved messages. |
| Abba | 5 | 0 | Confirm the ministry YouTube channel or URLs; team listening and categorization is planned for Tuesday after lunch. Record exact title, URL, duration, speaker and date before approval. |
| Altar Talks | 5 | 0 | Supply original Mass Devotion recordings with accurate metadata and distribution permission. |
| Library | Approved resources | 0 | Supply documents and confirm rights; attach files and publish through admin. |
| Outro | 1 | 0 | Ministry to record voice and supply final video/audio. |
| Thumbnails | Abba and Altar Talks | 0 | Brand based previews and episode art need ministry review. |

Existing `PodcastSeries` supports collections. The two empty launch collections are created by an additive migration. Episode source URLs, recording dates, speaker names and individual thumbnails can now be stored while authorized media is prepared. No episodes or fictional content were created.

## Deployment notes

Apply the additive engagement, library and podcast migrations before serving the updated code. The library's new `is_published` field defaults to false, so any existing records require editorial review before they appear publicly. Video data and management remain intact; `PUBLIC_VIDEOS_ENABLED` reopens the public URL when approved. The service worker cache version is incremented to replace cached public pages after deployment.
