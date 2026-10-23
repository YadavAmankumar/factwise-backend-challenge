import json
import uuid

from user_base import UserBase
from storage import read_data, write_data, parse_request, require_text, require_id


class User(UserBase):
    FILE = "users.json"

    def create_user(self, request: str) -> str:
        data = parse_request(request)
        name = require_text(data, "name", 64)
        display_name = require_text(data, "display_name", 64)

        users = read_data(self.FILE)

        if any(user["name"] == name for user in users.values()):
            raise ValueError("Username already exists")

        user_id = str(uuid.uuid4())
        users[user_id] = {
            "id": user_id,
            "name": name,
            "display_name": display_name,
            "description": "",
            "creation_time": __import__("storage").now(),
        }
        write_data(self.FILE, users)

        return json.dumps({"id": user_id})

    def list_users(self) -> str:
        users = read_data(self.FILE)
        result = [
            {
                "name": user["name"],
                "display_name": user["display_name"],
                "creation_time": user["creation_time"],
            }
            for user in users.values()
        ]
        return json.dumps(result)

    def describe_user(self, request: str) -> str:
        data = parse_request(request)
        user_id = require_id(data)

        users = read_data(self.FILE)
        if user_id not in users:
            raise ValueError("User not found")

        user = users[user_id]
        return json.dumps({
            "name": user["name"],
            "description": user["description"],
            "creation_time": user["creation_time"],
        })

    def update_user(self, request: str) -> str:
        data = parse_request(request)
        user_id = require_id(data)
        changes = data.get("user")

        if not isinstance(changes, dict):
            raise ValueError("user must be a JSON object")

        users = read_data(self.FILE)
        if user_id not in users:
            raise ValueError("User not found")

        user = users[user_id]

        if "name" in changes and changes["name"] != user["name"]:
            raise ValueError("Username cannot be updated")

        if "display_name" in changes:
            user["display_name"] = require_text(
                changes, "display_name", 128
            )

        write_data(self.FILE, users)
        return json.dumps({"success": True})

    def get_user_teams(self, request: str) -> str:
        data = parse_request(request)
        user_id = require_id(data)

        users = read_data(self.FILE)
        if user_id not in users:
            raise ValueError("User not found")

        teams = read_data("teams.json")
        result = []

        for team in teams.values():
            if user_id in team.get("members", []):
                result.append({
                    "name": team["name"],
                    "description": team["description"],
                    "creation_time": team["creation_time"],
                })

        return json.dumps(result)
