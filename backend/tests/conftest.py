import os

# Tests run without a real broker: the app uses the in-memory bus.
os.environ["MICROGRID_BUS"] = "memory"
