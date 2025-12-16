import csv
import os
from bs4 import BeautifulSoup as bs
import requests
from cookieString import cookies
from utils import setup_output_folders
from constants import leagueID, leagueStartYear, leagueEndYear
from datetime import datetime
import re

def setup_adds_drops_output_folders(leagueID, season):
    """Setup output folders for adds/drops results"""
    path = "./output/"
    if not os.path.isdir(path):
        os.mkdir(path)

    adds_drops_path = path + leagueID + "-history-adds-drops/"
    if not os.path.isdir(adds_drops_path):
        os.mkdir(adds_drops_path)
    
    return adds_drops_path

def parse_date_for_sorting(date_str):
    """Parse date string for chronological sorting"""
    try:
        # Format: "Dec 23, 9:31pm" -> convert to datetime for sorting
        # Handle both 12-hour format with am/pm
        date_str = date_str.strip()
        
        # Add current year if not present (assuming current season)
        if ',' in date_str and len(date_str.split(',')) == 2:
            date_part, time_part = date_str.split(',')
            time_part = time_part.strip()
            
            # Parse the date and time
            month_day = date_part.strip()
            
            # Convert month abbreviation to number
            month_map = {
                'Jan': 1, 'Feb': 2, 'Mar': 3, 'Apr': 4, 'May': 5, 'Jun': 6,
                'Jul': 7, 'Aug': 8, 'Sep': 9, 'Oct': 10, 'Nov': 11, 'Dec': 12
            }
            
            month_str, day_str = month_day.split()
            month = month_map.get(month_str, 1)
            day = int(day_str)
            
            # Parse time
            if 'am' in time_part.lower() or 'pm' in time_part.lower():
                time_clean = time_part.lower().replace('am', '').replace('pm', '').strip()
                hour, minute = map(int, time_clean.split(':'))
                
                if 'pm' in time_part.lower() and hour != 12:
                    hour += 12
                elif 'am' in time_part.lower() and hour == 12:
                    hour = 0
            else:
                hour, minute = 0, 0
            
            # Use 2019 as default year (can be adjusted)
            return datetime(2019, month, day, hour, minute)
    except:
        pass
    
    return datetime(2019, 1, 1)  # Default fallback

def scrape_transaction_page(url, transaction_type):
    """Scrape a single page of transactions"""
    transactions = []
    
    try:
        page = requests.get(url, cookies=cookies)
        soup = bs(page.text, 'html.parser')
        
        # Find the transactions table
        table = soup.find('table', class_='tableType-transaction')
        if not table:
            return transactions, False  # No more pages
        
        # Find all transaction rows
        row_class_pattern = f'transaction-{transaction_type}'
        transaction_rows = table.find_all('tr', class_=lambda x: x and row_class_pattern in str(x))
        
        for row in transaction_rows:
            # Extract basic info
            date_cell = row.find('td', class_='transactionDate')
            week_cell = row.find('td', class_='transactionWeek')
            type_cell = row.find('td', class_='transactionType')
            player_cell = row.find('td', class_='playerNameAndInfo')
            from_cell = row.find('td', class_='transactionFrom')
            to_cell = row.find('td', class_='transactionTo')
            by_cell = row.find('td', class_='transactionOwner')
            
            if not all([date_cell, week_cell, type_cell, player_cell, from_cell, to_cell]):
                continue
            
            # Extract data
            date_str = date_cell.text.strip()
            week = week_cell.text.strip()
            trans_type = type_cell.text.strip()
            
            # Extract player info
            player_link = player_cell.find('a', class_=lambda x: x and 'playerNameFull' in x)
            player_name = player_link.text.strip() if player_link else ""
            
            position_em = player_cell.find('em')
            position_team = position_em.text.strip() if position_em else ""
            
            # Extract from/to info
            from_text = from_cell.text.strip()
            to_text = to_cell.text.strip()
            
            # For team names, extract just the team name
            from_team_link = from_cell.find('a', class_=lambda x: x and 'teamName' in x)
            if from_team_link:
                from_text = from_team_link.text.strip()
            
            to_team_link = to_cell.find('a', class_=lambda x: x and 'teamName' in x)
            if to_team_link:
                to_text = to_team_link.text.strip()
            
            # Extract manager info
            manager_span = by_cell.find('span', class_=lambda x: x and 'userName' in x)
            manager_name = manager_span.text.strip() if manager_span else ""
            
            # Extract transaction ID from row class
            trans_id = ""
            row_classes = row.get('class', [])
            for cls in row_classes:
                if f'transaction-{transaction_type}' in cls:
                    trans_id = cls
                    break
            
            transaction = {
                'date': date_str,
                'date_sort': parse_date_for_sorting(date_str),
                'week': week,
                'type': trans_type,
                'transaction_id': trans_id,
                'player_name': player_name,
                'position_team': position_team,
                'from': from_text,
                'to': to_text,
                'manager': manager_name
            }
            
            transactions.append(transaction)
        
        # Check if there are more pages
        pagination = soup.find('div', class_='pagination')
        has_next = False
        if pagination:
            next_link = pagination.find('a', string='>')
            has_next = next_link is not None
        
        return transactions, has_next
        
    except Exception as e:
        print(f"Error scraping page {url}: {e}")
        return transactions, False

