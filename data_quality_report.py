import os
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

DATA_DIR = "data"
REPORTS_DIR = "reports"
PLOTS_DIR = "plots"

DATA_FILES = {
    "customers": "olist_customers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}


def ensure_output_dirs():
    os.makedirs(REPORTS_DIR, exist_ok=True)
    os.makedirs(PLOTS_DIR, exist_ok=True)


def load_datasets():
    datasets = {}

    for table_name, file_name in DATA_FILES.items():
        file_path = os.path.join(DATA_DIR, file_name)

        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Missing file: {file_path}")

        df = pd.read_csv(file_path)
        datasets[table_name] = df

        print(f"Loaded {table_name}: {df.shape[0]:,} rows, {df.shape[1]:,} columns")

    return datasets


def profile_table(table_name, df):
    total_rows = len(df)

    profile_rows = []

    for column in df.columns:
        missing_count = df[column].isna().sum()
        missing_pct = (missing_count / total_rows) * 100 if total_rows > 0 else 0
        unique_count = df[column].nunique(dropna=True)
        unique_pct = (unique_count / total_rows) * 100 if total_rows > 0 else 0

        profile_rows.append({
            "table": table_name,
            "column": column,
            "data_type": str(df[column].dtype),
            "missing_count": missing_count,
            "missing_pct": round(missing_pct, 2),
            "unique_count": unique_count,
            "unique_pct": round(unique_pct, 2),
        })

    return pd.DataFrame(profile_rows)


def create_table_summary(datasets):
    summary_rows = []

    for table_name, df in datasets.items():
        duplicate_rows = df.duplicated().sum()
        total_cells = df.shape[0] * df.shape[1]
        missing_cells = df.isna().sum().sum()
        completeness_pct = ((total_cells - missing_cells) / total_cells) * 100 if total_cells > 0 else 0

        summary_rows.append({
            "table": table_name,
            "rows": df.shape[0],
            "columns": df.shape[1],
            "duplicate_rows": duplicate_rows,
            "total_missing_values": missing_cells,
            "overall_completeness_pct": round(completeness_pct, 2),
        })

    return pd.DataFrame(summary_rows)


def save_basic_reports(datasets):
    all_profiles = []

    for table_name, df in datasets.items():
        profile_df = profile_table(table_name, df)
        all_profiles.append(profile_df)

    column_profile = pd.concat(all_profiles, ignore_index=True)
    table_summary = create_table_summary(datasets)

    table_summary.to_csv(os.path.join(REPORTS_DIR, "table_summary.csv"), index=False)
    column_profile.to_csv(os.path.join(REPORTS_DIR, "column_profile.csv"), index=False)

    print("\nSaved basic profiling reports:")
    print("- reports/table_summary.csv")
    print("- reports/column_profile.csv")

    return table_summary, column_profile

def run_validity_checks(datasets):
    checks = []

    def add_check(category, table, check_name, issue_count, total_rows):
        checks.append({
            "category": category,
            "table": table,
            "check_name": check_name,
            "issue_count": int(issue_count),
            "total_rows_checked": int(total_rows),
            "issue_pct": round((issue_count / total_rows) * 100, 2) if total_rows > 0 else 0
        })

    payments = datasets["order_payments"]
    items = datasets["order_items"]
    products = datasets["products"]
    orders = datasets["orders"]
    reviews = datasets["order_reviews"]

    add_check("validity", "order_payments", "payment_value should be >= 0",
              (payments["payment_value"] < 0).sum(), len(payments))

    add_check("validity", "order_items", "price should be >= 0",
              (items["price"] < 0).sum(), len(items))

    add_check("validity", "order_items", "freight_value should be >= 0",
              (items["freight_value"] < 0).sum(), len(items))

    for col in ["product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"]:
        add_check("validity", "products", f"{col} should be > 0",
                  ((products[col].notna()) & (products[col] <= 0)).sum(), len(products))

    add_check("validity", "order_reviews", "review_score should be between 1 and 5",
              (~reviews["review_score"].between(1, 5)).sum(), len(reviews))

    date_cols = [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date"
    ]

    for col in date_cols:
        converted = pd.to_datetime(orders[col], errors="coerce")
        add_check("validity", "orders", f"{col} should be parseable as datetime",
                  converted.isna().sum(), len(orders))

    return pd.DataFrame(checks)


def run_consistency_checks(datasets):
    checks = []

    def add_check(category, table, check_name, issue_count, total_rows):
        checks.append({
            "category": category,
            "table": table,
            "check_name": check_name,
            "issue_count": int(issue_count),
            "total_rows_checked": int(total_rows),
            "issue_pct": round((issue_count / total_rows) * 100, 2) if total_rows > 0 else 0
        })

    customers = datasets["customers"]
    orders = datasets["orders"].copy()
    items = datasets["order_items"]
    payments = datasets["order_payments"]
    reviews = datasets["order_reviews"]
    products = datasets["products"]
    sellers = datasets["sellers"]
    translations = datasets["category_translation"]

    add_check("consistency", "orders", "orders.customer_id should exist in customers.customer_id",
              (~orders["customer_id"].isin(customers["customer_id"])).sum(), len(orders))

    add_check("consistency", "order_items", "order_items.order_id should exist in orders.order_id",
              (~items["order_id"].isin(orders["order_id"])).sum(), len(items))

    add_check("consistency", "order_payments", "order_payments.order_id should exist in orders.order_id",
              (~payments["order_id"].isin(orders["order_id"])).sum(), len(payments))

    add_check("consistency", "order_reviews", "order_reviews.order_id should exist in orders.order_id",
              (~reviews["order_id"].isin(orders["order_id"])).sum(), len(reviews))

    add_check("consistency", "order_items", "order_items.product_id should exist in products.product_id",
              (~items["product_id"].isin(products["product_id"])).sum(), len(items))

    add_check("consistency", "order_items", "order_items.seller_id should exist in sellers.seller_id",
              (~items["seller_id"].isin(sellers["seller_id"])).sum(), len(items))

    product_categories = products["product_category_name"].dropna()
    add_check("consistency", "products", "product_category_name should exist in translation table",
              (~product_categories.isin(translations["product_category_name"])).sum(), len(product_categories))

    for col in [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date"
    ]:
        orders[col] = pd.to_datetime(orders[col], errors="coerce")

    add_check("consistency", "orders", "approval timestamp should not be before purchase timestamp",
              (orders["order_approved_at"] < orders["order_purchase_timestamp"]).sum(), len(orders))

    add_check("consistency", "orders", "carrier delivery timestamp should not be before approval timestamp",
              (orders["order_delivered_carrier_date"] < orders["order_approved_at"]).sum(), len(orders))

    add_check("consistency", "orders", "customer delivery timestamp should not be before carrier delivery timestamp",
              (orders["order_delivered_customer_date"] < orders["order_delivered_carrier_date"]).sum(), len(orders))

    return pd.DataFrame(checks)


def run_accuracy_checks(datasets):
    checks = []

    def add_check(category, table, check_name, issue_count, total_rows):
        checks.append({
            "category": category,
            "table": table,
            "check_name": check_name,
            "issue_count": int(issue_count),
            "total_rows_checked": int(total_rows),
            "issue_pct": round((issue_count / total_rows) * 100, 2) if total_rows > 0 else 0
        })

    orders = datasets["orders"].copy()
    items = datasets["order_items"]
    payments = datasets["order_payments"]

    for col in [
        "order_purchase_timestamp",
        "order_delivered_customer_date",
        "order_estimated_delivery_date"
    ]:
        orders[col] = pd.to_datetime(orders[col], errors="coerce")

    add_check("accuracy", "orders", "actual customer delivery should not be before purchase date",
              (orders["order_delivered_customer_date"] < orders["order_purchase_timestamp"]).sum(), len(orders))

    add_check("accuracy", "orders", "delivered orders should have customer delivery timestamp",
              ((orders["order_status"] == "delivered") & (orders["order_delivered_customer_date"].isna())).sum(), len(orders))

    order_item_totals = items.groupby("order_id")[["price", "freight_value"]].sum()
    order_item_totals["item_total"] = order_item_totals["price"] + order_item_totals["freight_value"]

    payment_totals = payments.groupby("order_id")["payment_value"].sum().reset_index()
    comparison = payment_totals.merge(
        order_item_totals[["item_total"]],
        left_on="order_id",
        right_index=True,
        how="inner"
    )

    comparison["difference"] = (comparison["payment_value"] - comparison["item_total"]).abs()

    add_check("accuracy", "order_payments", "payment total should approximately match item + freight total",
              (comparison["difference"] > 1.00).sum(), len(comparison))

    return pd.DataFrame(checks)


def detect_outliers(datasets):
    outlier_rows = []

    numeric_columns = {
        "order_items": ["price", "freight_value"],
        "order_payments": ["payment_value", "payment_installments"],
        "products": [
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm"
        ],
        "order_reviews": ["review_score"]
    }

    for table_name, columns in numeric_columns.items():
        df = datasets[table_name]

        for col in columns:
            if col not in df.columns:
                continue

            series = pd.to_numeric(df[col], errors="coerce").dropna()

            if series.empty:
                continue

            q1 = series.quantile(0.25)
            q3 = series.quantile(0.75)
            iqr = q3 - q1
            lower_bound = q1 - 1.5 * iqr
            upper_bound = q3 + 1.5 * iqr

            outlier_count = ((series < lower_bound) | (series > upper_bound)).sum()

            outlier_rows.append({
                "table": table_name,
                "column": col,
                "q1": round(q1, 2),
                "q3": round(q3, 2),
                "iqr": round(iqr, 2),
                "lower_bound": round(lower_bound, 2),
                "upper_bound": round(upper_bound, 2),
                "outlier_count": int(outlier_count),
                "outlier_pct": round((outlier_count / len(series)) * 100, 2)
            })

    return pd.DataFrame(outlier_rows)


def save_quality_checks(datasets):
    validity = run_validity_checks(datasets)
    consistency = run_consistency_checks(datasets)
    accuracy = run_accuracy_checks(datasets)
    outliers = detect_outliers(datasets)

    quality_checks = pd.concat([validity, consistency, accuracy], ignore_index=True)

    quality_checks.to_csv(os.path.join(REPORTS_DIR, "quality_checks.csv"), index=False)
    outliers.to_csv(os.path.join(REPORTS_DIR, "outlier_report.csv"), index=False)

    print("\nSaved quality check reports:")
    print("- reports/quality_checks.csv")
    print("- reports/outlier_report.csv")

    return quality_checks, outliers

def generate_visualizations(table_summary, column_profile, quality_checks, outliers):
    sns.set_theme(style="whitegrid")

    # 1. Completeness by table
    plt.figure(figsize=(12, 6))
    sns.barplot(
        data=table_summary,
        x="overall_completeness_pct",
        y="table"
    )
    plt.title("Overall Completeness Percentage by Table")
    plt.xlabel("Completeness (%)")
    plt.ylabel("Table")
    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "completeness_by_table.png"))
    plt.close()

    # 2. Top missing columns
    top_missing = column_profile.sort_values("missing_pct", ascending=False).head(15)

    plt.figure(figsize=(12, 7))
    sns.barplot(
        data=top_missing,
        x="missing_pct",
        y="column",
        hue="table",
        dodge=False
    )
    plt.title("Top 15 Columns by Missing Percentage")
    plt.xlabel("Missing Values (%)")
    plt.ylabel("Column")
    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "top_missing_columns.png"))
    plt.close()

    # 3. Duplicate rows by table
    plt.figure(figsize=(12, 6))
    sns.barplot(
        data=table_summary,
        x="duplicate_rows",
        y="table"
    )
    plt.title("Duplicate Rows by Table")
    plt.xlabel("Duplicate Row Count")
    plt.ylabel("Table")
    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "duplicate_rows_by_table.png"))
    plt.close()

    # 4. Quality issue count by category
    issue_by_category = quality_checks.groupby("category")["issue_count"].sum().reset_index()

    plt.figure(figsize=(8, 5))
    sns.barplot(
        data=issue_by_category,
        x="category",
        y="issue_count"
    )
    plt.title("Total Data Quality Issues by Category")
    plt.xlabel("Category")
    plt.ylabel("Issue Count")
    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "quality_issues_by_category.png"))
    plt.close()

    # 5. Outlier count by table and column
    top_outliers = outliers.sort_values("outlier_count", ascending=False).head(12)
    top_outliers["label"] = top_outliers["table"] + "." + top_outliers["column"]

    plt.figure(figsize=(12, 7))
    sns.barplot(
        data=top_outliers,
        x="outlier_count",
        y="label"
    )
    plt.title("Top Numeric Columns by Outlier Count")
    plt.xlabel("Outlier Count")
    plt.ylabel("Table.Column")
    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "top_outlier_columns.png"))
    plt.close()

    print("\nSaved visualizations:")
    print("- plots/completeness_by_table.png")
    print("- plots/top_missing_columns.png")
    print("- plots/duplicate_rows_by_table.png")
    print("- plots/quality_issues_by_category.png")
    print("- plots/top_outlier_columns.png")

