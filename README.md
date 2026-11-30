# Simulated questionnaire-response dashboard
Run: `pip install -r ../requirements.txt` then `streamlit run survey_app.py` (from this folder; needs only pandas, plotly, openpyxl, streamlit).
- Dairy_Questionnaire_Final_DRAFT_2026_Updated.docx - the questionnaire (ground truth, unchanged)
- extract_schema.py -> survey_schema.json : reads every question/option verbatim from the .docx
- build_survey_dataset.py -> Dairy_Survey_Simulated_Responses.xlsx / .csv (45 simulated respondents, seed 20261130; needs ../engine.py)
- survey_app.py - the Streamlit dashboard
