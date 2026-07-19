"""
Data loader module for reading transaction files (CSV/XLSX)
"""

import os
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path


def get_transaction_files(folder_path):
    """
    Auto-detect all CSV and XLSX files in the folder.
    
    Returns list of file paths for transaction files.
    """
    extensions = ['.csv', '.xlsx', '.xls']
    files = []
    
    for ext in extensions:
        files.extend(Path(folder_path).glob(f'*{ext}'))
    
    # Filter out system files and sort by date
    files = [f for f in files if not f.name.startswith('~')]
    return sorted([str(f) for f in files], reverse=True)


def parse_transaction_file(file_path):
    """
    Parse a single transaction file (CSV or XLSX).
    
    Returns DataFrame with columns: Status, Date, Description, Amount, Category
    Amount = Debit (positive) or Credit (negative)
    """
    try:
        file_ext = os.path.splitext(file_path)[1].lower()
        
        if file_ext == '.csv':
            df = pd.read_csv(file_path)
        elif file_ext in ['.xlsx', '.xls']:
            df = pd.read_excel(file_path)
        else:
            raise ValueError(f"Unsupported file format: {file_ext}")
        
        # Standardize column names (strip whitespace)
        df.columns = df.columns.str.strip()
        
        # Ensure required columns exist
        required_cols = ['Date', 'Description', 'Debit']
        if not all(col in df.columns for col in required_cols):
            raise ValueError(f"Missing required columns in {file_path}. Expected: {required_cols}")
        
        # Convert Date to datetime
        df['Date'] = pd.to_datetime(df['Date'])
        
        # Combine Debit/Credit into a single Amount column
        # Debit is positive (expense); Credit is optional and treated as zero when absent
        df['Debit'] = df['Debit'].fillna(0).astype(float)
        if 'Credit' in df.columns:
            df['Credit'] = df['Credit'].fillna(0).astype(float)
        else:
            df['Credit'] = 0.0
        df['Amount'] = df['Debit'] - df['Credit']
        
        # Add placeholder for category (will be filled by categorizer)
        df['Category'] = None
        
        # Keep only the columns we care about
        df = df[['Date', 'Description', 'Amount', 'Category']]
        
        return df
    
    except Exception as e:
        print(f"Error parsing {file_path}: {e}")
        return None


def load_all_transactions(folder_path, months_back=6):
    """
    Load all transaction files from the folder.
    
    Returns combined DataFrame with last 6 months of data.
    """
    files = get_transaction_files(folder_path)
    
    if not files:
        print(f"No transaction files found in {folder_path}")
        return pd.DataFrame()
    
    all_data = []
    
    for file_path in files:
        df = parse_transaction_file(file_path)
        if df is not None:
            all_data.append(df)
    
    if not all_data:
        return pd.DataFrame()
    
    combined = pd.concat(all_data, ignore_index=True)
    combined = combined.sort_values('Date', ascending=False).reset_index(drop=True)
    
    # Filter to last 6 months from the newest transaction date
    latest_date = combined['Date'].max()
    cutoff_date = latest_date - timedelta(days=180)
    combined = combined[combined['Date'] >= cutoff_date]
    
    return combined


def extract_merchant(description):
    """
    Extract merchant/vendor name from transaction description.
    
    Takes the first meaningful part before location codes/numbers.
    """
    if not description or len(description) == 0:
        return "Unknown"
    
    # Remove common patterns and take the first part
    parts = description.split()
    
    # Filter out location codes, numbers, and URLs
    merchant = []
    for part in parts:
        # Skip all-digit parts, all-caps location codes with numbers, and URLs
        if part.isdigit() or (len(part) > 2 and part.isupper() and any(c.isdigit() for c in part)):
            continue
        if 'null' in part.lower() or part.startswith('X'):
            continue
        merchant.append(part)
        # Take first few meaningful parts
        if len(merchant) >= 3:
            break
    
    result = ' '.join(merchant).strip()
    return result if result else "Unknown"
