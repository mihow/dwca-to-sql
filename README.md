# Usage

```bash
poetry install
poetry shell

DATABASE_URL=$(./scripts/postgres_db.py start)

DWCA_FILE=data/dwca.zip

dwca-to-sql summarize summary $DWCA_FILE --db-url $DATABASE_URL
dwca-to-sql convert convert $DWCA_FILE --db-url $DATABASE_URL
dwca-to-sql convert sample --db-url $DATABASE_URL 
```

Now use your favorite SQL client to connect to the database and run queries.

```bash
psql --dbname $DATABASE_URL
```




