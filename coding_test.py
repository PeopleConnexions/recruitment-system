"""
People Connexions - Coding + Aptitude Test
Features:
- 3 random coding questions per candidate (from larger pool → different questions every time)
- 10 aptitude MCQs (Logical + Quantitative + Verbal + Programming)
- Strict paste detection → instant disqualification
- Run Code support for Python, Java and C++ through OnlineCompiler.io
- Admin panel with Excel export
"""

import streamlit as st
import streamlit.components.v1 as components
from supabase import create_client, Client
import pandas as pd
from datetime import datetime, timezone, timedelta
import uuid
import random
import json
import io
import re
import time
import requests

# ────────────────────────────────────────────────
# CONFIG
# ────────────────────────────────────────────────
st.set_page_config(
    page_title="People Connexions Coding Test",
    page_icon="💻",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Secrets
DB_URL = st.secrets.get("DB_URL", "")
ADMIN_PASSWORD = st.secrets.get("ADMIN_PASSWORD", "admin123")
BRAND_LOGO_URL = st.secrets.get("BRAND_LOGO_URL", "")

# OnlineCompiler.io API key. Keep it in Streamlit Secrets; never put it in GitHub.
ONLINECOMPILER_API_URL = "https://api.onlinecompiler.io/api/run-code-sync/"
ONLINECOMPILER_API_KEY = st.secrets.get("ONLINECOMPILER_API_KEY", "")

# Test settings
TEST_DURATION_MINUTES = 60          # total time for whole test
CODING_MARKS_PER_Q = 10
APTITUDE_MARKS_PER_Q = 1
PASTE_THRESHOLD = 40                # characters jump = treated as paste

# ────────────────────────────────────────────────
# SUPABASE
# ────────────────────────────────────────────────
@st.cache_resource
def get_supabase() -> Client:
    if not DB_URL:
        st.error("DB_URL secret is missing. Please set it in Streamlit secrets.")
        st.stop()
    return create_client(DB_URL, st.secrets.get("SUPABASE_KEY", DB_URL.split("@")[0].split("://")[-1] if "://" in DB_URL else ""))

# Note: For Supabase Python client we normally need both URL and KEY.
# Many people store the full connection string. Adjust if needed.
# Better practice: store SUPABASE_URL and SUPABASE_KEY separately.

def init_supabase():
    url = st.secrets.get("SUPABASE_URL", "")
    key = st.secrets.get("SUPABASE_KEY", "")
    if url and key:
        return create_client(url, key)
    # Fallback: try DB_URL if it looks like a connection string
    st.warning("Please set SUPABASE_URL and SUPABASE_KEY in secrets for best results.")
    return None

def render_brand_header():
    """Show the People Connexions brand; configure BRAND_LOGO_URL in Streamlit secrets for the logo image."""
    if BRAND_LOGO_URL:
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:14px;margin:0 0 1rem 0;">
              <img src="{BRAND_LOGO_URL}" alt="People Connexions"
                   style="height:58px;max-width:230px;object-fit:contain;">
              <span style="font-size:1.15rem;font-weight:600;color:#174f91;">
                Assessment Portal
              </span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """
            <div style="display:flex;align-items:center;gap:12px;margin:0 0 1rem 0;">
              <span style="font-size:1.35rem;font-weight:800;line-height:1.1;color:#174f91;">
                PEOPLE<br>CONNEXIONS
              </span>
              <span style="border-left:1px solid #d6dce5;padding-left:12px;color:#5b6472;">
                Assessment Portal
              </span>
            </div>
            """,
            unsafe_allow_html=True,
        )


def make_confirmation_id() -> str:
    """Create a short, human-readable confirmation reference."""
    year = datetime.now(timezone.utc).year
    return f"PC-{uuid.uuid4().hex[:8].upper()}-{year}"


# ────────────────────────────────────────────────
# QUESTION BANKS
# ────────────────────────────────────────────────

