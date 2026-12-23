from unittest import TestCase
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from pathlib import Path

class Dashboard(TestCase):
    @patch("analysis.requests.post", side_effect=AssertionError("offline"))
    def test_dashboard(self,post):
        a=AppTest.from_file("app.py",default_timeout=60).run()
        def click(label):
            next(b for b in a.button if b.label==label).click().run()
            self.assertFalse(a.exception)
        def upload(name):
            a.file_uploader[0].upload(name,Path("sources",name).read_bytes()).run()
            click("Open dataset")
        upload("employee_attendance.xlsx")
        click("AI Chat")
        click("Summarize this dataset")
        a.chat_input[0].set_value("Describe STU0001").run()
        self.assertIn("Switch file",a.session_state["history"][-1][1])
        click("Switch file")
        upload("student_performance.xlsx")
        self.assertFalse(a.session_state["history"])
        click("Explore Charts")
        self.assertEqual(a.selectbox[1].value,"Department")
        self.assertTrue(a.get("plotly_chart"))
        click("Inspect Data")
        a.text_input[0].input("STU0001").run()
        self.assertEqual(len(a.dataframe[0].value),1)
        self.assertTrue(a.get("download_button"))
        click("Reset")
        self.assertTrue(a.file_uploader)
        post.assert_not_called()

