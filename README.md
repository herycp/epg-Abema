# epg-Abema
Epg for abema multi language 

<!-- ABEMA_EPG_REPORT:START -->
## Laporan Progress Translate EPG

Bagian ini di-generate otomatis oleh `scripts/generate_abema_epg.py` setelah satu siklus jalan (cron `*/30 * * * *`, `keep_days=0`, update terakhir UTC: `2026-12-25T11:04:27.581038+00:00`). EPG Jepang (`abema.xml`) dibuat penuh tanpa batas hari, sedangkan bahasa terjemahan dicicil per run dengan deduplikasi dan cache persisten.

### Cara Pasang & Alamat Raw

- **Status JSON**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/status.json`
- **Catchup Slots JSON**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/catchup_slots.json` (`6977` slot, updated=True)
- **EPG Jepang (Full)**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/abema.xml`
- **EPG Inggris (Cicilan)**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/abema-en.xml`
- **EPG Indonesia (Cicilan)**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/abema-id.xml`

```bash
curl -s "https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/status.json"
```

### Progress Terjemahan

| Bahasa | Mode / Status | Raw Total | Unique After Dedup | Dedup Removed | Dedup (%) | Total Queue | Cached | Batch / Queued | Done Now | Remaining | Coverage |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ja` | `full` | 6977 | 6977 | 0 | 0.0% | 6977 | - | 0 | 0 | 0 | 100.0% |
| `en` | `running` | 13954 | 6993 | 6961 | 49.9% | 6993 | 6214 | 120 | 109 | 670 | 90.4% |
| `id` | `running` | 13954 | 6993 | 6961 | 49.9% | 6993 | 6263 | 120 | 120 | 610 | 91.3% |
<!-- ABEMA_EPG_REPORT:END -->