APTITUDE_QUESTIONS = [
    {
        "id": "apt_01",
        "topic": "Quantitative",
        "question": "A shopkeeper buys an article for ₹750 and sells it at 20% profit. What is the selling price?",
        "options": ["₹850", "₹900", "₹950", "₹800"],
        "answer": "₹900"
    },
    {
        "id": "apt_02",
        "topic": "Logical",
        "question": "If CAT is coded as 3120, how is DOG coded using the same logic?",
        "options": ["4157", "4147", "4156", "4047"],
        "answer": "4157"
    },
    {
        "id": "apt_03",
        "topic": "Verbal",
        "question": "Choose the word most nearly opposite in meaning to 'Ephemeral'.",
        "options": ["Temporary", "Fleeting", "Permanent", "Momentary"],
        "answer": "Permanent"
    },
    {
        "id": "apt_04",
        "topic": "Quantitative",
        "question": "The average of 5 numbers is 27. If one number is excluded, the average becomes 25. What is the excluded number?",
        "options": ["35", "30", "32", "37"],
        "answer": "35"
    },
    {
        "id": "apt_05",
        "topic": "Logical",
        "question": "Find the next number in the series: 2, 6, 12, 20, 30, ?",
        "options": ["40", "42", "36", "45"],
        "answer": "42"
    },
    {
        "id": "apt_06",
        "topic": "Programming",
        "question": "What is the time complexity of binary search in a sorted array?",
        "options": ["O(n)", "O(log n)", "O(n log n)", "O(1)"],
        "answer": "O(log n)"
    },
    {
        "id": "apt_07",
        "topic": "Quantitative",
        "question": "A train 150 m long passes a pole in 15 seconds. What is the speed of the train in km/h?",
        "options": ["36 km/h", "45 km/h", "54 km/h", "60 km/h"],
        "answer": "36 km/h"
    },
    {
        "id": "apt_08",
        "topic": "Logical",
        "question": "In a certain code, 'APPLE' is written as 'ELPPA'. How is 'ORANGE' written in that code?",
        "options": ["EGNARO", "EGNRAO", "ENGROA", "EGARNO"],
        "answer": "EGNARO"
    },
    {
        "id": "apt_09",
        "topic": "Verbal",
        "question": "Choose the correctly spelt word:",
        "options": ["Accomodate", "Acommodate", "Accommodate", "Acomodate"],
        "answer": "Accommodate"
    },
    {
        "id": "apt_10",
        "topic": "Programming",
        "question": "Which data structure uses LIFO (Last In First Out) principle?",
        "options": ["Queue", "Stack", "Array", "Linked List"],
        "answer": "Stack"
    },
    # Extra questions so we can randomize if needed later
    {
        "id": "apt_11",
        "topic": "Quantitative",
        "question": "If 15% of a number is 45, what is 30% of that number?",
        "options": ["90", "80", "75", "100"],
        "answer": "90"
    },
    {
        "id": "apt_12",
        "topic": "Logical",
        "question": "All roses are flowers. Some flowers fade quickly. Which conclusion follows?",
        "options": [
            "All roses fade quickly",
            "Some roses fade quickly",
            "No definite conclusion",
            "All flowers are roses"
        ],
        "answer": "No definite conclusion"
    },
]

