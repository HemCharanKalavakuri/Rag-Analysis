from pathlib import Path
import unittest
from analysis import read_table
from workflow import answer
from streamlit.testing.v1 import AppTest

class Conversation(unittest.TestCase):
    def table(self,name):
        path=Path("sources")/(name+".xlsx")
        return read_table(path,path.name)

    def test_staff(self):
        d=self.table("employee_attendance")
        for q,value in [
            ("How many unique employees are in this file?",100),
            ("What are the total working days?",d["Working Days"].sum()),
            ("total working days",d["Working Days"].sum()),
            ("How many employees work in Finance?",(d.Department=="Finance").sum()),
            ("How many employees have attendance above 90%?",(d["Attendance Rate"]>90).sum()),
            ("What is the maximum number of absent days?",d["Absent Days"].max())]:
            text,source,mode=answer(d,q)
            self.assertIn(f"{value:,}",text,(q,text))
            self.assertFalse(source.empty)
            print(q,text)
        self.assertIn("Finance:",answer(d,"Average attendance by department")[0])
        self.assertIn("Finance:",answer(d,"How many employees per department?")[0])
        self.assertIn("couldn't",answer(d,"What is the average employee salary?")[0])
        self.assertIn("100 rows",answer(d,"Summarize this dataset")[0])
        self.assertIn("3",answer(d.iloc[:3],"How many unique employees are in this file?")[0])

    def test_other_files(self):
        retail=self.table("retail_sales")
        student=self.table("student_performance")
        self.assertIn("100",answer(student,"How many distinct students are there?")[0])
        self.assertIn("70.03",answer(student,"What is the average mathematics score?")[0])
        self.assertIn("100",answer(retail,"How many transactions are in this dataset?")[0])
        self.assertIn("666,437",answer(retail,"What are the total sales in South?")[0])
        self.assertIn("South:",answer(retail,"Show total sales by region")[0])
        for direction in ["top","bottom"]:
            values=student.sort_values("Total",ascending=direction=="bottom").Total.head(3)
            text=answer(student,f"Show {direction} 3 students by total marks")[0]
            for n in values:
                self.assertIn(str(n),text)

    def test_live_entry(self):
        app=AppTest.from_file("app.py",default_timeout=90).run()
        name="employee_attendance.xlsx"
        app.file_uploader[0].upload(name,(Path("sources")/name).read_bytes()).run()
        for label in ["Open dataset","AI Chat"]:
            next(b for b in app.button if b.label==label).click().run()
        for q,want in [("How many unique employees are in this file?","100"),("What are the total working days?","6,193")]:
            app.chat_input[0].set_value(q).run()
            self.assertFalse(app.exception)
            self.assertIn(want,app.session_state["history"][-1][1])
        self.assertEqual(len(app.expander),2)

