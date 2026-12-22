"""Run with python3 evals/test_resolve.py from the skill directory."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "resolve.py"


def model(name, *values):
    return {"id": name, "efforts": values}


LUNA = model("gpt-6-luna", "high")
SOL = model("gpt-6.2-sol", "medium")
ASTRA = model("gpt-6.3-astra", "high", "xhigh")
TERRA = model("gpt-6.1-terra", "medium")
CLAUDE = {
    "runtime": "claude",
    "profiles": {
        "execution": dict(model("a", "high"), preferred="high"),
        "deliberation": dict(model("b", "high", "xhigh"), preferred="xhigh"),
    },
}


class Routing(unittest.TestCase):
    def route(self, models, invalid=False, **options):
        request = dict(runtime="codex", tier="execution", risk="bounded", models=models)
        request.update(options)
        run = subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps(request),
                             text=True, capture_output=True)
        if invalid:
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual(run.stdout, "")
            return
        self.assertEqual(run.returncode, 0, run.stderr)
        result = json.loads(run.stdout)
        if "model" in result:
            self.assertIn(result["model"], [m["id"] for m in models])
        return result

    def test_phase_and_effort(self):
        inventory = [ASTRA, SOL, LUNA, TERRA]
        for tier, expected, effort in [
            ("recon", LUNA, "high"), ("execution", SOL, "medium"),
            ("deliberation", ASTRA, "high"), ("escalation", ASTRA, "xhigh"),
        ]:
            self.assertEqual(self.route(inventory, tier=tier), {
                "tier": tier, "status": "candidate", "model": expected["id"], "effort": effort})
        self.assertEqual(self.route(inventory, visual=True)["model"], TERRA["id"])

    def test_refresh_and_numeric_version_order(self):
        newer = model("gpt-6.10-sol", "low")
        self.assertEqual(self.route([newer, SOL])["model"], newer["id"])
        self.assertNotIn("effort", self.route([newer]))
        self.assertEqual(self.route([SOL])["model"], SOL["id"])
        self.assertEqual(self.route([ASTRA], tier="recon")["model"], ASTRA["id"])

    def test_unavailable_or_unknown(self):
        for models in ([], [LUNA], [model("unknown")], [model("gpt-6.2-sol-preview")]):
            self.assertEqual(self.route(models), {"tier": "execution", "status": "unresolved"})

    def test_floor_survives_visual_preference_and_missing_models(self):
        for options, models in [({}, [SOL, TERRA]), (CLAUDE, [model("a")])]:
            result = self.route(models, tier="recon", risk="consequential", visual=True, **options)
            self.assertEqual(result, {"status": "unresolved", "tier": "deliberation"})
        result = self.route([SOL, ASTRA], risk="consequential")
        self.assertEqual(result["model"], ASTRA["id"])

    def test_profile_is_not_runtime_access(self):
        self.assertEqual(self.route([model("alias")], **CLAUDE)["status"], "unresolved")
        result = self.route([model("b", "xhigh")], **CLAUDE)
        self.assertEqual(result["model"], "b")
        self.assertEqual(result["effort"], "xhigh")

    def test_effort_requires_both_sources(self):
        self.assertNotIn("effort", self.route([model("a", "low")], **CLAUDE))
        self.assertNotIn("effort", self.route([model("a", "high")], runtime="claude",
                          profiles={"execution": {"id": "a", "preferred": "high"}}))
        self.assertEqual(self.route([model("a", "high")], **CLAUDE)["effort"], "high")

    def test_invalid_evidence(self):
        self.route([SOL, SOL], invalid=True)
        self.route([SOL], visual="false", invalid=True)
        self.route([model("a")], runtime="claude", profiles={"typo": model("a")}, invalid=True)
        self.route([SOL], risk="unknown", invalid=True)
        self.route([{"id": "a", "efforts": "high"}], invalid=True)
        self.route([model("a")], runtime="claude", invalid=True,
                   profiles={"recon": model("a"), "execution": model("a")})


if __name__ == "__main__":
    unittest.main()
