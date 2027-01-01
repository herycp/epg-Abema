# epg-Abema
Epg for abema multi language 

<!-- ABEMA_EPG_REPORT:START -->
## Laporan Progress Translate EPG

Bagian ini di-generate otomatis oleh `scripts/generate_abema_epg.py` setelah satu siklus jalan (cron `*/30 * * * *`, `keep_days=0`, update terakhir UTC: `2027-01-01T18:03:48.121821+00:00`). EPG Jepang (`abema.xml`) dibuat penuh tanpa batas hari, sedangkan bahasa terjemahan dicicil per run dengan deduplikasi dan cache persisten.

### Cara Pasang & Alamat Raw

- **Status JSON**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/status.json`
- **Catchup Slots JSON**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/catchup_slots.json` (`7192` slot, updated=False)
- **EPG Jepang (Full)**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/abema.xml`
- **EPG Inggris (Cicilan)**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/abema-en.xml`
- **EPG Indonesia (Cicilan)**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/abema-id.xml`

```bash
curl -s "https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/status.json"
```

### Progress Terjemahan

| Bahasa | Mode / Status | Raw Total | Unique After Dedup | Dedup Removed | Dedup (%) | Total Queue | Cached | Batch / Queued | Done Now | Remaining | Coverage |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ja` | `full` | 7192 | 7192 | 0 | 0.0% | 7192 | - | 0 | 0 | 0 | 100.0% |
| `en` | `done` | 7192 | 3808 | 3384 | 47.1% | 3808 | 3790 | 18 | 18 | 0 | 100.0% |
| `id` | `done` | 7192 | 3808 | 3384 | 47.1% | 3808 | 3793 | 15 | 15 | 0 | 100.0% |
<!-- ABEMA_EPG_REPORT:END -->