# Coding question pools (different for each language)
CODING_POOL = {
    "Python": [
        {
            "id": "py_01",
            "title": "Reverse a String",
            "description": "Write a function that takes a string and returns its reverse.\n\nExample:\nInput: 'hello'\nOutput: 'olleh'",
            "starter": "def reverse_string(s: str) -> str:\n    # Your code here\n    pass"
        },
        {
            "id": "py_02",
            "title": "Find Maximum in List",
            "description": "Write a function that returns the maximum number from a list of integers.\n\nExample:\nInput: [3, 1, 4, 1, 5]\nOutput: 5",
            "starter": "def find_max(nums: list) -> int:\n    # Your code here\n    pass"
        },
        {
            "id": "py_03",
            "title": "Check Palindrome",
            "description": "Write a function that checks whether a given string is a palindrome (reads the same forward and backward). Ignore case.\n\nExample:\nInput: 'Racecar'\nOutput: True",
            "starter": "def is_palindrome(s: str) -> bool:\n    # Your code here\n    pass"
        },
        {
            "id": "py_04",
            "title": "Count Vowels",
            "description": "Write a function that counts the number of vowels (a, e, i, o, u) in a string (case-insensitive).\n\nExample:\nInput: 'Hello World'\nOutput: 3",
            "starter": "def count_vowels(s: str) -> int:\n    # Your code here\n    pass"
        },
        {
            "id": "py_05",
            "title": "Fibonacci Number",
            "description": "Write a function that returns the nth Fibonacci number (0-indexed). F(0)=0, F(1)=1.\n\nExample:\nInput: 6\nOutput: 8",
            "starter": "def fibonacci(n: int) -> int:\n    # Your code here\n    pass"
        },
        {
            "id": "py_06",
            "title": "Remove Duplicates from List",
            "description": "Write a function that removes duplicate elements from a list while preserving order.\n\nExample:\nInput: [1, 2, 2, 3, 1, 4]\nOutput: [1, 2, 3, 4]",
            "starter": "def remove_duplicates(lst: list) -> list:\n    # Your code here\n    pass"
        },
        {
            "id": "py_07",
            "title": "Sum of Digits",
            "description": "Write a function that returns the sum of digits of a positive integer.\n\nExample:\nInput: 1234\nOutput: 10",
            "starter": "def sum_of_digits(n: int) -> int:\n    # Your code here\n    pass"
        },
        {
            "id": "py_08",
            "title": "Two Sum",
            "description": "Given a list of integers and a target, return the indices of the two numbers that add up to the target. Assume exactly one solution.\n\nExample:\nInput: nums = [2, 7, 11, 15], target = 9\nOutput: [0, 1]",
            "starter": "def two_sum(nums: list, target: int) -> list:\n    # Your code here\n    pass"
        },
    ],
    "Java": [
        {
            "id": "java_01",
            "title": "Reverse a String",
            "description": "Write a method that takes a String and returns its reverse.\n\nExample:\nInput: \"hello\"\nOutput: \"olleh\"",
            "starter": "public class Solution {\n    public static String reverseString(String s) {\n        // Your code here\n        return \"\";\n    }\n}"
        },
        {
            "id": "java_02",
            "title": "Find Maximum in Array",
            "description": "Write a method that returns the maximum number from an array of integers.\n\nExample:\nInput: {3, 1, 4, 1, 5}\nOutput: 5",
            "starter": "public class Solution {\n    public static int findMax(int[] nums) {\n        // Your code here\n        return 0;\n    }\n}"
        },
        {
            "id": "java_03",
            "title": "Check Palindrome",
            "description": "Write a method that checks whether a given string is a palindrome (ignore case).\n\nExample:\nInput: \"Racecar\"\nOutput: true",
            "starter": "public class Solution {\n    public static boolean isPalindrome(String s) {\n        // Your code here\n        return false;\n    }\n}"
        },
        {
            "id": "java_04",
            "title": "Count Vowels",
            "description": "Write a method that counts the number of vowels in a string (case-insensitive).\n\nExample:\nInput: \"Hello World\"\nOutput: 3",
            "starter": "public class Solution {\n    public static int countVowels(String s) {\n        // Your code here\n        return 0;\n    }\n}"
        },
        {
            "id": "java_05",
            "title": "Fibonacci Number",
            "description": "Write a method that returns the nth Fibonacci number (0-indexed).\n\nExample:\nInput: 6\nOutput: 8",
            "starter": "public class Solution {\n    public static int fibonacci(int n) {\n        // Your code here\n        return 0;\n    }\n}"
        },
        {
            "id": "java_06",
            "title": "Sum of Digits",
            "description": "Write a method that returns the sum of digits of a positive integer.\n\nExample:\nInput: 1234\nOutput: 10",
            "starter": "public class Solution {\n    public static int sumOfDigits(int n) {\n        // Your code here\n        return 0;\n    }\n}"
        },
        {
            "id": "java_07",
            "title": "Factorial",
            "description": "Write a method that calculates the factorial of a non-negative integer.\n\nExample:\nInput: 5\nOutput: 120",
            "starter": "public class Solution {\n    public static long factorial(int n) {\n        // Your code here\n        return 1;\n    }\n}"
        },
        {
            "id": "java_08",
            "title": "Two Sum",
            "description": "Given an array of integers and a target, return the indices of the two numbers that add up to the target.\n\nExample:\nInput: nums = {2, 7, 11, 15}, target = 9\nOutput: {0, 1}",
            "starter": "public class Solution {\n    public static int[] twoSum(int[] nums, int target) {\n        // Your code here\n        return new int[]{};\n    }\n}"
        },
    ],
    "C++": [
        {
            "id": "cpp_01",
            "title": "Reverse a String",
            "description": "Write a function that takes a string and returns its reverse.\n\nExample:\nInput: \"hello\"\nOutput: \"olleh\"",
            "starter": "#include <string>\nusing namespace std;\n\nstring reverseString(string s) {\n    // Your code here\n    return \"\";\n}"
        },
        {
            "id": "cpp_02",
            "title": "Find Maximum in Array",
            "description": "Write a function that returns the maximum number from an array of integers.\n\nExample:\nInput: {3, 1, 4, 1, 5}, n=5\nOutput: 5",
            "starter": "int findMax(int nums[], int n) {\n    // Your code here\n    return 0;\n}"
        },
        {
            "id": "cpp_03",
            "title": "Check Palindrome",
            "description": "Write a function that checks whether a given string is a palindrome (ignore case).\n\nExample:\nInput: \"Racecar\"\nOutput: true",
            "starter": "#include <string>\nusing namespace std;\n\nbool isPalindrome(string s) {\n    // Your code here\n    return false;\n}"
        },
        {
            "id": "cpp_04",
            "title": "Count Vowels",
            "description": "Write a function that counts the number of vowels in a string (case-insensitive).\n\nExample:\nInput: \"Hello World\"\nOutput: 3",
            "starter": "#include <string>\nusing namespace std;\n\nint countVowels(string s) {\n    // Your code here\n    return 0;\n}"
        },
        {
            "id": "cpp_05",
            "title": "Fibonacci Number",
            "description": "Write a function that returns the nth Fibonacci number (0-indexed).\n\nExample:\nInput: 6\nOutput: 8",
            "starter": "int fibonacci(int n) {\n    // Your code here\n    return 0;\n}"
        },
        {
            "id": "cpp_06",
            "title": "Sum of Digits",
            "description": "Write a function that returns the sum of digits of a positive integer.\n\nExample:\nInput: 1234\nOutput: 10",
            "starter": "int sumOfDigits(int n) {\n    // Your code here\n    return 0;\n}"
        },
        {
            "id": "cpp_07",
            "title": "Factorial",
            "description": "Write a function that calculates the factorial of a non-negative integer.\n\nExample:\nInput: 5\nOutput: 120",
            "starter": "long long factorial(int n) {\n    // Your code here\n    return 1;\n}"
        },
        {
            "id": "cpp_08",
            "title": "Two Sum",
            "description": "Given an array of integers and a target, return the indices of the two numbers that add up to the target.\n\nExample:\nInput: nums = {2, 7, 11, 15}, target = 9\nOutput: {0, 1}",
            "starter": "#include <vector>\nusing namespace std;\n\nvector<int> twoSum(vector<int>& nums, int target) {\n    // Your code here\n    return {};\n}"
        },
    ]
}

