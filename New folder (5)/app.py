"""
Monthly Transaction Categorizer
Loads transaction files, categorizes them, and generates an HTML spending analysis report.
""

from data_loader import load_all_transactions, get_transaction_files
from categorizer import load_mappings, save_mappings, find_category_for_description
from summarizer import create_monthly_summary, create_category_total, get_chart_data_donut_by_month, get_chart_data_mom_trends
import os
import json
import pandas as pd
from typing import Dict, Optional


# Constants
CONSOLE_WIDTH = 60
MONTHS_TO_SHOW = 6
DATA_FOLDER_DEFAULT = os.path.dirname(os.path.abspath(__file__))


class TransactionCategorizer:
    """Main application class for categorizing and reporting on transactions."""
    
    def __init__(self, data_folder: Optional[str] = None) -> None:
        """Initialize the categorizer with data folder location.
        
        Args:
            data_folder: Path to folder containing transaction files. 
                        Defaults to script directory.
        """
        self.data_folder = data_folder or DATA_FOLDER_DEFAULT
        self.output_file = os.path.join(self.data_folder, 'report.html')
        self.mappings: Dict[str, str] = {}
        self.df: Optional[pd.DataFrame] = None
    
    def run(self) -> bool:
        """Execute the full categorization and report generation workflow.
        
        Returns:
            True if successful, False if an error occurred.
        """
        try:
            self._load_data()
            self._load_categories()
            self._prompt_for_categories()
            self._apply_categories()
            self._generate_report()
            self._print_summary()
        except (ValueError, IOError, KeyError) as e:
            print(f"Error: {e}")
            return False
        except Exception as e:
            print(f"Unexpected error: {e}")
            return False
        return True
    
    def _load_data(self) -> None:
        """Load transaction files from folder.
        
        Raises:
            ValueError: If no transaction files found or no data loaded.
        """
        print("Loading transaction files...")
        files = get_transaction_files(self.data_folder)
        
        if not files:
            raise ValueError("No CSV or XLSX files found in the folder!")
        
        print(f"Found {len(files)} file(s)")
        for f in files:
            print(f"   - {os.path.basename(f)}")
        
        self.df = load_all_transactions(self.data_folder)
        
        if self.df is None or self.df.empty:
            raise ValueError("No transactions loaded!")
        
        print(f"Loaded {len(self.df)} transactions from the last 6 months\n")
    
    def _load_categories(self) -> None:
        """Load existing vendor category mappings."""
        print("Loading vendor categories...")
        self.mappings = load_mappings()
        print(f"Loaded {len(self.mappings)} existing vendor mappings\n")
    
    def _prompt_for_categories(self) -> None:
        """Prompt user to categorize uncategorized transactions."""
        uncategorized = self._find_uncategorized()
        
        if not uncategorized:
            print("All transactions are categorized!\n")
            return
        
        print(f"Found {len(uncategorized)} uncategorized transaction(s):\n")
        self._categorize_with_user(uncategorized)
    
    def _find_uncategorized(self) -> Dict[str, int]:
        """Find all uncategorized transaction descriptions.
        
        Returns:
            Dictionary mapping uncategorized descriptions to their counts.
        """
        uncategorized: Dict[str, int] = {}
        for _, row in self.df.iterrows():
            description = row['Description']
            if find_category_for_description(description, self.mappings) is None:
                uncategorized[description] = uncategorized.get(description, 0) + 1
        return uncategorized
    
    def _categorize_with_user(self, uncategorized: Dict[str, int]) -> None:
        """Interactively categorize transactions with user input.
        
        Args:
            uncategorized: Dictionary of descriptions to categorize and their counts.
        """
        for description in sorted(uncategorized.keys()):
            count = uncategorized[description]
            print(f"  Transaction ({count}x): {description}")
            try:
                category = input("  Category (or press Enter to skip): ").strip()
            except EOFError:
                print("  (Skipped - no more input)")
                break
            
            if category:
                self.mappings[description] = category
                print("  Saved\n")
        
        if self.mappings:
            save_mappings(self.mappings)
            print("Vendor mappings saved!\n")
    
    def _apply_categories(self) -> None:
        """Apply categories to all transactions using category mappings."""
        print("Categorizing transactions...")
        self.df['Category'] = self.df['Description'].apply(
            lambda x: find_category_for_description(x, self.mappings)
        )
    
    def _generate_report(self) -> None:
        """Generate and save HTML report to file."""
        print("Generating HTML report...")
        html_content = self._build_html_report()
        
        with open(self.output_file, 'w', encoding='utf-8') as f:
            f.write(html_content)
    
    def _print_summary(self) -> None:
        """Print transaction summary statistics to console."""
        total_spending = self.df[self.df['Amount'] > 0]['Amount'].sum()
        total_income = abs(self.df[self.df['Amount'] < 0]['Amount'].sum())
        categories = self.df[self.df['Category'].notna()]['Category'].nunique()
        
        print(f"Report saved to: {self.output_file}\n")
        print(f"Summary:")
        print(f"   Total Spending: ${total_spending:.2f}")
        print(f"   Total Income: ${total_income:.2f}")
        print(f"   Transactions: {len(self.df)}")
        print(f"   Categories: {categories}\n")
    
    def _build_html_report(self) -> str:
        """Build the complete HTML report content.
        
        Returns:
            Complete HTML report as string.
        """
        summary = create_monthly_summary(self.df)
        category_totals = create_category_total(self.df)
        donut_data = get_chart_data_donut_by_month(self.df)
        mom_trends = get_chart_data_mom_trends(self.df)
        
        stats = {
            'total_spending': self.df[self.df['Amount'] > 0]['Amount'].sum(),
            'total_income': abs(self.df[self.df['Amount'] < 0]['Amount'].sum()),
            'num_transactions': len(self.df),
            'num_categories': len(mom_trends['categories'])
        }
        
        return HTMLReportGenerator(
            df=self.df,
            summary=summary,
            category_totals=category_totals,
            donut_data=donut_data,
            mom_trends=mom_trends,
            stats=stats
        ).generate()


def main() -> None:
    """Entry point for the application."""
    print("\n" + "="*CONSOLE_WIDTH)
    print("[TRANSACTION CATEGORIZER]")
    print("="*CONSOLE_WIDTH + "\n")
    
    app = TransactionCategorizer()
    if app.run():
        print("Done! Open report.html in your browser to view your analysis.\n")


class HTMLReportGenerator:
    """Generates formatted HTML reports from transaction data."""
    
    COLORS = ['#667eea', '#764ba2', '#f093fb', '#4facfe', '#43e97b', '#fa709a', '#ffa502', '#ff6b6b']
    
    def __init__(self, df: pd.DataFrame, summary: pd.DataFrame, category_totals: pd.Series,
                 donut_data: list, mom_trends: dict, stats: dict) -> None:
        """Initialize HTML report generator.
        
        Args:
            df: Transaction DataFrame.
            summary: Monthly summary by category.
            category_totals: Total spending per category.
            donut_data: Chart data for donut charts.
            mom_trends: Month-over-month trend data.
            stats: Summary statistics dictionary.
        """
        self.df = df
        self.summary = summary
        self.category_totals = category_totals
        self.donut_data = donut_data
        self.mom_trends = mom_trends
        self.stats = stats
        
        # Create consistent category ordering and color mapping
        self.category_order = sorted(mom_trends['categories'].keys())
        self.category_colors = {
            category: self.COLORS[idx % len(self.COLORS)]
            for idx, category in enumerate(self.category_order)
        }
    
    def generate(self) -> str:
        """Generate complete HTML report.
        
        Returns:
            Complete HTML report as string.
        """
        return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Transaction Report</title>
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        {self._get_styles()}
    </head>
    <body>
        <div class="container">
            {self._get_header()}
            {self._get_stats_section()}
            <div class="content">
                {self._get_master_sheet_section()}
                {self._get_category_totals_section()}
                {self._get_charts_section()}
            </div>
            {self._get_footer()}
        </div>
    </body>
    </html>
    """
    
    def _get_styles(self) -> str:
        """Get CSS styles for the report.
        
        Returns:
            Style tag with CSS content.
        """
        return """<style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }
            
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                padding: 20px;
            }
            
            .container {
                max-width: 1400px;
                margin: 0 auto;
                background: white;
                border-radius: 10px;
                box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
                overflow: hidden;
            }
            
            .header {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 40px;
                text-align: center;
            }
            
            .header h1 {
                font-size: 2.5em;
                margin-bottom: 10px;
            }
            
            .stats {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                gap: 20px;
                padding: 30px;
                background: #f8f9fa;
                border-bottom: 2px solid #e0e0e0;
            }
            
            .stat-card {
                background: white;
                padding: 20px;
                border-radius: 8px;
                text-align: center;
                border-left: 4px solid #667eea;
            }
            
            .stat-label {
                font-size: 0.9em;
                color: #666;
                margin-bottom: 10px;
            }
            
            .stat-value {
                font-size: 2em;
                font-weight: bold;
                color: #667eea;
            }
            
            .content {
                padding: 40px;
            }
            
            .section {
                margin-bottom: 50px;
            }
            
            .section h2 {
                color: #667eea;
                margin-bottom: 20px;
                padding-bottom: 10px;
                border-bottom: 2px solid #667eea;
                font-size: 1.8em;
            }
            
            table {
                width: 100%;
                border-collapse: collapse;
                background: white;
                border-radius: 8px;
                overflow: hidden;
                box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
            }
            
            th {
                background: #f8f9fa;
                padding: 15px;
                text-align: left;
                font-weight: 600;
                border-bottom: 2px solid #667eea;
                color: #333;
            }
            
            td {
                padding: 12px 15px;
                border-bottom: 1px solid #e0e0e0;
            }
            
            tr:hover {
                background: #f8f9fa;
            }
            
            .number {
                text-align: right;
                font-family: 'Courier New', monospace;
            }
            
            .charts {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
                gap: 30px;
                margin-top: 30px;
            }
            
            .chart-container {
                background: white;
                padding: 20px;
                border-radius: 8px;
                box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
            }
            
            .chart-container h3 {
                text-align: center;
                color: #333;
                margin-bottom: 15px;
            }
            
            canvas {
                max-height: 300px;
            }
            
            .mom-chart {
                grid-column: 1 / -1;
            }
            
            .footer {
                text-align: center;
                color: #999;
                padding: 20px;
                border-top: 1px solid #e0e0e0;
            }
        </style>"""
    
    def _get_header(self) -> str:
        """Get page header HTML.
        
        Returns:
            Header section with title and subtitle.
        """
        return """<div class="header">
                <h1>Transaction Analysis Report</h1>
                <p>Monthly spending breakdown and trends</p>
            </div>"""
    
    def _get_stats_section(self) -> str:
        """Get statistics cards section.
        
        Returns:
            Stats section with spending, income, transactions, and categories.
        """
        return f"""<div class="stats">
                <div class="stat-card">
                    <div class="stat-label">Total Spending</div>
                    <div class="stat-value">${self.stats['total_spending']:.2f}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">Total Income</div>
                    <div class="stat-value">${self.stats['total_income']:.2f}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">Transactions</div>
                    <div class="stat-value">{self.stats['num_transactions']}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">Categories</div>
                    <div class="stat-value">{self.stats['num_categories']}</div>
                </div>
            </div>"""
    
    def _get_master_sheet_section(self) -> str:
        """Get master sheet table section.
        
        Returns:
            Master sheet showing category totals by month.
        """
        master_html = "<table><thead><tr><th>Category</th>"
        for col in self.summary.columns:
            master_html += f"<th>{col}</th>"
        master_html += "<th>Total</th></tr></thead><tbody>"
        
        for category, row in self.summary.iterrows():
            row_total = row.sum()
            master_html += f"<tr><td><strong>{category}</strong></td>"
            for value in row:
                master_html += f"<td class='number'>${value:.2f}</td>"
            master_html += f"<td class='number'><strong>${row_total:.2f}</strong></td></tr>"
        
        master_html += "</tbody></table>"
        
        return f"""<div class="section">
                <h2>Master Sheet - Category Totals by Month</h2>
                {master_html}
            </div>"""
    
    def _get_category_totals_section(self) -> str:
        """Get category totals table section.
        
        Returns:
            Section showing average monthly spending per category.
        """
        # Calculate number of months for averaging
        num_months = len(self.summary) if not self.summary.empty else 1
        
        category_html = "<table><thead><tr><th>Category</th><th>Monthly Average</th></tr></thead><tbody>"
        for category, amount in self.category_totals.items():
            avg_amount = amount / num_months
            category_html += f"<tr><td>{category}</td><td class='number'>${avg_amount:.2f}</td></tr>"
        category_html += "</tbody></table>"
        
        return f"""<div class="section">
                <h2>Category Averages</h2>
                {category_html}
            </div>"""
    
    def _get_charts_section(self) -> str:
        """Get charts section with donut and line charts.
        
        Returns:
            Section containing monthly donut charts and MOM trends chart.
        """
        donut_html = self._build_donut_charts()
        mom_html = self._build_mom_chart()
        
        return f"""<div class="section">
                <h2>Monthly Breakdown</h2>
                <div class="charts">
                    {donut_html}
                </div>
            </div>
            <div class="section">
                <h2>Month-over-Month Trends</h2>
                {mom_html}
            </div>"""
    
    def _get_footer(self) -> str:
        """Get page footer HTML.
        
        Returns:
            Footer with generation attribution.
        """
        return """<div class="footer">
                <p>Generated by Monthly Transaction Categorizer</p>
            </div>"""
    
    def _build_donut_charts(self) -> str:
        """Build donut chart HTML for each month.
        
        Returns:
            HTML string with donut charts for last 6 months.
        """
        donut_html = ""
        for idx, month_data in enumerate(self.donut_data[-MONTHS_TO_SHOW:]):
            # Reorder categories consistently and include zero values for missing categories
            labels = []
            values = []
            colors = []
            
            for category in self.category_order:
                labels.append(category)
                values.append(month_data['categories'].get(category, 0))
                colors.append(self.category_colors[category])
            
            donut_html += f"""<div class="chart-container">
                <h3>{month_data['month']}</h3>
                <canvas id="donut_{idx}"></canvas>
                <script>
                    new Chart(document.getElementById('donut_{idx}'), {{
                        type: 'doughnut',
                        data: {{
                            labels: {json.dumps(labels)},
                            datasets: [{{
                                data: {json.dumps(values)},
                                backgroundColor: {json.dumps(colors)},
                                borderColor: '#fff',
                                borderWidth: 2
                            }}]
                        }},
                        options: {{
                            responsive: true,
                            maintainAspectRatio: true,
                            plugins: {{
                                legend: {{position: 'bottom'}},
                                tooltip: {{
                                    callbacks: {{
                                        label: function(context) {{
                                            let total = context.dataset.data.reduce((a, b) => a + b, 0);
                                            let percentage = ((context.parsed / total) * 100).toFixed(1);
                                            return context.label + ': $' + context.parsed.toFixed(2) + ' (' + percentage + '%)';
                                        }}
                                    }}
                                }}
                            }}
                        }}
                    }});
                </script>
            </div>"""
        return donut_html
    
    def _build_mom_chart(self) -> str:
        """Build month-over-month trend chart HTML.
        
        Returns:
            HTML string with line chart showing category trends over time.
        """
        mom_labels = self.mom_trends['months']
        mom_datasets = []
        
        # Use consistent category ordering from initialization
        for category in self.category_order:
            values = self.mom_trends['categories'].get(category, [0] * len(mom_labels))
            color = self.category_colors[category]
            mom_datasets.append({
                'label': category,
                'data': values,
                'hidden': True,
                'borderColor': color,
                'backgroundColor': f'{color}20',
                'borderWidth': 2,
                'tension': 0.1,
                'fill': False
            })
        
        return f"""<div class="chart-container mom-chart">
                <canvas id="momChart"></canvas>
                <script>
                    new Chart(document.getElementById('momChart'), {{
                        type: 'line',
                        data: {{
                            labels: {json.dumps(mom_labels)},
                            datasets: {json.dumps(mom_datasets)}
                        }},
                        options: {{
                            responsive: true,
                            plugins: {{legend: {{position: 'bottom'}}}},
                            scales: {{y: {{beginAtZero: true}}}}
                        }}
                    }});
                </script>
            </div>"""


if __name__ == '__main__':
    main()
