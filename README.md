# FactWise Team Project Planner

This project implements the user, team, board, and task APIs defined by the supplied base classes. Each public API accepts a JSON string and returns a JSON string. Invalid requests raise `ValueError` with a clear message.

## Design

- `User`, `Team`, and `ProjectBoard` extend the supplied base classes; the base files are unchanged.
- Data is stored locally as JSON in `db/`: `users.json`, `teams.json`, and `boards.json`.
- A board stores its own tasks. This keeps a board and its tasks together and makes updates atomic through `storage.write_data`.
- Django is used for timezone-aware ISO timestamps. `storage.py` supplies minimal Django settings so the APIs can be called directly, without `manage.py` or `DJANGO_SETTINGS_MODULE`.
- Board exports are readable text files written to `out/`.

## Assumptions

- `add_task` requires `board_id`, although the supplied request example omits it; a task cannot otherwise be associated with a board.
- A task assignee must exist and belong to the board's team.
- A team has at most 50 members in total. Adding an existing member is harmless and does not create a duplicate.
- An empty board may be closed because all of its zero tasks satisfy the requirement that tasks be complete.

## Setup and test

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The test suite covers user and team operations, validation, membership limits, boards, tasks, closing rules, exports, and persistence across fresh API instances. Runtime data in `db/` and generated exports in `out/` should be excluded from the submission ZIP.