# ────────────────────────────────────────────────
# HELPER FUNCTIONS
# ────────────────────────────────────────────────

def get_random_coding_questions(language: str, count: int = 3):
    pool = CODING_POOL.get(language, [])
    if len(pool) < count:
        return pool
    return random.sample(pool, count)

def get_aptitude_set(count: int = 10):
    return random.sample(APTITUDE_QUESTIONS, min(count, len(APTITUDE_QUESTIONS)))

def calculate_aptitude_score(answers: dict, questions: list) -> int:
    score = 0
    for q in questions:
        user_ans = answers.get(q["id"], "")
        if user_ans == q["answer"]:
            score += APTITUDE_MARKS_PER_Q
    return score

def is_large_paste(old_text: str, new_text: str) -> bool:
    """Strict paste detection: large sudden increase in length."""
    if not old_text:
        old_text = ""
    if not new_text:
        return False
    delta = len(new_text) - len(old_text)
    return delta >= PASTE_THRESHOLD

def disqualify_candidate(supabase, candidate_id: str, reason: str):
    supabase.table("test_candidates").update({
        "status": "disqualified",
        "disqualify_reason": reason,
        "end_time": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat()
    }).eq("id", candidate_id).execute()

def save_answers(supabase, candidate_id: str, aptitude_qs: list, aptitude_answers: dict,
                 coding_qs: list, coding_answers: dict):
    # Clear previous answers for this candidate (in case of re-submit)
    supabase.table("test_answers").delete().eq("candidate_id", candidate_id).execute()

    rows = []
    # Aptitude
    for q in aptitude_qs:
        user_ans = aptitude_answers.get(q["id"], "")
        is_correct = user_ans == q["answer"]
        rows.append({
            "candidate_id": candidate_id,
            "question_type": "aptitude",
            "question_id": q["id"],
            "question_text": q["question"],
            "answer_text": user_ans,
            "is_correct": is_correct,
            "marks": APTITUDE_MARKS_PER_Q if is_correct else 0
        })
    # Coding
    for q in coding_qs:
        code = coding_answers.get(q["id"], "")
        rows.append({
            "candidate_id": candidate_id,
            "question_type": "coding",
            "question_id": q["id"],
            "question_text": q["title"] + "\n" + q["description"],
            "answer_text": code,
            "is_correct": None,          # manual review
            "marks": 0                   # will be updated by admin later if needed
        })
    if rows:
        supabase.table("test_answers").insert(rows).execute()

