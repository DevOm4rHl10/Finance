import csv
import datetime
from logging import info
from unittest import result
from urllib import response
from matplotlib import ticker
import requests
import subprocess
import urllib
import uuid
import urllib.parse
import yfinance as yf


from flask import redirect, render_template, session
from functools import wraps


def apology(message, code=400):
    """Render message as an apology to user."""
    def escape(s):
        """
        Escape special characters.

        https://github.com/jacebrowning/memegen#special-characters
        """
        for old, new in [("-", "--"), (" ", "-"), ("_", "__"), ("?", "~q"),
                         ("%", "~p"), ("#", "~h"), ("/", "~s"), ("\"", "''")]:
            s = s.replace(old, new)
        return s

    return render_template("apology.html", top=message, bottom=escape(message)), code


def login_required(f):
    """
    Decorate routes to require login.

    http://flask.pocoo.org/docs/0.12/patterns/viewdecorators/
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("user_id") is None:
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated_function


   

def lookup(symbol):
    try:
        symbol = symbol.upper()

        # Create a Ticker object
        ticker = yf.Ticker(symbol)
        info = ticker.info

        # Validate lookup result
        price = info.get("currentPrice") or info.get("regularMarketPrice")
        company_name = info.get("longName") or info.get("shortName")

        if price is None or company_name is None:
            raise ValueError("Invalid symbol or no market data found")

        return {
            "name": company_name,
            "symbol": symbol,
            "price": price,
        }

    except Exception as e:
        return None

def usd(value): 
    """Format value as USD."""
    return f"${value:,.2f}" 
    