import json
import uuid

from project_board_base import ProjectBoardBase
from storage import BASE_DIR, now, parse_request, read_data, require_id, require_text, write_data


class ProjectBoard(ProjectBoardBase):
    """Local-file implementation of project boards and their tasks."""

    FILE = "boards.json"
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    TASK_STATUSES = {"OPEN", "IN_PROGRESS", "COMPLETE"}

    def create_board(self, request: str) -> str:
        data = parse_request(request)
        name = require_text(data, "name", 64)
        description = require_text(data, "description", 128)
        team_id = require_id(data, "team_id")

        teams = read_data("teams.json")
        if team_id not in teams:
            raise ValueError("Team not found")

        boards = read_data(self.FILE)
        if any(board["team_id"] == team_id and board["name"] == name for board in boards.values()):
            raise ValueError("Board name already exists for this team")

        board_id = str(uuid.uuid4())
        boards[board_id] = {
            "id": board_id,
            "name": name,
            "description": description,
            "team_id": team_id,
            "creation_time": now(),
            "status": self.OPEN,
            "end_time": None,
            "tasks": {},
        }
        write_data(self.FILE, boards)
        return json.dumps({"id": board_id})

    def close_board(self, request: str) -> str:
        data = parse_request(request)
        board_id = require_id(data)
        boards = read_data(self.FILE)
        board = self._get_board(boards, board_id)

        if board["status"] == self.CLOSED:
            raise ValueError("Board is already closed")
        if any(task["status"] != "COMPLETE" for task in board["tasks"].values()):
            raise ValueError("All tasks must be COMPLETE before closing the board")

        board["status"] = self.CLOSED
        board["end_time"] = now()
        write_data(self.FILE, boards)
        return json.dumps({"success": True})

    def add_task(self, request: str) -> str:
        data = parse_request(request)
        # The base request example accidentally omits this essential parent ID.
        board_id = require_id(data, "board_id")
        title = require_text(data, "title", 64)
        description = require_text(data, "description", 128)
        user_id = require_id(data, "user_id")

        boards = read_data(self.FILE)
        board = self._get_board(boards, board_id)
        if board["status"] != self.OPEN:
            raise ValueError("Tasks can only be added to an OPEN board")

        users = read_data("users.json")
        if user_id not in users:
            raise ValueError("Assigned user not found")
        teams = read_data("teams.json")
        team = teams.get(board["team_id"])
        if team is None:
            raise ValueError("Board team not found")
        if user_id not in team["members"]:
            raise ValueError("Assigned user must be a member of the board team")
        if any(task["title"] == title for task in board["tasks"].values()):
            raise ValueError("Task title already exists for this board")

        task_id = str(uuid.uuid4())
        board["tasks"][task_id] = {
            "id": task_id,
            "title": title,
            "description": description,
            "user_id": user_id,
            "creation_time": now(),
            "status": self.OPEN,
        }
        write_data(self.FILE, boards)
        return json.dumps({"id": task_id})

    def update_task_status(self, request: str) -> str:
        data = parse_request(request)
        task_id = require_id(data)
        status = require_text(data, "status", max_length=20)
        if status not in self.TASK_STATUSES:
            raise ValueError("status must be OPEN, IN_PROGRESS, or COMPLETE")

        boards = read_data(self.FILE)
        for board in boards.values():
            task = board["tasks"].get(task_id)
            if task is not None:
                task["status"] = status
                write_data(self.FILE, boards)
                return json.dumps({"success": True})
        raise ValueError("Task not found")

    def list_boards(self, request: str) -> str:
        data = parse_request(request)
        team_id = require_id(data)
        teams = read_data("teams.json")
        if team_id not in teams:
            raise ValueError("Team not found")

        boards = read_data(self.FILE)
        return json.dumps([
            {"id": board["id"], "name": board["name"]}
            for board in boards.values()
            if board["team_id"] == team_id and board["status"] == self.OPEN
        ])

    def export_board(self, request: str) -> str:
        data = parse_request(request)
        board_id = require_id(data)
        boards = read_data(self.FILE)
        board = self._get_board(boards, board_id)

        output_dir = BASE_DIR / "out"
        output_dir.mkdir(exist_ok=True)
        filename = f"board_{board_id}.txt"
        lines = [
            f"BOARD: {board['name']}",
            f"Team ID: {board['team_id']}",
            f"Status: {board['status']}",
            f"Created: {board['creation_time']}",
            f"Description: {board['description']}",
            "",
            "TASKS",
            "=" * 60,
        ]
        if board["tasks"]:
            for task in board["tasks"].values():
                lines.extend([
                    f"[{task['status']}] {task['title']}",
                    f"  Assigned user: {task['user_id']}",
                    f"  Description: {task['description']}",
                    f"  Created: {task['creation_time']}",
                    "",
                ])
        else:
            lines.append("No tasks have been added.")

        (output_dir / filename).write_text("\n".join(lines) + "\n", encoding="utf-8")
        return json.dumps({"out_file": filename})

    @staticmethod
    def _get_board(boards, board_id):
        if board_id not in boards:
            raise ValueError("Board not found")
        return boards[board_id]