def prepare_code_for_run(source_code: str, language: str, question_id: str) -> str:
    """Add a small example call for function-style Python questions so Run Code prints a result."""
    if language != "Python" or "__name__" in source_code or re.search(r"^\s*print\s*\(", source_code, re.MULTILINE):
        return source_code

    examples = {
        "py_01": "\n\nprint(reverse_string('hello'))\n",
        "py_02": "\n\nprint(find_max([3, 1, 4, 1, 5]))\n",
        "py_03": "\n\nprint(is_palindrome('Racecar'))\n",
        "py_04": "\n\nprint(count_vowels('Hello World'))\n",
        "py_05": "\n\nprint(fibonacci(6))\n",
        "py_06": "\n\nprint(remove_duplicates([1, 2, 2, 3, 1, 4]))\n",
        "py_07": "\n\nprint(sum_of_digits(1234))\n",
        "py_08": "\n\nprint(two_sum([2, 7, 11, 15], 9))\n",
    }
    return source_code.rstrip() + examples.get(question_id, "")


def run_candidate_code(source_code: str, language: str, stdin_text: str = "") -> dict:
    """Run candidate code in OnlineCompiler.io's isolated execution environment."""
    compiler_ids = {
        "Python": "python-3.14",
        "Java": "openjdk-25",
        "C++": "g++-15",
    }
    if language not in compiler_ids:
        raise ValueError("Unsupported programming language.")
    if not ONLINECOMPILER_API_KEY:
        raise RuntimeError(
            "Code runner is not configured. Add ONLINECOMPILER_API_KEY to Streamlit Secrets."
        )

    payload = {
        "compiler": compiler_ids[language],
        "code": source_code,
        "input": stdin_text,
        "time_limit": 10,
    }
    headers = {
        "Authorization": ONLINECOMPILER_API_KEY,
        "Content-Type": "application/json",
    }
    response = requests.post(
        ONLINECOMPILER_API_URL,
        json=payload,
        headers=headers,
        timeout=45,
    )

    if response.status_code in (401, 403):
        raise RuntimeError(
            "OnlineCompiler rejected the API key. Check ONLINECOMPILER_API_KEY in Streamlit Secrets."
        )
    if response.status_code == 429:
        raise RuntimeError(
            "OnlineCompiler rate or monthly limit reached. Please wait or check your OnlineCompiler dashboard."
        )
    if response.status_code >= 500:
        raise RuntimeError(
            f"OnlineCompiler is temporarily unavailable (HTTP {response.status_code}). Please try again."
        )

    response.raise_for_status()
    result = response.json()

    return {
        "status": result.get("status", "Completed"),
        "stdout": result.get("output", "") or "",
        "stderr": result.get("error", "") or "",
        "compile_output": "",
        "message": (
            f"Program exited with code {result.get('exit_code')}."
            if result.get("exit_code") not in (None, 0)
            else ""
        ),
        "time": result.get("time"),
        "memory": result.get("memory"),
        "exit_code": result.get("exit_code"),
    }


def create_excel_report(candidates_df: pd.DataFrame) -> bytes:
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        candidates_df.to_excel(writer, sheet_name="Candidates", index=False)
        # You can add more sheets later (answers etc.)
    return output.getvalue()

