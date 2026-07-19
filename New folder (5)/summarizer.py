"""
Summary engine for generating category sums by month
"""

import pandas as pd
from datetime import datetime, timedelta


def create_monthly_summary(df):
    """
    Create a summary of spending by category for each month.
    
    Returns DataFrame with:
    - Index: Year-Month string (e.g., "2025-12")
    - Columns: Category names
    - Values: Total spending amount for that category in that month
    """
    df = df.copy()
    
    # Filter out uncategorized transactions
    df = df[df['Category'].notna()]
    
    # Create year-month column
    df['YearMonth'] = df['Date'].dt.to_period('M')
    
    # Group by YearMonth and Category, sum amounts
    summary = df.groupby(['YearMonth', 'Category'])['Amount'].sum().unstack(fill_value=0)
    
    # Convert period index to string
    summary.index = summary.index.astype(str)
    
    # Sort by date ascending (oldest first)
    summary = summary.sort_index(ascending=True)
    
    return summary


def create_category_total(df):
    """
    Sum spending by category across all months.
    
    Returns Series with category names as index and total amounts as values.
    """
    df = df.copy()
    
    # Filter out uncategorized transactions
    df = df[df['Category'].notna()]
    
    totals = df.groupby('Category')['Amount'].sum().sort_values(ascending=False)
    
    return totals


def create_mom_comparison(df):
    """
    Create month-over-month comparison for each category.
    
    Returns DataFrame with:
    - Index: Year-Month string
    - Columns: Category names
    - Values: Total spending for that category in that month
    
    This is the same as create_monthly_summary but included for clarity.
    """
    return create_monthly_summary(df)


def get_last_n_months(df, n=6):
    """
    Filter DataFrame to last n months of data.
    
    Returns filtered DataFrame.
    """
    if len(df) == 0:
        return df
    
    cutoff_date = datetime.now() - timedelta(days=30*n)
    return df[df['Date'] >= cutoff_date]


def get_chart_data_donut_by_month(df):
    """
    Prepare data for donut chart showing category breakdown per month.
    
    Returns list of dicts, one per month, with:
    - month: "Dec 2025"
    - categories: dict of {category: amount}
    """
    df = df.copy()
    df = df[df['Category'].notna()]
    
    # Create year-month columns
    df['YearMonth'] = df['Date'].dt.to_period('M')
    df['MonthStr'] = df['Date'].dt.strftime('%b %Y')
    
    result = []

    # Use the Period month ordering to ensure chronological sort
    months = sorted(df['YearMonth'].unique())
    for ym in months:
        # ym is a Period ('YYYY-MM') — convert to display string like 'Dec 2025'
        month_str = ym.to_timestamp().strftime('%b %Y')
        group = df[df['YearMonth'] == ym]
        categories_dict = group.groupby('Category')['Amount'].sum().to_dict()
        # Only include positive amounts (spending)
        categories_dict = {k: abs(v) for k, v in categories_dict.items() if v > 0}

        result.append({
            'month': month_str,
            'categories': categories_dict
        })

    # Return the most recent 6 months, preserving chronological (oldest->newest) order
    return result[-6:]


def get_chart_data_mom_trends(df):
    """
    Prepare data for line/bar chart showing category trends month-over-month.
    
    Returns dict with:
    - months: list of month strings
    - categories: dict of {category_name: [amounts per month]}
    """
    summary = create_monthly_summary(df)
    
    if summary.empty:
        return {'months': [], 'categories': {}}
    
    # Take absolute values (expenses are positive on chart)
    summary = summary.abs()
    
    # Convert to dict format
    months = summary.index.tolist()
    categories = {}
    
    for col in summary.columns:
        categories[col] = summary[col].tolist()
    
    return {
        'months': months,
        'categories': categories
    }
