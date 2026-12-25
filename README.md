# epg-Abema
Epg for abema multi language 

<!-- ABEMA_EPG_REPORT:START -->
## Laporan Progress Translate EPG

Bagian ini di-generate otomatis oleh `scripts/generate_abema_epg.py` setelah satu siklus jalan (cron `*/30 * * * *`, `keep_days=0`, update terakhir UTC: `2026-12-25T07:04:10.315140+00:00`). EPG Jepang (`abema.xml`) dibuat penuh tanpa batas hari, sedangkan bahasa terjemahan dicicil per run dengan deduplikasi dan cache persisten.

### Cara Pasang & Alamat Raw

- **Status JSON**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/status.json`
- **Catchup Slots JSON**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/catchup_slots.json` (`6757` slot, updated=True)
- **EPG Jepang (Full)**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/abema.xml`
- **EPG Inggris (Cicilan)**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/abema-en.xml`
- **EPG Indonesia (Cicilan)**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/abema-id.xml`

```bash
curl -s "https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/status.json"
```

### Progress Terjemahan

| Bahasa | Mode / Status | Raw Total | Unique After Dedup | Dedup Removed | Dedup (%) | Total Queue | Cached | Batch / Queued | Done Now | Remaining | Coverage |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ja` | `full` | 6757 | 6757 | 0 | 0.0% | 6757 | - | 0 | 0 | 0 | 100.0% |
| `en` | `running` | 13514 | 6736 | 6778 | 50.2% | 6736 | 5879 | 120 | 116 | 741 | 89.0% |
| `id` | `running` | 13514 | 6736 | 6778 | 50.2% | 6736 | 5888 | 120 | 120 | 728 | 89.2% |
<!-- ABEMA_EPG_REPORT:END -->
