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
    transactions = db.execute("SELECT symbol, SUM(shares) as shares, price FROM transactions WHERE user_id = ? GROUP BY symbol", user_id)
    cash = db.execute("SELECT cash FROM users WHERE id = ?", user_id)
    cash = cash[0]["cash"]
    return render_template("index.html", data=transactions, cash=cash)


@app.route("/buy", methods=["GET", "POST"])
@login_required
def buy():
    if request.method == "GET":
        return render_template("buy.html")

    else:
        symbol = request.form.get("symbol")
        num_of_stocks = int( request.form.get("shares") )
        stock = lookup(symbol)
        if lookup(symbol) == None:
            return apology("Not a valid stock")
        if num_of_stocks < 0:
            return apology("Can't buy negative stocks!!!")

        price = num_of_stocks * stock["price"]

        user_id = session["user_id"]
        cash = db.execute("SELECT cash FROM users WHERE id = ?", user_id)
        user_cash = cash[0]["cash"]

        if user_cash < price :
            return apology("Not enough money")

        new_money = user_cash - price
        db.execute("UPDATE users SET cash = ? WHERE id = ?", new_money, user_id)
        date = datetime.datetime.now()
        db.execute("INSERT INTO transactions(user_id, symbol, shares, price, date) VALUES(?, ?, ?, ?, ?)", user_id, stock["symbol"], num_of_stocks, stock["price"], date)
        flash("stock bought succesfully")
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
def quote():
    """Get stock quote."""
    if request.method == "GET":
        return render_template("quote.html")
    else:
        stock = request.form.get("symbol")
    #check if stock symbol is None
    if not stock:
        return apology("No symbol given")
    #get the stock from the database
    stock_data = lookup(stock)

    if stock_data == None :
        return apology("Not a valid stock")
    return render_template("quoted.html", name=stock_data["name"], price=stock_data["price"], symbol=stock_data["symbol"])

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

        try:
            db.execute("INSERT INTO users(username, hash) VALUES(?, ?)", username, hashed_password)
        except:
            return apology("Username Already exists")

        return redirect("/")

@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    """Sell shares of stock"""
    if request.method == "GET":
        user_id = session["user_id"]
        symbols = db.execute("SELECT symbol FROM transactions WHERE user_id = ? GROUP BY shares HAVING SUM(shares) > 0", user_id)
        return render_template("sell.html", symbols=[ row["symbol"] for row in symbols] )
    else:
        symbol = request.form.get("symbol")
        num_of_stocks = int( request.form.get("shares") )
        stock = lookup(symbol)
        if lookup(symbol) == None:
            return apology("Not a valid stock")
        if num_of_stocks < 0:
            return apology("Can't buy negative stocks!!!")


        price = num_of_stocks * stock["price"]

        user_id = session["user_id"]
        cash = db.execute("SELECT cash FROM users WHERE id = ?", user_id)
        user_cash = cash[0]["cash"]

        owned_shares = db.execute("SELECT shares FROM transactions WHERE user_id = ? AND symbol = ? GROUP BY symbol", user_id, symbol)
        owned_shares = owned_shares[0]["shares"]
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