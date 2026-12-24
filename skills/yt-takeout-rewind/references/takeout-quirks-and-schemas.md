# Google Takeout YouTube & YouTube Music Schemas, Quirks & Forensics

## 1. Archive Layout (`Takeout/YouTube and YouTube Music/`)

| Path | Typical Contents | Privacy / OSINT Sensitivity |
| :--- | :--- | :--- |
| `history/watch-history.json` (or `.html`) | Every signed-in YouTube video, Short, Community Post view, Google Ad impression, and YouTube Music track play. | **High** — reveals daily sleep/wake clock, exam seasons, insomnia nights, politics, and academic/personal habits. |
| `history/search-history.json` (or `.html`) | Every YouTube search, YouTube Music search, and `Ask Music` conversational AI prompt + full AI response HTML. | **Very High** — raw unfiltered curiosity, 3 AM queries, concerts/cities, cold-feet career/uni doubts, health queries. |
| `live chats/live chats.csv` | Every livestream chat message ever sent (often stretching years earlier than watch history) + Super Chat `Price`. | **High** — frequently contains forgotten teenage messages mentioning school grade, age, city, or friends' handles. |
| `channels/channel.csv` & `channel URL configs.csv` | User's `Channel ID`, display name, and `@vanity` handle. | **Direct Identifier** — links the entire anonymous dataset directly to a public Google/YouTube identity. |
| `playlists/playlists.csv` & `* videos.csv` | Playlist metadata (`Public` vs `Private` visibility, creation/update timestamps) + video IDs (`Watch later`, travel playlists). | **Moderate–High** — playlist names and batch-creation dates often expose trip dates and cities (e.g. `Summer Trip 2025`). |
| `subscriptions/subscriptions.csv` | Currently subscribed `Channel ID`, URL, and title. | **Low–Moderate** — useful for computing the *Subscription Paradox* (binged channels never subscribed to). |
| `music (library and uploads)/music library songs.csv` | Saved YouTube Music library tracks, album titles, and primary/featured artists. | **Low** — clean taste signal. |

---

## 2. JSON Entry Schema & Edge Cases

### Regular Video vs. Community Post vs. Ad vs. YouTube Music
- **Regular YouTube Video:** `header: "YouTube"`, `title: "Watched <Title>"`, `titleUrl: "https://www.youtube.com/watch?v=<ID>"`, `subtitles: [{"name": "<Channel>", "url": "..."}]`.
- **Community Post View:** `header: "YouTube"`, `title: "Viewed <Post snippet>"`, `titleUrl: "https://www.youtube.com/post/<PostID>"` (or missing `titleUrl` if deleted). Must be separated so meme-post scrolling does not inflate video counts.
- **Google Ad Impression:** Contains `"details": [{"name": "From Google Ads"}]` — always filter out.
- **Deleted / Privated Video ("Digital Graveyard"):** Missing `subtitles`, and `title` equals `"Watched a video that has been removed"` (or localized equivalent) or `"Watched https://www.youtube.com/watch?v=..."`. Typically accounts for 5%–15% of multi-year history.
- **YouTube Music Track:** `header: "YouTube Music"`, `titleUrl: "https://music.youtube.com/watch?v=<ID>"`, `subtitles[0].name` often ends with `" - Topic"` or `" Official - Topic"`. Note that the same song across single, deluxe album, and music-video releases has **different `videoId`s**, so song leaderboards must aggregate on `(normalized_title, normalized_artist)`.

### `Ask Music` Ground-Truth Extraction (`search-history.json`)
Entries with `header: "Ask Music"` include `safeHtmlItem[0].html` containing both the user's prompt and YouTube Music's internal server response (e.g., exact Recap minutes between Jan 1 and Nov 15, exact single-track `repeat-one` play counts, and country listening hours). Cross-referencing these figures against `watch-history.json` exposes exact Takeout undercounting.

---

## 3. Three Structural Telemetry Artifacts in Google MyActivity

1. **Same-Day Repeat Deduplication:**  
   When a user loops one song 30 times in a row on `repeat-one`, Google MyActivity updates that day's watch timestamp instead of appending 30 identical rows. A track with `400+` internal YTM Recap plays may show only `30` rows in `watch-history.json` (`30` distinct listening days).
2. **Offline Reconnect Batch Flushes (`<= 2.0s` Bursts):**  
   When listening to downloaded tracks offline (flights, subways, trains), the YTM mobile app buffers plays locally and flushes them in a single HTTP batch on reconnect—stamping 10 to 50 songs within `0.1–4.0 seconds` of each other. Timestamp-gap duration estimators lose ~8%–12% of total listening hours to these collapsed bursts (and buffers are lost entirely if the OS kills the app before reconnect).
3. **Paused Watch-History Blackouts:**  
   Users who paused YouTube Watch History (or had 18-month auto-delete active prior to changing settings) often still have continuous `search-history.json` records across the missing months.

---

## 4. Multilingual Action Prefixes Supported

| Language | Watched Video | Viewed Post | Searched Query |
| :--- | :--- | :--- | :--- |
| **English** | `Watched ` | `Viewed ` | `Searched for ` |
| **Polish** | `Obejrzano: ` | `Wyświetlono: ` | `Szukano: ` |
| **German** | `Angesehen: ` / `... angesehen` | `Aufgerufen: ` | `Gesucht nach: ` |
| **Spanish** | `Has visto ` / `Viste ` | `Has mirado ` | `Has buscado ` |
| **French** | `Vous avez regardé ` | `Vous avez consulté ` | `Vous avez recherché ` |
| **Italian** | `Hai guardato ` | `Hai visualizzato ` | `Hai cercato ` |
| **Portuguese** | `Assistiu ` / `Você assistiu ` | `Visualizou ` | `Pesquisou por ` |
