# VGCTeams Data Feeder

A small Python tool that reads VGC team data from a Google Sheet and saves new teams to a Supabase database. It only adds teams that are not already stored and skips tabs you have chosen to exclude.

For setup details, module layout, and schema, see [ARCHITECTURE.md](ARCHITECTURE.md).

## How to run

```bash
cd vgcteams-datafeeder
pip install -r requirements.txt
# Copy .env.example → .env and fill in values
python main.py --dry-run                    # validate all sources
python main.py                              # insert new teams from all sources
python main.py --source champions_mb        # run a single source
python sources/champions_mb.py --dry-run    # run one source script directly
python main.py --verbose                    # debug logging
```

### Data sources

Each sheet tab has its own script under `sources/` with a pinned column layout:

| Slug | Script | Sheet tab |
|------|--------|-----------|
| `champions_mb` | `sources/champions_mb.py` | Champions M-B |
| `champions_ma` | `sources/champions_ma.py` | Champions M-A |
| `champions_ma_featured_teams` | `sources/champions_ma_featured_teams.py` | Champions M-A Featured Teams |
| `sv_regulation_i` | `sources/sv_regulation_i.py` | SV Regulation I |
| `reg_i_featured_teams` | `sources/reg_i_featured_teams.py` | Reg I Featured Teams |

Run logs are uploaded to Supabase Storage.
