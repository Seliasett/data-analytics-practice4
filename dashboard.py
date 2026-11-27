import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


DATABASE_PATH = Path(__file__).with_name("shop.db")

st.set_page_config(
    page_title="Аналитика продаж",
    page_icon="📊",
    layout="wide",
)


@st.cache_data
def load_sales(database_path: str) -> pd.DataFrame:
    with sqlite3.connect(database_path) as connection:
        return pd.read_sql_query(
            """
            SELECT
                sale_id,
                order_id,
                sale_date,
                category,
                product,
                quantity,
                unit_price,
                quantity * unit_price AS revenue
            FROM sales
            ORDER BY sale_date, sale_id
            """,
            connection,
            parse_dates=["sale_date"],
        )


st.title("📊 Интерактивный аналитический дашборд")
st.caption("Анализ продаж магазина: выручка, заказы, товары и категории")

if not DATABASE_PATH.exists():
    st.error(f"База данных не найдена: {DATABASE_PATH.name}")
    st.info("Убедитесь, что файл shop.db находится рядом с dashboard.py.")
    st.stop()

try:
    sales = load_sales(str(DATABASE_PATH))
except sqlite3.Error as error:
    st.error(f"Не удалось прочитать базу данных: {error}")
    st.stop()
except (pd.errors.DatabaseError, ValueError) as error:
    st.error(f"Не удалось загрузить данные о продажах: {error}")
    st.stop()

if sales.empty:
    st.warning("В базе данных пока нет продаж для анализа.")
    st.stop()

with st.sidebar:
    st.header("Фильтры")
    categories = sorted(sales["category"].dropna().unique().tolist())
    selected_categories = st.multiselect(
        "Категории",
        options=categories,
        default=categories,
        help="Оставьте пустым, чтобы не показывать продажи.",
    )

    category_sales = sales[sales["category"].isin(selected_categories)]
    products = sorted(category_sales["product"].dropna().unique().tolist())
    selected_products = st.multiselect(
        "Товары",
        options=products,
        default=products,
    )

filtered_sales = category_sales[
    category_sales["product"].isin(selected_products)
].copy()

if filtered_sales.empty:
    st.warning("По выбранным фильтрам продаж не найдено.")
    st.info("Выберите хотя бы одну категорию и один товар в панели фильтров.")
    st.stop()

total_revenue = filtered_sales["revenue"].sum()
order_count = filtered_sales["order_id"].nunique()
units_sold = int(filtered_sales["quantity"].sum())
average_order_value = total_revenue / order_count if order_count else 0

metric_columns = st.columns(4)
metric_columns[0].metric("Выручка", f"{total_revenue:,.0f} ₽".replace(",", " "))
metric_columns[1].metric("Количество заказов", f"{order_count:,}".replace(",", " "))
metric_columns[2].metric("Продано товаров", f"{units_sold:,}".replace(",", " "))
metric_columns[3].metric(
    "Средний чек",
    f"{average_order_value:,.0f} ₽".replace(",", " "),
)

st.subheader("Графики продаж")
chart_columns = st.columns(2)

daily_sales = (
    filtered_sales.groupby("sale_date", as_index=False)["revenue"]
    .sum()
    .sort_values("sale_date")
)
sales_trend = px.line(
    daily_sales,
    x="sale_date",
    y="revenue",
    markers=True,
    title="Выручка по дням",
    labels={"sale_date": "Дата", "revenue": "Выручка, ₽"},
)
sales_trend.update_layout(hovermode="x unified")
chart_columns[0].plotly_chart(sales_trend, width="stretch")

category_summary = (
    filtered_sales.groupby("category", as_index=False)["revenue"]
    .sum()
    .sort_values("revenue", ascending=False)
)
category_chart = px.bar(
    category_summary,
    x="category",
    y="revenue",
    color="category",
    title="Выручка по категориям",
    labels={"category": "Категория", "revenue": "Выручка, ₽"},
)
chart_columns[1].plotly_chart(category_chart, width="stretch")

product_summary = (
    filtered_sales.groupby("product", as_index=False)["quantity"]
    .sum()
    .sort_values("quantity", ascending=True)
)
product_chart = px.bar(
    product_summary,
    x="quantity",
    y="product",
    orientation="h",
    color="quantity",
    title="Количество продаж по товарам",
    labels={"product": "Товар", "quantity": "Продано, шт."},
)
st.plotly_chart(product_chart, width="stretch")

st.subheader("Данные о продажах")
display_sales = filtered_sales.rename(
    columns={
        "sale_id": "ID продажи",
        "order_id": "ID заказа",
        "sale_date": "Дата",
        "category": "Категория",
        "product": "Товар",
        "quantity": "Количество",
        "unit_price": "Цена за единицу, ₽",
        "revenue": "Выручка, ₽",
    }
)
st.dataframe(display_sales, width="stretch", hide_index=True)

csv_data = display_sales.to_csv(index=False).encode("utf-8-sig")
st.download_button(
    label="Скачать данные в CSV",
    data=csv_data,
    file_name="sales.csv",
    mime="text/csv",
)
