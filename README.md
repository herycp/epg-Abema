# epg-Abema
Epg for abema multi language 

<!-- ABEMA_EPG_REPORT:START -->
## Laporan Progress Translate EPG

Bagian ini di-generate otomatis oleh `scripts/generate_abema_epg.py` setelah satu siklus jalan (cron `*/30 * * * *`, `keep_days=0`, update terakhir UTC: `2026-12-26T23:04:58.169762+00:00`). EPG Jepang (`abema.xml`) dibuat penuh tanpa batas hari, sedangkan bahasa terjemahan dicicil per run dengan deduplikasi dan cache persisten.

### Cara Pasang & Alamat Raw

- **Status JSON**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/status.json`
- **Catchup Slots JSON**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/catchup_slots.json` (`7333` slot, updated=True)
- **EPG Jepang (Full)**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/abema.xml`
- **EPG Inggris (Cicilan)**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/abema-en.xml`
- **EPG Indonesia (Cicilan)**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/abema-id.xml`

```bash
curl -s "https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/status.json"
```

### Progress Terjemahan

| Bahasa | Mode / Status | Raw Total | Unique After Dedup | Dedup Removed | Dedup (%) | Total Queue | Cached | Batch / Queued | Done Now | Remaining | Coverage |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ja` | `full` | 7333 | 7333 | 0 | 0.0% | 7333 | - | 0 | 0 | 0 | 100.0% |
| `en` | `running` | 14666 | 7362 | 7304 | 49.8% | 7362 | 7198 | 120 | 110 | 54 | 99.3% |
| `id` | `running` | 14666 | 7362 | 7304 | 49.8% | 7362 | 7198 | 120 | 120 | 44 | 99.4% |
<!-- ABEMA_EPG_REPORT:END -->
