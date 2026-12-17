# Runs once at power-up/reset, before code.py.
# Adds a second USB serial port ("data") next to the console, for fast binary
# transfers such as map images (examples/mapbox_live.py). The console keeps
# working as before for print() and JSON lines.
import usb_cdc

usb_cdc.enable(console=True, data=True)
