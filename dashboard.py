import os
import time
import requests
import pandas as pd
import streamlit as st
from plotly.subplots import make_subplots

API_URL = os.getenv("API_URL", "https://restaurant-pricing-pipeline.azurewebsites.net")
DATA_END = pd.Timestamp(2025, 12, 28) ## generator only made sales till dec 28 2025

## colors for the receipt look
INK = "#1B1B1B"
RED = "#B3261E" ## only use for price
BARS = "#CFC8BB"
GRID = "#DDD6C8"

st.set_page_config(page_title="Wednesday's / price elasticity", layout="wide")

## dashed lines + small gray labels like a receipt (theme cant do this)
st.markdown("""
<style>
hr { border: none !important; border-top: 1px dashed #1B1B1B !important; }
.label { font-family: monospace; font-size: 0.75rem; letter-spacing: 0.12em;
         text-transform: uppercase; color: #8A847A; margin-bottom: 0; }
</style>
""", unsafe_allow_html=True)

def label(text):
    st.markdown(f'<p class="label">{text}</p>', unsafe_allow_html=True)

@st.cache_data(ttl=600)
def get_json(path):
    r = requests.get(f"{API_URL}{path}", timeout=60)
    r.raise_for_status()
    return r.json()

def get_with_retry(path, attempts=4):
    ## free tier sleeps so first few calls can fail while it wakes up
    for i in range(attempts):
        try:
            return get_json(path)
        except Exception:
            if (i == attempts-1):
                raise
            time.sleep(15)

with st.spinner("Waking up the server. First load can take a minute..."):
    try:
        restaurants = get_with_retry("/restaurants")
    except Exception:
        st.error("The server is still waking up. Refresh in a minute.")
        st.stop()

#### sidebar
st.sidebar.markdown("### WEDNESDAY'S")
st.sidebar.caption("10 stores · 2024 to 2025 · synthetic POS data")
page = st.sidebar.radio("View", ["Price history", "Simulator", "Notes"])
st.sidebar.divider()

stores = {}
for r in restaurants:
    store_label = f"#{r['store_number']}  {r['location']}, {r['region']}"
    stores[store_label] = r["restaurant_id"]
store = st.sidebar.selectbox("Store", list(stores))

menu = get_json(f"/restaurants/{stores[store]}/menu")
items = {}
for m in menu:
    item_label = f"{m['name']}  ({m['PLU']})"
    items[item_label] = m
picked = st.sidebar.selectbox("Item", list(items))
item = items[picked]
PLU = item["PLU"]

#### price history page
if (page == "Price history"):
    label(f"Price history · PLU {PLU}")
    st.title(item["name"])
    st.write("Every time the price went up, I wanted to know if people kept ordering it. "
             "The red line is the price. The gray bars are orders per month.")

    history = pd.DataFrame(get_json(f"/items/{PLU}/price-history"))
    monthly = pd.DataFrame(get_json(f"/items/{PLU}/monthly-volume"))
    changes = pd.DataFrame(get_json(f"/items/{PLU}/elasticity"))

    first_price = history["price"].iloc[0]
    last_price = history["price"].iloc[-1]
    avg_e = changes["elasticity"].mean()

    c1, c2, c3 = st.columns(3)
    c1.metric("Price now", f"${last_price:.2f}")
    c2.metric("Up since Jan 2024", f"{(last_price/first_price-1)*100:.0f}%")
    c3.metric("Avg elasticity", f"{avg_e:.2f}")

    ## year + month into a real date for the x axis
    monthly["date"] = pd.to_datetime(monthly[["year", "month"]].assign(day=1))

    ## each price holds till the next change, last one goes to end of data
    history["effective_date"] = pd.to_datetime(history["effective_date"])
    price_x = list(history["effective_date"])
    price_y = list(history["price"])
    price_x.append(DATA_END)
    price_y.append(last_price)

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=monthly["date"], y=monthly["orders"], name="Orders / month",
                marker_color=BARS, secondary_y=False)
    fig.add_scatter(x=price_x, y=price_y, name="Price", mode="lines",
                    line_shape="hv", line_width=2.5, line_color=RED, secondary_y=True)  ## hv = steps not slopes
    fig.update_yaxes(title_text="orders / month", showgrid=False, secondary_y=False)
    fig.update_yaxes(title_text="price", tickprefix="$", tickformat=".2f",
                    tickmode="auto", nticks=6,  ## let plotly pick clean steps for cheap and expensive items
                    range=[first_price*0.9, last_price*1.05],
                    gridcolor=GRID, secondary_y=True)
    fig.update_xaxes(showgrid=False)
    fig.update_layout(height=420, margin=dict(t=30, b=10, l=10, r=10),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="monospace", color=INK),
                      legend=dict(orientation="h", y=1.12, x=0))
    st.plotly_chart(fig, config={"displayModeBar": False})

    if (avg_e <= -1):
        st.write("**Read:** customers push back on price for this one. Each increase cost more orders than it was worth.")
    elif (avg_e <= -0.5):
        st.write("**Read:** orders drop after each increase, but not enough to cancel out the higher price, so revenue about breaks even.")
    else:
        st.write("**Read:** people keep buying this even as the price climbs, so increases mostly turned into revenue.")

    st.divider()
    label("Each price change")
    table = changes[["effective_date", "previous_price", "new_price", "elasticity"]].copy()
    table["effective_date"] = pd.to_datetime(table["effective_date"]).dt.date
    table["elasticity"] = table["elasticity"].round(2)
    table.columns = ["date", "from", "to", "elasticity"]
    st.dataframe(table, hide_index=True)

