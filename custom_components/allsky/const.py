"""Constants for the Allsky integration."""

from datetime import timedelta

DOMAIN = "allsky"

CONF_TOKEN = "token"
CONF_MODE = "mode"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_WEB_PORT = "web_port"
CONF_IMAGE_FILE = "image_file"

MODE_ADDON = "addon"
MODE_NATIVE = "native"

DEFAULT_PORT = 8099
DEFAULT_NATIVE_PORT = 8090
DEFAULT_WEB_PORT = 80
DEFAULT_IMAGE_FILE = "image.jpg"
SCAN_INTERVAL = timedelta(seconds=20)
REQUEST_TIMEOUT = 20
CONTROL_TIMEOUT = 75

MEDIA_IMAGE = "image"
MEDIA_KEOGRAM = "keogram"
MEDIA_STARTRAILS = "startrails"

ACTION_START = "start"
ACTION_STOP = "stop"
ACTION_RESTART = "restart"
