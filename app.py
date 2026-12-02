import os
from dotenv import load_dotenv
from crewai_tools import TavilySearchTool
from crewai import Agent, Task, Crew, Process, LLM
from flask import Flask, request, render_template
import sqlite3
import crewai.llms.cache as crew_cache
from crewai import LLM
llm = LLM(model="gemini/gemini-2.5-flash", api_key=os.getenv("GEMINI_API_KEY"))
crew_cache.mark_cache_breakpoint = lambda msg: msg
app = Flask(__name__)
@app.route("/")
def home():
    return render_template("index.html", toipc=None, article= None, error=None, rows=None)
load_dotenv()
gemini_key = os.getenv("GEMINI_API_KEY")
search_tool = TavilySearchTool(api_key=os.getenv("TAVILY_API_KEY"))
search_tool = TavilySearchTool(api_key=os.getenv("TAVILY_API_KEY"))
conn= sqlite3.connect("Research_history")
cursor=conn.cursor()
cursor.execute("""
    CREATE TABLE IF NOT EXISTS Research_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        question,
        answer
    )"""
)

conn.commit()

researcher = Agent(
    role="Senior Research Analyst",
    goal="Find accurate, up-to-date facts about {topic}",
    backstory=(
        "You are Zara's research specialist. You are meticulous, you never "
        "make things up, and you always note where a fact comes from."
    ),
    tools=[search_tool],
    llm=llm,
    verbose=True,
    allow_delegation=False,
)

planner = Agent(
    role="Content Planner",
    goal="make a clear content plan/outline for {topic} for a chosen audience (like beginners).",
    backstory=(
        "You are Zara's planner. You create structured outlines for content "
        "that is easy for beginners to follow."
    ),
    llm=llm,
    verbose=True,
    allow_delegation=False,
)

writer = Agent(
    role="Content Writer",
    goal="Turn raw research into clear, beginner-friendly content",
    backstory=(
        "You are Zara's writer. You explain complex topics in plain English "
        "so a total beginner can understand them."
    ),
    llm=llm,
    verbose=True,
    allow_delegation=False,
)

editor = Agent(
    role="Content Editor",
    goal="Ensure the content is clear, accurate, and beginner-friendly",
    backstory=(
        "You are Zara's editor. You check for clarity, accuracy, and "
        "ensure the content is suitable for beginners."
    ),
    llm=llm,
    verbose=True,
    allow_delegation=False,
)

research_task = Task(
    description=(
        "Research the topic: {topic}.\n"
        "Collect the 5 most important and current facts a beginner "
        "should know. Prioritise accuracy over quantity."
    ),
    expected_output=(
        "A numbered list of exactly 5 facts about {topic}. "
        "Each fact is one clear sentence, followed by a short 'why it matters' note."
    ),
    agent=researcher,
)

planner_task = Task(
    description=(
        "Create a content plan for an article about {topic} for beginners. "
        "Use the research provided."
    ),
    expected_output=(
        "A clear outline for a 3-paragraph article:\n"
        "  - Para 1: what {topic} is\n"
        "  - Para 2: why it matters\n"
        "  - Para 3: one real-world example"
    ),
    agent=planner,
    context=[research_task],
)

write_task = Task(
    description=(
        "Using ONLY the research provided, write a short article about {topic} "
        "for an absolute beginner. Keep it friendly and jargon-free."
    ),
    expected_output=(
        "A 3-paragraph article in plain English:\n"
        "  - Para 1: what {topic} is\n"
        "  - Para 2: why it matters\n"
        "  - Para 3: one real-world example"
    ),
    agent=writer,
    context=[research_task, planner_task], 
    output_file="zara_article.md",
)

editor_task = Task(
    description=(
        "Edit the article for clarity, accuracy, and beginner-friendliness. "
        "Make sure it is jargon-free and easy to read."
    ),
    expected_output=(
        "A revised version of the article that is clear, accurate, and "
        "suitable for beginners."
    ),
    context=[write_task],
    output_file="zara_article_final.md",
    agent=editor,
)

content_crew = Crew(
    agents=[researcher, planner, writer, editor],
    tasks=[research_task, planner_task, write_task, editor_task],
    process=Process.sequential,   
    verbose=True,
)

@app.route("/view_history", methods = ["GET"])
def view_history():
    with sqlite3.connect("Research_history") as conn:
        rows=conn.execute("Select * From Research_history").fetchall()
    return render_template("index.html", topic=None, article=None, error=None, rows=rows)

@app.route("/clear_history")
def clear_history():
    with sqlite3.connect("Research_history") as conn:
        conn.execute("DELETE FROM Research_history")
    return "History cleared successfully."
    
@app.route("/generate_article", methods=["POST"])
def generate_article():
    topic= request.form.get("topic", " ")
    if not topic:
        return render_template(
            "index.html",
            topic="",
            article=None,
            error="Please enter a research topic.",
            rows=None
        )
    try:
        result = content_crew.kickoff(inputs={"topic": topic})

        article = str(result)
        with sqlite3.connect("Research_history") as conn:
            conn.execute(
                "INSERT INTO Research_history (question, answer) VALUES (?, ?)",
                (topic, article)
            )

        return render_template(
            "index.html",
            topic=topic,
            article=article,
            error=None,
            rows=None
        )
    except Exception as e:
        print(f"Research error: {e}")

        return render_template(
            "index.html",
            topic=topic,
            article=None,
            error="The AI agents could not complete the research. "
                  "Please wait a little and try again.",
            rows=None
        ), 500

if __name__ == "__main__":
    app.run(debug=False, use_reloader=False, host="0.0.0.0", port=5000)
