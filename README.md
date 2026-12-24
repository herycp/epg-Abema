# epg-Abema
Epg for abema multi language 

<!-- ABEMA_EPG_REPORT:START -->
## Laporan Progress Translate EPG

Bagian ini di-generate otomatis oleh `scripts/generate_abema_epg.py` setelah satu siklus jalan (cron `*/30 * * * *`, `keep_days=0`, update terakhir UTC: `2026-12-24T05:01:26.988963+00:00`). EPG Jepang (`abema.xml`) dibuat penuh tanpa batas hari, sedangkan bahasa terjemahan dicicil per run dengan deduplikasi dan cache persisten.

### Cara Pasang & Alamat Raw

- **Status JSON**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/status.json`
- **EPG Jepang (Full)**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/abema.xml`
- **EPG Inggris (Cicilan)**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/abema-en.xml`
- **EPG Indonesia (Cicilan)**: `https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/abema-id.xml`

```bash
curl -s "https://raw.githubusercontent.com/herycp/epg-Abema/main/dist/epg/status.json"
```

### Progress Terjemahan

| Bahasa | Mode / Status | Raw Total | Unique After Dedup | Dedup Removed | Dedup (%) | Total Queue | Cached | Batch / Queued | Done Now | Remaining | Coverage |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ja` | `full` | 6172 | 6172 | 0 | 0.0% | 6172 | - | 0 | 0 | 0 | 100.0% |
| `en` | `running` | 12344 | 5855 | 6489 | 52.6% | 5855 | 5837 | 18 | 11 | 7 | 99.9% |
| `id` | `running` | 12344 | 5855 | 6489 | 52.6% | 5855 | 5837 | 18 | 16 | 2 | 100.0% |
<!-- ABEMA_EPG_REPORT:END -->
