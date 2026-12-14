# Wednesday's: restaurant price elasticity pipeline

**When a restaurant raises a price, how many people stop ordering?** A cloud data pipeline on Azure that measures it.

[**Live dashboard**](https://wednesdays-pricing.streamlit.app) · [**API docs**](https://restaurant-pricing-pipeline.azurewebsites.net/docs)

| 10 stores | 90K transactions | 5 SQL tables | 7 API endpoints | 3 Azure services |
|:---:|:---:|:---:|:---:|:---:|

## Why

At Wendy's, my manager and I talked about whether restaurants could use dynamic pricing.
I figured it would go badly, since people notice when prices jump. I wanted to see how badly.

## The answer: it depends on the item

Both prices went up about the same amount. Customers reacted completely differently.

| Burger: price up 67% | Soda: price up 64% |
|:---:|:---:|
| ![Burger](docs/burger.png) | ![Soda](docs/soda.png) |
| Orders fell from ~100 to ~50 a month | Orders stayed around 90 a month |
| **Elasticity -0.98:** revenue about breaks even | **Elasticity -0.20:** raising it mostly makes money |

## How to read elasticity

| Elasticity | What happens when the price goes up | Example |
|---|---|---|
| 0 to -0.5 | Customers barely react, revenue goes up | Soda, fries |
| -0.5 to -1 | Orders drop, but revenue still holds | |
| around -1 | Lost orders cancel out the higher price | Burger |
| below -1 | Customers leave, revenue goes down | |

`elasticity = % change in daily sales ÷ % change in price`

## How it works

```mermaid
flowchart LR
    A["generating_data.py<br/>Faker + my own POS logic"] --> B[("Azure SQL<br/>5 linked tables")]
    C["ingestion.py<br/>end-of-day POS feed"] --> B
    C --> D[("Blob Storage<br/>raw JSON per day")]
    B --> E["FastAPI<br/>Azure App Service"]
    E --> F["Streamlit dashboard"]
```

- **Data:** Faker for store locations, plus my own logic for the menu, PLUs, costs, and price increases
- **SQL:** 5 tables linked by foreign keys, queried with `JOIN`s and `GROUP BY`s
- **Blob:** an untouched copy of each day's raw sales, separate from the clean SQL version
- **API:** elasticity per price change, category comparisons, and a revenue simulator

## Does the math work?

The data is fake, so I planted a price sensitivity per category and checked if the analysis found it on its own.

| Category | Planted | Measured |
|---|---|---|
| Burger | `████████████` -1.20 | `██████████` -0.98 |
| Sandwich | `██████████` -1.00 | `███████` -0.67 |
| Tenders | `████████` -0.80 | `████████` -0.75 |
| Fries | `█████` -0.50 | `█████` -0.46 |
| Drink | `███` -0.30 | `██` -0.24 |

All negative and nearly in order. Single price changes can be noisy (one soda change even came out
slightly positive), so I judge each item by its average across all four changes.

## What broke

| Problem | Fix |
|---|---|
| Elasticity came out positive (higher price, more sales?) | Compared sales per day and rebuilt the generator so price actually affects orders |
| A soda could get labeled as a burger | Each menu item now carries its own category |
| Large sizes sometimes cheaper than smalls | Merged sizes into one item |
| SQL Server rejected my IDs and rounded prices | Turned off auto-numbering, stored prices as decimals |
| First click on the live site always failed | Dashboard waits for the sleeping database to wake up |

## What I learned about Azure

| Liked | Fought with |
|---|---|
| Deploying the API took one command | Student subscription blocked most regions |
| Managed database, nothing to patch | Free database sleeps when idle |
| Each service does one job | Firewall needs my IP every time it changes |
| Free student credits | Committed a password early, then moved secrets to env variables and rotated keys |

## Run it locally

Needs Python 3.12+, ODBC Driver 18, and a `.env` with `DATABASE_URL` and `AZURE_STORAGE_CONNECTION_STRING`.

```
pip install -r requirements.txt
python databasecreate.py
python generating_data.py
fastapi dev main.py
streamlit run dashboard.py
```

**Stack:** Python · Faker · SQLAlchemy · Azure SQL · Blob Storage · App Service · FastAPI · pandas · Plotly · Streamlit