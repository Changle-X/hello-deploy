"""运行方式：.venv/Scripts/python.exe -m unittest discover -s tests -v。"""

from copy import deepcopy
from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


class StudyPlannerTests(unittest.TestCase):
    """通过页面控件操作任务，验证用户看到的结果。"""

    def setUp(self):
        self.app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
        self.assert_no_exception()

    def assert_no_exception(self):
        self.assertEqual(len(self.app.exception), 0, str(self.app.exception))

    def add_task(self, name, minutes):
        self.app.text_input(key="add_name").set_value(name)
        self.app.number_input(key="add_minutes").set_value(minutes)
        self.app.button(key="add_task").click().run()
        self.assert_no_exception()
        return self.app.session_state["tasks"][-1]["id"]

    def assert_summary(self, total, completed, count_rate, time_rate):
        self.assert_no_exception()
        actual = {metric.label: metric.value for metric in self.app.metric}
        self.assertEqual(
            actual,
            {
                "今日计划总时长": f"{total} 分钟",
                "已完成时长": f"{completed} 分钟",
                "任务数量完成率": f"{count_rate:.1f}%",
                "学习时长完成率": f"{time_rate:.1f}%",
            },
        )
        progress = self.app.get("progress")
        self.assertEqual(len(progress), 2)
        for bar, expected in zip(progress, (count_rate, time_rate)):
            # 原生进度条用整数百分比显示，卡片保留一位小数。
            self.assertLessEqual(abs(bar.proto.value - expected), 1)

    def test_empty_plan_has_zero_statistics(self):
        self.assertEqual(self.app.session_state["tasks"], [])
        self.assertEqual(len(self.app.checkbox), 0)
        self.assert_summary(0, 0, 0, 0)

    def test_add_multiple_tasks_and_trim_name(self):
        first_id = self.add_task("  Python 基础  ", 30)
        second_id = self.add_task("练习页面布局", 90)
        tasks = self.app.session_state["tasks"]
        self.assertEqual(
            [task["name"] for task in tasks], ["Python 基础", "练习页面布局"]
        )
        self.assertNotEqual(first_id, second_id)
        self.assertFalse(any(task["completed"] for task in tasks))
        self.assertEqual(len(self.app.checkbox), 2)
        self.assert_summary(120, 0, 0, 0)

    def test_invalid_add_keeps_input_and_creates_no_task(self):
        self.app.text_input(key="add_name").set_value("   ")
        self.app.number_input(key="add_minutes").set_value(45)
        self.app.button(key="add_task").click().run()
        self.assert_no_exception()
        self.assertEqual(self.app.session_state["tasks"], [])
        self.assertGreater(len(self.app.error), 0)
        self.assertEqual(self.app.text_input(key="add_name").value, "   ")
        self.assertEqual(self.app.number_input(key="add_minutes").value, 45)

    def test_minutes_control_and_boundary_values(self):
        minutes_input = self.app.number_input(key="add_minutes")
        self.assertEqual(
            (minutes_input.min, minutes_input.max, minutes_input.step), (1, 1440, 1)
        )
        self.add_task("一分钟复习", 1)
        self.add_task("最长计划", 1440)
        self.assert_summary(1441, 0, 0, 0)

    def test_out_of_range_minutes_are_rejected_by_server(self):
        # AppTest 可绕过浏览器控件范围，验证服务器仍会拒绝非法提交。
        for minutes in (0, -1, 1441):
            with self.subTest(minutes=minutes):
                self.app.text_input(key="add_name").set_value("非法时长")
                self.app.number_input(key="add_minutes").set_value(minutes)
                self.app.button(key="add_task").click().run()
                self.assert_no_exception()
                self.assertEqual(self.app.session_state["tasks"], [])
                self.assertGreater(len(self.app.error), 0)

    def test_overlong_name_is_rejected_then_valid_name_can_be_added(self):
        self.app.text_input(key="add_name").set_value("学" * 41)
        self.app.button(key="add_task").click().run()
        self.assert_no_exception()
        self.assertEqual(self.app.session_state["tasks"], [])
        self.assertGreater(len(self.app.error), 0)
        self.add_task("学" * 40, 25)
        self.assertEqual(self.app.session_state["tasks"][0]["name"], "学" * 40)
        self.assertEqual(len(self.app.error), 0)

    def test_count_and_time_rates_are_distinct_and_toggle_back(self):
        first_id = self.add_task("阅读", 30)
        self.add_task("编程", 90)
        self.app.checkbox(key=f"done_{first_id}").check().run()
        self.assert_summary(120, 30, 50, 25)
        self.app.checkbox(key=f"done_{first_id}").uncheck().run()
        self.assert_summary(120, 0, 0, 0)

    def test_all_completed_shows_full_progress(self):
        first_id = self.add_task("阅读", 30)
        second_id = self.add_task("编程", 90)
        self.app.checkbox(key=f"done_{first_id}").check().run()
        self.app.checkbox(key=f"done_{second_id}").check().run()
        self.assert_summary(120, 120, 100, 100)

    def test_duplicate_names_keep_independent_state_after_deletion(self):
        first_id = self.add_task("每日复习", 30)
        second_id = self.add_task("每日复习", 90)
        self.app.checkbox(key=f"done_{second_id}").check().run()
        self.assert_summary(120, 90, 50, 75)
        self.app.button(key=f"delete_{first_id}").click().run()
        remaining = self.app.session_state["tasks"]
        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0]["id"], second_id)
        self.assertTrue(self.app.checkbox(key=f"done_{second_id}").value)
        self.assert_summary(90, 90, 100, 100)

    def test_edit_completed_task_recalculates_both_rates(self):
        first_id = self.add_task("阅读", 30)
        self.add_task("编程", 90)
        self.app.checkbox(key=f"done_{first_id}").check().run()
        self.app.button(key=f"edit_{first_id}").click().run()
        self.assert_no_exception()
        self.assertEqual(self.app.text_input(key="edit_name").value, "阅读")
        self.assertEqual(self.app.number_input(key="edit_minutes").value, 30)
        self.app.text_input(key="edit_name").set_value("  阅读与笔记  ")
        self.app.number_input(key="edit_minutes").set_value(60)
        self.app.button(key="save_task").click().run()
        task = self.app.session_state["tasks"][0]
        self.assertEqual(
            (task["id"], task["name"], task["minutes"], task["completed"]),
            (first_id, "阅读与笔记", 60, True),
        )
        self.assert_summary(150, 60, 50, 40)
        self.assertTrue(self.app.checkbox(key=f"done_{first_id}").value)

    def test_cancel_edit_preserves_original_task(self):
        task_id = self.add_task("保留原任务", 30)
        before = deepcopy(self.app.session_state["tasks"])
        self.app.button(key=f"edit_{task_id}").click().run()
        self.app.text_input(key="edit_name").set_value("不应保存")
        self.app.number_input(key="edit_minutes").set_value(100)
        self.app.button(key="cancel_edit").click().run()
        self.assert_no_exception()
        self.assertEqual(self.app.session_state["tasks"], before)
        self.app.button(key=f"edit_{task_id}").click().run()
        self.assertEqual(self.app.text_input(key="edit_name").value, "保留原任务")
        self.assertEqual(self.app.number_input(key="edit_minutes").value, 30)

    def test_invalid_edit_preserves_task_and_can_be_corrected(self):
        task_id = self.add_task("有效任务", 30)
        before = deepcopy(self.app.session_state["tasks"])
        self.app.button(key=f"edit_{task_id}").click().run()
        self.app.text_input(key="edit_name").set_value("  ")
        self.app.number_input(key="edit_minutes").set_value(60)
        self.app.button(key="save_task").click().run()
        self.assert_no_exception()
        self.assertEqual(self.app.session_state["tasks"], before)
        self.assertGreater(len(self.app.error), 0)
        self.assertEqual(self.app.number_input(key="edit_minutes").value, 60)
        self.app.text_input(key="edit_name").set_value("修正后的任务")
        self.app.button(key="save_task").click().run()
        self.assertEqual(self.app.session_state["tasks"][0]["name"], "修正后的任务")
        self.assert_summary(60, 0, 0, 0)

    def test_delete_last_task_returns_to_empty_plan(self):
        task_id = self.add_task("待删除", 25)
        self.app.checkbox(key=f"done_{task_id}").check().run()
        self.app.button(key=f"delete_{task_id}").click().run()
        self.assertEqual(self.app.session_state["tasks"], [])
        self.assertEqual(len(self.app.checkbox), 0)
        self.assert_summary(0, 0, 0, 0)

    def test_deleting_task_while_editing_closes_editor(self):
        task_id = self.add_task("编辑中删除", 30)
        self.app.button(key=f"edit_{task_id}").click().run()
        self.app.button(key=f"delete_{task_id}").click().run()
        self.assert_no_exception()
        self.assertEqual(self.app.session_state["tasks"], [])
        self.assertFalse(any(widget.key == "edit_name" for widget in self.app.text_input))
        self.assert_summary(0, 0, 0, 0)

    def test_rerun_retains_tasks_but_new_session_is_independent(self):
        task_id = self.add_task("当前会话任务", 30)
        self.app.checkbox(key=f"done_{task_id}").check().run()
        before = deepcopy(self.app.session_state["tasks"])
        self.app.run()
        self.assertEqual(self.app.session_state["tasks"], before)
        self.assert_summary(30, 30, 100, 100)
        another_session = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
        self.assertEqual(len(another_session.exception), 0)
        self.assertEqual(another_session.session_state["tasks"], [])
        self.assertEqual(self.app.session_state["tasks"], before)


if __name__ == "__main__":
    unittest.main()
