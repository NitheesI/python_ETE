from pathlib import Path
import sqlite3

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st


DATA_FILE = Path(__file__).resolve().with_name("StudentPerformanceFactors.csv")
DB_FILE = Path(__file__).resolve().with_name("student_performance.db")

st.set_page_config(page_title="Student Performance Analysis", layout="wide")
st.title("Student Performance Analytical and Management System")



df = pd.read_csv(DATA_FILE)

missing_before = df.isna().sum()
cl_df = df.copy().bfill()
missing_after = cl_df.isna().sum()

cl_df["Study_Efficiency"] = cl_df["Exam_Score"] / cl_df["Hours_Studied"]
cl_df["Performance_Category"] = np.select(
    [
        cl_df["Exam_Score"] >= 80,
        (cl_df["Exam_Score"] >= 60) & (cl_df["Exam_Score"] <= 79),
        cl_df["Exam_Score"] < 60,
    ],
    ["excellent", "good", "needs improvement"],
    default="needs improvement",
)


def initialize_database():
    connection = sqlite3.connect(DB_FILE)
    table_exists = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='students'"
    ).fetchone()
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS students (
            student_id INTEGER PRIMARY KEY AUTOINCREMENT,
            gender TEXT NOT NULL,
            hours_studied INTEGER NOT NULL,
            exam_score REAL NOT NULL
        )
        """
    )
    if table_exists is None:
        connection.executemany(
            "INSERT INTO students (gender, hours_studied, exam_score) VALUES (?, ?, ?)",
            cl_df[["Gender", "Hours_Studied", "Exam_Score"]].itertuples(
                index=False, name=None
            ),
        )
    connection.commit()
    connection.close()


def read_students():
    connection = sqlite3.connect(DB_FILE)
    students = pd.read_sql_query(
        "SELECT * FROM students ORDER BY student_id", connection
    )
    connection.close()
    return students


initialize_database()

exam_scores = cl_df["Exam_Score"]
hours_studied = cl_df["Hours_Studied"]

st.header("Exam score summary")
metric_columns = st.columns(4)
metric_columns[0].metric("Students", f"{len(cl_df):,}")
metric_columns[1].metric("Average exam score", f"{np.mean(exam_scores):.2f}")
metric_columns[2].metric("Median exam score", f"{np.median(exam_scores):.2f}")
metric_columns[3].metric("Score standard deviation", f"{np.std(exam_scores):.2f}")

hours_columns = st.columns(3)
hours_columns[0].metric("Minimum hours studied", f"{np.min(hours_studied):.0f}")
hours_columns[1].metric("Maximum hours studied", f"{np.max(hours_studied):.0f}")
hours_columns[2].metric("Students scoring above 80", f"{(exam_scores > 80).sum():,}")

st.subheader("Dataset overview")
overview = pd.DataFrame(
    {
        "Data type": df.dtypes.astype(str),
        "Non-null values": df.notna().sum(),
        "Missing values": missing_before,
        "Missing after backward fill": missing_after,
    }
)
st.dataframe(overview, width="stretch")

st.subheader("First 10 records")
st.dataframe(df.head(10), width="stretch")

st.subheader("Derived columns")
st.dataframe(
    cl_df[
        [
            "Exam_Score",
            "Hours_Studied",
            "Study_Efficiency",
            "Performance_Category",
        ]
    ].head(10),
    width="stretch",
)

st.subheader("Descriptive statistics")
st.dataframe(cl_df.describe(), width="stretch")

st.header("Visualizations")
chart_columns = st.columns(2)

with chart_columns[0]:
    average_scores_by_gender = cl_df.groupby("Gender")["Exam_Score"].mean()
    fig, ax = plt.subplots(figsize=(7, 4))
    average_scores_by_gender.plot(kind="bar", color="steelblue", ax=ax)
    ax.set_title("Average Exam Score by Gender")
    ax.set_xlabel("Gender")
    ax.set_ylabel("Average Exam Score")
    ax.tick_params(axis="x", rotation=0)
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)

with chart_columns[1]:
    category_order = ["excellent", "good", "needs improvement"]
    category_counts = cl_df["Performance_Category"].value_counts().reindex(
        category_order, fill_value=0
    )
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.pie(
        category_counts.values,
        labels=category_counts.index,
        autopct="%1.1f%%",
        startangle=90,
    )
    ax.set_title("Distribution of Students by Performance Category")
    ax.axis("equal")
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)

chart_columns = st.columns(2)

with chart_columns[0]:
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(
        exam_scores,
        bins=10,
        color="steelblue",
        edgecolor="black",
    )
    ax.set_title("Distribution of Exam Scores")
    ax.set_xlabel("Exam Score")
    ax.set_ylabel("Number of Students")
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)

with chart_columns[1]:
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.scatter(hours_studied, exam_scores, alpha=0.5)
    ax.set_title("Relationship Between Hours Studied and Exam Score")
    ax.set_xlabel("Hours Studied")
    ax.set_ylabel("Exam Score")
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)

st.subheader("Complete dataset with derived columns")
st.dataframe(cl_df, width="stretch", height=500)

st.header("Student database")
st.caption("Database changes are saved separately and do not modify the source CSV.")
students = read_students()
st.dataframe(students, width="stretch", height=300)

with st.form("search_student"):
    st.subheader("Search by student ID")
    search_id = st.number_input("Student ID", min_value=1, step=1)
    search_student = st.form_submit_button("Search")

if search_student:
    connection = sqlite3.connect(DB_FILE)
    result = pd.read_sql_query(
        "SELECT * FROM students WHERE student_id = ?",
        connection,
        params=(search_id,),
    )
    connection.close()
    if result.empty:
        st.warning(f"No student found with ID {search_id}.")
    else:
        st.dataframe(result, width="stretch")

gender_options = sorted(df["Gender"].dropna().unique())
with st.form("add_student"):
    st.subheader("Add a student")
    new_gender = st.selectbox("Gender", gender_options)
    new_hours = st.number_input("Hours studied", min_value=0, step=1)
    new_score = st.number_input("Exam score", min_value=0.0, step=1.0)
    add_student = st.form_submit_button("Add student")

if add_student:
    connection = sqlite3.connect(DB_FILE)
    connection.execute(
        "INSERT INTO students (gender, hours_studied, exam_score) VALUES (?, ?, ?)",
        (new_gender, new_hours, new_score),
    )
    connection.commit()
    connection.close()
    st.rerun()

if not students.empty:
    student_id = int(
        st.selectbox("Student ID to update or delete", students["student_id"])
    )
    student = students.loc[students["student_id"] == student_id].iloc[0]

    with st.form("update_student"):
        updated_gender = st.selectbox(
            "Gender",
            gender_options,
            index=gender_options.index(student["gender"]),
        )
        updated_hours = st.number_input(
            "Hours studied",
            min_value=0,
            value=int(student["hours_studied"]),
            step=1,
        )
        updated_score = st.number_input(
            "Exam score",
            min_value=0.0,
            value=float(student["exam_score"]),
            step=1.0,
        )
        update_student = st.form_submit_button("Update student")

    if update_student:
        connection = sqlite3.connect(DB_FILE)
        connection.execute(
            """
            UPDATE students
            SET gender = ?, hours_studied = ?, exam_score = ?
            WHERE student_id = ?
            """,
            (updated_gender, updated_hours, updated_score, student_id),
        )
        connection.commit()
        connection.close()
        st.rerun()

    if st.button("Delete selected student"):
        connection = sqlite3.connect(DB_FILE)
        connection.execute(
            "DELETE FROM students WHERE student_id = ?", (student_id,)
        )
        connection.commit()
        connection.close()
        st.rerun()
