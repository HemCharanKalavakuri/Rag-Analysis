import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from analysis import read_table, retrieve, local_answer, generate

class Demo(unittest.TestCase):
    def setUp(self):
        self.df = read_table("sample.csv", "sample.csv")

    def test_formats(self):
        self.assertTrue(self.df.equals(read_table("sample.xlsx","sample.xlsx")))
        self.assertEqual(self.df.isna().sum().sum(), 1)

    def test_search(self):
        hits = retrieve(self.df,"Hyderabad laptop")
        self.assertEqual(hits.index[0], 2)
        self.assertLessEqual(len(hits), 5)
        self.assertTrue(retrieve(self.df,"Neptune").empty)

    def test_calculation(self):
        self.assertIn("219,600", local_answer(self.df, "total Sales", self.df))
        self.assertFalse(local_answer(self.df,"total Sales Pune",self.df).startswith("Whole"))

    @patch.dict("os.environ", GEMINI_API_KEY="test")
    @patch("analysis.requests.post")
    def test_mock_gemini(self, post):
        post.return_value.json.return_value = {"candidates":[{"content":{"parts":[{"text":"Record 2"}]}}]}
        self.assertEqual(generate("Laptop", self.df.head(1)), "Record 2")

    def launch(self):
        return AppTest.from_file("app.py", default_timeout=60).run()

    def click(self, app, name):
        next(b for b in app.button if b.label == name).click().run()
        self.assertFalse(app.exception)

    def test_clean(self):
        from workflow import clean, profile, answer
        import pandas as pd
        original = pd.DataFrame({"a":[" 2","2","bad","4"]})
        df, report = clean(original, True, ["a"], "Fill numeric gaps with median", True)
        self.assertEqual(df.a.tolist(), [2,4])
        self.assertEqual(original.a[0]," 2")
        self.assertIn("1 invalid", report[1])
        self.assertEqual(profile(self.df).loc["Channel","Missing"],1)
        self.assertIn("58,200", answer(self.df,"What is the total Sales in Hyderabad?")[0])

    def test_uploads(self):
        from pathlib import Path
        for name in ["sample.csv","sample.xlsx"]:
            app = self.launch()
            app.file_uploader[0].upload(name,Path(name).read_bytes()).run()
            self.click(app,"Open dataset")
            self.assertEqual(app.metric[0].value,"10")
            self.assertEqual(app.metric[2].value,"1")

    def test_app(self):
        app = self.launch()
        self.click(app,"Use sample data")
        app.selectbox[0].select("Remove incomplete rows").run()
        self.click(app,"Apply clean copy")
        self.assertEqual(app.metric[0].value,"9")
        self.assertTrue(app.get("download_button"))
        self.click(app,"Continue to AI Chat")
        for question in ["Hyderabad laptop","What is the total Sales?"]:
            app.chat_input[0].set_value(question).run()
            self.assertFalse(app.exception)
        self.assertIn("219,000",app.text[-1].value if "219,000" in app.text[-1].value else str(app.session_state["history"][-1][1]))
        self.assertEqual(len(app.expander),2)
        self.click(app,"Explore Charts")
        for chart in ["Line","Scatter","Bar"]:
            app.selectbox[0].select(chart).run()
            self.assertFalse(app.exception)
            self.assertTrue(app.get("plotly_chart"))
        self.click(app,"Inspect Data")
        self.assertEqual(app.metric[0].value,"9")
        self.click(app,"AI Chat")
        self.assertEqual(len(app.chat_message),5)
        self.click(app,"EDA & Cleaning")
        self.click(app,"Restore original")
        self.assertEqual(app.metric[0].value,"10")
        self.assertFalse(app.session_state["history"])
