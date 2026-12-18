# DS 2002 Final Project

Team members: Angela Choi, Aidan Liu

The notebook is split in two (`notebooks/database.ipynb` and `notebooks/questions.ipynb`). The former has our pipeline to create the database file, and the latter does analysis, questions, and pulls from our API.

This was to make it easier to work with because they are fundamentally different processes.

Simply run the notebooks and they'll work.

The reflection is at the end of the `notebooks/questions.ipynb` notebook

# [Live API](http://aliu296.pythonanywhere.com/)

- `/teams`: All 18 ACC teams
- `/teams/{team}` One ACC team's summary and their last five games
- `/games?date=YYYY-MM-DD` All games involving an ACC team on that date
- `/matchup?a=...&b=...` Compare two teams, their ratings, and efficiency margins
- `/leaders?stat=...` Pull rankings for individual ACC players and their stats per game. Accepts points, rebounds, assists, steals, or blocks

# Database

- `teams`: Every ACC team and their opponents
- `team_crosswalk`: A crosswalk that links Torvik team names to ESPN team names
- `ratings`: Torvik ratings for all teams
- `games`: All ACC games so far this season from ESPN
- `team_games`: All ACC games so far this season, but from each team's perspective
- `player_games`: A flattened version of `team_games` which holds every player every game they were in and their statistics that game.

# Final Presentation

[https://youtu.be/oHKM30ZfUJ8](https://youtu.be/oHKM30ZfUJ8)

Happy Doomsday!

![doomsday](doomsday.gif)
