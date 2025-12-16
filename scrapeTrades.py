import csv
import os
from bs4 import BeautifulSoup as bs
import requests
from cookieString import cookies
from utils import setup_output_folders
from constants import leagueID, leagueStartYear, leagueEndYear

def setup_trades_output_folders(leagueID, season):
    """Setup output folders for trade results"""
    path = "./output/"
    if not os.path.isdir(path):
        os.mkdir(path)

    trades_path = path + leagueID + "-history-trades/"
    if not os.path.isdir(trades_path):
        os.mkdir(trades_path)
    
    return trades_path

def parse_trade_players(players_cell):
    """Parse the players involved in a trade from the players cell"""
    players = []
    
    # Find all player list items
    player_lis = players_cell.find_all('li')
    
    for li in player_lis:
        # Find player name link
        player_link = li.find('a', class_=lambda x: x and 'playerNameFull' in x)
        if player_link:
            player_name = player_link.text.strip()
            
            # Find position and team info
            position_em = li.find('em')
            position_team = position_em.text.strip() if position_em else ""
            
            players.append({
                'name': player_name,
                'position_team': position_team
            })
    
    return players

def parse_trade_teams(team_cell):
    """Parse team information from From/To cells"""
    teams = []
    
    # Look for team name links
    team_links = team_cell.find_all('a', class_=lambda x: x and 'teamName' in x)
    
    for team_link in team_links:
        team_name = team_link.text.strip()
        
        # Try to find manager name - usually in a span with userName class
        manager_span = team_cell.find('span', class_=lambda x: x and 'userName' in x)
        manager_name = manager_span.text.strip() if manager_span else ""
        
        teams.append({
            'team_name': team_name,
            'manager_name': manager_name
        })
    
    return teams

def scrape_trades_for_season(season):
    """Scrape trade data for a single season"""
    print(f"Processing trades for {season}...")
    
    setup_output_folders(leagueID, season)
    trades_directory = setup_trades_output_folders(leagueID, season)
    
    # URL for trades
    trades_url = f'https://fantasy.nfl.com/league/{leagueID}/history/{season}/transactions?transactionType=trade'
    
    try:
        page = requests.get(trades_url, cookies=cookies)
        soup = bs(page.text, 'html.parser')
        
        # Find the trades table
        trades_table = soup.find('table', class_='tableType-transaction')
        if not trades_table:
            print(f"  No trades table found for {season}")
            return False
        
        # Find all trade rows
        trade_rows = trades_table.find_all('tr', class_=lambda x: x and 'transaction-trade' in x)
        
        if not trade_rows:
            print(f"  No trades found for {season}")
            # Still create an empty CSV file
            csv_filename = os.path.join(trades_directory, f'{season}.csv')
            with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                header = ['Date', 'Week', 'TradeID', 'PlayerName', 'PlayerPositionTeam', 'FromTeam', 'FromManager', 'ToTeam', 'ToManager', 'ProcessedBy']
                writer.writerow(header)
            print(f"  Created empty trades file: {csv_filename}")
            return True
        
        all_trades = []
        
        for row in trade_rows:
            # Extract basic trade info
            date_cell = row.find('td', class_='transactionDate')
            week_cell = row.find('td', class_='transactionWeek')
            players_cell = row.find('td', class_='playerNameAndInfo')
            from_cell = row.find('td', class_='transactionFrom')
            to_cell = row.find('td', class_='transactionTo')
            by_cell = row.find('td', class_='transactionOwner')
            
            if not all([date_cell, week_cell, players_cell, from_cell, to_cell]):
                continue
            
            # Extract basic info
            trade_date = date_cell.text.strip()
            trade_week = week_cell.text.strip()
            processed_by = by_cell.text.strip() if by_cell else ""
            
            # Extract trade ID from row class
            trade_id = ""
            row_classes = row.get('class', [])
            for cls in row_classes:
                if 'transaction-trade' in cls:
                    trade_id = cls
                    break
            
            # Parse players
            players = parse_trade_players(players_cell)
            
            # Parse from/to teams
            from_teams = parse_trade_teams(from_cell)
            to_teams = parse_trade_teams(to_cell)
            
            # Create trade records - one row per player
            for i, player in enumerate(players):
                # Determine which team the player came from and went to
                # This is a simplification - in complex trades this might need more logic
                from_team = from_teams[0] if from_teams else {'team_name': '', 'manager_name': ''}
                to_team = to_teams[0] if to_teams else {'team_name': '', 'manager_name': ''}
                
                # For multi-team trades, try to match players to teams based on order
                if len(from_teams) > 1 and len(to_teams) > 1:
                    # Simple heuristic: alternate between teams for players
                    from_idx = i % len(from_teams)
                    to_idx = i % len(to_teams)
                    from_team = from_teams[from_idx]
                    to_team = to_teams[to_idx]
                
                trade_record = {
                    'date': trade_date,
                    'week': trade_week,
                    'trade_id': trade_id,
                    'player_name': player['name'],
                    'player_position_team': player['position_team'],
                    'from_team': from_team['team_name'],
                    'from_manager': from_team['manager_name'],
                    'to_team': to_team['team_name'],
                    'to_manager': to_team['manager_name'],
                    'processed_by': processed_by
                }
                
                all_trades.append(trade_record)
        
        # Write to CSV
        csv_filename = os.path.join(trades_directory, f'{season}.csv')
        with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            header = ['Date', 'Week', 'TradeID', 'PlayerName', 'PlayerPositionTeam', 'FromTeam', 'FromManager', 'ToTeam', 'ToManager', 'ProcessedBy']
            writer.writerow(header)
            
            for trade in all_trades:
                writer.writerow([
                    trade['date'],
                    trade['week'],
                    trade['trade_id'],
                    trade['player_name'],
                    trade['player_position_team'],
                    trade['from_team'],
                    trade['from_manager'],
                    trade['to_team'],
                    trade['to_manager'],
                    trade['processed_by']
                ])
        
        print(f"  Found {len(trade_rows)} trades with {len(all_trades)} total player movements")
        print(f"  Wrote trades to {csv_filename}")
        return True
        
    except Exception as e:
        print(f"Error processing {season}: {e}")
        import traceback
        traceback.print_exc()
        return False

# Main execution
if __name__ == "__main__":
    print("Starting trades scraping...")
    
    success_count = 0
    total_seasons = 0
    
    for year in range(leagueStartYear, leagueEndYear + 1):
        total_seasons += 1
        if scrape_trades_for_season(str(year)):
            success_count += 1
    
    print(f"\nTrades scraping complete!")
    print(f"Successfully processed {success_count}/{total_seasons} seasons")