def scrape_all_transactions(base_url, transaction_type, season):
    """Scrape all pages of a transaction type"""
    all_transactions = []
    offset = 0
    page_num = 1
    
    while True:
        if offset == 0:
            url = f"{base_url}?transactionType={transaction_type}"
        else:
            url = f"{base_url}?offset={offset}&transactionType={transaction_type}"
        
        print(f"  Scraping {transaction_type} page {page_num} (offset {offset})...")
        
        transactions, has_next = scrape_transaction_page(url, transaction_type)
        
        if not transactions:
            print(f"    No {transaction_type} found on page {page_num}")
            break
        
        all_transactions.extend(transactions)
        print(f"    Found {len(transactions)} {transaction_type} on page {page_num}")
        
        if not has_next:
            break
        
        offset += 21  # NFL Fantasy uses 21 items per page
        page_num += 1
        
        # Safety check to prevent infinite loops
        if page_num > 50:
            print(f"    Stopping at page {page_num} to prevent infinite loop")
            break
    
    return all_transactions

def scrape_adds_drops_for_season(season):
    """Scrape both adds and drops for a single season and combine chronologically"""
    print(f"Processing adds/drops for {season}...")
    
    setup_output_folders(leagueID, season)
    adds_drops_directory = setup_adds_drops_output_folders(leagueID, season)
    
    base_url = f'https://fantasy.nfl.com/league/{leagueID}/history/{season}/transactions'
    
    try:
        # Scrape adds
        print(f"  Scraping adds for {season}...")
        adds = scrape_all_transactions(base_url, 'add', season)
        
        # Scrape drops  
        print(f"  Scraping drops for {season}...")
        drops = scrape_all_transactions(base_url, 'drop', season)
        
        # Combine and sort chronologically (most recent first)
        all_transactions = adds + drops
        all_transactions.sort(key=lambda x: x['date_sort'], reverse=True)
        
        # Write to CSV
        csv_filename = os.path.join(adds_drops_directory, f'{season}.csv')
        with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            header = ['Date', 'Week', 'Type', 'TransactionID', 'PlayerName', 'PositionTeam', 'From', 'To', 'Manager']
            writer.writerow(header)
            
            for transaction in all_transactions:
                writer.writerow([
                    transaction['date'],
                    transaction['week'],
                    transaction['type'],
                    transaction['transaction_id'],
                    transaction['player_name'],
                    transaction['position_team'],
                    transaction['from'],
                    transaction['to'],
                    transaction['manager']
                ])
        
        print(f"  Found {len(adds)} adds and {len(drops)} drops")
        print(f"  Total transactions: {len(all_transactions)}")
        print(f"  Wrote adds/drops to {csv_filename}")
        return True
        
    except Exception as e:
        print(f"Error processing {season}: {e}")
        import traceback
        traceback.print_exc()
        return False

# Main execution
if __name__ == "__main__":
    print("Starting adds/drops scraping...")
    
    success_count = 0
    total_seasons = 0
    
    for year in range(leagueStartYear, leagueEndYear + 1):
        total_seasons += 1
        if scrape_adds_drops_for_season(str(year)):
            success_count += 1
    
    print(f"\nAdds/drops scraping complete!")
    print(f"Successfully processed {success_count}/{total_seasons} seasons")
