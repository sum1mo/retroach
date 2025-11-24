import os
import requests
import json

# Read from env variables
username = os.getenv('RETROACH_USERNAME', '')
api_key  = os.getenv('RETROACH_API_KEY', '')

if not username or not api_key:
    raise ValueError("Environment variables RETROACH_USERNAME and RETROACH_API_KEY must be set.")

params = {'z': username, 'y': api_key}

response = requests.get('https://retroachievements.org/API/API_GetConsoleIDs.php', params=params)
response.raise_for_status()
all_systems = response.json()

with open('allgames.jsonl', 'w') as writer:
    for system in all_systems:
        system_id = system['ID']
        params['i'] = system_id

        response = requests.get('https://retroachievements.org/API/API_GetGameList.php', params=params)
        response.raise_for_status()

        for game in response.json():
            json.dump(game, writer)
            writer.write('\n')
