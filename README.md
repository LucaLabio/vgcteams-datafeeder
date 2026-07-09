# VGCTeams Data Feeder

A small Python tool that reads VGC team data from a Google Sheet and saves new teams to a Supabase database. It only adds teams that are not already stored and skips tabs you have chosen to exclude.

For setup details, module layout, and schema, see [ARCHITECTURE.md](ARCHITECTURE.md).

## How to run

```bash
cd vgcteams-datafeeder
pip install -r requirements.txt
# Copy .env.example → .env and fill in values
python main.py --dry-run          # validate only
python main.py                      # insert new teams
python main.py --sheet "Champions M-B"
python main.py --verbose            # debug logging
```
