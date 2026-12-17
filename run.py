"""Start the API locally:   python run.py     (or press F5 in VS Code)

Then open http://127.0.0.1:8000/docs
First time only, create demo users:   python -m app.scripts.seed_dev
"""
import uvicorn

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
