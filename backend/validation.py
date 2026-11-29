"""Server-side input validation. The React forms validate the same rules on the
client for usability, but these checks are authoritative."""
import re
from datetime import date

from flask import jsonify


class ValidationError(Exception):
    def __init__(self, errors):
        super().__init__("Validation failed")
        self.errors = errors

    def response(self):
        return jsonify(error="Please correct the highlighted fields", fields=self.errors), 400


RE_USERNAME = re.compile(r"^[A-Za-z0-9_.]{3,40}$")
RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
RE_LICENCE = re.compile(r"^[A-Z0-9/\-]{5,40}$")
RE_BATCH_NO = re.compile(r"^[A-Z0-9\-]{4,40}$")
RE_ATC = re.compile(r"^[A-Z][0-9]{2}([A-Z]([A-Z]([0-9]{2})?)?)?$")
RE_WALLET = re.compile(r"^0x[0-9a-fA-F]{40}$")


class V:
    """Collects field errors: v = V(data); v.str('name', ...); v.done() -> cleaned dict."""

    def __init__(self, data):
        self.data = data or {}
        self.errors = {}
        self.out = {}

    def _get(self, f):
        val = self.data.get(f)
        return val.strip() if isinstance(val, str) else val

    def str(self, f, required=True, min_len=1, max_len=255, pattern=None, msg=None, upper=False):
        val = self._get(f)
        if val in (None, ""):
            if required:
                self.errors[f] = "This field is required"
            else:
                self.out[f] = None
            return self
        val = str(val)
        if upper:
            val = val.upper()
        if not (min_len <= len(val) <= max_len):
            self.errors[f] = f"Must be {min_len}-{max_len} characters"
        elif pattern and not pattern.match(val):
            self.errors[f] = msg or "Invalid format"
        else:
            self.out[f] = val
        return self

    def int(self, f, required=True, min_val=None, max_val=None):
        val = self._get(f)
        if val in (None, ""):
            if required:
                self.errors[f] = "This field is required"
            else:
                self.out[f] = None
            return self
        try:
            val = int(val)
        except (TypeError, ValueError):
            self.errors[f] = "Must be a whole number"
            return self
        if min_val is not None and val < min_val:
            self.errors[f] = f"Must be at least {min_val}"
        elif max_val is not None and val > max_val:
            self.errors[f] = f"Must be at most {max_val}"
        else:
            self.out[f] = val
        return self

    def float(self, f, required=True, min_val=None, max_val=None):
        val = self._get(f)
        if val in (None, ""):
            if required:
                self.errors[f] = "This field is required"
            else:
                self.out[f] = None
            return self
        try:
            val = float(val)
        except (TypeError, ValueError):
            self.errors[f] = "Must be a number"
            return self
        if (min_val is not None and val < min_val) or (max_val is not None and val > max_val):
            self.errors[f] = f"Must be between {min_val} and {max_val}"
        else:
            self.out[f] = val
        return self

    def date(self, f, required=True):
        val = self._get(f)
        if val in (None, ""):
            if required:
                self.errors[f] = "This field is required"
            return self
        try:
            self.out[f] = date.fromisoformat(str(val))
        except ValueError:
            self.errors[f] = "Use YYYY-MM-DD"
        return self

    def choice(self, f, options, required=True):
        val = self._get(f)
        if val in (None, ""):
            if required:
                self.errors[f] = "This field is required"
            return self
        if val not in options:
            self.errors[f] = "Must be one of: " + ", ".join(map(str, options))
        else:
            self.out[f] = val
        return self

    def check(self, cond, f, msg):
        if not cond and f not in self.errors:
            self.errors[f] = msg
        return self

    def done(self):
        if self.errors:
            raise ValidationError(self.errors)
        return self.out


def password_strength(pw):
    if not pw or len(pw) < 8:
        return "At least 8 characters"
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"[0-9]", pw):
        return "Must contain letters and digits"
    return None
