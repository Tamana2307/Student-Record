import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

# -------------------- App setup --------------------
st.set_page_config(
    page_title="Student Academic Record Management",
    page_icon="🎓",
    layout="wide",
)

DB_PATH = Path(__file__).with_name("students.db")


# -------------------- Database helpers --------------------
def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tb_1 (
                student_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                roll_no TEXT NOT NULL UNIQUE,
                branch TEXT NOT NULL,
                semester INTEGER NOT NULL,
                email TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tb_2 (
                marks_id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                subject TEXT NOT NULL,
                marks REAL NOT NULL,
                total_marks REAL NOT NULL,
                FOREIGN KEY (student_id) REFERENCES tb_1(student_id)
                    ON DELETE CASCADE,
                UNIQUE(student_id, subject)
            )
        """)


def load_students():
    with get_connection() as conn:
        return pd.read_sql_query(
            "SELECT student_id, name, roll_no, branch, semester, email FROM tb_1 ORDER BY student_id DESC",
            conn,
        )


def load_marks():
    query = """
        SELECT m.marks_id, s.student_id, s.name, s.roll_no,
               m.subject, m.marks, m.total_marks
        FROM tb_2 AS m
        JOIN tb_1 AS s ON s.student_id = m.student_id
        ORDER BY m.marks_id DESC
    """
    with get_connection() as conn:
        return pd.read_sql_query(query, conn)


initialize_database()


# -------------------- Sidebar --------------------
st.sidebar.title(" Student Manager")
st.sidebar.caption("Academic Record Management")
page = st.sidebar.radio(
    "Navigation",
    [
        "Add Student",
        "Add Marks",
        "View Records",
        "Update Student",
        "Delete Student",
    ],
)
st.sidebar.divider()
st.sidebar.info("Add student details first, then add their subject-wise marks.")


# -------------------- Add Student --------------------
if page == "Add Student":
    st.title("Add New Student")
    st.write("Enter student details below.")

    with st.form("add_student_form", clear_on_submit=True):
        name = st.text_input("Student Name *")
        roll_no = st.text_input("Roll Number *")
        branch = st.selectbox(
            "Branch *",
            ["CSE", "CSE-AIML", "IT", "ECE", "EEE", "ME", "Civil", "Other"],
        )
        semester = st.selectbox("Semester *", list(range(1, 9)))
        email = st.text_input("Email (optional)")
        submitted = st.form_submit_button("Save Student", type="primary")

    if submitted:
        if not name.strip() or not roll_no.strip():
            st.error("Student name and roll number are required.")
        elif email.strip() and ("@" not in email or "." not in email):
            st.error("Please enter a valid email address.")
        else:
            try:
                with get_connection() as conn:
                    conn.execute(
                        """INSERT INTO tb_1 (name, roll_no, branch, semester, email)
                           VALUES (?, ?, ?, ?, ?)""",
                        (name.strip(), roll_no.strip(), branch, semester, email.strip()),
                    )
                st.success("Student added successfully!")
            except sqlite3.IntegrityError:
                st.error("This roll number already exists. Please use a unique roll number.")


# -------------------- Add Marks --------------------
elif page == "Add Marks":
    st.title("Add Student Marks")
    students = load_students()

    if students.empty:
        st.warning("Please add a student first.")
    else:
        student_options = {
            f'{row["roll_no"]} — {row["name"]} (ID: {row["student_id"]})': int(row["student_id"])
            for _, row in students.iterrows()
        }
        with st.form("add_marks_form", clear_on_submit=True):
            selected_student = st.selectbox("Select Student", list(student_options.keys()))
            subject = st.text_input("Subject Name *")
            col1, col2 = st.columns(2)
            marks_value = col1.number_input("Obtained Marks", min_value=0.0, value=0.0, step=1.0)
            total_value = col2.number_input("Total Marks", min_value=1.0, value=100.0, step=1.0)
            submitted = st.form_submit_button("Save Marks", type="primary")

        if submitted:
            if not subject.strip():
                st.error("Subject name is required.")
            elif marks_value > total_value:
                st.error("Obtained marks cannot be greater than total marks.")
            else:
                try:
                    with get_connection() as conn:
                        conn.execute(
                            """INSERT INTO tb_2 (student_id, subject, marks, total_marks)
                               VALUES (?, ?, ?, ?)""",
                            (student_options[selected_student], subject.strip(), marks_value, total_value),
                        )
                    st.success("Marks saved successfully!")
                except sqlite3.IntegrityError:
                    st.error("Marks for this subject are already entered for this student.")


# -------------------- View Records --------------------
elif page == "View Records":
    st.title("Student Records")
    students = load_students()
    marks = load_marks()

    search = st.text_input("Search by student name or roll number")
    if not students.empty and search.strip():
        filtered = students[
            students["name"].str.contains(search, case=False, na=False)
            | students["roll_no"].str.contains(search, case=False, na=False)
        ]
    else:
        filtered = students

    st.subheader("Student Information — tb_1")
    if filtered.empty:
        st.info("No matching student records found.")
    else:
        st.dataframe(filtered, use_container_width=True, hide_index=True)

    st.subheader("Student Marks — tb_2")
    if marks.empty:
        st.info("No marks records found.")
    elif search.strip():
        filtered_marks = marks[
            marks["name"].str.contains(search, case=False, na=False)
            | marks["roll_no"].str.contains(search, case=False, na=False)
        ]
        st.dataframe(filtered_marks, use_container_width=True, hide_index=True)
    else:
        st.dataframe(marks, use_container_width=True, hide_index=True)


# -------------------- Update Student --------------------
elif page == "Update Student":
    st.title("✏️ Update Student Details")
    students = load_students()

    if students.empty:
        st.info("There are no students to update.")
    else:
        student_options = {
            f'{row["roll_no"]} — {row["name"]}': int(row["student_id"])
            for _, row in students.iterrows()
        }
        selected_label = st.selectbox("Choose student", list(student_options.keys()))
        student_id = student_options[selected_label]
        current = students.loc[students["student_id"] == student_id].iloc[0]

        with st.form("update_student_form"):
            new_name = st.text_input("Student Name", value=str(current["name"]))
            new_roll = st.text_input("Roll Number", value=str(current["roll_no"]))
            branches = ["CSE", "CSE-AIML", "IT", "ECE", "EEE", "ME", "Civil", "Other"]
            current_branch = str(current["branch"])
            branch_index = branches.index(current_branch) if current_branch in branches else 0
            new_branch = st.selectbox("Branch", branches, index=branch_index)
            new_semester = st.selectbox(
                "Semester", list(range(1, 9)), index=int(current["semester"]) - 1
            )
            new_email = st.text_input(
                "Email (optional)", value="" if pd.isna(current["email"]) else str(current["email"])
            )
            submitted = st.form_submit_button("Update Student", type="primary")

        if submitted:
            if not new_name.strip() or not new_roll.strip():
                st.error("Student name and roll number cannot be empty.")
            else:
                try:
                    with get_connection() as conn:
                        conn.execute(
                            """UPDATE tb_1
                               SET name=?, roll_no=?, branch=?, semester=?, email=?
                               WHERE student_id=?""",
                            (
                                new_name.strip(), new_roll.strip(), new_branch,
                                new_semester, new_email.strip(), student_id,
                            ),
                        )
                    st.success("Student details updated successfully!")
                except sqlite3.IntegrityError:
                    st.error("That roll number is already assigned to another student.")


# -------------------- Delete Student --------------------
elif page == "Delete Student":
    st.title("🗑️ Delete Student Record")
    students = load_students()

    if students.empty:
        st.info("There are no student records to delete.")
    else:
        student_options = {
            f'{row["roll_no"]} — {row["name"]}': int(row["student_id"])
            for _, row in students.iterrows()
        }
        selected_label = st.selectbox("Select student to delete", list(student_options.keys()))
        student_id = student_options[selected_label]
        st.warning("Deleting a student will also delete their marks records.")
        confirm = st.checkbox("I understand and want to delete this student.")
        if st.button("Delete Student", type="primary", disabled=not confirm):
            with get_connection() as conn:
                conn.execute("DELETE FROM tb_1 WHERE student_id = ?", (student_id,))
            st.success("Student and associated marks deleted successfully!")
            st.rerun()
