## How to run

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. Create a `.env` file with your [RetroAchievement username and api key](https://api-docs.retroachievements.org/#api-access). The file should look like this:
  ```
  RETROACH_USERNAME=...
  RETROACH_API_KEY=...
  ```
3. Run `uv run --env-file=.env crawl_all.py`:
  - This will crawl all systems, then all games per system, and write in to a file named `allgames.jsonl`.
  - Basically each game is one line in that file.
5. Run `uv run --env-file=.env fill_details.py allgames.jsonl`.
  - This will read the `allgames.jsonl` file above, enrich extra info for each game, then output into `final.csv`.
  - This takes very long (~ 10 hours?) because it has to call RA API for each game.
  - It maintains a `checkpoints.txt` file so that it can resume work in case of error or computer shutdown.
