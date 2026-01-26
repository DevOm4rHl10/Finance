import datetime
import os
from cs50 import SQL
from flask import Flask, flash, redirect, render_template, request, session
from flask_session import Session
from tempfile import mkdtemp
from werkzeug.security import check_password_hash, generate_password_hash

from helpers import apology, login_required, lookup, usd

# Configure application
app = Flask(__name__)

# Custom filter
app.jinja_env.filters["usd"] = usd

# Configure session to use filesystem (instead of signed cookies)
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# Configure CS50 Library to use SQLite database
db = SQL("sqlite:///finance.db")


@app.after_request
def after_request(response):
    """Ensure responses aren't cached"""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response


@app.route("/")
@login_required
def index():
    user_id = session["user_id"]

    
    if not user_id:
        # User is not logged in
        return redirect("/login")

    rows = db.execute("SELECT cash FROM users WHERE id = ?", user_id)
    if not rows:
        # User ID in session does not exist in DB
        session.clear()
        return redirect("/register")  # Or /login
    # User cash
    cash = db.execute("SELECT cash FROM users WHERE id = ?", user_id)[0]["cash"]

    # Portfolio shares
    rows = db.execute(
        "SELECT symbol, SUM(shares) AS shares FROM transactions WHERE user_id = ? GROUP BY symbol HAVING shares > 0",
        user_id
    )

    portfolio = []
    total = cash

    for row in rows:
        stock = lookup(row["symbol"])
        total_value = row["shares"] * stock["price"]
        total += total_value

        portfolio.append({
            "symbol": row["symbol"],
            "shares": row["shares"],
            "price": stock["price"],
            "total": total_value
        })

    
    market_symbols = ["AAPL", "GOOGL", "MSFT", "AMZN", "TSLA"]
    market = []

    for symbol in market_symbols:
        stock = lookup(symbol)
        print(stock)
        if stock:
            market.append({
                "symbol": stock["symbol"],
                "name": stock["name"],
                "price": stock["price"]
            })

    return render_template(
        "index.html",
        portfolio=portfolio,
        cash=cash,
        total=total,
        market=market
    )


@app.route("/test")
def test_api():
    stock = lookup("AAPL")
    return str(stock)  # Shows result in browser


@app.route("/buy", methods=["GET", "POST"])
@login_required
def buy():
    if request.method == "GET":
        return render_template("buy.html")

    # POST
    symbol = request.form.get("symbol")
    shares = request.form.get("shares")

    # Validate input
    if not symbol:
        return apology("No symbol provided")
    if not shares or not shares.isdigit():
        return apology("Invalid number of shares")

    num_of_stocks = int(shares)
    if num_of_stocks <= 0:
        return apology("Must buy at least 1 share")

    # Lookup stock
    stock = lookup(symbol)
    if stock is None:
        return apology("Not a valid stock")

    price = num_of_stocks * stock["price"]
    user_id = session["user_id"]
    cash = db.execute("SELECT cash FROM users WHERE id = ?", user_id)[0]["cash"]

    if cash < price:
        return apology("Not enough money")

    # Update cash
    db.execute("UPDATE users SET cash = ? WHERE id = ?", cash - price, user_id)

    # Record transaction
    date = datetime.datetime.now()
    db.execute(
        "INSERT INTO transactions(user_id, symbol, shares, price, date) VALUES(?, ?, ?, ?, ?)",
        user_id, stock["symbol"], num_of_stocks, stock["price"], date
    )

    flash("Stock bought successfully")
    return redirect("/")

