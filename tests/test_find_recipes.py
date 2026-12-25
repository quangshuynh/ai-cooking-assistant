import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


class RecipeQueryTests(unittest.TestCase):
    def setUp(self):
        ingredient = types.ModuleType("backend.ingredient_db_efficient")
        recipe = types.ModuleType("backend.recipe_vector_DB")
        ingredient.IngredientDBEfficient = Mock()
        recipe.RecipeDB = Mock()
        backend = types.ModuleType("backend")
        backend.__path__ = []
        location = Path(__file__).resolve().parents[1] / "flask-server" / "flask_app.py"
        spec = importlib.util.spec_from_file_location("recipe_query_app", location)
        self.module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"backend": backend,
                        "backend.ingredient_db_efficient": ingredient,
                        "backend.recipe_vector_DB": recipe}):
            spec.loader.exec_module(self.module)
        self.search = self.module.recipe_db.search_similar_recipes_by_ingredients
        self.search.return_value = []
        self.client = self.module.app.test_client()

    def test_rejected_inputs_never_reach_the_search_helper(self):
        for body in ({}, {"query": ""}, {"query": "  \t"}, {"query": 7},
                     {"query": True}, {"query": None}, {"query": []},
                     ["query"], "query", 42, None):
            with self.subTest(body=body):
                import json
                response = self.client.post("/find_recipes", data=json.dumps(body),
                                            content_type="application/json")
                self.assertEqual(response.status_code, 400)
                self.assertIsInstance(response.get_json()["error"], str)
                self.search.assert_not_called()

    def test_malformed_json_has_a_json_400_response(self):
        response = self.client.post("/find_recipes", data="{", content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.get_json())
        self.search.assert_not_called()

    def test_valid_query_is_trimmed_and_empty_results_are_preserved(self):
        response = self.client.post("/find_recipes", json={"query": "  rice and beans  "})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"recipes": []})
        self.search.assert_called_once_with("rice and beans", limit=3)