# ────────────────────────────────────────────────
# SESSION STATE INIT
# ────────────────────────────────────────────────
def init_session():
    defaults = {
        "page": "register",
        "candidate_id": None,
        "candidate_name": "",
        "language": "",
        "aptitude_questions": [],
        "coding_questions": [],
        "aptitude_answers": {},
        "coding_answers": {},
        "start_time": None,
        "disqualified": False,
        "disqualify_reason": "",
        "code_history": {},          # for paste detection
        "run_results": {},           # keep compiler output visible after Streamlit reruns
        "submitted": False,
        "confirmation_id": None,
        "admin_logged_in": False,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

# ────────────────────────────────────────────────
# PAGES
# ────────────────────────────────────────────────

def page_register(supabase):
    render_brand_header()
    st.title("💻 People Connexions Coding Test")
    st.markdown("### Welcome! Please register to begin the test.")
    st.info(f"⏱ Total duration: **{TEST_DURATION_MINUTES} minutes** | 10 Aptitude + 3 Coding questions")

    with st.form("register_form"):
        name = st.text_input("Full Name *")
        email = st.text_input("Email *")
        phone = st.text_input("Phone Number")
        language = st.selectbox("Preferred Programming Language *", ["Python", "Java", "C++"])
        agree = st.checkbox("I understand that pasting code is strictly prohibited and will lead to immediate disqualification.")
        submitted = st.form_submit_button("Start Test", type="primary")

        if submitted:
            if not name.strip() or not email.strip():
                st.error("Name and Email are required.")
                return
            if not agree:
                st.error("You must accept the anti-cheating rule to proceed.")
                return
            if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
                st.error("Please enter a valid email address.")
                return

            # Check if already registered
            existing = supabase.table("test_candidates").select("id, status").eq("email", email.strip().lower()).execute()
            if existing.data:
                st.error("This email is already registered. Contact admin if you need a reset.")
                return

            # Select random questions
            coding_qs = get_random_coding_questions(language, 3)
            aptitude_qs = get_aptitude_set(10)
            question_ids = {
                "aptitude": [q["id"] for q in aptitude_qs],
                "coding": [q["id"] for q in coding_qs]
            }

            # Insert candidate
            data = {
                "full_name": name.strip(),
                "email": email.strip().lower(),
                "phone": phone.strip() if phone else None,
                "language": language,
                "status": "in_progress",
                "question_ids": question_ids,
                "start_time": datetime.now(timezone.utc).isoformat()
            }
            result = supabase.table("test_candidates").insert(data).execute()
            if result.data:
                cand = result.data[0]
                st.session_state.candidate_id = cand["id"]
                st.session_state.candidate_name = name.strip()
                st.session_state.language = language
                st.session_state.aptitude_questions = aptitude_qs
                st.session_state.coding_questions = coding_qs
                st.session_state.start_time = datetime.now(timezone.utc)
                st.session_state.page = "test"
                st.session_state.code_history = {q["id"]: q["starter"] for q in coding_qs}
                st.rerun()
            else:
                st.error("Registration failed. Please try again.")

def page_test(supabase):
    render_brand_header()
    if st.session_state.disqualified:
        st.error("🚫 You have been disqualified.")
        st.warning(f"Reason: {st.session_state.disqualify_reason}")
        st.stop()

    # Timer
    if st.session_state.start_time:
        elapsed = datetime.now(timezone.utc) - st.session_state.start_time
        remaining = timedelta(minutes=TEST_DURATION_MINUTES) - elapsed
        if remaining.total_seconds() <= 0:
            # Auto submit / expire
            supabase.table("test_candidates").update({
                "status": "expired",
                "end_time": datetime.now(timezone.utc).isoformat()
            }).eq("id", st.session_state.candidate_id).execute()
            st.error("Time is up! Your test has been auto-submitted.")
            st.session_state.page = "thanks"
            st.rerun()
        mins, secs = divmod(int(remaining.total_seconds()), 60)
        st.markdown(f"### ⏱ Time Remaining: **{mins:02d}:{secs:02d}**")

    st.title(f"Hello, {st.session_state.candidate_name}!")
    st.caption(f"Language: {st.session_state.language} | Candidate ID: {st.session_state.candidate_id[:8]}...")

    # Progress
    tab1, tab2 = st.tabs(["📝 Aptitude (10 Questions)", "💻 Coding (3 Questions)"])

    # ─── APTITUDE TAB ───
    with tab1:
        st.subheader("Aptitude Section")
        st.info("Choose the correct option for each question. 1 mark each.")

        for i, q in enumerate(st.session_state.aptitude_questions, 1):
            st.markdown(f"**Q{i}. [{q['topic']}] {q['question']}**")
            key = f"apt_{q['id']}"
            selected = st.radio(
                "Select answer:",
                options=q["options"],
                key=key,
                index=None,
                label_visibility="collapsed"
            )
            if selected:
                st.session_state.aptitude_answers[q["id"]] = selected
            st.divider()

    # ─── CODING TAB ───
    with tab2:
        st.subheader("Coding Section")
        st.warning("⚠️ **Strict Rule**: Pasting code is prohibited. Large pastes will instantly disqualify you.")

        for i, q in enumerate(st.session_state.coding_questions, 1):
            st.markdown(f"### Question {i}: {q['title']}")
            st.markdown(q["description"])

            key = f"code_{q['id']}"
            current_code = st.text_area(
                f"Write your {st.session_state.language} code here:",
                value=st.session_state.coding_answers.get(q["id"], q["starter"]),
                height=220,
                key=key
            )

            # Paste detection
            old = st.session_state.code_history.get(q["id"], q["starter"])
            if is_large_paste(old, current_code):
                reason = f"Large code paste detected on question: {q['title']}"
                disqualify_candidate(supabase, st.session_state.candidate_id, reason)
                st.session_state.disqualified = True
                st.session_state.disqualify_reason = reason
                st.error("🚫 Disqualified due to code pasting!")
                st.rerun()

            # Update history & answers
            st.session_state.code_history[q["id"]] = current_code
            st.session_state.coding_answers[q["id"]] = current_code

            st.caption("Run Code automatically tests Python function-style questions with the example shown above. For Java/C++, or your own complete program, include the required main/entry point and use the input box if needed.")
            stdin_text = st.text_area(
                "Custom input (stdin) — optional",
                key=f"stdin_{q['id']}",
                height=80,
                placeholder="Enter input for your program here..."
            )
            if st.button("▶ Run Code", key=f"run_{q['id']}", type="secondary"):
                if not current_code.strip():
                    st.session_state.run_results[q["id"]] = {
                        "error": "Write some code before running it."
                    }
                else:
                    with st.spinner("Compiling and running your code securely..."):
                        try:
                            code_to_execute = prepare_code_for_run(
                                current_code, st.session_state.language, q["id"]
                            )
                            st.session_state.run_results[q["id"]] = run_candidate_code(
                                code_to_execute, st.session_state.language, stdin_text
                            )
                        except requests.RequestException as exc:
                            st.session_state.run_results[q["id"]] = {
                                "error": f"Code runner connection failed: {exc}"
                            }
                        except Exception as exc:
                            st.session_state.run_results[q["id"]] = {"error": str(exc)}

            # Render the most recent result on every rerun so it does not disappear.
            run_result = st.session_state.run_results.get(q["id"])
            if run_result:
                st.markdown("**Execution result**")
                if run_result.get("error"):
                    st.error(run_result["error"])
                else:
                    if run_result.get("stdout"):
                        st.code(run_result["stdout"], language=None)
                    if run_result.get("compile_output"):
                        st.error("Compilation output")
                        st.code(run_result["compile_output"], language=None)
                    if run_result.get("stderr"):
                        st.error("Program error (compile or runtime)")
                        st.code(run_result["stderr"], language=None)
                    if run_result.get("message"):
                        st.warning(run_result["message"])
                    st.caption(
                        f"Status: {run_result.get('status', '—')} · "
                        f"Time: {run_result.get('time') or '—'} s · "
                        f"Memory: {run_result.get('memory') or '—'} KB · "
                        f"Exit code: {run_result.get('exit_code') if run_result.get('exit_code') is not None else '—'}"
                    )
                    if not any((run_result.get("stdout"), run_result.get("stderr"),
                                run_result.get("compile_output"), run_result.get("message"))):
                        st.info("Execution finished with no output.")

            st.divider()

    # Submit button
    st.markdown("---")
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if st.button("✅ Submit Test", type="primary", use_container_width=True):
            # Final paste check
            for q in st.session_state.coding_questions:
                code = st.session_state.coding_answers.get(q["id"], "")
                old = st.session_state.code_history.get(q["id"], q["starter"])
                if is_large_paste(old, code):
                    reason = f"Large code paste detected on question: {q['title']}"
                    disqualify_candidate(supabase, st.session_state.candidate_id, reason)
                    st.session_state.disqualified = True
                    st.session_state.disqualify_reason = reason
                    st.rerun()

            # Calculate aptitude score
            apt_score = calculate_aptitude_score(
                st.session_state.aptitude_answers,
                st.session_state.aptitude_questions
            )

            # Save answers and mark the candidate submitted. Show database errors clearly.
            try:
                save_answers(
                    supabase,
                    st.session_state.candidate_id,
                    st.session_state.aptitude_questions,
                    st.session_state.aptitude_answers,
                    st.session_state.coding_questions,
                    st.session_state.coding_answers
                )

                # Generate and persist a confirmation reference (no receipt/PDF is created).
                confirmation_id = make_confirmation_id()
                submitted_at = datetime.now(timezone.utc).isoformat()
                supabase.table("test_candidates").update({
                    "status": "submitted",
                    "confirmation_id": confirmation_id,
                    "end_time": submitted_at,
                    "aptitude_score": apt_score,
                    "coding_score": 0,          # manual marking later
                    "total_score": apt_score,
                    "updated_at": submitted_at
                }).eq("id", st.session_state.candidate_id).execute()

                st.session_state.confirmation_id = confirmation_id
                st.session_state.submitted = True
                st.session_state.page = "thanks"
                st.rerun()
            except Exception as exc:
                st.error(f"Submission could not be saved. Please try again or contact the administrator. Details: {exc}")

def page_thanks():
    render_brand_header()
    st.title("✅ Test Submitted Successfully!")
    st.success(
        f"Thank you, {st.session_state.candidate_name}. "
        "Your responses have been recorded."
    )
    st.info("You may now close this window. Results will be shared by the recruitment team.")

    if st.session_state.confirmation_id:
        st.markdown("### Submission confirmation")
        st.code(st.session_state.confirmation_id, language=None)
        st.caption("Keep this confirmation ID for your records. No receipt download is required.")

    if st.session_state.disqualified:
        st.error(
            f"Note: You were marked as disqualified. "
            f"Reason: {st.session_state.disqualify_reason}"
        )

def page_admin(supabase):
    render_brand_header()
    st.title("🔐 Admin Panel – People Connexions Test")

    if not st.session_state.admin_logged_in:
        pwd = st.text_input("Admin Password", type="password")
        if st.button("Login"):
            if pwd == ADMIN_PASSWORD:
                st.session_state.admin_logged_in = True
                st.rerun()
            else:
                st.error("Incorrect password")
        return

    st.success("Logged in as Admin")
    if st.button("Logout"):
        st.session_state.admin_logged_in = False
        st.rerun()

    # Fetch all candidates
    res = supabase.table("test_candidates").select("*").order("created_at", desc=True).execute()
    candidates = res.data or []

    if not candidates:
        st.info("No candidates yet.")
        return

    df = pd.DataFrame(candidates)
    # Clean columns for display
    display_cols = ["full_name", "email", "phone", "language", "status", "confirmation_id",
                    "aptitude_score", "coding_score", "total_score",
                    "disqualify_reason", "start_time", "end_time"]
    for c in display_cols:
        if c not in df.columns:
            df[c] = None
    df_display = df[display_cols]

    st.subheader("All Candidates")
    st.dataframe(df_display, use_container_width=True)

    # Stats
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total", len(df))
    col2.metric("Submitted", len(df[df["status"] == "submitted"]))
    col3.metric("Disqualified", len(df[df["status"] == "disqualified"]))
    col4.metric("In Progress", len(df[df["status"] == "in_progress"]))

    # Excel download
    st.markdown("### 📥 Download Excel Tracker")
    excel_bytes = create_excel_report(df_display)
    st.download_button(
        label="Download Full Report (Excel)",
        data=excel_bytes,
        file_name=f"PC_Coding_Test_Results_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    # View individual answers
    st.markdown("### View Candidate Answers")
    emails = df["email"].tolist()
    selected_email = st.selectbox("Select candidate email", emails)
    if selected_email:
        cand = df[df["email"] == selected_email].iloc[0]
        st.write(f"**Name:** {cand['full_name']} | **Status:** {cand['status']} | **Language:** {cand['language']}")
        if cand.get("disqualify_reason"):
            st.error(f"Disqualified: {cand['disqualify_reason']}")

        ans_res = supabase.table("test_answers").select("*").eq("candidate_id", cand["id"]).execute()
        answers = ans_res.data or []
        if answers:
            for a in answers:
                with st.expander(f"{a['question_type'].upper()} – {a['question_id']} ({'Correct' if a.get('is_correct') else '—'})"):
                    st.markdown(f"**Question:**\n{a.get('question_text', '')}")
                    st.code(a.get("answer_text", ""), language="python" if cand["language"] == "Python" else None)
                    st.write(f"Marks: {a.get('marks', 0)}")

# ────────────────────────────────────────────────
# MAIN
# ────────────────────────────────────────────────
def main():
    init_session()

    # Admin mode via query param
    query_params = st.query_params
    is_admin = query_params.get("admin") == "1"

    # Initialize Supabase
    # Preferred: set SUPABASE_URL and SUPABASE_KEY in secrets
    url = st.secrets.get("SUPABASE_URL", "")
    key = st.secrets.get("SUPABASE_KEY", "")
    if url and key:
        supabase = create_client(url, key)
    else:
        # Fallback attempt with DB_URL (less ideal)
        st.error("Please set SUPABASE_URL and SUPABASE_KEY in Streamlit secrets.")
        st.stop()

    if is_admin:
        page_admin(supabase)
    else:
        if st.session_state.page == "register":
            page_register(supabase)
        elif st.session_state.page == "test":
            page_test(supabase)
        elif st.session_state.page == "thanks":
            page_thanks()
        else:
            page_register(supabase)

if __name__ == "__main__":
    main()
