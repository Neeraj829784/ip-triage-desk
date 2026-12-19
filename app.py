from flask import Flask, render_template, request

from validation import InvalidAddress, validate_address

app = Flask(__name__)


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/lookup")
def lookup():
    submitted = request.form.getlist("ip")
    if len(submitted) > 1:
        return render_template("index.html", error="Enter one IPv4 address at a time."), 400

    try:
        address = validate_address(submitted[0] if submitted else "")
    except InvalidAddress as error:
        return render_template("index.html", error=str(error)), 400

    return render_template("index.html", address=address)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
