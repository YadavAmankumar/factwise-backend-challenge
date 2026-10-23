import json
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

import project_board
import storage
from project_board import ProjectBoard
from team import Team
from user import User


class ProjectPlannerTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.original_db_dir = storage.DB_DIR
        self.original_base_dir = project_board.BASE_DIR
        storage.DB_DIR = Path(self.temporary_directory.name) / "db"
        storage.DB_DIR.mkdir()
        project_board.BASE_DIR = Path(self.temporary_directory.name)
        self.users = User()
        self.teams = Team()
        self.boards = ProjectBoard()

    def tearDown(self):
        storage.DB_DIR = self.original_db_dir
        project_board.BASE_DIR = self.original_base_dir
        self.temporary_directory.cleanup()

    @staticmethod
    def request(data):
        return json.dumps(data)

    def create_user(self, name="ada", display_name="Ada Lovelace"):
        return json.loads(self.users.create_user(self.request({
            "name": name, "display_name": display_name,
        })))["id"]

    def create_team(self, admin, name="platform"):
        return json.loads(self.teams.create_team(self.request({
            "name": name, "description": "Platform work", "admin": admin,
        })))["id"]

    def create_board(self, team_id, name="release"):
        return json.loads(self.boards.create_board(self.request({
            "name": name, "description": "Release planning", "team_id": team_id,
        })))["id"]

    def test_users_validate_and_persist(self):
        user_id = self.create_user()
        self.assertEqual(json.loads(User().list_users())[0]["name"], "ada")
        description = json.loads(self.users.describe_user(self.request({"id": user_id})))
        self.assertEqual(description["description"], "")
        self.assertIn("T", description["creation_time"])

        self.users.update_user(self.request({
            "id": user_id, "user": {"display_name": "Countess of Computing"},
        }))
        self.assertEqual(
            json.loads(self.users.list_users())[0]["display_name"],
            "Countess of Computing",
        )
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.create_user()
        with self.assertRaisesRegex(ValueError, "at most 64"):
            self.create_user("x" * 65)
        with self.assertRaisesRegex(ValueError, "cannot be updated"):
            self.users.update_user(self.request({
                "id": user_id, "user": {"name": "new-name"},
            }))
        with self.assertRaisesRegex(ValueError, "valid JSON"):
            self.users.create_user("not json")

    def test_teams_manage_members_and_validate_limits(self):
        admin = self.create_user()
        teammate = self.create_user("grace", "Grace Hopper")
        team_id = self.create_team(admin)

        self.teams.add_users_to_team(self.request({"id": team_id, "users": [teammate, teammate]}))
        members = json.loads(self.teams.list_team_users(self.request({"id": team_id})))
        self.assertEqual({member["id"] for member in members}, {admin, teammate})
        self.assertEqual(json.loads(self.users.get_user_teams(self.request({"id": teammate})))[0]["name"], "platform")

        self.teams.update_team(self.request({
            "id": team_id, "team": {"description": "Updated platform work"},
        }))
        self.assertEqual(
            json.loads(self.teams.describe_team(self.request({"id": team_id})))["description"],
            "Updated platform work",
        )
        with self.assertRaisesRegex(ValueError, "Transfer admin"):
            self.teams.remove_users_from_team(self.request({"id": team_id, "users": [admin]}))
        with self.assertRaisesRegex(ValueError, "do not exist"):
            self.teams.add_users_to_team(self.request({"id": team_id, "users": ["unknown"]}))

        overflow = [self.create_user(f"user-{index}", f"User {index}") for index in range(49)]
        with self.assertRaisesRegex(ValueError, "cannot exceed 50"):
            self.teams.add_users_to_team(self.request({"id": team_id, "users": overflow}))

    def test_board_task_lifecycle_export_and_persistence(self):
        admin = self.create_user()
        teammate = self.create_user("grace", "Grace Hopper")
        outsider = self.create_user("linus", "Linus Torvalds")
        team_id = self.create_team(admin)
        self.teams.add_users_to_team(self.request({"id": team_id, "users": [teammate]}))
        board_id = self.create_board(team_id)

        self.assertEqual(json.loads(ProjectBoard().list_boards(self.request({"id": team_id}))), [
            {"id": board_id, "name": "release"},
        ])
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.create_board(team_id)
        with self.assertRaisesRegex(ValueError, "member"):
            self.boards.add_task(self.request({
                "board_id": board_id, "title": "Outsider task", "description": "No", "user_id": outsider,
            }))

        task_id = json.loads(self.boards.add_task(self.request({
            "board_id": board_id, "title": "Ship", "description": "Deploy release", "user_id": teammate,
        })))["id"]
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.boards.add_task(self.request({
                "board_id": board_id, "title": "Ship", "description": "Again", "user_id": teammate,
            }))
        with self.assertRaisesRegex(ValueError, "All tasks"):
            self.boards.close_board(self.request({"id": board_id}))
        with self.assertRaisesRegex(ValueError, "OPEN, IN_PROGRESS, or COMPLETE"):
            self.boards.update_task_status(self.request({"id": task_id, "status": "DONE"}))

        self.boards.update_task_status(self.request({"id": task_id, "status": "IN_PROGRESS"}))
        self.boards.update_task_status(self.request({"id": task_id, "status": "COMPLETE"}))
        export = json.loads(self.boards.export_board(self.request({"id": board_id})))
        export_text = (Path(self.temporary_directory.name) / "out" / export["out_file"]).read_text()
        self.assertIn("[COMPLETE] Ship", export_text)
        self.boards.close_board(self.request({"id": board_id}))
        self.assertEqual(json.loads(self.boards.list_boards(self.request({"id": team_id}))), [])
        with self.assertRaisesRegex(ValueError, "OPEN board"):
            self.boards.add_task(self.request({
                "board_id": board_id, "title": "Late task", "description": "No", "user_id": teammate,
            }))

    def test_board_validation_and_not_found_errors(self):
        admin = self.create_user()
        team_id = self.create_team(admin)
        with self.assertRaisesRegex(ValueError, "Team not found"):
            self.create_board("unknown")
        board_id = self.create_board(team_id)
        with self.assertRaisesRegex(ValueError, "board_id"):
            self.boards.add_task(self.request({
                "title": "Missing parent", "description": "No", "user_id": admin,
            }))
        with self.assertRaisesRegex(ValueError, "at most 64"):
            self.boards.add_task(self.request({
                "board_id": board_id, "title": "x" * 65, "description": "No", "user_id": admin,
            }))
        with self.assertRaisesRegex(ValueError, "Task not found"):
            self.boards.update_task_status(self.request({"id": "unknown", "status": "OPEN"}))
        with self.assertRaisesRegex(ValueError, "Board not found"):
            self.boards.export_board(self.request({"id": "unknown"}))


if __name__ == "__main__":
    unittest.main()
