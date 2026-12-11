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
