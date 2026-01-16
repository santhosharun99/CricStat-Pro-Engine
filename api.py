import os
from pathlib import Path
from fastapi import FastAPI
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_community.utilities import SQLDatabase
from langchain_core.prompts import ChatPromptTemplate
import re

# --- 1. SETUP ---
env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)

db_url = os.getenv("DATABASE_URL")
groq_api_key = os.getenv("GROQ_API_KEY")

if not db_url or not groq_api_key:
    raise ValueError("❌ MISSING KEYS: Check .env for DATABASE_URL and GROQ_API_KEY")

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Connect to DB
db = SQLDatabase.from_uri(db_url, sample_rows_in_table_info=0)

# Initialize AI
llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0, api_key=groq_api_key)

# --- 2. THE SQL GENERATOR ---
# We give it the schema we are 99% sure is correct ('runs_off_bat')
sql_prompt = ChatPromptTemplate.from_template("""
You are a PostgreSQL Expert. Convert the question to SQL.

YOUR TABLE SCHEMA:
1. matches (match_id, season, city, date, team1, team2, winner, venue)
2. deliveries (match_id, batter, bowler, runs_off_bat, extras, wicket_kind, over, ball)

CRITICAL RULES:
- "Highest Score" -> SELECT batter, SUM(runs_off_bat) as runs FROM deliveries GROUP BY match_id, batter ORDER BY runs DESC LIMIT 1;
- "Most Runs (Season)" -> JOIN matches on match_id. Filter by season. Group by batter.
- "Best Economy" -> (SUM(runs_off_bat + extras) / (COUNT(ball)/6.0)) WHERE ball <= 6.
- RETURN ONLY THE SQL. NO MARKDOWN.

Question: {question}
SQL Query:
""")

# --- 3. THE ANSWER GENERATOR ---
# --- 3. THE ANSWER GENERATOR (STRICT MODE) ---
answer_prompt = ChatPromptTemplate.from_template("""
You are a data reporter. 
User Question: {question}
Database Result: {result}

INSTRUCTIONS:
1. Answer the question using ONLY the 'Database Result' above.
2. If the result is a number or name, put it in a full sentence.
3. DO NOT add "interesting facts", "trivia", or "comparisons" that are not in the data.
4. DO NOT mention players or stats that are not in the 'Database Result'.
5. If the Database Result is empty, say "I could not find that data in the records."

Answer:
""")

# --- 4. THE SELF-HEALING PIPELINE ---
class QueryRequest(BaseModel):
    question: str

@app.post("/ask")
def ask_question(request: QueryRequest):
    try:
        # Step 1: Generate Initial SQL
        print(f"1️⃣  Generating SQL for: {request.question}")
        sql_chain = sql_prompt | llm
        sql_response = sql_chain.invoke({"question": request.question})
        clean_sql = sql_response.content.strip().replace("```sql", "").replace("```", "")
        
        # Step 2: Attempt Execution with Auto-Fix
        result = None
        try:
            print(f"2️⃣  Trying SQL: {clean_sql}")
            result = db.run(clean_sql)
        except Exception as e:
            error_msg = str(e)
            print(f"⚠️ SQL Failed: {error_msg}")
            
            # AUTO-FIX: If column name is wrong, swap it and retry immediately
            if "does not exist" in error_msg and "runs_off_bat" in clean_sql:
                print("🔧 Auto-Fixing: Swapping 'runs_off_bat' -> 'batsman_runs'")
                fixed_sql = clean_sql.replace("runs_off_bat", "batsman_runs")
                result = db.run(fixed_sql)
            
            elif "does not exist" in error_msg and "batsman_runs" in clean_sql:
                print("🔧 Auto-Fixing: Swapping 'batsman_runs' -> 'runs_off_bat'")
                fixed_sql = clean_sql.replace("batsman_runs", "runs_off_bat")
                result = db.run(fixed_sql)
            else:
                raise e # If it's another error, raise it.

        print(f"✅ Result: {result}")

        # Step 3: Format Answer
        final_chain = answer_prompt | llm
        final_answer = final_chain.invoke({"question": request.question, "result": result})
        
        return {"answer": final_answer.content}

    except Exception as e:
        print(f"❌ Critical Error: {e}")
        return {"answer": f"Database Error: {str(e)}"}