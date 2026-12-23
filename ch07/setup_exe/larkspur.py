"""Larkspur, a made-up desktop program, as small as it can be. PyInstaller turns it into larkspur.exe."""
import sys

VERSION = "2.4.1"


def main():
    if "--version" in sys.argv:
        print("larkspur", VERSION)
        return
    import tkinter
    window = tkinter.Tk()
    window.title(f"Larkspur {VERSION}")
    tkinter.Label(window, text="HELLO", padx=80, pady=40).pack()
    window.mainloop()


main()
