"""Constants for the Allsky integration."""

from datetime import timedelta

DOMAIN = "allsky"

CONF_TOKEN = "token"

DEFAULT_PORT = 8099
SCAN_INTERVAL = timedelta(seconds=20)
REQUEST_TIMEOUT = 20
CONTROL_TIMEOUT = 75

MEDIA_IMAGE = "image"
MEDIA_KEOGRAM = "keogram"
MEDIA_STARTRAILS = "startrails"

ACTION_START = "start"
ACTION_STOP = "stop"
ACTION_RESTART = "restart"
