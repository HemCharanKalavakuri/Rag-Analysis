# AI-Powered Excel Data Analysis and Visualization System using Retrieval-Augmented Generation and Large Language Models

## Windows setup
1. Use 64-bit Python 3.12 with the Windows py launcher. Check with “py -3.12 --version” in Command Prompt. If missing, choose a custom installation on D. Windows and installers may still need system disk space.
2. Save the ZIP to D and extract its contents directly into D:\Excel_AI_Analysis. Start.bat and app.py should sit together in this folder. Do not run from inside the ZIP.
3. Double-click Start.bat. The first launch downloads dependencies over the internet. The launcher keeps the virtual environment, temporary folder and app home inside the project and disables pip caching. It changes settings only for this session. Windows and browser files are outside its control.
4. Wait for the server to start and open http://127.0.0.1:8501. Keep the command window open. Press Ctrl+C there to stop. Repeat step 3 to restart.
5. Run tests after installation from Command Prompt with “cd /d D:\Excel_AI_Analysis” then “.venv\Scripts\python.exe -m unittest -v”.

## Two-minute demonstration
1. Upload Data → Use sample data. You can also open sample.xlsx or a UTF-8 CSV. Use trusted files with a single header row. The first worksheet is read with Pandas type inference, so review identifiers and dates. Exported CSV contains values only and drops workbook formatting. Treat untrusted spreadsheet formulas with caution.
2. EDA & Cleaning shows 10 rows and 1 missing Channel. Expand Summary statistics. Choose Remove incomplete rows. Check the preview before applying. The cleaned copy has 9 rows. Use Download CSV or Restore original. Applying and restoring both reset the conversation.
3. AI Chat → ask “What is the total Sales?” Expect 219,000 after cleaning or 219,600 on the original. Ask “total Sales in Hyderabad” for 58,200. Search “Hyderabad Laptop” and expand Source rows. The closest record is 2.
4. Explore Charts → Bar, City, Sum, Sales. Try Mean or Count. Hover for details. Line connects sorted groups. Scatter shows individual observations.
5. Inspect Data compares the active and original previews. Download CSV exports the entire active table. Switching pages keeps applied changes and messages. Reloading the browser starts a fresh session.

Local chat accepts row count, missing values, total, average, highest and lowest followed by a numeric column. A single exact cell value after “in” or “for” filters these calculations when it matches only one column. Unsupported questions fall back to keyword matches. Calculations display at most five example records even when more contribute. Each question is independent. workflow.py handles profiling, cleaning and question routing.

## Optional Gemini
Copy .env.example to .env beside app.py. Set GEMINI_API_KEY privately, adjust GEMINI_MODEL to an available model if necessary and restart. Select the Gemini checkbox before submitting a search. Google receives the question and up to five complete rows with column names. Use approved non-sensitive data only. API usage may cost money. Never share .env. If the request fails the app returns to local search. Verify generated claims against the displayed rows.

## Deployment
For another machine use Python 3.12 in a fresh virtual environment. From this directory run “python -m pip install -r requirements.txt” then “python -m streamlit run app.py --server.address 127.0.0.1”. The included .streamlit/config.toml sets the theme and upload limit. For hosted Streamlit use an approved repository with app.py at its root, Python 3.12 and requirements.txt. Store optional keys in host secrets. Restrict access before accepting uploads. This teaching demo has no authentication or production hardening.

## How to explain it
Pandas reads the first worksheet through Openpyxl or a UTF-8 CSV with a header. It counts null cells and summarizes columns. Plotly draws interactive charts. Use small trusted tables up to 5 MB. Record IDs start at 2 after the header and are logical positions.

analysis.py joins each row's values into a document. TF-IDF gives more weight to less common words. Cosine similarity compares the direction of each row vector with the question vector. The system keeps up to five positive matches. This lexical search may miss synonyms or match only one of several words.

With Gemini enabled, retrieval supplies evidence, augmentation adds that evidence to the prompt, and the language model generates an answer. No model is trained. Without Gemini the local search displays the closest record. Exact calculation commands always use Pandas on the entire table, skipping missing numeric values. This avoids calculating a dataset total from only five examples.

app.py handles the interface. test_project.py checks both formats, retrieval, calculations, a simulated Gemini response and the Streamlit interface. The sample data is fictional.

