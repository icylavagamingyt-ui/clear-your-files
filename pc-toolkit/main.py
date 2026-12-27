import sys
from pctoolkit.app import App

if sys.platform != "win32":
    sys.exit("PC Toolkit runs on Windows only.")
App().mainloop()
