"""
app.py
------
Flask web server. Run with:  python app.py
Then open http://127.0.0.1:5000 in your browser.
"""

from flask import Flask, render_template, request, jsonify
from ocr import process_file, process_url, OCRError

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB upload limit


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/ocr/file", methods=["POST"])
def ocr_file():
    if "file" not in request.files:
        return jsonify({"error": "No file provided."}), 400
    f = request.files["file"]
    if f.filename == "":
        return jsonify({"error": "Empty filename."}), 400
    try:
        lines = process_file(f.read(), f.filename)
        return jsonify({"lines": lines, "count": len(lines)})
    except OCRError as e:
        return jsonify({"error": str(e)}), 422
    except Exception as e:
        return jsonify({"error": f"Unexpected error: {e}"}), 500


@app.route("/api/ocr/url", methods=["POST"])
def ocr_url():
    data = request.get_json(silent=True) or {}
    url = data.get("url", "").strip()
    if not url:
        return jsonify({"error": "No URL provided."}), 400
    try:
        lines = process_url(url)
        return jsonify({"lines": lines, "count": len(lines)})
    except OCRError as e:
        return jsonify({"error": str(e)}), 422
    except Exception as e:
        return jsonify({"error": f"Unexpected error: {e}"}), 500


if __name__ == "__main__":
    app.run(debug=True)
