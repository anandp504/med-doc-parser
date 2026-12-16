"""Regression checks for context isolation and evidence provenance."""
import unittest

from run import chapter_headings, check_route, page_context


class ContextTests(unittest.TestCase):
    def test_scope_and_conflicting_definitions(self):
        focus = {"chapter": "A", "page": 2, "text": "See Section 2 for ABC."}
        following = dict(focus, page=3, text="(if confirmed)\n\nNew decision")
        other = dict(focus, chapter="B", page=3, text="(unrelated qualifier)")
        pages = {(p["chapter"], p["page"]): p for p in (focus, following, other)}
        definitions = [
            {"term": "ABC", "expansion": expansion, "source_page": 1}
            for expansion in ("Alpha Beta Count", "Alpha Beta Class")
        ]
        ctx = page_context(focus, pages, [], definitions)
        self.assertEqual(ctx["neighbors"], [{"page": 3, "text": "(if confirmed)"}])
        self.assertEqual(ctx["glossary"], [])
        following["text"] = "## New decision"
        self.assertEqual(page_context(focus, pages, [], [])["neighbors"], [])
        pages = {("B", 3): other}
        self.assertEqual(page_context(focus, pages, [], [])["neighbors"], [])

    def test_evidence_blocks_reference_kind_and_continuation(self):
        page = {"chapter": "A", "page": 1, "text": "## Eligible\nProceed to Section 2",
                "figures": ["Different finding"], "neighbors": [{"page": 2, "text": "if confirmed"}]}
        headings = chapter_headings([dict(page, page=2, text="## Table 2 - Data\n## Section 2 - Options")])["A"]
        route = {"condition": "Eligible", "condition_quote": "Eligible",
                 "destination": "Section 2", "destination_quote": "Proceed to Section 2",
                 "continuation_quote": "if confirmed"}
        result = check_route(route, page, headings)
        self.assertEqual(result["review_notes"], [])
        self.assertTrue(result["focus_quotes_present"])
        self.assertEqual(result["condition_heading"], "Eligible")
        self.assertEqual(result["target_heading"]["kind"], "section")
        self.assertEqual(result["continuation_evidence"], {"page": 2, "quote": "if confirmed"})

        changed = dict(route, condition_quote="Different finding", continuation_quote="missing")
        flagged = check_route(changed, page, headings + headings)
        self.assertIsNone(flagged["target_heading"])
        self.assertIsNone(flagged["continuation_evidence"])
        self.assertTrue(any("different figures" in note for note in flagged["review_notes"]))

        # A neighbor quote cannot stand in for the focus-page condition.
        flagged = check_route(dict(route, condition_quote="if confirmed"), page, headings)
        self.assertFalse(flagged["focus_quotes_present"])
        self.assertTrue(any("condition_quote missing" in note for note in flagged["review_notes"]))

    def test_partial_combination_in_the_matching_branch(self):
        page = {"text": "## Group A\nAlpha + Beta\n## Group B\nAlpha", "neighbors": []}
        route = {"condition": "Group A", "condition_quote": "Group A",
                 "destination": "Alpha", "destination_quote": "Alpha", "continuation_quote": ""}
        self.assertFalse(check_route(route, page, [])["evidence_complete"])
        self.assertTrue(check_route(dict(route, condition_quote="Group B"), page, [])["evidence_complete"])
        complete = dict(route, destination="Alpha + Beta", destination_quote="Alpha + Beta")
        self.assertTrue(check_route(complete, page, [])["evidence_complete"])

    def test_incomplete_actions_stay_in_review(self):
        for action, complete in [("20 mg/kg daily for 2 weeks", False), ("Scan OR", False),
                                 ("Give agent A 20 mg/kg daily", True)]:
            with self.subTest(action=action):
                page = {"text": f"## Eligible\n{action}", "neighbors": []}
                route = {"condition": "Eligible", "condition_quote": "Eligible",
                         "destination": action, "destination_quote": action, "continuation_quote": ""}
                self.assertEqual(check_route(route, page, [])["evidence_complete"], complete)
