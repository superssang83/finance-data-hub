"""Sign in to the SKY developer sandbox and return an access token."""

import base64
import hashlib
import json
import secrets
import ssl
import subprocess
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen

import certifi

AUTH_URL = "https://app.blackbaud.com/oauth/authorize"
TOKEN_URL = "https://oauth2.sky.blackbaud.com/token"
WAIT_SECONDS = 180

print(Path(__file__).resolve())