#### simulator page
elif (page == "Simulator"):
    label(f"Simulator · PLU {PLU}")
    st.title("What if the price changed?")
    st.write(f"**{item['name']}** at store {store.split()[0]}")
    st.write("Slide to a price change. The projection uses how customers reacted to this item's past price changes.")

    pct = st.slider("Price change (%)", -30, 30, 10)

    if st.button("Run it"):
        with st.spinner("Running the numbers..."):
            r = requests.post(f"{API_URL}/simulate",
                              params={"PLU": PLU, "price_change_pct": pct}, timeout=60)
        if (r.status_code != 200):
            st.error(f"Simulation failed ({r.status_code}). Try again in a minute.")
        else:
            res = r.json()
            st.divider()
            c1, c2, c3 = st.columns(3)
            c1.metric("New price", f"${res['new_price']:.2f}", f"{pct:+}%")
            c2.metric("Revenue / day", f"${res['projected_daily_revenue']:.2f}",
                      f"{res['revenue_change_pct']:+}%")
            c3.metric("Elasticity", res["avg_elasticity"])

            if (res["revenue_change_pct"] >= 0):
                verb = "gain"
            else:
                verb = "lose"
            st.write(f"At **${res['new_price']:.2f}**, this store would {verb} about "
                     f"**{abs(res['revenue_change_pct'])}%** a day on {item['name']} compared to now.")
            st.caption("Assumes customers react the same way they did before. Big swings like ±30% are rough guesses.")

#### notes page
elif (page == "Notes"):
    label("Notes")
    st.title("Why I built this")
    st.write("Working with POS systems at Wendy's, I got to see how menu prices get set across locations. "
             "What I never saw was the data side: when a price goes up, how many people actually stop ordering? "
             "So I built a small version of that end to end. A made-up chain called Wednesday's, two years of "
             "POS-style sales, and an API that measures how price-sensitive each item is.")

    st.divider()
    st.subheader("Does the math work?")
    st.write("The data is synthetic, so I gave each food category a price sensitivity on purpose, "
             "then checked if my analysis could find it again without being told.")
    check = pd.DataFrame({
        "category": ["Burger", "Sandwich", "Tenders", "Fries", "Drink"],
        "planted": [-1.2, -1.0, -0.8, -0.5, -0.3],
        "measured": [-0.98, -0.67, -0.75, -0.46, -0.24], ## from compare_categories(1)
    })
    check = check.set_index("category")
    st.table(check.style.format("{:.2f}"))
    st.caption("Measured at store #6571. Every category comes out negative and in nearly the right order. "
               "Sandwich and tenders swap because each store only has one or two of them.")

    st.divider()
    st.subheader("Things that broke")
    st.markdown("""
**Raising prices made people buy more.** My first numbers were positive. The fake data picked sales dates at random,
so price did nothing, and my before/after windows were different lengths. I switched to sales per day, capped the
last window where the data ends, and rebuilt the generator so price actually affects whether an item gets ordered.

**The live site crashed on the first click.** Azure's free database pauses when nobody uses it, and the first
connection timed out while it woke up. The dashboard now retries and tells you it's waking up instead of erroring.

**Azure wouldn't let me make the database.** My student subscription blocked SQL in most regions. Canada Central
finally worked, so the API and database live in different regions. Fine here, not something I'd do in production.
""")

    st.divider()
    st.subheader("How it fits together")
    st.code("""generating_data.py --> Azure SQL <-- ingestion.py (daily) --> Blob Storage (raw JSON)
                          |
                 FastAPI on Azure App Service
                          |
                 this dashboard (Streamlit)""", language=None)

    st.markdown("[Code on GitHub](https://github.com/AdiVee05/restaurant-pricing-pipeline) · "
                "[API docs](https://restaurant-pricing-pipeline.azurewebsites.net/docs)")