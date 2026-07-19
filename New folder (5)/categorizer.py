"""
Vendor categorization engine
"""

import json
import os
from data_loader import extract_merchant


VENDOR_MAPPING_FILE = 'vendor_categories.json'


def load_mappings():
    """Load vendor-to-category mappings from JSON file."""
    if os.path.exists(VENDOR_MAPPING_FILE):
        with open(VENDOR_MAPPING_FILE, 'r') as f:
            return json.load(f)
    return {}


def save_mappings(mappings):
    """Save vendor-to-category mappings to JSON file."""
    with open(VENDOR_MAPPING_FILE, 'w') as f:
        json.dump(mappings, f, indent=2)


def find_category_for_description(description, mappings):
    """
    Look up category by full description.
    First tries exact match, then tries finding partial matches in mappings.
    
    Returns category name if found, None otherwise.
    """
    # Exact match first
    if description in mappings:
        return mappings[description]
    
    # Partial match (case-insensitive) - check if any known vendor is in this description
    description_lower = description.lower()
    for vendor_name, category in mappings.items():
        vendor_lower = vendor_name.lower()
        # If vendor name is in the description
        if vendor_lower in description_lower:
            return category
    
    return None


def find_category_for_merchant(merchant_name, mappings):
    """
    Look up merchant in the category mappings.
    
    Returns category name if found, None otherwise.
    """
    # Exact match first
    if merchant_name in mappings:
        return mappings[merchant_name]
    
    # Partial match (case-insensitive)
    merchant_lower = merchant_name.lower()
    for vendor, category in mappings.items():
        if vendor.lower() in merchant_lower or merchant_lower in vendor.lower():
            return category
    
    return None


def categorize_transactions(df, mappings=None):
    """
    Categorize all transactions in DataFrame using the mappings.
    
    Returns DataFrame with categories filled in. Uncategorized transactions have Category=None.
    """
    if mappings is None:
        mappings = load_mappings()
    
    df = df.copy()
    
    for idx, row in df.iterrows():
        if pd.isna(row['Category']):
            merchant = extract_merchant(row['Description'])
            category = find_category_for_merchant(merchant, mappings)
            df.at[idx, 'Category'] = category
    
    return df


def get_uncategorized_merchants(df, mappings=None):
    """
    Get list of merchants that don't have categories yet.
    
    Returns list of tuples: (merchant_name, transaction_count)
    """
    if mappings is None:
        mappings = load_mappings()
    
    uncategorized = {}
    
    for idx, row in df.iterrows():
        if pd.isna(row['Category']):
            merchant = extract_merchant(row['Description'])
            if merchant not in mappings:
                uncategorized[merchant] = uncategorized.get(merchant, 0) + 1
    
    return sorted(uncategorized.items(), key=lambda x: x[1], reverse=True)


def add_vendor_category(merchant_name, category):
    """
    Add or update a vendor-to-category mapping.
    """
    mappings = load_mappings()
    mappings[merchant_name] = category
    save_mappings(mappings)


import pandas as pd