@app.route("/history")
@login_required
def history():
    """Show history of transactions"""
    user_id = session["user_id"]
    transactions = db.execute("SELECT * FROM transactions WHERE user_id= ?", user_id)
    return render_template("history.html", transactions=transactions)


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log user in"""

    # Forget any user_id
    session.clear()

    # User reached route via POST (as by submitting a form via POST)
    if request.method == "POST":
        # Ensure username was submitted
        if not request.form.get("username"):
            return apology("must provide username", 403)

        # Ensure password was submitted
        elif not request.form.get("password"):
            return apology("must provide password", 403)

        # Query database for username
        rows = db.execute("SELECT * FROM users WHERE username = ?", request.form.get("username"))

        # Ensure username exists and password is correct
        if len(rows) != 1 or not check_password_hash(rows[0]["hash"], request.form.get("password")):
            return apology("invalid username and/or password", 403)

        # Remember which user has logged in
        session["user_id"] = rows[0]["id"]
        
    
        # Redirect user to home page
        return redirect("/")

    # User reached route via GET (as by clicking a link or via redirect)
    else:
        return render_template("login.html")


@app.route("/logout")
def logout():
    """Log user out"""

    # Forget any user_id
    session.clear()
    # Redirect user to login form
    return redirect("/")


@app.route("/quote", methods=["GET", "POST"])
@login_required
def quote() :
    """Get stock quote."""
    if request.method == "GET":
        # Show the quote form
        return render_template("quote.html")

    # POST request — user submitted a stock symbol
    symbol = request.form.get("symbol")

    # Ensure the user entered something
    if not symbol:
        return apology("No symbol given", 400)

    # Look up the stock using your lookup function
    try:
        stock_data = lookup(symbol.upper())  # uppercase is safer
    except Exception:
        return apology("Error contacting stock service", 500)

    # If the stock doesn't exist, show an apology
    if stock_data is None:
        return apology("Not a valid stock", 400)

    # Render the result page with stock info
    return render_template(
        "quoted.html",
        name=stock_data["name"],
        symbol=stock_data["symbol"],
        price=stock_data["price"]
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register user"""
    if request.method == "GET":
        return render_template("register.html")
    else:
        username = request.form.get("username")
        password = request.form.get("password")
        confirmation = request.form.get("confirmation")

        if not username:
            return apology("No username provided")
        if not password:
            return apology("Must provide password")
        if not confirmation:
            return apology("Must confirm password")
        if password != confirmation:
            return apology("Passwords do not match")

        hashed_password = generate_password_hash(password)

        # Insert new user with initial cash = 0
        try:
            db.execute(
                "INSERT INTO users (username, hash, cash) VALUES (?, ?, ?)",
                username,
                hashed_password,
                0
            )
        except:
            return apology("username already exists", 400)

        # *** Log the user in automatically ***
        user = db.execute("SELECT id FROM users WHERE username = ?", username)
        session["user_id"] = user[0]["id"]
        return redirect("/")

@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    """Sell shares of stock"""
    if request.method == "GET":
        user_id = session["user_id"]
        symbols = db.execute("SELECT symbol FROM transactions WHERE user_id = ? GROUP BY symbol HAVING SUM(shares) > 0", user_id)
        return render_template("sell.html", symbols=[ row["symbol"] for row in symbols] )
    else:
        symbol = request.form.get("symbol")
        shares = request.form.get("shares")
        if not shares or not shares.isdigit():
            return apology("Invalid number of shares")
        num_of_stocks = int(shares)

        stock = lookup(symbol)
        if stock == None:
            return apology("Not a valid stock")
        if num_of_stocks < 0:
            return apology("Can't buy negative stocks!!!")


        price = num_of_stocks * stock["price"]

        user_id = session["user_id"]
        cash = db.execute("SELECT cash FROM users WHERE id = ?", user_id)
        user_cash = cash[0]["cash"]

        owned_shares = db.execute("SELECT SUM(shares) AS total FROM transactions WHERE user_id = ? AND symbol = ?",user_id, symbol)
        owned_shares = owned_shares[0]["total"]
        if num_of_stocks > owned_shares:
            return apology("Not enough shares")

        new_money = user_cash + price

        db.execute("UPDATE users SET cash = ? WHERE id = ?", new_money, user_id)
        date = datetime.datetime.now()
        db.execute("INSERT INTO transactions(user_id, symbol, shares, price, date) VALUES(?, ?, ?, ?, ?)", user_id, stock["symbol"], (-1)*num_of_stocks, stock["price"], date)
        flash("stock sold succesfully")
        return redirect("/")



@app.route("/add_cash", methods=["GET", "POST"])
def add_cash():
    """Add cash for the user"""
    if request.method == "GET":
        return render_template("add.html")
    else:
        to_add_cash = int( request.form.get("cash") )
        if not to_add_cash:
            return apology("Input a number")
        if to_add_cash <= 0:
            return apology("Add a positive amount of money ")
        user_id = session["user_id"]
        cash = db.execute("SELECT cash FROM users WHERE id = ? ", user_id)
        cash = cash[0]["cash"]
        new_amount = cash + to_add_cash
        db.execute("UPDATE users SET cash = ? WHERE id = ?", new_amount, user_id)

        flash("Money Added")

        return redirect("/")
    
@app.context_processor
def inject_cash():
    if "user_id" in session:
        row = db.execute(
            "SELECT cash FROM users WHERE id = ?",
            session["user_id"]
        )
        return {"cash": row[0]["cash"]}
    return {}

