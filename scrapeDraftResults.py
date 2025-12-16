import csv
import os
from bs4 import BeautifulSoup as bs
import requests
from cookieString import cookies
from utils import setup_output_folders
from constants import leagueID, leagueStartYear, leagueEndYear

def setup_draft_output_folders(leagueID, season):
    """Setup output folders for draft results"""
    path = "./output/"
    if not os.path.isdir(path):
        os.mkdir(path)

    draft_path = path + leagueID + "-history-draftresults/"
    if not os.path.isdir(draft_path):
        os.mkdir(draft_path)
    
    return draft_path

def scrape_draft_round(soup, round_num):
    """Scrape draft picks for a specific round"""
    picks = []
    
    # Find all li elements that contain draft picks
    # Draft picks have a span with class='count' and contain player information
    all_li_elements = soup.find_all('li')
    
    for li in all_li_elements:
        # Look for the count span (pick number) - this identifies a draft pick
        count_span = li.find('span', class_='count')
        if not count_span:
            continue
            
        # Extract pick number (remove the period)
        pick_number = count_span.text.strip().rstrip('.')
        
        # Extract player name from the playerNameFull link
        player_name_link = li.find('a', class_=lambda x: x and 'playerNameFull' in x)
        if not player_name_link:
            continue
        player_name = player_name_link.text.strip()
        
        # Extract player position and team from the <em> tag
        position_team_em = li.find('em')
        position_team = position_team_em.text.strip() if position_team_em else ""
        
        # Extract fantasy team name - look for teamName class
        team_name_link = li.find('a', class_=lambda x: x and 'teamName' in x)
        if not team_name_link:
            continue
        fantasy_team_name = team_name_link.text.strip()
        
        # Extract manager name from the nested ul/li structure within the team wrapper
        manager_name = ""
        team_wrapper = li.find('span', class_='tw')
        if team_wrapper:
            manager_ul = team_wrapper.find('ul')
            if manager_ul:
                manager_li = manager_ul.find('li')
                if manager_li:
                    manager_name = manager_li.text.strip()
        
        picks.append({
            'pick_number': pick_number,
            'round': round_num,
            'player_name': player_name,
            'position_team': position_team,
            'fantasy_team_name': fantasy_team_name,
            'manager_name': manager_name
        })
    
    return picks

def get_total_rounds(soup):
    """Determine the total number of draft rounds from the navigation"""
    detail_nav = soup.find('div', class_='detailNav')
    if not detail_nav:
        return 16  # Default fallback
    
    round_links = detail_nav.find_all('a', href=lambda x: x and 'draftResultsDetail=' in x)
    max_round = 0
    for link in round_links:
        href = link.get('href', '')
        if 'draftResultsDetail=' in href:
            try:
                round_num = int(href.split('draftResultsDetail=')[1].split('&')[0])
                max_round = max(max_round, round_num)
            except (ValueError, IndexError):
                continue
    
    return max_round if max_round > 0 else 16

# Iterate through each season
for i in range(leagueStartYear, leagueEndYear + 1):
    season = str(i)
    setup_output_folders(leagueID, season)
    draft_directory = setup_draft_output_folders(leagueID, season)
    
    print(f"Processing draft results for {season}...")
    
    # First, get the first round to determine total number of rounds
    first_round_url = f'https://fantasy.nfl.com/league/{leagueID}/history/{season}/draftresults?draftResultsDetail=1&draftResultsTab=round&draftResultsType=results'
    
    try:
        page = requests.get(first_round_url, cookies=cookies)
        soup = bs(page.text, 'html.parser')
        
        total_rounds = get_total_rounds(soup)
        print(f"Found {total_rounds} rounds for {season}")
        
        all_picks = []
        
        # Scrape each round
        for round_num in range(1, total_rounds + 1):
            round_url = f'https://fantasy.nfl.com/league/{leagueID}/history/{season}/draftresults?draftResultsDetail={round_num}&draftResultsTab=round&draftResultsType=results'
            
            try:
                round_page = requests.get(round_url, cookies=cookies)
                round_soup = bs(round_page.text, 'html.parser')
                
                round_picks = scrape_draft_round(round_soup, round_num)
                all_picks.extend(round_picks)
                
                print(f"  Round {round_num}: {len(round_picks)} picks")
                
            except Exception as e:
                print(f"  Error scraping round {round_num}: {e}")
                continue
        
        # Write all picks to CSV
        csv_filename = os.path.join(draft_directory, f'{season}.csv')
        with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            header = ['PickNumber', 'Round', 'PlayerName', 'PositionTeam', 'FantasyTeamName', 'ManagerName']
            writer.writerow(header)
            
            for pick in all_picks:
                writer.writerow([
                    pick['pick_number'],
                    pick['round'],
                    pick['player_name'],
                    pick['position_team'],
                    pick['fantasy_team_name'],
                    pick['manager_name']
                ])
        
        print(f"  Wrote {len(all_picks)} total picks to {csv_filename}")
        
    except Exception as e:
        print(f"Error processing {season}: {e}")
        continue

print("Draft results scraping complete!")
