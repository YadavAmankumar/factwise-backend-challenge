import json
import uuid

from team_base import TeamBase
from storage import read_data, write_data, parse_request, require_text, require_id, now


class Team(TeamBase):
    FILE = "teams.json"

    def create_team(self, request: str) -> str:
        data = parse_request(request)
        name = require_text(data, "name", 64)
        description = require_text(data, "description", 128)
        admin = require_id(data, "admin")

        users = read_data("users.json")
        if admin not in users:
            raise ValueError("Admin user not found")

        teams = read_data(self.FILE)
        if any(t["name"] == name for t in teams.values()):
            raise ValueError("Team name already exists")

        team_id = str(uuid.uuid4())
        teams[team_id] = {
            "id": team_id,
            "name": name,
            "description": description,
            "creation_time": now(),
            "admin": admin,
            "members": [admin],
        }
        write_data(self.FILE, teams)
        return json.dumps({"id": team_id})

    def list_teams(self) -> str:
        teams = read_data(self.FILE)
        return json.dumps([
            {
                "name": t["name"],
                "description": t["description"],
                "creation_time": t["creation_time"],
                "admin": t["admin"],
            }
            for t in teams.values()
        ])

    def describe_team(self, request: str) -> str:
        data = parse_request(request)
        team_id = require_id(data)
        teams = read_data(self.FILE)

        if team_id not in teams:
            raise ValueError("Team not found")

        t = teams[team_id]
        return json.dumps({
            "name": t["name"],
            "description": t["description"],
            "creation_time": t["creation_time"],
            "admin": t["admin"],
        })

    def update_team(self, request: str) -> str:
        data = parse_request(request)
        team_id = require_id(data)
        changes = data.get("team")

        if not isinstance(changes, dict):
            raise ValueError("team must be a JSON object")

        teams = read_data(self.FILE)
        if team_id not in teams:
            raise ValueError("Team not found")

        users = read_data("users.json")
        team = teams[team_id]

        if "name" in changes:
            name = require_text(changes, "name", 64)
            if any(
                other_id != team_id and other["name"] == name
                for other_id, other in teams.items()
            ):
                raise ValueError("Team name already exists")
            team["name"] = name

        if "description" in changes:
            team["description"] = require_text(
                changes, "description", 128
            )

        if "admin" in changes:
            admin = require_id(changes, "admin")
            if admin not in users:
                raise ValueError("Admin user not found")
            team["admin"] = admin
            if admin not in team["members"]:
                if len(team["members"]) >= 50:
                    raise ValueError("Team cannot exceed 50 members")
                team["members"].append(admin)

        write_data(self.FILE, teams)
        return json.dumps({"success": True})

    def add_users_to_team(self, request: str):
        data = parse_request(request)
        team_id = require_id(data)
        new_users = data.get("users")

        if not isinstance(new_users, list):
            raise ValueError("users must be a list")

        if not all(isinstance(uid, str) and uid.strip() for uid in new_users):
            raise ValueError("Every user ID must be a non-empty string")

        teams = read_data(self.FILE)
        users = read_data("users.json")

        if team_id not in teams:
            raise ValueError("Team not found")

        if any(uid not in users for uid in new_users):
            raise ValueError("One or more users do not exist")

        team = teams[team_id]
        combined = list(dict.fromkeys(team["members"] + new_users))

        if len(combined) > 50:
            raise ValueError("Team cannot exceed 50 members")

        team["members"] = combined
        write_data(self.FILE, teams)
        return json.dumps({"success": True})

    def remove_users_from_team(self, request: str):
        data = parse_request(request)
        team_id = require_id(data)
        remove_users = data.get("users")

        if not isinstance(remove_users, list):
            raise ValueError("users must be a list")

        if not all(isinstance(uid, str) and uid.strip() for uid in remove_users):
            raise ValueError("Every user ID must be a non-empty string")

        teams = read_data(self.FILE)
        if team_id not in teams:
            raise ValueError("Team not found")

        team = teams[team_id]

        if team["admin"] in remove_users:
            raise ValueError("Transfer admin role before removing the admin")

        team["members"] = [
            uid for uid in team["members"] if uid not in remove_users
        ]
        write_data(self.FILE, teams)
        return json.dumps({"success": True})

    def list_team_users(self, request: str):
        data = parse_request(request)
        team_id = require_id(data)
        teams = read_data(self.FILE)
        users = read_data("users.json")

        if team_id not in teams:
            raise ValueError("Team not found")

        result = []
        for uid in teams[team_id]["members"]:
            if uid in users:
                user = users[uid]
                result.append({
                    "id": uid,
                    "name": user["name"],
                    "display_name": user["display_name"],
                })

        return json.dumps(result)