def generate_uniqueness_report(datasets):
    rows = []

    for table_name, df in datasets.items():
        total_rows = len(df)
        duplicate_rows = df.duplicated().sum()

        uniqueness_pct = (
            ((total_rows - duplicate_rows) / total_rows) * 100
            if total_rows > 0
            else 0
        )

        rows.append({
            "table": table_name,
            "total_rows": total_rows,
            "duplicate_rows": duplicate_rows,
            "uniqueness_pct": round(uniqueness_pct, 2)
        })

    uniqueness_df = pd.DataFrame(rows)

    uniqueness_df.to_csv(
        os.path.join(REPORTS_DIR, "uniqueness_report.csv"),
        index=False
    )

    return uniqueness_df

def generate_html_report(table_summary, column_profile, quality_checks, outliers):
    top_missing = column_profile.sort_values("missing_pct", ascending=False).head(20)
    top_quality_issues = quality_checks.sort_values("issue_count", ascending=False).head(20)
    top_outliers = outliers.sort_values("outlier_count", ascending=False).head(20)

    html = f"""
    <html>
    <head>
        <title>Olist Data Quality Report</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                margin: 40px;
                color: #222;
            }}
            h1, h2 {{
                color: #1f4e79;
            }}
            table {{
                border-collapse: collapse;
                width: 100%;
                margin-bottom: 30px;
                font-size: 14px;
            }}
            th, td {{
                border: 1px solid #ccc;
                padding: 8px;
                text-align: left;
            }}
            th {{
                background-color: #f2f2f2;
            }}
            img {{
                max-width: 900px;
                width: 100%;
                margin-bottom: 30px;
                border: 1px solid #ddd;
            }}
            .note {{
                background-color: #f8f9fa;
                padding: 15px;
                border-left: 5px solid #1f4e79;
                margin-bottom: 25px;
            }}
        </style>
    </head>
    <body>
        <h1>Data Quality Report: Brazilian E-Commerce Public Dataset by Olist</h1>

        <div class="note">
            <p>
            This report evaluates the quality of the Brazilian E-Commerce Public Dataset by Olist.
            The dataset contains 9 CSV files and the main orders table contains 99,441 rows,
            satisfying the requirement of at least 5 files and a main table with more than 10,000 rows.
            </p>
        </div>

        <h2>1. Dataset Overview</h2>
        {table_summary.to_html(index=False)}

        <h2>2. Completeness Analysis</h2>
        <p>
        Completeness was assessed by calculating missing values and overall completeness percentage
        for each table and column.
        </p>
        <img src="../plots/completeness_by_table.png">

        <h2>3. Top Missing Columns</h2>
        {top_missing.to_html(index=False)}
        <img src="../plots/top_missing_columns.png">

        <h2>4. Uniqueness and Duplicate Row Analysis</h2>
        <p>
        Uniqueness was assessed using duplicate row counts and column-level unique value counts.
        The geolocation table shows a large number of duplicate rows.
        </p>
        <img src="../plots/duplicate_rows_by_table.png">

        <h2>5. Validity, Consistency, and Accuracy Checks</h2>
        <p>
        Rule-based checks were applied to identify invalid values, broken relationships,
        inconsistent timestamps, and suspicious payment totals.
        </p>
        {top_quality_issues.to_html(index=False)}
        <img src="../plots/quality_issues_by_category.png">

        <h2>6. Outlier Detection</h2>
        <p>
        Outliers were detected using the interquartile range method for key numeric columns.
        </p>
        {top_outliers.to_html(index=False)}
        <img src="../plots/top_outlier_columns.png">

        <h2>7. Generated Supporting Files</h2>
        <ul>
            <li>reports/table_summary.csv</li>
            <li>reports/column_profile.csv</li>
            <li>reports/quality_checks.csv</li>
            <li>reports/outlier_report.csv</li>
            <li>plots/completeness_by_table.png</li>
            <li>plots/top_missing_columns.png</li>
            <li>plots/duplicate_rows_by_table.png</li>
            <li>plots/quality_issues_by_category.png</li>
            <li>plots/top_outlier_columns.png</li>
        </ul>
    </body>
    </html>
    """

    report_path = os.path.join(REPORTS_DIR, "data_quality_report.html")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(html)

    print("\nSaved HTML report:")
    print("- reports/data_quality_report.html")

def main():
    print("Starting Olist data quality assessment...\n")

    ensure_output_dirs()
    datasets = load_datasets()

    print("\nDataset loaded successfully.")
    print(f"Total tables loaded: {len(datasets)}")

    main_table_rows = len(datasets["orders"])
    print(f"Main table rows: {main_table_rows:,}")

    if len(datasets) >= 5 and main_table_rows >= 10_000:
        print("Dataset requirement satisfied: 5+ files and main table has 10,000+ rows.")
    else:
        print("Dataset requirement NOT satisfied.")

    table_summary, column_profile = save_basic_reports(datasets)

    quality_checks, outliers = save_quality_checks(datasets)

    generate_visualizations(table_summary, column_profile, quality_checks, outliers)

    generate_html_report(table_summary, column_profile, quality_checks, outliers)

    uniqueness_df = generate_uniqueness_report(datasets)

    print("\nQuality Checks:")
    print(quality_checks)

    print("\nOutlier Report:")
    print(outliers)

    print("\nTable Summary:")
    print(table_summary)


if __name__ == "__main__":
    main()