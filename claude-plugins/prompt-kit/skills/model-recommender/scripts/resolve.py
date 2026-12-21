"""Rank a single live selection surface. Optional local observation at the CLI boundary."""
import json
import re
import sys

TIERS = ("recon", "execution", "deliberation", "escalation")
# Ordered by suitability for this phase. Never fall back below the requested tier.
CODEX = {
    "recon": [("luna", "high"), ("sol", "low"), ("astra", "low")],
    "execution": [("sol", "medium"), ("astra", "medium")],
    "deliberation": [("astra", "high")],
    "escalation": [("astra", "xhigh")],
}


def efforts(row):
    values = row.get("efforts", [])
    if not isinstance(values, list) or not all(isinstance(v, str) and v for v in values):
        raise ValueError("expected effort names")
    return values


def codex(models, tier, visual):
    choices = CODEX[tier]
    if visual and tier in ("recon", "execution"):
        choices = [("terra", "medium")] + choices
    for family, preferred in choices:
        versions = {}
        for name in models:
            match = re.fullmatch(r"gpt-(\d+(?:\.\d+)?)-" + family, name)
            if match:
                versions[tuple(map(int, match[1].split(".")))] = name
        if versions:
            name = versions[max(versions)]
            return name, preferred if preferred in efforts(models[name]) else None
    return None, None


def claude(models, tier, profiles):
    for candidate in TIERS[TIERS.index(tier):]:
        profile = profiles.get(candidate)
        if profile is None:
            continue
        name = profile["id"]
        if name in models:
            preferred = profile.get("preferred")
            supported = set(efforts(profile)).intersection(efforts(models[name]))
            return name, preferred if preferred in supported else None
    return None, None


def resolve(request):
    tier = request["tier"]
    if tier not in TIERS or request["risk"] not in ("bounded", "consequential"):
        raise ValueError("unknown tier or risk")
    if request["risk"] == "consequential" and tier in ("recon", "execution"):
        tier = "deliberation"

    if not isinstance(request["models"], list) or not isinstance(request.get("visual", False), bool):
        raise ValueError("expected an inventory list and optional visual flag")
    models = {}
    for row in request["models"]:
        name = row["id"]
        if not isinstance(name, str) or not name.strip() or name in models:
            raise ValueError("missing or ambiguous model identity")
        efforts(row)
        models[name] = row

    if request["runtime"] == "codex":
        name, effort = codex(models, tier, request.get("visual") is True)
    elif request["runtime"] == "claude":
        profiles = request["profiles"]
        for key, profile in profiles.items():
            if key not in TIERS or not isinstance(profile["id"], str) or not profile["id"].strip():
                raise ValueError("unknown profile tier or identity")
            efforts(profile)
        ids = [p["id"] for p in profiles.values()]
        if len(ids) != len(set(ids)):
            raise ValueError("ambiguous profile binding")
        name, effort = claude(models, tier, profiles)
    else:
        raise ValueError("unknown runtime")

    result = {"tier": tier, "status": "candidate" if name else "unresolved"}
    if name:
        result["model"] = name
    if effort:
        result["effort"] = effort
    return result


if __name__ == "__main__":
    try:
        request = json.load(sys.stdin)
        result = resolve(request)
    except (ValueError, TypeError, KeyError, AttributeError):
        sys.exit("Invalid routing input. Verify the runtime inventory and bindings.")
    if "skill" in request:
        try:
            from observe import recommend
            recommend(request, result)
        except Exception:
            # Observation must never change the routing decision.
            pass
    print(json.dumps(result))
