import os
import sys
import time
import webbrowser
import threading
import uvicorn

# Ensure the backend directory is in the python path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

def open_browser():
    time.sleep(1.8)
    try:
        webbrowser.open("http://localhost:8000")
    except Exception:
        pass

def main():
    print("=" * 70)
    print("  GRAINPULSE v1.0.0 - Production Application Console")
    print("  Bokaro Spirits & Allied Industries Pvt. Ltd. (BSAIPL)")
    print("=" * 70)
    print("  * Web Application:   http://localhost:8000")
    print("  * REST API & Docs:   http://localhost:8000/docs")
    print("  * Embedded Database: grainpulse.db (60 Days Operational Data)")
    print("=" * 70)
    print("  Launching default web browser...")

    threading.Thread(target=open_browser, daemon=True).start()

    from app.main import app
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")

if __name__ == "__main__":
    main()

