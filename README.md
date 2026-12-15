# Wednesday's: restaurant price elasticity pipeline

A data pipeline on Azure that measures how menu price changes affect sales for a made-up fast food chain.

[Live dashboard](https://wednesdays-pricing.streamlit.app) · [API docs](https://restaurant-pricing-pipeline.azurewebsites.net/docs)

- Live cloud pipeline on Azure: SQL database, Blob Storage, and a FastAPI app
- 90,000 generated POS transactions across 10 stores and 2 years
- Price elasticity analysis I checked against answers I planted in the data
- Interactive dashboard where you can test any price change and see projected revenue

## Why

I was an IT intern on Wendy's International team, where I worked with Google Cloud Platform, Microsoft Power
Automate, and Aloha, the POS system the restaurants run on. One day my manager and I got talking about Uber Eats
pricing for the UK menu, how those prices get decided, and whether companies might start using dynamic pricing
to squeeze customers.

As a customer, I thought it would go badly. Nobody wants to plan their lunch around when a burger is cheapest.
But I didn't know how much people actually react to price changes, so I built this to see it. I started in
June 2026, built most of it over the summer, and kept refining it through the fall.

## What price elasticity is

Price elasticity is a number that tells you how much people care about a price change.

Say a burger costs $10 and the restaurant raises it to $11. That's a 10% price increase. If the restaurant
sold 100 burgers a day before and 90 after, sales dropped 10%. Divide the change in sales by the change in price:

```
-10% ÷ +10% = -1.0
```

That -1.0 is the burger's elasticity.

**Negative numbers are normal.** They mean sales go down when the price goes up. How negative the number is
tells you how much customers react:

- **Close to 0 (like -0.2):** people barely notice. They keep buying, so the restaurant makes more money
- **Around -1:** sales drop about as much as the price went up, so the restaurant makes about the same
- **Below -1 (like -2):** people really react and stop buying, so the restaurant makes less money

**Positive numbers are rare.** They'd mean people buy more when the price goes up. That can happen with luxury
items, but not with fast food. In this project, the occasional small positive number comes from random
day-to-day variation in the data, which is why I judge each item by its average across all its price changes.

**Why it matters here:** that's the whole question behind dynamic pricing. If an item is close to 0, a
restaurant can raise the price and earn more. If it's -1 or lower, raising the price pushes customers away.

## What I found

Both prices went up about the same amount. Customers reacted completely differently.

| Burger: price up 67% | Soda: price up 64% |
|:---:|:---:|
| ![Burger](docs/burger.png) | ![Soda](docs/soda.png) |
| Orders fell from ~100 to ~50 a month | Orders stayed around 90 a month |

The burger's elasticity is -0.98, so the lost orders about cancel out the higher price. Soda is -0.20, so
raising it mostly just makes money. That's the uncomfortable part: dynamic pricing works best on the items
people keep buying no matter what.

## How it works

```mermaid
flowchart LR
    A["generating_data.py<br/>Faker + my own POS logic"] --> B[("Azure SQL<br/>5 linked tables")]
    C["ingestion.py<br/>end-of-day POS feed"] --> B
    C --> D[("Blob Storage<br/>raw JSON per day")]
    B --> E["FastAPI<br/>Azure App Service"]
    E --> F["Streamlit dashboard"]
```

I didn't have real POS data, so I generated 10 stores and about 90,000 transactions over two years. Faker
handles store locations, and I wrote the restaurant parts myself: a menu keyed by PLU like the POS systems I'd
worked with, cost ranges by food type, and five price increases per item.

One decision I went back and forth on: I keep the data in two places. SQL holds the clean, structured version
for queries. Blob Storage holds each day's raw sales untouched. I could have only used SQL, but then if a bad
insert corrupted something, there'd be no original to rebuild from.

## Does the math work?

The data is fake, so I planted a price sensitivity for each food category and checked if my analysis found it on its own.

| Category | Planted | Measured |
|---|---|---|
| Burger | -1.20 | -0.98 |
| Sandwich | -1.00 | -0.67 |
| Tenders | -0.80 | -0.75 |
| Fries | -0.50 | -0.46 |
| Drink | -0.30 | -0.24 |

All negative and nearly in order. Sandwich and tenders swap because each store only has one or two of them.

## What went wrong

- My first elasticities were positive, as if raising prices made people buy more. The fake sales were spread
  randomly, so price did nothing. I rebuilt the generator so higher prices actually lower orders.
- SQL Server rejected the IDs I generated and rounded every price to a whole number. I turned off
  auto-numbering and switched prices to decimals.
- On Azure, my student subscription blocked most regions, the free database falls asleep (so the first click
  always failed until I added a retry), and I committed a database password early on. I moved secrets into
  environment variables and rotated the keys.

## What I learned

The biggest thing was seeing how many parts have to connect before anything works. Every piece depends on the
one before it, and a mistake early on (like the random sales dates) shows up three steps later as a wrong
answer. The process I ended up with works for pretty much any cloud data project:

1. **Get the data:** generate or collect it, and know what shape it needs to be in
2. **Store it twice:** a raw copy you never touch, and a clean structured version you query
3. **Analyze it:** write the logic, then check it against an answer you already know
4. **Serve it:** put the results behind an API so anything can use them
5. **Show it:** build something a non-technical person can understand in a few seconds
6. **Lock it down:** keep secrets out of the code, limit who can reach the database, and plan for things going to sleep

## Limitations

- The data is synthetic, so this validates the method, not real customer behavior
- The revenue projection assumes customers react the same way they did to past price changes
- The ingestion script runs by hand instead of on a schedule

## Run it locally

You'll need Python 3.12+, [ODBC Driver 18 for SQL Server](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server),
and an Azure SQL database and storage account (the free student tier works).

```
git clone https://github.com/AdiVee05/restaurant-pricing-pipeline.git
cd restaurant-pricing-pipeline
python -m venv .venv
.venv\Scripts\activate          # on Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file in the project folder:
```
DATABASE_URL=mssql+pyodbc://USER:PASSWORD@SERVER.database.windows.net/DATABASE?driver=ODBC+Driver+18+for+SQL+Server
AZURE_STORAGE_CONNECTION_STRING=your_storage_connection_string
```

Then build the data and start everything:
```
python databasecreate.py       # creates the 5 tables
python generating_data.py      # loads the synthetic data (takes a few minutes)
fastapi dev main.py            # API at http://127.0.0.1:8000/docs
streamlit run dashboard.py     # dashboard at http://localhost:8501
```

## About

Built with Python, Faker, SQLAlchemy, Azure SQL, Blob Storage, App Service, FastAPI, Plotly, and Streamlit.

I used AI as a coding assistant along the way, because I wanted to learn the full process of building and
deploying a cloud project and see what I could make. The design decisions here are mine.

MIT License. Made by Aditya Veeramony · [LinkedIn](https://www.linkedin.com/in/adityaveeramony) · [GitHub](https://github.com/AdiVee05)