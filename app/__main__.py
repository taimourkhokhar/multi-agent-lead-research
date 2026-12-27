"""python -m app  opens the app on http://127.0.0.1:8003"""
import uvicorn

if __name__ == "__main__":
    print("Footnote is ready: http://127.0.0.1:8003  (stop with Ctrl+C)")
    uvicorn.run("app.main:from_settings", factory=True, host="127.0.0.1", port=8003, log_level="warning")
